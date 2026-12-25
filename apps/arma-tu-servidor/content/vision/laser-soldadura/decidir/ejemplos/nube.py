# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0"]
# ///
"""Leer entre puntos, y saber qué tan lejos está el más cercano. Así nube() no inventa lo que nadie vio."""
import numpy as np

y = np.array([0.0, 1.0, 2.0, 6.0, 7.0])    # entre 2 y 6 no hay nada
z = np.array([5.0, 5.0, 5.0, 9.0, 9.0])
donde = np.array([1.5, 4.0, 6.2])

leido = np.interp(donde, y, z)
print("interp dice:       ", leido, " <- el 7 del centro es inventado")

d = np.searchsorted(y, donde)              # el lugar donde entraría cada uno
izq, der = donde - y[d - 1], y[d] - donde
cercano = np.minimum(izq, der)
print("el más cercano a:  ", cercano.round(2))

leido[cercano > 1.0] = np.nan              # más lejos que eso, no se vio
print("sin inventar:      ", leido)
