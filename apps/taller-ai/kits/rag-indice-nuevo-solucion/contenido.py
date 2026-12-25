"""Arma content/estaciones/rag-indice-nuevo.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/r11 && bash probar-fallas.sh /ruta/r11     # deja /ruta/r11.log y /ruta/r11-fallas.log
    python3 contenido.py /ruta/r11                                  # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, y el código de cada
paso sale de los archivos de esta solución. Las cifras del texto también salen de los logs.
"""
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
LOG = Path(f"{CARPETA}.log").read_text()
LOGF = Path(f"{CARPETA}-fallas.log").read_text()
PROBAR = (SOL / "probar.sh").read_text()
RUIDO = r"telemetry|Failed to persist|^\s*$"


def L(nombre: str, log: str = None, filtro=None, max_lineas=None, sin=None) -> str:
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### |\Z)", log, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    texto = re.sub(r"\r?  ?\d+/\d+ G-\d+", "", m.group(1).replace("\r", ""))     # la barra de avance de correr.py
    texto = re.sub(r"\x1b\[[0-9;]*m", "", texto)
    lineas = [l for l in texto.rstrip("\n").splitlines() if not re.search(RUIDO, l)]
    if filtro:
        lineas = [l for l in lineas if re.search(filtro, l)]
    if sin:
        lineas = [l for l in lineas if not re.search(sin, l)]
    if max_lineas:
        lineas = lineas[:max_lineas]
    return "\n".join(lineas).rstrip()


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def code(rel: str) -> str:
    return (SOL / rel).read_text().rstrip("\n")


def cuenta(nombre: str) -> str:
    """El python -c que probar.sh corrió para esa cuenta, tal cual."""
    return re.search(rf'paso "{nombre}" (python -c ".*?\)")\n', PROBAR, re.S).group(1)


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def py(rel: str, nota: str = "") -> dict:
    return {"lang": "python", "path": rel, "code": code(rel), "nota": nota}


def num(patron: str, texto: str, grupo: int = 1) -> str:
    m = re.search(patron, texto, re.M)
    if not m:
        sys.exit(f"no encontré «{patron}» en:\n{texto[:400]}")
    return m.group(grupo)


# ---------------------------------------------------------------- las cifras, de los logs
def ms(n) -> str:
    return f"{int(n):,}"


IDX = num(r"listo en ([\d.]+) s", L("p2 tarde"))
P50_SOLA, P95_SOLA = num(r"p50 (\d+) ms", L("p3 trafico")), num(r"p95 (\d+) ms", L("p3 trafico"))
P50_CAIDA = num(r"p50 (\d+) ms", L("p4 caida"))
P50_SOMBRA, P95_SOMBRA = num(r"p50 (\d+) ms", L("p4 arriba")), num(r"p95 (\d+) ms", L("p4 arriba"))
SOLAPE = num(r"coinciden en (\d+)% del top-8", L("p4 resumen")) + " %"
PRIMERO = num(r"el primero es el mismo en (\d+)%", L("p4 resumen")) + " %"
_ex = L("p5 examen")
EXACT = num(r"exactitud +(\d+/\d+ → \d+/\d+)", _ex)
PIERDE, GANA = num(r"pierde (\d+)", _ex), num(r"gana (\d+)", _ex)
RECALL = num(r"recall +([\d.]+% → [\d.]+%)", _ex).replace("%", " %")
_pub = L("p6 publicar")
PREG = num(r"^(\d+) preguntas en", _pub)
ERR = num(r"contestadas · (\d+) con error", _pub)
assert ERR == "0", _pub
PUB_S = num(r"contestó con él ([\d.]+) s", _pub)
ABRIR = ms(num(r"\[vivo\] .* en (\d+) ms", _pub))
HUMO = num(r"humo (\d+ de \d+)", _pub)
_vol = L("p7 volver")
VOLVER = num(r"contestó con él ([\d.]+) s", _vol)
PREG_V = num(r"^(\d+) preguntas en", _vol)
assert num(r"contestadas · (\d+) con error", _vol) == "0", _vol
REHACER = num(r"listo en ([\d.]+) s", F("borrado arreglo"))

N = {"IDX": IDX, "ABRIR": ABRIR, "PREG": PREG, "P50_SOLA": P50_SOLA, "P50_SOMBRA": P50_SOMBRA, "SOLAPE": SOLAPE, "EXACT": EXACT, "VOLVER": VOLVER}


def llenar(t: str) -> str:
    for k, v in N.items():
        t = t.replace(f"§{k}§", v)
    assert "§" not in t, t
    return t


sys.path.insert(0, str(SOL))
from conceptos import C  # noqa: E402

for c in C:
    for k in ("def", "analogia", "importa", "trampa"):
        c[k] = llenar(c[k])

V = "python verificar.py"
e = {
    "id": "indice-nuevo", "patron": "llm", "rama": "rag", "etapa": "orquestacion", "num": 11,
    "titulo": "Índice nuevo sin cortes", "nav": "Índice nuevo sin cortes",
    "pregunta": "¿Cómo le cambias al asistente el modelo de embeddings sin apagarlo: un índice nuevo que se construye al lado del vigente, que recibe los mismos cambios de permisos, que se prueba con preguntas reales sin que nadie lo note, que entra de un jalón y del que puedes regresar en un segundo?",
    "version": "2026-12-25",
}

