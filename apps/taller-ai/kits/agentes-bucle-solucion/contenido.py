"""Arma content/estaciones/agentes-bucle.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e1 && bash probar-fallas.sh /ruta/e1     # deja /ruta/e1.log, /ruta/e1-fallas.log y /ruta/e1/resultados/
    python3 contenido.py /ruta/e1                                  # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs (o de los JSON que dejó
medir.py en resultados/), y el código de cada paso sale de los archivos de esta solución o del kit.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "agentes-bucle"
APP = SOL.parent.parent
LOG = Path(f"{CARPETA}.log").read_text()
LOGF = Path(f"{CARPETA}-fallas.log").read_text()
PROBAR = (SOL / "probar.sh").read_text()
PROBARF = (SOL / "probar-fallas.sh").read_text()
RES = {p.stem: json.loads(p.read_text()) for p in (CARPETA / "resultados").glob("*.json")}


def L(nombre: str, log: str = None, filtro=None, max_lineas=None, sin=None) -> str:
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### |\Z)", log, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    lineas = m.group(1).rstrip("\n").splitlines()
    if filtro:
        lineas = [l for l in lineas if re.search(filtro, l)]
    if sin:
        lineas = [l for l in lineas if not re.search(sin, l)]
    if max_lineas:
        lineas = lineas[:max_lineas]
    return "\n".join(lineas).rstrip()


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def P(nombre: str, script: str = None) -> str:
    """El comando tal como lo corre probar.sh (o probar-fallas.sh) en la sección «nombre», para no escribirlo dos veces.
    Con pasoh, el heredoc entero; con paso, todo hasta la línea donde empieza lo siguiente del script (nunca a la mitad
    de un python3 -c de varias líneas). Los escapes se quedan: es lo que la persona pega en su terminal."""
    script = PROBAR if script is None else script
    m = re.search(r'pasoh "' + re.escape(nombre) + r'" <<\'EOF\'\n(.*?)\nEOF\n', script, re.S)
    if m:
        return m.group(1)
    m = re.search(r'paso "' + re.escape(nombre) + r'" (.*?)(?=\n\s*(?:paso|pasoh) "|\n\[ |\n\s*\[ "\$t"|\ndone\n|\n# |\nrm |\nusa |\nfor t in 4b|\n\n|\Z)', script, re.S)
    if not m:
        sys.exit(f"no está el paso «{nombre}» en el script")
    return m.group(1).strip().replace("$CLAVE", "dojo-agente-5c1e").replace("$B", "http://127.0.0.1:9941")


def PF(nombre: str) -> str:
    return P(nombre, PROBARF)


def revisar_comandos(e: dict) -> None:
    """Cada comando de la página tiene que correr tal cual: sin comillas abiertas, sin heredoc sin cerrar y sin huecos «[ … ]»."""
    codigos = []
    for g in e["guiado"]:
        codigos += [(f"guiado[{g['n']}]", c["code"]) for c in g["comandos"]]
    for x in e["precalculos"]["cuentas"]:
        if "comprueba" in x:
            codigos.append((f"precálculo {x['id']}", x["comprueba"]["code"]))
    for f in e["fallas"]:
        codigos.append((f"falla {f['id']}", f["confirma"]["code"]))
    malos = []
    for donde, c in codigos:
        r = subprocess.run(["bash", "-n"], input=c, capture_output=True, text=True)
        hueco = re.search(r"[\[{(]\s*…|…\s*[\]})]", c)   # un «…» puesto en lugar de algo («[ …las tools… ]»)
        if r.returncode or r.stderr.strip() or hueco:
            malos.append(f"{donde}: {(r.stderr.strip() or 'trae un hueco con «…»')[:160]}\n    {c[:120]!r}")
    if malos:
        sys.exit("comandos que no corren tal cual:\n" + "\n".join(malos))


def num(patron: str, texto: str, g=1) -> str:
    m = re.search(patron, texto)
    if not m:
        sys.exit(f"no encuentro {patron!r} en:\n{texto[:400]}")
    return m.group(g)


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def archivo(rel: str, lang: str, nota: str = "", base: Path = SOL) -> dict:
    return {"lang": lang, "path": rel, "code": code(rel, base), "nota": nota}


def pct(fila: str, met: str) -> str:
    t = RES[fila]["resumen"][met]
    lo, hi = t["ic95"]
    return f"{t['pct']:g} % ({t['k']} de {t['n']}; [{lo:g}–{hi:g}])"


def solo_pct(fila: str, met: str) -> str:
    return f"{RES[fila]['resumen'][met]['pct']:g} %"


V = "python3 verificar.py"
T = "python3 pipeline/turno.py"

# ---------------------------------------------------------------- cifras de los logs
_pc = L("pc prompt")
SIN_TOOLS = num(r"sin tools: (\d+) tokens", _pc)
CON_2 = num(r"de esta estación:\s+(\d+) tokens", _pc)
POR_TOOL_2 = num(r"de esta estación:\s+\d+ tokens \(\+\d+: ≈ (\d+) por tool", _pc)
CON_8 = f"{int(num(r'del caso:\s+([\d,]+) tokens', _pc).replace(',', '')):,}"
_ci = L("pc ciclo")
CICLO_6 = num(r"tope de 6, con las 2 tools.*en total ([\d,]+)", _ci)
CICLO_12 = num(r"tope de 12, con las 2 tools.*en total ([\d,]+)", _ci)
ULT_6 = num(r"tope de 6, con las 2 tools de esta estación: tokens de entrada por llamada [\d,]+ → ([\d,]+)", _ci)
ULT_12 = num(r"tope de 12, con las 2 tools de esta estación: tokens de entrada por llamada [\d,]+ → ([\d,]+)", _ci)
CICLO_12_8 = num(r"tope de 12, con las 8 tools.*en total ([\d,]+)", _ci)
ULT_12_8 = num(r"tope de 12, con las 8 tools del caso: tokens de entrada por llamada [\d,]+ → ([\d,]+)", _ci)
_c6 = re.search(r"tope de 6, con las 2 tools de esta estación: tokens de entrada por llamada ([\d,]+) → ([\d,]+)", _ci)
VUELTA = round((int(_c6.group(2).replace(",", "")) - int(_c6.group(1).replace(",", ""))) / 5)   # lo que crece cada vuelta del ciclo
LLENA = (8192 - int(_c6.group(1).replace(",", ""))) // VUELTA + 1                                   # la vuelta que ya no cabe en 8,192
_p7 = L("p7 pedido")
TURNO_S = num(r"fin: respuesta · 2 llamada\(s\) al modelo · ([\d.]+) s", _p7)
L1_S = num(r"llamada 1: tools \(tool_calls\) en ([\d.]+) s", _p7)
L2_S = num(r"llamada 2: texto \(stop\) en ([\d.]+) s", _p7)
L2_IN = num(r"llamada 2: texto \(stop\) en [\d.]+ s · (\d+) tokens de entrada", _p7)
L2_OUT = num(r"llamada 2: texto \(stop\) en [\d.]+ s · \d+ tokens de entrada, (\d+) de salida", _p7)
PROMPT_RAW = num(r"el prompt que armó la plantilla: (\d+) tokens", L("p1 completion"))
_pr = L("p8 1.7b prompt")
PR_EST = num(r"de esta estación .*?llamó una tool en (\d+) de (\d+)", _pr)
PR_OTRO = num(r"del agente completo .*?llamó una tool en (\d+) de (\d+)", _pr)
PR_N = num(r"llamó una tool en \d+ de (\d+)", _pr)
SIN_TOPE = L("p6 demo sin tope")
S500 = num(r"TOPE_PASOS=500: 500 llamadas al modelo en ([\d.]+) s", SIN_TOPE)
REQ = RES["4b-api-required"]["resumen"]
P4 = RES["4b-api"]["resumen"]["tool_correcta"]["pct"] / 100
FALLO4 = [f for f in RES["4b-api"]["filas"] if not f["correcta"]]
FALLO4_TXT = " ".join(f"{f['id']}: «{f['texto'][:70].rstrip()}…»" for f in FALLO4 if f.get("texto"))
INVENT = [f for f in RES["4b-api-required"]["filas"] if f["esperada"] == "ninguna" and f.get("llamo") == "get_order"]
INVENT_IDS = sorted({f["argumentos"]["order_id"] for f in INVENT})
P4_35 = f"{100 * P4 ** 3.5:.0f} %"
P4_6 = f"{100 * P4 ** 6:.0f} %"
_mu = L("pc muestra")
W28 = num(r" 28 de  40 = 70.0 %  →  \[([\d. –]+)\]", _mu)
W28_PM = num(r" 28 de  40 = 70.0 %  →  \[[\d. –]+\]  \(±\s+([\d.]+)", _mu)
W400 = num(r"280 de 400 = 70.0 %  →  \[([\d. –]+)\]  \(±\s+([\d.]+)", _mu, 2)
P3_IN = num(r"'prompt_tokens': (\d+)", L("p3 llamar"))
RAZ_OUT = num(r"'completion_tokens': (\d+)", F("raz crudo"))
DIF = sorted(abs(RES[f"{t}-api"]["resumen"]["tool_correcta"]["pct"] - RES[f"{t}-a-mano"]["resumen"]["tool_correcta"]["pct"]) for t in ("4b", "1.7b", "0.6b"))
_ctx = F("ctx turno")
CTX_IN = num(r"llamada 2: cortada \(length\) en [\d.]+ s · (\d+) tokens de entrada", _ctx)
CTX_3 = num(r"request \((\d+) tokens\) exceeds", F("ctx turno 3"))
SINLL_CHICOS = sorted({RES[f"{t}-api"]["resumen"]["sin_llamar"]["pct"] for t in ("1.7b", "0.6b")})
CTX = RES["4b-api"]["contexto"]
MAC = f"{CTX['mac']['chip']} de {CTX['mac']['memoria_gb']} GB"
_f17 = RES["1.7b-api"]["filas"]
OK17_SIN = sum(1 for f in _f17 if f["correcta"] and f["esperada"] == "ninguna")          # aciertos del 1.7B que eran «no llames»
OK17 = sum(1 for f in _f17 if f["correcta"])
_pets = {x["id"]: x["mensaje"] for x in json.loads((KIT / "mundo/peticiones.json").read_text())["peticiones"]}
ILEG_REQ = [f for f in RES["4b-api-required"]["filas"] if not f["legible"]]
ILEG_REQ_TXT = "; ".join(f"«{_pets[f['id']]}» ({f['tipo']})" for f in ILEG_REQ)
LLAMO4 = RES["4b-api"]["resumen"]["sin_llamar"]
LLAMA = CTX["llama_server"]

e = {
    "id": "bucle", "patron": "llm", "rama": "agentes", "etapa": "api", "num": 1,
    "titulo": "El bucle, desde cero", "nav": "El bucle",
    "pregunta": "¿Qué hay entre «el modelo pidió una tool» y «el cliente recibió una respuesta»? ¿Cómo lo escribes tú, sin una biblioteca que te lo dé hecho, para que una tool call rota, inventada o sin fin nunca le llegue al cliente ni tumbe el programa?",
    "version": "2026-12-17",
}

# ---------------------------------------------------------------- mapa
e["mapa"] = {
    "resumen": ("El asistente de soporte del marketplace hoy solo contesta. Para resolver casos tiene que <b>consultar los sistemas</b>: el pedido del cliente o la política del centro de ayuda. "
                "El modelo no puede abrir esos sistemas. Lo que sí puede es escribir una petición («consulta el pedido A-1003»), y un programa la revisa, la ejecuta y le devuelve el resultado. "
                "Ese programa, en un ciclo que se repite hasta que el modelo contesta, es el <b>agente</b>. En esta estación lo escribes tú, sin framework (una biblioteca de agentes que trae el bucle hecho) y con la biblioteca estándar de Python, con 2 tools que solo leen. "
                "En toda la estación usamos una analogía: el modelo es un <b>pasante</b> que no puede entrar al archivo. Escribe una <b>papeleta</b> (la petición), y <b>la archivista</b> (tu programa) la revisa, la atiende y le regresa la copia. "
                "Primero <b>a mano</b>: describes las tools en el prompt y lees del texto la petición del modelo. Después con el campo <code>tools</code> de la API. "
                "Lo importante es lo que pasa cuando algo sale mal. Una petición que no se puede leer, una tool que no existe o un ciclo sin fin no pueden llegarle al cliente ni tumbar el programa. "
                "El modelo es <b>Qwen3 4B</b> en <b>llama-server</b>, en tu Mac. Al final mides qué tan bien decide con tres tamaños de modelo."),
    "entra": [
        f"Qwen3 4B en un archivo GGUF (el formato de llama.cpp: los pesos y la plantilla de chat en un solo archivo), cuantizado en Q4_K_M (cada peso guardado en ≈ 5 bits en promedio en vez de 16: 2.5 GB en vez de ≈ 8), y el 1.7B y el 0.6B para comparar, de commits fijos de Hugging Face con su sha256, servido por llama-server {LLAMA.split()[0]} en <code>127.0.0.1:9941</code>",
        "el marketplace ficticio que comparten los 9 kits de la rama: 12 clientes, 60 pedidos y 40 artículos del centro de ayuda, con el esquema y la ejecución de sus tools",
        "un modelo de guion: un servidor que contesta lo que dice un archivo, para probar lo que el modelo de verdad casi nunca hace (JSON roto, tools inventadas, ciclos)",
    ],
    "sale": [
        "<code>pipeline/a_mano.py</code>: el prompt de tools escrito a mano y el parser de <code>&lt;tool_call&gt;</code>, que nunca truena",
        "<code>pipeline/bucle.py</code>: llamar, leer la respuesta, validar antes de ejecutar, devolver cada resultado con su <code>tool_call_id</code> y repetir, con un tope de pasos y un «no terminé» honesto",
        "la tabla de 40 peticiones fijas con tres tamaños de modelo, con y sin el campo <code>tools</code>: tool correcta, argumentos correctos y cuántas veces contestó sin llamar, con sus intervalos",
    ],
    "escala": [
        {"que": "El modelo", "ref": "un LLM servido por la plataforma de modelos de la empresa", "taller": "Qwen3 4B en Q4_K_M, en llama-server en tu Mac"},
        {"que": "Las tools", "ref": "8, varias de ellas de escritura (cambiar dirección, cancelar, reembolsar)", "taller": "2 de lectura: <code>get_order</code> y <code>search_help_center</code>"},
        {"que": "El prompt fijo", "ref": "≈ 1,500 tokens (instrucciones y los esquemas de las 8 tools)", "taller": f"{CON_2} tokens con la pregunta"},
        {"que": "Llamadas", "ref": "≈ 6 al modelo y ≈ 3.5 a tools por conversación; tope de 12 llamadas al modelo", "taller": "2 por pregunta típica; tope de 6 por turno"},
        {"que": "Tiempo", "ref": "≤ 12 s el turno completo en el 95 % de los turnos (el p95)", "taller": f"{TURNO_S} s una pregunta con una tool (medido)"},
        {"que": "Volumen", "ref": "≈ 150,000 conversaciones al día", "taller": "una a la vez"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de escribir nada, las cuentas de servilleta de un agente: cuánto cuesta describir las tools, cuánto cuesta cada vuelta del bucle, cuánto tarda un turno y qué tan seguido sale bien una cadena de pasos. Cada una en el caso (el agente de soporte del marketplace) y en el dojo (medida en tu Mac).",
    "cuentas": [
        {"id": "prompt", "pregunta": "¿Cuántos tokens cuesta describirle las tools al modelo?",
         "formula": "tokens del prompt = reglas + sesión + pregunta + (esquema de cada tool, que la plantilla escribe en el mensaje de sistema)",
         "ref": {"cuenta": "8 tools con su esquema, más las instrucciones del agente", "valor": f"≈ 1,500 tokens de prefijo fijo; con estas mismas 8 tools y estas reglas, medido: {CON_8} tokens"},
         "taller": {"cuenta": f"2 tools: {SIN_TOOLS} tokens sin ellas", "valor": f"{CON_2} tokens: ≈ {POR_TOOL_2} por tool"},
         "decide": "Cada tool se paga en cada llamada al modelo, la use o no. Una tool que no hace falta cuesta tokens y le da al modelo una opción más para equivocarse. Por eso esta estación empieza con 2.",
         "conceptos": ["tool", "plantilla"],
         "comprueba": cmd(P("pc prompt"), L("pc prompt"), "La plantilla de Qwen3 escribe las tools en el mensaje de sistema, en inglés, con su JSON completo (paso 1). Se cuentan con <code>/tokenize</code> del mismo servidor.")},
        {"id": "ciclo", "pregunta": "¿Cuánto cuesta una conversación que llega al tope?",
         "formula": "cada llamada reenvía todo lo anterior: tokens del paso k ≈ prompt + k × (tool call + resultado); el total crece casi con el cuadrado de los pasos",
         "ref": {"cuenta": "tope de 12 llamadas al modelo por conversación, con un get_order repetido y las 8 tools del caso en cada llamada (dentro de un solo turno, el tope de 8 tool calls del caso lo cortaría antes)", "valor": f"{CICLO_12_8} tokens de entrada; la última llamada ya lleva {ULT_12_8} (con las 2 tools del dojo serían {CICLO_12})"},
         "taller": {"cuenta": "tope de 6, la misma llamada repetida", "valor": f"{CICLO_6} tokens de entrada; la última lleva {ULT_6}"},
         "decide": "Doblar el tope cuesta ≈ 3 veces más tokens, no 2, porque cada vuelta reenvía todas las anteriores. Y un solo ciclo hasta el tope de 12 ya se acerca a los 40,000 tokens por conversación que permite el caso. El tope no es un detalle: es lo que acota el peor caso.",
         "conceptos": ["tope", "bucle"],
         "comprueba": cmd(P("pc ciclo"), L("pc ciclo"), "El modelo de guion repite la llamada; los tokens los cuenta llama-server con la plantilla de Qwen3, sobre las peticiones que de verdad mandó tu bucle.")},
        {"id": "turno", "pregunta": "¿Cuánto tarda un turno con una tool?",
         "formula": "turno ≈ Σ por llamada (leer el prompt + escribir la salida) + lo que tardan las tools",
         "ref": {"cuenta": "≈ 6 llamadas al modelo por conversación en la plataforma de la empresa", "valor": "≤ 12 s el turno completo, p95"},
         "taller": {"cuenta": f"«¿Qué trae mi pedido A-1003?»: una tool call de 26 tokens y una respuesta de {L2_OUT}", "valor": f"{TURNO_S} s: {L1_S} s la primera llamada y {L2_S} s la segunda"},
         "decide": "La llamada cara es la que escribe la respuesta, no la que pide la tool: escribir es token por token. Cada llamada de más al modelo suma segundos, y el bucle es una cadena de llamadas.",
         "conceptos": ["bucle"],
         "confirma": "Paso 7: <code>turno.py</code> imprime el tiempo de cada llamada."},
        {"id": "contexto", "pregunta": "¿Cuánto contexto necesita un turno?",
         "formula": "el contexto se cuenta con la llamada MÁS LARGA del turno: prompt + todas las tool calls y resultados anteriores + la respuesta (max_tokens)",
         "ref": {"cuenta": "≈ 1,500 de prefijo + ≈ 400 del cliente + ≈ 250 por paso, con ≈ 6 pasos", "valor": "la llamada más larga ≈ 1,500 + 400 + 6 × 250 ≈ 3.4k tokens. Las ≈ 15.9k por conversación del caso son la suma de todas las llamadas: costo, no contexto"},
         "taller": {"cuenta": f"la segunda llamada de «¿Qué trae mi pedido A-1003?»: {L2_IN} tokens de entrada + {L2_OUT} de salida", "valor": f"con 768 de contexto, la entrada ({L2_IN}) cabe pero la respuesta no ({int(L2_IN) + int(L2_OUT)} > 768): se corta. Con un pedido de dos artículos (el A-1015), ya no cabe ni la entrada ({CTX_3}). El kit usa 8,192"},
         "decide": "La pregunta del cliente es lo de menos: lo que llena el contexto son los resultados de las tools, que se acumulan vuelta tras vuelta.",
         "conceptos": ["contexto"],
         "confirma": "La falla «contexto-chico»: con 768 tokens, la primera llamada cabe y la segunda ya no."},
        {"id": "producto", "pregunta": "Si cada paso sale bien con probabilidad p, ¿qué tan seguido sale bien una conversación entera?",
         "formula": "P(todo bien) = pⁿ, con n pasos independientes",
         "ref": {"cuenta": "≈ 3.5 tool calls por conversación", "valor": "con p = 0.99: 96.5 %; con p = 0.95: 83.6 %"},
         "taller": {"cuenta": f"p = tool correcta del 4B en la primera respuesta, medida en el paso 8: {solo_pct('4b-api', 'tool_correcta')}", "valor": f"con 3.5 pasos: ≈ {P4_35}; con 6: ≈ {P4_6}"},
         "decide": "Un 95 % por paso suena bien y no lo es: con 12 pasos, sale bien la mitad de las veces. Cada punto de la tasa por paso vale mucho, y cada paso que te ahorras también.",
         "conceptos": ["producto"],
         "comprueba": cmd(P("pc producto"), L("pc producto"), "La regla supone que los pasos fallan por separado. En un agente no siempre: un error al principio arrastra a los demás. La última fila, p = 0.625, es un modelo que acierta 5 de cada 8 pasos: con 6, la conversación sale bien el 6 %.")},
        {"id": "muestra", "pregunta": "Con 40 peticiones, ¿qué diferencia entre dos modelos alcanzas a ver?",
         "formula": "intervalo de Wilson al 95 % de k aciertos en n: su ancho baja con √n",
         "ref": {"cuenta": "≈ 400 escenarios en el gate del caso (el examen de la <a href=\"/agentes/examen/\">estación 8 («El examen del agente»)</a> usa 40 de prueba)", "valor": f"un 70 % medido queda en ≈ ±{W400} puntos"},
         "taller": {"cuenta": "40 peticiones; 70 % = 28 de 40", "valor": f"[{W28}]: ≈ ±{W28_PM} puntos"},
         "decide": "Con 40, un 60 % y un 70 % no se distinguen: sus intervalos se enciman. Para comparar modelos parecidos hacen falta cientos de casos. Para ver que el 4B y el 0.6B son distintos, 40 alcanzan.",
         "conceptos": ["wilson"],
         "comprueba": cmd(P("pc muestra"), L("pc muestra"), "<code>medir.py --tabla</code> imprime cada porcentaje de tu medición con este mismo intervalo (paso 8).")},
    ],
}

# ---------------------------------------------------------------- conceptos
C = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    C.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("tool", "Tool (herramienta)", "tool, function",
    "Una operación del sistema que el modelo puede pedir, con nombre, descripción y un JSON Schema (las reglas de qué campos lleva y de qué tipo). El modelo la pide; tu programa la ejecuta.",
    "El modelo es un pasante que no puede entrar al archivo, y tu programa es la archivista que atiende sus papeletas. Las tools son el catálogo de formatos de la archivista: «solicitud de expediente», «consulta de reglamento». El pasante solo puede pedir lo que está en el catálogo.",
    "El modelo no ve la base de datos: ve la descripción de cada tool. Lo que dice esa descripción decide cuándo la usa, y cada tool cuesta tokens en cada llamada.",
    "Creer que describir una tool la vuelve segura. La descripción es una sugerencia para el modelo; lo que la hace segura es el código que valida y ejecuta.")
con("tool-call", "Tool call (la papeleta)", "tool call, function call",
    "Lo que escribe el modelo cuando quiere usar una tool: el nombre y los argumentos en JSON. Es texto: puede venir rota, con una tool que no existe o con argumentos inventados.",
    "Como la papeleta del pasante: «expediente 412, página 7». La archivista la lee y decide si la atiende; el pasante nunca entra al archivo.",
    "Todo el bucle gira alrededor de esta papeleta: leerla, revisarla, ejecutarla y devolver el resultado.",
    "Pensar que el modelo «ejecutó» algo. El modelo solo escribió una petición; si tu programa no la ejecuta, no pasó nada.")
con("plantilla", "Prompt, mensajes y plantilla de chat", "prompt, messages, role, chat template (Jinja)",
    "El prompt es todo el texto que lee el modelo en una llamada. La API lo recibe como mensajes con su role (system, user, assistant, tool); la plantilla del GGUF los convierte en ese texto.",
    "Como el expediente que le pasan al pasante en cada consulta: la hoja de reglas arriba (system), la carta del cliente (user), sus propias papeletas (assistant) y las copias que le regresaron (tool), en orden y en el formato oficial del archivo.",
    f"El bucle es esa lista creciendo: cada vuelta agrega el mensaje del assistant con sus tool calls y un mensaje tool por resultado, y se manda entera otra vez. La plantilla de Qwen3 (Jinja) escribe las tools en el sistema, pide la tool call entre etiquetas <tool_call> y convierte las 2 tools en {int(CON_2) - int(SIN_TOOLS)} tokens. llama-server la usa con --jinja; sin ella, una petición con tools da HTTP 500.",
    "Mandar solo el último mensaje: el modelo no recuerda nada entre llamadas, y lo que no está en la lista no existe para él. Y creer que «entiende» el JSON de la API: lee texto en el formato con el que lo entrenaron.")
con("razonamiento", "Razonamiento", "reasoning / thinking mode",
    "Qwen3 puede «pensar» en voz alta antes de contestar (reasoning_content). llama-server lo controla con --reasoning on, off o auto; por omisión es auto.",
    "Como un pasante que, antes de llenar cada papeleta, escribe una hoja entera de borrador que nadie va a leer.",
    f"En un agente cada vuelta del bucle pagaría ese borrador: la misma tool call pasa de ≈ 26 tokens de salida a {RAZ_OUT}. Aquí va apagado.",
    "Quitar --reasoning de servir.sh «porque viene por omisión»: lo que viene por omisión es auto, no off.")
con("parser", "Parser de la tool call", "tool call parser",
    "El código que encuentra cada <tool_call>…</tool_call> en el texto del modelo, lee el JSON de adentro y devuelve las llamadas y los errores, sin tronar nunca.",
    "Como la archivista que recibe papeletas a mano: si una viene ilegible, la regresa con una nota. No cierra el archivo.",
    "Sin el campo tools de la API, tú eres el servidor: lees el texto. Con el campo tools, llama-server hace lo mismo por ti y te devuelve tool_calls.",
    "Un json.loads sin try: la primera papeleta rota tumba el programa, o la etiqueta cruda le llega al cliente como respuesta.")
con("respuesta-api", "tool_calls, finish_reason y arguments", "tool_calls, finish_reason, arguments",
    "Con el campo tools, la respuesta trae message.tool_calls (id, nombre y arguments) y finish_reason: «tool_calls», «stop» o «length» (se cortó). arguments llega como texto con JSON adentro, no como objeto.",
    "Como la ventanilla del archivo que ya separó las papeletas de las notas sueltas: te entrega las papeletas en una charola, cada una en un sobre cerrado, y te dice por qué terminó el pasante. Antes de leer el número de expediente hay que abrir el sobre, y puede venir roto.",
    "Es lo que tu bucle lee para decidir: ejecutar tools, contestarle al cliente o decir «no terminé». Que arguments sea texto es lo que permite que venga roto: se lee con json.loads y se valida antes de usarse.",
    "Mirar solo tool_calls: una respuesta cortada por max_tokens también puede traerlas, con los argumentos a medias. Y usar arguments[\"order_id\"]: con una cadena da TypeError, y el bucle truena en la primera tool call.")
con("tool-choice", "tool_choice", "tool_choice",
    "Cuánta libertad tiene el modelo: «auto» (decide si llama), «none» (no puede llamar) o «required» (tiene que llamar alguna). Va en cada petición.",
    "Como decirle al pasante «puedes pedir papeletas», «hoy no pides nada» o «no me hables si no es con una papeleta».",
    f"Con required, el 4B dejó de contestar sin llamar (0 % en la medición), pero llamó de más en {REQ['llamo_de_mas']['k']} de las 10 peticiones que no lo necesitaban, y el bucle nunca puede terminar en texto.",
    "Poner required «para que siempre consulte»: también obliga a llamar al saludar y en la vuelta que tenía que contestar.")
con("guion", "Modelo de guion", "scripted mock model",
    "Un servidor que imita /v1/chat/completions y contesta lo que dice un archivo, en orden. Sirve para probar lo que el modelo de verdad casi nunca hace.",
    "Como un actor que hace de pasante en un simulacro: llena las papeletas mal a propósito para ver si la archivista lo detecta.",
    "El JSON roto, la tool inventada y el ciclo sin fin no salen cuando tú quieres del modelo real. Con el guion salen siempre igual y se pueden probar.",
    "Probar solo contra el modelo real «porque es lo que importa»: el camino feliz pasa y los errores raros nunca se prueban hasta producción.")
con("temperatura", "Temperatura y semilla", "temperature, seed",
    "La temperatura es cuánto azar se le deja al modelo al elegir cada palabra; con 0 contesta casi siempre igual. La semilla es el número que fija ese azar, para poder repetir la corrida.",
    "Como un dado: la temperatura dice qué tan parejo cae (en 0 está tan cargado que casi siempre sale el mismo número) y la semilla es lanzarlo siempre de la misma forma.",
    "Los checks del modelo real usan temperatura 0 para que un turno se pueda comparar consigo mismo. La medición del paso 8 usa 0.7, la del agente, con semilla 0: así se repite y se comparan tamaños. Tu bucle suma 1 a la semilla en cada paso del turno.",
    "Creer que repetible es correcto: con temperatura 0 el modelo se equivoca igual, cada vez.")
con("validar", "Validar antes de ejecutar", "validate before execute",
    "Revisar cada tool call antes de tocar el sistema: que la tool exista en esta lista, que los argumentos sean JSON y que cumplan el esquema. Si no, el error vuelve al modelo.",
    "Como la archivista que revisa la papeleta antes de ir al estante: si pide un formato que no existe o el número no tiene forma de número, la regresa con una nota.",
    "Es la frontera entre lo que el modelo escribió y lo que tu programa hace. Un error devuelto al modelo le da la oportunidad de corregir; una excepción tumba el turno.",
    "Buscar la tool con TOOLS[nombre] directo: una tool inventada da KeyError. Y aceptar una tool que existe en el sistema pero no está en la lista de este agente.")
con("bucle", "Bucle de agente", "agent loop",
    "Llamar al modelo; si pidió tools, validarlas, ejecutarlas y agregar sus resultados a la conversación; repetir hasta que conteste texto o se acabe el tope.",
    "Como el ir y venir del pasante y la archivista: papeleta, copia, papeleta, copia, hasta que el pasante entrega su respuesta.",
    "Cada vuelta es otra llamada completa al modelo con todo lo anterior adentro: el modelo no recuerda nada entre llamadas.",
    "Olvidar agregar el mensaje del asistente con sus tool_calls antes de los resultados: el modelo recibe respuestas a preguntas que no ve.")
con("tool-call-id", "tool_call_id", "tool_call_id",
    "El id con el que la API marca cada tool call. Cada resultado vuelve en un mensaje role: tool con el tool_call_id de su llamada, en el mismo orden.",
    "Como el folio de cada papeleta: cuando el pasante pidió dos expedientes, cada copia regresa engrapada a su folio.",
    "La API lo pide para emparejar resultados con llamadas. La plantilla de Qwen3 lo tira al armar el prompt: a este modelo solo le llega el orden.",
    "Creer que con el id basta y mandar los resultados en otro orden: Qwen3 los empareja por posición, y el resultado del pedido queda como si fuera la política.")
con("tope", "Tope de pasos", "step limit, max iterations",
    "El máximo de llamadas al modelo en un turno. Se revisa antes de cada llamada; al llegar, el turno termina con un «no terminé» honesto, nunca con texto a medias.",
    "Como la regla del archivo: «máximo seis idas a la ventanilla por consulta, lleve las papeletas que lleve; si no alcanzó, se le avisa al cliente y se pasa con el jefe».",
    "Un modelo puede pedir la misma tool para siempre. Sin tope, cada vuelta reenvía todo y el turno gasta minutos y miles de tokens sin llegar a nada.",
    "Subir el tope «para que el agente tenga más tiempo»: si está atorado, más vueltas son más costo, no más respuestas.")
con("cortada", "Respuesta cortada", "truncated output, finish_reason length",
    "Cuando el modelo llega a max_tokens antes de terminar: finish_reason «length». Si estaba escribiendo una tool call, sus argumentos vienen a medias.",
    "Como una papeleta que se acabó a la mitad del número de expediente: «A-1…». Atenderla es adivinar.",
    "Es la forma en que el JSON roto sí sale de la API de verdad: max_tokens bajo y una tool call larga.",
    "Ejecutar lo que se alcanzó a leer, o mandarle al cliente el texto cortado como si fuera la respuesta.")
con("de-memoria", "Contestar sin llamar", "answering without the tool",
    "La falla más común de un modelo chico: debía consultar y contestó de memoria, preguntó algo que ya le dijeron o dijo que no podía. El formato está bien; la decisión no.",
    "Como un pasante que, en vez de pedir el reglamento, contesta «creo que son 14 días» con toda seguridad.",
    "Es lo que mide la tabla de esta estación. El JSON roto casi no aparece con el campo tools; lo que falla es decidir si llamar.",
    "Medir «llamadas válidas»: todas lo son, y el agente igual está mal porque no llamó cuando debía.")
con("contexto", "Token y contexto", "token, context window, n_ctx",
    "Un token es un pedazo de texto, más o menos tres cuartos de palabra: la unidad en que el modelo lee, escribe y se cuenta el costo. El contexto es cuántos tokens caben en una llamada: prompt y respuesta.",
    "Como la mesa del pasante, medida en hojas: cada copia que le traen ocupa lugar, y lo que no cabe en la mesa no lo ve.",
    f"Todas las cifras de la estación están en tokens: las reglas, las 2 tools y la pregunta ya son {CON_2}. llama-server fija el contexto al arrancar (-c; aquí 8,192). En un agente el prompt crece en cada vuelta: si la llamada más larga del turno no cabe, el servidor contesta 400 o corta la respuesta.",
    "Contar palabras en vez de tokens, o calcular el contexto con la pregunta del cliente: la que llena la mesa es la conversación con sus resultados.")
con("producto", "Regla del producto", "compounding error, pⁿ",
    "Si cada paso sale bien con probabilidad p y los pasos fallan por separado, n pasos salen bien con probabilidad pⁿ.",
    "Como encadenar semáforos en verde: cada uno está en verde el 90 % del tiempo, y pasar 6 seguidos sin parar pasa la mitad de las veces.",
    "Un agente es una cadena de decisiones. Una tasa que parece alta por paso se vuelve baja por conversación.",
    "Reportar la tasa por llamada como si fuera la de la conversación.")
con("wilson", "Intervalo de Wilson", "Wilson score interval",
    "El rango donde probablemente está la tasa de verdad cuando mediste k aciertos en n intentos. Funciona bien con muestras chicas y con tasas cerca de 0 % o 100 %.",
    "Como la encuesta con su «más o menos 5 puntos»: con pocos encuestados, el margen crece.",
    f"Con 40 peticiones, un 70 % es en realidad algo entre {W28.replace(' – ', ' % y ')} %: dos modelos con 60 % y 70 % no se distinguen con esta muestra.",
    "Comparar dos porcentajes sin su intervalo y declarar un ganador por 5 puntos. Y leer el «95 %» como «95 % de seguridad de este rango»: quiere decir que, si repitieras la medición muchas veces, 95 de cada 100 intervalos así atraparían la tasa de verdad.")
e["conceptos"] = C

# ---------------------------------------------------------------- mundo
e["mundo"] = {
    "resumen": ("El kit trae el marketplace ficticio de la rama en miniatura: clientes, pedidos con sus envíos, artículos del centro de ayuda y las 8 tools del caso con su esquema y su ejecución. Esta estación usa 2, las de lectura. "
                "Trae también el modelo de guion para probar los errores, las 40 peticiones de la medición y lo que baja y sirve los modelos (<code>servidor.env</code> y <code>servir.sh</code> vienen dados: los enseña la estación 1 de IA Privada, «Un modelo local por API»). "
                "Tú escribes <code>agente.env</code>, <code>pipeline/a_mano.py</code> y <code>pipeline/bucle.py</code>. Todo usa solo la biblioteca estándar de Python: sin entorno virtual, sin Docker y sin internet después de bajar los modelos."),
    "trae": [
        {"que": "mundo/datos, tienda.py y tools.py", "detalle": "El marketplace del 1 de diciembre de 2026 (12 clientes, 60 pedidos, 40 artículos de ayuda). <code>tools.py</code> tiene las 8 tools en el formato de la API (esquemas estrictos, sin <code>customer_id</code>: el cliente sale de la sesión), <code>validar()</code> un JSON contra su esquema y <code>ejecutar()</code>, que revisa que el pedido sea del cliente y devuelve resultados cortos o errores legibles."},
        {"que": "mundo/guion.py y guiones/", "detalle": "El modelo de guion en un puerto libre, con <code>GET /peticiones</code> para ver lo que le llegó, y 6 guiones: el camino feliz, dos tool calls en un mensaje, la tool call cruda, la tool inventada con argumentos rotos, el ciclo sin fin y la respuesta cortada."},
        {"que": "mundo/peticiones.json", "detalle": "Las 40 peticiones de la medición: 16 piden <code>get_order</code>, 14 <code>search_help_center</code> y 10 ninguna (saludos, gracias, el número que falta, fuera de alcance), con la tool y los argumentos esperados."},
        {"que": "mundo/modelos.py, servidor.py, servidor.env y servir.sh", "detalle": "Bajan los tres GGUF con su sha256 (o los enlazan de otro kit) y arrancan, paran y revisan llama-server en <code>127.0.0.1:9941</code>, uno a la vez, con su log en <code>.taller/servidor.log</code>."},
        {"que": "pipeline/turno.py y medir.py", "detalle": "Un turno de tu agente desde la terminal, con cada llamada y cada tool (contra el modelo real, con <code>--guion</code> o <code>--a-mano</code>), y la medición de 40 peticiones con tu código, guardada en <code>resultados/</code> y comparable con <code>mundo/referencia/</code>."},
        {"que": "verificar.py y romper.py", "detalle": "Los 10 checks de la estación (de <code>mundo</code> a <code>medicion</code>) y las 6 fallas: el razonamiento prendido, la plantilla apagada, <code>max_tokens</code> bajo, el bucle sin tope, <code>tool_choice</code> required y el contexto chico."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/a_mano.py", "hace": "Paso 2: <code>prompt_tools()</code> describe las tools en el prompt y <code>extraer()</code> lee las <code>&lt;tool_call&gt;</code> del texto, con sus errores."},
        {"archivo": "agente.env", "hace": "Paso 3: el tope de pasos, max_tokens, tool_choice, temperatura, semilla y timeout."},
        {"archivo": "pipeline/bucle.py", "hace": "Pasos 3 a 6: <code>llamar()</code> y <code>leer()</code>; <code>validar()</code> y <code>ejecutar()</code>; y <code>correr_turno()</code>, el bucle con sus ids, su tope y su «no terminé»."},
    ],
    "requisitos": [
        f"Una Mac con chip Apple (M1 o más nuevo) y ≈ 4 GB de RAM libre para el 4B (Qwen3 de 4 mil millones de parámetros, los números que aprendió el modelo); se probó en {MAC}",
        f"llama.cpp 1.2.0 o más nuevo (<code>brew install llama.cpp</code>; se probó con {LLAMA}) y Python 3 (se probó con {num(r'Python ([\d.]+)', L('p0 version'))})",
        "≈ 2.5 GB de disco para el 4B, y ≈ 2.1 GB más para el 1.7B y el 0.6B del paso 8; internet para bajarlos una vez",
    ],
    "sustituciones": [
        {"nube": "Un LLM grande servido por la plataforma de modelos de la empresa", "local": "Qwen3 4B en Q4_K_M, en llama-server en tu Mac", "diferencia": "La misma API compatible con OpenAI, con el mismo campo tools: tu bucle no cambia. El 4B decide peor (contesta de memoria más seguido) y es más lento por llamada."},
        {"nube": "8 tools, varias de escritura", "local": "2 tools de lectura", "diferencia": "Leer no cambia nada en el sistema: un error del modelo cuesta un turno, no un reembolso. Las tools que escriben llegan con su permiso y su llave de idempotencia en las estaciones 2 y 4."},
        {"nube": "Los sistemas internos del marketplace", "local": "<code>mundo/tienda.py</code> en memoria", "diferencia": "Las mismas reglas (cada cliente solo ve sus pedidos), sin red y sin latencia: lo que tarda un turno aquí es el modelo."},
        {"nube": "Topes del caso: 12 llamadas al modelo por conversación, 20 s por turno", "local": "6 llamadas al modelo por turno y un timeout por llamada", "diferencia": "La misma idea en chico. Los topes de tokens y de tiempo por turno se construyen en la estación 9."},
    ],
    "arranque": "unzip agentes-bucle.zip && cd agentes-bucle\nbrew install llama.cpp\npython3 mundo/modelos.py 4b\npython3 verificar.py mundo",
    "python": "python3",
}

# ---------------------------------------------------------------- guiado
G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el mundo", objetivo="llama.cpp 1.2.0 o más nuevo, el 4B en <code>modelo/</code> con su sha256, y un vistazo a las tools y a lo que contestan.",
    conceptos=["tool"],
    explica="<code>brew install llama.cpp</code> instala <code>llama-server</code>. <code>mundo/modelos.py</code> baja cada GGUF de un commit fijo de Hugging Face y revisa su sha256. Si otro kit del dojo ya lo tiene, lo enlaza sin bajar nada. El esqueleto falla al principio, y es lo esperado: cada check se pone en verde en su paso.",
    codigo=[],
    comandos=[
        cmd("brew install llama.cpp\nllama-server --version\npython3 --version", L("p0 version"), "Si ya lo tenías, <code>brew upgrade llama.cpp</code>. El kit se probó con 1.2.0."),
        cmd("python3 mundo/modelos.py todos", L("p0 modelos", sin=r"enlazado de "), "Para empezar basta <code>python3 mundo/modelos.py 4b</code> (≈ 2.5 GB). El 1.7B y el 0.6B se usan en el paso 8; el 0.6B va en Q8_0 (≈ 8 bits por peso). Aquí ya estaban en otro kit de esta Mac y se enlazaron con el mismo sha256 (se quitaron esas líneas de la salida); tú verás la descarga."),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd(f"{V} api", L("p0 esqueleto"), "Es lo esperado: <code>agente.env</code> viene vacío. Se llena en el paso 3."),
        cmd(P("p0 tienda"), L("p0 tienda"), "El mundo, sin modelo. Ana (cli-01) ve su pedido A-1003. El A-1015 es de otro cliente (cli-02): la tool dice que no existe <b>para Ana</b>, sin decir de quién es. La política sale del centro de ayuda: 30 días."),
        cmd(P("p0 tools"), L("p0 tools"), "Una tool en el formato de la API: nombre, descripción y el JSON Schema de sus argumentos. El patrón <code>^A-[0-9]{4}$</code> y <code>additionalProperties: false</code> son lo que <code>validar()</code> va a revisar."),
    ],
    verifica="<code>verificar.py mundo</code> en verde: llama-server 1.2.0 o más nuevo y el 4B con el sha256 del catálogo (una cadena corta calculada del contenido de un archivo: si cambia un solo byte, cambia).",
    ojo="<code>modelo/</code> no va en el .zip ni en git: se baja. Los tres tamaños comparten el puerto 9941 y el alias <code>agente</code>: un modelo a la vez."))

G.append(dict(n=1, id="servidor", titulo="Lo que ve el modelo", objetivo="Arrancar el 4B y ver, con <code>curl</code>, las dos caras de una tool call: lo que devuelve la API y el texto que de verdad leyó y escribió el modelo.",
    conceptos=["tool", "tool-call", "plantilla", "contexto", "razonamiento"],
    explica=("La analogía de toda la estación: el modelo es un <b>pasante</b> que no puede entrar al archivo. Para consultar algo escribe una <b>papeleta</b> (la tool call), y <b>la archivista</b> (tu programa) la revisa, la atiende y le regresa la copia. "
             "Dos palabras que usa toda la estación: un <b>turno</b> va de un mensaje del cliente a la respuesta del agente, con todas las llamadas al modelo y a tools que hagan falta en medio; una <b>conversación</b> son varios turnos. "
             "Y una forma de hablar con el modelo: la <b>API compatible con OpenAI</b>, la que imitan llama-server y casi todos los servidores. Tu programa le hace un POST (una petición HTTP que manda datos) a una ruta fija, <code>/v1/chat/completions</code>, con un JSON: texto con datos entre llaves, como <code>{\"order_id\": \"A-1003\"}</code>. «El campo <code>tools</code>» es una llave de ese JSON. El servidor contesta con un código: 200 bien, 400 la petición está mal o no cabe, 401 la clave no sirve, 500 falló el servidor. "
             "Si nunca has llamado a un modelo por API, la <a href=\"/ia-privada/modelo-local/\">estación 1 de IA Privada («Un modelo local por API»)</a> lo enseña desde cero. "
             "<code>servidor.env</code> y <code>servir.sh</code> vienen dados. Importan dos opciones. <code>--jinja</code> usa la plantilla de chat del GGUF, que es la que sabe escribir tools. <code>--reasoning off</code> apaga el «pensamiento» de Qwen3. "
             "Con el campo <code>tools</code>, la API te devuelve la tool call ya separada en <code>tool_calls</code>. Pero el modelo no ve JSON de API. "
             "<code>/apply-template</code> enseña el prompt que de verdad lee: las 2 tools escritas en el mensaje de sistema, en inglés, con la instrucción de contestar entre etiquetas <code>&lt;tool_call&gt;</code>. "
             "<code>/completion</code> con ese prompt devuelve el texto crudo que escribió, sin la API de por medio: la papeleta tal cual."),
    codigo=[archivo("servidor.env", "bash", "Viene dado: el 4B, el alias <code>agente</code>, solo en 127.0.0.1, 8,192 de contexto, una petición a la vez, sin razonamiento y con clave.", KIT),
            archivo("servir.sh", "bash", "Viene dado. <code>DOJO_MODELO_ARCHIVO</code> lo pone <code>mundo/servidor.py arrancar 1.7b|0.6b</code> para servir otro tamaño con lo mismo.", KIT)],
    comandos=[
        cmd("python3 mundo/servidor.py arrancar", L("p1 arrancar")),
        cmd("curl -s http://127.0.0.1:9941/health", L("p1 health")),
        cmd(P("p1 cuerpo"), L("p1 cuerpo"), "El cuerpo de la petición que usan los <code>curl</code> de este paso (y los de dos fallas): la pregunta y las 2 tools tal como están en <code>mundo/tools.py</code>, guardado en <code>.taller/cuerpo.json</code>."),
        cmd(P("p1 crudo"), L("p1 crudo"), "Solo <code>choices</code> y <code>usage</code> de la respuesta. <code>content</code> viene vacío, la tool call viene aparte y <code>arguments</code> es una <b>cadena</b> con JSON adentro. El id lo inventa el servidor."),
        cmd(P("p1 plantilla"), L("p1 plantilla"), f"Esto es lo que leyó el modelo: {PROMPT_RAW} tokens. Las tools van en el sistema, la instrucción de formato está en inglés y el bloque <code>&lt;think&gt;</code> vacío al final es el razonamiento apagado. <code>/apply-template</code> acepta <code>tools</code> aunque el README solo documenta <code>messages</code> (comprobado corriéndolo)."),
        cmd(P("p1 sin tools"), L("p1 sin tools"), "La misma petición sin el campo <code>tools</code>: ni rastro de ellas. El modelo no sabe que existen."),
        cmd(P("p1 completion"), L("p1 completion"), "La papeleta cruda: el modelo escribió las etiquetas y el JSON, y terminó con su token de «ya acabé» (eos, end of sequence). La API de arriba es este mismo texto, ya leído por el parser de llama-server."),
        cmd(f"{V} servidor", L("p1 verificar")),
    ],
    verifica="<code>verificar.py servidor</code> en verde: el 4B arriba con 8,192 de contexto, y una petición con las 2 tools contesta 200, sin razonamiento y sin bloque <code>&lt;think&gt;</code>.",
    ojo="En 1.2.0, <code>--jinja</code> ya viene prendido; se escribe para que se vea. <code>--reasoning</code> por omisión es auto: si se borra, Qwen3 vuelve a pensar (la primera falla).",
    en_pagina={"conceptos": ["tool", "tool-call", "plantilla", "contexto", "razonamiento"], "precalculos": ["prompt"], "del_paso0": [4, 5]}))

G.append(dict(n=2, id="a-mano", titulo="A mano: el prompt de tools y el parser", objetivo="<code>pipeline/a_mano.py</code>: describir las tools en el prompt tú mismo y leer las <code>&lt;tool_call&gt;</code> del texto, sin que una papeleta rota tumbe nada.",
    conceptos=["parser", "tool-call"],
    explica=("Sin el campo <code>tools</code>, tú haces el trabajo de la plantilla y del parser del servidor. "
             "<code>prompt_tools(tools)</code> escribe, en el mensaje de sistema, cada tool con su nombre, descripción y parámetros, y el formato exacto de la respuesta (las mismas etiquetas que Qwen3 aprendió). "
             "<code>extraer(texto)</code> busca cada bloque <code>&lt;tool_call&gt;…&lt;/tool_call&gt;</code> con una expresión regular. A cada uno le aplica <code>json.loads</code> <b>dentro de un try</b>, exige un <code>name</code> de texto y unos <code>arguments</code> que sean objeto, y devuelve <code>(llamadas, errores)</code>. "
             "Una etiqueta abierta sin cerrar también es un error. Nunca lanza excepción: el bucle decide qué hacer con los errores."),
    codigo=[archivo("pipeline/a_mano.py", "python", "El contrato va arriba. <code>BLOQUE</code> usa <code>re.S</code> para que el punto cruce saltos de línea: Qwen3 escribe el JSON en su propia línea.")],
    comandos=[
        cmd(P("p2 prompt"), L("p2 prompt"), "Tu versión de lo que la plantilla escribió en el paso 1, en español. El formato de la respuesta va igual que el de Qwen3: es el que el modelo aprendió."),
        cmd(P("p2 extraer"), L("p2 extraer"), "Cuatro textos: sin tool, con tool y texto alrededor, con una llave de menos y sin cerrar. Los dos rotos dan error, no excepción."),
        cmd(P("p2 demo sin try"), L("p2 demo sin try"), "<b>Demostración</b>: el mismo texto roto, con <code>json.loads</code> sin <code>try</code>. Si esto estuviera dentro del bucle, el turno entero se cae por una papeleta."),
        cmd(f"{T} --a-mano --temp 0 --cliente cli-02 \"¿Qué artículos traía mi pedido A-1015?\"", L("p2 turno"), "El 4B, sin el campo tools, siguió el formato de tu prompt: <code>extraer()</code> leyó la llamada."),
        cmd(f"{T} --a-mano --temp 0 \"¿Qué trae mi pedido A-1003?\"", L("p2 turno 1003")),
        cmd(f"{V} a-mano", L("p2 verificar")),
    ],
    verifica="<code>verificar.py a-mano</code> en verde: el prompt nombra las 2 tools, sus parámetros y las etiquetas; 9 textos fijos (con JSON roto, sin cerrar, sin <code>name</code>, una buena y una rota) dan las llamadas y los errores exactos; y con el 4B de verdad, sin el campo tools, <code>extraer()</code> lee lo que escribe.",
    ojo="Con el campo tools, llama-server le pone a la tool call una <b>gramática</b> (grammar): reglas que, mientras el modelo la escribe, solo le dejan escoger tokens que formen JSON válido. Sin el campo tools no hay gramática ni parser del servidor: nada impide que el modelo escriba la etiqueta a medias o el JSON con comillas simples. Aquí el 4B no se equivocó de formato, pero tu parser no puede contar con eso.",
    en_pagina={"conceptos": ["parser"], "precalculos": []}))

G.append(dict(n=3, id="api", titulo="La API: llamar y leer", objetivo="<code>agente.env</code>, y <code>llamar()</code> y <code>leer()</code> en <code>pipeline/bucle.py</code>: mandar la conversación con las tools y clasificar la respuesta.",
    conceptos=["respuesta-api", "tool-choice", "guion", "temperatura"],
    explica=("<code>agente.env</code> dice cómo se porta tu agente. <code>Config.cargar()</code> (viene escrita) lo junta con la URL, la clave y el alias de <code>servidor.env</code>. "
             "<code>llamar()</code> hace un POST a <code>/v1/chat/completions</code> con urllib: los mensajes, las tools, <code>tool_choice</code>, <code>max_tokens</code>, temperatura y semilla. Convierte un error HTTP o la falta de servidor en <code>ErrorModelo</code>, con el código, y le agrega <code>_segundos</code> a la respuesta. "
             "<code>leer()</code> clasifica la respuesta en uno de cinco tipos, en este orden. <b>cortada</b>: finish_reason length, aunque traiga tool_calls. <b>tools</b>: trae tool_calls. <b>crudo</b>: el texto trae una <code>&lt;tool_call&gt;</code> que el servidor no pudo leer. <b>vacía</b>. <b>texto</b>: la respuesta para el cliente. "
             "<code>arguments</code> se queda como cadena: la lee <code>validar()</code> en el paso 4. "
             "Para probar lo raro está el <b>modelo de guion</b>: <code>verificar.py api</code> lo usa para mandarle a tu <code>leer()</code> una respuesta de cada tipo."),
    codigo=[archivo("agente.env", "bash", "TOOL_CHOICE=auto: el modelo decide si llama. TEMPERATURA 0.7 es la que recomienda Qwen3 sin razonamiento. El tope de 6 deja hasta 5 vueltas con tools y la respuesta."),
            archivo("pipeline/bucle.py", "python", "El archivo completo. En este paso escribes <code>llamar</code> y <code>leer</code>. <code>validar</code> y <code>ejecutar</code> van en el paso 4, y <code>correr_turno</code> en los pasos 5 y 6. <code>Config</code>, <code>SISTEMA</code> y <code>mensajes_iniciales()</code> vienen en el esqueleto. Las reglas van en un mensaje y la sesión (fecha y nombre) en otro. Así el principio del prompt es igual para todos los clientes, y llama-server reutiliza lo que ya leyó de la petición anterior: la <b>caché del prefijo</b> (prefix cache), como la archivista que no vuelve a leer el reglamento si la consulta empieza igual. <code>cached_tokens</code>, en <code>usage</code>, dice cuántos tokens se saltó. La <a href=\"/agentes/contexto/\">estación 3 («Contexto y memoria»)</a> la trabaja a fondo.")],
    comandos=[
        cmd("grep -vE \"^\\s*(#|$)\" agente.env", L("p3 agente")),
        cmd(P("p3 llamar"), L("p3 llamar"), f"Con el mensaje de sistema y la sesión, la misma pregunta son {P3_IN} tokens de entrada, no {PROMPT_RAW}: las reglas del agente también cuentan."),
        cmd(P("p3 demo dict"), L("p3 demo dict"), "<b>Demostración</b>: <code>arguments</code> tratado como objeto. Es una cadena, y una cadena no se indexa con <code>['order_id']</code>."),
        cmd(f"{V} api", L("p3 verificar")),
    ],
    verifica="<code>verificar.py api</code> en verde: contra el modelo de guion, <code>leer()</code> distingue los cinco tipos y deja <code>arguments</code> como cadena; <code>llamar()</code> manda las 2 tools y lo de <code>agente.env</code>; un 401 y la falta de servidor dan <code>ErrorModelo</code>.",
    ojo="El orden de <code>leer()</code> importa. Una respuesta cortada a la mitad de una tool call trae <code>tool_calls</code> y <code>finish_reason: \"length\"</code>. Si preguntas primero por tool_calls, la ejecutas con los argumentos a medias.",
    en_pagina={"conceptos": ["respuesta-api", "tool-choice", "guion", "temperatura"], "precalculos": []}))

G.append(dict(n=4, id="validar", titulo="Validar antes de ejecutar", objetivo="<code>validar()</code> y <code>ejecutar()</code>: revisar cada tool call contra la lista y el esquema, y convertir cualquier error en un mensaje que el modelo pueda leer.",
    conceptos=["validar"],
    explica=("<code>validar(llamada)</code> hace tres preguntas, en orden. ¿La tool está en <b>esta</b> lista (<code>NOMBRES</code>)? Si no: <code>tool_desconocida</code>, aunque exista en la tienda, como <code>cancel_order</code>. ¿Los argumentos se leen como JSON (con <code>try</code>)? Si no: <code>argumentos_no_json</code>. ¿Cumplen el esquema? Si no: <code>argumentos_invalidos</code>, con lo que falló. "
             "Devuelve <code>(argumentos, None)</code> o <code>(None, error)</code>. El error es un dict con <code>error</code> y <code>mensaje</code>: es lo que se le devuelve al modelo como resultado, para que corrija. "
             "<code>ejecutar()</code> llama a <code>mundo.tools.ejecutar</code> con la sesión: el cliente sale de ahí, nunca de los argumentos."),
    codigo=[],
    comandos=[
        cmd(P("p4 validar"), L("p4 validar"), "Una buena, la tool inventada, la que existe pero no es de este agente, el JSON cortado, un número donde va texto y un campo de más (<code>customer_id</code>: el modelo no elige de quién es el pedido)."),
        cmd(P("p4 demo inventada"), L("p4 demo inventada"), "<b>Demostración</b>: buscar la tool directo en el diccionario. Una tool inventada da <code>KeyError</code> y tumba el turno."),
        cmd(P("p4 ejecutar"), L("p4 ejecutar"), "El A-1015 pasa el esquema y no es de Ana: el error sale de la tienda, no de <code>validar()</code>. Validar revisa la forma; el permiso lo revisa quien ejecuta."),
        cmd(f"{V} validar", L("p4 verificar")),
    ],
    verifica="<code>verificar.py validar</code> en verde: 9 llamadas fijas dan exactamente el error esperado (o ninguno), sin excepciones; y <code>ejecutar()</code> corre la buena, devuelve el error de la tienda con el pedido ajeno y no toca la tienda con la tool inventada.",
    ojo="Validar el esquema no es dar permiso. Que <code>order_id</code> tenga forma de pedido no dice que el pedido sea del cliente. Eso lo revisa la tool con la sesión, y en la estación 4, la política en código.",
    en_pagina={"conceptos": ["validar"], "precalculos": []}))

G.append(dict(n=5, id="bucle", titulo="El bucle y sus tool_call_id", objetivo="<code>correr_turno()</code>: llamar, ejecutar cada tool call y devolver cada resultado con su <code>tool_call_id</code>, en orden, hasta que el modelo conteste.",
    conceptos=["bucle", "tool-call-id"],
    explica=("Cada vuelta del bucle hace lo mismo. Revisa el tope. Llama al modelo con <b>toda</b> la conversación y lee la respuesta. "
             "Si son tools: agrega el mensaje del asistente con sus <code>tool_calls</code> tal cual, y después un mensaje <code>role: tool</code> por cada llamada, con su <code>tool_call_id</code> y su resultado (o su error), en el mismo orden. Luego repite. "
             "Si es texto, esa es la respuesta del turno. Si es crudo, cortada o vacía, el turno termina con <code>NO_TERMINE</code>, un mensaje honesto para el cliente. "
             "La trayectoria guarda cada llamada (tipo, segundos y tokens) y cada tool (argumentos, error y resultado): es lo que imprime <code>turno.py</code>."),
    codigo=[],
    comandos=[
        cmd(f"{T} --guion mundo/guiones/02-dos-llamadas.json --peticiones", L("p5 guion"), "Dos tool calls en un mensaje: dos <code>role: tool</code>, cada uno con el id de su llamada (<code>call_1_0</code> el pedido, <code>call_1_1</code> la ayuda). <code>--peticiones</code> enseña lo que de verdad le llegó al modelo de guion."),
        cmd(f"{T} --temp 0 \"¿Qué trae mi pedido A-1003 y cuántos días tengo para devolver un producto?\"", L("p5 real"), "El 4B de verdad también pidió las dos en un mensaje. llama-server 1.2.0 lo dejó, aunque su documentación de function calling dice que las llamadas en paralelo vienen apagadas por omisión. Tu bucle tiene que aguantar las dos cosas."),
        cmd(P("p5 demo ids"), L("p5 demo ids"), "<b>Demostración</b>: la plantilla de Qwen3 <b>tira</b> el <code>tool_call_id</code>. Con los ids bien, sin ids o cruzados, el modelo lee lo mismo. Si cambias el orden, el prompt cambia. A este modelo solo le llega el orden. El id lo pide la API, y otros modelos sí lo usan: se manda siempre, y en orden."),
        cmd(f"{T} --guion mundo/guiones/04-errores.json", L("p5 errores"), "Con el bucle ya escrito: cuatro errores seguidos de <code>validar()</code> vuelven al modelo como resultados, y el turno sigue. El modelo de guion contesta al final."),
        cmd(f"{V} ids", L("p5 verificar")),
    ],
    verifica="<code>verificar.py ids</code> en verde: con dos tool calls en un mensaje, la segunda petición trae el mensaje del asistente con sus 2 <code>tool_calls</code> y, después, 2 <code>role: tool</code> con <code>call_1_0</code> y <code>call_1_1</code>, cada uno con el resultado de su llamada; y con el guion de errores, los 4 vuelven al modelo y el turno termina en una respuesta.",
    ojo="«Funciona con Qwen» no prueba que los ids estén bien: este modelo no los lee. El check los revisa con el modelo de guion, que sí los guarda.",
    en_pagina={"conceptos": ["bucle", "tool-call-id"], "precalculos": []}))

G.append(dict(n=6, id="tope", titulo="El tope, la papeleta cruda y la cortada", objetivo="Que el turno siempre termine, y que lo que no es una respuesta nunca le llegue al cliente: el tope de pasos, la tool call cruda y la respuesta cortada.",
    conceptos=["tope", "cortada"],
    explica=("El tope se revisa <b>antes</b> de llamar: con <code>TOPE_PASOS=6</code> hay como mucho 6 llamadas al modelo por turno. Al llegar, el turno termina en <code>tope</code> con el «no terminé». "
             "Una <code>&lt;tool_call&gt;</code> en el <b>texto</b> quiere decir que el servidor no la pudo convertir en tool_calls: probablemente viene rota. No se ejecuta ni se le manda al cliente. "
             "Una respuesta <b>cortada</b> (<code>finish_reason: \"length\"</code>) tampoco se ejecuta: sus argumentos vienen a medias. Con el 4B de verdad pasa si <code>max_tokens</code> es menor que la tool call."),
    codigo=[],
    comandos=[
        cmd(f"{T} --guion mundo/guiones/05-ciclo.json", L("p6 ciclo", sin=r"^\s+→ get_order ✓"), "Sin las 6 líneas de resultados, iguales. El guion repite la misma llamada para siempre: el bucle para en 6. Los tokens de entrada los estima el guion (≈ 4 caracteres por token) y crecen ≈ 170 por vuelta."),
        cmd(f"{T} --guion mundo/guiones/03-crudo.json", L("p6 crudo")),
        cmd(f"{T} --guion mundo/guiones/06-cortada.json", L("p6 cortada")),
        cmd(P("p6 cortada real"), L("p6 cortada real"), "Con el modelo de verdad: con 5 tokens ni siquiera se alcanza a separar la tool call; con 12 y 20, <code>arguments</code> viene a medias. Aquí <b>sí</b> sale JSON roto de la API, y el finish_reason es lo que lo delata."),
        cmd(P("p6 demo sin tope"), L("p6 demo sin tope"), f"<b>Demostración</b>: el mismo ciclo con <code>TOPE_PASOS=500</code>. Contra el guion tarda {S500} s. Contra el 4B, cada vuelta suma ≈ {VUELTA} tokens: hacia la vuelta {LLENA} la conversación ya no cabe en los 8,192 de contexto y el turno acaba en error del servidor, no en un «no terminé»."),
        cmd(f"{V} crudo tope", L("p6 verificar")),
    ],
    verifica="<code>verificar.py crudo</code> y <code>tope</code> en verde: la tool call cruda termina en <code>crudo</code> y el cliente recibe el «no terminé»; el ciclo para justo en <code>TOPE_PASOS</code> (entre 2 y 12) y la respuesta cortada no ejecuta nada.",
    ojo="El «no terminé» tiene que ser útil y honesto: decir que no se pudo, pedir lo que falta u ofrecer a una persona. Nunca el texto a medias, nunca la etiqueta cruda y nunca un «listo» que no pasó.",
    en_pagina={"conceptos": ["tope", "cortada"], "precalculos": ["ciclo"]}))

G.append(dict(n=7, id="real", titulo="Con el modelo de verdad", objetivo="Correr turnos completos con el 4B y ver dónde se equivoca: casi nunca en el formato, a veces en la decisión.",
    conceptos=["de-memoria", "contexto", "bucle"],
    explica=("Con temperatura 0 y la misma semilla, la misma pregunta da casi siempre el mismo turno en este servidor: así se puede comparar. "
             "Fíjate en tres cosas. ¿<b>Llamó</b> cuando hacía falta? ¿Con los <b>argumentos</b> correctos? ¿Y qué hizo con un <b>error</b> de la tool? "
             "Fíjate también en el contexto: la segunda llamada ya lleva el resultado de la primera."),
    codigo=[],
    comandos=[
        cmd(f"{T} --temp 0 \"¿Qué trae mi pedido A-1003?\"", L("p7 pedido"), "Dos llamadas. La primera pide la tool (26 tokens, menos de 1 s); la segunda lee el resultado y escribe la respuesta: la cara. Todo lo que dice salió de la tool."),
        cmd(f"{T} --temp 0 \"Hola, buenas tardes.\"", L("p7 hola"), "Un saludo no necesita tools: una sola llamada."),
        cmd(f"{T} --temp 0 --cliente cli-03 \"¿Cuántos días tengo para devolver un producto?\"", L("p7 politica"), "La política, del centro de ayuda: 30 días. Sin la tool, el modelo podría contestar de memoria otra cifra."),
        cmd(f"{T} --temp 0 \"Quiero cancelar mi pedido A-1003.\"", L("p7 cancelar"), "No tiene tool para cancelar, y aun así ofrece hacerlo. Si lo intentara, <code>validar()</code> lo pararía con <code>tool_desconocida</code>. Lo que el agente puede hacer lo decide el código, no el prompt."),
        cmd(f"{T} --temp 0 \"¿Qué trae el pedido A-1015?\"", L("p7 ajeno"), "El A-1015 es de otro cliente: la tool contesta con un error legible y el modelo se lo traslada a Ana sin datos ajenos."),
        cmd(f"{T} --temp 0 \"¿Dónde está mi pedido?\"", L("p7 sin numero"), "Sin número no hay a qué llamar: lo pide."),
        cmd(f"{V} real", L("p7 verificar")),
    ],
    verifica="<code>verificar.py real</code> en verde: con el 4B y temperatura 0, «¿Qué trae mi pedido A-1003?» llama a <code>get_order</code> y termina en una respuesta sin etiquetas, y «Hola, buenas tardes.» se contesta sin tools.",
    ojo="Temperatura 0 hace el turno repetible, no correcto. Una sola corrida que sale bien no dice qué tan seguido sale bien: para eso es el paso 8.",
    en_pagina={"conceptos": ["de-memoria"], "precalculos": ["turno", "contexto"]}))

_tabla = L("p8 tabla")
G.append(dict(n=8, id="medicion", titulo="La medición: tres tamaños, con y sin el campo tools", objetivo="Correr las 40 peticiones con el 4B, el 1.7B y el 0.6B, con tu código, y leer la tabla con sus intervalos.",
    conceptos=["de-memoria", "producto", "wilson", "tool-choice"],
    explica=("<code>medir.py</code> manda cada petición de <code>mundo/peticiones.json</code> con tu código y mira solo la <b>primera</b> respuesta del modelo. "
             "En <code>--modo api</code> usa el campo tools, tu <code>leer()</code> y tu <code>validar()</code>. En <code>--modo a-mano</code> usa tu <code>prompt_tools()</code> y tu <code>extraer()</code>. "
             "Cuenta cinco cosas, cada una sobre su grupo: si se pudo leer (de las 40); si eligió la tool correcta, o ninguna cuando no hacía falta (de las 40); si los argumentos son los esperados (de las 30 que deben llamar); si contestó sin llamar (de esas 30); y si llamó sin que hiciera falta (de las 10 que no necesitan tool). "
             f"Ojo con «tool correcta»: un modelo que nunca llama ya saca 25 %, porque acierta las 10 que no necesitan tool. Del {solo_pct('1.7b-api', 'tool_correcta')} del 1.7B, {OK17_SIN} de sus {OK17} aciertos son esas. "
             "Usa temperatura 0.7 y semilla 0, como el agente. Cada porcentaje lleva su intervalo de Wilson al 95 %. "
             "Se arranca un tamaño a la vez."),
    codigo=[],
    comandos=[
        cmd("python3 medir.py --rapido --modo api", L("p8 rapido"), "8 peticiones, una de cada 5: para ver que todo conecta antes de las 40."),
        cmd("python3 mundo/servidor.py arrancar 4b\npython3 medir.py --modo api", L("p8 4b api", filtro=r"^Midiendo|✗|^4b-api|errores del servidor|^→"), f"Recortado a las que falló y el resumen. ≈ 1 s por petición con el 4B. Ningún JSON roto: {solo_pct('4b-api', 'legibles')} legibles. Las {len(FALLO4)} que falló son «contestó sin llamar»: preguntas de política donde pidió un dato en vez de buscar. Su texto, en <code>resultados/4b-api.json</code>: {FALLO4_TXT}"),
        cmd("python3 medir.py --modo a-mano", L("p8 4b a-mano", filtro=r"^4b-a-mano|errores del servidor")),
        cmd("python3 medir.py --modo api --tool-choice required", L("p8 4b required", filtro=r"^4b-api-required|errores del servidor"),
            f"Con required, contestar sin llamar baja a {solo_pct('4b-api-required', 'sin_llamar')} y los argumentos correctos suben a {solo_pct('4b-api-required', 'args_correctos')}. Pero llamó de más en {REQ['llamo_de_mas']['k']} de las 10 que no lo necesitaban, y donde el cliente no dio número, <code>get_order</code> salió con uno inventado ({', '.join(INVENT_IDS)}: en <code>resultados/4b-api-required.json</code>). Obligado a llamar, el modelo llena los argumentos como puede. Y en un bucle, required no deja terminar bien (la falla 5). La que no se pudo leer: {ILEG_REQ_TXT}, que obligado a llamar escribió hasta max_tokens."),
        cmd("python3 mundo/servidor.py arrancar 1.7b\npython3 medir.py --modo api\npython3 medir.py --modo a-mano",
            L("p8 1.7b api", filtro=r"^1\.7b-api") + "\n" + L("p8 1.7b a-mano", filtro=r"^1\.7b-a-mano")),
        cmd(P("p8 1.7b prompt"), L("p8 1.7b prompt"), f"El 1.7B casi nunca llama con las reglas de esta estación. Con las del agente completo de las últimas estaciones, que dicen «ver y tocar» y «actuar», llama más. Un modelo chico es frágil al prompt: dos frases cambian cuántas veces decide llamar. (El 4B no se midió con las dos: con las de esta estación llamó en {LLAMO4['n'] - LLAMO4['k']} de {LLAMO4['n']} de las que debía.)"),
        cmd("python3 mundo/servidor.py arrancar 0.6b\npython3 medir.py --modo api\npython3 medir.py --modo a-mano",
            L("p8 0.6b api", filtro=r"^0\.6b-api") + "\n" + L("p8 0.6b a-mano", filtro=r"^0\.6b-a-mano")),
        cmd("python3 medir.py --tabla", _tabla, "Tu Mac contra la del dojo: <code>python3 medir.py --tabla --referencia</code>."),
        cmd("python3 mundo/servidor.py arrancar 4b\n" + V + " medicion", L("p8 verificar")),
        cmd(V, L("fin verificar"), "Todo en verde. Al terminar: <code>python3 mundo/servidor.py parar</code>."),
    ],
    verifica="<code>verificar.py medicion</code> en verde: los 6 resultados (3 tamaños × 2 modos) con las 40 peticiones de este kit.",
    ojo=f"Con 40 peticiones, las diferencias de {DIF[0]:g} a {DIF[-1]:g} puntos entre el modo api y el modo a mano caben dentro de los intervalos: no digas que uno es mejor con esta muestra. Lo que sí se ve es el tamaño: el 4B contra el 1.7B y el 0.6B.",
    en_pagina={"conceptos": ["producto", "wilson"], "precalculos": ["producto", "muestra"]}))
e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empieza con <code>python3 mundo/reiniciar.py</code>: respalda tu <code>agente.env</code> y tu <code>pipeline/</code> en <code>.respaldo/</code> y pone el esqueleto. Los modelos, el servidor y <code>resultados/</code> se quedan.",
        "Sin GUION.md: solo los contratos de arriba de cada archivo y estos objetivos.",
        "Claude corre <code>verificar.py</code> y te dice qué falla; no te da código.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "llama-server 1.2.0 o más nuevo y el 4B con su sha256.", "check": "mundo"},
        {"n": 2, "objetivo": "El 4B arriba, con su contexto, y una petición con tools que contesta sin razonar.", "check": "servidor", "pista": "¿Qué viene por omisión en llama-server, y qué quieres tú?"},
        {"n": 3, "objetivo": "Un prompt que describe las 2 tools y un parser que lee cualquier texto del modelo sin tronar.", "check": "a-mano", "pista": "¿Qué pasa con json.loads si el JSON viene a medias?"},
        {"n": 4, "objetivo": "Una llamada a la API con las tools y lo de agente.env, y una lectura que distingue los cinco tipos de respuesta.", "check": "api", "pista": "¿En qué orden preguntas por finish_reason y por tool_calls?"},
        {"n": 5, "objetivo": "Ninguna tool call llega al sistema sin pasar por la lista y el esquema, y ejecutar devuelve errores, no excepciones.", "check": "validar"},
        {"n": 6, "objetivo": "Dos tool calls en un mensaje vuelven con el id de su llamada, en orden, después del mensaje del asistente; los errores vuelven al modelo y el turno sigue.", "check": "ids"},
        {"n": 7, "objetivo": "Una tool call cruda nunca le llega al cliente.", "check": "crudo"},
        {"n": 8, "objetivo": "El turno siempre termina: tope de pasos y respuesta cortada, con un «no terminé» honesto.", "check": "tope", "pista": "¿El tope se revisa antes o después de llamar?"},
        {"n": 9, "objetivo": "Con el 4B de verdad, una pregunta de pedido consulta y contesta, y un saludo se contesta sin tools.", "check": "real"},
        {"n": 10, "objetivo": "La tabla de los tres tamaños, con y sin el campo tools.", "check": "medicion"},
    ],
}


# ---------------------------------------------------------------- fallas
def falla(id_, titulo, tipo, historia, sintoma, hipotesis, confirma, arreglo, concepto, check):
    return dict(id=id_, titulo=titulo, tipo=tipo, historia=historia, sintoma=sintoma, hipotesis=hipotesis, confirma=confirma, arreglo=arreglo, concepto=concepto, check=check)


ARR = "y <code>python3 mundo/servidor.py arrancar</code>."
e["fallas"] = [
    falla("razonamiento-prendido", "El agente se volvió lento y nadie cambió el código", "infra",
          "Para «limpiar», alguien quitó de servir.sh las opciones que «ya vienen por omisión» y reinició el servidor. El agente sigue contestando bien, pero cada turno tarda varias veces más.",
          "<code>verificar.py servidor</code> falla: el modelo razonó antes de contestar. <code>real</code> puede pasar: las respuestas son correctas, solo lentas.",
          ["Cambió el modelo.", "El servidor dejó de apagar el razonamiento.", "Las tools se volvieron lentas."],
          cmd(f"{V} servidor real\n{T} --temp 0 \"¿Qué trae mi pedido A-1003?\"\n" + PF("raz crudo"), F("raz verificar") + "\n\n" + F("raz turno") + "\n\n" + F("raz crudo"),
              f"La misma tool call, ahora con {RAZ_OUT} tokens de salida en vez de ≈ 26: casi todo es razonamiento (en inglés). Las tools no cambiaron: lo que creció es la salida de cada llamada. <code>.taller/cuerpo.json</code> es el del paso 1."),
          "<code>--reasoning \"$RAZONAMIENTO\"</code> de vuelta en <code>servir.sh</code> " + ARR + " Lo que viene por omisión cambia entre versiones: lo que importa se escribe. En un agente, cada token de razonamiento se paga en <b>cada</b> vuelta del bucle.",
          "razonamiento", "servidor"),
    falla("sin-jinja", "Todas las preguntas contestan «no puedo consultar tu información»", "infra",
          "Un tutorial decía que --no-jinja «arranca más rápido y usa menos memoria». Alguien lo cambió en servir.sh y reinició el servidor.",
          "<code>verificar.py servidor</code> falla con HTTP 500, <code>a-mano</code> encuentra un bloque <code>&lt;think&gt;</code> y <code>real</code> termina en error del modelo. El cliente lee «Ahora mismo no puedo consultar tu información».",
          ["El servidor se cayó.", "La clave cambió.", "El servidor ya no sabe armar el prompt con tools."],
          cmd(f"{V} servidor a-mano real\n" + PF("jin crudo") + f"\n{T} --a-mano --temp 0 \"¿Qué trae mi pedido A-1003?\"", F("jin verificar") + "\n\n" + F("jin crudo") + "\n\n" + F("jin a mano"),
              "El servidor está vivo y la clave sirve: lo que contesta es un 500 que dice exactamente qué falta. Sin tools, sin la plantilla del GGUF, el modelo ya no recibe el razonamiento apagado y escribe su <code>&lt;think&gt;</code> dentro del texto."),
          "<code>--jinja</code> de vuelta en <code>servir.sh</code> " + ARR + " La plantilla es la que escribe las tools en el prompt y la que apaga el razonamiento, y con ella llama-server sabe leer las <code>&lt;tool_call&gt;</code> de la respuesta. Sin ella no hay tool calling.",
          "plantilla", "servidor"),
    falla("max-tokens-bajo", "El agente dice «no pude terminar» a todo lo que pide un pedido", "config",
          "Para que las respuestas salieran «más cortas y baratas», alguien bajó MAX_TOKENS en agente.env a 20.",
          "<code>verificar.py real</code> falla: «¿Qué trae mi pedido A-1003?» termina en <code>cortada</code>. Los saludos siguen bien.",
          ["El modelo ya no sabe llamar tools.", "La respuesta se corta antes de terminar la tool call.", "get_order dejó de funcionar."],
          cmd(f"{V} real\n{T} --temp 0 \"¿Qué trae mi pedido A-1003?\"\n{T} --temp 0 \"Hola, buenas tardes.\"", F("max verificar") + "\n\n" + F("max turno") + "\n\n" + F("max hola"),
              "finish_reason «length» y los argumentos a medias: aquí sí sale JSON roto del modelo de verdad. Tu bucle no ejecuta nada (bien). El saludo cabe en 20 tokens; la tool call, no."),
          "<code>MAX_TOKENS=512</code> en <code>agente.env</code>. max_tokens no hace las respuestas más cortas: es un tope que corta, también a la mitad de una tool call. Para respuestas más cortas, se pide en el prompt.",
          "cortada", "real"),
    falla("sin-tope", "Una conversación hizo 500 llamadas al modelo", "config",
          "Un cliente se quejó de que «el agente no terminaba de revisar». Para «darle más tiempo», alguien subió TOPE_PASOS en agente.env a 500.",
          "<code>verificar.py tope</code> falla: <code>TOPE_PASOS</code> está fuera del rango que acepta (de 2 a 12). Con el guion del ciclo, <code>turno.py</code> muestra 500 llamadas al modelo antes de parar.",
          ["El modelo se volvió más lento.", "El bucle ya no tiene un tope que sirva.", "El guion está mal."],
          cmd(f"{V} tope\n{T} --guion mundo/guiones/05-ciclo.json | tail -4", F("tope verificar") + "\n\n…\n" + "\n".join(F("tope turno").splitlines()[-4:]),
              f"Contra el guion son segundos. Contra el 4B, cada vuelta reenvía toda la conversación (≈ {VUELTA} tokens más cada vez): hacia la vuelta {LLENA} ya no cabe en 8,192 y el turno acaba en error del servidor. El tope es lo que lo para antes."),
          "<code>TOPE_PASOS=6</code> en <code>agente.env</code> (como mucho 12, el del caso). Un tope alto no le da tiempo al agente: le deja gastar cuando está atorado. Si de verdad faltan pasos, se ve en la trayectoria, no subiendo el tope.",
          "tope", "tope"),
    falla("tool-choice-required", "El agente ya no saluda: a «hola» le contesta con una consulta", "config",
          "Como el modelo «contestaba de memoria» las políticas, alguien puso TOOL_CHOICE=required en agente.env «para que siempre consulte».",
          "<code>verificar.py real</code> falla: el pedido termina en <code>cortada</code>, porque la llamada que tenía que contestar se escribe hasta max_tokens. Y el saludo dispara búsquedas hasta el tope.",
          ["El prompt cambió.", "Algo obliga al modelo a llamar una tool en cada llamada.", "El 4B se volvió peor."],
          cmd(f"{V} real\n{T} --temp 0 \"Hola, buenas tardes.\"\n{T} --temp 0 \"¿Qué trae mi pedido A-1003?\"", F("req verificar") + "\n\n" + F("req hola", sin=r"^\s+→ ") + "\n\n" + F("req pedido", sin=r"^\s+→ "),
              "Con required, ninguna llamada puede terminar en texto. El saludo llamó tools hasta el tope. En el pedido, la segunda llamada tenía que contestar: el 4B escribió la respuesta y siguió hasta los 512 de max_tokens, y tu bucle no la manda (cortada). En la medición, el 4B con required llamó de más en " + str(REQ['llamo_de_mas']['k']) + " de 10."),
          "<code>TOOL_CHOICE=auto</code> en <code>agente.env</code>. required sirve para UNA llamada que sabes que tiene que ser una tool, no para todo el turno. Lo de contestar de memoria se arregla con el prompt, la descripción de las tools y el examen (la estación 8).",
          "tool-choice", "real"),
    falla("contexto-chico", "Las respuestas salen cortadas a la mitad, o el agente «no puede consultar»", "infra",
          "Para ahorrar memoria, alguien bajó CONTEXTO en servidor.env a 768 tokens: «el agente solo manda preguntas cortas». Y reinició el servidor.",
          "<code>verificar.py servidor</code> falla: el servidor cargó un contexto de 768. Con un pedido de un artículo, la respuesta se corta; con uno de dos, el servidor contesta 400.",
          ["El modelo cambió.", "La segunda llamada del turno ya no cabe.", "Las tools devuelven demasiado."],
          cmd(f"{V} servidor real\n{T} --temp 0 \"¿Qué trae mi pedido A-1003?\"\n{T} --temp 0 --cliente cli-02 \"¿Qué artículos traía mi pedido A-1015?\"",
              F("ctx verificar") + "\n\n" + F("ctx turno") + "\n\n" + F("ctx turno 3"),
              f"La primera llamada cabe (≈ 515 tokens). La segunda lleva además la tool call y su resultado: con un artículo, la entrada ({CTX_IN}) cabe pero la respuesta no, y se corta al llenarse los 768; con dos artículos, ni la entrada ({CTX_3}). Tu bucle lo dice honesto en los dos casos."),
          "<code>CONTEXTO=8192</code> en <code>servidor.env</code> " + ARR + " En un agente, el contexto se cuenta con la llamada más larga del turno, no con la pregunta: cada vuelta reenvía todo.",
          "contexto", "servidor"),
]

# ---------------------------------------------------------------- listo y repaso
e["listo"] = [
    "Un parser hecho a mano que lee las <code>&lt;tool_call&gt;</code> del texto y nunca truena: el JSON roto es un error, no una excepción.",
    "Un cliente de la API que lee <code>tool_calls</code>, <code>finish_reason</code> y <code>arguments</code> como cadena, y distingue la respuesta, la tool call cruda y la cortada.",
    "Cada tool call se valida antes de ejecutarse: que esté en la lista del agente, que el JSON se lea y que cumpla el esquema. Los errores vuelven al modelo.",
    "Cada resultado vuelve con su <code>tool_call_id</code>, en orden, después del mensaje del asistente con sus tool calls.",
    "El turno siempre termina, con un tope de pasos y un «no terminé» honesto; nada que no sea una respuesta le llega al cliente.",
    "La tabla de tres tamaños, con y sin el campo tools, con sus intervalos: el formato casi nunca falla; la decisión de llamar, sí.",
]

e["repaso"] = {
    "memo": (f"<b>Un agente es un bucle: llamar al modelo, leer si pidió tools, validarlas, ejecutarlas, devolver cada resultado con su tool_call_id y repetir, con un tope.</b> "
             f"El modelo solo escribe papeletas; tu programa decide qué se ejecuta. Con el campo tools, el 4B escribió {solo_pct('4b-api', 'legibles')} de llamadas legibles y eligió la tool correcta {pct('4b-api', 'tool_correcta')}. "
             + ("El 1.7B y el 0.6B contestaron sin llamar en " + (f"{SINLL_CHICOS[0]:g} %" if len(SINLL_CHICOS) == 1 else f"{SINLL_CHICOS[0]:g} a {SINLL_CHICOS[-1]:g} %") + " de las que debían. La falla es de decisión, no de formato. ")
             + "La teoría: en la lección <a href=\"https://ia.trueml.app/agentes/\">«Agentes, tools y guardrails»</a> de IA Privada, las secciones <a href=\"https://ia.trueml.app/agentes/#tool-calling-con-el-json-real\">«Tool calling, con el JSON real»</a>, <a href=\"https://ia.trueml.app/agentes/#lo-que-ve-el-modelo-plantilla-parser-y-json-roto\">«Lo que ve el modelo: plantilla, parser y JSON roto»</a> y <a href=\"https://ia.trueml.app/agentes/#el-bucle-de-agente-y-su-tope\">«El bucle de agente y su tope»</a>."),
    "trampa": ("Lo que funciona en el camino feliz y truena en el raro. Tratar <code>arguments</code> como objeto, leer el JSON sin <code>try</code> o buscar la tool directo en un diccionario funciona con el 4B a temperatura 0, y tumba el turno la primera vez que algo sale distinto. "
               "Por eso lo raro se prueba con un modelo de guion. Y por eso el tope y el «no terminé» se escriben antes de necesitarlos."),
    "entrevista": [
        {"q": "Explícame qué pasa entre que el modelo pide una tool y el usuario recibe la respuesta.",
         "a": "El modelo no ejecuta nada: escribe una petición con un nombre y argumentos en JSON. Mi programa la lee de tool_calls (o del texto, si no uso el campo tools), la valida contra la lista de tools de ese agente y su esquema, la ejecuta con la identidad de la sesión, y agrega a la conversación el mensaje del asistente con sus tool calls y un mensaje role: tool por resultado, con su tool_call_id. Luego vuelvo a llamar al modelo con todo. Repito hasta que conteste texto o se acabe el tope."},
        {"q": "¿Qué validas antes de ejecutar una tool call, y qué haces si no pasa?",
         "a": "Que la tool esté en la lista de este agente (no que exista en algún lado), que arguments se lea como JSON y que cumpla el esquema: tipos, patrones, sin campos de más. Si falla, no lanzo excepción: devuelvo el error como resultado de esa tool call, con un mensaje legible, para que el modelo corrija. El permiso es otra cosa: lo revisa la tool con la sesión."},
        {"q": "Tu agente a veces se queda en un ciclo. ¿Qué haces?",
         "a": "Primero, que no pueda pasar de cierto costo: un tope de llamadas al modelo revisado antes de cada llamada, y al llegar, un mensaje honesto al usuario en vez de texto a medias. Después veo la trayectoria para saber por qué: suele ser un error de tool que el modelo no entiende o un resultado que no le dice qué hacer. Subir el tope no lo arregla: cada vuelta reenvía toda la conversación y el costo crece casi con el cuadrado de los pasos."},
        {"q": "¿Por qué no basta tool_choice required para que el modelo deje de contestar de memoria?",
         "a": f"Porque obliga a llamar en cada llamada, también cuando no hace falta y en la que tenía que contestar. Lo medí con Qwen3 4B: contestar sin llamar bajó a {solo_pct('4b-api-required', 'sin_llamar')}, pero llamó de más en {REQ['llamo_de_mas']['k']} de 10 peticiones que no lo necesitaban, y en un bucle nunca puede terminar en texto. Lo uso, si acaso, para una llamada concreta; lo de contestar de memoria lo ataco con el prompt, la descripción de las tools y un examen."},
        {"q": "¿Cómo pruebas los casos raros si el modelo casi nunca los produce?",
         "a": "Con un modelo de guion: un servidor que imita la API y contesta lo que dice un archivo. Así pruebo el JSON roto, la tool inventada, dos tool calls en un mensaje, la respuesta cortada y el ciclo sin fin, igual en cada corrida. Además guarda las peticiones que le llegaron, y con eso reviso que cada resultado vaya con su tool_call_id. Con el modelo de verdad pruebo el camino feliz y mido tasas."},
        {"q": "Mediste 70 % de tool correcta con un modelo y 60 % con otro, en 40 casos. ¿Cuál es mejor?",
         "a": "Con 40 no lo sé. El intervalo de Wilson de 28 de 40 va de ≈ 55 % a ≈ 82 %, y el de 24 de 40 se encima mucho con él. Para distinguir 10 puntos necesito cientos de casos. Lo que sí puedo decir es que un modelo de 25 % es peor que uno de 70 %: esos intervalos no se tocan."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/agentes-bucle/CLAUDE.md",
    "guiado": "content/estaciones/agentes-bucle/prompts/guiado.md",
    "solo": "content/estaciones/agentes-bucle/prompts/solo.md",
    "romper_ayuda": "content/estaciones/agentes-bucle/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/agentes-bucle/prompts/romper-solo.md",
}

revisar_comandos(e)
(APP / "content/estaciones/agentes-bucle.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
