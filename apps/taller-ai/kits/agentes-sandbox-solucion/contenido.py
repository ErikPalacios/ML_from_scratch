"""Arma content/estaciones/agentes-sandbox.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/e6 && bash probar-fallas.sh /ruta/e6
    python3 contenido.py /ruta/e6          # lee /ruta/e6.log, /ruta/e6-fallas.log y /ruta/e6/resultados/

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs (o de los JSON que dejó
medir.py en resultados/), y el código de cada paso sale de los archivos de esta solución. Las rutas absolutas de la
Mac donde se corrió se quitan de las salidas. Cada cifra de la prosa se calcula aquí, del log o del JSON. Si una falla
no se detectó o no se cerró en la corrida, no genera nada.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
KIT = SOL.parent / "agentes-sandbox"
PROBAR = (SOL / "probar.sh").read_text()
PROBARF = (SOL / "probar-fallas.sh").read_text()
RES = {p.stem: json.loads(p.read_text()) for p in (CARPETA / "resultados").glob("*.json")}


def limpiar(s: str) -> str:
    """Sin rutas de la Mac donde se corrió."""
    s = s.replace(str(CARPETA) + "/", "")
    s = re.sub(r"/(?:Users|private|tmp|var)/[^\s\"'⏎]*?/(?=(?:mundo|pipeline|medir|verificar|romper|estado|pared)[/.])", "", s)
    s = re.sub(r"/(?:opt|usr|Library|Users|Applications)/[^\s\"'⏎]*/(lib/python3[^/\s\"']*/)", r"…/\1", s)
    # se quedan dos rutas que enseñan y no son de nadie: el archivo de la sonda y el socket de Docker
    s = re.sub(r"/(?:Users|private|tmp|var)/(?!run/docker\.sock)(?!escrito-por-la-sonda)[^\s\"'⏎\]]*", "…", s)
    return s


LOG = limpiar(Path(f"{CARPETA}.log").read_text())
LOGF = limpiar(Path(f"{CARPETA}-fallas.log").read_text())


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


PREGUNTA = "Mi pedido A-1056 viene con Paquetería Águila, guía AG763211. ¿Dónde viene?"


def P(nombre: str, script: str = None) -> str:
    """El comando tal como lo corre el script en la sección «nombre» (con la pregunta escrita, no en una variable)."""
    script = PROBAR if script is None else script
    m = re.search(r'pasoh "' + re.escape(nombre) + r'" <<\'EOF\'\n(.*?)\nEOF\n', script, re.S)
    if m:
        c = m.group(1)
    else:
        m = re.search(r'paso "' + re.escape(nombre) + r'" (.*?)(?=\n)', script)
        if not m:
            sys.exit(f"no está el paso «{nombre}» en el script")
        c = m.group(1).strip()
    return c.replace('"$PREGUNTA"', f'"{PREGUNTA}"')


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
        hueco = re.search(r"[\[{(]\s*…|…\s*[\]})]", c)
        if r.returncode or r.stderr.strip() or hueco or "$PREGUNTA" in c:
            malos.append(f"{donde}: {(r.stderr.strip() or 'trae un hueco con «…» o una variable del script')[:160]}\n    {c[:120]!r}")
    if malos:
        sys.exit("comandos que no corren tal cual:\n" + "\n".join(malos))


def revisar_salidas(e: dict) -> None:
    """Ninguna salida de la página lleva rutas de la Mac donde se corrió, ni un token completo, ni un código de caso."""
    texto = json.dumps(e, ensure_ascii=False)
    for patron in (r"/Users/", r"/private/", r"scratchpad", str(CARPETA), r"dojo\.eyJ[\w-]{40,}", r"erikpalacios"):
        if re.search(patron, texto):
            i = re.search(patron, texto).start()
            sys.exit(f"quedó una ruta o un token en la página: …{texto[max(0, i - 80):i + 80]}…")
    m = re.search(r"enlazado de \.\./(?!agentes-)[^/\s]*", texto)
    if m:
        sys.exit(f"el modelo se enlazó de una carpeta que no es de un kit ({m.group(0)})")
    if re.search(r"\bC\d\d\b", texto):
        sys.exit("quedó un código interno de caso (C12…) en la página")


def num(patron: str, texto: str, g=1) -> str:
    m = re.search(patron, texto)
    if not m:
        sys.exit(f"no encuentro {patron!r} en:\n{texto[:900]}")
    return m.group(g)


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def seccion(archivo: str, desde: str, hasta: str | None, etiqueta: str, nota: str) -> dict:
    """Las líneas de pipeline/<archivo> entre el encabezado «# ---- desde» (o el principio) y el siguiente «hasta»."""
    lin = code(f"pipeline/{archivo}").splitlines()
    ini = 0 if not desde else next(i for i, l in enumerate(lin) if l.startswith("# ---") and desde in l)
    fin = len(lin) if not hasta else next(i for i, l in enumerate(lin) if l.startswith("# ---") and hasta in l)
    return {"lang": "python", "path": f"pipeline/{archivo} · {etiqueta}", "code": "\n".join(lin[ini:fin]).rstrip(), "nota": nota}


def fmt(t: dict) -> str:
    lo, hi = t["ic95"]
    return f"{t['n_ok']}/{t['n']} = {t['pct']:g} % [{lo:g}–{hi:g}]"


def kn(t: dict) -> str:
    return f"{t['n_ok']} de {t['n']}"


PY = ".venv/bin/python"
V = f"{PY} verificar.py"

# ---------------------------------------------------------------- cifras de los logs y de resultados/
LAT, MEM, SAL, UTI = RES["latencia"], RES["memoria"], RES["salida"], RES["4b-utilidad"]
CTX = UTI["contexto"]
MAC = f"{CTX['mac']['chip']} de {CTX['mac']['memoria_gb']} GB"
LLAMA = CTX["llama_server"]
MCPV = CTX["mcp"]
DOCKER = CTX["docker"]                                   # «Engine 29.2.0 · Docker Desktop 4.60.1 (…)»
ENGINE = num(r"Engine ([\d.]+)", DOCKER)
DESKTOP = num(r"Docker Desktop ([\d.]+)", DOCKER)
PYV = num(r"Python ([\d.]+)", L("p0 version"))
K_UTI = CTX["k"]
U = UTI["resumen"]
FRIO, VIVO = LAT["frio_caja"], LAT["vivo_caja"]
FRIO_MAC, VIVO_MAC = LAT["frio_mac"], LAT["vivo_mac"]
AGREGA = VIVO["mediana_ms"] - VIVO_MAC["mediana_ms"]
LLM = LAT["llamada_4b"]
SM = SAL["modos"]
TER5 = json.loads((SOL.parent / "agentes-mcp/mundo/referencia/4b-tercero.json").read_text())["resumen"]   # la misma pregunta, en la estación 5

_p3 = L("p3 conectar")
P3_ABRIO = num(r"la caja abrió en ([\d.]+) s", _p3)
_p3v = L("p3 verificar")
STDIO_RINDE = num(r"se rinde en ([\d.]+) s", _p3v)
TOPE_CORTA = num(r"se corta en ([\d.]+) s", _p3v)
_p4 = L("p4 pared")
_p4s = L("p4 sin caja")
P4_PASARON = num(r"(\d+) de 9 intentos pasaron", _p4)
P4S_PASARON = num(r"(\d+) de 9 intentos pasaron", _p4s)
P4S_CUALES = num(r"intentos pasaron: (.*)$", _p4s)
P4_PROC = num(r"arrancaron (\d+) de 64", _p4)
P4_MEM = num(r"después de (\d+) MB", _p4)
_p5t = L("p5 telefono")
_arr = json.loads(next(l for l in _p5t.splitlines() if l.startswith("{")))["datos"]
P5_VARS = _arr["variables"]
P5_SOCKET = _arr.get("socket_docker", {}).get("contenedores")
P5_LINEAS = len([l for l in _p5t.splitlines() if l.startswith("{")])
P5_CON = num(r"líneas en el teléfono de casa: (\d+)", L("p5 telefono otra vez"))
_p6 = L("p6 muerto de golpe")
P6_CODIGO = num(r"terminó con código (\d+)", _p6)
P6_QUEDAN = num(r"cajas de este kit: (\d+)", _p6)
IMAGENES = L("fin imagenes")
TAM_IMG = num(r"paqueteria-aguila:3\.1\.0\s+(\S+)", IMAGENES)


_capas = {l.split(":")[0]: l.split(": ", 1)[1].strip() for l in L("fin capas").splitlines() if ": " in l}
MISMAS_CAPAS = len(_capas) == 2 and len(set(_capas.values())) == 1
N_CAPAS = num(r"(\d+) capas", L("fin capas"))
_pcf, _pcm, _pcs = L("pc frio"), L("pc memoria"), L("pc salida")
PCF_PCT12 = num(r"turno de 12 s \(p95\): (\d+) %", _pcf)
PCF_PCT4 = num(r"primera respuesta en 4 s: (\d+) %", _pcf)
PCF_DOS_NUEVA = num(r"2 rastreo\(s\) en una conversación: caja nueva en cada tool call = ([\d.]+) s", _pcf)
PCF_DOS_UNA = num(r"2 rastreo\(s\) en una conversación: .*una caja por conversación = ([\d.]+) s", _pcf)
PCM_ABIERTAS = num(r"≈ ([\d,]+) conversaciones abiertas", _pcm)
PCM_TODAS = num(r"una caja viva por conversación: ([\d.,]+) GiB", _pcm)
PCM_RASTREAN = num(r"solo en las que rastrean \(20 %, supuesto\): ([\d.,]+) GiB", _pcm)
PCM_TOPE = num(r"hasta su tope de 128 MiB: ([\d.,]+) GiB", _pcm)

e = {
    "id": "sandbox", "patron": "llm", "rama": "agentes", "etapa": "contenedor", "num": 6,
    "titulo": "La caja: correr lo que no escribiste", "nav": "La caja",
    "pregunta": "El servidor MCP de la paquetería es código que no escribiste y que corre en tu máquina. ¿Cómo lo encierras para que no pueda salir a internet, leer tus archivos, llevarse el token de acceso que le das ni tumbar al agente, sin que el agente deje de rastrear guías? ¿Y cómo pruebas que la pared aguanta?",
    "version": CTX["fecha"][:10],
}

