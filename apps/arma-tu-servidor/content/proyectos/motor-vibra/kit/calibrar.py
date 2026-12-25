# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2"]
# ///
"""Calibración en sitio: la misma etiqueta pegada a una mesa vibratoria, frente a la cámara ya montada en su poste.

Se prueban varias amplitudes y se ajusta: real = ganancia · medido · (1 + pérdida / (medido + codo)).
El resultado se copia a [calibracion] en config.toml. Aquí la mesa la hace el simulador.
"""
import math
import tomllib
from pathlib import Path

import numpy as np

import maquina as mq
from borde import desplazamiento
from diagnostico import espectro
from sensor_sim import CamaraSimulada

SEG = 1.0


def medir_um(cfg, estado):
    ev = CamaraSimulada(cfg, estado).capturar(SEG)
    f, v = espectro(desplazamiento(ev, cfg, 0, SEG)["y"], 4000, cfg["medicion"]["banda_hz"])
    um = np.divide(v * 1e3 * math.sqrt(2), 2 * np.pi * f, out=np.zeros_like(v), where=v > 0)
    return math.sqrt((um**2).sum() / 1.5)


# region ajuste
def ajustar(real, medido):
    """Mínimos cuadrados en error relativo, probando codos: dos incógnitas lineales por cada codo."""
    mejor = None
    for codo in np.arange(0.5, 40, 0.5):
        A = np.c_[medido, medido / (medido + codo)] / real[:, None]
        (g, gp), *_ = np.linalg.lstsq(A, np.ones(len(real)), rcond=None)
        err = np.abs(A @ (g, gp) - 1).max()
        if g > 0 and (mejor is None or err < mejor[0]):
            mejor = (err, g, gp / g, codo)
    return mejor
# endregion


if __name__ == "__main__":
    cfg = tomllib.loads(Path(__file__).with_name("config.toml").read_text())
    cfg["calibracion"] = {"ganancia": 1.0, "perdida_um": 0.0, "codo_um": 1.0}
    micras, medidas = [], []
    for g in (8, 12, 20, 35, 60, 100, 130):                          # solo desbalance: una onda pura de amplitud conocida
        e = mq.Estado(desbalance_g=g, desalineacion_mm=0)
        micras.append(mq.componentes(e)[0][1]); medidas.append(medir_um(cfg, e))
    micras, medidas = np.array(micras), np.array(medidas)
    err, g, p, codo = ajustar(micras, medidas)
    print("mesa (µm)  sin corregir  corregido  error")
    for r, m in zip(micras, medidas):
        c = g * m * (1 + p / (m + codo))
        print(f"{r:8.1f} {m:12.1f} {c:11.1f}  {c / r - 1:+6.1%}")
    print(f"\n[calibracion]\nganancia = {g:.3f}\nperdida_um = {p:.2f}\ncodo_um = {codo:.2f}\n# peor error del ajuste: {err:.1%}")
