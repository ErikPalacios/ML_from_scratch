"""Arma content/estaciones/ia-privada-gateway.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e4 /ruta/venv && bash probar-fallas.sh /ruta/e4   # deja /ruta/e4.log y /ruta/e4-fallas.log
    python3 contenido.py /ruta/e4                                         # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, y el código de cada paso
sale de los archivos de esta solución. El gateway es LiteLLM 1.111.0 de verdad; los motores, el vLLM del dojo
(simulado): la página lo dice en cada tiempo.
"""
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
RUTA = str(CARPETA)


def limpia(t: str) -> str:
    """Las rutas de la máquina de prueba, como las vería la persona en su kit."""
    t = re.sub(r"/[^\s'\"]*?/venv-gw/lib/python3\.\d+/site-packages", ".venv/lib/python3.14/site-packages", t)
    t = re.sub(r"\./\.\./venv-gw", ".venv", t)
    return t.replace(RUTA + "/", "").replace(RUTA, ".")


LOG = limpia(Path(f"{CARPETA}.log").read_text())
LOGF = limpia(Path(f"{CARPETA}-fallas.log").read_text())
PROBAR = (SOL / "probar.sh").read_text()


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


def P(nombre: str) -> str:
    """El comando tal como lo corre probar.sh en la sección «nombre» (para no escribirlo dos veces)."""
    m = re.search(r'^paso "' + re.escape(nombre) + r'" (.*?)(?=^paso |^usa |^cp |^config_paso |^cat |^python |^#|\Z)', PROBAR, re.S | re.M)
    if not m:
        sys.exit(f"no está el paso «{nombre}» en probar.sh")
    c = m.group(1).strip()
    if c.startswith('python -c "'):
        c = c.replace('\\"', '"')
    if c.startswith("sh -c '") and c.endswith("'"):
        c = c[7:-1]
    return c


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
SIM = "Los tiempos son del vLLM del dojo (simulado) pasando por un LiteLLM de verdad: la cuenta de servilleta, no una medición en una GPU."
M = "sk-dojo-maestra-9d41c7e2b8"

# los números del dojo que se citan en el texto
ARRANQUE_S = num(r"en (\d+) s · LiteLLM", L("p2 arrancar"))
OVER = L("p2 overhead")
OVER_P50 = num(r"p50 ([\d.]+) ms", OVER)
OVER_MAX = num(r"máx ([\d.]+) ms", OVER)
OVER_1 = f'{float(num(r"overhead-duration-ms: ([\d.]+)", L("p2 pregunta"))):.0f}'
CUOTA_B = L("p4 cuota")
B_PASAN = len(re.findall(r"^#\d 200", CUOTA_B, re.M))
B_429 = re.search(r"^#(\d) 429", CUOTA_B, re.M).group(1)
B_REM = num(r"Remaining: ([\d,]+)", CUOTA_B)
COMP = L("p5 comparar")
SH_P95 = num(r"simple-shuffle\s+\d+\s+[\d.]+s\s+([\d.]+)s", COMP)
SH_MAX = num(r"simple-shuffle\s+\d+\s+[\d.]+s\s+[\d.]+s\s+([\d.]+)s", COMP)
LB_P95 = num(r"least-busy\s+\d+\s+[\d.]+s\s+([\d.]+)s", COMP)
LB_MAX = num(r"least-busy\s+\d+\s+[\d.]+s\s+[\d.]+s\s+([\d.]+)s", COMP)
SH_PICO = max(int(x) for x in re.findall(r"\((\d+)\)", re.search(r"^simple-shuffle.*$", COMP, re.M).group(0)))
LB_PICO = max(int(x) for x in re.findall(r"\((\d+)\)", re.search(r"^least-busy.*$", COMP, re.M).group(0)))
SIMU = L("p6 simulacro")
SIMU_REINT = num(r"reintentos: (\d+)", L("p6 verificar"))
UNA = re.search(r"una_caida:\n(.*?)\n\n", SIMU, re.S).group(1)
UNA_RESP = len(re.findall(r"respaldos [1-9]", UNA))

e = {
    "id": "gateway", "patron": "llm", "rama": "ia-privada", "etapa": "orquestacion", "num": 4,
    "titulo": "Gateway de modelos", "nav": "Gateway de modelos",
    "pregunta": "¿Cómo pones una sola puerta delante de varios modelos y sus copias, que sepa qué app y qué persona pide, cuánto le toca a cada quien, qué hacer si una copia se cae, y que nunca mande un expediente fuera del despacho?",
    "version": "2026-11-30",
}

e["mapa"] = {
    "resumen": "En la estación 3 una copia de vLLM atendía a quien tuviera su clave. El despacho tiene <b>3 copias</b> de Qwen3 32B (una por L40S), un <b>modelo chico de respaldo</b> y <b>200 personas</b> que entran por Open WebUI. Delante va un <b>gateway</b>: un solo punto de entrada que recibe cada pregunta, revisa <b>quién</b> la manda (la clave de la app y la persona), le aplica su <b>cuota</b>, elige a qué <b>copia</b> va, la <b>reintenta</b> o la manda al <b>respaldo</b> si algo falla, y anota una fila en su <b>registro</b> sin guardar el texto. El del despacho es <b>LiteLLM</b> 1.111.0. Aquí lo configuras de verdad: el gateway es LiteLLM real, con su base en Postgres; detrás, los motores son el <b>vLLM del dojo</b> de la estación 3 (un simulador que contesta como vLLM y tarda lo que diría la cuenta de servilleta de una L40S). Vas a descubrir algo que la ficha no sabía: <b>la cuota de 936 tokens por minuto no se puede escribir así en LiteLLM</b>, porque una sola pregunta del despacho pesa 6,500. Cada término se explica abajo, en el paso donde se usa. <b>Dónde corre:</b> todo en tu Mac, sin GPU (Python, Docker para Postgres y ≈ 600 MB de LiteLLM).",
    "entra": [
        "las 3 copias de chat-grande (Qwen3 32B en AWQ, una por L40S) y el chat-chico de respaldo: en tu Mac, 4 motores del vLLM del dojo en 127.0.0.1:8101–8104",
        "LiteLLM proxy 1.111.0 (25-nov-2026, licencia MIT salvo su carpeta enterprise) y su base en Postgres 17 (Docker)",
        "la ficha del despacho: 200 personas, 750 preguntas en la hora pico (0.21 por segundo), preguntas de ≈ 6,000 tokens de entrada y 500 de salida, 7,200 tokens de salida por minuto de capacidad y una cuota de ≈ 936 tokens por minuto por persona",
    ],
    "sale": [
        "<code>gateway.env</code> y <code>config.yaml</code>: chat-grande con sus 3 copias y chat-chico, todo dentro de la red, con reintentos, pausa, respaldo, timeouts y el registro sin texto",
        "<code>pipeline/claves.py</code>: una clave virtual por app (Open WebUI, la sonda y las pruebas), cada una con solo sus modelos y sus límites, y el presupuesto «abogada» que se aplica a cada persona",
        "<code>cuota.env</code>: la cuota de la ficha traducida a lo que LiteLLM sabe hacer: una ventana de 1 minuto con lugar para 3 preguntas y un presupuesto por hora con los 936 de la ficha",
        "<code>pipeline/reparto.py</code> y <code>pipeline/respaldo.py</code>: la hora pico medida con dos formas de repartir, y un simulacro de copias caídas",
    ],
    "escala": [
        {"que": "El gateway", "ref": "LiteLLM 1.111.0 en la zona de servicio (otra máquina), puerto 4000, detrás de Open WebUI", "taller": "LiteLLM 1.111.0 en tu Mac, en 127.0.0.1:4000"},
        {"que": "Los motores", "ref": "3 vLLM 0.34.0 en 3 L40S y un modelo chico, en la zona de modelos", "taller": "4 motores del vLLM del dojo (simulados) en 127.0.0.1:8101–8104"},
        {"que": "La base", "ref": "Postgres con claves, presupuestos y 90 días de registro, con respaldo cifrado", "taller": "Postgres 17 en un contenedor de Docker, que se borra cuando quieras"},
        {"que": "Las personas", "ref": "200 abogados y asistentes por Open WebUI con SSO de Entra; su Id viaja en cada pregunta", "taller": "personas de prueba (ana, beto, carla) en el encabezado X-OpenWebUI-User-Id, con la clave de Open WebUI"},
        {"que": "La hora pico", "ref": "0.21 preguntas por segundo durante una hora", "taller": "0.21 por segundo durante ≈ 5 minutos (60 preguntas): la misma tasa, más corta"},
    ],
}

