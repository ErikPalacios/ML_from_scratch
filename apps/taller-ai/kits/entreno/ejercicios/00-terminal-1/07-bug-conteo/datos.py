"""subidas/ con videos de relleno: unos terminan en .MP4 y una publicación trae uno que se llama muestra.mp4.
En la carpeta de datos, junto a subidas/, alguien dejó otro muestra.mp4: es el que dispara el bug."""

import random
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    subidas = carpeta / "subidas"
    mundo.subidas(rng, subidas, n_publicaciones=rng.randint(10, 16), dias=3, con_espacios=1, mayusculas=rng.randint(2, 4),
                  tamanos=(4_000, 20_000), otros_archivos=False)
    publicacion = rng.choice(sorted(p for p in subidas.glob("*/*") if p.is_dir()))
    mundo.relleno(publicacion / "muestra.mp4", rng.randint(4_000, 20_000))
    mundo.relleno(carpeta / "muestra.mp4", 12_000)


def _videos(carpeta: Path) -> list[Path]:
    return [r for r in (carpeta / "subidas").rglob("*") if r.is_file() and r.suffix.lower() == ".mp4"]


def esperado(carpeta: Path) -> int:
    return len(_videos(carpeta))


def solo_minusculas(carpeta: Path) -> int:
    return sum(1 for r in _videos(carpeta) if r.suffix == ".mp4")


def respuestas(semilla: int, carpeta: Path) -> dict:
    return {"aqui": "muestra.mp4", "mayusculas": esperado(carpeta) - solo_minusculas(carpeta)}
