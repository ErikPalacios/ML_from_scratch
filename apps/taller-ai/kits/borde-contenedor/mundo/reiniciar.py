"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python3 mundo/reiniciar.py

Respalda pipeline/, imagen-revisada.json e imagen.md, arranques.json/.md, contenedor.json/.md y decision.json, y los quita. No
toca entrada/ (tus capturas de la Mac y de la Jetson, y la decisión de la estación 4 se quedan), ni caso.env, ni la imagen
(imagen/), ni los scripts de la Jetson y de la Mac (jetson/, mac/).
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ARRANQUES, CONTENEDOR, DECISION, IMAGEN_REVISADA  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
SALIDAS = [IMAGEN_REVISADA, RAIZ / "imagen.md", ARRANQUES, ARRANQUES.with_suffix(".md"), CONTENEDOR, CONTENEDOR.with_suffix(".md"), DECISION]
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
print("✓ el esqueleto está en su lugar: pipeline/imagen.py, arranques.py y contenedor.py")
print("  python3 verificar.py te dice qué falta")
