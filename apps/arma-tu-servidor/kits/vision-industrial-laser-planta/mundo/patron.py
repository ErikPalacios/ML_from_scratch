"""El bloque patrón: algo cuya medida ya sabes, para saber si el medidor dice la verdad. Lo trae el kit.

    uv run correr.py patron              # la celda como está hoy
    uv run correr.py patron --giro 1     # como si la cámara hubiera quedado atornillada un grado chueca

Mide dos veces lo mismo: con la fórmula de la estación anterior, que le cree a config.toml, y con tu calibración guardada, si
ya la hiciste. El bloque mide 3.000 mm, y la placa de abajo es plana.
"""
import argparse
import json
from dataclasses import dataclass

import numpy as np

from geometria import leer_config
from mundo import camara

FOTOS, BLOQUE = 60, 3.0                # con 60 fotos promediadas el grano del láser casi se borra; mm del bloque


@dataclass
class Informe:
    bloque: float       # mm que mide el bloque de 3, contra la placa que tiene a los lados
    abajo: float        # mm que mide un escalón de 3 hacia abajo
    ancho: float        # mm que mediría a lo ancho algo de 40 mm que está a 3 mm de altura
    ladeo: float        # mm que la orilla derecha de una placa plana sale más arriba que la izquierda (de y = −30 a +30)


def con_formula(cfg):
    """La cuenta de la estación anterior: filas × lo que vale una fila. No sabe de perspectiva ni de golpes."""
    from geometria import Optica
    o, c = Optica(cfg["optica"]), cfg["optica"]
    return lambda col, fila: ((col - (c["columnas"] - 1) / 2) * o.px, ((c["filas"] - 1) / 2 - fila) * o.fila_mm)


def con_calibracion(h):
    from calibra import a_mm
    return lambda col, fila: a_mm(h, col, fila)


def guardada():
    """La matriz que guardó `uv run correr.py calibra`, o None."""
    from calibra import SALIDA
    return np.array(json.loads(SALIDA.read_text())["h"]) if SALIDA.exists() else None


def fotos(cfg=None, giro=0.0):
    """La fila de la línea en tres placas de prueba: plana, con el bloque encima y con un escalón hacia abajo."""
    from calibra import tomar
    cfg = cfg or leer_config()
    cam = camara(cfg, semilla=6, giro=giro)
    encima = np.abs(cam.y) < 12
    return cam, [tomar(cam, z, FOTOS) for z in (np.zeros(len(cam.y)), np.where(encima, BLOQUE, 0.0), np.where(encima, -BLOQUE, 0.0))]


def medir_patron(cam, tomas, pasa):
    """`pasa(columnas, filas)` da (y, z) en mm."""
    col, plana, bloque, hoyo = np.arange(len(cam.y)), *tomas
    y, z = pasa(col, plana)
    ok = np.isfinite(z) & (np.abs(y) < 31)
    pendiente = np.polyfit(y[ok], z[ok], 1)[0]
    alto = []
    for t in (bloque, hoyo):
        y, z = pasa(col, t)
        alto.append(np.nanmean(z[np.abs(y) < 9]) - (np.nanmean(z[(y > 15) & (y < 21)]) + np.nanmean(z[(y < -15) & (y > -21)])) / 2)
    a, b = cam.o.a_pixel(np.array([-20.0, 20.0]), np.array([BLOQUE, BLOQUE]))
    y = pasa(a, b)[0]
    return Informe(float(alto[0]), float(-alto[1]), float(y[1] - y[0]), float(pendiente * 60))


def angulo_que_dice(h, cfg):
    """A cuántos grados estaba la cámara cuando se calibró: sale de la propia matriz (px ÷ lo que vale una fila = seno)."""
    c = cfg["optica"]
    x, f = (c["columnas"] - 1) / 2, (c["filas"] - 1) / 2
    pasa = con_calibracion(h)
    ancho = pasa(x + 1, f)[0] - pasa(x - 1, f)[0]
    alto = pasa(x, f - 1)[1] - pasa(x, f + 1)[1]
    return float(np.degrees(np.arcsin(np.clip(ancho / alto, -1, 1))))


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="uv run correr.py patron")
    a.add_argument("--giro", type=float, default=0.0, help="grados que la cámara quedó chueca al atornillarla; config.toml no se entera")
    a = a.parse_args()
    cfg, h = leer_config(), guardada()
    cam, tomas = fotos(cfg, a.giro)
    r = [medir_patron(cam, tomas, con_formula(cfg))]
    try:
        r += [medir_patron(cam, tomas, con_calibracion(h))] if h is not None else []
    except NotImplementedError:
        h = None
    print(f"{'':34}{'la fórmula':>12}" + (f"{'tu calibración':>17}" if h is not None else ""))
    for que, k in (("bloque de 3 mm, hacia arriba", "bloque"), ("escalón de 3 mm, hacia abajo", "abajo"), ("40 mm a lo ancho, a 3 de altura", "ancho"), ("placa plana, de lado a lado", "ladeo")):
        print(f"{que:<34}" + "".join(f"{(f'{getattr(x, k):+.3f}' if k == 'ladeo' else f'{getattr(x, k):.3f}'):>{12 + 5 * i}}" for i, x in enumerate(r)) + " mm")
    print(f"\nconfig.toml dice que la cámara está a {cfg['optica']['angulo']:.1f}°.", end=" ")
    if h is not None:
        print(f"Cuando se guardó la calibración, estaba a {angulo_que_dice(h, cfg):.1f}°.")
    else:
        print("Todavía no hay una calibración guardada.")
