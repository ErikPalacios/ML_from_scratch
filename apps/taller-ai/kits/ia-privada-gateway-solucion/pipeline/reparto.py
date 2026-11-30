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
    cuerpo = {"model": "chat-grande", "messages": q["messages"], "max_tokens": MAX_TOKENS, "stream": True,
              "stream_options": {"include_usage": True}}
    req = urllib.request.Request(gateway_url() + "/v1/chat/completions", json.dumps(cuerpo).encode(),
                                 {"Authorization": f"Bearer {clave}", "Content-Type": "application/json"})
    t0 = time.monotonic() if t0 is None else t0
    inicio = time.monotonic()
    ttft, tokens = None, 0
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            copia = r.headers.get("x-litellm-model-id")
            for linea in r:
                if not linea.startswith(b"data: ") or linea.strip() == b"data: [DONE]":
                    continue
                d = json.loads(linea[6:])
                if ttft is None and d.get("choices") and d["choices"][0].get("delta", {}).get("content"):
                    ttft = time.monotonic() - inicio
                if d.get("usage"):
                    tokens = d["usage"].get("completion_tokens", 0)
            return Medida(i, programada, inicio - t0, copia, r.status, ttft, time.monotonic() - inicio, tokens)
    except urllib.error.HTTPError as e:
        return Medida(i, programada, inicio - t0, e.headers.get("x-litellm-model-id"), e.code, None, None, 0, e.read()[:200].decode(errors="replace"))
    except OSError as e:
        return Medida(i, programada, inicio - t0, None, 0, None, None, 0, str(e)[:200])


def p_rango(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return s[max(1, math.ceil(q / 100 * len(s))) - 1]


def resumen(medidas: list[dict]) -> dict:
    buenas = [m for m in medidas if m["status"] == 200 and m["ttft_s"] is not None]
    ttft = [m["ttft_s"] for m in buenas]
    por_copia, pico = {}, {}
    for m in buenas:
        por_copia[m["copia"]] = por_copia.get(m["copia"], 0) + 1
    for c in por_copia:   # a la vez en cada copia: el máximo de intervalos [inicio, inicio + e2e] encimados
        eventos = sorted([(m["inicio"], 1) for m in buenas if m["copia"] == c] + [(m["inicio"] + m["e2e_s"], -1) for m in buenas if m["copia"] == c])
        ahora = pico[c] = 0
        for _, d in eventos:
            ahora += d
            pico[c] = max(pico[c], ahora)
    return {"bien": len(buenas), "errores": len(medidas) - len(buenas), "ttft_p50": p_rango(ttft, 50), "ttft_p95": p_rango(ttft, 95),
            "ttft_max": max(ttft), "por_copia": dict(sorted(por_copia.items())), "pico_por_copia": dict(sorted(pico.items()))}


def prueba() -> dict:
    clave = (leer_json(CLAVES, {}) or {}).get("pruebas")
    if not clave:
        sys.exit("✗ falta la clave «pruebas» en claves.local.json: python pipeline/claves.py (paso 3)")
    est = estrategia()
    qs, horas = preguntas(N, SEMILLA), llegadas(N, TASA, SEMILLA)
    print(f"  {N} preguntas a {TASA}/s (Poisson, semilla {SEMILLA}) contra chat-grande con routing_strategy={est} (≈ {horas[-1] / 60:.1f} min)…", flush=True)
    medidas: list[Medida] = []
    candado, hilos = threading.Lock(), []
    t0 = time.monotonic()

    def correr(i, q, h):
        m = una(q, clave, i, h, t0)
        with candado:
            medidas.append(m)

    for i, (q, h) in enumerate(zip(qs, horas)):
        time.sleep(max(0.0, t0 + h - time.monotonic()))
        hilo = threading.Thread(target=correr, args=(i, q, h))
        hilo.start()
        hilos.append(hilo)
    for hilo in hilos:
        hilo.join()
    ms = [asdict(m) for m in sorted(medidas, key=lambda m: m.id)]
    d = {"meta": {"estrategia": est, "tasa": TASA, "n": N, "semilla": SEMILLA, "max_tokens": MAX_TOKENS,
                  "duracion_s": round(time.monotonic() - t0, 1)}, "medidas": ms}
    d["resumen"] = resumen(ms)
    escribir_json(RESULTADOS / f"reparto-{est}.json", d)
    return d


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
