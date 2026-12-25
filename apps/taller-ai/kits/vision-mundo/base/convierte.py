# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "pillow>=11"]
# ///
"""Pasa una foto de tu celular (.jpg o .png) a un .pgm de grises, para medirla con tu programa. Lo trae el kit.

    uv run mundo/convierte.py ~/Downloads/tarjeta.jpg        # deja mis_fotos/tarjeta.pgm

En iPhone, antes de tomarla: Ajustes → Cámara → Formatos → «Más compatible»; si no, sale en HEIC y aquí no se abre.
"""
import sys
from pathlib import Path

import numpy as np

ANCHO = 1440           # columnas que quedan: las mismas que la cámara del kit

if __name__ == "__main__":
    try:
        from PIL import Image, ImageOps, UnidentifiedImageError
    except ModuleNotFoundError:
        raise SystemExit("Este va directo, sin correr.py: uv run mundo/convierte.py tu-foto.jpg")
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    origen = Path(sys.argv[1]).expanduser()
    try:
        img = ImageOps.exif_transpose(Image.open(origen)).convert("L")          # el celular guarda el giro aparte
    except FileNotFoundError:
        raise SystemExit(f"No encuentro {origen}")
    except UnidentifiedImageError:
        raise SystemExit(f"{origen.name} no es .jpg ni .png. Si es .heic, vuelve a tomarla en «Más compatible»")
    img = img.resize((ANCHO, round(img.height * ANCHO / img.width)))
    destino = Path(__file__).resolve().parent.parent / "mis_fotos" / f"{origen.stem}.pgm"
    destino.parent.mkdir(exist_ok=True)
    foto = np.asarray(img, np.uint8)
    destino.write_bytes(f"P5\n{foto.shape[1]} {foto.shape[0]}\n255\n".encode() + foto.tobytes())
    print(f"mis_fotos/{destino.name}: {foto.shape[0]} filas × {foto.shape[1]} columnas")
