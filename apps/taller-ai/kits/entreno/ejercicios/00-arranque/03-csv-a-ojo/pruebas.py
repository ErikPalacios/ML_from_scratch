"""Este ejercicio se pasa contestando `uv run entreno inspeccionar 03`. Estas pruebas revisan los datos: que las
respuestas de datos.py sean las que dan wc, tail y pandas en tu máquina."""

import subprocess

import pandas as pd

import datos


def _correr(ctx, comando: str) -> str:
    return subprocess.run(["bash", "-c", comando], cwd=ctx.datos, capture_output=True, text=True).stdout


def prueba_respuestas(ctx):
    """las respuestas cuadran con wc, tail y pandas"""
    correctas = datos.respuestas(ctx.semilla, ctx.datos)
    ctx.igual(int(_correr(ctx, "wc -l < publicaciones.csv")), correctas["lineas"], "wc -l")
    ctx.igual(int(_correr(ctx, "wc -c < publicaciones.csv")), correctas["bytes_csv"], "wc -c del CSV")
    ctx.igual(int(_correr(ctx, "wc -c < publicaciones.parquet")), correctas["bytes_parquet"], "wc -c del Parquet")
    ctx.igual(_correr(ctx, "tail -n 1 publicaciones.csv").split(",")[0], correctas["ultima"], "la última fila")
    tabla = pd.read_csv(ctx.datos / "publicaciones.csv")
    ctx.igual(len(tabla), correctas["filas"], "filas según pandas")
    ctx.igual(len(pd.read_parquet(ctx.datos / "publicaciones.parquet")), correctas["filas"], "filas del Parquet")
    ctx.cierto(correctas["lineas"] > correctas["filas"] + 1, "Debe haber títulos con salto de línea")
