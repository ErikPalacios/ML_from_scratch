"""Arma content/estaciones/gpu-casa-servir.json con las salidas reales de probar.sh y probar-fallas.sh.

    GGUF_DIR=/ruta/modelos bash probar.sh /ruta/a6 && bash probar-fallas.sh /ruta/a6   # deja /ruta/a6.log y /ruta/a6-fallas.log
    python3 contenido.py /ruta/a6                                                     # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num(). Lo que
solo pasa en la laptop (motor.sh y bajar.sh por SSH, los contenedores con la GPU) va con «donde: propia» y su salida sale
de corridas/laptop.log, o queda null hasta que el dueño corra la hoja de la fase A6 (docs/plan-dojo-gpu-casa-y-borde.md).
Lo que sale de una muestra se dice muestra.
"""
import ast
import getpass
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "gpu-casa-servir"
APP = SOL.parent.parent
RUTA = str(CARPETA)
FALLAS_IDS = "sin-max-len|seqs-de-mas|llama-ctx-total|criterio-despues|carga-mezclada|puerto-abierto"


def limpia(t: str) -> str:
    """Las rutas, el usuario y el nombre de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    t = re.sub(r"(\| \d{4}-\d\d-\d\dT[\d:]+-\d\d:\d\d \| )\S+", r"\1tu-mac", t)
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


def L2(nombre: str, log: str = None) -> str:
    """Una sección del log que a su vez trae «### …» adentro (una captura): hasta la siguiente sección de probar.sh."""
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### (?:p\d|pc |final|antes|despues|" + FALLAS_IDS + r")|\Z)", log, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    return m.group(1).strip("\n")


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def PY(nombre: str) -> str:
    """Un precálculo de probar.sh (py "nombre" <<'EOF' … EOF), como se corre a mano."""
    m = re.search(r'^py "' + re.escape(nombre) + r"\" <<'(\w+)'\n(.*?)\n\1$", PROBAR, re.S | re.M)
    if not m:
        sys.exit(f"no está el bloque «{nombre}» en probar.sh")
    return f"python3 - <<'EOF'\n{m.group(2)}\nEOF"


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


# La corrida en la laptop del dueño: corridas/laptop.log, con una sección «### nombre» por comando (las de abajo). Mientras
# no exista, o falte una sección, ese comando queda con salida null («Salida pendiente» en la página). Nunca se inventa.
LAPTOP_LOG = SOL / "corridas" / "laptop.log"
LAPTOP = limpia(LAPTOP_LOG.read_text()) if LAPTOP_LOG.exists() else ""


def de_laptop(seccion: str):
    if not re.search(r"^### " + re.escape(seccion) + r"$", LAPTOP, re.M):
        return None
    m = re.search(r"^### " + re.escape(seccion) + r"\n(.*?)(?=^### m\d|\Z)", LAPTOP, re.S | re.M)
    return m.group(1).strip("\n")


def laptop(seccion, code_, nota):
    """Un comando que corre en la laptop (o que la Mac le manda por SSH): su salida sale de corridas/laptop.log o queda pendiente."""
    return {"code": code_, "nota": nota, "donde": "propia", "salida": de_laptop(seccion)}


def archivo(rel: str, lang: str, nota: str = "", base: Path = SOL) -> dict:
    return {"lang": lang, "path": rel, "code": code(rel, base), "nota": nota}


def funciones(rel: str, nombres: list[str]) -> str:
    src = code(rel)
    arbol = ast.parse(src)
    partes = [ast.get_source_segment(src, n) for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name in nombres]
    assert len(partes) == len(nombres), (rel, nombres)
    return "\n\n\n".join(partes)


def num(patron: str, texto: str, grupo: int = 1) -> str:
    m = re.search(patron, texto, re.S)
    if not m:
        sys.exit(f"no encuentro «{patron}» en:\n{texto[:600]}")
    return m.group(grupo)


V = "python3 verificar.py"
CASO = {k: v.split("#")[0].strip() for k, v in (l.split("=", 1) for l in (KIT / "caso.env").read_text().splitlines() if l and not l.startswith("#") and "=" in l)}
assert (CASO["VLLM_IMAGEN"], CASO["UTIL"], CASO["CONTEXTO"], CASO["SEQS_SEGURO"], CASO["SEQS_APUESTA"], CASO["TTFT_P95_MS"], CASO["TPOT_P95_MS"]) == \
    ("vllm/vllm-openai:v0.35.0", "0.90", "4096", "2", "8", "3000", "150"), CASO

# ---------------------------------------------------------------- las cifras, de los logs
PYV = L("p0 python")
MAC_CHIP = PYV.splitlines()[-1].strip()
KV = L("pc kv")
KV_TOK = num(r"= ([\d,]+) bytes", KV)
CUPO = L("p2 cupo")
TOK_V = num(r"\| vllm-2 \|(?:[^|]*\|){3} ([\d,]+) tokens", CUPO)
TOK_L = num(r"\| llama-2 \|(?:[^|]*\|){3} ([\d,]+) tokens", CUPO)
TOK_OMI = num(r"\| vllm-omision \|(?:[^|]*\|){3} ([\d,]+) tokens", CUPO)
CUATRO = L("p2 cuatro")
TOK_L_4G = num(r"\| llama-2 \|(?:[^|]*\|){3} ([\d,]+) tokens", CUATRO)
APUESTA = L("pc apuesta")
PCT_8 = num(r"tokens de [\d,]+: (\d+%)", APUESTA)
ENS = L("p4 ensayo")
ENS_S = num(r"carga\.json \((\d+) s\)", ENS)
MAC_CAP = L2("p4 captura")
MAC_KV = num(r"KV buffer size =\s+([\d.]+) MiB", MAC_CAP)
MAC_LOAD = num(r"antes: .*?load averages: ([\d.]+)", MAC_CAP)
INF = L2("p6 informe")
MAC_N = {n: dict(zip(("ttft", "tpot", "tps"), re.search(rf"- {n} a la vez: TTFT p95 ([\d,]+) ms, TPOT p95 ([\d,]+) ms, ([\d.]+) tokens/s", INF).groups())) for n in (1, 2, 4)}
DECIDE = num(r"## La decisión: el motor de la estación 8\n\n\*\*(.*?)\*\*", INF)
M_V2_4 = num(r"\*\*vllm-2\*\*: atiende a \*\*2\*\*; con 4: TTFT p95 ([\d,]+) ms", INF)
M_L2_4 = num(r"\*\*llama-2\*\*: atiende a \*\*2\*\*; con 4: TTFT p95 ([\d,]+) ms", INF)
M_V8_8 = num(r"vllm-8: atiende a 8, TTFT p95 ([\d,]+) ms", INF)
M_L8_8 = num(r"\*\*llama-8\*\* \(llama\): atiende a 8 a la vez con el criterio \(TTFT p95 ([\d,]+) ms", INF)
assert DECIDE == "llama-8", DECIDE

e = {
    "id": "servir", "patron": "llm", "rama": "gpu-casa", "etapa": "api", "num": 6,
    "titulo": "Servirlo bajo carga", "nav": "Servirlo bajo carga",
    "pregunta": "¿A cuántas personas a la vez atiende la GPU de 6 GB de la laptop, y con qué motor? vLLM ajustado contra llama.cpp, la misma escalera de personas, "
                "el p95 del tiempo a la primera palabra y entre palabras, el KV cache con la cuenta de IA Privada, y una decisión con un criterio escrito antes de medir.",
    "version": "2026-12-12",
}

