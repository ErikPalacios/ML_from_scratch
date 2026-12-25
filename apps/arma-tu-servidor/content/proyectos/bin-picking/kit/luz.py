# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy"]
# ///
"""Luz estructurada: los patrones que salen del proyector y cómo se convierten en distancia.

Una cámara 3D comercial hace esto adentro y te entrega la nube de puntos. Aquí está abierto para que se vea.
"""
import numpy as np

from pieza import CAM

COLUMNAS = CAM["columnas"]
PERIODO = 16          # columnas del proyector que mide una franja completa
PASOS = 8             # cuántas veces se corre la franja
CELDA = PERIODO // 2  # el código Gray llega hasta media franja: así se corrige solo en las orillas
BITS = int(np.log2(COLUMNAS // CELDA))


# region patrones
def gray(n):
    """De un número al siguiente solo cambia un bit: si una orilla cae a medio pixel, el error es de una celda y ya."""
    return n ^ (n >> 1)


def patrones():
    """La lista de patrones en orden: (nombre, función que da el brillo 0–1 en cada columna, periodo en columnas)."""
    lista = []
    for b in reversed(range(BITS)):
        bit = lambda u, b=b: (gray(np.clip(u, 0, COLUMNAS - 1).astype(int) // CELDA) >> b) & 1
        ancho = CELDA * 2 ** (b + 2)                                     # cuánto tarda en repetirse
        lista.append((f"gray{b}", lambda u, f=bit: f(u).astype(float), ancho))
        lista.append((f"gray{b} al revés", lambda u, f=bit: 1.0 - f(u), ancho))
    for k in range(PASOS):
        lista.append((f"franja {k}", lambda u, k=k: 0.5 + 0.5 * np.cos(2 * np.pi * (u / PERIODO - k / PASOS)), PERIODO))
    return lista
# endregion


# region decodificar
def decodificar(I, minimo=0.02):
    """De las fotos (una por patrón) a la columna del proyector que ve cada pixel. NaN donde no se puede saber."""
    gris = np.zeros(I.shape[1:], int)
    duda = np.zeros(I.shape[1:], bool)
    for i in range(BITS):
        a, b = I[2 * i], I[2 * i + 1]              # el patrón y su negativo: se comparan entre sí, no contra un umbral
        gris = (gris << 1) | (a > b)
        duda |= np.abs(a - b) < 0.12 * (a + b)     # casi iguales: llega luz de dos lugares o no llega nada
    celda = gris.copy()
    for corre in (1, 2, 4, 8):
        celda ^= celda >> corre                    # de Gray a número normal
    F = I[2 * BITS:]
    ang = 2 * np.pi * np.arange(PASOS) / PASOS
    c, s = np.tensordot(np.cos(ang), F, 1) * 2 / PASOS, np.tensordot(np.sin(ang), F, 1) * 2 / PASOS
    fase = np.mod(np.arctan2(s, c) / (2 * np.pi), 1.0) * PERIODO     # dónde cae adentro de su franja, con decimales
    franja = np.round(((celda + 0.5) * CELDA - fase) / PERIODO)      # en cuál franja, según el código Gray
    amplitud = np.hypot(c, s)
    u = franja * PERIODO + fase
    u[(amplitud < minimo) | duda] = np.nan
    return u, amplitud
# endregion


# region triangular
def triangular(u, rayos, proyector):
    """Cada columna del proyector es un plano de luz. El punto está donde el rayo del pixel corta ese plano."""
    origen, R, foco = proyector                                      # todo en el marco de la cámara
    x = (u - COLUMNAS / 2) / foco
    normal = R[:, 0] - x[..., None] * R[:, 2]                        # el plano de la columna u
    t = (normal @ origen) / np.einsum("...i,...i->...", normal, rayos)
    return rayos * t[..., None]
# endregion


def proyector():
    """El proyector visto desde la cámara: a una base de distancia sobre X y girado hacia el centro de la escena."""
    b = CAM["base"]
    a = -np.arctan2(b, CAM["altura"])
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    return np.array([b, 0.0, 0.0]), R, (COLUMNAS / 2) / np.tan(np.radians(CAM["fov_proyector"] / 2))


def columna(puntos, proy):
    """Al revés: en qué columna del proyector cae un punto (lo usa el simulador)."""
    origen, R, foco = proy
    q = (puntos - origen) @ R
    return q[..., 0] / q[..., 2] * foco + COLUMNAS / 2


if __name__ == "__main__":
    ps, z, b = patrones(), CAM["altura"], CAM["base"]
    mm_col = 2 * z * np.tan(np.radians(CAM["fov_proyector"] / 2)) / COLUMNAS
    print(f"{len(ps)} patrones: {BITS} de Gray con su negativo y {PASOS} franjas corridas")
    print(f"a {z:.0f} mm, una columna mide {mm_col:.2f} mm y una franja {mm_col*PERIODO:.1f} mm")
    print(f"una franja completa de error son {z*mm_col*PERIODO/b:.0f} mm de altura")
    print(f"una centésima de franja, {z*mm_col*PERIODO/b/100:.1f} mm")
    u = np.linspace(5, COLUMNAS - 5, 4001)[None]
    I = np.stack([0.4 * f(u) + 0.05 for _, f, _ in ps])
    v, _ = decodificar(I + np.random.default_rng(0).normal(0, 0.002, I.shape))
    print(f"prueba sin escena: error típico {np.nanstd(v-u):.4f} columnas, peor {np.nanmax(np.abs(v-u)):.3f}")
