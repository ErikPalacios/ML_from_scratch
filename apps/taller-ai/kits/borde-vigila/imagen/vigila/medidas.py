#!/usr/bin/env python3
"""Las medidas de una imagen que vigilan el drift de la entrada: brillo y nitidez. Python 3.6 + numpy (el de la imagen). No se toca.

Las MISMAS funciones corren en dos lados, y por eso viven aquí y no en tu pipeline/:
  - en la Jetson, sobre el tensor que entra al modelo (gancho.py: 1 de cada IMAGEN_CADA cuadros);
  - en tu Mac, sobre las fotos de entrenamiento de la estación 4 (pipeline/referencia.py), preprocesadas igual.
Si un lado mide distinto (otro gris, otra escala, otro recorte), el PSI compara dos cosas distintas y dice «drift» cuando la
banda está igual (o al revés). referencia.json guarda el sha256 de este archivo: verificar.py lo compara.

Sobre qué se mide: el tensor de entrada, 3 × 224 × 224 (o 1 × 3 × 224 × 224), RGB, normalizado con la media y la desviación de
ImageNet (modelo/preprocesado.json de la estación 4). Primero se des-normaliza a 0–255 y se pasa a gris con los pesos de
BT.601 (0.299 R + 0.587 G + 0.114 B: los de la televisión de siempre y los de Pillow en convert("L")). Luego:
  brillo   la media del gris (0 = negro, 255 = blanco).
  nitidez  log10(1 + la varianza del laplaciano del gris). El laplaciano 3 × 3 [0 1 0; 1 −4 1; 0 1 0] responde a los bordes:
           una foto movida o desenfocada tiene bordes suaves y su varianza baja. Se mide en escala log10 porque la varianza va
           de decenas (borrosa) a miles (nítida): en log, 16 bins iguales la cubren. (Pech-Pacheco et al., 2000.)

Histograma: bins FIJOS (los bordes en caso.env, iguales en la Jetson y en la Mac) con cuentas acumuladas. Lo de abajo del primer
borde cuenta en el primer bin y lo de arriba del último en el último (nada se pierde). Sumar cuentas es barato y viaja chico:
16 enteros por medida y por minuto, no las imágenes.

numpy solo hace falta para medir (gris, nitidez): Histograma, leer_bordes y bin_de son Python puro (los usan el vigía, el puente y
tu pipeline/ en la Mac sin numpy).
Escrito para Python 3.6 y numpy 1.13.3: sin dataclasses, sin «from __future__ import annotations», sin :=, sin scipy ni cv2.
"""
import bisect
import math

VERSION = "medidas v1"
MEDIA = (0.485, 0.456, 0.406)          # ImageNet, por canal (RGB): modelo/preprocesado.json de la estación 4
DESV = (0.229, 0.224, 0.225)
PESOS_GRIS = (0.299, 0.587, 0.114)     # BT.601


def gris(x, media=MEDIA, desv=DESV):
    """El tensor normalizado (C, H, W) o (1, C, H, W) → el gris 0–255 (H, W), float32."""
    import numpy as np                     # aquí y no arriba: los bins y el histograma se usan en la Mac sin numpy
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 4:
        x = x[0]
    g = np.zeros(x.shape[1:], dtype=np.float32)
    for c in range(3):
        g += PESOS_GRIS[c] * (x[c] * desv[c] + media[c])
    return np.clip(g * 255.0, 0.0, 255.0)


def brillo(g):
    return float(g.mean())


def nitidez(g):
    """log10(1 + var(laplaciano 3 × 3)), con slicing de numpy (sin scipy): el borde de 1 píxel no cuenta."""
    lap = g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4.0 * g[1:-1, 1:-1]
    return math.log10(1.0 + float(lap.var()))


def medir(x):
    """El tensor de entrada → (brillo, nitidez)."""
    g = gris(x)
    return brillo(g), nitidez(g)


def leer_bordes(texto):
    """«0,16,32,…» (caso.env) → [0.0, 16.0, 32.0, …]: n + 1 bordes = n bins, crecientes."""
    b = [float(v) for v in str(texto).split(",") if v.strip()]
    if len(b) < 3 or any(b[i] >= b[i + 1] for i in range(len(b) - 1)):
        raise ValueError("bordes «{}»: al menos 3 y crecientes".format(texto))
    return b


def bin_de(bordes, v):
    """El bin de v: [b0, b1) → 0 … [b(n−1), bn] → n − 1; lo de afuera, al bin de la orilla."""
    i = bisect.bisect_right(bordes, float(v)) - 1
    return min(max(i, 0), len(bordes) - 2)


class Histograma(object):
    """Cuentas acumuladas en bins fijos."""

    def __init__(self, bordes, cuentas=None):
        self.bordes = list(bordes)
        self.cuentas = list(cuentas) if cuentas is not None else [0] * (len(self.bordes) - 1)

    def sumar(self, v):
        self.cuentas[bin_de(self.bordes, v)] += 1

    def n(self):
        return sum(self.cuentas)


def histograma(valores, bordes):
    """Las cuentas de una lista de valores en los bins de `bordes`."""
    h = Histograma(bordes)
    for v in valores:
        h.sumar(v)
    return h.cuentas
