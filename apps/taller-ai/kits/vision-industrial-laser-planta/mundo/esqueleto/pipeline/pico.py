# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0"]
# ///
"""De imagen a perfil: en cada columna, la fila exacta donde pega el láser, con fracciones de píxel."""
import sys
import time

import numpy as np

VENTANA = 3            # 3 a cada lado del máximo: 7 píxeles
UMBRAL = 14            # menos que esto no es línea, es ruido
LEJOS = 7              # a más de estas filas del máximo ya no es la orilla de la misma línea: es otra
PARTE = 0.25           # y cuenta si llega a esta parte del brillo del máximo
_K = np.arange(-VENTANA, VENTANA + 1)


# region pico
def extraer(img):
    """Regresa (fila, brillo, dudoso). fila es NaN donde no hay línea o donde hay dos y no se sabe cuál es la buena."""
    col = np.ascontiguousarray(img.T)                       # una columna de la imagen por renglón: así la memoria va seguida
    n, filas = col.shape
    i = np.arange(n)
    k = col.argmax(1)                                       # el píxel más brillante
    brillo = col[i, k]
    kk = k.clip(VENTANA, filas - 1 - VENTANA)[:, None] + _K
    w = col[i[:, None], kk].astype(np.float32) - 5          # se quita el fondo para que no jale el promedio
    np.maximum(w, 0, out=w)
    fila = (w * kk).sum(1) / np.maximum(w.sum(1), 1)        # centro de gravedad
    # ¿hay otra línea lejos de ésta, aunque brille menos? Alguna es un reflejo: esa columna no se usa
    col[i[:, None], (k[:, None] + np.arange(-LEJOS, LEJOS + 1)).clip(0, filas - 1)] = 0
    dudoso = col.max(1) > np.maximum(PARTE * brillo, UMBRAL)
    malo = (brillo < UMBRAL) | dudoso | (k < VENTANA) | (k > filas - 1 - VENTANA)
    fila[malo] = np.nan
    return fila, brillo, dudoso
# endregion


# region parabola
def parabola(img):
    """La otra receta clásica: pasa una parábola por el máximo y sus dos vecinos."""
    k = img.argmax(0).clip(1, img.shape[0] - 2)
    i = np.arange(img.shape[1])
    a, b, c = (img[k + d, i].astype(np.float32) for d in (-1, 0, 1))
    return k + (a - c) / np.where(a - 2 * b + c == 0, 1, 2 * (a - 2 * b + c))
# endregion


def comparar():
    """La misma rampa suave medida con las tres recetas, con el moteado apagado y prendido."""
    from geometria import leer_config
    from sensor_sim import CamaraSim
    cam = CamaraSim(leer_config())
    z = np.linspace(-0.5, 0.5, 1440)
    real = cam.o.a_pixel(cam.y, z)[1]
    um = cam.o.fila_mm * 1000
    print("error típico de altura, en µm      sin moteado   con moteado")
    limpio = np.exp(-(((np.arange(160)[:, None] - real) / cam.o.sigma) ** 2) / 2) * 150
    fotos = [cam.cuadro(z, np.full(1440, 0.35), np.zeros(1440, bool)) for _ in range(40)]
    for nombre, f in (("píxel más brillante", lambda im: im.argmax(0)), ("parábola", parabola), ("centro de gravedad", lambda im: extraer(im)[0])):
        rms = lambda im: float(np.sqrt(np.nanmean((f(im) - real) ** 2)) * um)
        print(f"  {nombre:<30}{rms(limpio.astype(np.uint8)):>10.1f}{np.mean([rms(im) for im in fotos]):>14.1f}")
    t = time.perf_counter()
    for _ in range(25):
        for im in fotos:
            extraer(im)
    ms = (time.perf_counter() - t) / 1000 * 1000
    print(f"extraer(): {ms:.2f} ms por perfil, {1000 / ms:.0f} perfiles por segundo en un núcleo", file=sys.stderr if "--callado" in sys.argv else sys.stdout)


if __name__ == "__main__":
    comparar()
