"""La gente preguntando: las 60 preguntas del día (mundo/entrada/preguntas-del-dia.jsonl), cada una con la llave de su
persona, a la API (POST /v1/recuperar: el mismo camino que /v1/ask, sin pagar el LLM).

    python mundo/trafico.py                # una vuelta: las 60 preguntas, dos a la vez
    python mundo/trafico.py --vueltas 3

Al final dice cuántas trajeron pasajes, cuántas quedaron vacías y cuánto tardaron. No usa la cache.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import ENTRADA, TOKENS, leer_json, leer_jsonl  # noqa: E402
from mundo.procesos import url  # noqa: E402


def una(x: dict, llaves: dict, u: str) -> tuple[str, float]:
    t = time.perf_counter()
    r = urllib.request.Request(u, json.dumps({"pregunta": x["pregunta"]}).encode(), method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {llaves[x['persona']]}", "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            que = "vacías" if json.loads(resp.read())["vacia"] else "con pasajes"
    except Exception as e:  # noqa: BLE001
        que = f"error: {e}"
    return que, (time.perf_counter() - t) * 1000


def correr(vueltas: int = 1, hilos: int = 2) -> dict:
    qs = leer_jsonl(ENTRADA / "preguntas-del-dia.jsonl") * vueltas
    llaves, t0 = {p: t for t, p in leer_json(TOKENS).items()}, time.time()
    with ThreadPoolExecutor(hilos) as ex:
        filas = list(ex.map(lambda x: una(x, llaves, url("azul") + "/v1/recuperar"), qs))
    return {"segundos": time.time() - t0, "que": Counter(q for q, _ in filas), "ms": sorted(ms for _, ms in filas)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--vueltas", type=int, default=1)
    r = correr(ap.parse_args().vueltas)
    n, ms = len(r["ms"]), r["ms"]
    print(f"{n} preguntas en {r['segundos']:.0f} s · " + " · ".join(f"{k} {v} ({v / n:.0%})" for k, v in r["que"].most_common())
          + f" · p50 {ms[n // 2]:.0f} ms, p95 {ms[int(.95 * (n - 1))]:.0f} ms")
    sys.exit(1 if any(k.startswith("error") for k in r["que"]) else 0)
