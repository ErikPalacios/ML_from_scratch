"""Arma content/estaciones/ia-privada-rag.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e5 && bash probar-fallas.sh /ruta/e5   # deja /ruta/e5.log y /ruta/e5-fallas.log
    python3 contenido.py /ruta/e5                               # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso
sale de los archivos de esta solución, y cada cifra del texto se lee de los logs con num(). Todo lo que corre es de
verdad (llama-server con Qwen3 1.7B y 0.6B, LiteLLM 1.111.0, sandbox-exec): los tiempos son de una Mac, no del despacho.
"""
import getpass
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
RUTA = str(CARPETA)


def limpia(t: str) -> str:
    """Las rutas y el usuario de la máquina de prueba, como los vería la persona en su kit."""
    t = re.sub(r"migrations at /\S+", "migrations at .venv/lib/python3.14/site-packages/…", t)
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    return re.sub(r"\b" + re.escape(getpass.getuser()) + r"\b", "tu-usuario", t)


LOG = limpia(Path(f"{CARPETA}.log").read_text())
LOGF = limpia(Path(f"{CARPETA}-fallas.log").read_text())
PROBAR = (SOL / "probar.sh").read_text()


def L(nombre: str, log: str = None, filtro=None, max_lineas=None, sin=None) -> str:
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### |\Z)", log, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    lineas = m.group(1).rstrip("\n").splitlines()
    while lineas and not lineas[0].strip():
        lineas.pop(0)
    if filtro:
        lineas = [l for l in lineas if re.search(filtro, l)]
    if sin:
        lineas = [l for l in lineas if not re.search(sin, l)]
    if max_lineas:
        lineas = lineas[:max_lineas]
    return "\n".join(lineas).rstrip()


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def PY(nombre: str) -> str:
    """Un precálculo o una prueba en Python de probar.sh (py "nombre" <<'EOF' … EOF), como se corre a mano."""
    m = re.search(r'^py "' + re.escape(nombre) + r"\" <<'(\w+)'\n(.*?)\n\1$", PROBAR, re.S | re.M)
    if not m:
        sys.exit(f"no está el bloque «{nombre}» en probar.sh")
    return f"python - <<'EOF'\n{m.group(2)}\nEOF"


def code(rel: str) -> str:
    return (SOL / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def archivo(rel: str, lang: str, nota: str = "") -> dict:
    return {"lang": lang, "path": rel, "code": code(rel), "nota": nota}


def num(patron: str, texto: str, grupo: int = 1) -> str:
    m = re.search(patron, texto)
    if not m:
        sys.exit(f"no encuentro «{patron}» en:\n{texto[:400]}")
    return m.group(grupo)


V = "python verificar.py"
ZONA = "python mundo/red.py correr -- "
MAE = "MAESTRA=$(grep ^LITELLM_MASTER_KEY gateway.env | cut -d= -f2)\n"
MAC = "Medido en una Mac con llama-server y Qwen3 1.7B: un tiempo del dojo, no del despacho."

# ---------------------------------------------------------------- las cifras del dojo, leídas de los logs
ARRANQUE_S = num(r"en (\d+) s, en la zona", L("p1 arrancar"))
OVER_1 = f'{float(num(r"overhead-duration-ms: ([\d.]+)", L("p1 pregunta"))):.0f}'
CONTAR = L("p1 contar")
CONTAR_Q = num(r"motor \(Qwen3\): (\d+) tokens", CONTAR)
CONTAR_T = num(r'"total_tokens":(\d+)', CONTAR)
TOK = L("pc tokens")
TOK_Q, TOK_T, TOK_PCT = num(r"Qwen3 \(local\) ([\d,]+)", TOK), num(r"tiktoken \(el gateway\) ([\d,]+)", TOK), num(r"\(([-+][\d.]+%)\)", TOK)
TOK_DIF = num(r"diferencia ([-+][\d,]+)", TOK)
EXT = re.findall(r"extremo: (\S+): Qwen3 (\d+), tiktoken (\d+) \(([-+]\d+%)\)", TOK)
(EXT_BAJO_ID, EXT_BAJO_Q, EXT_BAJO_T, EXT_BAJO), (_, _, _, EXT_ALTO) = EXT[0], EXT[1]
CONTROL = num(r"el motor cuenta ([\d,]+)", TOK)
VEN = L("pc ventana")
VEN_MIN, VEN_MED, VEN_MAX = num(r"mínimo ([\d,]+)", VEN), num(r"mediana ([\d,]+)", VEN), num(r"máximo ([\d,]+)", VEN)
VEN_PCT, VEN_NO = num(r"ocupa (\d+%)", VEN), num(r"no caben (\d+ de \d+)", VEN)
RAM = L("pc ram")
RAM_G, RAM_C, RAM_GW, RAM_API, RAM_T = (num(r"motor grande.*?(\d+) MB", RAM), num(r"motor chico.*?(\d+) MB", RAM), num(r"gateway \(LiteLLM.*?(\d+) MB", RAM),
                                        num(r"API del RAG.*?(\d+) MB", RAM), num(r"total.*?(\d+) MB", RAM))
RAM_G, RAM_C, RAM_GW, RAM_API, RAM_T = (f"{int(x):,}" for x in (RAM_G, RAM_C, RAM_GW, RAM_API, RAM_T))
CACHE = L("p4 cache")
CACHE_TOK = num(r"(\d+) tokens de prompt", CACHE)
CACHE_CON = tuple(f"{int(x):,}" for x in re.search(r"con cache.*?vueltas: (\d+) ms, (\d+) ms, (\d+) ms", CACHE).groups())
CACHE_SIN = tuple(f"{int(x):,}" for x in re.search(r"cache_prompt: false.*?vueltas: (\d+) ms, (\d+) ms, (\d+) ms", CACHE).groups())
MED = L("p4 medir")
D50, D95 = num(r"directo\s+TTFT p50 (\d+) ms · p95 (\d+)", MED), num(r"directo\s+TTFT p50 \d+ ms · p95 (\d+)", MED)
G50, G95 = num(r"gateway\s+TTFT p50 (\d+) ms", MED), num(r"gateway\s+TTFT p50 \d+ ms · p95 (\d+)", MED)
P50P50 = num(r"p50 contra p50 ([-+][\d.]+) ms", MED)
IGUALES = num(r"temperatura 0: (\d+ de \d+)", MED)
SOB = L("pc sobrecosto")
PAREADO = num(r"mediana ([-+][\d.]+) ms · de", SOB)
PAR_DE, PAR_A = num(r"mediana [-+][\d.]+ ms · de ([-+]\d+) a", SOB), num(r"mediana [-+][\d.]+ ms · de [-+]\d+ a ([-+]\d+) ms", SOB)
OH_MED = num(r"overhead-duration-ms.*?mediana ([\d.]+) ms", SOB)
OH_DE, OH_A = num(r"overhead-duration-ms.*?de ([\d.]+) a", SOB), num(r"overhead-duration-ms.*?de [\d.]+ a ([\d.]+) ms", SOB)
SOB_PCT = num(r"el sobrecosto es ([\d.]+%)", SOB)
INV = L("p5 inventario")
CORTES_TXT = num(r"sin los curl de la prueba\): (.*)", INV)
CORTES_N = num(r"la pared cortó (\d+) intento", L("p5 verificar"))
CORTES_FIN = num(r"sin los curl de la prueba\): (.*)", L("fin cortes"))
CORTES_GW_FIN = num(r"Python\(\d+\) (\d+) \(sin destino visible\)", CORTES_FIN)
SIMU = L("p6 simulacro")
PRIMERA = num(r"G-\d+ 200 · chico · respaldos 1 · stop · primer token ([\d.]+) ms", SIMU)
SIGUIENTES = [float(x) for x in re.findall(r"primer token ([\d.]+) ms", SIMU)[1:]]
SIG_DE, SIG_A = f"{min(SIGUIENTES):.0f}", f"{max(SIGUIENTES):.0f}"
CAIDO = num(r"con el grande caído: (\d+ de \d+) contestó chico", SIMU)
VUELTA_S, VUELTA_N = num(r"después de ([\d.]+) s", SIMU), num(r"\((\d+) intentos\)", SIMU)
LOG_RESP = num(r"\(sin las migraciones\): (\d+)", L("p6 log"))
PREG = L("p3 pregunta")
DESP_Q, DESP_M = num(r'"tokens_qwen": (\d+)', L("p3 despacho")), num(r'"tokens_prompt_del_motor": (\d+)', L("p3 despacho"))
PREG_TTFT = num(r"primer token (\d+) ms", PREG)
PREG_RR = num(r"reranker (\d+) ms", PREG)
API_TTFT = num(r"G-001:.*?primer token (\d+) ms", L("p3 verificar"))
RAZ = F("razonamiento-prendido verificar")
RAZ_GEN, RAZ_LLEGO, RAZ_OCULTOS = num(r"generó (\d+) tokens", RAZ), num(r"llegó tiene (\d+)", RAZ), num(r": (\d+) tokens se fueron", RAZ)
RAZ_DIR = num(r"directo al motor: (.*?) · respuesta", F("razonamiento-prendido confirma"))
CTX_PROMPT = num(r"request \((\d+) tokens\)", F("contexto-del-respaldo confirma"))
RED_IP = num(r"\(([\d.]+)\), sin gateway", F("motor-a-la-red confirma"))


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*)", F(f"{falla} romper"))


e = {
    "id": "rag", "patron": "llm", "rama": "ia-privada", "etapa": "datos", "num": 5,
    "titulo": "Tu RAG, al despacho", "nav": "Tu RAG, al despacho",
    "pregunta": "El corpus y el golden set son los del entrenamiento RAG (el asistente interno de marketplace.test); lo que cambia es dónde y con qué corre. "
                "¿Cómo llevas tu RAG a un servidor sin salida a internet, detrás de un gateway, con el modelo propio y su respaldo, y cómo demuestras cuánto cuesta el gateway y que nada sale?",
    "version": "2026-11-30",
}

