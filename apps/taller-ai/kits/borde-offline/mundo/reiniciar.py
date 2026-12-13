"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python3 mundo/reiniciar.py

Respalda pipeline/, cuentas.json, entrega.json/.md, cortes.json/.md, disco.json/.md, offline.md y decision.json, y los quita.
No toca entrada/ (tus capturas y la decisión de la estación 5 se quedan), ni caso.env, ni la imagen (imagen/), ni los scripts
de la Jetson y de la Mac (jetson/, mac/).
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CORTES, CUENTAS, DECISION, DISCO, ENTREGA  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
SALIDAS = [CUENTAS, ENTREGA, ENTREGA.with_suffix(".md"), CORTES, CORTES.with_suffix(".md"), DISCO, DISCO.with_suffix(".md"),
           RAIZ / "offline.md", DECISION]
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
print("✓ el esqueleto está en su lugar: pipeline/entrega.py, cortes.py, disco.py y offline.py")
print("  python3 verificar.py te dice qué falta")
