"""Escribe el esqueleto de la estación (kits/ia-privada-evals/mundo/esqueleto/) a partir de esta solución: en
pipeline/*.py el contrato, los imports, las constantes y lo de plomería vienen enteros; cada función (o clase, o
constante) que escribe la persona queda con su firma, su docstring y `raise NotImplementedError("paso N: …")`.
gateway.yaml queda como lo dejó la estación 5 (sin el juez) y config.yaml sin juez.excepcion_dojo. Así el esqueleto y
la solución no se desfasan.

    python3 hacer_esqueleto.py
"""
import ast
import re
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "ia-privada-evals" / "mundo" / "esqueleto"
TUYAS = {
    "pipeline/clave_juez.py": ({"clave": 1, "escribir_juez_env": 1},
                               {"REGLAS": ("REGLAS: dict = {}   # paso 1: los modelos que puede usar la clave «juez» (models) y su cuota (rpm_limit, tpm_limit)", 1)}),
    "pipeline/juez_despacho.py": ({"exigir": 2, "identidad_de": 2, "JuezDespacho": 2, "recalificar": 2}, {}),
    "pipeline/guardas_red.py": ({"entorno_examen": 3, "preparar": 3, "juez_url": 3, "pared_presente": 3, "revisar_entorno": 3, "revisar_salida": 3},
                                {"LLAVES_DE_NUBE": ("LLAVES_DE_NUBE: tuple = ()   # paso 3: las variables de llaves de proveedores de nube", 3),
                                 "APAGADAS": ("APAGADAS: dict = {}   # paso 3: {variable: valor} que apagan la telemetría y lo que se conecta solo (la ficha)", 3)}),
    "pipeline/reglas_despacho.py": ({"salidas_en": 4, "red": 4, "modelo": 4, "citas": 4, "evaluar": 4}, {}),
}


def cuerpo(fn: ast.FunctionDef) -> int:
    b = fn.body
    doc = isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) and isinstance(b[0].value.value, str)
    return (b[1] if doc and len(b) > 1 else b[0]).lineno


for rel, (funciones, constantes) in TUYAS.items():
    src = (SOL / rel).read_text()
    lin = src.splitlines()
    cortes, cortadas = [], set()
    for n in ast.parse(src).body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in funciones:
            cortadas.add(n.name)
        if isinstance(n, ast.FunctionDef) and n.name in funciones:
            cortes.append((cuerpo(n) - 1, n.end_lineno, [f'    raise NotImplementedError("paso {funciones[n.name]}: {n.name}")']))
        elif isinstance(n, ast.ClassDef) and n.name in funciones:
            for m in n.body:
                if isinstance(m, ast.FunctionDef):
                    cortes.append((cuerpo(m) - 1, m.end_lineno, [f'        raise NotImplementedError("paso {funciones[n.name]}: {n.name}.{m.name}")']))
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            nombre = (n.targets[0] if isinstance(n, ast.Assign) else n.target).id
            if nombre in constantes:
                cortadas.add(nombre)
                cortes.append((n.lineno - 1, n.end_lineno, [constantes[nombre][0]]))
    assert cortadas == set(funciones) | set(constantes), (rel, cortadas)
    for ini, fin, nuevo in sorted(cortes, reverse=True):
        lin[ini:fin] = nuevo
    texto = "\n".join(lin).rstrip() + "\n"
    compile(texto, rel, "exec")
    (ESQ / rel).parent.mkdir(parents=True, exist_ok=True)
    (ESQ / rel).write_text(texto)
    print(f"esqueleto/{rel}: {len(texto.splitlines())} líneas, {len(cortadas)} piezas por escribir")

# gateway.yaml: el de la solución sin el bloque del juez (como lo dejó la estación 5) y con el contrato del paso 1
g = (SOL / "gateway.yaml").read_text()
g2 = re.sub(r"(?m)^  # juez: el juez del examen.*?(?=^\S|^router_settings)", "", g, flags=re.S)
g2 = re.sub(r"(?m)^(  - model_name: juez\n(?:    .*\n)+)", "", g2)
assert "model_name: juez" not in g2 and "model_name: chat-chico" in g2, g2
g2 = g2.replace("; el juez, ninguno", "")
g2 = g2.replace("# gateway.env. Paso 1 de esta estación: el juez del examen (model_name «juez»), sin respaldo.\n",
                "# gateway.env.\n"
                "# Paso 1 de esta estación (lo revisa verificar.py gateway): agrega a model_list el juez del examen, una vez:\n"
                "#   model_name juez → openai/<JUEZ_ALIAS de motores.env> en http://127.0.0.1:8105/v1, api_key: os.environ/VLLM_CLAVE,\n"
                "#   model_info con id: juez, max_input_tokens y su huella: archivo y sha256 (los del juez en mundo/modelos.json).\n"
                "#   Sin respaldo: ni en fallbacks ni en ningún default_fallbacks. Después: python mundo/gateway.py arrancar.\n")
assert "Paso 1 de esta estación (lo revisa" in g2
(ESQ / "gateway.yaml").write_text(g2)
print("esqueleto/gateway.yaml: el de la estación 5, con el contrato del paso 1")

c = (SOL / "config.yaml").read_text()
c2 = re.sub(r"(?m)^  excepcion_dojo:.*?(?=^\S)", "\n", c, flags=re.S)
assert "excepcion_dojo" not in c2 and "falso_pase_max: 0.10" in c2
(ESQ / "config.yaml").write_text(c2)
print("esqueleto/config.yaml: sin juez.excepcion_dojo")
