# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "zivid==2.19.0"]
# ///
"""La cámara de verdad, con la misma interfaz que el simulador. NO lo hemos corrido: no tenemos la cámara.

Usa el SDK de Zivid para Python: la versión de `zivid` debe ser la del SDK instalado en la compu, que además pide una
tarjeta gráfica. Con otra marca cambia este archivo y nada más. Lo que importa es entregar la nube organizada, en
milímetros y con NaN donde no hubo dato.

    uv run escaner_real.py ajustes.yml posturas/       toma las fotos del tablero para mano_ojo.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import zivid

from pieza import CAM, medir_lente


# region camara
class EscanerReal:
    def __init__(self, ajustes):
        self.app = zivid.Application()                       # debe vivir tanto como la cámara
        self.ajustes = zivid.Settings.load(ajustes)          # el HDR se afina una vez en Zivid Studio, con piezas de verdad
        self.camara = self.app.connect_camera()

    def captura(self):
        try:
            cuadro = self.camara.capture_2d_3d(self.ajustes)
        except RuntimeError:                                 # se soltó el cable o se fue la corriente: se intenta una vez más
            self.camara.disconnect()
            self.camara = self.app.connect_camera()
            cuadro = self.camara.capture_2d_3d(self.ajustes)
        nube = reducir(np.array(cuadro.point_cloud().copy_data("xyz"), dtype=float))     # (alto, ancho, 3), en mm
        if "lente" not in CAM:
            CAM["lente"] = medir_lente(nube)                 # el lente de esta cámara, no el ideal del simulador
        return nube
# endregion


def reducir(nube):
    """Al tamaño con el que se afinaron los umbrales, brincando renglones y columnas. Solo si la división es exacta."""
    (al, an), (ancho, alto) = nube.shape[:2], CAM["px"]
    paso = an // ancho
    if paso < 1 or (al, an) != (alto * paso, ancho * paso):
        raise ValueError(f"la nube llegó de {an} × {al} y se espera un múltiplo exacto de {ancho} × {alto}: revisa el muestreo en los ajustes")
    return nube[paso // 2::paso, paso // 2::paso]


def fotos_del_tablero(cam, carpeta):
    """Una foto por postura, junto con lo que dice la tableta del robot. Se termina con un renglón vacío."""
    from zivid.experimental.calibration import intrinsics
    carpeta.mkdir(parents=True, exist_ok=True)
    dos_d = cam.ajustes.color
    k = intrinsics(cam.camara, dos_d)
    m, d = k.camera_matrix, k.distortion
    (carpeta / "lente.json").write_text(json.dumps({"K": [[m.fx, 0, m.cx], [0, m.fy, m.cy], [0, 0, 1]], "dist": [d.k1, d.k2, d.p1, d.p2, d.k3]}))
    with open(carpeta / "posturas.txt", "a") as f:
        while punta := input("X Y Z RX RY RZ de la tableta (mm y rad), con el brazo quieto: ").replace(",", " ").strip():
            nombre = f"{len(list(carpeta.glob('*.png'))) + 1:02d}.png"
            cam.camara.capture_2d(dos_d).image_rgba_srgb().save(carpeta / nombre)
            f.write(f"{nombre} {punta}\n")


if __name__ == "__main__":
    fotos_del_tablero(EscanerReal(sys.argv[1]), Path(sys.argv[2]))
