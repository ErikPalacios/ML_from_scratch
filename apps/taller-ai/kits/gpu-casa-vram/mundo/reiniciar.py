"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python mundo/reiniciar.py

Respalda pipeline/, modelo.json, prediccion.json, prediccion.md, comparacion.json y comparacion.md, y los quita. No toca
entrada/ (tu ficha y tu medición se quedan), ni caso.env, ni lo de la laptop (laptop/).
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import COMPARACION, MODELO, PREDICCION  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
SALIDAS = [MODELO, PREDICCION, PREDICCION.with_suffix(".md"), COMPARACION, COMPARACION.with_suffix(".md")]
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
print("✓ el esqueleto está en su lugar: pipeline/presupuesto.py, contar.py, comparar.py y oom.py")
print("  sigue OBJETIVOS.md; python verificar.py te dice qué falta")
