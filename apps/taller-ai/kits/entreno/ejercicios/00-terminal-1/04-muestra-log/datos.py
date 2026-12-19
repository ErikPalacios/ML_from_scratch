"""logs/predicciones-AAAA-MM-DD.jsonl: el log del clasificador de Alba, un archivo por día, una línea por foto."""

import json
import random
from pathlib import Path

from entreno import mundo

LUNES = "logs/predicciones-2026-11-02.jsonl"


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    mundo.logs(rng, carpeta / "logs", dias=rng.randint(3, 5), por_dia=rng.randint(150, 400))


def esperado(carpeta: Path) -> dict:
    lineas = (carpeta / LUNES).read_text(encoding="utf-8").splitlines()
    return {"primera": lineas[0], "ultimas": lineas[-3:], "cuantas": len(lineas)}


def respuestas(semilla: int, carpeta: Path) -> dict:
    archivos = sorted((carpeta / "logs").glob("*.jsonl"))
    return {
        "archivos": len(archivos),
        "lineas_ultimo": len(archivos[-1].read_text(encoding="utf-8").splitlines()),
        "status_ultima": json.loads((carpeta / LUNES).read_text(encoding="utf-8").splitlines()[-1])["status"],
    }