e["precalculos"] = {
    "intro": "Antes de escribir nada, las cuentas de servilleta del gateway: cuánto le toca a cada persona y cómo se escribe eso en LiteLLM, cuántas preguntas a la vez ve cada copia, qué tan mal puede repartir el azar, cuánto aguanta el despacho con una copia caída, cuánto pesa el registro y cuánto tarda el gateway mismo. Cada una en el despacho (con su ficha) y en el dojo. Aquí el dojo trabaja a la escala del despacho: la misma tasa de la hora pico y los mismos números de cuota, porque el gateway es el de verdad.",
    "cuentas": [
        {"id": "cuota", "pregunta": "¿Cuántos tokens por minuto le tocan a cada abogada, y cómo se escribe eso en LiteLLM?",
         "formula": "cuota de salida = capacidad de salida ÷ personas activas; en tokens totales = cuota de salida ÷ salida por pregunta × (entrada + salida). La ventana de LiteLLM es de 1 minuto y revisa la pregunta antes de mandarla: tiene que caber por lo menos una entera",
         "ref": {"cuenta": "7,200 tokens de salida por minuto ÷ 100 personas activas = 72; × 6,500 ÷ 500 = 936 tokens por minuto", "valor": "936 no cabe ni una pregunta (6,500). Se escribe como ventana de 19,500 (la cubeta de 3 preguntas) y presupuesto de 56,160 tokens por hora (936 × 60)"},
         "taller": {"cuenta": "los mismos números, en el gateway de verdad", "valor": f"con la cubeta, pasan {B_PASAN} preguntas seguidas y la {B_429}.ª recibe 429; con 936, la primera ya recibe 429"},
         "decide": "La cuota de la ficha es un promedio sostenido; LiteLLM la cuenta en una ventana de un minuto. Lo que se promete por minuto va en la ventana (lo que cabe de golpe) y lo sostenido va en un presupuesto más largo.",
         "conceptos": ["ventana", "cubeta", "presupuesto"],
         "comprueba": cmd(P("pc cuota"), L("pc cuota"), "La cuenta de la ficha. Que «no cabe ni una» lo confirma el gateway de verdad en el paso 4.")},
        {"id": "pico", "pregunta": "¿Cuántas preguntas a la vez ve cada copia en la hora pico?",
         "formula": "ley de Little: a la vez = llegadas por segundo × segundos que dura cada una; repartidas entre las copias",
         "ref": {"cuenta": "750 por hora = 0.208/s × 27 s", "valor": "≈ 5.6 a la vez, ≈ 1.9 por copia: pocas, así que el primer token lo marca el prefill de cada pregunta (≈ 2.4 s) más lo que espere detrás de otro prefill en su copia"},
         "taller": {"cuenta": "la misma tasa contra las 3 copias simuladas (paso 5)", "valor": "≈ 1.9 por copia en promedio; el pico por copia lo dice la prueba"},
         "decide": "Con ≈ 2 por copia, el gateway no reparte una fila larga: reparte prefills de 6,000 tokens. Si dos caen juntos en una copia mientras otra está libre, el segundo espera el prefill del primero. Por eso importa cómo elige la copia.",
         "conceptos": ["enrutamiento"],
         "comprueba": cmd(P("pc pico"), L("pc pico"))},
        {"id": "azar", "pregunta": "¿Qué tanto sube el primer token si el gateway reparte al azar?",
         "formula": "TTFT p95 con fila = prefill + la espera detrás de otros prefills en la misma copia; depende de cómo se elige la copia",
         "ref": {"cuenta": "la simulación de la lección «De requisitos a hardware» con 3 L40S a 0.208/s", "valor": "≈ 4.2 s al azar, ≈ 3.3 s contando las abiertas (least-busy) y 2.38 s (el prefill solo) por turno o viendo la fila"},
         "taller": {"cuenta": "60 preguntas a 0.21/s por el gateway, con cada estrategia (motores simulados)", "valor": f"al azar: p95 {SH_P95} s, máx {SH_MAX} s; least-busy: p95 {LB_P95} s, máx {LB_MAX} s"},
         "decide": "El azar no se nota en el promedio: se nota en la cola. Con 60 preguntas el p95 casi no separa las dos estrategias (su intervalo llega hasta la más lenta), pero el máximo y el pico por copia sí. El despacho elige least-busy.",
         "conceptos": ["enrutamiento"],
         "confirma": "Paso 5 (<code>python pipeline/reparto.py --comparar</code>)."},
        {"id": "una-fuera", "pregunta": "¿Cuánto aguanta el despacho con una copia caída?",
         "formula": "capacidad = copias × lugares rápidos × 3,600 ÷ segundos por respuesta",
         "ref": {"cuenta": "2 copias × 2 lugares a 20 tokens/s × 3,600 ÷ 27 s", "valor": "≈ 533 preguntas por hora contra 750 en el pico: el gateway sigue contestando, pero más lento"},
         "taller": {"cuenta": "el simulacro del paso 6: copia-2 caída y luego las tres", "valor": f"con una caída, todas contestan ({SIMU_REINT} reintentos); sin ninguna, contesta chat-chico"},
         "decide": "Que el gateway esconda una copia caída es bueno para el abogado y malo si nadie lo ve: en la hora pico se nota como lentitud, no como error. Por eso /health del gateway va en el tablero, y la reparación se hace fuera del pico.",
         "conceptos": ["reintentos", "respaldo"],
         "comprueba": cmd(P("pc pico"), L("pc pico", filtro="copia fuera"), "La última línea de la cuenta anterior."),
         "confirma": "Paso 6 (<code>python pipeline/respaldo.py</code>)."},
        {"id": "registro", "pregunta": "¿Cuánto pesa el registro del gateway en 90 días?",
         "formula": "filas = preguntas por día × días de retención; tamaño = filas × lo que pesa una fila",
         "ref": {"cuenta": "3,000 preguntas al día × 90 días, a ≈ 1 KB por fila (supuesto)", "valor": "270,000 filas, ≈ 276 MB: nada para Postgres, siempre que no lleve el texto"},
         "taller": {"cuenta": "una pregunta de prueba con una marca, y su fila", "valor": "una fila por pregunta: quién, cuántos tokens, qué copia y cuánto tardó; la marca no aparece"},
         "decide": "El registro sirve para cobrar, cuidar la cuota y depurar sin leer expedientes. Con el texto, cada fila se vuelve una copia del secreto profesional en una base pensada para números.",
         "conceptos": ["registro"],
         "comprueba": cmd(P("pc registro"), L("pc registro"))},
        {"id": "latencia", "pregunta": "¿Cuánto tarda el gateway mismo?",
         "formula": "lo que agrega el gateway = tiempo total de la respuesta − tiempo del motor (LiteLLM lo dice en x-litellm-overhead-duration-ms)",
         "ref": {"cuenta": "el presupuesto de latencia del despacho", "valor": "≈ 20 ms para la red y el gateway, de 2,000 (un supuesto de la lección «De requisitos a hardware»)"},
         "taller": {"cuenta": "20 preguntas cortas por el gateway, en tu Mac", "valor": f"p50 ≈ {OVER_P50} ms, máx {OVER_MAX} ms (LiteLLM de verdad en una Mac: este sí es un número medido)"},
         "decide": f"Junto a un prefill de ≈ 2.4 s, lo del gateway es chico; contra un presupuesto de 20 ms, no. Se mide en el servidor del despacho antes de prometerlo, y la primera pregunta después de arrancar es más lenta (en el dojo, {OVER_1} ms).",
         "conceptos": ["gateway"],
         "confirma": "Paso 2 (los encabezados <code>x-litellm-…</code> de una respuesta)."},
    ],
}

C = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    C.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("gateway", "Gateway de LLMs", "LLM gateway, AI gateway",
    "Un servidor que se pone delante de los modelos: recibe cada petición, revisa quién la manda, le aplica su cuota, elige el modelo y la copia, reintenta si falla y la anota.",
    "Como la recepción de un edificio de oficinas: nadie sube directo; ahí revisan tu gafete, te dicen a qué piso ir y anotan que entraste, sin leer lo que llevas.",
    "Las apps piden «chat-grande», no «la L40S 2». Si el despacho cambia de modelo, de copias o de política, cambia una línea del gateway y ninguna app.",
    "Creer que la clave de vLLM ya es un gateway. Es una sola llave para todos: no sabe quién pidió, no limita a nadie y no reparte entre copias.")
con("litellm", "LiteLLM proxy y su config.yaml", "LiteLLM proxy, model_list, hosted_vllm",
    "El gateway del despacho. Su config.yaml dice qué nombres ven las apps (model_name) y a qué motor va cada uno; hosted_vllm/ dice que del otro lado hay un vLLM.",
    "Como el directorio del edificio: «Contabilidad: piso 3, oficinas A, B y C». Las apps solo saben «Contabilidad».",
    "El mismo model_name tres veces son tres copias del mismo modelo: así se escriben las 3 L40S. Cada copia lleva su model_info.id, que aparece en el registro y en los encabezados.",
    "Escribir la clave de los motores en el YAML. Va como os.environ/VLLM_CLAVE: el archivo se puede leer, compartir o subir sin regalar nada.")
con("clave-maestra", "Clave maestra", "master key",
    "La clave de administrar LiteLLM: crea y borra claves, cambia presupuestos y lee el registro. Empieza con sk- y vive en una variable de entorno.",
    "Como la llave maestra de un hotel: abre todos los cuartos. No se le da a ningún huésped, aunque «solo quiera entrar al suyo».",
    "Solo la usan los scripts de administración. Si se filtra, se cambia y se revisa el registro.",
    "Dársela a una app porque «así funciona»: cualquiera que lea su configuración administra el gateway entero.")