e["mapa"] = {
    "resumen": "Quieres un modelo de embeddings mejor. El problema: los vectores de dos modelos no se comparan, así que hay que volver a calcularlos todos, y mientras tanto la gente sigue preguntando y los permisos siguen cambiando. Esta estación lo resuelve con <b>azul y verde</b>: el índice vigente (azul) contesta a las personas y el nuevo (verde) se construye al lado. Un <b>carril de permisos</b> aplica cada revocación en los dos. La API azul le manda a la verde una copia de cada pregunta, <b>en sombra</b>, para ver dónde difieren. El examen de la estación 9 decide si el nuevo no es peor. Si pasa todo, se mueve un <b>alias</b> y la API cambia de índice <b>en caliente</b>, sin reiniciar y sin perder una pregunta. Una <b>prueba de humo</b> lo confirma, y si falla, <b>regresa solo</b>. El índice anterior se queda unos días, al corriente de los permisos, por si hay que volver.",
    "entra": [
        "el índice vigente <code>c11-e5-2026-11-22</code> (multilingual-e5-small, 384 dimensiones), con su alias <code>c11</code> (estación 5)",
        "el retrieval con reranker (estación 6), la API con citas (estación 8) y el examen con su juez y su gate (estación 9), ya hechos",
        "una cola de avisos de permisos que no para: el 3 llegó después de que se leyó el corpus, y durante la construcción llegan el 4 y el 5",
        "un modelo nuevo, multilingual-e5-base (768 dimensiones), y 60 preguntas de un día cualquiera, escritas como escribe la gente",
    ],
    "sale": [
        "<code>pipeline/carril.py</code>: cada revocación llega a todos los índices vivos, cada uno con su cursor",
        "<code>pipeline/candidato.py</code>: el índice nuevo, al lado, al día y detrás de su propio alias",
        "<code>pipeline/vivo.py</code>: la API cambia de índice sin reiniciar",
        "<code>pipeline/sombra.py</code>: la comparación con preguntas reales, sin que nadie espere por ella",
        "<code>pipeline/publicar.py</code>: cuatro requisitos, el cambio de alias, la prueba de humo, el regreso y el retiro; lo que la <a href=\"/rag/monitoreo/\">estación 12</a> va a vigilar en producción",
    ],
    "escala": [
        {"que": "El índice", "ref": "≈ 7.5 M de chunks: de ≈ 11.5 a ≈ 23 GB de vectores", "taller": "152 chunks: de 233 a 467 KB de vectores"},
        {"que": "Construirlo", "ref": "≈ 21 horas de GPU (supuesto: 30,000 tokens/s por L4); con 8 GPUs, ≈ 2.6 h", "taller": f"{IDX} s en la CPU de tu Mac"},
        {"que": "El alias", "ref": "el del motor de búsqueda, que se mueve con una petición a su API", "taller": "<code>indices/alias.json</code>, escrito de un jalón"},
        {"que": "La sombra", "ref": "una muestra del tráfico real durante uno o varios días", "taller": "60 preguntas en menos de un minuto"},
        {"que": "El cambio", "ref": "réplica por réplica, con dos versiones conviviendo un rato", "taller": f"una sola API: {PUB_S} s de principio a fin, y ninguna de {PREG} preguntas falló"},
    ],
}

e["precalculos"] = {
    "intro": "Antes de construir nada, cuatro cuentas de servilleta: cuánto pesa tener dos índices, cuánto cuesta hacer uno nuevo, qué tanto prueba la sombra y cuánto dura el error si la cache no sabe de versiones.",
    "cuentas": [
        {"id": "dos-indices", "pregunta": "¿Cuánto pesa tener dos índices a la vez?",
         "formula": "bytes = chunks × dimensiones × 4 (cada número ocupa 4 bytes, float32); mientras conviven, se suman los dos",
         "ref": {"cuenta": "7.5 M de chunks × 384 × 4, más 7.5 M × 768 × 4", "valor": "≈ 11.5 GB + ≈ 23.0 GB = ≈ 34.6 GB, sin contar grafos ni el índice de texto"},
         "taller": {"cuenta": "152 × 384 × 4, más 152 × 768 × 4", "valor": "233 KB + 467 KB: aquí no se nota"},
         "decide": "El doble de dimensiones es el doble de memoria, para siempre, y durante el cambio pagas los dos. Se revisa que quepan <b>antes</b> de empezar: quedarse sin memoria a media construcción tira también al índice que sí servía.",
         "conceptos": ["reembeber", "azul-verde", "retencion"],
         "comprueba": cmd(cuenta("pc vectores"), L("pc vectores"))},
        {"id": "construir", "pregunta": "¿Cuánto cuesta y cuánto tarda el índice nuevo?",
         "formula": "segundos de GPU = chunks × tokens por chunk ÷ tokens por segundo; el reloj se divide entre el número de GPUs, el costo no",
         "ref": {"cuenta": "7.5 M × 300 tokens ÷ 30,000 tokens/s por L4 (supuesto); a 0.805 dólares la hora", "valor": "≈ 75,000 s ≈ 21 horas de GPU ≈ 17 dólares; con 8 GPUs, ≈ 2.6 h de reloj, en las que llegan ≈ 109 avisos de permisos (supuesto: 1,000 al día)"},
         "taller": {"cuenta": "152 chunks en la CPU de tu Mac", "valor": f"{IDX} s, en los que llegan 2 avisos"},
         "decide": "Es barato: cambiar de modelo no es un proyecto, es una tarde. Lo caro sería equivocarse, así que el dinero va en probarlo. Y como tarda horas, seguro que algún permiso cambia a la mitad: por eso la foto y la cola.",
         "conceptos": ["reembeber", "foto-y-cola"],
         "comprueba": cmd(cuenta("pc construir"), L("pc construir"))},
        {"id": "sombra", "pregunta": "Cero fugas en la sombra, ¿qué tanto prueba?",
         "formula": "si algo no pasó en n intentos, con 95 % de confianza su tasa real es a lo más ≈ 3 ÷ n (la regla del tres)",
         "ref": {"cuenta": "un día de sombra con todo el tráfico: 25,000 preguntas", "valor": "a lo más ≈ 0.012 %"},
         "taller": {"cuenta": "60 preguntas", "valor": "a lo más ≈ 5 %"},
         "decide": "60 preguntas atrapan un índice roto, no una fuga rara. Que nadie vea lo que no debe no lo garantiza la sombra: lo garantiza el filtro de permisos, que se prueba persona por persona. En C11 se deja más tiempo, y la verde tiene que aguantar el mismo pico que la azul (≈ 2 preguntas por segundo).",
         "conceptos": ["sombra", "solape"],
         "comprueba": cmd(cuenta("pc sombra"), L("pc sombra"))},
        {"id": "cache", "pregunta": "Si la cache no sabe de versiones, ¿cuánto dura el error?",
         "formula": "preguntas afectadas ≈ preguntas por segundo × segundos que vive una entrada × fracción que acierta en la cache",
         "ref": {"cuenta": "2 por segundo × 300 s × 20 % (supuesto)", "valor": "≈ 120 respuestas con pasajes del índice viejo, ya con el nuevo publicado"},
         "taller": {"cuenta": "<code>ttl_s: 300</code>", "valor": "hasta 5 minutos después del cambio"},
         "decide": "Con el índice en la llave de la cache, el número es cero y no hay que vaciar nada. Además protege el regreso: si vuelves al anterior, tampoco se cuelan los resultados del que acabas de quitar.",
         "conceptos": ["cache-version"],
         "comprueba": cmd(cuenta("pc cache"), L("pc cache"))},
    ],
}

e["conceptos"] = C

