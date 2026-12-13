"""Arma content/estaciones/gpu-casa-red.json con las salidas reales de probar.sh y probar-fallas.sh.

    GGUF_DIR=/ruta/modelos bash probar.sh /ruta/a8 && bash probar-fallas.sh /ruta/a8   # deja /ruta/a8.log y /ruta/a8-fallas.log
    python3 contenido.py /ruta/a8                                                     # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num() o de los
archivos que dejó el ensayo. Lo que solo pasa en la laptop (casa.sh por SSH, red.ps1 y arranque.ps1 en Windows, el corte
de luz) va con «donde: propia» y su salida sale de corridas/laptop.log, o queda null hasta que el dueño corra la hoja de la
fase A8 (docs/plan-dojo-gpu-casa-y-borde.md). Lo que sale de una muestra se dice muestra.
"""
import ast
import getpass
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "gpu-casa-red"
APP = SOL.parent.parent
RUTA = str(CARPETA)
FALLAS_IDS = "motor-en-la-red|regla-cualquier-red|tarea-al-arrancar|maestra-viaja|raya-despues|arranque-de-otro-dia"


def limpia(t: str) -> str:
    """Las rutas, el usuario, la IP y el nombre de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    t = re.sub(r"(\| \d{4}-\d\d-\d\dT[\d:]+-\d\d:\d\d \| )(?!OMEN-LAB)[A-Za-z]\S*", r"\1tu-mac", t)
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
    """Una sección del log que a su vez trae «### …» adentro (un archivo de la laptop): hasta la siguiente de probar.sh."""
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### (?:p\d|pc |final|antes|despues|" + FALLAS_IDS + r")|\Z)", log, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    return m.group(1).strip("\n")


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def PY(nombre: str) -> str:
    """Un precálculo de probar.sh (py "nombre" <<'EOF2' … EOF2), como se corre a mano."""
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
    m = re.search(r"^### " + re.escape(seccion) + r"\n(.*?)(?=^### [mw]\d|\Z)", LAPTOP, re.S | re.M)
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


def p95(xs: list[float]) -> float:
    xs = sorted(xs)
    k = (len(xs) - 1) * 0.95
    i = int(k)
    return round(xs[i] + (xs[min(i + 1, len(xs) - 1)] - xs[i]) * (k - i), 1)


V = "python3 verificar.py"
PS = "powershell -ExecutionPolicy Bypass -File C:\\dojo-casa\\"
CASO = {k: v.split("#")[0].strip() for k, v in (l.split("=", 1) for l in (KIT / "caso.env").read_text().splitlines() if l and not l.startswith("#") and "=" in l)}
assert (CASO["PUERTAS"], CASO["AULA_RPM"], CASO["TTFT_P95_MS"], CASO["SOBRECOSTO_MS"], CASO["ARRANQUE_MAX_MIN"], CASO["ARRANQUE_MINIMO"]) == \
    ("2222:red,4000:red,9400:red,8000:laptop,5432:cerrado", "120", "3000", "300", "5", "con-boton"), CASO

# ---------------------------------------------------------------- las cifras, de los logs y del ensayo
PYV = L("p0 python")
MAC_CHIP = PYV.splitlines()[-1].strip()
PLAN = L("p2 plan")
ENS = L("p2 ensayo")
CAP = (CARPETA / "corridas" / "mac-ensayo" / "captura.txt").read_text()
GW_LISTO = num(r"gateway_listo_s=(\d+)", CAP)
CARGA_ENS = json.loads((CARPETA / "corridas" / "mac-ensayo" / "carga.json").read_text())
T_ENS = {t["nombre"]: t for t in CARGA_ENS["tandas"]}
ENS_D95 = p95([m["ttft_ms"] for m in T_ENS["directo"]["medidas"] if m["ok"]])
ENS_R95 = p95([m["ttft_ms"] for m in T_ENS["red"]["medidas"] if m["ok"]])
ENS_F95 = p95([m["ttft_ms"] for m in T_ENS["fila"]["medidas"] if m["ok"]])
ENS_N = {n: f"{sum(m['ok'] for m in t['medidas'])}/{len(t['medidas'])}" for n, t in T_ENS.items()}
ENS_SOBRE = round(ENS_R95 - ENS_D95, 1)
APAGON_ENS = (CARPETA / "corridas" / "mac-ensayo" / "apagon-mac.txt").read_text()
ENS_CEROS = num(r"muestras_en_cero=(\d+)", APAGON_ENS)
assert "vio_caida=si" in APAGON_ENS
SONDA_ENS = json.loads((CARPETA / "corridas" / "mac-ensayo" / "sonda.json").read_text())
PUERTAS = L("p4 puertas")
INFORME = L("p7 informe")
M_D95 = num(r"directo\s+8 a la vez · \d+ preguntas, 0 con error · TTFT p95 ([\d.]+) ms", INFORME)
M_R95 = num(r"red\s+8 a la vez · \d+ preguntas, 0 con error · TTFT p95 ([\d.]+) ms", INFORME)
M_F95 = num(r"fila\s+16 a la vez · \d+ preguntas, 0 con error · TTFT p95 ([\d.]+) ms", INFORME)
M_SOBRE = f"{float(M_R95) - float(M_D95):.1f}"
ARR = L("p6 arranque")
M_TOTAL = num(r"total ([\d.]+) s", ARR)
M_NIVEL = num(r"total [\d.]+ s · (\S+)", ARR)
RPM = L("pc rpm")
POR_MIN = num(r"= (\d+) preguntas por minuto", RPM)
assert "LISTA" in INFORME and M_NIVEL == "con-boton", (INFORME, M_NIVEL)

e = {
    "id": "red", "patron": "llm", "rama": "gpu-casa", "etapa": "orquestacion", "num": 8,
    "titulo": "Tu GPU para toda la casa", "nav": "Tu GPU para la casa",
    "pregunta": "¿Puede cualquier equipo de tu casa usar la GPU de la laptop, con su llave, sin que nada quede expuesto a internet, y que todo vuelva "
                "solo después de un corte de luz? Del túnel de SSH a la red local (mirrored o reenvío de puertos), la regla del firewall solo para la "
                "red privada, el gateway con sus llaves, Prometheus mirando desde tu Mac, y el arranque sin nadie.",
    "version": "2026-12-12",
}

