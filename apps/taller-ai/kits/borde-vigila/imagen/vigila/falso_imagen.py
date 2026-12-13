#!/usr/bin/env python3
"""Imágenes FALSAS para probar el gancho en la Mac (sin cámara: la banda sintética de la estación 6 no da cuadros). Python 3.6.

Lo que se prueba con ellas es la TUBERÍA (medir → histograma → registro → buffer → Mac → Prometheus → alerta), nunca lo que ve
una cámara de verdad: eso solo lo dice la Jetson.

Cada tensor falso tiene la forma del de verdad (3 × 224 × 224, normalizado como la estación 4) y un brillo y una nitidez
que se eligen: un gris de fondo más una textura (ruido suavizado, fijo) cuya amplitud da la varianza del laplaciano que se
quiere. Las tres canales iguales: el gris medido es el que se construyó.

Escenas (DOJO_VIGIA_ESCENA, o el archivo <DOJO_VIGIA_RAIZ>/escena, que se relee cada 2 s para cambiarla sin reiniciar):
  normal     brillo ≈ N(110, 16) y nitidez ≈ N(2.55, 0.28): lo que midió medidas.py en 171 fotos de entrenamiento de la
             estación 4 (1 de cada 10; mediana 110.8 y 2.59) en la Mac donde se escribió el kit.
  oscura     la luz de la banda bajó: brillo × 0.45 y la nitidez baja 0.35 (menos contraste).
  borrosa    la cámara sucia o movida: nitidez − 0.9, el mismo brillo.
  brillante  sol directo: brillo + 60.
Deterministas: el tensor k de una escena es siempre el mismo (una semilla por k).

Escrito para Python 3.6 y numpy 1.13.3.
"""
import math
import os
import time

import numpy as np

MEDIA = np.array([0.485, 0.456, 0.406], dtype=np.float32)
DESV = np.array([0.229, 0.224, 0.225], dtype=np.float32)
ESCENAS = {"normal": (1.0, 0.0, 0.0), "oscura": (0.45, 0.0, -0.35), "borrosa": (1.0, 0.0, -0.9), "brillante": (1.0, 60.0, 0.0)}
LADO = 224
BANCO = 48


def _textura(semilla):
    """Ruido suavizado (media 0) y la varianza de su laplaciano con amplitud 1."""
    r = np.random.RandomState(semilla)
    t = r.standard_normal((LADO + 4, LADO + 4)).astype(np.float32)
    for _ in range(2):                                    # caja 3 × 3 dos veces, con sumas: barato en numpy 1.13
        t = (t[:-2, :-2] + t[:-2, 1:-1] + t[:-2, 2:] + t[1:-1, :-2] + t[1:-1, 1:-1] + t[1:-1, 2:] + t[2:, :-2] + t[2:, 1:-1] + t[2:, 2:]) / 9.0
    t = t - t.mean()
    lap = t[:-2, 1:-1] + t[2:, 1:-1] + t[1:-1, :-2] + t[1:-1, 2:] - 4.0 * t[1:-1, 1:-1]
    return t, float(lap.var())


def tensor(brillo, nitidez, semilla):
    """Un tensor normalizado (3, 224, 224) con ese brillo (0–255) y esa nitidez (log10(1 + var del laplaciano))."""
    t, lv = _textura(semilla)
    amp = math.sqrt(max(10.0 ** nitidez - 1.0, 0.0) / max(lv, 1e-12))
    g = np.clip(brillo + amp * t, 0.0, 255.0) / 255.0
    x = np.empty((3, LADO, LADO), dtype=np.float32)
    for c in range(3):
        x[c] = (g - MEDIA[c]) / DESV[c]
    return x


class Fuente(object):
    """Los tensores falsos de la banda, por escena; la escena se puede cambiar en caliente con un archivo."""

    def __init__(self, raiz=None, escena=None):
        self.raiz = raiz if raiz is not None else os.environ.get("DOJO_VIGIA_RAIZ", "")
        self.fija = escena or os.environ.get("DOJO_VIGIA_ESCENA") or None
        self.escena = self.fija or "normal"
        self.leida = 0.0
        self.cache = {}

    def actual(self):
        if self.fija:
            return self.fija
        if time.time() - self.leida > 2.0:
            self.leida = time.time()
            try:
                with open(os.path.join(self.raiz or "/", "escena")) as f:
                    e = f.read().strip()
                self.escena = e if e in ESCENAS else "normal"
            except OSError:
                self.escena = "normal"
        return self.escena

    def tensor(self, k):
        escena = self.actual()
        llave = (escena, k % BANCO)
        if llave not in self.cache:
            r = np.random.RandomState(1000 + k % BANCO)
            fb, sb, sn = ESCENAS[escena]
            b = float(np.clip(r.normal(110.0, 16.0) * fb + sb, 5.0, 250.0))
            n = float(max(r.normal(2.55, 0.28) + sn, 0.3))
            self.cache[llave] = tensor(b, n, 7 + k % BANCO)
        return self.cache[llave]
