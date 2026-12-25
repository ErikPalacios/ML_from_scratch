# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0"]
# ///
"""Una recta ajustada a unos puntos, y dónde se cruza con otra. Son los dos huecos de vertices()."""
import numpy as np

x = np.array([0, 1, 2, 3])
r1 = np.polyfit(x, [1, 3, 5, 7], 1)        # (pendiente, ordenada), en ese orden
r2 = np.array([-1.0, 10.0])                # la recta −x + 10

print("recta 1:", r1.round(2))
print("en x = 3, la recta 1 vale", round(np.polyval(r1, 3), 2), "y la 2 vale", np.polyval(r2, 3))

cruce = (r2[1] - r1[1]) / (r1[0] - r2[0])  # igualar las dos y despejar x
print("se cruzan en x =", round(cruce, 2), " a la altura", round(np.polyval(r1, cruce), 2))
