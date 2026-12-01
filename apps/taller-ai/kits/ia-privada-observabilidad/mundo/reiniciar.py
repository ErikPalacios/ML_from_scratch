"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python mundo/reiniciar.py

Respalda lo tuyo (observabilidad/*.yml, gateway.yaml, gpu.env, pipeline/ y resultados/) en .respaldo/, pone el
esqueleto en su lugar con su contrato, y lleva el esqueleto a lo que corre: recarga Prometheus, Alertmanager y blackbox
y reinicia el gateway. El despacho sigue arriba (motores, buzón, servicio, tráfico), y las llaves de secretos/ se quedan.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESQ = RAIZ / "mundo" / "esqueleto"

if __name__ == "__main__":
    resp = RAIZ / ".respaldo" / f"tuyo-{datetime.now():%Y%m%d-%H%M%S}"
    for f in ESQ.rglob("*"):
        if f.is_file():
            rel = f.relative_to(ESQ)
            if (RAIZ / rel).exists():
                (resp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(RAIZ / rel, resp / rel)
            (RAIZ / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, RAIZ / rel)
    if (RAIZ / "resultados").exists():
        shutil.copytree(RAIZ / "resultados", resp / "resultados", dirs_exist_ok=True)
        shutil.rmtree(RAIZ / "resultados")
    if resp.exists():
        print(f"  tu versión anterior quedó respaldada en {resp.relative_to(RAIZ)}/")
    print("  esqueleto en su lugar: observabilidad/*.yml, gateway.yaml y gpu.env con su contrato; pipeline/ con NotImplementedError")
    shutil.rmtree(RAIZ / ".taller" / "respaldo", ignore_errors=True)
    (RAIZ / ".taller" / "romper.json").unlink(missing_ok=True)
    for cmd in (["mundo/recargar.py"], ["mundo/gateway.py", "arrancar"]):
        r = subprocess.run([sys.executable, *cmd], cwd=RAIZ, capture_output=True, text=True, timeout=600)
        print("  " + ((r.stdout + r.stderr).strip().splitlines() or ["(sin salida)"])[-1])
    print("✓ listo para la ronda Construir solo: python verificar.py te dice qué objetivo sigue")
