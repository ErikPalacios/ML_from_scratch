"""El juez del despacho: el de la RAG 9 (pipeline/juez.py), ahora detrás del gateway, con su clave de servicio (paso 2).

    python mundo/red.py correr -- python pipeline/juez_despacho.py identidad       # quién es el juez, según el gateway
    python mundo/red.py correr -- python pipeline/juez_despacho.py calibrar        # contra las 68 calificaciones de personas
    python mundo/red.py correr -- python pipeline/juez_despacho.py recalificar rag9  # la base, con el juez del despacho
    python mundo/red.py correr -- python pipeline/juez_despacho.py juzgar <corrida>

Un juez que cambia a la mitad invalida el examen: si un veredicto lo dio otro modelo (un respaldo del gateway, otro
despliegue), la comparación con la base ya no es entre dos sistemas con el mismo juez. Por eso cada veredicto que
llega del gateway trae su prueba (las cabeceras) y se revisa ahí mismo; y el juez dice quién es con la huella de su
archivo (sha256), no con un nombre.

Contrato (lo revisa verificar.py juez):
- MODELO = "juez": el nombre del juez en el gateway (gateway.yaml) y en juez.env.
- JuezCambiado(Exception): lo que se lanza cuando un veredicto no lo dio el juez.
- exigir(cabeceras) → el x-litellm-model-id ("juez"). cabeceras = las de la respuesta HTTP del gateway, en minúsculas.
  JuezCambiado si x-litellm-model-id falta (no pasó por el gateway) o no es "juez", o si x-litellm-attempted-fallbacks
  es mayor que 0 (el gateway tuvo que pasar a otro modelo).
- identidad_de(info) → {"modelo": archivo, "sha256", "id", "gateway": MODELO}, de una fila de GET /v1/model/info
  (su model_info). ValueError si model_info no trae archivo o sha256 (un juez sin huella no se puede auditar), si su
  id no es MODELO, o si archivo y sha256 no son los del juez en mundo/modelos.json (el catálogo con el que se bajó).
- JuezDespacho() hereda de juez.Juez, con URL, CLAVE y MODELO de juez.env (sin juez.env, SystemExit con el comando).
  .identidad() → identidad_de(la fila de MODELO en /v1/model/info, pedida con su clave); se pide una vez.
  .preguntar(mensajes) → lo de Juez.preguntar, y antes de devolverlo, exigir(las cabeceras de esa respuesta).
- recalificar(nombre) → dict: vuelve a juzgar corridas/<nombre>/ con JuezDespacho. Antes guarda el juicio de antes en
  juicio-anterior.jsonl y juicio-anterior.json (solo la primera vez: el original no se pisa). Devuelve {"n",
  "antes": correctas antes, "despues": correctas ahora, "juez_antes", "juez_despues", "cambios": [{"id", "antes",
  "despues"}]}.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mundo.comun import CATALOGO, CORRIDAS, JUEZ_ENV, leer_env, leer_json, leer_jsonl  # noqa: E402
import juez  # noqa: E402

MODELO = "juez"


class JuezCambiado(Exception):
    pass


def exigir(cabeceras: dict) -> str:
    quien = cabeceras.get("x-litellm-model-id")
    if not quien:
        raise JuezCambiado("el veredicto no trae x-litellm-model-id: no pasó por el gateway")
    respaldos = int(cabeceras.get("x-litellm-attempted-fallbacks") or 0)
    if quien != MODELO or respaldos:
        raise JuezCambiado(f"el veredicto lo dio «{quien}» con {respaldos} respaldo(s), no el juez: un juez que cambia a la mitad invalida el examen")
    return quien


def identidad_de(info: dict) -> dict:
    mi = info.get("model_info") or {}
    if not mi.get("archivo") or not mi.get("sha256"):
        raise ValueError(f"{info.get('model_name')}: model_info no trae archivo y sha256 (gateway.yaml): un juez sin huella no se puede auditar")
    if mi.get("id") != MODELO:
        raise ValueError(f"{info.get('model_name')}: model_info.id = {mi.get('id')}, no {MODELO}")
    cat = json.loads(CATALOGO.read_text())["juez"]["archivos"]
    if cat.get(mi["archivo"], {}).get("sha256") != mi["sha256"]:
        raise ValueError(f"el gateway dice que el juez es {mi['archivo']} con sha256 {mi['sha256'][:12]}…, y el catálogo no tiene ese archivo con esa huella")
    return {"modelo": mi["archivo"], "sha256": mi["sha256"], "id": mi["id"], "gateway": MODELO}


class JuezDespacho(juez.Juez):
    def __init__(self):
        e = leer_env(JUEZ_ENV)
        if not e.get("CLAVE") or not e.get("URL"):
            raise SystemExit("✗ falta juez.env (URL y CLAVE del juez): python pipeline/clave_juez.py (paso 1)")
        super().__init__(e["URL"], e["CLAVE"], e.get("MODELO") or MODELO)

    def identidad(self) -> dict:
        if self._id is None:
            filas = self.cliente._json("GET", f"{self.cliente.url}/model/info")["data"]
            fila = next((f for f in filas if f.get("model_name") == self.cliente.modelo), None)
            if fila is None:
                raise ValueError(f"el gateway no le muestra «{self.cliente.modelo}» a esta clave: python pipeline/clave_juez.py")
            self._id = identidad_de(fila)
        return self._id

    def preguntar(self, mensajes: list[dict]) -> dict:
        v = self.cliente.chat_json(mensajes, juez.SCHEMA, max_tokens=self.cfg["max_tokens"], temperatura=self.cfg["temperatura"])
        self.vistos[exigir(self.cliente.cabeceras)] += 1
        return v


def recalificar(nombre: str) -> dict:
    d = CORRIDAS / nombre
    for ext in ("jsonl", "json"):
        if not (d / f"juicio-anterior.{ext}").exists() and (d / f"juicio.{ext}").exists():
            shutil.copy(d / f"juicio.{ext}", d / f"juicio-anterior.{ext}")
    antes = {x["id"]: x["veredicto"] for x in leer_jsonl(d / "juicio-anterior.jsonl")}
    j = JuezDespacho()
    ahora = {x["id"]: x["veredicto"] for x in juez.juzgar(d, j)}
    return {"n": len(ahora), "antes": sum(v == "correcta" for v in antes.values()), "despues": sum(v == "correcta" for v in ahora.values()),
            "juez_antes": (leer_json(d / "juicio-anterior.json") or {}).get("juez"), "juez_despues": j.identidad(),
            "cambios": [{"id": i, "antes": antes.get(i), "despues": v} for i, v in ahora.items() if antes.get(i) != v]}


if __name__ == "__main__":
    a = sys.argv[1:] or ["identidad"]
    t0 = time.perf_counter()
    if a[0] == "identidad":
        print(json.dumps(JuezDespacho().identidad(), ensure_ascii=False))
    elif a[0] == "calibrar":
        r = juez.calibrar(JuezDespacho())
        print(juez.texto_calibracion(r) + f" · por el gateway, {time.perf_counter() - t0:.0f} s")
    elif a[0] == "recalificar" and a[1:]:
        r = recalificar(a[1])
        print(f"✓ corridas/{a[1]}/ recalificada con el juez del despacho: {r['antes']}/{r['n']} correctas con {r['juez_antes']} → "
              f"{r['despues']}/{r['n']} con {r['juez_despues']['modelo']} por el gateway · {len(r['cambios'])} cambio(s) de veredicto"
              + "".join(f"\n  {c['id']}: {c['antes']} → {c['despues']}" for c in r["cambios"]) + f" · {time.perf_counter() - t0:.0f} s")
    elif a[0] == "juzgar" and a[1:]:
        j = JuezDespacho()
        v = juez.juzgar(CORRIDAS / a[1], j)
        print(f"✓ corridas/{a[1]}/juicio.jsonl: {sum(x['veredicto'] == 'correcta' for x in v)}/{len(v)} correctas · "
              f"veredictos pedidos al gateway: {dict(j.vistos)} · {time.perf_counter() - t0:.0f} s")
    else:
        sys.exit(__doc__)
