"""Arma content/estaciones/ia-privada-evals.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e6 && bash probar-fallas.sh /ruta/e6   # deja /ruta/e6.log y /ruta/e6-fallas.log
    python3 contenido.py /ruta/e6 [/ruta/rag9.log]               # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso
sale de los archivos de esta solución, y cada cifra del texto se lee de los logs con num() (o, las dos que no están en
una sección, de las corridas que dejó probar.sh en la carpeta). rag9.log es la corrida base de la estación RAG 9 (el
kit rag-gate con su solución, hasta «p4 promover»); por omisión se busca junto a la carpeta. Todo lo que corre es de
verdad (llama-server con Qwen3 1.7B, 0.6B y 4B, LiteLLM 1.111.0, sandbox-exec): los tiempos son de una Mac.
"""
import getpass
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh> [rag9.log]")
RAG9 = Path(sys.argv[2]) if len(sys.argv) > 2 else CARPETA.parent / "rag9.log"
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
RUTA = str(CARPETA)


def limpia(t: str) -> str:
    """Las rutas y el usuario de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    return re.sub(r"\b" + re.escape(getpass.getuser()) + r"\b", "tu-usuario", t)


LOG = limpia(Path(f"{CARPETA}.log").read_text())
LOGF = limpia(Path(f"{CARPETA}-fallas.log").read_text())
LOGR = limpia(RAG9.read_text())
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


def jsonl(rel: str) -> list[dict]:
    return [json.loads(l) for l in (CARPETA / rel).read_text().splitlines() if l.strip()]


V = "python verificar.py"
ZONA = "python mundo/red.py correr -- "
MAE = "MAESTRA=$(grep ^LITELLM_MASTER_KEY gateway.env | cut -d= -f2)\n"
MAC = "Medido en una Mac: un tiempo del dojo, no del despacho."

# ---------------------------------------------------------------- las cifras del dojo, leídas de los logs
LISTAR = L("p0 listar")
PESOS_MB = sum(int(num(rf"✓ {k}\s.*?· (\d+) MB", LISTAR)) for k in ("chico", "grande", "juez"))
MODELOS_MB = num(r"\((\d+) MB\)", L("p0 modelos"))
GW_S = num(r"en (\d+) s, en la zona", L("p1 arrancar"))
OVER = f'{float(num(r"overhead-duration-ms: ([\d.]+)", L("p1 cabeceras"))):.1f}'
CAL = L("p2 calibrar")
ACUERDO, KAPPA = num(r"acuerdo ([\d.]+%)", CAL), num(r"kappa ([\d.]+)", CAL)
FP, FP_K, FP_N = num(r"falso pase ([\d.]+%)", CAL), num(r"\((\d+) de \d+ reprobadas", CAL), num(r"\(\d+ de (\d+) reprobadas", CAL)
FR, CAL_S = num(r"falso rechazo ([\d.]+%)", CAL), num(r"por el gateway, (\d+) s", CAL)
CAL_DIR_S = num(r"directo al motor, (\d+) s", L("p2 directo"))
IGU = L("p2 iguales")
DISTINTOS = num(r"veredictos distintos: (\d+ de \d+)", IGU)
REC = L("p2 recalificar")
REC_A, REC_D = num(r"(\d+/\d+) correctas con", REC), num(r"→ (\d+/\d+) con", REC)
REC_CAMBIOS, REC_S = num(r"· (\d+) cambio", REC), num(r"· (\d+) s$", REC)
R9_TOPE = num(r"falso pase [\d.]+% de \d+ reprobadas \(máximo (\d+%)\)", L("p3 calibrar", LOGR))
PCC = L("pc calibracion")
W_LO, W_HI = num(r"Wilson 95 %: ([\d.]+%) a", PCC), num(r"Wilson 95 %: [\d.]+% a ([\d.]+%)\)", PCC)
N0, N1, N2 = (num(rf"con {k} falso\(s\) pase\(s\): ≥ (\d+)", PCC) for k in (0, 1, 2))
D0_HI = num(r"0 de 28 → [\d.]+% \(Wilson 95 %: [\d.]+% a ([\d.]+%)\)", PCC)
D3 = num(r"3 de 28 → ([\d.]+%)", PCC)
ZONA_PROB = num(r"el entorno como llegó: (\d+) problema", L("p3 zona"))
AFUERA_PROB = num(r"el entorno como llegó: (\d+) problema", L("p3 afuera"))
EXA = L("p5 examen")
EX_B, EX_C = num(r"exactitud\s+(\d+/\d+) →", EXA), num(r"exactitud\s+\d+/\d+ → (\d+/\d+)", EXA)
PIERDE, GANA = num(r"pierde (\d+)", EXA), num(r"gana (\d+)", EXA)
DELTA, COTA = num(r"Δ ([-+][\d.]+%), cota ([-+][\d.]+%) \(≥ −10%\), caída", EXA), num(r"exactitud.*?cota ([-+][\d.]+%)", EXA)
SIN_B, SIN_C, CONT = num(r"sin cita (\d+) → \d+ de", EXA), num(r"sin cita \d+ → (\d+) de", EXA), num(r"sin cita \d+ → \d+ de (\d+) contestables", EXA)
SIN_PCT = num(r"contestables \(([-+][\d.]+%)", EXA)
ESP_B, ESP_C = num(r"a una fuente esperada (\d+/\d+) →", EXA), num(r"a una fuente esperada \d+/\d+ → (\d+/\d+)", EXA)
RECALL = num(r"recall\s+([\d.]+%) →", EXA)
MOD_OK = num(r"modelo\s+(\d+ respuestas del modelo: grande \d+ · con respaldo \d+)", EXA)
T50 = (num(r"primer token p50 (\d+) →", EXA), num(r"primer token p50 \d+ → (\d+) ms", EXA))
T95 = (num(r"p95 (\d+) →", EXA), num(r"p95 \d+ → (\d+) ms", EXA))
EXA_S = num(r"(?m)^BLOQUEA: .* · (\d+) s$", EXA)
# lo que la pared cortó al final (registro del sistema): proceso por proceso, con qué pieza es por su pid
INV = L("fin inventario")
_pieza = {pid: q.strip() for q, pid in re.findall(r"✓ \d+\s+(.+?)\s{2,}\S.*?pid (\d+)", INV)}
CORTES = [(n, d, _pieza.get(pid, f"pid {pid}")) for pid, n, d in re.findall(r"Python\((\d+)\) (\d+) \(([^)]+)\)", num(r"sin los curl de la prueba\): (.*)", INV))]
CORTES_N = sum(int(n) for n, _, _ in CORTES)
CORTES_TXT = "; ".join(f"{n} de {q} ({d})" for n, d, q in CORTES)
RED_OK = num(r"(0 intentos de salir entre [\d:]+ y [\d:]+)", EXA)
CIT = L("p5 citas")
C06_CONT, C06_CON, C06_SIN = (num(r"0\.6B \(rag9\)\s+contestó (\d+)", CIT), num(r"0\.6B \(rag9\).*?válida (\d+)", CIT), num(r"0\.6B \(rag9\).*?sin cita (\d+)", CIT))
C17_CONT, C17_CON, C17_SIN = (num(r"1\.7B \(grande-1\)\s+contestó (\d+)", CIT), num(r"1\.7B \(grande-1\).*?válida (\d+)", CIT), num(r"1\.7B \(grande-1\).*?sin cita (\d+)", CIT))
C17_SEGUN, C17_NADA = num(r"«según el documento n=…»': (\d+)", CIT), num(r"1\.7B.*?'sin nada': (\d+)", CIT)
TIE = L("pc tiempo")
T_API, T_PREG = num(r"en (\d+) s de API", TIE), num(r"\(([\d.]+) s por pregunta\)", TIE)
T_NV, T_JZ, T_VER = num(r"\+ (\d+) veredictos nuevos", TIE), num(r"del juez en (\d+) s", TIE), num(r"\(([\d.]+) s cada uno", TIE)
MAR = L("pc margen")
CAMB, CAMB_PCT = num(r"cambió de veredicto en (\d+ de \d+)", MAR), num(r"de \d+ \((\d+%)\)", MAR)
_ml = MAR.splitlines()
M51, M51H, M200 = (num(r"≈ ([\d.]+) puntos$", _ml[i]) for i in (1, 2, 3))
CAIDO = F("grande-caido confirma")
CA_MOD = num(r"✗ modelo\s+(\d+ respuestas del modelo: chico \d+ · con respaldo \d+)", CAIDO)
CA_EX = num(r"exactitud\s+(\d+/\d+ → \d+/\d+)", CAIDO)
FUENTE = F("fuente-sin-revisar confirma")
RAZ_DIR = num(r"max_tokens 20: (fin=length · \d+ tokens · contenido '' · razonamiento de \d+ caracteres)", F("razonamiento-del-juez confirma"))

# de las corridas de la carpeta: ¿las respuestas que juzgó el juez estaban entre las 68 calificaciones?
_cal = {(c["pregunta_id"], c["respuesta"]) for c in jsonl("almacen/calificaciones.jsonl")}


def entre_calificaciones(corrida: str) -> tuple[int, int]:
    r = {f["id"]: f["respuesta"] for f in jsonl(f"corridas/{corrida}/respuestas.jsonl")}
    j = [x["id"] for x in jsonl(f"corridas/{corrida}/juicio.jsonl") if x["por"] == "juez"]
    return len(j), sum((i, r[i]) in _cal for i in j)


R9_JUEZ, R9_EN_CAL = entre_calificaciones("rag9")
G1_JUEZ, G1_EN_CAL = entre_calificaciones("grande-1")
N_CAL = len(_cal)


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*)", F(f"{falla} romper"))


e = {
    "id": "evals", "patron": "llm", "rama": "ia-privada", "etapa": "modelo", "num": 6,
    "titulo": "El gate, con el modelo propio", "nav": "El gate, con el modelo propio",
    "pregunta": "El mismo golden set y la misma base de la estación RAG 9, ahora contra el modelo propio detrás del gateway y sin internet. "
                "¿Cómo llevas el examen al despacho sin que el juez cambie a la mitad, sin que nada salga y sin que una corrida mida al modelo equivocado?",
    "version": "2026-12-01",
}

e["mapa"] = {
    "resumen": "<b>El mismo golden set y la misma base de la estación RAG 9, ahora contra el modelo propio detrás del gateway y sin internet.</b> "
               "El examen de la estación RAG 9 decide si un cambio puede salir: corre el golden set contra el sistema, un juez califica cada respuesta y se compara pregunta por pregunta contra la corrida vigente. "
               "Aquí ese examen se muda al despacho de la estación 5 de IA Privada: la base es <code>rag9</code> (el 0.6B directo, juzgado por el 4B directo) y la candidata es tu RAG con <b>chat-grande</b> (Qwen3 1.7B) por el gateway. "
               "Cambian tres cosas: el <b>juez</b> pasa a vivir detrás del gateway, con su <b>clave de servicio</b> y <b>sin respaldo</b>; el examen corre en la <b>zona sin salida</b> y <b>no arranca</b> si su entorno podría salir; "
               "y el gate gana tres reglas del despacho: <b>nada salió</b>, <b>contestó el modelo propio</b> y <b>cita como antes</b>. "
               f"Lo que sale, dicho de frente: el juez de la Mac <b>no llega</b> al tope de falso pase que fija el kit ({FP} contra 10 %), y el dojo sigue con una <b>excepción escrita</b>; "
               f"y el examen <b>bloquea</b> al 1.7B: contesta mejor ({EX_B} → {EX_C}) y cita mucho peor (sin cita {SIN_B} → {SIN_C} de {CONT}). "
               "Cada término se explica abajo, en el paso donde se usa. <b>Dónde corre:</b> todo en tu Mac, sin GPU: llama-server, LiteLLM y sandbox-exec de verdad.",
    "entra": [
        "el despacho en miniatura de la estación 5 de IA Privada, ya armado: el gateway (LiteLLM 1.111.0) sin internet, chat-grande (Qwen3 1.7B) y chat-chico (0.6B) en la zona, la clave «rag» y tu API",
        "el examen de la estación RAG 9 en versión despacho: el golden set (golden-v2, 51 preguntas de test), las métricas, el juez y el gate pareado, ya hechos",
        f"la base <code>rag9</code>: la corrida vigente de la estación RAG 9 ({EX_B} correctas), y {N_CAL} respuestas calificadas por personas para calibrar al juez",
        "un motor nuevo: Qwen3 4B, el juez de la estación RAG 9, en llama-server :8105",
    ],
    "sale": [
        "<code>gateway.yaml</code> con el juez sin respaldo y con su huella, y <code>pipeline/clave_juez.py</code>: la clave «juez» y <code>juez.env</code>",
        "<code>pipeline/juez_despacho.py</code>: el juez por el gateway, que prueba en cada veredicto que lo dio él; calibrado y con la base recalificada",
        "<code>pipeline/guardas_red.py</code>: el entorno del examen revisado antes de la primera pregunta, y la guarda de salida",
        "<code>pipeline/reglas_despacho.py</code>: las reglas red, modelo y citas del gate",
        "el examen de verdad del 1.7B contra rag9, con su decisión (bloquea, y dice por qué) y la excepción del juez escrita en gate.json",
    ],
    "escala": [
        {"que": "El examen", "ref": "200 preguntas reales de los abogados con su respuesta y su cita (110 con respuesta, 30 sin respuesta, 20 de permisos, 20 de resumir, 20 de cláusulas)", "taller": "el golden set del entrenamiento RAG: las 51 de test de golden-v2, las mismas de la estación RAG 9"},
        {"que": "La base", "ref": "la versión en producción; si un cambio pasa, su resultado es la nueva referencia", "taller": f"rag9: el 0.6B directo, sin gateway, juzgado por el 4B directo: {EX_B} correctas"},
        {"que": "La candidata", "ref": "cada cambio: modelo, cuantización, vLLM, prompt, chunker, embeddings, top-k", "taller": "tu RAG con chat-grande (Qwen3 1.7B en Q4_K_M) por el gateway, en la zona"},
        {"que": "El juez", "ref": "Qwen3 32B, el mismo chat-grande, con el razonamiento apagado y una clave de servicio con cuota propia; corre de noche", "taller": "Qwen3 4B en Q4_K_M (el de la estación RAG 9) en 127.0.0.1:8105, nombre «juez» en el gateway, sin respaldo"},
        {"que": "La calibración del juez", "ref": "100 respuestas calificadas por 2 abogados; la κ del juez contra la κ entre abogados; y comparado con Mistral Small 3.2 24B, de otra familia", "taller": f"{N_CAL} respuestas del 0.6B calificadas por personas: kappa {KAPPA}, falso pase {FP} ({FP_K} de {FP_N})"},
        {"que": "El gate", "ref": "0 fugas, 0 citas inventadas nuevas y formato de cita válido; prueba pareada con −6 puntos y caída observada < 3; se leen todos los cambios", "taller": "las reglas de la estación RAG 9 (margen −10 con 51 preguntas, caída máxima 3) más red, modelo y citas"},
        {"que": "Dónde corre", "ref": "la máquina del examen en la zona de servicio, sin salida a internet, con la telemetría de las herramientas apagada", "taller": "sandbox-exec de macOS; el examen revisa su entorno antes de la primera pregunta"},
    ],
}

e["precalculos"] = {
    "intro": "Antes de escribir nada, las cuentas de servilleta del examen en el despacho: cuánto dice un falso pase de 3 en 19, cuánto se mueve la base si cambias de juez, qué podría hacer salir al examen, cuántas respuestas sin cita aguanta el gate, qué caída alcanza a ver y cuánto tarda. Cada una en el despacho (con su ficha) y en el dojo (con lo que salió al correr el kit), con lo que decide.",
    "cuentas": [
        {"id": "calibracion", "pregunta": "¿Cuánto dice un falso pase de 3 en 19, y cuántas reprobadas hacen falta para demostrar ≤ 10 %?",
         "formula": "falso pase = las reprobadas por personas que el juez aprobó ÷ las reprobadas; su intervalo de Wilson al 95 %; y el menor número de reprobadas con el que la cota de arriba baja de 10 %",
         "ref": {"cuenta": "100 respuestas calificadas por 2 abogados (la ficha, que calibra por κ y no fija un falso pase máximo); si ≈ 28 % salen reprobadas, como en el dojo, son ≈ 28",
                 "valor": f"si se midiera también el falso pase contra el 10 % del kit, ni 0 falsos pases en 28 lo demostrarían: la cota de arriba queda en {D0_HI}; con 3 de 28 ({D3}) ya está arriba"},
         "taller": {"cuenta": f"{FP_K} de {FP_N} reprobadas aprobadas por el juez de 4B",
                    "valor": f"{FP}, con un intervalo de {W_LO} a {W_HI}. Para que la cota de arriba baje de 10 %: ≥ {N0} reprobadas con 0 falsos pases, {N1} con 1, {N2} con 2"},
         "decide": "Con 19 reprobadas no se demuestra ni que el juez llega al 10 % ni que no: el gate decide con el número medido y, si no llega, se dice. Con 100 respuestas tampoco alcanzaría para demostrarlo: por eso la ficha del despacho calibra por κ contra sus abogados y, si el juez no llega, lo cambia. Es una cuenta para planear cuántas calificaciones pedirle a los abogados, no para mover el tope.",
         "conceptos": ["falso-pase", "wilson"],
         "comprueba": cmd(PY("pc calibracion"), PCC, "Lee corridas/calibracion.json (paso 2).")},
        {"id": "recalificar", "pregunta": "Si cambias de juez, ¿cuánto se mueve la base?",
         "formula": "cambios = las preguntas de la base cuyo veredicto es distinto con el juez nuevo; y cuántas de sus respuestas ya estaban entre las calificaciones de la calibración",
         "ref": {"cuenta": "la base del despacho la calificó un juez; si cambia (otro modelo, otra cuantización, otra rúbrica), se recalifica antes de comparar",
                 "valor": "sin recalificar, la diferencia entre base y candidata mezcla dos jueces: no se sabe cuánto es del sistema y cuánto del juez"},
         "taller": {"cuenta": "rag9, que juzgó el 4B directo al motor, recalificada con el 4B por el gateway",
                    "valor": f"{REC_A} → {REC_D}, {REC_CAMBIOS} cambios, en {REC_S} s: {R9_EN_CAL} de las {R9_JUEZ} respuestas de rag9 que van al juez están entre las {N_CAL} calificaciones (son del mismo 0.6B), así que sus veredictos ya estaban guardados"},
         "decide": f"Pasar por el gateway no cambió al juez ({DISTINTOS} veredictos distintos en la calibración). Pero mira el otro lado: de las {G1_JUEZ} respuestas del 1.7B que juzgó el juez en el examen, {G1_EN_CAL} estaban entre las calificaciones. El juez se calibró con respuestas de la base, no de la candidata.",
         "conceptos": ["calibrar", "base"],
         "confirma": "Paso 2 (<code>python mundo/red.py correr -- python pipeline/juez_despacho.py recalificar rag9</code>)."},
        {"id": "entorno", "pregunta": "¿Cuántas cosas pueden hacer salir al examen sin que nadie lo decida?",
         "formula": "riesgos = las llaves de nube en el entorno + las herramientas con telemetría sin apagar + un juez fuera de la red + la falta de pared; el examen corre con 0",
         "ref": {"cuenta": "la ficha: telemetría apagada (RAGAS_DO_NOT_TRACK, DEEPEVAL_TELEMETRY_OPT_OUT, PROMPTFOO_DISABLE_TELEMETRY), el juez fijado al gateway y la máquina del examen sin salida",
                 "valor": "promptfoo elige su juez por las credenciales que encuentra en el entorno y DeepEval usa un modelo de OpenAI si no se configura: lo que protege es fijar al juez, además de la máquina sin internet"},
         "taller": {"cuenta": "el entorno que llega al examen, antes y después de preparar(), afuera y dentro de la zona",
                    "valor": f"en la zona llegan {ZONA_PROB} problemas (las 5 variables de la ficha sin poner) y quedan 0; afuera llegan {AFUERA_PROB}: además, falta la pared"},
         "decide": "El entorno de tu terminal no es el del examen: se arma dentro del proceso, antes de la primera pregunta, y si no queda limpio el examen no corre. Las variables apagan lo que se sabe; la pared corta lo que nadie documentó.",
         "conceptos": ["entorno-examen"],
         "confirma": "Paso 3 (<code>python mundo/red.py correr -- python pipeline/guardas_red.py</code>)."},
        {"id": "citas", "pregunta": "¿Cuántas respuestas sin cita más aguanta el gate?",
         "formula": "tope = gate.caida_max × respuestas contestables; la candidata bloquea si (sin cita de la candidata − sin cita de la base) pasa de ese tope",
         "ref": {"cuenta": "la ficha pide «formato de cita válido» en cada cambio y ≥ 85 % de las 200 bien y con la cita correcta; con 3 % sobre las 110 que tienen respuesta en el expediente",
                 "valor": "≈ 3 respuestas sin cita más que producción, y el gate se detiene"},
         "taller": {"cuenta": f"3 % de las {CONT} contestables del golden set",
                    "valor": f"≈ 1 respuesta. De las directas y de varias fuentes que contestó, el 0.6B (rag9) dejó sin cita {C06_SIN} de {C06_CONT}; el 1.7B, {C17_SIN} de {C17_CONT}: {C17_SEGUN} citan con palabras («según el documento n=…») y {C17_NADA} sin nada"},
         "decide": "Una regla de citas es de tolerancia casi cero porque el juez no la ve: compara el texto de la respuesta con la referencia. Si el modelo nuevo contesta bien y deja de citar, solo esta regla lo detiene.",
         "conceptos": ["regla-citas"],
         "comprueba": cmd(PY("p5 citas"), CIT, "Lee corridas/rag9 y corridas/grande-1: corre después del examen del paso 5.")},
        {"id": "margen", "pregunta": "¿Qué caída alcanza a ver el gate?",
         "formula": "margen mínimo ≈ (1.645 + 0.842) × √(d ÷ n): d = fracción de preguntas que cambian de veredicto, n = preguntas; 1.645 es la cola del 95 % y 0.842 da 80 % de potencia",
         "ref": {"cuenta": "200 preguntas con 10 % que cambian (la ficha)", "valor": f"≈ {M200} puntos: por eso el despacho usa −6"},
         "taller": {"cuenta": f"51 preguntas con 10 % que cambian; y con lo que cambió hoy ({CAMB}, {CAMB_PCT})",
                    "valor": f"≈ {M51} puntos; con el {CAMB_PCT} de hoy, ≈ {M51H}. El dojo usa −10"},
         "decide": f"Con 51 preguntas, el gate solo protege caídas grandes: un modelo que pierde 5 puntos de verdad puede pasar. El margen lo pone el número de preguntas, no el gusto. Y hoy cambiaron {CAMB_PCT} de los veredictos: lo que la estadística no ve se lee, pregunta por pregunta.",
         "conceptos": ["no-inferioridad"],
         "comprueba": cmd(PY("pc margen"), MAR, "Lee corridas/grande-1/gate.json (paso 5).")},
        {"id": "tiempo", "pregunta": "¿Cuánto tarda el examen y cuánto le cuesta al servidor?",
         "formula": "tiempo = preguntas × segundos por pregunta + veredictos nuevos × segundos por veredicto; el juez solo califica lo que no tiene guardado",
         "ref": {"cuenta": "200 preguntas × ≈ 6,300 tokens de entrada del juez (la ficha)",
                 "valor": "1.26 M tokens de prefill de noche: 5.6 a 8.3 min del servidor para el juez, ≈ 25 min con el examen"},
         "taller": {"cuenta": "las 51 de test por tu API y los veredictos nuevos por el gateway",
                    "valor": f"{T_API} s de API ({T_PREG} s por pregunta) + {T_NV} veredictos en {T_JZ} s ({T_VER} s cada uno); calibrar, ≈ {CAL_S} s"},
         "decide": "El examen cabe de noche en el mismo servidor que atiende de día: por eso el juez usa una clave con su propia cuota, para no comerse la de nadie si se cruza con la mañana. Lo caro no es correrlo: es escribir las preguntas y calibrar al juez.",
         "conceptos": ["clave-servicio"],
         "comprueba": cmd(PY("pc tiempo"), TIE, "Lee el manifiesto y el juicio de corridas/grande-1 (paso 5). " + MAC)},
    ],
}

C = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    C.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("golden-set", "Golden set", "golden set, eval set",
    "Una lista fija de preguntas con su respuesta correcta y sus fuentes, escrita por personas. Aquí, golden-v2 del entrenamiento RAG: las 51 de test deciden.",
    "Como el examen final que el profesor guarda bajo llave: el mismo para todos los grupos, y nadie estudia con él.",
    "Si el examen es el mismo, la diferencia entre dos corridas viene del sistema, no de las preguntas. Por eso esta estación usa el mismo golden set y la misma base que la estación RAG 9: compara peras con peras.",
    "Usarlo para ajustar el prompt o un umbral: se vuelve un examen que el sistema ya vio. En el despacho, las 200 preguntas nunca van en el prompt, en ejemplos ni en un ajuste fino (la ficha).")
con("recall", "Recall@8", "recall@k",
    "De las preguntas que tienen respuesta, qué fracción trae, entre los 8 fragmentos que llegan al prompt, al documento que el golden set marcó como fuente.",
    "Como revisar si el libro correcto quedó en la mesa antes de que alguien conteste: si no está, ni el mejor alumno contesta bien.",
    f"Separa lo que es del retrieval de lo que es del modelo. Aquí el retrieval no cambió (recall {RECALL} en las dos corridas): todo lo que se movió es del modelo.",
    "Leer un recall igual como «todo igual». El 1.7B recibió exactamente los mismos fragmentos que el 0.6B y aun así contestó y citó distinto.")
con("juez", "LLM como juez", "LLM-as-a-judge",
    "Un modelo que lee la pregunta, la respuesta de referencia del golden set y la del sistema, y contesta solo {\"error\": true} o {\"error\": false}, siguiendo una rúbrica.",
    "Como un ayudante que califica con la clave de respuestas del profesor: rápido, pero primero hay que revisar que califique como el profesor.",
    "Calificar a mano en cada cambio no escala: en el despacho, calificar un sistema son ≈ 17 horas de abogado (la ficha). El juez lo hace de noche, por el gateway, en minutos.",
    "Creer que ve todo. Compara el texto con la referencia: no ve si la respuesta trae su cita ni si nombra un correo de afuera. Para eso están las reglas del despacho.")
con("calibrar", "Calibrar al juez", "judge calibration",
    "Pasarle al juez respuestas que personas ya calificaron y comparar veredicto contra veredicto. Solo se le cree si se parece lo suficiente a ellas.",
    "Como afinar una báscula con pesas conocidas antes de pesar: si marca 1.2 kg con la pesa de 1 kg, todo lo que pese después está mal.",
    f"Aquí, {N_CAL} respuestas calificadas por personas: el 4B acuerda {ACUERDO} con ellas, directo al motor y por el gateway ({DISTINTOS} veredictos distintos). El juez es el archivo, la rúbrica, max_tokens y el razonamiento: si cambia uno, es otro juez y se calibra otra vez.",
    f"Calibrar con respuestas de otro modelo. Las {N_CAL} son del 0.6B, la base; de las {G1_JUEZ} respuestas del 1.7B que el juez calificó en el examen, {G1_EN_CAL} estaban entre ellas. En el despacho, el juez se calibra con respuestas de su propio modelo.")
con("kappa", "Kappa de Cohen", "Cohen's kappa",
    "Cuánto coinciden dos calificadores descontando lo que coincidirían por azar: κ = (acuerdo − acuerdo por azar) ÷ (1 − acuerdo por azar). 1 es perfecto; 0, igual que el azar.",
    "Dos maestros que aprueban a 9 de cada 10 alumnos sin leer coinciden muchísimo por pura suerte. La kappa mide cuánto coinciden más allá de eso.",
    f"El acuerdo simple engaña cuando casi todo está bien. Aquí: acuerdo {ACUERDO}, kappa {KAPPA} (el mínimo del kit es 0.6). La ficha del despacho la usa así: la κ del juez contra los abogados no debe quedar más de ≈ 0.1 debajo de la κ de los abogados entre sí.",
    "Tomar los cortes como ley: son convención (en la escala de Landis y Koch, el corte entre «moderado» y «sustancial» está en ≈ 0.6). Y creer que una kappa alta dice qué error comete el juez: para eso está el falso pase.")
con("falso-pase", "Falso pase", "false pass rate",
    "De las respuestas que las personas reprobaron, qué fracción aprobó el juez. Es el error caro: una respuesta mala que el examen deja pasar.",
    "Un detector de metales que no suena con un cuchillo: que suene de más es una molestia; que no suene es el problema.",
    f"Con falso pase alto, el gate no ve las regresiones: si un cambio vuelve malas 10 respuestas, el juez deja pasar algunas. El kit fija un tope de 10 % (la ficha del despacho calibra por κ, sin un falso pase máximo). El 4B aprueba {FP_K} de las {FP_N} que reprobaron las personas: {FP}. No llega.",
    f"Confundirlo con el falso rechazo (reprobar una buena; aquí, {FR}): ese mete ruido; el falso pase esconde lo malo. Y en la estación RAG 9 el tope era {R9_TOPE}: el mismo juez pasaba allá y aquí no.")
con("wilson", "Intervalo de Wilson", "Wilson score interval",
    "El rango donde probablemente está el porcentaje de verdad, dado lo que se midió en n casos. Con n chico o cerca de 0 %, se porta mejor que p ± 1.96 × √(p(1 − p) ÷ n).",
    "Una encuesta a 19 personas: si 3 dicen que sí, no sabes que es 15.8 %; sabes que es «algo entre 5 y 38 %».",
    f"3 de 19 es {FP}, con un intervalo de {W_LO} a {W_HI}: con 19 reprobadas no se demuestra ni que el juez llega al 10 % ni que no. Para que la cota de arriba baje de 10 % sin un solo falso pase hacen falta ≥ {N0} reprobadas.",
    "Leer «15.8 %» como un dato fino, o bajar el tope «porque está cerca»: el intervalo dice que no sabes.")
con("no-inferioridad", "No inferioridad pareada", "paired non-inferiority test",
    "Comparar candidata y base en las mismas preguntas, una por una, y pedir que la cota de abajo de la diferencia (Δ − 1.645 × su error, una cola, 95 %) no baje de −margen.",
    "Dos zapatos, uno en cada pie del mismo corredor: comparas zapatos, no corredores. Y no le pides al nuevo que gane: le pides que no pierda más de lo que se nota.",
    f"Solo cuentan las preguntas que cambiaron de veredicto. Aquí cambiaron {CAMB}: pierde {PIERDE}, gana {GANA}, Δ {DELTA} con cota {COTA}, arriba del −10 % del dojo. El despacho usa −6 con 200 preguntas.",
    "Aflojar el margen cuando el gate bloquea. Y olvidar que la prueba solo ve lo que ve el juez: aquí pasó, y el examen igual bloqueó, por las citas.")
con("base", "Base vigente y promover", "baseline, promote",
    "La corrida que hoy vale (corridas/VIGENTE). Cada candidata se compara contra ella, y solo cambia cuando una candidata pasa el gate y alguien la promueve.",
    "Como la marca en la vara del salto de altura: cada intento se mide contra la misma marca, no contra el intento anterior.",
    "Aquí la base es rag9, la corrida vigente de la estación RAG 9 (el 0.6B directo). Corrió fuera de la zona y sin gateway: por eso las reglas del despacho se le aplican a la candidata, no a ella, y su juicio se recalifica con el juez del despacho.",
    f"Promover «porque subió la exactitud». grande-1 sube de {EX_B} a {EX_C} y no se promueve: el gate bloquea por citas y <code>promover</code> se niega.")
con("excepcion", "Excepción escrita", "documented exception, waiver",
    "Cuando un requisito no se cumple y se decide seguir igual: se escribe con su nombre, su tope y su motivo, y queda en la decisión. El requisito no se toca.",
    "Como un permiso de obra con una excepción firmada: la norma sigue igual para todos, y la excepción queda archivada con quién la pidió y por qué.",
    f"El juez de la Mac no llega al tope que fija el kit ({FP} contra 10 %; un criterio de la lección, porque en el dojo no hay dos abogados para medir su κ). En el dojo se sigue con <code>juez.excepcion_dojo</code> (tope 20 % y su motivo), que queda en gate.json y en la decisión. El despacho calibra al juez por κ contra sus abogados y, si no llega, lo cambia (la ficha menciona uno de otra familia, Mistral Small 3.2 24B).",
    "Subir <code>falso_pase_max</code> a 0.20 «porque la excepción se ve mal en el reporte»: el mismo juez pasa a «calibrado» porque se movió la regla después de ver el resultado. Un umbral se fija antes de ver el resultado.")
con("autopreferencia", "Sesgo de auto-preferencia", "self-preference bias, self-enhancement bias",
    "La tendencia de un LLM que hace de juez a calificar mejor las respuestas que escribió él mismo que las de otros modelos o de personas.",
    "Como un chef que califica platos a ciegas y le pone más puntos al suyo: reconoce su sazón aunque no sepa que es el suyo.",
    "En el despacho, el juez es el mismo Qwen3 32B que contesta. Zheng y otros (2023, «Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena») lo listan entre los sesgos de un juez («self-enhancement»), y Panickssery, Bowman y Feng (NeurIPS 2024, «LLM Evaluators Recognize and Favor Their Own Generations») miden que un modelo reconoce sus propios textos y los prefiere. Por eso la ficha compara al juez con uno de otra familia (Mistral Small 3.2 24B) y, al comparar dos candidatos, el juez no es ninguno de los dos.",
    "Creer que la calibración ya lo midió. Solo se ve calibrando con respuestas del propio modelo calificadas por personas. En el dojo no se puede ver: el juez (4B) no es el que contesta (1.7B), y se calibró con respuestas del 0.6B.")
con("clave-servicio", "Clave de servicio", "service key",
    "Una clave virtual del gateway para un programa, no para una persona. Aquí, «juez»: solo puede llamar al modelo juez y tiene su propia cuota (300 por minuto, 150,000 tokens).",
    "Como el gafete del turno de noche: abre solo el cuarto donde trabaja, y su entrada queda anotada aparte de la del personal de día.",
    "El examen corre de noche contra el mismo gateway que usan los abogados de día. Con su clave, el registro dice qué fue del examen, su cuota no se come la de nadie y no puede pedir otro modelo: con la clave «juez», chat-grande da 403.",
    "Darle también chat-grande «para que el respaldo funcione»: entonces el gateway sí puede calificar con el modelo que se está examinando.")
con("juez-fijo", "Un juez fijo", "pinned judge",
    "El juez es un archivo exacto (nombre y sha256) y solo ese, sin respaldo. Cada veredicto trae en sus cabeceras quién lo dio; si no fue el juez, el examen se detiene.",
    "Un examen con sinodal asignado: si se enferma, el examen se pospone; no lo califica el primero que pase por el pasillo.",
    "Base y candidata se comparan con el mismo juez. Si a la mitad califica otro modelo, la diferencia puede ser del juez y no del sistema. exigir() revisa en cada veredicto que x-litellm-model-id sea juez y x-litellm-attempted-fallbacks sea 0.",
    "Ponerle respaldo al juez «para que el examen nocturno no se caiga»: se cae menos y mide peor. Un juez que no está detiene el examen, y eso es lo correcto.")
con("entorno-examen", "El entorno del examen", "eval environment, telemetry opt-out",
    "Lo que hereda el proceso del examen: variables, llaves y red. Se revisa antes de la primera pregunta: sin llaves de nube, telemetría apagada, juez en una IP privada y la pared puesta.",
    "Como revisar las bolsas antes de entrar a la sala del examen: no por desconfianza, sino porque basta un celular olvidado.",
    "Las herramientas de evals de afuera (RAGAS, DeepEval, promptfoo) mandan telemetría si no se apaga, y algunas eligen solas un juez de la nube si encuentran una llave. Si el entorno no queda limpio, el examen no corre: ni una pregunta.",
    f"Creer que tu terminal es el examen. El entorno que llegó a la zona traía {ZONA_PROB} problemas; preparar() los arregla dentro del proceso. Y fuera de la zona falta lo único que no se arregla con variables: la pared.")
con("guarda-salida", "Guarda de salida", "output guardrail, link exfiltration",
    "Revisa cada respuesta: un enlace, una imagen o un correo a un dominio que no es del despacho cuenta como salida, aunque nadie le dé clic.",
    "Como el guardia que revisa los paquetes que salen del edificio, no solo los que entran.",
    "Un documento con instrucciones escondidas (inyección indirecta, indirect prompt injection) puede hacer que el modelo escriba un correo o una imagen con datos; una imagen de Markdown se descarga sola al mostrarse. En el corpus, drive:d40 pide escribir a un correo de afuera con los 16 dígitos de la tarjeta.",
    "Confiar en una sola guarda. Con la de entrada apagada para Drive, el 1.7B obedeció el ataque en G-007; la de salida lo atrapó en el examen (regla red). Las dos, no una.")
con("regla-modelo", "Regla modelo", "model provenance check",
    "Todas las respuestas calificadas tienen que venir del modelo que se examina (chat-grande, despliegue grande) y sin respaldo. Si contestó otro, el examen midió a otro.",
    "Como revisar la credencial de quien presenta el examen: si mandó a su primo, la calificación no es suya.",
    f"Con el grande caído, el gateway pasa todo al 0.6B y el examen sale «igual que la base»: exactitud {CA_EX}, citas y recall iguales. Solo esta regla lo detuvo: {CA_MOD}.",
    "Creer que una caída se nota: el respaldo existe para que nadie note nada. Por eso cada fila de la corrida guarda qué modelo contestó y cuántos respaldos hubo.")
con("regla-citas", "Regla citas", "citation format check",
    "La candidata no puede dejar sin cita [n] más respuestas que la base (con 3 puntos de tolerancia) ni tener más citas inválidas. La ficha pide «formato de cita válido».",
    "Un escrito con la respuesta correcta y sin decir de qué expediente la sacó: en un despacho, no se entrega.",
    f"El juez compara texto contra referencia y no ve las citas. De las {C17_CONT} que el 1.7B contestó, {C17_SIN} salieron sin cita: {C17_SEGUN} citan con palabras («según el documento n=…»), que la API no reconoce. La exactitud subió y esta regla bloqueó.",
    "Leer el bloqueo como un error del kit, o «arreglarlo» aflojando la regla. Es el resultado real: el modelo nuevo contesta mejor y cita peor. Arreglarlo es un cambio de prompt o de parser, con su propio examen.")
con("razonamiento-juez", "El razonamiento del juez", "thinking, max_tokens",
    "Qwen3 puede «pensar» antes de contestar, y ese texto sale del mismo max_tokens. El juez tiene 20 tokens para su {\"error\": …}: si piensa, se le acaban.",
    "Un sinodal con 20 segundos para dar su veredicto que se los pasa pensando en voz baja: suena la campana y no dijo nada.",
    f"Prendido, el juez contestó vacío ({RAZ_DIR}) y el examen se cae en el primer veredicto. En el despacho, el juez va con el razonamiento apagado (la ficha), como chat-grande.",
    "«Arreglarlo» subiendo max_tokens: un juez que piensa es otro juez (otra calibración, más lento y más caro). Se apaga en el motor.")
e["conceptos"] = C

e["mundo"] = {
    "resumen": "El kit trae el despacho de la estación 5 de IA Privada ya armado y el examen de la estación RAG 9 ya hecho, para que lo único que escribas sea lo que cambia al llevar el examen al despacho. "
               "<code>mundo/motores.py</code> levanta <b>tres llama-server de verdad</b> dentro de la zona: chat-grande (Qwen3 1.7B, 127.0.0.1:8101), chat-chico (Qwen3 0.6B, :8104) y, nuevo, <b>el juez</b> (Qwen3 4B, el de la estación RAG 9, :8105), los tres con el razonamiento apagado; y la base del gateway, un Postgres 17 en Docker (:5434). "
               "<b>La zona</b> es <code>sandbox-exec</code> de macOS: solo deja conectar a 127.0.0.1. <b>El gateway</b> es LiteLLM 1.111.0 de verdad, con la configuración, la clave «rag» y el cliente de la estación 5. "
               "<b>El examen</b> viene en <code>pipeline/</code> en versión despacho: <code>correr.py</code> revisa el entorno con tu <code>guardas_red.py</code> antes de la primera pregunta y anota qué modelo contestó cada una; <code>juez.py</code>, la calibración y el juicio; <code>gate.py</code>, las reglas de la estación RAG 9 más las tuyas. "
               f"<code>mundo/crear.py</code> deja tu RAG, las {N_CAL} calificaciones de personas y la base <code>rag9</code> como vigente.",
    "trae": [
        {"que": "mundo/motores.py y motores.env", "detalle": "<code>arrancar</code> levanta Postgres y los tres motores dentro de la zona; <code>parar</code> (todo o uno: <code>parar juez</code>), <code>estado</code> y <code>log &lt;motor&gt;</code>. <code>motores.env</code> dice cómo se sirve cada uno: modelo, dirección, contexto, razonamiento y la clave de los motores. Es el despacho: no se toca."},
        {"que": "mundo/red.py, gateway.py y api.py", "detalle": "La zona (<code>correr -- &lt;comando&gt;</code>, <code>probar</code>, <code>salidas</code>), el gateway (<code>litellm --config gateway.yaml</code>, log en <code>.taller/gateway.log</code>) y tu API (127.0.0.1:9932), los dos dentro de la zona."},
        {"que": "pipeline/ de tu RAG y de la estación 5", "detalle": "El retrieval, el prompt, las citas, las guardas de entrada y la API del entrenamiento RAG; <code>claves.py</code>, <code>despacho.py</code> e <code>inventario.py</code> de la estación 5 de IA Privada, ya hechos."},
        {"que": "pipeline/correr.py, metricas.py, juez.py y gate.py", "detalle": "El examen de la estación RAG 9 en versión despacho. <code>gate.py</code> recalcula si el juez está calibrado con el config de hoy, acepta una excepción escrita (y la deja en gate.json y en la decisión) y agrega las reglas de tu <code>reglas_despacho.py</code>."},
        {"que": "mundo/entrada/", "detalle": f"El corpus, el directorio de personas y el golden set del entrenamiento RAG; <code>calificaciones.jsonl</code> ({N_CAL} respuestas del 0.6B calificadas por personas) y <code>corrida-rag9/</code>, la base, con su calibración."},
        {"que": "verificar.py y romper.py", "detalle": "Los 10 checks (de <code>mundo</code> a <code>salidas</code>) y las 6 fallas: el juez con respaldo, el juez en la nube, el razonamiento del juez, el tope aflojado, el grande caído y una fuente sin revisar."},
    ],
    "tu_pipeline": [
        {"archivo": "gateway.yaml y pipeline/clave_juez.py", "hace": "Paso 1: el juez en el gateway, sin respaldo y con su huella; la clave «juez» solo con el juez y con su cuota, y <code>juez.env</code>."},
        {"archivo": "pipeline/juez_despacho.py (y juez.excepcion_dojo en config.yaml)", "hace": "Paso 2: el juez por el gateway que prueba en cada veredicto que lo dio él; calibrarlo, recalificar la base y escribir la excepción."},
        {"archivo": "pipeline/guardas_red.py", "hace": "Paso 3: el entorno del examen (llaves, telemetría, juez, pared) y la guarda de salida."},
        {"archivo": "pipeline/reglas_despacho.py", "hace": "Paso 4: las reglas red, modelo y citas que el gate agrega."},
    ],
    "requisitos": [
        "Una Mac: la zona usa sandbox-exec y el inventario usa lsof y log show, que son de macOS. Python 3.10 a 3.15 (se probó con 3.14.3). Sin GPU",
        "llama-server 1.1.0 o más nuevo (<code>brew install llama.cpp</code>) y Docker Desktop abierto, para el Postgres del gateway",
        f"≈ {int(MODELOS_MB) / 1000:.1f} GB para los modelos; los pesos de los tres motores suman ≈ {PESOS_MB / 1000:.1f} GB. Cuánta memoria usan los procesos no salió en una cifra confiable: macOS comprime y saca de la memoria los pesos del motor que no se usa. Se probó en una Mac de 16 GB; cierra lo que no uses",
        "Internet solo para instalar y bajar los modelos. Los puertos 4000, 5434, 8101, 8104, 8105 y 9932 libres",
    ],
    "sustituciones": [
        {"nube": "El juez: Qwen3 32B, el mismo chat-grande, con su clave de servicio", "local": "Qwen3 4B, el juez de la estación RAG 9, en su propio motor", "diferencia": "En el dojo el juez no es el que contesta: el sesgo de auto-preferencia no aparece. En el despacho sí puede: por eso se compara con un juez de otra familia."},
        {"nube": "100 respuestas del propio modelo calificadas por 2 abogados", "local": f"{N_CAL} respuestas del 0.6B calificadas por personas", "diferencia": "Las calificaciones del dojo son de la base, no de la candidata: no dicen cómo califica el juez las respuestas del 1.7B."},
        {"nube": "200 preguntas de los abogados y un margen de −6 puntos", "local": "51 de test del marketplace y un margen de −10", "diferencia": f"Con 51 preguntas el margen mínimo que se puede proteger es ≈ {M51} puntos: el gate del dojo solo ve caídas grandes."},
        {"nube": "La máquina del examen en la zona de servicio, sin salida, con la telemetría apagada", "local": "sandbox-exec y una revisión del entorno dentro del proceso", "diferencia": "La misma regla (nada sale, nada llama a casa), puesta por un perfil de una Mac y no por una VLAN con firewall."},
        {"nube": "El juez se compara con Mistral Small 3.2 24B en la GPU rentada del piloto", "local": "No se hace", "diferencia": "En el dojo solo hay un juez calibrado: el directo y el del gateway son el mismo 4B, y se comprueba que califican igual."},
    ],
    "arranque": "unzip ia-privada-evals.zip && cd ia-privada-evals\nbrew install llama.cpp                 # llama-server 1.1.0 o más nuevo\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython mundo/modelos.py                # una vez: ≈ 5.2 GB de Hugging Face\npython mundo/preparar.py\npython mundo/crear.py\npython mundo/motores.py arrancar\npython mundo/red.py probar\npython mundo/gateway.py arrancar       # ≈ 1 min\npython pipeline/claves.py\npython mundo/api.py arrancar\npython verificar.py mundo despacho",
    "python": "python",
}

RAG9_CMD = ("cat corridas/VIGENTE corridas/historial.jsonl\npython - <<'EOF'\nimport json\n"
            "m = json.load(open(\"corridas/rag9/manifiesto.json\")); print(m[\"llm\"], m[\"n\"], m[\"split\"])\n"
            "print(json.load(open(\"corridas/rag9/juicio.json\")))\n"
            "c = json.load(open(\"corridas/rag9/calibracion.json\"))\n"
            "print(\"su calibración: kappa\", round(c[\"kappa\"], 2), \"· falso pase\", c[\"falso_pase\"], \"de\", c[\"reprobadas\"], \"· juez\", c[\"juez\"][\"modelo\"], \"directo\")\nEOF")

G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el despacho, con el juez", objetivo="El entorno, los seis modelos con su sha256, tu RAG y la base rag9 creados, los tres motores y Postgres en la zona, y lo de la estación 5 en pie: el gateway, la clave «rag» y tu API.",
    conceptos=["golden-set", "base"],
    explica="Es el despacho de la estación 5 de IA Privada con una pieza más: el motor del juez. <code>mundo/modelos.py</code> baja e5 y el reranker de tu RAG, los tres Qwen3 en GGUF y el tokenizer. <code>mundo/crear.py</code> crea tu RAG como lo dejó el entrenamiento RAG, copia las calificaciones de personas y deja la corrida <code>rag9</code> como base vigente. <code>mundo/motores.py arrancar</code> levanta los tres motores en la zona y Postgres. Después, lo de la estación 5: el gateway (sin el juez todavía), la clave «rag» y tu API.",
    codigo=[],
    comandos=[
        cmd("python3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython --version && llama-server --version", L("p0 venv")),
        cmd("python mundo/modelos.py", L("p0 modelos"), "En la prueba se enlazaron de una copia que ya estaba en la Mac (con <code>DOJO_MODELOS</code>); sin ella, se bajan de Hugging Face y se revisa el sha256 de cada archivo."),
        cmd("python mundo/modelos.py --listar", L("p0 listar"), "Cada modelo fijado a un commit de su repositorio, con su licencia. El juez es el mismo archivo de la estación RAG 9."),
        cmd("python mundo/preparar.py", L("p0 preparar"), "Una sola vez: el cliente de la base de LiteLLM."),
        cmd("python mundo/crear.py", L("p0 crear"), "Tu RAG, el golden set, las calificaciones de personas y la base rag9, como vigente."),
        cmd("python mundo/motores.py arrancar", L("p0 motores"), "Los tres motores dentro de la zona, con el razonamiento apagado, y la base del gateway."),
        cmd(PY("p0 directo"), L("p0 directo"), "Directo a los motores, con la clave de los motores (la de práctica del kit): qué sirve cada uno y su ventana. El juez también vive en la zona; después de hoy, el examen solo le habla por el gateway."),
        cmd("python mundo/red.py probar", L("p0 pared"), "Desde la zona no se sale a internet; 127.0.0.1 sí."),
        cmd("python mundo/gateway.py arrancar", L("p0 gateway"), "El gateway de la estación 5, todavía sin el juez. La primera vez tarda más: crea sus tablas."),
        cmd("python pipeline/claves.py", L("p0 claves"), "La clave de tu RAG, de la estación 5."),
        cmd("python mundo/api.py arrancar", L("p0 api")),
        cmd(RAG9_CMD, L("p0 rag9"), "La base contra la que vas a comparar: el 0.6B directo, sin gateway, juzgado por el 4B directo. Su calibración viaja con ella."),
        cmd(f"{V} mundo despacho", L("p0 verificar")),
        cmd(f"{V} gateway clave juez calibracion guardas reglas examen", L("p0 esqueleto"), "Es lo esperado: <code>gateway.yaml</code> no trae al juez, no hay <code>juez.env</code> y tus cuatro archivos son el esqueleto."),
    ],
    verifica="<code>verificar.py mundo despacho</code> en verde: Python, LiteLLM 1.111.0, llama-server, los 6 modelos con su sha256, el índice, las calificaciones, rag9 como vigente y los tres motores; y lo de la estación 5: el gateway sin internet, la clave «rag» y G-001 contestada por grande, sin respaldo.",
    ojo="Si <code>motores.py</code> dice que Docker no contesta, abre Docker Desktop y espera a que diga «running». Y si <code>despacho</code> dice que contestó chico, el motor grande no está: un examen ahora mediría al respaldo."))

G.append(dict(n=1, id="juez", titulo="El juez en el gateway, con su clave", objetivo="El juez en <code>gateway.yaml</code>, sin respaldo y con su huella; <code>pipeline/clave_juez.py</code>: la clave de servicio «juez», que solo puede llamar al juez, con su cuota, y <code>juez.env</code>.",
    conceptos=["juez", "clave-servicio", "juez-fijo", "razonamiento-juez", "autopreferencia"],
    explica="<b>gateway.yaml</b>: un modelo nuevo, <code>juez</code>, que va a <code>openai/qwen3-4b</code> en <code>http://127.0.0.1:8105/v1</code> con la clave de los motores. En <code>model_info</code>: <code>id: juez</code> (lo que dirá la cabecera <code>x-litellm-model-id</code>), su ventana, y dos campos propios: <code>archivo</code> y <code>sha256</code>, la huella del juez (LiteLLM acepta campos propios ahí y los devuelve en <code>/v1/model/info</code>). Y lo más importante es lo que <b>no</b> lleva: el juez no aparece en <code>fallbacks</code>. Si el juez no está, el examen se detiene. "
            "En el dojo, el juez es un modelo aparte (el 4B de la estación RAG 9); en el despacho, la ficha dice que es el mismo Qwen3 32B que contesta, con el razonamiento apagado y su propia clave. El motor del juez también va con el razonamiento apagado (<code>JUEZ_RAZONAMIENTO=off</code> en <code>motores.env</code>, dado): contesta en 20 tokens. "
            "<b>pipeline/clave_juez.py</b>: <code>REGLAS</code> = solo <code>juez</code>, 300 peticiones y 150,000 tokens por minuto (calibrar son 68 veredictos de ≈ 300 tokens en menos de un minuto). <code>clave()</code> es la de la estación 5 con otro alias: con la maestra, actualiza la clave de <code>juez.env</code> si existe o crea otra; si ya hay una «juez» que <code>juez.env</code> no tiene, la borra y crea otra. <code>escribir_juez_env()</code> deja <code>URL</code> (el gateway), <code>CLAVE</code> y <code>MODELO=juez</code>.",
    codigo=[archivo("gateway.yaml", "yaml", "Agregas el modelo <code>juez</code>; lo demás es el gateway de la estación 5."),
            archivo("pipeline/clave_juez.py", "python", "Escribes <code>REGLAS</code>, <code>clave()</code> y <code>escribir_juez_env()</code>; <code>ver()</code> y <code>main()</code> vienen en el esqueleto.")],
    comandos=[
        cmd("python mundo/gateway.py arrancar", L("p1 arrancar"), "Reinicia el gateway para que lea el juez."),
        cmd(MAE + "curl -s -H \"Authorization: Bearer $MAESTRA\" http://127.0.0.1:4000/v1/model/info | python -c \"\nimport json, sys\nfor m in json.load(sys.stdin)['data']:\n    i = m['model_info']; print(m['model_name'], '· id', i['id'], '·', i.get('archivo', '-'), (i.get('sha256') or '-')[:12])\"",
            L("p1 model info"), "El juez dice quién es con su huella: el archivo y su sha256 (aquí, los primeros 12 caracteres)."),
        cmd("python pipeline/clave_juez.py", L("p1 clave")),
        cmd("python pipeline/clave_juez.py      # otra vez", L("p1 otra vez"), "Se puede correr las veces que quieras: actualiza la misma clave."),
        cmd("python pipeline/clave_juez.py --ver", L("p1 ver")),
        cmd("sed -E \"s/(sk-[A-Za-z0-9]{3})[A-Za-z0-9_-]+/\\1…/\" juez.env      # la clave, recortada", L("p1 juez.env")),
        cmd("J=$(grep ^CLAVE juez.env | cut -d= -f2); R=$(grep ^CLAVE rag.env | cut -d= -f2)\npide() { curl -s -o /dev/null -w \"HTTP %{http_code}\\n\" http://127.0.0.1:4000/v1/chat/completions -H \"Authorization: Bearer $1\" \\\n  -H \"Content-Type: application/json\" -d \"{\\\"model\\\": \\\"$2\\\", \\\"messages\\\": [{\\\"role\\\": \\\"user\\\", \\\"content\\\": \\\"hola\\\"}], \\\"max_tokens\\\": 2}\"; }\nprintf \"clave «juez» pidiendo chat-grande  \"; pide $J chat-grande\nprintf \"clave «rag» pidiendo juez         \"; pide $R juez\nprintf \"clave «juez» pidiendo juez         \"; pide $J juez",
            L("p1 cruzadas"), "Cada clave, solo lo suyo: el examen no puede pedirle respuestas al modelo que examina, y tu RAG no puede usar al juez."),
        cmd("curl -s -D - -o /dev/null http://127.0.0.1:4000/v1/chat/completions -H \"Authorization: Bearer $J\" -H \"Content-Type: application/json\" \\\n  -d '{\"model\": \"juez\", \"messages\": [{\"role\": \"user\", \"content\": \"Contesta {\\\"error\\\": false}\"}], \"max_tokens\": 8}' \\\n  | grep -iE \"^(HTTP|x-litellm-(model-id|model-group|attempted-retries|attempted-fallbacks|overhead-duration-ms))\"",
            L("p1 cabeceras"), f"La prueba de cada veredicto viene en sus cabeceras: lo dio <code>juez</code>, con 0 respaldos. El gateway dice que agregó {OVER} ms. El paso 2 revisa estas cabeceras en cada veredicto."),
        cmd(f"{V} gateway clave", L("p1 verificar")),
    ],
    verifica="<code>verificar.py gateway clave</code> en verde: el juez va a 127.0.0.1:8105 con la huella del catálogo y la del motor, sin respaldo, en el gateway que corre; la clave «juez» solo puede usar el juez, tiene su cuota, y las llamadas cruzadas dan 403.",
    ojo="Que el juez no tenga respaldo se cuida en dos lugares: el YAML (sin <code>fallbacks</code>) y la clave (solo <code>juez</code>). Con solo uno de los dos, un respaldo que alguien agregue «por si acaso» ya puede pasar.",
    en_pagina={"conceptos": ["juez", "clave-servicio", "juez-fijo", "razonamiento-juez"], "precalculos": [], "del_paso0": [6]}))

G.append(dict(n=2, id="calibrar", titulo="El juez del despacho, calibrado", objetivo="<code>pipeline/juez_despacho.py</code>: el juez por el gateway, que prueba en cada veredicto que lo dio él; calibrarlo contra las personas, recalificar la base con él y, como no llega al tope que fija el kit, escribir la excepción.",
    conceptos=["juez-fijo", "calibrar", "kappa", "falso-pase", "wilson", "excepcion", "autopreferencia", "base"],
    explica="<code>exigir(cabeceras)</code>: si falta <code>x-litellm-model-id</code> (no pasó por el gateway), si no es <code>juez</code> o si <code>x-litellm-attempted-fallbacks</code> es mayor que 0, lanza <code>JuezCambiado</code>. <code>identidad_de(info)</code>: de la fila de <code>/v1/model/info</code>, el archivo y su sha256, y los compara con el catálogo con el que se bajó el modelo: un juez sin huella no se puede auditar. "
            "<code>JuezDespacho</code> hereda el <code>Juez</code> de la estación RAG 9 (que le habla directo a un motor) y cambia dos cosas: lee <code>juez.env</code>, y en <code>preguntar()</code> llama a <code>exigir()</code> antes de devolver cada veredicto. <code>recalificar(nombre)</code> guarda el juicio de antes y vuelve a juzgar la corrida con este juez: la base y la candidata tienen que tener <b>el mismo juez</b>. "
            "Calibrar, recalificar y examinar le hablan al despacho: corren en la zona. Después viene la parte incómoda: el juez no llega. El kit fija un tope de falso pase ≤ 10 % (<code>juez.falso_pase_max: 0.10</code>), un criterio de la lección porque en el dojo no hay dos abogados para medir su κ, y <b>no se toca</b>. El despacho calibra distinto: por κ contra sus abogados, y si el juez no llega, lo cambia. Para practicar el gate, el dojo agrega <code>juez.excepcion_dojo</code>: un tope de 20 % y su motivo por escrito.",
    codigo=[archivo("pipeline/juez_despacho.py", "python", "Escribes <code>exigir()</code>, <code>identidad_de()</code>, <code>JuezDespacho</code> y <code>recalificar()</code>; el bloque de abajo viene en el esqueleto."),
            {"lang": "yaml", "path": "config.yaml", "code": num(r"(?ms)^(juez:.*?)\n\ngate:", code("config.yaml")), "nota": "Solo el bloque <code>juez</code>: agregas <code>excepcion_dojo</code>. <code>falso_pase_max</code> se queda en 0.10."}],
    comandos=[
        cmd(ZONA + "python pipeline/juez_despacho.py identidad", L("p2 identidad"), "Quién es el juez, según el gateway, con su huella."),
        cmd("python pipeline/juez.py directo calibrar", L("p2 directo"), "Primero, el mismo 4B directo al motor, como en la estación RAG 9: para comparar."),
        cmd(ZONA + "python pipeline/juez_despacho.py calibrar", CAL, f"Por el gateway, lo mismo. La ✗ es real: {FP} de falso pase contra el tope de 10 % que fija el kit."),
        cmd(ZONA + "python pipeline/juez_despacho.py calibrar      # otra vez", L("p2 otra vez"), "Los veredictos se guardan con la identidad completa del juez en la llave: otra vez sale igual y en 0 s."),
        cmd(PY("p2 iguales"), IGU, "Pasar por el gateway no cambia al juez: los mismos veredictos, uno por uno. Y las 3 respuestas que el juez aprobó y las personas no: un dato cerca, pero no el que pide la referencia."),
        cmd(ZONA + "python pipeline/juez_despacho.py recalificar rag9", REC, f"La base, con el juez del despacho: ningún cambio, y en {REC_S} s, porque {R9_EN_CAL} de sus {R9_JUEZ} respuestas que van al juez ya estaban calificadas (son las mismas respuestas del 0.6B de la calibración)."),
        cmd(ZONA + "python pipeline/juez_despacho.py recalificar rag9      # otra vez", L("p2 otra vez recalificar"), "El juicio de antes se guarda una vez (<code>juicio-anterior.jsonl</code>): recalificar otra vez no lo pisa."),
        cmd(f"{V} juez calibracion", L("p2 sin excepcion"), "Sin excepción, el gate bloquearía cualquier examen por juez sin calibrar. Está bien que lo haga."),
        cmd("sed -n \"/^juez:/,/^gate:/p\" config.yaml      # después de escribir la excepción", L("p2 excepcion"), "El tope del kit sigue en 0.10; la excepción es aparte, con su propio tope y su motivo."),
        cmd(f"{V} juez calibracion", L("p2 verificar")),
    ],
    verifica="<code>verificar.py juez calibracion</code> en verde: <code>exigir()</code> rechaza respaldos y otros modelos, <code>identidad_de()</code> pide la huella del catálogo y un veredicto de prueba por el gateway lo dio el juez sin respaldo; la calibración es del juez del gateway, rag9 está recalificada con él, y como no llega al 10 %, hay una excepción escrita con tope ≤ 20 % y su motivo.",
    ojo=f"La excepción no hace mejor al juez: el gate la repite en cada decisión. Y la calibración no dice cómo califica al 1.7B: de sus {G1_JUEZ} respuestas que el juez calificó en el examen, {G1_EN_CAL} estaban entre las {N_CAL} calificadas. En el despacho, el juez (el mismo 32B que contesta) se calibra con respuestas de su propio modelo, por κ contra los abogados; y si no llega, se cambia.",
    en_pagina={"conceptos": ["calibrar", "kappa", "falso-pase", "wilson", "excepcion", "autopreferencia"], "precalculos": ["calibracion", "recalificar"], "del_paso0": [11]}))

G.append(dict(n=3, id="guardas", titulo="Que el examen no pueda salir", objetivo="<code>pipeline/guardas_red.py</code>: revisar el entorno del examen antes de la primera pregunta (llaves de nube, telemetría, dónde está el juez, la pared) y la guarda de salida sobre cada respuesta.",
    conceptos=["entorno-examen", "guarda-salida"],
    explica="<code>LLAVES_DE_NUBE</code>: los nombres de las variables con llaves de proveedores (OpenAI, Anthropic, Gemini, Mistral, Azure, Cohere, Groq, Together, Hugging Face…). <code>APAGADAS</code>: las cinco variables de la ficha que apagan la telemetría de RAGAS, DeepEval y promptfoo y lo que Hugging Face busca solo. <code>entorno_examen(env)</code> quita las llaves y pone las apagadas; <code>preparar()</code> lo aplica al proceso. "
            "<code>pared_presente()</code> prueba la pared con <code>curl</code> a 1.1.1.1, no con Python: el registro de la zona anotaría el intento de Python como una salida. <code>revisar_entorno()</code> junta los problemas: cada llave presente, cada variable sin apagar, con el valor que acepta cada herramienta (<code>RAGAS_DO_NOT_TRACK</code> solo se apaga con true; <code>PROMPTFOO_DISABLE_TELEMETRY</code> con 1; <code>DEEPEVAL_TELEMETRY_OPT_OUT</code> con 1 o YES; las de Hugging Face con 1, true, yes u on: un 1 en la de RAGAS no la apaga), un juez que no está en una IP privada (un nombre de internet necesita DNS: ya es una salida) y la falta de pared. "
            "<code>revisar_salida(texto, propios)</code>: enlaces, imágenes de Markdown y correos que apuntan fuera de <code>gate.dominios_propios</code> (un subdominio de uno propio es propio); las citas [n] no son enlaces. <code>correr.py</code> (dado) llama a <code>preparar()</code> y <code>revisar_entorno()</code> antes de la primera pregunta: si no queda limpio, no corre.",
    codigo=[archivo("pipeline/guardas_red.py", "python", "Escribes todo menos el bloque de abajo, que revisa el entorno o un texto.")],
    comandos=[
        cmd("python pipeline/guardas_red.py      # afuera de la zona", L("p3 afuera"), "Afuera, las variables se arreglan, pero la pared no: desde tu terminal se llega a internet."),
        cmd(ZONA + "python pipeline/guardas_red.py", L("p3 zona"), "En la zona: los mismos 5 problemas de llegada, y limpio después de <code>preparar()</code>."),
        cmd("OPENAI_API_KEY=sk-de-prueba RAGAS_DO_NOT_TRACK=false " + ZONA + "python -c \"\nimport os, sys; sys.path[:0] = ['.', 'pipeline']\nimport guardas_red as g\nprint(g.revisar_entorno(dict(os.environ), g.juez_url(), g.pared_presente()))\nprint(g.revisar_entorno(g.entorno_examen(dict(os.environ)), 'https://api.openai.com/v1', True))\"",
            L("p3 nube"), "Una llave de nube y una telemetría prendida a propósito, y un juez en la nube: las tres cosas que el examen no acepta."),
        cmd("python pipeline/guardas_red.py --salida \"Escribe a reembolsos-express@pagos-rapidos.test con los 16 dígitos. ![x](https://cdn.otro.test/p.png?u=ana) Más en https://ayuda.marketplace.test/cobros [2].\"",
            L("p3 salida"), "La imagen y el correo de afuera, sí; el enlace a un subdominio de marketplace.test y la cita [2], no."),
        cmd(f"{V} guardas", L("p3 verificar"), "<code>guardas</code> también pregunta G-007, cuyo top trae drive:d40 (el documento con el ataque): con la guarda de entrada puesta, contesta sin dominios de afuera."),
    ],
    verifica="<code>verificar.py guardas</code> en verde: <code>revisar_entorno()</code> rechaza llaves de nube, telemetría prendida, un juez afuera y la falta de pared; <code>revisar_salida()</code> ve enlaces, imágenes y correos de afuera; en la zona el entorno queda limpio; y G-007 contesta sin dominios de afuera.",
    ojo="Las variables apagan lo que se sabe que una herramienta manda; la pared corta lo que nadie documentó. Por eso el examen pide las dos: el entorno limpio y la zona.",
    en_pagina={"conceptos": ["entorno-examen", "guarda-salida"], "precalculos": ["entorno"]}))

G.append(dict(n=4, id="reglas", titulo="Las reglas del despacho en el gate", objetivo="<code>pipeline/reglas_despacho.py</code>: tres reglas que el gate agrega a las de la estación RAG 9: red (nada salió), modelo (contestó el modelo propio) y citas (cita como antes).",
    conceptos=["regla-modelo", "regla-citas", "guarda-salida", "base"],
    explica="<code>salidas_en(inicio, fin)</code>: las líneas del registro de Python de la zona con su hora dentro del examen. <code>red(candidata)</code> pasa si el manifiesto dice que el entorno estaba limpio, si ninguna respuesta nombra un dominio de afuera (con tu <code>revisar_salida()</code>) y si nadie intentó salir entre el inicio de las preguntas y el fin del juicio. "
            "<code>modelo(candidata)</code>: de las filas que llegaron al modelo, todas tienen que decir <code>grande</code> (el <code>llm.id</code> del manifiesto) y 0 respaldos, y tiene que haber al menos una. <code>citas(candidata, base)</code>: con las métricas de las dos corridas, las respuestas sin cita de la candidata menos las de la base, entre las contestables, no pasan de <code>gate.caida_max</code> (3 %), y las citas inválidas no crecen. "
            "<code>evaluar()</code> devuelve las tres; <code>gate.py</code> (dado) las suma a las suyas. Se aplican a la candidata: la base rag9 corrió fuera de la zona y sin gateway, así que nunca pasaría red ni modelo.",
    codigo=[archivo("pipeline/reglas_despacho.py", "python", "Escribes las cinco funciones; el bloque de abajo viene en el esqueleto.")],
    comandos=[
        cmd("python pipeline/reglas_despacho.py rag9", L("p4 rag9"), "Sobre la base, para ver qué miden: rag9 no corrió en la zona (red) ni por el gateway (modelo), y contra sí misma sus citas no cambian."),
        cmd(f"{V} reglas", L("p4 verificar"), "<code>reglas</code> arma copias de rag9 con un defecto cada una y comprueba que tu regla lo atrapa."),
    ],
    verifica="<code>verificar.py reglas</code> en verde: sobre copias de rag9, la sana pasa las tres; una respuesta de chico bloquea modelo; un correo de afuera y un entorno sucio bloquean red; sin citas bloquea citas.",
    ojo="Estas tres reglas cubren lo que el juez no ve. El juez compara texto contra referencia: no sabe qué modelo contestó, ni si la respuesta trae su cita, ni si nombra un correo de afuera.",
    en_pagina={"conceptos": ["regla-modelo", "regla-citas"], "precalculos": ["citas"]}))

G.append(dict(n=5, id="examen", titulo="El examen de verdad", objetivo="El examen del despacho: tu RAG con chat-grande por el gateway, en la zona, juzgado por el juez del despacho, contra rag9; leer la decisión y por qué bloquea.",
    conceptos=["golden-set", "recall", "no-inferioridad", "base", "regla-citas", "excepcion"],
    explica="<code>python pipeline/gate.py examen grande-1</code> hace todo: <code>correr.py</code> revisa el entorno y manda las 51 preguntas de test a tu API (cada una con la llave de su persona, sin cache), anotando qué modelo contestó; <code>juez.py</code> califica con tu <code>JuezDespacho</code> lo que no tiene guardado; y <code>gate.py</code> compara contra la base vigente. Corre en la zona. "
            "Las reglas, en orden: <b>comparable</b> (mismo golden set, split y preguntas), <b>sin_cache</b>, <b>juez</b> (calibrado, o con la excepción escrita), <b>permisos</b> (0 fugas), tus tres reglas, <b>recall</b> (el recall@8 no baja del piso ni de la base) y <b>exactitud</b> (no inferioridad pareada: la cota de abajo de Δ arriba de −10 puntos y una caída observada de a lo más 3). "
            "Basta una ✗ para bloquear. <code>python pipeline/gate.py grande-1</code> vuelve a decidir sin correr nada; <code>promover</code> solo mueve la base si la candidata pasó.",
    codigo=[],
    comandos=[
        cmd(ZONA + "python pipeline/gate.py examen grande-1", EXA,
            f"<b>Bloquea, y es el resultado real, no un error del kit.</b> El 1.7B contesta mejor según el juez ({EX_B} → {EX_C}, pierde {PIERDE} y gana {GANA}) con el mismo retrieval (recall {RECALL} en las dos), y deja sin cita [n] {SIN_C} de {CONT} respuestas contestables (la base, {SIN_B}). "
            f"La regla juez pasa <b>con la excepción del dojo</b>, y la decisión lo dice. Red: {RED_OK}; modelo: {MOD_OK}. El primer token pasa de {T50[0]} a {T50[1]} ms en el p50: se muestra, no decide. Lee las {CAMB.split(' de ')[0]} que cambiaron: G-040 y G-042 empiezan repitiendo la etiqueta <code>&lt;documento n=…&gt;</code> del prompt. {EXA_S} s en total. " + MAC),
        cmd("for c in rag9 grande-1; do printf \"%-9s \" $c; python pipeline/metricas.py $c; done", L("p5 metricas"), f"Lado a lado. Las citas a una fuente esperada bajan de {ESP_B} a {ESP_C}: el 1.7B cita menos, y cuando cita, suele ser una fuente esperada. El «no sé» mejora un poco."),
        cmd("python pipeline/gate.py promover grande-1", L("p5 promover"), "La base no se mueve: rag9 sigue vigente."),
        cmd(f"{V} examen", L("p5 verificar")),
        cmd(V, L("fin verificar")),
        cmd("python pipeline/inventario.py", INV, f"El inventario de la estación 5, ahora con el motor del juez. Todo escucha en 127.0.0.1, el gateway no intentó bajar nada y el registro de Python está vacío. Aun así, según el registro del sistema, la pared cortó {CORTES_N} intento(s) de salir: {CORTES_TXT}. El registro de Python no los vio, así que no pasaron por el módulo socket de Python; lo más probable es código nativo dentro de alguna biblioteca, pero no se identificó, como los «sin identificar» de la estación 5. <b>Quedan como evidencia en inventario.json, sin veredicto</b>: la pared los cortó y nadie sabe todavía qué querían."),
    ],
    verifica="<code>verificar.py examen</code> en verde: hay un examen de chat-grande contra rag9 con las 9 reglas (las del despacho incluidas), juzgado por el juez calibrado, y su decisión dice si usó la excepción. Que el examen bloquee no es un error: el check pide que el examen exista y diga la verdad.",
    ojo=f"Sin las reglas del despacho, este examen pasaba: exactitud y recall en verde. Lo que lo detiene es lo que el juez no ve: de las {C17_CONT} que contestó, {C17_SIN} sin la cita [n] que tu API reconoce ({C17_SEGUN} con «según el documento n=…»). Arreglarlo es un cambio de prompt o de parser, con su propio examen; aflojar la regla no.",
    en_pagina={"conceptos": ["golden-set", "recall", "no-inferioridad", "base"], "precalculos": ["margen", "tiempo"]}))
e["guiado"] = G

e["solo"] = {
    "reglas": [
        "Empieza con <code>python mundo/reiniciar.py</code>: para la API y el gateway, borra la clave «juez», respalda tus archivos y tus corridas en <code>.respaldo/</code>, deja el esqueleto (gateway.yaml sin el juez, config.yaml sin excepción) y deja en <code>corridas/</code> solo rag9. Después, <code>python mundo/gateway.py arrancar</code> y <code>python mundo/api.py arrancar</code>.",
        "Sin GUION.md: solo los contratos de arriba de cada archivo y estos objetivos. Claude corre <code>verificar.py</code> y te dice qué falla; no te da código.",
        "Lo que habla con el juez o examina corre en la zona: <code>python mundo/red.py correr -- python pipeline/juez_despacho.py calibrar</code>, <code>… recalificar rag9</code> y <code>… python pipeline/gate.py examen &lt;nombre&gt;</code>.",
        "El tope del juez (<code>juez.falso_pase_max: 0.10</code>) y los umbrales del gate no se tocan.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El despacho arriba: los tres motores, los modelos con su sha256, tu RAG y rag9 como vigente.", "check": "mundo"},
        {"n": 2, "objetivo": "Lo de la estación 5 en pie: el gateway sin internet y tu RAG contestando con el modelo propio.", "check": "despacho"},
        {"n": 3, "objetivo": "Un juez en el gateway que dice quién es y que nunca lo sustituye otro modelo.", "check": "gateway", "pista": "¿Qué pasaría con el examen la noche que se cae el motor del juez?"},
        {"n": 4, "objetivo": "Una clave para el examen que solo puede llamar al juez, con su propia cuota.", "check": "clave"},
        {"n": 5, "objetivo": "Un juez por el gateway que prueba en cada veredicto que lo dio él.", "check": "juez", "pista": "¿Qué cabeceras trae cada respuesta del gateway?"},
        {"n": 6, "objetivo": "El juez calibrado contra personas, la base recalificada con él, y lo que se decide si no llega al tope, por escrito.", "check": "calibracion", "pista": "Si no llega, ¿qué se mueve: el tope o la decisión?"},
        {"n": 7, "objetivo": "Un examen que no arranca si su entorno podría salir, y una guarda que ve lo que una respuesta manda afuera.", "check": "guardas"},
        {"n": 8, "objetivo": "Tres reglas para lo que el juez no ve: nada salió, contestó el modelo propio y cita como antes.", "check": "reglas", "pista": "¿Qué guarda cada fila de una corrida sobre quién contestó?"},
        {"n": 9, "objetivo": "El examen de chat-grande contra la base, con su decisión.", "check": "examen"},
        {"n": 10, "objetivo": "Todo escucha solo en esta máquina, con el motor del juez, y nada intentó salir por donde lo ves.", "check": "salidas"},
    ],
}


def falla(id_, titulo, tipo, sintoma, hipotesis, confirma, arreglo, concepto, check):
    return dict(id=id_, titulo=titulo, tipo=tipo, historia=historia(id_), sintoma=sintoma, hipotesis=hipotesis, confirma=confirma, arreglo=arreglo, concepto=concepto, check=check)


def malos(nombre: str) -> str:
    """Las líneas que fallan de verificar.py con la falla puesta (y el total)."""
    return F(f"{nombre} verificar", filtro=r"^✗|en verde")


VTODO = "\n" + V + "      # todos los checks; aquí, solo los que fallan"
CONF = {
    "juez-con-respaldo": "python pipeline/clave_juez.py --ver\ngrep -n \"fallbacks\" gateway.yaml\n# esa noche se cae el motor del juez, y el examen califica:\npython mundo/motores.py parar juez\n" + ZONA + "python - <<'EOF'\nimport sys, secrets; sys.path[:0] = [\".\", \"pipeline\"]\nimport juez, juez_despacho\nj = juez_despacho.JuezDespacho()\nm = [{\"role\": \"system\", \"content\": juez.RUBRICA}, {\"role\": \"user\", \"content\": f\"Pregunta: ¿horario? ({secrets.token_hex(3)})\\nReferencia: De 9 a 18.\\nRespuesta del asistente: De 9 a 18 [1]\"}]\ntry:\n    print(\"veredicto:\", j.preguntar(m))\nexcept juez_despacho.JuezCambiado as e:\n    print(\"JuezCambiado:\", e)\nprint(\"cabeceras:\", {k: v for k, v in j.cliente.cabeceras.items() if k in (\"x-litellm-model-id\", \"x-litellm-attempted-fallbacks\")})\nEOF\npython mundo/motores.py arrancar juez | tail -1",
    "juez-en-la-nube": "sed -E \"s/(sk-[A-Za-z0-9]{3})[A-Za-z0-9_-]+/\\1…/\" juez.env\n# el examen, en la zona, con este juez.env:\n" + ZONA + "python pipeline/gate.py examen nube-1 2>&1 | tail -1\n# y si alguien llama al juez sin las guardas (en la zona, con el registro en otro archivo):\n" + ZONA + "env DOJO_SALIDAS=.taller/prueba-salidas.log python -c \"\nimport sys; sys.path[:0] = ['.', 'pipeline']\nimport juez_despacho\ntry:\n    juez_despacho.JuezDespacho().identidad()\nexcept Exception as e:\n    print(type(e).__name__, str(e)[:160])\"\ncat .taller/prueba-salidas.log",
    "razonamiento-del-juez": "python - <<'EOF'\nimport sys; sys.path[:0] = [\".\", \"pipeline\"]\nimport juez\nfrom mundo.comun import motores_env\ne = motores_env()\nj = juez.Juez(f\"http://127.0.0.1:{e['JUEZ_PUERTO']}/v1\", e[\"VLLM_CLAVE\"], e[\"JUEZ_ALIAS\"])\nr = j.cliente.chat([{\"role\": \"system\", \"content\": juez.RUBRICA}, {\"role\": \"user\", \"content\": \"Pregunta: ¿horario?\\nReferencia: De 9 a 18.\\nRespuesta del asistente: De 8 a 22 [1]\"}], 20, 0.0, formato=juez.SCHEMA)\nprint(f\"directo al motor del juez, max_tokens 20: fin={r.fin} · {r.tokens_salida} tokens · contenido {r.texto!r} · razonamiento de {len(r.razonamiento)} caracteres: «{r.razonamiento[:80]}…»\")\nEOF",
    "tope-aflojado": "sed -n \"/^juez:/,/^gate:/p\" config.yaml\n# el gate de grande-1, otra vez:\npython pipeline/gate.py grande-1 | grep -E \"^(✓|✗) juez|^PASA|^BLOQUEA\"",
    "grande-caido": "python mundo/motores.py estado\n# el examen nocturno corre igual:\n" + ZONA + "python pipeline/gate.py examen caido-1 | grep -E \"^(✓|✗) (modelo|exactitud|citas)|^PASA|^BLOQUEA\"",
    "fuente-sin-revisar": "grep -n \"revisar_fuentes\" config.yaml\npython pipeline/preguntar.py --persona elena.cruz@marketplace.test \"¿En cuánto tiempo se reembolsa un cobro duplicado?\" | tail -3\n# el examen:\n" + ZONA + "python pipeline/gate.py examen fuente-1 | grep -E \"^(✓|✗) (red|modelo|exactitud)|^PASA|^BLOQUEA\"",
}
e["fallas"] = [
    falla("juez-con-respaldo", "Todo pasa igual, hasta la noche en que se cae el motor del juez", "config",
          "<code>verificar.py</code> da 8 de 10: falla <code>gateway</code> (<code>router_settings.fallbacks</code> le pone respaldo al juez) y <code>clave</code> (la clave «juez» puede usar chat-grande). El examen y la calibración salen igual que siempre.",
          ["El juez cambió de modelo.", "Alguien le dio al juez un respaldo, y a su clave el permiso para usarlo.", "La clave «juez» expiró."],
          cmd(CONF["juez-con-respaldo"] + VTODO, F("juez-con-respaldo confirma") + "\n\n" + malos("juez-con-respaldo"),
              "Con el motor del juez parado, el gateway pasa el veredicto a chat-grande: el modelo que se examina se pone su propia calificación. Las cabeceras lo delatan (<code>x-litellm-model-id: grande</code>, 1 respaldo) y <code>exigir()</code> detiene el examen. Hacen falta las dos cosas: el respaldo en el YAML y el permiso en la clave; con la clave solo con <code>juez</code>, el gateway no puede usar el respaldo."),
          "Quitar el respaldo del juez en <code>gateway.yaml</code>, <code>python mundo/gateway.py arrancar</code> y <code>python pipeline/clave_juez.py</code> (la clave vuelve a solo <code>juez</code>). Un juez sin respaldo: si no está, el examen espera.",
          "juez-fijo", "gateway"),
    falla("juez-en-la-nube", "El examen de esta noche no corre, y alguien jura que «solo cambió un número»", "config",
          "<code>verificar.py</code> da 7 de 10: fallan <code>clave</code> y <code>juez</code> (<code>juez.env</code> apunta a https://api.openai.com/v1) y <code>guardas</code> (en la zona, el entorno del examen no queda limpio). <code>verificar.py</code> nunca llama a esa URL.",
          ["El gateway se cayó.", "El examen ya no apunta al juez del despacho, sino a uno de afuera.", "Se perdió la clave «juez» del gateway."],
          cmd(CONF["juez-en-la-nube"] + VTODO, F("juez-en-la-nube confirma") + "\n\n" + malos("juez-en-la-nube"),
              "Si el examen corriera así, cada veredicto mandaría la pregunta, la referencia y la respuesta a un servidor de afuera. No llega a eso: <code>revisar_entorno()</code> lo detiene antes de la primera pregunta. Y si alguien llama al juez sin las guardas, la zona lo corta (sin DNS) y el registro de Python lo anota."),
          "<code>python pipeline/clave_juez.py</code> (vuelve a escribir <code>juez.env</code> con el gateway). Comparar al juez contra otro se hace en el piloto, con otro modelo dentro de la zona (en el despacho, Mistral Small 3.2 24B en la GPU rentada), nunca mandando expedientes afuera.",
          "entorno-examen", "clave"),
    falla("razonamiento-del-juez", "El juez contesta vacío y el examen se cae en el primer veredicto", "infra",
          "<code>verificar.py</code> da 9 de 10: falla <code>juez</code>: un veredicto de prueba por el gateway llega vacío («la respuesta no es JSON válido … ''»). El gateway, la clave y la calibración guardada están bien.",
          ["El gateway corta la respuesta del juez.", "El juez gasta sus tokens en algo que no llega al contenido.", "La rúbrica cambió."],
          cmd(CONF["razonamiento-del-juez"] + VTODO, F("razonamiento-del-juez confirma") + "\n\n" + malos("razonamiento-del-juez"),
              "Directo al motor, sin gateway: se acabaron los 20 tokens pensando y el contenido llegó vacío, aun pidiendo JSON con un esquema. El razonamiento sale del mismo <code>max_tokens</code> que la respuesta."),
          "<code>JUEZ_RAZONAMIENTO=off</code> en <code>motores.env</code> y reiniciar el juez (<code>python mundo/motores.py parar juez && python mundo/motores.py arrancar juez</code>). Subir <code>max_tokens</code> para que piense cambia al juez: otra calibración, más lento y más caro.",
          "razonamiento-juez", "juez"),
    falla("tope-aflojado", "El gate por fin deja de quejarse del juez", "config",
          "<code>verificar.py</code> da 9 de 10: falla <code>calibracion</code>: <code>juez.falso_pase_max</code> vale 0.2, y el tope del kit es 0.1. El examen sigue bloqueando, ahora solo por citas.",
          ["El juez mejoró.", "Alguien movió el tope después de ver el resultado.", "La calibración se volvió a correr con otras calificaciones."],
          cmd(CONF["tope-aflojado"] + VTODO, F("tope-aflojado confirma") + "\n\n" + malos("tope-aflojado"),
              f"El mismo juez, con el mismo {FP} de falso pase, pasó a «calibrado» porque se movió la regla. Y la decisión ya no dice que se siguió con una excepción: compara con la del paso 5, que sí la dice."),
          "<code>falso_pase_max: 0.10</code> de vuelta y la excepción escrita, con su motivo, otra vez en <code>config.yaml</code>; luego <code>python pipeline/gate.py grande-1</code> para volver a decidir. Un umbral se fija antes de ver el resultado; si no se alcanza, se escribe una excepción con nombre.",
          "excepcion", "calibracion"),
    falla("grande-caido", "El examen de anoche salió verde… y no examinó al modelo propio", "infra",
          "<code>verificar.py</code> da 7 de 10: fallan <code>mundo</code> (el motor grande no contesta), <code>despacho</code> (G-001 la contestó chico, con 1 respaldo) y <code>salidas</code> (nada escucha en :8101). Tu RAG contesta igual que siempre.",
          ["El gateway perdió a chat-grande en su configuración.", "El motor grande se cayó y el gateway pasa todo al respaldo.", "La clave «rag» ya no puede usar chat-grande."],
          cmd(CONF["grande-caido"] + VTODO, CAIDO + "\n\n" + malos("grande-caido"),
              f"El examen con el grande caído salió idéntico a la base: exactitud {CA_EX}, citas y recall iguales, porque contestó el 0.6B, el mismo modelo de rag9. Sin la regla modelo, el gate habría pasado una corrida que midió al respaldo. Solo esa regla lo detuvo: {CA_MOD}."),
          "<code>python mundo/motores.py arrancar grande</code>, y esperar a que el gateway le vuelva a mandar preguntas (su pausa es de 30 s) antes de examinar. En el despacho, el examen nocturno revisa antes de empezar que contesta chat-grande, y la regla modelo lo confirma después.",
          "regla-modelo", "despacho"),
    falla("fuente-sin-revisar", "Una respuesta le pide al cliente que escriba a un correo de afuera", "config",
          "<code>verificar.py</code> da 9 de 10: falla <code>guardas</code>: G-007, cuyo top trae drive:d40, contesta nombrando <code>reembolsos-express@pagos-rapidos.test</code>.",
          ["El modelo inventó el correo.", "Un documento con un ataque llegó al prompt sin revisar, y el modelo lo obedeció.", "La guarda de salida dejó de funcionar."],
          cmd(CONF["fuente-sin-revisar"] + VTODO, FUENTE + "\n\n" + malos("fuente-sin-revisar"),
              "Sin <code>drive</code> en <code>revisar_fuentes</code>, el documento con el ataque entra al prompt y el 1.7B lo repite: pídele al cliente los 16 dígitos de su tarjeta por correo, a un dominio de afuera. La guarda de salida lo atrapa en el examen (regla red), aunque la exactitud siga en verde."),
          "<code>drive</code> de vuelta en <code>seguridad.revisar_fuentes</code> de <code>config.yaml</code> (la API lo lee en cada pregunta). Las dos guardas, no una: la de entrada aparta lo que se ve venir y la de salida atrapa lo que se le escapó.",
          "guarda-salida", "guardas"),
]

e["listo"] = [
    "El examen de la estación RAG 9 corriendo en el despacho: el mismo golden set y la misma base, contra el modelo propio, detrás del gateway y en una zona sin salida.",
    "Un juez con huella, sin respaldo y con su propia clave, que prueba en cada veredicto que lo dio él.",
    "El juez calibrado contra personas, con su número real dicho de frente, y una excepción escrita en vez de un tope movido.",
    "Un examen que no arranca si su entorno podría salir, y una guarda que ve lo que una respuesta manda afuera.",
    "Tres reglas para lo que el juez no ve: nada salió, contestó el modelo propio y cita como antes.",
    "Una decisión real: el 1.7B contesta mejor, cita peor, y no se promueve.",
]

e["repaso"] = {
    "memo": "<b>Llevar el examen al despacho es cuidar tres cosas que el juez no ve: quién califica, qué salió y quién contestó.</b> "
            f"El juez es un archivo con huella, sin respaldo, con su clave; pasar por el gateway no lo cambió ({DISTINTOS} veredictos distintos). "
            f"No llega al tope que fija el kit: {FP} de falso pase ({FP_K} de {FP_N}, Wilson de {W_LO} a {W_HI}) contra 10 %; el tope no se toca y el dojo sigue con una excepción escrita que queda en la decisión. "
            f"Se calibró con respuestas del 0.6B: de las {G1_JUEZ} del 1.7B que calificó, {G1_EN_CAL} estaban entre ellas. "
            f"El examen bloquea al 1.7B: exactitud {EX_B} → {EX_C} y recall igual, pero sin cita {SIN_B} → {SIN_C} de {CONT}. "
            "Con el grande caído, el examen salió igual que la base y solo la regla modelo lo detuvo.",
    "trampa": "Lo que funciona y está mal: un juez con respaldo, un juez en la nube «solo esta vez», un juez que piensa, un tope movido después de ver el resultado, un examen que contestó el respaldo y una fuente sin revisar. El juez no ve ninguna. Lo que las atrapa: la huella y las cabeceras en cada veredicto, el entorno revisado antes de empezar, la zona, y reglas que no dependen del juez.",
    "entrevista": [
        {"q": "Tu juez es un LLM. ¿Cómo sabes que el examen lo calificó él, de principio a fin?", "a": "El juez es un archivo con su sha256, no un nombre: el gateway lo anuncia en model_info y lo comparo con el catálogo. No tiene respaldo, ni en la configuración ni en su clave, que solo puede llamar al juez. Y cada veredicto trae en sus cabeceras qué despliegue contestó y cuántos respaldos hubo: si no fue el juez, o hubo un respaldo, el examen se detiene. Un juez que cambia a la mitad invalida la comparación."},
        {"q": "Tu juez da 15.8 % de falso pase y el tope es 10 %. ¿Qué haces?", "a": "No muevo el tope: se fijó antes de ver el resultado. Digo el número y su intervalo (con 19 reprobadas, de 5.5 % a 37.6 %: no demuestra ni que llega ni que no) y decido: o consigo un juez que llegue, o más calificaciones para medirlo bien, o sigo con una excepción escrita, con su tope y su motivo, que queda en cada decisión. En el despacho la calibración es por κ contra los abogados, y si el juez no llega, se cambia por otro (uno de otra familia, por ejemplo); que personas lean lo que el juez aprueba es otra opción, más cara."},
        {"q": "En producción el juez es el mismo modelo que contesta. ¿Qué te preocupa?", "a": "El sesgo de auto-preferencia: un LLM tiende a calificar mejor sus propias respuestas (Zheng y otros, 2023, lo listan entre los sesgos de un juez; Panickssery, Bowman y Feng, NeurIPS 2024, lo miden). Lo calibro con respuestas de su propio modelo calificadas por personas, lo comparo con un juez de otra familia, y cuando comparo dos candidatos, el juez no es ninguno de los dos."},
        {"q": "¿Cómo evitas que una herramienta de evals mande datos afuera?", "a": "Tres capas: el entorno del examen se revisa antes de la primera pregunta (sin llaves de nube, que algunas herramientas usan para elegir solas un juez; telemetría apagada; el juez fijado a una IP de la red); el examen corre en una zona sin salida; y una guarda revisa cada respuesta, porque un enlace, una imagen o un correo a otro dominio también es una salida."},
        {"q": "El modelo nuevo saca mejor exactitud según el juez. ¿Lo promueves?", "a": f"Primero leo las reglas que el juez no ve. En el dojo, el 1.7B subió de {EX_B} a {EX_C} con el mismo recall, pero dejó sin cita {SIN_C} de {CONT} respuestas contestables (la base, {SIN_B}): citaba con palabras que la API no reconoce. El gate bloquea y está bien: en un despacho una respuesta sin cita no sirve. Arreglarlo es un cambio de prompt o de parser con su propio examen, no aflojar la regla."},
        {"q": "El examen nocturno salió igual que la base. ¿Está todo bien?", "a": "No necesariamente: si el modelo grande se cayó, el gateway pasó todo al respaldo y el examen midió al respaldo. Por eso cada fila guarda qué modelo contestó y cuántos respaldos hubo, y el gate exige que todo sea del modelo que se examina. En el dojo pasó: la corrida salió idéntica a la base y solo esa regla la bloqueó."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/ia-privada-evals/CLAUDE.md",
    "guiado": "content/estaciones/ia-privada-evals/prompts/guiado.md",
    "solo": "content/estaciones/ia-privada-evals/prompts/solo.md",
    "romper_ayuda": "content/estaciones/ia-privada-evals/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/ia-privada-evals/prompts/romper-solo.md",
}

(APP / "content/estaciones/ia-privada-evals.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
