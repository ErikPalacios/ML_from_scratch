"""Los abogados del dojo: preguntas que llegan al gateway todo el tiempo, para que las métricas tengan de qué hablar.

    python mundo/trafico.py              # lo corre mundo/despacho.py arrancar, en segundo plano
    python mundo/trafico.py --tasa 0.1   # más preguntas por segundo (llegadas de Poisson)

Cada pregunta es como las del despacho (≈ 6,000 tokens de entrada, mundo/dataset.py de la estación 3), va a
chat-grande con la clave de Open WebUI y el campo «user» de una de 12 abogadas (abogada-01 … abogada-12), como lo
mandaría Open WebUI. La tasa por omisión, 0.03 por segundo (≈ 2 por minuto), es ≈ 1/7 de la hora pico del despacho
(0.21): alcanza para que haya histogramas sin ocupar tu Mac, y queda debajo de la guarda de TTFTAlto (≥ 0.05/s), como
una hora tranquila: con el TTFT de una L40S (≈ 2.4 s), a 0.05/s esa alerta ya se prendería. Cada resultado queda en .taller/trafico.log (estado,
segundos y la réplica que contestó), sin el texto.
"""
from __future__ import annotations

import argparse
import random
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import GATEWAY, TALLER, claves, http  # noqa: E402
from mundo.dataset import preguntas  # noqa: E402

PERSONAS = [f"abogada-{i:02d}" for i in range(1, 13)]
LOG = TALLER / "trafico.log"


def una(q: dict, persona: str, clave: str) -> None:
    t0 = time.monotonic()
    st, _, h = http(f"http://127.0.0.1:{GATEWAY}/v1/chat/completions",
                    {"model": "chat-grande", "messages": q["messages"], "max_tokens": 64, "user": persona}, clave, timeout=120)
    with open(LOG, "a") as f:
        f.write(f"{datetime.now():%H:%M:%S} {st} {time.monotonic() - t0:6.2f} s {h.get('x-litellm-model-id', '-'):<6} {persona}\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasa", type=float, default=0.03)
    a = ap.parse_args()
    clave = claves().get("open-webui")
    if not clave:
        sys.exit("✗ falta la clave open-webui: python mundo/claves.py")
    r = random.Random(7)
    banco = preguntas(30, 11)
    TALLER.mkdir(exist_ok=True)
    while True:
        time.sleep(r.expovariate(a.tasa))
        threading.Thread(target=una, args=(r.choice(banco), r.choice(PERSONAS), clave), daemon=True).start()


if __name__ == "__main__":
    main()
