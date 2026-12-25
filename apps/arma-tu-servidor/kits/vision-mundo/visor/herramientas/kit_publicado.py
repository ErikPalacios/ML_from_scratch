# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14", "pymodbus==3.17.0"]
# ///
"""El programa publicado, inspecciona.py, movido por el visor sin cambiarle una sola línea.

    python3 servidor.py                            # en una terminal; abre http://localhost:8137
    uv run herramientas/kit_publicado.py            # en otra

Corre su demo() completo, con su PLC por Modbus TCP. Aquí solo se envuelven cuatro funciones para que, además de hacer lo
suyo, le avisen al visor. Lo que imprime es lo mismo que está en salida/inspecciona.txt.
"""
import tempfile
from pathlib import Path

from _rutas import prepara

prepara()

import numpy as np

import calibra
import inspecciona
import pico
import sensor_sim
from visor import Visor
from visor.mundo_laser import mirar

v, h, col = Visor(paso=0.1, nombre="inspecciona.py"), {}, np.arange(1440)
extraer, calibrar, decidir, Camara = pico.extraer, inspecciona.calibrar, inspecciona.decidir, sensor_sim.CamaraSim


def extraer_y_mostrar(img):
    v.imagen(img)
    fila, brillo, dudoso = extraer(img)
    v.linea(fila)
    v.perfil(*calibra.a_mm(h["h"], col, fila))
    return fila, brillo, dudoso


def calibrar_antes(cam):
    r = calibrar(cam)                                  # las tomas del peine no se dibujan
    h["h"], pico.extraer = r[0], extraer_y_mostrar
    return r


def decidir_y_mostrar(m, cfg, perdidos=0):
    r, causas = decidir(m, cfg, perdidos)
    v.veredicto(r, causas, m)
    return r, causas


inspecciona.calibrar, inspecciona.decidir = calibrar_antes, decidir_y_mostrar
sensor_sim.CamaraSim = lambda *a, **k: mirar(Camara(*a, **k), v)
with tempfile.TemporaryDirectory() as t:                # sus archivos van a una carpeta temporal
    inspecciona.DATOS = Path(t) / "datos"
    inspecciona.CALIBRACION = inspecciona.DATOS / "calibracion.json"
    inspecciona.Inspector.__init__.__defaults__ = (inspecciona.DATOS,)      # su carpeta por omisión quedó fija al importarlo
    inspecciona.demo()
