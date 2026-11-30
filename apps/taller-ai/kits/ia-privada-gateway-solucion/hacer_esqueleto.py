"""Escribe el esqueleto de la estación (kits/ia-privada-gateway/mundo/esqueleto/) a partir de esta solución: en
pipeline/*.py el contrato, los imports y lo de plomería vienen enteros; cada función que escribe la persona queda con
su firma y `raise NotImplementedError`. Los .env quedan con sus comentarios y sin valores; config.yaml, solo con su
contrato.

    python3 hacer_esqueleto.py
"""
import ast
import re
from pathlib import Path

SOL = Path(__file__).resolve().parent
ESQ = SOL.parent / "ia-privada-gateway" / "mundo" / "esqueleto"
TUYAS = {"pipeline/claves.py": {"clave": 3, "presupuesto": 4},
         "pipeline/reparto.py": {"una": 5, "resumen": 5, "prueba": 5},
         "pipeline/respaldo.py": {"pregunta": 6, "simulacro": 6}}

for rel, pasos in TUYAS.items():
    src = (SOL / rel).read_text()
    lin = src.splitlines()
    cortes = []
    for n in ast.parse(src).body:
        if isinstance(n, ast.FunctionDef) and n.name in pasos:
            cuerpo = n.body[0]
            ini = (n.body[1] if isinstance(cuerpo, ast.Expr) and isinstance(cuerpo.value, ast.Constant) and len(n.body) > 1 else cuerpo).lineno
            cortes.append((ini - 1, n.end_lineno, f'    raise NotImplementedError("paso {pasos[n.name]}: {n.name}")'))
    assert len(cortes) == len(pasos), (rel, cortes)
    for ini, fin, nuevo in reversed(cortes):
        lin[ini:fin] = [nuevo]
    texto = "\n".join(lin).rstrip() + "\n"
    compile(texto, rel, "exec")
    (ESQ / rel).parent.mkdir(parents=True, exist_ok=True)
    (ESQ / rel).write_text(texto)
    print(f"esqueleto/{rel}: {len(texto.splitlines())} líneas, {len(cortes)} funciones por escribir")

for rel in ("gateway.env", "cuota.env"):
    texto = re.sub(r"^([A-Z_]+)=.*$", r"\1=", (SOL / rel).read_text(), flags=re.M)
    (ESQ / rel).write_text(texto)
    print(f"esqueleto/{rel}: sin valores")

(ESQ / "config.yaml").write_text("""# Paso 2: el gateway del despacho. Lo arranca python mundo/gateway.py arrancar (litellm --config config.yaml).
# Contrato (lo revisa verificar.py config):
# - model_list: chat-grande tres veces (una por copia: 127.0.0.1:8101, 8102 y 8103, cada una con model_info.id
#   copia-1, copia-2 y copia-3) y chat-chico una vez (127.0.0.1:8104). Todos hosted_vllm/<el nombre que sirve el
#   motor> (qwen3-32b y qwen3-8b), con api_key: os.environ/VLLM_CLAVE.
# - router_settings: routing_strategy, num_retries, allowed_fails, cooldown_time y el respaldo de chat-grande a
#   chat-chico. Ningún modelo ni respaldo fuera del despacho.
# - litellm_settings: request_timeout (la respuesta completa) y turn_off_message_logging: true.
# - general_settings: master_key y database_url con os.environ/… (de gateway.env).
# En el paso 4 se agregan el precio por token de cada despliegue, la cuota por persona (max_end_user_budget_id) y
# quién es cada persona (user_header_mappings: el encabezado que manda Open WebUI, con el rol customer).
""")
print("esqueleto/config.yaml: el contrato")