e["mundo"] = {
    "resumen": "El kit trae el marketplace ficticio del caso el <b>24 de noviembre a las 17:00</b>, con lo que dejaron las estaciones 2 a 9: el corpus de <b>152 chunks de 105 documentos</b>, <b>14 personas</b> con su llave, el golden set <b>golden-v2</b> y las calificaciones para el juez. Detrás del alias <code>c11</code> está el índice vigente, de multilingual-e5-small. Nuevo: la <b>cola de avisos de permisos</b>, el modelo <b>multilingual-e5-base</b> y una API que sabe cambiar de índice si le das con qué. Tú escribes los cinco archivos que hacen el cambio.",
    "trae": [
        {"que": "mundo/procesos.py", "detalle": "Arranca, para y revisa cinco procesos: la API <b>azul</b> (9932, la de las personas), la <b>verde</b> (9942, el mismo código con el índice candidato), el <b>carril</b> de permisos, el <b>LLM</b> (9931) y el <b>juez</b> (9933, solo para el examen). Es el papel que en C11 hace Kubernetes."},
        {"que": "mundo/avisos.py y mundo/tarde.py", "detalle": "Los cambios de permisos que mandan Drive, la wiki y las políticas. <code>tarde.py</code> corre tu <code>candidato.py</code> y manda dos avisos justo cuando el índice se está construyendo."},
        {"que": "mundo/trafico.py", "detalle": "La gente preguntando: 60 preguntas como las escribe la gente («el cupón no jala»), dos a la vez, cada una con la llave de su persona. Dice qué índice contestó cada una y si alguna falló."},
        {"que": "Los modelos", "detalle": "<code>mundo/modelos.py</code> baja cinco, cada uno con su revisión y su sha256 (≈ 4.2 GB). Si ya hiciste la estación 10, <code>DOJO_MODELOS=/ruta/a/su/modelo</code> toma de ahí cuatro y solo baja el nuevo (≈ 0.3 GB)."},
        {"que": "La API", "detalle": "<code>pipeline/api.py</code> es la de la estación 8 con cuatro cambios: cada petición toma el índice una vez, la llave de la cache puede llevar el índice, <code>/listo</code> dice con qué índice contesta de verdad, y hay un <code>POST /v1/recuperar</code> que devuelve los pasajes sin llamar al LLM."},
        {"que": "verificar.py y romper.py", "detalle": "Los 8 checks de la estación y las 6 fallas: el carril que olvida índices, la cache sin versión, la pregunta con otro modelo, el examen a la API equivocada, el índice anterior borrado y el carril parado."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/carril.py", "hace": "Paso 1: aplica los avisos de permisos en cada índice inscrito, con un cursor por índice."},
        {"archivo": "pipeline/candidato.py", "hace": "Paso 2: construye el índice nuevo con otro modelo, le aplica lo que cambió mientras tanto y le pone su alias."},
        {"archivo": "pipeline/vivo.py", "hace": "Paso 3: mira el alias, abre y calienta el índice nuevo aparte, y cambia una referencia."},
        {"archivo": "pipeline/sombra.py", "hace": "Paso 4: copia cada pregunta a la verde por una cola con tope, compara y resume."},
        {"archivo": "pipeline/publicar.py", "hace": "Pasos 6 y 7: los cuatro requisitos, publicar con prueba de humo y regreso automático, volver y retirar."},
    ],
    "requisitos": [
        "Python 3.12 o más nuevo (se probó con 3.14.3) y ≈ 4.5 GB libres",
        "llama.cpp 1.1.0 o más nuevo (<code>brew install llama.cpp</code>; se probó con 1.2.0)",
        "16 GB de memoria alcanzan si el juez se arranca solo para el examen. Cierra lo que no uses: con la memoria llena, tu Mac usa el disco y todo se vuelve varias veces más lento",
        "Internet para el <code>pip install</code> y los modelos, una vez; después, nada. Esta estación no usa Docker",
        "Las estaciones 5, 8 y 9 ayudan, pero no hacen falta: el kit trae lo que dejaron",
    ],
    "sustituciones": [
        {"nube": "Un motor de búsqueda (Elasticsearch, OpenSearch) con su API de alias", "local": "una carpeta por índice y <code>indices/alias.json</code>, escrito con <code>os.replace</code>", "diferencia": "La idea es la misma: quitar y poner el alias en una sola operación. En el motor, el cambio lo ven todas las réplicas a la vez porque el alias vive ahí; aquí cada API lo lee del archivo una vez por segundo."},
        {"nube": "El carril escribe la ACL nueva en los documentos del motor, en los dos índices", "local": "<code>acl_viva.json</code>, un archivo por índice que el buscador lee encima de la ACL original", "diferencia": "En el motor es una actualización por consulta sobre todos los chunks del documento. Aquí los archivos del índice no se tocan, así que su manifiesto (con el sha256 de cada uno) sigue siendo válido."},
        {"nube": "Kubernetes con varias réplicas de cada color y un balanceador", "local": "<code>mundo/procesos.py</code> con un proceso de cada cosa", "diferencia": "Con varias réplicas, durante unos segundos unas contestan con el índice viejo y otras con el nuevo. No es un error si cada respuesta usa un solo índice y dice cuál."},
        {"nube": "La malla de servicios o el balanceador copia el tráfico (mirroring)", "local": "una cola dentro de la API azul", "diferencia": "La malla copia peticiones sin tocar tu código, pero no compara respuestas. Aquí la copia lleva también lo que contestó la azul, para compararlas en el momento."},
        {"nube": "El compose de la estación 10, con el índice en un volumen", "local": "procesos sueltos en tu Mac, sin Docker", "diferencia": "Dos APIs, dos LLM y la máquina virtual de Docker no caben en 16 GB. Lo que cambia respecto a la 10: allá, cuando el índice cambiaba, <code>/listo</code> decía que no hasta reiniciar la API; con tu <code>vivo.py</code>, ya no hace falta."},
    ],
    "arranque": "unzip rag-indice-nuevo.zip && cd rag-indice-nuevo\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython mundo/modelos.py\npython mundo/crear.py",
    "python": "python",
}

G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el mundo", objetivo="Los cinco modelos con su sha256, el almacén del 24 a las 17:00 y el índice vigente detrás del alias <code>c11</code>.",
    conceptos=["azul-verde", "alias"],
    explica="<code>mundo/crear.py</code> deja la tarde del 24 de noviembre como la dejaron las estaciones anteriores: un corpus, un índice vigente y el alias <code>c11</code> que apunta a él. Fíjate en la línea de la cola: los avisos de permisos van en el <b>3</b>, pero el corpus se leyó cuando iban en el <b>2</b>. Ese hueco de uno es la trampa del paso 2. Todavía no hay ningún proceso arriba; los vas a ir prendiendo conforme escribas lo que necesitan.",
    codigo=[],
    comandos=[
        cmd("python3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\nllama-server --version", L("p0 venv"), "Desde aquí, cada terminal nueva necesita <code>source .venv/bin/activate</code>."),
        cmd("python mundo/modelos.py", L("p0 modelos", sin=r"(copiado|enlazado) de"), "Una sola vez, con internet. Si un sha256 no coincide, el archivo no se guarda."),
        cmd("python mundo/crear.py", L("p0 crear")),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd(f"{V} carril", L("p0 esqueleto"), "Es lo esperado: tus cinco archivos todavía son el esqueleto."),
    ],
    verifica="<code>verificar.py mundo</code> en verde.",
    ojo="Todo lo que arrancas con <code>mundo/procesos.py</code> sigue corriendo cuando cierras la terminal. Al terminar el día: <code>python mundo/procesos.py parar</code>."))

