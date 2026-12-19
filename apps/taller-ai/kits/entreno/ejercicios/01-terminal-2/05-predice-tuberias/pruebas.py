"""Este ejercicio se pasa prediciendo todo con `uv run entreno predecir 05-predice-tuberias`. Estas pruebas revisan que cada comando
de preguntas.yaml corra en tu máquina y dé siempre lo mismo (si no, no se puede predecir)."""

import subprocess
from pathlib import Path

import yaml

from entreno.prueba import entorno_shell


def prueba_comandos_estables(ctx):
    """cada comando corre y da lo mismo dos veces"""
    items = yaml.safe_load((Path(__file__).parent / "preguntas.yaml").read_text())["predecir"]
    for item in items:
        salidas = []
        for _ in range(2):
            proceso = subprocess.run(["bash", "-c", item["codigo"]], cwd=ctx.datos, capture_output=True, text=True,
                                     env=entorno_shell())
            salidas.append(proceso.stdout)
        ctx.igual(salidas[0], salidas[1], f"«{item['codigo']}» debe dar lo mismo dos veces")
        ctx.cierto(salidas[0].strip() != "", f"«{item['codigo']}» no imprime nada en stdout")
