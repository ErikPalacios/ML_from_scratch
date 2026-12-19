"""Este ejercicio se pasa contestando `uv run entreno inspeccionar 01-uv-lock`. Estas pruebas revisan los datos: que las
respuestas exactas de datos.py sean las que da la terminal en tu máquina."""

import subprocess
import tomllib

import datos


def prueba_lock_es_toml(ctx):
    """uv.lock y pyproject.toml son TOML válido"""
    tomllib.loads((ctx.datos / "uv.lock").read_text())
    tomllib.loads((ctx.datos / "pyproject.toml").read_text())


def prueba_respuestas(ctx):
    """las respuestas cuadran con grep y con el TOML"""
    correctas = datos.respuestas(ctx.semilla, ctx.datos)
    lock = tomllib.loads((ctx.datos / "uv.lock").read_text())
    pyproject = tomllib.loads((ctx.datos / "pyproject.toml").read_text())
    conteo = subprocess.run(["grep", "-c", r"^\[\[package\]\]", "uv.lock"], cwd=ctx.datos, capture_output=True, text=True).stdout
    ctx.igual(int(conteo), correctas["paquetes"], "grep -c de [[package]]")
    ctx.igual(len(lock["package"]), correctas["paquetes"], "paquetes en el lock")
    ctx.igual(len(pyproject["project"]["dependencies"]), correctas["directas"], "dependencias directas")
    ctx.igual(pyproject["project"]["requires-python"], correctas["python"], "requires-python")
    pandas = [p for p in lock["package"] if p["name"] == "pandas"][0]
    ctx.igual(pandas["version"], correctas["version_pandas"], "versión de pandas")
    hoja = correctas["_vars"]["hoja"]
    padres = [p["name"] for p in lock["package"] if any(d["name"] == hoja for d in p.get("dependencies", []))]
    ctx.igual(padres, [correctas["quien_trae"]], f"quién trae a {hoja}")
