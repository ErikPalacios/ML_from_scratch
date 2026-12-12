"""Escribe el esqueleto de la estación (kits/gpu-casa-entrenar/mundo/esqueleto/) a partir de esta solución: en pipeline/*.py
el contrato, los imports, las constantes y la plomería (main, markdown, Fotos, Orden, memoria, pesos_de_omision…) vienen
enteros; cada función que escribe la persona queda con su firma, su docstring (si tiene) y `raise NotImplementedError("paso N: …")`.

    python3 hacer_esqueleto.py
"""
import ast
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "gpu-casa-entrenar" / "mundo" / "esqueleto"
TUYAS = {"pipeline/datos.py": {"leer_clases": 1, "leer_parte": 1, "elegir": 1, "contar": 2, "tamanos": 2},
         "pipeline/entrenar.py": {"construir": 3, "escalador": 3, "paso": 3, "epoca": 4, "evaluar": 4, "escalera": 5},
         "pipeline/comparar.py": {"_valor": 7, "tabla": 7, "kv": 7, "escalera": 7, "entrenamiento": 7, "comparar": 7},
         "pipeline/exportar.py": {"cargar": 8, "exportar": 8, "opset_escrito": 8, "revisar": 8, "paridad": 8}}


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
