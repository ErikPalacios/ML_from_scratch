"""publicaciones.csv y publicaciones.parquet: las mismas publicaciones de Alba en dos formatos. Algunos títulos traen
un salto de línea adentro (quien vende pegó dos renglones); el CSV los guarda entre comillas."""

import csv
import random
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    filas = mundo.publicaciones(rng, rng.randint(150, 400), multilinea=rng.randint(2, 5))
    mundo.escribir_csv(filas, carpeta / "publicaciones.csv")
    mundo.escribir_parquet(filas, carpeta / "publicaciones.parquet")


def respuestas(semilla: int, carpeta: Path) -> dict:
    ruta_csv = carpeta / "publicaciones.csv"
    with ruta_csv.open(newline="", encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))
    return {
        "lineas": ruta_csv.read_bytes().count(b"\n"),
        "filas": len(filas),
        "ultima": filas[-1]["publicacion_id"],
        "columnas": len(filas[0]),
        "bytes_csv": ruta_csv.stat().st_size,
        "bytes_parquet": (carpeta / "publicaciones.parquet").stat().st_size,
    }
