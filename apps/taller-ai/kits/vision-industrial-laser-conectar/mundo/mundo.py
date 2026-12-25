"""Cómo está hoy la celda del láser. Lo trae el kit.

`estado.json` es el mundo físico: si alguien golpeó la cámara, si la ventana del lente está sucia, a qué velocidad va la
banda. En una planta no hay un archivo que te lo diga: lo descubres midiendo. Si lo abres para encontrar una falla, te
saltas el ejercicio.
"""
import copy
import json
import warnings
from pathlib import Path

import numpy as np

import sensor_sim
from geometria import leer_config
from sensor_sim import CamaraSim

AQUI = Path(__file__).resolve().parent
SANO = {
    "angulo_extra": 0.0,        # grados que se giró la cámara desde que la calibraron
    "angulo_fijo": None,        # grados a los que quedó de verdad, diga lo que diga config.toml; None = los de config.toml
    "ladeo": 0.0,               # grados que quedó de lado: la línea de una placa plana sale inclinada en la foto
    "luz": 1.0,                 # parte de la luz que da el láser, contra la del primer día
    "vidrio": 1.0,              # parte de esa luz que deja pasar la ventana de la cámara (humo, polvo)
    "fondo": 0,                 # niveles de luz de la nave que se cuelan
    "reflejo": None,            # [fila, columna, columna]: un brillo más fuerte que la línea
    "tapadas": None,            # [columna, columna]: algo cuelga frente a la cámara
    "velocidad": None,          # mm/s reales de la banda; None = la de config.toml
    "reloj": False,             # la cámara dispara por tiempo y no por encoder
    "rueda": 1.0,               # diámetro de la rueda del encoder contra el de fábrica
    "se_pierden": 0.0,          # parte de las fotos que se pierden en el cable
    "plazo": 5.5,               # s que el PLC espera una respuesta
    "puerto_plc": 5502,         # en qué puerto contesta
}


def estado():
    ruta = AQUI / "estado.json"
    return SANO | (json.loads(ruta.read_text()) if ruta.exists() else {})


class CamaraDeHoy(CamaraSim):
    """CamaraSim con lo que le pasó a la celda. Tu programa la usa igual que la de siempre."""

    def __init__(self, cfg, semilla=0, giro=0.0):
        self.e, real = estado(), copy.deepcopy(cfg)
        if self.e["angulo_fijo"] is not None:
            real["optica"]["angulo"] = self.e["angulo_fijo"]
        real["optica"]["angulo"] += self.e["angulo_extra"] + giro
        real["optica"]["senal_ref"] *= self.e["luz"] * self.e["vidrio"]
        real["banda"]["pulso"] *= self.e["rueda"]                      # rueda chica: cada pulso es menos banda
        super().__init__(real, semilla)
        self.azar = np.random.default_rng(semilla + 1)
        if self.e["ladeo"]:
            derecha, sube = self.o.a_pixel, np.tan(np.radians(self.e["ladeo"]))

            def ladeada(y, z):
                col, fila = derecha(y, z)
                return col, fila + sube * (col - (self.c["columnas"] - 1) / 2)
            self.o.a_pixel = ladeada

    def cuadro(self, z, rho, tapado):
        e = self.e
        if e["tapadas"]:
            tapado = tapado | ((np.arange(len(tapado)) >= e["tapadas"][0]) & (np.arange(len(tapado)) < e["tapadas"][1]))
        img = super().cuadro(z, rho, tapado)
        if e["fondo"]:
            img = (img + self.rng.normal(e["fondo"], np.sqrt(e["fondo"]), img.shape)).clip(0, 255).astype(np.uint8)
        if e["reflejo"]:
            f, a, b = e["reflejo"]
            img[f:f + 3, a:b] = 220
        return img

    def posiciones(self, largo, velocidad=None, reloj=False):
        v = self.e["velocidad"]
        return super().posiciones(largo, velocidad or ((lambda s: v) if v else None), reloj or self.e["reloj"])

    def pasar(self, pieza, velocidad=None, reloj=False, margen=2.0):
        for img in super().pasar(pieza, velocidad, reloj, margen):
            if self.e["se_pierden"] and self.azar.random() < self.e["se_pierden"]:
                self.perdidos += 1
                continue
            yield img


# Programas que viajan en el kit y no se corren sueltos aquí. Lo lee correr.py
AQUI_NO = {
    "servicio": "es de la estación de base. De ahí solo se usan su ciclo() y no_te_caigas()",
    "plc_base": "es el PLC de la estación de base. El de aquí es tu Celda: uv run correr.py gemelo",
    "planta": "abre la cámara de verdad. Con la simulada, en Linux: bash planta/prueba_linux.sh ../pipeline",
}


def con_la_camara_de_hoy():
    """correr.py la llama antes de cada programa: calibra, inspecciona, arranque y los demás usan la cámara tal como está hoy."""
    sensor_sim.CamaraSim = CamaraDeHoy
    warnings.filterwarnings("ignore", "Mean of empty slice")       # una columna que nunca se vio ya sale nan: no hace falta el aviso


def camara(cfg=None, semilla=0, giro=0.0):
    """La cámara tal como está hoy. `giro`: grados de más, para ensayar un mal montaje."""
    return CamaraDeHoy(cfg or leer_config(), semilla, giro)