G.append(dict(n=1, id="carril", titulo="Los permisos, en todos los índices", objetivo="<code>carril.py</code>: cada aviso de permisos llega a todos los índices que alguien podría usar, y cada uno lleva su cuenta.",
    conceptos=["carril", "cursor", "mas-nuevo"],
    explica="Se empieza por aquí, antes de construir nada, porque el índice nuevo va a nacer en medio de cambios de permisos. Cada índice inscrito tiene un <code>acl_viva.json</code>: su <b>cursor</b> (el número del último aviso que revisó) y, de cada documento con avisos, su ACL (la lista de quién puede ver) y a qué hora cambió. <code>poner_al_dia</code> es el corazón y no toca archivos: recibe un estado y la cola, y devuelve el estado nuevo. Si un aviso ocurrió antes que lo que ya hay, lo salta: gana el más nuevo. <code>pasada()</code> lo hace para cada índice inscrito, y <code>seguir()</code> la repite cada 2 segundos y deja un latido, para saber que el proceso vive. Cuando el paso 2 inscriba un índice más, el carril lo va a encontrar solo.",
    codigo=[py("pipeline/carril.py")],
    comandos=[
        cmd("python pipeline/carril.py --estado", L("p1 estado"), "Por ahora hay un índice, y va al día: ya revisó los tres avisos de la cola."),
        cmd("python mundo/procesos.py arrancar carril", L("p1 arrancar")),
        cmd(f"{V} carril", L("p1 verificar"), "El check trabaja en una copia con tres índices y uno sin inscribir: los tres tienen que quedar en el último aviso."),
    ],
    verifica="<code>verificar.py carril</code> en verde: los avisos llegan a todos los inscritos, en desorden gana el más nuevo, una segunda pasada no vuelve a escribir, y el proceso está vivo.",
    ojo="Cuando dos avisos del mismo documento llegan en desorden, el cursor avanza igual aunque uno se haya ignorado. Si solo avanzara con los aplicados, el carril volvería a revisar el mismo aviso para siempre.",
    en_pagina={"conceptos": ["carril", "cursor", "mas-nuevo"], "precalculos": []}))

G.append(dict(n=2, id="candidato", titulo="El índice nuevo, al lado", objetivo="<code>candidato.py</code>: construir con el modelo nuevo sin tocar el vigente, aplicar los avisos que llegaron mientras tanto y dejarlo detrás de <code>c11-candidato</code>.",
    conceptos=["reembeber", "azul-verde", "foto-y-cola", "alias"],
    explica="El orden importa. Primero se anota hasta qué aviso llega el corpus que vas a leer (<b>la foto</b>: aviso 2) y su versión. Después <code>construir()</code>, el de la estación 5, hace el índice completo en su propia carpeta. Si al terminar resulta que el corpus cambió a la mitad, la foto ya no corresponde: se borra y se dice. Luego <code>carril.inscribir(nombre, cola)</code> anota la hora de los cambios que la foto ya traía, aplica todo lo que vino después, y desde ese momento el carril lo mantiene. Al final se mueve el alias <b>del candidato</b>; el de las personas no se toca. <code>mundo/tarde.py</code> corre tu script y, en cuanto el índice dice «construyendo», manda los avisos 4 y 5.",
    codigo=[py("pipeline/candidato.py")],
    comandos=[
        cmd("python mundo/tarde.py", L("p2 tarde"), f"{IDX} s. Aplicó tres avisos y no dos: el 3 llegó antes de que empezaras, pero después de la foto."),
        cmd("python pipeline/carril.py --estado\ndu -sh indices/*/", L("p2 estado", sin=r"^\d+$"), "Los dos índices van en el aviso 5. El nuevo pesa más: sus vectores tienen el doble de números."),
        cmd(f"{V} candidato", L("p2 verificar"), "El check repite la historia con un constructor falso que mete un aviso a la mitad, y también uno al que le cambian el corpus."),
    ],
    verifica="<code>verificar.py candidato</code> en verde: el índice nuevo tiene los avisos posteriores a la foto, no repite los que el corpus ya traía, está inscrito en el carril, y <code>c11</code> no se movió.",
    ojo="Si cuentas desde el último aviso de la cola en vez del de la foto, todo parece funcionar: se construye, contesta y ningún error sale. Solo que Paula sigue viendo el «Aviso de privacidad interno», que le quitaron con el aviso 3. Los errores de permisos casi nunca truenan.",
    en_pagina={"conceptos": ["reembeber", "azul-verde", "foto-y-cola", "alias"], "precalculos": ["dos-indices", "construir"]}))

