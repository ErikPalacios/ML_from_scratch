"""La carga sostenida de la estación 7, dada hecha: N personas a la vez durante M minutos, cada una manda su siguiente pregunta en
cuanto le contestan la anterior (carga cerrada, como en la estación 6), con las 48 preguntas del aula en un orden fijo por
la semilla. Corre en tu Mac y le habla al motor de la laptop por el túnel de SSH. Es el carga.py de la estación 6 (una() tal
cual) con un reloj en vez de una escalera. No se toca.

    python3 mundo/sostenida.py --corrida base --config llama-8 --personas 8 --minutos 20 --url http://127.0.0.1:8700/v1
    python3 mundo/sostenida.py --corrida mac-ensayo --config mac-llama-4 --personas 4 --minutos 1.5 --url http://127.0.0.1:8601/v1 --salida corridas/mac-ensayo

Escribe <salida>/carga.json: una medida por pregunta (cuándo salió y terminó, en segundos desde el arranque, si salió bien,
cuántos tokens escribió, su TTFT) y la huella del criterio. Los tokens/s de la curva NO salen de aquí: salen del contador del
motor, que el registrador anota en la laptop con su propio reloj. Esto es el respaldo y la cuenta de errores.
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
from mundo.comun import PREGUNTAS, carpeta, caso, criterio, escribir_json, huella_criterio, sha256_de  # noqa: E402


def una(url: str, modelo: str, pregunta: dict, sistema: str, c: dict) -> dict:
    """UNA petición en streaming (la de la estación 6): ok, status, error, tokens, ttft_ms, e2e_ms. Un error no truena."""
    m = {"id": pregunta["id"], "ok": False, "status": 0, "error": "", "tokens_prompt": 0, "tokens_salida": 0, "ttft_ms": None, "e2e_ms": None}
    cuerpo = {"model": modelo, "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": pregunta["texto"]}],
              "max_tokens": c["MAX_TOKENS"], "temperature": c["TEMPERATURA"], "stream": True, "stream_options": {"include_usage": True}}
    req = urllib.request.Request(f"{url}/chat/completions", json.dumps(cuerpo).encode(), {"Content-Type": "application/json"})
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
    except Exception as e:  # noqa: BLE001 — se cuenta como error, no tumba la corrida
        m["error"] = f"{type(e).__name__}: {e}"[:300]
    m["e2e_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    if primero is not None:
        m["ttft_ms"] = round((primero - t0) * 1000, 1)
    m["ok"] = not m["error"] and primero is not None and m["tokens_salida"] > 0
    if not m["ok"] and not m["error"]:
        m["error"] = "sin texto o sin usage en el stream"
    return m


def sostenida(url: str, modelo: str, personas: int, segundos: float, banco: dict, c: dict) -> list[dict]:
    """`personas` hilos durante `segundos`: cada uno pregunta, espera la respuesta, descansa PAUSA_S y vuelve a preguntar. Las
    preguntas salen de una sola fila, barajada con la semilla y repetida las veces que haga falta. La que va a la mitad
    cuando se acaba el tiempo termina (no se corta): la corrida dura un poco más que `segundos`."""
    orden = random.Random(c["SEMILLA"]).sample(banco["preguntas"], len(banco["preguntas"]))
    siguiente, out, candado = [0], [], threading.Lock()
    t0 = time.perf_counter()

    def persona() -> None:
        while time.perf_counter() - t0 < segundos:
            with candado:
                q = orden[siguiente[0] % len(orden)]
                siguiente[0] += 1
            salio = time.perf_counter() - t0
            m = una(url, modelo, q, banco["sistema"], c)
            m["inicio_s"], m["fin_s"] = round(salio, 3), round(time.perf_counter() - t0, 3)
            with candado:
                out.append(m)
            if c["PAUSA_S"]:
                time.sleep(c["PAUSA_S"])

    hilos = [threading.Thread(target=persona) for _ in range(personas)]
    for h in hilos:
        h.start()
    ultimo = 0
    while any(h.is_alive() for h in hilos):
        time.sleep(1)
        min_ = int((time.perf_counter() - t0) // 60)
        if min_ > ultimo:
            ultimo = min_
            with candado:
                bien = sum(m["ok"] for m in out)
                print(f"  minuto {min_}: {bien} preguntas bien, {len(out) - bien} con error", flush=True)
    return sorted(out, key=lambda m: m["inicio_s"])


def servido(url: str) -> str:
    with urllib.request.urlopen(f"{url}/models", timeout=10) as r:
        datos = json.load(r)["data"]
    if len(datos) != 1:
        raise RuntimeError(f"{url}/models trae {len(datos)} modelos: se espera uno")
    return datos[0]["id"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corrida", required=True)
    ap.add_argument("--config", required=True, help="la configuración que debe contestar en --url (llama-8, vllm-4, mac-llama-4…)")
    ap.add_argument("--personas", type=int, required=True)
    ap.add_argument("--minutos", type=float, help="por omisión DURACION_MIN de caso.env")
    ap.add_argument("--url", default="http://127.0.0.1:8700/v1", help="el túnel a la laptop (8700 → su 8000)")
    ap.add_argument("--salida", help="otra carpeta (por omisión entrada/<corrida>/)")
    a = ap.parse_args()
    c = caso()
    minutos = a.minutos if a.minutos is not None else c["DURACION_MIN"]
    try:
        quien = servido(a.url)
    except OSError as e:
        sys.exit(f"✗ nadie contesta en {a.url}/models ({e}). ¿Está arriba el motor y abierto el túnel?")
    if quien != a.config:
        sys.exit(f"✗ en {a.url} está «{quien}», no «{a.config}»: el túnel lleva a otro motor")
    banco = json.loads(PREGUNTAS.read_text())
    print(f"== {a.corrida}: {a.personas} personas a la vez durante {minutos:g} min, hasta {c['MAX_TOKENS']} tokens por respuesta", flush=True)
    t0 = time.perf_counter()
    fecha = datetime.now().astimezone().isoformat(timespec="seconds")
    medidas = sostenida(a.url, a.config, a.personas, minutos * 60, banco, c)
    destino = Path(a.salida) if a.salida else carpeta(a.corrida)
    bien = [m for m in medidas if m["ok"]]
    escribir_json(destino / "carga.json", {
        "corrida": a.corrida, "config": a.config, "personas": a.personas, "minutos": minutos, "url": a.url, "fecha": fecha,
        "duracion_s": round(time.perf_counter() - t0, 1), "preguntas_sha256": sha256_de(PREGUNTAS),
        "criterio": criterio(c), "criterio_sha256": huella_criterio(c),
        "medicion": {k: c[k] for k in ("MAX_TOKENS", "TEMPERATURA", "SEMILLA", "PAUSA_S")},
        "peticiones": len(medidas), "errores": len(medidas) - len(bien), "tokens": sum(m["tokens_salida"] for m in bien),
        "medidas": medidas})
    print(f"→ {destino / 'carga.json'}: {len(bien)}/{len(medidas)} bien, {sum(m['tokens_salida'] for m in bien):,} tokens en {time.perf_counter() - t0:.0f} s")


if __name__ == "__main__":
    main()
