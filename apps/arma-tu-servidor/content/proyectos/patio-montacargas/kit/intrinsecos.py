# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.1", "opencv-python-headless>=5.1"]
# ///
"""En la mesa, con la cámara ya enfocada: ¿cómo es su óptica por dentro? Sale de unas veinte fotos de un tablero.

    uv run intrinsecos.py                                        # con fotos simuladas, para ver que la cuenta sale
    uv run intrinsecos.py --fotos carpeta --guarda intrinsecos.json      # carpeta/cam1/*.png … carpeta/cam4/*.png
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

CASILLA = 0.06                                                   # lado de cada casilla del tablero, en metros: mídela impresa
TABLERO = cv2.aruco.CharucoBoard((10, 7), CASILLA, CASILLA * 0.75, cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_5X5_100))


# region optica
def optica(fotos):
    """Regresa K (focal y centro, en pixeles), la distorsión y el error en pixeles."""
    busca, mundo, imagen = cv2.aruco.CharucoDetector(TABLERO), [], []
    for f in fotos:
        esquinas, ids, _, _ = busca.detectBoard(f)
        if ids is not None and len(ids) >= 12:                   # el tablero puede salirse de la foto: se usa lo que se ve
            m, i = TABLERO.matchImagePoints(esquinas, ids)
            mundo.append(m), imagen.append(i)
    if len(mundo) < 10:
        raise RuntimeError(f"solo {len(mundo)} fotos sirven: acerca el tablero a las orillas y ladéalo")
    rms, K, dist, _, _ = cv2.calibrateCamera(mundo, imagen, fotos[0].shape[::-1], None, None)
    return K, dist.ravel(), rms, len(mundo)
# endregion


def foto_del_tablero(K, dist, azar, tam=(1920, 1200)):
    """La foto simulada: por cada pixel, el rayo ya enderezado, y qué casilla del tablero toca."""
    escala, (ancho, alto) = 1000, tam
    dibujo = TABLERO.generateImage((int(10 * CASILLA * escala), int(7 * CASILLA * escala)))
    u, v = np.meshgrid(np.arange(ancho), np.arange(alto))
    fin = (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 60, 1e-7)
    rayo = cv2.undistortPoints(np.stack([u, v], -1).reshape(-1, 1, 2).astype(float), K, dist, criteria=fin).reshape(-1, 2)
    rayo = np.column_stack([rayo, np.ones(len(rayo))])
    R = cv2.Rodrigues(np.radians(azar.uniform(-32, 32, 3)))[0]
    centro = np.array([azar.uniform(-0.34, 0.34), azar.uniform(-0.2, 0.2), azar.uniform(0.38, 0.62)])
    # el rayo choca con el plano del tablero, y ahí se lee el dibujo
    s = (R[:, 2] @ centro) / (rayo @ R[:, 2])
    en = (rayo * s[:, None] - centro) @ R[:, :2] * escala + np.array([10, 7]) * CASILLA * escala / 2
    en = en.reshape(alto, ancho, 2).astype(np.float32)
    img = cv2.remap(dibujo, en[..., 0], en[..., 1], cv2.INTER_LINEAR, borderValue=140)
    return np.clip(cv2.GaussianBlur(img, (0, 0), 0.8) + azar.normal(0, 3, img.shape), 0, 255).astype(np.uint8)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--fotos"), a.add_argument("--guarda")
    a, todas = a.parse_args(), {}
    if a.fotos:
        for d in sorted(p for p in Path(a.fotos).iterdir() if p.is_dir()):
            K, dist, rms, n = optica([cv2.imread(str(f), cv2.IMREAD_GRAYSCALE) for f in sorted(d.glob("*.png"))])
            print(f"{d.name}: focal {K[0, 0]:.1f} px, centro ({K[0, 2]:.0f}, {K[1, 2]:.0f}), {rms:.2f} px de error con {n} fotos")
            todas[d.name] = dict(K=K.tolist(), dist=dist.tolist(), rms_px=rms)
    else:
        azar = np.random.default_rng(1)
        K0, d0 = np.array([[1171.3, 0, 953.2], [0, 1171.3, 607.8], [0, 0, 1]]), np.array([-0.127, 0.004, 0, 0, 0])
        K, dist, rms, n = optica([foto_del_tablero(K0, d0, azar) for _ in range(20)])
        print(f"focal: de verdad {K0[0, 0]:.1f} px, medida {K[0, 0]:.1f} px · centro ({K[0, 2]:.1f}, {K[1, 2]:.1f}) · {rms:.2f} px con {n} fotos")
    if a.guarda and todas:
        Path(a.guarda).write_text(json.dumps(todas, indent=1))


if __name__ == "__main__":
    main()
