"""Escribe el esqueleto de la estación (kits/ia-privada-entrega/mundo/esqueleto/pipeline/) a partir de esta solución:
en pipeline/*.py el contrato, los imports, las constantes y lo de plomería vienen enteros; cada función que escribe la
persona queda con su firma, su docstring y `raise NotImplementedError("paso N: …")`. pila/compose.yaml del esqueleto
se escribe a mano (trae su contrato en comentarios). Así el esqueleto y la solución no se desfasan.

    python3 hacer_esqueleto.py
"""
import ast
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "ia-privada-entrega" / "mundo" / "esqueleto"
TUYAS = {"pipeline/empacar.py": {"digest_de": 2, "digest_del_tar": 2, "traer": 2, "construir": 2, "tiene_llave_privada": 2,
                                 "manifiesto": 2, "firmar": 2, "empacar": 2},
         "pipeline/instalar.py": {"verificar_firma": 3, "digest_del_tar": 3, "revisar": 3, "prueba_de_humo": 3, "arrancar": 3,
                                  "instalar": 3, "faltantes_de": 5, "regresar": 5, "limpiar": 5},
         "pipeline/sin_salida.py": {"redes": 4, "intentar": 4, "registros": 4, "avisos": 4, "probar": 4},
         "pipeline/simulacro.py": {"medir": 5, "correr": 5},
         "pipeline/variante_gpu.py": {"archivos_del_modelo": 6, "servicio_motor": 6, "escribir": 6, "tamano": 6}}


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
    assert cortadas == set(funciones), (rel, set(funciones) - cortadas)
    for ini, fin, nuevo in sorted(cortes, reverse=True):
        lin[ini:fin] = nuevo
    texto = "\n".join(lin).rstrip() + "\n"
    compile(texto, rel, "exec")
    (ESQ / rel).parent.mkdir(parents=True, exist_ok=True)
    (ESQ / rel).write_text(texto)
    print(f"esqueleto/{rel}: {len(texto.splitlines())} líneas, {len(cortadas)} piezas por escribir")
