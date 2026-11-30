"""Escribe el esqueleto de la estación (kits/ia-privada-rag/mundo/esqueleto/) a partir de esta solución: en
pipeline/*.py el contrato, los imports, las constantes y lo de plomería vienen enteros; cada función (o método) que
escribe la persona queda con su firma, su docstring y `raise NotImplementedError("paso N: …")`. gateway.env queda con
sus comentarios y sin valores; gateway.yaml, solo con su contrato. Así el esqueleto y la solución no se desfasan.

    python3 hacer_esqueleto.py
"""
import ast
import re
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "ia-privada-rag" / "mundo" / "esqueleto"
TUYAS = {"pipeline/claves.py": ({"clave": 2, "escribir_rag_env": 2}, {"REGLAS": ("REGLAS: dict = {}   # paso 2: los modelos que puede usar la clave «rag» (models) y su cuota (rpm_limit, tpm_limit)", 2)}),
         "pipeline/despacho.py": ({"contador": 3, "seudonimo": 3, "ventana_de": 3, "ClienteDespacho": 3, "cliente_para": 3}, {}),
         "pipeline/medir.py": ({"prompts": 4, "una": 4, "medir": 4}, {}),
         "pipeline/inventario.py": ({"escuchan": 5, "avisos_gateway": 5, "salidas": 5, "cortes": 5, "inventario": 5}, {}),
         "pipeline/respaldo.py": ({"preguntas": 6, "una": 6, "simulacro": 6}, {})}


def cuerpo(fn: ast.FunctionDef) -> int:
    """La primera línea del cuerpo, sin contar su docstring."""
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

texto = re.sub(r"^([A-Z_]+)=.*$", r"\1=", (SOL / "gateway.env").read_text(), flags=re.M)
(ESQ / "gateway.env").write_text(texto)
print("esqueleto/gateway.env: sin valores")

(ESQ / "gateway.yaml").write_text("""# Paso 1: el gateway del despacho. Lo arranca python mundo/gateway.py arrancar (litellm --config gateway.yaml, dentro
# de la zona). Contrato (lo revisa verificar.py gateway):
# - model_list: chat-grande una vez (openai/<GRANDE_ALIAS de motores.env> en http://127.0.0.1:8101/v1, con
#   model_info.id: grande) y chat-chico una vez (openai/<CHICO_ALIAS> en http://127.0.0.1:8104/v1, con id: chico).
#   Los dos con api_key: os.environ/VLLM_CLAVE y model_info.max_input_tokens: la ventana de su motor (la que leerá
#   tu cliente en /v1/model/info).
# - router_settings: num_retries, y el respaldo de chat-grande a chat-chico (fallbacks). Ningún modelo ni respaldo
#   fuera de la zona.
# - litellm_settings: request_timeout (la respuesta completa) y turn_off_message_logging: true.
# - general_settings: master_key y database_url con os.environ/… (de gateway.env).
""")
print("esqueleto/gateway.yaml: el contrato")
