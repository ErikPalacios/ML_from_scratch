"""Piezas simuladas: dos placas de 6 mm unidas por un cordón, con los defectos que tú le pongas.

s = lo que llevas recorrido a lo largo de la pieza; y = a lo ancho; z = altura sobre la cara de la placa. Todo en mm.
"""
from dataclasses import dataclass, field

import numpy as np

ANCHO, ALTO = 10.0, 1.5          # el cordón nominal
FONDO, BOCA = 4.0, 8.0           # el bisel que queda abierto donde falta soldadura


@dataclass
class Pieza:
    nombre: str
    # ("socavado", s0, s1, prof, lado) ("poro", s, y, diam, prof) ("falta", s0, s1) ("hollín", s0, s1, y0, y1)
    defectos: list = field(default_factory=list)
    alabeo: float = 0.3                            # grados que se dobla cada placa por el calor
    alto: float = ALTO
    altura: float = 0.0                            # mm que la pieza quedó arriba o abajo de su lugar
    descentrada: float = 0.0
    largo: float = 300.0
    semilla: int = 1

    # region superficie
    def superficie(self, s, y):
        """Altura z de cada punto (s, y): la placa, el cordón encima y luego lo que le quitan los defectos."""
        s, y = s[:, None], y[None, :] - self.descentrada
        placa = np.tan(np.radians(self.alabeo)) * np.abs(y) + self.altura
        dentro = np.clip(1 - (2 * y / ANCHO) ** 2, 0, None)
        escamas = 0.06 * np.sin(2 * np.pi * (s - 0.04 * y**2) / 1.8)       # las ondas que deja cada gota
        cordon = (self.alto + escamas) * dentro
        for d in self.defectos:
            if d[0] == "falta":
                hay = ventana(s, d[1], d[2], 1.0)
                bisel = -FONDO * np.clip(1 - 2 * np.abs(y) / BOCA, 0, None)
                cordon = cordon * (1 - hay) + bisel * hay
            elif d[0] == "socavado":
                borde = d[4] * (ANCHO / 2 + 0.35)
                cordon = cordon - d[3] * ventana(s, d[1], d[2], 2.0) * np.exp(-(((y - borde) / 0.35) ** 2) / 2)
            elif d[0] == "poro":
                r = np.hypot(s - d[1], y - d[2]) / (d[3] / 2)
                cordon = cordon - d[4] * np.clip(1 - r**8, 0, 1)           # un pozo de paredes casi rectas
        return placa + cordon
    # endregion

    def reflectancia(self, s, y):
        """Cuánta luz regresa: acero gris, franja oscura junto al cordón y destellos en las escamas."""
        rng = np.random.default_rng(self.semilla)
        y0 = y[None, :] - self.descentrada
        rho = np.where(np.abs(y0) < ANCHO / 2, 0.34, np.where(np.abs(y0) < 9, 0.14, 0.30)) * np.ones((len(s), 1))
        brillo = np.sin(2 * np.pi * (s[:, None] - 0.04 * y0**2) / 1.8) > 0.985
        rho = np.where(brillo & (np.abs(y0) < 3), 1.3, rho)
        rho = (rho * rng.normal(1, 0.10, rho.shape)).clip(0.03, None)
        for d in self.defectos:
            if d[0] == "hollín":                                           # una mancha tan negra que la línea no se ve
                rho[(s >= d[1]) & (s <= d[2]), :] *= np.where((y0 > d[3]) & (y0 < d[4]), 0.02, 1)
        return rho


def ventana(s, s0, s1, rampa):
    """Vale 1 entre s0 y s1 y baja a 0 en los extremos, sin escalón."""
    return np.clip((s - s0) / rampa, 0, 1) * np.clip((s1 - s) / rampa, 0, 1)


# region sombra
def sombra(z, paso, angulo):
    """Dónde la cámara no ve la línea: algo más alto, del lado de la cámara, le tapa el punto.

    La cámara está banda abajo, así que tapa lo que acaba de pasar (s menor): un punto que ya avanzó d estorba si
    sobresale más de d / tan(ángulo).
    """
    tapa, sube = np.zeros(z.shape, bool), paso / np.tan(np.radians(angulo))
    for k in range(1, int((z.max() - z.min()) / sube) + 2):
        tapa[k:] |= z[:-k] - k * sube > z[k:]
    return tapa
# endregion


LOTE = [
    Pieza("buena", semilla=1),
    Pieza("con socavado", [("socavado", 90, 130, 0.75, 1)], alabeo=0.5, semilla=2),
    Pieza("con un poro", [("poro", 170, 0.8, 1.8, 1.4)], altura=0.4, semilla=3),
    Pieza("falta soldadura", [("falta", 200, 225)], descentrada=1.5, semilla=4),
    Pieza("socavado que sí pasa", [("socavado", 60, 100, 0.30, -1)], alto=1.8, semilla=5),
    Pieza("socavado bajo hollín", [("socavado", 150, 180, 0.90, 1), ("hollín", 148, 182, 4.5, 7.5)], semilla=7),
]
