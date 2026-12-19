from pathlib import Path


def listar_videos(carpeta) -> list[str]:
    raiz = Path(carpeta)
    videos = [
        ruta.relative_to(raiz).as_posix()
        for ruta in raiz.rglob("*")
        if ruta.is_file() and ruta.suffix.lower() == ".mp4" and not ruta.name.startswith(".")
    ]
    return sorted(videos)