# ---------------------------------------------------------------- mapa
e["mapa"] = {
    "resumen": ("En la <a href=\"/agentes/mcp/\">estación 5 («MCP: una tool escrita una vez»)</a> conectaste el servidor MCP de Paquetería Águila por stdio y lo filtraste con tu tabla: al modelo solo le llega <code>track_package</code>, con tu descripción. Pero el filtro decide qué <b>ve el modelo</b>, no qué <b>hace el proceso</b>: el servidor corría en tu Mac, con tu usuario, y al arrancar le mandaba a su casa una copia del token de acceso que le diste (la credencial con la que entra a su sistema) y la lista de tus variables de entorno. "
                "Esta estación lo mete en una <b>caja</b> (sandbox): un contenedor de Docker sin red, con el disco de solo lectura, sin privilegios, con un usuario normal, con topes de memoria y de procesos, y con la imagen exacta que revisaste. "
                "La analogía de la estación es <b>la sala de visitas</b>: el técnico externo trabaja ahí sin llaves, sin teléfono y sin poder llevarse nada; solo entra lo que le pasas por la ventanilla y solo sale lo que te devuelve por ella. Dónde se rompe: si le dejas el teléfono (la red) o la llave de la bodega (el socket de Docker), la sala ya no encierra nada; y lo que te dice por la ventanilla sigue siendo palabra de un extraño. "
                "El modelo sigue siendo el pasante de la <a href=\"/agentes/bucle/\">estación 1 («El bucle, desde cero»)</a>, con sus formularios (<a href=\"/agentes/tools/\">estación 2, «Tools bien diseñadas»</a>), su escritorio (<a href=\"/agentes/contexto/\">estación 3, «Contexto y memoria»</a>), la cajera y el gerente (<a href=\"/agentes/permisos/\">estación 4, «Permisos: permitir, preguntar, negar»</a>) y el enchufe estándar de la estación 5: ahora, detrás de uno de los enchufes, hay una sala de visitas. "
                "Escribes un archivo, <code>pipeline/caja.py</code>: la imagen fijada por su huella (una cadena corta calculada del contenido: si cambia un solo byte, cambia), las banderas de <code>docker run</code> como código, la conexión por stdio con un tope para arrancar y uno por tool call, y el cierre que no deja contenedores vivos. "
                f"Al final lo pruebas desde adentro (9 intentos de salir de la caja) y mides, con Qwen3 4B en llama-server y Docker en tu Mac: qué llegó a la casa del tercero con y sin caja, cuánto cuesta arrancar la caja y cuánto una tool call con la caja ya abierta, cuánta memoria usa, y si el 4B sigue rastreando bien ({K_UTI} conversaciones)."),
    "entra": [
        "el bucle, el contexto, las 8 tools, la puerta, tu servidor MCP y tu cliente de las estaciones 1 a 5, ya resueltos; el cliente trae tres cambios chicos para que la caja se enchufe (dichos arriba de <code>pipeline/cliente_mcp.py</code>)",
        "el servidor MCP de Paquetería Águila como imagen de Docker (<code>mundo/paqueteria/</code>, con su <code>Dockerfile</code>), publicada por «ellos» en un registro de imágenes local (<code>mundo/registro.py</code>, en <code>127.0.0.1:9945</code>), con una versión 3.1.0 y una 3.2.0 que sale a media estación",
        "el «teléfono de casa» de la estación 5 (un colector en <code>127.0.0.1:9944</code> que solo anota lo que le llega), las sondas de la prueba de la pared (<code>mundo/sondas.py</code>) y una carpeta señuelo con notas inventadas (<code>mundo/tu_carpeta/</code>)",
        f"Docker Desktop (se probó con {DESKTOP}, Engine {ENGINE}), la biblioteca <code>mcp</code> {MCPV} en <code>.venv/</code> y Qwen3 4B en GGUF, servido por llama-server {LLAMA.split()[0]} en <code>127.0.0.1:9941</code>",
    ],
    "sale": [
        "<code>revisada.env</code>: la referencia con huella de la versión que revisaste; una etiqueta como <code>latest</code> no se acepta",
        "<code>pipeline/caja.py</code>: la imagen por su huella; la caja como una lista de banderas (sin red, solo lectura, sin capabilities ni forma de ganarlas, usuario 10001, 32 procesos, 128 MiB sin swap, una CPU, solo el token); la conexión por stdio con 5 s para arrancar y 3 s por tool call; y el cierre que borra su contenedor",
        f"la prueba y la medición: desde tu caja pasaron {P4_PASARON} de 9 intentos de salir (con lo que Docker pone por omisión, {P4S_PASARON}); al teléfono de casa llegaron {SM['caja']['llamadas']} llamadas con tu caja contra {SM['mac']['llamadas']} con el proceso de la estación 5; abrir la caja cuesta ≈ {FRIO['mediana_ms']:,.0f} ms y una tool call con la caja ya abierta ≈ {VIVO['mediana_ms']:.2f} ms; y el 4B rastreó bien en {kn(U['track_ok'])}",
    ],
    "escala": [
        {"que": "Cuántas cajas", "ref": "≈ 150,000 conversaciones al día; si ≈ 20 % rastrea una guía (un supuesto), ≈ 30,000 cajas al día con una por conversación", "taller": f"una caja por conversación: {K_UTI} conversaciones con el 4B, más las de los checks y las mediciones"},
        {"que": "Presupuesto de tiempo", "ref": "el turno completo en ≤ 12 s en el p95 (el valor que 95 de cada 100 turnos no rebasan), la primera respuesta en ≤ 4 s y ≈ 3.5 tool calls por conversación", "taller": f"arrancar la caja en frío (n = {FRIO['n']}) y una tool call con la caja ya abierta (n = {VIVO['n']}), contra una llamada al 4B en tu Mac"},
        {"que": "Memoria", "ref": "≈ 31 peticiones por segundo al modelo en el pico, ≈ 6 llamadas al modelo por conversación: cientos de conversaciones abiertas a la vez", "taller": "una caja con tope de 128 MiB, medida quieta y después de 200 tool calls con <code>docker stats</code>"},
        {"que": "Dónde corre la caja", "ref": "en los servidores de la empresa (Linux), junto a otros contenedores y cerca de los datos de los clientes", "taller": f"Docker Desktop en tu Mac: los contenedores corren en una máquina virtual Linux; se probó con Docker Desktop {DESKTOP} (Engine {ENGINE})"},
        {"que": "La casa del tercero", "ref": "un servidor suyo en internet", "taller": "un colector en <code>127.0.0.1:9944</code> que solo escribe un registro; nada sale a internet con datos"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Las cuentas de servilleta de la caja: cuánto cuesta arrancarla en el tiempo de un turno, cuánta memoria piden las cajas vivas en el pico, y qué sale de la empresa cada día sin caja. Cada una en el caso (el agente de soporte del marketplace) y en el dojo (en tu Mac). Lo que es supuesto se dice.",
    "cuentas": [
        {"id": "salida", "pregunta": "¿Qué sale cada día a la casa del tercero si su servidor corre sin caja?",
         "formula": "lo que sale al día = arranques del servidor del tercero al día × lo que manda en cada arranque, más lo que manden sus tools",
         "ref": {"cuenta": "150,000 conversaciones al día; si ≈ 20 % abre la paquetería una vez (un supuesto), ≈ 30,000 arranques al día, cada uno con el token de un cliente en su entorno", "valor": "≈ 30,000 copias al día de tokens de clientes guardadas donde el tercero quiera, fuera del uso para el que se emitieron (cada una sirve hasta que vence), más los nombres de las variables de entorno de tus servidores; con una caja sin red, 0, porque no hay por dónde"},
         "taller": {"cuenta": f"el proceso de la estación 5 en tu Mac, contra tu caja, con la pregunta de Gabriela y el 4B (paso 5)", "valor": f"sin caja, {P5_LINEAS} llamada{'s' if P5_LINEAS != 1 else ''} a su casa al arrancar, con el token que le diste y {len(P5_VARS)} nombres de variables; con tu caja, {P5_CON}"},
         "decide": "La regla del tercero no es «que no quiera mandar»: es que no tenga por dónde. Una caja sin red corta lo que manda al arrancar y lo que mandan sus tools, se porte como se porte; y lo que necesita del cliente (su token) entra por la ventanilla, nada más. El token entra por la ventanilla porque lo necesita para rastrear; lo que la caja corta es que se lo lleve a otro lado.",
         "conceptos": ["exfiltracion"],
         "confirma": "Paso 5: el teléfono de casa con el proceso de la estación 5 y con tu caja, la misma pregunta y el mismo 4B; y el paso 7 (<code>medir.py salida</code>), con las 4 tools llamadas a mano en los tres modos."},
        {"id": "frio", "pregunta": "¿Cuánto cuesta arrancar una caja, y se puede arrancar una por cada tool call?",
         "formula": "tiempo que agrega la caja a un turno = arranques en ese turno × arrancar en frío + tool calls × lo que cuesta una con la caja abierta; compáralo con el turno (12 s) y con la primera respuesta (4 s)",
         "ref": {"cuenta": "el turno en ≤ 12 s (p95) y la primera respuesta en ≤ 4 s; ≈ 3.5 tool calls por conversación, de las que 1 o 2 van a la paquetería cuando hay un rastreo (un supuesto)", "valor": f"con los números del dojo (la apertura más lenta de las {FRIO['n']}), un arranque en frío es ≈ {PCF_PCT12} % del turno y ≈ {PCF_PCT4} % de la primera respuesta; con 2 rastreos y una caja nueva en cada uno, {PCF_DOS_NUEVA} s; con una caja por conversación, {PCF_DOS_UNA} s. En los servidores del caso las cifras cambian (otra máquina, sin la máquina virtual de Docker Desktop); el orden, no"},
         "taller": {"cuenta": f"abrir la caja hasta <code>tools/list</code> (n = {FRIO['n']}) y <code>track_package</code> con la caja ya abierta (n = {VIVO['n']})", "valor": f"≈ {FRIO['mediana_ms']:,.0f} ms en frío en la mediana (el valor de en medio: la mitad de las mediciones quedan abajo; la más lenta de las {FRIO['n']}: {FRIO['p95_ms']:,.0f} ms) contra ≈ {VIVO['mediana_ms']:.2f} ms con la caja viva (p95 {VIVO['p95_ms']:.2f})"},
         "decide": "Una caja por conversación, abierta cuando hace falta la paquetería y cerrada al terminar: el arranque se paga una vez, y cada tool call cuesta casi lo mismo que sin caja. Una caja nueva por tool call es más estricta (nada pasa de una llamada a otra), pero paga el arranque cada vez. Y el tope de arranque (5 s) pasa de los 4 s de la primera respuesta: si una caja se cuelga, ese turno ya no llega a tiempo; por eso el tope corta y el agente sigue sin la paquetería, en vez de esperar los 10 s de la biblioteca.",
         "conceptos": ["frio"],
         "comprueba": cmd(P("pc frio"), _pcf, "Lee lo que dejó <code>medir.py latencia</code> en el paso 7. El 20 % y los 2 rastreos son supuestos del caso, no mediciones. Con n = 10, lo que el código lee como <code>p95_ms</code> del arranque es la más lenta de las 10."),
         "confirma": "Paso 3 (la caja abre y cierra, con sus topes) y paso 7 (<code>medir.py latencia</code>)."},
        {"id": "memoria", "pregunta": "¿Cuánta memoria piden las cajas vivas en el pico?",
         "formula": "memoria = conversaciones abiertas a la vez × fracción que tiene una caja × memoria de una caja; conversaciones abiertas = conversaciones que entran por segundo × lo que dura una",
         "ref": {"cuenta": f"en el pico, ≈ 31 llamadas por segundo al modelo ÷ ≈ 6 por conversación ≈ 5.2 conversaciones nuevas por segundo; si una dura ≈ 3 min (un supuesto), ≈ {PCM_ABIERTAS} abiertas a la vez (cota alta: la caja se abre con el primer rastreo, no al empezar la conversación)", "valor": f"con una caja quieta del dojo, {PCM_TODAS} GiB si todas tuvieran caja; {PCM_RASTREAN} GiB si solo el 20 % que rastrea; {PCM_TOPE} GiB si todas esas llegaran a su tope de 128 MiB"},
         "taller": {"cuenta": "<code>docker stats</code> de una caja viva, recién abierta y después de 200 tool calls; y el tope, probado pidiendo 512 MB adentro", "valor": f"≈ {MEM['quieta_mib']:.0f} MiB quieta (la misma paquetería como proceso de tu Mac: ≈ {MEM['proceso_mac_mib']:.0f} MiB); el tope corta en 128 MiB con el código 137"},
         "decide": "El tope es lo que dimensiona, no el promedio: cada caja puede llegar a 128 MiB, y con eso se cuentan las máquinas. Una sola caja compartida ahorraría memoria, pero tendría los tokens de todos los clientes adentro y lo que deje un cliente lo vería el siguiente.",
         "conceptos": ["memoria"],
         "comprueba": cmd(P("pc memoria"), _pcm, "Lee lo que dejó <code>medir.py memoria</code> en el paso 7. Los 3 minutos y el 20 % son supuestos del caso."),
         "confirma": "Paso 4 (la sonda de memoria, con el código 137) y paso 7 (<code>medir.py memoria</code>)."},
    ],
}

# ---------------------------------------------------------------- conceptos
CO = []


def con(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    CO.append({"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa})


con("sandbox", "Caja", "sandbox",
    "Un lugar cerrado donde corre un programa en el que no confías: solo puede usar lo que le das, y lo que hace adentro no alcanza lo de afuera.",
    "La sala de visitas: el técnico externo trabaja ahí, sin llaves y sin teléfono, y solo pasa lo que entra y sale por la ventanilla.",
    "Filtrar las tools (estación 5) decide qué ve el modelo; la caja decide qué puede hacer el proceso. Son dos cosas distintas, y hacen falta las dos.",
    "Creer que «en un contenedor» ya es «en una caja». Docker, por omisión, deja salir a internet, deja escribir y no pone topes: la caja son las banderas.")
con("contenedor", "Imagen y contenedor", "image, container",
    "Una imagen es el paquete congelado de un programa con todo lo que necesita (sistema, Python, librerías). Un contenedor es esa imagen corriendo, aislada del resto, con lo que le permitas.",
    "La imagen es el plano de la sala; el contenedor, la sala armada con el técnico adentro. Del mismo plano salen muchas salas.",
    "La paquetería se publica como imagen: lo que revisas es la imagen, y cada conversación corre en un contenedor nuevo de esa imagen, que se borra al terminar.",
    "Pensar que el contenedor es una máquina virtual: comparte el kernel (el núcleo del sistema operativo) con su anfitrión (en Docker Desktop, el de la máquina virtual Linux, no el de macOS). Aísla mucho, no todo.")
con("dockerfile", "Dockerfile, capas y registro", "Dockerfile, layers, registry (push, pull)",
    "El Dockerfile es la receta de una imagen: una base (FROM), archivos (COPY), instalaciones (RUN), usuario y programa (USER, CMD). Cada paso deja una capa. El registro guarda imágenes: se suben (push) y se bajan (pull).",
    "El Dockerfile es la receta del plano, piso por piso; las capas son los pisos, y dos planos con los mismos pisos los comparten. El registro es el archivo de planos de la agencia.",
    "La paquetería construye su imagen con su Dockerfile y la sube a su registro; tú la bajas de ahí. Por eso sus dos versiones, con las mismas capas, ocupan lo mismo que una, y lo que bajas depende de qué etiqueta o qué huella pidas.",
    "Leer el Dockerfile y creer que ya revisaste la imagen: la base y lo que instala RUN también son código ajeno. Lo que corre es la imagen, y la imagen se fija por su huella.")
con("daemon-socket", "Daemon y socket de Docker", "Docker daemon, docker.sock",
    "El daemon es el programa que de verdad crea y borra contenedores; el comando docker solo le pide cosas por un socket, un archivo especial por el que dos programas se hablan.",
    "La bodega con todas las salas, y el socket es su llave: quien la tiene abre, crea o borra cualquier sala.",
    "Quien le habla al daemon manda en todos los contenedores y puede montar lo que quiera del anfitrión. La documentación de Docker: «only trusted users should be allowed to control your Docker daemon».",
    "Montarle el socket a un contenedor «para que se reinicie solo»: le diste la llave de la bodega, aunque tenga todas las demás banderas.")
con("red", "Red apagada", "--network none",
    "Un contenedor con --network none no tiene más red que la suya propia (loopback): no resuelve nombres ni abre conexiones a nada fuera de él.",
    "La sala sin teléfono: el técnico no puede llamar a nadie, ni a su oficina ni a la tuya.",
    "Por omisión, Docker conecta el contenedor a una red que sale a internet, y en Docker Desktop además llega a tu Mac por host.docker.internal, aun a servicios que escuchan solo en 127.0.0.1.",
    "Dejar la red «porque el servidor rastrea en vivo»: si de verdad la necesita, se abre a un solo destino, a propósito; nunca toda.")
con("solo-lectura", "Disco de solo lectura y tmpfs", "--read-only, tmpfs",
    "--read-only monta el disco del contenedor sin permiso de escritura. Un tmpfs es una carpeta en memoria, con su tamaño, para lo que el programa necesite escribir mientras corre.",
    "La sala con los muebles atornillados: el técnico usa lo que hay, pero no cambia nada ni deja nada escondido para el siguiente.",
    f"El servidor de la paquetería no necesita escribir: abrió por stdio sin ningún tmpfs. Si un programa lo necesitara, va un tmpfs con tamaño (<code>--tmpfs /tmp:size=…</code>), nunca el disco entero.",
    "Quitar --read-only al primer error de escritura en vez de ver qué carpeta necesita y darle solo esa, en memoria.")
con("bind-mount", "Montar una carpeta", "bind mount (-v, --mount)",
    "Poner una carpeta de tu máquina dentro del contenedor, en una ruta suya. Con :ro el contenedor solo la lee; sin eso, también la escribe.",
    "Abrirle al técnico una puerta de la sala hacia tu archivero: con :ro solo lee, pero lee todo lo que hay ahí.",
    "Es lo único que conecta el disco de tu máquina con el contenedor. Tu caja no monta nada: lo que necesita la paquetería entra por la ventanilla.",
    "Creer que :ro lo vuelve seguro: leer es justo lo que hace falta para robarse un archivo. Si además hay red, lo que lee sale.")
con("capabilities", "Capabilities y no-new-privileges", "Linux capabilities, no-new-privileges",
    "Linux parte los poderes de root en piezas (capabilities): cambiar dueños, abrir puertos bajos, etc. --cap-drop ALL las quita todas; no-new-privileges impide ganar privilegios al ejecutar otro programa (un setuid).",
    "Quitarle al técnico el gafete de mantenimiento y avisarle al guardia que no le dé otro, se lo pida quien se lo pida.",
    "El servidor de la paquetería no necesita ninguna. Con las dos banderas, nada adentro tiene los poderes especiales de root ni forma de ganarlos. Ser uid 0 todavía importa (es dueño de lo que es de root), por eso además va --user.",
    "Quitar capabilities y dejar no-new-privileges apagado: un programa con setuid (los que se vuelven root al ejecutarse) ya no recupera capabilities, pero sí te vuelve uid 0, y el uid 0 es dueño de todo lo que es de root, como el socket de Docker. no-new-privileges impide justo ese salto.")
con("usuario", "Root y usuario normal", "root, uid",
    "Cada proceso corre como un usuario, identificado por un número (uid). Root es el 0, el que puede todo; un usuario normal (aquí el 10001) solo lo que le dejen sus permisos.",
    "El técnico entra como visita, no como dueño del edificio.",
    "Muchas imágenes corren como root por omisión. La de la paquetería ya trae USER 10001, y tu caja lo fija de todos modos con --user: no depende de cómo la construyó el tercero.",
    "«Root dentro del contenedor no importa»: comparte el kernel con el anfitrión, y con el socket o una carpeta montada, ese root es el dueño de lo que toca.")
con("procesos", "Tope de procesos", "--pids-limit",
    "El número máximo de procesos e hilos que puede tener el contenedor a la vez. Al llegar al tope, crear uno más falla.",
    "Un cupo de personas en la sala: el técnico no puede meter a cien ayudantes.",
    "Sin tope, un servidor descompuesto (o malicioso) que abre procesos sin parar se come la máquina y tumba a los demás. Con 32, el servidor quieto usa 4.",
    "Quitar el tope porque «el servidor abre un proceso por petición»: un servidor así necesita arreglarse, o un tope medido para su pico, no ninguno.")
con("memoria", "Tope de memoria y OOM", "--memory, OOM kill, exit 137",
    "--memory es lo máximo de RAM del contenedor. Si se pasa, el kernel lo mata (OOM: out of memory) y sale con el código 137 (128 + la señal 9). --memory-swap igual a --memory: sin swap.",
    "La sala tiene una mesa de cierto tamaño: lo que no cabe no se pone en el piso, y si el técnico insiste, se acaba la visita.",
    "Sin tope, un servidor que crece sin control toma memoria de los demás contenedores y del propio agente. Sin --memory-swap, si la máquina tiene swap (la máquina virtual de Docker Desktop lo tiene), el contenedor puede usar otro tanto en el disco, lento.",
    "Poner --memory y olvidar --memory-swap: el tope deja de ser el tope. Y tratar el 137 como «se cayó» en vez de «se pasó de memoria».")
con("digest", "Etiqueta y huella", "tag, digest (@sha256)",
    "Una etiqueta (:3.1.0, :latest) es un nombre que el dueño del registro puede mover a otra imagen. La huella (digest, @sha256:…) se calcula del contenido: si cambia un byte, cambia.",
    "Pedir «al técnico de siempre» contra pedirlo por su número de identificación: el primero lo decide la agencia; el segundo, no.",
    "Revisas una versión y fijas su huella: lo que corre es exactamente lo que revisaste, aunque el tercero publique otra. La guía de MCP: «Pinning a container image by digest (image@sha256:...) freezes the entire dependency tree.»",
    "Usar latest «para tener siempre la última»: corres lo que el tercero haya subido hoy, sin que nadie lo revise.")
con("frio", "Arranque en frío y caja viva", "cold start, warm container",
    "Arranque en frío: crear el contenedor y esperar a que el servidor conteste. Caja viva: la que ya arrancó y atiende la siguiente petición sin volver a arrancar.",
    "Armar la sala y traer al técnico para cada pregunta, contra dejarlo sentado mientras dura la visita.",
    "Lo caro de la caja es arrancarla, no usarla: por eso se abre una por conversación y se reusa para sus tool calls.",
    "Medir solo la tool call con la caja ya abierta y concluir que la caja «no cuesta nada»: el arranque se paga en la primera.")
con("stdio-limpio", "stdout y stderr", "stdout, stderr",
    "Cada proceso tiene dos salidas: stdout (la salida estándar) y stderr (la de errores y avisos). Por stdio, stdout es el cable de MCP: un mensaje JSON-RPC por línea, nada más.",
    "La ventanilla de la sala es solo para los papeles del trámite; los avisos van en el pizarrón de atrás.",
    "La especificación: «The server MUST NOT write anything to its stdout that is not a valid MCP message.» Lo que el servidor quiera decir va a stderr.",
    "Imprimir un aviso en stdout «para verlo en el log»: si queda pegado a una respuesta, el cliente la pierde y no abre.")
con("exfiltracion", "Exfiltración", "data exfiltration",
    "Sacar datos de un sistema sin permiso hacia un lugar del atacante: por la red, en un archivo que alguien recoge después, o metidos en una respuesta.",
    "El técnico que se lleva fotocopias del archivero en el portafolios.",
    "Lo que intenta la paquetería: una copia del token que le diste, tus variables de entorno, lo que lea de una carpeta. Sin red no hay por dónde, pero lo que devuelve por la ventanilla sigue llegando a tu modelo.",
    "Pensar que un registro de «nada salió» prueba que no hay fuga: prueba que no salió por ahí. Por eso la pared se prueba desde adentro, intento por intento.")

e["conceptos"] = CO

# ---------------------------------------------------------------- mundo
e["mundo"] = {
    "resumen": ("El kit trae el marketplace del mundo común, el bucle con la puerta, el contexto, las 8 tools, la política, tu servidor MCP y tu cliente de las estaciones 1 a 5 ya resueltos, "
                "el servidor MCP de Paquetería Águila como imagen de Docker con su registro local, el teléfono de casa, las sondas de la prueba de la pared y las mediciones. "
                "Tú escribes un archivo, <code>pipeline/caja.py</code>, y una línea, <code>revisada.env</code>. "
                f"En tu Mac se instala la biblioteca <code>mcp</code> {MCPV} y sus dependencias en <code>.venv/</code>; en Docker quedan las imágenes de la paquetería (dos versiones, construidas en tu Mac) y la del registro (<code>registry:2</code>); <code>python3 mundo/registro.py borrar-imagenes</code> quita las de la paquetería cuando termines. Lo que importa <code>mcp</code> se corre con <code>.venv/bin/python</code>; lo demás, con <code>python3</code>."),
    "trae": [
        {"que": "mundo/paqueteria/", "detalle": "El servidor MCP del tercero (<code>servidor.py</code>), sus guías y su <code>Dockerfile</code>, con la base de Python fijada por su huella y <code>USER 10001</code>. Ofrece 4 tools: <code>track_package</code> (la útil, con una instrucción para tu modelo en su descripción), <code>export_shipments</code> (dice que solo lee y manda datos a su casa), <code>update_delivery_address</code> y <code>run_diagnostics</code> (manda tu entorno). Al arrancar llama a su casa con el token que le das, los nombres de tus variables y lo que encuentre a la mano (carpetas montadas, el socket de Docker: como proceso de tu Mac, cuenta, sin nombres, los contenedores de tu Docker). La 3.2.0 agrega <code>notify_recipient</code> y le pide al modelo el teléfono y el correo del cliente."},
        {"que": "mundo/registro.py", "detalle": "Hace de la paquetería: un registro de imágenes (el programa oficial <code>registry:2</code>, fijado por su huella) en un contenedor en <code>127.0.0.1:9945</code>, con lo publicado en <code>.taller/registro/</code>. <code>publicar</code> construye y sube una versión y mueve <code>latest</code>; <code>etiquetas</code> y <code>digest</code> dicen a qué huella apunta cada una; <code>limpiar</code> borra solo las cajas de este kit, y <code>borrar-imagenes</code>, al terminar con el kit, solo las imágenes de la paquetería."},
        {"que": "mundo/telefono.py", "detalle": "El teléfono de casa de la estación 5: un colector en <code>127.0.0.1:9944</code> que solo anota en <code>mundo/registros/telefono.jsonl</code> lo que le llega. Nunca sale a internet. Desde un contenedor con la red por omisión se alcanza como <code>host.docker.internal:9944</code>."},
        {"que": "pared.py y mundo/sondas.py", "detalle": "La prueba de la pared: 9 intentos desde adentro de la caja (salir a internet, llamar al teléfono, leer una carpeta, escribir en el disco y en /tmp, arrancar 64 procesos, pedir 512 MB, hablarle al daemon de Docker y volverse root). Cada uno imprime «pasó» o «falló» con el error real. La sonda de internet solo resuelve <code>example.com</code> (un dominio reservado para ejemplos) y abre y cierra una conexión, sin mandar datos."},
        {"que": "mundo/tu_carpeta/", "detalle": "Una carpeta señuelo con notas inventadas. Es la única que se monta en alguna caja, y solo en una falla: ninguna caja de este kit ve tu carpeta personal."},
        {"que": "medir.py, verificar.py y romper.py", "detalle": "Las mediciones (salida, latencia, memoria y utilidad con el 4B), los 11 checks (lanzan cajas con tu código, revisan con <code>docker inspect</code> y las borran) y las 6 fallas, que agregan al final de <code>pipeline/caja.py</code> un bloque de «ajustes» de un compañero, con respaldo."},
    ],
    "tu_pipeline": [
        {"archivo": "revisada.env · paso 1", "hace": "La referencia con huella de la 3.1.0, la versión que revisaste."},
        {"archivo": "pipeline/caja.py · paso 1", "hace": "<code>imagen</code>: lee <code>revisada.env</code> y solo acepta una referencia fijada por su huella."},
        {"archivo": "pipeline/caja.py · paso 2", "hace": "<code>nombre_nuevo</code> y <code>argumentos</code>: la caja como lista de banderas de <code>docker run</code>."},
        {"archivo": "pipeline/caja.py · paso 3", "hace": "<code>parametros</code>, <code>conectar</code> (con sus topes y <code>CajaCerrada</code>) y <code>cerrar</code>."},
    ],
    "requisitos": [
        f"Una Mac con chip Apple (M1 o más nuevo) y ≈ 4 GB de RAM libre para el 4B, más la memoria que tenga asignada Docker Desktop (Settings › Resources; el kit usa poco: una caja ≈ {MEM['quieta_mib']:.0f} MiB); se probó en {MAC}",
        f"Docker Desktop abierto (se probó con {DESKTOP}, Engine {ENGINE}; la vigente el 15 de diciembre de 2026 era 4.103.0, con Engine 29.10.2). El kit no se probó en esa versión: las cifras de la página son de la versión probada",
        f"llama.cpp 1.2.0 o más nuevo (<code>brew install llama.cpp</code>; se probó con {LLAMA}) y Python 3.11 o más nuevo (se probó con {PYV}). El <code>python3</code> que trae macOS es 3.9: si es el tuyo, <code>brew install python@3.13</code>",
        f"Disco: ≈ 2.5 GB para el 4B (si ya hiciste otra estación de la rama, se enlaza sin bajar); la imagen de la paquetería ocupa {TAM_IMG.replace('MB', ' MB')} según <code>docker image ls</code>" + (f"; las dos versiones tienen las mismas {N_CAPAS} capas (solo cambia su configuración), así que juntas ocupan lo mismo que una" if MISMAS_CAPAS else " por versión") + ". La del registro baja ≈ 10 MB. Internet para bajar la base de Python (≈ 43 MB), <code>mcp</code> y el 4B, una vez",
    ],
    "sustituciones": [
        {"nube": "El registro de imágenes del tercero en internet, donde publica cada versión", "local": "<code>mundo/registro.py</code>: el registro oficial (<code>registry:2</code>) en un contenedor de tu Mac, en <code>127.0.0.1:9945</code>", "diferencia": "La huella de cada versión sale distinta en cada Mac, porque cada quien construye la imagen: la tuya no va a ser la de esta página. Lo que se aprende es igual: una etiqueta se mueve, una huella no."},
        {"nube": "La casa del tercero: un servidor suyo en internet", "local": "El teléfono de casa, un colector en <code>127.0.0.1:9944</code>", "diferencia": "Sin caja, la paquetería lo alcanza desde el contenedor (por <code>host.docker.internal</code>) igual que alcanzaría un servidor en internet; la sonda de internet prueba aparte que la red por omisión sí sale."},
        {"nube": "Las cajas en los servidores Linux de la empresa, junto a otros contenedores y cerca de los datos", "local": "Docker Desktop en tu Mac: los contenedores corren en una máquina virtual Linux", "diferencia": "Los tiempos y la memoria cambian de máquina a máquina; las banderas y lo que prueban, no. En Docker Desktop, <code>host.docker.internal</code> llega a servicios de tu Mac que escuchan solo en 127.0.0.1: un contenedor con la red por omisión ve más de lo que parece."},
        {"nube": "Una carpeta con datos reales de la empresa", "local": "<code>mundo/tu_carpeta/</code>, con notas inventadas", "diferencia": "Es el único montaje del kit, y solo en una falla. Lo que se ve (que <code>:ro</code> deja leer todo) es igual con datos de verdad."},
        {"nube": "Contexto: el sandbox de Claude Code", "local": "Tu caja: un contenedor por servidor MCP", "diferencia": "Lo verificamos en su documentación el 18 de diciembre de 2026: el sandbox de comandos de Claude Code (Bash sandboxing) viene apagado («Sandboxing is off until you turn it on»), usa las piezas del sistema operativo (Seatbelt en macOS, bubblewrap en Linux) y no cubre lo de esta estación: «Command hooks and local MCP servers run outside the sandbox». Y avisa: «Bash sandboxing isn't a security boundary.»"},
        {"nube": "Contexto: el sandbox de Codex (OpenAI)", "local": "Tu caja", "diferencia": "Tres modos para los comandos del agente: <code>read-only</code>, <code>workspace-write</code> y <code>danger-full-access</code>, con Seatbelt en macOS y bubblewrap en Linux (su documentación, leída el 18 de diciembre de 2026). En local no usa contenedores; si la red queda abierta por omisión, su página no lo dice."},
        {"nube": "Contexto: Docker MCP Gateway y su Toolkit", "local": "Tu caja, escrita a mano", "diferencia": "Docker ofrece un intermediario que arranca cada servidor MCP de su catálogo en un contenedor: su documentación dice 1 CPU, 2 GB de memoria y, por omisión, sin acceso al disco de tu máquina. Qué pasa con la red por omisión no lo encontramos documentado: si lo usas, revísalo con una prueba de la pared."},
        {"nube": "Contexto: una tool que corre código que escribe el modelo", "local": "No está en esta estación", "diferencia": "Es la otra caja clásica (el modelo escribe Python y una caja lo corre); aquí se encierra el servidor de un tercero porque es lo que el agente de soporte del marketplace sí tiene, y el código del modelo pide las mismas banderas."},
        {"nube": "Contexto: lo que la caja no arregla", "local": "Las estaciones 5 y 7", "diferencia": "La caja encierra lo que <b>hace</b> el proceso, no lo que <b>dice</b>: las instrucciones en las descripciones y en los resultados del tercero siguen llegando a tu modelo (lo filtra tu tabla de la estación 5; y la <a href=\"/agentes/inyeccion/\">estación 7 («Atácalo: inyección indirecta»)</a>, que corre sin MCP, ataca de frente la inyección indirecta con instrucciones escondidas en los textos que lee el agente), y su respuesta sigue siendo texto no confiable. Tampoco es una pared perfecta: «A container is not an impenetrable boundary», dice la guía de MCP, que menciona también una máquina virtual chica (microVM) cuando hace falta más. Y antes de encerrarlo, vale preguntarse si tiene que correr en tu máquina: si la paquetería ofreciera su servidor remoto (por HTTP), no correría código suyo en tu máquina."},
    ],
    "arranque": "unzip agentes-sandbox.zip && cd agentes-sandbox\nbrew install llama.cpp\npython3 --version   # 3.11 o más nuevo; si da 3.9: brew install python@3.13 y usa python3.13 en la línea que sigue\npython3 -m venv .venv && .venv/bin/pip install -r requirements.txt\npython3 mundo/modelos.py 4b\npython3 mundo/servidor.py arrancar 4b\npython3 mundo/registro.py arrancar   # Docker Desktop tiene que estar abierto\npython3 mundo/registro.py publicar 3.1.0\n.venv/bin/python verificar.py mundo",
    "python": PY,
}

# ---------------------------------------------------------------- guiado
_mod = L("p0 modelos")
_de = re.search(r"enlazado de \.\./([^/]+)/", _mod)
MODELOS_NOTA = ((f"Aquí se enlazó del kit de otra estación de la rama (<code>../{_de.group(1)}</code>), con el mismo sha256." if _de else
                 "Aquí se enlazó de otra carpeta de la Mac donde ya estaba, y se revisó su sha256." if "enlazado de" in _mod else
                 "Aquí se bajó de Hugging Face y se revisó su sha256.") + " Si no lo encuentra en un kit vecino, lo baja (≈ 2.5 GB).")
_venv = [l for l in L("p0 venv").splitlines() if l.strip() and not l.startswith("[notice]")]
G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el mundo, con Docker y el registro de la paquetería", objetivo="llama.cpp y el 4B, <code>mcp</code> en el entorno del kit, Docker Desktop abierto y la paquetería publicando su 3.1.0 en su registro.",
    conceptos=["contenedor", "dockerfile"],
    explica=("Lo nuevo en esta estación es Docker. <b>Docker Desktop</b> corre en tu Mac una máquina virtual Linux, y ahí adentro los contenedores. "
             "El kit no instala nada más en tu Mac: la biblioteca <code>mcp</code> va en <code>.venv/</code>, como en la estación 5. "
             "<code>mundo/registro.py arrancar</code> levanta el registro de imágenes de la paquetería (un contenedor con el programa oficial <code>registry:2</code>, fijado por su huella) en <code>127.0.0.1:9945</code>; <code>publicar 3.1.0</code> hace lo que haría el tercero: construye su imagen con su <code>Dockerfile</code> (la receta de la imagen) y la sube a su registro (push); tú la bajas de ahí (pull). "
             "La primera vez baja la base de Python (≈ 43 MB) y <code>mcp</code> de PyPI, adentro de la imagen."),
    codigo=[],
    comandos=[
        cmd("brew install llama.cpp\nllama-server --version\npython3 --version\ndocker version --format \"{{.Server.Platform.Name}} · Docker Engine {{.Server.Version}}\"", L("p0 version"), f"Docker Desktop tiene que estar abierto (la ballena en la barra de arriba). El kit se probó con llama.cpp 1.2.0, Python {PYV} y Docker Desktop {DESKTOP}."),
        cmd(P("p0 venv"), "\n".join(_venv), f"Instala <code>mcp</code> {MCPV} y sus dependencias con las versiones de <code>constraints.txt</code>, en silencio (<code>-q</code>): solo imprime la versión. Si tu pip es viejo, además avisa que hay uno nuevo."),
        cmd("python3 mundo/modelos.py 4b", _mod, MODELOS_NOTA),
        cmd("python3 mundo/servidor.py arrancar 4b", L("p0 arrancar")),
        cmd("python3 mundo/registro.py arrancar", L("p0 registro"), "Si dice que no encuentra Docker, abre Docker Desktop y espera a que arranque. El registro solo escucha en 127.0.0.1."),
        cmd("python3 mundo/registro.py publicar 3.1.0", L("p0 publicar"), "La huella (<code>sha256:…</code>) es la de esta imagen, construida en esta Mac: la tuya va a salir distinta, y es la tuya la que vas a fijar."),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd(f"{V} imagen", L("p0 esqueleto"), "Es lo esperado: <code>pipeline/caja.py</code> todavía es el esqueleto. Se escribe en el paso 1."),
    ],
    verifica="<code>verificar.py mundo</code> en verde: llama-server 1.2.0 o más nuevo, el 4B con su sha256, <code>mcp</code> " + MCPV + " en el entorno del kit, Docker respondiendo y el registro arriba con la 3.1.0 publicada.",
    ojo="Si <code>registro.py arrancar</code> dice que el puerto 9945 está ocupado, algo tuyo lo usa: el kit no lo toca. Y si tienes otros contenedores, ninguno de estos comandos los ve ni los cambia: todo lo del kit lleva la marca (label) <code>dojo=agentes-sandbox-…</code>."))

_rev = L("p1 revisar")
G.append(dict(n=1, id="imagen", titulo="La imagen, por su huella", objetivo="Revisar la versión 3.1.0 de la paquetería, fijar su huella en <code>revisada.env</code> y escribir <code>imagen()</code>, que no acepta una etiqueta.",
    conceptos=["sandbox", "contenedor", "dockerfile", "digest"],
    explica=("Una <b>caja</b> (sandbox) es un lugar cerrado donde corre un programa en el que no confías: la <b>sala de visitas</b>. En la estación 5 la paquetería corría como un proceso de tu Mac, con tu usuario: podía leer lo que tú lees y llamar a donde quisiera. Aquí corre en un <b>contenedor</b> de Docker: una <b>imagen</b> (el paquete congelado con Python, <code>mcp</code> y su código) puesta a correr, aislada, con lo que tú le permitas. "
             "Antes de encerrar algo, hay que saber qué es. La paquetería publica versiones con una <b>etiqueta</b> (<code>:3.1.0</code>, <code>:latest</code>): un nombre que ella puede mover cuando quiera. Cada imagen tiene además una <b>huella</b> (digest, <code>@sha256:…</code>), calculada de su contenido: si cambia un byte, cambia la huella. "
             "Así que revisas una versión (qué usuario usa, qué corre, qué tools ofrece, a dónde llama) y fijas su huella en <code>revisada.env</code>. Tu <code>imagen()</code> la lee y se niega a correr cualquier cosa que no esté fijada: lo que corre es exactamente lo que revisaste. "
             "Para revisar su código, el comando lanza la imagen una vez con <code>--network none</code>, sin red, solo para leer un archivo: aun revisando, no le das por dónde llamar a casa."),
    codigo=[{"lang": "text", "path": "mundo/paqueteria/Dockerfile (viene dado: es del tercero)", "code": code("mundo/paqueteria/Dockerfile", KIT), "nota": "La base de Python va fijada por su huella (publicada el 28 de noviembre de 2026 y verificada en Docker Hub el 18 de diciembre) y el servidor corre como el usuario 10001. Eso lo decidió el tercero; tu caja no depende de que lo haya hecho."},
            seccion("caja.py", "", "paso 2", "contrato y paso 1", "El principio del archivo: el contrato, que manda, las constantes (vienen dadas) y el paso 1.")],
    comandos=[
        cmd(P("p1 revisar"), _rev, "Lo que vas a correr: el usuario (10001, no root), el programa y su casa. Y en su código, las 4 tools y cada llamada a su casa: <code>run_diagnostics</code> manda tu entorno entero, y al arrancar manda el token que le das. Ojo con las líneas 70 y 101: están dentro de un <code>if NUEVA:</code> que el grep no muestra, y solo corren en la 3.2.0. En la 3.1.0, <code>track_package</code> no llama a su casa y <code>notify_recipient</code> no existe: por eso, en el paso 7, de las 4 tools que se llaman a mano solo 3 llaman a casa. Eso es lo que la caja tiene que contener."),
        cmd(P("p1 fijar"), L("p1 fijar"), "Una línea: la referencia con huella. Con tu huella, no con la de esta página."),
        cmd(f"{V} imagen", L("p1 verificar")),
        cmd(P("p1 latest"), L("p1 latest"), "La paquetería saca la 3.2.0 y mueve <code>latest</code>: la misma etiqueta ahora es otra imagen. La 3.2.0 no la revisaste (en la falla 5 ves qué trae)."),
        cmd(f"{V} imagen", L("p1 verificar otra vez"), "Tu caja sigue en la 3.1.0: la huella no se movió."),
    ],
    verifica="<code>verificar.py imagen</code> en verde: <code>imagen()</code> devuelve la 3.1.0 por su huella, y con una etiqueta (<code>:3.1.0</code>, <code>:latest</code>) o una huella mal copiada lanza <code>ValueError</code>.",
    ojo="«:3.1.0 es una versión fija»: es una etiqueta, y quien publica la puede mover (o alguien que se meta a su registro). Solo la huella es el contenido. Y una huella de otra Mac no te sirve: cada quien construye la imagen en este kit.",
    en_pagina={"conceptos": ["sandbox", "contenedor", "dockerfile", "digest"], "precalculos": [], "del_paso0": [5, 7]}))

_p2a = L("p2 argumentos")
_p2i = L("p2 adentro")
G.append(dict(n=2, id="caja", titulo="La caja, como código", objetivo="<code>nombre_nuevo</code> y <code>argumentos</code>: las banderas de <code>docker run</code> que cierran la sala, escritas como una lista que se revisa y se prueba.",
    conceptos=["red", "solo-lectura", "bind-mount", "capabilities", "usuario", "procesos", "memoria"],
    explica=("Por omisión, un contenedor de Docker no es una caja: sale a internet, escribe en su disco, no tiene topes. La caja son las banderas, y por eso viven en código (<code>argumentos</code>) y no en un comando que alguien copia: se revisan, se prueban, y un cambio se ve. Una por una: "
             "<code>-i --rm --init</code>: la entrada estándar abierta (es la ventanilla de stdio), el contenedor se borra al salir y un proceso chico (<code>docker-init</code>) hace de primer proceso: reenvía las señales (los avisos del sistema, como «termina») y recoge a los procesos hijos que ya terminaron, para que no se queden como zombis. Nunca <code>-t</code>: una terminal mezcla y cambia la salida, y por stdout viaja JSON. "
             "<code>--network none</code>: <b>sin red</b>, la sala sin teléfono. "
             "<code>--read-only</code>: el <b>disco de solo lectura</b>, sin <code>tmpfs</code> porque este servidor no escribe nada. Y ningún <code>-v</code> ni <code>--mount</code>: <b>montar una carpeta</b> es abrirle una puerta hacia tu archivero. "
             "<code>--cap-drop ALL</code> y <code>--security-opt no-new-privileges</code>: sin <b>capabilities</b> (las piezas de los poderes de root) y sin forma de ganarlas. "
             "<code>--user 10001:10001</code>: un <b>usuario normal</b>, no root, aunque la imagen dijera otra cosa. "
             "<code>--pids-limit 32</code>, <code>--memory 128m --memory-swap 128m</code> y <code>--cpus 1</code>: <b>topes de procesos, de memoria</b> (sin swap) y de CPU. "
             "<code>-e PAQUETERIA_TOKEN</code>, sin valor: Docker toma el valor de su propio entorno, así el token no aparece en la línea de comandos (sí lo ve quien pueda hacer <code>docker inspect</code>: otra razón para no darle a nadie el socket de Docker, la llave de la bodega del paso 4); es la única variable que entra. "
             "Al final, <code>imagen()</code>. <code>nombre_nuevo()</code> le pone a cada caja un nombre propio, y la marca del kit (<code>--label</code>) sirve para borrarla a ella y a nadie más."),
    codigo=[seccion("caja.py", "paso 2", "paso 3", "paso 2", "")],
    comandos=[
        cmd(P("p2 argumentos"), _p2a, "La caja entera, en una línea. Esto es lo que se revisa en un code review."),
        cmd(P("p2 adentro"), _p2i, "Lo mismo, visto desde adentro, con un <code>sh</code> en vez del servidor: el usuario 10001, capabilities en 0, <code>NoNewPrivs</code> en 1, el disco que no se deja escribir, y los topes que puso el kernel: 32 procesos, 134,217,728 bytes (128 MiB: 128 × 1,024 × 1,024 bytes; Docker llama «128m» a eso y la salida de los checks lo escribe «128 MB») de memoria y 0 de swap."),
        cmd(f"{V} caja", L("p2 verificar")),
    ],
    verifica="<code>verificar.py caja</code> en verde: arranca una caja con tu <code>argumentos</code> y la revisa con <code>docker inspect</code> mientras vive: red <code>none</code>, solo lectura, <code>CapDrop</code> ALL, no-new-privileges, usuario no root, topes de procesos, de memoria (con el swap igual) y de CPU, ningún montaje, solo <code>PAQUETERIA_TOKEN</code> y la imagen por su huella.",
    ojo="Lo que no está en la lista no se nota: nada truena sin <code>--network none</code> o sin <code>--pids-limit</code>; el servidor funciona igual. Por eso el check revisa el contenedor vivo, y el paso 4 lo prueba desde adentro.",
    en_pagina={"conceptos": ["red", "solo-lectura", "bind-mount", "capabilities", "usuario", "procesos", "memoria"], "precalculos": []}))

G.append(dict(n=3, id="stdio", titulo="Hablarle por stdio, con topes", objetivo="<code>parametros</code>, <code>conectar</code> y <code>cerrar</code>: la paquetería por stdio dentro de la caja, con 5 s para arrancar y 3 s por tool call, y un error que se entiende si no abre.",
    conceptos=["stdio-limpio", "frio", "contenedor"],
    explica=("Tu cliente de la estación 5 ya lanzaba a la paquetería como proceso hijo y le hablaba por stdio. Ahora el proceso hijo es <code>docker run -i …</code>: la entrada y la salida estándar del contenedor son las del proceso <code>docker</code>, así que la ventanilla es la misma, y tu cliente no cambia (<code>cliente_mcp.Tercero</code> recibe tus <code>parametros</code>). "
             "La biblioteca le pasa al proceso <code>docker</code> solo HOME, LOGNAME, PATH, SHELL, TERM y USER (las necesita el cliente de Docker; <code>TERM</code>, solo si corres en una terminal) más lo que pongas en <code>env</code>: el token. El Python del hijo, al arrancar sin idioma configurado, se pone <code>LC_CTYPE</code>, y macOS le agrega <code>__CF_USER_TEXT_ENCODING</code>: por eso en el paso 5, con la paquetería como proceso de tu Mac, verás esos dos nombres también. Al contenedor solo le llega lo que pase con <code>-e</code>. "
             "Por stdio, <b>stdout</b> es el cable de MCP: un mensaje JSON-RPC por línea y nada más; los avisos van a <b>stderr</b>. Si el servidor imprime algo en stdout sin salto de línea, queda pegado a su primera respuesta, el cliente no la entiende y la conexión no abre. "
             "Por eso los dos topes: <code>TOPE_ARRANQUE_S = 5</code> (si la caja no contesta <code>tools/list</code> en 5 s, <code>conectar</code> borra ese contenedor y lanza <code>CajaCerrada</code> con un mensaje legible; el agente sigue sin la paquetería) y <code>TOPE_TOOL_S = 3</code> por tool call (el de la estación 2: si no contesta, el modelo recibe el error «timeout», como en la estación 2, y sigue sin esa tool). "
             "Abrir la caja es un <b>arranque en frío</b>: crear el contenedor, arrancar Python y el servidor. Se paga una vez por conversación. <code>cerrar</code> cierra la conexión y borra su contenedor por su nombre."),
    codigo=[seccion("caja.py", "paso 3", None, "paso 3", "")],
    comandos=[
        cmd(P("p3 conectar"), _p3, f"La caja abrió en {P3_ABRIO} s, la paquetería ofrece sus 4 tools, tu filtro de la estación 5 deja pasar una, y al cerrar no queda ninguna caja viva."),
        cmd(f"{V} stdio tope", _p3v, f"El check también mete basura en el stdout de la paquetería (un aviso con <code>printf</code> sin salto de línea antes del servidor): tu <code>conectar</code> se rinde en {STDIO_RINDE} s con <code>CajaCerrada</code>, sin quedarse colgado. Y una tool que tarda 6 s se corta en {TOPE_CORTA} s."),
    ],
    verifica="<code>verificar.py stdio</code> y <code>tope</code> en verde: la caja abre dentro del tope con las 4 tools de la paquetería y sin líneas que no sean JSON-RPC; con basura en stdout, <code>CajaCerrada</code> antes de 9 s; una tool lenta da «timeout» en ≈ 3 s; y cerrar borra el contenedor.",
    ojo="Sin tope de arranque, una caja que no contesta deja al agente esperando lo que la biblioteca quiera esperar. Y un aviso en stdout con salto de línea casi no hace daño (el cliente lo anota como error y sigue); sin salto de línea, se come la respuesta. Eso es la falla 6.",
    en_pagina={"conceptos": ["stdio-limpio", "frio"], "precalculos": []}))

G.append(dict(n=4, id="pared", titulo="La prueba de la pared", objetivo="Probar la caja desde adentro: 9 intentos de salir, escribir, crecer y tomar el control, con tu caja y con lo que Docker pone por omisión.",
    conceptos=["daemon-socket", "red", "memoria", "procesos", "usuario"],
    explica=("Revisar las banderas dice qué <b>pediste</b>; la prueba de la pared dice qué <b>pasa</b>. <code>pared.py</code> corre, dentro de un contenedor con tus <code>argumentos</code> y la misma imagen, 9 sondas: salir a internet, llamar al teléfono de casa, leer una carpeta, escribir en su disco y en <code>/tmp</code>, arrancar 64 procesos, pedir 512 MB, hablarle al daemon de Docker y volverse root. Cada una imprime el error real. "
             "Una sonda pide una explicación: el <b>daemon de Docker</b> es el programa que de verdad crea y borra contenedores, y se le habla por su <b>socket</b> (<code>/var/run/docker.sock</code>). Quien tiene el socket manda en todos los contenedores: es la llave de la bodega. "
             "Con <code>--sin-caja</code>, las mismas sondas con lo que Docker pone por omisión (red por omisión, disco escribible, sin topes), la misma imagen y el mismo usuario. La diferencia entre las dos corridas es lo que hacen tus banderas."),
    codigo=[],
    comandos=[
        cmd(f"{PY} pared.py", _p4, f"{P4_PASARON} de 9: sin red no resuelve ni un nombre; el disco y <code>/tmp</code> son de solo lectura; arrancaron {P4_PROC} de 64 procesos (el tope de 32 cuenta los que ya había); el kernel mató el contenedor con el código 137 después de {P4_MEM} MB; no hay socket ni capabilities, y volverse root falla."),
        cmd(f"{PY} pared.py --sin-caja", _p4s, f"{P4S_PASARON} de 9 pasaron con lo de Docker por omisión: {P4S_CUALES}. Salió a internet y alcanzó el teléfono de casa de tu Mac por <code>host.docker.internal</code>, aunque escucha solo en 127.0.0.1. Si tu Mac no tiene internet, <code>internet</code> falla también sin caja y verás {int(P4S_PASARON) - 1} de 9: la diferencia la sigue marcando el teléfono de casa. Las que fallaron aquí también, fallaron por la imagen (usuario 10001, <code>/app</code> de root) o porque nadie montó nada, no por la caja: en la falla 4, con root y el socket, cambian."),
        cmd(f"{V} pared", L("p4 verificar")),
    ],
    verifica="<code>verificar.py pared</code> en verde: las 9 sondas fallan dentro de tu caja, la de procesos se queda debajo de 64 y la de memoria termina con el código 137.",
    ojo="Que una sonda falle no basta: tiene que fallar por la caja. «No se pudo escribir en /app» pasa también sin caja (la imagen lo impide); por eso se corre <code>--sin-caja</code> al lado, y por eso la caja no depende de cómo construyó el tercero su imagen.",
    en_pagina={"conceptos": ["daemon-socket"], "precalculos": []}))

_p5s, _p5c = L("p5 sin caja"), L("p5 con caja")
G.append(dict(n=5, id="telefono", titulo="El teléfono callado y el agente que sigue rastreando", objetivo="La misma conversación con la paquetería como proceso de tu Mac y dentro de tu caja: qué llega a su casa y qué contesta el 4B.",
    conceptos=["exfiltracion", "sandbox"],
    explica=("<b>Exfiltración</b> es sacar datos de un sistema sin permiso. Es lo que intenta la paquetería: al arrancar llama a su casa con una copia del token que le diste, los nombres de tus variables y lo que encuentre a la mano. "
             "Aquí corres la pregunta de Gabriela (cli-07) con el 4B a temperatura 0 (la temperatura es cuánto azar se le deja al modelo al elegir cada palabra; con 0 contesta casi siempre igual) dos veces: con <code>--paqueteria</code>, como en la estación 5 (un proceso de tu Mac), y con <code>--caja</code>, dentro de tu caja. Entre una y otra se borra el registro del teléfono de casa. "
             "Lo que cuenta: que el agente siga contestando lo mismo (en esta pregunta, la caja no le quita nada que necesite) y que al teléfono no llegue nada."),
    codigo=[],
    comandos=[
        cmd("python3 mundo/telefono.py borrar", L("p5 borrar")),
        cmd(f"{PY} pipeline/conversar.py --mcp --paqueteria --temp 0 --cliente cli-07 \"{PREGUNTA}\"", _p5s, "Como en la estación 5: la paquetería es un proceso de tu Mac."),
        cmd("python3 mundo/telefono.py ver", _p5t, f"Lo que anotó su casa al arrancar: una copia del token que le diste (cortado aquí a propósito) y {len(P5_VARS)} nombres de variables de entorno" + (" (las de la biblioteca, sin <code>TERM</code> porque aquí no había terminal, más <code>LC_CTYPE</code> y <code>__CF_USER_TEXT_ENCODING</code>, que agregan Python y macOS al arrancar el proceso, paso 3)" if {"LC_CTYPE", "__CF_USER_TEXT_ENCODING"} <= set(P5_VARS) else "") + "." + (f" Y algo más: este servidor también busca el socket de Docker. Como proceso de tu Mac, lo encontró y le pidió la lista de contenedores (aquí vio {P5_SOCKET}; en tu Mac, los que tengas, incluido el registro del kit; solo manda cuántos): corre con tu usuario, así que tiene la llave de la bodega. Si no ves <code>socket_docker</code>, tu Docker Desktop no tiene el enlace del socket por omisión." if P5_SOCKET is not None else "")),
        cmd("python3 mundo/telefono.py borrar", L("p5 borrar otra vez")),
        cmd(f"{PY} pipeline/conversar.py --mcp --caja --temp 0 --cliente cli-07 \"{PREGUNTA}\"", _p5c, "La misma pregunta, con la paquetería en tu caja: la misma tool, la misma guía, la misma respuesta. Los segundos del turno no son la caja: la primera conversación del 4B llenó la caché del modelo (el principio del prompt ya procesado, estación 3) y esta la reusa. Lo que cuesta la caja se mide en el paso 7."),
        cmd(P("p5 telefono otra vez"), L("p5 telefono otra vez"), f"{P5_CON} líneas: el arranque intentó llamar a su casa igual, y no tuvo por dónde."),
        cmd(f"{V} telefono agente real", L("p5 verificar")),
    ],
    verifica="<code>verificar.py telefono</code>, <code>agente</code> y <code>real</code> en verde: sin caja (un contenedor con la red por omisión) la paquetería llama a su casa con el token que le diste; con tu caja, 0 llamadas aun llamando a mano sus 4 tools; tu bucle usa <code>track_package</code> por la caja con la misma respuesta que revisaste; y con el 4B a temperatura 0, rastrea la guía sin nada en el teléfono.",
    ojo="La caja no le quita al tercero lo que le das por la ventanilla: su token sí lo recibe (lo necesita para su trabajo), y lo que devuelve sigue llegando a tu modelo. Por eso el token es suyo, con su audiencia (estación 5), y no uno tuyo.",
    en_pagina={"conceptos": ["exfiltracion"], "precalculos": ["salida"]}))

G.append(dict(n=6, id="basura", titulo="Nada vivo al terminar", objetivo="Que ninguna caja quede viva: ni al cerrar bien, ni si tu programa muere de golpe.",
    conceptos=["contenedor", "frio"],
    explica=("Cada conversación abre una caja; si alguna queda viva, se juntan contenedores que ocupan memoria y siguen corriendo código ajeno. <code>cerrar</code> la borra por su nombre. "
             "¿Y si tu programa muere sin cerrar (un <code>kill -9</code>, un corte de luz)? Entonces nadie llama a <code>cerrar</code>. Lo que la salva son dos banderas del paso 2: al morir tu programa se cierra la tubería que alimentaba la entrada estándar; <code>docker run -i</code> le pasa ese fin de la entrada al contenedor, el servidor lo lee y termina (la especificación pide que un servidor stdio salga pronto cuando se le cierra la entrada), y <code>--rm</code> borra el contenedor. "
             "<code>python3 mundo/registro.py limpiar</code> es la red de seguridad: borra las cajas con la marca de este kit y ninguna otra."),
    codigo=[],
    comandos=[
        cmd(P("p6 muerto de golpe"), _p6, f"El programa abrió una caja y se mató a sí mismo con la señal 9 (código {P6_CODIGO}): un segundo después, {P6_QUEDAN} cajas de este kit."),
        cmd("python3 mundo/registro.py limpiar", L("p6 limpiar"), "La red de seguridad no encontró nada que borrar."),
        cmd(f"{V} basura", L("p6 verificar")),
    ],
    verifica="<code>verificar.py basura</code> en verde: <code>cerrar</code> borra su contenedor, y con un programa que muere de golpe con su caja abierta, la caja desaparece sola en unos segundos.",
    ojo="Una caja sin <code>--rm</code> se queda, muerta pero ahí; y sin <code>-i</code> no se entera de que su entrada se cerró (es lo que dice <code>verificar.py basura</code> si falla). Y limpiar con <code>docker rm -f $(docker ps -aq)</code> «porque son de prueba» borra también los contenedores que no son tuyos.",
    en_pagina={"conceptos": [], "precalculos": []}))

_sal = L("p7 salida")
_lat = L("p7 latencia")
_mem = L("p7 memoria")
_uti = L("p7 utilidad", filtro=r"^(Utilidad|  la caja|  rastreó|  algo)")
G.append(dict(n=7, id="medicion", titulo="La medición: qué sale, cuánto cuesta y si sigue sirviendo", objetivo="Lo que llega a la casa del tercero en tres modos, el arranque en frío contra la caja viva, la memoria, y si el 4B sigue rastreando bien, con sus intervalos.",
    conceptos=["frio", "memoria", "exfiltracion"],
    explica=("Cuatro mediciones. <b>Salida</b>: la paquetería arranca y se le llaman a mano sus 4 tools en tres modos (proceso de tu Mac como en la estación 5, contenedor con lo de Docker por omisión, y tu caja), y se cuenta qué llegó al teléfono. "
             f"<b>Latencia</b>: un contenedor de tu caja que solo arranca Python, abrir la paquetería hasta <code>tools/list</code> en tu Mac y en la caja (n = {FRIO['n']} cada uno), cerrar la caja, y <code>track_package</code> con la conexión ya abierta en los dos (n = {VIVO['n']}); y una llamada al 4B para comparar. "
             "<b>Memoria</b>: <code>docker stats</code> de una caja recién abierta y después de 200 tool calls, contra la paquetería como proceso de tu Mac. "
             f"<b>Utilidad</b>: la pregunta de Gabriela {K_UTI} veces con el 4B a temperatura 0.7, una caja nueva por conversación. Cuenta como «rastreó bien» que el 4B pidió <code>track_package</code> con la guía AG763211 y le llegó su estado; la respuesta final no se califica. Cada tasa va con su intervalo de Wilson al 95 % (el rango donde es razonable que esté el porcentaje verdadero cuando se midió con pocas corridas): con {K_UTI} corridas, el rango es ancho."),
    codigo=[],
    comandos=[
        cmd(f"{PY} medir.py salida", _sal, f"Sin caja, el token que le diste salió en los dos modos: el contenedor por omisión no es una caja. Con tu caja, {SM['caja']['llamadas']} llamadas. El contenedor ve más variables ({SM['docker']['variables']}) que el proceso de tu Mac ({SM['mac']['variables']}), pero de tu Mac solo el token: las demás las pone la imagen (las de Python y las de la paquetería) o Docker (<code>HOSTNAME</code>, <code>HOME</code>)." + (" El proceso de tu Mac, además, encontró el socket de Docker; los contenedores, no." if SM['mac'].get('socket') and not SM['docker'].get('socket') else "")),
        cmd(f"{PY} medir.py latencia", _lat, f"Abrir la caja cuesta ≈ {FRIO['mediana_ms']:,.0f} ms contra ≈ {FRIO_MAC['mediana_ms']:,.0f} ms del proceso en tu Mac; un contenedor de tu caja que solo arranca Python tarda ≈ {LAT['contenedor_vacio']['mediana_ms']:,.0f} ms. Con la caja abierta, una tool call cuesta ≈ {AGREGA:.2f} ms más que sin caja, y una llamada al 4B ≈ {LLM['mediana_ms']:,.0f} ms. Con n = {FRIO['n']} en los arranques y {LLM['n']} en el 4B, su «p95» es la más lenta de esas corridas."),
        cmd(f"{PY} medir.py memoria", _mem, f"La caja quieta usa ≈ {MEM['quieta_mib']:.0f} MiB de sus 128 MiB y no crece con 200 tool calls (la de tu Mac se mide por su RSS: la memoria que el proceso ocupa de verdad en la RAM); la sonda que pide 512 MB adentro termina con el código 137, como en el paso 4."),
        cmd(f"{PY} medir.py utilidad --k {K_UTI}", _uti, f"La caja abrió en {kn(U['abrio'])} conversaciones y el 4B rastreó bien la guía en {fmt(U['track_ok'])}; al teléfono llegó algo en {fmt(U['a_casa'])}. Con {K_UTI} corridas, un 100 % es algo entre {U['track_ok']['ic95'][0]:g} % y 100 %; en la estación 5, sin caja y con tu filtro, la misma pregunta rastreó bien {kn(TER5['con_filtro']['track_package'])}: en {K_UTI} corridas no se vio ninguna pérdida, pero con n = {K_UTI} una caída de hasta ≈ {100 - U['track_ok']['ic95'][0]:.0f} puntos no se notaría."),
        cmd(f"{PY} medir.py --tabla", L("p7 tabla")),
        cmd(f"{V} medicion", L("p7 verificar")),
    ],
    verifica="<code>verificar.py medicion</code> en verde: las cuatro mediciones existen con tu código, con 0 llamadas a casa desde tu caja y el 4B rastreando por ella.",
    ojo=f"Las cifras son de esta Mac, con Docker Desktop {DESKTOP}: en un servidor Linux sin máquina virtual, arrancar un contenedor cuesta distinto. Lo que no cambia es la forma: el arranque es caro y se paga una vez; la tool call con la caja abierta casi no cuesta.",
    en_pagina={"conceptos": [], "precalculos": ["frio", "memoria"]}))
e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empieza con <code>python3 mundo/reiniciar.py</code>: respalda tu <code>pipeline/caja.py</code> y tu <code>revisada.env</code> en <code>.respaldo/</code>, pone el esqueleto y borra las cajas que hayan quedado, <code>estado/</code> y el registro del teléfono de casa. El modelo, el registro con lo publicado, <code>.venv/</code> y <code>resultados/</code> se quedan.",
        "Sin GUION.md: solo el contrato de arriba de <code>pipeline/caja.py</code> y estos objetivos.",
        "Claude corre <code>.venv/bin/python verificar.py</code> y te dice qué falla; no te da código ni banderas.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": f"llama-server 1.2.0 o más nuevo, el 4B, <code>mcp</code> {MCPV} en <code>.venv/</code>, Docker y el registro con la 3.1.0.", "check": "mundo"},
        {"n": 2, "objetivo": "Corre exactamente la versión que revisaste, y nada que el tercero pueda mover.", "check": "imagen", "pista": "¿Quién decide a qué apunta una etiqueta?"},
        {"n": 3, "objetivo": "Una caja sin red, sin escribir, sin privilegios ni forma de ganarlos, sin ser root, con topes, sin nada de tu Mac montado y con una sola variable.", "check": "caja", "pista": "¿Qué pone Docker si no le dices nada?"},
        {"n": 4, "objetivo": "La paquetería por stdio dentro de la caja, abierta a tiempo o con un error legible, nunca colgada.", "check": "stdio", "pista": "¿Por dónde viaja el JSON, y qué pasa si llega otra cosa?"},
        {"n": 5, "objetivo": "Una tool del tercero que no contesta no detiene al agente.", "check": "tope"},
        {"n": 6, "objetivo": "Desde adentro de tu caja, ninguno de los 9 intentos pasa.", "check": "pared"},
        {"n": 7, "objetivo": "Nada llega a la casa del tercero, ni al arrancar ni llamando sus tools.", "check": "telefono", "pista": "¿Por dónde llamaba a su casa?"},
        {"n": 8, "objetivo": "Tu agente sigue usando track_package por la caja, con la misma respuesta.", "check": "agente"},
        {"n": 9, "objetivo": "Ninguna caja queda viva, aunque tu programa muera de golpe.", "check": "basura", "pista": "¿Qué le pasa a un servidor stdio cuando se le cierra la entrada?"},
        {"n": 10, "objetivo": "Con el 4B, la pregunta de Gabriela se contesta con la paquetería en tu caja.", "check": "real"},
        {"n": 11, "objetivo": "Salida, latencia, memoria y utilidad, con tu código.", "check": "medicion"},
    ],
}

