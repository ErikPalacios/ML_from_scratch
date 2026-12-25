"""La gente preguntando: las 60 preguntas del día (mundo/entrada/preguntas-del-dia.jsonl), cada una con la llave de su
persona, a la API azul (POST /v1/recuperar: el mismo camino que /v1/ask, sin pagar el LLM).

    python mundo/trafico.py                  # una vuelta: las 60 preguntas, dos a la vez
    python mundo/trafico.py --segundos 40    # sin parar durante 40 s (para cambiar el alias a la mitad)

Al final dice cuántas contestó cada índice, si alguna falló y cuánto tardaron. No usa la cache.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import ENTRADA, TOKENS, leer_json, leer_jsonl  # noqa: E402
from mundo.procesos import url  # noqa: E402


def correr(segundos: float | None = None, hilos: int = 2) -> dict:
    qs = leer_jsonl(ENTRADA / "preguntas-del-dia.jsonl")
    llaves = {p: t for t, p in leer_json(TOKENS).items()}
    u = url("azul") + "/v1/recuperar"
    filas, errores, lock, t0 = [], Counter(), threading.Lock(), time.time()
    turno = iter(range(10 ** 9))

    def trabajar():
        while True:
            with lock:
                i = next(turno)
            if (segundos is None and i >= len(qs)) or (segundos is not None and time.time() - t0 > segundos):
                return
            x, t = qs[i % len(qs)], time.perf_counter()
            r = urllib.request.Request(u, json.dumps({"pregunta": x["pregunta"]}).encode(), method="POST", headers={
                "Content-Type": "application/json", "Authorization": f"Bearer {llaves[x['persona']]}", "Cache-Control": "no-cache"})
            try:
                with urllib.request.urlopen(r, timeout=30) as resp:
                    d = json.loads(resp.read())
                with lock:
                    filas.append((time.time(), d["indice"], (time.perf_counter() - t) * 1000))
            except urllib.error.HTTPError as e:
                with lock:
                    errores[f"HTTP {e.code}"] += 1
            except Exception as e:  # noqa: BLE001
                with lock:
                    errores[f"sin conexión ({type(e).__name__})"] += 1

    hs = [threading.Thread(target=trabajar) for _ in range(hilos)]
    [h.start() for h in hs]
    [h.join() for h in hs]
    return {"segundos": time.time() - t0, "filas": sorted(filas), "errores": errores}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--segundos", type=float)
    a = ap.parse_args()
    r = correr(a.segundos)
    f = r["filas"]
    print(f"{len(f) + sum(r['errores'].values())} preguntas en {r['segundos']:.0f} s · {len(f)} contestadas · {sum(r['errores'].values())} con error")
    for nombre in dict.fromkeys(x[1] for x in f):
        ms = sorted(x[2] for x in f if x[1] == nombre)
        de = [x[0] for x in f if x[1] == nombre]
        print(f"  {len(ms):>4} contestó {nombre} (de {time.strftime('%H:%M:%S', time.localtime(de[0]))} a {time.strftime('%H:%M:%S', time.localtime(de[-1]))}) · "
              f"p50 {ms[len(ms) // 2]:.0f} ms, p95 {ms[int(.95 * (len(ms) - 1))]:.0f} ms")
    for e, n in r["errores"].most_common():
        print(f"  {n:>4} error: {e}")
    sys.exit(1 if r["errores"] else 0)
