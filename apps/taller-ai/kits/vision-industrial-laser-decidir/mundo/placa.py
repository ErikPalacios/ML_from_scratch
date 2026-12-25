"""El instrumento de la celda: le toma fotos a una placa de prueba y dice en números cómo está. Lo trae el kit.

    uv run correr.py placa                                   # la celda como está hoy
    uv run correr.py placa --refleja 0.35 --exposicion 200   # una placa que regresa un tercio de la luz, con otra exposición

La placa es plana, con un bloque de 3 mm encima en la mitad derecha. Usa tus funciones: si dicen mal, aquí también sale mal.
La foto queda en mis_fotos/placa.png.
"""
import argparse
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from geometria import leer_config, perfiles_max
from mundo import camara
from pico import UMBRAL, extraer

FOTOS, ESCALON, REFLEJA = 20, 3.0, 0.3          # cuántas fotos; mm del bloque; la parte de la luz que regresa un acero común
LLENO = 250


@dataclass
class Informe:
    brillo: float       # mediana del píxel más brillante de cada columna, en niveles
    llenas: float       # parte de las columnas que llegan a 250 o más
    fondo: float        # niveles donde no hay línea
    huecos: float       # parte de las columnas donde extraer() dijo nan
    donde: list         # [(columna, columna, brillo de su pico, fila de su pico)] de los tramos sin medida
    escalon: float      # mm que mide el bloque de 3
    da: float           # perfiles por segundo que da la cámara
    pide: float         # y los que pide la banda
    foto: np.ndarray


def _tramos(malas, foto):
    """Los pedazos seguidos de 10 columnas o más que no se midieron en dos de cada tres fotos."""
    b = np.diff(np.concatenate([[0], malas.astype(int), [0]]))
    return [(int(i), int(f) - 1, int(np.median(foto[:, i:f].max(0))), int(np.median(foto[:, i:f].argmax(0))))
            for i, f in zip(np.flatnonzero(b == 1), np.flatnonzero(b == -1)) if f - i >= 10]


def revisar(cfg=None, refleja=1.0):
    cfg = cfg or leer_config()
    cam = camara(cfg, semilla=4)
    n = cfg["optica"]["columnas"]
    plana, bloque = np.zeros(n), np.where(np.arange(n) < n // 2, 0.0, ESCALON)
    rho, nada = np.full(n, REFLEJA * refleja), np.zeros(n, bool)
    fotos = [cam.cuadro(plana, rho, nada) for _ in range(FOTOS)]
    fila, brillo, _ = (np.array(x) for x in zip(*map(extraer, fotos)))
    con = cam.cuadro(bloque, rho, nada)
    fb = extraer(con)[0]
    lado = n // 8                                # se comparan dos franjas, lejos del canto del bloque
    izq, der = fb[n // 2 - 2 * lado:n // 2 - lado], fb[n // 2 + lado:n // 2 + 2 * lado]
    mide = (np.nanmedian(izq) - np.nanmedian(der)) * cam.c["campo"] / n / np.sin(np.radians(cfg["optica"]["angulo"]))
    return Informe(float(np.median(brillo)), float(np.mean(brillo >= LLENO)), float(np.median(fotos)), float(np.mean(np.isnan(fila))),
                   _tramos(np.isnan(fila).mean(0) > 0.65, fotos[0]), float(mide), perfiles_max(cfg), cfg["banda"]["velocidad"] / cfg["banda"]["pulso"], con)


def en_palabras(tramos):
    luz = lambda v, f: f"lo más brillante vale {v} y está en la fila {f}" if v >= UMBRAL else f"no hay luz, puro fondo de {v} niveles o menos"
    return "; ".join(f"columnas {a} a {b}: ahí {luz(v, f)}" for a, b, v, f in tramos)


def guardar_png(ruta, foto):
    """Un PNG de grises, sin librerías: encabezado, los renglones comprimidos y el final."""
    filas, cols = foto.shape
    trozo = lambda tipo, d: struct.pack(">I", len(d)) + tipo + d + struct.pack(">I", zlib.crc32(tipo + d))
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_bytes(b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", cols, filas, 8, 0, 0, 0, 0))
                     + trozo(b"IDAT", zlib.compress(b"".join(b"\0" + r.tobytes() for r in foto), 6)) + trozo(b"IEND", b""))


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="uv run correr.py placa")
    a.add_argument("--refleja", type=float, default=1.0, help="cuánta luz regresa, contra un acero común: 0.5 es la mitad")
    a.add_argument("--exposicion", type=float, help="µs, solo para esta prueba; config.toml no cambia")
    a = a.parse_args()
    cfg = leer_config()
    if a.exposicion:
        cfg["optica"]["exposicion"] = a.exposicion
    r = revisar(cfg, a.refleja)
    guardar_png(Path(__file__).resolve().parent.parent / "mis_fotos" / "placa.png", r.foto)
    print(f"exposición          {cfg['optica']['exposicion']:g} µs")
    print(f"brillo de la línea  {r.brillo:.0f} niveles")
    print(f"columnas llenas     {r.llenas:.1%}")
    print(f"fondo               {r.fondo:.0f} niveles")
    print(f"huecos              {r.huecos:.1%} de las columnas" + (f" ({en_palabras(r.donde)})" if r.donde else " (regados, sin un lugar fijo)" if r.huecos > 0.02 else ""))
    print(f"bloque de 3 mm      mide {r.escalon:.2f} mm")
    print(f"ritmo               la cámara da {r.da:,.0f} perfiles por segundo y la banda pide {r.pide:,.0f}")
    print("\nLa foto está en mis_fotos/placa.png")
