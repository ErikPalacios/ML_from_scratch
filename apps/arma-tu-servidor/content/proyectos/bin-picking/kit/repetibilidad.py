# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "mujoco", "opencv-contrib-python-headless"]
# ///
"""Estudio de repetibilidad y reproducibilidad (gauge R&R) del sistema que mide dónde está la pieza.

Diez lugares de la pieza maestra, tres calibraciones mano-ojo hechas desde cero y tres fotos de cada uno. Se mide la
posición a lo largo del cierre de la garra, que es donde un error hace que el dedo le pegue a la pieza.
"""
import numpy as np

from escaner import Escaner
from mano_ojo import ensayo
from pieza import CAJA, GARRA, camara_en_base, marco_de_eje, pose
from pose import encontrar

LUGARES, CALIBRACIONES, FOTOS = 10, 3, 3


def lugares(azar):
    """La pieza maestra va en un nido de altura conocida, girada distinto en cada lugar."""
    (cx, cy), z = CAJA["centro"], CAJA["piso_z"] + 40
    for _ in range(LUGARES):
        a = azar.uniform(-0.6, 0.6)
        yield pose(marco_de_eje([np.cos(a), np.sin(a), 0]), [cx + azar.uniform(-90, 90), cy + azar.uniform(-190, 190), z])


# region anova
def grr(y):
    """y[lugar, calibración, foto] → desviaciones: equipo, calibración y total del sistema (análisis de varianza)."""
    p, o, r = y.shape
    media = y.mean()
    por_p, por_o, celda = y.mean((1, 2)), y.mean((0, 2)), y.mean(2)
    CM_o = p * r * ((por_o - media) ** 2).sum() / (o - 1)
    CM_po = r * ((celda - por_p[:, None] - por_o[None] + media) ** 2).sum() / ((p - 1) * (o - 1))
    CM_e = ((y - celda[..., None]) ** 2).sum() / (p * o * (r - 1))
    equipo = CM_e                                                        # misma pieza, misma calibración, otra foto
    cruce = max((CM_po - CM_e) / r, 0)                                   # la calibración falla distinto en cada lugar
    calibracion = max((CM_o - CM_po) / (p * r), 0) + cruce
    return np.sqrt(equipo), np.sqrt(calibracion), np.sqrt(equipo + calibracion)
# endregion


def medir(brillo=0.4):
    azar, T_real = np.random.default_rng(8), camara_en_base()
    creidas = [ensayo(15, True, semilla=20 + k)[0] for k in range(CALIBRACIONES)]
    y = np.full((LUGARES, CALIBRACIONES, FOTOS), np.nan)
    for i, T in enumerate(lugares(azar)):
        cierre = np.array([-T[1, 2], T[0, 2], 0]) / np.hypot(T[0, 2], T[1, 2])
        for k in range(FOTOS):
            nube = Escaner([T], brillo, T_real, semilla=1000 * i + k).captura()
            for j, X in enumerate(creidas):
                hs, _ = encontrar(nube, X)
                if hs:
                    y[i, j, k] = (hs[0].centro - T[:3, 3]) @ cierre      # contra la posición certificada del nido
    return y


if __name__ == "__main__":
    y = medir()
    print(f"{np.isfinite(y).sum()} de {y.size} mediciones con pose")
    tol = 2 * GARRA["holgura"]
    eq, cal, total = grr(y)
    print(f"equipo (repetir la foto)        {eq:.3f} mm")
    print(f"calibración (volver a calibrar) {cal:.3f} mm")
    print(f"sistema completo                {total:.3f} mm")
    print(f"sesgo promedio                  {y.mean():+.3f} mm")
    print(f"tolerancia ±{GARRA['holgura']:.0f} mm: 6 × {total:.3f} / {tol:.0f} = {100*6*total/tol:.1f} % -> {'pasa' if 6*total/tol < 0.1 else 'depende del caso' if 6*total/tol < 0.3 else 'no pasa'}")
