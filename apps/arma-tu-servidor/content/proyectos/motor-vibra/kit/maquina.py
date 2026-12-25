# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2"]
# ///
"""La máquina simulada: cuánto se mueve la tapa del rodamiento, en micras, en cada instante.

No es parte del sistema de producción: existe para saber la respuesta correcta y comparar.
Los valores con «supuesto» se miden en la máquina de verdad (golpe instrumentado, acelerómetro).
"""
import math
from dataclasses import dataclass

import numpy as np

MASA_KG = 200.0            # supuesto: masa que de verdad se mueve en ese modo
NATURAL_HZ = 40.0          # supuesto: frecuencia natural del motor sobre su base
AMORT = 0.06               # supuesto: amortiguamiento
RADIO_MM = 70.0            # radio de los tornillos del cople
EMPUJE_1X, EMPUJE_2X = 200.0, 500.0   # supuesto: N por cada mm de desalineación, a 1x y a 2x


@dataclass
class Estado:
    rpm: float = 1775.0
    desbalance_g: float = 10.0        # masa de más en el cople, a 70 mm del centro
    desalineacion_mm: float = 0.05
    balero: str = "sano"              # sano | exterior | interior
    parpadeo: float = 0.0             # modulación de la luz a 120 Hz (0.2 = ±20 %)


# region fuerzas
def respuesta(f_hz: float) -> float:
    """Micras de movimiento por cada newton que empuja a esa frecuencia (un grado de libertad)."""
    k = MASA_KG * (2 * math.pi * NATURAL_HZ) ** 2
    r = f_hz / NATURAL_HZ
    return 1e6 / (k * math.hypot(1 - r * r, 2 * AMORT * r))


def componentes(e: Estado, bolas=8, bola=20.638, paso=87.5):
    """[(frecuencia, micras de pico, fase)] del movimiento vertical de la tapa."""
    fr = e.rpm / 60
    w = 2 * math.pi * fr
    f_des = e.desbalance_g * 1e-3 * RADIO_MM * 1e-3 * w * w          # F = m · r · ω²
    c = [
        (fr, f_des * respuesta(fr), 0.0),
        (fr, e.desalineacion_mm * EMPUJE_1X * respuesta(fr), math.pi / 2),
        (2 * fr, e.desalineacion_mm * EMPUJE_2X * respuesta(2 * fr), 0.7),
    ]
    bpfo = bolas / 2 * fr * (1 - bola / paso)
    bpfi = bolas / 2 * fr * (1 + bola / paso)
    if e.balero == "exterior":                                       # daño avanzado, supuesto
        c += [(bpfo, 3.0, 0.3), (2 * bpfo, 0.9, 1.1)]
    if e.balero == "interior":                                       # entra y sale de la carga: ± 1x
        c += [(bpfi, 2.0, 0.3), (bpfi - fr, 0.8, 0.0), (bpfi + fr, 0.8, 2.0)]
    return c
# endregion


def movimiento(e: Estado, t: np.ndarray):
    """(y, x) en micras: vertical, y a lo largo del eje. A lo largo se mueve la mitad (supuesto)."""
    y = sum(a * np.sin(2 * np.pi * f * t + p) for f, a, p in componentes(e))
    x = sum(0.5 * a * np.sin(2 * np.pi * f * t + p + 0.9) for f, a, p in componentes(e))
    return y, x


def temblor_camara(t: np.ndarray):
    """El poste de la cámara también se mueve: el edificio lo mece despacio. Micras (y, x)."""
    return 9.0 * np.sin(2 * np.pi * 12.5 * t + 0.4), 5.0 * np.sin(2 * np.pi * 17.0 * t)


def velocidad_real(e: Estado) -> float:
    """mm/s eficaces entre 10 y 1,000 Hz: la respuesta correcta."""
    junta: dict[float, complex] = {}
    for f, a, p in componentes(e):
        junta[round(f, 6)] = junta.get(round(f, 6), 0) + a * np.exp(1j * p)
    return math.sqrt(sum((2 * math.pi * f * abs(z) * 1e-3) ** 2 / 2 for f, z in junta.items() if 10 <= f <= 1000))


if __name__ == "__main__":
    for nombre, e in {"sana": Estado(), "desbalance 80 g": Estado(desbalance_g=80), "desalineada 0.4 mm": Estado(desalineacion_mm=0.4),
                      "pista exterior": Estado(balero="exterior"), "a 2,400 rpm (resonancia)": Estado(rpm=2400)}.items():
        print(f"{nombre:26} {velocidad_real(e):6.2f} mm/s  " + "  ".join(f"{f:.1f} Hz: {a:.1f} µm" for f, a, _ in componentes(e)))
