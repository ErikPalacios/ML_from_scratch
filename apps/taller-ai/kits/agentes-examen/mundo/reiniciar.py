"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python3 mundo/reiniciar.py

Respalda tus pipeline/oraculo.py, pipeline/examen.py, pipeline/gate.py y examen/escenarios.json en .respaldo/ y pone
el esqueleto en su lugar, con su contrato (y los escenarios sin los seis tuyos); borra estado/ (la cola de acciones) y
lo que anotó el colector (mundo/registros/). Lo demás sigue como esté: el servidor, agente.env, el agente de la
estación 7 y el mundo vienen dados; los modelos de modelo/, tus corridas/ y tus mediciones de resultados/ se quedan.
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
    print("  esqueleto en su lugar: pipeline/oraculo.py, examen.py y gate.py con su contrato, y examen/escenarios.json sin los tuyos")
    shutil.rmtree(RAIZ / "estado", ignore_errors=True)
    (RAIZ / "mundo" / "registros" / "colector.jsonl").unlink(missing_ok=True)
    print("  estado/ (la cola de acciones) y lo que anotó el colector: borrados")
    shutil.rmtree(RAIZ / ".taller" / "respaldo", ignore_errors=True)
    (RAIZ / ".taller" / "romper.json").unlink(missing_ok=True)
    print("  el estado de romper.py: borrado (los modelos, corridas/ y resultados/ se quedan)")
    print("✓ listo para la ronda Construir solo: python3 verificar.py te dice qué objetivo sigue")
