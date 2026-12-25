# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0"]
# ///
"""La mediana, recorrer un lado y el primero que cumple: las tres piezas de enderezar() y orillas()."""
import numpy as np

zona = np.array([0.1, 0.1, 0.2, 5.0, np.nan])          # una gota de metal de 5 mm y un punto perdido
print("promedio:", round(np.nanmean(zona), 2), "  mediana:", round(np.nanmedian(zona), 2))

pos = np.array([-3, -2, -1, 0, 1, 2, 3])
izquierda = np.flatnonzero(pos * -1 > 0)[::-1]         # del centro hacia afuera
print("lugares del lado izquierdo:", izquierda, " posiciones:", pos[izquierda])

baja = np.array([9, 7, 4, 2, 1])
print("el primero menor que 5 está en el lugar", np.argmax(baja < 5))
