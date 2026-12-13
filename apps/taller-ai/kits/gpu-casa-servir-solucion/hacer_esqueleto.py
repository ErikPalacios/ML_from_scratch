"""Escribe el esqueleto de la estación (kits/gpu-casa-servir/mundo/esqueleto/) a partir de esta solución: en pipeline/*.py
el contrato, los imports, las constantes y la plomería (main, markdown, resumen, _leer…) vienen
enteros; cada función que escribe la persona queda con su firma, su docstring (si tiene) y `raise NotImplementedError("paso N: …")`.

    python3 hacer_esqueleto.py
"""
import ast
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "gpu-casa-servir" / "mundo" / "esqueleto"
TUYAS = {"pipeline/cupo.py": {"kv_por_token": 2, "kv_vllm": 2, "kv_llama": 2, "cupo": 2, "todo": 2},
         "pipeline/carga.py": {"una": 3, "preguntas_de": 3, "cerrada": 3, "leer_metricas": 4, "escalera": 4},
         "pipeline/informe.py": {"percentil": 6, "resumir": 6, "cumple": 6, "atiende": 6, "decidir": 6}}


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
