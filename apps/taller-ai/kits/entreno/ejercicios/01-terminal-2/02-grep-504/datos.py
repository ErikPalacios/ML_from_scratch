"""logs/ con un archivo JSON lines por día: una línea por foto que clasificó el modelo de Alba (o por request que
falló). El texto 504 aparece también donde no es el estado: en algunos request_id y en latencias de 504 ms."""

import json
import random
from pathlib import Path

from entreno import mundo


def generar(semilla: int, carpeta: Path) -> None:
    rng = random.Random(semilla)
    mundo.logs(rng, carpeta / "logs", dias=3, por_dia=rng.randint(300, 500), tasa_504=rng.uniform(0.03, 0.08))


def _cargar(ruta: Path) -> list[dict]:
    return [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines()]


def esperado(carpeta: Path) -> list[str]:
    return [f"logs/{r.name}:{sum(1 for e in _cargar(r) if e['status'] == 504)}" for r in sorted((carpeta / "logs").glob("*.jsonl"))]


def respuestas(semilla: int, carpeta: Path) -> dict:
    primero = sorted((carpeta / "logs").glob("*.jsonl"))[0]
    texto = primero.read_text(encoding="utf-8")
    return {
        "_vars": {"archivo": f"logs/{primero.name}"},
        "lineas": texto.count("\n"),
        "con_504": sum(1 for l in texto.splitlines() if "504" in l),
        "estados": len({e["status"] for e in _cargar(primero)}),
    }
