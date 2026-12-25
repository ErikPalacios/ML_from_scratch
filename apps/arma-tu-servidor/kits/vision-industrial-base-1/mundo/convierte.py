# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "pillow>=11"]
# ///
"""Pasa una foto de tu celular (.jpg o .png) a un .pgm de grises, para medirla con tu programa. Lo trae el kit.

    uv run mundo/convierte.py ~/Downloads/tarjeta.jpg        # deja mis_fotos/tarjeta.pgm y tarjeta.png

Toda foto queda de 1,440 columnas. Por eso la tarjeta y la pieza se fotografían igual: el celular en la misma posición y a la
misma distancia. Si una foto queda acostada y la otra parada, el píxel ya no vale lo mismo en las dos.

En iPhone, antes de tomarla: Ajustes → Cámara → Formatos → «Más compatible»; si no, sale en HEIC y aquí no se abre.
"""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]
from foto import guardar_png, tabla_corta  # noqa: E402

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
    original = img.size
    img = img.resize((ANCHO, round(img.height * ANCHO / img.width)))
    destino = Path(__file__).resolve().parent.parent / "mis_fotos" / f"{origen.stem}.pgm"
    destino.parent.mkdir(exist_ok=True)
    foto = np.asarray(img, np.uint8)
    destino.write_bytes(f"P5\n{foto.shape[1]} {foto.shape[0]}\n255\n".encode() + foto.tobytes())
    guardar_png(destino.with_suffix(".png"), foto)
    print(f"mis_fotos/{destino.name}: {foto.shape[0]} filas × {foto.shape[1]} columnas (tu foto era de {original[1]} × {original[0]})")
    print(f"Para saber qué recortar, abre mis_fotos/{destino.stem}.png: ahí un píxel es una columna o una fila.\n")
    print(tabla_corta(foto))
    c = foto.shape[1] // 2
    print(f"\nla columna {c}, una fila de cada cien:\nfila    " + "".join(f"{f:>5}" for f in range(0, foto.shape[0], 100)) + "\nluz     " + "".join(f"{v:>5}" for v in foto[::100, c]))
