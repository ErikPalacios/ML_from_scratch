"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python mundo/reiniciar.py

Respalda pipeline/, equipo.schema.json, equipo.json, prediccion.json y prediccion.md. No toca entrada/ (tu captura
se queda) ni caso.env.
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import EQUIPO, ESQUEMA, PREDICCION, PREDICCION_MD  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
destino = RAIZ / ".respaldo" / datetime.now().strftime("%Y%m%d-%H%M%S")
destino.mkdir(parents=True)
respaldados = []
for p in [RAIZ / "pipeline", ESQUEMA, EQUIPO, PREDICCION, PREDICCION_MD]:
    if p.exists():
        (shutil.copytree if p.is_dir() else shutil.copy)(p, destino / p.name)
        respaldados.append(p.name)
for p in [EQUIPO, PREDICCION, PREDICCION_MD]:
    p.unlink(missing_ok=True)
shutil.rmtree(RAIZ / "pipeline", ignore_errors=True)
shutil.copytree(ESQ / "pipeline", RAIZ / "pipeline")
shutil.copy(ESQ / "equipo.schema.json", ESQUEMA)
print(f"✓ respaldado en {destino.relative_to(RAIZ)}: {', '.join(respaldados) or 'nada'}")
print("✓ el esqueleto está en su lugar: pipeline/ficha.py, pipeline/predecir.py y equipo.schema.json")
print("  sigue OBJETIVOS.md; python verificar.py te dice qué falta")
