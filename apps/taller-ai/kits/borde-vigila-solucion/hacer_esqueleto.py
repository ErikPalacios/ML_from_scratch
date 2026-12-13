"""Escribe el esqueleto de la estación (kits/borde-vigila/mundo/esqueleto/) a partir de esta solución: en pipeline/*.py el
contrato, los imports, las constantes y la plomería vienen enteros; cada función que escribe la persona queda con su firma,
su docstring y `raise NotImplementedError("paso N: …")`. pipeline/vigila.py (paso 8) va entero; reglas.yml y pruebas.yml
salen de esqueleto/ (solo la familia equipo, con Caliente de ejemplo).

    python3 hacer_esqueleto.py
"""
import ast
import shutil
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "borde-vigila" / "mundo" / "esqueleto"
TUYAS = {"pipeline/hora.py": {"desfase_por_arranque": 2, "hora_real": 2, "desfase_reloj": 2},
         "pipeline/registro.py": {"presupuesto": 3},
         "pipeline/referencia.py": {"medir_foto": 4, "referencia_campo": 4},
         "pipeline/drift.py": {"psi": 5, "z_dudosos": 5, "evaluar": 5},
         "pipeline/huecos.py": {"silencios": 6, "causa": 6}}
ENTEROS = {"pipeline/vigila.py": SOL / "pipeline" / "vigila.py", "pipeline/reglas.yml": SOL / "esqueleto" / "reglas.yml",
           "pipeline/pruebas.yml": SOL / "esqueleto" / "pruebas.yml"}


def cuerpo(fn: ast.FunctionDef) -> int:
    b = fn.body
    doc = isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) and isinstance(b[0].value.value, str)
    return (b[1] if doc and len(b) > 1 else b[0]).lineno


shutil.rmtree(ESQ, ignore_errors=True)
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
for rel, src in ENTEROS.items():
    shutil.copy(src, ESQ / rel)
    print(f"esqueleto/{rel}: entero")