e["mapa"] = {
    "resumen": "<b>El corpus y el golden set son los del entrenamiento RAG</b> (el asistente interno de <code>marketplace.test</code>: 152 chunks, golden-v2 con 14 preguntas de dev y 51 de test). "
               "No reconstruyes el RAG: te llevas <b>tu RAG</b> (su índice, su retrieval, su API con citas) al despacho, y lo que cambia es <b>dónde y con qué corre</b>. "
               "Tu API ya no le habla directo a un modelo: le pide las respuestas a un <b>gateway</b> (LiteLLM 1.111.0, el de la estación 4 de IA Privada) con <b>su propia clave</b>; "
               "contesta el <b>modelo propio</b> (chat-grande) y, si se cae, un <b>respaldo</b> local (chat-chico); y todo corre en una <b>zona sin salida a internet</b>. "
               "Escribes la configuración del gateway, la clave de tu RAG, un cliente que cuenta tokens con el tokenizer del modelo y manda un seudónimo en vez del correo, "
               "la medida de <b>cuánto cuesta el gateway</b>, el <b>inventario</b> de la zona («nada sale», con evidencia) y un <b>simulacro</b> con el motor grande caído. "
               "Cada término se explica abajo, en el paso donde se usa. <b>Dónde corre:</b> todo en tu Mac, sin GPU: llama-server, LiteLLM y sandbox-exec de verdad.",
    "entra": [
        "tu RAG del entrenamiento RAG, ya hecho: el corpus del marketplace (152 chunks de 105 documentos), su índice (BM25 y vectores de multilingual-e5-small), el retrieval con permisos y reranker, la API con citas y el golden set",
        "el gateway de la estación 4 de IA Privada (LiteLLM 1.111.0 con su base en Postgres), ahora con dos motores de verdad: Qwen3 1.7B (chat-grande) y Qwen3 0.6B (chat-chico) en llama-server",
        "la ficha del despacho: 30,000 expedientes (≈ 1.34 M chunks), contexto de 8,192 tokens, TTFT ≤ 2 s en el p95 con ≈ 20 ms para red y gateway, y un servidor de modelos sin ruta a internet",
    ],
    "sale": [
        "<code>gateway.env</code> y <code>gateway.yaml</code>: chat-grande y chat-chico dentro de la zona, con reintentos, pausa, respaldo, sin texto en el registro y sin llamadas a internet",
        "<code>pipeline/claves.py</code>: la clave virtual «rag» con el modelo y su respaldo, y <code>rag.env</code>",
        "<code>pipeline/despacho.py</code>: el cliente del despacho (tokens con el tokenizer de Qwen3, la ventana más chica, el seudónimo)",
        "<code>pipeline/medir.py</code>, <code>inventario.py</code> y <code>respaldo.py</code>: cuánto cuesta el gateway, qué escucha y qué intentó salir, y el simulacro con el grande caído",
    ],
    "escala": [
        {"que": "El RAG", "ref": "el RAG de los 30,000 expedientes (≈ 1.34 M chunks de 1,000 tokens) con su examen de 200 preguntas", "taller": "tu RAG del entrenamiento RAG tal cual: 152 chunks del marketplace y golden-v2 (14 de dev para medir)"},
        {"que": "chat-grande", "ref": "Qwen3 32B en AWQ en vLLM 0.34.0, 3 copias (una por L40S), contexto de 8,192", "taller": "Qwen3 1.7B en Q4_K_M en llama-server 1.1.0, una copia en 127.0.0.1:8101, contexto de 8,192"},
        {"que": "chat-chico (el respaldo)", "ref": "un modelo chico local, por elegir", "taller": "Qwen3 0.6B en Q8_0 (el LLM del entrenamiento RAG) en 127.0.0.1:8104"},
        {"que": "El gateway", "ref": "LiteLLM 1.111.0 en la zona de servicio (otra máquina), puerto 4000", "taller": "LiteLLM 1.111.0 de verdad en 127.0.0.1:4000, con Postgres 17 en Docker (:5434)"},
        {"que": "La zona sin salida", "ref": "la VLAN de modelos sin puerta de enlace y un firewall en «negar y registrar»", "taller": "sandbox-exec de macOS: nada sale de 127.0.0.1; más un registro de los intentos de Python"},
        {"que": "Embeddings y reranker", "ref": "Qwen3-Embedding-0.6B y Qwen3-Reranker-0.6B en vLLM; el reranker no pasa por el gateway", "taller": "multilingual-e5-small y un reranker mMiniLM en ONNX, dentro de tu API, como en el entrenamiento RAG"},
        {"que": "Lo que cuesta el gateway", "ref": "≈ 20 ms de red y gateway en el presupuesto de 2,000 ms (un supuesto)", "taller": f"medido en la Mac: {PAREADO} ms al primer token (mediana pregunta por pregunta)"},
    ],
}

e["precalculos"] = {
    "intro": "Antes de escribir nada, las cuentas de servilleta de llevar el RAG al despacho: cuánto se equivoca contar tokens con el tokenizer equivocado, cuánto de la ventana ocupa un prompt y si cabe en el respaldo, cuánta memoria pide todo, por qué la caché engaña al medir, cuánto cuesta el gateway, qué debería salir a internet, cuánto tarda el respaldo y qué ve quien lee el registro. Cada una en el despacho (con su ficha) y en el dojo (con lo que salió al correr el kit).",
    "cuentas": [
        {"id": "tokens", "pregunta": "¿Cuánto se equivoca contar tokens con tiktoken en vez del tokenizer del modelo?",
         "formula": "error = (tokens según tiktoken − tokens según el tokenizer del modelo) ÷ tokens según el tokenizer del modelo; en el total y chunk por chunk",
         "ref": {"cuenta": "≈ 1.34 M chunks de 1,000 tokens; la ficha dice que los 1.33–1.61 tokens por palabra salieron de tokenizers de OpenAI, no del de Qwen3",
                 "valor": f"si el español legal se porta como el del marketplace (no medido): en el total, tiktoken se equivoca poco ({TOK_PCT}); en el peor chunk del marketplace ({EXT_BAJO}), uno que tiktoken cuenta como 1,000 sería de ≈ {1000 / (1 + int(EXT_BAJO.rstrip('%')) / 100):,.0f} tokens de Qwen3: el chunker y el prompt tienen que contar con el tokenizer del modelo"},
         "taller": {"cuenta": "los 152 chunks del corpus, contados con el tokenizer de Qwen3 (local) y con /utils/token_counter del gateway (tiktoken)",
                    "valor": f"Qwen3 {TOK_Q} · tiktoken {TOK_T} ({TOK_PCT} en total); chunk por chunk, de {EXT_BAJO} a {EXT_ALTO}. El tokenizer local cuenta igual que el motor ({CONTROL} y {CONTROL})"},
         "decide": "En el total, tiktoken casi atina; en un chunk, se equivoca hasta en un 18 %. Tu RAG mete chunks hasta llenar la ventana: cuenta con el tokenizer del modelo, el mismo archivo que usa el motor, y no con el del gateway.",
         "conceptos": ["tokenizer"],
         "comprueba": cmd(PY("pc tokens"), TOK, "Corre con todo arriba, desde la carpeta del kit (después del paso 3). Las claves que ves son las de práctica de la solución.")},
        {"id": "ventana", "pregunta": "¿Cuánto de la ventana ocupa un prompt del RAG, y cabe en el respaldo?",
         "formula": "ocupación = (tokens del prompt + tope de la respuesta) ÷ ventana; y la ventana que usa el cliente = la menor entre el modelo y sus respaldos",
         "ref": {"cuenta": "≈ 6,000 tokens de entrada + 500 de salida en una ventana de 8,192",
                 "valor": "≈ 79 % (6,500 ÷ 8,192). El chat-chico «por elegir» tiene que aguantar 8,192, o el cliente usa la ventana del chico para todos y mete menos fragmentos"},
         "taller": {"cuenta": "los prompts reales de tu RAG con las 14 preguntas de dev, contados por el motor, + 256 de respuesta",
                    "valor": f"mínimo {VEN_MIN}, mediana {VEN_MED}, máximo {VEN_MAX} tokens: el más largo ocupa {VEN_PCT} de 8,192. Con un respaldo de 1,024 de contexto, no caben {VEN_NO}"},
         "decide": "En el despacho el prompt casi llena la ventana: un respaldo con menos contexto no es un detalle, es la mitad de las preguntas fallando justo el día que se cae el grande. El cliente usa la ventana más chica de las que su clave puede usar.",
         "conceptos": ["ventana", "respaldo"],
         "comprueba": cmd(PY("pc ventana"), VEN, "Lee resultados/medir.json (paso 4): los prompts son los que tu RAG armó de verdad.")},
        {"id": "ram", "pregunta": "¿Cuánta memoria pide el despacho en miniatura?",
         "formula": "memoria = la de cada proceso (los dos motores, el gateway y la API), con todo arriba y la API ya usada",
         "ref": {"cuenta": "un servidor con 384 GB de RAM; el índice ≈ 5.70 GB; los pesos del 32B (≈ 19.32 GB) y su KV cache viven en cada L40S, no en la RAM",
                 "valor": "la RAM no es el límite: el índice cabe 67 veces. El límite es la memoria de la GPU (38.50 de 43.2 GB útiles por L40S)"},
         "taller": {"cuenta": "la memoria residente (RSS) de cada proceso en la Mac",
                    "valor": f"motor grande {RAM_G} MB, chico {RAM_C}, gateway {RAM_GW}, API {RAM_API}: {RAM_T} MB en total, sin Postgres"},
         "decide": "En la Mac de 16 GB donde se probó cupo con lo demás abierto; con 8 GB quedaría muy justo (no se probó). Es RSS de macOS: cambia entre corridas con la compresión de memoria, así que es una cifra para planear, no para firmar.",
         "conceptos": ["gateway"],
         "comprueba": cmd(PY("pc ram"), RAM, "Con los dos motores, el gateway y la API arriba (después del paso 3).")},
        {"id": "cache", "pregunta": "¿Por qué la segunda vuelta con el mismo prompt sale casi gratis?",
         "formula": "primer token ≈ prefill de la parte nueva del prompt; la parte que el motor ya vio, la toma de su caché",
         "ref": {"cuenta": "≈ 400 tokens de instrucciones iguales al inicio de cada pregunta de ≈ 6,000; prefill ≈ 2.38 s",
                 "valor": "lo repetido es ≈ 7 % del prompt: la caché ahorra del orden de ≈ 0.16 s por pregunta. Una prueba que repite el mismo prompt entero mide casi solo la caché"},
         "taller": {"cuenta": f"el mismo prompt de {CACHE_TOK} tokens, 3 veces seguidas al motor grande, con la caché y sin ella",
                    "valor": f"con caché: {CACHE_CON[0]}, {CACHE_CON[1]} y {CACHE_CON[2]} ms al primer token; con <code>cache_prompt: false</code>: {CACHE_SIN[0]}, {CACHE_SIN[1]} y {CACHE_SIN[2]} ms"},
         "decide": "Para comparar dos caminos con las mismas preguntas, la caché se apaga en las dos vueltas; si no, el segundo camino sale casi gratis y el gateway «es más rápido» que el motor. En producción se deja prendida.",
         "conceptos": ["cache-prompts"],
         "comprueba": cmd(PY("p4 cache"), CACHE, MAC)},
        {"id": "sobrecosto", "pregunta": "¿Cuánto le agrega el gateway al primer token?",
         "formula": "sobrecosto = TTFT por el gateway − TTFT directo al motor, pregunta por pregunta, con las mismas preguntas y la caché apagada; su mediana",
         "ref": {"cuenta": "el presupuesto de latencia: 2,000 ms = ≈ 20 ms de red y gateway + ≈ 150 ms de búsqueda + fila + prefill (los 20 y los 150 son supuestos de la lección «De requisitos a hardware»)",
                 "valor": "≈ 20 ms, el 1 % de los 2,000"},
         "taller": {"cuenta": "las 14 preguntas de dev, directo al motor grande y por el gateway, en la zona",
                    "valor": f"{PAREADO} ms de mediana (de {PAR_DE} a {PAR_A}), el {SOB_PCT} del TTFT directo ({int(D50):,} ms). La cabecera <code>x-litellm-overhead-duration-ms</code> dice {OH_MED} ms"},
         "decide": f"En la Mac el gateway se lleva ≈ {float(PAREADO):.0f} ms, arriba de los 20 del presupuesto, y su propia cabecera dice {OH_MED}. La cabecera mide el trabajo propio de LiteLLM alrededor de la llamada al motor, hasta el primer pedazo de la respuesta; no el resto del streaming, porque las cabeceras salen antes del cuerpo. Lo demás no se desglosó. No se ajusta nada a mano: el número del despacho se mide en su servidor con esta misma prueba, y si pasa de 20 se corrige el presupuesto o se busca a dónde se va.",
         "conceptos": ["gateway", "ttft", "percentiles"],
         "comprueba": cmd(PY("pc sobrecosto"), SOB, "Lee resultados/medir.json (paso 4). " + MAC)},
        {"id": "salidas", "pregunta": "¿Cuántas salidas a internet debería encontrar el inventario?",
         "formula": "salidas esperadas = las que el despacho permite por escrito; todo lo demás que aparezca es un hallazgo, con su proceso y su destino",
         "ref": {"cuenta": "la ficha: dos salidas, las dos a Microsoft (Open WebUI → el login de Microsoft; Alertmanager → el correo de Microsoft 365); el servidor de modelos no tiene ruta a internet",
                 "valor": "de los motores y del gateway, 0. El firewall en «negar y registrar» dice qué más intentó salir durante el piloto"},
         "taller": {"cuenta": "el inventario de la zona: qué escucha cada proceso, la prueba de la pared, el log del gateway, el registro de Python y lo que la pared cortó según el registro del sistema",
                    "valor": f"0 líneas de «Failed to fetch» en el log del gateway y 0 en el registro de Python; aun así, la pared cortó {CORTES_N} intentos: {CORTES_TXT}"},
         "decide": "«Nada salió» y «nadie intentó salir» son dos frases distintas. La primera la garantiza la pared; la segunda solo la puede decir un registro que vea a todos los procesos, y aquí aparecieron intentos que nadie ha explicado: se anotan como evidencia, sin veredicto.",
         "conceptos": ["zona", "sandbox-exec", "registro-salidas"],
         "confirma": "Paso 5 (<code>python pipeline/inventario.py</code>)."},
        {"id": "respaldo", "pregunta": "¿Cuánto tarda la primera pregunta cuando se cae el grande, y cuándo vuelve?",
         "formula": "primera pregunta ≈ los reintentos contra el motor caído + la respuesta del respaldo; las siguientes, solo el respaldo; al volver, el grande espera su pausa (cooldown_time)",
         "ref": {"cuenta": "el objetivo: TTFT ≤ 2 s en el p95; el gateway de la estación 4 con num_retries 2 y cooldown_time 30",
                 "valor": "con las 3 copias caídas, la primera pregunta paga los reintentos antes de ir al chico y puede romper el objetivo; las siguientes van directo al chico, y durante ≈ 30 s el gateway no vuelve a probar el grande"},
         "taller": {"cuenta": "5 preguntas de test por tu API con el motor grande parado, y luego una cada 5 s hasta que contesta el grande",
                    "valor": f"la primera, {float(PRIMERA):,.0f} ms al primer token; las siguientes, de {SIG_DE} a {SIG_A} ms; de vuelta al grande a los {VUELTA_S} s ({VUELTA_N} intentos)"},
         "decide": "Un simulacro no termina cuando el motor arranca, sino cuando el gateway le vuelve a mandar preguntas. Y la primera pregunta después de una caída es lenta: si eso pasa en la hora pico, se ve en el p95.",
         "conceptos": ["pausa", "respaldo"],
         "confirma": "Paso 6 (<code>python mundo/red.py correr -- python pipeline/respaldo.py</code>)."},
        {"id": "registro", "pregunta": "¿Qué ve quien lee el registro del gateway?",
         "formula": "filas = preguntas por día × días de retención; cada fila: quién (seudónimo), qué clave, qué modelo contestó y cuántos tokens, sin el texto",
         "ref": {"cuenta": "3,000 preguntas al día × 90 días", "valor": "270,000 filas: ninguna con un expediente ni un correo"},
         "taller": {"cuenta": "las filas de /spend/logs de la corrida del kit, agrupadas por seudónimo, clave y modelo",
                    "valor": "cada pregunta de tu API con su seudónimo u-…, la clave «rag» y el modelo que contestó (grande, o chico en el simulacro); <code>messages</code> y <code>response</code> en null"},
         "decide": "Con el seudónimo se puede contar cuánto pregunta cada persona y cuidar su cuota sin saber quién es. Las filas sin seudónimo son las de pruebas y de medir, que no mandan persona.",
         "conceptos": ["registro", "seudonimo"],
         "comprueba": cmd(PY("p6 registro"), L("p6 registro"), "Con la maestra: leer el registro es administrar.")},
    ],
}

C = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    C.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("gateway", "Gateway de modelos", "LLM gateway, LiteLLM proxy",
    "Un servidor que se pone delante de los modelos. Tu app le pide «chat-grande»; él revisa la clave, elige el motor, reintenta, usa el respaldo si hace falta y anota una fila.",
    "Como la recepción de un edificio: nadie sube directo a las oficinas; ahí revisan tu gafete, te dicen a qué piso ir y anotan que entraste.",
    "Tu RAG deja de saber dónde vive el modelo. Si el despacho cambia el 32B por otro o le agrega copias, cambia una línea del gateway y tu código no se entera.",
    f"Creer que es gratis. Cada pregunta da una vuelta más (tu API → gateway → motor). En el dojo medimos {PAREADO} ms al primer token y la cabecera del gateway decía {OH_MED} ms: se mide desde afuera.")
con("clave-maestra", "Clave maestra", "master key",
    "La clave de administrar LiteLLM: crea y borra claves, cambia cuotas y lee todo el registro. Vive en gateway.env y solo la usan los scripts de administración.",
    "Como la llave maestra de un hotel: abre todos los cuartos. No se le presta a un huésped aunque «solo quiera entrar al suyo».",
    "Si una app la tiene, cualquiera que lea la configuración de esa app administra el gateway entero, y el registro ya no dice qué app pidió qué.",
    "Pegarla en rag.env porque la API daba 401. Todo contesta perfecto, y por eso nadie lo nota.")
con("clave-virtual", "Clave virtual", "virtual key, /key/generate, key_alias",
    "Una clave que crea el gateway para una app, con su nombre (alias), los modelos que puede usar y su cuota. Tu RAG tiene la suya: «rag».",
    "Como la tarjeta de acceso de un empleado: abre solo sus pisos y se da de baja sin cambiar la cerradura.",
    "Si tu RAG se descompone o su clave se filtra, se corta solo esa. Su cuota (60 por minuto, 200,000 tokens) evita que un RAG con un bucle deje sin modelo a los demás.",
    "Darle solo el modelo que pide «por mínimo privilegio»: también tiene que poder usar el respaldo. Y el gateway guarda el hash, no la clave: si la pierdes, se rota, no se recupera.")
con("respaldo", "Respaldo", "fallback, fallbacks",
    "Si el modelo que pediste falla después de sus reintentos, el gateway manda la pregunta a otro (fallbacks). Aquí, chat-grande → chat-chico, los dos dentro de la zona.",
    "Como la planta de luz de un hospital: si se va la luz, entra la planta del sótano, no un cable al edificio de enfrente.",
    "Con el grande caído, la gente recibe respuestas del chico, con citas, en vez de un error. El evento fin de tu API lo dice: modelo chico, respaldos 1.",
    "Tres trampas: un respaldo fuera de la red «por si acaso»; una clave que no puede usar el respaldo (LiteLLM se lo salta); y un respaldo con menos ventana. Y no deja línea en el log del gateway: la prueba son las cabeceras y el registro.")
con("pausa", "Reintentos y pausa", "num_retries, allowed_fails, cooldown_time",
    "Si un motor falla, el gateway lo reintenta (num_retries); si falla más de allowed_fails veces en un minuto, lo saca de la rotación unos segundos (cooldown_time) antes de volver a probarlo.",
    "Como el mesero que, si la cocina no contesta, insiste un par de veces y luego lleva las órdenes a la otra cocina un rato antes de volver a probar.",
    f"La primera pregunta con el grande caído paga los reintentos (en el dojo, {float(PRIMERA) / 1000:.1f} s al primer token); las siguientes van directo al chico. Al volver, el grande espera su pausa ({VUELTA_S} s).",
    "Creer que con el motor de vuelta todo vuelve al instante: durante la pausa sigue contestando el chico. Un simulacro espera a que conteste el grande antes de darse por terminado.")
con("ventana", "Ventana de contexto", "context window, n_ctx, max_input_tokens",
    "Cuántos tokens caben en una petición: el prompt más la respuesta. llama-server la llama n_ctx; LiteLLM la anuncia como max_input_tokens. Si te pasas, el motor no contesta.",
    "Como la charola del horno: si la masa no cabe, no se hornea a medias; no se hornea.",
    "Tu RAG arma el prompt para que quepa: mete chunks hasta llenar la ventana menos la respuesta. Si lee la ventana equivocada, arma prompts que revientan.",
    "Leer solo la del modelo que pides. Si el respaldo tiene menos, un prompt que cabe en el grande revienta en el chico justo cuando el grande se cae. Se usa la menor de las dos.")
con("tokenizer", "Tokenizer", "tokenizer, tiktoken, tokenizer.json",
    "El programa que parte el texto en tokens, las piezas que lee el modelo. Cada familia tiene el suyo: el de Qwen3 no parte igual que tiktoken, el de OpenAI.",
    "Como contar un texto en sílabas o en palabras: sale otro número aunque el texto sea el mismo.",
    f"Tu RAG cuenta tokens para saber cuántos chunks caben. Con el tokenizer.json de Qwen3, la cuenta es la del motor (en el dojo, {CONTROL} y {CONTROL}), sin preguntarle.",
    f"Contar con /utils/token_counter del gateway: usa tiktoken. En el corpus del marketplace dio {TOK_PCT} en total, pero chunk por chunk de {EXT_BAJO} a {EXT_ALTO}.")
con("ttft", "TTFT", "time to first token",
    "Lo que tarda en llegar el primer pedazo de la respuesta desde que mandas la pregunta. Es lo que siente quien espera frente a la pantalla.",
    "En un restaurante, lo que tardan en traerte el primer plato, no lo que tardas en comer.",
    "El objetivo del despacho es TTFT ≤ 2 s en el p95. La red, el gateway, la búsqueda y el prefill se reparten esos 2,000 ms: cada uno tiene su presupuesto.",
    "Medir el tiempo total y llamarlo latencia: una respuesta larga tarda más sin que nadie espere más para empezar a leer. Y medir con la caché caliente.")
con("percentiles", "p50 y p95", "percentiles, median, tail latency",
    "Ordena los tiempos de menor a mayor. El p50 (la mediana) es el de en medio; el p95 deja atrás al 95 %: lo que vive quien tiene peor suerte de cada 20.",
    "En la fila del banco, el p50 es lo que espera la persona típica; el p95, lo que espera quien llegó a la peor hora.",
    "Los objetivos se firman en el p95, no en el promedio: el promedio esconde las esperas largas.",
    "Sacar un p95 de 14 preguntas: con 14, el p95 es la más lenta, y cambia mucho de una corrida a otra. Para comparar dos caminos, mejor la mediana pregunta por pregunta (pareada).")
con("cache-prompts", "Caché de prompts", "prompt caching, prefix caching, cache_prompt",
    "El motor guarda el trabajo que hizo con un prompt. Si llega otro que empieza igual, se salta esa parte y el primer token sale mucho antes.",
    "Como el mesero que ya te conoce: si pides «lo de siempre», no te vuelve a leer la carta.",
    f"En producción ayuda: las instrucciones del RAG se repiten en cada pregunta. En llama-server 1.1.0 viene prendida: el mismo prompt de {CACHE_TOK} tokens bajó de {CACHE_CON[0]} a {CACHE_CON[1]} ms.",
    "Medir dos caminos con los mismos prompts, uno después del otro: el segundo sale casi gratis y el gateway parece más rápido que el motor. Por eso medir.py manda cache_prompt: false.")
con("loopback", "127.0.0.1 contra 0.0.0.0", "loopback, bind address, LISTEN",
    "Un servidor escucha en una dirección. 127.0.0.1 (loopback) es «solo esta máquina». 0.0.0.0 es «todas las tarjetas de red»: llega cualquiera en la red.",
    "Como un teléfono interno que solo suena dentro de la oficina, contra uno con número público.",
    "Si el motor escucha en todas, cualquiera en la red del despacho le pregunta directo: sin gateway, sin clave de app, sin cuota y sin registro. lsof dice dónde escucha cada proceso.",
    "Creer que la pared de salida protege: corta lo que sale, no lo que entra. Y que la clave del motor basta: su /health contesta sin clave.")
con("zona", "Zona sin salida", "network zone, no egress",
    "Una parte de la red desde la que no hay ruta a internet. En el despacho, los motores viven ahí: hablan entre ellos y con el gateway, no con afuera.",
    "Como una sala de juntas sin ventanas ni teléfono a la calle: adentro se habla todo lo que quieras; afuera no se oye nada.",
    "La promesa del despacho no es «no mandamos nada» (una opinión), sino «el servidor que lee los expedientes no tiene ninguna ruta a internet» (un hecho que se prueba).",
    "Decir «air-gapped» cuando hay salidas permitidas (las dos de Microsoft, para el login y el correo). Se dice qué sale, a dónde y desde qué máquina.")
con("sandbox-exec", "sandbox-exec, la pared del dojo", "sandbox-exec, sandbox profile",
    "Una herramienta de macOS que corre un programa con reglas del sistema operativo. El perfil del kit dice: todo permitido, menos abrir conexiones fuera de 127.0.0.1.",
    "Como poner a alguien a trabajar en un cuarto cuya puerta solo da al pasillo de la oficina: camina lo que quiera, pero no sale a la calle.",
    "Es la pared de verdad: corta a Python, a Rust y a C por igual, porque la pone el sistema, y sin salida tampoco hay DNS. Lo que corta queda en el registro del sistema (log show).",
    "Tomarla por la del despacho. Es un perfil de una Mac (Apple la marca como obsoleta en su manual), no una VLAN con firewall: sirve para practicar la regla, no para prometerla.")
