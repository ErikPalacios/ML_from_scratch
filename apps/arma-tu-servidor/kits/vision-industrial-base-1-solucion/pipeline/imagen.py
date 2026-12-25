"""Una foto es una tabla de números: filas hacia abajo, columnas a la derecha, y en cada casilla la luz, de 0 a 255.

Aquí está todo lo que necesitas para medir una placa a contraluz sin OpenCV: leer, recortar, revisar la luz, encontrar las
orillas con fracciones de píxel y pasar a milímetros.
"""
import numpy as np

LLENO = 250            # de aquí para arriba, el píxel ya no cabe más luz: no sabes cuánta llegó


# region tabla
def leer_pgm(ruta):
    """Lee un .pgm (P5) y regresa la foto como tabla de filas × columnas."""
    datos = open(ruta, "rb").read()
    campos, i = [], 0
    while len(campos) < 4:                                  # P5, columnas, filas y tope, separados por espacios o renglones
        while datos[i:i + 1].isspace():
            i += 1
        if datos[i:i + 1] == b"#":                          # un comentario llega hasta el fin del renglón
            i = datos.index(b"\n", i)
            continue
        fin = i
        while not datos[fin:fin + 1].isspace():
            fin += 1
        campos.append(datos[i:fin])
        i = fin
    if campos[0] != b"P5" or campos[3] != b"255":
        raise ValueError(f"{ruta} no es un PGM de 8 bits")
    columnas, filas = int(campos[1]), int(campos[2])
    return np.frombuffer(datos, np.uint8, filas * columnas, i + 1).reshape(filas, columnas).copy()


def recortar(foto, fila0, fila1, col0, col1):
    """La parte de la foto entre esas filas y columnas. La última no entra."""
    filas, columnas = foto.shape
    if not (0 <= fila0 < fila1 <= filas and 0 <= col0 < col1 <= columnas):
        raise ValueError(f"el recorte [{fila0}:{fila1}, {col0}:{col1}] no cabe en una foto de {filas} × {columnas}")
    return foto[fila0:fila1, col0:col1].copy()
# endregion


# region luz
def revisar_luz(foto):
    """Regresa (quemados, contraste): qué parte de los píxeles está llena, y cuántos niveles hay entre lo claro y lo oscuro."""
    oscuro, claro = np.percentile(foto, [5, 95])
    return float(np.mean(foto >= LLENO)), float(claro - oscuro)


def ruido(fotos):
    """Cuántos niveles cambia un píxel de una foto a otra, sin que nada se mueva. `fotos`: varias × filas × columnas."""
    return float(np.sqrt(np.mean(np.var(np.asarray(fotos, np.float64), axis=0, ddof=1))))


def promediar(fotos):
    """La foto promedio, con decimales."""
    return np.mean(np.asarray(fotos, np.float64), axis=0)


def borron(velocidad, exposicion, mm_por_px):
    """Cuántos píxeles se corre la pieza mientras la cámara junta luz. mm/s, µs, mm."""
    return velocidad * exposicion / 1e6 / mm_por_px
# endregion


# region orillas
def cruces(linea, nivel):
    """En qué columnas, con fracciones, la línea de números pasa por `nivel`. De izquierda a derecha."""
    linea = np.asarray(linea, np.float64)
    arriba = linea >= nivel
    i = np.flatnonzero(arriba[:-1] != arriba[1:])
    return i + (nivel - linea[i]) / (linea[i + 1] - linea[i])


def bordes(linea):
    """La orilla izquierda y la derecha de una placa oscura sobre fondo claro. Si no hay exactamente dos, (nan, nan)."""
    oscuro, claro = np.percentile(linea, [5, 95])
    c = cruces(linea, (oscuro + claro) / 2)
    if claro - oscuro < 30 or len(c) != 2 or linea[0] < (oscuro + claro) / 2:
        return float("nan"), float("nan")
    return float(c[0]), float(c[1])
# endregion


# region milimetros
def escala(ancho_px, ancho_mm):
    """Cuántos milímetros vale un píxel, a partir de un bloque de medida conocida."""
    if not ancho_px > 0:                                    # también atrapa un nan
        raise ValueError("el bloque no se dejó medir: no se puede sacar la escala")
    return ancho_mm / ancho_px


def medir_ancho(foto, mm_por_px):
    """Regresa (ancho, error) en milímetros. Mide renglón por renglón: el ancho es el promedio y el error, cuánto duda."""
    orillas = np.array([bordes(renglon) for renglon in foto])
    anchos = orillas[:, 1] - orillas[:, 0]
    anchos = anchos[np.isfinite(anchos)]
    if len(anchos) < len(foto) / 2:                         # más de la mitad de los renglones no se dejó medir
        return float("nan"), float("nan")
    return float(anchos.mean() * mm_por_px), float(anchos.std(ddof=1) / np.sqrt(len(anchos)) * mm_por_px)


def juzgar(medidas, verdadero):
    """Regresa (sesgo, dispersión): cuánto se corre el medidor en promedio y cuánto brinca, contra una medida que ya conoces."""
    medidas = np.asarray(medidas, np.float64)
    return float(medidas.mean() - verdadero), float(medidas.std(ddof=1))
# endregion