con("clave-virtual", "Clave virtual", "virtual key",
    "Una clave que crea el gateway (/key/generate) y guarda en su base, con alias, los modelos que puede usar y sus límites. Una por app: Open WebUI, la sonda, las pruebas.",
    "Como las tarjetas de acceso de un edificio: cada empleado tiene la suya, abre solo sus pisos y se puede dar de baja sin cambiar la cerradura.",
    "Si una app se descompone o se filtra su clave, se corta solo esa. Y el registro dice qué app pidió cada cosa.",
    "Una clave sin límites puestos no tiene límites: en LiteLLM, lo que no escribes vale null y no se revisa.")
con("cliente-final", "La persona detrás de la app", "end user, customer, user_header_mappings",
    "Las 200 personas entran con la misma clave de Open WebUI; las distingue su Id, que Open WebUI manda en un encabezado y LiteLLM lee como customer, con su presupuesto.",
    "Como la recepción que no conoce a cada visitante, pero anota el nombre en el gafete de invitado y le cobra su consumo a cada uno.",
    "Así la cuota es por persona y no por app: una abogada que se pasa no deja sin servicio a las otras 199. La ficha decía «por probar en el piloto»: el paso 4 lo prueba.",
    "Confiar en un Id que manda cualquiera. Solo vale si quien lo manda es una app con su clave, que sacó el Id del SSO; por eso la clave de Open WebUI no se comparte.")
con("ventana", "La ventana de tpm_limit", "tpm_limit, fixed window, 429",
    "En LiteLLM, tpm_limit cuenta tokens en una ventana de 1 minuto y revisa la pregunta antes de mandarla: si no cabe en lo que queda, 429 con Retry-After.",
    "Como un cajero con tope por día que revisa el retiro antes de dar el dinero: si pides 6,500 y tu tope es 936, no te da ni un peso, aunque no hayas sacado nada.",
    "Es la defensa rápida: corta a quien manda muchas preguntas de golpe. Pero su número tiene que ser por lo menos una pregunta entera.",
    "Copiar a tpm_limit el promedio sostenido de la ficha (936). Con preguntas de 6,500 tokens, nadie pasa nunca, y el mensaje dice «Remaining: 936».")
con("cubeta", "La cubeta de tokens", "token bucket, burst",
    "Una cuota con dos números: cuánto cabe de golpe (la cubeta) y a qué ritmo se rellena. La ficha: 3 a 5 preguntas de golpe, rellenándose a 936 tokens por minuto.",
    "Como una garrafa con una llave abierta: puedes servir varios vasos seguidos, pero se rellena despacio; si la vacías, esperas.",
    "Deja que una abogada haga 3 preguntas seguidas sin esperar, sin que pueda sostener ese ritmo toda la hora.",
    "Buscar en LiteLLM «la cubeta» con ese nombre: no la tiene. Se arma con dos piezas: la ventana de un minuto (lo de golpe) y un presupuesto por hora (lo sostenido).")
con("presupuesto", "Presupuesto con periodo", "max_budget, budget_duration",
    "Un tope de gasto que se reinicia cada periodo (budget_duration: 1h). Se revisa después de cada pregunta: la que lo cruza pasa, y la siguiente recibe un error de presupuesto.",
    "Como la tarjeta del comedor que se recarga cada hora: con el último saldo te dan el plato completo aunque cueste más; el siguiente ya no.",
    "Con un «precio» de US$1 por millón de tokens en cada motor (input_cost_per_token), el presupuesto cuenta tokens: 56,160 por hora son los 936 por minuto de la ficha.",
    "Esperar un 429. El presupuesto vencido contesta con su propio error (ExceededBudget), y se cobra después: el que lo cruza ya pasó.")
con("enrutamiento", "Cómo elige la copia", "routing_strategy: simple-shuffle, least-busy",
    "simple-shuffle reparte al azar (lo que la documentación recomienda en producción); least-busy manda a la copia con menos llamadas en curso en ese gateway.",
    "Como asignar cajas en un súper: al azar, a veces dos carritos llenos caen en la misma caja con otra vacía; viendo cuál tiene menos gente, casi nunca.",
    "Con ≈ 2 preguntas por copia, el azar junta dos prefills de 6,000 tokens en una L40S: el segundo espera ≈ 2 s más. Se ve en la cola, no en el promedio.",
    "Medir con pocas peticiones y concluir «da igual»: el p95 de 60 tiene un intervalo ancho. Mira también el máximo y el pico por copia. Y con varios gateways sin Redis, least-busy cuenta solo lo suyo.")
con("reintentos", "Reintentos y pausa", "num_retries, allowed_fails, cooldown_time",
    "Si una copia falla, el gateway reintenta en otra (num_retries). Si falla más de allowed_fails veces en poco tiempo, la saca de la rotación cooldown_time segundos.",
    "Como un mesero que, si la cocina 2 no contesta, lleva la orden a la 1; y si la 2 falla tres veces, deja de mandarle órdenes un rato.",
    "Una L40S que se reinicia no se come las preguntas de todos: nadie ve un error. Se ve en x-litellm-attempted-retries y en /health.",
    "No escribirlos: según la documentación, en varios casos el router no reintenta por omisión (0), y no lo dice igual en todas sus páginas. Lo que importa se escribe.")
con("respaldo", "Respaldo dentro de la red", "fallbacks",
    "Si un modelo falla tras sus reintentos, el gateway manda la pregunta a otro (fallbacks). En el despacho, chat-grande → chat-chico, los dos en su red.",
    "Como la planta de luz de un hospital: si se va la luz, entra la planta del sótano, no un cable al edificio de enfrente.",
    "El día que se caen las 3 copias, los abogados reciben respuestas más simples en vez de un error. Ojo: solo si la clave de quien pregunta también puede usar el modelo de respaldo.",
    "Un respaldo a una API pública «por si acaso»: el día que algo falla, los expedientes salen a internet sin que nadie lo decida. Y olvidar que el respaldo respeta la clave: si quien pregunta no puede usar chat-chico, LiteLLM se lo salta (enforce_fallback_model_access).")
con("timeout", "Timeout de un LLM", "request_timeout, stream_timeout",
    "El máximo que el gateway espera una respuesta (request_timeout; en algunos streams cuenta por pedazo). Una del despacho dura ≈ 27 s y un resumen ≈ 75 s: el despacho usa 300.",
    "Como colgarle a alguien que dicta una carta larga porque «una llamada normal dura 20 segundos».",
    "Si es corto, el gateway corta respuestas sanas, las reintenta y las manda al respaldo: tardan más y salen peores, sin error a la vista.",
    "Copiar el timeout de una API web (20–30 s). El de un LLM es varias veces la respuesta más larga que esperas.")
con("registro", "El registro sin texto", "spend logs, turn_off_message_logging",
    "LiteLLM guarda una fila por pregunta (/spend/logs): quién, qué modelo y copia, tokens y tiempo. turn_off_message_logging: true deja fuera el texto.",
    "Como la bitácora de la caseta: placas, hora de entrada y de salida. No anota lo que trae cada coche en la cajuela.",
    "Sirve para cobrar, cuidar cuotas y depurar. En el despacho vive 90 días: 270,000 filas que no deben contener un solo expediente.",
    "Prender store_prompts_in_spend_logs «para depurar esta semana»: desde ese momento la base guarda fragmentos de expedientes, y sus respaldos también.")
con("sin-internet", "LiteLLM sin internet", "LITELLM_OFFLINE_MODE, LITELLM_LOCAL_MODEL_COST_MAP",
    "LITELLM_OFFLINE_MODE=true apaga lo que LiteLLM buscaría solo en internet; LITELLM_LOCAL_MODEL_COST_MAP=True usa la tabla de precios del paquete y no la de GitHub.",
    "Como desconectar del wifi la impresora de la oficina: sigue imprimiendo, solo deja de «buscar actualizaciones».",
    "El gateway vive en una zona sin salida a internet; si al arrancar intenta bajar algo, espera, falla o, peor, sale.",
    "Creer que con dos variables ya no sale nada. Siempre hay una llamada que nadie documentó: lo que lo prueba es el firewall en «negar y registrar».")
con("health", "/health contra /health/liveliness", "liveness vs. health of the deployments",
    "/health/liveliness dice si el proceso del gateway vive. /health (con la maestra) llama a cada motor y dice cuáles están sanos y cuáles no.",
    "Como preguntar «¿hay alguien en la recepción?» contra «¿funcionan los tres elevadores?».",
    "Las preguntas siguen contestando con una copia caída (reintentos), así que solo /health lo delata. Es lo que va en el tablero.",
    "Vigilar solo liveliness: el gateway vive aunque la mitad de los motores estén muertos. Y al revés: /health manda una pregunta de prueba a cada motor cada vez que lo llamas; el tablero lo lee cada minuto, no cada segundo (o prende los chequeos en segundo plano).")
