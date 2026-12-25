# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "mujoco", "opencv-contrib-python-headless"]
# ///
"""Las pruebas que deben pasar antes de llevar un cambio a la celda. Fallan si se rompe la física o la decisión."""
import json
import re
import socketserver
import tempfile
import threading
import time
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

import cinematica as cin
import luz
import maestro
import mano_ojo
import robot_ur
import toque
from agarre import choca_caja, juzgar, proponer
from ciclo import error_calibracion
from escaner import Escaner
from pieza import CAJA, CFG, GARRA, P, a_rotvec, aplicar, camara_en_base, de_rotvec, distancia, inversa, lente_ideal, marco_de_eje, medir_lente, pose
from pila import error_real, llenar
from pose import encontrar
from robot_falso import RobotFalso
from servidor import arrancar
from vision import Vision, guardia

PILA = llenar(40, 6)


def luz_y_distancia():
    u = np.linspace(3, luz.COLUMNAS - 3, 5000)[None]
    v, _ = luz.decodificar(np.stack([0.4 * f(u) + 0.05 for _, f, _ in luz.patrones()]))
    assert np.nanmax(np.abs(v - u)) < 0.02, "el decodificador perdió precisión"
    e = Escaner([], 0.0)
    z = e.captura()[200:300, 250:350, 2]
    assert abs(np.nanmedian(z) - 1300) < 0.1, "el piso de la caja no sale a 1300 mm"


def poses():
    e = Escaner(PILA, 0.4)
    hs, _ = encontrar(e.captura(), e.T)
    err = [error_real(h, PILA) for h in hs]
    assert len(hs) >= 18, f"solo {len(hs)} poses"
    assert np.percentile([x[1] for x in err], 95) < 0.6 and all(x[4] for x in err), "poses malas o cabezas al revés"
    espejo = Escaner(PILA, 1.0)
    assert len(encontrar(espejo.captura(), e.T)[0]) < len(hs), "un metal de espejo debería costar poses"


def agarres():
    e = Escaner(PILA, 0.4)
    hs, nube = encontrar(e.captura(), e.T)
    lista = [a for a, _ in zip(proponer(hs, nube, e.T), range(12))]
    assert lista, "no propuso nada"
    dicho = [juzgar(a, PILA, error_real(hs[a.pieza], PILA)[0], GARRA["holgura"])[0] for a in lista]
    assert dicho.count("bien") >= len(lista) - 1, dicho
    assert not list(proponer(hs, nube, e.T, holgura=14.0)), "aceptó una apertura que la garra no tiene"
    x = CAJA["centro"][0] - CAJA["interior"][0] / 2 + 14            # acostada junto a la pared: el dedo no cabe
    assert choca_caja(pose(np.column_stack([[0, 1, 0], [1, 0, 0], [0, 0, -1]]).astype(float), [x, 0, 30]), 6), "no vio la pared"


def calibracion():
    bueno, malo = mano_ojo.ensayo(15, True)[-1], mano_ojo.ensayo(15, False)[-1]
    assert bueno.max() < 0.6, f"la calibración buena falla por {bueno.max():.2f} mm"
    assert malo.max() > 5 * bueno.max(), "posturas casi iguales no deberían bastar"
    E = camara_en_base() @ error_calibracion(0, 0.3) @ inversa(camara_en_base())
    p = np.array([CAJA["centro"][0], 0, 40.0])
    corre = np.linalg.norm(E[:3, :3] @ p + E[:3, 3] - p)
    assert 2 < corre < 1300 * np.radians(0.3) + 0.1, "el brazo de palanca del giro no sale"


def brazo():
    azar = np.random.default_rng(1)
    for _ in range(300):
        T = cin.directa(azar.uniform(-3, 3, 6))
        assert all(np.abs(cin.directa(q) - T).max() < 1e-6 for q in cin.inversa_brida(T))
    assert not cin.inversa_brida(pose(np.eye(3), [1500, 0, 200])), "alcanzó algo a metro y medio"
    r = np.array([0.4, -2.0, 0.9])
    assert np.allclose(a_rotvec(de_rotvec(r)), r) and np.allclose(np.linalg.norm(a_rotvec(np.diag([1, -1, -1.0]))), np.pi)
    c = marco_de_eje([1, 0, 0])
    assert abs(distancia(np.array([[0, 0, 12.0]]), np.zeros(3), c[:, 2])[0]) < 1e-9


def fotos_de_la_celda():
    """El camino con datos de verdad (carpeta con fotos → calibración → toque), pero con fotos que dibuja el simulador."""
    azar, T_real, carpeta = np.random.default_rng(3), camara_en_base(), Path(tempfile.mkdtemp())
    (carpeta / "lente.json").write_text(json.dumps({"K": mano_ojo.K.tolist(), "dist": [0, 0, 0, 0, 0]}))
    with open(carpeta / "posturas.txt", "w") as f:
        for k, T in enumerate(mano_ojo.posturas(14, azar)):
            cv2.imwrite(str(carpeta / f"{k:02d}.png"), mano_ojo.foto(inversa(T_real) @ T @ mano_ojo.T_TCP_TABLERO @ mano_ojo.ESQUINA, azar))
            f.write(f"{k:02d}.png " + " ".join(f"{x:.5f}" for x in [*T[:3, 3], *a_rotvec(T[:3, :3])]) + "\n")
    X = mano_ojo.calibrar(*mano_ojo.de_carpeta(carpeta))
    acostado = pose(np.diag([1.0, -1, -1]), [CAJA["centro"][0] - 140, 140, 305])      # el tablero sobre la caja, para el toque
    ps = toque.puntos(mano_ojo.foto(inversa(T_real) @ acostado, azar), mano_ojo.K, None, X)
    assert np.linalg.norm(ps - aplicar(acostado, toque.CRUCES), axis=1).max() < 0.6, "los nueve puntos no caen en su lugar"
    assert toque.programa(ps).count("popup") == 9
    assert np.allclose(medir_lente(Escaner([]).captura()), lente_ideal(), atol=0.3), "la nube no devuelve el lente con que se hizo"


