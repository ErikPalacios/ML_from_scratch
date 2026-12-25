# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "opencv-contrib-python-headless"]
# ///
"""La prueba del toque: la cámara mide nueve puntos del tablero y el robot va a ponerse encima de cada uno.

Se pone una placa sobre la caja y encima el tablero, acostado. Se toma una foto y este archivo escribe un programa
para el robot. Con una punta en lugar de los dedos se ve a simple vista cuánto se equivoca la calibración.
NO lo hemos corrido con un robot.

    uv run toque.py foto.png lente.json calibracion.json      deja toque.script, que se pasa a la tableta por USB
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

from mano_ojo import CUADRO, N, ver_tablero
from pieza import aplicar, de_rotvec, pose

CRUCES = np.array([[i * CUADRO, j * CUADRO, 0.0] for j in (1, 3, N - 1) for i in (1, 3, N - 1)])     # donde se juntan los cuadros


# region toque
def puntos(img, K, dist, T_base_cam):
    """Los nueve cruces del tablero, como los ve la cámara y ya traducidos a la base del robot."""
    T = ver_tablero(img, K, dist)
    if T is None:
        raise SystemExit("el tablero no se ve casi completo en la foto")
    return aplicar(T_base_cam, aplicar(T, CRUCES))


def programa(ps, aire=5.0, largo=300.0):
    """Despacio, de un punto a otro, y en cada uno se detiene hasta que alguien mida. La punta mide lo mismo que la garra."""
    lineas = ["def toque():", f"  set_tcp(p[0, 0, {largo / 1000:.3f}, 0, 0, 0])"]
    for k, (x, y, z) in enumerate(ps / 1000, 1):
        for alto, v in ((0.100, 0.10), (aire / 1000, 0.02)):
            lineas.append(f"  movel(p[{x:.5f}, {y:.5f}, {z + alto:.5f}, 3.1416, 0, 0], a=0.3, v={v:.2f})")
        lineas.append(f'  popup("Punto {k} de {len(ps)}: mide que tan lejos quedo del cruce", title="Toque", blocking=True)')
        lineas.append(f"  movel(p[{x:.5f}, {y:.5f}, {z + 0.1:.5f}, 3.1416, 0, 0], a=0.3, v=0.10)")
    return "\n".join([*lineas, "end", ""])
# endregion


if __name__ == "__main__":
    foto, lente, c = sys.argv[1], json.loads(Path(sys.argv[2]).read_text()), json.loads(Path(sys.argv[3]).read_text())
    ps = puntos(cv2.imread(foto, cv2.IMREAD_GRAYSCALE), np.array(lente["K"]), np.array(lente["dist"]), pose(de_rotvec(c["rotvec"]), c["mm"]))
    Path("toque.script").write_text(programa(ps))
    print("toque.script listo. Los nueve puntos, en mm desde la base:")
    for p in ps:
        print(f"  {p[0]:8.2f} {p[1]:8.2f} {p[2]:8.2f}")