con("base", "La base de LiteLLM", "PostgreSQL, Prisma, DATABASE_URL",
    "Sin base, LiteLLM solo tiene la clave maestra. Las claves virtuales, los presupuestos y el registro viven en Postgres; Prisma es la pieza con la que LiteLLM la usa.",
    "Como el archivero de la recepción: sin él, solo existe la llave maestra y nadie recuerda a quién se le dio qué tarjeta.",
    "Es una pieza más que respaldar (va en el plan de respaldos del despacho) y la razón de que el primer arranque tarde: LiteLLM crea sus tablas.",
    "Instalar LiteLLM con pip y que no arranque: en la 1.111.0 hay que fijar prisma==0.11.0 y generar su cliente una vez (mundo/preparar.py).")
con("simulador", "El vLLM del dojo", "simulator",
    "El simulador de la estación 3: contesta como vLLM 0.34.0 y tarda lo que diría la cuenta de servilleta de una L40S. Aquí son 4: tres copias y el chico.",
    "Como los muñecos de prueba de choque: no son personas, pero se mueven como una y dejan ver qué hace el cinturón.",
    "Permite ver lo que hace el gateway (reparto, reintentos, respaldo) con tiempos parecidos a los del despacho, sin 4 GPUs.",
    "Tomar sus tiempos como medidos. El gateway es real; lo que tardan los motores es la cuenta.")
e["conceptos"] = C

e["mundo"] = {
    "resumen": "El kit trae el despacho en miniatura para que el gateway sea lo único que escribes. <code>mundo/motores.py</code> levanta <b>4 motores</b> con el vLLM del dojo de la estación 3 (3 copias de Qwen3 32B en AWQ, cada una «en una L40S», en 127.0.0.1:8101–8103, y el chico, Qwen3 8B en AWQ «en una L4», en 8104), con la misma clave que la estación 3, y la <b>base de LiteLLM</b>: un Postgres 17 en Docker. <b>El gateway es LiteLLM 1.111.0 de verdad</b> (pip, con Prisma fijado en 0.11.0); <code>mundo/gateway.py</code> lo arranca con tu <code>config.yaml</code> y tu <code>gateway.env</code>, como lo haría systemd en el despacho. Los tiempos de los motores son la cuenta de servilleta (simulados); todo lo demás (401, 403, 429, reintentos, respaldo, registro) es lo que hace LiteLLM.",
    "trae": [
        {"que": "mundo/motores.py", "detalle": "<code>arrancar</code> levanta los 4 motores y Postgres y espera a que contesten; <code>parar</code> (todo o uno: <code>parar copia-2</code>), <code>estado</code> y <code>log &lt;motor&gt;</code>. Es el despacho: no se toca."},
        {"que": "mundo/gateway.py", "detalle": "<code>arrancar</code> corre <code>litellm --config config.yaml</code> en segundo plano con las variables de <code>gateway.env</code> y espera a <code>/health/liveliness</code> (≈ 1 min; la primera vez ≈ 1.5, crea sus tablas); <code>parar</code>, <code>estado</code> y <code>log</code>, con el log en <code>.taller/gateway.log</code>."},
        {"que": "mundo/vllm_dojo.py, modelos.json y gpus.json", "detalle": "El vLLM del dojo de la estación 3 y los números del modelo grande, del chico, de la L40S y de la L4."},
        {"que": "mundo/dataset.py", "detalle": "<code>preguntas(n, semilla)</code>: las preguntas del despacho (≈ 6,000 tokens, ficticias), las mismas de la estación 3."},
        {"que": "mundo/preparar.py", "detalle": "Después de <code>pip install</code>: genera el cliente de Prisma con el esquema de LiteLLM 1.111.0. Una sola vez."},
        {"que": "verificar.py y romper.py", "detalle": "Los 10 checks (de <code>mundo</code> a <code>registro</code>) y las 6 fallas: la cuota de la ficha, el respaldo a internet, la maestra en Open WebUI, la copia caída, el registro con texto y el timeout corto."},
    ],
    "tu_pipeline": [
        {"archivo": "gateway.env", "hace": "Paso 1: la clave maestra, la base, la clave de los motores, dónde escucha el gateway y el modo sin internet."},
        {"archivo": "config.yaml", "hace": "Pasos 2, 4 y 5: los modelos y sus copias, reintentos, pausa, respaldo, timeout, el registro sin texto; luego los precios y la cuota por persona, y la forma de repartir."},
        {"archivo": "pipeline/claves.py", "hace": "Pasos 3 y 4: una clave virtual por app y el presupuesto «abogada»; escribe <code>claves.local.json</code> y <code>webui.env</code>."},
        {"archivo": "cuota.env", "hace": "Paso 4: la cuota de cada persona, en tokens."},
        {"archivo": "pipeline/reparto.py", "hace": "Paso 5: la hora pico contra el gateway, con cada forma de repartir."},
        {"archivo": "pipeline/respaldo.py", "hace": "Paso 6: el simulacro de copias caídas."},
    ],
    "requisitos": [
        "Una Mac (o Linux) con Python 3.10 a 3.15 (lo que pide LiteLLM 1.111.0); se probó con 3.14.3 en un MacBook Air M4. Sin GPU",
        "Docker Desktop abierto, para el Postgres del gateway (postgres:17-alpine, ≈ 100 MB)",
        "≈ 600 MB para el entorno de LiteLLM, e internet solo para instalarlo y para que Prisma baje sus binarios la primera vez",
        "Los puertos 4000, 5433 y 8101–8104 libres",
    ],
    "sustituciones": [
        {"nube": "3 vLLM 0.34.0 en 3 L40S y un modelo chico", "local": "4 motores del vLLM del dojo en tu Mac", "diferencia": "La misma API y los mismos errores: el gateway no nota la diferencia. Los tiempos son la cuenta de servilleta; la GPU de verdad tiene cuellos que la cuenta no ve."},
        {"nube": "Open WebUI con SSO de Entra, que manda el Id de cada persona", "local": "mundo/preguntar.py, con la clave de Open WebUI y un nombre de prueba en X-OpenWebUI-User-Id", "diferencia": "Lo mismo que vería LiteLLM. En Open WebUI ese encabezado se prende con ENABLE_FORWARD_USER_INFO_HEADERS; aquí Open WebUI no se instala."},
        {"nube": "LiteLLM en la zona de servicio, con Postgres respaldado y cifrado", "local": "LiteLLM y Postgres en tu Mac, en 127.0.0.1", "diferencia": "Nadie más llega al puerto. En el despacho, solo Open WebUI, la sonda y la máquina del examen llegan a :4000, y la base va en el plan de respaldos."},
        {"nube": "Una hora pico de una hora entera", "local": "60 preguntas a la misma tasa (≈ 5 min)", "diferencia": "La misma tasa y las mismas preguntas, pero con 60 el p95 tiene un intervalo ancho: sirve para ver la forma (el máximo, el pico por copia), no para firmar."},
    ],
    "arranque": "unzip ia-privada-gateway.zip && cd ia-privada-gateway\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython mundo/preparar.py\npython mundo/motores.py arrancar\npython verificar.py mundo",
    "python": "python",
}

G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el mundo", objetivo="El entorno con LiteLLM 1.111.0, el cliente de su base generado, y los 4 motores y Postgres contestando.",
    conceptos=["simulador", "base"],
    explica="El entorno de Python lleva LiteLLM con su parte de proxy y Prisma fijado (<code>requirements.txt</code>); <code>mundo/preparar.py</code> genera el cliente de la base. <code>mundo/motores.py arrancar</code> levanta lo que en el despacho ya existe: las 3 copias, el chico y Postgres. <code>verificar.py mundo</code> revisa todo eso.",
    codigo=[],
    comandos=[
        cmd("python --version\npip show litellm prisma | grep -E \"^(Name|Version)\"", L("p0 version") + "\n" + L("p0 pip")),
        cmd("python mundo/preparar.py", L("p0 preparar"), "La primera vez Prisma baja sus binarios (≈ 30 s). Con la prisma 0.15.0 que pip elige solo, la 1.111.0 no arranca: por eso va fija."),
        cmd("python mundo/motores.py arrancar", L("p0 motores"), "Los 4 motores son el vLLM del dojo: dicen «simulado» en su primera línea de log."),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd(f"{V} entorno config", L("p0 esqueleto"), "Es lo esperado: <code>gateway.env</code> viene vacío y <code>config.yaml</code> solo trae su contrato."),
        cmd(P("p0 directo"), L("p0 directo"), "Directo a dos motores, sin gateway: así hablaba tu código con vLLM en la estación 3. Después de hoy, ninguna app hace esto."),
    ],
    verifica="<code>verificar.py mundo</code> en verde: Python 3.10 a 3.15, LiteLLM 1.111.0, el cliente de Prisma, Postgres y los 4 motores.",
    ojo="Si <code>motores.py</code> dice que Docker no contesta, abre Docker Desktop y espera a que diga «running». Y si algo ya usa el puerto 4000 o 5433, páralo antes."))