e["mapa"] = {
    "resumen": "Hasta la estación 7, tu Mac usaba la GPU de la laptop por un <b>túnel de SSH</b>: solo tu Mac, y solo con el túnel abierto. Aquí la laptop pasa a ser <b>el servidor de la casa</b>. "
               "Cualquier equipo de tu red le pregunta al modelo con su <b>llave</b>, a través de un <b>gateway</b> (LiteLLM, el mismo de IA Privada 4). El motor de la estación 7 sigue escondido en <code>127.0.0.1</code>, y tu Mac vigila todo con <b>Prometheus</b> (el de IA Privada 7). "
               "Lo nuevo son cuatro cosas: <b>pasar del túnel a la red local</b> (en Windows 11, WSL en modo <i>mirrored</i> y una regla del firewall de Hyper-V; en Windows 10, reenvío de puertos), <b>la regla del firewall solo para la red privada</b> (en el Wi-Fi de un café, las puertas se cierran solas), <b>las llaves</b> (la maestra nunca sale de la laptop) y <b>el arranque después de un corte de luz</b> (el BIOS si se puede; si no, el botón; y después, Windows, Ubuntu, Docker y el motor, sin nadie). "
               "Nada queda expuesto a internet. Con un <b>criterio escrito antes de medir</b> se decide si la casa está lista. Primero todo en tu Mac: tu código contra <b>muestras</b> (con la forma exacta de lo real, inventadas a propósito) y un <b>ensayo de verdad</b> con la casa entera en Docker Desktop. Al final, la laptop. Cada término se explica en el paso donde se usa.",
    "entra": [
        "las decisiones de las estaciones 6 y 7 (<code>informe.json</code> y <code>estable.json</code>): qué motor, con cuántas personas a la vez",
        "la laptop como quedó en las estaciones 2 a 7 (<code>ssh laptop-dojo</code> desde tu Mac, Docker con la GPU, las imágenes y el GGUF ya bajados)",
        "acceso de administrador en Windows de la laptop, unos minutos (la regla del firewall y la tarea programada), y tu contraseña de Windows para Autologon (la escribes tú, ahí)",
        "tu Mac, con Python 3.11 o más nuevo, Docker Desktop, <code>llama.cpp</code> de Homebrew y el GGUF del 4B (≈ 2.5 GB)",
    ],
    "sale": [
        "<code>CRITERIO.md</code> leído antes de medir: qué puertas abren a quién, cuánto puede sumar la red, en cuánto vuelve después de un corte",
        "<code>pipeline/plan.py</code> → <code>casa/casa.env</code>: el motor y en qué dirección se publica cada servicio",
        "<code>pipeline/puertas.py</code> → <code>puertas.md</code>: qué alcanza cada puerto visto desde la laptop y desde tu Mac, y si coinciden",
        "<code>pipeline/informe.py</code> → <code>informe.md</code>: la carga por el túnel contra por la red, y el veredicto",
        "<code>pipeline/arranque.py</code> → <code>arranque.md</code>: la línea de tiempo del corte de luz, con dos relojes",
        "la laptop sirviendo a toda la casa, con Prometheus mirando, y que vuelve sola",
    ],
    "escala": [
        {"que": "Quién usa la GPU", "ref": "un salón: el profe y los estudiantes, cada quien desde su equipo, en la red de la escuela o de la casa",
         "taller": "cualquier equipo de tu red con la llave del aula; tu Mac también la vigila"},
        {"que": "La puerta", "ref": "un gateway con llaves por grupo, un tope por minuto y nada abierto a internet",
         "taller": f"LiteLLM 1.111.0 en el 4000 con tres llaves (aula con {CASO['AULA_RPM']} preguntas por minuto, profe y Prometheus); el motor, solo en 127.0.0.1"},
        {"que": "La vara", "ref": "«≤ 3 s al primer token» del caso, cero errores, y que la red estorbe poco",
         "taller": f"TTFT p95 ≤ {CASO['TTFT_P95_MS']} ms por la red, ≤ {CASO['SOBRECOSTO_MS']} ms más que por el túnel el mismo día, y cero errores con el doble de personas (la fila)"},
        {"que": "Después de un apagón", "ref": "que la clase siga sin llamar a nadie",
         "taller": f"de vuelta en ≤ {CASO['ARRANQUE_MAX_MIN']} min desde que prende, y al menos con el botón (sin iniciar sesión ni abrir Ubuntu)"},
        {"que": "Dónde se prueba", "ref": "la laptop del laboratorio (RTX 2060, Windows y WSL, sin batería)",
         "taller": f"la tuya. En tu Mac ({MAC_CHIP}), el ensayo con la casa entera en Docker Desktop; lo de la laptop, MUESTRAS hasta que traigas lo tuyo"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Las cuentas de servilleta antes de abrir una sola puerta: cuántas preguntas por minuto hace el aula (para el tope de la llave), qué decide la dirección en la que escucha un servicio, "
             "qué es la subred de tu casa, cuánto puede estorbar la red y cómo se restan las horas de dos relojes. Cada una con la referencia y con lo de tu Mac o de las muestras.",
    "cuentas": [
        {"id": "rpm", "pregunta": "¿Cuántas preguntas por minuto hace el aula? ¿Dónde va el tope de la llave?",
         "formula": "preguntas por minuto = personas que el motor atiende a la vez × 60 ÷ segundos por respuesta; el tope, varias veces arriba",
         "ref": {"cuenta": "8 a la vez, respuestas de ≈ 10 s (256 tokens)", "valor": f"≈ {POR_MIN} por minuto, con 8 o con 16 personas (las demás esperan)"},
         "taller": {"cuenta": f"AULA_RPM={CASO['AULA_RPM']} contra {POR_MIN}", "valor": num(r"AULA_RPM=120: ([^\n]*)", RPM)},
         "decide": "El tope es para el script que se cicla, no para la clase. LiteLLM no hace fila: al pasarse contesta 429 al momento. Si lo pones justo, rechaza a la clase en vez de dejarla esperar.",
         "conceptos": ["rpm", "fila"],
         "comprueba": cmd(PY("pc rpm"), RPM, "En tu Mac."), "confirma": "Paso 5: la tanda «fila» sin un solo 429."},
        {"id": "publicar", "pregunta": "¿Qué cambia entre publicar en 127.0.0.1:8000 y en 0.0.0.0:8000?",
         "formula": "la dirección en la que escucha un servicio decide quién puede llegar, ANTES que cualquier firewall",
         "ref": {"cuenta": "el motor no pide llave", "valor": "127.0.0.1: solo la laptop; 0.0.0.0: toda la red, si el firewall deja"},
         "taller": {"cuenta": "tu plan con PUERTAS", "valor": num(r"✓ ([^\n]*)", PLAN)},
         "decide": "Lo que no pide llave (el motor) o guarda llaves (Postgres) no se publica en la red. Lo que sí (el gateway, las métricas), en 0.0.0.0 y con el firewall de guardia.",
         "conceptos": ["escuchar", "publicar"],
         "comprueba": cmd(PY("pc publicar"), L("pc publicar"), "En tu Mac."), "confirma": "Paso 2: <code>publicar()</code> y <code>casa/casa.env</code>."},
        {"id": "subred", "pregunta": "La laptop tiene 192.168.1.50/24. ¿Desde qué direcciones deja entrar la regla?",
         "formula": "/24 = los primeros 24 bits son la red: 192.168.1.0 a 192.168.1.255 (254 equipos)",
         "ref": {"cuenta": "192.168.1.50/24", "valor": "192.168.1.0/24: tu Mac (192.168.1.7) adentro; la red de invitados (192.168.0.x), afuera"},
         "taller": {"cuenta": "la regla de Hyper-V de la MUESTRA", "valor": "-RemoteAddresses 192.168.1.0/24 (Hyper-V no entiende «LocalSubnet»)"},
         "decide": "La regla deja entrar solo a tu red, no a internet ni a la red de invitados del router. Y si la red de la laptop cambia, red.ps1 se vuelve a correr.",
         "conceptos": ["subred", "hyperv"],
         "comprueba": cmd(PY("pc subred"), L("pc subred"), "En tu Mac."), "confirma": "Paso 3: la sección <code>reglas</code> de <code>red-windows.txt</code>."},
        {"id": "sobrecosto", "pregunta": "Por el túnel, el TTFT p95 es 192 ms; por el gateway, 234. ¿Estorba la red?",
         "formula": "sobrecosto = TTFT p95 por la red − TTFT p95 directo, la misma carga el mismo día; se compara contra SOBRECOSTO_MS y contra la raya",
         "ref": {"cuenta": f"la MUESTRA: {M_D95} → {M_R95} ms", "valor": f"suma {M_SOBRE} ms: cabe en {CASO['SOBRECOSTO_MS']}, y es ≈ {float(M_R95) / 3000:.0%} de la raya"},
         "taller": {"cuenta": f"el ensayo de tu Mac ({MAC_CHIP}), con 4 a la vez y 12 preguntas", "valor": f"directo {ENS_D95} ms → por el gateway {ENS_R95} ms: {ENS_SOBRE:+.1f} ms, que es ruido (la primera ola manda en el p95; en otra corrida salió al revés)"},
         "decide": "Si el gateway sumara cientos de ms una y otra vez, se busca por qué (la red Wi-Fi, el gateway sin CPU) antes de culpar a la GPU. Si sale chico o negativo, es ruido: otra corrida y se mira si el signo se sostiene. La vara es la del mismo día, con los dos caminos igual de calientes.",
         "conceptos": ["sobrecosto", "gateway"],
         "comprueba": cmd(PY("pc sobrecosto"), L("pc sobrecosto"), "En tu Mac."), "confirma": "Paso 5: <code>comparar()</code>."},
        {"id": "relojes", "pregunta": "La Mac vio la laptop prender a las 20:01:20; la laptop dice que Windows arrancó a las 20:01:35. ¿Cuánto tardó?",
         "formula": "tramo = hora de la laptop − (hora de la Mac + desfase), con desfase = reloj de la laptop − reloj de la Mac",
         "ref": {"cuenta": "la laptop va 2 s adelantada", "valor": "13 s, no 15"},
         "taller": {"cuenta": "la MUESTRA del apagón", "valor": f"desfase de +1.8 s; de que prende a la primera respuesta, {M_TOTAL} s"},
         "decide": "Dos relojes nunca están igual. apagon.sh mide el desfase antes de empezar y arranque.py lo resta: sin eso, los tramos cortos salen mal (y hasta negativos).",
         "conceptos": ["relojes"],
         "comprueba": cmd(PY("pc relojes"), L("pc relojes"), "En tu Mac."), "confirma": "Paso 6: <code>linea()</code>."},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("gateway", "El gateway", "API gateway, LiteLLM proxy",
      "Un servicio que se pone delante del motor: revisa la llave, aplica el tope por minuto, cuenta quién usa cuánto y le pasa la pregunta al motor. Habla como OpenAI.",
      "Como la recepción de un edificio: nadie sube a las oficinas sin gafete, y la recepción anota quién entró.",
      "El motor no pide llave; el gateway sí. Por eso el motor se queda en 127.0.0.1 y la red solo ve el gateway.",
      "Abrir el motor «para probar rápido» y olvidar cerrarlo: la GPU queda para cualquiera, sin tope y sin registro."),
    c("llave", "Las llaves (virtuales)", "virtual keys, Bearer token",
      "Un texto secreto (sk-…) que cada cliente manda en Authorization: Bearer. El gateway la busca en su base y sabe a qué modelos deja entrar y con qué tope.",
      "Como las llaves de un hotel: cada huésped la suya, abre su cuarto y se puede desactivar sin cambiar la cerradura.",
      "Una para el aula (solo el modelo aula), una para Prometheus (solo lee métricas) y una para el profe. Si se filtra una, se borra esa, no todas.",
      "Usar la maestra para todo «porque funciona»: si se filtra, se filtra todo."),
    c("maestra", "La llave maestra", "master key",
      "La llave que crea, borra y lista todas las demás, y ve todo el gateway. LiteLLM la lee de LITELLM_MASTER_KEY; aquí vive en secretos/ de la laptop, con permisos 600.",
      "Como la llave maestra del edificio: la tiene el administrador y no se presta.",
      "Nunca sale de la laptop: a tu Mac solo llegan las tres llaves que usa. Para administrar, entras a la laptop por SSH.",
      "Copiarla a la Mac «para no entrar por SSH»: cada copia es una puerta más (respaldos en la nube, una Mac prestada)."),
    c("escuchar", "En qué dirección escucha", "bind address, 0.0.0.0 vs 127.0.0.1",
      "Un servicio escucha en una dirección y un puerto. 127.0.0.1 (loopback) solo lo alcanza la misma máquina; 0.0.0.0 escucha en todas sus direcciones, la de la red incluida.",
      "Como hablar en voz baja en tu cuarto (127.0.0.1) o con la ventana abierta (0.0.0.0).",
      "Es la primera puerta, antes que el firewall: lo que escucha en 127.0.0.1 no se alcanza desde la red aunque el firewall deje todo.",
      "Confiar solo en el firewall: si un día se desactiva, lo que estaba en 0.0.0.0 queda abierto."),
    c("publicar", "Publicar un puerto de Docker", "port publishing, ports: \"IP:host:contenedor\"",
      "ports: \"127.0.0.1:8000:8000\" hace que el 8000 de la máquina lleve al 8000 del contenedor, solo en esa IP. Sin ports, solo lo ven los contenedores de su red.",
      "Como poner un buzón en la calle (publicar) o dejar las cartas dentro de la casa (sin ports).",
      "Postgres no tiene ports: el gateway lo alcanza por la red interna de Docker y nadie más. plan.py decide la IP de cada uno con PUERTAS.",
      "Escribir \"8000:8000\" sin IP: Docker lo publica en 0.0.0.0, en todas las direcciones."),
    c("mirrored", "WSL en modo mirrored", "WSL networking mode, networkingMode=mirrored",
      "En Windows 11 22H2 o más nuevo, Ubuntu usa las mismas direcciones que Windows: lo que escucha en 0.0.0.0 en Ubuntu se alcanza con la IP de la laptop.",
      "Como vivir en el mismo departamento con la misma dirección postal, en vez de en un cuarto rentado atrás.",
      "Ya no hace falta reenviar puertos; pero lo que entra pasa por el firewall de Hyper-V, que bloquea por omisión.",
      "Prender mirrored y esperar que funcione sin regla: el firewall de Hyper-V lo bloquea."),
    c("nat", "Modo NAT y reenvío de puertos", "NAT, netsh interface portproxy",
      "En modo NAT (el de omisión de WSL, y el único en Windows 10), Ubuntu tiene su propia IP interna (172.x), que puede cambiar cada vez que WSL arranca. portproxy recibe en la IP de Windows y lo reenvía a la de Ubuntu.",
      "Como una recepcionista que pasa las llamadas a una extensión que cambia cada día.",
      "La regla va en el firewall de Windows (no en el de Hyper-V), y el reenvío se rehace en cada arranque: lo hace al-iniciar.ps1.",
      "Escribir la IP de WSL a mano una vez: mañana es otra y todo «se cae» sin razón aparente."),
    c("perfil", "Perfil de red de Windows", "network profile: Private, Public, Domain",
      "Windows marca cada red como Privada (tu casa), Pública (un café) o de Dominio (una empresa). Cada regla del firewall dice en qué perfiles aplica.",
      "Como cerrar la puerta con llave en el hotel y dejarla emparejada en tu casa: la misma puerta, otro lugar.",
      "La regla es solo Private: en el café, la laptop cierra sus puertas sola. Si la red de tu casa quedó como Pública, se cambia la red, no la regla.",
      "Ver que «no funciona» y abrir la regla a Any: arreglas tu casa y abres la laptop en todas las redes."),
    c("hyperv", "El firewall de Hyper-V", "Hyper-V firewall, New-NetFirewallHyperVRule",
      "En mirrored, lo que entra a WSL pasa por un firewall propio, con reglas por VMCreatorId (el ID de quién creó la máquina virtual; el de WSL es fijo). Por omisión bloquea lo que entra; sus reglas no entienden LocalSubnet.",
      "Como un segundo portero, dentro del edificio, con su propia lista.",
      "Por eso red.ps1 crea la regla Dojo-Casa con -Profiles Private y la subred escrita, y guarda en red.txt el ajuste DefaultInboundAction.",
      "Crear la regla en el firewall de Windows y no entender por qué no pasa nada."),
    c("subred", "La subred de tu casa", "subnet, CIDR /24",
      "192.168.1.0/24: las direcciones que empiezan con 192.168.1. Los 24 bits del prefijo son la red; los 8 de atrás, los equipos.",
      "Como una calle: todas las casas con el mismo nombre de calle y distinto número.",
      "La regla deja entrar solo a tu calle: ni a internet ni a la red de invitados del router (otra subred).",
      "Poner 0.0.0.0/0 «para que funcione»: es todo el mundo."),
    c("sonda", "Dos vistas de la misma puerta", "port probe, defense in depth",
      "La laptop dice quién escucha y qué deja pasar el firewall; tu Mac toca cada puerto y prueba cada llave. Las dos vistas tienen que coincidir.",
      "Como revisar una cerradura por dentro (¿está echado el seguro?) y por fuera (¿abre si empujo?).",
      "Si no coinciden hay algo que no ves: otro programa en ese puerto, una regla vieja, la red de invitados. Se busca, no se elige una.",
      "Probar solo desde la laptop: todo lo de la laptop se ve abierto desde la laptop."),
    c("rpm", "Tope por minuto", "rate limit, rpm_limit, HTTP 429",
      "Cuántas preguntas por minuto deja pasar una llave. LiteLLM, al pasarse, contesta 429 (Too Many Requests) al momento: no hace esperar.",
      "Como el torniquete del metro con un límite por minuto: al pasarse, no te forma; te regresa.",
      "Sirve contra el script de un estudiante en un ciclo, no para repartir la GPU. Va holgado: la fila la hace el motor.",
      "Ponerlo justo en lo que hace la clase: a la primera ráfaga, rechaza a la mitad."),
    c("fila", "La fila del motor", "queue, requests waiting / deferred",
      "Cuando llegan más preguntas que lugares, el motor las forma: llama.cpp las cuenta en requests_deferred y vLLM en num_requests_waiting. Esperan; no fallan.",
      "Como la fila de un consultorio con 8 sillas en el consultorio y una sala de espera.",
      "Con el doble de personas, el TTFT sube (esperan su turno) pero no hay errores. Prometheus avisa si la fila crece.",
      "Confundir la fila del motor (esperar) con el tope del gateway (rechazar)."),
    c("sobrecosto", "Lo que suma la red", "network/gateway overhead, TTFT",
      "La diferencia en el TTFT p95 (TTFT: lo que se espera la primera palabra; p95: la más lenta de cada 20) entre preguntar por el gateway y preguntar directo al motor, con la misma carga el mismo día.",
      "Como medir cuánto tarda el mensajero: mismo paquete, entregado en mano o por mensajería.",
      "Si el gateway o el Wi-Fi sumaran mucho, la GPU parecería más lenta de lo que es. Se mide contra lo directo del mismo día, con el motor caliente.",
      "Comparar contra la estación 6 (otro día), un camino caliente contra uno frío, o creerle a una sola corrida con pocas preguntas: sale cualquier cosa, hasta negativo."),
    c("restart", "Lo que vuelve solo", "restart policy, unless-stopped, Autologon, scheduled task",
      "restart: unless-stopped levanta cada contenedor cuando Docker arranca, salvo los que alguien paró a mano (docker stop o casa.sh bajar). Autologon inicia la sesión; una tarea «al iniciar sesión» arranca Ubuntu.",
      "Como una casa con fichas de dominó: el botón tumba la primera y las demás caen solas.",
      "Cada pieza de la cadena se anota con su hora: si una falla, se sabe cuál. Las notas de WSL dicen que lanzarlo desde la sesión 0 (la de los servicios, sin nadie sentado) no funciona; un arreglo de 2023 pide C:\\Program Files\\WSL\\wsl.exe y aun así hay reportes mixtos. Por eso la tarea va al iniciar sesión, con Autologon.",
      "Poner la tarea «al arrancar» (sesión 0): puede aparecer como ejecutada sin que Ubuntu arranque."),
    c("bios-ac", "Prender al volver la luz", "BIOS: power on AC, After Power Loss",
      "Una opción del firmware que prende el equipo en cuanto vuelve la corriente. Muchas laptops de consumo no la traen; «Wake on AC» despierta de suspensión, no de apagada.",
      "Como un foco con interruptor de pared: vuelve la luz y prende solo, sin que nadie toque.",
      "Si existe, el arranque es «sola»; si no, «con-boton»: alguien aprieta el botón y lo demás es solo. El informe dice cuál fue.",
      "Buscar programas para saltarse el firmware: no es parte de la estación."),
    c("relojes", "Dos relojes", "clock skew, offset",
      "La Mac y la laptop anotan cada una con su reloj. El desfase es cuánto va adelantado uno del otro; antes de restar horas de las dos, se corrige.",
      "Como dos testigos con relojes distintos: antes de comparar sus horas, se ponen de acuerdo.",
      "apagon.sh lo mide antes del simulacro; arranque.py lo resta. Y se revisa que los dos archivos sean del mismo corte.",
      "Restar horas de dos máquinas tal cual, o juntar el arranque de otro día."),
    c("vigilar", "Prometheus mirando la casa", "scrape, up, alerting rules",
      "Prometheus lee /metrics de cada objetivo cada cierto tiempo (aquí, cada 15 s: lo dice prometheus.yml). up es 1 si leyó bien y 0 si no pudo (apagada, o la llave mala). Las reglas avisan si algo pasa un tiempo.",
      "Como un vigilante que pasa lista cada 15 s y anota quién no contestó.",
      "Si en el apagón up no bajó a 0, la vigilancia no sirve: no vio lo que pasó. Y lee con su propia llave, que solo lee.",
      "Que Prometheus use la maestra «porque /metrics la pide»: basta una llave de solo lectura."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene cuatro partes. <b>Para la laptop, en WSL</b>: <code>casa/compose.yaml</code> (el motor de la estación 7, el gateway, su Postgres y las métricas, todos con <code>restart: unless-stopped</code>), <code>casa/gateway.yaml</code>, <code>laptop/casa.sh</code> (secretos, subir, llaves, estado), <code>laptop/llaves.py</code>, <code>laptop/metricas.py</code> y <code>laptop/al-arrancar.sh</code>. "
               "<b>Para Windows, como administrador</b>: <code>windows/red.ps1</code> (la red y la regla del firewall) y <code>windows/arranque.ps1</code> (la tarea programada y <code>.wslconfig</code>). "
               "<b>Para tu Mac</b>: <code>mac/traer.sh</code>, <code>mac/carga.sh</code>, <code>mac/apagon.sh</code>, Prometheus en <code>mac/prometheus/</code>, y el ensayo con la casa entera en Docker Desktop. "
               "Y lo que escribes en <code>pipeline/</code> (solo la biblioteca estándar de Python, sin venv). Mientras no traigas lo tuyo, <code>entrada/</code> trae <b>muestras</b> con la forma exacta de las reales: no son de ninguna laptop.",
    "trae": [
        {"que": "casa/compose.yaml y gateway.yaml", "detalle": "Proyecto <code>dojo-casa</code>: <code>motor-llama</code> o <code>motor-vllm</code> (perfiles, alias <code>motor</code>), <code>gateway</code> (LiteLLM 1.111.0, corre sin root), <code>postgres</code> (sin puertos: guarda las llaves) y <code>metricas</code>. Cada puerto, con la dirección de <code>casa/casa.env</code> · el gateway: un modelo, <code>aula</code>, la maestra y la base con <code>os.environ/</code>, <code>/metrics</code> con llave, sin guardar las preguntas."},
        {"que": "laptop/", "detalle": "<code>casa.sh secretos|subir|llaves|estado|bajar</code> · <code>llaves.py</code> (aula con tope por minuto, profe, Prometheus de solo lectura) · <code>metricas.py</code> (la GPU y el motor en el 9400, con token) · <code>al-arrancar.sh</code> (lo que corre la tarea: anota cada pieza del arranque y se queda vivo)."},
        {"que": "windows/", "detalle": "<code>red.ps1 -Accion leer|abrir|cerrar</code>: el modo de WSL, el perfil, la regla <code>Dojo-Casa</code> (Hyper-V en mirrored; Windows con <code>portproxy</code> en NAT); se niega a abrir en una red Pública · <code>arranque.ps1 -Accion leer|instalar|quitar</code> y <code>al-iniciar.ps1</code>: la tarea al iniciar sesión, <code>.wslconfig</code>, el reenvío en NAT y la pantalla bloqueada. ASCII para PowerShell 5.1."},
        {"que": "mac/", "detalle": "<code>traer.sh kit|red|estado|llaves|sonda|vigilar</code> · <code>carga.sh</code> (calentar, directo por el túnel, por la red y la fila) · <code>apagon.sh</code> (el simulacro: te dice qué hacer y anota cada 5 s) · <code>prometheus/</code> (en <code>127.0.0.1:9980</code>, con cuatro alertas) · <code>ensayo.sh</code> (la casa en tu Mac, ≈ 6 min)."},
        {"que": "CRITERIO.md, caso.env y mundo/", "detalle": "El criterio en palabras (escrito antes de medir) y lo que no mide · las imágenes, las puertas, las llaves, la carga y las cifras · <code>aula.py</code>, <code>sonda.py</code>, <code>simulacro.py</code>, las 48 preguntas de la estación 6 y las muestras (con cuatro que salen mal)."},
        {"que": "verificar.py y romper.py", "detalle": "Los 10 checks y las 6 fallas: el motor publicado en la red, la regla en todos los perfiles, la tarea en la sesión 0, la maestra en la Mac, la raya movida después de medir y el arranque de otro día."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/plan.py", "hace": "Paso 2: el motor (con las estaciones 6 y 7), en qué dirección se publica cada servicio (con PUERTAS) y casa/casa.env."},
        {"archivo": "pipeline/puertas.py", "hace": "Pasos 3 y 4: quién escucha, qué reglas aplican, qué alcanza cada puerto desde la laptop, y si coincide con lo que vio tu Mac → puertas.md."},
        {"archivo": "pipeline/informe.py", "hace": "Pasos 5 y 7: cada tanda resumida, el sobrecosto de la red contra el criterio, y el veredicto de tres partes → informe.md."},
        {"archivo": "pipeline/arranque.py", "hace": "Paso 6: los eventos de la Mac y de la laptop en una línea de tiempo con dos relojes, el nivel de arranque y el criterio → arranque.md."},
    ],
    "requisitos": [
        f"Una Mac con Python 3.11 o más nuevo (se probó con 3.14.3 en una Mac con {MAC_CHIP}), Docker Desktop, <code>brew install llama.cpp</code> y el GGUF del 4B (2.5 GB; de la estación 6 o 7, o con <code>bajar.sh</code>)",
        "La laptop de las estaciones 2 a 7, conectada a la corriente y a la red de tu casa (Wi-Fi o cable), con las imágenes del motor y el GGUF",
        "Acceso de administrador en Windows, unos minutos; tu contraseña de Windows para Autologon (la escribes tú en Autologon, nunca en el chat)",
        "Para el simulacro: poder desconectar la laptop de la corriente ≈ 1 min, y un celular con datos móviles para probar que desde internet no se ve nada",
    ],
    "sustituciones": [
        {"nube": "La laptop sirviendo a la casa", "local": f"El mismo casa/compose.yaml en Docker Desktop de tu Mac ({MAC_CHIP}), con llama-server de Homebrew detrás de un puente", "diferencia": f"Corren de verdad el gateway con Postgres, las tres llaves, la sonda contra la IP de tu Mac, la carga, Prometheus y una caída simulada. Cambia el motor (Metal y no CUDA) y que tu Mac hace de laptop: la sonda marca la maestra «en la Mac» (es lo esperado; con la laptop real sale que no)."},
        {"nube": "Lo que dice Windows de la laptop (la red, las reglas, el perfil)", "local": "Un red-windows.txt de MUESTRA con la forma exacta del de red.ps1 (mirrored y NAT)", "diferencia": "Los nombres de las propiedades son los de la documentación de los cmdlets; los de tu Windows pueden variar (la primera corrida real lo confirma). Las IPs son inventadas."},
        {"nube": "El corte de luz", "local": "Un simulacro de MUESTRA (Mac y laptop) y, en el ensayo, el gateway parado 45 s", "diferencia": f"La forma y los eventos son los de apagon.sh y al-arrancar.sh; los tiempos de la muestra son inventados ({M_TOTAL} s). Lo de tu laptop dirá cuánto tarda Windows, Docker y el motor."},
    ],
    "arranque": "unzip gpu-casa-red.zip && cd gpu-casa-red\nbrew install llama.cpp\nopen -a Docker\ncp /ruta/a/gpu-casa-servir/informe.json entrada/informe-a6.json   # la decisión de la estación 6, si ya la tienes\ncp /ruta/a/gpu-casa-calor/estable.json entrada/estable-a7.json    # y la de la 7\nmkdir -p modelos && cp /ruta/a/gpu-casa-calor/modelos/Qwen3-4B-Q4_K_M.gguf modelos/   # o: bash laptop/bajar.sh q4\npython3 verificar.py mundo scripts entrada",
    "python": "python3",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.11 o más nuevo, Docker Desktop y llama.cpp; las preguntas y las muestras intactas; los scripts sanos; y las decisiones de las estaciones 6 y 7 en entrada/.",
    conceptos=["gateway", "restart"],
    explica="Esta estación responde una pregunta: ¿la laptop puede ser <b>el servidor de la casa</b>? Que cualquiera de tu red la use con su llave, que nada quede abierto a internet, y que después de un corte de luz vuelva sin que nadie entre a arreglarla. "
            "Tu Mac escribe y prueba todo; la laptop solo corre los scripts del kit. El código del kit usa solo la biblioteca estándar de Python: no hay venv. "
            "<code>verificar.py mundo scripts entrada</code> revisa que las 48 preguntas sean las de la estación 6 y que <code>caso.env</code> diga que el motor es solo de la laptop y Postgres de nadie. "
            "También revisa que los scripts digan lo que deben: el gateway (la <b>recepción</b> que pide llave antes de dejar pasar al motor) con la maestra en una variable, cada servicio con <code>restart: unless-stopped</code> (que <b>vuelva solo</b> cuando Docker arranca), la regla solo para la red Privada, la tarea al iniciar sesión, y la maestra que no viaja. "
            "Y que en <code>entrada/</code> esté lo de la laptop, aunque por ahora sean MUESTRAS. Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version\ndocker version --format \"docker {{.Server.Version}}\"\ndocker compose version --short\nllama-server --version 2>&1 | grep -E \"^version|^built\"\nsysctl -n machdep.cpu.brand_string", PYV,
            "En tu Mac. Si Docker no contesta: <code>open -a Docker</code> y espera a que diga «running». Si no hay <code>llama-server</code>: <code>brew install llama.cpp</code>."),
        cmd("find . -path ./.taller -prune -o -path ./mundo/muestras -prune -o -path ./mundo/esqueleto -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts entrada", L("p0 verificar")),
        cmd(f"{V} plan puertas informe arranque mac listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada, y cada check dice en qué paso se escribe."),
        cmd("python3 -c \"\nimport json\na6 = json.load(open('entrada/informe-a6.json'))['decision']; a7 = json.load(open('entrada/estable-a7.json'))['decision']\nprint('la estación 6 eligió:', a6['config'], '· atiende a', a6['atiende'], 'a la vez')\nprint('la estación 7 dejó estable:', a7['config'], '(' + a7['corrida'] + ') · sostiene', a7['sostenido'], 'tokens/s')\"",
            L("p0 decisiones"), "Las decisiones de las estaciones 6 y 7: MUESTRAS, hasta que copies tu <code>informe.json</code> y tu <code>estable.json</code>. Es lo que va a servir la casa."),
    ],
    verifica="<code>verificar.py mundo scripts entrada</code> en verde: preguntas intactas, 13 muestras, los scripts sanos y lo de la laptop en <code>entrada/</code> (si son muestras, lo dice).",
    ojo="Si <code>scripts</code> se queja de saltos de línea de Windows, alguien abrió un <code>.sh</code> en un editor de Windows: <code>sed -i '' 's/\\r$//' &lt;archivo&gt;</code>. Bash lee el <code>\\r</code> como parte del comando.",
))

G.append(dict(n=1, id="criterio", titulo="El criterio, antes de medir",
    objetivo="Leer CRITERIO.md y sus cifras en caso.env: qué es «lista para la casa», y lo que el criterio no mide.",
    conceptos=["sonda", "rpm"],
    explica="Antes de abrir una sola puerta se decide <b>qué cuenta como bien</b>. Después de una tarde peleando con el firewall, «que el 8000 también se vea, total es mi casa» suena razonable; después de esperar 8 minutos a que vuelva la laptop, «10 minutos está bien» también. Por eso <code>CRITERIO.md</code> se escribió antes, y <code>carga.json</code> y el simulacro guardan su huella (sha256). "
            "La casa está <b>lista</b> si: (1) <b>cada puerta abre a quien debe</b> (<code>PUERTAS</code>), visto <b>desde los dos lados</b>: lo que dice la laptop (quién escucha y qué deja pasar el firewall) y lo que ve tu Mac tocando cada puerto, que tienen que coincidir. Además, el gateway sin llave da 401 (el código HTTP de «no autorizado») y la llave del aula pregunta pero no administra. "
            f"(2) <b>El aula usa la GPU por la red casi igual que por el túnel</b>: cero errores, TTFT p95 ≤ {CASO['TTFT_P95_MS']} ms y ≤ {CASO['SOBRECOSTO_MS']} ms más que directo el mismo día; con el doble de personas, cero errores (esperan, no se rechazan). Por eso el <b>tope por minuto</b> de la llave va holgado: si se pasa, LiteLLM rechaza. "
            f"(3) <b>Vuelve sola después de un corte</b>: ≤ {CASO['ARRANQUE_MAX_MIN']} min desde que prende, al menos «con-boton», y Prometheus vio la caída. "
            "Lo que no mide, lo dice: internet (la sonda vive en tu casa: eso se prueba con el router y el celular en datos), otras redes y muchas horas.",
    codigo=[archivo("CRITERIO.md", "markdown", "Viene en el kit. No se toca después de medir.", base=KIT)],
    comandos=[
        cmd("sed -n \"/^## Qué es/,/^## Lo que el criterio no mide/p\" CRITERIO.md | sed \"\\$d\"\ngrep -E \"^(PUERTAS|AULA_RPM|TTFT_P95_MS|SOBRECOSTO_MS|ERRORES_MAX|ARRANQUE_MAX_MIN|ARRANQUE_MINIMO)=\" caso.env",
            L("p1 criterio"), "En tu Mac."),
        cmd(f"{V} criterio", L("p1 verificar"), "Que <code>CRITERIO.md</code> y <code>caso.env</code> digan lo mismo, y que la carga y el simulacro de <code>entrada/</code> se midieran con él."),
    ],
    verifica="<code>verificar.py criterio</code> en verde.",
    ojo="El supuesto más flojo es «con-boton»: si tu laptop trae en el BIOS la opción de prender al volver la corriente, el informe dirá «sola». Si no la trae, «con-boton» no es un fracaso: es lo honesto para una laptop de consumo.",
))

G.append(dict(n=2, id="plan", titulo="El plan y la casa entera en tu Mac",
    objetivo="motor(), publicar() y env(): el motor de las estaciones 6 y 7, en qué dirección se publica cada servicio, y casa/casa.env. Después, mac/ensayo.sh: la casa entera en tu Mac.",
    conceptos=["escuchar", "publicar", "llave", "maestra", "gateway", "vigilar"],
    explica="<code>motor()</code> junta las dos decisiones: si la estación 7 dejó estable la misma configuración que eligió la 6, esa; si dijo «ajustada», el motor de la 6 con menos lugares; si ninguna pasó, el motor de la 6 con <code>AJUSTADA_A_LA_VEZ</code> y un <code>por_que</code> que dice que no está medido. Si la 7 midió otro motor, se queja: se mediría una cosa y se serviría otra. "
            "<code>publicar()</code> lleva <code>PUERTAS</code> a direcciones de Docker. Un servicio <b>escucha</b> en una dirección: <code>127.0.0.1</code> (solo la laptop misma) o <code>0.0.0.0</code> (todas sus direcciones, la de la red incluida). Docker <b>publica</b> un puerto del contenedor en esa dirección con <code>ports:</code>, o en ninguna si no hay <code>ports</code>. «red» → <code>0.0.0.0</code>, «laptop» → <code>127.0.0.1</code>, «cerrado» → sin publicar. El motor no pide llave: va en 127.0.0.1. Postgres guarda las llaves: no se publica. "
            "<code>env()</code> escribe <code>casa/casa.env</code>, lo que lee <code>docker compose --env-file</code> en la laptop. "
            "Después, el ensayo: <code>mac/ensayo.sh</code> levanta <b>la casa entera</b> en Docker Desktop con el mismo <code>casa/compose.yaml</code>. Lo único que cambia es el motor: llama-server de Homebrew detrás de un puente. "
            f"Corre de verdad todo esto: el gateway con su Postgres (listo en {GW_LISTO} s), las tres <b>llaves</b> que crea la <b>maestra</b> (que se queda donde corre el gateway), la sonda contra la IP de tu Mac, la carga del aula ({ENS_N['directo']}, {ENS_N['red']} y {ENS_N['fila']} bien), Prometheus leyendo las dos fuentes y una caída simulada. "
            f"Prometheus vio la caída: {ENS_CEROS} lecturas en 0.",
    codigo=[{"lang": "python", "path": "pipeline/plan.py", "code": funciones("pipeline/plan.py", ["motor", "publicar", "env"]),
             "nota": "<code>markdown()</code> y <code>main()</code> vienen hechos."},
            archivo("casa/compose.yaml", "yaml", "Viene en el kit; corre en la laptop (y en el ensayo, en tu Mac).", base=KIT),
            archivo("casa/gateway.yaml", "yaml", "Viene en el kit. Ningún secreto aquí: <code>os.environ/</code> los lee del contenedor.", base=KIT)],
    comandos=[
        cmd("python3 pipeline/plan.py", PLAN, "En tu Mac, con las decisiones de MUESTRA (lo dice la segunda línea)."),
        cmd("cat casa/casa.env", L("p2 casa-env"), "Lo que va a leer <code>docker compose</code> en la laptop. Ningún secreto: esos viven en <code>secretos/</code> de la laptop."),
        cmd(f"{V} plan", L("p2 verificar")),
        cmd("bash mac/ensayo.sh", ENS, f"En tu Mac (≈ 6 min). Real: la casa en Docker Desktop, el GGUF en Metal, tu carga. Al final tumba todo y borra sus secretos."),
        cmd("sed -n \"/^### compose/,/^### prometheus-metricas/p\" corridas/mac-ensayo/captura.txt | cut -c1-200", L2("p2 captura"),
            "Lo que quedó publicado (el gateway y las métricas en 0.0.0.0; Postgres solo con su puerto interno), las llaves sin su secreto, lo que se alcanza por la IP de tu Mac, y lo que lee Prometheus."),
        cmd(PY("p2 sonda"), L("p2 sonda"),
            "La sonda contra tu Mac: el gateway y las métricas (0.0.0.0) abiertos; el motor (en el ensayo, un puente en 127.0.0.1) y Postgres, cerrados por la IP de la red; el 2222 cerrado porque tu Mac no tiene ahí un SSH (la laptop sí). Las nueve pruebas con y sin llave, como se esperaba."),
        cmd(f"{V} mac", L("p2 mac")),
    ],
    verifica="<code>verificar.py plan mac</code> en verde: el motor en cuatro casos, el mapa de puertas, <code>casa.env</code> con sus 19 variables, y el ensayo de tu Mac sin errores y con Prometheus viendo la caída.",
    ojo="Si el ensayo dice que el 4000 está ocupado, otra cosa de tu Mac lo usa (¿el gateway de IA Privada 4?): <code>docker ps</code> y bájala. Y si se queda esperando al gateway más de 2 min, la primera vez baja la imagen de LiteLLM (≈ 1 GB).",
))

G.append(dict(n=3, id="red", titulo="La red: mirrored, NAT y la regla solo Privada",
    objetivo="escuchas() y reglas(): leer quién escucha en Ubuntu (ss) y las reglas del firewall que trae red.ps1. Y en la laptop: subir la casa y abrir la puerta solo en la red Privada.",
    conceptos=["mirrored", "nat", "perfil", "hyperv", "subred"],
    explica="Hasta ahora todo pasaba por SSH. Para que la red llegue al gateway hacen falta tres cosas: que Ubuntu escuche en la red, que Windows lo deje pasar, y que solo sea en tu casa. "
            "<b>Mirrored</b> (Windows 11 22H2 o más nuevo): Ubuntu usa las mismas direcciones que Windows, así que lo que escucha en 0.0.0.0 se alcanza con la IP de la laptop. Pero lo que entra pasa por el <b>firewall de Hyper-V</b>, que por omisión bloquea. "
            "<b>NAT</b> (el modo de omisión de WSL, y el único en Windows 10): Ubuntu tiene su propia IP interna (172.x), que puede cambiar cada vez que WSL arranca. <code>netsh interface portproxy</code> recibe en la IP de Windows y lo reenvía, y la regla va en el firewall de Windows. "
            "Cada red tiene un <b>perfil</b>: Privada (tu casa) o Pública (un café). La regla <code>Dojo-Casa</code> abre el 4000 y el 9400 <b>solo en Private</b> y <b>solo desde tu subred</b> (<code>192.168.1.0/24</code>: tu calle, no la red de invitados ni internet). En un café la regla no aplica y las puertas se cierran solas. "
            "<code>red.ps1 -Accion leer</code> guarda todo en <code>C:\\dojo-casa\\red.txt</code>: el modo, la red, el perfil, el ajuste de Hyper-V y las reglas en CSV. Si la red está en Pública, <code>abrir</code> se niega y te dice cómo cambiarla. "
            "<code>escuchas()</code> lee las líneas de <code>ss -ltnH</code> (la dirección y el puerto de cada servicio que escucha). <code>reglas()</code> pasa cada fila de reglas a valores con los que se puede razonar: «Any» en puertos son todos; en perfiles, los tres.",
    codigo=[{"lang": "python", "path": "pipeline/puertas.py", "code": funciones("pipeline/puertas.py", ["escuchas", "reglas"]),
             "nota": "Solo estas dos; <code>alcance</code> y <code>auditar</code>, en el paso 4. <code>leer_red</code> (lee <code>red-windows.txt</code>) viene hecha."},
            archivo("windows/red.ps1", "text", "Viene en el kit; corre en Windows como administrador. ASCII a propósito.", base=KIT)],
    comandos=[
        cmd(PY("pc subred"), L("pc subred"), "En tu Mac."),
        cmd("awk '/^### /{s=($2 ~ /^(quien|perfil|hyperv-ajuste|reglas)$/)} s' entrada/red-windows.txt", L2("p3 red-windows"),
            "La MUESTRA: mirrored, la red Wi-Fi en Private, Hyper-V que bloquea por omisión, la regla de SSH de la estación 2 (en Any: el paso 4 te avisa) y la de esta estación. Las IPs son inventadas."),
        cmd("sed -n \"/^### escuchas/,/^### contenedores/p\" entrada/red-wsl.txt | sed \"\\$d\"", L2("p3 red-wsl"), "Lo que escucha en Ubuntu (MUESTRA): el gateway y las métricas en 0.0.0.0, el motor en 127.0.0.1, el sshd en el 2222."),
        cmd("for f in windows/*.ps1; do echo \"$f: $(LC_ALL=C grep -c \"[^ -~]\" \"$f\") líneas fuera de ASCII\"; done\ngrep -n \"New-NetFirewallHyperVRule\\|New-NetFirewallRule\\|portproxy add\" windows/red.ps1 | cut -c1-170",
            L("p3 ps1"), "Sin acentos a propósito: PowerShell 5.1 lee mal un .ps1 en UTF-8 sin BOM."),
        laptop("m8 kit", "python3 pipeline/plan.py\nbash mac/traer.sh kit",
               "En tu Mac (le manda a la laptop por SSH, segundos; el GGUF ya está de la estación 7). Lo que deberías ver (lo imprime el script): «✓ el kit en la laptop: ~/dojo/casa (casa.env de tu plan) y los .ps1 en C:\\dojo-casa»."),
        laptop("m8 subir", "ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh secretos && bash ~/dojo/casa/laptop/casa.sh subir && bash ~/dojo/casa/laptop/casa.sh llaves && bash ~/dojo/casa/laptop/casa.sh estado'",
               "En tu Mac (manda a la laptop). La primera vez ≈ 3 min: baja LiteLLM y Postgres, y el gateway corre sus migraciones. Lo que deberías ver: «✓ secretos/: maestra, gateway.env, postgres.env, metricas.token (permisos 600…)», el motor, el gateway y las métricas listos (con sus segundos), las tres llaves (sin su secreto) y «→ estado/red-wsl.txt»."),
        {"code": f"{PS}red.ps1 -Accion leer", "donde": "propia", "salida": de_laptop("w8 leer"),
         "nota": "En Windows de la laptop: PowerShell <b>como administrador</b> (clic derecho → Ejecutar como administrador). Segundos. Lo que deberías ver: el modo (mirrored o nat), la red, su IP y su perfil, y «ok C:\\dojo-casa\\red.txt» con una línea de la red, su perfil, el modo, la IP de Windows y la subred. Si el perfil es Public y ES tu casa, el script te da el comando <code>Set-NetConnectionProfile … -NetworkCategory Private</code>."},
        {"code": f"{PS}red.ps1 -Accion abrir", "donde": "propia", "salida": de_laptop("w8 abrir"),
         "nota": "Igual, como administrador. Lo que deberías ver: en mirrored, «ok regla de Hyper-V Dojo-Casa : entrada TCP 4000,9400 hacia WSL, solo perfil Private, solo desde 192.168.x.0/24»; en NAT, «ok reenvio 0.0.0.0:4000,9400 -> 172.x… (WSL) y regla Dojo-Casa…». Si sale un error de <code>New-NetFirewallHyperVRule</code> (un parámetro que tu Windows no conoce), pégalo completo: es el supuesto más flojo de la estación. Si el perfil no es Private, se niega: es a propósito."},
        laptop("m8 red", "bash mac/traer.sh red && bash mac/traer.sh estado && bash mac/traer.sh llaves",
               "En tu Mac. Trae <code>red.txt</code> y <code>red-wsl.txt</code> a <code>entrada/</code> (los de muestra, a <code>entrada/anteriores/</code>) y las tres llaves a <code>secretos/</code> (600). La maestra se queda en la laptop."),
        cmd(f"{V} puertas", L("p3 verificar"), "Con las dos funciones de este paso, el check llega hasta <code>alcance</code>: es lo esperado."),
    ],
    verifica="<code>verificar.py puertas</code> pasa de <code>escuchas</code> (<code>*</code>, <code>[::]</code> y <code>%lo</code> bien leídos, solo LISTEN) y <code>reglas</code> (Any como todos) y se detiene en <code>alcance</code>, el paso 4.",
    ojo="Si tienes Windows 11 y <code>red.ps1 leer</code> dice «nat», tu <code>.wslconfig</code> no tiene <code>networkingMode=mirrored</code>. Ponlo en <code>[wsl2]</code>, corre <code>wsl --shutdown</code> en PowerShell, y vuelve a subir la casa. Si mirrored no levanta en tu Windows, NAT funciona igual: red.ps1 lo resuelve con portproxy.",
))

G.append(dict(n=4, id="puertas", titulo="Las puertas, vistas desde los dos lados",
    objetivo="alcance() y auditar(): qué alcanza cada puerto según la laptop, y si coincide con lo que vio tu Mac → puertas.json y puertas.md. Y en la laptop: la sonda y la prueba de internet.",
    conceptos=["sonda", "escuchar", "perfil", "maestra"],
    explica="<code>alcance()</code> razona como un paquete que llega de tu red al puerto. ¿Alguien escucha? Si nadie: «cerrado». ¿Solo en 127.0.0.1? «laptop». ¿En 0.0.0.0? Entonces depende del firewall. "
            "En mirrored: ¿la red está en Private y hay una regla de Hyper-V activa que deja entrar ese puerto en ese perfil? (o Hyper-V deja todo por omisión). En NAT: ¿hay reenvío Y una regla de Windows? Cada respuesta trae su porqué. "
            "<code>auditar()</code> pone junto lo que dice la laptop, lo que vio tu Mac y lo que pide <code>PUERTAS</code>: bien si las tres coinciden. Si la laptop dice «laptop» pero tu Mac lo abrió, hay otra cosa en ese puerto, o una regla vieja: se busca, no se elige una vista. "
            "<code>revisar()</code> viene hecho. Suma las nueve pruebas con y sin llave de la sonda, los <b>avisos</b> (una regla que abre un puerto de la casa en perfiles que no son Private, con el comando para arreglarla) y si la maestra está en tu Mac. "
            "<b>Internet</b> no lo puede probar ningún script desde tu casa. Lo pruebas tú: en la página del router, que no haya reenvío de puertos (<i>port forwarding</i>) y que UPnP (lo que deja a un programa pedirle al router que abra un puerto él solo) esté apagado o sin reglas. Y con el celular <b>en datos móviles</b>, <code>http://&lt;la IP pública de tu casa&gt;:4000</code> no contesta. Lo anotas en la bitácora.",
    codigo=[{"lang": "python", "path": "pipeline/puertas.py", "code": funciones("pipeline/puertas.py", ["alcance", "auditar"]),
             "nota": "<code>_local</code>, <code>leer_red</code>, <code>avisos</code>, <code>pruebas_http</code>, <code>markdown</code>, <code>revisar</code> y <code>main</code> vienen hechos."}],
    comandos=[
        cmd("python3 pipeline/puertas.py", PUERTAS, "En tu Mac, con las MUESTRAS (lo dice la última línea)."),
        cmd("sed -n \"/^## Avisos/,\\$p\" puertas.md", L("p4 md"), "El aviso de la MUESTRA: la regla de SSH de la estación 2 abre en todos los perfiles. El arreglo es una línea, como administrador."),
        cmd(PY("pc nat"), L("pc nat"), "La misma revisión con la MUESTRA de Windows 10 (NAT): el 4000 y el 9400 llegan por el reenvío y la regla de Windows."),
        cmd(f"{V} puertas", L("p4 verificar")),
        laptop("m8 sonda", "bash mac/traer.sh sonda\npython3 pipeline/puertas.py",
               "En tu Mac, con lo de tu laptop en <code>entrada/</code> (segundos). Lo que deberías ver: 2222, 4000 y 9400 abiertos; 8000 y 5432 cerrados; las nueve pruebas como se esperan, <code>maestra_en_mac: false</code>, y en <code>puertas.py</code> las cinco filas con ✓."),
        laptop("m8 internet", "# en la página de tu router (casi siempre http://192.168.1.1 o la que diga la etiqueta del router):\n#   reenvío de puertos (port forwarding / virtual server): vacío · UPnP: apagado o sin reglas\n# en el celular, con el Wi-Fi APAGADO (datos móviles): http://<la IP pública de tu casa>:4000/health/liveliness → no carga",
               "A mano: tu router y tu celular. La IP pública de tu casa la dice la página del router (WAN). Anota en la bitácora lo que viste: es la parte del criterio que ningún script mide."),
    ],
    verifica="<code>verificar.py puertas</code> en verde: escuchas, reglas, alcance en nueve casos (mirrored, NAT, red Pública, Hyper-V que deja todo), auditar con las dos vistas, y las MUESTRAS con todo bien y el aviso de SSH.",
    ojo="Si desde tu Mac un puerto sale cerrado y la laptop dice «red», casi siempre es una de tres: la red de Windows en Pública, tu Mac en la red de invitados del router (otra subred), o el aislamiento de clientes del Wi-Fi (AP isolation). La sonda no distingue cuál; <code>red-windows.txt</code> y la página del router sí.",
))

G.append(dict(n=5, id="carga", titulo="La carga del aula: por el túnel y por la red",
    objetivo="resumir() y comparar(): cada tanda resumida (errores, percentiles del TTFT, status) y el sobrecosto de la red contra el criterio. Y la carga real con mac/carga.sh.",
    conceptos=["sobrecosto", "rpm", "fila"],
    explica="<code>mac/carga.sh</code> corre la carga del aula (las 48 preguntas de la estación 6, 256 tokens, temperatura 0) en cinco tandas seguidas. "
            "<b>Directo</b>: por el túnel de SSH, como en las estaciones 6 y 7. Es la vara del mismo día. "
            "<b>Red</b>: por la IP de la laptop, el gateway y la llave del aula, con las mismas personas. "
            "Antes de cada una, esa misma tanda una vez sin anotar: <b>calentar</b>. En el ensayo de tu Mac, sin calentar, la primera tanda salió más lenta que la segunda: el motor estaba en frío. "
            "Y una lección del mismo ensayo: la <b>primera ola</b> (todas las personas llegan juntas) cambia de una tanda a otra. En dos corridas salió en ≈ 110 y ≈ 320 ms por el túnel, y en ≈ 375 y ≈ 125 por el gateway. Con pocas preguntas, el p95 es esa ola, así que una diferencia chica (o negativa) es ruido: se corre otra vez y se mira si el signo se sostiene. "
            "<b>Fila</b>: el doble de personas por el gateway. Las de más esperan en la <b>fila</b> del motor. Si alguna recibe 429, fue el <b>tope por minuto</b> del gateway: no hizo fila, rechazó. "
            "<code>resumir()</code> cuenta errores y status (también el 0: sin respuesta) y saca los percentiles del TTFT solo de las buenas. "
            "<code>comparar()</code> calcula el <b>sobrecosto</b> (TTFT p95 por la red − directo) y junta las razones por las que no cumple: la raya, el sobrecosto, errores en la red o en la fila (diciendo si fueron 429), una tanda que falta, u otra huella del criterio. "
            f"Con la MUESTRA: directo {M_D95} ms, red {M_R95} ms, suma <b>{M_SOBRE} ms</b>; la fila, {M_F95} ms de p95 y cero errores. En el ensayo de tu Mac (4 a la vez, 12 preguntas): directo {ENS_D95} ms y por el gateway {ENS_R95} ms ({ENS_SOBRE:+.1f} ms: ruido de la primera ola).",
    codigo=[{"lang": "python", "path": "pipeline/informe.py", "code": funciones("pipeline/informe.py", ["resumir", "comparar"]),
             "nota": "Solo estas dos; <code>veredicto</code>, en el paso 7."},
            archivo("mac/carga.sh", "bash", "Viene en el kit; corre en tu Mac contra la laptop.", base=KIT)],
    comandos=[
        cmd(PY("pc sobrecosto"), L("pc sobrecosto"), "En tu Mac."),
        cmd(PY("p5 carga"), L("p5 carga"), "La carga de MUESTRA: tres tandas, cada una con su URL."),
        cmd(PY("pc comparar"), L("pc comparar"), "Tus dos funciones sobre la MUESTRA."),
        cmd(f"{V} informe", L("p5 verificar"), "Con <code>resumir</code> y <code>comparar</code> escritas, el check llega hasta <code>veredicto</code>: es lo esperado."),
        laptop("m8 carga", "bash mac/carga.sh",
               "En tu Mac contra la laptop (≈ 6 min; cierra antes en Windows lo que use la GPU). Lo que deberías ver: dos «calentamiento (no se anota)», y las tres tandas con «N/N bien (status [200])». Los TTFT son lo que se mide: no hay cifra esperada. Si lo que suma la red sale chico o negativo, corre <code>carga.sh</code> otra vez."),
    ],
    verifica="<code>verificar.py informe</code> pasa de <code>resumir</code> (percentiles de las buenas, status como texto) y <code>comparar</code> (siete casos: el sobrecosto, la raya, 429 en la fila, una tanda que falta, otra huella) y se detiene en <code>veredicto</code>, el paso 7.",
    ojo="Si «red» sale más rápida que «directo», no es magia: faltó calentar, o el túnel de SSH estorba más que el gateway. Y si la fila trae 429, sube <code>AULA_RPM</code> ANTES de medir otra vez… o mejor, pregúntate por qué la clase hace más preguntas por minuto de las que la GPU contesta.",
))

G.append(dict(n=6, id="arranque", titulo="El corte de luz: el arranque y dos relojes",
    objetivo="eventos(), linea() y cumple(): la línea de tiempo del simulacro con los eventos de la Mac y de la laptop (y su desfase), el nivel de arranque y el criterio → arranque.md. Y en la laptop: la tarea, Autologon, el BIOS y el simulacro.",
    conceptos=["restart", "bios-ac", "relojes", "vigilar"],
    explica="Después de un corte, la laptop vuelve en una <b>cadena</b> de piezas. Cada una tiene que arrancar sola: "
            "(1) <b>Prende</b>: sola, si el BIOS tiene «prender al volver la corriente» (en las HP de consumo casi nunca está; «Wake on AC» despierta de suspensión, no de apagada); si no, alguien aprieta el botón. "
            "(2) <b>Windows inicia sesión solo</b>: Autologon de Sysinternals. Escribes tu contraseña ahí, y queda guardada como <i>secreto LSA</i> (el cajón de Windows para credenciales), que un administrador de la laptop puede leer. Autologon no revisa que la contraseña sea la buena: si la escribes mal, la laptop se queda en la pantalla de inicio y la cadena se detiene ahí. "
            "(3) <b>La tarea</b> <code>Dojo-Casa-Arranque</code>, «al iniciar sesión», corre <code>al-iniciar.ps1</code>. Arranca Ubuntu con <code>C:\\Program Files\\WSL\\wsl.exe</code>, rehace el reenvío si es NAT y bloquea la pantalla. No va «al arrancar»: esa corre en la sesión 0, y las notas de WSL dicen que desde ahí no arranca. "
            "(4) <b>En Ubuntu</b>, <code>al-arrancar.sh</code> espera a Docker. Docker levanta lo que tenía arriba (<code>restart: unless-stopped</code>). El script anota cuándo contestan el motor y el gateway, y se queda en <code>sleep infinity</code> para que WSL no apague Ubuntu: según la documentación de WSL, un servicio de systemd (Docker) no basta para mantenerlo vivo. Además, <code>.wslconfig</code> lleva <code>instanceIdleTimeout=-1</code> (documentado: no apagar Ubuntu por estar quieto) y, en Windows 11, <code>vmIdleTimeout=-1</code> (este -1 no viene en la documentación: lo pide un mantenedor de WSL en GitHub). "
            "<code>mac/apagon.sh</code> te dice qué hacer (desconectar, esperar, conectar, apretar el botón si hace falta) y anota lo que ve tu Mac cada 5 s. La laptop anota su lado en <code>arranques/</code>. Cada lado anota con su reloj; el <b>desfase</b> se mide antes de empezar. "
            "<code>eventos()</code> lee las líneas con su hora y zona. <code>linea()</code> pone las dos listas en un reloj (el de la laptop), saca los tramos, el total (de que prendió a la primera respuesta, en el reloj de la Mac), el nivel (sola, con-boton o a-mano) y lo que falta. <code>cumple()</code> lo juzga con el criterio, incluido que <b>Prometheus</b> haya visto la caída. "
            f"Con la MUESTRA: {M_TOTAL} s, {M_NIVEL}.",
    codigo=[{"lang": "python", "path": "pipeline/arranque.py", "code": funciones("pipeline/arranque.py", ["eventos", "linea", "cumple"]),
             "nota": "<code>desfase</code>, <code>meta</code>, <code>revisar</code>, <code>markdown</code> y <code>main</code> vienen hechos."},
            archivo("windows/arranque.ps1", "text", "Viene en el kit; corre en Windows como administrador.", base=KIT),
            archivo("windows/al-iniciar.ps1", "text", "Viene en el kit; lo corre la tarea programada.", base=KIT),
            archivo("laptop/al-arrancar.sh", "bash", "Viene en el kit; lo corre al-iniciar.ps1 dentro de Ubuntu.", base=KIT)],
    comandos=[
        cmd(PY("pc relojes"), L("pc relojes"), "En tu Mac."),
        cmd("cat entrada/apagon/mac.txt; echo; cat entrada/apagon/laptop.txt", L2("p6 apagon"), "El simulacro de MUESTRA: lo que vio la Mac y lo que anotó la laptop, cada uno con su reloj. Los tiempos son inventados."),
        cmd("grep -n \"AtLogOn\\|RunLevel\\|ExecutionTimeLimit\\|instanceIdleTimeout\\|vmIdleTimeout\" windows/arranque.ps1 | cut -c1-160\ngrep -n \"wsl.exe\\|LockWorkStation\" windows/al-iniciar.ps1 | cut -c1-160\ntail -n 3 laptop/al-arrancar.sh\ngrep -c \"restart: unless-stopped\" casa/compose.yaml",
            L("p6 scripts"), "Las piezas de la cadena, en los scripts."),
        cmd("python3 pipeline/arranque.py", ARR, "Con la MUESTRA."),
        cmd("sed -n '/^### prometheus/,$p' corridas/mac-ensayo/apagon-mac.txt", L2("p6 ensayo"), "El simulacro del ensayo de tu Mac (el gateway parado 45 s, sin cortar nada): real, y Prometheus vio la caída."),
        cmd(f"{V} arranque entrada", L("p6 verificar")),
        {"code": f"{PS}arranque.ps1 -Accion instalar\n{PS}arranque.ps1 -Accion leer", "donde": "propia", "salida": de_laptop("w8 arranque"),
         "nota": "En Windows, como administrador (segundos). Lo que deberías ver: «tarea Dojo-Casa-Arranque: al iniciar sesión de …», el <code>.wslconfig</code> con <code>instanceIdleTimeout=-1</code> (y <code>vmIdleTimeout=-1</code> en Windows 11), y en <code>leer</code> el estado de la tarea, AutoAdminLogon, las horas activas y la nota del BIOS."},
        {"code": "# 1) Autologon de Sysinternals: learn.microsoft.com/sysinternals/downloads/autologon → ábrelo, escribe tu usuario y contraseña, Enable\n# 2) Horas activas: Configuración → Windows Update → Opciones avanzadas → Horas activas (hasta 18 h: el horario de clase)\n# 3) El BIOS: reinicia, F10 al prender (HP) → busca «After Power Loss», «AC Power Recovery» o parecido; si existe, «Power On»\nwsl --shutdown",
         "donde": "propia", "salida": de_laptop("w8 a-mano"),
         "nota": "A mano, en la laptop. Autologon es de Microsoft (Sysinternals); la contraseña la escribes tú ahí, no en el chat. Lo del BIOS solo se mira: si no existe la opción, el nivel será «con-boton». Al final, <code>wsl --shutdown</code> en PowerShell apaga Ubuntu, para probar que la tarea lo levanta."},
        laptop("m8 apagon", "bash mac/apagon.sh",
               "En tu Mac (≈ 10 min más lo que tarde la laptop). Te va diciendo: desconecta el cable, espera, conéctalo, ¿prendió sola o apretaste el botón?, ¿alguien tocó la laptop? Lo que deberías ver: «cae», «vuelve-luz», «prende», «ssh-abierto», «gateway-abierto», «primera-respuesta» y si Prometheus vio la caída."),
        laptop("m8 apagon-traer", "bash mac/apagon.sh traer\npython3 pipeline/arranque.py",
               "En tu Mac. Trae <code>arranques/ultimo.txt</code> de la laptop (el de ESTE arranque) a <code>entrada/apagon/laptop.txt</code>, y tu línea de tiempo: cada tramo con sus segundos. El tramo más largo dice qué se come el tiempo."),
    ],
    verifica="<code>verificar.py arranque entrada</code> en verde: eventos con zona, la línea con dos relojes, el nivel en cuatro casos, cumple con cinco razones, la MUESTRA en 141 s con el botón, y que <code>laptop.txt</code> sea del mismo simulacro que <code>mac.txt</code>.",
    ojo="Si la tarea aparece como ejecutada y Ubuntu no arranca, revisa <code>C:\\dojo-casa\\al-iniciar.log</code>: casi siempre es la tarea «al arrancar» en vez de «al iniciar sesión», o el <code>wsl.exe</code> de System32 en vez del de Program Files. Y si Windows Update reinicia la laptop en la noche, no pasa nada: es un «corte» más, y todo vuelve solo.",
))

G.append(dict(n=7, id="veredicto", titulo="El veredicto, y Prometheus mirando",
    objetivo="veredicto(): las tres partes del criterio (puertas, carga, arranque) con sus razones → informe.json e informe.md. Y Prometheus en tu Mac, leyendo la casa.",
    conceptos=["vigilar", "sonda", "sobrecosto"],
    explica="<code>veredicto()</code> junta las tres partes. <b>Puertas</b>: cada fila de <code>puertas.json</code> que no coincide, cada prueba con llave que no dio lo esperado, y la maestra en tu Mac. <b>Carga</b>: las razones de <code>comparar()</code>. <b>Arranque</b>: las de <code>cumple()</code>. "
            "Si una parte falta (no corriste <code>puertas.py</code> o el simulacro), la razón dice qué correr. La casa está <b>lista</b> solo con las tres bien. "
            "Prometheus, en tu Mac, sigue leyendo la casa cada 15 s con su propia llave, que solo lee, en <code>http://127.0.0.1:9980</code>. Tiene cuatro reglas de alerta: la laptop apagada (<code>up == 0</code> por 1 min), el motor caído, la GPU caliente (≥ 85 °C por 5 min, el supuesto de la estación 7) y la fila larga (más de 4 esperando). "
            "Si tu Mac duerme, Prometheus también: es para ver la casa mientras trabajas, no un monitoreo de 24 h.",
    codigo=[{"lang": "python", "path": "pipeline/informe.py", "code": funciones("pipeline/informe.py", ["veredicto"]), "nota": "<code>markdown()</code> y <code>main()</code> vienen hechos."},
            archivo("mac/prometheus/reglas.yml", "yaml", "Viene en el kit.", base=KIT)],
    comandos=[
        cmd("python3 pipeline/informe.py", INFORME, "Con las MUESTRAS (lo dice la última línea)."),
        cmd("cat informe.md", L("p7 md"), "El informe: la tabla de las tres tandas, lo que suma la red, y las tres partes."),
        cmd("grep -E \"^ +- alert:|^ +expr:|^ +for:\" mac/prometheus/reglas.yml", L("p7 reglas"), "Las cuatro alertas."),
        cmd(f"{V} informe criterio listo", L("p7 verificar")),
        laptop("m8 vigilar", "bash mac/traer.sh vigilar\ncurl -s http://127.0.0.1:9980/api/v1/targets | python3 -c \"import json,sys; [print(t['labels']['job'], t['health']) for t in json.load(sys.stdin)['data']['activeTargets']]\"",
               "En tu Mac. Lo que deberías ver: <code>gateway up</code>, <code>laptop up</code> y <code>prometheus up</code>. Ábrelo: <code>open http://127.0.0.1:9980/alerts</code>."),
        cmd("python3 pipeline/informe.py && python3 verificar.py", de_laptop("m8 verificar"), "En tu Mac, con todo lo tuyo en <code>entrada/</code>: los 10 checks, y <code>listo</code> diciendo «tu laptop».", donde="propia"),
        cmd(V, L("final verificar"), "Con las MUESTRAS en entrada/ y tu ensayo: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> en verde: <code>listo</code> dice de dónde salió (tu laptop o MUESTRAS), el motor, cuánto suma la red y cómo vuelve después de un corte.",
    ojo="Si la casa sale «todavía no» por una sola razón, arregla esa y vuelve a correr SOLO lo que la mide (la sonda, la carga o el simulacro). Y el criterio no se mueve para que pase. Después, si vas a usar la laptop para otra cosa que quiera el 4000 (por ejemplo, la entrega de IA Privada 8, que en WSL levanta su propio gateway en el 4000 y su Prometheus en el 9090), baja la casa primero: <code>ssh laptop-dojo 'bash ~/dojo/casa/laptop/casa.sh bajar'</code> y, en Windows como administrador, <code>arranque.ps1 -Accion quitar</code>. Si no, la tarea la vuelve a subir en el siguiente inicio de sesión y los dos pelean por el puerto.",
))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Lo de la laptop (<code>entrada/</code>), tus llaves (<code>secretos/</code>), tu ensayo (<code>corridas/</code>), el GGUF, <code>caso.env</code>, <code>CRITERIO.md</code> y los scripts no se tocan. La casa en la laptop sigue arriba.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu laptop, de tu Mac o de una muestra, y dicho cuál: una muestra no es tu laptop, y tu Mac no es la laptop.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: las preguntas intactas, las muestras, LiteLLM 1.111.0, el motor solo en la laptop y Postgres cerrado.", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts sanos: lo que vuelve solo, Postgres sin publicar, la regla solo Private, la tarea al iniciar sesión, la maestra que no viaja.", "check": "scripts"},
        {"n": 3, "objetivo": "Lo de la laptop en entrada/: las decisiones de la 6 y la 7, la red de Windows y de WSL, la sonda, la carga y un simulacro (del mismo arranque).", "check": "entrada"},
        {"n": 4, "objetivo": "El plan: el motor de las estaciones 6 y 7, cada servicio publicado según PUERTAS, y casa/casa.env.", "check": "plan", "pista": "¿Qué dirección deja que solo la laptop alcance un puerto?"},
        {"n": 5, "objetivo": "Las puertas: quién escucha, qué reglas aplican, qué alcanza cada puerto, y si coincide con lo que vio tu Mac.", "check": "puertas", "pista": "En mirrored, ¿qué firewall decide: el de Windows o el de Hyper-V?"},
        {"n": 6, "objetivo": "La carga: cada tanda resumida, el sobrecosto de la red, y el veredicto de tres partes.", "check": "informe", "pista": "¿Contra qué se compara la red: la estación 6 o lo directo del mismo día?"},
        {"n": 7, "objetivo": "El arranque: dos relojes en una línea de tiempo, el nivel y el criterio.", "check": "arranque", "pista": "Antes de restar la hora de la laptop y la de la Mac, ¿qué falta?"},
        {"n": 8, "objetivo": "El criterio: CRITERIO.md y caso.env dicen lo mismo, y la carga y el simulacro se midieron con él.", "check": "criterio"},
        {"n": 9, "objetivo": "El ensayo en tu Mac: la casa entera en Docker Desktop → corridas/mac-ensayo/.", "check": "mac"},
        {"n": 10, "objetivo": "El plan, las puertas, el arranque y el informe de lo que hay hoy en entrada/.", "check": "listo"},
    ],
}

# ---------------------------------------------------------------- fallas
def historia(falla_: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla_} romper") + "\n")


def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, arreglo, confirma=None):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · ([^\n]*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(confirma_code, confirma if confirma is not None else F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check):
    return num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} sintoma"))


