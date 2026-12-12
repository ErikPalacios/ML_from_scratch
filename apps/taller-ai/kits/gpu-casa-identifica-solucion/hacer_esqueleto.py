"""Escribe el esqueleto de la estación (kits/gpu-casa-identifica/mundo/esqueleto/) a partir de esta solución: en
pipeline/*.py el contrato, los imports, las constantes y la plomería vienen enteros; cada función que escribe la persona
queda con su firma, su docstring y `raise NotImplementedError("paso N: …")`. El esqueleto de equipo.schema.json se
escribe aquí: solo dice qué es y dónde ver la forma, y acepta cualquier cosa (verificar.py esquema lo rechaza).

    python3 hacer_esqueleto.py
"""
import ast
import json
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "gpu-casa-identifica" / "mundo" / "esqueleto"
TUYAS = {"pipeline/ficha.py": {"leer_crudo": 4, "secciones": 4, "consulta_smi": 4, "armar_ficha": 4},
         "pipeline/predecir.py": {"fila": 5, "kv_por_token": 6, "escalera": 6, "avisos": 5, "predecir": 6}}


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

esquema = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://dojo.trueml.app/gpu-casa/equipo.schema.json",
    "title": "La ficha de tu equipo (gpu-casa/equipo v1)",
    "$comment": "Paso 3 (lo tuyo): el contrato de equipo.json. La forma está en mundo/fichas-ejemplo.json (dos fichas buenas, una con "
                "nulos). Pide cada llave (required), su tipo y su rango, y nada de más (additionalProperties: false), en la raíz y en cada "
                "objeto: fuente, equipo, gpu, windows, cpu, disco, cargador (que puede ser null) y actualizaciones. Así como está, acepta "
                "cualquier cosa.",
    "type": "object",
}
(ESQ / "equipo.schema.json").write_text(json.dumps(esquema, ensure_ascii=False, indent=2) + "\n")
print("esqueleto/equipo.schema.json: acepta cualquier cosa (lo escribes en el paso 3)")