e["mapa"] = {
    "resumen": "En la estación 5, Qwen3-4B en 4 bits cupo en la laptop y contestó bien a <b>una</b> persona. Pero en el laboratorio no pregunta una: pregunta el grupo, y varias preguntas llegan <b>a la vez</b> (<i>concurrency</i>). "
               "La GPU no se multiplica: lo que se reparte es su <b>KV cache</b>, la memoria donde vive cada conversación. Aquí ajustas los dos motores a la tarjeta (cuánto contexto, cuánta memoria, cuántas a la vez) y les mandas la misma <b>escalera</b>: 1, 2, 4 y 8 personas a la vez, 3 preguntas cada una. "
               "De cada nivel mides lo que vive una persona: cuánto tarda la primera palabra (<b>TTFT</b>) y cuánto entre palabras (<b>TPOT</b>), en su <b>percentil 95</b>, no en promedio. Con un <b>criterio escrito antes de medir</b> (<code>CRITERIO.md</code>), sale a cuántas personas atiende cada configuración y qué motor usa la estación 8. "
               "Primero la cuenta en papel (<code>cupo.py</code>, la misma de <code>elegir.py</code> de IA Privada), luego un ensayo de verdad en tu Mac, y al final la laptop. Mientras no traigas lo de tu laptop, el kit trae <b>muestras</b> con la forma exacta de las reales: no son de ninguna laptop. Cada término se explica en el paso donde se usa.",
    "entra": [
        "la laptop como quedó en las estaciones 2 y 5 (Docker Engine en WSL con el NVIDIA Container Toolkit, <code>ssh laptop-dojo</code> desde tu Mac, y de preferencia las imágenes y el GGUF ya bajados)",
        "la ficha de la estación 1 (<code>equipo.json</code>): el nombre de tu GPU y su VRAM",
        "<code>elegir.py</code> de IA Privada (estaciones 7 y 8), que el kit trae tal cual: la cuenta del KV cache que ya conoces",
        "tu Mac, con Python 3.11 o más nuevo, <code>llama.cpp</code> de Homebrew y el GGUF de la estación 5 (≈ 2.5 GB)",
    ],
    "sale": [
        "<code>CRITERIO.md</code> leído y entendido antes de medir: qué es «atender a N personas» y cómo se elige el motor",
        "<code>pipeline/cupo.py</code> → <code>cupo.md</code>: cuántas conversaciones caben en el KV cache de cada motor, antes de cargar nada",
        "<code>pipeline/carga.py</code> → <code>entrada/&lt;config&gt;/carga.json</code>: la escalera de personas, con TTFT y TPOT de cada pregunta y lo que dijo <code>/metrics</code> del motor",
        "<code>pipeline/informe.py</code> → <code>informe.md</code>: a cuántas personas atiende cada configuración y el motor de la estación 8",
    ],
    "escala": [
        {"que": "El modelo", "ref": "Qwen3-4B en 4 bits, el que quedó en la estación 5: AWQ en vLLM y GGUF Q4_K_M en llama.cpp",
         "taller": "igual en la laptop; en tu Mac, el mismo GGUF"},
        {"que": "Los motores", "ref": "vLLM 0.35.0 y llama.cpp v1.1.1, ajustados a la tarjeta: contexto, memoria y cuántas conversaciones a la vez",
         "taller": "igual en la laptop; en tu Mac, llama-server de Homebrew en Metal con 4 slots"},
        {"que": "La carga", "ref": "un grupo de estudiantes preguntando a la vez en el laboratorio",
         "taller": "una escalera cerrada: 1, 2, 4 y 8 personas a la vez, 3 preguntas cada una, de un banco de 48 preguntas del aula (en tu Mac, hasta 4)"},
        {"que": "La vara", "ref": "≤ 3 s a la primera palabra para quien ya tiene turno (el caso)",
         "taller": "TTFT p95 ≤ 3,000 ms, TPOT p95 ≤ 150 ms y cero errores, escrito en <code>CRITERIO.md</code> antes de medir"},
        {"que": "La GPU", "ref": "la RTX 2060 de 6 GB del laboratorio (Turing, compute capability 7.5)",
         "taller": f"la tuya. En tu Mac, su GPU ({MAC_CHIP}) para el ensayo; las capturas y cargas de la laptop, MUESTRAS hasta que traigas las tuyas"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Las cuentas de servilleta antes de cargar un solo motor: cuánta memoria pide una conversación, cuántas caben en lo que deja cada motor, cuánto pide de verdad una pregunta del aula, cuánto espera quien se queda en la fila, y qué medida es el p95 cuando hay pocas. "
             "Cada una con la referencia y con lo de tu Mac (o con las muestras del kit, hasta que traigas lo de tu laptop).",
    "cuentas": [
        {"id": "kv", "pregunta": "¿Cuánta memoria pide una conversación?",
         "formula": "KV por token = 2 (K y V) × capas × cabezas de KV × dimensión de cabeza × 2 bytes; por conversación, × sus tokens",
         "ref": {"cuenta": "Qwen3-4B: 2 × 36 × 8 × 128 × 2 bytes", "valor": f"{KV_TOK} bytes = 144 KiB por token; 4,096 tokens = 576 MiB; 40,960 (el contexto del modelo) = 5.62 GiB"},
         "taller": {"cuenta": "el ensayo de tu Mac: 4 slots de 2,048 tokens = 8,192 tokens", "valor": f"«KV buffer size = {MAC_KV} MiB» = 8,192 × 144 KiB, exacto"},
         "decide": "Una conversación del contexto completo del modelo (5.62 GiB) no cabe ni sola en 6 GB. El contexto máximo lo decides tú: con 4,096, una pesa 576 MiB.",
         "conceptos": ["kv-cache", "max-model-len"],
         "comprueba": cmd(PY("pc kv"), KV, "En tu Mac, con la arquitectura de <code>mundo/catalogo.json</code>."), "confirma": "Paso 4: el log del ensayo de tu Mac."},
        {"id": "cupo", "pregunta": "¿Cuántas conversaciones de 4,096 tokens caben a la vez?",
         "formula": "vLLM: VRAM × UTIL − su programa − pesos = KV cache. llama.cpp: VRAM − Windows − su programa − pesos. Conversaciones = KV ÷ contexto",
         "ref": {"cuenta": "6 GiB × 0.90 = 5.40 − 1.5 − 2.48 (AWQ)", "valor": f"vLLM: {TOK_V} tokens → 2 conversaciones de 4,096 (lo mismo que <code>elegir.py</code>)"},
         "taller": {"cuenta": "(6,144 − 300) MiB − 0.5 − 2.33 (GGUF)", "valor": f"llama.cpp: {TOK_L} tokens: llama-2 pide 8,192 y llama-8 pide 16,384; los dos caben"},
         "decide": "La configuración segura de vLLM deja pasar 2 a la vez (<code>--max-num-seqs 2</code>). llama.cpp reparte más memoria porque no aparta una fracción fija, y con slots de 2,048 le caben 8.",
         "conceptos": ["util", "max-num-seqs", "slots"],
         "comprueba": cmd(PY("pc cupo"), L("pc cupo"), "En tu Mac, con las cifras de <code>caso.env</code>."), "confirma": "Paso 2: <code>python3 pipeline/cupo.py</code>; y paso 5: lo que dice cada motor al arrancar."},
        {"id": "apuesta", "pregunta": "Si vLLM deja pasar 8 y solo caben 2 llenas, ¿cuánto piden de verdad 8 preguntas del aula?",
         "formula": "lo que se usa = personas × (tokens del prompt + tokens de la respuesta); lo que se reserva para que nunca falle = personas × contexto",
         "ref": {"cuenta": "8 × (≈ 90 + 256)", "valor": f"2,768 tokens: {PCT_8} del KV cache de vLLM; 8 × 4,096 = 32,768 serían 3.2 veces"},
         "taller": {"cuenta": "el ensayo de tu Mac", "valor": "las preguntas del banco miden ≈ 90 tokens con el prompt de sistema (lo dice el usage de cada respuesta)"},
         "decide": "Con preguntas cortas, 8 a la vez caben de sobra: por eso existe vllm-8, la <b>apuesta</b>. Si las conversaciones crecieran, vLLM sacaría a alguien de la GPU (preemption) para recalcularlo después.",
         "conceptos": ["preemption", "max-num-seqs"],
         "comprueba": cmd(PY("pc apuesta"), APUESTA, "En tu Mac."), "confirma": "Paso 4: <code>tokens_prompt</code> en <code>corridas/mac-llama-4/carga.json</code>."},
        {"id": "cola", "pregunta": "Con 2 lugares y 4 personas, ¿cuánto espera la tercera su primera palabra?",
         "formula": "espera en la fila ≈ lo que tarda en terminar una respuesta = tokens de respuesta × TPOT",
         "ref": {"cuenta": "256 tokens a 25, 40 o 60 ms por token", "valor": "6.4, 10.2 o 15.4 s: con cualquiera, más que los 3 s del criterio"},
         "taller": {"cuenta": "las MUESTRAS del kit (velocidades inventadas)", "valor": f"vllm-2 con 4 personas: TTFT p95 {M_V2_4} ms; llama-2: {M_L2_4} ms. Los dos atienden a 2"},
         "decide": "Con más personas que lugares, el TTFT deja de medir al motor y empieza a medir la fila. Por eso «cuántos lugares» decide cuántas personas atiendes.",
         "conceptos": ["carga-cerrada", "ttft"],
         "comprueba": cmd(PY("pc cola"), L("pc cola"), "En tu Mac."), "confirma": "Paso 6: la fila con 4 personas de vllm-2 y llama-2 en <code>informe.md</code>."},
        {"id": "p95", "pregunta": "Con 12 preguntas, ¿cuál es el p95?",
         "formula": "p95 por rango más cercano = la medida número ⌈0.95 × n⌉ de la lista ordenada de menor a mayor",
         "ref": {"cuenta": "4 personas × 3 preguntas = 12 medidas; ⌈0.95 × 12⌉ = 12", "valor": "la 12.ª: la peor de todas"},
         "taller": {"cuenta": "8 personas × 3 = 24 medidas; ⌈0.95 × 24⌉ = 23", "valor": "la 23.ª: la segunda peor"},
         "decide": "Con pocas medidas, el p95 es casi el peor caso: un solo tropiezo tumba el nivel. Es estricto a propósito: se trata de que nadie espere de más, no de un promedio bonito.",
         "conceptos": ["percentil"],
         "comprueba": cmd(PY("pc p95"), L("pc p95"), "En tu Mac."), "confirma": "Paso 4: <code>verificar.py informe</code> prueba <code>percentil()</code>."},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("concurrencia", "Varias personas a la vez", "concurrency, concurrent requests",
      "Cuántas peticiones está atendiendo el motor en el mismo momento. No es cuántas personas usan el sistema en el día: es cuántas esperan respuesta ahora.",
      "Como las mesas ocupadas de un restaurante en este momento, no los clientes del día.",
      "La GPU no se multiplica: cada conversación activa ocupa su parte del KV cache. Con más a la vez, cada una va un poco más lenta y la memoria se acaba.",
      "Medir con una persona y suponer que con 8 «será 8 veces más lento». No es lineal: el motor agrupa y comparte las lecturas de los pesos."),
    c("kv-cache", "KV cache", "KV cache, KV blocks",
      "La memoria donde el modelo guarda, por cada token de cada conversación, los vectores K y V de cada capa. En Qwen3-4B, 144 KiB por token.",
      "Como la libreta donde el mesero apunta cada pedido abierto: sin ella, tendría que volver a preguntar todo en cada platillo.",
      "Es lo que se reparte entre las personas. Pesos fijos + KV que crece con cada token de cada conversación: lo que cabe a la vez sale de aquí.",
      "Creer que cuantizar los pesos achica el KV cache. Aquí sigue en FP16: 4 bits solo en los pesos."),
    c("max-model-len", "El contexto máximo", "--max-model-len, context length",
      "Cuántos tokens puede tener una conversación (prompt + respuesta). En vLLM, --max-model-len; si no lo escribes, toma el del modelo: 40,960 en Qwen3-4B.",
      "Como el tamaño de cada charola: si la haces enorme, caben pocas en la mesa.",
      "vLLM revisa al arrancar que quepa UNA conversación del contexto máximo. Con 40,960 en 6 GB no cabe y se niega a arrancar.",
      "Dejar el de omisión «porque más es mejor»: en una tarjeta chica, el contexto máximo es una decisión tuya."),
    c("util", "La memoria de vLLM", "--gpu-memory-utilization",
      "La fracción de TODA la VRAM que vLLM se presupuesta: pesos, su programa y KV cache. Lo que no son pesos ni programa se vuelve KV cache.",
      "Como el presupuesto de una fiesta: lo que sobra después de la renta y la comida es lo que queda para invitados.",
      "Con 0.90 en 6 GB son 5.40 GiB. Windows usa la misma tarjeta, así que 1.0 no deja margen, y 1.0 es lo que vale en vLLM 0.35 si no la escribes.",
      "Pensar que es la fracción de lo LIBRE. Es de toda la tarjeta: si otro proceso ya ocupa, puede no alcanzar."),
    c("max-num-seqs", "Cuántas a la vez", "--max-num-seqs, continuous batching",
      "El tope de conversaciones que vLLM atiende en el mismo paso; las demás esperan en su fila. vLLM las agrupa paso a paso (batching continuo): entran y salen sin esperar a las otras.",
      "Como un elevador que en cada piso deja bajar y subir gente, sin esperar a que se vacíe.",
      "Si lo dejas en lo que cabe lleno (2), nunca falta memoria; si lo subes (8), apuestas a que las conversaciones sean cortas. En GPUs de consumo, el de omisión es 256.",
      "Creer que más a la vez siempre es mejor: si no caben, alguien sale de la GPU y se recalcula (preemption)."),
    c("preemption", "Sacar a alguien de la GPU", "preemption (recompute)",
      "Cuando el KV cache se llena, vLLM saca a la conversación que llegó al último, libera su memoria y la regresa a la fila; luego la recalcula desde su prompt.",
      "Como un restaurante lleno que levanta al último en llegar para dar la mesa, y luego lo vuelve a sentar desde la entrada.",
      "No truena nada, pero esa persona espera de más. /metrics lo cuenta en vllm:num_preemptions_total.",
      "Ver un TTFT p95 malo y culpar a la GPU: primero mira si hubo preemptions o fila."),
    c("slots", "Los slots de llama.cpp", "-np (parallel slots), -c (context), kv_unified",
      "llama-server atiende hasta -np conversaciones a la vez, cada una en un slot. -c es el contexto TOTAL y se reparte: con -np escrito, cada slot recibe -c ÷ -np.",
      "Como un pastel de -c rebanadas para -np invitados: más invitados, rebanadas más chicas.",
      "Para 8 personas con 2,048 tokens cada una: -np 8 -c 16384. Reserva todo al arrancar: si arranca, ya no le falta memoria a media carga.",
      "Poner -c 2048 pensando que es por persona: con -np 8 le tocan 256 a cada una. Y no escribir -np: llama-server pone 4 slots con el KV cache unificado (kv_unified, «unified KV»), un solo bloque que comparten y del que cada uno puede usar hasta todo -c. Con -np escrito, el log dice kv_unified = 'false'."),
    c("prefix-cache", "La cache de prefijos", "prefix caching, cache_prompt",
      "Si dos peticiones empiezan igual (el mismo prompt de sistema), el motor reusa el KV de ese principio en vez de calcularlo otra vez.",
      "Como una fotocopia del encabezado del examen: no se vuelve a escribir a mano para cada alumno.",
      "Las preguntas del aula comparten el prompt de sistema. En vLLM viene prendida; en llama.cpp, cada slot reusa su prompt anterior. Aquí se deja como se usaría de verdad.",
      "Comparar dos motores, uno con y otro sin: la estación 5 la apagó para medir a una persona en limpio."),
    c("carga-cerrada", "Carga cerrada", "closed-loop load, virtual users",
      "N personas virtuales: cada una manda su siguiente pregunta en cuanto le contestan la anterior. Nunca hay más de N peticiones en el sistema.",
      "Como N alumnos en fila para preguntarle al profesor: cada uno se vuelve a formar cuando le contestan.",
      "Es como pregunta un grupo en clase, y la fila nunca crece sin límite. La otra forma, abierta (llegan X por segundo pase lo que pase), es la de un servicio público.",
      "Lanzar 8 hilos que esperan a que termine el anterior antes de empezar: eso es UNA persona, no 8."),
    c("ttft", "Tiempo a la primera palabra", "TTFT, time to first token",
      "Del envío de la pregunta al primer pedazo con texto. Incluye la fila (si no había lugar) y leer el prompt.",
      "Como el tiempo desde que pides hasta que llega el primer platillo, contando la espera por mesa.",
      "Es lo que siente la persona como «¿ya me oyó?». El criterio: p95 ≤ 3 s.",
      "Medirlo desde que el motor empieza a atender: escondes la fila, que es justo lo que crece con la carga."),
    c("tpot", "Tiempo entre palabras", "TPOT, time per output token, inter-token latency",
      "Cuánto tarda cada token después del primero: (tiempo total − TTFT) ÷ (tokens − 1). El inverso es la velocidad por persona.",
      "Como el ritmo al que te dictan: si es más lento que tu lectura, te desesperas.",
      "Con más personas a la vez, cada paso de la GPU atiende a más y el TPOT sube. El criterio: p95 ≤ 150 ms (≈ 6.7 tokens/s, más rápido que leer).",
      "Ver solo los tokens/s del motor entero: pueden subir mientras cada persona va más lenta."),
    c("percentil", "El percentil 95", "p95, nearest-rank percentile",
      "El valor bajo el cual queda el 95 % de las medidas. Por rango más cercano: la medida número ⌈0.95 × n⌉ de la lista ordenada.",
      "Como decir «19 de cada 20 llegan antes de esta hora»: el promedio esconde al que se quedó esperando.",
      "Con 12 medidas, el p95 es la peor. La carga se juzga por quien peor la pasa, no por el promedio.",
      "Promediar percentiles de varios niveles, o sacar el p95 de 3 medidas y creer que es preciso."),
    c("throughput", "Lo que escribe el motor entre todos", "throughput, aggregate tokens/s",
      "Todos los tokens escritos en el nivel ÷ la duración del nivel. No es lo que vive una persona: es lo que produce la GPU.",
      "Como los platillos por hora de una cocina, contra lo que tarda tu platillo.",
      "Sube con la carga porque cada lectura de los pesos sirve a varias conversaciones (el escribir está limitado por la memoria). Hasta que se llena.",
      "Elegir motor por throughput cuando lo que importa es que cada persona espere poco."),
    c("criterio", "El criterio, antes de medir", "pre-registered acceptance criteria",
      "Qué cuenta como «atiende a N» y cómo se elige el motor, escrito ANTES de ver un solo número. Cada carga guarda su huella (sha256).",
      "Como poner la línea de meta antes de la carrera, no donde llegó tu corredor favorito.",
      "Si se escoge viendo los resultados, siempre gana el que ya querías. Escrito antes, decide la medición.",
      "Mover la raya «porque 3 s es muy estricto» después de ver que tu favorito hace 4."),
    c("metrics", "Lo que dice el motor de sí mismo", "/metrics, Prometheus exposition format",
      "Los dos motores publican en /metrics contadores y medidores en texto: cuántas atiende, cuántas esperan, cuánto KV usa. carga.py los lee mientras carga.",
      "Como el tablero del restaurante: mesas ocupadas, gente en la puerta.",
      "Con la fila del motor (vllm:num_requests_waiting, llamacpp:requests_deferred) sabes si el TTFT malo es la fila o la GPU.",
      "Buscar en llama.cpp el % de KV usado: esa métrica no existe en v1.1.1. Cada motor dice cosas distintas."),
    c("tunel", "El motor solo en localhost, y un túnel", "localhost binding, SSH tunnel",
      "El motor escucha solo en 127.0.0.1 de la laptop. Tu Mac llega por SSH: su puerto 8500 se vuelve el 8000 de la laptop, cifrado y con tu llave.",
      "Como una puerta que solo abre por dentro, y tú entras por el pasillo privado.",
      "vLLM y llama-server no traen llave por omisión. Y el túnel no estorba a la carga: agrega décimas de milisegundo contra cientos de TTFT.",
      "Abrir el puerto «para que la carga no pase por el túnel»: es tu Wi-Fi entero."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene dos mitades. <b>Para la laptop</b>: dos scripts que corren en Ubuntu (WSL) lanzados desde tu Mac por SSH: <code>laptop/motor.sh</code> arranca y para un motor ajustado en su contenedor, y <code>laptop/bajar.sh</code> baja el GGUF. "
               "<b>Para tu Mac</b>: lo que escribes en <code>pipeline/</code> (solo la biblioteca estándar de Python, sin venv), <code>mac/carga.sh</code> (una configuración de punta a punta), <code>mac/ensayo.sh</code> (el mismo GGUF en tu Mac con 4 slots), <code>CRITERIO.md</code>, 48 preguntas del aula, <code>elegir.py</code> de IA Privada tal cual, y 12 <b>muestras</b> con la forma exacta de las reales: no son de ninguna laptop. "
               "En <code>entrada/</code>, la ficha, 5 capturas y 4 cargas de muestra del laboratorio, para que todo el Guiado corra antes de tocar tu laptop.",
    "trae": [
        {"que": "laptop/motor.sh", "detalle": "<code>arrancar &lt;config&gt;</code> (vllm-omision, vllm-2, vllm-8, llama-2, llama-8), <code>parar</code> y <code>estado</code>. Un contenedor <code>dojo-motor</code> a la vez, publicado solo en <code>127.0.0.1:8000</code>. vLLM con <code>--max-model-len</code>, <code>--gpu-memory-utilization</code> y <code>--max-num-seqs</code>; llama.cpp con <code>-np</code> y <code>-c</code> = slots × contexto y <code>--metrics</code>. Sin razonamiento en los dos. Deja la captura: la VRAM que ve Windows, el comando, cuánto tardó y las líneas del log que dicen memoria, contexto y slots."},
        {"que": "mac/carga.sh y ensayo.sh", "detalle": "Arranca el motor en la laptop, abre el túnel 8500 → 8000, corre tu <code>carga.py</code>, para el motor y trae la captura a <code>entrada/&lt;config&gt;/</code> · el GGUF con llama-server de Homebrew en tu Mac (127.0.0.1:8601, <code>-np 4 -c 8192</code>), cargado con tu escalera de 1, 2 y 4."},
        {"que": "CRITERIO.md y caso.env", "detalle": "El criterio en palabras, escrito antes de medir, y sus cuatro cifras (<code>TTFT_P95_MS</code>, <code>TPOT_P95_MS</code>, <code>ERRORES_MAX</code>, <code>DESEMPATE_MS</code>) · las imágenes, el modelo, el ajuste de cada motor, la escalera; cada número con su fuente, los supuestos marcados."},
        {"que": "mundo/preguntas.json, catalogo.json, ia-privada/ y captura.py", "detalle": "48 preguntas del aula con su prompt de sistema (sha256 fijo) · el modelo (bytes, capas, cabezas de KV, contexto máximo) y las 6 configuraciones · <code>elegir.py</code> y <code>catalogo_gpu.json</code> de IA Privada, tal cual · el lector de capturas de la estación 5, hecho."},
        {"que": "mundo/muestras/", "detalle": "3 fichas, 5 capturas y 4 cargas. Las cifras de memoria salen de las cuentas; las de velocidad son inventadas a propósito (una fila simulada con semilla) para probar el pipeline."},
        {"que": "verificar.py y romper.py", "detalle": "Los 9 checks (<code>carga</code> levanta un motor de mentiras con 2 slots y una fila, que habla como vLLM y como llama-server) y las 6 fallas: vLLM sin contexto máximo, la configuración segura que no lo es, el -c de llama.cpp sin multiplicar, el criterio movido después de medir, la carga de otra configuración y el puerto abierto."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/cupo.py", "hace": "Paso 2: KV por token, lo que deja cada motor, cuántas conversaciones caben en cada configuración y la comparación con elegir.py → cupo.md."},
        {"archivo": "pipeline/carga.py", "hace": "Pasos 3 y 4: una pregunta con stream (TTFT y TPOT), N personas a la vez, la escalera, y /metrics del motor mientras tanto → carga.json."},
        {"archivo": "pipeline/informe.py", "hace": "Paso 6: el p95, el resumen de cada nivel, el criterio, a cuántos atiende cada una y la decisión → informe.md."},
    ],
    "requisitos": [
        f"Una Mac con Python 3.11 o más nuevo (se probó con 3.14.3 en una Mac con {MAC_CHIP}), <code>brew install llama.cpp</code> y el GGUF del 4B (2.5 GB; de la estación 5 o con <code>bajar.sh</code>)",
        "Para el paso 5: la laptop de la estación 2 (Docker Engine en WSL con el NVIDIA Container Toolkit, <code>ssh laptop-dojo</code>), conectada a la corriente, con las imágenes de vLLM (≈ 10 GB) y llama.cpp (≈ 2.5 GB) y los dos modelos (AWQ 2.7 GB y el GGUF): si la estación 5 los dejó, no se baja nada",
        "≈ 35 min de laptop para las 5 configuraciones (estimación del kit)",
    ],
    "sustituciones": [
        {"nube": "Las cargas y capturas de tu laptop", "local": "Las MUESTRAS del laboratorio en entrada/, hasta que traigas las tuyas", "diferencia": "Tienen la forma exacta de las reales, pero sus números los escribió el kit (las velocidades, inventadas): informe.md lo dice («MUESTRA del kit») hasta que pongas las tuyas."},
        {"nube": "llama-server en la GPU NVIDIA de la laptop", "local": f"El mismo GGUF en la GPU de tu Mac ({MAC_CHIP}), con 4 slots", "diferencia": f"El mismo archivo, la misma carga y las mismas métricas; otra GPU y otra memoria. Con 4 a la vez, TTFT p95 {MAC_N[4]['ttft']} ms en tu Mac. Sirve para probar todo de punta a punta, no para decir a cuántos atiende la laptop."},
        {"nube": "vLLM con su GPU", "local": "Un motor de mentiras en verificar.py, con 2 slots y una fila, que habla como vLLM y como llama-server", "diferencia": "Prueba que tu carga manda de verdad varias a la vez, que lee el stream, los errores y /metrics de los dos motores. vLLM de verdad solo corre en la laptop (pide una GPU NVIDIA)."},
    ],
    "arranque": "unzip gpu-casa-servir.zip && cd gpu-casa-servir\nbrew install llama.cpp\ncp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # tu ficha de la estación 1, si ya la tienes\nmkdir -p modelos && cp /ruta/a/gpu-casa-cuantizar/modelos/Qwen3-4B-Q4_K_M.gguf modelos/   # o: bash laptop/bajar.sh q4\npython3 verificar.py mundo scripts entrada",
    "python": "python3",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.11 o más nuevo y llama.cpp de Homebrew; las preguntas, elegir.py de IA Privada y las muestras intactos; los scripts de la laptop sanos; y las cargas de muestra en entrada/.",
    conceptos=["concurrencia"],
    explica="Esta estación responde una pregunta: ¿a cuántas personas <b>a la vez</b> atiende la laptop? Tu Mac escribe y prueba todo, y además corre un motor de verdad con el mismo GGUF. El código del kit solo usa la biblioteca estándar de Python: no hay venv. "
            "<code>verificar.py mundo scripts entrada</code> revisa que las 48 preguntas y <code>elegir.py</code> de IA Privada sean los de siempre (por su sha256); que los scripts tengan saltos de Linux, el motor solo en 127.0.0.1, vLLM con su contexto, memoria y tope de conversaciones, y llama.cpp con <code>-c</code> = slots × contexto; y que la ficha, las 5 capturas y las 4 cargas de <code>entrada/</code> sean de la misma tarjeta y de su configuración. Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version\nllama-server --version 2>&1 | grep -E \"^version|^built\"\nsysctl -n machdep.cpu.brand_string", PYV, "En tu Mac. Si no hay <code>llama-server</code>: <code>brew install llama.cpp</code> (≈ 1 min)."),
        cmd("find . -path ./.taller -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts entrada", L("p0 verificar")),
        cmd(f"{V} cupo carga informe criterio mac listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada (<code>criterio</code> ya pasa: lo trae el kit)."),
    ],
    verifica="<code>verificar.py mundo scripts entrada</code> en verde: preguntas y <code>elegir.py</code> intactos, 12 muestras, 5 configuraciones, los scripts sanos y la ficha, las capturas y las cargas de la misma tarjeta (si son muestras, lo dice).",
    ojo="Si <code>mundo</code> se queja de la versión de Python, la de macOS es vieja: <code>brew install python</code> y usa ese <code>python3</code>.",
))

G.append(dict(n=1, id="criterio", titulo="El criterio, antes de medir",
    objetivo="Leer CRITERIO.md y sus cifras en caso.env: qué es «atender a N personas», con qué p95, y cómo se elige el motor. Y tener el GGUF en tu Mac.",
    conceptos=["criterio", "ttft", "tpot", "percentil"],
    explica="Antes de medir se decide <b>qué cuenta como bien</b>. Si se escoge después de ver los números, siempre gana el motor que uno ya quería: basta con mover la raya. Por eso el kit trae <code>CRITERIO.md</code>, escrito el día que se armó la estación, y cada <code>carga.json</code> guarda su huella (el sha256 de las cuatro cifras). "
            "Dos tiempos describen lo que vive una persona. <b>TTFT</b> (<i>time to first token</i>): del envío al primer pedazo con texto; incluye la <b>fila</b> si no había lugar. <b>TPOT</b> (<i>time per output token</i>): cuánto tarda cada token después del primero. "
            "No se juzga el promedio sino el <b>percentil 95</b>: el valor bajo el cual queda el 95 % de las medidas. El promedio esconde a quien se quedó esperando. "
            "La regla: atiende a N si con N a la vez no falla ninguna pregunta, el TTFT p95 es ≤ 3,000 ms (la cifra del caso) y el TPOT p95 ≤ 150 ms (≈ 6.7 tokens/s, más rápido que leer; esa cifra es un supuesto del kit). «Atiende» es el nivel más alto que pasa junto con todos los de abajo. Y gana el motor que atiende a más; si empatan, el de menor TTFT p95; si la diferencia es menor a 100 ms, llama.cpp, que es la pieza más chica de mantener.",
    codigo=[archivo("CRITERIO.md", "markdown", "Viene en el kit. No se toca después de medir.", base=KIT)],
    comandos=[
        cmd("sed -n \"/^## Qué es/,/^## Lo que el criterio/p\" CRITERIO.md | sed \"\\$d\"\ngrep -E \"^(TTFT_P95_MS|TPOT_P95_MS|ERRORES_MAX|DESEMPATE_MS|PERSONAS|POR_PERSONA|MAX_TOKENS)=\" caso.env",
            L("p1 criterio"), "En tu Mac. La escalera (1, 2, 4, 8 personas, 3 preguntas cada una, hasta 256 tokens) también es parte del criterio."),
        cmd(f"{V} criterio", L("p1 verificar"), "Que <code>CRITERIO.md</code> y <code>caso.env</code> digan lo mismo, y que las cargas de <code>entrada/</code> se midieran con él."),
        cmd("bash laptop/bajar.sh q4", L("p1 bajar"), "En tu Mac: ≈ 2.5 GB, una vez (si ya está y su sha256 coincide, no baja nada). Si lo tienes de la estación 5, cópialo a <code>modelos/</code>. Arriba, la salida de la prueba del kit, que usó el que ya estaba bajado."),
    ],
    verifica="<code>verificar.py criterio</code> en verde, y <code>modelos/Qwen3-4B-Q4_K_M.gguf</code> con 2,497,280,256 bytes y el sha256 de <code>caso.env</code>.",
    ojo="<code>CRITERIO.md</code> también dice lo que <b>no</b> mide: la calidad (la midió el examen de la estación 5), el calor de horas de uso (estación 7) y la fila de 30 alumnos a la vez (estación 8).",
))

G.append(dict(n=2, id="cupo", titulo="La cuenta: ¿cuántas caben?",
    objetivo="kv_por_token(), kv_vllm(), kv_llama(), cupo() y todo(): antes de cargar nada, cuánto KV cache deja cada motor y cuántas conversaciones caben en cada configuración → cupo.md.",
    conceptos=["kv-cache", "max-model-len", "util", "max-num-seqs", "slots", "preemption"],
    explica="Cada conversación activa guarda su <b>KV cache</b>: por cada token, dos vectores (K y V) por capa. En Qwen3-4B, 144 KiB por token; 4,096 tokens, 576 MiB. Eso es lo que se reparte entre las personas. "
            f"<b>vLLM</b> se presupuesta <code>--gpu-memory-utilization</code> de <b>toda</b> la tarjeta (0.90 → 5.40 GiB), resta su programa (≈ 1.5 GiB) y los pesos AWQ (2.48 GiB): quedan {TOK_V} tokens. Al arrancar revisa que quepa <b>una</b> conversación del contexto máximo (<code>--max-model-len</code>); sin escribirlo toma 40,960 tokens, 5.62 GiB, y no arranca: es <b>vllm-omision</b>, a propósito. "
            "Con 4,096 caben 2 conversaciones llenas. <code>--max-num-seqs</code> es cuántas deja pasar a la vez: <b>vllm-2</b> deja pasar las que caben (la segura, la misma cuenta de <code>elegir.py</code> de IA Privada); <b>vllm-8</b> deja pasar 8 y apuesta a que las conversaciones sean cortas. Si se llenara, vLLM saca de la GPU a la última que llegó (<b>preemption</b>) y la recalcula después. "
            f"<b>llama.cpp</b> no aparta una fracción: reserva lo que le pides. <code>-np</code> es cuántos <b>slots</b> (lugares) y <code>-c</code> el contexto <b>total</b>, repartido: <b>llama-2</b> va con <code>-np 2 -c 8192</code> (4,096 cada uno) y <b>llama-8</b> con <code>-np 8 -c 16384</code> (2,048 cada uno). Le quedan {TOK_L} tokens: los dos caben, y lo que reserva al arrancar ya no le falta a media carga.",
    codigo=[archivo("pipeline/cupo.py", "python", "El contrato va arriba; <code>cargar_elegir()</code>, <code>modelos_ia()</code>, <code>markdown()</code> y <code>main()</code> vienen hechos.")],
    comandos=[
        cmd("python3 pipeline/cupo.py", L("p2 cupo"), "En tu Mac, con tu ficha (o la MUESTRA del laboratorio)."),
        cmd("python3 pipeline/cupo.py --vram 4096", L("p2 cuatro"), f"¿Y con 4 GB? Solo imprime. Ningún vLLM arranca; llama.cpp tendría {TOK_L_4G} tokens: arrancaría con menos slots o menos contexto. Por eso <code>CRITERIO.md</code> dice que con 4 GB va llama.cpp directo."),
        cmd(f"{V} cupo", L("p2 verificar")),
    ],
    verifica=f"<code>verificar.py cupo</code> en verde: 144 KiB por token, vLLM con {TOK_V} tokens (= <code>elegir.py</code>) → 2 conversaciones, llama.cpp con {TOK_L}, vllm-omision sin arrancar y, en 4 GB, ningún vLLM.",
    ojo=f"vllm-omision no es un error de la cuenta: con <code>UTIL</code> de 1.0 le quedan {TOK_OMI} tokens, y pide 40,960. vLLM lo dice al arrancar con «the estimated maximum model length is …»: es lo primero que ves cuando no escribes <code>--max-model-len</code>.",
))

G.append(dict(n=3, id="carga", titulo="Una persona, y varias a la vez",
    objetivo="una(), preguntas_de() y cerrada(): una pregunta con stream que mide TTFT y TPOT sin tumbarse con un error, y N personas a la vez de verdad (carga cerrada).",
    conceptos=["carga-cerrada", "throughput"],
    explica="<code>una()</code> manda una pregunta del aula con <code>stream: true</code> y mide del lado del cliente: el <b>TTFT</b> desde el envío hasta el primer pedazo con texto (así incluye la fila) y el <b>TPOT</b> = (tiempo total − TTFT) ÷ (tokens − 1), con los tokens del <code>usage</code> que trae el último evento. Si el motor contesta un error (un HTTP 400, se acabó el tiempo), queda en la medida con su estado: <b>no tumba la carga</b>. "
            "<code>preguntas_de()</code> elige las preguntas de cada nivel con una semilla fija: las mismas para los dos motores. "
            "<code>cerrada()</code> hace la <b>carga cerrada</b>: N hilos, uno por persona; cada uno toma su siguiente pregunta en cuanto le contestan la anterior. Nunca hay más de N peticiones en el sistema, como un grupo que pregunta en clase. Si hay más personas que lugares, las de más esperan en la <b>fila</b> del motor, y su TTFT lo muestra. "
            "De cada nivel salen dos lecturas distintas: lo que vive cada persona (TTFT y TPOT) y lo que escribe la GPU entre todos (<b>throughput</b>, tokens/s del nivel). La segunda sube con la carga; la primera empeora.",
    codigo=[{"lang": "python", "path": "pipeline/carga.py", "code": funciones("pipeline/carga.py", ["una", "preguntas_de", "cerrada"]),
             "nota": "Solo estas tres; <code>leer_metricas</code> y <code>escalera</code>, en el paso 4. Viene de la carga de IA Privada 3 (<code>kits/ia-privada-vllm/</code>), con TPOT, errores que no tumban y personas cerradas."}],
    comandos=[
        cmd("python3 -c \"import json; p = json.load(open('mundo/preguntas.json')); print(len(p['preguntas']), 'preguntas · la primera:', p['preguntas'][0]['texto']); print('sistema:', p['sistema'][:120], '…')\"\nshasum -a 256 mundo/preguntas.json",
            L("p3 preguntas"), "El banco de preguntas y su sha256: el que revisa <code>mundo</code>."),
        cmd(f"{V} carga", L("p3 verificar"), "Contra un motor de mentiras con 2 slots y una fila, en tu Mac. Con las tres funciones de este paso, el check llega hasta <code>leer_metricas</code>: es lo esperado."),
    ],
    verifica="<code>verificar.py carga</code> pasa de <code>una</code>, el error 400, <code>preguntas_de</code> y <code>cerrada</code> (4 personas a la vez de verdad contra 2 slots) y se detiene en <code>leer_metricas</code>, el paso 4.",
    ojo="Si tus 4 «personas» salen una tras otra (el falso nunca ve más de 1 en vuelo), estás esperando cada hilo antes de lanzar el siguiente: eso es UNA persona. Los hilos se lanzan todos y luego se esperan todos.",
))

G.append(dict(n=4, id="escalera", titulo="La escalera, /metrics y el ensayo en tu Mac",
    objetivo="leer_metricas() y escalera(): sube 1, 2, 4 (y 8) personas, leyendo lo que dice el motor de sí mismo; y el ensayo de punta a punta con el GGUF de verdad en tu Mac.",
    conceptos=["metrics", "percentil"],
    explica="Los dos motores publican en <code>/metrics</code> texto en el formato de Prometheus: una línea por medida, como <code>vllm:num_requests_waiting{…} 2.0</code>. <code>leer_metricas()</code> suma las series de cada nombre y se salta comentarios y los pedazos de histogramas. "
            "Mientras cada nivel corre, un hilo del kit lee <code>/metrics</code> cada 0.25 s y guarda los picos: cuántas atendía el motor y cuántas <b>esperaban</b> (en vLLM, <code>num_requests_waiting</code>; en llama.cpp, <code>requests_deferred</code>), el KV usado y las <b>preemptions</b> (solo vLLM: llama.cpp v1.1.1 no publica su KV usado). Así, cuando un TTFT sale malo, sabes si fue la fila o la GPU. "
            "<code>escalera()</code> corre los niveles de <code>PERSONAS</code> en orden, con <code>cerrada()</code>, y guarda por nivel sus medidas, su duración y lo que dijo el motor. "
            f"Luego, el <b>ensayo</b>: <code>mac/ensayo.sh</code> sirve el mismo GGUF con llama-server en la GPU de tu Mac, con 4 slots de 2,048 (<code>-np 4 -c 8192</code>), y le manda tu escalera de 1, 2 y 4 personas. Tardó {ENS_S} s en una Mac con {MAC_CHIP} que estaba ocupada con otras cosas (carga del sistema ≈ {MAC_LOAD}: la captura lo anota en <code>### mac-ocupada</code>); en una Mac libre sale más rápido.",
    codigo=[{"lang": "python", "path": "pipeline/carga.py", "code": funciones("pipeline/carga.py", ["leer_metricas", "escalera"]),
             "nota": "<code>NOMBRES</code>, <code>Muestreo</code>, <code>servido()</code> y <code>main()</code> vienen hechos: main escribe <code>carga.json</code> con el criterio y su huella."},
            archivo("mac/ensayo.sh", "bash", "Viene en el kit; corre en tu Mac.", base=KIT)],
    comandos=[
        cmd(f"{V} carga", L("p4 verificar"), "Ahora sí, completo: la escalera de 1 y 4 contra el falso, y la fila vista en <code>/metrics</code>."),
        cmd("bash mac/ensayo.sh", L("p4 ensayo"), "En tu Mac (≈ 2 min). Real: el GGUF en Metal, tu carga, 21 preguntas."),
        cmd("cat corridas/mac-llama-4/captura.txt", L2("p4 captura"), f"Lo que dijo llama-server al arrancar: 4 slots de 2,048, sin KV unificado, y {MAC_KV} MiB de KV, la cuenta exacta."),
        cmd("python3 -c \"\nimport json; d = json.load(open('corridas/mac-llama-4/carga.json'))\nfor n in d['niveles']:\n    print(n['personas'], 'personas:', n['metricas'])\"", L("p4 metricas"),
            "Lo que vio el muestreo: en tu Mac, con 4 slots, nunca hubo fila. <code>kv_max</code> y <code>preemptions</code> son <code>None</code> en llama.cpp: no los publica."),
        cmd(f"{V} mac", L("p4 mac")),
    ],
    verifica="<code>verificar.py carga mac</code> en verde: la escalera contra el falso con la fila en <code>/metrics</code>, y en tu Mac 1, 2 y 4 personas sin errores, con <code>/metrics</code> leído y «n_slots = 4» en la captura.",
    ojo="Las cifras de tu Mac dependen de qué más esté corriendo: si la Mac está ocupada (un video, un render), el TPOT sube. Son de tu Mac: no digas que son de la laptop.",
))

G.append(dict(n=5, id="laptop", titulo="La laptop: los cinco motores bajo carga",
    objetivo="motor.sh con las cinco configuraciones, y mac/carga.sh para cada una: el motor ajustado en la laptop, tu escalera desde la Mac por el túnel, y la captura de vuelta en entrada/.",
    conceptos=["prefix-cache", "tunel"],
    explica="En la laptop solo corre <code>laptop/motor.sh</code>, lanzado desde tu Mac por SSH: arranca <b>un</b> contenedor a la vez, con las imágenes fijas de <code>caso.env</code>, publicado solo en <code>127.0.0.1:8000</code>. Mira las cinco líneas <code>case</code>: vLLM con su <code>AJUSTE</code> (<code>--max-model-len 4096 --gpu-memory-utilization 0.90</code>) más <code>--max-num-seqs</code> 2 u 8; llama.cpp con <code>-np</code> y <code>-c</code> = slots × contexto, <code>--metrics</code> para que publique sus números. "
            "A diferencia de la estación 5, aquí la <b>cache de prefijos</b> se queda como viene: las preguntas comparten el prompt de sistema y así se usaría el motor de verdad. "
            "<code>mac/carga.sh &lt;config&gt;</code> hace todo de punta a punta: mueve lo viejo de <code>entrada/&lt;config&gt;/</code> a <code>entrada/anteriores/</code>, arranca el motor, abre el <b>túnel</b> de SSH (8500 de tu Mac → 8000 de la laptop), corre tu <code>carga.py</code>, para el motor y trae la captura. "
            "Antes de empezar, cierra en Windows lo que use la GPU (juegos, videos): lo que ocupe Windows se lo quitas al KV cache. Y deja la laptop conectada: sin batería, un jalón del cable apaga todo.",
    codigo=[archivo("laptop/motor.sh", "bash", "Viene en el kit; corre en la laptop.", base=KIT), archivo("mac/carga.sh", "bash", "Viene en el kit; corre en tu Mac.", base=KIT)],
    comandos=[
        cmd("for f in laptop/*.sh mac/*.sh; do bash -n \"$f\" && echo \"$f: sintaxis ok\"; done\ngrep -n -- \"-p 127\\|^AJUSTE\\|vllm-2)\\|vllm-8)\\|llama-2)\\|llama-8)\\|--metrics\" laptop/motor.sh | cut -c1-170",
            L("p5 bash"), "En tu Mac: lo que sí se puede revisar sin la laptop."),
        laptop("m5 copiar", "ssh laptop-dojo 'mkdir -p ~/dojo/servir/modelos'\ntar -czf - caso.env laptop | ssh laptop-dojo 'tar -xzf - -C ~/dojo/servir'\nssh laptop-dojo 'cp ~/dojo/cuantizar/modelos/Qwen3-4B-Q4_K_M.gguf ~/dojo/servir/modelos/ 2>/dev/null || bash ~/dojo/servir/laptop/bajar.sh q4'\nssh laptop-dojo 'ls ~/dojo/servir ~/dojo/servir/laptop ~/dojo/servir/modelos'",
               "En tu Mac (manda a la laptop). Lo que deberías ver: <code>caso.env</code>, <code>laptop</code> (con <code>bajar.sh</code> y <code>motor.sh</code>) y <code>modelos/Qwen3-4B-Q4_K_M.gguf</code>. Si cambias <code>caso.env</code>, se copia otra vez."),
        laptop("m5 vllm-omision", "caffeinate -i bash mac/carga.sh vllm-omision",
               f"≈ 3 min. NO arranca, a propósito. Lo que deberías ver (según la cuenta de <code>cupo.py</code>, no medido): <code>estado=no-arranco</code> y, en la sección error, «To serve at least one request with the model's max seq len (40960), (5.62 GiB KV cache is needed …» con un máximo estimado cerca de {TOK_OMI} tokens."),
        laptop("m5 vllm-2", "caffeinate -i bash mac/carga.sh vllm-2",
               f"≈ 8 min (la primera vez en esta carpeta, más la imagen y el modelo si la estación 5 no los dejó). Lo que deberías ver: «GPU KV cache size: {TOK_V} tokens, Maximum concurrency for 4,096 tokens per request: 2.52x» (la cuenta de <code>cupo.py</code>), y las líneas de la escalera: 1 y 2 sin fila; con 4 y 8, la fila crece y el TTFT con ella."),
        laptop("m5 vllm-8", "caffeinate -i bash mac/carga.sh vllm-8",
               "≈ 6 min. Lo que deberías ver: el mismo KV cache que vllm-2 y la escalera completa; con preguntas cortas, sin preemptions (según la cuenta del precálculo «apuesta»: 8 piden ≈ 27 % del KV)."),
        laptop("m5 llama-2", "caffeinate -i bash mac/carga.sh llama-2",
               "≈ 6 min. Lo que deberías ver: «n_slots = 2, n_ctx_slot = 4096, kv_unified = 'false'» y «KV buffer size = 1152.00 MiB» (8,192 × 144 KiB, como en tu Mac); con 4 y 8, fila."),
        laptop("m5 llama-8", "caffeinate -i bash mac/carga.sh llama-8",
               "≈ 6 min. Lo que deberías ver: «n_slots = 8, n_ctx_slot = 2048» y «KV buffer size = 2304.00 MiB» (16,384 × 144 KiB); sin fila hasta 8."),
        cmd("python3 mundo/captura.py", L("p5 captura"), "En tu Mac: las capturas de <code>entrada/</code> en datos. Arriba, las de MUESTRA; con las tuyas, lo de tu laptop."),
        cmd(f"{V} scripts entrada", L("p5 verificar")),
    ],
    verifica="En <code>entrada/</code> de tu Mac, una carpeta por configuración con su <code>captura.txt</code> (las 5) y <code>carga.json</code> (las 4 que arrancan), y <code>verificar.py scripts entrada</code> en verde.",
    ojo="Si un motor no arranca, lee la sección <code>error</code> de su captura antes de cambiar nada: <code>python3 mundo/captura.py</code> te dice el diagnóstico. Si la Mac se duerme, el SSH se corta y la carga también: por eso <code>caffeinate -i</code>. Y si <code>carga.sh</code> dice que el 8500 está ocupado, quedó un túnel de antes: <code>pkill -f 'ssh -N'</code>.",
))

G.append(dict(n=6, id="informe", titulo="El informe y la decisión",
    objetivo="percentil(), resumir(), cumple(), atiende() y decidir(): cada nivel juzgado con el criterio, a cuántas personas atiende cada configuración, y el motor de la estación 8 → informe.md.",
    conceptos=["criterio"],
    explica="<code>percentil()</code> por <b>rango más cercano</b>: la medida número ⌈0.95 × n⌉ de la lista ordenada (con 12, la peor). <code>resumir()</code> deja por nivel: errores, TTFT p50 y p95, TPOT p95, la velocidad por persona, lo que escribió la GPU entre todos y el pico de la fila. Los percentiles, solo de las preguntas que salieron bien; los errores se cuentan aparte. "
            "<code>cumple()</code> dice por qué un nivel no pasa (o nada si pasa). <code>atiende()</code> sube la escalera y se detiene en el <b>primer</b> nivel que falla: si con 4 falla y con 8 «pasa», atiende a 2. "
            "<code>decidir()</code> sigue <code>CRITERIO.md</code>: fuera las que no arrancaron y las que se midieron con otro criterio (otra huella); gana la que atiende a más; si empatan, la de menor TTFT p95 en ese nivel; si la diferencia es menor a <code>DESEMPATE_MS</code>, llama.cpp. "
            f"Con las MUESTRAS, gana <b>{DECIDE}</b> (TTFT p95 {M_L8_8} ms con 8, contra {M_V8_8} ms de vllm-8); con las tuyas, lo que diga tu laptop. Si una configuración pasa los 8, el informe lo dice: es el tope de la escalera, puede que aguante más.",
    codigo=[archivo("pipeline/informe.py", "python", "El contrato va arriba; <code>fila()</code>, <code>markdown()</code> y <code>main()</code> vienen hechos.")],
    comandos=[
        cmd("python3 pipeline/cupo.py && python3 pipeline/informe.py", L2("p6 cupo") + "\n\n" + L2("p6 informe"), "Con las MUESTRAS de la laptop (lo dice la primera línea) y tu ensayo de la Mac (la última sección, real)."),
        cmd("python3 pipeline/cupo.py && python3 pipeline/informe.py", de_laptop("m6 informe"), "En tu Mac, con las cinco capturas y cuatro cargas de tu laptop en <code>entrada/</code>.", donde="propia"),
        cmd(V, de_laptop("m6 verificar"), "En tu Mac, con todo lo tuyo: los 9 checks, y <code>listo</code> diciendo «tu laptop».", donde="propia"),
        cmd(V, L("final verificar"), "Con las MUESTRAS en entrada/ y tu ensayo: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> en verde: <code>listo</code> dice de dónde salió el informe (tu laptop o MUESTRAS), qué configuración usa la estación 8 y a cuántas personas atiende.",
    ojo="Si traes otra carga o vuelves a medir, se rehace en orden: <code>cupo.py</code> (si cambió la ficha o <code>caso.env</code>) e <code>informe.py</code>. Lo viejo no se borra: va a <code>entrada/anteriores/</code>. Y el criterio no se mueve para que gane otro.",
))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus cargas y capturas (<code>entrada/</code>), tu ensayo (<code>corridas/</code>), el GGUF, <code>caso.env</code>, <code>CRITERIO.md</code> y los scripts no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu laptop, de tu Mac o de una muestra, y dicho cuál: una muestra no es tu laptop, y tu Mac no es la laptop.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: las preguntas y elegir.py intactos, las muestras, las 5 configuraciones y caso.env sano.", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts sanos: el motor solo en 127.0.0.1, vLLM con contexto, memoria y tope de conversaciones, llama.cpp con -c = slots × contexto, sin razonamiento y con /metrics.", "check": "scripts"},
        {"n": 3, "objetivo": "La ficha, las 5 capturas y las 4 cargas en entrada/, de la misma tarjeta, cada una en la carpeta de su configuración y con la escalera completa.", "check": "entrada"},
        {"n": 4, "objetivo": "La cuenta del cupo: KV por token, lo que deja cada motor, cada configuración (segura o apuesta) y lo mismo que elegir.py.", "check": "cupo", "pista": "¿Qué pide vLLM para arrancar: todas las conversaciones o una?"},
        {"n": 5, "objetivo": "La carga: una pregunta medida (TTFT y TPOT) sin tumbarse con un error, N personas a la vez de verdad, /metrics y la escalera.", "check": "carga", "pista": "¿Cuántas peticiones ve el motor en vuelo si esperas cada hilo antes de lanzar el siguiente?"},
        {"n": 6, "objetivo": "El informe: el p95 por rango, el resumen de un nivel con errores, el criterio, atiende y la decisión.", "check": "informe", "pista": "Si con 4 falla y con 8 pasa, ¿a cuántos atiende?"},
        {"n": 7, "objetivo": "El criterio: CRITERIO.md y caso.env dicen lo mismo, y cada carga se midió con él.", "check": "criterio"},
        {"n": 8, "objetivo": "El ensayo en tu Mac con el GGUF de verdad → corridas/mac-llama-4/.", "check": "mac"},
        {"n": 9, "objetivo": "El cupo de tu ficha, el informe de lo que hay hoy en entrada/ y la decisión del motor.", "check": "listo"},
    ],
}

# ---------------------------------------------------------------- fallas
def historia(falla_: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla_} romper") + "\n")


def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, arreglo, confirma=None):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(confirma_code, confirma if confirma is not None else F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check):
    return num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} sintoma"))