con("registro-salidas", "La cámara y la pared", "egress log, sitecustomize",
    "El kit trae dos cosas: la pared (sandbox-exec) corta todo; la cámara (un sitecustomize de Python) anota en .taller/salidas.log cada intento de un Python de la zona de salir.",
    "Una puerta cerrada con llave y una cámara que solo graba a quien llega caminando: quien llega por el techo no sale en el video, pero la puerta igual no abre.",
    "La cámara dice qué programa, su pid y a dónde quería ir. Pero solo ve lo que pasa por el módulo socket de Python.",
    "Creer que «la cámara no vio nada» es «nadie intentó». El mapa de precios de LiteLLM sale por un cliente en Rust: la cámara quedó vacía, la pared lo cortó y el rastro quedó en el log del gateway y en el del sistema.")
con("telemetria", "Telemetría y llamadas a casa", "telemetry, phone home, LITELLM_OFFLINE_MODE",
    "Lo que un programa manda solo a sus autores, o baja de internet sin que se lo pidas: estadísticas de uso, avisos de versión, tablas de precios.",
    "Como la app del celular que «busca actualizaciones» cada vez que la abres, aunque no le pidas nada.",
    "LiteLLM 1.111.0 sin LITELLM_LOCAL_MODEL_COST_MAP ni LITELLM_OFFLINE_MODE intenta bajar de GitHub su tabla de precios cada vez que arranca: 3 intentos. Con cualquiera de las dos, ninguno; en el despacho van las dos, porque LITELLM_OFFLINE_MODE además cubre otros catálogos.",
    "Borrarlas porque «no hacen nada» (en una laptop todo contesta igual). Y creer que con unas variables ya no sale nada: lo prueba la pared con su registro.")
con("seudonimo", "Seudónimo con un secreto", "pseudonymization, pepper, keyed hash (HMAC), user",
    "Un nombre falso fijo para cada persona: u- más 16 caracteres del sha256 de (secreto + correo). El secreto solo lo tiene tu RAG; en rag.env se llama SAL.",
    "Como el número de muestra de un laboratorio: el laboratorio sabe que dos muestras son de la misma persona, no sabe de quién.",
    "El gateway lo recibe en el campo user y lo anota en su registro: se puede contar cuánto pregunta cada persona y cuidar su cuota sin guardar correos.",
    "Llamarlo «sal» y tratarlo como tal. Una sal de contraseñas no es secreta; esto sí lo es: en rigor es un «pepper», o la clave de un HMAC (la guía de OWASP para guardar contraseñas lo explica en «Peppering»). El archivo lo sigue llamando SAL, y el nombre se queda. Sin el secreto, con la lista de correos del despacho cualquiera calcula el hash de cada uno y deshace el seudónimo. Con el secreto también se deshace: por eso un seudónimo sigue siendo dato personal, y el secreto se guarda como una clave. Y si cambia, el registro deja de juntar a la misma persona.")
con("registro", "El registro del gateway", "spend logs, turn_off_message_logging",
    "Una fila por pregunta en la base del gateway (/spend/logs): quién (el seudónimo), qué clave, qué modelo contestó, tokens y tiempos. Sin el texto.",
    "Como la bitácora de la caseta: placas y hora; no lo que lleva cada coche en la cajuela.",
    "Es la evidencia del simulacro: model_id chico en cada fila con el grande caído. En el despacho vive 90 días: 270,000 filas sin un solo expediente.",
    "Poner el correo en user «para saber quién fue»: cada fila se vuelve un dato personal. O prender el texto «para depurar»: la base se vuelve una copia de los expedientes.")
con("razonamiento", "El razonamiento de Qwen3", "thinking, reasoning_content, enable_thinking",
    "Qwen3 puede «pensar» antes de contestar: escribe un razonamiento que llama-server manda aparte y tu API no muestra. Sale del mismo max_tokens que la respuesta.",
    "Como pagarle por hora a alguien que primero escribe un borrador que nunca vas a leer y, si le queda tiempo, la carta.",
    f"El despacho lo apaga (enable_thinking=false): son tokens y segundos que nadie lee. Prendido, en el dojo una respuesta gastó {RAZ_OCULTOS} de {RAZ_GEN} tokens en pensar.",
    "Juzgar por la respuesta que llegó: se ve bien. Lo que lo delata es que los tokens generados no cuadran con los de la respuesta (el check api).")
e["conceptos"] = C

e["mundo"] = {
    "resumen": "El kit trae el despacho en miniatura y tu RAG ya hecho, para que lo único que escribas sea lo que cambia al llevarlo al despacho. "
               "<code>mundo/motores.py</code> levanta <b>dos llama-server de verdad</b> dentro de la zona: chat-grande (Qwen3 1.7B en Q4_K_M, 127.0.0.1:8101) y chat-chico (Qwen3 0.6B en Q8_0, el LLM del entrenamiento RAG, 127.0.0.1:8104), con la misma clave de motores; y la base del gateway, un Postgres 17 en Docker (127.0.0.1:5434). "
               "<b>La zona</b> es <code>sandbox-exec</code> de macOS con un perfil que solo deja conectar a 127.0.0.1: los motores, el gateway, la API y lo que mides corren dentro. "
               "<b>Tu RAG</b> viene completo en <code>pipeline/</code>: el corpus, el índice, el retrieval con permisos y reranker y la API con citas del entrenamiento RAG; su API es la versión del despacho, que crea su cliente con tu <code>despacho.py</code> y dice en cada respuesta qué modelo contestó. "
               "<b>El gateway es LiteLLM 1.111.0 de verdad</b>, el de la estación 4 de IA Privada, arrancado con tu <code>gateway.yaml</code> y tu <code>gateway.env</code>.",
    "trae": [
        {"que": "mundo/motores.py y motores.env", "detalle": "<code>arrancar</code> levanta Postgres y los dos motores dentro de la zona y espera a que contesten; <code>parar</code> (todo o uno: <code>parar grande</code>), <code>estado</code> y <code>log &lt;motor&gt;</code>. <code>motores.env</code> dice cómo se sirve cada uno: modelo, dirección, contexto, razonamiento y la clave de los motores. Es el despacho: no se toca."},
        {"que": "mundo/red.py y mundo/red/", "detalle": "La zona: <code>correr -- &lt;comando&gt;</code> corre algo dentro, <code>probar</code> intenta salir a huggingface.co y a 1.1.1.1 desde la zona (tiene que fallar) y <code>salidas</code> muestra el registro de Python. <code>red/zona.sb</code> es el perfil de sandbox-exec; <code>red/sitecustomize.py</code>, la cámara que anota cada intento de salir."},
        {"que": "mundo/gateway.py y mundo/api.py", "detalle": "Arrancan, paran y revisan tu gateway (<code>litellm --config gateway.yaml</code>, log en <code>.taller/gateway.log</code>) y la API de tu RAG (uvicorn en 127.0.0.1:9932, log en <code>.taller/api.log</code>), los dos dentro de la zona, como lo haría systemd en el despacho."},
        {"que": "pipeline/ (tu RAG)", "detalle": "Lo del entrenamiento RAG tal cual: <code>recuperar.py</code>, <code>prompt.py</code>, <code>citas.py</code>, <code>guardas.py</code>, <code>sse.py</code>, <code>preguntar.py</code>. <code>llm.py</code> ahora guarda las cabeceras de cada respuesta y <code>api.py</code> es la versión del despacho: su evento <code>fin</code> trae <code>modelo</code> y <code>respaldos</code>."},
        {"que": "mundo/modelos.py, crear.py, preparar.py y reiniciar.py", "detalle": "Bajar los modelos (≈ 2.7 GB, cada archivo con su sha256), crear el almacén y el índice del RAG, generar el cliente de la base de LiteLLM (Prisma) y volver al esqueleto para la ronda Construir solo."},
        {"que": "verificar.py y romper.py", "detalle": "Los 10 checks (de <code>mundo</code> a <code>registro</code>) y las 6 fallas: el mapa de precios, el motor a la red, la app con la maestra, el respaldo sin permiso, el contexto del respaldo y el razonamiento prendido."},
    ],
    "tu_pipeline": [
        {"archivo": "gateway.env y gateway.yaml", "hace": "Paso 1: las variables del gateway (la maestra, la base, la clave de los motores, sin internet) y chat-grande y chat-chico dentro de la zona, con reintentos, pausa, respaldo y sin texto en el registro."},
        {"archivo": "pipeline/claves.py", "hace": "Paso 2: la clave virtual «rag» con el modelo y su respaldo y su cuota, y <code>rag.env</code> (con el secreto de los seudónimos, <code>SAL</code>)."},
        {"archivo": "pipeline/despacho.py", "hace": "Paso 3: el cliente del despacho: tokens con el tokenizer de Qwen3, la ventana más chica, el seudónimo y qué modelo contestó."},
        {"archivo": "pipeline/medir.py", "hace": "Paso 4: las mismas preguntas directo al motor y por el gateway, con la caché apagada."},
        {"archivo": "pipeline/inventario.py", "hace": "Paso 5: qué escucha cada proceso, la pared y todo lo que intentó salir."},
        {"archivo": "pipeline/respaldo.py", "hace": "Paso 6: el simulacro con el motor grande caído."},
    ],
    "requisitos": [
        "Una Mac: la zona usa sandbox-exec y el inventario usa lsof y log show, que son de macOS. Python 3.10 a 3.15 (se probó con 3.14.3). Sin GPU",
        "llama-server 1.1.0 o más nuevo (<code>brew install llama.cpp</code>) y Docker Desktop abierto, para el Postgres del gateway",
        "≈ 2.7 GB para los modelos y ≈ 4.3 GB de memoria libre con todo arriba (se probó en una Mac de 16 GB); internet solo para instalar y bajar los modelos",
        "Los puertos 4000, 5434, 8101, 8104 y 9932 libres",
    ],
    "sustituciones": [
        {"nube": "Qwen3 32B en AWQ en vLLM 0.34.0, 3 copias en 3 L40S", "local": "Qwen3 1.7B en Q4_K_M en llama-server, una copia en tu Mac", "diferencia": "La misma API compatible con OpenAI: el gateway y tu RAG no notan la diferencia. Los tiempos son de una Mac, no de una L40S, y un 1.7B contesta peor que un 32B: el examen de la estación 6 lo mide."},
        {"nube": "La VLAN de modelos sin puerta de enlace, con un firewall en «negar y registrar»", "local": "sandbox-exec con un perfil que solo deja 127.0.0.1, y una cámara para los Python de la zona", "diferencia": "La misma regla (nada sale), puesta por el sistema operativo y no por la red. El «registrar» es el registro del sistema de macOS, con menos detalle que un firewall: muchas IPs salen como <code>remote:*:443</code>."},
        {"nube": "El gateway en la zona de servicio (otra máquina) y los motores en la de modelos", "local": "Todo en 127.0.0.1", "diferencia": "Sin la vuelta por la red entre máquinas: el sobrecosto del gateway en el despacho suma ese salto, que aquí no se mide."},
        {"nube": "Qwen3-Embedding-0.6B y Qwen3-Reranker-0.6B, cada uno en su vLLM", "local": "multilingual-e5-small y un reranker mMiniLM en ONNX, dentro de tu API", "diferencia": "Los del entrenamiento RAG. En el despacho tampoco pasan por el gateway de chat."},
        {"nube": "30,000 expedientes y un examen de 200 preguntas", "local": "152 chunks del marketplace y 14 preguntas de dev para medir", "diferencia": "Con 14 preguntas los percentiles son gruesos: sirven para ver la forma (cuánto cuesta el gateway, qué hace la caché), no para firmar."},
    ],
    "arranque": "unzip ia-privada-rag.zip && cd ia-privada-rag\nbrew install llama.cpp                 # llama-server 1.1.0 o más nuevo\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython mundo/modelos.py                # una vez: ≈ 2.7 GB de Hugging Face\npython mundo/preparar.py\npython mundo/crear.py\npython mundo/motores.py arrancar\npython mundo/red.py probar\npython verificar.py mundo",
    "python": "python",
}