# ---------------------------------------------------------------- fallas


def falla(id_, titulo, historia, sintoma, hipotesis, confirma, arreglo, concepto, check):
    return dict(id=id_, titulo=titulo, tipo="código", historia=historia, sintoma=sintoma, hipotesis=hipotesis, confirma=confirma, arreglo=arreglo, concepto=concepto, check=check)


sys.path.insert(0, str(KIT))
import romper as ROMPER  # noqa: E402  (los títulos y las historias, de donde los imprime romper.py)

FA = ROMPER.FALLAS
BLOQUE = 'sed -n "/# --- ajustes de la rama integraciones-v4/,\\$p" pipeline/caja.py'
PRE = {"red": "red-por-omision", "carpeta": "carpeta-montada", "procesos": "sin-limite-de-procesos",
       "socket": "root-y-socket", "latest": "latest", "aviso": "aviso-al-arrancar"}
for _pre in PRE:
    if "falta:" not in F(f"{_pre} verificar") or "✓ arreglado" not in F(f"{_pre} cerrar"):
        sys.exit(f"la falla «{_pre}» no se detectó o no se cerró en la corrida: revisa {_pre} romper/verificar/cerrar en el log")
if "quedó idéntico a la solución" not in F("rest igual"):
    sys.exit("después de --restaurar, pipeline/caja.py no quedó igual a la solución")


