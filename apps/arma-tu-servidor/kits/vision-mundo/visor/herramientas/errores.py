# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14"]
# ///
"""El mismo programa, bien hecho y con cuatro errores a propósito. Cada uno se nota en la escena. Necesita la solución: solo lo
usa quien mantiene el kit. La persona ve las grabaciones, con demos/demo.py (las hace graba_demos.py).

    uv run herramientas/errores.py                  # bien hecho
    uv run herramientas/errores.py calibracion      # 1 · el peine quedó sobre una rebaba y nadie se dio cuenta
    uv run herramientas/errores.py escala           #     y la otra versión: se te olvidó el ángulo de la cámara
    uv run herramientas/errores.py pixel            # 2 · te quedaste con el píxel más brillante, sin fracciones
    uv run herramientas/errores.py escalera         #     lo mismo con el moteado del láser apagado: se ven los escalones
    uv run herramientas/errores.py disparo          # 3 · la banda va a 150 mm/s y la cámara pierde uno de cada dos disparos
    uv run herramientas/errores.py silencio         # 4 · mides bien, pero nunca contestas
    uv run herramientas/errores.py todos            # uno tras otro
"""
import sys

from _rutas import prepara

prepara()

import numpy as np

from calibra import a_mm, calibrar
from geometria import leer_config
from mide import medir
from norma import decidir
from pico import extraer
from pieza import Pieza
from sensor_sim import CamaraSim
from visor import Visor
from visor.mundo_laser import mirar, sin_moteado

NOMBRES = {"buena": "Pieza buena", "bien": "Pieza mala, bien medida", "calibracion": "El peine chueco", "escala": "Se olvidó el ángulo", "pixel": "Sin fracciones de píxel", "escalera": "Escalones de un píxel", "disparo": "Disparos perdidos", "silencio": "Nadie contesta"}


def matriz(cam, error):
    h = calibrar(cam)[0]
    if error == "calibracion":                          # un lado del peine quedó 2 mm arriba: toda altura sale inclinada
        h = h.copy()
        h[1] += 2 / 56 * h[0]
    if error == "escala":                               # alto = filas × mm por píxel, sin dividir entre el seno del ángulo
        px = cam.o.px
        h = np.array([[px, 0, -px * 719.5], [0, -px, px * 79.5], [0, 0, 1]])
    return h


def una(cam, v, error):
    h, col, paso = matriz(cam, error), np.arange(1440), 0.1
    pieza = Pieza(NOMBRES[error], [] if error == "buena" else [("socavado", 90, 130, 0.75, 1), ("poro", 200, 0.8, 1.8, 1.4)], semilla=2)
    velocidad = (lambda s: 150.0) if error == "disparo" else None
    filas = []
    for img in cam.pasar(pieza, velocidad):
        v.imagen(img)
        fila = extraer(img)[0]
        if error in ("pixel", "escalera"):
            fila = np.where(np.isfinite(fila), img.argmax(0), np.nan).astype(float)
        v.linea(fila)
        v.perfil(*a_mm(h, col, fila))
        filas.append(fila)
    m, _ = medir(np.array(filas), h, paso)
    resultado, causas = decidir(m, cam.cfg)
    print(f"{NOMBRES[error]:<26}{resultado:<12}alto {m.alto:.2f}  socavado {m.socavado:.2f}  largo {m.largo:.1f}")
    if error != "silencio":
        v.veredicto(resultado, causas, m)


if __name__ == "__main__":
    pide = sys.argv[1] if len(sys.argv) > 1 else "bien"
    if pide != "todos" and pide not in NOMBRES:
        raise SystemExit(__doc__)
    v = Visor(paso=0.1, nombre=f"errores.py {pide}")
    for e in NOMBRES if pide == "todos" else [pide]:
        camara = mirar(CamaraSim(leer_config(), semilla=3), v)
        una(sin_moteado(camara) if e == "escalera" else camara, v, e)