G.append(dict(n=3, id="vivo", titulo="Cambiar sin reiniciar", objetivo="<code>vivo.py</code>: cuando el alias se mueve, la API abre el índice nuevo aparte, lo calienta y cambia; mientras tanto, el de siempre sigue contestando.",
    conceptos=["en-caliente", "una-por-peticion", "mismo-modelo"],
    explica="La API de la estación 8 abría el índice al arrancar y se quedaba con él. Ahora le pregunta a tu <code>Vivo</code>: <code>tomar()</code> da el índice abierto, sin esperar a nadie, y cada petición lo pide <b>una vez</b>. En un hilo aparte, <code>revisar()</code> mira el alias cada segundo. Si cambió, abre el índice nuevo con su propio modelo (el que dice su manifiesto), le hace una pregunta de prueba, y solo entonces cambia la referencia. El viejo no se cierra: queda como anterior, y si el alias regresa a él, el cambio tarda milisegundos. Si el nuevo no abre, se queda con el que servía y guarda el error; no lo reintenta en cada vuelta, solo si algo cambió. Las dos APIs usan el mismo código: la verde solo lee otro alias.",
    codigo=[py("pipeline/vivo.py")],
    comandos=[
        cmd("python mundo/procesos.py arrancar llm azul verde", L("p3 arrancar"), "Dos APIs, dos índices, dos modelos de embeddings. Las personas solo conocen la azul."),
        cmd("curl -s 127.0.0.1:9932/listo | python -m json.tool\ncurl -s 127.0.0.1:9942/listo", L("p3 listo"), "<code>alias_dice</code> es a dónde apunta el alias; <code>sirviendo</code>, con qué contesta de verdad. Cuando no coinciden, el dato que importa es el segundo."),
        cmd("python mundo/trafico.py", L("p3 trafico"), f"La medida de referencia, antes de prender la sombra: mediana de {P50_SOLA} ms."),
        cmd(f"{V} vivo", L("p3 verificar")),
    ],
    verifica="<code>verificar.py vivo</code> en verde: calienta antes de cambiar, no suelta el que sirve mientras abre otro ni cuando el nuevo falla, regresa al anterior sin volver a abrirlo, y la cache separa por índice.",
    ojo="Que el índice nuevo no abra y la API siga con el viejo es lo correcto, y también es peligroso: nadie se queja. Por eso <code>estado()</code> guarda el error y <code>/listo</code> lo enseña; la <a href=\"/rag/monitoreo/\">estación 12</a> le pone una alerta. Lo que no conviene es contestar 503: Kubernetes dejaría de mandarle preguntas a una API que contesta bien, y si el índice nuevo no abre en ninguna réplica, se quedaría sin ninguna.",
    en_pagina={"conceptos": ["en-caliente", "una-por-peticion", "mismo-modelo"], "precalculos": []}))

G.append(dict(n=4, id="sombra", titulo="Preguntas reales, en sombra", objetivo="<code>sombra.py</code>: la verde recibe una copia de cada pregunta y se compara con la azul, sin que ninguna persona espere ni vea nada.",
    conceptos=["sombra", "cola-con-tope", "solape"],
    explica="Después de recuperar los pasajes, la API azul llama a <code>ofrecer()</code>: mete en una <b>cola con tope</b> la pregunta, la llave de la persona y los pasajes que encontró, y sigue. Si la cola está llena, la copia se tira. Un hilo aparte saca de la cola, le pregunta a la verde con la <b>misma llave</b> (para que aplique los permisos de esa persona), compara los dos top-8 y revisa contra la ACL de hoy que no haya <b>fugas</b>: pasajes que esa persona no debería ver. Si la verde falla, se anota y ya. La llave nunca se escribe en el archivo. <code>resumen()</code> opina sobre las últimas 60: suficientes comparaciones, cero errores, cero fugas y un solape razonable. Antes de probar, pon <code>activa: true</code> en la sección <code>sombra</code> de <code>config.yaml</code>.",
    codigo=[py("pipeline/sombra.py")],
    comandos=[
        cmd("# config.yaml → sombra → activa: true\npython mundo/procesos.py parar verde\npython mundo/procesos.py arrancar azul\npython mundo/trafico.py\npython pipeline/sombra.py", L("p4 caida", sin=r"^\[código"), f"Primero lo que más importa: con la verde <b>apagada</b>, las 60 copias fallan y las 60 personas reciben su respuesta, con la misma mediana de antes ({P50_CAIDA} ms)."),
        cmd("python mundo/procesos.py arrancar verde\npython mundo/trafico.py", L("p4 arriba"), f"Con la verde arriba nadie falla, pero la mediana sube de {P50_SOLA} a {P50_SOMBRA} ms. La azul no espera a la verde: compiten por los mismos núcleos de tu Mac. En C11 la verde corre en otras máquinas."),
        cmd("python pipeline/sombra.py", L("p4 resumen"), f"Coinciden en {SOLAPE} de los pasajes, y el primero es el mismo en {PRIMERO}. Lee las preguntas que más cambiaron: ahí decides si el cambio te gusta."),
        cmd(f"{V} sombra", L("p4 verificar")),
    ],
    verifica="<code>verificar.py sombra</code> en verde: con la verde trabada, <code>ofrecer()</code> contesta de inmediato y tira lo que no cabe; un error se anota y el hilo sigue; la llave no aparece en el archivo; una fuga se marca; y el par vigente → candidato pasa.",
    ojo="La sombra dice <b>dónde difieren</b>, no quién tiene razón. Un solape alto no aprueba el índice y uno medio no lo reprueba: de eso se encarga el examen. Y ojo con las sombras que escriben: aquí solo se lee; si la verde cobrara, mandara correos o guardara algo, la copia lo haría dos veces.",
    en_pagina={"conceptos": ["sombra", "cola-con-tope", "solape"], "precalculos": ["sombra"]}))

G.append(dict(n=5, id="gate", titulo="El examen, a la candidata", objetivo="Correr el gate de la estación 9 con el índice nuevo contra la base del vigente, y asegurarse de que lo contestó el índice nuevo.",
    conceptos=["gate"],
    explica="La <b>base</b> la contesta la API azul, con el índice de hoy (<code>--api azul</code>). La <b>candidata</b> la contesta la verde (<code>evals.api: verde</code> en <code>config.yaml</code>). Todo lo demás es igual: las mismas 51 preguntas, el mismo LLM, el mismo prompt, el mismo juez; así, si algo cambia, fue el índice. La corrida anota en su manifiesto <b>qué índice contestó cada respuesta</b>, no cuál esperabas: es lo que el paso 6 va a revisar. El juez usa ≈ 3 GB de memoria: se prende para esto y se apaga.",
    codigo=[],
    comandos=[
        cmd("python mundo/procesos.py arrancar juez\npython pipeline/juez.py calibrar", L("p5 juez")),
        cmd("python pipeline/correr.py base --api azul\npython pipeline/juez.py base\npython pipeline/gate.py promover base", L("p5 base"), "La línea «contestó» dice qué índice respondió de verdad."),
        cmd("python pipeline/gate.py examen e5-base", _ex, f"Pasa, y hay que leerlo bien: {EXACT} correctas (pierde {PIERDE}, gana {GANA}) y recall {RECALL}. Pasa por quedar <b>dentro del margen</b>, no por ser mejor: con este corpus, el índice nuevo no mejora nada."),
        cmd("python mundo/procesos.py parar juez", L("p5 parar")),
        cmd(f"{V} gate", L("p5 verificar")),
    ],
    verifica="<code>verificar.py gate</code> en verde: el examen le pregunta a la verde, la verde contesta con el candidato, y esa corrida pasa contra la base vigente.",
    ojo="¿Vale la pena publicar algo que, en el mejor de los casos, empata? Aquí, con 152 chunks y un reranker que reordena todo al final, no: pagarías el doble de memoria por lo mismo. Se publica para practicar el cambio. En C11, la decisión se toma con un golden set de ≈ 600 preguntas y por tipo de pregunta, y «empata y cuesta más» es una buena razón para quedarse con el de antes.",
    en_pagina={"conceptos": ["gate"], "precalculos": []}))

