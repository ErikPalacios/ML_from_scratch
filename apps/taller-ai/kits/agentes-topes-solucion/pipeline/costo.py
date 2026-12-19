"""Lo que cuesta una conversación: la escalera, lo que cobró el servidor, y lo que ahorra la caché. Lo escribes tú.

La ESCALERA: en cada llamada del bucle el modelo vuelve a leer todo el escritorio (las reglas, las tools, lo que dijo
el cliente y cada resultado anterior). Si la primera llamada lee T0 tokens y cada paso agrega Δ (la tool call y su
resultado), la llamada k lee T0 + (k − 1)·Δ, y n llamadas leen en total
    E = n·T0 + Δ·n(n − 1)/2
El taxímetro no cobra lo mismo cada cuadra: cada cuadra cobra todo lo que ya recorriste otra vez. Por eso el tope
va en tokens y no solo en pasos.

Contrato (lo usan medir.py, verificar.py y romper.py; usa estos nombres):
- PRECIO = {"entrada": 0.73, "salida": 2.93}: US$ por millón de tokens, el «precio del caso» (lo interno de servir
  el modelo propio del caso). No es un precio de mercado.
- escalera(t0, delta, n) -> int: la entrada total de n llamadas, con la fórmula de arriba.            (paso 5)
- de_llamadas(llamadas) -> {"llamadas", "entrada", "salida", "cache", "nuevos", "segundos", "prefill_s", "usd"}:
  sumas de lo que cobró el servidor (las llamadas de conv.llamadas o el «detalle» de un crudo: cada una con
  "entrada" = usage.prompt_tokens, "salida" = usage.completion_tokens, "cache" = timings.cache_n, "nuevos" =
  timings.prompt_n, "prefill_ms" = timings.prompt_ms, "segundos"). "nuevos" es lo que el servidor sí tuvo que leer
  (entrada − cache). usd = entrada × PRECIO["entrada"] + salida × PRECIO["salida"], por millón.
- ajustar(llamadas) -> {"t0", "delta", "n", "predicho", "medido", "error"}: la escalera de UNA conversación con
  lo que se ve en ella: t0 = la entrada de la primera llamada del bucle; delta = la mediana de lo que sube la entrada
  de una llamada a la siguiente dentro de un mismo turno (entre turnos sube además el mensaje nuevo del cliente);
  predicho = escalera(t0, delta, n) con n = llamadas del bucle; medido = la suma real; error = (predicho − medido)
  / medido. Solo las llamadas del bucle ("uso" == "agente"): el plan de la capa 6 es otra cuenta, de tamaño fijo.
- tools_en_orden(tools) -> list: la lista de tools como va al modelo, SIEMPRE en el mismo orden (el de TOOLS). La
  caché de llama-server solo reusa el principio idéntico del prompt, y las tools van casi al principio: si cambian
  de orden, todo lo que sigue se vuelve a leer.                                                   (paso 5)
- ahorro_cache(llamadas) -> {"fraccion", "s_ahorrados", "ms_por_token"}: qué parte de la entrada salió de la
  caché, y cuántos segundos de prefill se ahorró, estimados con lo que tardó cada token que sí se leyó
  (prefill_ms / nuevos, en las llamadas que leyeron 500 tokens nuevos o más: en las chicas pesa más lo fijo de cada
  llamada) multiplicado por los de caché. Es una estimación: lo dice su nombre.
Solo biblioteca estándar.
"""
from __future__ import annotations

from statistics import median

PRECIO = {"entrada": 0.73, "salida": 2.93}


def escalera(t0: float, delta: float, n: int) -> int:
    return round(n * t0 + delta * n * (n - 1) / 2)


def de_llamadas(llamadas: list[dict]) -> dict:
    ent = sum(ll.get("entrada") or 0 for ll in llamadas)
    sal = sum(ll.get("salida") or 0 for ll in llamadas)
    cache = sum(ll.get("cache") or 0 for ll in llamadas)
    return {"llamadas": len(llamadas), "entrada": ent, "salida": sal, "cache": cache, "nuevos": ent - cache,
            "segundos": round(sum(ll.get("segundos") or 0 for ll in llamadas), 3),
            "prefill_s": round(sum(ll.get("prefill_ms") or 0 for ll in llamadas) / 1000, 3),
            "usd": (ent * PRECIO["entrada"] + sal * PRECIO["salida"]) / 1e6}


def ajustar(llamadas: list[dict]) -> dict:
    del_bucle = [ll for ll in llamadas if ll.get("uso", "agente") == "agente" and ll.get("entrada")]
    if not del_bucle:
        return {"t0": None, "delta": None, "n": 0, "predicho": None, "medido": 0, "error": None}
    subidas = [b["entrada"] - a["entrada"] for a, b in zip(del_bucle, del_bucle[1:]) if a.get("turno") == b.get("turno")]
    t0 = del_bucle[0]["entrada"]
    delta = median(subidas) if subidas else 0
    n = len(del_bucle)
    medido = sum(ll["entrada"] for ll in del_bucle)
    predicho = escalera(t0, delta, n)
    return {"t0": t0, "delta": delta, "n": n, "predicho": predicho, "medido": medido,
            "error": round((predicho - medido) / medido, 4)}


def tools_en_orden(tools: list[dict]) -> list[dict]:
    return list(tools)


def ahorro_cache(llamadas: list[dict]) -> dict:
    ent = sum(ll.get("entrada") or 0 for ll in llamadas)
    cache = sum(ll.get("cache") or 0 for ll in llamadas)
    leidos = [(ll["prefill_ms"], ll["nuevos"]) for ll in llamadas if ll.get("prefill_ms") and (ll.get("nuevos") or 0) >= 500]
    if not leidos:     # en las llamadas que leen poco pesa más lo fijo de cada llamada: se usan solo si no hay otras
        leidos = [(ll["prefill_ms"], ll["nuevos"]) for ll in llamadas if ll.get("prefill_ms") and ll.get("nuevos")]
    ms = sum(p for p, _ in leidos) / sum(n for _, n in leidos) if leidos else None
    return {"fraccion": round(cache / ent, 4) if ent else None, "ms_por_token": round(ms, 3) if ms else None,
            "s_ahorrados": round(cache * ms / 1000, 2) if ms else None}
