"""El preprocesado de las fotos, el único: bytes de una foto → tensor que entra a la red. No se toca.

Lo usan el entrenamiento (pipeline/entrenar.py), la exportación y su paridad (pipeline/exportar.py), y lo usará la Jetson de la
rama «IA en el borde». Es la receta del contrato de c01-export (la de C01: EXIF → RGB → el lado corto a 256 → el centro de
224 × 224 → la normalización de ImageNet), y viaja con el modelo en modelo/preprocesado.json. Si el entrenamiento y la Jetson
preprocesan distinto, el modelo ve fotos que nunca vio (training-serving skew), aunque la paridad del ONNX salga perfecta.

Escrito para Python 3.6 a propósito (sin «from __future__ import annotations», sin dataclasses ni walrus): la Jetson Nano se
quedó en JetPack 4.6, con Python 3.6. Solo pide numpy y Pillow.
"""
import io
import math

import numpy as np
from PIL import Image, ImageOps

LADO_RESIZE, LADO_CROP = 256, 224
MEDIA = np.array([0.485, 0.456, 0.406], dtype=np.float32)   # la media y la desviación de ImageNet, por canal (RGB)
DESV = np.array([0.229, 0.224, 0.225], dtype=np.float32)
BILINEAR = getattr(Image, "Resampling", Image).BILINEAR      # Pillow ≥ 9.1 lo tiene en Image.Resampling; los viejos, en Image


def decode(data):
    im = Image.open(io.BytesIO(data))
    im = ImageOps.exif_transpose(im)          # si la cámara guardó la foto girada, la endereza
    return im.convert("RGB")


def resize_center_crop(im):
    w, h = im.size
    k = LADO_RESIZE / min(w, h)                # el lado corto queda en 256
    im = im.resize((round(w * k), round(h * k)), BILINEAR)
    w, h = im.size
    x, y = (w - LADO_CROP) // 2, (h - LADO_CROP) // 2
    return im.crop((x, y, x + LADO_CROP, y + LADO_CROP))


def to_chw_normalized(im):
    a = np.asarray(im, dtype=np.float32) / 255.0
    return ((a - MEDIA) / DESV).transpose(2, 0, 1).copy()   # [alto, ancho, canal] → [canal, alto, ancho]


def preprocess(data):
    """Punto de entrada único para evaluar y servir: bytes → float32 [3, 224, 224]. Sin nada al azar."""
    return to_chw_normalized(resize_center_crop(decode(data)))


def aumentar(data, rng):
    """Solo al entrenar: un recorte al azar (entre 35 % y 100 % del área, proporción de 3/4 a 4/3) llevado a 224 × 224, y
    un espejo horizontal la mitad de las veces. rng es un random.Random: con la misma semilla, los mismos recortes.
    La normalización es la misma de preprocess(): lo que cambia es qué parte de la foto se ve, no cómo se codifica."""
    im = decode(data)
    w, h = im.size
    caja = None
    for _ in range(10):
        area = w * h * rng.uniform(0.35, 1.0)
        prop = math.exp(rng.uniform(math.log(3 / 4), math.log(4 / 3)))
        cw, ch = int(round(math.sqrt(area * prop))), int(round(math.sqrt(area / prop)))
        if 0 < cw <= w and 0 < ch <= h:
            x, y = rng.randint(0, w - cw), rng.randint(0, h - ch)
            caja = (x, y, x + cw, y + ch)
            break
    im = im.crop(caja).resize((LADO_CROP, LADO_CROP), BILINEAR) if caja else resize_center_crop(im)
    if rng.random() < 0.5:
        im = ImageOps.mirror(im)
    return to_chw_normalized(im)


def receta():
    """Lo que la Jetson necesita saber para preprocesar igual (va a modelo/preprocesado.json)."""
    return {"entrada": "bytes de una foto (JPEG)", "pasos": ["exif_transpose", "RGB", f"lado corto a {LADO_RESIZE} (bilinear)",
                                                            f"centro de {LADO_CROP} x {LADO_CROP}", "/255", "(x - media) / desv por canal",
                                                            "HWC a CHW"],
            "resize_lado_corto": LADO_RESIZE, "crop": LADO_CROP, "interpolacion": "bilinear",
            "media": [float(x) for x in MEDIA], "desv": [float(x) for x in DESV], "tensor": "float32 [batch, 3, 224, 224], RGB, NCHW"}