EV = L("p3 eventos").splitlines()
EVENTOS = "\n".join(EV[:6] + ["   …"] + EV[-4:])

G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el despacho en miniatura", objetivo="El entorno con LiteLLM 1.111.0, los modelos con su sha256, tu RAG creado, los dos motores y Postgres arriba en la zona, y la pared probada.",
    conceptos=["zona", "sandbox-exec"],
    explica="El entorno lleva LiteLLM con su parte de proxy, Prisma fijo, onnxruntime y tokenizers (<code>requirements.txt</code>). <code>mundo/modelos.py</code> baja los modelos: e5 y el reranker de tu RAG, los dos Qwen3 en GGUF (el formato de llama-server) y el <code>tokenizer.json</code> de Qwen3. <code>mundo/crear.py</code> crea tu RAG tal cual lo dejó el entrenamiento RAG: el corpus, el directorio de personas, el golden set y el índice. <code>mundo/motores.py arrancar</code> levanta lo que en el despacho ya existe: los dos motores, dentro de la zona, y Postgres. Un <b>motor</b> es el programa que carga el modelo y lo sirve por HTTP: en el despacho, vLLM; aquí, llama-server. <code>mundo/red.py probar</code> comprueba la pared: desde la zona, ni un nombre de internet ni una IP pública pasan; 127.0.0.1 sí.",
    codigo=[],
    comandos=[
        cmd("python3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython --version && llama-server --version\npip show litellm prisma tokenizers | grep -E \"^(Name|Version)\"", L("p0 venv") + "\n" + L("p0 pip"), "Prisma va fijo en 0.11.0: con la 0.15.0 que pip elige solo, LiteLLM 1.111.0 no arranca."),
        cmd("python mundo/modelos.py", L("p0 modelos"), "En la prueba se enlazaron de una copia que ya estaba en la Mac (con <code>DOJO_MODELOS</code>); sin ella, se bajan de Hugging Face y se revisa el sha256 de cada archivo."),
        cmd("python mundo/modelos.py --listar", L("p0 listar"), "Cada modelo fijado a un commit de su repositorio, con su licencia."),
        cmd("python mundo/preparar.py", L("p0 preparar"), "Una sola vez: el cliente de la base de LiteLLM."),
        cmd("python mundo/crear.py", L("p0 crear"), "Tu RAG, el del entrenamiento RAG: el mismo corpus, el mismo índice y el mismo golden set."),
        cmd("python mundo/motores.py arrancar", L("p0 motores"), "Los dos motores dentro de la zona, con el razonamiento apagado, y la base del gateway."),
        cmd(PY("p0 directo"), L("p0 directo"), "Directo a los motores, con la clave de los motores: así le hablaba tu RAG a su LLM en el entrenamiento RAG. Después de hoy, solo el gateway lo hace. <code>n_ctx</code> es la ventana de cada uno."),
        cmd("curl -sS -o /dev/null -w \"%{http_code}\\n\" https://huggingface.co     # desde tu Mac, fuera de la zona\npython mundo/red.py probar                                         # desde la zona", L("p0 afuera") + "\n" + L("p0 pared"), "Afuera hay internet; desde la zona, no. Sin salida tampoco hay DNS: «Could not resolve host»."),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd(f"{V} entorno gateway claves cliente", L("p0 esqueleto"), "Es lo esperado: <code>gateway.env</code> viene vacío, <code>gateway.yaml</code> solo trae su contrato y no hay <code>rag.env</code>."),
    ],
    verifica="<code>verificar.py mundo</code> en verde: Python 3.10 a 3.15, LiteLLM 1.111.0, llama-server, los 5 modelos con su sha256, el índice de tu RAG, Postgres en :5434 y los dos motores contestando.",
    ojo="Si <code>motores.py</code> dice que Docker no contesta, abre Docker Desktop y espera a que diga «running». Dentro de la zona no hay Docker (su socket también es una salida): Postgres corre afuera y la zona llega a él por 127.0.0.1."))

G.append(dict(n=1, id="gateway", titulo="El gateway, dentro de la zona", objetivo="<code>gateway.env</code> y <code>gateway.yaml</code>: chat-grande y chat-chico dentro de la zona, con reintentos, pausa, respaldo, sin texto en el registro y sin llamadas a internet; arrancarlo y ver qué sabe y qué no.",
    conceptos=["gateway", "clave-maestra", "telemetria", "respaldo", "pausa", "zona", "sandbox-exec", "registro", "tokenizer", "ventana"],
    explica="<b>gateway.env</b>: la clave maestra (<code>sk-</code>, larga), la base (el Postgres del despacho en :5434), la clave de los motores y dónde escucha el gateway (127.0.0.1:4000). Y tres variables para trabajar sin internet: <code>LITELLM_LOCAL_MODEL_COST_MAP=True</code> (la tabla de precios del paquete, no la de GitHub) y <code>LITELLM_OFFLINE_MODE=true</code> (cualquiera de las dos basta para que no intente bajar esa tabla; la segunda además cubre otros catálogos que buscaría solo: por eso van las dos) y <code>LITELLM_TELEMETRY_DISABLED=true</code>, el seguro: en la 1.111.0 la telemetría ya viene apagada por omisión, y esta variable fuerza el consentimiento a «apagado». "
            "<b>gateway.yaml</b>: <code>chat-grande</code> va a <code>openai/qwen3-1.7b</code> en <code>http://127.0.0.1:8101/v1</code> (<code>openai/</code> dice «del otro lado hay una API compatible con OpenAI», que es lo que habla llama-server), con <code>model_info.id: grande</code> y <code>max_input_tokens: 8192</code>, la ventana que leerá tu cliente; <code>chat-chico</code>, lo mismo en :8104. "
            "<code>router_settings</code>: 2 reintentos, pausa de 30 s y el respaldo <code>chat-grande → chat-chico</code>. <code>litellm_settings</code>: timeout de 120 s y el registro sin texto. Ningún secreto escrito: <code>os.environ/NOMBRE</code> los lee de <code>gateway.env</code>. "
            f"<code>python mundo/gateway.py arrancar</code> lo lanza dentro de la zona (≈ {ARRANQUE_S} s la primera vez: crea sus tablas). Después, dos cosas que va a necesitar tu cliente: el gateway <b>no</b> tiene <code>/tokenize</code> ni <code>/props</code> (los de llama-server con los que tu RAG contaba tokens y leía la ventana), y su <code>/utils/token_counter</code> cuenta con tiktoken.",
    codigo=[archivo("gateway.env", "bash"), archivo("gateway.yaml", "yaml")],
    comandos=[
        cmd(f"{V} entorno", L("p1 verificar entorno")),
        cmd("python mundo/gateway.py arrancar", L("p1 arrancar"), "Dentro de la zona, como los motores."),
        cmd("grep -E \"Found [0-9]+ migrations|Uvicorn running|Application startup complete\" .taller/gateway.log\ngrep -cE \"Failed to fetch|fetch attempt\" .taller/gateway.log", L("p1 log"), "Las migraciones son el esquema de su base. Y 0 intentos de bajar algo de internet: las variables sin internet funcionan (la falla «mapa de precios» muestra qué pasa sin ellas)."),
        cmd("curl -s http://127.0.0.1:4000/v1/models", L("p1 sin clave"), "Sin clave, nada."),
        cmd(MAE + "curl -s -H \"Authorization: Bearer $MAESTRA\" http://127.0.0.1:4000/v1/models | grep '\"id\"'", L("p1 modelos"), "El gateway anuncia los <b>nombres</b>, no los motores."),
        cmd(MAE + "curl -s -D - -o /dev/null http://127.0.0.1:4000/v1/chat/completions -H \"Authorization: Bearer $MAESTRA\" \\\n  -H \"Content-Type: application/json\" -d '{\"model\": \"chat-grande\", \"messages\": [{\"role\": \"user\", \"content\": \"¿Qué es un reembolso?\"}], \"max_tokens\": 8}' \\\n  | grep -iE \"^(HTTP|x-litellm-)\"",
            L("p1 pregunta"), f"Las cabeceras <code>x-litellm-…</code> dicen qué despliegue contestó (<code>model-id: grande</code>), cuántos reintentos y respaldos hubo, y cuánto dice el gateway que agregó (aquí {OVER_1} ms, la primera pregunta después de arrancar): su trabajo propio alrededor de la llamada al motor, hasta el primer pedazo de la respuesta. Tu cliente las va a leer en el paso 3."),
        cmd(MAE + "curl -s -H \"Authorization: Bearer $MAESTRA\" http://127.0.0.1:4000/v1/model/info   # resumido", L("p1 model info"), "La ventana de cada modelo, como la escribiste en <code>model_info</code>. Es lo que leerá tu cliente."),
        cmd(MAE + "for r in /tokenize /props /v1/tokenize; do curl -s -o /dev/null -w \"gateway $r HTTP %{http_code}\\n\" -X POST \\\n  -H \"Authorization: Bearer $MAESTRA\" -H \"Content-Type: application/json\" -d '{\"content\": \"hola\"}' http://127.0.0.1:4000$r; done\n# y el motor, con la clave de los motores: POST http://127.0.0.1:8101/tokenize", L("p1 sin tokenize"), "El motor sabe contar tokens; el gateway no lo expone."),
        cmd("T=\"La devolución sin costo de envío requiere dos fotos del producto y una de la caja.\"\n# el motor: POST :8101/tokenize {\"content\": \"$T\"}\n# el gateway: POST :4000/utils/token_counter {\"model\": \"chat-grande\", \"prompt\": \"$T\"}", CONTAR,
            f"En esta frase los dos dan {CONTAR_Q}, pero mira <code>tokenizer_type</code>: <code>openai_tokenizer</code>, es decir, tiktoken, y <code>local_estimate</code>. En los 152 chunks del corpus no da lo mismo (el precálculo de abajo)."),
        cmd(f"{V} entorno gateway", L("p1 verificar")),
    ],
    verifica="<code>verificar.py entorno gateway</code> en verde: una maestra <code>sk-</code> larga, el Postgres del despacho, la clave de los motores, el gateway en 127.0.0.1:4000 y sin internet; chat-grande → grande y chat-chico → chico en 127.0.0.1 con su ventana, reintentos, respaldo local, timeout, sin texto en el registro y sin secretos escritos; el gateway pide clave y contesta con grande.",
    ojo="Que todo conteste no prueba que nada salga. Sin las variables sin internet el gateway contesta igual: solo su log y el registro del sistema delatan que intentó salir.",
    en_pagina={"conceptos": ["gateway", "clave-maestra", "telemetria", "respaldo", "zona", "sandbox-exec"], "precalculos": [], "del_paso0": [6]}))

