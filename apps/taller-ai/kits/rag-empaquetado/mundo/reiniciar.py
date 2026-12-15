"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python mundo/reiniciar.py

Baja la pila de compose con su volumen de índices (docker compose down -v), respalda tus archivos (Dockerfile,
.dockerignore, compose.yaml, pipeline/indexar.py y pipeline/listo.py) en .respaldo/, pone el esqueleto en su lugar
(con su contrato), devuelve config.yaml de fábrica y vuelve a crear el mundo el 23 a las 16:00 (borra indices/,
cache/ y corridas/; modelo/ y las imágenes base no).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESQ = RAIZ / "mundo" / "esqueleto"
TUYOS = ("Dockerfile", ".dockerignore", "compose.yaml", "pipeline/indexar.py", "pipeline/listo.py")

if __name__ == "__main__":
    r = subprocess.run(["docker", "compose", "down", "-v", "--remove-orphans"], cwd=RAIZ, capture_output=True, text=True)
    print("  la pila de compose y su volumen de índices: abajo" if r.returncode == 0 else f"  (docker compose down: {r.stderr.strip()[-160:]})")
    resp = RAIZ / ".respaldo" / f"tuyo-{datetime.now():%Y%m%d-%H%M%S}"
    for rel in TUYOS:
        p = RAIZ / rel
        if p.exists():
            (resp / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(p, resp / rel)
    if resp.exists():
        print(f"  tu versión anterior quedó respaldada en {resp.relative_to(RAIZ)}/")
    for f in ESQ.rglob("*"):
        if f.is_file():
            destino = RAIZ / f.relative_to(ESQ)
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, destino)
    print("  esqueleto en su lugar: tus cinco archivos con su contrato, y config.yaml de fábrica")
    shutil.rmtree(RAIZ / ".taller" / "respaldo", ignore_errors=True)
    (RAIZ / ".taller" / "romper.json").unlink(missing_ok=True)
    print("  el estado de romper.py: borrado (indices/, cache/ y corridas/ los borra crear.py)")
    subprocess.run([sys.executable, str(RAIZ / "mundo" / "crear.py")], check=True)
    print("✓ listo para la ronda Construir solo: python verificar.py te dice qué objetivo sigue")
