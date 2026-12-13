"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python3 mundo/reiniciar.py

Respalda pipeline/, plan.*, puertas.*, arranque.*, informe.* y casa/casa.env, y los quita. No toca entrada/ (lo que trajiste
de la laptop y lo que midió tu Mac se queda: un simulacro de apagón no se repite por gusto), ni secretos/ (las llaves), ni
caso.env, ni CRITERIO.md, ni modelos/ (el GGUF no se vuelve a bajar), ni corridas/ (el ensayo de tu Mac). En la laptop no
cambia nada: la casa sigue arriba.
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ARRANQUE, CASA_ENV, INFORME, PLAN, PUERTAS  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
SALIDAS = [x for p in (PLAN, PUERTAS, ARRANQUE, INFORME) for x in (p, p.with_suffix(".md"))] + [CASA_ENV]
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
print("✓ el esqueleto está en su lugar: pipeline/plan.py, puertas.py, arranque.py e informe.py")
print("  lo de la laptop y tu Mac (entrada/, secretos/, corridas/) se queda · sigue el README; python3 verificar.py te dice qué falta")