G.append(dict(n=1, id="entorno", titulo="Las variables del gateway", objetivo="<code>gateway.env</code>: la clave maestra, la base, la clave de los motores, dónde escucha el gateway y el modo sin internet.",
    conceptos=["clave-maestra", "sin-internet", "base"],
    explica="Cada línea es una decisión. <b>LITELLM_MASTER_KEY</b>: la clave de administrar (empieza con <code>sk-</code>, larga); nunca sale de este archivo. <b>DATABASE_URL</b>: el Postgres del dojo. <b>VLLM_CLAVE</b>: la de <code>--api-key</code> de los motores; solo la conoce el gateway. <b>GATEWAY_URL</b>: 127.0.0.1:4000, el puerto de LiteLLM; en el despacho, la IP de la zona de servicio. <b>LITELLM_OFFLINE_MODE=true</b> y <b>LITELLM_LOCAL_MODEL_COST_MAP=True</b>: que no busque nada en internet. <code>config.yaml</code> lee estas variables con <code>os.environ/NOMBRE</code>: así ningún secreto queda escrito en el YAML.",
    codigo=[archivo("gateway.env", "bash")],
    comandos=[cmd(f"{V} entorno", L("p1 verificar"))],
    verifica="<code>verificar.py entorno</code> en verde: una clave maestra <code>sk-</code> larga, el Postgres del dojo, la clave de los motores, el gateway en 127.0.0.1:4000 y sin internet.",
    ojo="<code>LITELLM_OFFLINE_MODE</code> ya implica la tabla de precios local (lo dice el código de la 1.111.0); van las dos, como en la ficha. Y ninguna de las dos garantiza que no sale nada: eso lo prueba el firewall.",
    en_pagina={"conceptos": ["clave-maestra", "sin-internet"], "precalculos": []}))

G.append(dict(n=2, id="config", titulo="El gateway: modelos, copias y qué hacer si fallan", objetivo="<code>config.yaml</code>: chat-grande con sus 3 copias y chat-chico, reintentos, pausa, respaldo, timeout y el registro sin texto; arrancarlo y leer lo que contesta.",
    conceptos=["gateway", "litellm", "reintentos", "respaldo", "timeout", "health", "base", "simulador"],
    explica="<code>model_list</code>: <b>chat-grande</b> tres veces, cada una con su <code>api_base</code> (8101, 8102, 8103) y su <code>model_info.id</code> (copia-1 a copia-3); <b>chat-chico</b> una vez (8104). <code>model: hosted_vllm/qwen3-32b</code> dice «del otro lado hay un vLLM que sirve qwen3-32b». <code>router_settings</code>: <code>num_retries: 2</code>, <code>allowed_fails: 3</code> y <code>cooldown_time: 30</code> (más de 3 fallas en poco tiempo y la copia descansa 30 s), y el respaldo <code>chat-grande → chat-chico</code>. Por ahora el reparto es <code>simple-shuffle</code>, el que recomienda la documentación (el paso 5 lo mide). <code>litellm_settings</code>: <code>request_timeout: 300</code> y <code>turn_off_message_logging: true</code>. <code>general_settings</code>: la maestra y la base, de <code>gateway.env</code>. Al arrancar, LiteLLM crea sus tablas (la primera vez) y anuncia los nombres, no los motores.",
    codigo=[{"lang": "yaml", "path": "config.yaml", "code": re.sub(r"\n\s+max_end_user_budget_id: .*", "", re.sub(r"\n\s+(input|output)_cost_per_token: .*", "", re.sub(r", input_cost_per_token: [\d.]+, output_cost_per_token: [\d.]+", "", re.sub(r"\n  user_header_mappings:.*?litellm_user_role: customer", "", code("config.yaml"), flags=re.S)))).replace("routing_strategy: least-busy                  # a la copia con menos llamadas en curso (paso 5: medido contra simple-shuffle)", "routing_strategy: simple-shuffle              # al azar: la que la documentación recomienda (el paso 5 la mide)"),
             "nota": "La versión del paso 2: sin los precios ni la cuota por persona (paso 4) y con el reparto por omisión (paso 5)."}],
    comandos=[
        cmd(f"{V} config", L("p2 verificar config")),
        cmd("python mundo/gateway.py arrancar", L("p2 arrancar"), "La primera vez tarda más: crea sus tablas en Postgres. Después, ≈ 1 minuto (LiteLLM importa mucho)."),
        cmd(P("p2 log"), L("p2 log"), "Las primeras de 252 migraciones: el esquema de la base de la 1.111.0."),
        cmd("curl -s http://127.0.0.1:4000/v1/models", L("p2 sin clave"), "Sin clave, nada. Ni siquiera la lista de modelos."),
        cmd(f'curl -s -H "Authorization: Bearer {M}" http://127.0.0.1:4000/v1/models', L("p2 modelos"), "El gateway anuncia los <b>nombres</b> (chat-grande, chat-chico), no los motores: las apps no saben cuántas copias hay."),
        cmd(P("p2 pregunta"), L("p2 pregunta"), "Los encabezados dicen qué copia contestó (<code>x-litellm-model-id</code>), cuánto tardó todo (<code>response-duration-ms</code>) y cuánto puso el gateway (<code>overhead-duration-ms</code>). " + SIM),
        cmd(P("p2 overhead"), OVER, f"20 preguntas cortas por el gateway: lo que agrega LiteLLM en una Mac, medido de verdad (los motores son simulados, el gateway no). La pregunta del comando anterior, la primera después de arrancar, llevó {OVER_1} ms."),
        cmd(f"{V} gateway copias", L("p2 verificar")),
    ],
    verifica="<code>verificar.py config gateway copias</code> en verde: 3 copias y el chico, todo en 127.0.0.1 con <code>hosted_vllm/</code>, reintentos, pausa, respaldo local, timeout de 300 s y sin texto en el registro; el gateway pide clave, anuncia los dos nombres y su <code>/health</code> ve las 4 sanas.",
    ojo="Usar la clave maestra para probar está bien en este paso; para todo lo demás, desde el paso 3, cada app con su clave virtual.",
    en_pagina={"conceptos": ["gateway", "litellm", "base", "simulador", "reintentos", "respaldo", "timeout", "health"], "precalculos": ["latencia"]}))

G.append(dict(n=3, id="claves", titulo="Una clave por app", objetivo="<code>pipeline/claves.py</code>: una clave virtual para Open WebUI, la sonda y las pruebas, cada una con solo sus modelos y sus límites; y <code>webui.env</code> con la de Open WebUI.",
    conceptos=["clave-virtual", "clave-maestra"],
    explica="<code>clave()</code> crea la clave con <code>POST /key/generate</code> (con la maestra) o, si ya existe, la actualiza con <code>/key/update</code>: el script se puede correr las veces que quieras. <b>open-webui</b>: chat-grande y chat-chico (sin chat-chico, el respaldo no podría contestarle), sin límites por clave (los límites son por persona, paso 4). <b>sonda</b>: solo chat-grande, 2 por minuto, 3,000 tokens, 1 a la vez: si se descompone, no le quita a nadie, y sin chat-chico a propósito: si chat-grande se cae, la sonda tiene que enterarse (paso 6). <b>pruebas</b>: su propia cuota, para que la prueba del paso 5 no cuente como abogadas. Las claves completas solo viven en <code>claves.local.json</code> y <code>webui.env</code>.",
    codigo=[archivo("pipeline/claves.py", "python", "Escribes <code>clave()</code> en este paso y <code>presupuesto()</code> en el siguiente. <code>APPS</code>, <code>main()</code> y <code>listar()</code> vienen en el esqueleto.")],
    comandos=[
        cmd("python pipeline/claves.py", L("p3 claves")),
        cmd("python pipeline/claves.py --listar", L("p3 listar"), "None es «sin límite»: lo que no escribes, LiteLLM no lo revisa."),
        cmd("cat webui.env", L("p3 webui"), "Así se conecta Open WebUI a cualquier servidor compatible con OpenAI. (La clave, recortada.)"),
        cmd('K=$(grep OPENAI_API_KEY webui.env | cut -d= -f2)\ncurl -s http://127.0.0.1:4000/key/generate -H "Authorization: Bearer $K" \\\n  -H "Content-Type: application/json" -d \'{}\'', L("p3 webui admin"), "Con la clave de Open WebUI no se administra nada."),
        cmd('K=$(python -c \'import json; print(json.load(open("claves.local.json"))["sonda"])\')\ncurl -s http://127.0.0.1:4000/v1/chat/completions -H "Authorization: Bearer $K" \\\n  -H "Content-Type: application/json" -d \'{"model": "chat-chico", "messages": [{"role": "user", "content": "Hola"}], "max_tokens": 4}\'', L("p3 sonda chico"), "La sonda solo puede chat-grande: 403."),
        cmd(f"{V} claves", L("p3 verificar")),
    ],
    verifica="<code>verificar.py claves</code> en verde: las tres claves existen con solo sus modelos y sus límites, la de Open WebUI no es la maestra y no crea claves, y la sonda no puede usar chat-chico.",
    ojo="«Para que funcione» no se pega la maestra en ningún lado. Si una app recibe 401 o 403, se le da el modelo que le falta a su clave, no la llave de todo.",
    en_pagina={"conceptos": ["clave-virtual"], "precalculos": []}))

