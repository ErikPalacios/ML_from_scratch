"""Este ejercicio se pasa contestando `uv run entreno inspeccionar 03`. Estas pruebas revisan los datos: que las
respuestas de datos.py sean las que dan wc, head, tail y grep en tu máquina."""

import subprocess

from entreno.prueba import entorno_shell

import datos


def _correr(ctx, comando: str) -> str:
    return subprocess.run(["bash", "-c", comando], cwd=ctx.datos, capture_output=True, text=True,
                          env=entorno_shell()).stdout


def prueba_respuestas(ctx):
    """las respuestas cuadran con wc, head, tail y grep"""
    correctas = datos.respuestas(ctx.semilla, ctx.datos)
    ctx.igual(int(_correr(ctx, "wc -l < publicaciones.csv")), correctas["lineas"], "wc -l")
    ctx.igual(int(_correr(ctx, "wc -c < publicaciones.csv")), correctas["bytes_csv"], "wc -c")
    ctx.igual(_correr(ctx, "head -n 1 publicaciones.csv").count(",") + 1, correctas["columnas"], "columnas del encabezado")
    ctx.igual(_correr(ctx, "tail -n 1 publicaciones.csv").split(",")[0], correctas["ultima"], "la última fila")
    ctx.igual(int(_correr(ctx, "grep -c gratis publicaciones.csv")), correctas["con_salto"], "títulos partidos (los que encuentra /gratis)")
    ctx.igual(correctas["lineas"] - 1 - correctas["con_salto"], correctas["filas"], "líneas − encabezado − títulos partidos = filas")
    ctx.cierto(correctas["con_salto"] >= 2, "Debe haber títulos con salto de línea")
