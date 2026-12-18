"""Arma el esqueleto de la estación (o la solución hasta un paso) desde la solución.

    python3 hacer_esqueleto.py                    # el esqueleto: ../agentes-mcp/mundo/esqueleto/pipeline/
    python3 hacer_esqueleto.py --hasta 3 <dir>    # la solución hasta el paso 3 en <dir>/pipeline/ (lo usa probar.sh)

Cada función o clase de pipeline/servidor_mcp.py y cliente_mcp.py (y la tabla TERCEROS) es de un paso (PASO). Si su paso todavía no llega,
queda su versión PROVISIONAL (si tiene) o solo su firma con `raise NotImplementedError("paso N")`; las ayudantes
privadas de un paso que no llega se quitan. El contrato de arriba de cada archivo y las constantes se quedan.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARCHIVOS = ["servidor_mcp.py", "cliente_mcp.py"]

PASO = {
    "servidor_mcp.py": {"anotaciones": 1, "lista": 1, "Verificador": 2, "quien": 2, "resultado": 2, "crear": 3},
    "cliente_mcp.py": {"Conexion": 4, "a_openai": 4, "a_resultado": 4, "Juego": 5, "agente": 5, "panel": 6,
                       "TERCEROS": 7, "Tercero": 7},
}
# Ayudantes: si su paso no llegó, se quitan (la persona escribe las suyas)
QUITAR: set[str] = set()

PROVISIONAL = {
    "TERCEROS": "TERCEROS: dict = {}   # paso 7: tu tabla del tercero\n",
}

AVISO = {1: "la lista, escrita una vez", 2: "quién llama y qué contesta", 3: "el servidor",
         4: "la conexión y el puente", 5: "el juego de tools del bucle", 6: "un segundo cliente",
         7: "el tercero, filtrado por tu tabla"}


def _firma_y_doc(lineas: list[str], nodo) -> list[str]:
    """Las líneas de la firma (con decoradores) y del docstring, si tiene."""
    ini = (nodo.decorator_list[0].lineno if nodo.decorator_list else nodo.lineno) - 1
    cuerpo = nodo.body[0]
    tiene_doc = isinstance(cuerpo, ast.Expr) and isinstance(getattr(cuerpo, "value", None), ast.Constant) \
        and isinstance(cuerpo.value.value, str)
    fin = cuerpo.end_lineno if tiene_doc else cuerpo.lineno - 1
    return lineas[ini:fin]


def _stub(lineas: list[str], nodo, paso: int, sangria: str) -> list[str]:
    return _firma_y_doc(lineas, nodo) + [f'{sangria}    raise NotImplementedError("paso {paso}: {AVISO[paso]}")']


def esqueleto(fuente: str, archivo: str, hasta: int) -> str:
    lineas = fuente.split("\n")
    arbol = ast.parse(fuente)
    cambios = []    # (ini, fin, nuevas) en índices de líneas
    for nodo in arbol.body:
        nombre = getattr(nodo, "name", None)
        if isinstance(nodo, ast.Assign) and isinstance(nodo.targets[0], ast.Name):
            nombre = nodo.targets[0].id
        paso = PASO[archivo].get(nombre)
        if paso is None or paso <= hasta:
            continue
        ini = (nodo.decorator_list[0].lineno if getattr(nodo, "decorator_list", None) else nodo.lineno) - 1
        fin = nodo.end_lineno
        if nombre in QUITAR:
            nuevas = []
        elif nombre in PROVISIONAL:
            nuevas = PROVISIONAL[nombre].rstrip("\n").split("\n")
        elif isinstance(nodo, ast.ClassDef):
            nuevas = lineas[ini:nodo.body[0].lineno - 1]
            for m in nodo.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and (m.name == "__init__" or not m.name.startswith("_")):
                    nuevas += _stub(lineas, m, paso, "    ") + [""]
            nuevas = nuevas[:-1]
        else:
            nuevas = _stub(lineas, nodo, paso, "")
        cambios.append((ini, fin, nuevas))
    for ini, fin, nuevas in sorted(cambios, reverse=True):
        if not nuevas:   # quitar también las líneas en blanco de después
            while fin < len(lineas) and not lineas[fin].strip() and fin - ini < 50 and fin + 1 < len(lineas) and not lineas[fin + 1].strip():
                fin += 1
        lineas[ini:fin] = nuevas
    texto = "\n".join(lineas)
    texto = re.sub(r"(# -{10,}[^\n]*\n)\n+(def |class )", r"\1\2", texto)
    while "\n\n\n\n" in texto:
        texto = texto.replace("\n\n\n\n", "\n\n\n")
    return texto


def generar(hasta: int, destino: Path) -> None:
    (destino / "pipeline").mkdir(parents=True, exist_ok=True)
    for a in ARCHIVOS:
        texto = esqueleto((AQUI / "pipeline" / a).read_text(), a, hasta)
        compile(texto, a, "exec")
        (destino / "pipeline" / a).write_text(texto)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--hasta"]:
        generar(int(args[1]), Path(args[2]))
        print(f"✓ la solución hasta el paso {args[1]} en {args[2]}/pipeline/")
    else:
        destino = AQUI.parent / "agentes-mcp" / "mundo" / "esqueleto"
        generar(0, destino)
        print(f"✓ esqueleto en {destino.relative_to(AQUI.parent)}/pipeline/")
