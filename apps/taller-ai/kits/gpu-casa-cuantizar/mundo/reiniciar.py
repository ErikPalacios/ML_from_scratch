"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python3 mundo/reiniciar.py

Respalda pipeline/, prediccion.* y tabla.*, y los quita. No toca entrada/ (tus capturas y mediciones se quedan), ni
caso.env, ni modelos/ (los GGUF no se vuelven a bajar), ni corridas/ (el ensayo de tu Mac: volver a correrlo es el paso 4).
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import PREDICCION, TABLA  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
SALIDAS = [PREDICCION, PREDICCION.with_suffix(".md"), TABLA, TABLA.with_suffix(".md")]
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
print("✓ el esqueleto está en su lugar: pipeline/cabe.py, cliente.py, captura.py y tabla.py")
print("  tus mediciones (entrada/) y tu ensayo (corridas/) se quedan · sigue el README; python3 verificar.py te dice qué falta")
