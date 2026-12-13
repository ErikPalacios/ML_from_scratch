"""Arma content/estaciones/gpu-casa-calor.json con las salidas reales de probar.sh y probar-fallas.sh.

    GGUF_DIR=/ruta/modelos bash probar.sh /ruta/a7 && bash probar-fallas.sh /ruta/a7   # deja /ruta/a7.log y /ruta/a7-fallas.log
    python3 contenido.py /ruta/a7                                                     # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num(). Lo que
solo pasa en la laptop (registrador.sh y motor.sh por SSH, pl.ps1 en Windows) va con «donde: propia» y su salida sale
de corridas/laptop.log, o queda null hasta que el dueño corra la hoja de la fase A7 (docs/plan-dojo-gpu-casa-y-borde.md).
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
KIT = SOL.parent / "gpu-casa-calor"
APP = SOL.parent.parent
RUTA = str(CARPETA)
FALLAS_IDS = "fuente-wsl|pl-silencioso|corrida-corta|criterio-despues|registro-mezclado|reloj-mac"


def limpia(t: str) -> str:
    """Las rutas, el usuario y el nombre de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    t = re.sub(r"(\| \d{4}-\d\d-\d\dT[\d:]+-\d\d:\d\d \| )(?!OMEN-LAB)\S+", r"\1tu-mac", t)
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
    """Una sección del log que a su vez trae «### …» adentro (un registro): hasta la siguiente sección de probar.sh."""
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


V = "python3 verificar.py"
CASO = {k: v.split("#")[0].strip() for k, v in (l.split("=", 1) for l in (KIT / "caso.env").read_text().splitlines() if l and not l.startswith("#") and "=" in l)}
assert (CASO["DURACION_MIN"], CASO["MUESTREO_S"], CASO["VENTANA_S"], CASO["RETENCION_MIN_PCT"], CASO["TEMP_MAX_C"], CASO["AJUSTADA_A_LA_VEZ"]) == \
    ("20", "1", "30", "85", "85", "4"), CASO

# ---------------------------------------------------------------- las cifras, de los logs
PYV = L("p0 python")
MAC_CHIP = PYV.splitlines()[-1].strip()
CURVA = L("p3 curva")


def corrida(nombre: str) -> dict:
    b = num(r"## " + nombre + r" · (.*?)(?=\n## |\n→|\Z)", CURVA, 0)
    t = re.search(r"a los 10 s ([\d.]+) → minuto 1 ([\d.]+) → minuto 10 ([\d.]+) → minuto 20 ([\d.]+) · retiene ([\d.]+) % · los últimos 5 min, ([\d.]+)", b).groups()
    temp = re.search(r"reposo ([\d.]+) °C → máxima ([\d.]+) °C · p95 de los últimos 5 min ([\d.]+) °C", b).groups()
    reloj = re.search(r"Reloj de la GPU: ([\d.]+) MHz el minuto 1 → ([\d.]+) MHz", b).groups()
    return {"s10": t[0], "m1": t[1], "m10": t[2], "m20": t[3], "ret": t[4], "sost": t[5], "reposo": temp[0], "tmax": temp[1], "t95": temp[2],
            "reloj1": reloj[0].removesuffix(".0"), "reloj20": reloj[1].removesuffix(".0"), "frenos": num(r"Frenos [^:\n]*: ([^\n]*)", b), "config": num(r"· (\S+) con", b)}


B, VEN, AJ = corrida("base"), corrida("ventilada"), corrida("ajustada")
ENS = L("p5 ensayo")
ENS_PREG = num(r"carga\.json: (\d+/\d+) bien", ENS)
ENS_S = num(r"tokens en (\d+) s", ENS)
ENS_TOK = num(r"bien, ([\d,]+) tokens", ENS)
CONT = L("pc contadores")
CONT_TOT = num(r"toda la carga: contador ([\d.]+)", CONT)
PASOS_TOT = num(r"pasos × 4 ([\d.]+)$", CONT.splitlines()[-1])
CONT_VENT = [float(x) for x in re.findall(r"contador\s+([\d.]+) tokens/s", CONT)]
PASOS_VENT = [float(x) for x in re.findall(r"pasos × 4\s+([\d.]+)$", CONT, re.M)[:-1]]
ENS_CURVA = L("p5 curva")
ENS_S10 = num(r"a los 10 s ([\d.]+)", ENS_CURVA)
ENS_M1 = num(r"minuto 1 ([\d.]+)", ENS_CURVA)
EST = L2("p7 estable")
GANA = num(r"## La configuración estable\n\n\*\*(\w+)\*\*", EST)
PL = L2("p6 pl")
TEMPS = L2("p6 temperatura")
T_SLOW, T_SHUT, T_MAXOP = (num(rf"GPU {k} Temp\s+: (\d+) C", TEMPS) for k in ("Slowdown", "Shutdown", "Max Operating"))
SVG = L("p4 grafica")
SVG_PUNTOS = num(r"y (\d+) puntos", SVG)
assert GANA == "ventilada", GANA
FRIO_A6 = "187.5"
RAYA = num(r"85 % de [\d.]+ tokens/s = ([\d.]+)", L("pc raya"))

e = {
    "id": "calor", "patron": "llm", "rama": "gpu-casa", "etapa": "monitoreo", "num": 7,
    "titulo": "Calor y throttling", "nav": "Calor y throttling",
    "pregunta": "¿Aguanta la laptop 20 minutos de clase sin pausa? La curva de tokens/s contra minutos y contra temperatura, con un registrador que anota "
                "cada segundo con un solo reloj, por qué el límite de potencia no se cambia en una laptop, qué sí se puede cambiar, y la configuración "
                "estable elegida con un criterio escrito antes de medir.",
    "version": "2026-12-12",
}

