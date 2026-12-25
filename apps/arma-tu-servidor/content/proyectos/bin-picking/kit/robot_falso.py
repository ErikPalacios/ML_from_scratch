# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "mujoco"]
# ///
"""Un doble del robot: habla con servidor.py igual que recoger.script y mueve las piezas del simulador.

Sirve para probar la conversación completa sin brazo, y para que un cambio en el servidor no se descubra en planta.
"""
import socket
import sys

import numpy as np

import maestro
from agarre import Agarre, juzgar
from escaner import Escaner
from pieza import GARRA, de_rotvec, pose
from pila import asentar, llenar
from servidor import arrancar
from vision import Vision


class RobotFalso:
    def __init__(self, puerto, cam):
        self.s, self.cam = socket.create_connection(("127.0.0.1", puerto), 9), cam      # 9 s: lo mismo que espera recoger.script
        self.f = self.s.makefile("r", encoding="ascii")

    def di(self, texto):
        self.s.sendall((texto + "\n").encode("ascii"))

    def pide(self):
        self.di("PIDE")
        linea = self.f.readline().strip()
        return linea, [float(x) for x in linea.strip("()").split(",")]

    # region vuelta
    def vuelta(self):
        """Una pieza: pide, «agarra» en el simulador, contesta cómo le fue y avisa que ya no tapa la cámara."""
        linea, r = self.pide()
        if r[0] != 1:
            return linea, "no se mueve"
        T = pose(de_rotvec(r[4:7]), np.array(r[1:4]) * 1000)
        piezas = self.cam.piezas
        cual = int(np.argmin([np.linalg.norm(np.cross(T[:3, 3] - V[:3, 3], V[:3, 2])) + 0.3 * abs((T[:3, 3] - V[:3, 3]) @ V[:3, 2]) for V in piezas]))
        que, _ = juzgar(Agarre(0, T, 0, 0, None, 0), piezas, cual, GARRA["holgura"])
        if que == "bien":
            self.cam.piezas = asentar(piezas[:cual] + piezas[cual + 1:], 0.4)
        self.di("FUE BIEN" if que == "bien" else "FUE MAL")
        self.di("FOTO")
        return linea, que
    # endregion


if __name__ == "__main__":
    cam = Escaner(llenar(45, 2), fijas=[maestro.FIJO])
    vision = Vision(cam, cam.T, maestro.CENTRO)
    s, h = arrancar(vision, 0)
    r = RobotFalso(s.server_address[1], cam)
    r.di("FOTO")
    for k in range(int(sys.argv[1]) if len(sys.argv) > 1 else 5):
        linea, que = r.vuelta()
        print("robot : PIDE\nvisión:", linea, "\nrobot :", {"bien": "FUE BIEN", "no se mueve": "(no se mueve)"}.get(que, f"FUE MAL ({que})"))
    vision.listo.wait(8)
    print("\nlo que ve el monitoreo en /metrics:")
    for c, x in vision.m.items():
        print(f"vision_{c} {float(x):.3g}")
