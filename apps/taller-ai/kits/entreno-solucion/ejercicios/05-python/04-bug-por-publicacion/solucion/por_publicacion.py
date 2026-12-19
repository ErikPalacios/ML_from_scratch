from pathlib import Path


def videos_por_publicacion(carpeta: Path) -> dict[str, int]:
    conteo_por_publicacion = {}
    for ruta_video in Path(carpeta).rglob("*"):
        if not ruta_video.is_file() or ruta_video.suffix.lower() != ".mp4" or ruta_video.name.startswith("."):
            continue
        publicacion = ruta_video.parent.name
        conteo_por_publicacion[publicacion] = conteo_por_publicacion.get(publicacion, 0) + 1
    return conteo_por_publicacion