G.append(dict(n=4, id="cuota", titulo="La cuota de cada abogada, en tokens", objetivo="<code>cuota.env</code> y <code>presupuesto()</code>: la cuota de la ficha escrita como LiteLLM la sabe aplicar, a cada persona que llega con su Id, y comprobar que una abogada que se pasa no deja sin servicio a otra.",
    conceptos=["cliente-final", "ventana", "cubeta", "presupuesto"],
    explica="Sin cuota, una persona hace las preguntas que quiera (la primera prueba). La ficha dice ≈ 936 tokens por minuto, con una cubeta de 3 a 5 preguntas. En LiteLLM eso son <b>dos piezas</b> de un mismo presupuesto, «abogada»: <code>tpm_limit: 19500</code> (la ventana de 1 minuto con lugar para 3 preguntas de 6,500), <code>rpm_limit: 4</code>, <code>max_parallel_requests: 2</code>, y <code>max_budget</code> con <code>budget_duration: 1h</code> por los 936 × 60 = 56,160 tokens sostenidos. Para que el presupuesto cuente tokens, cada motor lleva un «precio» de US$1 por millón (<code>input_cost_per_token</code> y <code>output_cost_per_token</code>: 0.000001). Para saber quién es cada persona, <code>user_header_mappings</code> lee el encabezado <code>X-OpenWebUI-User-Id</code> (el que manda Open WebUI con <code>ENABLE_FORWARD_USER_INFO_HEADERS</code>) con el rol <code>customer</code>; y para aplicarle la cuota sin darla de alta una por una, <code>max_end_user_budget_id: abogada</code>.",
    codigo=[archivo("cuota.env", "bash"), archivo("config.yaml", "yaml", "Lo nuevo de este paso: el precio por token de cada despliegue, <code>max_end_user_budget_id</code> y <code>user_header_mappings</code>. (Con <code>least-busy</code>, del paso 5.)")],
    comandos=[
        cmd("python mundo/preguntar.py ana      # 5 preguntas del despacho seguidas, como «ana», desde Open WebUI", L("p4 sin cuota"), "Antes del paso 4: nadie la frena. Los tokens son los que dice el motor (el tokenizer del vLLM del dojo es aproximado)."),
        cmd("python pipeline/claves.py", L("p4 claves"), "Crea (o actualiza) el presupuesto «abogada» y vuelve a pasar por las claves."),
        cmd("python mundo/gateway.py arrancar", L("p4 arrancar"), "Para que lea los precios y <code>max_end_user_budget_id</code>."),
        cmd("python mundo/preguntar.py beto", CUOTA_B, f"La ventana revisa cada pregunta antes de mandarla: con {B_REM} tokens libres, la siguiente (de ≈ 6,000) ya no cabe. Las preguntas de esta prueba pesan de ≈ 4,600 a ≈ 7,000 tokens, así que caben {B_PASAN} y no 3. La 4.ª y la 5.ª ya chocan con el rpm de 4 (Remaining: 0). Cada 429 trae Retry-After: 60, la ventana de un minuto."),
        cmd("python mundo/preguntar.py carla", L("p4 otra"), "Otra persona, la misma clave de Open WebUI, su propia cuota: beto no le quitó nada."),
        cmd("python mundo/preguntar.py ficha-936 1 --tpm 936   # una persona con los 936 de la ficha como ventana", L("p4 936"), "Con los 936 de la ficha como ventana, la primera pregunta ya no cabe: «Remaining: 936», y aun así 429."),
        cmd(f"{V} config cuota", L("p4 verificar")),
    ],
    verifica="<code>verificar.py cuota</code> en verde: la ventana es la cubeta (3 × 6,500, nunca menos de una pregunta), 4 por minuto, 2 a la vez, 56,160 tokens por hora, el precio en cada motor, el presupuesto aplicado a cada persona; una persona de prueba recibe 429 a las pocas preguntas y otra sigue con 200.",
    ojo="Copiar el número de la ficha al campo que se llama igual. La ficha dice «por minuto» como promedio; la ventana de LiteLLM es un tope duro que se revisa antes de mandar. Lo que sostiene el promedio es el presupuesto por hora, que se revisa después: el que lo cruza ya pasó, y el siguiente recibe un error de presupuesto, no un 429.",
    en_pagina={"conceptos": ["cliente-final", "ventana", "cubeta", "presupuesto"], "precalculos": ["cuota"]}))

G.append(dict(n=5, id="reparto", titulo="Cómo reparte entre las 3 copias", objetivo="<code>pipeline/reparto.py</code>: la hora pico del despacho (0.21 preguntas por segundo) contra el gateway, una vez al azar y otra con least-busy; y quedarse con la que deja la cola más corta.",
    conceptos=["enrutamiento"],
    explica="<code>una()</code> manda una pregunta en streaming con la clave «pruebas», lee la copia del encabezado <code>x-litellm-model-id</code> y mide el TTFT (hasta el primer pedazo con texto, como en la estación 3). <code>prueba()</code> manda 60 preguntas del despacho a su hora de Poisson (semilla 11), sin esperar a que contesten las anteriores. <code>resumen()</code> da el TTFT p50, p95 y máximo, cuántas contestó cada copia y el pico de preguntas a la vez en cada una. Se corre con <code>simple-shuffle</code>; se cambia <code>routing_strategy</code> a <code>least-busy</code>, se reinicia el gateway y se corre otra vez.",
    codigo=[archivo("pipeline/reparto.py", "python", "Escribes <code>una()</code>, <code>resumen()</code> y <code>prueba()</code>. <code>llegadas()</code> (de la estación 3), <code>estrategia()</code> y <code>tabla()</code> vienen en el esqueleto.")],
    comandos=[
        cmd("python pipeline/reparto.py        # con routing_strategy: simple-shuffle", L("p5 shuffle"), SIM),
        cmd("# config.yaml: routing_strategy: least-busy\npython mundo/gateway.py arrancar", L("p5 arrancar")),
        cmd("python pipeline/reparto.py        # con least-busy", L("p5 least"), SIM),
        cmd("python pipeline/reparto.py --comparar", COMP, "Entre paréntesis, el pico de preguntas a la vez en cada copia. Mira cuál gana en cada columna: el p95 de 60 preguntas no separa las dos (en las tres corridas que se hicieron al armar esta estación, al azar salió de 3.87 a 4.32 s y con least-busy de 4.05 a 4.09 s); el máximo y el pico por copia sí: al azar una copia llegó a tener 5 o 6 a la vez y su peor primer token pasó de 5 s. " + SIM),
        cmd(f"{V} reparto", L("p5 verificar")),
    ],
    verifica="<code>verificar.py reparto</code> en verde: las dos pruebas a 0.21/s con 60 preguntas y salida de 500, todas bien, las 3 copias trabajando, el resumen igual a la cuenta de verificar, y <code>config.yaml</code> con least-busy.",
    ojo="Con 60 preguntas, el p95 casi no separa las dos: su intervalo llega hasta la más lenta (estación 3). Lo que sí se ve es la cola: el máximo y el pico por copia. Y least-busy cuenta las llamadas en curso de <b>ese</b> gateway: con dos gateways, cada uno ve la mitad (LiteLLM usa Redis para compartirlo).",
    en_pagina={"conceptos": ["enrutamiento"], "precalculos": ["pico", "azar"]}))

G.append(dict(n=6, id="respaldo", titulo="Copias caídas, respaldo y registro", objetivo="<code>pipeline/respaldo.py</code>: se cae una copia y luego las tres, y el gateway sigue contestando dentro de la red; y el registro guarda quién y cuánto, nunca el texto.",
    conceptos=["reintentos", "respaldo", "registro", "health"],
    explica="<code>pregunta()</code> manda una pregunta corta y guarda los encabezados: qué copia contestó, de qué grupo (<code>x-litellm-model-group</code>), cuántos reintentos y cuántos respaldos. <code>simulacro()</code>, con la clave de Open WebUI: para copia-2 y manda 9, de 3 en 3 a la vez (así el reparto también elige la caída); para las otras dos y manda 2 (no queda ninguna copia de chat-grande), y 1 más con la clave de la sonda; arranca todo y espera a que <code>/health</code> vea las 4 sanas. Después, una pregunta con una marca (GIRASOL-7) y su fila en <code>/spend/logs</code>: tiene que decir quién, cuánto y qué copia, sin la marca.",
    codigo=[archivo("pipeline/respaldo.py", "python", "Escribes <code>pregunta()</code> y <code>simulacro()</code>. <code>motores()</code> y <code>sanas()</code> vienen en el esqueleto.")],
    comandos=[
        cmd("python pipeline/respaldo.py", SIMU, f"Con copia-2 caída, todas contestan y ninguna de la caída: cuando el gateway la elige, falla y reintenta en otra copia ({SIMU_REINT} reintentos)" + (f" o salta directo al respaldo ({UNA_RESP} de 9 contestó chat-chico aunque había 2 copias vivas: la 1.111.0 no siempre reintenta antes de ir al respaldo)" if UNA_RESP else "") + ". Sin ninguna copia, chat-chico contesta (respaldos 1). La sonda recibe 500: <b>el respaldo solo se usa si la clave también puede usar chat-chico</b>, y la de la sonda no puede, a propósito: su trabajo es avisar que chat-grande está caído. " + SIM),
        cmd(P("p6 log"), L("p6 log"), "Lo que el gateway anotó mientras tanto."),
        cmd(P("p6 registro"), L("p6 registro"), "Una fila por pregunta: quién (<code>end_user</code>), qué copia, tokens y tiempo. <code>messages</code> y <code>response</code> vacíos." + (" Y contestó <code>chico</code>: la pregunta llegó segundos después del simulacro, con las copias de vuelta pero todavía en su pausa de 30 s. El registro también sirve para ver eso." if "'model_id': 'chico'" in L("p6 registro") else "")),
        cmd(f"{V} respaldo registro", L("p6 verificar")),
        cmd(V, L("fin verificar")),
    ],
    verifica="<code>verificar.py respaldo registro</code> en verde: con una copia caída todas contestaron y ninguna de la caída, sin copias contestó chat-chico y la sonda falló (como debe), todo quedó arriba; y el registro trae a la persona, los tokens y la copia, sin el texto.",
    ojo="Nadie vio un error en todo el simulacro: eso es lo que se quería para el abogado, y es justo por qué una copia caída puede pasar días sin que nadie la note. Lo que la delata es <code>/health</code> del gateway en el tablero.",
    en_pagina={"conceptos": ["registro"], "precalculos": ["una-fuera", "registro"]}))
