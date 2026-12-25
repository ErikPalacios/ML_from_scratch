"""Paso 4: el canario de fidelidad (groundedness). ¿Lo que dice la respuesta está en los pasajes que recibió el modelo? Nadie
se queja de una respuesta inventada que suena bien, así que se mide: unas preguntas fijas, cada cierto tiempo, y un juez.

    python mundo/procesos.py arrancar juez
    python pipeline/fidelidad.py              # mide y escribe vigilancia/fidelidad.json
    python pipeline/fidelidad.py --controles  # solo los casos de control

No es el examen de la estación 9: ahí el juez comparaba con la respuesta de una experta. Aquí no hay respuesta correcta,
solo pasajes: una respuesta puede ser fiel y estar equivocada, si el pasaje lo está.

Contrato:
- RUBRICA y SCHEMA vienen dados: el juez parte la respuesta en afirmaciones y busca cada una en los documentos.
- mensajes(pregunta, documentos, respuesta) → la conversación para el juez: RUBRICA como system y, como user, los documentos
  numerados ([1] …, separados por una línea en blanco), la pregunta y la respuesta.
- juzgar(cliente, pregunta, documentos, respuesta) → bool: True si TODAS las afirmaciones salen "apoyada". Con
  cliente.chat_json(mensajes, SCHEMA, max_tokens=1200, temperatura=0). Una lista vacía no es fiel: no se revisó nada.
- controles(cliente) → {"control": aciertos ÷ casos, "fallos": ["C-3 mala", …]}. Los casos de mundo/entrada/controles.json: la
  "buena" tiene que salir fiel y la "mala" (con un dato cambiado o inventado), no. Es la prueba del juez, y nunca sale de
  una cache: se corre en cada medición, porque lo que se vigila es al juez de HOY.
- wilson(k, n, z=1.96) → (bajo, alto): el intervalo de confianza de 95 % de una proporción k de n. n = 0: (0.0, 1.0).
- preguntas(n) → las primeras n preguntas (por id) de tipo directa del split test del golden set. Siempre las mismas: si
  cambia el número, cambió el sistema y no las preguntas.
- medir(cliente, preguntar, qs) → primero los controles, luego las respuestas, y el reporte: {"hora": reloj(), "n": cuántas se juzgaron, "fieles", "no_se": cuántas
  terminaron en «no sé» (no se juzgan: no afirman nada), "errores": cuántas no contestaron, "proporcion", "baja", "alta",
  "control", "fallos", "modelo": cliente.modelos()[0], "infieles": {id: la respuesta}}. Con n = 0, "proporcion" es 0.0.
  preguntar(x) → (respuesta, documentos, no_se) de una pregunta del golden set, u OSError.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import llm  # noqa: E402
import sse  # noqa: E402
from _comun import RAIZ, TOKENS, config, corpus, escribir_json, golden, leer_json, reloj  # noqa: E402
from mundo.comun import ENTRADA, VIGILANCIA, leer_env  # noqa: E402

SALIDA = VIGILANCIA / "fidelidad.json"
RUBRICA = (
    "Revisas si la respuesta de un asistente está apoyada en los documentos que se le dieron.\n"
    "Parte la respuesta en sus afirmaciones (una por dato: un número, un plazo, un monto, un nombre, una condición).\n"
    "Para cada una: «afirma» = el dato; «documento» = lo que dicen los documentos sobre eso, copiado, o «nada» si no lo "
    "dicen; «apoyada» = true solo si dicen lo mismo.\n"
    "Decirlo con otras palabras no importa. Ignora las marcas como [1]."
)
SCHEMA = {"type": "object", "required": ["afirmaciones"], "properties": {"afirmaciones": {
    "type": "array", "minItems": 1, "maxItems": 10, "items": {
        "type": "object", "required": ["afirma", "documento", "apoyada"], "properties": {
            "afirma": {"type": "string", "maxLength": 100}, "documento": {"type": "string", "maxLength": 120}, "apoyada": {"type": "boolean"}}}}}}


def juez() -> llm.Cliente:
    """El servidor de config fidelidad.juez, con la llave de juez.env. Viene dado."""
    return llm.Cliente(url=config()["fidelidad"]["juez"], clave=leer_env(RAIZ / "juez.env").get("CLAVE", ""), modelo="juez", timeout=120)


def preguntar(x: dict) -> tuple[str, list[str], bool]:
    """Le hace a la API una pregunta del golden set, con la llave de su persona: (respuesta, documentos, no_se). Viene dado."""
    a, ch = config()["api"], corpus()["chunks"]
    llave = next(t for t, p in leer_json(TOKENS).items() if p == x["persona"])
    documentos = []
    for _, nombre, d in sse.preguntar(f"http://{a['host']}:{a['puerto']}/v1/ask", llave, x["pregunta"], timeout=60):
        if nombre == "fuentes":
            documentos = [ch[c["chunk_id"]]["texto"] for c in d["contexto"]]
        elif nombre == "fin":
            return d["respuesta"], documentos, d["no_se"]
        elif nombre == "error":
            raise ConnectionError(f"{d['motivo']}: {d['mensaje']}")
    raise ConnectionError("la respuesta se cortó sin fin ni error")


def mensajes(pregunta: str, documentos: list[str], respuesta: str) -> list[dict]:
    docs = "\n\n".join(f"[{i}] {d}" for i, d in enumerate(documentos, 1))
    return [{"role": "system", "content": RUBRICA},
            {"role": "user", "content": f"Documentos:\n{docs}\n\nPregunta: {pregunta}\nRespuesta del asistente: {respuesta}"}]


def juzgar(cliente, pregunta: str, documentos: list[str], respuesta: str) -> bool:
    af = cliente.chat_json(mensajes(pregunta, documentos, respuesta), SCHEMA, max_tokens=1200, temperatura=0)["afirmaciones"]
    return bool(af) and all(a["apoyada"] for a in af)


def controles(cliente) -> dict:
    casos, fallos = leer_json(ENTRADA / "controles.json"), []
    for c in casos:
        for cual in ("buena", "mala"):
            if juzgar(cliente, c["pregunta"], c["documentos"], c[cual]) != (cual == "buena"):
                fallos.append(f"{c['id']} {cual}")
    return {"control": round(1 - len(fallos) / (2 * len(casos)), 3), "fallos": fallos}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    centro, medio = (p + z * z / (2 * n)) / d, z / d * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5
    return max(0.0, centro - medio), min(1.0, centro + medio)


def preguntas(n: int) -> list[dict]:
    return sorted((x for x in golden()[1] if x["tipo"] == "directa" and x["split"] == "test"), key=lambda x: x["id"])[:n]


def medir(cliente, preguntar, qs: list[dict]) -> dict:
    examen = controles(cliente)
    fieles, infieles, no_se, errores = 0, {}, 0, 0
    for x in qs:
        try:
            respuesta, documentos, sin = preguntar(x)
        except OSError:
            errores += 1
            continue
        if sin:
            no_se += 1
        elif juzgar(cliente, x["pregunta"], documentos, respuesta):
            fieles += 1
        else:
            infieles[x["id"]] = respuesta
    n = fieles + len(infieles)
    baja, alta = wilson(fieles, n)
    return {"hora": reloj(), "n": n, "fieles": fieles, "no_se": no_se, "errores": errores, "proporcion": round(fieles / n, 3) if n else 0.0,
            "baja": round(baja, 3), "alta": round(alta, 3), "infieles": infieles, "modelo": cliente.modelos()[0]} | examen


if __name__ == "__main__":
    t0, c = time.time(), juez()
    try:
        r = controles(c) if "--controles" in sys.argv else medir(c, preguntar, preguntas(config()["fidelidad"]["preguntas"]))
    except llm.ErrorLLM as e:
        sys.exit(f"✗ el juez no contesta: {e}\n  python mundo/procesos.py arrancar juez")
    bien = r["control"] >= config()["fidelidad"]["control_min"]
    print(f"{'✓' if bien else '✗'} el juez acertó {r['control']:.0%} de los casos de control" + (f" (falló: {', '.join(r['fallos'])})" if r["fallos"] else ""))
    if "proporcion" in r:
        escribir_json(SALIDA, r)
        print(f"  {r['fieles']} de {r['n']} respuestas fieles a sus pasajes: {r['proporcion']:.0%}, con 95 % de confianza entre {r['baja']:.0%} y "
              f"{r['alta']:.0%} · {r['no_se']} «no sé» · {r['errores']} errores" + (f" · infieles: {', '.join(r['infieles'])}" if r["infieles"] else ""))
    print(f"  juez: {c.modelos()[0]} en {c.url} · {time.time() - t0:.0f} s")
    sys.exit(0 if bien else 1)
