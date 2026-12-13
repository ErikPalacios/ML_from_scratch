"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python3 mundo/reiniciar.py

Respalda pipeline/, tiempos.json/.md, veredictos.json/.md, presupuesto.json/.md y decision.json, y los quita. No toca entrada/
(tus capturas de la Jetson, la decisión de la estación 2 y el guion se quedan), ni caso.env, ni los scripts de la Jetson y de
la Mac (jetson/, mac/).
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import DECISION, PRESUPUESTO, TIEMPOS, VEREDICTOS  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
SALIDAS = [p for j in (TIEMPOS, VEREDICTOS, PRESUPUESTO) for p in (j, j.with_suffix(".md"))] + [DECISION]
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
print("✓ el esqueleto está en su lugar: pipeline/tiempos.py, pipeline/veredictos.py y pipeline/presupuesto.py")
print("  sigue OBJETIVOS.md; python3 verificar.py te dice qué falta")