e["guiado"] = G

e["solo"] = {
    "reglas": [
        "Empieza con <code>python mundo/reiniciar.py</code>: para el gateway, respalda tus archivos y tus resultados en <code>.respaldo/</code>, deja el esqueleto y borra la base del gateway. Después, <code>python mundo/motores.py arrancar</code>.",
        "Sin GUION.md: solo los contratos de arriba de cada archivo y estos objetivos. Claude corre <code>verificar.py</code> y te dice qué falla; no te da código.",
        "Las pruebas de reparto tardan ≈ 5 min cada una: córrelas cuando todo lo demás pase.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El entorno con LiteLLM 1.111.0, su base y los 4 motores.", "check": "mundo"},
        {"n": 2, "objetivo": "Las variables del gateway: una clave maestra que no se adivina, la base del dojo, la clave de los motores, el gateway solo en esta Mac y sin internet.", "check": "entorno"},
        {"n": 3, "objetivo": "Un config.yaml con chat-grande en sus 3 copias y chat-chico, todo dentro del despacho, sin secretos escritos, con reintentos, pausa, respaldo local, un timeout para un LLM y sin texto en el registro.", "check": "config", "pista": "¿Cuánto dura una respuesta del despacho, y cuánto un resumen?"},
        {"n": 4, "objetivo": "El gateway arriba: pide clave y anuncia los nombres, no los motores.", "check": "gateway"},
        {"n": 5, "objetivo": "El gateway ve las 4 copias sanas, y cada api_base sirve el modelo que dice su nombre.", "check": "copias"},
        {"n": 6, "objetivo": "Una clave por app con solo sus modelos y sus límites; Open WebUI sin la maestra.", "check": "claves"},
        {"n": 7, "objetivo": "La cuota de cada persona: lo de golpe, lo sostenido, y que una no le quite a otra.", "check": "cuota", "pista": "¿Cuántos tokens pesa una pregunta, y cuándo revisa LiteLLM la ventana?"},
        {"n": 8, "objetivo": "La hora pico medida con las dos formas de repartir, y el gateway con la que deja la cola más corta.", "check": "reparto"},
        {"n": 9, "objetivo": "El simulacro: una copia caída y luego las tres, sin que nadie vea un error y sin salir de la red.", "check": "respaldo"},
        {"n": 10, "objetivo": "Una fila por pregunta con quién y cuánto, sin el texto.", "check": "registro"},
    ],
}


def falla(id_, titulo, tipo, historia, sintoma, hipotesis, confirma, arreglo, concepto, check):
    return dict(id=id_, titulo=titulo, tipo=tipo, historia=historia, sintoma=sintoma, hipotesis=hipotesis, confirma=confirma, arreglo=arreglo, concepto=concepto, check=check)


def malos(nombre: str) -> str:
    """Las líneas que fallan de verificar.py con la falla puesta (y el total)."""
    return F(f"{nombre} verificar", filtro=r"^✗|en verde")


ARR = "y <code>python mundo/gateway.py arrancar</code>."
VTODO = "\n" + V + "      # todos los checks; aquí, solo los que fallan"
CONF = {
    "cuota-de-la-ficha": 'grep TPM_PERSONA cuota.env\nMAESTRA=$(grep LITELLM_MASTER_KEY gateway.env | cut -d= -f2)\ncurl -s http://127.0.0.1:4000/budget/info -H "Authorization: Bearer $MAESTRA" \\\n  -H "Content-Type: application/json" -d \'{"budgets": ["abogada"]}\'',
    "respaldo-a-internet": 'grep -nE "chat-nube|openai/|fallbacks" config.yaml',
    "maestra-en-webui": 'K=$(grep OPENAI_API_KEY webui.env | cut -d= -f2)\ncurl -s http://127.0.0.1:4000/key/generate -H "Authorization: Bearer $K" \\\n  -H "Content-Type: application/json" -d \'{"key_alias": "cualquiera"}\'',
    "copia-caida": 'python mundo/motores.py estado\n# y 6 preguntas cortas con la clave de Open WebUI, mirando x-litellm-model-id y x-litellm-attempted-retries',
    "registro-con-texto": 'grep -nE "store_prompts|turn_off_message_logging" config.yaml\n# una pregunta con «GIRASOL-7» y su fila en /spend/logs',
    "timeout-corto": 'grep -n request_timeout config.yaml\npython mundo/preguntar.py ana 1 --salida 100\npython mundo/preguntar.py ana 1 --salida 500',
}
e["fallas"] = [
    falla("cuota-de-la-ficha", "Ninguna abogada puede preguntar nada: todo recibe 429", "config",
          "Alguien comparó cuota.env con la ficha del despacho, vio que la ficha dice «≈ 936 tokens/min por persona», lo corrigió («19,500 está 20 veces más alto») y corrió pipeline/claves.py.",
          "<code>verificar.py cuota</code> falla: TPM_PERSONA no alcanza ni para una pregunta. El gateway está sano, las claves también; cada abogada recibe 429 desde la primera pregunta, con «Remaining: 936».",
          ["El gateway está caído.", "La ventana de la cuota es más chica que una pregunta.", "La clave de Open WebUI perdió sus modelos."],
          cmd(CONF["cuota-de-la-ficha"] + VTODO, F("cuota-de-la-ficha confirma") + "\n\n" + malos("cuota-de-la-ficha"), "El presupuesto «abogada» quedó con tpm_limit 936."),
          "<code>TPM_PERSONA=19500</code> de vuelta en <code>cuota.env</code> y <code>python pipeline/claves.py</code>. Los 936 de la ficha son el promedio sostenido: van en el presupuesto por hora (<code>TOKENS_HORA=56160</code>). La ventana de un minuto se revisa antes de mandar: tiene que caber por lo menos una pregunta entera.",
          "ventana", "cuota"),
    falla("respaldo-a-internet", "Todo funciona, y el gateway ya sabe cómo mandar expedientes a internet", "config",
          "Después de un susto (se cayeron las 3 copias un viernes), alguien agregó a config.yaml «un respaldo en la nube, por si se cae todo» y reinició el gateway. Nadie lo notó: todo contesta igual.",
          "<code>verificar.py config</code> falla: un modelo del gateway va a <code>openai/gpt-4.1-mini</code>, fuera del despacho, y el respaldo de chat-grande lo incluye. También <code>gateway</code> (anuncia chat-nube), <code>copias</code> y <code>cuota</code> (el modelo nuevo no tiene motor local ni precio). Las preguntas siguen contestando igual: hoy nadie llega a ese respaldo.",
          ["Alguien cambió el reparto.", "Hay un modelo nuevo en el gateway que vive fuera de la red.", "La clave de los motores cambió."],
          cmd(CONF["respaldo-a-internet"] + VTODO, F("respaldo-a-internet confirma") + "\n\n" + malos("respaldo-a-internet"), "Ni siquiera hay llave de OpenAI: el día que fallen las copias y el chico, la pregunta intenta salir (y si alguien «arregla» la llave, sale)."),
          "Quitar <code>chat-nube</code> del <code>model_list</code> y del respaldo " + ARR + " El respaldo es otro modelo local; si no hay, un 503 con un mensaje claro. Salir a internet «solo cuando todo falla» es salir justo cuando nadie está mirando.",
          "respaldo", "config"),
    falla("maestra-en-webui", "Open WebUI funciona perfecto… con la llave de todo", "config",
          "Open WebUI mostraba «no autorizado» al elegir un modelo nuevo; para salir del paso, alguien pegó en webui.env «la clave que sí funciona», la de gateway.env.",
          "<code>verificar.py claves</code> falla: Open WebUI se conecta con la clave maestra. Todo lo demás pasa, y las abogadas no notan nada.",
          ["La clave de Open WebUI expiró.", "Open WebUI tiene más permisos de los que necesita.", "El gateway perdió la base."],
          cmd(CONF["maestra-en-webui"], F("maestra-en-webui confirma"), "Con la clave de Open WebUI se crean claves: quien lea su configuración administra el gateway."),
          "<code>python pipeline/claves.py</code> (vuelve a escribir <code>webui.env</code> con la clave «open-webui»). Si una maestra se filtró de verdad, se cambia <code>LITELLM_MASTER_KEY</code> y se revisa el registro. A una app que recibe 401 o 403 se le da el modelo que le falta a su clave, no la llave de todo.",
          "clave-maestra", "claves"),
    falla("copia-caida", "Nadie se queja, y el despacho tiene una L40S menos", "infra",
          "El TI reinició la L40S de copia-3 para actualizar el driver y se fue a comer. El servicio de vLLM de esa tarjeta no volvió a arrancar.",
          "<code>verificar.py copias</code> falla: <code>/health</code> del gateway ve una enferma (y <code>mundo</code>, que revisa los 4 motores). Todo lo demás pasa: cada pregunta contesta.",
          ["El gateway reparte mal.", "Una copia no contesta y el gateway la esquiva.", "La cuota de alguien se acabó."],
          cmd(CONF["copia-caida"] + VTODO, F("copia-caida confirma") + "\n\n" + malos("copia-caida"), "Desde fuera no se ve nada: las 6 contestan (una por una, least-busy elige la primera libre). Cuando a copia-3 le toca una, falla, se reintenta en otra y, tras varias fallas, copia-3 sale de la rotación 30 s, una y otra vez."),
          "<code>python mundo/motores.py arrancar</code>. En la hora pico, 2 copias sostienen ≈ 533 preguntas por hora contra 750: se nota como lentitud, no como error. Que el gateway esconda la falla es bueno para el abogado y malo si nadie mira <code>/health</code>: va en el tablero.",
          "health", "copias"),
    falla("registro-con-texto", "El registro del gateway ahora es una copia de los expedientes", "config",
          "Para depurar una queja («el asistente contestó cualquier cosa»), alguien prendió en config.yaml que el registro guarde las preguntas, «solo esta semana», y quitó la línea que apagaba los mensajes. Reinició el gateway.",
          "<code>verificar.py registro</code> falla: la marca de la pregunta aparece en <code>/spend/logs</code>. <code>config</code> también: falta <code>turn_off_message_logging</code> y está <code>store_prompts_in_spend_logs</code>.",
          ["La base se llenó.", "El registro ahora guarda el texto de cada pregunta.", "El gateway perdió la cuenta de tokens."],
          cmd(CONF["registro-con-texto"] + VTODO, F("registro-con-texto confirma") + "\n\n" + malos("registro-con-texto"), "El texto de la pregunta, en una fila que vive 90 días en Postgres y en sus respaldos."),
          "Quitar <code>store_prompts_in_spend_logs</code>, <code>turn_off_message_logging: true</code> de vuelta " + ARR + " Para depurar una queja: el call id, la copia, los tokens y los tiempos de su fila, no el texto. Las filas que ya se guardaron con texto hay que borrarlas.",
          "registro", "registro"),
    falla("timeout-corto", "Las respuestas cortas salen bien y las largas fallan después de un minuto", "config",
          "Leyendo config.yaml, alguien vio «request_timeout: 300» y pensó que 5 minutos es absurdo para una API web. Lo bajó a 10 s y reinició el gateway.",
          "<code>verificar.py config</code> falla: <code>request_timeout</code> de 10 s. Lo demás pasa, porque las preguntas de los checks son cortas.",
          ["Una copia se cayó.", "El gateway corta las respuestas largas antes de que terminen.", "La cuota corta las respuestas."],
          cmd(CONF["timeout-corto"] + VTODO, F("timeout-corto confirma") + "\n\n" + malos("timeout-corto"), "La de 100 tokens sale bien. La de 500 se corta a los 10 s, se reintenta 2 veces, va al respaldo (que también se corta) y termina en 408. " + SIM),
          "<code>request_timeout: 300</code> de vuelta " + ARR + " El timeout de un LLM es varias veces la respuesta más larga que esperas (un resumen de expediente, ≈ 75 s), no el de una API web.",
          "timeout", "config"),
]

