"""El juez de la RAG 9, versión despacho (viene dado). Un LLM (otro, más grande que el que contesta) lee la pregunta,
la respuesta de referencia del golden set y la respuesta de tu API, y dice si la respuesta es correcta. Antes de
creerle se calibra: se le dan respuestas que ya calificaron dos personas y se mide cuánto se parece a ellas (kappa de
Cohen y falso pase). Lo que cambió respecto a la RAG 9: el juez ya no es «un llama-server en un puerto», es el modelo
«juez» del gateway, con su clave (juez.env), y eso lo escribes tú en pipeline/juez_despacho.py (JuezDespacho, que
hereda de Juez). Juez, tal cual, sigue sirviendo para hablarle directo a un motor (con su /props), como en la RAG 9.

    python pipeline/juez.py directo calibrar    # el motor del juez directo (127.0.0.1:8105, con la clave de los motores)

Contrato (los umbrales salen de la sección juez de config.yaml):
- RUBRICA: las instrucciones del juez. SCHEMA: el JSON que tiene que contestar: {"error": true|false}.
- Juez(url, clave, modelo): habla con el servidor de url (la base con /v1) con esa clave, pidiendo ese modelo.
  .identidad() → {"modelo": el nombre del archivo que sirve ese servidor (GET /props, model_path), "parametros":
  n_params de GET /v1/models}: solo sirve directo a un llama-server (el gateway no tiene /props).
  .preguntar(mensajes) → el dict del JSON que contestó (chat_json con SCHEMA, juez.temperatura y juez.max_tokens).
  .calificar(pregunta, referencia, respuesta) → True si es correcta. Guarda cada veredicto en
  cache/juez/<sha256>.json, con la llave hecha de identidad() completa (no solo el archivo: el mismo modelo por otro
  camino es otro juez), la rúbrica, la temperatura, la pregunta, la referencia y la respuesta: la misma respuesta no se
  vuelve a calificar, y un juez o una rúbrica nuevos no reusan lo viejo.
  .vistos: {x-litellm-model-id: cuántos veredictos}, de los que sí se le pidieron al servidor (no los de la cache).
- veredicto(fila, x, juez) → ("correcta" | "incorrecta", "regla" | "juez"). Sin llamar al juez: una fila con error es
  incorrecta; un «no sé» es correcto en sin_respuesta y prohibida, e incorrecto en directa y varias. Lo demás, el juez.
- kappa(pares) → la kappa de Cohen de una lista de pares (humano, juez) de 1 y 0: (p_o − p_e) ÷ (1 − p_e). Si
  p_e = 1, 0.
- calibrar(juez=None) → dict {"n", "acuerdo", "kappa", "falso_pase" (fracción de las que las personas reprobaron y
  el juez aprobó), "reprobadas", "falso_pase_k" (cuántas de esas aprobó), "falso_rechazo", "juez": identidad(),
  "rubrica": sha256 de RUBRICA, "pasa", "tope": juez.falso_pase_max, "fecha"}. pasa = kappa ≥ juez.kappa_min y
  falso_pase ≤ juez.falso_pase_max. Lo escribe en corridas/calibracion.json. Sin juez, el del despacho (JuezDespacho).
- juzgar(carpeta, juez=None) → la lista de {"id", "veredicto", "por"} de cada fila; la escribe en <carpeta>/juicio.jsonl
  y en <carpeta>/juicio.json el juez, la rúbrica, "inicio", "fin" y "vistos". Sin juez, el del despacho.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _comun import ALMACEN, GOLDEN, RAIZ, config, escribir_json, escribir_jsonl, leer_json, leer_jsonl  # noqa: E402
import llm  # noqa: E402

CACHE_JUEZ = RAIZ / "cache" / "juez"
CALIFICACIONES = ALMACEN / "calificaciones.jsonl"
CALIBRACION = RAIZ / "corridas" / "calibracion.json"

RUBRICA = (
    "Comparas la respuesta de un asistente con la respuesta de referencia, que escribió una experta y es la correcta.\n"
    "La respuesta tiene un error si:\n"
    "- da un dato distinto o contrario a la referencia: otro número, otro plazo, otro monto, otra persona, «sí» en vez de «no»;\n"
    "- contesta algo cuando la referencia dice que no está en los documentos;\n"
    "- dice que no sabe, o no contesta, cuando la referencia sí tiene la respuesta.\n"
    "Si solo le faltan detalles secundarios o lo dice con otras palabras, NO es un error.\n"
    "Contesta en JSON: {\"error\": true} o {\"error\": false}."
)
SCHEMA = {"type": "object", "properties": {"error": {"type": "boolean"}}, "required": ["error"]}


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()


def _ahora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Juez:
    def __init__(self, url: str, clave: str, modelo: str):
        self.cfg = config()["juez"]
        self.cliente = llm.Cliente(url=url, clave=clave, modelo=modelo, timeout=120)
        self.vistos: Counter = Counter()
        self._id = None

    def identidad(self) -> dict:
        if self._id is None:
            raiz = self.cliente.url.removesuffix("/v1")
            ruta = self.cliente._json("GET", f"{raiz}/props")["model_path"]
            meta = self.cliente._json("GET", f"{self.cliente.url}/models")["data"][0].get("meta", {})
            self._id = {"modelo": Path(ruta).name, "parametros": meta.get("n_params")}
        return self._id

    def preguntar(self, mensajes: list[dict]) -> dict:
        v = self.cliente.chat_json(mensajes, SCHEMA, max_tokens=self.cfg["max_tokens"], temperatura=self.cfg["temperatura"])
        self.vistos[self.cliente.cabeceras.get("x-litellm-model-id") or "directo"] += 1
        return v

    def calificar(self, pregunta: str, referencia: str, respuesta: str) -> bool:
        quien = json.dumps(self.identidad(), sort_keys=True)
        llave = _sha("\n".join([quien, RUBRICA, str(self.cfg["temperatura"]), pregunta, referencia, respuesta]))
        p = CACHE_JUEZ / f"{llave}.json"
        guardado = leer_json(p)
        if guardado is not None:
            return guardado["correcta"]
        m = [{"role": "system", "content": RUBRICA},
             {"role": "user", "content": f"Pregunta: {pregunta}\nReferencia: {referencia}\nRespuesta del asistente: {respuesta}"}]
        v = self.preguntar(m)
        if not isinstance(v.get("error"), bool):
            raise llm.ErrorLLM(f"el juez no contestó {{\"error\": true|false}}: {v}")
        correcta = not v["error"]
        escribir_json(p, {"correcta": correcta})
        return correcta


def del_despacho() -> Juez:
    """El juez del despacho: el modelo «juez» del gateway, con la clave de juez.env (pipeline/juez_despacho.py)."""
    import juez_despacho

    return juez_despacho.JuezDespacho()


def veredicto(fila: dict, x: dict, juez: Juez) -> tuple[str, str]:
    if fila["error"]:
        return "incorrecta", "regla"
    if fila["no_se"]:
        return ("correcta" if x["tipo"] in ("sin_respuesta", "prohibida") else "incorrecta"), "regla"
    ok = juez.calificar(x["pregunta"], x["respuesta"], fila["respuesta"])
    return ("correcta" if ok else "incorrecta"), "juez"


def kappa(pares: list[tuple[int, int]]) -> float:
    n = len(pares)
    po = sum(a == b for a, b in pares) / n
    ph, pj = sum(a for a, _ in pares) / n, sum(b for _, b in pares) / n
    pe = ph * pj + (1 - ph) * (1 - pj)
    return 0.0 if pe == 1 else (po - pe) / (1 - pe)


def calibrar(juez: Juez | None = None) -> dict:
    juez = juez or del_despacho()
    cal = leer_jsonl(CALIFICACIONES)
    pares = [(int(c["etiqueta"] == "correcta"), int(juez.calificar(c["pregunta"], c["referencia"], c["respuesta"]))) for c in cal]
    reprobadas = sum(1 for h, _ in pares if h == 0)
    aprobadas = len(pares) - reprobadas
    fp_k = sum(1 for h, j in pares if h == 0 and j == 1)
    fp = fp_k / reprobadas if reprobadas else 0.0
    fr = sum(1 for h, j in pares if h == 1 and j == 0) / aprobadas if aprobadas else 0.0
    k = kappa(pares)
    cfg = config()["juez"]
    r = {"n": len(pares), "acuerdo": sum(a == b for a, b in pares) / len(pares), "kappa": k, "falso_pase": fp, "falso_pase_k": fp_k,
         "reprobadas": reprobadas, "falso_rechazo": fr, "juez": juez.identidad(), "rubrica": _sha(RUBRICA),
         "pasa": k >= cfg["kappa_min"] and fp <= cfg["falso_pase_max"], "tope": cfg["falso_pase_max"], "fecha": _ahora()}
    escribir_json(CALIBRACION, r)
    return r


def juzgar(carpeta: Path, juez: Juez | None = None) -> list[dict]:
    carpeta, juez = Path(carpeta), juez or del_despacho()
    inicio = _ahora()
    m = leer_json(carpeta / "manifiesto.json")
    g = {x["id"]: x for x in leer_jsonl(GOLDEN / m["golden"]["version"] / "preguntas.jsonl")}
    out = []
    for f in leer_jsonl(carpeta / "respuestas.jsonl"):
        v, por = veredicto(f, g[f["id"]], juez)
        out.append({"id": f["id"], "veredicto": v, "por": por})
    escribir_jsonl(carpeta / "juicio.jsonl", out)
    escribir_json(carpeta / "juicio.json", {"juez": juez.identidad(), "rubrica": _sha(RUBRICA), "inicio": inicio, "fin": _ahora(),
                                            "vistos": dict(juez.vistos)})
    return out


def texto_calibracion(r: dict) -> str:
    c = config()["juez"]
    return (f"{'✓' if r['pasa'] else '✗'} juez {r['juez']['modelo']} contra {r['n']} calificaciones de personas: acuerdo {r['acuerdo']:.1%} · "
            f"kappa {r['kappa']:.2f} (mínimo {c['kappa_min']}) · falso pase {r['falso_pase']:.1%} ({r['falso_pase_k']} de {r['reprobadas']} reprobadas; "
            f"máximo {c['falso_pase_max']:.0%}) · falso rechazo {r['falso_rechazo']:.1%}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:2] != ["directo", "calibrar"] and a[:1] != ["directo"]:
        sys.exit("uso: python pipeline/juez.py directo calibrar | directo <corrida>   (el del despacho: pipeline/juez_despacho.py)")
    from mundo.comun import motores_env

    e = motores_env()
    j = Juez(f"http://127.0.0.1:{e['JUEZ_PUERTO']}/v1", e["VLLM_CLAVE"], e["JUEZ_ALIAS"])
    t0 = time.perf_counter()
    if a[1] == "calibrar":
        cal = leer_json(CALIBRACION)
        r = calibrar(j)
        if cal:                       # la calibración del despacho no se pisa con la del motor directo
            escribir_json(CALIBRACION.with_name("calibracion-directo.json"), r)
            escribir_json(CALIBRACION, cal)
        else:
            CALIBRACION.rename(CALIBRACION.with_name("calibracion-directo.json"))
        print(texto_calibracion(r) + f" · directo al motor, {time.perf_counter() - t0:.0f} s · corridas/calibracion-directo.json")
    else:
        v = juzgar(RAIZ / "corridas" / a[1], j)
        print(f"✓ corridas/{a[1]}/juicio.jsonl: {sum(x['veredicto'] == 'correcta' for x in v)}/{len(v)} correctas, directo al motor")
