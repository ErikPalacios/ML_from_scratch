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
    raise NotImplementedError("paso 6: pregunta")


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
    raise NotImplementedError("paso 6: simulacro")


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