def conversacion():
    cam = Escaner(llenar(12, 4), fijas=[maestro.FIJO])
    v = Vision(cam, cam.T, maestro.CENTRO, Path(tempfile.mkdtemp()))
    s, h = arrancar(v, 0)
    r = RobotFalso(s.server_address[1], cam)
    assert r.vuelta()[1] == "bien" and len(cam.piezas) == 11, "la vuelta completa no salió"
    v.listo.wait(8)
    n, v.cuando = v.foto, v.cuando - 60                      # el PLC tardó un minuto en dar permiso
    linea = r.pide()[1]
    assert linea[0] == 1 and linea[7] == n + 1, "con la foto vieja debía tomar otra y contestar con esa"
    r.di("FUE MAL")
    r.di("FOTO")
    r.di("FOTO")                                             # llega otro aviso con una foto a medias: se repite
    assert r.pide()[1][0] == 1 and len(list(v.malas.glob("*.npz"))) == 1, "no guardó el intento que falló"
    buena, cam.captura = cam.captura, lambda: 1 / 0
    assert r.pide()[1][0] == -1 and v.m["fallas"] == 1, "la cámara se cayó y no avisó"
    cam.captura = buena
    assert r.pide()[1][0] == 1 and v.seguidas == 0, "la cámara volvió y visión no"
    r = RobotFalso(s.server_address[1], cam)                 # se paró a medio agarre y se vuelve a conectar sin haber dicho cómo le fue
    assert r.pide()[1][0] == 1 and len(list(v.malas.glob("*.npz"))) == 2, "el agarre interrumpido no quedó guardado"
    cam.T = cam.T @ pose(np.eye(3), [2.0, 0, 0])             # le pegan a la cámara: 2 mm
    assert r.pide()[1][0] == -1 and v.m["maestro_mm"] > 1.5, "la cámara se movió y no se dio cuenta"
    cam.T, cam.piezas = camara_en_base(), []
    vacia = r.pide()[1]
    assert vacia[0] == 0 and vacia[3] * 1000 > CAJA["piso_z"] + 15, "vacía: no hay agarre y no se revuelve contra el piso"
    v.seguidas, salidas = 3, []
    with mock.patch("vision.os._exit", lambda c: salidas.append(c)):
        guardia(v)
    assert salidas == [1], "tres fallas seguidas deben reiniciar el proceso"


def controlador():
    recibido = []

    class Falso(socketserver.StreamRequestHandler):
        def handle(self):
            if self.server.tablero:
                self.wfile.write(b"Connected: Universal Robots Dashboard Server\n")
                for l in self.rfile:
                    self.wfile.write(self.server.dice[l.strip().decode()].encode() + b"\n")
            else:
                recibido.append(self.rfile.read())

    def doble(tablero, **otra):
        s = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Falso)
        s.tablero, s.daemon_threads = tablero, True
        s.dice = {"safetystatus": "Safetystatus: NORMAL", "is in remote control": "true", "robotmode": "Robotmode: RUNNING", "running": "Program running: true"} | otra
        threading.Thread(target=s.serve_forever, daemon=True).start()
        return s.server_address[1]

    programa = doble(False)
    n = robot_ur.cargar("127.0.0.1", puerto=programa, tablero=doble(True))
    time.sleep(0.2)
    assert len(recibido) == 1 and len(recibido[0]) == n and recibido[0].startswith(b"def recoger():") and recibido[0].endswith(b"end\n")
    for otra in ({"safetystatus": "Safetystatus: PROTECTIVE_STOP"}, {"robotmode": "Robotmode: IDLE"}, {"running": "Program running: false"}):
        try:
            robot_ur.cargar("127.0.0.1", puerto=programa, tablero=doble(True, **otra))
        except RuntimeError:
            continue
        raise AssertionError(f"dio por bueno un robot que contesta {otra}")
    assert len(recibido) == 2, "con el robot detenido o apagado no se manda nada"


def mismos_numeros():
    """El programa del robot trae números escritos a mano: deben ser los mismos de celda.toml."""
    texto, ch = Path(__file__).with_name("recoger.script").read_text(), CFG["charola"]
    numeros = lambda patron: [float(x) for x in re.findall(r"-?[\d.]+", re.search(patron, texto)[1])]
    assert numeros(r"apertura = (\d+)") == [2 * (P["r_cuerpo"] + GARRA["holgura"])], "la garra no se abre lo que visión supuso"
    assert np.allclose(numeros(r"casa = \[(.*?)\]"), cin.casa(), atol=2e-3), "la casa del robot es otra"
    assert np.allclose(numeros(r"nido = p\[(.*?)\*i"), [ch["origen"][0] / 1000, ch["paso"][0] / 1000])
    assert np.allclose(numeros(r"\*i, (.*?)\*j"), [ch["origen"][1] / 1000, ch["paso"][1] / 1000])


if __name__ == "__main__":
    import logging
    logging.disable(logging.CRITICAL)
    for f in (luz_y_distancia, poses, agarres, calibracion, fotos_de_la_celda, brazo, conversacion, controlador, mismos_numeros):
        t0 = time.time()
        f()
        print(f"bien  {f.__name__:18s} {time.time()-t0:5.1f} s")
    print("todo bien")
