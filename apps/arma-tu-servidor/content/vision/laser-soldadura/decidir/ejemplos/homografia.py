# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0"]
# ///
"""La recta que mejor le queda a unos puntos, con SVD. Es la misma idea de homografia(), con tres incógnitas."""
import numpy as np

# busco a, b, c para que a·x + b·y + c = 0 en todos los puntos
x = np.array([0.0, 1, 2, 3])
y = np.array([1.0, 3.1, 4.9, 7.0])         # casi y = 2x + 1

tabla = np.c_[x, y, np.ones(4)]            # un renglón por punto, tres incógnitas
partes = np.linalg.svd(tabla)              # regresa tres partes
a, b, c = partes[2][-1]                    # la última dirección de la tercera

print("la tabla:")
print(tabla)
print("pendiente:", round(-a / b, 2), " ordenada:", round(-c / b, 2))
print("lo que sobra en cada punto:", (tabla @ [a, b, c]).round(3))
