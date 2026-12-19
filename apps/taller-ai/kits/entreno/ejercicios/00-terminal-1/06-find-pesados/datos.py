"""subidas/ con videos de relleno de 100 KB a 1 MB (bytes de verdad en el disco, para que du los cuente)."""

import random
import subprocess
from pathlib import Path

from entreno import mundo

LIMITE_KB = 500


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    mundo.subidas(rng, carpeta / "subidas", n_publicaciones=rng.randint(10, 16), dias=rng.randint(3, 5), con_espacios=1,
                  tamanos=(100_000, 1_000_000))
    # lejos de la orilla: find redondea a KB y nadie debería depender de ese redondeo aquí
    for ruta in (carpeta / "subidas").rglob("*.mp4"):
        if abs(ruta.stat().st_size - LIMITE_KB * 1024) < 4096:
            mundo.relleno(ruta, LIMITE_KB * 1024 + 8192)


def esperado(carpeta: Path) -> list[str]:
    return sorted(r.relative_to(carpeta).as_posix() for r in (carpeta / "subidas").rglob("*.mp4")
                  if r.stat().st_size > LIMITE_KB * 1024)


def respuestas(semilla: int, carpeta: Path) -> dict:
    subidas = carpeta / "subidas"
    dias = sorted(r.name for r in subidas.iterdir() if r.is_dir())
    salida = subprocess.run(["du", "-sk", *dias], cwd=subidas, capture_output=True, text=True).stdout
    ocupado = {linea.split()[1]: int(linea.split()[0]) for linea in salida.splitlines()}
    return {
        "dias": len(dias),
        "dia_mas_pesado": max(ocupado, key=ocupado.get),
        "videos": sum(1 for _ in subidas.rglob("*.mp4")),
    }
