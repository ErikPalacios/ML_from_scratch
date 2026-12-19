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


def escalera(t0: float, delta: float, n: int) -> int:
    raise NotImplementedError("paso 5: el costo y la caché")


def de_llamadas(llamadas: list[dict]) -> dict:
    raise NotImplementedError("paso 5: el costo y la caché")


def ajustar(llamadas: list[dict]) -> dict:
    raise NotImplementedError("paso 5: el costo y la caché")


def tools_en_orden(tools: list[dict]) -> list[dict]:
    """PROVISIONAL (se reescribe en el paso 5): tal como llegan."""
    return tools


def ahorro_cache(llamadas: list[dict]) -> dict:
    raise NotImplementedError("paso 5: el costo y la caché")
