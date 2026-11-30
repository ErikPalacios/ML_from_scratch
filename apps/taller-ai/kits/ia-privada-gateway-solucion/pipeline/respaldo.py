"""El simulacro de fallas (paso 6): se cae una copia, luego las tres, y el gateway tiene que seguir contestando.

    python pipeline/respaldo.py      # ≈ 2 min; para y vuelve a arrancar motores del dojo

Contrato (lo revisa verificar.py respaldo):
- pregunta(clave, n) manda una pregunta corta a chat-grande (sin streaming, max_tokens 16) y devuelve {"n", "status",
  "copia" (x-litellm-model-id), "grupo" (x-litellm-model-group), "reintentos" (x-litellm-attempted-retries),
  "respaldos" (x-litellm-attempted-fallbacks), "error" (la última línea del mensaje del gateway, si no fue 200)}.
- simulacro(), con la clave «open-webui» (como pregunta una abogada): 1) para copia-2 y manda 9 preguntas, de 3 en 3 a
  la vez (como 3 abogadas: así el reparto también elige la copia caída); 2) para copia-1 y copia-3 (ninguna copia viva) y manda 2 preguntas, y 1 más con la clave «sonda» (la del SLA,
  que solo puede chat-grande); 3) arranca todo otra vez y espera a que el gateway diga que las 4 están sanas (/health).
  Escribe resultados/respaldo.json con las fases. Pase lo que pase, al final deja los motores arriba.
"""
from __future__ import annotations

import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CLAVES, RESULTADOS, escribir_json, gw, leer_json, maestra  # noqa: E402

CORTA = [{"role": "user", "content": "¿Qué es una pena convencional? Contesta en una frase."}]


def motores(*args: str) -> None:
    subprocess.run([sys.executable, str(RAIZ / "mundo" / "motores.py"), *args], check=True, capture_output=True, text=True)


def pregunta(clave: str, n: int) -> dict:
    st, d, h = gw("/v1/chat/completions", {"model": "chat-grande", "messages": CORTA, "max_tokens": 16}, clave, timeout=300)
    return {"n": n, "status": st, "copia": h.get("x-litellm-model-id"), "grupo": h.get("x-litellm-model-group"),
            "reintentos": int(h.get("x-litellm-attempted-retries") or 0), "respaldos": int(h.get("x-litellm-attempted-fallbacks") or 0),
            "error": "" if st == 200 else str((d.get("error") or {}).get("message", d)).strip().splitlines()[-1][:220]}


def sanas(espera: float = 90) -> dict:
    """Lo que dice /health del gateway (llama de verdad a cada motor), hasta que las 4 estén sanas o se acabe la espera."""
    t0, d = time.monotonic(), {}
    while time.monotonic() - t0 < espera:
        st, d, _ = gw("/health", clave=maestra(), timeout=60)
        if st == 200 and d.get("healthy_count") == 4:
            break
        time.sleep(3)
    return {"sanas": d.get("healthy_count"), "enfermas": d.get("unhealthy_count"),
            "ids": sorted(x.get("model_id", "?") for x in d.get("healthy_endpoints", []))}


def simulacro() -> dict:
    claves = leer_json(CLAVES, {}) or {}
    clave, sonda = claves.get("open-webui"), claves.get("sonda")
    if not clave or not sonda:
        sys.exit("✗ faltan las claves «open-webui» y «sonda» en claves.local.json: python pipeline/claves.py (paso 3)")
    fases = {}
    try:
        print("  1) se cae copia-2: python mundo/motores.py parar copia-2", flush=True)
        motores("parar", "copia-2")
        with ThreadPoolExecutor(3) as tres:
            fases["una_caida"] = [r for ronda in range(3) for r in tres.map(lambda i: pregunta(clave, i), range(3 * ronda + 1, 3 * ronda + 4))]
        print("  2) se caen las tres copias de chat-grande", flush=True)
        motores("parar", "copia-1")
        motores("parar", "copia-3")
        fases["todas_caidas"] = [pregunta(clave, i) for i in range(1, 3)]
        fases["sonda"] = pregunta(sonda, 1)
    finally:
        print("  3) todo de vuelta: python mundo/motores.py arrancar", flush=True)
        motores("arrancar")
    fases["de_vuelta"] = sanas()
    d = {"fases": fases, "fecha": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    escribir_json(RESULTADOS / "respaldo.json", d)
    return d


if __name__ == "__main__":
    d = simulacro()
    for nombre, filas in d["fases"].items():
        if nombre == "de_vuelta":
            continue
        print(f"\n{nombre}:")
        for f in filas if isinstance(filas, list) else [filas]:
            print(f"  #{f['n']} {f['status']} · " + (f"contestó {f['copia']} ({f['grupo']}) · reintentos {f['reintentos']} · respaldos {f['respaldos']}" if f["status"] == 200 else f["error"]))
    v = d["fases"]["de_vuelta"]
    print(f"\nde vuelta: {v['sanas']} sanas, {v['enfermas']} enfermas en /health · {', '.join(v['ids'])}")
    print("✓ resultados/respaldo.json")
