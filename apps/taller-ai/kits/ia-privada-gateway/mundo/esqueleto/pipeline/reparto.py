"""El reparto entre las 3 copias, medido (paso 5): la hora pico del despacho completo contra el gateway.

    python pipeline/reparto.py             # la prueba con la routing_strategy que tiene config.yaml ahora (≈ 5 min)
    python pipeline/reparto.py --comparar  # la tabla de las estrategias que ya mediste

Contrato (lo revisa verificar.py reparto):
- La hora pico del despacho, entera: TASA = 0.21 preguntas por segundo al gateway (que reparte entre 3 copias),
  N = 60 llegadas de Poisson con SEMILLA, preguntas del despacho (mundo/dataset.py) con MAX_TOKENS = 500, con la
  clave «pruebas» de claves.local.json. Sin tope en el cliente: cada pregunta sale a su hora.
- una(q) manda una pregunta en streaming a chat-grande y devuelve un Medida: la copia que contestó (el encabezado
  x-litellm-model-id), el TTFT (hasta el primer pedazo con texto) y el total, en segundos, y el código HTTP.
- prueba() corre las N y escribe resultados/reparto-<estrategia>.json: {"meta": {...}, "medidas": [...]}, con la
  estrategia leída de config.yaml (router_settings.routing_strategy).
- resumen(medidas) da el TTFT p50, p95 y máximo, cuántas contestó cada copia y cuántas tuvo a la vez cada una
  (el pico, contando las que estaban entre su inicio y su fin).
"""
from __future__ import annotations

import json
import math
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CLAVES, CONFIG, RESULTADOS, escribir_json, gateway_url, leer_json  # noqa: E402
from mundo.dataset import preguntas  # noqa: E402

TASA = 0.21        # la hora pico del despacho: 750 preguntas por hora ÷ 3,600
N = 60             # ≈ 5 min de llegadas
SEMILLA = 11
MAX_TOKENS = 500   # el tope de salida del plan


@dataclass
class Medida:
    id: int
    programada: float          # segundos desde el arranque en que le tocaba salir
    inicio: float              # cuándo salió de verdad
    copia: str | None          # x-litellm-model-id
    status: int
    ttft_s: float | None
    e2e_s: float | None
    tokens_salida: int = 0
    error: str = ""


def estrategia() -> str:
    import yaml

    return (yaml.safe_load(CONFIG.read_text()).get("router_settings") or {}).get("routing_strategy") or "simple-shuffle"


def llegadas(n: int, tasa: float, semilla: int) -> list[float]:
    """Las horas de llegada de un proceso de Poisson: sumas de tiempos exponenciales de media 1 ÷ tasa (de la estación 3)."""
    r, t, out = random.Random(semilla), 0.0, []
    for _ in range(n):
        t += r.expovariate(tasa)
        out.append(t)
    return out


def una(q: dict, clave: str, i: int = 0, programada: float = 0.0, t0: float | None = None) -> Medida:
    raise NotImplementedError("paso 5: una")


def p_rango(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return s[max(1, math.ceil(q / 100 * len(s))) - 1]


def resumen(medidas: list[dict]) -> dict:
    raise NotImplementedError("paso 5: resumen")


def prueba() -> dict:
    raise NotImplementedError("paso 5: prueba")


def tabla() -> None:
    filas = [leer_json(p) for p in sorted(RESULTADOS.glob("reparto-*.json"))]
    if not filas:
        sys.exit("✗ todavía no hay pruebas: python pipeline/reparto.py")
    print(f"{'estrategia':<16}{'bien':>6}{'TTFT p50':>10}{'p95':>8}{'máx':>8}   por copia (a la vez, pico)")
    for d in filas:
        r = d["resumen"]
        copias = " · ".join(f"{c} {n} ({r['pico_por_copia'][c]})" for c, n in r["por_copia"].items())
        print(f"{d['meta']['estrategia']:<16}{r['bien']:>6}{r['ttft_p50']:>9.2f}s{r['ttft_p95']:>7.2f}s{r['ttft_max']:>7.2f}s   {copias}")


if __name__ == "__main__":
    if "--comparar" in sys.argv:
        tabla()
    else:
        d = prueba()
        r = d["resumen"]
        print(f"✓ resultados/reparto-{d['meta']['estrategia']}.json · {r['bien']} bien, {r['errores']} con error · TTFT p50 {r['ttft_p50']:.2f} s · "
              f"p95 {r['ttft_p95']:.2f} s · máx {r['ttft_max']:.2f} s")
        print("  por copia: " + " · ".join(f"{c} {n} (hasta {r['pico_por_copia'][c]} a la vez)" for c, n in r["por_copia"].items()))
