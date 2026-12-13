"""Arma content/estaciones/gpu-casa-cuantizar.json con las salidas reales de probar.sh y probar-fallas.sh.

    GGUF_DIR=/ruta/modelos bash probar.sh /ruta/a5 && bash probar-fallas.sh /ruta/a5   # deja /ruta/a5.log y /ruta/a5-fallas.log
    python3 contenido.py /ruta/a5                                                     # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num(). Lo que
solo pasa en la laptop (motor.sh, bench.sh y bajar.sh por SSH, los contenedores con la GPU) va con «donde: propia» y su
salida sale de corridas/laptop.log, o queda null hasta que el dueño corra la hoja de la fase A5
(docs/plan-dojo-gpu-casa-y-borde.md). Lo que sale de una muestra se dice muestra.
"""
import ast
import getpass
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "gpu-casa-cuantizar"
APP = SOL.parent.parent
RUTA = str(CARPETA)
FALLAS_IDS = "bf16|util-uno|max-len-17b|con-thinking|captura-otra|puerto-abierto"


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
assert (CASO["VLLM_IMAGEN"], CASO["UTIL"], CASO["VLLM_DTYPE"], CASO["CONTEXTO"], CASO["CONTEXTO_17B"]) == ("vllm/vllm-openai:v0.35.0", "0.90", "half", "4096", "1024"), CASO
CAT = json.loads((KIT / "mundo" / "catalogo.json").read_text())

# ---------------------------------------------------------------- las cifras, de los logs
PYV = L("p0 python")
PESOS = L("pc pesos")
HF4, HFAWQ, HFQ4, HF17 = (num(rf"{k}\s.*?Hugging Face:\s+([\d.]+) GB", PESOS) for k in ("qwen3-4b ", "qwen3-4b-awq", "qwen3-4b-q4", "qwen3-1.7b"))
KV = L("pc kv")
KV4_MIB = num(r"Qwen3-4B .*?4,096 tokens = ([\d,]+) MiB", KV)
CABE = L("p2 cabe")
LIBRE, VLLM_GIB = num(r"libres ([\d.]+) GiB", CABE), num(r"UTIL × VRAM = ([\d.]+) GiB", CABE)
TOK_AWQ, TOK_Q4, TOK_17 = (num(rf"\| {c} \|.*?\(([\d,]+) tokens\)", CABE) for c in ("awq-vllm", "q4-llama", "fp16-17b-vllm"))
KV17_QUEDA = num(r"\| fp16-17b-vllm \|.*?\| ([\d,]+) MiB \([\d,]+ tokens\)", CABE)
TOPE_AWQ, TOPE_Q4, TOPE_17 = (num(rf"\| {c} \|.*?\| (\d+) tokens/s \|", CABE) for c in ("awq-vllm", "q4-llama", "fp16-17b-vllm"))
DEJA_4B = num(r"fp16-4b-vllm\*\*: los pesos \(([\d.]+) GiB\) no caben ni solos en los ([\d.]+) GiB", CABE, 2)
CUATRO = L("p2 cuatro")
TOK_Q4_4G = num(r"\*\*q4-llama\*\*: cabe: ([\d,]+) tokens", CUATRO)
TIEMPOS = L("pc tiempos")
ENS = L("p4 ensayo")
MAC_ESC_C, MAC_LEE_L, MAC_TTFT_L, MAC_ESC_L = (num(r"corto\s+TTFT\s+[\d,]+ ms · leer\s+\d+ tokens/s · escribir\s+([\d.]+)", ENS),
                                               num(r"largo\s+TTFT\s+[\d,]+ ms · leer\s+(\d+)", ENS), num(r"largo\s+TTFT\s+([\d,]+) ms", ENS),
                                               num(r"largo\s+TTFT.*?escribir\s+([\d.]+)", ENS))
MAC_EXAMEN = num(r"examen (\d+/\d+ y \d+/\d+)", ENS)
MAC_CAP = L2("p4 captura")
MAC_KV = num(r"KV buffer size =\s+([\d.]+) MiB", MAC_CAP)
MAC_PESOS = num(r"MTL0_Mapped model buffer size =\s+([\d.]+) MiB", MAC_CAP)
MAC_CPU = num(r"CPU_Mapped model buffer size =\s+([\d.]+) MiB", MAC_CAP)
BENCH_MAC = L2("p4 bench")
MB_TG, MB_PP = num(r"\|\s+0 \|\s+tg128 \|\s+([\d.]+)", BENCH_MAC), num(r"\|\s+0 \|\s+pp512 \|\s+([\d.]+)", BENCH_MAC)
MAC_CHIP = num(r"### dispositivo\n(.*?)\n", BENCH_MAC)
CAPT = L("p5 captura")
M_AWQ_MOTOR = num(r"awq-vllm: listo.*?el motor tomó ([\d,]+) MiB", CAPT)
TABLA = L2("p7 tabla")
DECIDE = num(r"## La decisión\n\n\*\*(.*?)\*\*", TABLA)
M_ESC_AWQ, M_ESC_Q4, M_ESC_17 = (num(rf"\| {c} \|(?:[^|]*\|){{5}} ([\d.]+) tokens/s", TABLA) for c in ("awq-vllm", "q4-llama", "fp16-17b-vllm"))
M_PCT_AWQ = num(r"\| awq-vllm \|(?:[^|]*\|){6} (\d+) %", TABLA)
assert DECIDE == "q4-llama", DECIDE
PUB = {f["gpu"]: f for f in CAT["publicado"]["filas"]}

e = {
    "id": "cuantizar", "patron": "llm", "rama": "gpu-casa", "etapa": "modelo", "num": 5,
    "titulo": "El LLM que sí cabe", "nav": "El LLM que sí cabe",
    "pregunta": "¿Qué LLM cabe de verdad en una GPU de laptop de 6 GB? El 4B que no cabe en 16 bits, cuantizado a 4 bits con dos motores (AWQ en vLLM y GGUF en llama.cpp), "
                "contra un modelo más chico sin cuantizar: cuánta memoria toma cada uno, qué tan rápido lee y escribe para una persona, y qué tan bien contesta.",
    "version": "2026-12-12",
}

