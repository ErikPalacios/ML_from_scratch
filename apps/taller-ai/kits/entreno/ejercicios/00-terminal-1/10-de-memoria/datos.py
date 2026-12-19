"""Un poco de todo lo de la semana: publicaciones.csv, logs/ y subidas/ con videos de relleno de 100 KB a 1 MB."""

import random
import subprocess
from pathlib import Path

from entreno import mundo

LIMITE_KB = 500
LUNES = "logs/predicciones-2026-11-02.jsonl"


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    mundo.escribir_csv(mundo.publicaciones(rng, rng.randint(40, 90)), carpeta / "publicaciones.csv")
    mundo.logs(rng, carpeta / "logs", dias=rng.randint(2, 3), por_dia=rng.randint(80, 200))
    mundo.subidas(rng, carpeta / "subidas", n_publicaciones=rng.randint(8, 12), dias=rng.randint(3, 4), con_espacios=1,
                  tamanos=(100_000, 1_000_000))
    for ruta in (carpeta / "subidas").rglob("*.mp4"):  # lejos de la orilla de los 500 KB
        if abs(ruta.stat().st_size - LIMITE_KB * 1024) < 4096:
            mundo.relleno(ruta, LIMITE_KB * 1024 + 8192)


def esperado(carpeta: Path) -> dict:
    subidas = carpeta / "subidas"
    relativa = lambda ruta: ruta.relative_to(carpeta).as_posix()  # noqa: E731
    kb = subprocess.run(["du", "-sk", "subidas"], cwd=carpeta, capture_output=True, text=True).stdout.split()[0]
    return {
        "primeras": (carpeta / "publicaciones.csv").read_text(encoding="utf-8").splitlines()[:3],
        "lineas": len((carpeta / LUNES).read_text(encoding="utf-8").splitlines()),
        "metas": sorted(relativa(r) for r in subidas.rglob("meta.json")),
        "dias": sorted(d.name for d in subidas.iterdir() if d.is_dir()),
        "kb": int(kb),
        "pesados": sorted(relativa(r) for r in subidas.rglob("*.mp4") if r.stat().st_size > LIMITE_KB * 1024),
    }
