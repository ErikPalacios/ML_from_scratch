"""subidas/ con videos de relleno, algunos .MP4 en mayúsculas, y la basura que deja macOS al copiar a una USB (._video_1.mp4, .DS_Store)."""

import random
from collections import Counter
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    mundo.subidas(rng, carpeta / "subidas", n_publicaciones=rng.randint(8, 14), dias=3, basura_mac=3, mayusculas=2,
                  tamanos=(2_000, 20_000))


def esperado(carpeta_subidas: Path) -> dict[str, int]:
    return dict(Counter(r.parent.name for r in carpeta_subidas.rglob("*") if r.is_file() and r.suffix.lower() == ".mp4" and not r.name.startswith(".")))


def respuestas(semilla: int, carpeta: Path) -> dict:
    subidas = carpeta / "subidas"
    return {
        "publicaciones": sum(1 for r in subidas.glob("*/*") if r.is_dir()),
        "basura": sum(1 for r in subidas.rglob("._*")),
        "maximo": max(esperado(subidas).values()),
    }
