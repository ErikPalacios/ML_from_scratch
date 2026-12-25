"""Separar las piezas en la nube: cada grupo de pixeles debe ser una sola pieza, o un pedazo de ella."""
import warnings

import numpy as np
from scipy import ndimage

from pieza import CAJA, CFG, dentro_de_caja


# region separar
def separar(nube):
    """Etiqueta los pixeles de cada pieza: se corta donde hay un salto de altura o un valle entre dos cilindros."""
    z = nube[..., 2]
    util = np.isfinite(z) & dentro_de_caja(nube, 4) & (z > CAJA["piso_z"] + 5)
    lisa = np.where(util, z, np.nan)
    pila = np.stack([np.roll(np.roll(lisa, i, 0), j, 1) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)     # donde los nueve son NaN, NaN está bien
        lisa = np.nanmedian(pila, axis=0)                   # quita puntos sueltos sin redondear las orillas
    corte = ~util
    for eje in (0, 1):
        for s in (2, 4):                                    # a dos distancias: valles angostos y anchos
            a, b = np.roll(lisa, s, eje), np.roll(lisa, -s, eje)
            valle = (a + b) / 2 - lisa                      # positivo: el pixel está más bajo que sus dos lados
            corte |= valle > 0.55 * s
        salto = np.abs(lisa - np.roll(lisa, 1, eje))
        corte |= salto > 4.0
        corte |= np.roll(salto > 4.0, -1, eje)
    etiquetas, n = ndimage.label(~corte & np.isfinite(lisa))
    tam = np.bincount(etiquetas.ravel(), minlength=n + 1)
    return etiquetas, [i for i in range(1, n + 1) if tam[i] >= CFG["decision"]["min_puntos"]]
# endregion


# region revolver
def por_donde_revolver(nube):
    """Dónde entra la garra cerrada cuando nada se deja agarrar: por la orilla más baja y rozando la cima de la pila.

    Devuelve x, y, z en milímetros. De ahí el robot barre hacia el centro. No hay control de fuerza: por eso
    se calcula la altura con la foto, en vez de bajar siempre a la misma y clavarse en una caja llena.
    """
    (cx, cy), (lx, ly, _), piso = CAJA["centro"], CAJA["interior"], CAJA["piso_z"]
    q = nube[np.isfinite(nube[..., 2]) & dentro_de_caja(nube, 4)]
    q = q[q[:, 2] < piso + CAJA["interior"][2]]                  # más arriba del borde no hay piezas: es un rebote
    alto = np.percentile(q[:, 2], 98) if len(q) else piso
    orillas = [(cx + i * (lx / 2 - 55), cy + j * (ly / 2 - 55)) for i in (-1, -.5, 0, .5, 1) for j in (-1, -.5, 0, .5, 1) if max(abs(i), abs(j)) == 1]

    def cima(x, y):
        cerca = q[np.hypot(q[:, 0] - x, q[:, 1] - y) < 40]
        return np.percentile(cerca[:, 2], 95) if len(cerca) > 30 else alto      # si no se ve, se supone lleno

    x, y = min(orillas, key=lambda o: cima(*o))
    return x, y, max(alto - 12, cima(x, y) + 3, piso + 17)
# endregion
