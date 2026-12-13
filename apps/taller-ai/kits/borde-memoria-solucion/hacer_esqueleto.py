"""Escribe el esqueleto de la estación (kits/borde-memoria/mundo/esqueleto/) a partir de esta solución: en pipeline/*.py el
contrato, los imports, las constantes, los criterios de ejemplo y la plomería vienen enteros; cada
función que escribe la persona queda con su firma, su docstring y `raise NotImplementedError("paso N: …")`.

    python3 hacer_esqueleto.py
"""
import ast
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "borde-memoria" / "mundo" / "esqueleto"
TUYAS = {"pipeline/registro.py": {"parsear": 2, "leer_csv": 2, "por_minuto": 5, "resumen": 5},
         "pipeline/presupuesto.py": {"leer_escalones": 3, "partidas": 3, "comparar": 3, "segundo_engine": 3},
         "pipeline/swap.py": {"leer_presion": 4, "resumen_presion": 4, "recomendar": 4},
         "pipeline/energia.py": {"corrida": 5, "throttling": 6, "decidir": 7}}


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