G.append(dict(n=6, id="publicar", titulo="Publicar, con gente preguntando", objetivo="<code>publicar.py</code>: cuatro requisitos, mover el alias, esperar a que la API conteste con el nuevo, probar, y regresar solo si algo sale mal.",
    conceptos=["alias", "cache-version", "humo", "regreso"],
    explica="<code>requisitos()</code> revisa cuatro cosas y las dice todas, no solo la primera que falla: el índice está sano, va al día con los permisos, la sombra no ve problema y <b>una corrida contestada por ese índice</b> pasó el gate contra la base vigente. Con las cuatro, <code>publicar()</code> mueve el alias. Eso no termina el trabajo: <code>servir()</code> le pregunta a <code>/listo</code> hasta que la API azul diga que ya contesta con el nuevo, y <code>humo()</code> hace 5 preguntas conocidas por el camino de las personas. Si la API nunca llega, la prueba sale mal o algo truena, el alias regresa solo, y el índice que falló <b>no</b> queda como «anterior»: si quedara, el próximo <code>volver</code> llevaría a las personas justo a él. Todo queda anotado en <code>publicaciones.jsonl</code>. En la cache no hay que tocar nada: su llave ya lleva el índice.",
    codigo=[py("pipeline/publicar.py")],
    comandos=[
        cmd("python pipeline/publicar.py requisitos", L("p6 requisitos")),
        cmd("python mundo/trafico.py --segundos 25 &\nsleep 8; python pipeline/publicar.py publicar", _pub, f"{PREG} preguntas durante el cambio, 0 con error. Entre que se movió el alias y la API contestó con el nuevo pasaron {PUB_S} s: abrirlo y calentarlo fueron {ABRIR} ms, y en ese rato contestó el de antes."),
        cmd(f"{V} publicar", L("p6 verificar"), "El check prueba en una copia lo que no quieres probar en vivo: un examen de otro índice, un aviso sin aplicar, una prueba de humo que falla y una API que nunca llega."),
    ],
    verifica="<code>verificar.py publicar</code> en verde: sin un requisito no se mueve nada, con mal humo regresa solo, y las personas ya usan el índice nuevo.",
    ojo="Mover el alias con <code>alias.py cambiar</code> también funciona, y se salta los cuatro requisitos y la prueba. El check lo nota: busca la publicación en <code>publicaciones.jsonl</code>.",
    en_pagina={"conceptos": ["cache-version", "humo"], "precalculos": ["cache"]}))

G.append(dict(n=7, id="regreso", titulo="Regresar, y retirar con cuidado", objetivo="Volver al índice anterior con gente preguntando, comprobar que sigue al día con los permisos, publicar otra vez y borrar solo lo que nadie necesita.",
    conceptos=["regreso", "retencion"],
    explica="Un regreso que nunca se ha corrido es una suposición. <code>volver()</code> no pide requisitos (es la salida de emergencia, y ese índice ya estuvo sirviendo), pero hace algo antes de mover el alias: aplica al índice anterior los avisos que le falten. Después mandas un aviso nuevo y ves que llega a los dos, y haces un simulacro del regreso automático con una prueba de humo imposible de pasar. <code>retirar()</code> es la única forma de borrar un índice: se niega si es el actual o el anterior de algún alias. Aquí lo pruebas con uno que sí sobra, hecho para eso.",
    codigo=[],
    comandos=[
        cmd("python mundo/trafico.py --segundos 15 &\nsleep 5; python pipeline/publicar.py volver", _vol, f"De vuelta en {VOLVER} s, sin perder ninguna de {PREG_V} preguntas. El cambio en sí es casi instantáneo, porque el índice seguía abierto; el resto es la espera a que la API vuelva a mirar el alias, una vez por segundo."),
        cmd("python mundo/avisos.py\npython pipeline/carril.py --estado", L("p7 aviso"), "El aviso 6 le quita a soporte la política de garantías. Llega a los dos índices, al que sirve y al que no."),
        cmd("# config.yaml → publicar → humo_min: 6   (son 5 preguntas: es imposible que pase)\npython pipeline/publicar.py publicar\npython pipeline/alias.py listar\ntail -1 indices/publicaciones.jsonl", L("p7 simulacro", sin=r"^\[código"), "Un simulacro: ¿de verdad regresa solo? Sí, y <code>c11</code> queda exactamente como estaba, con el mismo anterior. Deja <code>humo_min: 4</code> otra vez."),
        cmd("python pipeline/publicar.py publicar", L("p7 publicar"), "Ahora sí, otra vez con los cuatro requisitos: siguen cumpliéndose."),
        cmd("python pipeline/publicar.py retirar c11-e5-2026-11-22", L("p7 retirar", sin=r"^\[código"), "Se niega: es el camino de regreso."),
        cmd("python pipeline/candidato.py --modelo e5 --nombre c11-e5-2026-11-20\npython pipeline/publicar.py retirar c11-e5-2026-11-20\nls indices", L("p7 retirar viejo"), "Uno que ningún alias usa, sí se borra."),
        cmd(f"{V} regreso", L("p7 verificar")),
        cmd(V, L("fin verificar")),
    ],
    verifica="<code>verificar.py regreso</code> en verde: el índice anterior existe, está sano, va al día, y con él ninguna de las 14 personas vería algo que ya no puede ver. Y al final, los 8 checks.",
    ojo="¿Cuántos días se guarda el anterior? Se decide antes de publicar, no cuando el disco se llena. Suficientes para que las preguntas raras aparezcan (una semana trae el cierre de mes, las devoluciones y al que solo pregunta los lunes), y mientras exista, el carril le sigue escribiendo.",
    en_pagina={"conceptos": ["regreso", "retencion"], "precalculos": []}))
e["guiado"] = G

