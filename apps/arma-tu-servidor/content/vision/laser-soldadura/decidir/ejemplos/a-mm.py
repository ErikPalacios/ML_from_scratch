# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0"]
# ///
"""Lo mismo que a_mm, con una sola medida: una regla vista de lado. Son tres números en vez de nueve."""
import numpy as np

a, b, c = 0.10, -5.0, 0.002
col = np.array([50.0, 100.0, np.nan])      # la tercera columna no vio la línea

divisor = c * col + 1                      # crece con la columna: ahí está la perspectiva
con_divisor = (a * col + b) / divisor
sin_divisor = a * col + b

print("divisor:      ", divisor)
print("con divisor:  ", con_divisor.round(2))
print("sin dividir:  ", sin_divisor.round(2), " <- la segunda se pasa")