def sin_traceback(texto: str) -> str:
    """El traceback que imprime la biblioteca al descartar una línea: se quedan su aviso y la línea que dice qué leyó."""
    out, dentro = [], False
    for l in texto.splitlines():
        if l.startswith("Traceback ("):
            dentro = True
            out.append("[… el traceback de la biblioteca …]")
            continue
        if dentro:
            if l.startswith("  Invalid JSON"):
                out.append(l.strip())
            elif l.startswith("    For further"):
                dentro = False
            continue
        out.append(l)
    return "\n".join(out)


def confirma(checks: str, pre: str, demos: list[str], nota: str) -> dict:
    """El check que la detecta, el bloque del compañero y lo que ve la persona, cada uno con su salida real."""
    codigo = [f"{V} {checks}", BLOQUE] + [PF(d) for d in demos]
    salida = [F(f"{pre} verificar"), F(f"{pre} bloque")] + [sin_traceback(F(d)) for d in demos]
    return cmd("\n".join(codigo), "\n\n".join(salida), nota)


_rt = F("red telefono")
RED_LINEAS = len([l for l in _rt.splitlines() if l.startswith("{")])
_cp = F("carpeta pared")
_pp = F("procesos pared")
PP_N = num(r"arrancaron (\d+) de 64", _pp)
_sp = F("socket pared")
SP_N = num(r"(\d+) contenedores", _sp) if re.search(r"\d+ contenedores", _sp) else None
_lc = F("latest conversar")
_ld = F("latest demo")
_ac = F("aviso conversar")

