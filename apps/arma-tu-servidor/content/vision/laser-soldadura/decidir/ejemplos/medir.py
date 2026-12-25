# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14"]
# ///
"""El máximo, el percentil y la mediana móvil: resumir muchos perfiles sin que un punto falso mande."""
import numpy as np
from scipy import ndimage as ndi

alturas = np.r_[np.full(300, 1.5), 4.0]    # 300 perfiles buenos y uno falso
print("máximo:", alturas.max(), "  percentil 99:", np.percentile(alturas, 99))

zanja = np.zeros(60)
zanja[10] = 0.8                            # un punto falso
zanja[30:50] = 0.4                         # una mordida de verdad
limpia = ndi.median_filter(zanja, 11)      # cada lugar toma la mediana de 11 vecinos

print("la más honda, sin filtrar:", zanja.max())
print("la más honda, filtrada:   ", limpia.max())
