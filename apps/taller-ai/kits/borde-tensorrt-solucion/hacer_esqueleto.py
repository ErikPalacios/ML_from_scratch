"""Escribe el esqueleto de la estación (kits/borde-tensorrt/mundo/esqueleto/) a partir de esta solución: en pipeline/*.py el
contrato, los imports, las constantes, los criterios de ejemplo y la plomería vienen enteros; cada
función que escribe la persona queda con su firma, su docstring y `raise NotImplementedError("paso N: …")`.

    python3 hacer_esqueleto.py
"""
import ast
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "borde-tensorrt" / "mundo" / "esqueleto"
TUYAS = {"pipeline/motores.py": {"secciones": 3, "linea": 4, "construccion": 4, "capacidades": 3, "rendimiento": 5},
         "pipeline/exactitud.py": {"leer_evaluar": 6, "exactitud": 6, "paridad": 6, "acuerdo": 6},
         "pipeline/tabla.py": {"fila": 7, "decidir": 7}}


def cuerpo(fn: ast.FunctionDef) -> int:
    b = fn.body
    doc = isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) and isinstance(b[0].value.value, str)
    return (b[1] if doc and len(b) > 1 else b[0]).lineno


for rel, funciones in TUYAS.items():
    src = (SOL / rel).read_text()
    lin = src.splitlines()
    cortes, cortadas = [], set()
    for n in ast.parse(src).body:
        if isinstance(n, ast.FunctionDef) and n.name in funciones:
            cortadas.add(n.name)
            cortes.append((cuerpo(n) - 1, n.end_lineno, [f'    raise NotImplementedError("paso {funciones[n.name]}: {n.name}")']))
    assert cortadas == set(funciones), (rel, cortadas)
    for ini, fin, nuevo in sorted(cortes, reverse=True):
        lin[ini:fin] = nuevo
    texto = "\n".join(lin).rstrip() + "\n"
    compile(texto, rel, "exec")
    (ESQ / rel).parent.mkdir(parents=True, exist_ok=True)
    (ESQ / rel).write_text(texto)
    print(f"esqueleto/{rel}: {len(texto.splitlines())} líneas, {len(cortadas)} piezas por escribir")
