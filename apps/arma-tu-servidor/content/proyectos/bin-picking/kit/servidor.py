# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "mujoco"]
# ///
"""El servicio de visión: el robot le habla por un socket de texto y él contesta con una pose.

    FOTO                 el brazo ya salió de la vista: empieza a tomar y a pensar, no contesta
    PIDE                 dame el siguiente agarre
    FUE BIEN | FUE MAL   qué dijo la garra: el agarre que falló no se repite hasta que la pila cambie

Respuesta a PIDE:  (estado, x, y, z, rx, ry, rz, foto)   en metros y radianes, como lee URScript.
estado: 1 hay agarre · 0 no hay, y x, y, z dicen por dónde revolver · -1 falla la cámara o se movió
"""
import argparse
import json
import logging
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np

import maestro
from pieza import CFG, GARRA, de_rotvec, pose
from vision import Vision, guardia

log = logging.getLogger("vision")


# region protocolo
class Robot(socketserver.StreamRequestHandler):
    def handle(self):
        v = self.server.vision
        log.info("robot conectado desde %s", self.client_address[0])
        v.reconectado()
        for linea in self.rfile:
            orden = linea.decode("ascii", "replace").split()
            if orden[:1] == ["FOTO"]:
                v.tomar()
            elif orden[:1] == ["PIDE"]:
                r = v.pedir()
                self.wfile.write(("(" + ", ".join([str(r[0]), *(f"{x:.6f}" for x in r[1:7]), str(r[7])]) + ")\n").encode())
            elif orden[:1] == ["FUE"]:
                v.anotar(orden[1:2] == ["BIEN"])
            else:
                log.warning("orden desconocida: %r", linea[:60])
# endregion


class Metricas(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.end_headers()
        self.wfile.write("".join(f"vision_{k} {float(x):g}\n" for k, x in self.server.vision.m.items()).encode())

    def log_message(self, *_):
        pass


class Servidor(socketserver.ThreadingTCPServer):
    allow_reuse_address, daemon_threads = True, True


def arrancar(vision, puerto, puerto_metricas=0):
    s, h = Servidor(("0.0.0.0", puerto), Robot), HTTPServer(("0.0.0.0", puerto_metricas), Metricas)
    s.vision = h.vision = vision
    for x in (s, h):
        threading.Thread(target=x.serve_forever, daemon=True).start()
    return s, h


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--simulado", type=int, metavar="PIEZAS", help="usa la cámara simulada con esta cantidad de piezas")
    ap.add_argument("--calibracion", type=Path, help="el JSON que deja mano_ojo.py con las fotos de TU celda")
    ap.add_argument("--ajustes", help="los ajustes de la cámara, exportados del programa del fabricante (.yml)")
    ap.add_argument("--fija-maestro", action="store_true", help="después de la prueba del toque: anota dónde quedó el perno maestro y termina")
    ap.add_argument("--malas", type=Path, help="carpeta donde se guardan las nubes de los intentos fallidos")
    o = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    c = {} if o.simulado else json.loads(o.calibracion.read_text())
    if o.simulado:
        from escaner import Escaner
        from pila import llenar
        cam = Escaner(llenar(o.simulado), fijas=[maestro.FIJO])
        T = cam.T
        c["maestro"] = maestro.CENTRO
    elif c.get("simulada") or not (o.fija_maestro or "maestro" in c):
        ap.error("esa calibración es del simulador" if c.get("simulada") else "falta anotar el perno maestro: corre una vez con --fija-maestro")
    else:
        from escaner_real import EscanerReal
        cam, T = EscanerReal(o.ajustes), pose(de_rotvec(c["rotvec"]), c["mm"])
    if o.fija_maestro:
        c["maestro"] = maestro.donde(cam, T).tolist()
        o.calibracion.write_text(json.dumps(c))
        raise SystemExit(0)
    v = Vision(cam, T, np.array(c["maestro"]), o.malas)
    arrancar(v, CFG["robot"]["puerto_vision"], 9108)
    log.info("listo en el puerto %d, garra con %.1f mm de aire", CFG["robot"]["puerto_vision"], GARRA["holgura"])
    guardia(v)
