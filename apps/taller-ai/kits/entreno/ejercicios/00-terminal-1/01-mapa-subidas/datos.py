"""subidas/<día>/<publicación>/ con videos de relleno, su meta.json, alguna miniatura y un archivo oculto.

Cada archivo tiene su fecha de modificación puesta a mano (con horas de diferencia), para que `ls -lt` tenga una
respuesta clara y sea la misma en cualquier máquina."""

import os
import random
from pathlib import Path

from entreno import mundo

OCULTOS = [".nomedia", ".subida.lock", ".borrador", ".pendiente"]


def _publicaciones(subidas: Path) -> list[Path]:
    return sorted(p for p in subidas.glob("*/*") if p.is_dir())


def _visibles(carpeta: Path) -> list[Path]:
    return sorted(a for a in carpeta.iterdir() if a.is_file() and not a.name.startswith("."))


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    subidas = carpeta / "subidas"
    mundo.subidas(rng, subidas, n_publicaciones=rng.randint(9, 13), dias=rng.randint(3, 5), con_espacios=1,
                  tamanos=(20_000, 600_000))
    publicaciones = _publicaciones(subidas)
    (rng.choice(publicaciones) / rng.choice(OCULTOS)).write_text("")
    base = mundo.LUNES.timestamp() + 12 * 3600
    for publicacion in publicaciones:
        archivos = sorted(a for a in publicacion.iterdir() if a.is_file())
        rng.shuffle(archivos)
        for puesto, archivo in enumerate(archivos):
            momento = base + puesto * 3600 + rng.randint(0, 1800)
            os.utime(archivo, (momento, momento))


def respuestas(semilla: int, carpeta: Path) -> dict:
    rng = random.Random(semilla * 7 + 1)
    subidas = carpeta / "subidas"
    dias = sorted(d for d in subidas.iterdir() if d.is_dir())
    publicaciones = _publicaciones(subidas)
    con_oculto = next(p for p in publicaciones if any(a.name.startswith(".") for a in p.iterdir()))
    oculto = next(a.name for a in con_oculto.iterdir() if a.name.startswith("."))
    otras = [p for p in publicaciones if p != con_oculto]
    elegida = rng.choice([p for p in otras if len(_visibles(p)) >= 3] or otras)
    dia = rng.choice(dias)
    archivos = _visibles(elegida)
    return {
        "dias": len(dias),
        "publicaciones_dia": sum(1 for p in dia.iterdir() if p.is_dir()),
        "mas_pesado": max(archivos, key=lambda a: a.stat().st_size).name,
        "mas_reciente": max(archivos, key=lambda a: a.stat().st_mtime).name,
        "bytes_meta": (elegida / "meta.json").stat().st_size,
        "oculto": oculto,
        "_vars": {"dia": dia.name, "dia_elegida": elegida.parent.name, "elegida": elegida.name,
                  "dia_oculto": con_oculto.parent.name, "con_oculto": con_oculto.name},
    }
