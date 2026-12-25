# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0"]
# ///
"""Toma fotos con la cámara de hoy, las guarda y te enseña un renglón de números. Lo trae el kit.

    uv run correr.py foto                  # una placa de 50 mm
    uv run correr.py foto --bloque         # el bloque patrón
    uv run correr.py foto --fotos 16       # varias seguidas

Quedan en mis_fotos/: el .png se abre con doble clic; el .pgm es el que lee tu programa. Son la misma foto.
"""
import argparse
import struct
import sys
import zlib
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
from camara_base import guardar_pgm  # noqa: E402

CARPETA = Path(__file__).resolve().parent.parent / "mis_fotos"


def guardar_png(ruta, foto):
    """Un PNG de grises, sin librerías: encabezado, los renglones comprimidos y el final."""
    filas, cols = foto.shape
    trozo = lambda tipo, d: struct.pack(">I", len(d)) + tipo + d + struct.pack(">I", zlib.crc32(tipo + d))
    renglones = b"".join(b"\0" + r.tobytes() for r in foto)
    ruta.write_bytes(b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", cols, filas, 8, 0, 0, 0, 0)) + trozo(b"IDAT", zlib.compress(renglones, 6)) + trozo(b"IEND", b""))


def tabla_corta(foto):
    """La fila de en medio, una columna de cada cien: para ver una foto como números."""
    f = len(foto) // 2
    return (f"la fila {f}, una columna de cada cien (0 es negro y 255 es lo más claro que cabe):\n"
            + "columna " + "".join(f"{c:>5}" for c in range(0, foto.shape[1], 100)) + "\nluz     " + "".join(f"{v:>5}" for v in foto[f, ::100]))


def guardar_fotos(fotos, nombre):
    """Guarda todas en .pgm y la primera también en .png. Regresa las rutas de los .pgm."""
    CARPETA.mkdir(exist_ok=True)
    for vieja in CARPETA.glob(f"{nombre}-[0-9]*.p[gn][mg]"):
        vieja.unlink()
    rutas = [CARPETA / f"{nombre}-{i:02d}.pgm" for i in range(1, len(fotos) + 1)]
    for ruta, foto in zip(rutas, fotos):
        guardar_pgm(ruta, foto)
    guardar_png(rutas[0].with_suffix(".png"), fotos[0])
    return rutas


if __name__ == "__main__":
    from mundo import camara, foto_del_bloque, leer_config
    a = argparse.ArgumentParser(prog="uv run correr.py foto")
    a.add_argument("--bloque", action="store_true", help="el bloque patrón en vez de la placa")
    a.add_argument("--fotos", type=int, default=1, help="cuántas")
    a = a.parse_args()
    cam = camara(leer_config())
    fotos = [foto_del_bloque(cam) if a.bloque else cam.foto(50.0) for _ in range(max(a.fotos, 1))]
    rutas = guardar_fotos(fotos, "bloque" if a.bloque else "placa")
    n, (filas, cols) = len(fotos), fotos[0].shape
    print(f"{n} {'foto' if n == 1 else 'fotos'} de {filas} filas × {cols} columnas, en mis_fotos/. Ábrela: mis_fotos/{rutas[0].stem}.png\n")
    print(tabla_corta(fotos[0]))