e["listo"] = [
    "Un gateway (LiteLLM 1.111.0) con los nombres que ven las apps, las 3 copias y el respaldo, todo dentro de la red y sin secretos escritos en el YAML.",
    "Una clave virtual por app con solo sus modelos y sus límites; la maestra, solo para administrar.",
    "La cuota de cada persona en tokens: una ventana de un minuto con lugar para la cubeta y un presupuesto por hora con lo sostenido.",
    "El reparto entre copias elegido con una prueba a la tasa de la hora pico, mirando la cola y no solo el promedio.",
    "Un simulacro de copias caídas en el que nadie ve un error y nada sale de la red, y /health para enterarse.",
    "Un registro con una fila por pregunta (quién, cuánto, qué copia) sin el texto.",
]

e["repaso"] = {
    "memo": "<b>Una sola puerta delante de los modelos: nombres en vez de motores, una clave por app, la cuota por persona en tokens, un reparto elegido con datos, reintentos y respaldo dentro de la red, y un registro sin texto.</b> En el dojo (LiteLLM de verdad, motores simulados): la cuota de la ficha (936 tokens por minuto) no deja pasar ni una pregunta si se escribe como ventana; como cubeta de 19,500 pasan " + str(B_PASAN) + " seguidas y luego 429, y lo sostenido va en un presupuesto de 56,160 tokens por hora. En la hora pico, al azar el TTFT p95 salió " + SH_P95 + " s (máx " + SH_MAX + " s) y con least-busy " + LB_P95 + " s (máx " + LB_MAX + " s). El gateway agrega ≈ " + OVER_P50 + " ms en una Mac.",
    "trampa": "Lo que funciona sin dar error y está mal: la maestra en una app, un respaldo a internet que nadie usa todavía, una copia caída que los reintentos esconden, un registro que guarda el texto «solo esta semana», un timeout de API web que manda las respuestas largas al modelo chico, y copiar el número de la ficha al campo que se llama igual. Lo que los atrapa: probar del lado de «sin permiso», leer /health y no solo liveliness, y mirar los encabezados x-litellm-… de cada respuesta.",
    "entrevista": [
        {"q": "¿Para qué pones un gateway delante de vLLM, si vLLM ya pide clave?", "a": "Porque la clave de vLLM es una sola para todos: no sabe qué app ni qué persona pide, no limita a nadie y no reparte entre copias. El gateway da nombres estables a las apps (chat-grande en vez de una IP), una clave por app, cuotas por persona, reparto entre copias, reintentos y respaldo, y un registro de quién usó qué. Si cambio de modelo, cambio una línea del gateway y ninguna app."},
        {"q": "¿Cómo limitas a 200 personas que entran todas por la misma app?", "a": "La app tiene su clave virtual, solo con sus modelos y sin la maestra. Cada pregunta lleva el Id de la persona, que la app saca del SSO (Open WebUI lo manda en un encabezado y LiteLLM lo lee como customer), y el gateway le aplica a cada Id un presupuesto: en tokens, no en requests, porque una pregunta de 8,000 tokens y una de 500 no pesan lo mismo. Y pruebo que la cuota de una no afecta a otra."},
        {"q": "La ficha dice 936 tokens por minuto por persona. ¿Qué pones en tpm_limit?", "a": "No 936. En LiteLLM tpm_limit es una ventana de un minuto que revisa la pregunta antes de mandarla, y una pregunta pesa ≈ 6,500 tokens: con 936 nadie pasa nunca. Pongo la cubeta (3 preguntas, 19,500) en la ventana, y lo sostenido (936 × 60 = 56,160 por hora) en un presupuesto con periodo de una hora, contado en tokens con un precio ficticio por token."},
        {"q": "Simple-shuffle o least-busy, ¿cuál y por qué?", "a": "Depende de la carga. Con pocas preguntas por copia y prompts largos, el azar a veces junta dos prefills en una copia mientras otra está libre, y eso se ve en la cola del TTFT. Lo mido a la tasa de la hora pico y miro el máximo y el pico por copia, no solo el p95 (con 60 peticiones no separa). Con varios gateways, least-busy necesita un estado compartido (Redis); sin él, cada uno cuenta solo sus llamadas."},
        {"q": "Se cae una copia y nadie se queja. ¿Está bien?", "a": "Está bien que el abogado no vea un error: el gateway reintenta en otra y saca a la caída de la rotación un rato. Está mal si nadie se entera: en la hora pico, 2 copias no alcanzan y se nota como lentitud. Por eso /health del gateway (que llama a cada motor) va en el tablero, y no solo el liveliness del proceso."},
        {"q": "¿Qué guardas en el registro del gateway en un despacho de abogados?", "a": "Una fila por pregunta: quién, qué app, qué modelo y copia, tokens, tiempos y el resultado. Nunca el texto: apago el logging de mensajes y no prendo guardar prompts, aunque sea para depurar. Para depurar uso el call id y los números de la fila. Lo pruebo con una pregunta marcada y buscando la marca en el registro."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/ia-privada-gateway/CLAUDE.md",
    "guiado": "content/estaciones/ia-privada-gateway/prompts/guiado.md",
    "solo": "content/estaciones/ia-privada-gateway/prompts/solo.md",
    "romper_ayuda": "content/estaciones/ia-privada-gateway/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/ia-privada-gateway/prompts/romper-solo.md",
}

(APP / "content/estaciones/ia-privada-gateway.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