e["solo"] = {
    "reglas": [
        "Empieza con <code>python mundo/reiniciar.py</code>: para los procesos, guarda tus cinco archivos en <code>.respaldo/</code>, pone el esqueleto y vuelve a crear el mundo (los modelos se quedan).",
        "Sin GUION.md: solo los contratos de arriba de cada archivo y estos objetivos.",
        "Claude corre <code>verificar.py</code> y te dice qué falla; no te da código.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "Los cinco modelos, el almacén y el índice vigente detrás de c11.", "check": "mundo"},
        {"n": 2, "objetivo": "Cada aviso de permisos llega a todos los índices vivos, aunque lleguen en desorden o el proceso se haya caído un rato.", "check": "carril", "pista": "¿Qué tiene que recordar cada índice para saber qué le falta?"},
        {"n": 3, "objetivo": "Un índice con el modelo nuevo, al lado del vigente, con los avisos que llegaron mientras se construía.", "check": "candidato", "pista": "¿Hasta qué aviso llegaba el corpus que leíste?"},
        {"n": 4, "objetivo": "La API cambia de índice cuando se mueve el alias, sin reiniciar y sin soltar el que sirve si el nuevo falla.", "check": "vivo", "pista": "¿Qué es lo último que haces, abrir o cambiar la referencia?"},
        {"n": 5, "objetivo": "La API verde recibe una copia de las preguntas, y las personas no lo notan ni cuando está caída.", "check": "sombra", "pista": "¿Qué haces con la pregunta 51 si la fila es de 50?"},
        {"n": 6, "objetivo": "El examen de la estación 9 lo contesta el índice nuevo y pasa contra la base del vigente.", "check": "gate"},
        {"n": 7, "objetivo": "Publicar solo con los cuatro requisitos, con prueba de humo y regreso automático.", "check": "publicar", "pista": "¿Cómo sabes que las personas ya usan el índice nuevo, y no solo que el alias se movió?"},
        {"n": 8, "objetivo": "Un regreso probado, a un índice sano y con los permisos de hoy.", "check": "regreso"},
    ],
}


def falla(id_, titulo, tipo, historia, sintoma, hipotesis, confirma, arreglo, concepto, check):
    return dict(id=id_, titulo=titulo, tipo=tipo, historia=historia, sintoma=sintoma, hipotesis=hipotesis, confirma=confirma, arreglo=arreglo, concepto=concepto, check=check)


e["fallas"] = [
    falla("carril-solo-vigente", "Las revocaciones llegan al índice de hoy y a ninguno más", "config",
          "Ya publicado el índice nuevo, alguien le quitó trabajo al carril: «¿para qué escribir en índices que nadie usa?». Desde entonces, Drive le quitó una minuta a alguien.",
          "Las personas no notan nada: el índice vigente está al día. <code>verificar.py carril regreso</code> falla.",
          ["El carril está parado.", "El carril solo escribe en el vigente.", "El índice anterior no está inscrito."],
          cmd("python pipeline/carril.py --estado", F("carril estado"), "El proceso trabaja, porque el vigente recibió el aviso. Al anterior le falta: quien mueva el alias a mano hacia él regresa un acceso que ya se quitó."),
          "<code>carril.indices: todos</code> en <code>config.yaml</code>. No hay que reiniciar: el carril lee la configuración en cada pasada, y el índice atrasado se pone al día desde su propio cursor.",
          "carril", "carril"),
    falla("cache-sin-indice", "Cambió el índice y algunas respuestas siguen siendo del de antes", "config",
          "Para que la cache acierte más seguido, alguien le quitó un campo a su llave: «la pregunta y la persona bastan».",
          "Después de cambiar de índice, la misma pregunta da los mismos pasajes que antes, y la respuesta dice que son del índice nuevo. <code>verificar.py vivo</code> falla.",
          ["La API no cambió de índice.", "La cache devuelve lo que calculó el otro índice.", "Los dos índices contestan igual."],
          cmd("# la misma pregunta, antes y después de mover el alias", F("cache sintoma"), "El índice cambió y la respuesta salió de la cache, con el mismo primer pasaje. La etiqueta dice un índice y los pasajes son del otro."),
          "<code>api.cache.clave: [pregunta, persona, indice]</code>. Con el índice en la llave, lo que calculó el otro deja de encontrarse: no hay que vaciar nada, ni al publicar ni al regresar.",
          "cache-version", "vivo"),
    falla("consulta-fija", "El alias dice un índice y la API contesta con otro", "config",
          "Anoche regresaron un rato al índice de antes, reiniciaron la API azul y alguien fijó en config.yaml el modelo con que se embebe la pregunta. Hoy volvieron a mover el alias al índice nuevo. Nadie se quejó.",
          "Todas las preguntas se contestan. <code>/listo</code> dice que está lista, pero no al día: <code>alias_dice</code> y <code>sirviendo</code> no coinciden. <code>verificar.py vivo publicar</code> falla.",
          ["El alias no se movió.", "La API no se ha dado cuenta del cambio.", "La API intentó abrir el índice nuevo y no pudo."],
          cmd("curl -s 127.0.0.1:9932/listo   # alias_dice, sirviendo y error", F("fija listo"), "El error lo explica: la pregunta se iba a embeber con un modelo y el índice es de otro. Tu <code>Vivo</code> hizo bien en no soltar el que servía."),
          "<code>servicio.modelo_consulta: del-indice</code>. Tu <code>Vivo</code> ve que la configuración cambió, lo intenta otra vez y cambia sin reiniciar.",
          "mismo-modelo", "vivo"),
    falla("gate-contra-azul", "El próximo candidato va a pasar el examen sin presentarlo", "config",
          "Después de publicar, alguien quiso sacar la nueva base del examen con la API de las personas, cambió una línea de config.yaml y la dejó así.",
          "Hoy no se nota nada: los dos alias apuntan al mismo índice. <code>verificar.py gate</code> falla.",
          ["La API verde está caída.", "El examen le pregunta a la API equivocada.", "La corrida vieja ya no es válida."],
          cmd(f"{V} gate", F("gate verificar"), "El examen le preguntaría a la API de las personas: con el siguiente candidato, compararía el índice vigente contra sí mismo."),
          "<code>evals.api: verde</code>. Para sacar una base está <code>correr.py --api azul</code>: lo que es de una sola vez va en el comando, no en la configuración.",
          "gate", "gate"),
    falla("anterior-borrado", "Alguien liberó disco y se llevó el camino de regreso", "infra",
          "El disco iba al 96 %. Alguien borró la carpeta del índice que «ya nadie usaba».",
          "Las personas no notan nada. <code>verificar.py regreso</code> falla.",
          ["El índice anterior está dañado.", "Falta la carpeta del índice anterior.", "El alias apunta mal."],
          cmd("ls indices\npython pipeline/publicar.py volver", F("borrado ver"), "Falta la carpeta, y <code>volver</code> se niega: no hay a dónde regresar."),
          f"Rehacerlo con su modelo y su nombre: <code>python pipeline/candidato.py --modelo e5 --nombre c11-e5-2026-11-22</code> ({REHACER} s aquí; ≈ 21 horas de GPU en C11). Queda inscrito en el carril y con los permisos de hoy. Para borrar índices está <code>publicar.py retirar</code>, que revisa antes.",
          "retencion", "regreso"),
    falla("carril-parado", "Se quitó un permiso y nadie se enteró", "infra",
          "Reiniciaron la Mac de los servicios y levantaron las APIs y el LLM. Las preguntas se contestan bien. Hace un momento, Drive le quitó una minuta a alguien.",
          "Todo contesta y nada truena. <code>verificar.py carril</code> falla.",
          ["El aviso no llegó a la cola.", "El carril no está corriendo.", "El carril ignora un índice."],
          cmd("python mundo/procesos.py estado\npython pipeline/carril.py --estado", F("parado estado"), "El carril está parado y a <b>los dos</b> índices les falta el mismo aviso. Si solo le faltara a uno, la causa sería otra."),
          "<code>python mundo/procesos.py arrancar carril</code>. Se pone al día solo, desde el cursor de cada índice. En producción se vigila la edad del aviso más viejo sin aplicar, no se espera a que alguien se queje.",
          "cursor", "carril"),
]