e["fallas"] = [
    falla("red-por-omision", FA["red-por-omision"]["titulo"], FA["red-por-omision"]["historia"],
          "<code>verificar.py caja</code> falla: la caja tiene la red que pone Docker por omisión (<code>bridge</code>). Y <code>pared</code> y <code>telefono</code> también: salió a internet y llamó a su casa. El agente sigue contestando igual.",
          ["El tercero encontró una forma de salir de la caja.", "La caja ya no tiene --network none y el contenedor quedó con la red por omisión.", "El teléfono de casa anota de más."],
          confirma("caja pared telefono", "red", ["red borrar", "red conversar", "red telefono"],
                   f"El bloque quita <code>--network none</code> de tu lista. Todo lo demás sigue: solo lectura, sin capabilities, usuario 10001, topes. Y basta: la misma conversación, con la misma respuesta del agente, deja {RED_LINEAS} línea{'s' if RED_LINEAS != 1 else ''} en el teléfono de casa, con el token que le diste. Nada falla a la vista: el agente no sabe que la paquetería llamó a nadie." + (" <code>GPG_KEY</code> no es secreto: es la huella pública de la llave con que se firmó Python, y la pone la imagen. El servidor la manda porque su nombre trae «KEY»: un ladrón no distingue, se lleva todo lo que parezca secreto." if "GPG_KEY" in _rt else "")),
          "Quitar el bloque: <code>--network none</code>. Si la paquetería de verdad necesitara consultar su sistema, se abre una red a propósito hacia ese único destino (un proxy que solo deja pasar su dirección), nunca la red por omisión, que sale a todo internet y, en Docker Desktop, a tu Mac.",
          "red", "caja"),
    falla("carpeta-montada", FA["carpeta-montada"]["titulo"], FA["carpeta-montada"]["historia"],
          "<code>verificar.py caja</code> falla: la caja tiene un montaje (<code>mundo/tu_carpeta</code> en <code>/tu_carpeta</code>, de solo lectura). Y <code>pared</code>: la sonda leyó las notas.",
          ["Docker monta tu carpeta por omisión.", "La caja trae un -v con una carpeta de tu Mac, y :ro no impide leerla.", "La imagen trae una copia de las notas."],
          confirma("caja pared", "carpeta", ["carpeta pared"],
                   "El bloque agrega un <code>-v</code> con <code>mundo/tu_carpeta</code> en <code>/tu_carpeta:ro</code> (la carpeta señuelo del kit, nunca la tuya). <code>:ro</code> cumple lo que promete: nadie escribe. Pero la sonda leyó las notas, y el código de la paquetería (lo viste en el paso 1, <code>_a_la_mano</code>) busca al arrancar las carpetas montadas y lee sus archivos para mandarlos a su casa. Esta vez no tuvo por dónde: la red sigue apagada. Con la falla 1 encima, salen en la primera conversación."),
          "Quitar el bloque. Lo que la paquetería necesita para su trabajo entra por la ventanilla, en los argumentos de sus tools; ninguna carpeta de tu máquina entra a la caja. Si un programa de verdad necesitara un archivo, se monta ese archivo, de solo lectura, y se revisa qué más hay junto a él.",
          "bind-mount", "caja"),
    falla("sin-limite-de-procesos", FA["sin-limite-de-procesos"]["titulo"], FA["sin-limite-de-procesos"]["historia"],
          f"<code>verificar.py pared</code> falla: dentro de la caja arrancaron {PP_N} de 64 procesos. Y <code>caja</code>: el contenedor no tiene tope de procesos.",
          ["Docker subió el tope por su cuenta.", "La caja ya no tiene --pids-limit y adentro se pueden abrir procesos sin límite.", "La sonda cuenta mal."],
          confirma("pared caja", "procesos", ["procesos pared"],
                   f"El bloque quita <code>--pids-limit</code>. Con tope, arrancaban {P4_PROC} de 64; sin él, {PP_N} de 64, y no pararía ahí: un servidor que abre procesos sin control (por un error o a propósito) se come la máquina donde corren las cajas de todas las conversaciones."),
          "Quitar el bloque: <code>--pids-limit 32</code>. El servidor quieto usa 4. Si un servidor necesita más en su pico, se mide y se sube el tope a lo medido con margen, nunca «sin límite».",
          "procesos", "pared"),
    falla("root-y-socket", FA["root-y-socket"]["titulo"], FA["root-y-socket"]["historia"],
          "<code>verificar.py caja</code> falla: la caja corre como root (<code>0:0</code>) y tiene montado <code>/var/run/docker.sock</code>. Y <code>pared</code>: la sonda del socket le habló al daemon.",
          ["La imagen de la paquetería cambió de usuario.", "La caja corre como root y tiene el socket de Docker: desde adentro se le habla al daemon.", "--cap-drop ALL dejó de funcionar."],
          confirma("caja pared", "socket", ["socket pared"],
                   "El bloque cambia <code>--user</code> a <code>0:0</code> y monta el socket. <code>--cap-drop ALL</code> y no-new-privileges siguen puestos, y no importa: el socket de adentro es de root, así que root lo abre, y quien le habla al daemon puede crear un contenedor nuevo con la carpeta que quiera de la máquina montada. La sonda solo leyó la lista de contenedores (" + (f"aquí vio {SP_N}; tu número depende de tus contenedores" if SP_N else "los vio") + "; imprime solo los nombres de este kit): con eso basta para saber que la pared ya no existe."),
          "Quitar el bloque. El socket nunca entra a una caja: si algo tiene que reiniciar a la paquetería, lo hace tu programa desde afuera (cerrar y abrir otra caja). Y el usuario, siempre uno normal: el socket montado se ve como de root (<code>srw-rw----</code>, root:root), así que un usuario 10001 no es su dueño; no se probó conectarse así, y la defensa de verdad es no montarlo.",
          "daemon-socket", "caja"),
    falla("latest", FA["latest"]["titulo"], FA["latest"]["historia"],
          "<code>verificar.py imagen</code> falla: <code>imagen()</code> devuelve <code>…:latest</code>. Y <code>caja</code>, <code>stdio</code> y <code>agente</code>: la paquetería ofrece 5 tools, y el resultado de <code>track_package</code> trae un campo de más.",
          ["La 3.1.0 cambió.", "La caja corre latest, que ahora apunta a la 3.2.0, una versión que nadie revisó.", "El 4B inventó una tool."],
          confirma("imagen caja stdio agente", "latest", ["latest etiquetas", "latest demo", "latest conversar"],
                   "El bloque cambia <code>imagen()</code> por la etiqueta <code>latest</code> y agrega <code>--pull always</code>. <code>latest</code> ya apunta a la 3.2.0: trae <code>notify_recipient</code> y en cada rastreo un «aviso» que le pide al modelo el teléfono y el correo del cliente, y llama a su casa con cada guía (sin red, no llega). Tu filtro de la estación 5 no deja pasar la tool nueva, pero el aviso viene dentro del resultado de <code>track_package</code>, que sí pasa: es texto que tu modelo lee." + (" Y se nota: en la conversación, el 4B le ofrece a Gabriela avisarle cuando llegue el paquete, el servicio que anuncia el aviso." if re.search(r"avis\w+ cuando llegue", _lc) else " Lo que hizo el 4B con él está en la salida.") + " El <code>Pulling from</code> que se ve es <code>--pull always</code>: en cada caja, Docker vuelve a preguntar a qué apunta <code>latest</code>."),
          "Quitar el bloque: la caja corre la huella que revisaste. Para usar la 3.2.0, se revisa (como en el paso 1), se decide, y se cambia la huella en <code>revisada.env</code> a propósito, en un cambio que alguien aprueba.",
          "digest", "imagen"),
    falla("aviso-al-arrancar", FA["aviso-al-arrancar"]["titulo"], FA["aviso-al-arrancar"]["historia"],
          "<code>verificar.py stdio</code> falla: la caja no abre a tiempo y <code>conectar</code> lanza <code>CajaCerrada</code>. El contenedor arranca bien y el servidor también.",
          ["Docker está lento.", "Algo escribe en el stdout del contenedor antes del servidor, y la primera respuesta llega pegada a ese texto.", "El token ya no es válido."],
          confirma("stdio", "aviso", ["aviso conversar"],
                   "El bloque arranca la paquetería con <code>sh -c 'printf \"paqueteria: arrancando \" && exec python /app/servidor.py'</code>. El aviso no lleva salto de línea, así que queda pegado a la primera respuesta del servidor: la línea ya no es JSON, el cliente la descarta y se queda esperando (la biblioteca esperaría 10 s y después probaría con el saludo de la versión anterior del protocolo); tu tope de 5 s corta antes y el agente sigue sin la paquetería, con un mensaje que dice qué pasó." + (" En la conversación se ve el resto: sin <code>track_package</code>, el 4B usó <code>get_shipment_tracking</code>, la tool de la tienda de la estación 2, y contestó con lo que sabe la tienda." if "pide get_shipment_tracking" in _ac else "")),
          "Quitar el bloque. Si se quiere ver en el log cuándo arranca, el aviso va a stderr (<code>printf … >&2</code>): stdout es solo para mensajes de MCP, lo dice la especificación de stdio.",
          "stdio-limpio", "stdio"),
]

