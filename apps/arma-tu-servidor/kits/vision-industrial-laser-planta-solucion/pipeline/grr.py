# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14"]
# ///
"""R&R: ¿cuánto de lo que cambia es la pieza y cuánto es el medidor? 10 piezas × 3 montajes × 3 pasadas.

Aquí no hay manos que midan distinto. Lo que cambia es cómo cae la pieza en la banda: eso hace de «operador».
"""
import numpy as np

import pico
from calibra import calibrar
from geometria import leer_config
from mide import medir
from norma import limites
from pieza import Pieza
from sensor_sim import CamaraSim

PIEZAS, MONTAJES, PASADAS, LARGO = 10, 3, 3, 30.0


# region anova
def rr(x):
    """x[pieza, montaje, pasada] → (repetibilidad, reproducibilidad, pieza) como desviaciones, por ANOVA cruzado."""
    p, o, n = x.shape
    g = x.mean()
    mp = o * n * ((x.mean((1, 2)) - g) ** 2).sum() / (p - 1)
    mo = p * n * ((x.mean((0, 2)) - g) ** 2).sum() / (o - 1)
    celda = x.mean(2)
    mi = n * ((celda - x.mean((1, 2))[:, None] - x.mean((0, 2))[None] + g) ** 2).sum() / ((p - 1) * (o - 1))
    me = ((x - celda[..., None]) ** 2).sum() / (p * o * (n - 1))
    inter = max((mi - me) / n, 0)
    return np.sqrt(me), np.sqrt(max((mo - mi) / (p * n), 0) + inter), np.sqrt(max((mp - mi) / (o * n), 0))
# endregion


if __name__ == "__main__":
    cfg = leer_config()
    cam = CamaraSim(cfg, semilla=21)
    h = calibrar(cam)[0]
    rng = np.random.default_rng(5)
    x = {k: np.zeros((PIEZAS, MONTAJES, PASADAS)) for k in ("alto", "ancho", "socavado")}
    montajes = [dict(altura=rng.uniform(-0.8, 0.8), descentrada=rng.uniform(-1.5, 1.5)) for _ in range(MONTAJES)]     # los mismos tres para todas
    for i in range(PIEZAS):
        defecto = [("socavado", 5, 25, 0.10 + 0.06 * i, 1)]
        alto, alabeo = rng.uniform(1.0, 2.3), rng.uniform(0.1, 0.6)
        for j, pose in enumerate(montajes):
            for k in range(PASADAS):
                p = Pieza("", defecto, alabeo, alto, largo=LARGO, semilla=100 * i + 10 * j + k, **pose)
                m = medir(np.array([pico.extraer(c)[0] for c in cam.pasar(p)]), h, 0.1)[0]
                for v in x:
                    x[v][i, j, k] = getattr(m, v)
    lim = limites(cfg["calidad"]["nivel"], cfg["pieza"]["espesor"], 10.0) | {"ancho": 4.0}   # ancho: 10 ± 2 mm, del plano
    print(f"{PIEZAS} piezas × {MONTAJES} montajes × {PASADAS} pasadas (simuladas)\n")
    print(f"{'':<10}{'repite':>10}{'montaje':>10}{'R&R':>10}{'tolerancia':>12}{'% tol.':>8}{'ndc':>6}")
    for v, datos in x.items():
        e, o, p = rr(datos)
        t = float(np.hypot(e, o))
        pct, ndc = 6 * t / lim[v] * 100, int(1.41 * p / t)
        print(f"{v:<10}{e * 1000:>7.1f} µm{o * 1000:>7.1f} µm{t * 1000:>7.1f} µm{lim[v]:>9.2f} mm{pct:>7.1f}%{ndc if v != 'ancho' else '—':>6}")
    print("\n% tol. = 6 × R&R / tolerancia. El ancho no lleva ndc: las diez piezas se hicieron del mismo ancho.")
