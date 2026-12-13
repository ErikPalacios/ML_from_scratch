"""Ronda Construir solo: respalda lo tuyo en .respaldo/<fecha>/ y pone el esqueleto en su lugar.

    python3 mundo/reiniciar.py

Respalda pipeline/ y lo que salió de él (hora.json, registro.json, referencia.json, drift.json/.md, huecos.json/.md,
decision.json, vigila.md) y los quita. No toca entrada/ (tus capturas y la decisión de la estación 7), ni caso.env, ni la imagen
(imagen/), ni los scripts de la Jetson y la Mac (jetson/, mac/), ni lo que vive fuera del kit (~/dojo-b8/: el puente, el buzón;
y los volúmenes de Prometheus y Grafana).
Ojo: el puente usa TU hora.py y TU drift.py; con el esqueleto se queda esperando («todavía es el esqueleto») hasta que los
escribas otra vez. Y Prometheus lee TUS reglas: con el esqueleto solo queda Caliente (bash mac/vigilancia.sh recargar).
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import DECISION, DRIFT, HORA, HUECOS, REFERENCIA, REGISTRO  # noqa: E402

ESQ = RAIZ / "mundo" / "esqueleto"
SALIDAS = [HORA, REGISTRO, REFERENCIA, DRIFT, DRIFT.with_suffix(".md"), HUECOS, HUECOS.with_suffix(".md"), DECISION, RAIZ / "vigila.md"]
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
print("✓ el esqueleto está en su lugar: pipeline/hora.py, registro.py, referencia.py, drift.py, huecos.py, reglas.yml y pruebas.yml")
print("  python3 verificar.py te dice qué falta")