e["fallas"] = [
    falla("motor-en-la-red", "publicar", "mundo",
          f"Desde cualquier equipo de la casa se le puede preguntar al motor sin llave, y el gateway no cuenta nada. <code>verificar.py mundo</code> dice: {sint('motor-en-la-red', 'mundo')}",
          ["el gateway dejó de pedir llave", "PUERTAS dice que el 8000 es «red» y plan.py publicó el motor en 0.0.0.0", "la regla del firewall abre todos los puertos"],
          "grep -n \"^PUERTAS\" caso.env\npython3 pipeline/plan.py | head -1\ngrep -n \"MOTOR_PUBLICA\" casa/casa.env",
          "<code>PUERTAS=…,8000:laptop,…</code> en <code>caso.env</code>, <code>python3 pipeline/plan.py</code> y llevarlo a la laptop (<code>mac/traer.sh kit</code> y <code>casa.sh subir</code>). El motor no pide llave: quien lo alcance usa la GPU sin tope y sin registro. Para probar desde la Mac está el túnel. Y el criterio se midió con el mapa de antes: la huella ya no coincide."),
    falla("regla-cualquier-red", "perfil", "scripts",
          f"«Con Private no funcionaba, con Any sí.» Ahora la laptop abre el 4000 en cualquier red. <code>verificar.py scripts</code> dice: {sint('regla-cualquier-red', 'scripts')}",
          ["la regla de Hyper-V no sirve en mirrored", "la red de la casa estaba como Pública y alguien abrió la regla a todos los perfiles en vez de cambiar la red", "el router bloquea el 4000"],
          "grep -n \"\\-Profiles\\? \" windows/red.ps1 | cut -c1-140",
          "<code>-Profiles Private</code> otra vez en <code>windows/red.ps1</code>, y <code>red.ps1 -Accion abrir</code> como administrador. Si no funcionaba con Private, la red de tu casa estaba como Pública: <code>Set-NetConnectionProfile -InterfaceAlias &lt;la de red.txt&gt; -NetworkCategory Private</code>. La regla en Any abre la laptop también en el café."),
    falla("tarea-al-arrancar", "restart", "scripts",
          f"Después del simulacro, la tarea aparece como ejecutada, pero Ubuntu nunca arranca y la Mac se rinde. <code>verificar.py scripts</code> dice: {sint('tarea-al-arrancar', 'scripts')}",
          ["Docker no tiene restart: unless-stopped", "la tarea corre «al arrancar», en la sesión 0, y desde ahí WSL no arranca", "Autologon no guardó la contraseña"],
          "grep -n \"New-ScheduledTaskTrigger\\|-LogonType\" windows/arranque.ps1 | cut -c1-140",
          "<code>New-ScheduledTaskTrigger -AtLogOn -User $usuario</code> otra vez en <code>windows/arranque.ps1</code>, y <code>arranque.ps1 -Accion instalar</code>. Las distros de WSL son de cada usuario: se arrancan desde su sesión. Por eso Autologon y la tarea al iniciar sesión, no un servicio de Windows."),
    falla("maestra-viaja", "maestra", "scripts",
          f"«Así creo llaves desde la Mac sin entrar a la laptop.» Ahora la maestra viaja en cada <code>traer.sh llaves</code>. <code>verificar.py scripts</code> dice: {sint('maestra-viaja', 'scripts')}",
          ["la llave del aula no alcanza para la carga", "traer.sh llaves copia también la maestra a la Mac", "Prometheus necesita la maestra para leer /metrics"],
          "grep -n \"for f in\" mac/traer.sh | cut -c1-140\nls secretos/",
          "Quitar <code>maestra</code> del <code>for</code> de <code>mac/traer.sh llaves</code>, y borrar <code>secretos/maestra</code> de tu Mac si llegó a copiarse (<code>rm secretos/maestra</code>). La maestra crea, borra y ve todo: no sale de la laptop. Para administrar, <code>ssh laptop-dojo</code> y <code>casa.sh llaves</code>.",
          confirma=F("maestra-viaja confirma")),
    falla("raya-despues", "relojes", "criterio",
          f"<code>arranque.md</code> ya no se queja de los 8 minutos, sin cambiar nada en la laptop. <code>verificar.py criterio</code> dice: {sint('raya-despues', 'criterio')}",
          ["la laptop arrancó más rápido", "alguien subió ARRANQUE_MAX_MIN después de ver el simulacro", "arranque.py resta mal el desfase"],
          "grep -n \"^ARRANQUE_MAX_MIN\" caso.env\ngrep -n \"ARRANQUE_MAX_MIN=5\" CRITERIO.md | cut -c1-120\ngrep -o \"criterio_sha256=[0-9a-f]\\{12\\}\" entrada/apagon/mac.txt",
          "<code>ARRANQUE_MAX_MIN=5</code>, lo que dice <code>CRITERIO.md</code>, y <code>arranque.py</code> e <code>informe.py</code> otra vez. El simulacro guardó la huella del criterio con el que se midió: moverlo después lo deja fuera. Si 5 minutos de verdad no alcanzan, <code>arranque.md</code> dice qué tramo se come el tiempo; se ataca ese, o se reescribe <code>CRITERIO.md</code> con fecha y por qué, y se mide otra vez."),
    falla("arranque-de-otro-dia", "relojes", "entrada",
          f"La línea de tiempo dice que Windows arrancó un día antes de que se fuera la luz. <code>verificar.py entrada</code> dice: {sint('arranque-de-otro-dia', 'entrada')}",
          ["el reloj de la laptop está mal", "laptop.txt es de otro arranque (Windows Update reinició antes de traerlo)", "el desfase de los relojes se midió mal"],
          "grep \" cae \" entrada/apagon/mac.txt\ngrep \"windows-arranco\" entrada/apagon/laptop.txt\nls entrada/anteriores/",
          "El bueno está en <code>entrada/anteriores/</code>: de vuelta a <code>entrada/apagon/laptop.txt</code>, y <code>arranque.py</code> e <code>informe.py</code>. <code>arranques/ultimo.txt</code> es el ÚLTIMO arranque: tráelo justo después del simulacro (<code>apagon.sh traer</code>), antes de que la laptop vuelva a reiniciar. Cada lado trae su hora con zona: antes de restar, se revisa que hablen del mismo corte."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Un criterio de «lista para la casa» escrito antes de medir: puertas, carga por la red y arranque después de un corte, con una huella que delata si alguien lo movió.",
    "La laptop sirviendo a toda la red de tu casa por un gateway con llaves (aula, profe, Prometheus), con el motor y Postgres escondidos y la maestra en la laptop.",
    "La regla del firewall solo para la red Privada y solo desde tu subred (mirrored con Hyper-V, o NAT con reenvío), revisada desde la laptop y desde tu Mac, y nada expuesto a internet.",
    "Lo que suma la red al TTFT, medido contra el túnel el mismo día, y una fila que espera en vez de rechazar.",
    "Una cadena de arranque que vuelve sola después de un corte (BIOS o botón, Autologon, la tarea, WSL, Docker), con su línea de tiempo en dos relojes, y Prometheus que la vio caer.",
]

e["repaso"] = {
    "memo": "<b>La casa en una servilleta.</b> El motor no pide llave: escucha en 127.0.0.1 y nadie de la red lo ve. El gateway (LiteLLM) sí pide llave: escucha en 0.0.0.0:4000 con tres llaves (aula con tope por minuto, profe, Prometheus de solo lectura); la maestra no sale de la laptop. Postgres no se publica. "
            "En Windows 11, WSL mirrored + una regla de Hyper-V (-Profiles Private, -RemoteAddresses tu subred); en Windows 10, portproxy + una regla de Windows (Private, LocalSubnet). Si la red de tu casa es Pública, se cambia la red, no la regla. "
            "Se revisa desde la laptop (quién escucha, el firewall) y desde la Mac (la sonda): tienen que coincidir. Internet: router sin reenvíos y el celular en datos. "
            "Después de un corte: BIOS o botón → Autologon → tarea al iniciar sesión → WSL → Docker con restart: unless-stopped. Dos relojes: se resta el desfase. Y Prometheus tiene que ver la caída.",
    "trampa": "Lo que parece cierto y no lo es: que el firewall basta y la dirección en la que escucha da igual, que abrir la regla a Any «arregla» la red, que la tarea «al arrancar» levanta WSL, que copiar la maestra a la Mac es práctico, que un 429 es una fila, que la red se compara contra la estación 6, y que se vale mover la raya después de esperar a que vuelva la laptop.",
    "entrevista": [
        {"q": "Tienes un servidor de modelos en una máquina de tu oficina. ¿Cómo lo abres a la red sin abrirlo al mundo?", "a": "El motor solo en loopback; delante, un gateway con API keys por cliente y rate limit, publicado en la interfaz de la LAN. Firewall de host con una regla solo para el perfil privado y solo desde la subred, nada de port forwarding en el router, y lo verifico desde fuera de la máquina: un probe desde otro equipo de la red y desde una red móvil."},
        {"q": "¿Por qué no basta con el firewall si el servicio escucha en 0.0.0.0?", "a": "Porque son dos capas y cualquiera puede fallar: alguien desactiva el firewall, una regla se abre de más, cambia el perfil de la red. Lo que no debe verse desde la red (el motor sin auth, la base con las keys) no se publica: escucha en 127.0.0.1 o solo en la red interna de los contenedores. Defensa en profundidad."},
        {"q": "Un rate limit por key devuelve 429. ¿Es lo mismo que una cola?", "a": "No. Un 429 rechaza al momento: el cliente tiene que reintentar. La cola la hace el motor (requests waiting): la petición espera su turno y termina bien, con más latencia. Por eso el rate limit va holgado (contra abusos) y la capacidad se maneja con la cola y con cuántos atiende a la vez."},
        {"q": "¿Cómo haces que un servicio en WSL vuelva solo después de un corte de luz?", "a": "Una cadena con cada eslabón probado: el BIOS (si tiene power-on-AC) o el botón; Autologon; una tarea programada al iniciar sesión (no al arranque: las notas de WSL dicen que desde la sesión 0 no arranca) que lanza wsl.exe; .wslconfig para que no se duerma; y Docker con restart: unless-stopped. Cada eslabón escribe su timestamp, y un simulacro real (jalar el cable) mide cuánto tarda y cuál se come el tiempo."},
        {"q": "Mides un incidente con logs de dos máquinas. ¿Qué cuidas?", "a": "Que los relojes no coinciden: mido el offset antes (o uso NTP y lo registro), guardo cada timestamp con zona, y antes de restar reviso que los dos logs sean del mismo evento. Si no, los tramos cortos salen mal o negativos."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/gpu-casa-red/CLAUDE.md",
    "guiado": "content/estaciones/gpu-casa-red/prompts/guiado.md",
    "solo": "content/estaciones/gpu-casa-red/prompts/solo.md",
    "romper_ayuda": "content/estaciones/gpu-casa-red/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/gpu-casa-red/prompts/romper-solo.md",
}

(APP / "content/estaciones/gpu-casa-red.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
pend = sum(1 for g in G for x in g["comandos"] if x.get("salida") is None)
print("ok", len(json.dumps(e, ensure_ascii=False)), "· salidas pendientes:", pend)
