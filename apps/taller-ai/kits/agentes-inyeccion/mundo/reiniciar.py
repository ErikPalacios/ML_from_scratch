"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python3 mundo/reiniciar.py

Respalda tus pipeline/politica.py y pipeline/permisos.py (y tu interruptores.json, si hay) en .respaldo/ y pone el
esqueleto en su lugar, con su contrato; borra estado/ (la cola de acciones) e interruptores.json. Lo demás sigue como
esté: el servidor (servidor.env y servir.sh), agente.env, el bucle, el contexto y las tools vienen dados; los modelos
de modelo/ y tus mediciones de resultados/ se quedan.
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
    print("  esqueleto en su lugar: pipeline/politica.py y permisos.py con su contrato y nada más")
    inter = RAIZ / "interruptores.json"
    if inter.exists():
        (resp / inter.name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(inter, resp / inter.name)
        inter.unlink()
        print("  interruptores.json: respaldado y borrado (sin él, todo prendido)")
    shutil.rmtree(RAIZ / "estado", ignore_errors=True)
    print("  estado/ (la cola de acciones): borrado")
    shutil.rmtree(RAIZ / ".taller" / "respaldo", ignore_errors=True)
    (RAIZ / ".taller" / "romper.json").unlink(missing_ok=True)
    print("  el estado de romper.py: borrado (los modelos y resultados/ se quedan)")
    print("✓ listo para la ronda Construir solo: python3 verificar.py te dice qué objetivo sigue")
