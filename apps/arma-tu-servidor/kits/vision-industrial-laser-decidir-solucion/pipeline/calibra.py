# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0"]
# ///
"""Calibración: un peine de dientes de medida conocida enseña a pasar de píxeles a milímetros.

    uv run calibra.py            # simula las tres tomas, calcula la matriz y la comprueba con superficies conocidas
"""
import json

import numpy as np

import pico
from geometria import AQUI, leer_config
from sensor_sim import CamaraSim

PASO, ALTO, DIENTES = 8.0, 4.0, 7        # mm: cada diente mide 8 de ancho y 4 de alto, rectificado
SALIDA = AQUI / "datos_generados" / "calibracion.json"


def peine(y, base):
    """La altura del peine: cimas en y = 0, ±8, ±16…, valles a la mitad."""
    return base + ALTO * (1 - np.abs((y + PASO / 2) % PASO - PASO / 2) / (PASO / 2)) * (np.abs(y) < DIENTES * PASO / 2)


# region vertices
def vertices(fila):
    """Las esquinas del peine en píxeles. Cada flanco es una recta de cientos de puntos: cruzar dos rectas da la
    esquina con mucha más finura que buscar el punto más alto."""
    col = np.arange(len(fila))
    ok = np.isfinite(fila)
    suave = np.convolve(np.interp(col, col[ok], fila[ok]), np.ones(15) / 15, "same")
    sube = np.sign(np.gradient(np.convolve(suave, np.ones(25) / 25, "same")))
    cortes = np.flatnonzero(np.diff(sube) != 0)
    cortes = cortes[np.r_[True, np.diff(cortes) > 40]]
    rectas = []
    for a, b in zip(cortes[:-1], cortes[1:]):
        u = np.arange(a + 14, b - 14)                       # lejos de las puntas, que vienen redondeadas
        u = u[np.isfinite(fila[u])]
        rectas.append(np.polyfit(u, fila[u], 1) if len(u) > 30 else None)
    salen = []
    for r1, r2 in zip(rectas[:-1], rectas[1:]):
        if r1 is not None and r2 is not None and r1[0] * r2[0] < 0:
            x = (r2[1] - r1[1]) / (r1[0] - r2[0])
            salen.append((x, np.polyval(r1, x), r1[0] < 0))  # fila que baja = altura que sube: es una cima
    return salen[1:-1]                                      # las dos de la orilla tocan el borde del peine
# endregion


# region homografia
def homografia(px, mm):
    """La matriz de 3 × 3 que lleva (columna, fila) a (y, z). Vale para todo el plano del láser, con todo y perspectiva."""
    def centrar(p):
        m, e = p.mean(0), p.std()
        return np.array([[1 / e, 0, -m[0] / e], [0, 1 / e, -m[1] / e], [0, 0, 1]])
    ta, tb = centrar(px), centrar(mm)
    a = np.c_[px, np.ones(len(px))] @ ta.T
    b = np.c_[mm, np.ones(len(mm))] @ tb.T
    ceros = np.zeros_like(a)
    m = np.r_[np.c_[a, ceros, -b[:, :1] * a], np.c_[ceros, a, -b[:, 1:2] * a]]
    h = np.linalg.svd(m)[2][-1].reshape(3, 3)
    h = np.linalg.inv(tb) @ h @ ta
    return h / h[2, 2]


def a_mm(h, col, fila):
    d = h[2, 0] * col + h[2, 1] * fila + h[2, 2]
    return (h[0, 0] * col + h[0, 1] * fila + h[0, 2]) / d, (h[1, 0] * col + h[1, 1] * fila + h[1, 2]) / d
# endregion


def tomar(cam, z, n=60):
    """Promedia n perfiles moviendo un poco el patrón entre tomas: así el moteado se cancela."""
    rho, libre = np.full(len(cam.y), 0.35), np.zeros(len(cam.y), bool)
    return np.nanmean([pico.extraer(cam.cuadro(z, rho, libre))[0] for _ in range(n)], axis=0)


def calibrar(cam, perfil=None, bases=(-2.0, 0.0, 2.0)):
    """`perfil(base)` da la línea sobre el peine, en píxeles. Los valles quedan 2 mm bajo la cara de la placa cuando el
    peine va directo en la banda; con un bloque de 2 mm y con uno de 4 suben lo mismo."""
    perfil, px, mm = perfil or (lambda base: tomar(cam, peine(cam.y, base))), [], []
    for base in bases:
        fila = perfil(base)
        for x, f, cima in vertices(fila):
            y = (x - (len(fila) - 1) / 2) * cam.o.px        # posición aproximada: basta para saber cuál diente es
            if abs(y) > (DIENTES - 1.5) * PASO / 2:         # más allá del peine, una esquina es ruido o es su orilla
                continue
            y = round(y / PASO) * PASO if cima else (np.floor(y / PASO) + 0.5) * PASO
            px.append((x, f))
            mm.append((y, base + ALTO if cima else base))
    px, mm = np.array(px), np.array(mm)
    h = homografia(px, mm)
    y, z = a_mm(h, px[:, 0], px[:, 1])
    return h, len(px), float(np.sqrt(np.mean((y - mm[:, 0]) ** 2))), float(np.sqrt(np.mean((z - mm[:, 1]) ** 2)))


if __name__ == "__main__":
    cam = CamaraSim(leer_config(), semilla=7)
    h, n, ey, ez = calibrar(cam)
    print(f"esquinas usadas            {n}")
    print(f"error en las esquinas      {ey * 1000:.1f} µm a lo ancho, {ez * 1000:.1f} µm en altura")
    col = np.arange(len(cam.y))
    for altura in (-3.0, 0.0, 3.0):
        z = a_mm(h, col, tomar(cam, np.full(len(cam.y), altura)))[1]
        print(f"plano a {altura:+.0f} mm             mide {np.nanmean(z):+.4f} mm, y de lado a lado varía {(np.nanmax(z) - np.nanmin(z)) * 1000:.0f} µm")
    SALIDA.parent.mkdir(exist_ok=True)
    SALIDA.write_text(json.dumps({"h": h.tolist(), "error_z_um": round(ez * 1000, 2)}))
    print(f"guardada en                {SALIDA.relative_to(AQUI)}")
