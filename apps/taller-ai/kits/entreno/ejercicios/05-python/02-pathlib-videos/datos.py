"""subidas/ con carpetas por día y por publicación. Los .mp4 son de relleno (tienen tamaño, no video): aquí solo
importan las rutas. Hay nombres con espacio, algunos .MP4 en mayúsculas y la basura que deja macOS (._video_1.mp4,
.DS_Store) al copiar a una USB."""

import random
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    mundo.subidas(rng, carpeta / "subidas", n_publicaciones=rng.randint(8, 14), dias=3, con_espacios=2,
                  basura_mac=3, mayusculas=2, tamanos=(2_000, 20_000))


def esperado(carpeta_subidas: Path) -> list[str]:
    return sorted(r.relative_to(carpeta_subidas).as_posix() for r in carpeta_subidas.rglob("*")
                  if r.is_file() and r.suffix.lower() == ".mp4" and not r.name.startswith("."))


def respuestas(semilla: int, carpeta: Path) -> dict:
    subidas = carpeta / "subidas"
    return {
        "publicaciones": sum(1 for r in subidas.glob("*/*") if r.is_dir()),
        "ocultos": sum(1 for r in subidas.rglob(".*") if r.is_file()),
    }
