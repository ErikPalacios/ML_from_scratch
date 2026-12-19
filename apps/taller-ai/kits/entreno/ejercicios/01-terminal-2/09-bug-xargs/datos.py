"""subidas/ con videos de relleno; quien vende renombró algunos y les puso espacio («video 2.mp4»)."""

import random
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    mundo.subidas(rng, carpeta / "subidas", n_publicaciones=rng.randint(10, 16), dias=3, con_espacios=rng.randint(2, 4),
                  tamanos=(20_000, 400_000))


def esperado(carpeta: Path) -> int:
    return sum(r.stat().st_size for r in (carpeta / "subidas").rglob("*.mp4"))


def respuestas(semilla: int, carpeta: Path) -> dict:
    videos = list((carpeta / "subidas").rglob("*.mp4"))
    return {"con_espacio": sum(1 for r in videos if " " in r.name), "videos": len(videos)}
