"""subidas/ con videos de relleno (bytes de verdad en el disco, para que du los cuente) y una nota de una sola letra."""

import random
import subprocess
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    mundo.subidas(rng, carpeta / "subidas", n_publicaciones=rng.randint(10, 16), dias=rng.randint(3, 5), con_espacios=1,
                  tamanos=(50_000, 900_000))
    (carpeta / "nota.txt").write_text("x")


def _du(carpeta: Path, *rutas: str) -> dict[str, int]:
    salida = subprocess.run(["du", "-sk", *rutas], cwd=carpeta, capture_output=True, text=True).stdout
    return {linea.split("\t", 1)[1].rstrip("/"): int(linea.split()[0]) for linea in salida.splitlines() if linea.strip()}


def esperado(carpeta: Path) -> list[tuple[int, str]]:
    dias = sorted(f"subidas/{d.name}" for d in (carpeta / "subidas").iterdir() if d.is_dir())
    ocupado = _du(carpeta, *dias)
    return [(ocupado[dia], dia) for dia in dias]


def respuestas(semilla: int, carpeta: Path) -> dict:
    montaje = subprocess.run(["df", "-P", "."], cwd=carpeta, capture_output=True, text=True).stdout.splitlines()[-1]
    # con -P cada disco va en una sola línea, y el punto de montaje es lo que queda después del «%»
    return {"total_kb": _du(carpeta, "subidas")["subidas"], "montaje": montaje.split("% ", 1)[1].strip()}
