"""Nombres que no dicen nada: `t`, `d`, `df2`, `tmp`. Se rechazan antes de correr las pruebas.

Un nombre bueno dice qué guarda (`videos_por_publicacion`, `ruta_meta`). Se permiten `i`, `j`, `k` como índices de un
`for`, `_` para lo que no se usa y `e` o `error` en un `except`.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

PERMITIDOS = {"i", "j", "k", "_", "e"}
VACIOS = {"tmp", "temp", "aux", "foo", "bar", "baz", "cosa", "cosas", "stuff", "data", "dato", "var", "val", "obj",
          "res", "ret", "thing", "algo"}
CON_NUMERO = re.compile(r"^(df|data|datos|res|resultado|lista|list|l|x|y|tmp|temp|aux|var|val|a|b|d|t|s|v|r)\d+$")


def malo(nombre: str) -> bool:
    if nombre in PERMITIDOS or nombre.startswith("__"):
        return False
    return len(nombre) == 1 or nombre.lower() in VACIOS or bool(CON_NUMERO.match(nombre.lower()))


def revisar(ruta: Path) -> list[str]:
    """Devuelve un mensaje por cada nombre malo (vacío si todo bien)."""
    try:
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
    except SyntaxError as error:
        return [f"{ruta.name}, línea {error.lineno}: error de sintaxis: {error.msg}"]
    hallados: dict[str, int] = {}

    def anotar(nombre: str, linea: int) -> None:
        if malo(nombre) and nombre not in hallados:
            hallados[nombre] = linea

    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Name) and isinstance(nodo.ctx, ast.Store):
            anotar(nodo.id, nodo.lineno)
        elif isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            anotar(nodo.name, nodo.lineno)
            for argumento in [*nodo.args.posonlyargs, *nodo.args.args, *nodo.args.kwonlyargs]:
                anotar(argumento.arg, nodo.lineno)
        elif isinstance(nodo, ast.arg):
            anotar(nodo.arg, getattr(nodo, "lineno", 0))
    return [f"{ruta.name}, línea {linea}: `{nombre}` no dice qué guarda. Ponle un nombre que lo diga "
            f"(por ejemplo `tamano_bytes`, `ruta_video`, `conteo_por_dia`)." for nombre, linea in sorted(hallados.items(), key=lambda p: p[1])]
