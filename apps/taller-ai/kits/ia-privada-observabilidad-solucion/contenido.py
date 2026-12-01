"""Arma content/estaciones/ia-privada-observabilidad.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e7 && bash probar-fallas.sh /ruta/e7   # deja /ruta/e7.log y /ruta/e7-fallas.log
    python3 contenido.py /ruta/e7                               # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso
sale de los archivos de esta solución, y cada cifra del texto se lee de los logs con num(). Prometheus, Alertmanager,
blackbox, promtool, LiteLLM y llama-server son de verdad; las 3 réplicas son el vLLM del dojo (simulado). Lo que solo
pasa en una GPU (paso 7) va con «donde: gpu» y sin salida: queda pendiente.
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
    """Las rutas, el usuario y las llaves de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    t = re.sub(r"\bsk-[A-Za-z0-9_-]{8,}", lambda m: m.group(0)[:6] + "…", t)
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


def gpu(code_, nota):
    return {"code": code_, "nota": nota, "donde": "gpu", "salida": None}


def archivo(rel: str, lang: str, nota: str = "") -> dict:
    return {"lang": lang, "path": rel, "code": code(rel), "nota": nota}


def num(patron: str, texto: str, grupo: int = 1) -> str:
    m = re.search(patron, texto, re.S)
    if not m:
        sys.exit(f"no encuentro «{patron}» en:\n{texto[:500]}")
    return m.group(grupo)


def miles(x) -> str:
    return f"{int(float(str(x).replace(',', ''))):,}"


V = "python verificar.py"
SIM = "el vLLM del dojo (simulado)"

# ---------------------------------------------------------------- las cifras del dojo, leídas de los logs
GW_S = num(r"gateway arriba \(pid \d+\) en \S+ en (\d+) s", L("p0 arrancar"))
ETQ = L("p1 etiquetas")
SER_LITELLM = num(r"series litellm_: (\d+)", ETQ)
SERIES = L("p2 series")
SER_TOTAL = num(r"total\s+(\d+)", SERIES)
SER_VLLM = num(r"vllm-chat\s+(\d+)", SERIES)
SER_LLAMA = num(r"llama-chico\s+(\d+)", SERIES)
DISCO_MB_1 = int(SER_TOTAL) * 5760 * 2 / 1e6
KV = L("pc kv")
KV_TOK = num(r"r1: [\d,]+ bloques × \d+ = ([\d,]+) tokens", KV)
KV_X = num(r"r1: .*?→ ([\d.]+)×", KV)
SIMU = L("p6 simulacro")
S_REP = num(r"replica:.*?llegó a los ([\d.]+) s", SIMU)
S_SON = num(r"sonda:.*?llegó a los ([\d.]+) s", SIMU)
S_LAT = num(r"latido:.*?llegó a los ([\d.]+) s", SIMU)
REP_PREG, REP_ERR = num(r"replica:.*?mientras tanto, (\d+) preguntas", SIMU), num(r"replica:.*?(\d+) con error", SIMU)
G2060 = L("p7 2060")
G2060_KV = num(r"Qwen3-4B-AWQ: pesos [\d.]+ GiB · KV [\d.]+ GiB = ([\d,]+) tokens", G2060)
# el 1.7B en FP16 no sale en la salida (el 4B AWQ cabe antes): la misma cuenta de elegir.py, con el catálogo del kit
_m17 = next(m for m in json.loads((SOL.parent / "ia-privada-observabilidad/mundo/catalogo_gpu.json").read_text())["modelos"] if m["repo"] == "Qwen/Qwen3-1.7B")
_kv17 = 6144 / 1024 * 0.90 - 1.5 - _m17["bytes_pesos"] / 2**30
G2060_17 = f"{max(0, int(_kv17 * 2**30 // (2 * _m17['capas'] * 8 * 128 * 2))):,}"
G2060_17P = f"{_m17['bytes_pesos'] / 2**30:.2f}"
GL40 = L("p7 l40s")
GL40_KV = num(r"Qwen3-32B-AWQ: pesos [\d.]+ GiB · KV [\d.]+ GiB = ([\d,]+) tokens", GL40)
PER = F("etiqueta-persona confirma")
PER_CON = int(num(r"con «persona-»: (\d+)", PER))     # series que llevan el nombre de alguna de las 4 personas
LAT_ESPERA = num(r"llegó (\d+) s después", F("prometheus-caido espera"))
KVR = F("kv-recortado confirma")
KVR_TOK = num(r"GPU KV cache size: ([\d,]+) tokens", KVR)
PROBE_S = num(r"probe_duration_seconds ([\d.]+)", L("p5 probe"))


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "observabilidad", "patron": "llm", "rama": "ia-privada", "etapa": "monitoreo", "num": 7,
    "titulo": "Observabilidad y fallas", "nav": "Observabilidad y fallas",
    "pregunta": "El servidor del despacho ya contesta. ¿Cómo sabe un TI de dos personas, antes de que llame un abogado, que se cayó una réplica, que la memoria no alcanza, "
                "que la pregunta de prueba del SLA falla o que el propio Prometheus está caído, y cómo pruebas que cada aviso de verdad llega?",
    "version": "2026-12-01",
}

