"""publicaciones.csv: una exportación de publicaciones de Alba. Algunos títulos traen un salto de línea adentro
(quien vende pegó dos renglones); el CSV los guarda entre comillas, y por eso `wc -l` cuenta de más."""

import csv
import random
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    filas = mundo.publicaciones(rng, rng.randint(150, 400), multilinea=rng.randint(2, 5))
    mundo.escribir_csv(filas, carpeta / "publicaciones.csv")


def respuestas(semilla: int, carpeta: Path) -> dict:
    ruta_csv = carpeta / "publicaciones.csv"
    with ruta_csv.open(newline="", encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))
    return {
        "columnas": len(filas[0]),
        "lineas": ruta_csv.read_bytes().count(b"\n"),
        "con_salto": sum(1 for fila in filas if "\n" in fila["titulo"]),
        "filas": len(filas),
        "ultima": filas[-1]["publicacion_id"],
        "bytes_csv": ruta_csv.stat().st_size,
    }
