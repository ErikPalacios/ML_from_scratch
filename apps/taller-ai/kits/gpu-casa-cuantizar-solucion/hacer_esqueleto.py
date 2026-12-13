"""Escribe el esqueleto de la estación (kits/gpu-casa-cuantizar/mundo/esqueleto/) a partir de esta solución: en pipeline/*.py
el contrato, los imports, las constantes y la plomería (main, markdown, resumen, _leer…) vienen
enteros; cada función que escribe la persona queda con su firma, su docstring (si tiene) y `raise NotImplementedError("paso N: …")`.

    python3 hacer_esqueleto.py
"""
import ast
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "gpu-casa-cuantizar" / "mundo" / "esqueleto"
TUYAS = {"pipeline/cabe.py": {"kv_por_token": 2, "presupuesto": 2, "prever": 2, "tope_escribir": 2},
         "pipeline/cliente.py": {"servido": 3, "cuerpo": 3, "una_peticion": 3, "medir": 3, "calificar": 4, "examen": 4},
         "pipeline/captura.py": {"leer_windows": 5, "leer_log": 5, "diagnostico": 5, "leer_captura": 5, "leer_bench": 5, "revisar": 5},
         "pipeline/tabla.py": {"fila": 7, "decidir": 7, "comparar_bench": 7}}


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
