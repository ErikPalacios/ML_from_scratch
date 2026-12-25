# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14"]
# ///
"""Contar islas en una tabla de sí y no: lo que hace buscar_poros() con los hoyos del cordón."""
import numpy as np
from scipy import ndimage as ndi

t = np.zeros((6, 9), bool)
t[1:4, 1:4] = True                         # una isla de 3 × 3
t[2:5, 5:9] = True                         # otra de 3 × 4
t[0, 6] = True                             # un punto suelto

print("antes:")
print(t.astype(int))

t = ndi.binary_opening(t, np.ones((3, 3)))  # el punto suelto se va
marcas, cuantas = ndi.label(t)
print("después, con cada isla numerada:")
print(marcas)

for n, (filas, cols) in enumerate(ndi.find_objects(marcas), 1):
    print(f"isla {n}: {filas.stop - filas.start} filas × {cols.stop - cols.start} columnas")
