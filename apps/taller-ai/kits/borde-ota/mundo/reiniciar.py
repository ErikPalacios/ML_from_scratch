"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python3 mundo/reiniciar.py

Respalda pipeline/, lazo.json/.md, paquete.json, decision.json y ota.md, y los quita. No toca entrada/ (tus capturas, el
criterio y la decisión de la estación 6 se quedan), ni caso.env, ni la imagen (imagen/), ni los scripts de la Jetson, la Mac y
la laptop (jetson/, mac/, laptop/), ni lo que vive fuera del kit (~/dojo-b7/: el campo, el reentreno y los paquetes).
Ojo: pipeline/criterio.py también viaja en la imagen; con el esqueleto, ranuras.py evaluar dice «todavía es el esqueleto».
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import DECISION, LAZO, PAQUETE  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
SALIDAS = [LAZO, LAZO.with_suffix(".md"), PAQUETE, DECISION, RAIZ / "ota.md"]
destino = RAIZ / ".respaldo" / datetime.now().strftime("%Y%m%d-%H%M%S")
destino.mkdir(parents=True)
respaldados = []
for p in [RAIZ / "pipeline", *SALIDAS]:
    if p.exists():
        (shutil.copytree if p.is_dir() else shutil.copy)(p, destino / p.name)
        respaldados.append(p.name)
for p in SALIDAS:
    p.unlink(missing_ok=True)
shutil.rmtree(RAIZ / "pipeline", ignore_errors=True)
shutil.copytree(ESQ / "pipeline", RAIZ / "pipeline")
print(f"✓ respaldado en {destino.relative_to(RAIZ)}: {', '.join(respaldados) or 'nada'}")
print("✓ el esqueleto está en su lugar: pipeline/lazo.py, paquete.py, criterio.py y ota.py")
print("  python3 verificar.py te dice qué falta")