e["mapa"] = {
    "resumen": "En la estación 6 mediste, en frío y en unos minutos, a cuántas personas atiende la laptop. Una clase dura más. Cuando una GPU trabaja sin pausa se calienta y gasta toda la potencia que le dejan; para protegerse, <b>baja su reloj</b> (<i>throttling</i>, «estrangularse»), y con el reloj bajan los tokens por segundo. "
               "Aquí la pones a trabajar <b>20 minutos sin pausa</b> con la carga del aula, tres veces: como la dejó la estación 6 (<b>base</b>), levantada para que respire (<b>ventilada</b>) y con menos personas a la vez (<b>ajustada</b>). Un <b>registrador</b> en la laptop anota cada segundo, con <b>un solo reloj</b>, lo que dice <code>nvidia-smi.exe</code> (temperatura, reloj, potencia y los <b>motivos de freno</b>) y el contador de tokens del motor. "
               "Con eso sacas la <b>curva</b>: tokens/s contra minutos y contra temperatura. Intentas cambiar el límite de potencia con <code>nvidia-smi -pl</code> y ves por qué en una laptop no se deja. Y con un <b>criterio escrito antes de medir</b> eliges la configuración <b>estable</b> que usa la estación 8. "
               "Primero todo en tu Mac, con <b>muestras</b> (registros con la forma exacta de los reales, escritos por un modelo térmico: no son de ninguna laptop) y un ensayo de verdad del contador; al final, la laptop. Cada término se explica en el paso donde se usa.",
    "entra": [
        "la decisión de la estación 6 (<code>informe.json</code>): qué motor y con cuántas personas a la vez",
        "la laptop como quedó en las estaciones 2 y 6 (<code>ssh laptop-dojo</code> desde tu Mac, Docker con la GPU, la imagen del motor y el GGUF ya bajados)",
        "acceso de administrador en Windows de la laptop, una vez (para el intento de <code>nvidia-smi -pl</code>)",
        "tu Mac, con Python 3.11 o más nuevo, <code>llama.cpp</code> de Homebrew y el GGUF de la estación 6 (≈ 2.5 GB)",
    ],
    "sale": [
        "<code>CRITERIO.md</code> leído antes de medir: qué es «estable» (retiene ≥ 85 %, p95 de temperatura ≤ 85 °C, cero errores) y cuál se queda",
        "<code>pipeline/curva.py</code> → <code>curva.md</code>: tokens/s a los 10 s y en los minutos 1, 10 y 20, temperatura, reloj y frenos de cada corrida",
        "<code>pipeline/grafica.py</code> → <code>curva.svg</code>: la curva dibujada sin matplotlib",
        "<code>pipeline/estable.py</code> → <code>estable.md</code>: lo que dijo <code>nvidia-smi -pl</code> (y si de verdad cambió algo) y la configuración estable para la estación 8",
    ],
    "escala": [
        {"que": "La carga", "ref": "una práctica de clase: el grupo pregunta sin parar durante la hora",
         "taller": "20 minutos de carga cerrada con las 48 preguntas del aula (las de la estación 6), sin pausa; en tu Mac, 90 s"},
        {"que": "Lo que se mide", "ref": "si la laptop escribe igual de rápido al final de la clase que al principio",
         "taller": "cada segundo: el contador de tokens del motor y lo que dice nvidia-smi.exe (temperatura, reloj, potencia, frenos), con el reloj de la laptop"},
        {"que": "La vara", "ref": "«que a los 20 min la laptop escriba al menos el 85 % de lo que escribía en el primer minuto» (el caso)",
         "taller": "retiene ≥ 85 %, p95 de la temperatura de los últimos 5 min ≤ 85 °C (supuesto) y cero errores, escrito en <code>CRITERIO.md</code> antes de medir"},
        {"que": "Lo que se cambia", "ref": "lo que un profesor puede cambiar sin abrir la laptop ni tocar el firmware",
         "taller": "dónde está la laptop (levantada o con base), cuántas personas a la vez (<code>-np</code>), el modo de energía de Windows a mano; el límite de potencia, solo se intenta"},
        {"que": "La GPU", "ref": "la RTX 2060 de laptop del laboratorio (Turing, sin batería)",
         "taller": f"la tuya. En tu Mac ({MAC_CHIP}), solo el contador de tokens; los registros de la laptop, MUESTRAS hasta que traigas los tuyos"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Las cuentas de servilleta antes de prender la laptop: dónde queda la raya del criterio en tokens/s, cómo se lee una máscara de frenos, por qué el contador de llama.cpp pide ventanas largas, y cómo se lleva un número a un pixel. "
             "Cada una con la referencia y con lo de tu Mac (o con las muestras del kit, hasta que traigas lo de tu laptop).",
    "cuentas": [
        {"id": "raya", "pregunta": "Si en frío escribe 187.5 tokens/s, ¿cuánto tiene que escribir en el minuto 20?",
         "formula": "raya = tokens/s del minuto 1 de esa misma corrida × RETENCION_MIN_PCT ÷ 100",
         "ref": {"cuenta": f"85 % de {FRIO_A6} (lo de la estación 6 en frío, una MUESTRA)", "valor": f"{RAYA} tokens/s"},
         "taller": {"cuenta": f"la MUESTRA base: minuto 1 {B['m1']}, minuto 20 {B['m20']}", "valor": f"retiene {B['ret']} %: no pasa, por poco"},
         "decide": "La raya se compara contra el minuto 1 de la MISMA corrida, no contra la estación 6: otro día, otro cuarto. Y se fija antes de ver la curva.",
         "conceptos": ["retencion", "criterio"],
         "comprueba": cmd(PY("pc raya"), L("pc raya"), "En tu Mac."), "confirma": "Paso 3: <code>retencion_pct</code> en <code>curva.md</code>."},
        {"id": "frenos", "pregunta": "El registro dice 0x0000000000000024. ¿Qué frenos están prendidos?",
         "formula": "una máscara: cada bit, un motivo. 0x24 = 0x20 + 0x4; se prueba cada bit con «máscara AND bit»",
         "ref": {"cuenta": "0x24 en binario: 0010 0100", "valor": "0x4 sw_power_cap (el límite de potencia) y 0x20 sw_thermal_slowdown (el calor)"},
         "taller": {"cuenta": "la MUESTRA base, en qué % de la carga estuvo prendido cada uno", "valor": B["frenos"]},
         "decide": "No basta con «se frenó»: el bit dice por qué. 0x4 solo = llegó a su límite de watts (normal en una laptop); 0x20 = se calentó; 0x8 o 0x80 con la GPU fría = sospecha de la alimentación.",
         "conceptos": ["mascara", "sw-power-cap", "thermal"],
         "comprueba": cmd(PY("pc frenos"), L("pc frenos"), "En tu Mac."), "confirma": "Paso 2: <code>frenos()</code>."},
        {"id": "saltos", "pregunta": "El contador de llama.cpp sube de una respuesta en una respuesta. ¿Qué tan larga tiene que ser la ventana?",
         "formula": "error de una ventana ≈ ± una respuesta ÷ duración de la ventana = ± tokens por respuesta ÷ segundos",
         "ref": {"cuenta": "respuestas de ≈ 200 tokens a 187.5 tokens/s", "valor": "10 s: ±20 tokens/s (±11 %); 60 s: ±3.3 (±2 %)"},
         "taller": {"cuenta": f"el ensayo real de tu Mac, en ventanas de 10 s", "valor": f"el contador salta entre {min(CONT_VENT):.0f} y {max(CONT_VENT):.0f} tokens/s; los pasos × 4, entre {min(PASOS_VENT):.0f} y {max(PASOS_VENT):.0f}"},
         "decide": "Para el criterio, minutos enteros con el contador de tokens. Para el punto de 10 s, el contador de pasos × lugares, que sube en cada paso.",
         "conceptos": ["contador", "ventana"],
         "comprueba": cmd(PY("pc saltos"), L("pc saltos"), "En tu Mac."), "confirma": "Paso 5: el ensayo de tu Mac, ventana por ventana."},
        {"id": "escala", "pregunta": "En un SVG de 300 pixeles de alto, ¿dónde va 187.5 tokens/s si el eje va de 0 a 200?",
         "formula": "pixel = p0 + (dato − d0) ÷ (d1 − d0) × (p1 − p0); en un SVG la y crece hacia abajo, así que p0 es el de abajo",
         "ref": {"cuenta": "de [0, 200] a [340, 40]", "valor": "0 → 340, 100 → 190, 187.5 → 58.8"},
         "taller": {"cuenta": "tu <code>curva.svg</code> con las MUESTRAS", "valor": f"{SVG_PUNTOS} puntos en la dispersión: uno por ventana de 30 s de cada corrida"},
         "decide": "Con una función de 3 líneas dibujas cualquier eje; el SVG es texto que el navegador entiende. Sin matplotlib, el kit sigue sin venv.",
         "conceptos": ["svg"],
         "comprueba": cmd(PY("pc escala"), L("pc escala"), "En tu Mac."), "confirma": "Paso 4: <code>escala()</code> y <code>ruta()</code>."},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("throttling", "La GPU se frena sola", "throttling, clock event reasons",
      "La GPU baja su reloj para no pasar de su límite de potencia o de temperatura. Menos reloj, menos tokens/s. No es una falla: es su protección.",
      "Como un corredor que baja el ritmo para no desmayarse: sigue corriendo, más lento.",
      "Una laptop tiene poco disipador: después de minutos de carga casi siempre llega a algún límite. Lo que importa es cuánto baja y si se estabiliza.",
      "Medir 2 minutos en frío y prometer esa velocidad para toda la clase."),
    c("boost", "El reloj que sube y baja", "GPU Boost, clocks.sm, clocks.max.sm",
      "NVIDIA sube el reloj de la GPU mientras le sobren potencia y temperatura, y lo baja al llegar a un límite. clocks.sm es el de ahora; clocks.max.sm, el tope.",
      "Como el acelerador de un coche con limitador: acelera mientras el motor aguanta.",
      "Por eso la curva empieza alta y baja: en frío hay margen; caliente, no. El reloj del minuto 1 contra el del 20 dice cuánto perdió.",
      "Creer que el reloj máximo es el de trabajo: casi nunca se sostiene."),
    c("sw-power-cap", "Tope de potencia", "sw_power_cap (0x4), power.limit, power.draw",
      "El driver baja el reloj para no pasar de power.limit, los watts que le dejan a la GPU. power.draw es lo que gasta ahora (en Turing, instantáneo).",
      "Como un fusible inteligente: en vez de saltar, baja la luz para no pasar del amperaje.",
      "En una laptop es lo normal bajo carga: la GPU vive pegada a su límite. Si sale solo 0x4, no es el calor: es el límite de watts.",
      "Confundirlo con calor y comprar una base con ventilador para un tope que no es térmico."),
    c("thermal", "Freno por calor", "sw_thermal_slowdown (0x20), hw_thermal_slowdown (0x40)",
      "El de software baja el reloj al llegar a la Max Operating Temp; el de hardware, más fuerte (a la mitad o menos), al llegar a la Slowdown Temp.",
      "Como el termostato de un horno que baja la flama: primero suave, y si no basta, de golpe.",
      "Es el freno que sí cambia con la ventilación. Las temperaturas de tu tarjeta las da nvidia-smi -q -d TEMPERATURE; NVIDIA no publica las de la 2060 de laptop.",
      "Tomar las cifras de otra tarjeta, o de un foro, como si fueran las de la tuya."),
    c("mascara", "La máscara de frenos", "bitmask, clocks_event_reasons.active",
      "Un número en hexadecimal donde cada bit es un motivo: 0x1 sin trabajo, 0x4 potencia, 0x8 freno de hardware, 0x20 calor… Varios pueden estar prendidos a la vez.",
      "Como el tablero de un coche: cada foquito es un aviso, y pueden prenderse varios.",
      "Dice POR QUÉ bajó el reloj. Un bit que no está en la tabla sale «otro 0x…»: no se le inventa nombre (drivers nuevos agregan motivos).",
      "Comparar la máscara entera contra un número («== 4»): con dos bits prendidos, falla."),
    c("hw-slowdown", "Freno de hardware", "hw_slowdown (0x8), hw_power_brake_slowdown (0x80)",
      "Un freno fuerte (el reloj a la mitad o menos) que dispara el hardware: por temperatura muy alta, o porque la fuente de poder pide frenar (power brake).",
      "Como el freno de mano: no es para manejar, es para emergencias.",
      "Con la GPU fría, hace sospechar de la alimentación: esta laptop no tiene batería y vive del cargador. Es una sospecha, no un hecho documentado de HP.",
      "Culpar al calor sin ver la temperatura de ese mismo segundo."),
    c("registrador", "Un registro, un reloj", "sampling, same-clock logging",
      "Un script que cada segundo escribe UNA línea con todo: la hora de la laptop, el contador del motor y lo que dice nvidia-smi.exe. Las fases las marca ahí mismo.",
      "Como la caja negra de un avión: todas las agujas en la misma línea de tiempo.",
      "Con un solo reloj, el minuto 1 de la temperatura y el de los tokens son el mismo. Con dos (la Mac y la laptop), se desfasan sin avisar.",
      "Marcar el inicio desde la Mac «porque ahí corre la carga»."),
    c("nvidia-smi-exe", "nvidia-smi de Windows", "nvidia-smi.exe, WSL",
      "Dentro de WSL hay un nvidia-smi limitado: NVIDIA dice que no da la utilización. El de Windows (nvidia-smi.exe) lo da todo y se llama desde WSL por /mnt/c.",
      "Como preguntarle al dueño de la casa en vez de al inquilino.",
      "Por eso el registrador corre en WSL (donde vive el motor) pero le pregunta a la GPU por Windows: misma línea, datos completos.",
      "Usar el de WSL y no notar que una columna sale [N/A] durante 20 minutos."),
    c("contador", "El contador del motor", "Prometheus counter, llamacpp:tokens_predicted_total, vllm:generation_tokens_total",
      "Un número en /metrics que solo sube: los tokens escritos desde que arrancó el motor. Tokens/s = lo que subió ÷ los segundos.",
      "Como el odómetro de un coche: la velocidad sale de dos lecturas y el tiempo entre ellas.",
      "En llama.cpp sube al TERMINAR cada respuesta (se vio en la Mac); n_decode_total sube en cada paso. predicted_tokens_seconds es un promedio, no sirve.",
      "Restar dos lecturas cuando el motor se reinició en medio: sale una velocidad negativa, o una falsa."),
    c("ventana", "Ventanas de tiempo", "time window, rate",
      "La curva no se saca segundo a segundo: se cuenta en ventanas (aquí de 30 s) y en minutos enteros, para que los saltos del contador se promedien.",
      "Como medir la lluvia por hora y no gota por gota.",
      "Con ventanas de 10 s, una respuesta de más o de menos mueve la cifra ±11 %; con un minuto, ±2 %.",
      "Ventanas tan cortas que la curva sale como sierra y parece que la GPU tiembla."),
    c("retencion", "Cuánto retiene", "throughput retention, sustained vs. burst",
      "Los tokens/s del último minuto ÷ los del primero, en %. 100 % = no perdió nada; 82 % = perdió casi una quinta parte.",
      "Como comparar tu primera vuelta a la pista con la última.",
      "Es la cifra del caso: al menos 85 %. Y lo que se queda la estación 8 es lo sostenido (los últimos 5 min), no el arranque.",
      "Comparar contra el pico de los primeros 10 s: el arranque siempre se ve mejor."),
    c("pl", "Cambiar el límite de potencia", "nvidia-smi -pl, --power-limit",
      "nvidia-smi -pl pide un límite de watts. Pide administrador y «dispositivos soportados». En laptops, el límite lo pone el fabricante en el firmware.",
      "Como pedirle al casero que suba el amperaje: el medidor es suyo.",
      "En foros de NVIDIA se reporta «not supported» seguido de «All done.». La prueba es volver a leer power.limit: si no cambió, no cambió.",
      "Creerle a «All done.», o buscar herramientas para saltarse el firmware de una laptop prestada."),
    c("dynamic-boost", "Quién manda en los watts", "Dynamic Boost, SBIOS power limit",
      "En laptops, el firmware (SBIOS) fija cuántos watts tiene el sistema; Dynamic Boost los mueve entre CPU y GPU. En Linux pide Ampere o más nueva; esta es Turing.",
      "Como un presupuesto familiar: el total lo pone quien paga, y se reparte entre los hermanos.",
      "En esta laptop, el límite de la GPU es el que puso el fabricante. Lo que tú controlas es cuánto trabajo le das y cuánto aire le llega.",
      "Pensar que el «modo de energía» de Windows sube el límite de la GPU: Microsoft dice que toca sobre todo el CPU."),
    c("modo-energia", "El modo de energía de Windows", "power mode slider, powercfg",
      "Configuración → Energía: mejor eficiencia, equilibrado o mejor rendimiento. Según Microsoft, mueve el CPU; la GPU y el calor quedan en manos del fabricante.",
      "Como el modo deportivo de un coche: cambia el motor, no el tamaño del radiador.",
      "Se puede probar en una corrida, a mano, y anotarlo. powercfg /getactivescheme dice el plan, no el modo: no hay comando documentado para leerlo.",
      "Cambiar el modo y la ventilación en la misma corrida: ya no sabes cuál de los dos ayudó."),
    c("sostenida", "Carga sostenida", "sustained load, closed loop",
      "Las mismas personas preguntando sin pausa durante toda la corrida: cada una manda la siguiente en cuanto le contestan. La GPU nunca descansa.",
      "Como una clase de puras preguntas, sin recreo.",
      "Es el peor caso realista del aula. Si así aguanta 20 minutos, con pausas aguanta más.",
      "Dejar huecos entre preguntas: la GPU se enfría en los huecos y la curva sale bonita."),
    c("criterio", "El criterio, antes de medir", "pre-registered acceptance criteria",
      "Qué es «estable» y cuál se queda, escrito ANTES de ver una curva. Cada carga guarda su huella (sha256): si alguien lo mueve, se nota.",
      "Como poner la línea de meta antes de la carrera, no donde llegó tu corredor favorito.",
      "Después de 20 minutos viendo bajar la curva, bajar la raya es lo más tentador. Escrito antes, decide la medición.",
      "Cambiar 85 % por 80 % «porque ya casi pasa»."),
    c("svg", "Una gráfica es texto", "SVG, scalable vector graphics",
      "Un SVG es un archivo de texto con figuras: <path d=\"M x,y L x,y\"> es una línea. El navegador lo dibuja; no hace falta matplotlib.",
      "Como dictarle a alguien «de aquí a aquí una línea»: con las coordenadas basta.",
      "El kit sigue sin venv, y la gráfica se abre en cualquier navegador o se pega en un informe.",
      "Olvidar que la y del SVG crece hacia abajo: la curva sale de cabeza."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene tres mitades. <b>Para la laptop, en WSL</b>: <code>laptop/registrador.sh</code> (cada segundo, una línea con el reloj de la laptop, el contador del motor y lo que dice <code>nvidia-smi.exe</code>), <code>laptop/motor.sh</code> (el motor de la estación 6, con <code>/metrics</code>) y <code>laptop/bajar.sh</code>. "
               "<b>Para Windows</b>: <code>windows/pl.ps1</code>, el intento de cambiar el límite de potencia, como administrador. "
               "<b>Para tu Mac</b>: lo que escribes en <code>pipeline/</code> (solo la biblioteca estándar de Python, sin venv), <code>mac/calor.sh</code> (una corrida larga de punta a punta), <code>mac/ensayo.sh</code> (el contador de verdad, en chico), <code>mundo/sostenida.py</code> (la carga del aula sin pausa, hecha), <code>CRITERIO.md</code> y <b>muestras</b>: la decisión de la estación 6, un intento de <code>-pl</code> y 3 registros de 20 minutos con la forma exacta de los reales, escritos por un modelo térmico. No son de ninguna laptop.",
    "trae": [
        {"que": "laptop/registrador.sh", "detalle": "<code>empezar &lt;corrida&gt; &lt;config&gt; &lt;a_la_vez&gt; \"nota\"</code> (queda en segundo plano), <code>marcar &lt;fase&gt;</code>, <code>parar</code> y <code>estado</code>. Pregunta a <code>nvidia-smi.exe</code> por <code>--help-query-gpu</code> si conoce <code>clocks_event_reasons</code> o el nombre viejo. Si se va la luz, lo anotado hasta ese segundo queda y la curva dice que se cortó. <code>SENSORES=no</code>: solo el contador (tu Mac)."},
        {"que": "laptop/motor.sh y windows/pl.ps1", "detalle": "<code>arrancar &lt;llama|vllm&gt;-&lt;lugares&gt;</code>, un contenedor a la vez, solo en <code>127.0.0.1:8000</code>, con <code>/metrics</code> · en Windows: el límite de potencia, las temperaturas de freno, el intento de bajarlo 5 W desde Windows y desde WSL (con su error), y el límite otra vez; si cambiara, lo regresa. ASCII para PowerShell 5.1."},
        {"que": "mac/calor.sh y ensayo.sh", "detalle": "Una corrida: el motor, el registrador, 30 s de reposo, el túnel 8700 → 8000, «carga» marcada en la laptop, 20 min de carga del aula, «fin-carga», el motor parado, 5 min de enfriar, y todo de vuelta en <code>entrada/&lt;corrida&gt;/</code> · el ensayo: llama-server de Homebrew con 4 lugares, el registrador sin sensores y 90 s de carga."},
        {"que": "CRITERIO.md, caso.env y mundo/", "detalle": "El criterio en palabras (escrito antes de medir) y sus cifras · las corridas, la duración, el muestreo, los contadores de cada motor · <code>comun.py</code> (con la tabla de bits de freno), <code>sostenida.py</code> y las 48 preguntas de la estación 6."},
        {"que": "mundo/muestras/", "detalle": "3 registros de 20 minutos (base, ventilada, ajustada), 2 que salen mal (un motor que se reinició a media corrida y un apagón), 2 intentos de <code>-pl</code> (como administrador y sin serlo) y la decisión de la estación 6. Escritos por un modelo térmico con semilla: no son de ninguna laptop."},
        {"que": "verificar.py y romper.py", "detalle": "Los 9 checks y las 6 fallas: el registrador con el nvidia-smi de WSL, los errores de <code>-pl</code> tirados a la basura, una corrida de 3 minutos, el criterio movido después de medir, el registro de otra corrida y las fases marcadas con el reloj de la Mac."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/curva.py", "hace": "Pasos 2 y 3: leer el registro, decodificar la máscara de frenos, tokens/s de un contador (y que no se reinició), ventanas de 30 s → curva.json y curva.md."},
        {"archivo": "pipeline/grafica.py", "hace": "Paso 4: escala, ruta, dispersión y dominio → curva.svg, sin matplotlib."},
        {"archivo": "pipeline/estable.py", "hace": "Pasos 6 y 7: leer el intento de -pl (y si de verdad cambió), juzgar cada corrida con el criterio y elegir la estable → estable.md."},
    ],
    "requisitos": [
        f"Una Mac con Python 3.11 o más nuevo (se probó con 3.14.3 en una Mac con {MAC_CHIP}), <code>brew install llama.cpp</code> y el GGUF del 4B (2.5 GB; de la estación 6 o con <code>bajar.sh</code>)",
        "Para el paso 6: la laptop de las estaciones 2 y 6, conectada a la corriente, con la imagen del motor y el GGUF; y acceso de administrador en Windows una vez",
        "≈ 1.5 h de laptop para las 3 corridas (≈ 27 min cada una; estimación del kit)",
    ],
    "sustituciones": [
        {"nube": "Los registros de 20 minutos de tu laptop", "local": "Las MUESTRAS de entrada/, hasta que traigas los tuyos", "diferencia": "Tienen la forma exacta de los reales, pero los escribió un modelo térmico inventado (se calienta como una taza de café al revés, con semilla). curva.md, curva.svg y estable.md lo dicen («MUESTRA del kit») hasta que pongas los tuyos."},
        {"nube": "El registrador con nvidia-smi.exe en la laptop", "local": f"El mismo registrador en tu Mac, sin sensores, contra llama-server de Homebrew ({MAC_CHIP})", "diferencia": f"El mismo script, el mismo contador y el mismo reloj para las marcas; sin temperatura ni frenos (tu Mac no tiene nvidia-smi). Sirve para probar de verdad el camino del contador: {ENS_PREG} preguntas, {ENS_TOK} tokens en {ENS_S} s."},
        {"nube": "nvidia-smi -pl en la laptop", "local": "Un pl.txt de MUESTRA con el error que se reporta en el foro de NVIDIA", "diferencia": "La forma y el error son los reportados para laptops; el tuyo dirá lo que diga tu laptop. Lo que cuenta es power.limit antes y después."},
    ],
    "arranque": "unzip gpu-casa-calor.zip && cd gpu-casa-calor\nbrew install llama.cpp\ncp /ruta/a/gpu-casa-servir/informe.json entrada/informe-a6.json   # la decisión de tu estación 6, si ya la tienes\nmkdir -p modelos && cp /ruta/a/gpu-casa-servir/modelos/Qwen3-4B-Q4_K_M.gguf modelos/   # o: bash laptop/bajar.sh q4\npython3 verificar.py mundo scripts entrada",
    "python": "python3",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.11 o más nuevo y llama.cpp de Homebrew; las preguntas y las muestras intactas; los scripts sanos; y la decisión de la estación 6, el intento de -pl y los 3 registros de muestra en entrada/.",
    conceptos=["throttling", "sostenida"],
    explica="Esta estación responde una pregunta: ¿la laptop <b>aguanta</b> una clase entera escribiendo igual de rápido? Tu Mac escribe y prueba todo; la laptop solo corre los scripts del kit. El código del kit usa solo la biblioteca estándar de Python: no hay venv. "
            "<code>verificar.py mundo scripts entrada</code> revisa que las 48 preguntas sean las de la estación 6 (por su sha256) y que <code>caso.env</code> diga 20 minutos, un registro por segundo y ventanas de 30 s; que los scripts tengan saltos de Linux, que el registrador le pregunte a <code>nvidia-smi.exe</code> (el de Windows) con la máscara de frenos, que las fases las marque la laptop, y que <code>pl.ps1</code> guarde sus errores; y que en <code>entrada/</code> cada registro sea de su corrida. "
            "La carga es <b>sostenida</b>: las personas de la estación 6 preguntan sin pausa durante toda la corrida. Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version\nllama-server --version 2>&1 | grep -E \"^version|^built\"\nsysctl -n machdep.cpu.brand_string", PYV, "En tu Mac. Si no hay <code>llama-server</code>: <code>brew install llama.cpp</code> (≈ 1 min)."),
        cmd("find . -path ./.taller -prune -o -path ./mundo/muestras -prune -o -path ./mundo/esqueleto -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts entrada", L("p0 verificar")),
        cmd(f"{V} curva grafica estable mac listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada, y cada check dice en qué paso se escribe."),
        cmd("python3 -c \"\nimport json; d = json.load(open('entrada/informe-a6.json'))['decision']\nprint('la estación 6 eligió:', d['config'], '· atiende a', d['atiende'], 'a la vez')\"", L("p0 a6"),
            "La decisión de la estación 6: la MUESTRA, hasta que copies tu <code>informe.json</code>. Es lo que se calienta aquí."),
    ],
    verifica="<code>verificar.py mundo scripts entrada</code> en verde: preguntas intactas, 10 muestras, los scripts sanos y cada registro en su carpeta (si son muestras, lo dice).",
    ojo="Si <code>mundo</code> se queja de la versión de Python, la de macOS es vieja: <code>brew install python</code> y usa ese <code>python3</code>.",
))

G.append(dict(n=1, id="criterio", titulo="El criterio, antes de medir",
    objetivo="Leer CRITERIO.md y sus cifras en caso.env: qué es «estable», cuál configuración se queda, y lo que el criterio no mide.",
    conceptos=["criterio", "retencion"],
    explica="Antes de prender nada se decide <b>qué cuenta como bien</b>. Con el calor es más tentador que nunca mover la raya: después de 20 minutos viendo bajar la curva, «80 % también está bien» suena razonable. Por eso el kit trae <code>CRITERIO.md</code>, escrito el día que se armó la estación, y cada <code>carga.json</code> guarda su huella. "
            "Una configuración es <b>estable</b> si, en 20 minutos de carga sostenida: (1) en el último minuto escribe al menos el <b>85 %</b> de lo que escribía en el primero (la <b>retención</b>; es la cifra del caso), contado con el contador del motor en minutos enteros; (2) el <b>p95 de la temperatura</b> de los últimos 5 minutos es ≤ 85 °C (el <i>percentil 95</i>: ordenas las 300 lecturas de esos 5 minutos y tomas la que deja abajo al 95 %; así un pico de un segundo no decide, pero 15 segundos calientes sí); (3) no falla ninguna pregunta. "
            "El 85 °C es un <b>supuesto</b>: NVIDIA no publica a qué temperatura frena la 2060 de laptop (cada fabricante la ajusta). Tu tarjeta te dirá las suyas en el paso 6. "
            "Se queda la que pasa y escribe <b>más tokens/s en los últimos 5 minutos</b> (lo sostenido, no el arranque); si dos quedan a menos de 5 %, la más fría. Si ninguna pasa, se dice, y no se baja la raya.",
    codigo=[archivo("CRITERIO.md", "markdown", "Viene en el kit. No se toca después de medir.", base=KIT)],
    comandos=[
        cmd("sed -n \"/^## Qué es/,/^## Lo que el criterio no mide/p\" CRITERIO.md | sed \"\\$d\"\ngrep -E \"^(DURACION_MIN|RETENCION_MIN_PCT|TEMP_MAX_C|ERRORES_MAX|EMPATE_PCT|CORRIDAS|AJUSTADA_A_LA_VEZ)=\" caso.env",
            L("p1 criterio"), "En tu Mac."),
        cmd(f"{V} criterio", L("p1 verificar"), "Que <code>CRITERIO.md</code> y <code>caso.env</code> digan lo mismo, y que las cargas de <code>entrada/</code> se midieran con él."),
    ],
    verifica="<code>verificar.py criterio</code> en verde.",
    ojo="<code>CRITERIO.md</code> también dice lo que <b>no</b> mide: lo que vive cada persona (TTFT y TPOT, cuánto espera la primera palabra y cada palabra siguiente: la estación 6), horas de uso (20 minutos dicen si llega a un equilibrio, no qué pasa en 3 horas) y el cuarto (la temperatura ambiente va en la nota de cada corrida).",
))

G.append(dict(n=2, id="registro", titulo="El registro: leerlo y decodificar los frenos",
    objetivo="filas() y frenos(): cada línea del registrador en un dict con sus valores limpios, y la máscara de frenos en nombres.",
    conceptos=["registrador", "nvidia-smi-exe", "mascara", "sw-power-cap", "thermal", "hw-slowdown", "boost"],
    explica="El <b>registrador</b> escribe, cada segundo, una línea: <code>t</code> (la hora de la laptop, en segundos), <code>tokens</code> y <code>pasos</code> (los contadores del motor) y lo que dijo <code>nvidia-smi.exe</code>. Se usa el de <b>Windows</b> porque el de WSL no da la utilización. Arriba van las <b>fases</b>: <code>reposo</code>, <code>carga</code>, <code>fin-carga</code> y <code>fin</code>, marcadas con ese mismo reloj. "
            "Los valores vienen con unidades (<code>1531 MHz</code>, <code>79.62 W</code>), con <code>[N/A]</code> cuando la tarjeta no da un dato (el ventilador de una laptop lo maneja el fabricante, no la GPU), y la fecha de Windows. <code>filas()</code> limpia cada llave con <code>mundo.comun.llave</code> (sin la unidad, y con el nombre nuevo de los frenos aunque el driver use el viejo) y cada valor con <code>valor</code>. Una línea con columnas de más o de menos se ignora: un apagón puede dejar la última a medias. "
            "<code>clocks_event_reasons.active</code> es una <b>máscara</b>: un número donde cada bit es un motivo para bajar el reloj. <b>0x4</b> <code>sw_power_cap</code>: llegó a su límite de watts (en una laptop, lo normal bajo carga). <b>0x20</b> <code>sw_thermal_slowdown</code>: se calentó y el driver baja el reloj. <b>0x8</b> y <b>0x80</b>: frenos de hardware, fuertes; con la GPU fría hacen sospechar de la alimentación (esta laptop no tiene batería). <code>frenos()</code> prueba bit por bit y nombra los que están prendidos; un bit que no está en la tabla sale «otro 0x…»: no se le inventa nombre.",
    codigo=[{"lang": "python", "path": "pipeline/curva.py", "code": funciones("pipeline/curva.py", ["filas", "frenos"]),
             "nota": "Solo estas dos; <code>tasa</code> y <code>ventanas</code>, en el paso 3."}],
    comandos=[
        cmd("sed -n \"1,/^### registro/p\" entrada/base/registro.txt | cut -c1-170\nsed -n \"/^### registro/,\\$p\" entrada/base/registro.txt | sed -n \"2,3p;100,101p\"", L2("p2 registro"),
            "La MUESTRA base: la cabecera, las secciones y 3 líneas del registro (la de reposo, con 0x1 = sin trabajo, y dos de carga con 0x4)."),
        cmd(f"{V} curva", L("p2 verificar"), "Con las dos funciones de este paso, el check llega hasta <code>tasa</code>: es lo esperado."),
    ],
    verifica="<code>verificar.py curva</code> pasa de <code>filas</code> (unidades fuera, [N/A] como None, la línea cortada fuera, el nombre viejo de los frenos) y <code>frenos</code> (0x24 = potencia + calor; un bit desconocido como «otro 0x…») y se detiene en <code>tasa</code>, el paso 3.",
    ojo="Comparar la máscara con un número (<code>== 0x20</code>) falla en cuanto hay dos frenos a la vez, que es lo común: 0x24. Se prueba bit por bit con <code>&amp;</code>.",
))

G.append(dict(n=3, id="curva", titulo="La curva: tokens/s de un contador",
    objetivo="tasa() y ventanas(): tokens/s entre dos momentos a partir del contador (sin dejar pasar un reinicio), y ventanas de 30 s con temperatura, reloj, potencia y frenos → curva.json y curva.md.",
    conceptos=["contador", "ventana", "retencion"],
    explica="El motor no dice «voy a 150 tokens/s»: publica un <b>contador</b> en <code>/metrics</code> que solo sube. La velocidad sale como la de un coche con su odómetro: lo que subió ÷ el tiempo. <code>tasa()</code> toma la última lectura antes de cada extremo y divide. "
            "Si el contador <b>baja</b>, el motor se reinició a media corrida y volvió a contar desde cero: esa resta daría una velocidad falsa. <code>tasa()</code> se queja con un error que dice «se reinició» (la muestra <code>rotos/reinicio.txt</code> lo prueba). "
            "En llama.cpp, <code>tokens_predicted_total</code> sube cuando <b>termina</b> cada respuesta, no token por token (lo vio el ensayo de la Mac). Por eso: el punto de los 10 s usa el contador de <b>pasos</b> (<code>n_decode_total</code>, sube en cada paso) × los lugares; los minutos 1, 10 y 20 usan el de tokens en un minuto entero; y la curva va en <b>ventanas</b> de 30 s. "
            f"<code>resumen()</code> viene hecho y junta todo: la <b>retención</b> (minuto 20 ÷ minuto 1), lo sostenido de los últimos 5 minutos, la temperatura (p95 de los últimos 5 min), el reloj del minuto 1 y del último, y en qué % de la carga estuvo cada freno. Con la MUESTRA base: {B['m1']} tokens/s en el minuto 1 y {B['m20']} en el 20, retiene <b>{B['ret']} %</b>, con el reloj de {B['reloj1']} a {B['reloj20']} MHz, y la temperatura subió hasta {B['tmax']} °C (su p95 de los últimos 5 min, {B['t95']} °C). "
            f"Ventilada: retiene {VEN['ret']} % a {VEN['t95']} °C. Ajustada (4 a la vez): {AJ['ret']} % a {AJ['t95']} °C, pero escribe menos: {AJ['sost']} contra {VEN['sost']} tokens/s.",
    codigo=[{"lang": "python", "path": "pipeline/curva.py", "code": funciones("pipeline/curva.py", ["tasa", "ventanas"]),
             "nota": "<code>resumen()</code>, <code>leer_corrida()</code>, <code>markdown()</code> y <code>main()</code> vienen hechos: léelos, usan tus cuatro funciones."}],
    comandos=[
        cmd("python3 pipeline/curva.py", L("p3 curva"), "En tu Mac, con las MUESTRAS de <code>entrada/</code> (lo dice la primera línea)."),
        cmd(f"{V} curva", L("p3 verificar")),
    ],
    verifica="<code>verificar.py curva</code> en verde: la tasa de un contador, el reinicio detectado, el apagón marcado como corrida cortada, 40 ventanas en 20 minutos y la retención de la muestra base.",
    ojo="Si tu curva sale como sierra, la ventana es muy corta para un contador que sube a saltos. Y si el punto de 10 s sale en 0 con llama.cpp, estás usando el contador de tokens en vez del de pasos.",
))

G.append(dict(n=4, id="grafica", titulo="La gráfica, sin matplotlib",
    objetivo="escala(), ruta(), dispersion() y dominio(): curva.json en un SVG con dos paneles: tokens/s y temperatura contra minutos, y tokens/s contra temperatura.",
    conceptos=["svg"],
    explica="Un <b>SVG</b> es un archivo de texto que el navegador dibuja. <code>&lt;path d=\"M 70,340 L 80,300 …\"&gt;</code> es una línea: «muévete aquí, traza hasta aquí». Para dibujar solo hace falta llevar cada dato a pixeles. "
            "<code>escala()</code> es una regla de tres: un dato del rango [d0, d1] al rango de pixeles [p0, p1]. En el SVG la <b>y crece hacia abajo</b>: lo alto va arriba si p0 es el pixel de abajo. <code>ruta()</code> arma el <code>d</code> con <code>M</code> al principio y <code>L</code> después, y si un dato falta (<code>None</code>) corta la línea. <code>dispersion()</code> junta un punto por ventana con temperatura y tokens/s, y <code>dominio()</code> abre el rango 5 % para que nada quede pegado al borde. "
            "La función <code>svg()</code> viene hecha. El panel de la izquierda pone la temperatura punteada con su propio eje (a la derecha); el de la derecha muestra si los tokens/s caen cuando sube la temperatura.",
    codigo=[archivo("pipeline/grafica.py", "python", "El contrato va arriba; <code>svg()</code> y <code>main()</code> vienen hechos.")],
    comandos=[
        cmd("python3 pipeline/grafica.py", L("p4 grafica"), "En tu Mac. Ábrela con <code>open curva.svg</code>."),
        cmd("head -c 600 curva.svg; echo; echo …; grep -c \"<circle\" curva.svg", L("p4 svg"), "El principio del archivo: texto. Y cuántos puntos tiene la dispersión."),
        cmd(f"{V} grafica", L("p4 verificar")),
    ],
    verifica="<code>verificar.py grafica</code> en verde: la escala al revés, la ruta con huecos, la dispersión, el dominio y un SVG que es XML válido con sus dos líneas.",
    ojo="Si la curva sale de cabeza, a <code>escala()</code> le pasaste el pixel de arriba como p0. Y si la temperatura no se ve, comparte el eje de los tokens/s: necesita el suyo.",
))

G.append(dict(n=5, id="ensayo", titulo="El ensayo en tu Mac: el contador de verdad",
    objetivo="mac/ensayo.sh: el mismo registrador, sin sensores, contra llama-server de Homebrew con 4 lugares y 4 personas durante 90 s; y tu curva.py sobre ese registro real.",
    conceptos=["contador", "registrador"],
    explica="Las muestras prueban tu código; el ensayo prueba el <b>camino</b>: que <code>/metrics</code> se lee, que el contador sube, que las marcas y las lecturas usan el mismo reloj. <code>mac/ensayo.sh</code> sirve el GGUF con llama-server en tu Mac (4 lugares de 2,048), arranca el registrador con <code>SENSORES=no</code> (tu Mac no tiene nvidia-smi: solo los contadores), marca «carga», manda 4 personas sin pausa durante 90 s, marca «fin-carga» y espera 15 s. "
            f"En una Mac con {MAC_CHIP} (ocupada con otras cosas: la captura lo anota): {ENS_PREG} preguntas bien, {ENS_TOK} tokens en {ENS_S} s. Ventana por ventana de 10 s, el contador de tokens saltó entre {min(CONT_VENT):.0f} y {max(CONT_VENT):.0f} tokens/s, y los pasos × 4 se quedaron entre {min(PASOS_VENT):.0f} y {max(PASOS_VENT):.0f}: por eso el punto de 10 s usa los pasos. "
            f"En toda la carga los dos coinciden: {CONT_TOT} contra {PASOS_TOT} tokens/s.",
    codigo=[archivo("mac/ensayo.sh", "bash", "Viene en el kit; corre en tu Mac.", base=KIT)],
    comandos=[
        cmd("bash mac/ensayo.sh", L("p5 ensayo"), "En tu Mac (≈ 2 min). Real: el GGUF en Metal, el registrador, tu carga."),
        cmd("sed -n \"/^### fases/,/^### registro/p\" corridas/mac-ensayo/registro.txt\nsed -n \"/^### registro/,\\$p\" corridas/mac-ensayo/registro.txt | sed -n \"2p;12,24p\"", L2("p5 registro"),
            "Las fases y 13 segundos de lecturas: <code>tokens</code> se queda quieto y salta; <code>pasos</code> sube parejo."),
        cmd(PY("pc contadores"), CONT, "Los dos contadores del mismo ensayo, en ventanas de 10 s."),
        cmd("python3 pipeline/curva.py --registro corridas/mac-ensayo", L("p5 curva"), "Tu <code>curva.py</code> sobre el registro real: solo imprime."),
        cmd(f"{V} mac", L("p5 verificar")),
    ],
    verifica=f"<code>verificar.py mac</code> en verde: el ensayo sin errores, y tu curva saca tokens/s a los 10 s ({ENS_S10}, de los pasos) y en el minuto 1 ({ENS_M1}, del contador).",
    ojo="Las cifras de tu Mac dependen de qué más esté corriendo. Son de tu Mac: no digas que son de la laptop. Si el contador se queda en 0, a llama-server le falta <code>--metrics</code>.",
))

G.append(dict(n=6, id="laptop", titulo="La laptop: el límite que no se mueve y tres corridas",
    objetivo="leer_pl(): lo que dijo nvidia-smi -pl y si power.limit de verdad cambió. Y en la laptop: pl.ps1 como administrador, y las tres corridas de 20 minutos con mac/calor.sh.",
    conceptos=["pl", "dynamic-boost", "modo-energia", "nvidia-smi-exe"],
    explica="Lo primero que uno quiere hacer con una GPU que se frena es subirle (o bajarle) el límite de potencia: <code>nvidia-smi -pl &lt;watts&gt;</code>. La ayuda de nvidia-smi dice que pide administrador y que funciona solo «en dispositivos soportados». En una laptop, el límite lo fija el <b>fabricante</b> en el firmware; Dynamic Boost, que mueve watts entre el CPU y la GPU, en Linux pide Ampere o más nueva (esta es Turing). En el foro de NVIDIA se reporta, en laptops, «Changing power management limit is not supported for GPU…», y luego «All done.». Desde WSL, NVIDIA dice que los estados modificables de la GPU no están soportados. "
            "<code>windows/pl.ps1</code> lo intenta de verdad (bajarlo 5 W, desde Windows y desde WSL), guarda lo que diga <b>con su error</b>, y vuelve a leer <code>power.limit</code>: «All done.» no prueba nada; <b>el número sí</b>. Si cambiara, lo regresa en ese momento. También guarda las temperaturas de freno de tu tarjeta (<code>nvidia-smi -q -d TEMPERATURE</code>). <code>leer_pl()</code> saca todo eso de <code>pl.txt</code>. "
            "Lo que <b>sí</b> se cambia: dónde está la laptop (levantada 2 o 3 cm, o en una base con ventilador), cuántas personas a la vez (<code>-np</code>; las demás esperan en la fila de la estación 8) y, si quieres, el <b>modo de energía</b> de Windows, a mano (según Microsoft mueve sobre todo el CPU; no hay comando documentado para leerlo: anótalo en la nota). Una cosa por corrida. "
            "<code>mac/calor.sh &lt;corrida&gt; \"nota\"</code> hace una corrida de punta a punta (≈ 27 min). Cierra antes en Windows lo que use la GPU, deja la laptop conectada y anota en la nota la temperatura del cuarto.",
    codigo=[{"lang": "python", "path": "pipeline/estable.py", "code": funciones("pipeline/estable.py", ["leer_pl"]), "nota": "Solo esta; <code>cumple</code> y <code>elegir</code>, en el paso 7."},
            archivo("windows/pl.ps1", "text", "Viene en el kit; corre en Windows como administrador.", base=KIT),
            archivo("laptop/registrador.sh", "bash", "Viene en el kit; corre en la laptop (WSL), lanzado por <code>mac/calor.sh</code>.", base=KIT),
            archivo("mac/calor.sh", "bash", "Viene en el kit; corre en tu Mac.", base=KIT)],
    comandos=[
        cmd("for f in laptop/*.sh mac/*.sh; do bash -n \"$f\" && echo \"$f: sintaxis ok\"; done\ngrep -n \"^CAMPOS=\\|clocks_throttle\\|^SMI_WIN\\|^win()\" laptop/registrador.sh | cut -c1-170",
            L("p6 bash"), "En tu Mac: lo que sí se puede revisar sin la laptop."),
        cmd("LC_ALL=C grep -c \"[^ -~]\" windows/pl.ps1 | sed \"s/^/líneas con bytes fuera de ASCII: /\"\ngrep -n \"Corre \\\"\\|-pl \" windows/pl.ps1 | cut -c1-150", L("p6 ps1"),
            "Sin acentos a propósito: PowerShell 5.1 lee mal un .ps1 en UTF-8 sin BOM."),
        cmd("awk '/^### /{s=($2 ~ /^(quien|pl-pedido|pl-windows|pl-wsl|limites-despues)$/)} s' entrada/pl.txt", L2("p6 pl"), "El <code>pl.txt</code> de MUESTRA: el error es el que se reporta en el foro de NVIDIA para laptops; el tuyo dirá lo que diga tu laptop."),
        cmd("awk '/^### /{s=($2==\"temperatura\")} s' entrada/pl.txt | grep -E \"^###|Temp\"", L2("p6 temperatura"), "Las temperaturas de freno de la MUESTRA (inventadas). Las de tu tarjeta salen de tu <code>pl.txt</code>: NVIDIA no las publica para la 2060 de laptop."),
        laptop("m7 copiar", "ssh laptop-dojo 'mkdir -p ~/dojo/calor/modelos'\ntar -czf - caso.env laptop windows | ssh laptop-dojo 'tar -xzf - -C ~/dojo/calor'\nssh laptop-dojo 'cp ~/dojo/servir/modelos/Qwen3-4B-Q4_K_M.gguf ~/dojo/calor/modelos/ 2>/dev/null || bash ~/dojo/calor/laptop/bajar.sh q4'\nssh laptop-dojo 'ls ~/dojo/calor ~/dojo/calor/laptop ~/dojo/calor/modelos'",
               "En tu Mac (manda a la laptop). Lo que deberías ver: <code>caso.env</code>, <code>laptop</code> (con <code>registrador.sh</code>, <code>motor.sh</code> y <code>bajar.sh</code>), <code>windows</code> y <code>modelos/Qwen3-4B-Q4_K_M.gguf</code>."),
        {"code": "powershell -ExecutionPolicy Bypass -File \\\\wsl.localhost\\Ubuntu-24.04\\home\\<tu-usuario>\\dojo\\calor\\windows\\pl.ps1", "donde": "propia", "salida": de_laptop("w7 pl"),
         "nota": "En Windows de la laptop: PowerShell <b>como administrador</b> (clic derecho → Ejecutar como administrador). Segundos. Lo que deberías ver (lo imprime el script): «Listo: C:\\dojo-calor\\pl.txt (N lineas). Admin: True». Si dice Admin: False, vuelve a abrirlo como administrador."},
        laptop("m7 pl", "scp laptop-dojo:/mnt/c/dojo-calor/pl.txt entrada/pl.txt\nawk '/^### /{s=($2 ~ /^(quien|pl-pedido|pl-windows|pl-wsl|limites-despues|temperatura)$/)} s' entrada/pl.txt",
               "En tu Mac. Lo que deberías ver (reportado en el foro de NVIDIA, en una laptop): en <code>pl-windows</code>, «Changing power management limit is not supported for GPU: …», «Treating as warning and moving on.» y «All done.»; en <code>pl-wsl</code>, un error parecido (que desde WSL no se deja es una inferencia de la guía de CUDA en WSL); en <code>limites-despues</code>, el mismo <code>power.limit</code> que antes. Y tus temperaturas de freno: Slowdown, Shutdown y Max Operating (NVIDIA no publica las de esta tarjeta)."),
        laptop("m7 base", "caffeinate -i bash mac/calor.sh base \"en la mesa, <temperatura del cuarto> °C\"",
               "≈ 27 min. Como la dejó la estación 6. Lo que deberías ver (lo imprime el script): los pasos 1 a 7, una línea por minuto con «0 con error», y «✓ entrada/base/: captura.txt carga.json registro.txt». Lo que la temperatura y el reloj hagan es justo lo que se mide: no hay cifra esperada."),
        laptop("m7 ventilada", "caffeinate -i bash mac/calor.sh ventilada \"levantada 3 cm, <temperatura del cuarto> °C\"",
               "≈ 27 min. Lo mismo, con la laptop levantada (dos libros bajo la parte de atrás, o una base con ventilador). Lo que deberías ver: lo mismo que en base, con «✓ entrada/ventilada/…»."),
        laptop("m7 ajustada", "caffeinate -i bash mac/calor.sh ajustada \"levantada, 4 a la vez, <temperatura del cuarto> °C\"",
               "≈ 27 min. Levantada y con 4 personas a la vez (<code>-np 4</code>). Lo que deberías ver: «== 1) el motor en la laptop: llama-4 (4 a la vez)» si la estación 6 eligió llama-8, y «✓ entrada/ajustada/…»."),
        cmd(f"{V} estable", L("p6 verificar", filtro="estable"), "Con <code>leer_pl</code> escrita, el check llega hasta <code>cumple</code>: es lo esperado."),
        cmd(f"{V} scripts entrada", L("p6 verificar", sin="estable|en verde")),
    ],
    verifica="En <code>entrada/</code> de tu Mac: <code>pl.txt</code> y una carpeta por corrida con <code>registro.txt</code>, <code>captura.txt</code> y <code>carga.json</code>; <code>verificar.py scripts entrada</code> en verde y <code>estable</code> pasando de <code>leer_pl</code>.",
    ojo="Si se va la luz a media corrida (la laptop no tiene batería), el registro guarda hasta ese segundo: <code>ssh laptop-dojo 'bash ~/dojo/calor/laptop/registrador.sh parar'</code> lo arma, la curva dice que se cortó, y esa corrida se repite. Si <code>calor.sh</code> dice que el 8700 está ocupado, quedó un túnel de antes: <code>pkill -f 'ssh -N'</code>.",
))

G.append(dict(n=7, id="estable", titulo="Lo estable, con el criterio",
    objetivo="cumple() y elegir(): por qué una corrida no es estable, y cuál se queda según CRITERIO.md → estable.md, la configuración de la estación 8.",
    conceptos=["criterio", "retencion", "sostenida"],
    explica="<code>cumple()</code> devuelve las razones por las que una corrida <b>no</b> es estable, cada una con su número: se cortó o duró menos de 20 minutos; retuvo menos de 85 %; su p95 de temperatura pasó de 85 °C (o no tiene temperatura); falló alguna pregunta. Vacía = estable. "
            "<code>elegir()</code> sigue <code>CRITERIO.md</code>: fuera las que no cumplen y las que se midieron con <b>otro criterio</b> (otra huella); gana la que sostiene más tokens/s en los últimos 5 minutos; si la segunda queda a menos de 5 %, la más fría. Si ninguna pasa, lo dice y nombra la que más se acercó: la siguiente palanca es menos personas a la vez, el modo de energía o una base con ventilador, y medir otra vez. "
            f"Con las MUESTRAS: base no pasa (retiene {B['ret']} % y su p95 es {B['t95']} °C); ventilada pasa ({VEN['ret']} %, {VEN['t95']} °C) y ajustada también ({AJ['ret']} %, {AJ['t95']} °C), pero ventilada sostiene {VEN['sost']} tokens/s contra {AJ['sost']}: gana <b>{GANA}</b>, con las 8 personas de la estación 6. Con las tuyas, lo que diga tu laptop.",
    codigo=[{"lang": "python", "path": "pipeline/estable.py", "code": funciones("pipeline/estable.py", ["cumple", "elegir"]), "nota": "<code>markdown()</code> y <code>main()</code> vienen hechos."}],
    comandos=[
        cmd("python3 pipeline/estable.py", EST, "Con las MUESTRAS de la laptop (lo dice la primera línea)."),
        cmd(f"{V} estable criterio listo", L("p7 verificar")),
        cmd("python3 pipeline/curva.py && python3 pipeline/grafica.py && python3 pipeline/estable.py", de_laptop("m7 estable"), "En tu Mac, con tu <code>pl.txt</code> y tus tres corridas en <code>entrada/</code>.", donde="propia"),
        cmd(V, de_laptop("m7 verificar"), "En tu Mac, con todo lo tuyo: los 9 checks, y <code>listo</code> diciendo «tu laptop».", donde="propia"),
        cmd(V, L("final verificar"), "Con las MUESTRAS en entrada/ y tu ensayo: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> en verde: <code>listo</code> dice de dónde salió (tu laptop o MUESTRAS) y cuál configuración es la estable, con sus tokens/s sostenidos.",
    ojo="Si la estable atiende a menos personas que la estación 6, no es un fracaso: es la cifra honesta. La estación 8 pone a las demás en la fila del gateway. Y el criterio no se mueve para que gane otra.",
))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus registros (<code>entrada/</code>), tu ensayo (<code>corridas/</code>), el GGUF, <code>caso.env</code>, <code>CRITERIO.md</code> y los scripts no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu laptop, de tu Mac o de una muestra, y dicho cuál: una muestra no es tu laptop, y tu Mac no es la laptop.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: las preguntas intactas, las muestras y caso.env sano (20 minutos, cada segundo, ventanas de 30 s).", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts sanos: nvidia-smi.exe con la máscara de frenos, las fases marcadas por la laptop, pl.ps1 en ASCII y con sus errores, el motor en 127.0.0.1 con /metrics.", "check": "scripts"},
        {"n": 3, "objetivo": "La decisión de la estación 6, el intento de -pl y las 3 corridas en entrada/, cada registro en la carpeta de su corrida y con su configuración.", "check": "entrada"},
        {"n": 4, "objetivo": "La curva: el registro leído, los frenos con nombre, tokens/s de un contador (y el reinicio detectado), las ventanas.", "check": "curva", "pista": "¿Qué pasa con la resta si el contador vuelve a 0 a la mitad?"},
        {"n": 5, "objetivo": "La gráfica: escala, ruta, dispersión y dominio, en un SVG válido.", "check": "grafica", "pista": "¿Hacia dónde crece la y en un SVG?"},
        {"n": 6, "objetivo": "Lo estable: el intento de -pl (y si de verdad cambió), por qué una corrida no cumple, y cuál se queda.", "check": "estable", "pista": "¿Qué prueba que el límite cambió: el mensaje o el número?"},
        {"n": 7, "objetivo": "El criterio: CRITERIO.md y caso.env dicen lo mismo, y cada corrida se midió con él.", "check": "criterio"},
        {"n": 8, "objetivo": "El ensayo en tu Mac con el contador de verdad → corridas/mac-ensayo/.", "check": "mac"},
        {"n": 9, "objetivo": "La curva, la gráfica y lo estable de lo que hay hoy en entrada/.", "check": "listo"},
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
    falla("fuente-wsl", "nvidia-smi-exe", "scripts",
          f"En la laptop todo corre y el registro se ve normal, pero la columna de utilización sale vacía. <code>verificar.py scripts</code> dice: {sint('fuente-wsl', 'scripts')}",
          ["la GPU no estaba trabajando", "el registrador le pregunta al nvidia-smi de WSL, que no da la utilización", "el driver de Windows es viejo"],
          "grep -n \"gpu=\\\"\\$(\" laptop/registrador.sh | cut -c1-150",
          "<code>gpu=\"$(win --query-gpu=…)\"</code> otra vez en <code>laptop/registrador.sh</code>, y copiar <code>laptop/</code> a la laptop. <code>win</code> corre <code>nvidia-smi.exe</code>, el de Windows, desde <code>/mnt/c</code>. La guía de CUDA en WSL dice que dentro de WSL la utilización todavía no está soportada: el registro sale sin la mitad de lo que explica una caída."),
    falla("pl-silencioso", "pl", "scripts",
          f"<code>pl.txt</code> sale limpio, sin un solo error, y alguien concluye que el límite se cambió. <code>verificar.py scripts</code> dice: {sint('pl-silencioso', 'scripts')}",
          ["en esta laptop sí se deja cambiar el límite", "pl.ps1 tira los errores a la basura", "no se corrió como administrador"],
          "grep -n \"& \\$b\" windows/pl.ps1",
          "<code>&amp; $b 2&gt;&amp;1</code> otra vez en <code>windows/pl.ps1</code>, y correrlo de nuevo como administrador. En una laptop, el error de <code>nvidia-smi -pl</code> ES el resultado. Y aun con «All done.», la prueba es volver a leer <code>power.limit</code>."),
    falla("corrida-corta", "sostenida", "mundo",
          f"Las corridas salen en 3 minutos, las tres retienen casi 100 % y ninguna se calienta. <code>verificar.py mundo</code> dice: {sint('corrida-corta', 'mundo')}",
          ["la ventilación funciona de maravilla", "la corrida es tan corta que la laptop no alcanza a calentarse", "el registrador no lee la temperatura"],
          "grep -n \"^DURACION_MIN\" caso.env",
          "<code>DURACION_MIN=20</code> en <code>caso.env</code>, y copiarlo a la laptop. Una laptop guarda calor en el disipador y el chasis: el estrangulamiento aparece después de minutos, no de segundos. Con 3 minutos la curva sale perfecta y no dice nada.",
          confirma=F("corrida-corta confirma")),
    falla("criterio-despues", "criterio", "criterio",
          f"<code>estable.md</code> ahora dice que base también es estable, sin medir nada nuevo. <code>verificar.py criterio</code> dice: {sint('criterio-despues', 'criterio')}",
          ["la laptop mejoró sola", "alguien bajó la raya de la retención después de ver la curva", "curva.py tiene un error"],
          "grep -n \"^RETENCION_MIN_PCT\" caso.env\ngrep -n \"85 %\" CRITERIO.md | head -2 | cut -c1-140\ngrep -h \"criterio_sha256\" entrada/*/carga.json | sort | uniq -c",
          "<code>RETENCION_MIN_PCT=85</code>, lo que dice <code>CRITERIO.md</code>. Cada corrida guarda la huella del criterio con el que se midió: moverlo después la deja fuera. Si de verdad 85 % no sirve, se reescribe <code>CRITERIO.md</code> con fecha y por qué, y se mide todo otra vez."),
    falla("registro-mezclado", "registrador", "entrada",
          f"La curva dice que levantar la laptop no sirvió de nada: ventilada sale igual que base. <code>verificar.py entrada</code> dice: {sint('registro-mezclado', 'entrada')}",
          ["la laptop no se ventila por abajo", "el registro de ventilada es el de otra corrida", "el cuarto estaba más caliente"],
          "head -n 1 entrada/*/registro.txt | cut -c1-90\nls entrada/anteriores/",
          "El bueno está en <code>entrada/anteriores/</code>: de vuelta a <code>entrada/ventilada/registro.txt</code>, y <code>curva.py</code>, <code>grafica.py</code> y <code>estable.py</code>. Cada registro dice de qué corrida es en su primera línea: antes de comparar, se revisa."),
    falla("reloj-mac", "registrador", "scripts",
          f"Todo corre igual, pero la curva empieza unos segundos antes o después de la carga y el punto de los 10 s no cuadra. <code>verificar.py scripts</code> dice: {sint('reloj-mac', 'scripts')}",
          ["el motor tarda en arrancar", "las fases se marcan con el reloj de la Mac y las lecturas con el de la laptop", "el registrador se atrasa"],
          "grep -n \"^marcar()\" mac/calor.sh | cut -c1-160",
          "<code>marcar() { ssh \"$HOST\" \"bash ~/$REMOTO/laptop/registrador.sh marcar $1\"; }</code> otra vez en <code>mac/calor.sh</code>: la laptop marca con su propio reloj. Dos relojes nunca están igual (y WSL puede atrasarse si se duerme): una medición, un reloj."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Un criterio de «estable» escrito antes de medir: retención, temperatura y cero errores, con una huella que delata si alguien lo movió.",
    "Un registrador que anota cada segundo, con un solo reloj, el contador del motor y lo que dice nvidia-smi.exe, y que sobrevive a un apagón.",
    "La curva de tokens/s contra minutos y contra temperatura, con los frenos decodificados, y su gráfica sin matplotlib.",
    "La prueba (con el número, no con el mensaje) de que el límite de potencia de una laptop no se cambia con nvidia-smi -pl, y por qué.",
    "La configuración estable para la estación 8, elegida por una regla y no por gusto.",
]

e["repaso"] = {
    "memo": f"<b>El calor en una servilleta.</b> Una GPU de laptop baja su reloj al llegar a su límite de watts (0x4) o de temperatura (0x20); con el reloj bajan los tokens/s. Se mide con UN reloj: una línea por segundo con el contador del motor y nvidia-smi.exe (el de Windows: el de WSL no da la utilización). "
            "Tokens/s = lo que subió el contador ÷ el tiempo; en llama.cpp sube al terminar cada respuesta, así que minutos enteros (o pasos × lugares para 10 s). Si baja, el motor se reinició: esa corrida no cuenta. "
            f"Estable: retiene ≥ 85 % del minuto 1 al 20, p95 de temperatura ≤ 85 °C (supuesto), cero errores; gana la que más sostiene. <code>nvidia-smi -pl</code> en una laptop: «not supported… All done.», y power.limit igual. Lo que sí se cambia: aire, personas a la vez, el modo de energía a mano.",
    "trampa": "Lo que parece cierto y no lo es: que 2 minutos en frío dicen cuánto aguanta una clase, que «All done.» quiere decir que se cambió, que el nvidia-smi de WSL da lo mismo que el de Windows, que el contador de llama.cpp sube token por token, que la Mac y la laptop tienen el mismo reloj, y que se vale bajar la raya después de ver la curva.",
    "entrevista": [
        {"q": "Tu servicio de LLM en una GPU de laptop rinde bien en la demo y lento a media clase. ¿Qué mides?", "a": "Una carga sostenida del largo real (20 minutos o más), con un registro por segundo en un solo reloj: el contador de tokens del motor y la telemetría de la GPU (temperatura, reloj, potencia, motivos de freno). Comparo el minuto 1 contra el último y veo qué freno se prendió: si es el tope de potencia, es el diseño de la laptop; si es temperatura, es la ventilación."},
        {"q": "¿Cómo sacas tokens por segundo de /metrics?", "a": "De un counter: la diferencia entre dos lecturas ÷ el tiempo entre ellas, nunca de un gauge que ya es un promedio. Reviso que el contador no haya bajado (un reinicio) y elijo una ventana larga si el contador sube a saltos, como el de tokens de llama.cpp, que sube al terminar cada respuesta."},
        {"q": "¿Por qué no simplemente subes el power limit con nvidia-smi -pl?", "a": "En laptops, el límite lo fija el fabricante en el firmware y, según lo que se reporta en el foro de NVIDIA, nvidia-smi responde que no está soportado (y aun así imprime «All done.»). Lo verifico releyendo power.limit. Lo que sí controlo es la carga (personas a la vez, tokens por respuesta), la ventilación y el modo de energía del sistema."},
        {"q": "¿Qué significa clocks_event_reasons.active = 0x24?", "a": "Es una máscara de bits: 0x4 (sw_power_cap, el driver baja el reloj para no pasar del límite de potencia) más 0x20 (sw_thermal_slowdown, para no pasar de su temperatura máxima de operación). Varios motivos pueden estar activos a la vez, así que se prueba bit por bit."},
        {"q": "¿Por qué escribir el criterio de estabilidad antes de medir?", "a": "Porque después de ver bajar la curva, mover la raya es lo más tentador: el criterio termina eligiendo lo que ya querías. Escrito antes, con sus cifras versionadas y una huella en cada corrida, la medición decide y cualquiera puede revisar que nadie lo movió."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/gpu-casa-calor/CLAUDE.md",
    "guiado": "content/estaciones/gpu-casa-calor/prompts/guiado.md",
    "solo": "content/estaciones/gpu-casa-calor/prompts/solo.md",
    "romper_ayuda": "content/estaciones/gpu-casa-calor/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/gpu-casa-calor/prompts/romper-solo.md",
}

(APP / "content/estaciones/gpu-casa-calor.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
pend = sum(1 for g in G for x in g["comandos"] if x.get("salida") is None)
print("ok", len(json.dumps(e, ensure_ascii=False)), "· salidas pendientes:", pend)