e["mapa"] = {
    "resumen": "La laptop ya entrena (estación 4). Ahora tiene que <b>contestar</b>: un LLM que un grupo de estudiantes pueda usar sin pagar una API. El candidato es <b>Qwen3-4B</b>, y no cabe: en 16 bits pesa 8 GB y la tarjeta tiene 6. "
               "La salida es <b>cuantizarlo</b>: guardar cada peso en 4 bits en vez de 16. Hay dos formas populares, y cada una va con su <b>motor</b> (el programa que carga el modelo y contesta): <b>AWQ</b> con <b>vLLM</b>, y <b>GGUF</b> con <b>llama.cpp</b>. "
               "Contra ellas, la otra salida: un modelo más chico sin cuantizar, <b>Qwen3-1.7B</b> en FP16. De cada uno mides, para <b>una</b> persona, cuánta memoria toma, cuánto <b>KV cache</b> (la memoria de la conversación) le queda, qué tan rápido lee y escribe, y qué tan bien contesta el examen de IA Privada 2. "
               "Primero la cuenta en papel (<code>cabe.py</code>), luego un ensayo de verdad en tu Mac, y al final la laptop. Mientras no traigas lo de tu laptop, el kit trae <b>muestras</b> con la forma exacta de las capturas reales: no son de ninguna laptop. Cada término se explica en el paso donde se usa.",
    "entra": [
        "la laptop como quedó en la estación 2 (Docker Engine en WSL con el NVIDIA Container Toolkit, y tu Mac entrando con <code>ssh laptop-dojo</code>)",
        "la ficha de la estación 1 (<code>equipo.json</code>): el nombre de tu GPU, su VRAM y su compute capability",
        "el examen y los prompts de la estación 2 de IA Privada, que el kit trae tal cual (no se rehacen)",
        "tu Mac, con Python 3.11 o más nuevo, <code>llama.cpp</code> de Homebrew y ≈ 7 GB libres (los dos GGUF)",
    ],
    "sale": [
        "<code>pipeline/cabe.py</code> → <code>prediccion.md</code>: qué cabe en tu tarjeta antes de bajar nada (pesos, KV cache, el tope de velocidad)",
        "<code>pipeline/cliente.py</code> → <code>entrada/&lt;config&gt;/velocidad.json</code> y <code>examen.json</code>: lo que vive una persona con cada configuración",
        "<code>pipeline/captura.py</code>: lo que dijo cada motor al arrancar en la laptop (memoria, KV cache, backend) y, si no arrancó, por qué",
        "<code>pipeline/tabla.py</code> → <code>tabla.md</code>: todo lado a lado, la decisión, y tu tarjeta en la tabla pública de <code>llama-bench</code>",
    ],
    "escala": [
        {"que": "El modelo", "ref": f"Qwen3-4B: {HF4} GB en 16 bits (no cabe); en 4 bits, AWQ ({HFAWQ} GB) o GGUF Q4_K_M ({HFQ4} GB)",
         "taller": f"igual en la laptop; en tu Mac, el mismo GGUF Q4_K_M. Y contra ellos, Qwen3-1.7B en FP16 ({HF17} GB)"},
        {"que": "Los motores", "ref": "vLLM 0.35.0 (el de producción de IA Privada) y llama.cpp v1.1.1, cada uno en su contenedor con la GPU",
         "taller": "igual en la laptop; en tu Mac, llama-server de Homebrew en Metal (la GPU de Apple)"},
        {"que": "La carga", "ref": "un grupo de estudiantes a la vez", "taller": "una persona (<code>--max-num-seqs 1</code>): varias a la vez es la estación 6"},
        {"que": "La calidad", "ref": "el examen de IA Privada 2: 12 preguntas sobre fragmentos de contratos, 2 vueltas", "taller": "igual, sin rehacerlo: el kit trae el archivo con su sha256"},
        {"que": "La GPU", "ref": "la RTX 2060 de 6 GB del laboratorio (Turing, compute capability 7.5, 336 GB/s)",
         "taller": f"la tuya. En tu Mac, su GPU ({MAC_CHIP}) para el ensayo; las capturas de la laptop, MUESTRAS hasta que traigas las tuyas"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Las cuentas de servilleta antes de bajar un solo modelo: cuánto pesa cada uno, cuánta memoria pide la conversación, qué deja cada motor y qué tan rápido podría escribir, como mucho. "
             "Cada una con la referencia y con lo de tu Mac (o con las muestras del kit, hasta que traigas lo de tu laptop).",
    "cuentas": [
        {"id": "pesos", "pregunta": "¿Cuánto pesa cada modelo, y por qué el de 4 bits no pesa exactamente la cuarta parte?",
         "formula": "bytes ≈ parámetros × bits por peso ÷ 8; los bytes de verdad son los de Hugging Face",
         "ref": {"cuenta": "Qwen3-4B en 16 bits: 4.0 mil millones × 16 ÷ 8", "valor": f"8.0 GB; Hugging Face dice {HF4} GB: no cabe en 6"},
         "taller": {"cuenta": "los dos de 4 bits", "valor": f"la cuenta da 2.0 GB; de verdad, AWQ {HFAWQ} GB y GGUF {HFQ4} GB"},
         "decide": "Los de 4 bits pesan más que la cuarta parte: el embedding se queda en 16 bits en AWQ, cada grupo de pesos guarda su escala, y Q4_K_M mete algunas capas en 6 bits. Con ≈ 2.5 GB, cabe y sobra memoria para la conversación.",
         "conceptos": ["cuantizar", "awq", "gguf"],
         "comprueba": cmd(PY("pc pesos"), PESOS, "En tu Mac, con los bytes de <code>mundo/catalogo.json</code> (de la API de Hugging Face, en un commit fijo).")},
        {"id": "kv", "pregunta": "¿Cuánta memoria pide una conversación de 4,096 tokens?",
         "formula": "KV por token = 2 (K y V) × capas × cabezas de KV × dimensión de cabeza × 2 bytes (FP16); por conversación, × tokens",
         "ref": {"cuenta": "Qwen3-4B: 2 × 36 × 8 × 128 × 2 bytes = 144 KiB por token", "valor": f"4,096 tokens = {KV4_MIB} MiB, sea AWQ o GGUF: el KV cache no se cuantiza aquí"},
         "taller": {"cuenta": "el ensayo de tu Mac, que lo reporta", "valor": f"«KV buffer size = {MAC_KV} MiB» para 4,096 tokens: la cuenta, exacta"},
         "decide": "La conversación pesa lo mismo con el modelo en 4 o en 16 bits. Lo que la cuantización libera se va a esto: más contexto o más personas.",
         "conceptos": ["kv-cache"],
         "comprueba": cmd(PY("pc kv"), KV, "En tu Mac."), "confirma": "Paso 4: el log del ensayo de tu Mac."},
        {"id": "presupuesto", "pregunta": "¿Qué le queda a cada motor en la RTX 2060?",
         "formula": "vLLM: VRAM × UTIL − su programa − pesos = KV cache. llama.cpp: VRAM − Windows − su programa − pesos (reserva solo lo que pide)",
         "ref": {"cuenta": f"6 GiB × 0.90 = {VLLM_GIB} GiB para vLLM; libres {LIBRE} GiB (Windows ≈ 300 MiB)", "valor": f"AWQ: {TOK_AWQ} tokens de KV; GGUF: {TOK_Q4}; el 1.7B en FP16: {TOK_17}; el 4B en FP16: no cabe"},
         "taller": {"cuenta": "IA Privada 7, con el mismo 4B en AWQ en una RTX 2060", "valor": "10,318 tokens: la misma cuenta"},
         "decide": f"El 1.7B en FP16 deja <b>menos</b> conversación que el 4B en 4 bits: ≈ {TOK_17} tokens, ni el prompt largo del examen (2,930). Por eso su contexto va en 1,024.",
         "conceptos": ["util", "contexto"], "confirma": "Paso 2: <code>python3 pipeline/cabe.py</code>; y paso 6: lo que dice vLLM al arrancar en tu laptop."},
        {"id": "tope", "pregunta": "¿Qué tan rápido podría escribir, como mucho?",
         "formula": "tokens/s ≤ ancho de banda de la memoria ÷ bytes de los pesos: para cada token nuevo se leen todos los pesos una vez",
         "ref": {"cuenta": "la RTX 2060 de laptop: 336 GB/s ÷ 2.67 GB (AWQ)", "valor": f"≈ {TOPE_AWQ} tokens/s; GGUF ≈ {TOPE_Q4}; el 1.7B en FP16 ≈ {TOPE_17}"},
         "taller": {"cuenta": "las muestras del kit (inventadas, a propósito, entre la RTX 2060 SUPER y la GTX 1660 Ti)", "valor": f"AWQ {M_ESC_AWQ} tokens/s = {M_PCT_AWQ} % del tope"},
         "decide": "Escribir está limitado por la memoria, no por las cuentas: un modelo con menos bytes escribe más rápido. Llegar al 40–80 % del tope es lo normal; el resto se va en el KV cache, el motor y la sincronización.",
         "conceptos": ["ancho-banda"], "confirma": "Paso 7: la columna «% del tope» de <code>tabla.md</code>."},
        {"id": "tiempos", "pregunta": "¿Cuánto espera una persona?",
         "formula": "TTFT ≈ tokens del prompt ÷ velocidad al leer; la respuesta ≈ TTFT + tokens de respuesta ÷ velocidad al escribir",
         "ref": {"cuenta": "el prompt largo de IA Privada 2: 2,930 tokens, 128 de respuesta", "valor": "en una GPU que lee a 1,000 tokens/s y escribe a 50: ≈ 2.9 s para la primera palabra, ≈ 5.5 s en total"},
         "taller": {"cuenta": "un ensayo en una Mac con M4 (223 y 279 tokens/s al leer; 36.3 y 31.4 al escribir)", "valor": "corto: 0.3 s y 3.8 s; largo: 10.5 s y 14.5 s"},
         "decide": "Con prompts largos (un contrato entero), manda la velocidad al <b>leer</b>; con respuestas largas, la de escribir. Se miden por separado.",
         "conceptos": ["ttft"],
         "comprueba": cmd(PY("pc tiempos"), TIEMPOS, "En tu Mac, con las cifras de un ensayo en una M4 (las tuyas salen en el paso 4)."), "confirma": "Paso 4: tu ensayo."},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("motor", "Motor de inferencia", "inference engine, inference server",
      "El programa que carga el modelo en la GPU y contesta peticiones: aquí vLLM y llama.cpp (llama-server). Los dos hablan la misma API, la de OpenAI.",
      "Como dos cocinas distintas que reciben la misma comanda: el platillo (el modelo) es el mismo, la forma de cocinarlo no.",
      "Cada motor carga su propio formato (AWQ en vLLM, GGUF en llama.cpp), reserva memoria a su manera y escribe a su velocidad. El cliente es uno solo.",
      "Creer que el modelo decide la velocidad. El mismo modelo en dos motores puede escribir a velocidades muy distintas."),
    c("cuantizar", "Cuantizar", "quantization, weight-only quantization",
      "Guardar cada peso con menos bits (4 en vez de 16) y una escala por grupo para recuperar su valor aproximado al usarlo. El modelo ocupa ≈ 4 veces menos.",
      "Como guardar una foto en JPEG: pesa mucho menos y casi no se nota, salvo en los detalles finos.",
      "Es lo que mete un 4B en 6 GB. Las cuentas se siguen haciendo en FP16: solo los pesos guardados son de 4 bits.",
      "Creer que «4 bits» es gratis: se pierde algo de calidad. Por eso se mide con el examen, no se supone."),
    c("awq", "AWQ", "Activation-aware Weight Quantization",
      "Cuantización a 4 bits que mira qué pesos multiplican a las activaciones más grandes y los protege con una escala antes de redondear. Grupos de 128 pesos.",
      "Como empacar una mudanza: lo frágil (los pesos importantes) va con más cuidado; lo demás, apretado.",
      "Qwen publica su 4B en AWQ. vLLM lo corre en Turing con el kernel Marlin, que pide compute capability 7.5 o más: la RTX 2060 entra justo.",
      "Creer que AWQ cuantiza todo: el embedding y la última capa se quedan en 16 bits."),
    c("gguf", "GGUF y Q4_K_M", "GGUF file format, k-quants",
      "GGUF es el formato de llama.cpp: un solo archivo con pesos, tokenizer y metadatos. Q4_K_M: casi todo en 4 bits por bloques, algunas capas en 6.",
      "Como un libro con su índice y su diccionario pegados: no necesitas nada más para leerlo.",
      "Un GGUF corre igual en la GPU de tu Mac (Metal) y en la de la laptop (CUDA): por eso se ensaya en tu Mac.",
      "Creer que Q4_K_M es «4 bits exactos»: promedia más (≈ 5 bits por peso en este modelo) porque mezcla tipos."),
    c("kv-cache", "KV cache", "key-value cache",
      "Lo que el modelo guarda de cada token ya leído (sus K y V en cada capa) para no recalcularlo. Crece con cada token de la conversación.",
      "Como las notas que tomas al leer un contrato: para la siguiente pregunta no lo relees, consultas las notas.",
      "Es la segunda cuenta de memoria después de los pesos: 144 KiB por token en el 4B. Decide cuánto contexto y cuántas personas caben.",
      "Creer que cuantizar el modelo achica el KV cache: aquí sigue en FP16."),
    c("util", "gpu-memory-utilization", "--gpu-memory-utilization",
      "La parte de TODA la VRAM que vLLM se presupuesta: pesos + su programa + KV cache. Con 0.90 en 6 GiB, se da 5.4 GiB.",
      "Como apartar de golpe el 90 % del refri para tu comida de la semana: lo que sobre de tus platos es para sobras (el KV cache).",
      "vLLM no reserva lo que pide la conversación: se queda con todo su presupuesto y lo que no son pesos lo vuelve KV cache. En una laptop, Windows comparte esa tarjeta.",
      "Ponerla en 1.0 «para tener más», o no escribirla (en vLLM 0.35 ya vale 1.0 si no la escribes): o vLLM no arranca, o deja a Windows sin margen."),
    c("contexto", "Contexto máximo", "max model length, context window",
      "Cuántos tokens puede tener una conversación (prompt + respuesta). vLLM revisa al arrancar que el KV cache alcance para UNA conversación de ese largo.",
      "Como el tamaño de la mesa: si no cabe un expediente entero abierto, no se puede trabajar en él.",
      "Con 4,096 caben el prompt largo del examen (2,930 tokens) y su respuesta. El 1.7B en FP16 no alcanza: va con 1,024.",
      "Subir el contexto sin mirar la memoria: vLLM se niega a arrancar y te dice el máximo que sí cabe."),
    c("bf16", "BF16 en Turing", "bfloat16, compute capability",
      "BF16 es un formato de 16 bits con el rango de FP32. Las GPU lo traen desde compute capability 8.0 (Ampere); la RTX 2060 es 7.5.",
      "Como un enchufe de tres patas en una pared de dos: el aparato sirve, la pared no lo recibe.",
      "Los pesos de Qwen3 vienen en BF16. En Turing, vLLM los carga en FP16 (--dtype half): para inferir, no se nota.",
      "Dejar que el motor elija el tipo «auto» y no saber cuál usó: se escribe y se revisa."),
    c("ttft", "TTFT y tokens/s", "time to first token, prefill, decode",
      "TTFT: lo que tarda la primera palabra (el motor lee todo el prompt: prefill). Luego escribe un token a la vez (decode). Se miden aparte.",
      "Como un traductor: primero lee el documento entero (TTFT) y luego dicta palabra por palabra (tokens/s).",
      "Leer es rápido (muchos tokens en paralelo); escribir, lento (uno por uno). Un prompt de 3,000 tokens cambia la espera más que una respuesta larga.",
      "Promediar todo en un solo «tokens/s»: esconde cuál de las dos fases es el problema."),
    c("ancho-banda", "El tope de la memoria", "memory-bound decode, memory bandwidth",
      "Para escribir cada token, la GPU lee todos los pesos de su memoria una vez. Tope: ancho de banda (GB/s) ÷ bytes de los pesos.",
      "Como cruzar una biblioteca entera por cada palabra que escribes: lo que manda es qué tan rápido caminas, no qué tan rápido piensas.",
      "Explica por qué el 4 bits escribe más rápido que el FP16 y da una meta: medir qué porcentaje del tope alcanza cada motor.",
      "Creer que más núcleos de cómputo escriben más rápido: para una persona, manda la memoria."),
    c("backend-atencion", "Backend de atención", "attention backend, FlashAttention",
      "El código que calcula la atención en la GPU. vLLM elige uno según la tarjeta: en Turing, TRITON_ATTN, porque FlashAttention pide compute capability 8.0.",
      "Como la ruta que elige tu GPS según el coche: en uno viejo, no te manda por la autopista de cuota.",
      "Explica por qué leer un prompt largo puede ser lento en Turing con vLLM. llama.cpp sí usa los tensor cores de Turing en su flash attention.",
      "Suponer el backend: vLLM solo lo dice en su log de DEBUG, y por eso motor.sh lo prende."),
    c("razonamiento", "El modo de razonamiento", "thinking mode, reasoning",
      "Qwen3 «piensa en voz alta» antes de contestar, dentro de <think>…</think>. Se apaga al servirlo: enable_thinking false o --reasoning off.",
      "Como un alumno que escribe todo su borrador en la hoja del examen: se le acaba la hoja antes de la respuesta.",
      "El examen de IA Privada 2 da 40 tokens por respuesta. Con el razonamiento prendido, se gastan pensando y la calificación mide eso, no el modelo.",
      "Comparar dos motores, uno con razonamiento y otro sin él."),
    c("llama-bench", "llama-bench", "llama-bench, pp512, tg128",
      "La herramienta de llama.cpp que mide un modelo fijo: pp512 (leer 512 tokens) y tg128 (escribir 128), con y sin flash attention.",
      "Como la prueba de 0 a 100 km/h de los coches: la misma pista para todos, para poder comparar.",
      "Con Llama 2 7B Q4_0, el archivo de la tabla pública, tu tarjeta queda junto a la RTX 2060 SUPER, la T4 o la GTX 1660, medidas por otros.",
      "Comparar tu tabla con la de otro modelo, otro archivo u otros flags: ya no es la misma pista."),
    c("tunel", "El motor solo en localhost, y un túnel", "localhost binding, SSH tunnel",
      "El motor escucha solo en 127.0.0.1 de la laptop. Tu Mac llega por SSH: su puerto 8500 se vuelve el 8000 de la laptop, cifrado y con tu llave.",
      "Como una puerta que solo abre por dentro, y tú entras por el pasillo privado.",
      "vLLM y llama-server no traen contraseña por omisión. Publicado en toda la red, cualquiera en tu Wi-Fi usaría tu GPU.",
      "Docker con -p 8000:8000 publica en todas las interfaces, y por encima del firewall de Ubuntu."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene dos mitades. <b>Para la laptop</b>: tres scripts que corren en Ubuntu (WSL) lanzados desde tu Mac por SSH: <code>laptop/motor.sh</code> arranca y para un motor en su contenedor, <code>laptop/bench.sh</code> corre llama-bench, y <code>laptop/bajar.sh</code> baja los GGUF. "
               "<b>Para tu Mac</b>: lo que escribes en <code>pipeline/</code> (solo la biblioteca estándar de Python, sin venv), <code>mac/correr.sh</code> (una configuración de punta a punta), <code>mac/ensayo.sh</code> (el mismo GGUF en tu Mac), el examen y los prompts de IA Privada 2, y 15 <b>muestras</b> con la forma exacta de las reales: no son de ninguna laptop. "
               "En <code>entrada/</code>, la ficha, 4 capturas, 3 mediciones y un bench de muestra del laboratorio, para que todo el Guiado corra antes de tocar tu laptop.",
    "trae": [
        {"que": "laptop/motor.sh", "detalle": "<code>arrancar &lt;config&gt;</code>, <code>parar</code> y <code>estado</code>. Un contenedor <code>dojo-motor</code> a la vez, publicado solo en <code>127.0.0.1:8000</code>, con las imágenes fijas de <code>caso.env</code>, <code>--dtype half</code>, una persona, sin cache de prefijos y sin razonamiento. Deja la captura: la VRAM que ve Windows antes y con el motor, el comando, cuánto tardó y las líneas del log que dicen memoria y backend."},
        {"que": "laptop/bench.sh y bajar.sh", "detalle": "llama-bench con Llama 2 7B Q4_0 y <code>-ngl 99 -fa 0,1</code>, el comando de la tabla pública · baja un GGUF fijado en un commit, con reanudación, y revisa tamaño y sha256 (en la laptop y en la Mac)."},
        {"que": "mac/correr.sh y ensayo.sh", "detalle": "Arranca el motor en la laptop, abre el túnel 8500 → 8000, corre tu <code>cliente.py</code>, para el motor y trae la captura a <code>entrada/&lt;config&gt;/</code> · el mismo GGUF con llama-server de Homebrew en tu Mac (127.0.0.1:8501), medido con tu cliente."},
        {"que": "mundo/catalogo.json y ia-privada-2/", "detalle": "Los 4 modelos (repositorio, commit, bytes, capas, cabezas de KV), las 4 configuraciones, el ancho de banda de la RTX 2060 y la tabla pública de llama-bench · el examen (12 preguntas) y los prompts de IA Privada 2, copiados tal cual con su sha256."},
        {"que": "caso.env", "detalle": "Las imágenes (vLLM 0.35.0, llama.cpp v1.1.1), los modelos con su commit, <code>VLLM_DTYPE=half</code>, <code>UTIL=0.90</code>, contextos de 4,096 y 1,024, y lo de medir y del examen (los de IA Privada 2). Cada uno con su fuente; los supuestos, marcados."},
        {"que": "mundo/muestras/", "detalle": "3 fichas, 6 capturas (las 4 configuraciones del laboratorio, una de otra laptop con RTX 2050 y un bench) y 6 resultados. Escritas por el kit con las cuentas de <code>cabe.py</code> y de IA Privada 7; las velocidades, inventadas a propósito para probar el pipeline."},
        {"que": "verificar.py y romper.py", "detalle": "Los 10 checks (de <code>mundo</code> a <code>listo</code>; <code>cliente</code> y <code>examen</code> levantan un motor de mentiras que habla como vLLM y como llama-server) y las 6 fallas: BF16 en Turing, UTIL en 1.0, el 1.7B con contexto largo, el razonamiento colado, la captura de otra laptop y el puerto abierto."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/cabe.py", "hace": "Paso 2: KV por token, el presupuesto de cada motor, si cabe cada configuración y el tope de velocidad → prediccion.md."},
        {"archivo": "pipeline/cliente.py", "hace": "Pasos 3 y 4: le habla al motor como una persona (stream, una petición a la vez): TTFT, leer y escribir, y el examen → velocidad.json y examen.json."},
        {"archivo": "pipeline/captura.py", "hace": "Paso 5: la captura de la laptop en datos: VRAM de Windows, pesos, KV cache, backend, kernel, y el diagnóstico si no arrancó; y el bench."},
        {"archivo": "pipeline/tabla.py", "hace": "Paso 7: todo junto en una fila por configuración, la decisión y tu tarjeta en la tabla pública → tabla.md."},
    ],
    "requisitos": [
        "Una Mac con Python 3.11 o más nuevo (se probó con 3.14.3 en una Mac con M4), <code>brew install llama.cpp</code> y ≈ 7 GB libres: el GGUF del 4B (2.5 GB) y, para el bench opcional, Llama 2 7B Q4_0 (3.8 GB)",
        "Para el paso 6: la laptop de la estación 2 (Docker Engine en WSL con el NVIDIA Container Toolkit, <code>ssh laptop-dojo</code> desde tu Mac), conectada a la corriente, y ≈ 30 GB libres en WSL: la imagen de vLLM (≈ 10 GB), las de llama.cpp (≈ 6 GB), los modelos (AWQ 2.7, 1.7B 4.1, los GGUF 6.3)",
        "Internet: todo lo de arriba se baja una vez",
    ],
    "sustituciones": [
        {"nube": "Las capturas de tu laptop", "local": "Las MUESTRAS del laboratorio en entrada/, hasta que traigas las tuyas", "diferencia": "Tienen la forma exacta de una captura real, pero sus números los escribió el kit: tabla.md lo dice («MUESTRA del kit») hasta que pongas las tuyas."},
        {"nube": "El GGUF en la GPU NVIDIA de la laptop", "local": f"El mismo GGUF en la GPU de tu Mac ({MAC_CHIP}), con llama-server de Homebrew", "diferencia": f"El mismo archivo, el mismo cliente y el mismo examen ({MAC_EXAMEN}); otra GPU: escribe {MAC_ESC_C} tokens/s. Sirve para probar todo de punta a punta, no para decir qué tan rápida es la laptop."},
        {"nube": "vLLM con su GPU", "local": "Un motor de mentiras en verificar.py que habla como vLLM y como llama-server", "diferencia": "Prueba que tu cliente lee el stream, el usage y los errores de los dos motores. vLLM de verdad solo corre en la laptop (pide una GPU NVIDIA)."},
    ],
    "arranque": "unzip gpu-casa-cuantizar.zip && cd gpu-casa-cuantizar\nbrew install llama.cpp\ncp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # tu ficha de la estación 1, si ya la tienes\npython3 verificar.py mundo scripts entrada",
    "python": "python3",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.11 o más nuevo y llama.cpp de Homebrew; las muestras, el examen de IA Privada 2 y el catálogo intactos; los scripts de la laptop sanos; y las capturas de muestra en entrada/.",
    conceptos=["motor"],
    explica="En esta estación tu Mac escribe y prueba todo, y además corre un modelo de verdad: el mismo GGUF que usará la laptop, servido por <b>llama-server</b> (el servidor de llama.cpp) en la GPU de tu Mac. Por eso pide <code>brew install llama.cpp</code>. El código del kit solo usa la biblioteca estándar de Python: no hay venv. "
            "<code>verificar.py mundo scripts entrada</code> revisa que el examen y los prompts sean los de IA Privada 2 (por su sha256), el catálogo y <code>caso.env</code> del laboratorio; que los scripts tengan saltos de Linux, el motor solo en 127.0.0.1, una persona, sin cache de prefijos y sin razonamiento; y que la ficha y las 4 capturas sean de la misma tarjeta. Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version\nllama-server --version 2>&1 | grep -E \"^version|^built\"", PYV, "En tu Mac. Si no hay <code>llama-server</code>: <code>brew install llama.cpp</code> (≈ 1 min)."),
        cmd("find . -path ./.taller -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts entrada", L("p0 verificar")),
        cmd(f"{V} cabe cliente examen captura tabla listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada."),
    ],
    verifica="<code>verificar.py mundo scripts entrada</code> en verde: examen y prompts intactos, 15 muestras, el catálogo, <code>caso.env</code> del laboratorio, los scripts sanos y la ficha y las capturas de la misma tarjeta (si son muestras, lo dice).",
    ojo="Si <code>mundo</code> se queja de la versión de Python, la de macOS es vieja: <code>brew install python</code> y usa ese <code>python3</code>.",
))

G.append(dict(n=1, id="modelos", titulo="Los modelos: qué pesa cada uno",
    objetivo="Entender por qué el 4B no cabe en 16 bits y sí en 4, qué son AWQ y GGUF, y bajar el GGUF a tu Mac.",
    conceptos=["cuantizar", "awq", "gguf"],
    explica="Un modelo es, sobre todo, una lista enorme de números: sus <b>pesos</b>. Qwen3-4B tiene ≈ 4 mil millones. En <b>16 bits</b> (2 bytes cada uno) son 8 GB; la tarjeta tiene 6. "
            "<b>Cuantizar</b> es guardar cada peso con menos bits, 4 en vez de 16, más una <b>escala</b> por grupo de pesos para recuperar su valor aproximado al usarlo. Las cuentas se siguen haciendo en 16 bits: lo que se achica es lo guardado. "
            "Hay dos formas populares, y cada una va con su motor. <b>AWQ</b> (de «cuantización consciente de las activaciones») mira con unos textos de ejemplo qué pesos multiplican a los valores más grandes, los protege con una escala y luego redondea en grupos de 128; Qwen publica su 4B así, y lo corre <b>vLLM</b>. "
            "<b>GGUF</b> es el formato de <b>llama.cpp</b>: un solo archivo con los pesos, el tokenizer y todo lo necesario; <b>Q4_K_M</b> es una de sus recetas: casi todo en bloques de 4 bits, algunas capas en 6. "
            "Ninguno pesa exactamente la cuarta parte: el precálculo «pesos» lo muestra. <code>bajar.sh</code> baja el GGUF desde un commit fijo de Hugging Face y revisa su sha256: si alguien cambia el archivo, el kit lo nota.",
    codigo=[archivo("laptop/bajar.sh", "bash", "Viene en el kit. Corre igual en tu Mac y en Ubuntu (WSL).", base=KIT)],
    comandos=[
        cmd("grep -E \"^(VLLM_IMAGEN|LLAMA_IMAGEN|REV_4B_AWQ|GGUF_Q4|GGUF_Q4_BYTES|CONTEXTO|UTIL|VLLM_DTYPE)=\" caso.env", L("p1 catalogo"), "Las imágenes, el commit del AWQ, el GGUF y los números del motor, fijados."),
        cmd("bash laptop/bajar.sh q4", L("p1 bajar"), "En tu Mac: ≈ 2.5 GB, una vez (si ya está y su sha256 coincide, no baja nada)."),
    ],
    verifica="<code>modelos/Qwen3-4B-Q4_K_M.gguf</code> con 2,497,280,256 bytes y el sha256 de <code>caso.env</code>. Su check (<code>mac</code>) pasa en el paso 4.",
    ojo="El tamaño del nombre engaña: «1.7B» y «4B» son cifras redondas. Para la memoria cuentan los bytes del archivo.",
))

G.append(dict(n=2, id="cabe", titulo="La cuenta: ¿qué cabe en tu GPU?",
    objetivo="kv_por_token(), presupuesto(), prever() y tope_escribir(): antes de bajar nada, qué cabe en tu tarjeta con cada motor y qué tan rápido podría escribir → prediccion.md.",
    conceptos=["kv-cache", "util", "contexto", "bf16"],
    explica="Dos cosas ocupan la memoria de la GPU: los <b>pesos</b> y el <b>KV cache</b>. Cuando el modelo lee un texto, cada capa calcula para cada token dos vectores, <b>K</b> (key) y <b>V</b> (value), que los tokens siguientes consultan. Guardarlos evita recalcular todo en cada palabra nueva: eso es el KV cache, y crece con cada token. "
            "En Qwen3-4B: 2 (K y V) × 36 capas × 8 cabezas de KV × 128 números × 2 bytes = 144 KiB por token; una conversación de 4,096 tokens, 576 MiB. Con el modelo en 4 o en 16 bits, igual: el KV cache no se cuantiza aquí. "
            f"Los dos motores reparten distinto. <b>vLLM</b> se presupuesta una parte fija de toda la tarjeta, <code>--gpu-memory-utilization</code> (<code>UTIL</code>): con 0.90 son {VLLM_GIB} GiB; resta su programa (≈ 1.5 GiB: el contexto de CUDA, las activaciones, los CUDA graphs) y los pesos, y lo que queda lo vuelve KV cache. Antes de servir revisa que alcance para <b>una</b> conversación del <b>contexto máximo</b>; si no, no arranca. "
            "<b>llama.cpp</b> reserva lo que pide: el KV de su contexto y sus buffers. Y Windows ocupa una parte de la misma tarjeta (≈ 300 MiB). "
            "Una regla más: <b>BF16</b>, el formato en que vienen los pesos de Qwen3, pide compute capability 8.0; la RTX 2060 es 7.5, así que vLLM carga en FP16 (<code>--dtype half</code>). "
            "Al final, <code>tope_escribir()</code>: para escribir cada token la GPU lee todos los pesos una vez, así que no puede escribir más rápido que su ancho de banda ÷ los bytes de los pesos.",
    codigo=[archivo("pipeline/cabe.py", "python", "El contrato va arriba; <code>todo()</code>, <code>markdown()</code> y <code>main()</code> vienen hechos.")],
    comandos=[
        cmd("python3 pipeline/cabe.py", L("p2 cabe"), "En tu Mac, con tu ficha (o la MUESTRA del laboratorio)."),
        cmd("python3 pipeline/cabe.py --vram 4096", L("p2 cuatro"), f"¿Y con 4 GB? Solo imprime. Solo el GGUF cabe, con {TOK_Q4_4G} tokens de KV: llama.cpp no aparta una fracción fija."),
        cmd(f"{V} cabe", L("p2 verificar")),
    ],
    verifica=f"<code>verificar.py cabe</code> en verde: 144 y 112 KiB por token, en 6 GB AWQ con {TOK_AWQ} tokens de KV (lo que reportó IA Privada 7), GGUF con {TOK_Q4}, el 1.7B con {TOK_17} y el 4B en FP16 sin caber; en 4 GB, solo el GGUF.",
    ojo=f"El 1.7B en FP16 pesa más que el 4B en 4 bits ({HF17} contra {HFAWQ} GB) y le queda menos conversación: {KV17_QUEDA} MiB, ≈ {TOK_17} tokens. Por eso su contexto va en 1,024, y el prompt largo del examen no le cabe.",
))

G.append(dict(n=3, id="cliente", titulo="El cliente: hablarle al motor como una persona",
    objetivo="servido(), cuerpo(), una_peticion() y medir(): una petición con stream, el tiempo a la primera palabra, la velocidad al leer y al escribir, y los errores de contexto, contra vLLM y contra llama-server.",
    conceptos=["ttft", "motor"],
    explica="Los dos motores hablan la <b>API de OpenAI</b>: <code>GET /v1/models</code> dice qué modelo sirven y <code>POST /v1/chat/completions</code> contesta. Con <code>stream: true</code>, la respuesta llega en pedazos (<i>server-sent events</i>: líneas <code>data: {…}</code>) conforme se escribe, y con <code>stream_options.include_usage</code> el último evento trae cuántos tokens fueron. "
            "Eso da las dos medidas que importan. <b>TTFT</b> (<i>time to first token</i>): del envío al primer pedazo con texto; en ese rato el motor <b>lee</b> todo el prompt (<i>prefill</i>), muchos tokens en paralelo. Y la velocidad al <b>escribir</b> (<i>decode</i>): un token a la vez, (tokens − 1) ÷ el tiempo entre el primer pedazo y el último. "
            "Para comparar, todas las respuestas escriben lo mismo: <code>ignore_eos</code> obliga a llegar a <code>max_tokens</code>. En llama.cpp, <code>cache_prompt: false</code> para que no se salte un prompt que ya vio (en vLLM, la cache de prefijos se apaga al arrancarlo). Y si el prompt no cabe en el contexto, el motor contesta <b>HTTP 400</b>: eso es un dato (el 1.7B no lee contratos largos), no un error del programa. "
            "El motor se arranca con el nombre de su configuración (<code>--served-model-name</code> en vLLM, <code>--alias</code> en llama.cpp): el cliente lo revisa, para saber siempre a quién le está midiendo.",
    codigo=[{"lang": "python", "path": "pipeline/cliente.py", "code": funciones("pipeline/cliente.py", ["servido", "cuerpo", "una_peticion", "medir"]),
             "nota": "Solo estas cuatro; <code>calificar</code> y <code>examen</code>, en el paso 4. <code>main()</code> viene hecho: escribe <code>velocidad.json</code> y <code>examen.json</code>."}],
    comandos=[cmd(f"{V} cliente", L("p3 verificar"), "Contra un motor de mentiras que habla como vLLM y como llama-server, en tu Mac (≈ 1 s).")],
    verifica="<code>verificar.py cliente</code> en verde: el id servido, el cuerpo de cada motor, una petición con sus tokens del usage, y el prompt largo rechazado como error (sin tumbar la medición).",
    ojo="Medir el tiempo desde el primer pedazo que llega, no desde el primero con texto: el primer evento de vLLM puede venir vacío (solo el rol), y tu TTFT saldría demasiado bueno.",
))

G.append(dict(n=4, id="ensayo", titulo="El examen, y el ensayo en tu Mac",
    objetivo="calificar() y examen(): las 12 preguntas de IA Privada 2, sin rehacerlas; y el ensayo de punta a punta con el GGUF en la GPU de tu Mac → corridas/mac-q4/.",
    conceptos=["razonamiento", "llama-bench"],
    explica="La calidad se mide con el examen de la estación 2 de IA Privada, tal cual: 12 preguntas sobre fragmentos de contratos, cada una con sus respuestas aceptadas; una respuesta está bien si alguna aparece en ella (sin mayúsculas ni acentos). Dos vueltas, a temperatura 0. Así el 4B en AWQ, el 4B en GGUF y el 1.7B se califican con la misma regla que las cuantizaciones de IA Privada. "
            "Una trampa: Qwen3 tiene un <b>modo de razonamiento</b>: antes de contestar, «piensa» dentro de <code>&lt;think&gt;…&lt;/think&gt;</code>. Con 40 tokens por respuesta, se le acaban pensando. Se apaga al servirlo (<code>enable_thinking</code> false en vLLM, <code>--reasoning off</code> en llama.cpp), y <code>examen()</code> cuenta cuántas respuestas lo traen: si hay alguna, la medición no vale. "
            "Luego, el ensayo: <code>mac/ensayo.sh</code> sirve el <b>mismo</b> GGUF con llama-server en la GPU de tu Mac (Metal), con los mismos flags que la laptop, y corre tu cliente completo. Es la prueba de punta a punta antes de ir a la laptop. "
            "Opcional: <code>bash mac/ensayo.sh bench</code> corre <b>llama-bench</b>, la herramienta de llama.cpp que mide un modelo fijo (Llama 2 7B Q4_0) con pruebas fijas: pp512 (leer 512 tokens) y tg128 (escribir 128). Es la regla de la tabla pública.",
    codigo=[{"lang": "python", "path": "pipeline/cliente.py", "code": funciones("pipeline/cliente.py", ["calificar", "examen"]), "nota": "Las dos que faltaban."},
            archivo("mac/ensayo.sh", "bash", "Viene en el kit.", base=KIT)],
    comandos=[
        cmd("python3 -c \"import json; e = json.load(open('mundo/ia-privada-2/examen.json')); p = e['preguntas'][0]; print(len(e['preguntas']), 'preguntas · la primera:', p['pregunta'], '· espera:', p['espera'])\"\nshasum -a 256 mundo/ia-privada-2/*.json",
            L("p4 examen"), "El examen y los prompts, con el sha256 que revisa <code>verificar.py</code>."),
        cmd(f"{V} examen", L("p4 verificar")),
        cmd("bash mac/ensayo.sh", L("p4 ensayo"), f"En tu Mac (≈ 1.5 min): el GGUF de verdad en su GPU. En una M4: escribe {MAC_ESC_C} tokens/s, lee el prompt largo a {MAC_LEE_L} tokens/s ({MAC_TTFT_L} ms para la primera palabra). Varía unos tokens/s entre corridas."),
        cmd("cat corridas/mac-q4/captura.txt", L2("p4 captura"), f"Lo que dijo llama-server al cargar: {MAC_PESOS} MiB de pesos en la GPU ({MAC_CPU} en la CPU: el embedding, que se consulta, no se multiplica) y {MAC_KV} MiB de KV cache para 4,096 tokens: el precálculo «kv», exacto."),
        cmd("bash laptop/bajar.sh llama2 && bash mac/ensayo.sh bench", L2("p4 bench"), f"Opcional, en tu Mac: 3.8 GB y ≈ 1.5 min. En una M4, Llama 2 7B escribe a {MB_TG} tokens/s (tg128 sin FA); la RTX 2060 SUPER de la tabla pública, a {PUB['RTX 2060 SUPER']['tg128']}."),
        cmd(f"{V} mac", L("p4 mac")),
    ],
    verifica=f"<code>verificar.py examen mac</code> en verde: 10/12 contra el motor de mentiras que falla una y «piensa» en otra; y tu ensayo con los prompts y el examen de IA Privada 2 ({MAC_EXAMEN} en una M4), sin razonamiento, y el KV de 576 MiB.",
    ojo="Si el examen sale bajo y las respuestas empiezan con <code>&lt;think&gt;</code>, el razonamiento está prendido: no es el modelo. Y si el ensayo dice que el puerto 8501 está ocupado, quedó un llama-server de antes: <code>pkill llama-server</code>.",
))

G.append(dict(n=5, id="captura", titulo="Leer lo que deja la laptop",
    objetivo="leer_windows(), leer_log(), diagnostico(), leer_captura(), leer_bench() y revisar(): cada captura de la laptop, en datos.",
    conceptos=["backend-atencion", "kv-cache"],
    explica="<code>motor.sh</code> deja una captura por configuración, en secciones <code>### nombre</code>: la VRAM que ve Windows antes y con el motor arriba (con <code>nvidia-smi.exe</code>: la tarjeta es una sola, y Windows ve también lo de WSL), el comando, cuántos segundos tardó en contestar y las líneas del log del motor que importan. "
            "Los motores dicen mucho al arrancar. vLLM: «Model loading took X GiB» (los pesos), «Available KV cache memory» y «GPU KV cache size: N tokens» (lo que quedó para conversaciones), y en su log de DEBUG, con qué corre: el <b>backend de atención</b> (el código que calcula la atención; en Turing, <code>TRITON_ATTN</code>, porque FlashAttention pide compute capability 8.0) y el kernel de AWQ (<code>Marlin</code>, que acepta 7.5). "
            "llama.cpp: el tamaño de cada buffer (pesos, KV, cálculo) por dispositivo, cuántas capas subió a la GPU y si prendió flash attention, que en Turing sí usa los tensor cores. "
            "Si no arrancó, el motivo está en las últimas líneas: <code>diagnostico()</code> reconoce BF16 en una tarjeta 7.5, la memoria libre que no alcanza a <code>UTIL</code>, el KV cache que no alcanza al contexto (y el contexto que sí cabe) y el OOM. "
            "<code>revisar()</code> compara cada captura con tu ficha: una captura de otra laptop mezclaría la memoria de una tarjeta con la de otra.",
    codigo=[archivo("pipeline/captura.py", "python", "El contrato va arriba; <code>resumen()</code> y <code>main()</code> vienen hechos.")],
    comandos=[
        cmd("grep -n \"^### \" entrada/awq-vllm/captura.txt; echo\nsed -n \"/^### log/,/^### fin/p\" entrada/awq-vllm/captura.txt | cut -c1-200", L2("p5 secciones"), "Una captura de MUESTRA del laboratorio: la forma exacta de la real, cifras del kit."),
        cmd("python3 pipeline/captura.py", L("p5 captura"), f"Las 4 capturas de muestra. vLLM con AWQ toma {M_AWQ_MOTOR} MiB aunque sus pesos sean 2.5 GiB: se queda con todo su presupuesto y lo vuelve KV cache. llama.cpp toma solo lo que pide."),
        cmd("sed -n \"/^### error/,/^### fin/p\" entrada/fp16-4b-vllm/captura.txt | cut -c1-200", L2("p5 nocabe"), "El 4B en FP16 (con <code>--load-format dummy</code>: pesos al azar con la forma de los de verdad, sin bajar 8 GB): el OOM, como lo predijo <code>cabe.py</code>."),
        cmd(f"{V} captura entrada", L("p5 verificar")),
    ],
    verifica="<code>verificar.py captura entrada</code> en verde: la memoria que tomó cada motor, el backend y el kernel, los buffers de llama.cpp, el OOM, tres diagnósticos, el bench y la captura de la otra laptop detectada.",
    ojo="Los números de vLLM traen comas de miles («10,318 tokens») y el log de llama.cpp, una marca de tiempo al principio de cada línea: las expresiones regulares tienen que aguantar las dos cosas.",
))

G.append(dict(n=6, id="laptop", titulo="En la laptop: los cuatro motores y el bench",
    objetivo="Copiar caso.env y laptop/ a la laptop, bajar el GGUF, correr las 4 configuraciones desde tu Mac con mac/correr.sh, y llama-bench.",
    conceptos=["tunel", "motor"],
    explica="La laptop corre los motores; tu Mac, el cliente. <code>mac/correr.sh &lt;config&gt;</code> hace todo en orden: arranca el motor en la laptop (<code>motor.sh arrancar</code>, por SSH), abre un <b>túnel de SSH</b> (el puerto 8500 de tu Mac se vuelve el 8000 de la laptop, cifrado y con tu llave), corre tu <code>cliente.py</code> (velocidad y examen), para el motor y trae la captura. "
            "El motor escucha <b>solo</b> en <code>127.0.0.1</code> de la laptop: ni vLLM ni llama-server traen contraseña por omisión, y Docker, con <code>-p 8000:8000</code>, lo publicaría en toda la red de tu casa, por encima del firewall de Ubuntu. "
            "La primera vez de cada motor tarda: la imagen de vLLM pesa ≈ 10 GB y baja el modelo de Hugging Face; la de llama.cpp trae el código de Turing como PTX, y el driver lo compila la primera vez (se guarda en <code>cache/nv</code>). "
            "El 4B en FP16 va con pesos al azar (<code>--load-format dummy</code>): ocupan lo mismo y no se bajan 8 GB solo para ver que no caben. "
            "Antes de empezar, cierra en Windows lo que use la GPU (juegos, videos): lo que ocupe Windows se lo quitas a los motores.",
    codigo=[archivo("laptop/motor.sh", "bash", "Viene en el kit; corre en la laptop.", base=KIT), archivo("mac/correr.sh", "bash", "Viene en el kit; corre en tu Mac.", base=KIT)],
    comandos=[
        cmd("for f in laptop/*.sh mac/*.sh; do bash -n \"$f\" && echo \"$f: sintaxis ok\"; done\ngrep -n -- \"-p 127\\|--gpu-memory-utilization\\|--dtype\\|enable_thinking\\|-ngl 99\" laptop/motor.sh | cut -c1-150",
            L("p6 bash"), "En tu Mac: lo que sí se puede revisar sin la laptop."),
        laptop("m6 copiar", "ssh laptop-dojo 'mkdir -p ~/dojo/cuantizar'\ntar -czf - caso.env laptop | ssh laptop-dojo 'tar -xzf - -C ~/dojo/cuantizar'\nssh laptop-dojo 'ls ~/dojo/cuantizar ~/dojo/cuantizar/laptop'",
               "En tu Mac (manda a la laptop). Lo que deberías ver: <code>caso.env</code> y <code>laptop</code>, con <code>bajar.sh</code>, <code>bench.sh</code> y <code>motor.sh</code>. Si cambias <code>caso.env</code>, se copia otra vez."),
        laptop("m6 bajar", "ssh laptop-dojo 'bash ~/dojo/cuantizar/laptop/bajar.sh q4'",
               "≈ 2.5 GB, una vez. Lo que deberías ver: «✓ modelos/Qwen3-4B-Q4_K_M.gguf · 2497280256 bytes · sha256 7485fe6f…», como en tu Mac en el paso 1."),
        laptop("m6 awq-vllm", "caffeinate -i bash mac/correr.sh awq-vllm",
               f"La primera vez ≈ 25 min (la imagen de vLLM, ≈ 10 GB, y el modelo, 2.7 GB); luego ≈ 6. Lo que deberías ver (según la cuenta de <code>cabe.py</code> y IA Privada 7, no medido): la captura con <code>estado=listo</code>, «Available KV cache memory» cerca de 1.4 GiB y «GPU KV cache size» cerca de {TOK_AWQ} tokens; luego las líneas del cliente y el examen."),
        laptop("m6 q4-llama", "caffeinate -i bash mac/correr.sh q4-llama",
               "La primera vez ≈ 8 min (la imagen, ≈ 2.5 GB, y la compilación del PTX); luego ≈ 3. Lo que deberías ver: «CUDA0 model buffer size» cerca de 2,376 MiB, «KV buffer size = 576.00 MiB», <code>offloaded 37/37 layers</code> y <code>flash_attn = enabled</code>."),
        laptop("m6 fp16-17b-vllm", "caffeinate -i bash mac/correr.sh fp16-17b-vllm",
               f"≈ 8 min (el modelo, 4.1 GB). Lo que deberías ver: «GPU KV cache size» cerca de {TOK_17} tokens, y en la velocidad, el prompt largo rechazado con «maximum context length is 1024 tokens»."),
        laptop("m6 fp16-4b-vllm", "caffeinate -i bash mac/correr.sh fp16-4b-vllm",
               "≈ 3 min. Lo que deberías ver: <code>estado=no-arranco</code> y, en la sección error, un «CUDA out of memory» al cargar los pesos. Es a propósito: la captura es la prueba de que no cabe."),
        laptop("m6 bench", "ssh laptop-dojo 'bash ~/dojo/cuantizar/laptop/bajar.sh llama2 && bash ~/dojo/cuantizar/laptop/bench.sh'",
               f"3.8 GB y ≈ 5 min (la primera vez, más la imagen «full» de llama.cpp, ≈ 3.5 GB). Lo que deberías ver: 4 filas (pp512 y tg128, sin y con FA) y <code>Device 0: NVIDIA GeForce RTX 2060, compute capability 7.5</code>. La RTX 2060 SUPER de la tabla pública escribe a {PUB['RTX 2060 SUPER']['tg128']} tokens/s y la GTX 1660 Ti de laptop a {PUB['GTX 1660 Ti Mobile']['tg128']}: la tuya, entre las dos, si la cuenta del ancho de banda manda."),
    ],
    verifica="En <code>entrada/</code> de tu Mac, una carpeta por configuración con su <code>captura.txt</code> (las 4) y <code>velocidad.json</code> y <code>examen.json</code> (las 3 que arrancan); en la laptop, <code>~/dojo/cuantizar/capturas/bench.txt</code>.",
    ojo="Si un motor no arranca, lee la sección <code>error</code> de su captura antes de cambiar nada: <code>python3 pipeline/captura.py</code> te dice el diagnóstico. Si la Mac se duerme, el SSH se corta y la medición también: por eso <code>caffeinate -i</code>. Y si <code>correr.sh</code> dice que el 8500 está ocupado, quedó un túnel de antes: <code>pkill -f 'ssh -N'</code>.",
))

G.append(dict(n=7, id="tabla", titulo="La tabla y la decisión",
    objetivo="fila(), decidir() y comparar_bench(): todo lado a lado, el LLM que se queda, y tu tarjeta en la tabla pública de llama-bench → tabla.md.",
    conceptos=["ancho-banda"],
    explica="Cada configuración queda en una fila: lo que predijo la cuenta y lo que pasó (¿arrancó?), cuánta VRAM tomó el motor, los pesos y el KV cache que reportó, qué tan rápido escribe y qué <b>porcentaje del tope</b> del ancho de banda alcanza, qué tan rápido lee el prompt largo y el examen. "
            "La decisión sigue la regla de IA Privada 2 con un paso más: de las configuraciones que arrancaron y no fallan más de <b>una</b> pregunta en ninguna vuelta (y sin razonamiento colado), gana el <b>modelo más grande</b>: más parámetros entienden más. Entre dos motores con el mismo modelo, el que escribe más rápido para una persona. "
            "Esa última parte es <b>provisional</b>: con varias personas a la vez, vLLM y llama.cpp se comportan muy distinto, y eso lo decide la estación 6. "
            f"Con las MUESTRAS, gana <b>{DECIDE}</b>; con las tuyas, lo que diga tu laptop. Abajo, tu fila de llama-bench junto a las publicadas.",
    codigo=[archivo("pipeline/tabla.py", "python", "El contrato va arriba; <code>_leer()</code>, <code>markdown()</code> y <code>main()</code> vienen hechos.")],
    comandos=[
        cmd("python3 pipeline/tabla.py", L2("p7 tabla"), "Con las MUESTRAS de la laptop (lo dice la primera línea) y tu ensayo de la Mac (la fila mac-q4 y el bench, reales)."),
        laptop("m7 traer", "mkdir -p entrada/anteriores && mv entrada/bench.txt entrada/anteriores/bench-muestra.txt\nscp laptop-dojo:~/dojo/cuantizar/capturas/bench.txt entrada/bench.txt\npython3 pipeline/captura.py | tail -5",
               "En tu Mac: el bench de tu laptop en lugar de la muestra. Las capturas de los motores ya las trajo <code>correr.sh</code>."),
        cmd("python3 pipeline/cabe.py && python3 pipeline/tabla.py", de_laptop("m7 tabla"), "En tu Mac, con todo lo tuyo: la tabla de tu laptop."),
        cmd(V, de_laptop("m7 verificar"), "En tu Mac, con todo lo tuyo: los 10 checks, y <code>listo</code> diciendo «tu laptop»."),
        cmd(V, L("final verificar"), "Con las MUESTRAS en entrada/ y tu ensayo: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> en verde: <code>listo</code> dice de dónde salió la tabla (tu laptop o MUESTRAS), qué configuración se queda y por qué, y que tu bench está en <code>entrada/</code>.",
    ojo="Si traes otra captura o vuelves a medir, se rehace en orden: <code>cabe.py</code> (si cambió la ficha o <code>caso.env</code>) y <code>tabla.py</code>. Lo viejo no se borra: va a <code>entrada/anteriores/</code>.",
))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas y mediciones (<code>entrada/</code>), tu ensayo (<code>corridas/</code>), los GGUF, <code>caso.env</code> y los scripts no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu laptop, de tu Mac o de una muestra, y dicho cuál: una muestra no es tu laptop, y tu Mac no es la laptop.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: el examen y los prompts de IA Privada 2 intactos, las muestras, el catálogo y caso.env del laboratorio.", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts sanos: el motor solo en 127.0.0.1, una persona, sin cache de prefijos, sin razonamiento, y el bench de la tabla pública.", "check": "scripts"},
        {"n": 3, "objetivo": "La ficha y las 4 capturas en entrada/, de la misma tarjeta, cada una en su carpeta, y las mediciones sin razonamiento.", "check": "entrada"},
        {"n": 4, "objetivo": "La cuenta de qué cabe: KV por token, el presupuesto de cada motor, cada configuración y el tope de velocidad.", "check": "cabe", "pista": "¿Qué le resta vLLM a su presupuesto antes de que quede KV cache?"},
        {"n": 5, "objetivo": "El cliente: el id servido, el cuerpo de cada motor, una petición con stream y la medición con el prompt rechazado.", "check": "cliente", "pista": "¿Desde cuándo cuenta el tiempo de escribir: desde el envío o desde el primer pedazo con texto?"},
        {"n": 6, "objetivo": "El examen de IA Privada 2, contando el razonamiento colado.", "check": "examen"},
        {"n": 7, "objetivo": "Las capturas en datos: memoria, backend, kernel, buffers, el diagnóstico y el bench.", "check": "captura", "pista": "¿Qué trae «10,318» que un int() no acepta?"},
        {"n": 8, "objetivo": "El ensayo en tu Mac con el GGUF de verdad → corridas/mac-q4/.", "check": "mac"},
        {"n": 9, "objetivo": "La tabla con las muestras: las filas, la decisión, la escalera al 1.7B y el bench ordenado.", "check": "tabla", "pista": "Si los dos 4B reprueban, ¿qué queda?"},
        {"n": 10, "objetivo": "La predicción de tu ficha, la tabla de lo que hay hoy en entrada/, la decisión y tu bench.", "check": "listo"},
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
    falla("bf16", "bf16", "cabe",
          f"En la laptop, los tres vLLM se detienen al arrancar, antes de cargar nada; llama.cpp corre. <code>verificar.py cabe</code> dice: {sint('bf16', 'cabe')}",
          ["la imagen de vLLM no trae Turing", "se pidió un tipo de número que la tarjeta no tiene", "el driver es viejo"],
          "grep -n \"^VLLM_DTYPE\" caso.env\npython3 pipeline/cabe.py | grep \"^- \"",
          "<code>VLLM_DTYPE=half</code> en <code>caso.env</code> (y copiarlo otra vez a la laptop), y <code>python3 pipeline/cabe.py</code> y <code>tabla.py</code>. BF16 llegó con Ampere (compute capability 8.0); la RTX 2060 es 7.5. vLLM lo revisa al arrancar y lo dice claro: «Bfloat16 is only supported on GPUs with compute capability of at least 8.0 … You can use float16 instead … --dtype=half». Para inferir un 4B, FP16 no se nota; para entrenar sí importa el rango (estación 4)."),
    falla("util-uno", "util", "cabe",
          f"vLLM arranca y a los minutos el escritorio de Windows da tirones; o, en otra laptop, ni arranca. <code>verificar.py cabe</code> dice: {sint('util-uno', 'cabe')}",
          ["la GPU se calienta", "vLLM se quedó con toda la tarjeta y Windows también la usa", "el modelo es muy grande"],
          "grep -n \"^UTIL\\|^WINDOWS_MIB\" caso.env\npython3 pipeline/cabe.py | sed -n \"3,5p\"",
          "<code>UTIL=0.90</code> (lo de IA Privada 7 en esta tarjeta), copiarlo a la laptop, y <code>cabe.py</code> y <code>tabla.py</code>. <code>--gpu-memory-utilization</code> es la parte de <b>toda</b> la VRAM que vLLM se presupuesta, y la tarjeta la comparte con Windows. En vLLM 0.35, con la KV cache extensible (la de fábrica en CUDA) arranca y se come todo lo libre; sin ella, se niega con «Free memory on device … is less than desired GPU memory utilization». Cuánto margen exacto pide tu Windows, lo afina la estación 6."),
    falla("max-len-17b", "contexto", "cabe",
          f"En la laptop, el 1.7B ya no arranca; los otros sí. <code>verificar.py cabe</code> dice: {sint('max-len-17b', 'cabe')}",
          ["el 1.7B no cabe en la tarjeta", "los pesos caben, pero no el KV cache de una conversación de 4,096 tokens", "falta memoria en WSL"],
          "grep -n \"^CONTEXTO\" caso.env\npython3 pipeline/cabe.py | grep \"fp16-17b\"",
          f"<code>CONTEXTO_17B=1024</code>, copiarlo a la laptop, y <code>cabe.py</code> y <code>tabla.py</code>. Los pesos del 1.7B en FP16 ({HF17} GB) dejan ≈ {KV17_QUEDA} MiB de KV cache: ≈ {TOK_17} tokens. Una conversación de 4,096 pide 448 MiB, y vLLM lo revisa antes de servir: «… KV cache is needed, which is larger than the available KV cache memory … the estimated maximum model length is …». La lección: un modelo más chico sin cuantizar puede dejarte menos conversación que uno más grande en 4 bits."),
    falla("con-thinking", "razonamiento", "entrada",
          f"<code>tabla.md</code> dice que el 4B en AWQ reprueba el examen. <code>verificar.py entrada</code> dice: {sint('con-thinking', 'entrada')}",
          ["AWQ pierde calidad", "al modelo se le coló el razonamiento y gastó los tokens pensando", "el examen cambió"],
          "grep -c \"<think>\" entrada/awq-vllm/examen.json\ngrep -m2 -B1 \"<think>\" entrada/awq-vllm/examen.json | cut -c1-90\nls entrada/anteriores/",
          "El bueno está en <code>entrada/anteriores/</code>: de vuelta a <code>entrada/awq-vllm/examen.json</code> y <code>python3 pipeline/tabla.py</code>. Si el tuyo de verdad trae <code>&lt;think&gt;</code>, revisa que <code>motor.sh</code> pase <code>--default-chat-template-kwargs '{\"enable_thinking\": false}'</code> (vLLM) o <code>--reasoning off</code> (llama.cpp), cópialo a la laptop y vuelve a medir. Qwen3 piensa por omisión; con 40 tokens por respuesta, se le acaban pensando, y la calificación mide eso, no el modelo."),
    falla("captura-otra", "kv-cache", "entrada",
          f"<code>tabla.md</code> dice que el AWQ tiene ≈ 7 veces menos KV cache que lo que predijo la cuenta. <code>verificar.py entrada</code> dice: {sint('captura-otra', 'entrada')}",
          ["vLLM reservó mal", "la captura es de otra tarjeta", "Windows ocupaba mucho al medir"],
          "grep -A1 \"^### windows-antes\" entrada/*/captura.txt | grep -v \"^--\"\nls entrada/anteriores/",
          "La tuya está en <code>entrada/anteriores/</code>: de vuelta a <code>entrada/awq-vllm/captura.txt</code> y <code>python3 pipeline/tabla.py</code>. Cada captura dice de qué tarjeta es (<code>windows-antes</code>); antes de comparar, se revisa. Una RTX 2050 de 4 GB deja 1,529 tokens de KV: mezclarla con la velocidad de tu RTX 2060 da una fila que no es de ninguna."),
    falla("puerto-abierto", "tunel", "scripts",
          f"Todo mide igual; nada truena. <code>verificar.py scripts</code> dice: {sint('puerto-abierto', 'scripts')}",
          ["no pasa nada: la casa es privada", "el motor quedó abierto a toda la red, sin contraseña", "el túnel ya no hace falta"],
          "grep -n -- \"-p [0-9]\" laptop/motor.sh",
          "<code>-p 127.0.0.1:8000:8000</code> otra vez en el <code>docker run</code> de <code>motor.sh</code>, y copiar <code>laptop/</code> a la laptop. Sin IP, Docker publica en todas las interfaces y abre su propio hueco por encima del firewall; con el networking en espejo de WSL2, eso es tu Wi-Fi. vLLM y llama-server no piden llave por omisión. Tu Mac llega por el túnel de SSH (cifrado, con tu llave). Servirlo a la casa de verdad, con gateway y llaves, es la estación 8."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "La cuenta de memoria de un LLM antes de bajarlo: pesos, KV cache por token, lo que se queda cada motor y el tope de velocidad del ancho de banda.",
    "El 4B que no cabe en 16 bits, servido en 4 bits con dos motores (AWQ en vLLM y GGUF en llama.cpp), y el 1.7B en FP16 que deja menos conversación.",
    "Un cliente que mide como una persona: TTFT, leer y escribir por separado, el examen de IA Privada 2 sin razonamiento, contra cualquier motor con la API de OpenAI.",
    "Capturas que dicen de qué tarjeta son, con qué backend corrió cada motor y, si no arrancó, por qué.",
    "Una decisión con regla (el modelo más grande que aprueba) y tu tarjeta medida en la misma pista que la tabla pública de llama-bench.",
]

e["repaso"] = {
    "memo": f"<b>Un LLM en 6 GB, en una servilleta.</b> Pesos: parámetros × bits ÷ 8 (el 4B: 8 GB en 16 bits, ≈ 2.5 GB en 4). KV cache: 2 × capas × cabezas de KV × dimensión × 2 bytes por token (144 KiB en el 4B; 4,096 tokens = 576 MiB), igual en 4 o en 16 bits. "
            f"vLLM se presupuesta UTIL × toda la VRAM (0.90 → {VLLM_GIB} GiB), resta su programa y los pesos, y el resto es KV; revisa que quepa una conversación del contexto máximo. llama.cpp reserva lo que pide. "
            f"Escribir está limitado por la memoria: tope = ancho de banda ÷ bytes de los pesos (336 GB/s ÷ 2.67 GB ≈ {TOPE_AWQ} tokens/s). Turing: sin BF16 (--dtype half), sin FlashAttention en vLLM (TRITON_ATTN), con Marlin para AWQ. "
            "Calidad: el examen de IA Privada 2, sin razonamiento. Gana el modelo más grande que cabe y aprueba; el motor, provisional hasta medir con carga.",
    "trampa": "Lo que parece cierto y no lo es: que 4 bits pesa la cuarta parte exacta, que cuantizar el modelo achica la conversación, que un modelo más chico en FP16 deja más contexto, que UTIL=1.0 da más memoria gratis, que el modelo decide la velocidad (también el motor y el backend), y que un examen bajo es culpa del modelo cuando el razonamiento estaba prendido.",
    "entrevista": [
        {"q": "Tienes una GPU de 6 GB y un modelo de 4B en BF16. ¿Cómo decides si cabe y cómo lo sirves?", "a": "Pesos: 4B × 2 bytes = 8 GB, no cabe. En 4 bits (AWQ o GGUF Q4) ≈ 2.5 GB. Luego el KV cache: 2 × capas × cabezas de KV × dim × 2 bytes por token, por el contexto y las personas. Y el margen del motor (contexto de CUDA, activaciones) y del sistema. Si la GPU no tiene BF16 (Turing), en FP16. Y se mide la calidad antes de decidir."},
        {"q": "¿Por qué el decode de un LLM es memory-bound, y qué implica?", "a": "Por cada token nuevo se leen todos los pesos de la memoria para hacer pocas operaciones por byte. El tope es ancho de banda ÷ bytes de los pesos: cuantizar acelera la escritura porque mueve menos bytes. Para subir el throughput se agrupan peticiones (batching): los mismos pesos sirven a varias secuencias por lectura."},
        {"q": "AWQ contra GGUF: ¿cuándo uno y cuándo el otro?", "a": "AWQ es cuantización de solo pesos a 4 bits con grupos y protección de canales importantes; corre en vLLM con kernels como Marlin, bueno para servir a muchas personas con batching continuo. GGUF es el formato de llama.cpp, un solo archivo portable (CPU, Metal, CUDA), con recetas k-quant que mezclan 4 y 6 bits; ideal para una máquina y para equipos chicos. Se comparan midiendo en la misma GPU, con el mismo examen."},
        {"q": "¿Qué es --gpu-memory-utilization en vLLM y por qué no lo pones en 1.0?", "a": "La fracción de toda la memoria de la GPU que vLLM se presupuesta para pesos, activaciones y KV cache; lo que no son pesos ni programa se vuelve KV cache. Si la GPU la comparte otro proceso (el escritorio de Windows, otro modelo), con 1.0 no queda margen: o no arranca o el otro proceso se queda sin memoria."},
        {"q": "Mides un modelo y el examen sale mucho peor de lo esperado. ¿Qué revisas antes de culpar a la cuantización?", "a": "Que la plantilla de chat y el modo de razonamiento sean los mismos que en la referencia (Qwen3 piensa por omisión), max_tokens, temperatura y semilla, que el examen sea el mismo archivo (su hash), y que la medición sea del modelo que creo (el id servido). Luego comparo contra la versión de 16 bits con la misma configuración."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/gpu-casa-cuantizar/CLAUDE.md",
    "guiado": "content/estaciones/gpu-casa-cuantizar/prompts/guiado.md",
    "solo": "content/estaciones/gpu-casa-cuantizar/prompts/solo.md",
    "romper_ayuda": "content/estaciones/gpu-casa-cuantizar/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/gpu-casa-cuantizar/prompts/romper-solo.md",
}

(APP / "content/estaciones/gpu-casa-cuantizar.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
