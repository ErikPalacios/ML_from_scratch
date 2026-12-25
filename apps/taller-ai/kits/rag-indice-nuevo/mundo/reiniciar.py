"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python mundo/reiniciar.py

Para los procesos de esta carpeta, respalda tus archivos (pipeline/carril.py, candidato.py, vivo.py, sombra.py y
publicar.py) en .respaldo/, pone el esqueleto en su lugar (con su contrato), devuelve config.yaml de fábrica y vuelve a
crear el mundo el 24 a las 17:00 (borra indices/, cache/, corridas/ y sombra/; modelo/ no).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESQ = RAIZ / "mundo" / "esqueleto"
TUYOS = [f"pipeline/{x}.py" for x in ("carril", "candidato", "vivo", "sombra", "publicar")]

if __name__ == "__main__":
    subprocess.run([sys.executable, str(RAIZ / "mundo" / "procesos.py"), "parar"], cwd=RAIZ)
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
    subprocess.run([sys.executable, str(RAIZ / "mundo" / "crear.py")], check=True)
    print("✓ listo para la ronda Construir solo: python verificar.py te dice qué objetivo sigue")
