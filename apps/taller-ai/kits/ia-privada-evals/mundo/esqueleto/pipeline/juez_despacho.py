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
    raise NotImplementedError("paso 2: exigir")


def identidad_de(info: dict) -> dict:
    raise NotImplementedError("paso 2: identidad_de")


class JuezDespacho(juez.Juez):
    def __init__(self):
        raise NotImplementedError("paso 2: JuezDespacho.__init__")

    def identidad(self) -> dict:
        raise NotImplementedError("paso 2: JuezDespacho.identidad")

    def preguntar(self, mensajes: list[dict]) -> dict:
        raise NotImplementedError("paso 2: JuezDespacho.preguntar")


def recalificar(nombre: str) -> dict:
    raise NotImplementedError("paso 2: recalificar")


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