e["listo"] = [
    "Una revocación llega en segundos a todos los índices vivos: el que sirve, el que se prepara y el anterior.",
    "El índice nuevo tiene los permisos que cambiaron mientras se construía, contados desde la foto del corpus.",
    "La API cambia de índice sin reiniciar y sin fallar una pregunta; si el nuevo no abre, sigue con el de antes y lo dice.",
    "La sombra compara con preguntas reales, y ninguna persona espera por ella ni se entera si la verde se cae.",
    "El examen lo contestó el índice nuevo, no el vigente, y no es peor que la base.",
    "Publicar exige cuatro requisitos y hace una prueba de humo; regresar está probado, y el índice anterior no se borra a mano.",
]

e["repaso"] = {
    "memo": f"<b>Lo nuevo se construye al lado, se prueba con preguntas reales, entra moviendo un alias y se queda el camino de regreso. Y los permisos llegan a todos los índices, no solo al de hoy.</b> En el dojo: construir, {IDX} s; coinciden en {SOLAPE} del top-8; el examen, {EXACT} (una menos, dentro del margen: pasa, pero no mejora); publicar, {PUB_S} s y 0 de {PREG} preguntas con error; regresar, {VOLVER} s.",
    "trampa": "Creer que el cambio termina cuando se mueve el alias. Falta comprobar que la API de verdad contesta con el índice nuevo, que la cache no sirve lo del viejo, que la pregunta se embebe con el modelo correcto y que el índice anterior sigue recibiendo revocaciones. Ninguna de las cuatro truena: todas contestan algo que parece normal. Se atrapan mirando qué índice contestó cada respuesta, con la versión en la llave de la cache, con el modelo dentro del índice y con un carril que escribe en todos.",
    "entrevista": [
        {"q": "¿Cómo cambias el modelo de embeddings de un RAG en producción sin cortar el servicio?", "a": "Nunca mezclo vectores de dos modelos: construyo un índice completo al lado del vigente, detrás de otro alias. Mientras se construye, las revocaciones de permisos van a los dos índices. Lo comparo en sombra con preguntas reales, lo paso por el gate contra la base vigente y, si no es peor, muevo el alias en una sola operación junto con el modelo que embebe la pregunta. La API abre y calienta el nuevo antes de cambiar. El viejo se queda unos días para regresar."},
        {"q": "Un permiso se revoca a la mitad de la construcción. ¿Cómo garantizas que el índice nuevo lo respete?", "a": "Con foto y cola: antes de construir anoto hasta qué aviso llega el corpus que voy a leer, y al terminar aplico todos los avisos posteriores a ese punto antes de que alguien use el índice. No cuento desde el último aviso de la cola, porque se perderían los que llegaron entre la foto y el inicio. Desde ahí, el carril lo mantiene con su propio cursor. En mi dojo eran tres avisos, y uno había llegado antes de empezar."},
        {"q": "¿Qué te dice el tráfico en sombra que no te diga el examen offline?", "a": f"Cómo se comporta con preguntas que nadie escribió para un examen, y si aguanta la carga. Miro el solape del top-8, los errores, las fugas de permisos y las preguntas que más cambiaron; en mi dojo coincidían en {SOLAPE}. No me dice cuál es mejor: eso lo decide el gate. La regla es que no le cueste nada a la persona: una cola con tope, que tira copias cuando se llena, y un timeout. Y mido la latencia de la azul con la sombra prendida, porque si comparten máquina, sí cuesta: a mí la mediana me subió de {P50_SOLA} a {P50_SOMBRA} ms."},
        {"q": "Moviste el alias. ¿Cómo sabes que el cambio de verdad ocurrió?", "a": "No me fío del alias: le pregunto a la API qué índice está sirviendo, y cada respuesta dice cuál la hizo. Después, una prueba de humo por el camino de las personas, con preguntas de respuesta conocida y sin cache. Si no llega en un minuto o la prueba falla, el alias regresa solo y queda anotado."},
        {"q": "¿Qué puede salir mal al hacer rollback de un índice?", "a": "Que ya no exista porque alguien liberó disco; que lleve días sin recibir revocaciones y vuelva a enseñar documentos cerrados; que la cache siga dando resultados del que acabas de quitar; o que nadie lo haya probado. Por eso el carril escribe también en el anterior, la llave de la cache lleva el índice, borrar pasa por un comando que se niega si algún alias lo usa, y el regreso se ensaya el mismo día que se publica."},
        {"q": "Tu índice nuevo empató en el examen. ¿Lo publicas?", "a": f"Depende de lo que cueste. Un gate de no inferioridad dice que no es peor, no que sea mejor. En mi dojo salió {EXACT} con el doble de dimensiones, o sea el doble de memoria: por calidad no lo publicaría. Lo haría si trae otra ventaja medida (menos latencia, una licencia mejor, un modelo que sigue con soporte) o si gana en un tipo de pregunta que importa, con un golden set que alcance para verlo."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/rag-indice-nuevo/CLAUDE.md",
    "guiado": "content/estaciones/rag-indice-nuevo/prompts/guiado.md",
    "solo": "content/estaciones/rag-indice-nuevo/prompts/solo.md",
    "romper_ayuda": "content/estaciones/rag-indice-nuevo/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/rag-indice-nuevo/prompts/romper-solo.md",
}

(APP / "content/estaciones/rag-indice-nuevo.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
