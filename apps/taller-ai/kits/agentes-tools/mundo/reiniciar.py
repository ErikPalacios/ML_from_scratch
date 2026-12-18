"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python3 mundo/reiniciar.py

Respalda tu pipeline/tools.py en .respaldo/ y pone el esqueleto en su lugar, con su contrato. Lo demás sigue como
esté: el servidor (servidor.env y servir.sh), agente.env y el bucle vienen dados; los modelos de modelo/ se quedan y
tus mediciones de resultados/ también.
"""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESQ = RAIZ / "mundo" / "esqueleto"

if __name__ == "__main__":
    resp = RAIZ / ".respaldo" / f"tuyo-{datetime.now():%Y%m%d-%H%M%S}"
    for f in sorted(ESQ.rglob("*")):
        if f.is_file():
            rel = f.relative_to(ESQ)
            if (RAIZ / rel).exists():
                (resp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(RAIZ / rel, resp / rel)
            (RAIZ / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, RAIZ / rel)
    if resp.exists():
        print(f"  tu versión anterior quedó respaldada en {resp.relative_to(RAIZ)}/")
    print("  esqueleto en su lugar: pipeline/tools.py con su contrato y nada más")
    shutil.rmtree(RAIZ / ".taller" / "respaldo", ignore_errors=True)
    (RAIZ / ".taller" / "romper.json").unlink(missing_ok=True)
    print("  el estado de romper.py: borrado (los modelos y resultados/ se quedan)")
    print("✓ listo para la ronda Construir solo: python3 verificar.py te dice qué objetivo sigue")
