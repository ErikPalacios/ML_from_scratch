"""Pasa piezas por tu programa: fotos, línea, nube, medidas y veredicto. Lo trae el kit.

    python3 visor/servidor.py --abrir          # en una terminal, si quieres verlas
    uv run correr.py lote                      # las seis piezas de prueba, de 60 mm cada una
    uv run correr.py lote --pieza 2            # solo una
    uv run correr.py lote --pieza 2 --chueco   # como si el peine hubiera estado chueco el día que calibraste

Y piezas tuyas, con los defectos que quieras (todo en mm; puedes repetir --defecto):

    uv run correr.py lote --defecto "socavado 20 40 0.6 1"      de dónde a dónde, hondo, lado (1 derecho, -1 izquierdo)
                                                                empieza y acaba en rampa: con menos de 4 mm de largo no llega a lo hondo que pides
    uv run correr.py lote --defecto "poro 30 0.5 1.8 1.4"       en qué mm, a cuánto del centro, diámetro, hondo
    uv run correr.py lote --defecto "falta 25 33"               de dónde a dónde no hay soldadura
    uv run correr.py lote --defecto "hollín 18 42 4.5 7.5"      de dónde a dónde, y entre qué distancias del centro

Dibuja y mide con lo que ya escribiste. Si algo falta, te dice qué.
"""
import argparse
import time

import numpy as np

import pico
from geometria import leer_config
from mundo import camara
from patron import con_formula, guardada
from pieza import Pieza

LARGO, RITMO = 60.0, 0.010                     # mm de cada pieza; segundos por foto cuando el visor está prendido
LOTE = [                                       # (la pieza, lo que le toca)
    (Pieza("buena", largo=LARGO), "OK"),
    (Pieza("mordida que casi pasa", [("socavado", 20, 40, 0.47, 1)], largo=LARGO), "NG"),
    (Pieza("mordida honda", [("socavado", 20, 40, 0.75, 1)], largo=LARGO), "NG"),
    (Pieza("con un poro", [("poro", 30, 0.5, 1.8, 1.4)], largo=LARGO), "NG"),
    (Pieza("falta soldadura", [("falta", 25, 33)], largo=LARGO), "NG"),
    (Pieza("mordida bajo hollín", [("socavado", 20, 40, 0.9, 1), ("hollín", 18, 42, 4.5, 7.5)], largo=LARGO), "SIN MEDIDA"),
]
CUANTOS = {"socavado": 4, "poro": 4, "falta": 2, "hollín": 4}


def tu_config():
    """config.toml, con el largo de estas piezas, que son cortas para no tardar."""
    cfg = leer_config()
    cfg["pieza"]["largo"] = LARGO
    return cfg


def filas_de(cam, pieza, mira=None):
    """La fila de la línea en cada foto de la pieza. `mira(img, fila)` se llama con cada una."""
    filas = []
    for img in cam.pasar(pieza):
        fila = pico.extraer(img)[0]
        filas.append(fila)
        if mira:
            mira(img, fila)
    return np.array(filas)


def chueca(h):
    """Un lado del peine estaba 2 mm más arriba, sobre una rebaba, y nadie se dio cuenta. Toda altura sale inclinada."""
    h = h.copy()
    h[1] += 2 / 56 * h[0]
    return h


def _defecto(texto):
    que, *n = texto.replace(",", " ").split()
    que = {"hollin": "hollín"}.get(que, que)
    try:
        n = [float(x) for x in n]
    except ValueError:
        n = []
    if CUANTOS.get(que) != len(n):
        raise argparse.ArgumentTypeError(f"no entiendo «{texto}». Ejemplo: \"socavado 20 40 0.6 1\". Mira los cuatro tipos con uv run correr.py lote --help")
    if que == "socavado" and n[3] not in (1, -1):
        raise argparse.ArgumentTypeError("el último número del socavado es el lado: 1 derecho o -1 izquierdo")
    return (que, *n)


