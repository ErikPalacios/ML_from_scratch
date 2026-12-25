# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2"]
# ///
"""Estudio de repetibilidad y reproducibilidad (gauge R&R): ¿cuánto de la variación es de la máquina y cuánto del medidor?

5 niveles de vibración × 3 montajes (quitar y volver a poner la cámara) × 3 repeticiones, con análisis de varianza.
"""
import copy
import tomllib
from pathlib import Path

import numpy as np

import maquina as mq
from borde import desplazamiento
from diagnostico import diagnosticar
from sensor_sim import CamaraSimulada

SEG = 1.0


def medir(cfg, gramos, montaje, semilla):
    """Cada montaje deja la cámara a otra distancia: el aumento real cambia ±1 % y config.toml no se entera."""
    real = copy.deepcopy(cfg)
    real["optica"]["um_por_px"] *= montaje
    e = mq.Estado(desbalance_g=gramos)
    ev = CamaraSimulada(real, e, semilla=semilla).capturar(SEG, t0_s=semilla * 0.013)
    ev.t -= int(semilla * 13_000)
    return diagnosticar(desplazamiento(ev, cfg, 0, SEG)["y"], e.rpm, cfg).v_rms


# region grr
def grr(X):
    """X[parte, montaje, repetición] → (repetibilidad, reproducibilidad, parte) como desviaciones estándar."""
    p, o, r = X.shape
    m = X.mean()
    mp, mo, mpo = X.mean((1, 2)), X.mean((0, 2)), X.mean(2)
    ms_p = o * r * ((mp - m) ** 2).sum() / (p - 1)
    ms_o = p * r * ((mo - m) ** 2).sum() / (o - 1)
    ms_po = r * ((mpo - mp[:, None] - mo[None] + m) ** 2).sum() / ((p - 1) * (o - 1))
    ms_e = ((X - mpo[..., None]) ** 2).sum() / (p * o * (r - 1))
    v_po = max(0, (ms_po - ms_e) / r)
    v_o = max(0, (ms_o - ms_po) / (p * r))
    v_p = max(0, (ms_p - ms_po) / (o * r))
    return np.sqrt([ms_e, v_o + v_po, v_p])
# endregion


if __name__ == "__main__":
    cfg = tomllib.loads(Path(__file__).with_name("config.toml").read_text())
    gramos, montajes = (15, 30, 45, 60, 80), (0.99, 1.0, 1.01)
    X = np.array([[[medir(cfg, g, m, 100 * i + 10 * j + k + 1) for k in range(3)] for j, m in enumerate(montajes)] for i, g in enumerate(gramos)])
    print("nivel    " + "".join(f"{f'montaje {j + 1}':>22}" for j in range(3)) + "   (mm/s, tres repeticiones)")
    for g, fila in zip(gramos, X):
        print(f"{g:3} g    " + "".join(f"{'  '.join(f'{v:.2f}' for v in c):>22}" for c in fila))
    rep, repro, parte = grr(X)
    medidor = np.hypot(rep, repro); total = np.hypot(medidor, parte)
    print(f"\nrepetibilidad {rep:.3f} mm/s · reproducibilidad {repro:.3f} mm/s · entre niveles {parte:.3f} mm/s")
    print(f"%GRR = {medidor / total:.1%} de la variación total · categorías distintas = {int(1.41 * parte / medidor)}")
    print("aceptado (menos de 10 %)" if medidor / total < 0.10 else "condicional (10 a 30 %)" if medidor / total < 0.30 else "no sirve (más de 30 %)")