G.append(dict(n=2, id="claves", titulo="La clave de tu RAG", objetivo="<code>pipeline/claves.py</code>: la clave virtual «rag», con el modelo que pide y su respaldo y su propia cuota; y <code>rag.env</code>, cómo se conecta tu API al gateway.",
    conceptos=["clave-virtual", "clave-maestra", "respaldo", "seudonimo"],
    explica="<code>REGLAS</code>: lo que puede la clave «rag»: <code>chat-grande</code> <b>y</b> <code>chat-chico</code> (sin el respaldo, el gateway se lo salta), 60 peticiones y 200,000 tokens por minuto. <code>clave()</code> habla con el gateway con la maestra (es una tarea de administración): si la clave de <code>rag.env</code> existe, la actualiza (<code>/key/update</code>); si no, la crea (<code>/key/generate</code>). Si ya hay una «rag» que <code>rag.env</code> no tiene, la borra y crea otra: LiteLLM no deja dos claves con el mismo alias, y del gateway no se recupera una clave (guarda su hash). Eso es rotarla. <code>escribir_rag_env()</code> deja <code>LLM_URL</code> (el gateway), <code>CLAVE</code> (la virtual), <code>ALIAS</code> (chat-grande: el nombre, no el motor) y <code>SAL</code>, el secreto de los seudónimos del paso 3 (se llama sal, pero es secreto: el paso 3 explica la diferencia): se crea una vez y se conserva. Ni la maestra ni la clave de los motores salen de sus archivos.",
    codigo=[archivo("pipeline/claves.py", "python", "Escribes <code>REGLAS</code>, <code>clave()</code> y <code>escribir_rag_env()</code>. <code>ver()</code> y <code>main()</code> vienen en el esqueleto.")],
    comandos=[
        cmd("python pipeline/claves.py", L("p2 claves")),
        cmd("python pipeline/claves.py      # otra vez", L("p2 otra vez"), "Se puede correr las veces que quieras: actualiza la misma clave y conserva el secreto de los seudónimos."),
        cmd("python pipeline/claves.py --ver", L("p2 ver")),
        cmd("cat rag.env      # recortado", L("p2 rag.env"), "La clave completa y el secreto de los seudónimos solo viven en este archivo."),
        cmd("K=$(grep ^CLAVE rag.env | cut -d= -f2)\ncurl -s http://127.0.0.1:4000/key/generate -H \"Authorization: Bearer $K\" -H \"Content-Type: application/json\" -d '{}'", L("p2 no administra"), "Con la clave de tu RAG no se administra nada."),
        cmd("curl -s http://127.0.0.1:8101/v1/chat/completions -H \"Authorization: Bearer $K\" \\\n  -H \"Content-Type: application/json\" -d '{\"messages\": [{\"role\": \"user\", \"content\": \"hola\"}]}'", L("p2 no salta"), "Y no sirve para saltarse el gateway: el motor solo acepta la clave de los motores."),
        cmd(f"{V} claves", L("p2 verificar")),
    ],
    verifica="<code>verificar.py claves</code> en verde: <code>rag.env</code> apunta al gateway con la clave «rag» (no la maestra ni la de los motores) y el secreto de los seudónimos; la clave puede usar chat-grande y chat-chico, tiene su cuota, no crea claves y el motor la rechaza.",
    ojo="«Mínimo privilegio» incluye el respaldo. Una clave solo con chat-grande pasa todas las pruebas mientras el grande esté arriba, y falla el día que se cae.",
    en_pagina={"conceptos": ["clave-virtual"], "precalculos": []}))

G.append(dict(n=3, id="cliente", titulo="El cliente del despacho", objetivo="<code>pipeline/despacho.py</code>: el cliente de tu RAG, ahora detrás del gateway: cuenta tokens con el tokenizer de Qwen3, usa la ventana más chica, manda un seudónimo y dice qué modelo contestó. Y tu API, arriba en la zona.",
    conceptos=["tokenizer", "ventana", "seudonimo", "respaldo", "razonamiento", "ttft"],
    explica="<code>contador()</code> carga el <code>tokenizer.json</code> de Qwen3 una sola vez por proceso (con la biblioteca tokenizers): es el mismo de toda la familia Qwen3, así que cuenta igual que el motor sin preguntarle. <code>seudonimo(persona)</code> = <code>u-</code> + los primeros 16 caracteres hexadecimales de sha256(SAL + correo), con el secreto de <code>rag.env</code>. <code>ventana_de(modelos)</code> recibe lo que contesta <code>/v1/model/info</code> <b>con la clave de tu RAG</b>, que solo trae los modelos que esa clave puede usar (el que pide y su respaldo), y devuelve el <b>menor</b> <code>max_input_tokens</code>; si alguno no lo dice, error: una ventana no se adivina. "
            "<code>ClienteDespacho</code> hereda el cliente de tu RAG (<code>llm.Cliente</code>, que lee <code>rag.env</code>) y cambia lo que el gateway no tiene: <code>contar_tokens()</code>, <code>ventana()</code> (se pide una vez), el campo <code>user</code> con el seudónimo en cada petición, y <code>modelo_real</code> y <code>respaldos</code>, leídos de las cabeceras <code>x-litellm-model-id</code> y <code>x-litellm-attempted-fallbacks</code>. "
            "<code>pipeline/api.py</code> (dado) crea uno por pregunta con <code>cliente_para(persona)</code>, y <code>python mundo/api.py arrancar</code> la sube dentro de la zona.",
    codigo=[archivo("pipeline/despacho.py", "python", "Escribes todo menos el bloque de abajo, que prueba el cliente con una pregunta.")],
    comandos=[
        cmd(f"{V} cliente", L("p3 esqueleto"), "Antes de escribir nada."),
        cmd("python pipeline/despacho.py", L("p3 despacho"), f"{DESP_Q} tokens de la pregunta según Qwen3; el motor cuenta {DESP_M} porque le suma la plantilla del chat. El seudónimo, no el correo. Es una pregunta sin RAG: el modelo contesta de memoria, en general, sin saber nada del marketplace."),
        cmd("python mundo/api.py arrancar", L("p3 api"), "Tu API, ahora en la zona, con el cliente del despacho."),
        cmd("python pipeline/preguntar.py --persona ana.ruiz@marketplace.test \"¿En qué horario atiende soporte por teléfono?\"", PREG,
            f"La misma pregunta, ahora con tu RAG: cita su fuente. «contestó grande»: el modelo propio, sin respaldo. Primer token en {PREG_TTFT} ms: la primera pregunta después de arrancar (el reranker, {PREG_RR} ms). " + MAC),
        cmd("python pipeline/preguntar.py --persona ana.ruiz@marketplace.test --eventos \"¿Qué productos no se pueden devolver?\"", EVENTOS, "Los eventos que manda tu API (recortados): las fuentes, cada pedazo de la respuesta y el fin con sus citas."),
        cmd(f"{V} cliente api", L("p3 verificar"), f"En <code>api</code>, G-001 tuvo su primer token en {API_TTFT} ms: es la misma pregunta de arriba, y el motor ya tenía su prompt en la caché (el paso 4 explica por qué eso engaña al medir). <code>api</code> también revisa que los tokens generados cuadren con la respuesta que llegó: si no, el modelo gastó tokens en algo que nadie ve."),
    ],
    verifica="<code>verificar.py cliente api</code> en verde: el seudónimo es fijo, distinto por persona y sin el correo; los tokens cuentan igual que el motor; la ventana es la menor de los modelos de tu clave; dos preguntas del golden set contestan con grande, sin respaldo, con citas válidas y sin tokens escondidos.",
    ojo="La ventana sale de la clave, no del YAML: si mañana alguien le agrega a la clave «rag» un respaldo con menos ventana, tu cliente lo sabe sin cambiar una línea.",
    en_pagina={"conceptos": ["tokenizer", "ventana", "seudonimo", "razonamiento"], "precalculos": ["tokens", "ram"]}))

G.append(dict(n=4, id="medir", titulo="Cuánto cuesta el gateway", objetivo="<code>pipeline/medir.py</code>: las mismas preguntas de dev directo al motor grande y por el gateway, con la caché apagada; el TTFT de cada camino y el sobrecosto del gateway contra el presupuesto de la ficha.",
    conceptos=["ttft", "percentiles", "cache-prompts", "gateway", "tokenizer"],
    explica="<code>prompts(n)</code> arma el prompt real de tu RAG para cada pregunta de dev (las de test son del examen: no se gastan en medir), con el mismo retrieval y el mismo armado que tu API. <code>SinCache</code> es una pieza que se mezcla con un cliente para que su cuerpo lleve <code>\"cache_prompt\": false</code>; LiteLLM deja pasar ese campo hasta el motor. <code>una()</code> manda una pregunta en streaming con temperatura 0 y guarda el TTFT, el texto y, por el gateway, el modelo y la cabecera <code>x-litellm-overhead-duration-ms</code>. <code>medir()</code> calienta los dos caminos con una pregunta, manda todas directo y luego todas por el gateway, y escribe el p50 y el p95 de cada camino, el sobrecosto (p50 contra p50, y la mediana pregunta por pregunta, menos ruidosa con 14) y cuántas respuestas salieron iguales. Se corre <b>dentro de la zona</b>, como cualquier cosa que le habla al despacho.",
    codigo=[archivo("pipeline/medir.py", "python", "Escribes <code>prompts()</code>, <code>una()</code> y <code>medir()</code>; <code>SinCache</code>, <code>Directo</code> y <code>PorGateway</code> vienen en el esqueleto.")],
    comandos=[
        cmd(ZONA + "python pipeline/medir.py", MED, f"La mediana pareada ({PAREADO} ms) es menor que p50 contra p50 ({P50P50} ms): restar dos p50 de 14 tiempos cada uno mezcla preguntas distintas. Con 14, el p95 es la pregunta más lenta. Y el mismo texto en {IGUALES}: el gateway no cambia la respuesta. " + MAC),
        cmd(f"{V} medir", L("p4 verificar")),
    ],
    verifica="<code>verificar.py medir</code> en verde: <code>resultados/medir.json</code> con ≥ 10 preguntas en los dos caminos, todas por el gateway contestadas por grande, los p50 bien calculados y la cabecera del gateway en cada fila.",
    ojo=f"La cabecera del gateway dice {OH_MED} ms y la medida dice {PAREADO}. La cabecera mide el trabajo propio de LiteLLM alrededor de la llamada al motor, hasta el primer pedazo de la respuesta; no el resto del streaming, porque las cabeceras salen antes del cuerpo. De qué se componen los otros ≈ {float(PAREADO) - float(OH_MED):.0f} ms no se desglosó en el dojo; lo que sí se sabe es que el número que vale es el que se mide desde afuera.",
    en_pagina={"conceptos": ["ttft", "percentiles", "cache-prompts"], "precalculos": ["cache", "sobrecosto", "ventana"]}))

G.append(dict(n=5, id="inventario", titulo="El inventario de la zona", objetivo="<code>pipeline/inventario.py</code>: qué escucha cada pieza del despacho y en qué dirección, la prueba de la pared y todo lo que intentó salir, con su evidencia; lo que el TI firma antes de decir «nada sale».",
    conceptos=["loopback", "zona", "sandbox-exec", "registro-salidas", "telemetria"],
    explica="Cuatro preguntas, cada una con su evidencia. <code>escuchan()</code>: qué socket abrió cada pieza (lsof), y si es solo local (127.0.0.1) o de todas las tarjetas (<code>*</code>, 0.0.0.0). <code>pared()</code>: la prueba de <code>mundo/red.py probar</code>. <code>avisos_gateway()</code>: las líneas del log del gateway que dicen que intentó bajar algo. <code>salidas()</code>: lo que anotó la cámara de Python. <code>cortes(desde)</code>: lo que la pared cortó según el registro del sistema (<code>log show</code>, los mensajes «Sandbox: … deny(1) network-outbound»), sin los curl de la prueba; el pid dice qué proceso fue. <code>inventario()</code> lo junta en <code>resultados/inventario.json</code> con <code>ok</code>: todo local, la pared puesta, el gateway sin avisos y la cámara vacía. Los cortes son evidencia, no entran al veredicto. Se corre <b>desde afuera</b> de la zona, como quien audita.",
    codigo=[archivo("pipeline/inventario.py", "python", "Escribes las cinco funciones; <code>pared()</code> y el bloque de abajo vienen en el esqueleto.")],
    comandos=[
        cmd("lsof -nP -iTCP -sTCP:LISTEN | grep -E \":(8101|8104|4000|9932|5434) \"", L("p5 lsof"), "Lo que escucha, crudo. Todo en 127.0.0.1."),
        cmd("python pipeline/inventario.py", INV,
            f"Lo que el gateway y la cámara dicen: nada. Lo que dice el sistema: la pared cortó intentos de salir de tres procesos de Python. Por los pid, dos cargan e5 y el reranker (la API y <code>medir.py</code>) e iban a <code>remote:*:443</code> (el puerto de HTTPS; el registro no da la IP); el tercero es el gateway, «sin destino visible». La cámara no los vio, así que no pasaron por el módulo socket de Python: es código nativo dentro de alguna biblioteca. Al armar el kit no se reprodujeron importando una por una las bibliotecas (numpy, tokenizers, onnxruntime, fastapi) ni corriendo solo el retrieval. <b>Quedan como evidencia en inventario.json, sin veredicto</b>: la pared los cortó, nadie sabe todavía qué querían. Al final de la corrida, el gateway ya sumaba {CORTES_GW_FIN} intentos."),
        cmd(ZONA + "env DOJO_SALIDAS=.taller/prueba-salidas.log python -c \"\nimport urllib.request\ntry:\n    urllib.request.urlopen('https://huggingface.co', timeout=5)\nexcept Exception as e:\n    print(type(e).__name__, e)\nprint(open('.taller/prueba-salidas.log').read().strip())\"",
            L("p5 registro de python"), "Así se ve la cámara cuando un Python de la zona sí intenta salir: lo anota (hora, programa, pid y destino) y lo corta. Se usa otro archivo para no ensuciar el registro de verdad."),
        cmd(f"{V} salidas", L("p5 verificar")),
    ],
    verifica="<code>verificar.py salidas</code> en verde: las cinco piezas escuchan solo en 127.0.0.1, la pared está, el gateway no intentó bajar nada, la cámara está vacía y <code>inventario.json</code> dice ok.",
    ojo="«La cámara no vio nada» no es «nadie intentó». La prueba de que nada salió es la pared; quién intentó lo dice el registro del sistema, y no todo lo que aparece ahí tiene explicación todavía. Se dice así, sin redondear a «nada».",
    en_pagina={"conceptos": ["loopback", "registro-salidas"], "precalculos": ["salidas"]}))

