import numpy as np
from PIL import Image, ImageOps

MEDIA = np.array([0.485, 0.456, 0.406], dtype=np.float32)
DESVIACION = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def preparar(ruta):
    foto = ImageOps.exif_transpose(Image.open(ruta)).convert("RGB").resize((64, 64))
    x = np.asarray(foto, dtype=np.float32) / 255
    return ((x - MEDIA) / DESVIACION).transpose(2, 0, 1)   # [3, 64, 64]
