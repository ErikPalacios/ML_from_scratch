"""La carga del aula de la estación 8, dada hecha: una «tanda» de N personas a la vez, cada una con POR_PERSONA preguntas seguidas
(carga cerrada: manda la siguiente en cuanto le contestan la anterior), con las 48 preguntas del aula en un orden fijo por la
semilla. Es una() de la estación 6 tal cual, más la llave del gateway (Authorization: Bearer). Corre en tu Mac. No se toca.
mac/carga.sh la llama tres veces:

    python3 mundo/aula.py --tanda directo --url http://127.0.0.1:8800/v1 --modelo llama-8 --personas 8 --a-la-vez 8 --config llama-8
    python3 mundo/aula.py --tanda red  --url http://192.168.1.50:4000/v1 --modelo aula --llave secretos/aula.llave --personas 8 --a-la-vez 8 --config llama-8
    python3 mundo/aula.py --tanda fila --url http://192.168.1.50:4000/v1 --modelo aula --llave secretos/aula.llave --personas 16 --a-la-vez 8 --config llama-8

Antes de «directo» y antes de «red», mac/carga.sh corre esa misma tanda con --calentar (no se anota): el motor en frío
tarda más (en el primer ensayo de la Mac, sin calentar, la primera tanda salió más lenta que la segunda). Aun así, la
primera ola (todas las personas llegan juntas) cambia de una tanda a otra: en dos ensayos de la Mac, ≈ 110 y ≈ 320 ms al
primer token por el túnel, y ≈ 375 y ≈ 125 por el gateway. Con pocas preguntas, el p95 es esa ola.
Cada tanda se agrega (o se reemplaza, si ya estaba) en entrada/carga.json, con la huella del criterio de hoy. «directo» va por
el túnel de SSH al motor (la vara del mismo día, como en las estaciones 6 y 7); «red» y «fila», por la red de tu casa al
gateway, con la llave del aula. La diferencia entre «red» y «directo» es lo que cuestan la red y el gateway.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CARGA, PREGUNTAS, caso, escribir_json, huella_criterio, leer_json, sha256_de  # noqa: E402


def una(url: str, modelo: str, pregunta: dict, sistema: str, c: dict, llave: str | None = None) -> dict:
    """UNA petición en streaming: ok, status, error, tokens, ttft_ms, e2e_ms. Un error (401, 429, se cayó la red) no truena."""
    m = {"id": pregunta["id"], "ok": False, "status": 0, "error": "", "tokens_prompt": 0, "tokens_salida": 0, "ttft_ms": None, "e2e_ms": None}
    cuerpo = {"model": modelo, "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": pregunta["texto"]}],
              "max_tokens": c["MAX_TOKENS"], "temperature": c["TEMPERATURA"], "stream": True, "stream_options": {"include_usage": True}}
    cab = {"Content-Type": "application/json"}
    if llave:
        cab["Authorization"] = f"Bearer {llave}"
    req = urllib.request.Request(f"{url}/chat/completions", json.dumps(cuerpo).encode(), cab)
    t0 = time.perf_counter()
    primero = None
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            m["status"] = r.status
            for linea in r:
                linea = linea.decode().strip()
                if not linea.startswith("data: ") or linea == "data: [DONE]":
                    continue
                ev = json.loads(linea[6:])
                if ev.get("usage"):
                    m["tokens_prompt"], m["tokens_salida"] = ev["usage"]["prompt_tokens"], ev["usage"]["completion_tokens"]
                if primero is None and any((ch.get("delta") or {}).get("content") for ch in ev.get("choices", [])):
                    primero = time.perf_counter()
    except urllib.error.HTTPError as e:
        m["status"], m["error"] = e.code, e.read().decode(errors="replace")[:300]
    except Exception as e:  # noqa: BLE001 — se cuenta como error, no tumba la tanda
        m["error"] = f"{type(e).__name__}: {e}"[:300]
    m["e2e_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    if primero is not None:
        m["ttft_ms"] = round((primero - t0) * 1000, 1)
    m["ok"] = not m["error"] and primero is not None and m["tokens_salida"] > 0
    if not m["ok"] and not m["error"]:
        m["error"] = "sin texto o sin usage en el stream"
    return m


def tanda(url: str, modelo: str, personas: int, banco: dict, c: dict, llave: str | None) -> list[dict]:
    """`personas` hilos; cada uno hace POR_PERSONA preguntas seguidas. Las preguntas salen de una sola fila barajada con la semilla."""
    orden = random.Random(c["SEMILLA"]).sample(banco["preguntas"], len(banco["preguntas"]))
    siguiente, out, candado = [0], [], threading.Lock()
    t0 = time.perf_counter()

    def persona() -> None:
        for _ in range(c["POR_PERSONA"]):
            with candado:
                q = orden[siguiente[0] % len(orden)]
                siguiente[0] += 1
            salio = time.perf_counter() - t0
            m = una(url, modelo, q, banco["sistema"], c, llave)
            m["inicio_s"], m["fin_s"] = round(salio, 3), round(time.perf_counter() - t0, 3)
            with candado:
                out.append(m)

    hilos = [threading.Thread(target=persona) for _ in range(personas)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    return sorted(out, key=lambda m: m["inicio_s"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tanda", required=True, choices=["directo", "red", "fila"])
    ap.add_argument("--url", required=True)
    ap.add_argument("--modelo", required=True, help="el que se pide: la configuración (directo) o «aula» (por el gateway)")
    ap.add_argument("--personas", type=int, required=True)
    ap.add_argument("--config", required=True, help="la configuración del motor que contesta (llama-8…): va en carga.json")
    ap.add_argument("--a-la-vez", type=int, required=True, help="los lugares del motor (los del plan): va en carga.json")
    ap.add_argument("--llave", help="un archivo con la llave del gateway (secretos/aula.llave)")
    ap.add_argument("--ip", default="", help="la IP de la laptop en tu red (solo se anota)")
    ap.add_argument("--salida", default=str(CARGA))
    ap.add_argument("--calentar", action="store_true", help="la misma tanda, sin anotar nada: el motor carga lo que le falta y guarda los prompts")
    a = ap.parse_args()
    c = caso()
    llave = Path(a.llave).read_text().strip() if a.llave else None
    banco = json.loads(PREGUNTAS.read_text())
    print(f"== {a.tanda}: {a.personas} a la vez × {c['POR_PERSONA']} preguntas, en {a.url} (modelo «{a.modelo}»)", flush=True)
    t0 = time.perf_counter()
    medidas = tanda(a.url, a.modelo, a.personas, banco, c, llave)
    if a.calentar:
        bien = [m for m in medidas if m["ok"]]
        print(f"   calentamiento (no se anota): {len(bien)}/{len(medidas)} bien en {time.perf_counter() - t0:.0f} s")
        return
    salida = Path(a.salida)
    base = leer_json(salida) or {}
    if base.get("criterio_sha256") not in (None, huella_criterio(c)) or base.get("config") not in (None, a.config) \
            or base.get("a_la_vez") not in (None, a.a_la_vez):
        sys.exit(f"✗ {salida} es de otra medición (otro criterio u otro motor): mac/carga.sh la mueve a entrada/anteriores/ antes de empezar")
    datos = {"muestra": False, "config": a.config, "a_la_vez": a.a_la_vez,
             "fecha": base.get("fecha") or datetime.now().astimezone().isoformat(timespec="seconds"), "ip": a.ip or base.get("ip", ""),
             "criterio_sha256": huella_criterio(c), "preguntas_sha256": sha256_de(PREGUNTAS),
             "medicion": {k: c[k] for k in ("MAX_TOKENS", "TEMPERATURA", "SEMILLA", "POR_PERSONA")},
             "tandas": [t for t in base.get("tandas", []) if t["nombre"] != a.tanda]}
    datos["tandas"].append({"nombre": a.tanda, "url": a.url, "personas": a.personas, "duracion_s": round(time.perf_counter() - t0, 1), "medidas": medidas})
    datos["tandas"].sort(key=lambda t: ["directo", "red", "fila"].index(t["nombre"]))
    escribir_json(salida, datos)
    bien = [m for m in medidas if m["ok"]]
    status = sorted({m["status"] for m in medidas})
    print(f"→ {salida}: {len(bien)}/{len(medidas)} bien (status {status}) en {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    main()
