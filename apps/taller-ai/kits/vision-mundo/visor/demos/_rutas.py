"""Dónde está el código del láser: tu carpeta pipeline/, si el visor vive en un kit del Dojo; si no, el publicado en Arma tu
servidor; o el que diga la variable KIT."""
import os
import sys
from pathlib import Path

VISOR = Path(__file__).resolve().parents[1]
TUYO = VISOR.parent / "pipeline"
KIT = Path(os.environ.get("KIT") or (TUYO if TUYO.exists() else VISOR.parents[3] / "arma-tu-servidor/content/proyectos/laser-soldadura/kit")).resolve()


def prepara():
    if not (KIT / "pico.py").exists():
        raise SystemExit(f"No encuentro el kit del láser en {KIT}. Dime dónde está:  KIT=/ruta/al/kit uv run …")
    sys.dont_write_bytecode = True                      # el kit publicado no se toca, ni con archivos .pyc
    sys.path[:0] = [str(VISOR.parent), str(KIT)]
    return KIT