def _visor():
    from visor import Visor
    from visor.mundo_laser import mirar
    v = Visor(paso=0.1, nombre="lote")
    return v, (lambda cam: mirar(cam, v)) if v.abierto else (lambda cam: cam)


def _nube_en_vivo(cfg, h):
    """Cómo se dibuja cada perfil: con tu nube(); si falta, con a_mm(); si tampoco, con la fórmula de antes."""
    from calibra import a_mm
    from mide import Y, nube
    col, f = np.arange(cfg["optica"]["columnas"]), con_formula(cfg)
    prueba = np.full(len(col), 79.5)
    if h is not None:
        for como, g in (("tu nube()", lambda fila: (Y, nube(fila[None], h)[0])), ("tu a_mm(). Falta nube()", lambda fila: a_mm(h, col, fila))):
            try:
                g(prueba)
                return como, g
            except NotImplementedError:
                pass
    return "la fórmula de la estación anterior: falta " + ("tu calibración" if h is None else "tu a_mm()"), lambda fila: f(col, fila)


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="uv run correr.py lote", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--pieza", type=int, choices=range(1, 7), help="solo ésta, del 1 al 6")
    a.add_argument("--defecto", type=_defecto, action="append", metavar="\"TIPO números\"", help="una pieza tuya, con este defecto")
    a.add_argument("--alto", type=float, default=1.5, help="mm de alto del cordón de tu pieza")
    a.add_argument("--chueco", action="store_true", help="inclina tu calibración, sin tocar la que guardaste")
    a = a.parse_args()
    cfg, h = tu_config(), guardada()
    if a.chueco:
        if h is None:
            raise SystemExit("Primero hace falta una calibración que enchuecar: uv run correr.py calibra")
        h = chueca(h)
    if a.defecto or a.alto != 1.5:
        van = [(0, Pieza("tu pieza", a.defecto or [], alto=a.alto, largo=LARGO), None)]
    else:
        van = [(i, *x) for i, x in enumerate(LOTE, 1) if a.pieza in (None, i)]
    como, dibuja = _nube_en_vivo(cfg, h)
    v, mirar = _visor()
    if not v.abierto:
        print("El visor no está prendido, así que nadie lo va a ver. Para verlo: python3 visor/servidor.py --abrir, en otra terminal\n")
    falta = None if h is not None else "falta la calibración: uv run correr.py calibra"
    for i, pieza, toca in van:
        cam, reloj = mirar(camara(cfg, semilla=20 + i)), [time.monotonic()]

        def mira(img, fila):
            reloj[0] = max(time.monotonic(), reloj[0] + RITMO)
            time.sleep(max(0, reloj[0] - time.monotonic()))
            v.imagen(img)
            v.linea(fila)
            v.perfil(*dibuja(fila))
        filas = filas_de(cam, pieza, mira if v.abierto else None)
        print(f"{i or '·'}  {pieza.nombre}")
        if falta:
            continue
        try:
            from mide import medir
            m, _ = medir(filas, h, cfg["banda"]["pulso"])
        except NotImplementedError as e:
            falta = str(e)
            continue
        print(f"   largo {m.largo:.1f} · alto {m.alto:.2f} · ancho {m.ancho:.2f} · socavado {m.socavado:.2f} · poro {m.poro:.2f} · sin soldar {m.sin_soldar:.1f} · orilla sin ver {m.invalidos_pie:.0%}")
        try:
            from norma import decidir
            resultado, causas = decidir(m, cfg, 0)
        except NotImplementedError as e:
            falta = str(e)
            continue
        v.veredicto(resultado, causas, m)
        print(f"   {resultado}" + (f": {'; '.join(causas)}" if causas else "") + (f"   ← le tocaba {toca}" if toca and toca != resultado else ""))
    print(f"\nLa nube se dibuja con {como}." if falta or v.abierto else "", end="\n" if falta or v.abierto else "")
    if falta:
        print(f"Para llegar más lejos: {falta}")
