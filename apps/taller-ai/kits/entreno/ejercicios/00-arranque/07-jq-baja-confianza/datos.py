"""logs/ de 4 o 5 días. Aquí el modelo duda más que de costumbre: una de cada cuatro fotos sale con prob < 0.3
(baja confianza, el umbral de Alba), cargadas hacia unas pocas categorías. Las requests que fallaron (504, 429) traen
"top1": null y "prob": null."""

import json
import random
from collections import Counter
from pathlib import Path

from entreno import mundo


def _ajustar(rng: random.Random, carpeta: Path) -> None:
    pesos = [0.72 ** n for n in range(len(mundo.CATEGORIAS))]
    orden = mundo.CATEGORIAS[:]
    rng.shuffle(orden)
    for ruta in sorted((carpeta / "logs").glob("*.jsonl")):
        eventos = [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines()]
        for evento in eventos:
            if evento["status"] == 200 and rng.random() < 0.25:
                evento["top1"] = rng.choices(orden, weights=pesos)[0]
                evento["prob"] = round(rng.uniform(0.05, 0.299), 3)
        ruta.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in eventos), encoding="utf-8")


def _cuenta(carpeta: Path) -> tuple[Counter, int]:
    cuenta, nulos = Counter(), 0
    for ruta in sorted((carpeta / "logs").glob("*.jsonl")):
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            evento = json.loads(linea)
            if evento["prob"] is None:
                nulos += 1
            elif evento["prob"] < mundo.UMBRAL_BAJA_CONFIANZA:
                cuenta[evento["top1"]] += 1
    return cuenta, nulos


def generar(semilla: int, carpeta: Path) -> None:
    intento = 0
    while True:  # conteos sin empates en los primeros 4, y más nulls que el tercer lugar (así se nota el bug)
        rng = random.Random(semilla * 1000 + intento)
        mundo.logs(rng, carpeta / "logs", dias=rng.randint(4, 5), por_dia=rng.randint(350, 500), tasa_504=rng.uniform(0.06, 0.09))
        _ajustar(rng, carpeta)
        cuenta, nulos = _cuenta(carpeta)
        top = [n for _, n in cuenta.most_common(4)]
        if len(set(top)) == 4 and nulos > top[2] and nulos not in top:
            return
        intento += 1


def esperado(carpeta: Path) -> list[str]:
    cuenta, _ = _cuenta(carpeta)
    return [f"{n} {categoria}" for categoria, n in cuenta.most_common(3)]


def respuestas(semilla: int, carpeta: Path) -> dict:
    _, nulos = _cuenta(carpeta)
    ultimo = sorted((carpeta / "logs").glob("*.jsonl"))[-1]
    primera = json.loads(ultimo.read_text(encoding="utf-8").splitlines()[0])
    return {"_vars": {"archivo": f"logs/{ultimo.name}"}, "nulos": nulos, "version": primera["model_version"]}
