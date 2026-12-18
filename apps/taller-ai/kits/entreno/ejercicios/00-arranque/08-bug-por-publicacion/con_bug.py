"""Cuántos videos tiene cada publicación de subidas/.

Lo escribió alguien del equipo y «en su laptop funcionaba». En el servidor regresa cosas raras.
No edites este archivo: cópialo a solucion/por_publicacion.py y arréglalo ahí.
"""

from pathlib import Path


def videos_por_publicacion(carpeta: Path) -> dict[str, int]:
    conteo_por_publicacion = {}
    for ruta_video in Path(carpeta).glob("*/*/*.mp4"):
        publicacion = str(ruta_video).split("/")[2]
        conteo_por_publicacion[publicacion] = conteo_por_publicacion.get(publicacion, 0) + 1
    return conteo_por_publicacion