e["fallas"] = [
    falla("sin-max-len", "max-model-len", "scripts",
          f"En la laptop, vllm-2 y vllm-8 se niegan a arrancar, igual que vllm-omision; llama.cpp corre. <code>verificar.py scripts</code> dice: {sint('sin-max-len', 'scripts')}",
          ["la imagen de vLLM cambió", "vLLM toma el contexto del modelo, 40,960 tokens, y una conversación así no cabe", "Windows ocupa más memoria"],
          "grep -n \"^AJUSTE\" laptop/motor.sh\npython3 -c \"print(f'sin --max-model-len: 40,960 × 144 KiB = {40960 * 147456 / 2**30:.2f} GiB de KV para UNA conversación; quedan 1.42')\"",
          "<code>AJUSTE=(--max-model-len \"$CONTEXTO\" --gpu-memory-utilization \"$UTIL\")</code> en <code>laptop/motor.sh</code>, y copiar <code>laptop/</code> a la laptop. Sin <code>--max-model-len</code>, vLLM toma el contexto del modelo y revisa antes de servir que UNA conversación así quepa: 5.62 GiB contra ≈ 1.42. En una tarjeta chica, el contexto máximo es una decisión tuya, no del modelo."),
    falla("seqs-de-mas", "max-num-seqs", "cupo",
          f"Nada truena en la laptop, pero vllm-2 ya no es la segura. <code>verificar.py cupo</code> dice: {sint('seqs-de-mas', 'cupo')}",
          ["la cuenta del KV cache está mal", "la configuración segura deja pasar más de las que caben llenas", "elegir.py cambió"],
          "grep -n \"^SEQS_\" caso.env\npython3 pipeline/cupo.py | grep \"^| vllm-2\"",
          f"<code>SEQS_SEGURO=2</code> en <code>caso.env</code> (y copiarlo a la laptop), y <code>cupo.py</code> e <code>informe.py</code>. En el KV cache de vLLM caben {TOK_V} ÷ 4,096 = 2 conversaciones llenas: la misma cuenta de <code>elegir.py</code>. Con 8, vllm-2 se vuelve otra apuesta, y para eso ya existe vllm-8, que se mide aparte y se llama así."),
    falla("llama-ctx-total", "slots", "scripts",
          f"llama-8 arranca, pero con 8 personas las respuestas se cortan o fallan. <code>verificar.py scripts</code> dice: {sint('llama-ctx-total', 'scripts')}",
          ["llama.cpp no aguanta 8 a la vez", "-c es el contexto total y se reparte: a cada slot le tocan 256 tokens", "el GGUF está dañado"],
          "grep -n \"llama-[28])\" laptop/motor.sh | cut -c1-170",
          "<code>-c $(( SEGURO * SLOT_SEGURO ))</code> y <code>-c $(( APUESTA * SLOT_APUESTA ))</code> otra vez, y copiar <code>laptop/</code>. En llama-server, <code>-c</code> es el contexto de TODO el KV cache, y con <code>-np N</code> cada slot recibe <code>-c ÷ N</code> (lo dice el log: «n_ctx_slot = …»). Con <code>-c 2048 -np 8</code>, 256 por persona: ni la pregunta más una respuesta de 256 caben."),
    falla("criterio-despues", "criterio", "criterio",
          f"<code>informe.md</code> se ve mejor para vLLM que ayer, sin medir nada nuevo. <code>verificar.py criterio</code> dice: {sint('criterio-despues', 'criterio')}",
          ["vLLM mejoró solo", "alguien movió la raya del TTFT después de ver los números", "el informe tiene un error"],
          "grep -n \"^TTFT_P95_MS\" caso.env\ngrep -n \"TTFT_P95_MS\" CRITERIO.md | cut -c1-140\ngrep -h \"criterio_sha256\" entrada/*/carga.json | sort | uniq -c",
          "<code>TTFT_P95_MS=3000</code>, lo que dice <code>CRITERIO.md</code>, y <code>informe.py</code>. Las cargas guardan la huella del criterio con el que se midieron: mover la raya después las deja fuera de la decisión. Si de verdad 3 s no sirve para tu aula, se reescribe <code>CRITERIO.md</code> con su fecha y su por qué, y se mide todo otra vez."),
    falla("carga-mezclada", "carga-cerrada", "entrada",
          f"<code>informe.md</code> dice que la configuración segura de vLLM atiende a 8. <code>verificar.py entrada</code> dice: {sint('carga-mezclada', 'entrada')}",
          ["con prefijos cacheados, vllm-2 rinde más", "la carga de vllm-2 es de otra configuración", "el muestreo de /metrics se equivocó"],
          "grep -H '\"config\"' entrada/*/carga.json\nls entrada/anteriores/",
          "La buena está en <code>entrada/anteriores/</code>: de vuelta a <code>entrada/vllm-2/carga.json</code> y <code>python3 pipeline/informe.py</code>. Cada carga dice de qué configuración es (su campo <code>config</code>); antes de comparar, se revisa. vllm-2 deja pasar 2: con 4 personas, las otras 2 esperan una respuesta completa, y su TTFT no puede pasar el criterio."),
    falla("puerto-abierto", "tunel", "scripts",
          f"Todo mide igual; nada truena. <code>verificar.py scripts</code> dice: {sint('puerto-abierto', 'scripts')}",
          ["no pasa nada: la casa es privada", "el motor quedó abierto a toda la red, sin llave", "el túnel ya no hace falta"],
          "grep -n -- \"-p [0-9]\" laptop/motor.sh",
          "<code>-p 127.0.0.1:8000:8000</code> otra vez en el <code>docker run</code> de <code>motor.sh</code>, y copiar <code>laptop/</code> a la laptop. Sin IP, Docker publica en todas las interfaces y abre su propio hueco por encima del firewall; con el networking en espejo de WSL2, eso es tu Wi-Fi. El túnel no estorba a la carga: décimas de milisegundo contra cientos de TTFT. Servirlo a la casa de verdad, con gateway y llaves, es la estación 8."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Un criterio escrito antes de medir, con p95 y cero errores, y una huella que delata si alguien lo movió.",
    "La cuenta de cuántas conversaciones caben en el KV cache de cada motor, la misma de elegir.py de IA Privada, y la diferencia entre la configuración segura y la apuesta.",
    "Un generador de carga cerrada que mide TTFT y TPOT del lado del cliente, aguanta errores y lee /metrics de vLLM y de llama.cpp mientras carga.",
    "La misma escalera de personas contra dos motores ajustados a tu tarjeta, y a cuántas personas atiende cada uno de verdad.",
    "El motor de la estación 8, elegido por una regla y no por gusto.",
]

e["repaso"] = {
    "memo": f"<b>Servir a varias en 6 GB, en una servilleta.</b> El KV cache se reparte: 144 KiB por token en Qwen3-4B; 4,096 tokens = 576 MiB. vLLM: 0.90 × 6 GiB − 1.5 − 2.48 = 1.42 GiB → {TOK_V} tokens → 2 conversaciones llenas (<code>--max-num-seqs 2</code>, la de <code>elegir.py</code>); con 8 apuesta a que sean cortas, y si no caben, preemption. "
            f"Sin <code>--max-model-len</code> pide 40,960 tokens (5.62 GiB) y no arranca. llama.cpp reserva lo que pides: <code>-c</code> es el total y se reparte entre <code>-np</code> slots. "
            "Carga cerrada: N personas, cada una pregunta otra vez cuando le contestan. TTFT desde el envío (incluye la fila); TPOT = (total − TTFT) ÷ (tokens − 1). p95 por rango: con 12 medidas, la peor. "
            "Atiende a N si N y todos los de abajo pasan. El criterio, antes de medir; gana quien atiende a más, luego el menor TTFT p95, y en empate cerrado, llama.cpp.",
    "trampa": "Lo que parece cierto y no lo es: que más a la vez siempre atiende a más, que el contexto de omisión del modelo es el que conviene, que -c de llama.cpp es por persona, que el throughput del motor dice lo que vive cada persona, que el promedio basta, y que se vale ajustar el criterio después de ver quién gana.",
    "entrevista": [
        {"q": "Tienes un modelo de 4B en 4 bits en una GPU de 6 GB. ¿A cuántas personas a la vez puedes servir?", "a": "Resto a la memoria que se presupuesta el motor los pesos y su programa; lo que queda es KV cache. Lo divido entre el KV por token (2 × capas × cabezas de KV × dim × 2 bytes) y luego entre el contexto por conversación. Eso da cuántas caben llenas; con conversaciones cortas puedo dejar pasar más (apuesta) y vigilar preemptions. Y lo confirmo con una carga, contra un criterio de latencia."},
        {"q": "¿Qué mides en una prueba de carga de un LLM, y por qué percentiles?", "a": "TTFT desde el envío (incluye la fila) y TPOT, del lado del cliente, por nivel de concurrencia, más errores y el throughput total. Percentiles (p95, p99) porque el promedio esconde a quien esperó de más; con pocas medidas, el p95 es casi el peor caso. Y leo las métricas del motor (fila, KV, preemptions) para saber si el problema es la fila o la GPU."},
        {"q": "vLLM contra llama.cpp para servir a un grupo pequeño en una GPU de consumo: ¿cómo decides?", "a": "Con una carga igual para los dos y un criterio escrito antes. vLLM tiene batching continuo con KV paginado y preemption; llama.cpp reserva slots fijos y no se queda sin memoria a media carga, con una imagen mucho más chica. Gana el que atiende a más personas dentro del criterio; en empate, el más simple de operar."},
        {"q": "¿Qué pasa en vLLM cuando se acaba el KV cache a media carga?", "a": "El scheduler saca de la GPU a la petición de menor prioridad (en FCFS, la última que llegó), libera sus bloques y la regresa a la fila; después la recalcula desde su prompt. No falla, pero esa persona espera de más; se ve en num_preemptions_total. Se evita con un max-num-seqs que quepa, o con contexto más corto."},
        {"q": "¿Por qué escribir el criterio de aceptación antes de medir?", "a": "Porque si se elige después, el criterio termina eligiendo al ganador que ya querías (mover la raya hasta donde cayó tu favorito). Escrito antes, con sus cifras versionadas y una huella en cada resultado, la medición decide y cualquiera puede revisar que nadie lo movió."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/gpu-casa-servir/CLAUDE.md",
    "guiado": "content/estaciones/gpu-casa-servir/prompts/guiado.md",
    "solo": "content/estaciones/gpu-casa-servir/prompts/solo.md",
    "romper_ayuda": "content/estaciones/gpu-casa-servir/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/gpu-casa-servir/prompts/romper-solo.md",
}

(APP / "content/estaciones/gpu-casa-servir.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