e["mapa"] = {
    "resumen": "El despacho ya tiene su servidor: <b>3 réplicas</b> de Qwen3 32B (una por L40S), el gateway LiteLLM delante y el servicio de preguntas (su RAG). "
               "Lo que falta es <b>saber cómo está sin que nadie llame</b>. En esta estación armas la vigilancia completa con las piezas de verdad: "
               "<b>Prometheus</b> (junta los números de cada pieza cada 15 s), <b>Alertmanager</b> (decide a quién avisar y cuándo), <b>blackbox</b> (hace la pregunta de prueba del SLA) y <b>promtool</b> (prueba las alertas antes de confiar en ellas). "
               "Escribes qué se lee, las alertas del despacho (la de réplica caída como <code>sum(up{job=\"vllm-chat\"}) &lt; 3</code>, porque <code>absent(up)</code> no ve ni un servidor ni un Prometheus caídos), "
               "sus pruebas, a quién llega cada aviso, el «sigo vivo» que delata a un Prometheus caído, el gateway publicando sus métricas <b>sin una etiqueta por persona</b>, "
               "un <b>simulacro</b> que tira piezas de verdad y mide cuánto tarda cada aviso, y qué modelo cabe en <b>una GPU NVIDIA cualquiera</b>. "
               "Cada término se explica abajo, en el paso donde se usa. <b>Dónde corre:</b> todo en tu Mac; el paso 7 suma, si quieres, tu propia GPU (Linux o Windows con WSL2) o una rentada.",
    "entra": [
        "el despacho de las estaciones 3 a 5: 3 réplicas de vLLM, el gateway LiteLLM 1.111.0 (estación 4), chat-chico de respaldo y el servicio de preguntas (en el despacho, el RAG de la estación 5)",
        "la lección de observabilidad de IA Privada y la ficha del despacho: Prometheus 3.16.0 en la máquina de gestión, scrape cada 15 s, 8 alertas en dos niveles, la sonda del SLA y el disco de 90 días",
        "un TI de dos personas que nunca operó una GPU: cada alerta trae su instrucción de tres líneas",
    ],
    "sale": [
        "<code>gateway.yaml</code>: las métricas del gateway con llave y sin etiquetas de persona",
        "<code>observabilidad/prometheus.yml</code>, <code>reglas.yml</code> y <code>pruebas.yml</code>: qué se lee, las alertas del despacho y sus pruebas con promtool",
        "<code>observabilidad/alertmanager.yml</code> y <code>blackbox.yml</code>: los avisos «ahora», «mañana» y el «sigo vivo», y la pregunta de prueba",
        "<code>pipeline/simulacro.py</code>: tres piezas tiradas de verdad y cuánto tardó cada aviso",
        "<code>pipeline/elegir.py</code> y <code>gpu.env</code>: qué modelo cabe en tu GPU, con qué opciones, y por dónde la ve Prometheus",
    ],
    "escala": [
        {"que": "La máquina de gestión", "ref": "otra máquina en la zona de gestión: Prometheus 3.16.0 (90 días), Alertmanager 0.35.1 y blackbox_exporter 0.29.1", "taller": "las mismas versiones en contenedores de Docker en tu Mac (2 días); llegan a todo por host.docker.internal"},
        {"que": "Las réplicas de chat-grande", "ref": "3 × vLLM 0.34.0 con Qwen3 32B AWQ, una por L40S", "taller": "3 × el vLLM del dojo (simulado): las métricas de vLLM con sus nombres reales, los tiempos de la cuenta de servilleta"},
        {"que": "chat-chico", "ref": "un modelo chico local, el respaldo", "taller": "llama-server de verdad con Qwen3 0.6B, con sus métricas reales"},
        {"que": "El correo", "ref": "Alertmanager → el correo de Microsoft 365 (la segunda salida a internet de la zona de gestión)", "taller": "el buzón de tu Mac por webhook: /ahora, /manana y /latido"},
        {"que": "El «sigo vivo»", "ref": "un correo diario; si un día no llega, algo se cayó", "taller": "cada ≈ 2 min; el buzón anota «SIN LATIDO» a los 3 min sin él"},
        {"que": "La pregunta de prueba", "ref": "cada 60 s a chat-grande, por el RAG, sobre PRUEBA-0001", "taller": "cada 60 s a chat-chico, por el servicio de preguntas, sobre PRUEBA-0001"},
        {"que": "La GPU", "ref": "3 L40S de 48 GB (DCGM, temperatura, XID)", "taller": "ninguna en la Mac; en el paso 7, tu GPU NVIDIA o una rentada, con lo que solo ahí se ve"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de escribir nada, las cuentas de servilleta de vigilar el servidor: cuánto disco pide Prometheus, cuánto cuesta una etiqueta por persona, cuánto tarda en llegar un aviso, "
             "cuánto tarda la sonda en delatar una falla, cuánto tarda en notarse un Prometheus caído, cuánta memoria le queda a cada réplica y qué modelo cabe en una GPU de 6 GB. "
             "Cada una en el despacho (con su ficha) y en el dojo (con lo que salió al correr el kit).",
    "cuentas": [
        {"id": "disco", "pregunta": "¿Cuánto disco pide guardar las métricas?",
         "formula": "disco = series × (86,400 ÷ intervalo de scrape) × días × bytes por muestra (de 1 a 2, según la documentación de Prometheus)",
         "ref": {"cuenta": "3,303 series × 5,760 muestras al día × 90 días × 1–2 bytes", "valor": "≈ 1.7 a 3.4 GB: el disco no es el problema (el volumen propuesto es de 50 GB)"},
         "taller": {"cuenta": f"{miles(SER_TOTAL)} series (contadas en tu Prometheus) × 5,760 × 2 días × 1–2 bytes", "valor": f"≈ {DISCO_MB_1:.0f} a {2 * DISCO_MB_1:.0f} MB; las 3 réplicas aportan {miles(SER_VLLM)} y llama-server solo {SER_LLAMA}"},
         "decide": "El disco alcanza de sobra; lo que hay que cuidar es cuántas series nacen (la cuenta que sigue). Con el intervalo de 15 s y 90 días, cada serie nueva cuesta ≈ 0.5 a 1 MB.",
         "conceptos": ["metrica"],
         "comprueba": cmd(PY("p2 series"), SERIES, "Después del paso 2, con el despacho arriba.")},
        {"id": "persona", "pregunta": "¿Cuánto cuesta poner a cada persona como etiqueta?",
         "formula": "series nuevas = histogramas × series por histograma × personas; cada histograma de LiteLLM son ≈ 20 series (los bordes, +Inf, _sum y _count)",
         "ref": {"cuenta": "6 histogramas × 20 series × 200 personas = 24,000 series más (26,943 en total)", "valor": "≈ 14 a 28 GB en 90 días en vez de 1.7 a 3.4, y el tablero con el nombre de quién preguntó qué"},
         "taller": {"cuenta": f"4 personas preguntando con la etiqueta por persona prendida (la falla «etiqueta-persona»)", "valor": f"{PER_CON} series nuevas con el nombre de alguna de las 4: ≈ {PER_CON / 4:.0f} por persona (con la etiqueta quitada, 0)"},
         "decide": "La etiqueta por persona se quita de antemano (<code>prometheus_exclude_labels</code>) y quién usó cuánto sale del registro del gateway, que ya lo tiene y no crece con cada consulta del tablero.",
         "conceptos": ["cardinalidad"],
         "comprueba": cmd(PY("p1 etiquetas"), ETQ, "Con la etiqueta quitada (paso 1), 4 personas no dejan ninguna serie con su nombre. La cuenta con la etiqueta prendida es la de la falla «etiqueta-persona».")},
        {"id": "aviso", "pregunta": "Se cae una réplica. ¿Cuánto tarda en llegar el aviso?",
         "formula": "tiempo al aviso ≤ intervalo de scrape (cuándo se nota) + for (cuánto tiene que durar) + intervalo de evaluación + group_wait de Alertmanager",
         "ref": {"cuenta": "15 s + 2 min + 15 s + 30 s", "valor": "≤ ≈ 3 min, más lo que tarde el correo; con 3 L40S y una caída, más de la mitad de la hora pico alguien escribe a menos de 20 tokens/s"},
         "taller": {"cuenta": "15 s + 2 min + 15 s + 10 s (group_wait de la ruta «ahora»)", "valor": f"≤ 160 s; en el simulacro llegó a los {S_REP} s"},
         "decide": "El <code>for</code> de 2 min evita avisar por un reinicio de segundos, y cuesta 2 min de ceguera. Lo decides sabiendo la cuenta, y lo pruebas: una alerta que nunca has visto llegar no sabes si funciona.",
         "conceptos": ["regla"], "confirma": "Paso 6: el simulacro tira r2 y mide el aviso."},
        {"id": "sonda", "pregunta": "La pregunta de prueba empieza a fallar. ¿Cuándo avisa, y cuánto cuesta preguntar cada minuto?",
         "formula": "avisa cuando falla 2 de 5 minutos (promedio < 0.8) y sigue así el for de 1 min; costo = tokens por sonda × sondas por hora ÷ tokens de entrada de la hora pico",
         "ref": {"cuenta": "2 fallas (≈ 2 min) + for 1 min + evaluación; ≈ 1,500 tokens × 60 por hora ÷ (750 preguntas × 6,000 tokens)", "valor": "≈ 3 min después de la falla; la sonda gasta ≈ 2 % de los tokens de entrada de la hora pico; el SLA del mes tolera 132 min caídos"},
         "taller": {"cuenta": "la misma regla, contra chat-chico", "valor": f"en el simulacro avisó a los {S_SON} s de parar chat-chico; cada sonda tarda ≈ {float(PROBE_S):.2f} s"},
         "decide": "Una falla de un minuto no despierta a nadie; dos de cinco, sí. Y la sonda tiene que revisar el texto, no solo el 200: es la única alerta que ve lo que vive un abogado.",
         "conceptos": ["sonda"], "confirma": "Paso 5 (la sonda en verde) y paso 6 (el simulacro con chat-chico parado)."},
        {"id": "latido", "pregunta": "Se cae Prometheus. ¿Cuánto tarda alguien en notarlo?",
         "formula": "tiempo = lo que Alertmanager sigue mandando el «sigo vivo» (hasta que vence la alerta: 4 × 1 min) + cuánto espera quien vigila el latido",
         "ref": {"cuenta": "un correo diario de «sigo vivo»", "valor": "hasta ≈ 24 h, más lo que tarde alguien en notar que no llegó: un fin de semana entero sin ninguna alerta"},
         "taller": {"cuenta": "latidos cada ≈ 2 min; el buzón avisa a los 180 s sin latido", "valor": f"en el simulacro, {S_LAT} s después de parar Prometheus"},
         "decide": "Prometheus no puede avisar que se cayó. Algo de afuera tiene que extrañar su latido: en el despacho, una persona y un correo diario (o un servicio de dead man's switch); el silencio nunca es buena noticia.",
         "conceptos": ["sigo-vivo"], "confirma": "Paso 6: el simulacro para Prometheus y espera el «SIN LATIDO»."},
        {"id": "kv", "pregunta": "¿Le alcanza el KV cache a cada réplica para las 8 conversaciones de diseño?",
         "formula": "KV cache = memoria × uso − pesos − programa; tokens = KV ÷ bytes por token (2 × capas × cabezas KV × dim × 2); contra 8 × ≈ 6,500 tokens",
         "ref": {"cuenta": "una L40S (44.99 GiB) − 18 GiB de pesos − ≈ 2 GiB de programa ≈ 25 GiB ÷ 262,144 bytes por token", "valor": "≈ 102 mil tokens: ≈ 2× las 52,000 de diseño; con --gpu-memory-utilization 0.55, ≈ 19 mil y habrá preemptions"},
         "taller": {"cuenta": "la misma cuenta, hecha por el vLLM del dojo (vllm:cache_config_info)", "valor": f"{KV_TOK} tokens por réplica: {KV_X}× las 8 típicas; con 0.55 en r2, {KVR_TOK}"},
         "decide": "Las 3 réplicas tienen que reservar lo mismo: una copia distinta es una falla esperando la hora pico. El check <code>motores</code> lo revisa.",
         "conceptos": ["preemption"],
         "comprueba": cmd(PY("pc kv"), KV, "Con el despacho recién arrancado. Es la cuenta del simulador, no una medición.")},
        {"id": "tu-gpu", "pregunta": "¿Qué modelo cabe en una GPU de 6 GB, como una RTX 2060?",
         "formula": "KV que queda = VRAM × 0.90 − 1.5 GiB de programa (supuesto) − pesos; cabe si deja lugar para 2 conversaciones de 4,096 tokens",
         "ref": {"cuenta": "una L40S con el modelo del despacho (Qwen3 32B AWQ, 18 GiB de pesos), con la misma regla", "valor": f"{GL40_KV} tokens: 8 conversaciones de 4,096"},
         "taller": {"cuenta": "RTX 2060 de 6,144 MiB: Qwen3 4B AWQ (2.48 GiB) contra Qwen3 1.7B en FP16 (3.78 GiB)", "valor": f"el 4B AWQ deja {G2060_KV} tokens (2 conversaciones); el 1.7B en FP16 ({G2060_17P} GiB de pesos) dejaría ≈ {G2060_17} con la misma cuenta: no alcanza para 2 de 4,096"},
         "decide": "En 6 GB el AWQ de 4B gana al 1.7B en FP16: pesa menos aunque tenga más parámetros. Y en una tarjeta Turing (compute capability 7.5) va con --dtype half: no hay BF16.",
         "conceptos": ["compute-capability"],
         "comprueba": cmd("python pipeline/elegir.py --muestra rtx-2060", G2060, "Con tu <code>elegir.py</code> del paso 7, en la Mac, con la muestra de nvidia-smi.")},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("metrica", "Métrica y serie de tiempo", "metric, time series",
      "Un número que un programa publica sobre sí mismo (peticiones, segundos, memoria) y que alguien lee cada tanto. Cada combinación de nombre y etiquetas guardada en el tiempo es una serie.",
      "Como el medidor de luz: el número está ahí siempre; la serie es la libreta donde alguien lo anota cada 15 s.",
      "Con series puedes ver cómo estaba el servidor a las 12:30 del martes, cuando alguien dijo «está lentísimo».",
      "Pensar que más métricas es mejor: cada serie cuesta disco y memoria, y una etiqueta mal puesta multiplica las series."),
    c("prometheus", "Prometheus, job y target", "Prometheus, scrape job, target",
      "El programa que lee (scrape) el /metrics de cada pieza cada tanto y guarda las series. Un target es una dirección que lee; un job, un grupo de targets con el mismo papel.",
      "Como el que pasa lista cada 15 s en cada salón: anota lo que le dicen y si alguien no contestó.",
      "Es quien junta todo y evalúa las alertas; por eso vive en otra máquina: si vive en el servidor, se cae con él.",
      "Ponerlo en el mismo servidor del modelo «porque ahí hay lugar»: el día que el servidor se cae, también se cae quien tenía que avisar."),
    c("up", "La serie up", "up metric",
      "La serie que Prometheus escribe por cada target en cada lectura: 1 si pudo leer su /metrics, 0 si no. No la publica la pieza: la pone Prometheus.",
      "Como la lista de asistencia: «no contestó» no dice si el alumno está enfermo o si el que pasa lista se equivocó de salón.",
      "Es la forma más barata de saber si una réplica está viva, y la base de la alerta de réplica caída.",
      "Leer up = 0 como «el servidor murió»: también sale con un puerto mal escrito en prometheus.yml o una llave vencida."),
    c("promql", "PromQL", "Prometheus Query Language",
      "El lenguaje para preguntarle a Prometheus: sum, rate, avg_over_time, histogram_quantile… Una alerta es una consulta de PromQL que devuelve algo cuando hay problema.",
      "Como las fórmulas de una hoja de cálculo, pero sobre columnas que crecen solas cada 15 s.",
      "Toda alerta, panel y prueba se escribe en PromQL; un detalle de la fórmula decide si la alerta habla o calla.",
      "Que una consulta sea válida no dice que pregunte lo correcto: promtool check rules la acepta igual."),
    c("histograma", "Histograma y percentil", "histogram, percentile (p95)",
      "Una métrica que cuenta cuántas observaciones cayeron en cada cubeta (≤ 0.5 s, ≤ 1 s…). El p95 se estima con histogram_quantile sobre esas cubetas.",
      "Como clasificar las cartas por peso en cajones: sabes cuántas hay en cada cajón, no cuánto pesa cada una.",
      "El TTFT de vLLM es un histograma: el p95 que firma el despacho sale de ahí, por eso las cubetas propias con un borde en 2 s.",
      "Confiar en un p95 sin un borde cerca de la promesa: entre 1 y 2.5 s, la estimación puede salir igual para preguntas muy distintas."),
    c("cardinalidad", "Cardinalidad", "cardinality",
      "Cuántas series distintas tiene una métrica: una por cada combinación de valores de sus etiquetas. Una etiqueta con 200 valores multiplica por 200.",
      "Como un estante con un cajón por combinación de color y talla: cada color nuevo agrega una fila entera de cajones.",
      "Decide el disco, la memoria y la velocidad de Prometheus, y si el tablero termina guardando quién preguntó qué.",
      "Poner a la persona, el correo o el id de la pregunta como etiqueta «para poder filtrar»: eso va en el registro, no en las métricas."),
    c("regla", "Regla de alerta", "alerting rule (expr, for, labels, annotations)",
      "Una consulta que Prometheus evalúa cada tanto; si devuelve algo durante todo el for, la alerta se prende y va a Alertmanager con sus etiquetas y su texto.",
      "Como una alarma de humo con retardo: no suena por un cerillo, suena si el humo sigue 2 minutos.",
      "Las 8 alertas del despacho son estas reglas: qué mirar, cuánto esperar, qué tan urgente y qué hacer.",
      "Una regla que se prende todos los días se aprende a ignorar; el umbral es el objetivo firmado, no un número de memoria."),
    c("absent", "absent() y el silencio", "absent(), absent_over_time()",
      "Devuelve algo solo si NO existe ninguna serie que coincida. Sirve para «la sonda dejó de reportar», no para «un servidor está caído»: ahí up sigue existiendo, en 0.",
      "Como preguntar «¿no vino nadie?» cuando lo que quieres saber es si faltó alguien: con uno solo que llegue, la respuesta es no.",
      "Es la trampa que más se repite al alertar caídas: absent(up) calla con una réplica caída, con las tres y con Prometheus caído.",
      "Creer que absent(up) cubre un Prometheus caído: sin Prometheus no hay quién evalúe nada."),
    c("promtool", "promtool y las pruebas de reglas", "promtool test rules",
      "La herramienta de Prometheus que revisa reglas y las prueba con series inventadas y el tiempo simulado: «si r2 cae al minuto 1, ¿a los 3:30 hay alerta?».",
      "Como un simulador de vuelo para alarmas: provocas la falla sin esperar a que pase de verdad.",
      "Así sabes que una alerta avisa (y calla) cuando debe antes de confiar en ella, y cada cambio de reglas se prueba igual.",
      "Probar solo el caso feliz: el peor caso (las tres caídas, de noche, sin datos) es donde las reglas fallan."),
    c("alertmanager", "Alertmanager y sus rutas", "Alertmanager (route, receiver, group_wait, repeat_interval)",
      "Recibe las alertas de Prometheus y decide a quién y cuándo: agrupa, espera un poco (group_wait), manda por correo o webhook y repite mientras siga prendida.",
      "Como la recepcionista que recibe todas las llamadas: lo urgente lo pasa de inmediato, lo demás lo deja en un recado para la mañana.",
      "Con dos personas en TI, casi nada debe despertar a nadie: la ruta «ahora» es para lo que no puede esperar.",
      "Mandar todo por la misma ruta: el correo urgente que llega 50 veces al día deja de leerse."),
    c("sonda", "La pregunta de prueba (sonda)", "synthetic probe, blackbox_exporter",
      "Una pregunta conocida que se hace cada minuto por el mismo camino que un abogado, revisando la respuesta. blackbox_exporter la hace y publica probe_success (1 o 0).",
      "Como el cliente misterioso de una tienda: entra, pide algo cuya respuesta ya sabe y anota si se la dieron bien.",
      "Es la única alerta que ve lo que vive el usuario de punta a punta; el SLA del despacho se mide con ella.",
      "Revisar solo el código 200: un índice sin el documento de prueba contesta 200 con otra cosa."),
    c("sigo-vivo", "«Sigo vivo» y dead man's switch", "watchdog alert, dead man's switch",
      "Una alerta siempre prendida (vector(1)) que llega cada tanto. Si deja de llegar, el caído es Prometheus o Alertmanager: algo de afuera tiene que extrañarla.",
      "Como el guardia nocturno que llama cada hora para decir «todo bien»: si no llama, no esperas a que llame para decir que algo pasó.",
      "Es como se delata un Prometheus caído, que no puede avisar de sí mismo.",
      "Mandar el latido a la misma ruta que las alertas y filtrarlo del correo: entonces nadie nota cuando deja de llegar."),
    c("runbook", "Runbook", "runbook",
      "Las instrucciones cortas que acompañan a una alerta: qué revisar primero, qué hacer y a quién reportar. En el despacho, tres líneas por alerta.",
      "Como la tarjeta junto al extintor: no explica el fuego, dice qué hacer en los primeros 30 segundos.",
      "Un TI que nunca operó una GPU puede actuar a las 12:30 sin llamar a nadie.",
      "Escribirlo una vez y no probarlo: el simulacro es donde se ve si las tres líneas sirven."),
    c("preemption", "Preemption y KV cache lleno", "preemption, KV cache",
      "Cuando el KV cache de vLLM se llena, saca a una conversación en curso (preemption) y la vuelve a leer después. Contesta, pero esa respuesta se detiene y tarda más.",
      "Como un estacionamiento lleno: para que entre otro coche, uno tiene que salir y volver a formarse.",
      "Se ve en vllm:num_preemptions_total y vllm:kv_cache_usage_perc: la alerta de memoria del despacho.",
      "Alertar con «memoria de la GPU > 90 %»: vLLM aparta casi toda la memoria al arrancar, así que siempre marca alto."),
    c("compute-capability", "Compute capability", "CUDA compute capability",
      "La generación de una GPU NVIDIA en un número: 7.5 es Turing (RTX 20, T4), 8.6 Ampere de consumo, 8.9 Ada (RTX 40, L40S). Dice qué tipos de dato y kernels tiene.",
      "Como la versión de un sistema operativo: un programa nuevo puede pedir una mínima.",
      "vLLM pide 7.5 o más (Turing en adelante); BF16 y FlashAttention 2 piden 8.0: una RTX 2060 (7.5) sirve con FP16 y otro backend de atención.",
      "Copiar el comando de una L40S a una tarjeta Turing: si vLLM resuelve BF16, se detiene con «Bfloat16 is only supported on GPUs with compute capability of at least 8.0»; --dtype half, escrito."),
    c("wsl2", "WSL2", "Windows Subsystem for Linux 2",
      "Un Linux real que corre dentro de Windows, con acceso a la GPU NVIDIA por el driver de Windows. Ahí corre vLLM, que no tiene versión para Windows.",
      "Como un departamento dentro de una casa: tiene su propia puerta (su red), pero usa la luz (la GPU) de la casa.",
      "Con él, una laptop con Windows y una RTX sirve para la ruta «tu propia GPU» sin rentar nada.",
      "Instalar un driver de NVIDIA para Linux dentro de WSL: el driver va en Windows; dentro, solo se usa."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit trae el despacho en miniatura completo, para que lo único que escribas sea la vigilancia. "
               "<code>mundo/despacho.py arrancar</code> levanta <b>la máquina de gestión</b> (Prometheus 3.16.0, Alertmanager 0.35.1, blackbox_exporter 0.29.1 y el Postgres del gateway, en Docker), "
               "<b>el servidor de modelos</b> (3 réplicas de chat-grande con el vLLM del dojo en :8201–8203 y chat-chico con llama-server de verdad en :8104), "
               f"<b>la zona de servicio</b> (el gateway LiteLLM 1.111.0 de la estación 4 en :4000 y el servicio de preguntas en :9976, con el documento PRUEBA-0001), <b>el correo</b> (un buzón en :9975) y <b>los abogados</b> (tráfico a 0.03 preguntas por segundo, de 12 personas). En la prueba tardó ≈ 1.5 min (el gateway, {GW_S} s). "
               "Las réplicas son el simulador de la estación 3: publican las métricas de vLLM 0.34.0 con sus nombres reales, pero sus tiempos son la cuenta de servilleta de una L40S. Todo lo demás es de verdad.",
    "trae": [
        {"que": "mundo/despacho.py y compose.yaml", "detalle": "<code>arrancar</code>, <code>parar</code>, <code>borrar</code> y <code>estado</code> de todo el despacho. <code>compose.yaml</code> es la máquina de gestión: tus archivos de <code>observabilidad/</code> se montan en cada contenedor."},
        {"que": "mundo/motores.py, motores.env y gateway.yaml", "detalle": "Las 3 réplicas (el vLLM del dojo, con las cubetas propias del TTFT como el despacho) y chat-chico (llama-server con <code>--metrics</code>). <code>arrancar r2</code>, <code>parar r2</code>, <code>log r2</code>. El gateway es el de la estación 4, con sus 3 despliegues de chat-grande y el respaldo."},
        {"que": "mundo/claves.py y observabilidad/secretos/", "detalle": "Las claves virtuales del gateway: <code>open-webui</code> (el tráfico), <code>prometheus</code> (un usuario de solo lectura que solo lee /metrics) y <code>sonda</code> (cuota mínima). Las llaves que leen los contenedores quedan en <code>secretos/</code>, nunca en un YAML."},
        {"que": "mundo/buzon.py, servicio.py y trafico.py", "detalle": "El buzón (/ahora, /manana, /latido, con su dead man's switch; <code>leer</code> muestra los avisos), el servicio de preguntas (busca el fragmento, pregunta al gateway con la clave de quien llama; <code>indexar</code>, <code>estado</code>) y los abogados."},
        {"que": "mundo/recargar.py y promtool.py", "detalle": "Llevar tus cambios a lo que corre (espera a que el contenedor vea tu archivo y hace POST /-/reload) y promtool de la imagen de Prometheus: <code>revisar</code>, <code>prueba</code> y <code>config</code>."},
        {"que": "mundo/gpu.py, catalogo_gpu.json y nvidia/", "detalle": "El túnel de SSH a tu GPU, o el plan, la receta, el vigía y el apagado de una GPU rentada (como la estación 3); los modelos que <code>elegir.py</code> considera, con sus bytes reales de Hugging Face; y muestras de nvidia-smi para probar en la Mac."},
        {"que": "verificar.py y romper.py", "detalle": "Los 13 checks (de <code>mundo</code> a <code>gpu</code>), uno con 15 escenarios de promtool que no ves, y las 6 fallas: absent(up), la etiqueta por persona, Prometheus caído, el índice sin el documento de prueba, una réplica con menos memoria y un puerto mal escrito."},
    ],
    "tu_pipeline": [
        {"archivo": "gateway.yaml", "hace": "Paso 1: el gateway publica /metrics con llave y sin etiquetas de quién pidió."},
        {"archivo": "observabilidad/prometheus.yml", "hace": "Paso 2: los 7 jobs, cada 15 s, la sonda cada 60 s, las reglas y Alertmanager."},
        {"archivo": "observabilidad/reglas.yml", "hace": "Paso 3: las 7 alertas del despacho que tienen sentido sin GPU, con nivel, resumen y runbook."},
        {"archivo": "observabilidad/pruebas.yml", "hace": "Paso 4: tus escenarios de promtool (una y tres réplicas caídas, la sonda en y fuera de horario, el latido)."},
        {"archivo": "observabilidad/alertmanager.yml y blackbox.yml", "hace": "Paso 5: las rutas «ahora», «mañana» y «latido», y la pregunta de prueba que revisa el texto."},
        {"archivo": "pipeline/simulacro.py", "hace": "Paso 6: tira r2, chat-chico y Prometheus, mide cada aviso y lo que vivieron los abogados."},
        {"archivo": "pipeline/elegir.py y gpu.env", "hace": "Paso 7: el modelo que cabe en una GPU leída de nvidia-smi, el comando de vLLM y dónde está tu GPU."},
    ],
    "requisitos": [
        "Una Mac con Docker Desktop abierto (la máquina de gestión son 4 contenedores) y Python 3.10 o más nuevo (se probó con 3.14.3)",
        "llama-server 1.1.0 o más nuevo (<code>brew install llama.cpp</code>) y ≈ 0.8 GB para chat-chico; internet solo para instalar, bajar el modelo y las imágenes",
        "Los puertos 4000, 5436, 8104, 8201–8203 y 9972–9976 libres (para las otras estaciones de IA Privada, si las tienes arriba)",
        "Para el paso 7 con GPU (opcional): una NVIDIA de compute capability 7.5 o más (Turing en adelante: RTX 20, T4, RTX 30, RTX 40, L4, L40S…) en Linux o en Windows con WSL2, o una cuenta de RunPod con saldo",
    ],
    "sustituciones": [
        {"nube": "Prometheus, Alertmanager y blackbox en otra máquina, en la zona de gestión", "local": "Los mismos programas y versiones en contenedores de Docker", "diferencia": "La misma separación (si se cae el servidor de modelos, la vigilancia sigue), en la misma Mac. Llegan a las piezas por host.docker.internal en vez de por la red."},
        {"nube": "3 × vLLM 0.34.0 en 3 L40S", "local": "3 × el vLLM del dojo (simulado)", "diferencia": "Las mismas métricas con los mismos nombres: las reglas se escriben igual. Los tiempos y la memoria son la cuenta de servilleta; las preemptions y el OOM de verdad se ven en el paso 7, en una GPU."},
        {"nube": "El correo de Microsoft 365 y un «sigo vivo» diario", "local": "Un buzón local por webhook y un latido cada ≈ 2 min", "diferencia": "En el despacho el dead man's switch es una persona que nota que el correo no llegó; aquí el buzón lo anota solo a los 3 min."},
        {"nube": "dcgm-exporter (la GPU) y node_exporter (el disco): las alertas 5 y 6", "local": "No hay GPU ni disco que vigilar", "diferencia": "Esas dos alertas no se escriben aquí; las otras 6 de la ficha, sí, más el «sigo vivo»."},
        {"nube": "La sonda a chat-grande por el RAG, en horario hábil (lunes a viernes, 9 a 19)", "local": "La sonda a chat-chico por el servicio de preguntas, con el horario siempre en 1", "diferencia": "Las réplicas del dojo escriben relleno: solo chat-chico contesta GIRASOL-7. Y DOJO_HORARIO=siempre deja practicar a cualquier hora; las pruebas de promtool cubren el horario real."},
    ],
    "arranque": "unzip ia-privada-observabilidad.zip && cd ia-privada-observabilidad\nbrew install llama.cpp                 # llama-server 1.1.0 o más nuevo\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython mundo/modelos.py                # chat-chico, 805 MB (DOJO_MODELOS=… lo enlaza de otra estación)\npython mundo/preparar.py\npython mundo/despacho.py arrancar\npython verificar.py mundo",
    "python": "python",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el despacho en miniatura",
    objetivo="El entorno con LiteLLM 1.111.0 y prometheus_client, chat-chico con su sha256, la máquina de gestión en Docker y todo el despacho contestando.",
    conceptos=["metrica"],
    explica="El entorno lleva LiteLLM con su proxy, Prisma fijo y <b>prometheus_client</b>: sin ese paquete, LiteLLM no arranca en cuanto le pides métricas (<code>ModuleNotFoundError: No module named 'prometheus_client'</code>; no viene con <code>litellm[proxy]</code>). "
            "<code>mundo/despacho.py arrancar</code> levanta todo lo que en el despacho ya existe: la máquina de gestión con las configuraciones del esqueleto (Prometheus todavía no lee nada), las réplicas, chat-chico, el buzón, el servicio de preguntas, el gateway, sus claves y el tráfico. "
            "Cada pieza publica sus <b>métricas</b> en una dirección <code>/metrics</code>: texto plano, una línea por serie. Míralo con <code>curl</code> antes de escribir nada.",
    codigo=[],
    comandos=[
        cmd("python3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython --version && llama-server --version && docker version --format \"Docker {{.Server.Version}}\"\npip show litellm prisma prometheus_client | grep -E \"^(Name|Version)\"", L("p0 venv") + "\n" + L("p0 pip"), "prometheus_client va en requirements.txt: es lo que LiteLLM usa para su /metrics."),
        cmd("python mundo/modelos.py", L("p0 modelos"), "En la prueba se enlazó de una copia que ya estaba en la Mac (DOJO_MODELOS); sin ella, se baja de Hugging Face y se revisa el sha256."),
        cmd("python mundo/preparar.py", L("p0 preparar"), "Una sola vez: el cliente de la base de LiteLLM."),
        cmd("python mundo/despacho.py arrancar", L("p0 arrancar"), "La primera vez Docker baja las imágenes y LiteLLM crea sus tablas: tarda más."),
        cmd("python mundo/claves.py --listar", L("p0 claves"), "La de Prometheus no puede llamar a ningún modelo (<code>no-default-models</code>); la de la sonda tiene cuota mínima."),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd(f"{V} gateway scrape reglas avisos sonda", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no publica ni lee nada."),
    ],
    verifica="<code>verificar.py mundo</code> en verde: Python 3.10 o más, LiteLLM 1.111.0 con prometheus_client, Docker, chat-chico, las 10 piezas contestando y las claves del gateway.",
    ojo="Si un puerto está ocupado, casi siempre es otra estación de IA Privada arriba (la 4, la 5 o la 6 usan el 4000): párala primero. Si <code>docker compose</code> se queda colgado bajando imágenes, es el llavero de macOS: los scripts del mundo ya usan su propio <code>DOCKER_CONFIG</code>; si corres docker a mano, <code>export DOCKER_CONFIG=$PWD/.docker</code>.",
))

G.append(dict(n=1, id="gateway", titulo="El gateway publica sus métricas, sin decir quién preguntó",
    objetivo="LiteLLM con /metrics, con llave, y sin etiquetas de persona, comprobado con 4 personas preguntando.",
    conceptos=["cardinalidad"],
    explica="Con <code>callbacks: [\"prometheus\"]</code>, LiteLLM 1.111.0 publica sus métricas en el mismo puerto del gateway: cuántas preguntas, cuántos tokens, cuánto tardó cada una (histogramas), por modelo y por despliegue. Tres cosas que se comprobaron al correr el kit: "
            "<b>pide llave</b> (en la 1.111.0, por omisión; se escribe igual, para que no dependa de un valor por omisión); <code>/metrics</code> <b>redirige</b> a <code>/metrics/</code> (307), así que Prometheus lee la segunda; y <b>una clave virtual común no sirve</b>: /metrics pide un rol de administración. "
            "Por eso la clave de Prometheus es la de un usuario <code>proxy_admin_viewer</code> (administrador de solo lectura): lee /metrics, pero no pregunta a ningún modelo ni crea claves. "
            "Lo importante es la <b>cardinalidad</b>: LiteLLM sabe quién pregunta (el campo <code>user</code> que manda Open WebUI) y puede ponerlo como etiqueta. Por omisión no lo hace (la etiqueta <code>end_user</code> sale como «None»); <code>prometheus_exclude_labels</code> quita de antemano esa y las de la clave, por si alguien la prende.",
    codigo=[archivo("gateway.yaml", "yaml", "Lo nuevo son las 3 líneas de métricas en <code>litellm_settings</code>; el resto es el gateway de la estación 4.")],
    comandos=[
        cmd("python mundo/gateway.py arrancar", L("p1 arrancar")),
        cmd("curl -s -o /dev/null -w \"GET /metrics sin llave: HTTP %{http_code}\\n\" http://127.0.0.1:4000/metrics/\ncurl -s -o /dev/null -w \"GET /metrics con la llave de Prometheus: HTTP %{http_code} → %{redirect_url}\\n\" \\\n  -H \"Authorization: Bearer $(cat observabilidad/secretos/prometheus.llave)\" http://127.0.0.1:4000/metrics", L("p1 sin llave"), "El 307 manda a /metrics/: Prometheus lo seguiría, pero se escribe la ruta final."),
        cmd("K=$(cat observabilidad/secretos/prometheus.llave)\ncurl -s -o /dev/null -w \"/metrics/: HTTP %{http_code}\\n\" -H \"Authorization: Bearer $K\" http://127.0.0.1:4000/metrics/\ncurl -s -o /dev/null -w \"chat-chico: HTTP %{http_code}\\n\" -H \"Authorization: Bearer $K\" … /v1/chat/completions\ncurl -s -o /dev/null -w \"crear una clave: HTTP %{http_code}\\n\" -H \"Authorization: Bearer $K\" … /key/generate", L("p1 llave prometheus"), "Lee, y nada más."),
        cmd(PY("p1 virtual comun"), L("p1 virtual comun"), "Por eso la de Prometheus no es una clave común."),
        cmd(PY("p1 etiquetas"), ETQ, "4 personas, ninguna serie con su nombre: las etiquetas de quién pide no existen."),
        cmd(f"{V} gateway", L("p1 verificar")),
    ],
    verifica="<code>verificar.py gateway</code> en verde: <code>callbacks</code> con prometheus, <code>end_user</code> y <code>user</code> excluidas, /metrics/ con 401 sin llave y 200 con la de Prometheus, que no puede preguntar, y 3 personas nuevas sin ninguna serie a su nombre.",
    ojo="Después de editar <code>gateway.yaml</code>, el gateway se reinicia (<code>python mundo/gateway.py arrancar</code>): las etiquetas se fijan al arrancar. Y la llave de Prometheus nunca va escrita en <code>prometheus.yml</code>: va en <code>secretos/</code>.",
    en_pagina={"conceptos": ["cardinalidad"], "precalculos": ["persona"]}))

G.append(dict(n=2, id="scrape", titulo="Qué lee Prometheus, y cada cuánto",
    objetivo="Los 7 jobs del despacho en prometheus.yml, todos up, cada 15 s y la sonda cada 60 s.",
    conceptos=["prometheus", "up", "histograma"],
    explica="<code>prometheus.yml</code> dice qué leer (<b>targets</b>, agrupados en <b>jobs</b>), cada cuánto (15 s, como el despacho) y dónde están las reglas y Alertmanager. "
            "Las 3 réplicas van en <b>un solo job</b>, <code>vllm-chat</code>, cada una con su etiqueta <code>replica</code>: así la alerta las cuenta juntas. Por cada target, Prometheus escribe la serie <b>up</b> (1 si leyó, 0 si no). "
            "Dos cosas reales de las piezas: <b>llama-server pide la llave también en /metrics</b> (vLLM no: su <code>--api-key</code> solo protege las rutas de la API, como <code>/v1</code>; <code>/metrics</code> y <code>/health</code> quedan abiertos, así que van detrás de la red), así que el job de chat-chico lleva la llave de los motores desde un archivo; y el gateway pide la suya. "
            "La sonda es un job raro: Prometheus le pide a blackbox que haga la pregunta (<code>/probe?module=…&amp;target=…</code>), y el <code>relabel</code> convierte la dirección a probar en ese parámetro. "
            "Las métricas de vLLM traen <b>histogramas</b> (el TTFT, con las cubetas propias del despacho: un borde en 2 s).",
    codigo=[archivo("observabilidad/prometheus.yml", "yaml")],
    comandos=[
        cmd("python mundo/promtool.py config", L("p2 config"), "promtool revisa la configuración y las reglas que nombra antes de recargar."),
        cmd("python mundo/recargar.py prometheus", L("p2 recargar")),
        cmd(PY("p2 targets"), L("p2 targets"), "Lo mismo que ves en http://localhost:9972/targets."),
        cmd("curl -s -o /dev/null -w \"llama-server /metrics sin llave: HTTP %{http_code}\\n\" http://127.0.0.1:8104/metrics\ncurl -s -o /dev/null -w \"vLLM (r1) /metrics sin llave: HTTP %{http_code}\\n\" http://127.0.0.1:8201/metrics\ncurl -s -H \"Authorization: Bearer $(grep ^VLLM_CLAVE motores.env | cut -d= -f2)\" http://127.0.0.1:8104/metrics | grep -E \"^llamacpp:(…) \"", L("p2 llama metrics"), "Las de llama-server son de tu Mac, de verdad. No trae un histograma del primer token: el p95 de chat-chico sale del gateway o de la sonda."),
        cmd("curl -s http://127.0.0.1:8201/metrics | grep -E \"^vllm:(num_requests_running|num_requests_waiting|kv_cache_usage_perc|num_preemptions_total)\\{\"\ncurl -s http://127.0.0.1:8201/metrics | grep -E \"^vllm:time_to_first_token_seconds_bucket\" | grep -oE 'le=\"[^\"]+\"'", L("p2 vllm metrics"), f"Los nombres son los de vLLM 0.34.0; los valores, de {SIM}. Las cubetas del TTFT son las del despacho."),
        cmd(PY("p2 series"), SERIES, "La cuenta del disco del precálculo."),
        cmd(f"{V} scrape", L("p2 verificar")),
    ],
    verifica="<code>verificar.py scrape</code> en verde: 15 s de scrape y de evaluación, las reglas y Alertmanager en la configuración, los 7 jobs con sus targets up, las réplicas r1, r2 y r3, y la sonda cada 60 s.",
    ojo="Un target down no siempre es una pieza caída: lee su <code>lastError</code> (en /targets). «401» es una llave; «connection refused» es nadie en ese puerto; «context deadline exceeded» es que tardó más que el scrape_timeout.",
    en_pagina={"conceptos": ["metrica", "prometheus", "up", "histograma"], "precalculos": ["disco"]}))

G.append(dict(n=3, id="reglas", titulo="Las alertas del despacho",
    objetivo="Las 7 alertas en reglas.yml, con su nivel y su runbook, revisadas con promtool y cargadas en Prometheus.",
    conceptos=["regla", "promql", "absent", "runbook"],
    explica="Cada <b>regla</b> es una consulta de <b>PromQL</b> que Prometheus evalúa cada 15 s; si devuelve algo durante todo su <code>for</code>, se prende. Lleva su nivel (<code>ahora</code> o <code>manana</code>) y su <b>runbook</b> de tres líneas. "
            "La importante es la de <b>réplica caída</b>: <code>sum(up{job=\"vllm-chat\"}) &lt; 3</code>. Como up vale 1 o 0 por réplica, la suma cuenta las vivas y da 0 si caen todas. Las dos «simplificaciones» de siempre fallan: "
            "<code>count(up == 1) &lt; 3</code> calla si caen las tres (no queda ninguna serie que contar), y <code>absent(up)</code> calla con una, con las tres y con Prometheus caído (up sigue existiendo, en 0; y sin Prometheus nadie evalúa). "
            "Las demás: la fila del motor, la memoria (preemptions o KV cache arriba de 90 %), el TTFT p95 de 10 min contra el objetivo solo con tráfico (de noche el p95 es NaN), las dos de la sonda y <b>SigoVivo</b>, siempre prendida. "
            "Las de la GPU (DCGM) y el disco son del servidor de verdad: aquí no hay GPU.",
    codigo=[archivo("observabilidad/reglas.yml", "yaml")],
    comandos=[
        cmd("python mundo/promtool.py revisar", L("p3 revisar"), "Que pase solo dice que es PromQL válido, no que avise cuando debe."),
        cmd("python mundo/recargar.py prometheus", L("p3 recargar")),
        cmd(PY("p3 up"), L("p3 up"), "Con las tres vivas: la suma da 3, el conteo da 3 y absent no devuelve nada. Las tres «funcionan» hoy; el paso 4 muestra cuál miente cuando importa."),
        cmd(PY("p3 reglas"), L("p3 reglas"), "SigoVivo ya está prendida (es su trabajo). El tráfico del dojo, 0.03 por segundo, queda abajo de la guarda de TTFTAlto (0.05)."),
        cmd(f"{V} reglas ocultas", L("p3 verificar"), "<code>ocultas</code> corre 15 escenarios de promtool contra tus reglas: los que tienen que avisar y los que tienen que callar."),
    ],
    verifica="<code>verificar.py reglas</code> y <code>ocultas</code> en verde: promtool acepta las reglas, las 7 están con su nivel, resumen y runbook, ReplicaCaida con for de 2 min, TTFTAlto con keep_firing_for, cargadas en Prometheus, y los 15 escenarios ocultos pasan.",
    ojo="El umbral del TTFT es el objetivo firmado, no «2 s» de memoria: con L40S el prefill solo ya tarda 2.38 s, y una alerta prendida todos los días se aprende a ignorar. En el despacho el piloto decide el número.",
    en_pagina={"conceptos": ["regla", "promql", "absent"], "precalculos": ["aviso"]}))

G.append(dict(n=4, id="pruebas", titulo="Probar las alertas sin esperar a que pase",
    objetivo="Tus escenarios de promtool: una y tres réplicas caídas, la sonda en y fuera de horario, y el latido; y ver cómo atrapan las «simplificaciones».",
    conceptos=["promtool"],
    explica="<code>promtool test rules</code> carga tus reglas, les da series inventadas y simula el tiempo: «r2 cae al minuto 1; a los 2 min no hay alerta, a los 3:30 sí». "
            "Cada serie es una lista de valores, uno por intervalo (<code>1+0x20</code> es 1 repetido 21 veces; <code>_</code>, una muestra que falta). "
            "Lo que vale la pena probar es el borde y el peor caso: justo antes del <code>for</code>, las tres caídas, la sonda fuera de horario, la sonda sin datos. "
            "Con estas pruebas, cambiar una regla deja de ser un acto de fe: se corren antes de recargar, en el dojo y en el despacho.",
    codigo=[archivo("observabilidad/pruebas.yml", "yaml", "Las anotaciones se comparan tal cual: van iguales que en reglas.yml.")],
    comandos=[
        cmd("python mundo/promtool.py prueba", L("p4 prueba")),
        cmd(PY("p4 count"), L("p4 count"), "Las mismas pruebas, contra dos versiones «simplificadas» de la regla, en una copia: las dos fallan donde importa."),
        cmd(f"{V} pruebas", L("p4 verificar")),
    ],
    verifica="<code>verificar.py pruebas</code> en verde: promtool test rules pasa, con una prueba de una réplica caída, otra de las tres, la sonda en y fuera de horario, y SigoVivo.",
    ojo="Una prueba que siempre pasa no prueba nada: cambia la regla a propósito (por ejemplo, a <code>absent(up)</code>) y mira que falle. Es lo que hace <code>p4 count</code>.",
    en_pagina={"conceptos": ["promtool"]}))

G.append(dict(n=5, id="avisos", titulo="A quién le llega cada aviso, y la pregunta de prueba",
    objetivo="Las rutas de Alertmanager («ahora», «mañana» y el latido) y la sonda que revisa el texto de la respuesta, en verde.",
    conceptos=["alertmanager", "sonda", "sigo-vivo"],
    explica="<b>Alertmanager</b> recibe lo que Prometheus prende y decide: por la etiqueta <code>nivel</code>, lo urgente va a <code>/ahora</code> con un <code>group_wait</code> corto; lo demás, a <code>/manana</code>; y el <b>latido</b> (SigoVivo) a su propio buzón, repetido cada minuto (en el despacho, un correo diario). "
            "En la prueba, el latido llegó cada ≈ 2 min, no cada 1: Alertmanager solo repite en los cortes de <code>group_interval</code>, y el corte que toca cuando apenas se cumple el minuto ya pasó. "
            "La <b>sonda</b> la hace blackbox: un POST al servicio de preguntas con la cabecera <code>X-Persona: sonda</code> (solo la sonda ve PRUEBA-0001), su propia clave del gateway desde un archivo, y <code>fail_if_body_not_matches_regexp</code>: si la respuesta no trae GIRASOL-7 y PRUEBA-0001, falla aunque sea un 200.",
    codigo=[archivo("observabilidad/alertmanager.yml", "yaml"), archivo("observabilidad/blackbox.yml", "yaml")],
    comandos=[
        cmd("python mundo/recargar.py alertmanager blackbox", L("p5 recargar")),
        cmd("curl -s -X POST http://127.0.0.1:9976/preguntar -H \"Authorization: Bearer $(cat observabilidad/secretos/sonda.llave)\" \\\n  -H \"X-Persona: sonda\" -H \"Content-Type: application/json\" \\\n  -d '{\"pregunta\": \"¿Cuál es el código de verificación del documento PRUEBA-0001?\", \"modelo\": \"chat-chico\", \"max_tokens\": 32, \"temperature\": 0}'\n# y la misma pregunta como abogada-01", L("p5 servicio"), "chat-chico (Qwen3 0.6B, de verdad) copia el código. Una abogada no ve PRUEBA-0001: el servicio le da otro fragmento."),
        cmd("curl -s \"http://127.0.0.1:9974/probe?module=pregunta_prueba&target=http://host.docker.internal:9976/preguntar\" | grep -E \"^probe_(success|http_status_code|duration_seconds|failed_due_to_regex) \"\n# y contra /eco, un 200 sin GIRASOL-7", L("p5 probe"), "Lo que Prometheus lee de blackbox cada 60 s. Contra /eco: 200, pero probe_success 0 por la expresión regular."),
        cmd("python mundo/buzon.py leer 8", L("p5 buzon"), "Lo que le llegó al «correo» desde que arrancó: el latido y, si hubo, las alertas del arranque (la sonda sin datos mientras no existía)."),
        cmd(f"{V} avisos latido sonda", L("p5 verificar"), "<code>avisos</code> manda dos alertas de prueba a Alertmanager y mide cuándo llegan al buzón."),
    ],
    verifica="<code>verificar.py avisos</code>, <code>latido</code> y <code>sonda</code> en verde: una alerta «ahora» llega a /ahora en menos de 30 s y una «manana» a /manana, el último latido llegó hace menos de 3 min, y la sonda da 1 en blackbox y en Prometheus, y 0 contra un 200 cualquiera.",
    ojo="No escribas la URL de un servicio de internet como receptor (Slack, PagerDuty): el despacho solo deja salir el correo de Microsoft 365, y solo desde Alertmanager. Y Alertmanager muestra las URL de sus webhooks como <code>&lt;secret&gt;</code> en /api/v2/status: son secretas.",
    en_pagina={"conceptos": ["alertmanager", "sonda", "sigo-vivo"], "precalculos": ["sonda", "latido"]}))

G.append(dict(n=6, id="simulacro", titulo="El simulacro: tirar piezas de verdad",
    objetivo="Tirar r2, chat-chico y Prometheus, medir cuánto tardó cada aviso y lo que vivieron los abogados, y levantarlos.",
    conceptos=["runbook"],
    explica="Una alerta que nunca has visto llegar no sabes si funciona. El simulacro tira tres piezas de verdad, una por una, y mide desde el momento en que cae hasta que el aviso está en el buzón: "
            "<b>r2</b> (tiene que llegar ReplicaCaida a /ahora), <b>chat-chico</b> (la sonda falla: SondaPreguntaCaida) y <b>Prometheus</b> (deja de llegar el latido: el buzón anota «SIN LATIDO»). "
            "Para cada uno compara contra su presupuesto, la cuenta de tus tiempos, y cuenta qué vivieron los abogados mientras tanto (el tráfico). Siempre levanta lo que tiró, aunque el aviso no llegue. "
            "Lo que salió: con r2 caída, el gateway reintentó en las otras dos réplicas y los abogados no lo notaron; solo la alerta lo dijo. Y con Prometheus parado, Alertmanager siguió mandando latidos un rato: Prometheus manda cada alerta válida por 4 veces su intervalo de reenvío (1 min), y hasta que vence, Alertmanager la da por viva.",
    codigo=[archivo("pipeline/simulacro.py", "python")],
    comandos=[
        cmd("python pipeline/simulacro.py", SIMU, "≈ 10 min. Lo corres tú: tira piezas de verdad."),
        cmd("python -m json.tool resultados/simulacro.json", L("p6 resultados")),
        cmd("python mundo/buzon.py leer 16", L("p6 buzon"), "Lo que le habría llegado al TI: cada alerta prendida y resuelta, y el hueco del latido."),
        cmd(f"{V} simulacro motores", L("p6 verificar")),
    ],
    verifica="<code>verificar.py simulacro</code> y <code>motores</code> en verde: los tres avisos llegaron antes de su tope, y las 3 réplicas reservaron el mismo KV cache, suficiente para las 8 conversaciones típicas.",
    ojo="Antes del simulacro, espera a que la sonda lleve 5 minutos en verde: su alerta promedia 5 min, y una falla del arranque puede adelantar el aviso. Y no corras el simulacro con una falla de <code>romper.py</code> activa.",
    en_pagina={"conceptos": ["runbook"], "precalculos": ["kv"]}))

G.append(dict(n=7, id="gpu", titulo="Tu GPU: qué cabe, y lo que solo pasa en una GPU",
    objetivo="elegir.py con las muestras de nvidia-smi en la Mac, gpu.env con tu ruta, y (si tienes una GPU) vLLM de verdad vigilado por tu Prometheus.",
    conceptos=["compute-capability", "wsl2", "preemption"],
    explica="<code>elegir.py</code> lee <code>nvidia-smi</code> (nombre, memoria y <b>compute capability</b>) y elige el modelo más grande del catálogo que deja KV cache para 2 conversaciones de 4,096 tokens, con la cuenta de la estación 3: VRAM × 0.90 − 1.5 GiB de programa (un supuesto: la GPU de verdad lo dice en su log) − pesos. "
            "En una <b>RTX 2060 de 6 GB</b> (Turing, 7.5) sale Qwen3 4B en AWQ con <code>--dtype half</code>: Turing no tiene BF16 ni FlashAttention 2 (los dos piden 8.0), así que va en FP16 y vLLM elige otro backend de atención solo. "
            "Tres rutas, en la misma página: <b>1) Tu propia GPU</b>, en Linux o en Windows con <b>WSL2</b> (el driver va en Windows; dentro de WSL solo se usa). vLLM escucha en 127.0.0.1 y tu Mac llega por un túnel de SSH (<code>python mundo/gpu.py tunel</code>); con la red de WSL en modo «mirrored», el sshd de WSL se ve en la IP de la laptop. "
            "<b>2) GPU rentada</b>: RunPod, como la estación 3 (<code>gpu.py plan</code>, <code>receta</code>, <code>vigilar</code>, <code>apagar</code>), o Modal, que no da una máquina con puertos sino funciones con su URL y trae US$30 de crédito al mes. "
            "<b>3) Solo la Mac</b>: llama-server con sus métricas reales y el vLLM del dojo con las de vLLM, lo que ya hiciste. Las cifras del despacho siguen saliendo de la cuenta; en una GPU de verdad se ve la mecánica: el KV cache lleno con <b>preemptions</b> reales y un OOM.",
    codigo=[archivo("pipeline/elegir.py", "python"), archivo("gpu.env", "bash", "La solución deja RUTA=mac: es lo que se probó. Los datos de RunPod quedan listos por si rentas.")],
    comandos=[
        cmd("python pipeline/elegir.py --muestra rtx-2060", G2060, "En 6 GB no caben ni el 8B AWQ ni el 1.7B en FP16 con 2 conversaciones; el 4B AWQ sí."),
        cmd("python pipeline/elegir.py --muestra l40s", GL40, "La tarjeta del despacho: el 32B AWQ, con 8 conversaciones de 4,096."),
        cmd("python pipeline/elegir.py --muestra gtx-1080", L("p7 1080"), "Pascal (6.1): vLLM pide 7.5 o más. Para esa tarjeta, llama.cpp sí."),
        cmd("for m in rtx-3060 t4 rtx-4090; do python pipeline/elegir.py --muestra $m | sed -n \"1p;/✓/p\"; done", L("p7 todas")),
        cmd(f"{V} elegir gpu", L("p7 verificar")),
        cmd("python mundo/gpu.py tunel", L("p7 tunel"), "La ruta propia, desde tu Mac."),
        cmd("python mundo/gpu.py plan", L("p7 plan"), "La ruta rentada: el estimado antes de rentar. No se rentó nada para esta página."),
        gpu("# En Windows (PowerShell como administrador): WSL2 con Ubuntu, y el driver de NVIDIA para Windows (no uno de Linux)\nwsl --install -d Ubuntu-24.04\n# %UserProfile%\\.wslconfig →  [wsl2]\n#                                networkingMode=mirrored\nwsl --shutdown",
            "Ruta propia en Windows. El modo «mirrored» pide Windows 11 22H2 o más nuevo; sin él, la red de WSL queda detrás de Windows y hace falta un reenvío de puerto (<code>netsh interface portproxy</code>)."),
        gpu("# Dentro de WSL (o en tu Linux): ¿se ve la GPU?\nnvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader,nounits\npython3 -m venv ~/vllm && ~/vllm/bin/pip install vllm==0.34.0",
            "La primera línea es lo que lee <code>elegir.py</code>. Pendiente: no se corrió en una GPU para esta página."),
        gpu("# En la máquina de la GPU, con el kit copiado: el modelo que cabe y su comando\npython pipeline/elegir.py\nVLLM_API_KEY=<la de motores.env> vllm serve Qwen/Qwen3-4B-AWQ --revision 74d4bd2… --host 127.0.0.1 --port 8000 \\\n  --served-model-name qwen3-gpu --max-model-len 4096 --max-num-seqs 2 --gpu-memory-utilization 0.9 --dtype half …",
            "Con el túnel, vLLM escucha solo en 127.0.0.1 (el comando de <code>elegir.py</code> dice 0.0.0.0, para una GPU rentada). En el log, <code>Available KV cache memory</code> y <code>GPU KV cache size</code> son la cuenta de verdad contra la de <code>elegir.py</code>."),
        gpu("# En WSL: sshd en el 2222 (el 22 es de Windows). En Windows: abrir ese puerto a WSL\nsudo apt install -y openssh-server && sudo sed -i 's/^#\\?Port .*/Port 2222/' /etc/ssh/sshd_config && sudo service ssh start\n# PowerShell como administrador:\nNew-NetFirewallHyperVRule -Name WSL-SSH -DisplayName \"WSL SSH\" -Direction Inbound -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -Protocol TCP -LocalPorts 2222\n# En tu Mac:\nssh -N -L 8300:127.0.0.1:8000 -p 2222 <usuario>@<IP de la laptop>",
            "El túnel lleva el 8000 de la GPU al 8300 de tu Mac, cifrado; Prometheus (en Docker) lo lee en host.docker.internal:8300."),
        gpu("# prometheus.yml: un job más, y gpu.env: RUTA=propia, GPU_URL=http://host.docker.internal:8300\n#  - job_name: vllm-gpu\n#    static_configs: [{targets: [\"host.docker.internal:8300\"]}]\npython mundo/recargar.py prometheus\npython verificar.py gpu",
            "<code>gpu</code> pide el target vllm-gpu up y su <code>vllm:cache_config_info</code>: los bloques que reservó tu GPU de verdad."),
        gpu("# El KV cache lleno: más conversaciones largas de las que caben, directo a tu GPU por el túnel\npython - <<'EOF'\nimport sys, threading, urllib.request, json; sys.path.insert(0, '.')\nfrom mundo.dataset import preguntas\nfrom mundo.comun import leer_env\nk = leer_env('motores.env')['VLLM_CLAVE']\ndef una(q):\n    b = json.dumps({'model': 'qwen3-gpu', 'messages': q['messages'], 'max_tokens': 400}).encode()\n    urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8300/v1/chat/completions', b, {'Content-Type': 'application/json', 'Authorization': f'Bearer {k}'}), timeout=600).read()\nhs = [threading.Thread(target=una, args=(q,)) for q in preguntas(6, 11, largo=3500)]\n[h.start() for h in hs]; [h.join() for h in hs]\nEOF\ncurl -s http://127.0.0.1:8300/metrics | grep -E \"^vllm:(num_preemptions_total|kv_cache_usage_perc)\"",
            "6 conversaciones de ≈ 3,500 tokens para un KV cache de ≈ 10 mil: vLLM corre 2 (su max-num-seqs), deja las demás en fila, y si las que corren crecen más que el cache, saca una (preemption). En Prometheus, la alerta MemoriaDelMotor. Pendiente: sale de tu GPU."),
        gpu("# El OOM: arrancar con un contexto que no cabe, y con un modelo que no cabe\nvllm serve Qwen/Qwen3-4B-AWQ --dtype half --max-model-len 32768 --gpu-memory-utilization 0.9   # «To serve at least one request…»\nvllm serve Qwen/Qwen3-8B-AWQ --dtype half --max-model-len 4096                              # los pesos no caben en 6 GB",
            "Los dos errores que un TI va a ver en el log al primer arranque. La réplica no queda up: Prometheus lo ve como un target down y ReplicaCaida avisa si era parte del job."),
        gpu("python mundo/gpu.py apagar      # ruta rentada: termina el pod (o, en la ruta propia, cierra el túnel con Ctrl-C)",
            "Al terminar, quita el job vllm-gpu de prometheus.yml y vuelve a RUTA=mac."),
    ],
    verifica="<code>verificar.py elegir</code> y <code>gpu</code> en verde: con las 6 muestras, el modelo más grande que cabe y el dtype correcto (FP16 en Turing), el comando sin la llave, y en <code>gpu.env</code> tu ruta. Con RUTA=propia o rentada, además, el target vllm-gpu up con su KV cache de verdad.",
    ojo="Una laptop con la pantalla conectada a la NVIDIA pierde algo de VRAM para Windows: si el arranque falla por memoria, baja <code>--gpu-memory-utilization</code> o el contexto. Y nunca dejes vLLM en 0.0.0.0 en una red que no controlas: el túnel existe para eso.",
    en_pagina={"conceptos": ["compute-capability", "wsl2", "preemption"], "precalculos": ["tu-gpu"]}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python mundo/reiniciar.py</code> (con el despacho arriba): respalda lo tuyo en <code>.respaldo/</code>, pone el esqueleto y lo lleva a lo que corre.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo. Claude no te da reglas, YAML ni código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de lo que corre: un número del vLLM del dojo se dice como tal.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El despacho en miniatura arriba: la máquina de gestión, los motores, el gateway con sus claves, el buzón, el servicio y el tráfico.", "check": "mundo"},
        {"n": 2, "objetivo": "El gateway publica /metrics con llave, solo para Prometheus, y sin ninguna etiqueta de quién preguntó.", "check": "gateway"},
        {"n": 3, "objetivo": "Prometheus lee los 7 jobs cada 15 s (la sonda cada 60 s), con las 3 réplicas en un job y todo up.", "check": "scrape", "pista": "Un target down: lee su lastError en /targets antes de tocar nada."},
        {"n": 4, "objetivo": "Las 7 alertas con nivel, resumen y runbook, revisadas con promtool y cargadas.", "check": "reglas"},
        {"n": 5, "objetivo": "Tus reglas avisan cuando deben y callan cuando deben, en los escenarios que no ves.", "check": "ocultas", "pista": "¿Qué devuelve tu regla de réplica caída si caen las tres? ¿Y si una réplica desaparece de la lista?"},
        {"n": 6, "objetivo": "Tus pruebas de promtool: una y tres réplicas caídas, la sonda en y fuera de horario, y el latido.", "check": "pruebas"},
        {"n": 7, "objetivo": "Un aviso «ahora» llega a /ahora en menos de 30 s, y uno «manana» a /manana.", "check": "avisos"},
        {"n": 8, "objetivo": "El «sigo vivo» llega al buzón y el último tiene menos de 3 min.", "check": "latido"},
        {"n": 9, "objetivo": "La pregunta de prueba pasa por el mismo camino que un abogado y no se conforma con un 200.", "check": "sonda"},
        {"n": 10, "objetivo": "El simulacro: r2, chat-chico y Prometheus tirados, cada aviso medido antes de su tope.", "check": "simulacro"},
        {"n": 11, "objetivo": "Las 3 réplicas iguales, con KV cache para las 8 conversaciones típicas.", "check": "motores"},
        {"n": 12, "objetivo": "elegir.py elige bien en las 6 muestras de nvidia-smi, con el dtype de cada generación.", "check": "elegir"},
        {"n": 13, "objetivo": "gpu.env con tu ruta; si es propia o rentada, tu vLLM de verdad up en Prometheus.", "check": "gpu"},
    ],
}

# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, arreglo, salida_conf=None):
    from importlib.util import module_from_spec, spec_from_file_location  # noqa: F401
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    tipo = num(r"tipo: (\S+)", t)
    titulo = num(r"tipo: \S+ · (.*)", t)
    return {"id": id_, "titulo": titulo.strip(), "tipo": tipo, "historia": historia(id_), "sintoma": sintoma, "hipotesis": hipotesis,
            "confirma": cmd(confirma_code, salida_conf if salida_conf is not None else F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


e["fallas"] = [
    falla("absent-up", "absent", "ocultas",
          f"<code>verificar.py reglas</code> pasa (promtool la acepta) y <code>ocultas</code> no: {num(r'✗ ocultas\s+([^\n]*)', F('absent-up sintoma'))}",
          ["Prometheus no está leyendo las réplicas (un target down)", "la regla de réplica caída cambió y ya no avisa en esos escenarios", "Alertmanager no está mandando a /ahora"],
          "grep -n -A1 \"alert: ReplicaCaida\" observabilidad/reglas.yml\n# y up contra absent(up), ahora mismo",
          "<code>expr: sum(up{job=\"vllm-chat\"}) &lt; 3</code> de vuelta y <code>python mundo/recargar.py prometheus</code>. absent() es para «no hay ninguna serie» (la sonda que deja de reportar), no para «una réplica no contesta»."),
    falla("etiqueta-persona", "cardinalidad", "gateway",
          f"El gateway contesta y Prometheus lo lee, pero <code>verificar.py gateway</code> falla: {num(r'✗ gateway\s+([^\n]*)', F('etiqueta-persona sintoma'))}",
          ["alguien cambió qué etiquetas publica el gateway", "el tráfico de verdad trae más modelos", "Prometheus guarda las series de más días"],
          "grep -nE \"callbacks|enable_end_user|exclude\" gateway.yaml\n# y cuántas series nacen con 4 personas nuevas",
          "Quitar <code>enable_end_user_cost_tracking_prometheus_only</code>, devolver <code>prometheus_exclude_labels</code> y <code>python mundo/gateway.py arrancar</code>. El uso por persona sale del registro del gateway: ahí ya está, sin multiplicar las series."),
    falla("prometheus-caido", "sigo-vivo", "latido",
          f"Ninguna alerta llega, y eso parece buena noticia. <code>verificar.py</code> dice: {num(r'✗ scrape\s+([^\n]*)', F('prometheus-caido sintoma'))}; y {LAT_ESPERA} s después, el buzón anotó «SIN LATIDO».",
          ["no hubo ninguna falla en el fin de semana", "Alertmanager no está mandando", "Prometheus no está corriendo, y nadie evalúa las reglas"],
          "python mundo/buzon.py leer 5\npython verificar.py latido",
          "<code>DOCKER_CONFIG=$PWD/.docker docker compose -p dojo-observabilidad start prometheus</code> (o <code>python mundo/despacho.py arrancar</code>). El silencio no es buena noticia: Prometheus no puede avisar de sí mismo; el latido que deja de llegar sí."),
    falla("sonda-sin-documento", "sonda", "sonda",
          f"Todas las piezas están up y los abogados no notan nada, pero <code>verificar.py sonda</code> falla: la pregunta de prueba falla ahora mismo, y el log de blackbox dice «{num(r'msg=\"([^\"]+)\"', F('sonda-sin-documento sintoma'))}»",
          ["chat-chico está caído", "la llave de la sonda venció", "la respuesta cambió: el servicio ya no encuentra el documento de prueba"],
          "python mundo/servicio.py estado\ncurl -s -X POST http://127.0.0.1:9976/preguntar -H \"Authorization: Bearer $(cat observabilidad/secretos/sonda.llave)\" -H \"X-Persona: sonda\" … \n# y el up de cada job",
          "<code>python mundo/servicio.py indexar</code>: el índice completo, con PRUEBA-0001. El documento de la sonda es parte del sistema: se documenta y se protege, no se limpia."),
    falla("kv-recortado", "preemption", "motores",
          f"r2 contesta y está up, pero <code>verificar.py motores</code> falla: {num(r'✗ motores\s+([^\n]*)', F('kv-recortado sintoma'))}",
          ["r2 tiene otro modelo", "r2 arrancó con menos memoria para el KV cache", "Prometheus lee mal la métrica de r2"],
          "grep -n \"^MEMORIA\" motores.env\npython mundo/motores.py log r2 | grep -E \"Available KV cache|GPU KV cache size|gpu_memory_utilization\"",
          "<code>MEMORIA_R2=</code> (vacío) en <code>motores.env</code>, <code>python mundo/motores.py parar r2</code> y <code>arrancar r2</code>. Una réplica distinta de las demás es una falla esperando la hora pico."),
    falla("scrape-puerto", "up", "scrape",
          f"Llega ReplicaCaida, pero r3 contesta sus preguntas. <code>verificar.py scrape</code>: {num(r'✗ scrape\s+([^\n]*)', F('scrape-puerto sintoma'))}",
          ["r3 está caída", "Prometheus busca a r3 donde no está", "r3 cambió de llave"],
          "grep -n \"820\\|823\" observabilidad/prometheus.yml\ncurl -s -o /dev/null -w \"r3 en tu Mac: HTTP %{http_code}\\n\" http://127.0.0.1:8203/health",
          "El puerto 8203 de vuelta en <code>prometheus.yml</code> y <code>python mundo/recargar.py prometheus</code>. up = 0 quiere decir «Prometheus no pudo leer», no «el servidor murió»: antes de reiniciar una réplica, mira si de verdad no contesta."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Un gateway que publica sus métricas con llave, para un lector de solo lectura, sin una sola etiqueta de quién preguntó.",
    "Prometheus en su propia máquina leyendo cada pieza cada 15 s, y la pregunta de prueba cada minuto por el mismo camino que un abogado.",
    "Las alertas del despacho, cada una con su nivel y sus tres líneas, que avisan con una réplica caída y con las tres, y callan de noche.",
    "Pruebas de promtool que atrapan a absent(up) y a count(up == 1) antes de que lleguen a producción.",
    "Un «sigo vivo» que delata a un Prometheus caído, porque él no puede avisar de sí mismo.",
    "Un simulacro con tres piezas tiradas de verdad y cuánto tardó cada aviso, contra su presupuesto.",
    "El modelo y el comando para tu GPU, leídos de nvidia-smi, con FP16 donde no hay BF16.",
]

e["repaso"] = {
    "memo": "<b>Vigilar es saber antes de que llamen, y probar que el aviso llega.</b> "
            "La réplica caída es <code>sum(up{job=\"vllm-chat\"}) &lt; 3</code>: absent(up) calla con una, con tres y con Prometheus caído, y count(up == 1) calla con las tres. "
            f"En el simulacro, el aviso de réplica caída llegó a los {S_REP} s, el de la sonda a los {S_SON} s y el «SIN LATIDO» a los {S_LAT} s; con r2 caída, {REP_PREG} preguntas de los abogados y {REP_ERR} errores: solo la alerta lo dijo. "
            f"Con la etiqueta por persona prendida, 4 personas dejaron {PER_CON} series con su nombre; en el despacho serían ≈ 24,000 series más. "
            f"Y en una GPU de 6 GB cabe Qwen3 4B AWQ en FP16 ({G2060_KV} tokens de KV), no el 1.7B en FP16.",
    "trampa": "Lo que funciona sin dar error y está mal: absent(up) para la réplica caída, la persona como etiqueta, Prometheus en el mismo servidor, una sonda que se conforma con un 200, una réplica con menos memoria que las otras y un puerto mal escrito que parece una caída. "
              "Lo que los atrapa: pruebas de promtool con el peor caso, contar series, un latido que alguien extraña, revisar el texto de la respuesta, comparar las réplicas y leer el lastError antes de reiniciar.",
    "entrevista": [
        {"q": "¿Cómo alertas que se cayó una de tres réplicas?", "a": "Con sum(up{job=\"vllm-chat\"}) < 3 durante 2 min. up vale 1 o 0 por réplica, así que la suma cuenta las vivas y da 0 si caen las tres. absent(up) no sirve (up sigue existiendo, en 0) y count(up == 1) calla con las tres caídas. Y lo pruebo con promtool, incluido el peor caso."},
        {"q": "Si se cae Prometheus, ¿quién avisa?", "a": "Nadie de adentro: Prometheus no puede evaluar su propia caída. Por eso una alerta siempre prendida (el «sigo vivo») que llega a algo de afuera: un correo diario que alguien extraña, o un servicio de dead man's switch. Y Prometheus vive en otra máquina, para que no se caiga con el servidor."},
        {"q": "¿Por qué no pones al usuario como etiqueta en las métricas?", "a": f"Por la cardinalidad: cada valor distinto crea series nuevas en cada histograma. En el dojo, con la etiqueta prendida, 4 personas dejaron {PER_CON} series con su nombre (≈ {PER_CON // 4} cada una); con 200, el disco pasa de unos GB a decenas y el tablero guarda quién preguntó qué. Quién usó cuánto va en el registro del gateway."},
        {"q": "Todo está up. ¿Puede estar caído el servicio?", "a": "Sí: up dice que Prometheus pudo leer el /metrics, no que un usuario reciba la respuesta correcta. Para eso, una sonda que hace una pregunta conocida por el mismo camino y revisa el texto. Un índice sin el documento de prueba contesta 200 con otra cosa: solo la sonda lo ve."},
        {"q": "Llega «réplica caída» pero la réplica contesta. ¿Qué pasó?", "a": "up = 0 es «Prometheus no pudo leer», no «murió». Leo el lastError del target: connection refused en un puerto donde no hay nada es un target mal escrito; 401 es una llave; un timeout, que tardó más que el scrape. Antes de reiniciar, compruebo desde afuera que de verdad no contesta."},
        {"q": "Tienes una RTX 2060 de 6 GB. ¿Qué sirves y cómo?", "a": f"La cuenta: VRAM × 0.9 menos el programa menos los pesos, y lo que queda en tokens de KV. Qwen3 4B en AWQ deja ≈ {G2060_KV} tokens: 2 conversaciones de 4,096. Es Turing (7.5): sin BF16 ni FlashAttention 2, así que --dtype half y que vLLM elija el backend de atención. En Windows, con WSL2 y el driver de Windows."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/ia-privada-observabilidad/CLAUDE.md",
    "guiado": "content/estaciones/ia-privada-observabilidad/prompts/guiado.md",
    "solo": "content/estaciones/ia-privada-observabilidad/prompts/solo.md",
    "romper_ayuda": "content/estaciones/ia-privada-observabilidad/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/ia-privada-observabilidad/prompts/romper-solo.md",
}

(APP / "content/estaciones/ia-privada-observabilidad.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
