"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python mundo/reiniciar.py

Respalda pipeline/, modelo/, comparacion.json y comparacion.md, y los quita. No toca entrada/ (tus capturas se quedan), ni
caso.env, ni las fotos de datos/ (no se vuelven a bajar), ni corridas/ (los pesos de la laptop y el ensayo de la Mac se quedan:
volver a entrenar en la Mac es el paso 6, y los de la laptop no se repiten).
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import COMPARACION, DATOS_JSON, LABELS, MANIFEST, MODELO  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
SALIDAS = [COMPARACION, COMPARACION.with_suffix(".md"), MANIFEST, LABELS, DATOS_JSON, DATOS_JSON.with_suffix(".md")]
destino = RAIZ / ".respaldo" / datetime.now().strftime("%Y%m%d-%H%M%S")
destino.mkdir(parents=True)
respaldados = []
for p in [RAIZ / "pipeline", MODELO, *SALIDAS]:
    if p.exists():
        (shutil.copytree if p.is_dir() else shutil.copy)(p, destino / p.name)
        respaldados.append(p.name)
for p in SALIDAS:
    p.unlink(missing_ok=True)
shutil.rmtree(MODELO, ignore_errors=True)
shutil.rmtree(RAIZ / "pipeline", ignore_errors=True)
shutil.copytree(ESQ / "pipeline", RAIZ / "pipeline")
print(f"✓ respaldado en {destino.relative_to(RAIZ)}: {', '.join(respaldados) or 'nada'}")
print("✓ el esqueleto está en su lugar: pipeline/datos.py, entrenar.py, comparar.py y exportar.py")
print("  tus corridas (corridas/) y tus fotos (datos/) se quedan · sigue OBJETIVOS.md; python verificar.py te dice qué falta")
print("  ojo: la laptop corre TU pipeline/entrenar.py; si vuelves a entrenar allá, cópialo otra vez (el paso «copiar» del README)")