G.append(dict(n=6, id="respaldo", titulo="El simulacro: se cae el grande", objetivo="<code>pipeline/respaldo.py</code>: con el motor grande parado, tu RAG sigue contestando con el chico y con citas válidas; el grande vuelve y el gateway le vuelve a mandar preguntas. Y el registro lo cuenta sin el texto.",
    conceptos=["respaldo", "pausa", "registro", "seudonimo", "ventana"],
    explica="<code>preguntas(n)</code>: las primeras preguntas «directa» de test del golden set. <code>una(q)</code>: una pregunta a tu API como la haría la app de chat (con la llave de su persona) y, del evento <code>fin</code>, qué modelo contestó, cuántos respaldos, las citas y el primer token. <code>simulacro()</code>: para el motor grande (<code>python mundo/motores.py parar grande</code>), hace 5 preguntas, lo vuelve a arrancar <b>pase lo que pase</b> (un <code>finally</code>) y pregunta cada 5 s hasta que contesta el grande otra vez: el gateway lo tuvo fuera de la rotación <code>cooldown_time</code> segundos. Se corre dentro de la zona; que el script arranque un motor desde la zona también funciona (una zona dentro de otra).",
    codigo=[archivo("pipeline/respaldo.py", "python", "Escribes <code>preguntas()</code>, <code>una()</code> y <code>simulacro()</code>; <code>motores()</code> viene en el esqueleto.")],
    comandos=[
        cmd(ZONA + "python pipeline/respaldo.py", SIMU,
            f"Con el grande caído, el chico contestó {CAIDO}, con respaldo y con citas. La primera pregunta tardó {float(PRIMERA):,.0f} ms al primer token: los reintentos contra el motor caído y luego el chico (cuánto se fue en cada parte no se midió); las siguientes, de {SIG_DE} a {SIG_A} ms, porque el grande ya estaba en su pausa. De vuelta, el gateway tardó {VUELTA_S} s en mandarle preguntas al grande (la pausa es de 30 s). " + MAC),
        cmd("grep -vE \"migration\" .taller/gateway.log | grep -ciE \"fallback|refused|connecterror|cooldown\"", L("p6 log"),
            "El gateway no dejó ni una línea del respaldo en su log. La evidencia de que hubo respaldo son las cabeceras (<code>x-litellm-attempted-fallbacks: 1</code>, que tu API pasa a su evento <code>fin</code>) y el registro."),
        cmd(f"{V} respaldo registro", L("p6 verificar"), "<code>respaldo</code> también prueba en vivo, sin tumbar nada, que cada motor aguanta la ventana que anuncia el gateway y que un prompt real del RAG entra al chico con la clave «rag». <code>registro</code> manda una pregunta con una marca y busca su fila: el seudónimo sí, la marca no."),
        cmd(V, L("fin verificar")),
    ],
    verifica="<code>verificar.py respaldo registro</code> en verde: con el grande caído, 5 de 5 contestaron por el chico con citas válidas y el grande volvió; los motores aguantan su ventana; y el registro trae una fila por pregunta con el seudónimo, la clave «rag», los tokens y el modelo, sin el texto.",
    ojo="Nadie vio un error en el simulacro, y el log del gateway tampoco dice nada. Si el grande se cae un martes, lo único que lo delata son las cabeceras, el registro (<code>model_id: chico</code>) y el tablero. Por eso tu API manda <code>modelo</code> y <code>respaldos</code> en cada respuesta.",
    en_pagina={"conceptos": ["pausa", "registro"], "precalculos": ["respaldo", "registro"]}))
e["guiado"] = G

e["solo"] = {
    "reglas": [
        "Empieza con <code>python mundo/reiniciar.py</code>: para la API y el gateway, respalda tus archivos y tus resultados en <code>.respaldo/</code>, deja el esqueleto y borra la base del gateway. Después, <code>python mundo/motores.py arrancar</code>.",
        "Sin GUION.md: solo los contratos de arriba de cada archivo y estos objetivos. Claude corre <code>verificar.py</code> y te dice qué falla; no te da código.",
        "Lo que le habla al despacho corre en la zona: <code>python mundo/red.py correr -- python pipeline/medir.py</code> (y <code>respaldo.py</code>). El inventario, desde afuera.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El despacho en miniatura arriba: el entorno, los modelos con su sha256, tu RAG, los dos motores y Postgres.", "check": "mundo"},
        {"n": 2, "objetivo": "Las variables del gateway: una maestra que no se adivina, la base del despacho, la clave de los motores, el gateway solo en esta Mac y nada que busque en internet.", "check": "entorno", "pista": "¿Qué intenta bajar LiteLLM cada vez que arranca?"},
        {"n": 3, "objetivo": "Un gateway con chat-grande y chat-chico dentro de la zona, cada uno con su ventana, con reintentos, respaldo local, timeout y sin texto en el registro; arriba, pidiendo clave.", "check": "gateway"},
        {"n": 4, "objetivo": "La clave de tu RAG con lo que necesita (y nada más), su cuota, y rag.env sin la maestra.", "check": "claves", "pista": "¿Qué pasa el día que se cae el modelo que pide tu RAG?"},
        {"n": 5, "objetivo": "Un cliente que cuenta tokens como el motor, usa la ventana que aguantan todos sus modelos y nunca manda el correo de nadie.", "check": "cliente"},
        {"n": 6, "objetivo": "Tu API en la zona, contestando con el modelo propio, con citas y sin tokens escondidos.", "check": "api"},
        {"n": 7, "objetivo": "Cuánto cuesta el gateway, medido con las mismas preguntas por los dos caminos, sin que la caché te engañe.", "check": "medir", "pista": "¿Qué pasa la segunda vez que el motor ve el mismo prompt?"},
        {"n": 8, "objetivo": "El inventario de la zona: todo escucha solo en esta máquina, la pared está y nada intentó salir por donde lo ves.", "check": "salidas"},
        {"n": 9, "objetivo": "El simulacro: con el grande caído, tu RAG contesta con el chico y con citas; el grande vuelve.", "check": "respaldo"},
        {"n": 10, "objetivo": "Una fila por pregunta con quién (sin saber quién es) y cuánto, sin el texto.", "check": "registro"},
    ],
}


def falla(id_, titulo, tipo, sintoma, hipotesis, confirma, arreglo, concepto, check):
    return dict(id=id_, titulo=titulo, tipo=tipo, historia=historia(id_), sintoma=sintoma, hipotesis=hipotesis, confirma=confirma, arreglo=arreglo, concepto=concepto, check=check)


def malos(nombre: str) -> str:
    """Las líneas que fallan de verificar.py con la falla puesta (y el total)."""
    return F(f"{nombre} verificar", filtro=r"^✗|en verde")


