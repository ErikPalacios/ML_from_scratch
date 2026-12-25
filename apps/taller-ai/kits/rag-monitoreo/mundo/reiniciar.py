"""Vuelve al inicio para la ronda Construir solo: tus archivos regresan al esqueleto y el mundo se crea otra vez.

    python mundo/reiniciar.py

Guarda antes tus cuatro archivos de pipeline/, tus reglas y pruebas, y config.yaml en .respaldo/<fecha>/. Para los procesos y
borra almacen/, indices/, cache/ y vigilancia/ (los vuelve a hacer crear.py). modelo/, BITACORA.md y taller/ no se tocan.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESQ = RAIZ / "mundo" / "esqueleto"
TUYOS = ["pipeline/contar.py", "pipeline/medidor.py", "pipeline/sonda.py", "pipeline/fidelidad.py", "observabilidad/reglas.yml",
         "observabilidad/pruebas.yml", "config.yaml"]

if __name__ == "__main__":
    if (RAIZ / ".taller" / "romper.json").exists():
        sys.exit("✗ hay una falla activa: python romper.py --restaurar")
    destino = RAIZ / ".respaldo" / f"{datetime.now():%Y-%m-%d-%H%M%S}"
    for rel in TUYOS:
        if (RAIZ / rel).exists():
            (destino / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(RAIZ / rel, destino / rel)
        (RAIZ / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ESQ / rel, RAIZ / rel)
    print(f"✓ tus archivos están en {destino.relative_to(RAIZ)}/ y en su lugar quedó el esqueleto")
    subprocess.run([sys.executable, "mundo/crear.py"], cwd=RAIZ, check=True)