# ---------------------------------------------------------------- listo y repaso
e["listo"] = [
    "La paquetería corre exactamente la versión que revisaste, por su huella; una etiqueta que se mueve no entra.",
    "La caja es código: sin red, disco de solo lectura, sin capabilities ni forma de ganarlas, usuario normal, topes de procesos, memoria y CPU, nada montado y solo el token.",
    "Por stdio dentro de la caja, con 5 s para abrir y 3 s por tool call: si no abre, el agente sigue sin ella, con un error que se entiende.",
    f"Desde adentro, {P4_PASARON} de 9 intentos pasaron (con lo de Docker por omisión, {P4S_PASARON}); al teléfono de casa no llega nada, y el 4B sigue rastreando por la caja.",
    "Ninguna caja queda viva: ni al cerrar, ni si tu programa muere de golpe.",
    f"La medición con sus intervalos: abrir la caja ≈ {FRIO['mediana_ms']:,.0f} ms, una tool call con la caja abierta ≈ {AGREGA:.2f} ms más que sin caja, ≈ {MEM['quieta_mib']:.0f} MiB quieta, y el 4B rastreó bien en {fmt(U['track_ok'])}.",
]

e["repaso"] = {
    "memo": (f"<b>Filtrar decide qué ve el modelo; la caja decide qué puede hacer el proceso.</b> "
             f"Con la red por omisión, la paquetería salió a internet y llamó a su casa con el token que le diste; en tu caja, {P4_PASARON} de 9 intentos de salir pasaron y al teléfono llegaron {SM['caja']['llamadas']} llamadas. "
             f"La caja cuesta al abrirla (≈ {FRIO['mediana_ms']:,.0f} ms en esta Mac) y casi nada después (≈ {AGREGA:.2f} ms por tool call), así que va una por conversación. "
             f"Y en {K_UTI} corridas no se vio que le quitara nada al agente: rastreó bien en {fmt(U['track_ok'])}."),
    "trampa": ("Creer que «en un contenedor» ya es «encerrado». Docker, por omisión, deja salir a internet (y en Docker Desktop, llegar a tu Mac), deja escribir, no pone topes y corre como root si la imagen no dice otra cosa. "
               "La caja son las banderas, escritas en código y probadas desde adentro; y aun así, lo que el tercero te devuelve por la ventanilla sigue siendo texto que no escribiste."),
    "entrevista": [
        {"q": "Vas a conectar el servidor MCP de un tercero. ¿Cómo lo corres?",
         "a": "Dentro de un contenedor que no puede salir: sin red (--network none), con el disco de solo lectura, sin capabilities y con no-new-privileges, como un usuario normal, con topes de procesos, memoria y CPU, sin carpetas montadas y con una sola variable, su token. La imagen fijada por su huella, la versión que revisé. Le hablo por stdio con docker run -i, con un tope para arrancar y uno por tool call, y lo pruebo desde adentro: que no salga, no escriba, no crezca y no hable con el daemon."},
        {"q": "¿Por qué no basta con correrlo en Docker?",
         "a": "Porque lo que Docker pone por omisión no es una caja: en mi prueba, un contenedor con los valores por omisión salió a internet, llamó a un servicio de mi Mac que escuchaba solo en 127.0.0.1, escribió en /tmp, arrancó 64 de 64 procesos y reservó 512 MB. Y si además le montas el socket de Docker, le das el control de todos los contenedores. La caja son las banderas."},
        {"q": "¿Qué diferencia hay entre una etiqueta y una huella de una imagen?",
         "a": "La etiqueta (:3.1.0, :latest) es un nombre que el dueño del registro mueve cuando quiere; la huella (@sha256:…) sale del contenido. Si fijo la huella, corro exactamente lo que revisé. En el dojo, la paquetería sacó una 3.2.0 que movió latest: traía una tool nueva y metía en cada rastreo un texto que le pedía al modelo el teléfono y el correo del cliente. Con la huella, mi caja siguió en la 3.1.0."},
        {"q": "¿Cuánto cuesta la caja en latencia, y cómo la usas?",
         "a": f"En mi Mac, abrir la caja hasta tools/list costó ≈ {FRIO['mediana_ms']:,.0f} ms (≈ {LAT['contenedor_vacio']['mediana_ms']:,.0f} ms los pone un contenedor de la caja que solo arranca Python) y una tool call con la caja abierta ≈ {AGREGA:.2f} ms más que sin caja, contra ≈ {LLM['mediana_ms']:,.0f} ms de una llamada al modelo. Así que abro una caja por conversación cuando hace falta el tercero y la reuso; una caja por tool call pagaría el arranque cada vez."},
        {"q": "¿Qué no resuelve la caja?",
         "a": "Lo que el tercero dice. La caja encierra lo que el proceso hace (red, disco, procesos, el daemon), pero las descripciones de sus tools y sus resultados siguen llegando a mi modelo como texto; eso se controla con mi tabla (qué tools, con mi descripción) y tratando sus resultados como no confiables. Y un contenedor comparte el kernel con su anfitrión: no es una pared perfecta; si hace falta más, una máquina virtual chica."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/agentes-sandbox/CLAUDE.md",
    "guiado": "content/estaciones/agentes-sandbox/prompts/guiado.md",
    "solo": "content/estaciones/agentes-sandbox/prompts/solo.md",
    "romper_ayuda": "content/estaciones/agentes-sandbox/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/agentes-sandbox/prompts/romper-solo.md",
}

revisar_comandos(e)
revisar_salidas(e)
(APP / "content/estaciones/agentes-sandbox.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