VTODO = "\n" + V + "      # todos los checks; aquí, solo los que fallan"
SIN_GRANDE = "python mundo/motores.py parar grande\npython pipeline/preguntar.py --persona {p} \"{q}\"\npython mundo/motores.py arrancar grande      # y esperar a que el gateway le vuelva a mandar preguntas"
CONF = {
    "mapa-de-precios": "grep -E \"Failed to fetch|fetch attempt\" .taller/gateway.log\npython mundo/red.py salidas\nlog show --last 3m --style compact --predicate 'sender == \"Sandbox\" AND eventMessage CONTAINS \"network-outbound\"' \\\n  | grep \"($(cat .taller/gateway.pid))\"",
    "motor-a-la-red": "lsof -nP -iTCP -sTCP:LISTEN | grep -E \":(8101|8104) \"\nIP=$(ipconfig getifaddr en0)\ncurl -s http://$IP:8101/health\ncurl -s -o /dev/null -w \"GET /v1/models: HTTP %{http_code}\\n\" http://$IP:8101/v1/models",
    "app-con-la-maestra": "python pipeline/preguntar.py --persona ana.ruiz@marketplace.test \"¿En qué horario atiende soporte por teléfono?\" | tail -2\nK=$(grep ^CLAVE rag.env | cut -d= -f2)\ncurl -s -o /dev/null -w \"HTTP %{http_code}\\n\" \"http://127.0.0.1:4000/spend/logs/v2?page_size=1\" -H \"Authorization: Bearer $K\"",
    "respaldo-sin-permiso": "python pipeline/claves.py --ver\n" + SIN_GRANDE.format(p="tomas.rey@marketplace.test", q="¿Qué fotos pido cuando un producto llegó dañado?") + "\ngrep -i fallback .taller/gateway.log | tail -2",
    "contexto-del-respaldo": "curl -s -H \"Authorization: Bearer $(grep ^VLLM_CLAVE motores.env | cut -d= -f2)\" http://127.0.0.1:8104/props   # n_ctx\n# con el grande caído: la pregunta de dev con el prompt más largo, y una corta\n" + SIN_GRANDE.format(p="<su persona>", q="<la pregunta de dev más larga>"),
    "razonamiento-prendido": "python pipeline/preguntar.py --persona ana.ruiz@marketplace.test \"¿En qué horario atiende soporte por teléfono?\" | tail -3\npython pipeline/preguntar.py --persona ana.ruiz@marketplace.test \"¿Qué productos no se pueden devolver?\" | tail -3\n# y una pregunta directo al motor grande, con 256 de max_tokens: ¿cuánto razonamiento trae?",
}
e["fallas"] = [
    falla("mapa-de-precios", "Todo contesta igual, y el gateway intenta salir a internet cada vez que arranca", "entorno",
          "<code>verificar.py</code> da 8 de 10: falla <code>entorno</code> (falta <code>LITELLM_LOCAL_MODEL_COST_MAP</code>) y <code>salidas</code> (el log del gateway trae «Failed to fetch remote model cost map»). Las preguntas contestan igual que siempre.",
          ["El gateway perdió la base.", "El gateway intenta bajar algo de internet al arrancar, y la pared lo corta.", "Un motor se cayó."],
          cmd(CONF["mapa-de-precios"] + VTODO, F("mapa-de-precios confirma") + "\n\n" + malos("mapa-de-precios"),
              "Tres intentos de bajar la tabla de precios de GitHub, y luego usa la copia del paquete. La cámara de Python quedó vacía: LiteLLM lo hace con un cliente en Rust que no pasa por el módulo socket. Lo cortó la pared, y quedó en dos lugares: el log del gateway y el registro del sistema (el pid del gateway pidiendo DNS)."),
          "Las dos variables de vuelta en <code>gateway.env</code> (<code>LITELLM_LOCAL_MODEL_COST_MAP=True</code> y <code>LITELLM_OFFLINE_MODE=true</code>) y <code>python mundo/gateway.py arrancar</code>. En el despacho no hay pared perfecta que te salve de una configuración floja: el firewall lo registra, y alguien tiene que leer ese registro.",
          "telemetria", "entorno"),
    falla("motor-a-la-red", "Todo funciona, y los motores contestan a cualquiera en la red", "infra",
          "<code>verificar.py</code> da 9 de 10: falla <code>salidas</code>: el motor grande y el chico escuchan en <code>*</code>, no en 127.0.0.1. El gateway, tu API y las preguntas funcionan igual.",
          ["La pared de salida dejó de funcionar.", "Los motores escuchan en todas las tarjetas de red, no solo en esta máquina.", "El gateway se salta la clave."],
          cmd(CONF["motor-a-la-red"] + VTODO, F("motor-a-la-red confirma") + "\n\n" + malos("motor-a-la-red"),
              f"Desde la dirección de la Mac en su red ({RED_IP}), sin gateway: <code>/health</code> contesta sin clave y <code>/v1/models</code> pide la clave de los motores. Basta con que esa clave se comparta en un chat para que alguien se salte el gateway: sin cuota, sin respaldo y sin registro. La pared no ayuda: corta lo que sale, no lo que entra."),
          "<code>HOST=127.0.0.1</code> de vuelta en <code>motores.env</code> y reiniciar los dos motores (<code>python mundo/motores.py parar grande</code>, <code>arrancar grande</code>, y lo mismo con el chico). En el despacho, el motor escucha en la IP de la zona de modelos y el firewall solo deja entrar al gateway; quien quiera probar el modelo, por el gateway y con su clave.",
          "loopback", "salidas"),
    falla("app-con-la-maestra", "Tu RAG contesta perfecto… con la llave de todo el gateway", "config",
          "<code>verificar.py</code> da 9 de 10: falla <code>claves</code>: <code>rag.env</code> tiene la clave maestra. Tu API contesta igual que siempre.",
          ["La clave «rag» expiró.", "Tu API tiene la llave de administrar el gateway.", "El gateway perdió sus modelos."],
          cmd(CONF["app-con-la-maestra"] + VTODO, F("app-con-la-maestra confirma") + "\n\n" + malos("app-con-la-maestra"),
              "Tu RAG contesta, y con la clave de <code>rag.env</code> se lee el registro de todo el gateway (HTTP 200). Cualquiera que lea la configuración de la API, o un respaldo de ella, crea claves, borra cuotas y lee el registro; y el registro ya no dice que fue el RAG."),
          "<code>python pipeline/claves.py</code>: vuelve a escribir <code>rag.env</code> con la clave «rag» (como del gateway no se recupera una clave, borra la «rag» vieja y crea otra: la rota). Si la maestra se filtró de verdad, se cambia <code>LITELLM_MASTER_KEY</code>. A una app que recibe 401 se le arregla su clave, no se le da la de todo.",
          "clave-maestra", "claves"),
    falla("respaldo-sin-permiso", "Todo contesta, hasta el día que se cae el motor grande", "config",
          "<code>verificar.py</code> da 8 de 10: falla <code>claves</code> (la clave «rag» solo puede usar chat-grande) y <code>respaldo</code> (un prompt del RAG directo a chat-chico con la clave «rag» recibe 403). Mientras el grande esté arriba, nadie nota nada.",
          ["El motor chico está caído.", "La clave de tu RAG no puede usar el modelo de respaldo.", "El respaldo apunta a otro modelo."],
          cmd(CONF["respaldo-sin-permiso"] + VTODO, F("respaldo-sin-permiso confirma") + "\n\n" + malos("respaldo-sin-permiso"),
              "Con el grande caído, tu API cierra con error aunque el chico esté sano, y el gateway explica por qué: se saltó el respaldo porque esta clave no lo puede usar."),
          "<code>python pipeline/claves.py</code> (vuelve a poner los dos modelos en la clave). Mínimo privilegio, sí: el mínimo de una app incluye el respaldo de su modelo. Y se prueba del lado del día malo: con el grande caído, o con un prompt directo al respaldo con la clave de la app.",
          "respaldo", "claves"),
    falla("contexto-del-respaldo", "El respaldo contesta las preguntas cortas y truena con las largas", "infra",
          "<code>verificar.py</code> da 9 de 10: falla <code>respaldo</code>: el gateway anuncia chat-chico con 8,192 tokens y su motor tiene 1,024 de contexto. Todo lo demás pasa: con el grande arriba, el chico no contesta nada.",
          ["Tu cliente cuenta mal los tokens.", "El motor chico tiene menos ventana de la que anuncia el gateway.", "La clave de tu RAG no puede usar el chico."],
          cmd(CONF["contexto-del-respaldo"] + VTODO, F("contexto-del-respaldo confirma") + "\n\n" + malos("contexto-del-respaldo"),
              f"Con el grande caído, la pregunta de {int(CTX_PROMPT):,} tokens revienta en el chico y la corta contesta bien. En las 14 de dev, con 1,024 no caben {VEN_NO.split(' de ')[0]}: unas sí, otras no, y nadie ve un patrón. LiteLLM sugiere <code>context_window_fallbacks</code>, un respaldo por ventana; el arreglo de fondo es que la ventana anunciada sea la verdadera."),
          "<code>CHICO_CONTEXTO=8192</code> de vuelta en <code>motores.env</code> y reiniciar el chico. Si de verdad se quiere un contexto menor, se baja también <code>max_input_tokens</code> de chat-chico en <code>gateway.yaml</code>: tu cliente usa la menor y arma prompts que caben en los dos.",
          "ventana", "respaldo"),
    falla("razonamiento-prendido", "Las respuestas tardan el doble y a veces llegan cortadas y sin citas", "infra",
          f"<code>verificar.py</code> da 9 de 10: falla <code>api</code>: el modelo generó {RAZ_GEN} tokens y la respuesta que llegó tiene {RAZ_LLEGO}. La respuesta se ve bien.",
          ["El gateway corta las respuestas.", "El modelo gasta tokens en algo que no llega a la respuesta.", "Tu cliente cuenta mal los tokens."],
          cmd(CONF["razonamiento-prendido"] + VTODO, F("razonamiento-prendido confirma") + "\n\n" + malos("razonamiento-prendido"),
              f"La primera sale bien (pensó y le alcanzó); la segunda sale sin citas y tardó más. Directo al motor: {RAZ_DIR}. El razonamiento sale del mismo <code>max_tokens</code> que la respuesta: cuando se acaba pensando, la respuesta llega a la mitad."),
          "<code>GRANDE_RAZONAMIENTO=off</code> de vuelta en <code>motores.env</code> y reiniciar el grande. El despacho lo apaga en el motor (<code>enable_thinking=false</code>) por esto: tokens y segundos que nadie lee. Si un día se quiere probar «pensando», se mide con el examen y se le da su propio presupuesto de tokens.",
          "razonamiento", "api"),
]

e["listo"] = [
    "Tu RAG, el del entrenamiento RAG, contestando en una zona sin salida a internet, detrás de un gateway, con el modelo propio y sin una línea nueva en su retrieval.",
    "Un gateway sin secretos escritos y sin llamadas a internet, con su respaldo dentro de la zona.",
    "Una clave para tu RAG con su modelo, su respaldo y su cuota; la maestra, solo para administrar.",
    "Un cliente que cuenta tokens como el motor, usa la ventana más chica de sus modelos y manda un seudónimo, nunca un correo.",
    "El costo del gateway medido desde afuera, con la caché apagada, comparado con el presupuesto de la ficha.",
    "Un inventario que dice qué escucha, que la pared está y qué intentó salir, sin redondear a «nada».",
    "Un simulacro con el grande caído en el que tu RAG sigue citando, y un registro que lo cuenta sin el texto.",
]

e["repaso"] = {
    "memo": "<b>Llevar un RAG al despacho no es reconstruirlo: es cambiar dónde y con qué corre, y demostrarlo.</b> "
            f"El tokenizer del modelo, no tiktoken (en el corpus, de {EXT_BAJO} a {EXT_ALTO} chunk por chunk). La ventana más chica de las que tu clave puede usar. Un seudónimo con un secreto en vez del correo. "
            f"En la Mac el gateway costó {PAREADO} ms al primer token (mediana pregunta por pregunta) contra ≈ 20 de presupuesto, y su cabecera decía {OH_MED}. "
            f"Con la caché prendida, la segunda vuelta del mismo prompt bajó de {CACHE_CON[0]} a {CACHE_CON[1]} ms. "
            f"Con el grande caído, el chico contestó {CAIDO} con citas; la primera pregunta tardó {float(PRIMERA) / 1000:.1f} s y el grande volvió a los {VUELTA_S} s. "
            f"La pared cortó {CORTES_N} intentos de salir que ni el gateway ni la cámara vieron.",
    "trampa": "Lo que funciona y está mal: un gateway sin las variables sin internet, un motor escuchando en 0.0.0.0, la maestra en la app, una clave sin su respaldo, un respaldo con menos ventana y el razonamiento prendido. Todo contesta. Lo que los atrapa: medir desde afuera, probar del lado del día malo (el grande caído) y leer los registros del sistema, no solo los de tu programa.",
    "entrevista": [
        {"q": "Te piden pasar un RAG de una API pública a un modelo propio. ¿Qué cambias?", "a": "El retrieval, el índice y el golden set no cambian: cambia con qué modelo contesta y dónde corre. Pongo el modelo detrás de un gateway, con una clave para el RAG que incluye el respaldo; el cliente cuenta tokens con el tokenizer del modelo nuevo y lee la ventana del gateway (la menor del modelo y su respaldo); todo corre en una zona sin salida; y vuelvo a correr el mismo golden set para comparar peras con peras."},
        {"q": "El gateway no tiene /tokenize. ¿Cómo cuentas tokens?", "a": "Con el tokenizer del modelo, local: el tokenizer.json de la familia (Qwen3), que cuenta igual que el motor sin preguntarle. No con el contador del gateway, que usa tiktoken: en el total casi atina, pero chunk por chunk se equivoca de −18 % a +5 %, y mi RAG llena la ventana chunk por chunk."},
        {"q": "¿Cómo demuestras que nada sale a internet?", "a": "Con cuatro evidencias, no con una opinión: qué escucha cada proceso y en qué dirección (lsof), una prueba de que desde la zona no se llega a internet, los logs de cada programa y lo que la pared o el firewall cortó, por proceso y destino. Y lo digo con precisión: la pared garantiza que nada salió; quién intentó lo dice el registro, y si aparece algo sin explicar, lo reporto como evidencia sin veredicto."},
        {"q": "El gateway dice que agrega 4 ms. ¿Le crees?", "a": f"Lo mido desde afuera: las mismas preguntas directo al motor y por el gateway, con la caché apagada y temperatura 0, y la mediana de la diferencia pregunta por pregunta. En una Mac salió {PAREADO} ms con la cabecera diciendo {OH_MED}: la cabecera mide el trabajo propio del gateway alrededor de la llamada al motor, hasta el primer pedazo, y no el resto del streaming (sale antes del cuerpo). El resto no lo desglosé. El número que va al presupuesto es el de afuera, medido en el servidor real."},
        {"q": "Se cae el modelo grande. ¿Qué tiene que estar bien para que el respaldo funcione?", "a": "Que el respaldo esté dentro de la red, que la clave de la app pueda usarlo (si no, el gateway se lo salta), que aguante la ventana con la que el cliente arma sus prompts, y que alguien se entere: el respaldo no deja línea en el log del gateway, así que la app reporta el modelo que contestó y el registro lo cuenta. Y lo pruebo con un simulacro que espera a que el grande vuelva a contestar."},
        {"q": "¿Qué mandas en el campo user al gateway?", "a": "Un seudónimo: un hash del correo con un secreto (un pepper, o un HMAC con su clave), fijo para cada persona. Así el registro y la cuota pueden contar por persona sin guardar el correo. Sin secreto, con la lista de correos se deshace; con el secreto también, así que sigue siendo dato personal y el secreto se guarda como una clave. Y no cambia, o el registro deja de juntar a la misma persona."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/ia-privada-rag/CLAUDE.md",
    "guiado": "content/estaciones/ia-privada-rag/prompts/guiado.md",
    "solo": "content/estaciones/ia-privada-rag/prompts/solo.md",
    "romper_ayuda": "content/estaciones/ia-privada-rag/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/ia-privada-rag/prompts/romper-solo.md",
}

(APP / "content/estaciones/ia-privada-rag.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
