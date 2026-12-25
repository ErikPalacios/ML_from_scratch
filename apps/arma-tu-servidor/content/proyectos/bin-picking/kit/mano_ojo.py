# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "opencv-contrib-python-headless"]
# ///
"""Calibración mano-ojo: ¿dónde está la cámara, visto desde la base del robot?

La cámara está fija y la garra lleva un tablero ChArUco. En cada postura el robot dice dónde está su garra y la
foto dice dónde está el tablero. Con varias posturas distintas queda una sola respuesta: es el problema AX = XB.

    uv run mano_ojo.py                               el ensayo en el simulador, donde sí se conoce la respuesta
    uv run mano_ojo.py posturas/ calibracion.json    con las fotos de tu celda (esto NO lo hemos corrido con fotos de verdad)
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

import cinematica as cin
from pieza import CAJA, CAM, a_rotvec, aplicar, camara_en_base, de_rotvec, inversa, pose

AN, AL = 2448, 2048                                              # aquí sí a resolución completa
F = [AN / 2 / np.tan(np.radians(CAM["fov"][0] / 2)), AL / 2 / np.tan(np.radians(CAM["fov"][1] / 2))]
K = np.array([[F[0], 0, AN / 2], [0, F[1], AL / 2], [0, 0, 1.0]])
CUADRO, N = 40.0, 7                                              # 7 × 7 cuadros de 40 mm
TABLERO = cv2.aruco.CharucoBoard((N, N), CUADRO, 30.0, cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50))
DETECTOR = cv2.aruco.CharucoDetector(TABLERO)
# cómo va el tablero en los dedos: su centro queda 150 mm adelante de la punta y su cara mira hacia +Y de la garra.
# Va un poco chueco a propósito: nadie lo monta perfecto y no hace falta, la calibración no necesita saberlo.
T_TCP_TABLERO = pose(de_rotvec([0.02, -0.01, 0.015]) @ np.column_stack([[1, 0, 0], [0, 0, 1], [0, -1, 0]]).astype(float), [3.0, 1.5, 150.0])
ESQUINA = pose(np.eye(3), [-N * CUADRO / 2, -N * CUADRO / 2, 0])     # el origen de OpenCV es una esquina, no el centro


def posturas(n, azar, variadas=True):
    """n posturas de la garra, acostada para que el tablero vea a la cámara, repartidas por toda la zona de trabajo."""
    (cx, cy), lista = CAJA["centro"], []
    while len(lista) < n:
        giro = azar.uniform(-1, 1, 3) * np.radians([28, 28, 35]) if variadas else azar.uniform(-1, 1, 3) * np.radians(1.5)
        R = de_rotvec(giro) @ np.column_stack([[0, 1, 0], [0, 0, 1], [1, 0, 0]]).astype(float)
        T = pose(R, [cx - 150 + azar.uniform(-60, 60), cy + azar.uniform(-150, 150), azar.uniform(120, 420)])
        if any(np.abs(np.sin(q[4])) > 0.1 for q in cin.inversa_brida(T @ np.linalg.inv(cin.T_BRIDA_TCP))):
            lista.append(T)
    return lista


# region foto
LIENZO = cv2.copyMakeBorder(TABLERO.generateImage((1400, 1400)), 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255)


def foto(T_cam_tablero, azar):
    """Lo que vería la cámara 2D: el tablero en perspectiva, con desenfoque y ruido (solo en el simulador)."""
    s = N * CUADRO / 1400
    H = K @ np.column_stack([T_cam_tablero[:3, 0] * s, T_cam_tablero[:3, 1] * s, T_cam_tablero[:3, 3] - 60 * s * (T_cam_tablero[:3, 0] + T_cam_tablero[:3, 1])])
    img = cv2.warpPerspective(LIENZO, H, (AN, AL), flags=cv2.INTER_AREA, borderValue=70).astype(np.float32)
    img = cv2.GaussianBlur(img, (0, 0), 0.9) * 0.8 + 20 + azar.normal(0, 3.0, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def ver_tablero(img, K=K, dist=None):
    """De la foto a la pose del tablero. None si no se ve casi completo: una pose mala estropea a las demás."""
    esquinas, ids, _, _ = DETECTOR.detectBoard(img)
    if ids is None or len(ids) < 24:
        return None
    obj, px = TABLERO.matchImagePoints(esquinas, ids)
    ok, r, t = cv2.solvePnP(obj, px, K, dist, flags=cv2.SOLVEPNP_ITERATIVE)
    return pose(de_rotvec(r.ravel()), t.ravel()) if ok else None
# endregion


# region resolver
def calibrar(T_base_garra, T_cam_tablero):
    """AX = XB. OpenCV espera la cámara en la mano; con la cámara fija se le da la pose de la garra al revés."""
    inv = [inversa(T) for T in T_base_garra]
    R, t = cv2.calibrateHandEye([T[:3, :3] for T in inv], [T[:3, 3] for T in inv], [T[:3, :3] for T in T_cam_tablero],
                                [T[:3, 3] for T in T_cam_tablero], method=cv2.CALIB_HAND_EYE_PARK)
    return pose(R, t.ravel())


def residuos(X, T_base_garra, T_cam_tablero):
    """Si X es buena, el tablero sale siempre en el mismo lugar de la garra. Cuánto baila es el residuo."""
    M = [inversa(A) @ X @ B for A, B in zip(T_base_garra, T_cam_tablero)]
    centro = np.mean([m[:3, 3] for m in M], axis=0)
    ref = M[0][:3, :3]
    giros = np.array([a_rotvec(ref.T @ m[:3, :3]) for m in M])
    return np.mean([np.linalg.norm(m[:3, 3] - centro) for m in M]), np.degrees(np.mean(np.linalg.norm(giros - giros.mean(0), axis=1)))
# endregion


def ensayo(n, variadas=True, semilla=5):
    azar, T_real = np.random.default_rng(semilla), camara_en_base()
    garras, tableros = [], []
    for T in posturas(4 * n, azar, variadas):
        B = ver_tablero(foto(inversa(T_real) @ T @ T_TCP_TABLERO @ ESQUINA, azar))
        if B is None:
            continue
        # el robot tampoco es perfecto: llega a 0.1 mm y 0.01° de donde dice que está
        garras.append(T @ pose(de_rotvec(np.radians(0.01) * azar.normal(size=3)), azar.normal(0, 0.1, 3)))
        tableros.append(B)
        if len(garras) == n:
            break
    X = calibrar(garras, tableros)
    E = inversa(T_real) @ X
    mm, gr = residuos(X, garras, tableros)
    # la prueba del toque: puntos en el fondo de la caja, llevados con la calibración nueva y comparados con la verdad
    (cx, cy), z = CAJA["centro"], CAJA["piso_z"] + 30
    puntos = np.array([[cx + i * 130, cy + j * 220, z] for i in (-1, 0, 1) for j in (-1, 0, 1)])
    toque = np.linalg.norm(aplicar(X, aplicar(inversa(T_real), puntos)) - puntos, axis=1)
    return X, len(garras), mm, gr, np.linalg.norm(E[:3, 3]), np.degrees(np.linalg.norm(a_rotvec(E[:3, :3]))), toque


# region datos
def de_carpeta(carpeta):
    """Las fotos de TU celda: lente.json, posturas.txt y un PNG por postura (los deja escaner_real.py)."""
    lente = json.loads((carpeta / "lente.json").read_text())
    garras, tableros = [], []
    for renglon in (carpeta / "posturas.txt").read_text().splitlines():
        nombre, *n = renglon.split()
        x = np.array(n, float)
        B = ver_tablero(cv2.imread(str(carpeta / nombre), cv2.IMREAD_GRAYSCALE), np.array(lente["K"]), np.array(lente["dist"]))
        if B is None:
            print(f"{nombre}: el tablero no se ve casi completo, esa no cuenta")
            continue
        garras.append(pose(de_rotvec(x[3:]), x[:3]))
        tableros.append(B)
    if len(garras) < 10:
        raise SystemExit(f"solo sirven {len(garras)} fotos: hacen falta 10 o más")
    if (abre := max(np.degrees(np.linalg.norm(a_rotvec(A[:3, :3].T @ B[:3, :3]))) for A in garras for B in garras)) < 30:
        raise SystemExit(f"entre las posturas más distintas hay {abre:.0f}° de giro: inclina más el tablero, hacia todos lados")
    return garras, tableros
# endregion


def guardar(X, archivo, **mas):
    Path(archivo).write_text(json.dumps({"mm": X[:3, 3].round(4).tolist(), "rotvec": a_rotvec(X[:3, :3]).round(7).tolist(), **mas}))


if __name__ == "__main__":
    if len(sys.argv) == 3:                                          # uv run mano_ojo.py posturas/ calibracion.json
        garras, tableros = de_carpeta(Path(sys.argv[1]))
        X = calibrar(garras, tableros)
        mm, gr = residuos(X, garras, tableros)
        guardar(X, sys.argv[2], residuo_mm=round(float(mm), 3))
        print(f"{len(garras)} posturas, residuo {mm:.2f} mm y {gr:.3f}°. Falta la prueba del toque: el residuo no basta")
        raise SystemExit
    print("posturas             residuo              error de la cámara    prueba del toque (9 puntos)")
    for n, var in ((4, True), (8, True), (15, True), (25, True), (15, False)):
        X, k, mm, gr, em, eg, toque = ensayo(n, var)
        print(f"{k:3d} {'distintas' if var else 'casi iguales':13s} {mm:5.2f} mm {gr:6.3f}°   {em:7.2f} mm {eg:6.3f}°    media {toque.mean():6.2f} mm, peor {toque.max():6.2f} mm")
    guardar(ensayo(15)[0], "calibracion_simulada.json", simulada=True)      # marcada: servidor.py no la acepta con un robot de verdad
