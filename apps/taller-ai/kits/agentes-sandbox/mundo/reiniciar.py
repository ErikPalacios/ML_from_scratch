"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python3 mundo/reiniciar.py

Respalda tu pipeline/caja.py y tu revisada.env en .respaldo/ y pone el esqueleto en su lugar, con su contrato (sin
revisada.env: en Construir solo vuelves a fijar la imagen). Borra las cajas de este kit que hayan quedado vivas, el
registro del teléfono de casa, estado/ y el estado de romper.py. Lo demás sigue como esté: el registro de la
paquetería y lo que publicó, el servidor del modelo, las estaciones 1 a 5 resueltas, .venv/, los modelos de modelo/
y tus mediciones de resultados/.
"""
from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESQ = RAIZ / "mundo" / "esqueleto"
sys.path.insert(0, str(RAIZ))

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
    rev = RAIZ / "revisada.env"
    if rev.exists():
        resp.mkdir(parents=True, exist_ok=True)
        shutil.move(rev, resp / "revisada.env")
    if resp.exists():
        print(f"  tu versión anterior quedó respaldada en {resp.relative_to(RAIZ)}/")
    print("  esqueleto en su lugar: pipeline/caja.py con su contrato y nada más (y sin revisada.env)")
    try:
        from mundo import registro
        n = registro.limpiar()
        print(f"  cajas de este kit que seguían vivas: {n} (borradas)")
    except Exception as e:  # noqa: BLE001 — sin Docker abierto no hay cajas que borrar
        print(f"  no revisé las cajas vivas ({type(e).__name__}): ¿Docker Desktop está abierto?")
    (RAIZ / "mundo" / "registros" / "telefono.jsonl").unlink(missing_ok=True)
    print("  mundo/registros/telefono.jsonl (lo que anotó el teléfono de casa): borrado")
    shutil.rmtree(RAIZ / "estado", ignore_errors=True)
    shutil.rmtree(RAIZ / ".taller" / "respaldo", ignore_errors=True)
    (RAIZ / ".taller" / "romper.json").unlink(missing_ok=True)
    print("  estado/ y el estado de romper.py: borrados (el registro, los modelos y resultados/ se quedan)")
    print("✓ listo para la ronda Construir solo: .venv/bin/python verificar.py te dice qué objetivo sigue")
