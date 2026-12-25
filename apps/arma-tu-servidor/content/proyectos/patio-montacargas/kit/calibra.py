# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.1", "opencv-python-headless>=5.1"]
# ///
"""¿Dónde quedó de verdad cada cámara? Se tienden placas con marcas ArUco en puntos medidos, y cada foto lo contesta.

    uv run calibra.py                       # con fotos simuladas: la cámara quedó chueca y no lo sabemos
    uv run calibra.py --lee foto.png        # ¿qué placas se alcanzan a leer en esta foto?
    uv run calibra.py --fotos carpeta --intrinsecos intrinsecos.json --guarda calib.json      # en el patio: cam1.png … cam4.png
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from geometria import CFG, Camara, camara_ideal, tapado

LADO, PLACAS = CFG["placas"]["lado"], CFG["placas"]["centros"]   # placas de un metro: a 25 m todavía se leen
DIC = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)


def esquinas(i):
    """Las cuatro esquinas de la placa i en el piso, en el orden en que las da el detector: como la mira quien está del lado −z."""
    (x, z), m = PLACAS[i], LADO / 2
    return np.array([[x - m, 0, z - m], [x + m, 0, z - m], [x + m, 0, z + m], [x - m, 0, z + m]])


def proyecta(cam, P):
    """Los pixeles que de verdad saldrían en la foto, con la distorsión del lente."""
    return cv2.projectPoints(np.asarray(P, float), cv2.Rodrigues(cam.R)[0], cam.t, cam.K, cam.dist)[0].reshape(-1, 2)


def foto(cam, azar):
    """La foto simulada: el piso gris, las placas en perspectiva (las tapadas no salen), desenfoque y ruido del sensor."""
    e = 2                                                        # se dibuja al doble y se reduce: orillas suaves
    img = np.full((cam.tam[1] * e, cam.tam[0] * e), 95, np.uint8)
    for i in range(len(PLACAS)):
        P = esquinas(i)
        if any((cam.R @ p + cam.t)[2] < 0.5 for p in P):
            continue
        uv = proyecta(cam, P)                                    # ya con la curva que mete el lente
        if any(q is None or not cam.dentro(q) for q in uv) or any(tapado(cam, p + [0, 0.05, 0]) for p in P):
            continue
        n = 400
        dibujo = cv2.copyMakeBorder(cv2.aruco.generateImageMarker(DIC, i, n), 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=235)
        H, _ = cv2.findHomography(np.array([[60, 60], [60 + n, 60], [60 + n, 60 + n], [60, 60 + n]], float), np.array(uv) * e)
        capa = cv2.warpPerspective(dibujo, H, img.shape[::-1], flags=cv2.INTER_LINEAR)
        mascara = cv2.warpPerspective(np.full_like(dibujo, 255), H, img.shape[::-1])
        img = np.where(mascara > 127, capa, img)
    img = cv2.GaussianBlur(cv2.resize(img, cam.tam, interpolation=cv2.INTER_AREA), (0, 0), 0.7)
    return np.clip(img + azar.normal(0, 3, img.shape), 0, 255).astype(np.uint8)


def busca(img):
    """Las placas que se leen en la foto: esquinas y números."""
    op = cv2.aruco.DetectorParameters()
    op.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX    # la esquina, a décimas de pixel
    op.minMarkerPerimeterRate = 0.01                             # las placas del fondo se ven chiquitas
    marcas, ids, _ = cv2.aruco.ArucoDetector(DIC, op).detectMarkers(img)
    return [(int(i), m.reshape(4, 2)) for i, m in zip([] if ids is None else ids.ravel(), marcas) if i < len(PLACAS)]


# region calibrar
def calibrar(img, K, dist, nombre):
    """De una foto a la pose: buscar marcas, emparejar cada esquina con su lugar medido y resolver dónde está la cámara."""
    hay = busca(img)
    if len(hay) < 4:
        raise RuntimeError(f"{nombre}: hacen falta 4 placas y se leyeron {len(hay)}")
    piso = np.vstack([esquinas(i) for i, _ in hay])
    uv = np.vstack([m for _, m in hay]).astype(float)
    # RANSAC tira la esquina que salió mal; el refinado exprime a las que quedaron
    ok, r, t, buenas = cv2.solvePnPRansac(piso, uv, K, dist, reprojectionError=3.0, iterationsCount=500, flags=cv2.SOLVEPNP_SQPNP)
    r, t = cv2.solvePnPRefineLM(piso[buenas.ravel()], uv[buenas.ravel()], K, dist, r, t)
    otra = cv2.projectPoints(piso[buenas.ravel()], r, t, K, dist)[0].reshape(-1, 2)
    rms = float(np.sqrt(np.mean(np.sum((otra - uv[buenas.ravel()]) ** 2, axis=1))))
    return Camara(nombre, K, cv2.Rodrigues(r)[0], t, img.shape[1::-1], dist), rms, [i for i, _ in hay]
# endregion


LENTE = np.array([-0.127, 0, 0, 0, 0])                            # el lente del ejemplo: −18 % en la punta de la foto


def chueca(cam, azar):
    """Lo que pasa al atornillar: la cámara queda unos centímetros y un par de grados lejos del plano."""
    R = cv2.Rodrigues(np.radians(azar.normal(0, 1.5, 3)))[0] @ cam.R
    return Camara(cam.nombre, cam.K, R, -R @ (cam.centro + azar.normal(0, 0.04, 3)), cam.tam, LENTE)


def error_en_piso(sirve, real, paso=2.0):
    """Lo único que importa al final: si la cámara de verdad ve un pie en un pixel, ¿a cuántos centímetros lo ponemos?"""
    malos = []
    for x in np.arange(-11, 11.1, paso):
        for z in np.arange(-7, 7.1, paso):
            if real.dentro(real.pixel((x, 0, z))) and not tapado(real, (x, 0.05, z)):
                uv = sirve.endereza(proyecta(real, [(x, 0, z)]))[0]
                malos.append(np.linalg.norm(sirve.al_piso(uv, 0, 0)[0] - (x, z)))
    return float(np.max(malos)), float(np.median(malos))


def guarda(ruta, camaras, simulada):
    """`simulada` viaja con el archivo: detector.py no abre una calibración que salió de fotos inventadas."""
    datos = {c.nombre: dict(K=c.K.tolist(), dist=c.dist.tolist(), R=c.R.tolist(), t=c.t.tolist(), rms_px=rms) for c, rms in camaras}
    Path(ruta).write_text(json.dumps(dict(simulada=simulada, camaras=datos), indent=1))
    print("guardado en", ruta)


# region real
def del_patio(carpeta, intrinsecos):
    """Con fotos de verdad: la óptica sale de intrinsecos.py, y la pose, de las placas que se ven en cada foto."""
    optica, listas = json.loads(Path(intrinsecos).read_text()), []
    for nombre, o in sorted(optica.items()):
        img = cv2.imread(str(Path(carpeta) / f"{nombre}.png"), cv2.IMREAD_GRAYSCALE)
        cam, rms, ids = calibrar(img, np.array(o["K"]), np.array(o["dist"]), nombre)
        print(f"{nombre}: {len(ids)} placas, {rms:.2f} px, a {cam.centro[1]:.2f} m de alto en ({cam.centro[0]:.2f}, {cam.centro[2]:.2f})")
        listas.append((cam, rms))
    return listas
# endregion


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--fotos"), a.add_argument("--intrinsecos"), a.add_argument("--guarda"), a.add_argument("--lee")
    a, azar, listas = a.parse_args(), np.random.default_rng(3), []
    if a.lee:
        print("placas que se leen:", sorted(i for i, _ in busca(cv2.imread(a.lee, cv2.IMREAD_GRAYSCALE))))
        return
    if a.fotos:
        listas = del_patio(a.fotos, a.intrinsecos)
    else:
        print(f"{'cámara':8}{'placas':>8}{'error en la foto':>19}{'peor del piso, plano':>23}{'peor del piso, calibrada':>27}")
        for i in range(len(CFG["camaras"]["postes"])):
            plano = camara_ideal(i)
            plano.dist = LENTE                                   # la óptica se midió en la mesa; lo que no se sabe es la pose
            real = chueca(plano, azar)
            cam, rms, ids = calibrar(foto(real, azar), plano.K, LENTE, plano.nombre)
            antes, ya = error_en_piso(plano, real)[0], error_en_piso(cam, real)[0]
            print(f"{cam.nombre:8}{len(ids):>8}{rms:>16.2f} px{antes * 100:>20.0f} cm{ya * 100:>24.1f} cm")
            listas.append((cam, rms))
    if a.guarda:
        guarda(a.guarda, listas, simulada=not a.fotos)


if __name__ == "__main__":
    main()
