"""Paso 1: contar lo que contesta la API. Un RAG puede fallar sin dar un solo error: contesta 200, rápido, y dice «no
encontré nada». Tu contar.py le pone nombre a cada final posible, para que Prometheus lo pueda ver.

    curl -s 127.0.0.1:9932/metrics | grep rag_preguntas

Contrato (lo llama pipeline/api.py, una vez por pregunta):
- clasificar(hechos, fin, error) → (resultado, motivo). hechos = {"recuperados": cuántos chunks dio la búsqueda, "visibles":
  de esos, cuántos puede ver la persona, "limpios": cuántos quedaron después de las guardas, "mejor": el puntaje más alto
  (o None), "suficiente": si ese puntaje llega al umbral}; está vacío ({}) si la petición murió antes de buscar.
  1. Con error (no es None): ("error", error si está en MOTIVOS["error"]; si no, "otro").
  2. fin "sin_fuentes": "vacia", y el motivo es el primer paso que la dejó en cero: "sin_candidatos" (visibles = 0),
     "apartados" (había visibles y las guardas los quitaron todos) o "umbral" (quedaron, pero el mejor no alcanza).
  3. fin "no_se": ("no_se", "modelo"): hubo pasajes y el LLM dijo que ahí no está la respuesta.
  4. Cualquier otro fin: ("contestada", "ninguno").
- quien(persona) → "sonda" si el correo empieza con "sonda.", si no "personas". Nunca el correo: con 3,000 empleados serían
  3,000 series por cada combinación, y además un dato personal en el monitoreo.
- anotar(persona, resultado, motivo): suma 1 en rag_preguntas_total{quien, resultado, motivo}.
- texto() → bytes: lo que publica GET /metrics.
- Al importar el módulo, todas las combinaciones válidas (MOTIVOS × QUIENES) ya existen en 0. Prometheus no ve un aumento en
  una serie que nace en 1: si «vacia» aparece por primera vez el día que falla, el primer vacío no se cuenta.
"""
from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, generate_latest

QUIENES = ("personas", "sonda")
MOTIVOS = {"contestada": ("ninguno",), "vacia": ("sin_candidatos", "apartados", "umbral"), "no_se": ("modelo",),
           "error": ("llm", "limite", "contexto", "cortada", "cliente", "otro")}

REGISTRO = CollectorRegistry()
PREGUNTAS = Counter("rag_preguntas", "Preguntas a la API, por quién pregunta y cómo terminaron", ["quien", "resultado", "motivo"], registry=REGISTRO)
for _q in QUIENES:
    for _r, _ms in MOTIVOS.items():
        for _m in _ms:
            PREGUNTAS.labels(_q, _r, _m)


def clasificar(hechos: dict, fin: str | None, error: str | None) -> tuple[str, str]:
    if error is not None:
        return "error", error if error in MOTIVOS["error"] else "otro"
    if fin == "sin_fuentes":
        if not hechos.get("visibles"):
            return "vacia", "sin_candidatos"
        return "vacia", "umbral" if hechos["limpios"] else "apartados"
    if fin == "no_se":
        return "no_se", "modelo"
    return "contestada", "ninguno"


def quien(persona: str) -> str:
    return "sonda" if persona.startswith("sonda.") else "personas"


def anotar(persona: str, resultado: str, motivo: str) -> None:
    PREGUNTAS.labels(quien(persona), resultado, motivo).inc()


def texto() -> bytes:
    return generate_latest(REGISTRO)
