"""Escribe el esqueleto de pipeline/a_mano.py y pipeline/bucle.py (kits/agentes-bucle/mundo/esqueleto/pipeline/) a
partir de esta solución: el contrato, los imports, las constantes, Config, ErrorModelo y mensajes_iniciales() vienen
enteros; cada función que escribe la persona queda con su firma y `raise NotImplementedError("paso N: …")`. Así el
contrato del esqueleto y la solución no se desfasan.

    python3 hacer_esqueleto.py
"""
import ast
from pathlib import Path

SOL = Path(__file__).resolve().parent / "pipeline"
ESQ = Path(__file__).resolve().parent.parent / "agentes-bucle" / "mundo" / "esqueleto" / "pipeline"
PASO = {"a_mano.py": {"prompt_tools": 2, "extraer": 2},
        "bucle.py": {"llamar": 3, "leer": 3, "validar": 4, "ejecutar": 4, "correr_turno": 5}}

for archivo, pasos in PASO.items():
    src = (SOL / archivo).read_text()
    lin = src.splitlines()
    cortes = []
    for n in ast.parse(src).body:
        if isinstance(n, ast.FunctionDef) and n.name in pasos:
            cortes.append((n.body[0].lineno - 1, n.end_lineno, f'    raise NotImplementedError("paso {pasos[n.name]}: {n.name}")'))
    assert len(cortes) == len(pasos), (archivo, cortes)
    for ini, fin, nuevo in reversed(cortes):
        lin[ini:fin] = [nuevo]
    texto = "\n".join(lin).rstrip() + "\n"
    compile(texto, archivo, "exec")
    ESQ.mkdir(parents=True, exist_ok=True)
    (ESQ / archivo).write_text(texto)
    print(f"esqueleto/pipeline/{archivo}: {len(texto.splitlines())} líneas ({', '.join(pasos)} sin cuerpo)")
