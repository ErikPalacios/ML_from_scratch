"""Un proyecto chico de Alba con su pyproject.toml y su uv.lock. Las versiones cambian con la semilla.

El lock es sintético (no se instala), pero tiene la misma forma que el que escribe uv: un bloque [[package]] por
paquete, con su versión exacta, de dónde viene y de qué depende.
"""

import hashlib
import random
from pathlib import Path

PAQUETES = {  # nombre: (versiones posibles, dependencias)
    "pandas": (["2.2.3", "2.3.1", "2.3.3", "3.0.0"], ["numpy", "python-dateutil", "tzdata"]),
    "numpy": (["1.26.4", "2.1.3", "2.2.6", "2.3.4"], []),
    "python-dateutil": (["2.9.0.post0"], ["six"]),
    "six": (["1.17.0"], []),
    "tzdata": (["2025.2", "2025.3"], []),
    "rich": (["13.9.4", "14.1.0", "14.2.0"], ["markdown-it-py", "pygments"]),
    "markdown-it-py": (["3.0.0", "4.0.0"], ["mdurl"]),
    "mdurl": (["0.1.2"], []),
    "pygments": (["2.19.1", "2.19.2"], []),
    "pyyaml": (["6.0.2", "6.0.3"], []),
    "typer": (["0.15.4", "0.20.0"], ["click", "rich", "shellingham", "typing-extensions"]),
    "click": (["8.1.8", "8.3.1"], []),
    "shellingham": (["1.5.4"], []),
    "typing-extensions": (["4.14.1", "4.15.0"], []),
    "pillow": (["11.3.0", "12.0.0"], []),
}
MINIMOS = {"pandas": ">=2.2", "rich": ">=13", "pyyaml": ">=6", "typer": ">=0.12", "pillow": ">=11"}
PROYECTOS = ["inventario-videos", "resumen-subidas", "miniaturas-alba", "revisa-logs"]


def _armar(semilla: int) -> dict:
    rng = random.Random(semilla)
    directas = ["pandas"] + rng.sample(["rich", "pyyaml", "typer", "pillow"], rng.randint(1, 3))
    todos, pendientes = set(), list(directas)
    while pendientes:
        nombre = pendientes.pop()
        if nombre not in todos:
            todos.add(nombre)
            pendientes.extend(PAQUETES[nombre][1])
    versiones = {n: rng.choice(PAQUETES[n][0]) for n in sorted(todos)}
    return {"proyecto": rng.choice(PROYECTOS), "python": rng.choice([">=3.10", ">=3.11", ">=3.12"]),
            "directas": sorted(directas), "versiones": versiones}


def generar(semilla: int, carpeta: Path) -> None:
    proyecto = _armar(semilla)
    deps = "\n".join(f'    "{n}{MINIMOS[n]}",' for n in proyecto["directas"])
    (carpeta / "pyproject.toml").write_text(
        f'[project]\nname = "{proyecto["proyecto"]}"\nversion = "0.1.0"\n'
        f'requires-python = "{proyecto["python"]}"\ndependencies = [\n{deps}\n]\n', encoding="utf-8")
    bloques = [f'version = 1\nrevision = 5\nrequires-python = "{proyecto["python"]}"\n']
    nombres = sorted([*proyecto["versiones"], proyecto["proyecto"]])
    for nombre in nombres:
        if nombre == proyecto["proyecto"]:
            deps_proy = "\n".join(f'    {{ name = "{n}" }},' for n in proyecto["directas"])
            pide = "\n".join(f'    {{ name = "{n}", specifier = "{MINIMOS[n]}" }},' for n in proyecto["directas"])
            bloques.append(f'[[package]]\nname = "{nombre}"\nversion = "0.1.0"\nsource = {{ editable = "." }}\n'
                           f'dependencies = [\n{deps_proy}\n]\n\n[package.metadata]\nrequires-dist = [\n{pide}\n]\n')
            continue
        version = proyecto["versiones"][nombre]
        firma = hashlib.sha256(f"{nombre}-{version}".encode()).hexdigest()
        rueda = nombre.replace("-", "_")
        texto = (f'[[package]]\nname = "{nombre}"\nversion = "{version}"\n'
                 f'source = {{ registry = "https://pypi.org/simple" }}\n')
        if PAQUETES[nombre][1]:
            texto += "dependencies = [\n" + "\n".join(f'    {{ name = "{d}" }},' for d in sorted(PAQUETES[nombre][1])) + "\n]\n"
        texto += (f'wheels = [\n    {{ url = "https://files.pythonhosted.org/packages/{firma[:2]}/{firma[2:4]}/{rueda}-{version}-py3-none-any.whl", '
                  f'hash = "sha256:{firma}", size = {int(firma[:5], 16) * 3} }},\n]\n')
        bloques.append(texto)
    (carpeta / "uv.lock").write_text("\n".join(bloques), encoding="utf-8")


def respuestas(semilla: int, carpeta: Path) -> dict:
    proyecto = _armar(semilla)
    padres = {}
    for nombre in proyecto["versiones"]:
        for dep in PAQUETES[nombre][1]:
            padres.setdefault(dep, []).append(nombre)
    for dep in proyecto["directas"]:
        padres.setdefault(dep, []).append(proyecto["proyecto"])
    rng = random.Random(semilla * 7)
    con_un_padre = sorted(d for d, p in padres.items() if len(p) == 1 and p[0] != proyecto["proyecto"])
    hoja = rng.choice(con_un_padre)
    return {
        "_vars": {"hoja": hoja},
        "version_pandas": proyecto["versiones"]["pandas"],
        "paquetes": len(proyecto["versiones"]) + 1,
        "quien_trae": padres[hoja][0],
        "python": proyecto["python"],
        "directas": len(proyecto["directas"]),
    }
