# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Hablar con el controlador del robot (o con URSim, su simulador oficial) desde la compu.

    uv run robot_ur.py 127.0.0.1 estado          pregunta cómo está
    uv run robot_ur.py 127.0.0.1 cargar          manda recoger.script y lo arranca

El tablero (puerto 29999) recibe órdenes de texto y el puerto 30002 recibe programas completos de URScript.
El robot debe estar en modo remoto. NO lo hemos corrido contra un robot ni contra URSim: solo contra un doble.
"""
import socket
import sys
import time
from pathlib import Path


# region tablero
class Tablero:
    """El servidor de tablero contesta una línea por cada orden."""

    def __init__(self, ip, puerto=29999, espera=3.0):
        self.s = socket.create_connection((ip, puerto), espera)
        self.f = self.s.makefile("r", encoding="ascii", newline="\n")
        self.saludo = self.f.readline().strip()

    def orden(self, texto):
        self.s.sendall((texto + "\n").encode("ascii"))
        return self.f.readline().strip()

    def estado(self):
        return {k: self.orden(k) for k in ("robotmode", "safetystatus", "running", "is in remote control")}
# endregion


# region cargar
def revisar(programa):
    """Lo mínimo antes de mandarlo: que abra y cierre parejo y que quepa en ASCII."""
    lineas = [l.split("#")[0].strip() for l in programa.splitlines()]
    abre = sum(l.startswith(("def ", "while ", "if ")) and l.endswith(":") for l in lineas)
    cierra = sum(l == "end" for l in lineas)
    if abre != cierra:
        raise ValueError(f"el programa abre {abre} bloques y cierra {cierra}")
    return "\n".join(l.split("#")[0].rstrip() for l in programa.splitlines() if l.split("#")[0].strip()) + "\n"


def cargar(ip, archivo="recoger.script", puerto=30002, tablero=29999):
    programa = revisar((Path(__file__).parent / archivo).read_text()).encode("ascii")   # sin comentarios: el controlador no los usa
    t = Tablero(ip, tablero)
    if "NORMAL" not in t.orden("safetystatus"):
        raise RuntimeError("el robot no está en estado normal de seguridad: no se manda nada")
    if t.orden("is in remote control") != "true":
        raise RuntimeError("el robot no está en modo remoto")
    if "RUNNING" not in t.orden("robotmode"):
        raise RuntimeError("el brazo no está encendido o tiene los frenos puestos")
    with socket.create_connection((ip, puerto), 3.0) as s:
        s.sendall(programa)
        time.sleep(1.0)                                      # mandarlo no es arrancarlo: con un error de URScript no corre y no avisa por aquí
    if "true" not in t.orden("running"):
        raise RuntimeError("el controlador recibió el programa y no lo está corriendo: el motivo está en el registro de la tableta")
    return len(programa)
# endregion


if __name__ == "__main__":
    ip, que = sys.argv[1], sys.argv[2]
    print(Tablero(ip).estado() if que == "estado" else f"mandados {cargar(ip)} bytes")
