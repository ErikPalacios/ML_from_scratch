"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python3 mundo/reiniciar.py

Respalda pipeline/, cupo.* e informe.*, y los quita. No toca entrada/ (tus capturas y cargas se quedan), ni caso.env, ni
CRITERIO.md, ni modelos/ (el GGUF no se vuelve a bajar), ni corridas/ (el ensayo de tu Mac: volver a correrlo es el paso 4).
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CUPO, INFORME  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
SALIDAS = [CUPO, CUPO.with_suffix(".md"), INFORME, INFORME.with_suffix(".md")]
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
print("✓ el esqueleto está en su lugar: pipeline/cupo.py, carga.py e informe.py")
print("  tus cargas (entrada/) y tu ensayo (corridas/) se quedan · sigue el README; python3 verificar.py te dice qué falta")
