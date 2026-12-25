"""Una foto es una tabla de números: filas hacia abajo, columnas a la derecha, y en cada celda la luz, de 0 a 255.

Aquí está todo lo que necesitas para medir una placa a contraluz sin OpenCV: leer, recortar, revisar la luz, encontrar las
orillas con fracciones de píxel y pasar a milímetros.
"""
import numpy as np

LLENO = 250            # de aquí para arriba, el píxel ya no cabe más luz: no sabes cuánta llegó


# region tabla
def leer_pgm(ruta):
    """Lee un .pgm (P5) y regresa la foto como tabla de filas × columnas."""
    raise NotImplementedError("leer_pgm() todavía está vacía")


def recortar(foto, fila0, fila1, col0, col1):
    """La parte de la foto entre esas filas y columnas. La última no entra."""
    raise NotImplementedError("recortar() todavía está vacía")
# endregion


# region luz
def revisar_luz(foto):
    """Regresa (quemados, contraste): qué parte de los píxeles está llena, y cuántos niveles hay entre lo claro y lo oscuro."""
    raise NotImplementedError("revisar_luz() todavía está vacía")


def ruido(fotos):
    """Cuántos niveles cambia un píxel de una foto a otra, sin que nada se mueva. `fotos`: varias × filas × columnas."""
    raise NotImplementedError("ruido() todavía está vacía")


def promediar(fotos):
    """La foto promedio, con decimales."""
    raise NotImplementedError("promediar() todavía está vacía")


def borron(velocidad, exposicion, mm_por_px):
    """Cuántos píxeles se corre la pieza mientras el obturador está abierto. mm/s, µs, mm."""
    raise NotImplementedError("borron() todavía está vacía")
# endregion


# region orillas
def cruces(linea, nivel):
    """En qué columnas, con fracciones, la línea de números pasa por `nivel`. De izquierda a derecha."""
    raise NotImplementedError("cruces() todavía está vacía")


def bordes(linea):
    """La orilla izquierda y la derecha de una placa oscura sobre fondo claro. Si no hay exactamente dos, (nan, nan)."""
    raise NotImplementedError("bordes() todavía está vacía")
# endregion


# region milimetros
def escala(ancho_px, ancho_mm):
    """Cuántos milímetros vale un píxel, a partir de un bloque de medida conocida."""
    raise NotImplementedError("escala() todavía está vacía")


def medir_ancho(foto, mm_por_px):
    """Regresa (ancho, error) en milímetros. Mide renglón por renglón: el ancho es el promedio y el error, cuánto duda."""
    raise NotImplementedError("medir_ancho() todavía está vacía")


def juzgar(medidas, verdadero):
    """Regresa (sesgo, dispersión): cuánto se corre el medidor en promedio y cuánto brinca, contra una medida que ya conoces."""
    raise NotImplementedError("juzgar() todavía está vacía")
# endregion
