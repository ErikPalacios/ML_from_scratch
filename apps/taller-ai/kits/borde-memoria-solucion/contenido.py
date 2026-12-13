"""Arma content/estaciones/borde-memoria.json con las salidas reales de probar.sh, probar-fallas.sh y probar-jetson.sh.

    bash probar.sh /ruta/b4 && bash probar-fallas.sh /ruta/b4     # deja /ruta/b4.log y /ruta/b4-fallas.log
    bash probar-jetson.sh /ruta/b4-pj ~/dojo-a4                   # deja /ruta/b4-pj.log
    python3 contenido.py /ruta/b4 /ruta/b4-pj                     # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale de
los archivos de esta solución (o del kit, si es del kit) y las cifras del texto se leen de los logs con num(). Lo que solo
pasa en la Jetson (por SSH) y lo que la Mac hace con la Jetson va con «donde: jetson» o «donde: mac-jetson», y su salida sale
de corridas/jetson.log, o queda null hasta que el dueño corra la hoja de la fase B4 (docs/plan-dojo-gpu-casa-y-borde.md). Lo
que corrió en el contenedor de la Mac (con la Jetson falsa de falsos.py) va con «donde: contenedor» y lo dice. Las cifras de
las capturas de entrada/ son MUESTRAS del laboratorio, y el texto lo dice.
"""
import ast
import getpass
import json
import re
import sys
from pathlib import Path

if len(sys.argv) < 3:
    sys.exit("uso: python3 contenido.py <carpeta de probar.sh> <carpeta de probar-jetson.sh>")
CARPETA = Path(sys.argv[1])
PJ = str(Path(sys.argv[2]))
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-memoria"
APP = SOL.parent.parent
RUTA = str(CARPETA)


def limpia(t: str) -> str:
    """Las rutas y el usuario de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "-dojo", "/tmp/dojo-prueba").replace(PJ + "/dojo", "/tmp/dojo-prueba").replace(PJ + "/kit", ".")
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    return re.sub(r"\b" + re.escape(getpass.getuser()) + r"\b", "tu-usuario", t)


LOG = limpia(Path(f"{CARPETA}.log").read_text())
LOGF = limpia(Path(f"{CARPETA}-fallas.log").read_text())
LOGJ = limpia(Path(f"{PJ}.log").read_text())
PROBAR = (SOL / "probar.sh").read_text()
PROBAR_F = (SOL / "probar-fallas.sh").read_text()
PROBAR_J = (SOL / "probar-jetson.sh").read_text()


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


def J(nombre, **kw):
    return L(nombre, LOGJ, **kw)


def PY(nombre: str) -> str:
    """Un precálculo o una prueba en Python de probar.sh (py "nombre" <<'EOF' … EOF), como se corre a mano."""
    m = re.search(r'^py "' + re.escape(nombre) + r"\" <<'(\w+)'\n(.*?)\n\1$", PROBAR, re.S | re.M)
    if not m:
        sys.exit(f"no está el bloque «{nombre}» en probar.sh")
    return f"python3 - <<'EOF'\n{m.group(2)}\nEOF"


def SH(nombre: str, fuente: str = PROBAR) -> str:
    """El cuerpo de un «paso "nombre" sh -c '…'» de un script de prueba, tal cual se pega en la terminal."""
    m = re.search(r'^paso "' + re.escape(nombre) + r"\" sh -c '([^']*)'$", fuente, re.M)
    if not m:
        sys.exit(f"no está «{nombre}» (sh -c) en el script")
    return m.group(1)


# Lo que corrió en el contenedor: el comando completo que lo corre (mac/contenedor.sh con la carpeta ~/dojo de prueba y la
# Jetson falsa de esta solución), sacado de probar.sh o probar-jetson.sh para que sea el mismo.
CONT_ENV = "DOJO_THERMAL=/root/dojo/falsa/thermal DOJO_FAN=/root/dojo/falsa/fan"
CAMARA_FALSA = 'DOJO_CAMARA="python3 /root/dojo/falsa/jetson_falsa.py /root/dojo/camara camara.py --lector tubo"'


def CONT_CMD(nombre: str, fuente: str = PROBAR) -> str:
    m = re.search(r'^paso "' + re.escape(nombre) + r"\" (CONTM 512m|CONT) '([^']*)'$", fuente, re.M)
    if not m:
        sys.exit(f"no está «{nombre}» (CONT) en el script")
    mem = " --memoria 512m" if m.group(1).startswith("CONTM") else ""
    env = CONT_ENV + (" " + CAMARA_FALSA if fuente is PROBAR_J else "")
    return f"{env} \\\n  bash mac/contenedor.sh{mem} --dojo /tmp/dojo-prueba bash -c 'export PATH=/root/dojo/falsa/bin:$PATH; cd /root/dojo/memoria\n{m.group(2)}'"


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


FALSA = "con la Jetson falsa de la solución del kit (un <code>tegrastats</code>, un <code>nvpmodel</code> y un <code>jetson_clocks</code> de mentira, zonas térmicas y ventilador en carpetas; no viene en el zip)"


def cont(code_, salida, nota):
    """Lo que corrió en el contenedor de la Mac (Ubuntu 18.04 de ARM, la Jetson falsa): nunca es la Jetson."""
    return cmd(code_, salida, nota, donde="contenedor")


# La corrida en la Jetson del dueño: corridas/jetson.log, con una sección «### nombre» por comando (las de abajo; la lista
# está en corridas/LEEME.md). Mientras no exista, o falte una sección, ese comando queda con salida null («Salida
# pendiente» en la página). Nunca se inventa.
JETSON_LOG = SOL / "corridas" / "jetson.log"
JETSON = limpia(JETSON_LOG.read_text()) if JETSON_LOG.exists() else ""
SECCIONES_JETSON = []


def de_jetson(seccion: str):
    return L(seccion, JETSON) if re.search(r"^### " + re.escape(seccion) + r"$", JETSON, re.M) else None


def jet(seccion, code_, nota, donde="jetson"):
    """Un comando que corre en la Jetson (o en la Mac con la Jetson): su salida sale de corridas/jetson.log o queda pendiente."""
    SECCIONES_JETSON.append(seccion)
    return {"code": code_, "nota": nota, "donde": donde, "salida": de_jetson(seccion)}


def archivo(rel: str, lang: str, nota: str = "", base: Path = SOL) -> dict:
    return {"lang": lang, "path": rel, "code": code(rel, base), "nota": nota}


def funciones(rel: str, nombres: list) -> str:
    """Solo esas funciones del archivo de la solución, en su orden."""
    src = code(rel)
    arbol = ast.parse(src)
    partes = [ast.get_source_segment(src, n) for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name in nombres]
    assert len(partes) == len(nombres), (rel, nombres)
    return "\n\n\n".join(partes)


def num(patron: str, texto: str, grupo: int = 1) -> str:
    m = re.search(patron, texto, re.S)
    if not m:
        sys.exit(f"no encuentro «{patron}» en:\n{texto[:500]}")
    return m.group(grupo)


V = "python3 verificar.py"
CASO = {k: v.split("#")[0].strip() for k, v in (l.split("=", 1) for l in (KIT / "caso.env").read_text().splitlines() if l and not l.startswith("#") and "=" in l)}
assert CASO["FPS_META"] == "15" and CASO["MARGEN_MB"] == "300" and CASO["SWAP_ARCHIVO_MB"] == "2048" and CASO["ESCRITO_MAX_MB"] == "100", CASO
assert CASO["TEMP_FRENO_CPU"] == "97" and CASO["TEMP_FRENO_GPU"] == "97.5" and CASO["TEMP_APAGADO"] == "102" and CASO["TEMP_ABORTAR"] == "95", CASO
assert CASO["TEMP_PLL_DRAM"] == "70" and CASO["TEMP_INICIO_MAX"] == "45" and CASO["MINUTOS_SOSTENIDO"] == "10" and CASO["FAN_MW"] == "300", CASO
assert CASO["RESERVA_PRESION_MB"] == "300" and CASO["PENDIENTE_MAX"] == "0.5", CASO

# ---------------------------------------------------------------- las cifras, leídas de los logs (todas de las MUESTRAS)
REG = L("pc registro")
REG_MBH = num(r"= ([\d.]+) MB; en un turno", REG)
REG_TURNO = num(r"en un turno de 8 h ≈ ([\d.]+) MB", REG)
REG_FSYNC = num(r"fsync\(\) cada 10: ([\d,]+) por hora", REG)
PRES = L("pc presupuesto")
MEMTOTAL = num(r"MemTotal ([\d,]+) MiB", PRES)
PRED_SUMA = num(r"= ([\d,]+) MiB\nlibre", PRES)
PRED_LIBRE = num(r"libre predicho con la pipeline: [\d,]+ − [\d,]+ = ([\d,]+) MiB", PRES)
PRED_OTRO = num(r"= (\d+) MiB, \+ margen", PRES)
PRED_OTRO_M = num(r"\+ margen \d+ = (\d+) MiB", PRES)
PRED_CABE = num(r"¿cabe\? .*? = ([+\-][\d,]+) MiB", PRES)
ESC = L("p3 resumen")
E_REPOSO, E_PIPE = num(r"reposo ([\d.]+)", ESC), num(r"pipeline ([\d.]+)", ESC)
PART = L("p3 partidas")
P_SIS = num(r"'sistema': ([\d.]+)", PART)
P_GST = num(r"'gstreamer': ([\d.]+)", PART)
P_CUDA = num(r"'cuda': ([\d.]+)", PART)
P_ENG = num(r"'engine': ([\d.]+)", PART)
P_TOTAL = num(r"'pipeline_total': ([\d.]+)", PART)
P_LIBRE = num(r"'libre': ([\d.]+)}", PART)
OTRO = num(r"'otro_proceso_mb': ([\d.]+)", PART)
SOBRA = num(r"'sobra_mb': ([\d.]+)", PART)
MD3 = L("p3 md")
RSS_PIPE = num(r"\| pipeline \| [\d,]+ \| \d+ \| [\d.]+ \| (\d+) \|", MD3)
NVMAP_PIPE = num(r"\| pipeline \| [\d,]+ \| \d+ \| ([\d.]+) \|", MD3)
VAR3 = L("p3 variantes")
ESCRITORIO_LIBRE = num(r"escalones-escritorio: libre ([\d,]+) MiB", VAR3)
MEMFREE_LIBRE = num(r"escalones-memfree: libre ([\d,]+) MiB", VAR3)
SD = L("pc microsd")
SD_MBS = num(r"= ([\d.]+) MB/s", SD)
SD_GIB = num(r"≈ (\d+) min, con la cámara", SD)
SD_GBH = num(r"sin parar: ([\d.]+) GB por hora", SD)
P4 = L("p4 resumen")
Z_P99 = num(r"'config': 'zram'.*?'ms_p99': ([\d.]+)", P4)
Z_FPS = num(r"'config': 'zram'.*?'fps_durante': ([\d.]+)", P4)
A_P99 = num(r"'config': 'archivo'.*?'ms_p99': ([\d.]+)", P4)
A_FPS = num(r"'config': 'archivo'.*?'fps_durante': ([\d.]+)", P4)
A_ESCRITO = num(r"escribió ([\d,]+) MB en la microSD", P4)
S_PEDIDOS = num(r"'config': 'sin-swap', 'pedidos_mb': (\d+)", P4)
EN = L("pc energia")
MJ_MAXN = num(r"MAXN: .*?= (\d+) mJ", EN)
MJ_5W = num(r"5W: [\d,]+ mW .*?= (\d+) mJ", EN)
CORR = L("p5 corridas")
def corr(k, campo):
    """Un dato de una corrida de muestra, de la línea de p5 corridas («m0-sin  28.2 FPS … · 78.0 °C (sube +2.0 °C/min …»)."""
    linea = re.search(r"^" + re.escape(k) + r" +(.*)$", CORR, re.M).group(1)
    return {"fps": num(r"^([\d.]+) FPS", linea), "temp": num(r"·\s+([\d.]+) °C", linea), "mj": num(r"· ([\d.]+) mJ/cuadro", linea),
            "mw": num(r"· ([\d,]+) mW", linea), "pend": num(r"sube ([+\-][\d.]+) °C/min", linea)}[campo]
CAL = L("pc calor")
CAL_FRENO = num(r"llega en (\d+) min", CAL)
CAL_ABORTA = num(r"TEMP_ABORTAR \(95\) en (\d+) min", CAL)
MD7 = L("p7 md")
ELEGIDA = num(r"Elegida: \*\*(\S+)\*\*", MD7)
PLL_MAX = num(r"PLL llegó a ([\d.]+) °C", MD7)
DEC = L("p8 decision")
DEC_FPS = num(r'"fps_sostenidos": ([\d.]+)', DEC)
DEC_MJ = num(r'"mj_por_cuadro": ([\d.]+)', DEC)
CALIENTE = num(r"elegida: (\S+)", L("p7 caliente"))
assert ELEGIDA == "m1-sin" and CALIENTE == "m1-ven" and "8/8 en verde" in L("final verificar"), (ELEGIDA, CALIENTE)
assert "rc 137" in J("registrar kill-9") and "oom_kill 0" in J("presion memoria") and "rc 3" in J("sostenido abortar")
MF = F("memfree confirma")
MEMFREE_PIPE = num(r"entrada/escalones.txt:\nreposo [\d.]+ .*?pipeline ([\d.]+)", MF)
ESCRITORIO_MIB = num(r"el reposo queda (\d+) MiB más abajo", F("escritorio romper"))


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


def mil(x: str) -> str:
    return f"{float(x.replace(',', '')):,.0f}"


e = {
    "id": "memoria", "patron": "edge", "rama": "borde", "etapa": "monitoreo", "num": 4,
    "titulo": "4 GB para todo: la memoria, el swap y la energía de la Jetson", "nav": "4 GB para todo",
    "pregunta": "La cámara ya corre en la Jetson con su engine. ¿Cuánto de los 4 GB se lleva cada pieza y cuánto queda, qué pasa cuando la memoria aprieta, "
                "y en qué modo de energía (con o sin ventilador) aguanta los 15 FPS un turno entero sin frenarse por calor?",
    "version": "2026-12-13",
}

e["mapa"] = {
    "resumen": "La estación 3 dejó en la Jetson la cadena de la cámara al veredicto: GStreamer, el engine FP16 y <code>camara.py</code>. Todo eso, más el sistema, vive en los <b>mismos 4 GB</b>: en la Nano la CPU y la GPU comparten la RAM. "
               "Aquí lo mides pieza por pieza: <code>escalones.py</code> levanta la cadena de la cámara, el contexto de CUDA, el engine y la pipeline completa, una por una, y anota cuánto cae <code>MemAvailable</code> con cada una. Antes de medir, escribes tu <b>predicción</b>; el presupuesto dice en qué te equivocaste y si cabe un segundo engine. "
               "Después la memoria aprieta a propósito: <code>presion.py</code> pide RAM hasta casi acabarla mientras la cámara corre, con tres swaps distintos (zram de fábrica, un archivo en la microSD y ninguno). "
               "Y al final, la energía: 10 minutos seguidos por corrida en los dos modos de la Nano (10 W y 5 W), con y sin ventilador, con <code>registrar.py</code> anotando <code>tegrastats</code> cada segundo. "
               "En tu Mac escribes cuatro programas: <code>registro.py</code> (lee el registrador), <code>presupuesto.py</code>, <code>swap.py</code> y <code>energia.py</code> (que escribe <code>decision.json</code>). "
               "<b>Dónde corre:</b> las mediciones, en la Jetson por SSH; lo que escribes y la decisión, en tu Mac. Mientras no traigas lo tuyo, el kit trae <b>muestras</b> del laboratorio con la forma exacta de una captura real: sus números no son de ninguna Jetson.",
    "entra": [
        "la Jetson Nano 4 GB de las estaciones 1 a 3: JetPack 4.6.x (Python 3.6.9, TensorRT 8.2.1), sin escritorio, con <code>ssh jetson-dojo</code> y la estación 3 en <code>~/dojo/camara/</code> (su engine y su <code>decision.json</code>)",
        "la cámara del JetBot en CAM0 apuntando a algo fijo y con buena luz (las corridas son de 10 minutos), el ventilador de 4 hilos en J15 y la fuente de barril",
        "en tu Mac: <code>decision.json</code> de la estación 3 (<code>~/dojo-b3/</code>), Python 3.10 o más y Docker",
    ],
    "sale": [
        "en la Jetson: <code>~/dojo/memoria/capturas/</code> con la prueba del registrador, los escalones, el swap, tres pruebas de presión y cinco corridas de 10 minutos; y la Jetson como estaba (modo 0, ventilador en automático, zram, nada en <code>/etc</code>)",
        "<code>pipeline/registro.py</code>: tu lector de <code>tegrastats</code> y del CSV del registrador, por minuto",
        "<code>pipeline/presupuesto.py</code> → <code>presupuesto.json</code> y <code>presupuesto.md</code>: lo que cuesta cada pieza contra tu predicción, lo que queda libre y si cabe un segundo engine",
        "<code>pipeline/swap.py</code> → <code>swap.json</code> y <code>swap.md</code>: el swap para la banda",
        "<code>pipeline/energia.py</code> → <code>energia.json</code>, <code>energia.md</code> y <code>decision.json</code>: el modo, el ventilador y el swap que se llevan las estaciones 5 y 7",
    ],
    "escala": [
        {"que": "La memoria", "ref": "4 GB para el sistema, la cámara, la GPU, el engine y el código, en una caja sin monitor sobre la banda",
         "taller": f"MemTotal {MEMTOTAL} MiB. Con la muestra, la pipeline de la estación 3 cuesta {mil(P_TOTAL)} MiB y deja {mil(P_LIBRE)} libres"},
        {"que": "El swap", "ref": "la microSD de la Jetson, que también guarda el sistema, durante turnos de 8 horas",
         "taller": f"zram de fábrica contra un archivo de {CASO['SWAP_ARCHIVO_MB']} MB en la microSD contra nada, pidiendo memoria con la cámara corriendo"},
        {"que": "La energía", "ref": f"≥ {CASO['FPS_META']} FPS sostenidos todo el turno, en una caja cerrada y sin que la Jetson se frene por calor",
         "taller": f"5 corridas de {CASO['MINUTOS_SOSTENIDO']} minutos: 10 W y 5 W, con y sin ventilador, y 10 W con <code>jetson_clocks</code>"},
        {"que": "La decisión", "ref": "el modo de energía, el ventilador y el swap con los que sale cada Jetson a la bodega",
         "taller": f"<code>decision.json</code> para las estaciones 5 y 7. Con las muestras: modo 5 W sin ventilador, {DEC_FPS} FPS sostenidos, zram"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de medir, las cuentas de servilleta: cuánto escribe el registrador, cuánto cuesta cada pieza según tu predicción (y si cabe otro engine), cuánto aguanta la microSD como swap, cuánto cuesta un cuadro en cada modo y a dónde llega el calor sin ventilador. "
             "Cada una en la bodega (con los números del caso) y en tu equipo (con las muestras del kit, hasta que traigas lo tuyo).",
    "cuentas": [
        {"id": "registro", "pregunta": "¿Cuánto escribe el registrador en un turno, y cuántas veces toca la microSD?",
         "formula": "bytes por fila × filas por hora (una por segundo); flush() en cada fila va al kernel, fsync() cada 10 filas va a la tarjeta",
         "ref": {"cuenta": "un turno de 8 h, una línea de tegrastats por segundo", "valor": f"≈ {REG_TURNO} MB por turno (CSV y líneas crudas)"},
         "taller": {"cuenta": "con el tamaño de las filas de la muestra", "valor": f"{REG_MBH} MB por hora; {REG_FSYNC} escrituras por hora a la microSD; un corte de luz pierde a lo más 10 s"},
         "decide": "Registrar todo el turno cuesta poco espacio. Lo que desgasta la tarjeta son las escrituras sueltas: por eso fsync cada 10 filas y no en cada una, y flush (que no toca la tarjeta) en cada fila.",
         "conceptos": ["flush-fsync", "tegrastats"],
         "comprueba": cmd(PY("pc registro"), REG, "En tu Mac, con la muestra del registrador y caso.env.")},
        {"id": "presupuesto", "pregunta": "Según tu predicción, ¿cuánto queda libre con la pipeline corriendo?",
         "formula": "MemTotal − (sistema + cámara + contexto de CUDA + bibliotecas + engine + el resto de la pipeline)",
         "ref": {"cuenta": "4 GB, de los que el firmware y el kernel se quedan una parte", "valor": f"MemTotal = {MEMTOTAL} MiB"},
         "taller": {"cuenta": f"la predicción de muestra: {PRED_SUMA} MiB entre las 6 partidas", "valor": f"{PRED_LIBRE} MiB libres, predichos"},
         "decide": "Es tu apuesta antes de medir. El paso 3 la compara partida por partida: el error que más importa es el de la partida que no pusiste (las bibliotecas de CUDA, si pensabas que el engine cuesta lo que pesa).",
         "conceptos": ["memoria-unificada", "bibliotecas", "mib"],
         "comprueba": cmd(PY("pc presupuesto"), PRES, "En tu Mac, con <code>entrada/prediccion.json</code> (la MUESTRA, hasta que escribas la tuya) y el MemTotal de la captura de los escalones.")},
        {"id": "segundo-engine", "pregunta": "¿Cabe un segundo engine en otro proceso?",
         "formula": "lo que queda libre ≥ contexto de CUDA + bibliotecas + engine (las tres otra vez: otro proceso no comparte nada) + el margen",
         "ref": {"cuenta": f"el margen de la bodega: {CASO['MARGEN_MB']} MiB que nunca se usan (MARGEN_MB)", "valor": f"predicho: {PRED_OTRO} MiB, {PRED_OTRO_M} con el margen; sobran {PRED_CABE.lstrip('+')}"},
         "taller": {"cuenta": f"medido con la muestra: {OTRO} MiB (CUDA + engine y bibliotecas) + {CASO['MARGEN_MB']}", "valor": f"cabe, y sobran {mil(SOBRA)} MiB"},
         "decide": "Si cabe, la estación 7 puede cargar el modelo nuevo al lado del viejo para compararlos. Si no, el nuevo tiene que entrar en el mismo proceso, o el viejo salir antes.",
         "conceptos": ["bibliotecas"],
         "confirma": "el paso 3 (<code>segundo_engine()</code> con lo medido)"},
        {"id": "microsd", "pregunta": "¿Cuánto tarda un swap en la microSD, y cuánto la desgasta?",
         "formula": "una A1 garantiza 500 escrituras de 4 KB por segundo; el swap escribe páginas sueltas de 4 KiB: 500 × 4 KiB por segundo",
         "ref": {"cuenta": "sacar 1 GiB de RAM a la tarjeta", "valor": f"≈ {SD_GIB} min con la cámara esperando"},
         "taller": {"cuenta": f"a {SD_MBS} MB/s sin parar", "valor": f"{SD_GBH} GB por hora: ESCRITO_MAX_MB={CASO['ESCRITO_MAX_MB']} por prueba"},
         "decide": "Un swap en la microSD no rescata a la cámara: la congela. Sirve para que algo pesado y ocasional no muera, no para la banda.",
         "conceptos": ["microsd", "swap"],
         "comprueba": cmd(PY("pc microsd"), SD, "En tu Mac. Las 500 IOPS son las de la clase A1 (el mínimo que garantiza); tu tarjeta puede dar más.")},
        {"id": "energia", "pregunta": "¿Cuánto cuesta cada cuadro en 10 W y en 5 W?",
         "formula": "energía por cuadro (mJ) = potencia (mW) ÷ FPS",
         "ref": {"cuenta": "un turno de 8 h de la bodega, con las potencias redondas de las muestras", "valor": "a 4.6 W, 37 Wh; a 7.4 W, 59 Wh (más el ventilador)"},
         "taller": {"cuenta": "con cifras redondas de las corridas de muestra (MAXN: 7,400 mW y 28.2 FPS; 5W: 4,550 mW y 18.8 FPS)", "valor": f"MAXN {MJ_MAXN} mJ por cuadro; 5W {MJ_5W}"},
         "decide": "El modo lento gasta menos por cuadro, no solo por segundo, mientras siga arriba de la meta de FPS. Si no la alcanza, no importa lo barato.",
         "conceptos": ["energia-cuadro", "nvpmodel"],
         "comprueba": cmd(PY("pc energia"), EN, "En tu Mac. Los mW y los FPS están escritos en el bloque: son de la MUESTRA, no de tu Jetson. FAN_MW es un supuesto.")},
        {"id": "modo-5w", "pregunta": "¿Cuánta GPU pierde el modo de 5 W, y alcanza para la meta?",
         "formula": "tope de la GPU en 5W ÷ tope en MAXN; si los FPS siguen a la GPU, FPS en MAXN × esa fracción",
         "ref": {"cuenta": "la guía de NVIDIA: GPU a 640 MHz en 5W contra 921.6 en MAXN", "valor": "69 %"},
         "taller": {"cuenta": "lo que la Nano puede mostrar en /sys en 5W: 614.4 MHz", "valor": "67 %: 28.2 FPS (muestra) → 18.8, arriba de 15"},
         "decide": "Es una cota, no una promesa: la CPU también pierde dos núcleos. Las corridas del paso 5 lo miden; si 5W no llega a 15 FPS en su peor minuto, se queda MAXN.",
         "conceptos": ["nvpmodel", "dvfs"],
         "confirma": "el paso 5 (las corridas m1-ven y m1-sin)"},
        {"id": "calor", "pregunta": "Sin ventilador en 10 W, ¿a dónde llega la temperatura si la corrida siguiera?",
         "formula": "minutos para llegar = (el freno − la temperatura al final) ÷ lo que sube por minuto al final",
         "ref": {"cuenta": f"el freno de la Nano: {CASO['TEMP_FRENO_CPU']} °C en la CPU, {CASO['TEMP_FRENO_GPU']} en la GPU; un turno de 480 min", "valor": "una corrida que todavía sube no dice nada del turno"},
         "taller": {"cuenta": f"la corrida m0-sin de muestra: {corr('m0-sin', 'temp')} °C al final, subiendo {corr('m0-sin', 'pend').lstrip('+')} °C por minuto", "valor": f"el freno en ≈ {CAL_FRENO} min; TEMP_ABORTAR (95) en ≈ {CAL_ABORTA}"},
         "decide": f"Una corrida cuenta solo si al final ya no sube (≤ {CASO['PENDIENTE_MAX']} °C por minuto). m0-sin queda fuera aunque nunca se frenó en 10 minutos.",
         "conceptos": ["throttling", "ventilador"],
         "comprueba": cmd(PY("pc calor"), CAL, "En tu Mac, con tu <code>corrida()</code> y la muestra de m0-sin. Es el peor caso: una línea recta, y en realidad la subida se va frenando.")},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("memoria-unificada", "Memoria unificada", "unified memory (CPU and GPU share the DRAM)",
      "En la Jetson Nano no hay memoria de video aparte: la CPU, la GPU, la cámara y el sistema usan los mismos 4 GB de RAM. Lo que se queda la GPU se le resta a todos los demás.",
      "Como un depa con un solo refri para cuatro roomies: si uno llena dos repisas, a los demás les quedan menos.",
      "Por eso el presupuesto es una sola cuenta: el engine, la cadena de la cámara, el código y el sistema salen del mismo lugar, y Linux los ve como RAM usada.",
      "Pensar en «la memoria de la GPU» como en una tarjeta de escritorio: en la Nano, una GPU llena es un sistema sin RAM."),
    c("memavailable", "MemAvailable contra MemFree (y la page cache)", "MemAvailable vs MemFree, page cache",
      "MemFree es la RAM que nadie usa. MemAvailable es lo que el kernel calcula que un programa nuevo puede pedir: cuenta también la page cache (copias de archivos en RAM), que Linux suelta si hace falta.",
      "Como un estacionamiento: MemFree cuenta los lugares vacíos; MemAvailable también los de las visitas, que se van en cuanto llega alguien.",
      f"<code>escalones.py</code> mide cada pieza como lo que cae MemAvailable. Con MemFree, el presupuesto sale cientos de MiB corto: con la variante de muestra, {MEMFREE_LIBRE} MiB libres en lugar de {mil(P_LIBRE)}.",
      "Leer la columna <code>free</code> de <code>free -m</code> como lo que queda: la que importa es <code>available</code>."),
    c("rss", "RSS: lo que ocupa un proceso", "resident set size (VmRSS)",
      "El RSS es la RAM que un proceso tiene ocupada ahora (VmRSS en /proc/PID/status). En la Jetson no cuenta, o cuenta a medias, lo que el driver le reservó para la GPU.",
      "Como pesar tu maleta y no lo que mandaste por paquetería: es tuyo, pero no está en la báscula.",
      f"Por eso el presupuesto no suma RSS. Con la muestra, los procesos del Dojo suman ≈ {RSS_PIPE} MiB de RSS con la pipeline, y lo que de verdad se fue de MemAvailable son {mil(P_TOTAL)}.",
      "Sumar el RSS de <code>htop</code> y creer que es todo: la memoria de la GPU y la page cache no están ahí."),
    c("nvmap", "nvmap, NvMapMemUsed y CMA", "nvmap allocator, NvMapMemUsed, CMA (contiguous memory allocator)",
      "nvmap es el driver de NVIDIA que reparte RAM a la GPU, la cámara y el circuito de imagen; NvMapMemUsed en /proc/meminfo dice cuánto tiene, sin sudo. CMA es RAM contigua reservada que se presta mientras nadie la pide.",
      "Como el inventario de la bodega: dice cuánto ocupa el área de la GPU aunque la nómina de cada empleado (el RSS) no lo mencione.",
      "Es el segundo testigo de cada escalón: si MemAvailable cae y NvMapMemUsed sube, esa memoria se fue a la GPU. El detalle por proceso está en <code>/sys/kernel/debug/nvmap/iovmm/clients</code>, y pide root.",
      f"Tomar NvMapMemUsed como todo lo que cuesta la GPU: con la muestra, explica ≈ {float(NVMAP_PIPE):.0f} MiB de los {mil(P_TOTAL)} que cuesta la pipeline. El resto es memoria normal de los procesos."),
    c("mib", "MiB contra MB", "mebibyte (MiB) vs megabyte (MB)",
      "Un MB son 1,000,000 bytes; un MiB, 1,048,576 (1024 × 1024). /proc/meminfo da kB que son KiB, y los «MB» de tegrastats son MiB: su 3956MB es MemTotal ÷ 1024.",
      "Como una docena contra una docena de panadero: casi igual, y la diferencia crece con la cantidad.",
      "El presupuesto va en MiB, como lo dan <code>/proc/meminfo</code> y <code>tegrastats</code>. Lo escrito en la microSD va en MB, como se venden las tarjetas. A 4 GB, confundirlos es ≈ 5 % de error.",
      "Sumar cifras de tegrastats o de /proc/meminfo (MiB) con las de una hoja de datos o de la microSD (MB) sin convertir: a 4 GB, la diferencia ya es de ≈ 200."),
    c("bibliotecas", "El contexto de CUDA y las bibliotecas", "CUDA context, cuBLAS / cuDNN / TensorRT libraries",
      "Antes de inferir, un proceso crea un contexto de CUDA y carga cuBLAS, cuDNN y TensorRT. NVIDIA dice que en la Nano esas bibliotecas cuestan 600–800 MiB; el engine FP16 de muestra pesa ≈ 47 MiB.",
      "Como abrir un restaurante para servir un platillo: la receta es una hoja, pero hay que prender la cocina entera.",
      f"Por eso un engine de 47 MiB no cuesta 47 MiB: con la muestra, el escalón del engine (con sus bibliotecas) costó {float(P_ENG):.0f} MiB. Y un segundo engine en <b>otro</b> proceso las paga otra vez; en el mismo proceso costaría ≈ sus pesos y sus activaciones (no se midió).",
      "Predecir con el tamaño del archivo. Y para el contexto de CUDA solo no hay una cifra publicada para la Nano: se mide (la predicción de muestra lo marca «[sin fuente]»)."),
    c("oom", "El OOM killer", "out-of-memory killer, oom_score_adj",
      "Cuando se acaban la RAM y el swap, el kernel elige un proceso y lo mata sin aviso (SIGKILL, como kill -9) para seguir vivo. Elige por puntaje; oom_score_adj (de −1000 a 1000) lo sube o lo baja.",
      "Como el capitán de un globo que tira lastre: no pregunta, y a veces lo que tira es la cámara.",
      f"<code>presion.py</code> se pone primero en la fila (1000) y tiene una guarda: se detiene si lo que todavía se puede pedir (MemAvailable más el swap libre, con el de zram contado a la mitad, porque zram vive en la misma RAM) baja de {CASO['RESERVA_PRESION_MB']} MiB, antes de que el kernel tenga que elegir.",
      "Creer que el OOM killer mata al que pidió de más: puede matar a <code>camara.py</code>. Y un proceso muerto con SIGKILL no alcanza a cerrar sus archivos."),
    c("swap", "Swap y swappiness", "swap space, vm.swappiness",
      "El swap guarda fuera de la RAM las páginas que nadie está usando; si alguien las vuelve a tocar, el kernel las trae de regreso, y eso tarda. Swappiness (60 de fábrica) dice qué tanto lo prefiere.",
      "Como la bodega de una tienda: lo que no se vende va atrás; si un cliente lo pide, alguien tiene que ir por ello.",
      "El swap no hace la RAM más grande: hace que quedarse sin RAM sea lento en lugar de mortal. La prueba de presión mide qué tan lento, y qué les pasa a los FPS de la cámara mientras.",
      "Probar el swap sin la cámara corriendo: lo que importa es si la pipeline sigue a 15 FPS mientras el kernel mueve páginas."),
    c("zram", "zram: swap comprimido en la RAM", "zram (compressed RAM block device)",
      "zram es un disco dentro de la RAM que comprime lo que recibe. JetPack lo prende de fábrica (nvzramconfig): 4 dispositivos, la mitad de la RAM en total, compresor lzo, prioridad 5.",
      "Como empacar al vacío la ropa de invierno: sigue en el mismo clóset, pero ocupa menos.",
      "Mandar una página a zram cuesta CPU, no microSD. Apagarlo es <code>swapoff</code> y luego <code>echo 1 &gt; /sys/block/zramN/reset</code>: <code>systemctl stop nvzramconfig</code> no apaga nada (el servicio no tiene ExecStop). Prenderlo: <code>systemctl start nvzramconfig</code>.",
      "Quitar zram porque «se lleva la mitad de la RAM»: la mitad es su tamaño máximo; solo ocupa lo que guarda, comprimido."),
    c("microsd", "La microSD: IOPS y desgaste", "random-write IOPS (A1 class), flash wear",
      "Una microSD A1 garantiza 500 escrituras aleatorias de 4 KB por segundo (≈ 2 MB/s). Su memoria flash aguanta un número limitado de escrituras: escribir sin parar la desgasta.",
      "Como un cuaderno con hojas que se pueden borrar pocas veces: escribir y borrar el mismo renglón todo el día lo rompe.",
      f"Un archivo de swap en la microSD escribe páginas sueltas de 4 KiB. Con la muestra, la prueba con archivo escribió {A_ESCRITO} MB y la cámara bajó a {A_FPS} FPS: fuera para la banda.",
      "Copiar la receta de internet (un archivo de swap en <code>/etc/fstab</code>) «para tener más memoria»: en la banda, cada apretón escribe en la tarjeta del sistema."),
    c("flush-fsync", "flush() contra fsync()", "flush (to the kernel) vs fsync (to the disk)",
      "flush() pasa lo que Python tiene en su búfer al kernel: sobrevive a un kill -9. fsync() le pide al kernel que lo escriba en la tarjeta: sobrevive a un corte de luz, y cuesta una escritura.",
      "flush es echar la carta al buzón; fsync es esperar a que el cartero la entregue.",
      f"<code>registrar.py</code> hace flush en cada fila y fsync cada 10: si se corta la luz se pierden a lo más 10 s, y la microSD recibe {REG_FSYNC} escrituras por hora en lugar de 3,600.",
      "Quitar el flush «para no gastar la microSD»: flush no toca la tarjeta, y sin él un kill -9 pierde todo lo que estaba en el búfer (≈ 8 KB de filas)."),
    c("tegrastats", "tegrastats y el registrador", "tegrastats utility, CSV logger",
      "tegrastats imprime cada segundo una línea con la RAM, el swap, la CPU, la GPU (GR3D), las temperaturas y la potencia de la Jetson. Con sudo da también las frecuencias de la memoria y de la GPU.",
      "Como el tablero de un coche: velocidad, temperatura y gasolina en una sola mirada.",
      "<code>registrar.py</code> la corre como proceso hijo y la vuelve un CSV de columnas fijas, con la línea cruda aparte por si el parser no entiende algo. Tu <code>parsear()</code> lee esa misma línea en la Mac.",
      "Parsear por posiciones: un núcleo apagado dice «off», sin sudo GR3D sale sin «@MHz», y los rieles de potencia cambian de orden entre versiones."),
    c("dvfs", "DVFS y el tope de frecuencia", "dynamic voltage and frequency scaling (DVFS), max frequency cap",
      "DVFS sube y baja la frecuencia (y el voltaje) de la CPU y la GPU según la carga: en reposo van lento para gastar menos. El modo de energía pone el tope: la frecuencia máxima permitida.",
      "Como un coche con limitador: aceleras según la subida, pero nunca pasas del tope.",
      "Que la GPU esté a 76 MHz en reposo es normal. Un freno no se ve en la frecuencia de ahora sino en el tope (<code>scaling_max_freq</code> de la CPU, <code>max_freq</code> de la GPU): <code>registrar.py</code> anota los dos.",
      "Ver una frecuencia baja en tegrastats y concluir «throttling»: con poca carga, DVFS la baja solo."),
    c("nvpmodel", "nvpmodel: los modos de energía", "nvpmodel power modes (MAXN, 5W)",
      "nvpmodel elige el modo de energía. En la Nano: 0 = MAXN (10 W, 4 núcleos, CPU 1479 MHz, GPU 921.6) y 1 = 5W (2 núcleos, CPU 918, GPU 640, según la guía). El modo sobrevive al reinicio.",
      "Como el modo de ahorro de un celular: menos núcleos y relojes más bajos, la misma app.",
      "En 5W la GPU tiene ≈ 2/3 de su reloj (en <code>/sys</code> puede leerse 614.4 MHz, no 640): si los FPS la siguen, 28.2 → 18.8 con la muestra, todavía arriba de 15. <code>sostenido.sh</code> la deja en modo 0 al terminar, aunque lo cortes con Ctrl+C.",
      "Olvidar que el modo se queda al reiniciar: la Jetson que «anda lenta» desde ayer sigue en 5W."),
    c("jetson-clocks", "jetson_clocks", "jetson_clocks (pin clocks to the mode maximum)",
      "jetson_clocks pone la frecuencia mínima igual a la máxima del modo: CPU, GPU y memoria siempre al tope. No sube el tope, no quita el freno térmico y desde L4T 32.4 no prende el ventilador sin --fan.",
      "Como manejar siempre a fondo en primera: responde al instante y gasta todo el tiempo.",
      f"Quita la espera de DVFS a cambio de potencia y calor. Con la muestra: {corr('m0-ven-clocks', 'fps')} FPS contra {corr('m0-ven', 'fps')}, y {float(corr('m0-ven-clocks', 'mj')):.0f} mJ por cuadro contra {float(corr('m0-ven', 'mj')):.0f}. Se guarda antes con <code>--store</code> y se regresa con <code>--restore</code>.",
      "<code>--store</code> pregunta «Can I overwrite it? Y/N» si el archivo ya existe, y un script se queda colgado esperando: <code>sostenido.sh</code> lo borra antes."),
    c("throttling", "Throttling térmico", "thermal throttling (soctherm)",
      "Cuando la Jetson se calienta demasiado, el kernel baja el tope de frecuencia para enfriarla. En la Nano el freno por software empieza a 97 °C en la CPU y 97.5 °C en la GPU; a 102 °C se apaga.",
      "Como un corredor que baja el ritmo cuando se ahoga, antes de desmayarse.",
      f"<code>throttling()</code> lo busca como un tope que baja con carga, o una temperatura en el freno. PLL-therm ≥ {CASO['TEMP_PLL_DRAM']} °C no es un freno: la memoria se refresca el doble (dmesg: «Enabling 2x refresh.»). PMIC@100C sale siempre: está fijo, no es una lectura.",
      "Creer que 10 minutos sin freno prueban un turno de 8 horas: si la temperatura todavía sube al final, el freno puede llegar después."),
    c("ventilador", "El ventilador PWM", "PWM fan (temp_control, target_pwm)",
      "El ventilador de 4 hilos va en J15. Con /sys/devices/pwm-fan/temp_control=1 (de fábrica) va en automático y prende cerca de 51 °C; con 0 queda en manual y manda target_pwm (0–255).",
      "Como el termostato del aire: en automático decide solo; en manual decides tú, y él no te corrige.",
      "«Sin ventilador» es <code>temp_control=0</code> y <code>target_pwm=0</code>: si solo pones <code>target_pwm=0</code>, el automático lo vuelve a subir. Al terminar, <code>sostenido.sh</code> regresa <code>temp_control=1</code>.",
      "Dar por hecho que se paró: algunos ventiladores van a 5 V fijos y no obedecen al PWM. Hay que mirarlo."),
    c("energia-cuadro", "Potencia contra energía por cuadro", "power (mW) vs energy per frame (mJ)",
      "La potencia (mW) es lo que gasta la Jetson cada segundo; la energía por cuadro (mJ) es potencia ÷ FPS: lo que cuesta cada cuadro. POM_5V_IN de tegrastats es la potencia que entra a la tarjeta.",
      "Como el consumo de un coche: litros por hora contra litros por kilómetro. Uno lento gasta menos por hora, y no siempre por kilómetro.",
      f"Con la muestra, 5W gasta {float(corr('m1-sin', 'mj')):.0f} mJ por cuadro contra {float(corr('m0-ven', 'mj')):.0f} de MAXN: más barato por cuadro y todavía arriba de 15 FPS. El ventilador se supone fuera de POM_5V_IN, con {CASO['FAN_MW']} mW (FAN_MW, un supuesto que tu corrida confirma).",
      "Elegir el modo por los mW: lo que se paga es cada cuadro con veredicto, y la meta de FPS manda primero."),
]

# ---------------------------------------------------------------- mundo
e["mundo"] = {
    "resumen": "El kit tiene tres mitades. <b>Para la Jetson</b> (Python 3.6 y bash, en <code>~/dojo/memoria/</code>): <code>preparar.sh</code> (solo revisa), <code>registrar.py</code> (el registrador de <code>tegrastats</code>), <code>escalones.py</code> con <code>cuda_ctx.py</code> (la memoria pieza por pieza), <code>presion.py</code> (pide memoria hasta su guarda), <code>swap.sh</code> (ve y cambia el swap sin tocar <code>/etc</code>), <code>sostenido.sh</code> (10 minutos en un modo, y lo regresa todo) y <code>por_segundo.py</code>. Usan la estación 3 que ya está en <code>~/dojo/camara/</code>. "
               "<b>Para tu Mac, con la Jetson</b>: <code>llevar.sh</code> y <code>traer.sh</code>. "
               "<b>Para tu Mac, solo</b>: lo que escribes, <code>contenedor.sh</code> (un Ubuntu 18.04 de ARM con el Python de la Jetson, en Docker) y 20 <b>muestras</b> (las capturas del laboratorio, tu predicción de ejemplo y la decisión de la estación 3) más 7 variantes que salen mal a propósito, con la forma exacta de las reales: no son de ninguna Jetson.",
    "trae": [
        {"que": "jetson/registrar.py, escalones.py y cuda_ctx.py", "detalle": "El registrador: <code>tegrastats</code> como proceso hijo, una fila de CSV por línea con <code>flush()</code> en cada una y <code>fsync()</code> cada 10, la línea cruda aparte, un archivo nuevo cada hora y un cierre limpio con Ctrl+C. Los escalones: reposo (con sudo, vacía la page cache antes), la cadena de la cámara, el contexto de CUDA, el engine y la pipeline completa, con <code>MemAvailable</code>, <code>/proc/meminfo</code> completo, una línea de <code>tegrastats</code> y el RSS de cada proceso por escalón."},
        {"que": "jetson/presion.py y swap.sh", "detalle": "La presión: trozos de 64 MiB que se tocan página por página, con lo que tarda cada trozo, las páginas que van y vienen del swap y lo escrito en la microSD; se pone primero en la fila del OOM killer y se detiene antes de él. El swap: <code>ver</code>, <code>zram-off</code> (swapoff y reset), <code>archivo</code> (con <code>dd</code>, nunca en <code>/etc/fstab</code>), <code>quitar-archivo</code> y <code>zram-on</code>; <code>--simular</code> dice qué haría."},
        {"que": "jetson/sostenido.sh y por_segundo.py", "detalle": "Guarda cómo estaba la Jetson, la enfría con el ventilador hasta 45 °C, pone el modo, el ventilador y (con <code>--clocks</code>) <code>jetson_clocks</code>, corre la cámara de la estación 3 diez minutos con el registrador, la detiene si llega a 95 °C y, al salir (aunque sea con Ctrl+C), lo regresa todo: modo 0, <code>jetson_clocks --restore</code> y el ventilador en automático."},
        {"que": "mac/llevar.sh, traer.sh y contenedor.sh", "detalle": "La ida (los scripts, <code>caso.env</code> y la decisión de la estación 3, revisando por SSH que el engine de la Jetson sea el de esa decisión), la vuelta (las capturas a <code>entrada/</code>; las anteriores a <code>entrada/anteriores/</code>) y el contenedor donde se probaron los scripts de la Jetson; con <code>--memoria 512m</code>, con un límite de memoria."},
        {"que": "caso.env, verificar.py y romper.py", "detalle": "Los números del caso, cada uno con su fuente o <code>[supuesto]</code>: la meta (15 FPS), el margen (300 MiB), el swap de prueba (2 GB), los frenos (97 y 97.5 °C), el aborto (95), el arranque frío (45) y lo que se acepta escribir en la microSD (100 MB). Los 8 checks y las 6 fallas."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/registro.py", "hace": "Paso 2: <code>parsear()</code> una línea de <code>tegrastats</code> (también las raras), <code>leer_csv()</code> del registrador (también uno cortado), <code>por_minuto()</code> y <code>resumen()</code>."},
        {"archivo": "pipeline/presupuesto.py", "hace": "Paso 3: <code>leer_escalones()</code>, <code>partidas()</code> (cuánto costó cada pieza), <code>comparar()</code> contra tu predicción y <code>segundo_engine()</code>."},
        {"archivo": "pipeline/swap.py", "hace": "Paso 4: <code>leer_presion()</code>, <code>resumen_presion()</code> (p99 por trozo, lo escrito, los FPS durante) y <code>recomendar()</code> el swap para la banda."},
        {"archivo": "pipeline/energia.py", "hace": "Pasos 5 a 7: <code>corrida()</code> (FPS y temperatura por minuto, potencia, energía por cuadro), <code>throttling()</code> y <code>decidir()</code>; escribe <code>decision.json</code>."},
    ],
    "requisitos": [
        "Una Mac con Python 3.10 o más nuevo (se probó con 3.14.3), sin paquetes para tu código, y Docker para <code>contenedor.sh</code>",
        "La estación 3 de esta rama terminada: <code>~/dojo/camara/</code> en la Jetson (con su engine) y su <code>decision.json</code> en <code>~/dojo-b3/</code> de tu Mac",
        "La Jetson con la cámara apuntando a algo fijo y con buena luz, el ventilador PWM en J15 y la fuente de barril. Para las corridas: ≈ 1.5 horas",
    ],
    "sustituciones": [
        {"nube": "La Jetson del laboratorio", "local": "Las MUESTRAS del laboratorio en entrada/, hasta que traigas tus capturas", "diferencia": "Tienen la forma exacta de las reales (con las líneas de <code>tegrastats</code> y <code>/proc/meminfo</code> de una Nano con JetPack 4.6), pero sus números son simulados: el presupuesto, el swap y la energía lo dicen («MUESTRAS»)."},
        {"nube": "La Jetson, para probar los scripts", "local": "El contenedor de mac/contenedor.sh (Ubuntu 18.04 de ARM, Python 3.6.9) con una Jetson de mentira", "diferencia": "Prueba que los scripts corren en Python 3.6, escriben la forma correcta, se detienen limpio y regresan lo que cambian. No hay GPU, cámara, zram, ventilador ni sensores de verdad: ninguna cifra de ahí es una medición."},
        {"nube": "Un turno de 8 horas", "local": "Corridas de 10 minutos, empezando frías", "diferencia": "Diez minutos alcanzan si la temperatura deja de subir al final; si sigue subiendo, la corrida no dice nada del turno y queda fuera."},
    ],
    "arranque": "unzip borde-memoria.zip && cd borde-memoria\npython3 verificar.py mundo scripts capturas",
    "python": "python3",
}

# ---------------------------------------------------------------- el guiado
SSH = "ssh -t jetson-dojo"
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.10 o más, las muestras completas, caso.env con las cifras del laboratorio y los scripts de la Jetson sanos.",
    conceptos=["memoria-unificada"],
    explica="Lo que se piensa en esta estación corre en tu Mac; lo que se mide, en la Jetson, con los scripts del kit. En la Mac no hace falta nada más que Python (y Docker para probar lo de la Jetson): tu código no usa paquetes. "
            "<code>verificar.py mundo scripts capturas</code> revisa Python, las muestras, <code>caso.env</code> (que aborte antes del freno de 97 °C), que los scripts de la Jetson sean de Python 3.6 con sus guardas, y que las capturas de <code>entrada/</code> estén completas y sean del engine de la estación 3. "
            "Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version", L("p0 python")),
        cmd("find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts capturas", L("p0 verificar")),
        cmd(f"{V} registro presupuesto swap energia listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada."),
        cmd("grep -E '^[A-Z_]+=' caso.env", L("p0 caso"), "Los números del caso; cada uno trae su fuente en <code>caso.env</code>."),
    ],
    verifica="<code>verificar.py mundo scripts capturas</code> en verde.",
    ojo="Esta estación necesita la estación 3 terminada (<code>~/dojo/camara/</code> en la Jetson con su engine, y su <code>decision.json</code> en tu Mac). Y la Jetson sin escritorio: con el escritorio prendido, el presupuesto sale ≈ 800 MB más corto (es una de las fallas).",
))

G.append(dict(n=1, id="scripts", titulo="Los scripts: dónde corre cada uno, y los de la Jetson en su Python",
    objetivo="Saber qué hace cada script y en qué máquina corre, probarlos en un contenedor con el Python de la Jetson, llevarlos y revisar que la Jetson tenga todo.",
    conceptos=["memoria-unificada"],
    explica="Siete scripts corren <b>en la Jetson</b> (<code>~/dojo/memoria/</code>): <code>preparar.sh</code>, <code>registrar.py</code>, <code>escalones.py</code> con <code>cuda_ctx.py</code>, <code>presion.py</code>, <code>swap.sh</code>, <code>sostenido.sh</code> y <code>por_segundo.py</code>. No copian la estación 3: la usan donde está, en <code>~/dojo/camara/</code>. Los de <code>mac/</code> corren <b>en tu Mac</b>. "
            "La Jetson trae <b>Python 3.6.9</b>; <code>mac/contenedor.sh</code> arma en tu Mac un Ubuntu 18.04 de ARM con ese Python para probarlos. "
            "Lo que mides en esta estación es <b>una sola memoria</b>: en la Nano, la CPU y la GPU comparten los 4 GB, así que la cámara, el engine y el sistema se restan del mismo lugar. "
            "Luego copias la <code>decision.json</code> de la estación 3 y <code>llevar.sh</code> lo manda todo; revisa por SSH que el engine de la Jetson sea el de esa decisión. <code>preparar.sh</code> solo revisa, y <code>j1 sys</code> lee lo que la Jetson dice de sí misma: el modo de energía, las frecuencias, las zonas térmicas, el ventilador, la memoria de la GPU (<code>NvMapMemUsed</code>, paso 3) y el swap (paso 4).",
    codigo=[archivo("jetson/preparar.sh", "bash", "Viene en el kit: corre en la Jetson. Solo revisa; no instala ni cambia nada.", base=KIT)],
    comandos=[
        cmd("file jetson/* mac/* | sed \"s/, with very long lines ([0-9]*)//\"", L("p1 file"), "Los .sh y los .py, texto con saltos de Linux."),
        cmd("for f in jetson/*.sh mac/*.sh; do bash -n \"$f\" && echo \"$f: sintaxis ok\"; done", L("p1 bash"), "<code>bash -n</code> lee el script sin correrlo: solo revisa la sintaxis."),
        cont("bash mac/contenedor.sh sh -c \\\n  '" + re.search(r"^paso \"p1 contenedor\" bash mac/contenedor.sh sh -c \\\n  '([^']*)'$", PROBAR, re.M).group(1) + "'",
             L("p1 contenedor"), "En tu Mac, en el contenedor. La primera vez arma la imagen (≈ 1–2 min). Es Python 3.6.9 en ARM, como la Jetson; no es la Jetson."),
        cmd(f"{V} scripts", L("p1 verificar")),
        jet("m1 llevar", "cp ~/dojo-b3/decision.json entrada/estacion3/\nbash mac/llevar.sh",
            "En tu Mac, con la Jetson prendida. Segundos. Lo que deberías ver: «== la decisión de la estación 3: --pre vic, engine …» (ya sin «MUESTRA»), lo que viaja (≈ 108K, 10 archivos) y «✓ en jetson-dojo:~/dojo/memoria/ · la estación 3 está en ~/dojo/camara/ con el mismo engine».", donde="mac-jetson"),
        jet("j1 preparar", f"{SSH} 'sudo -v && bash ~/dojo/memoria/preparar.sh'",
            "En la Jetson. ≈ 5 s (te pide la contraseña de sudo una vez). Lo que deberías ver: una línea ✓ por archivo de la estación 3 y por comando (<code>tegrastats</code>, <code>nvpmodel</code>, <code>jetson_clocks</code>…), el modo, el ventilador, las 6 zonas térmicas, el swap (4 <code>/dev/zram</code>), que arranca sin escritorio, el espacio en <code>/var</code>, la cámara libre y, al final, «✓ lista para la estación 4». Si una línea dice ✗, trae su arreglo."),
        jet("j1 sys", "ssh jetson-dojo 'nvpmodel -q\ncat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq\nls /sys/class/devfreq/\ncat /sys/devices/gpu.0/devfreq/57000000.gpu/max_freq /sys/devices/gpu.0/devfreq/57000000.gpu/available_frequencies\nfor z in /sys/devices/virtual/thermal/thermal_zone*; do echo $z $(cat $z/type) $(cat $z/temp); done\nls /sys/devices/pwm-fan/\ncat /sys/devices/pwm-fan/temp_control /sys/devices/pwm-fan/target_pwm\ngrep -i nvmap /proc/meminfo\ngrep -e MemTotal -e CmaTotal /proc/meminfo\nsystemctl cat nvzramconfig | head -20\ncat /proc/swaps\nlsblk -d'",
            "En la Jetson. Segundos; solo lee. Lo que deberías ver: «NV Power Mode: MAXN» y 0, el tope de la CPU (1479000 kHz en MAXN) y el de la GPU (921600000 Hz), las 6 zonas (AO, CPU, GPU, PLL, PMIC-Die, thermal-fan-est) en milicelsius, <code>temp_control</code> en 1, <code>NvMapMemUsed</code> y <code>NvMapMemFree</code>, el servicio de zram, 4 zram en <code>/proc/swaps</code> y <code>mmcblk0</code> (la microSD)."),
        cont(CONT_CMD("preparar", PROBAR_J), J("preparar"),
             f"Así se ve <code>preparar.sh</code> en el contenedor de la Mac, {FALSA}: por eso «PMIC-Die 100.0» con todo lo demás a 38 °C, un swap que no es zram, 11 GB disponibles y «sin systemctl». No es tu Jetson."),
    ],
    verifica="<code>verificar.py scripts</code> en verde: los scripts de la Jetson sin nada de Python 3.7 o más, los de bash con saltos LF, y las guardas (<code>flush()</code> y <code>fsync()</code> en el registrador, <code>MemAvailable</code> en los escalones, la guarda de <code>presion.py</code>, la restauración de <code>sostenido.sh</code> y nada en <code>/etc/fstab</code>).",
    ojo="En cuanto copies tu <code>decision.json</code>, <code>verificar.py capturas</code> dirá que las capturas de muestra son de otro engine: es cierto, y se arregla solo cuando traes las tuyas (paso 8). Si <code>preparar.sh</code> dice que arrancó con <code>graphical.target</code>: <code>sudo systemctl set-default multi-user.target</code> y reinicia antes de medir.",
    en_pagina={"conceptos": ["memoria-unificada"]}))

G.append(dict(n=2, id="registro", titulo="El registrador: tegrastats a un CSV que sobrevive a un corte",
    objetivo="registrar.py en la Jetson (normal, con Ctrl+C y con kill -9); parsear() y leer_csv(): leer la línea de tegrastats y el CSV, aunque venga cortado.",
    conceptos=["tegrastats", "mib", "flush-fsync"],
    explica="Todo lo que sigue se mide con un registro de <code>tegrastats</code>, una línea por segundo. <code>registrar.py</code> la corre como proceso hijo y escribe dos archivos: un CSV con columnas fijas (<code>t_s, ram_mb, … pin_mw, cpu_max_mhz, gpu_max_mhz</code>) y las líneas crudas aparte. Arriba del CSV anota con qué se midió: el modo, el ventilador, el kernel, L4T y los topes de frecuencia. "
            "Cada fila va con <code>flush()</code> (al kernel: sobrevive a un kill -9) y cada 10, <code>fsync()</code> (a la tarjeta: sobrevive a un corte de luz). Al cerrar bien escribe <code>«# fin …»</code>; si no está, el registro se cortó. "
            "Los «MB» de <code>tegrastats</code> son MiB, y sin sudo GR3D sale sin frecuencia: por eso el registrador corre <code>sudo -n tegrastats</code> con <code>--sudo</code>. "
            "En tu Mac escribes <code>parsear()</code> (una línea a un diccionario, también las raras: núcleos <code>off</code>, GR3D sin <code>@</code>, las lecturas de potencia <code>POM_…</code> en otro orden), <code>leer_csv()</code>, <code>por_minuto()</code> y <code>resumen()</code>.",
    codigo=[{"lang": "python", "path": "pipeline/registro.py", "code": code("pipeline/registro.py"), "nota": "<code>parsear()</code>, <code>leer_csv()</code>, <code>por_minuto()</code> y <code>resumen()</code> son tuyas; lo demás viene hecho."}],
    comandos=[
        cmd("head -12 entrada/registrar-prueba.csv | cut -c1-150; echo …; tail -2 entrada/registrar-prueba.csv | cut -c1-150", L("p2 csv"), "La MUESTRA: la cabecera con lo que se anotó al empezar, las columnas y la línea <code># fin</code>."),
        cmd("head -2 entrada/registrar-prueba.tegrastats.txt", L("p2 crudas"), "Las líneas crudas (MUESTRA), con la forma de las de una Nano con JetPack 4.6."),
        cont(CONT_CMD("p2 contenedor"), L("p2 contenedor"), f"En el contenedor, {FALSA}. Por eso «no es una Jetson» y los topes «?»: la forma del CSV es la buena; los números, no."),
        jet("j2 tegrastats", f"{SSH} 'sudo -v && timeout 3 tegrastats --interval 1000; timeout 3 sudo tegrastats --interval 1000; timeout 4 tegrastats --interval 1000 | cat'",
            "En la Jetson. ≈ 10 s. Tres veces la misma línea: sin sudo, con sudo y por un tubo (como la lee <code>registrar.py</code>). Lo que deberías ver: con sudo, <code>EMC_FREQ</code> y <code>GR3D_FREQ</code> con <code>@</code> y su frecuencia; sin sudo, quizá sin ella; y por el tubo, que las líneas salen una por segundo (si salen de golpe al final, <code>tegrastats</code> guarda su salida en un búfer)."),
        jet("j2 registrar", f"{SSH} 'sudo -v && python3 ~/dojo/memoria/registrar.py --etiqueta prueba --segundos 30 --sudo && tail -3 ~/dojo/memoria/capturas/registrar-prueba.csv'",
            "En la Jetson. ≈ 35 s. Lo que deberías ver: «✓ 30 filas · 1 parte(s) · segundos» y la última fila seguida de <code># fin segundos filas 30</code>."),
        cmd(PY("p2 parsear"), L("p2 parsear"), "Tu <code>parsear()</code> con la línea de NVIDIA y con una rara (fecha delante, dos núcleos <code>off</code>, GR3D sin <code>@</code>, rieles en otro orden)."),
        cmd("python3 pipeline/registro.py", L("p2 registro"), "Con la MUESTRA."),
        cmd(PY("p2 sin-flush"), L("p2 sin-flush"), "Tu <code>leer_csv()</code> con una variante de muestra: el registrador sin <code>flush()</code>, matado con kill -9. Pocas filas, la última cortada y sin <code># fin</code>."),
        cont(CONT_CMD("registrar kill-9", PROBAR_J), J("registrar kill-9"),
             f"El kill -9 de verdad, en el contenedor ({FALSA}): con <code>flush()</code> en cada fila, el CSV tiene las 7 filas, la última entera. No hay <code># fin</code> porque nadie alcanzó a escribirlo."),
        jet("j2 kill9", "ssh jetson-dojo 'cd ~/dojo/memoria && (python3 registrar.py --etiqueta corte > /dev/null 2>&1 &); sleep 12; pkill -9 -f \"[r]egistrar.py --etiqueta corte\"; sleep 1; pkill -f \"[t]egrastats --interval\"; grep -c \"^[0-9]\" capturas/registrar-corte.csv; tail -1 capturas/registrar-corte.csv'",
            "En la Jetson. ≈ 15 s. Lo mismo en tu Jetson: ≈ 12 filas y la última entera, sin <code># fin</code>. El segundo <code>pkill</code> detiene el <code>tegrastats</code> que quedó huérfano (nadie le avisó)."),
        cmd(f"{V} registro", L("p2 verificar")),
    ],
    verifica="<code>verificar.py registro</code> en verde: tu <code>parsear()</code> da lo mismo que el del registrador en las 30 líneas de la muestra y en las raras, y tu lectura de <code>registrar-prueba.csv</code> tiene sus filas y su <code># fin</code>.",
    ojo="Si un registro no trae <code># fin</code>, se cortó: lo que tiene sirve, pero no se sabe si el final era normal. Y una línea que tu parser no entiende no se tira: se cuenta y se dice.",
    en_pagina={"conceptos": ["tegrastats", "mib", "flush-fsync"], "precalculos": ["registro"]}))

G.append(dict(n=3, id="presupuesto", titulo="Los escalones: cuánto cuesta cada pieza, contra tu predicción",
    objetivo="La predicción en entrada/prediccion.json antes de medir; escalones.py en la Jetson; leer_escalones(), partidas(), comparar() y segundo_engine().",
    conceptos=["memavailable", "rss", "nvmap", "bibliotecas"],
    explica="Primero <b>predices</b>, en <code>entrada/prediccion.json</code>: cuántos MiB se lleva el sistema (la estación 1 lo midió sin escritorio), la cadena de la cámara, el contexto de CUDA, las bibliotecas de CUDA y TensorRT (600–800 MiB, según NVIDIA), el engine (su tamaño en disco) y el resto de la pipeline, cada uno con su fuente. "
            "Después <code>escalones.py</code> levanta las piezas una por una en la Jetson: <b>reposo</b> (con sudo, vacía la page cache antes), <b>gstreamer</b> (la cadena de la cámara hasta un <code>fakesink</code>, un final que tira los cuadros), <b>cuda</b> (un proceso que crea el contexto y se queda dormido), <b>engine</b> (el mismo proceso carga el engine de la estación 2 e infiere una vez) y <b>pipeline</b> (todo apagado y <code>camara.py</code> completo). "
            "Cada pieza cuesta lo que cae <code>MemAvailable</code>; <code>NvMapMemUsed</code>, la RAM de <code>tegrastats</code> y el RSS van como testigos. "
            "En tu Mac, <code>partidas()</code> resta un escalón del otro, <code>comparar()</code> lo pone junto a tu predicción con el error en MiB y en %, y <code>segundo_engine()</code> dice si cabe otro engine en otro proceso con el margen.",
    codigo=[{"lang": "python", "path": "pipeline/presupuesto.py", "code": code("pipeline/presupuesto.py"), "nota": "<code>leer_escalones()</code>, <code>partidas()</code>, <code>comparar()</code> y <code>segundo_engine()</code> son tuyas; <code>revisar()</code>, <code>testigos()</code>, <code>todo()</code>, <code>markdown()</code> y <code>main()</code> vienen hechas."}],
    comandos=[
        cmd("cat entrada/prediccion.json", L("p3 prediccion"), "La predicción de MUESTRA, con la fuente de cada partida. La tuya va antes de medir: si la escribes después, ya no es una predicción."),
        jet("m3 prediccion", "cat entrada/prediccion.json",
            "En tu Mac, <b>antes</b> de correr los escalones en tu Jetson: tu predicción, con tus números y tus fuentes (las 6 partidas en MiB). Se guarda como salida de la primera sesión para que se vea qué se predijo antes de medir.", donde="mac-jetson"),
        jet("j3 escalones", f"{SSH} 'sudo -v && python3 ~/dojo/memoria/escalones.py'",
            "En la Jetson. ≈ 2 min; usa la cámara (que nada más la tenga abierta). Lo que deberías ver: una línea por escalón con su MemAvailable en MiB (reposo, gstreamer, cuda, engine, pipeline), bajando, y «✓ 5 escalones → …/capturas/escalones.txt»."),
        cmd("grep -n \"^### \" entrada/escalones.txt", L("p3 secciones"), "La captura de MUESTRA: una sección por escalón."),
        cmd("sed -n '/^### resumen/,/^### fin/p' entrada/escalones.txt | sed '1d;$d'", L("p3 resumen"), "MemAvailable medio de cada escalón, en MiB (MUESTRA)."),
        cmd("grep -n 'MemAvailable\\|MemFree\\|NvMapMemUsed\\|^Cached\\|^rss\\|^tegrastats' entrada/escalones.txt | cut -c1-140", L("p3 meminfo"), "Los testigos de cada escalón (MUESTRA): MemFree y MemAvailable de <code>/proc/meminfo</code> en kB, <code>NvMapMemUsed</code>, la línea de <code>tegrastats</code> y el RSS de cada proceso (pid y kB)."),
        cont(CONT_CMD("escalones falso", PROBAR_J), J("escalones falso"),
             f"<code>escalones.py --falso</code> en el contenedor ({FALSA}, sin GPU ni cámara): la memoria es la de la Mac (≈ 11 GB) y no baja por escalón. Sirve para ver que la captura sale completa y que dice «falso si»; <code>verificar.py capturas</code> la rechaza."),
        cmd(PY("p3 partidas"), L("p3 partidas"), "Tus <code>partidas()</code>, <code>comparar()</code> y <code>segundo_engine()</code> con la MUESTRA. «engine_y_bibliotecas» junta las dos partidas de la predicción: el escalón del engine las carga juntas."),
        cmd("python3 pipeline/presupuesto.py", L("p3 presupuesto")),
        cmd("cat presupuesto.md", L("p3 md")),
        cmd(PY("p3 variantes"), L("p3 variantes"), "El mismo presupuesto con dos variantes de muestra: el escritorio prendido y MemFree en lugar de MemAvailable."),
        cmd(f"{V} presupuesto", L("p3 verificar")),
    ],
    verifica="<code>verificar.py presupuesto</code> en verde: las partidas de la muestra, tu predicción contra lo medido y el segundo engine; y las dos variantes detectadas (el escritorio y MemFree).",
    ojo="El error grande casi nunca está en el engine sino en lo que no se ve: las bibliotecas de CUDA (con la muestra, el escalón del engine costó 13 veces lo que pesa el archivo) y el escritorio. Y ninguna cifra de la muestra es de tu Jetson: tu presupuesto sale de tus escalones.",
    en_pagina={"conceptos": ["memavailable", "rss", "nvmap", "bibliotecas"], "precalculos": ["presupuesto", "segundo-engine"]}))

G.append(dict(n=4, id="swap", titulo="El swap: zram, un archivo en la microSD o nada, con la cámara corriendo",
    objetivo="swap.sh y tres pruebas de presión en la Jetson (y dejarla como de fábrica); leer_presion(), resumen_presion() y recomendar().",
    conceptos=["swap", "zram", "microsd", "oom"],
    explica="¿Qué pasa cuando la memoria aprieta? <code>presion.py</code> pide RAM en trozos de 64 MiB y la toca página por página, hasta 3,000 MiB o hasta su guarda (que nunca queden menos de 300 MiB entre MemAvailable y el swap libre), con la cámara de la estación 3 corriendo al mismo tiempo. Por trozo anota cuánto tardó, las páginas que fueron y vinieron del swap (<code>pswpin</code>/<code>pswpout</code>) y lo escrito en la microSD (<code>mmcblk0</code> en <code>/proc/diskstats</code>). "
            "Ojo con zram en la guarda: una página que sale a zram no sale de la RAM, se queda ahí comprimida (≈ la mitad de su tamaño, 2:1). Por eso sus ≈ 1,978 MiB de swap libre no valen 1,978 MiB más: cada MiB libre de zram deja pedir ≈ medio MiB. <code>presion.py</code> lee cuánto le cuesta de verdad (<code>mm_stat</code> de cada <code>/dev/zramN</code>) y cuenta el zram libre por esa fracción; contarlo completo dejaría a la prueba seguir con la RAM ya agotada. "
            "Tres pruebas: con <b>zram</b> (de fábrica), con un <b>archivo</b> de 2 GB en la microSD (zram apagado) y <b>sin swap</b>. <code>swap.sh</code> cambia de una a otra sin escribir en <code>/etc</code>: el archivo no va a <code>/etc/fstab</code> y zram se apaga con <code>swapoff</code> y <code>reset</code>; todo se va al reiniciar. Al final, <code>zram-on</code> la deja como de fábrica. "
            f"En tu Mac, <code>resumen_presion()</code> saca el p99 por trozo, lo escrito y los FPS de la cámara antes y durante, y <code>recomendar()</code> descarta lo que baja la cámara de {CASO['FPS_META']} FPS o escribe más de {CASO['ESCRITO_MAX_MB']} MB en la tarjeta.",
    codigo=[{"lang": "python", "path": "pipeline/swap.py", "code": code("pipeline/swap.py"), "nota": "<code>leer_presion()</code>, <code>resumen_presion()</code> y <code>recomendar()</code> son tuyas; <code>estado_final()</code>, <code>todo()</code>, <code>markdown()</code> y <code>main()</code> vienen hechas."},
            archivo("jetson/swap.sh", "bash", "Viene en el kit: corre en la Jetson. Lo que cambia pide sudo; <code>--simular</code> solo dice qué haría.", base=KIT)],
    comandos=[
        cmd("sed -n '/^### swapon/,/^### fin/p' entrada/swap-ver.txt", L("p4 swap-ver"), "La MUESTRA de <code>swap.sh ver</code>: 4 zram de prioridad 5 (la mitad de la RAM entre los 4, en KiB), lzo, swappiness 60, nada en <code>/etc/fstab</code> y el servicio activo."),
        jet("j4 swap-ver", f"{SSH} 'bash ~/dojo/memoria/swap.sh ver'",
            "En la Jetson. Segundos; solo lee. Lo que deberías ver: lo mismo que la muestra con tus números: 4 <code>/dev/zram</code>, el compresor entre corchetes, <code>free -m</code> y «(nada de swap en /etc/fstab)»."),
        cont(CONT_CMD("p4 simular"), L("p4 simular"), f"En el contenedor, {FALSA}: con <code>--simular</code>, cada orden dice qué haría y no toca nada. Así se ve que zram se apaga con <code>swapoff</code> y <code>reset</code>, y que el archivo se hace con <code>dd</code> y prioridad 0."),
        jet("j4 presion-zram", f"{SSH} 'python3 ~/dojo/memoria/presion.py --config zram --con-camara'",
            "En la Jetson. ≈ 1–2 min. Lo que deberías ver: los trozos que pide; rápidos mientras cabe en la RAM y más lentos cuando el kernel empieza a comprimir páginas a zram; «motivo guarda» cuando el zram libre ya no alcanza (con la muestra, en 2,752 MiB) o «completo» (≈ 2,944), y los FPS de la cámara antes, durante y después."),
        jet("j4 archivo", f"{SSH} 'bash ~/dojo/memoria/swap.sh zram-off && bash ~/dojo/memoria/swap.sh archivo'",
            "En la Jetson. ≈ 2–4 min (<code>dd</code> escribe 2 GB). Lo que deberías ver: «✓ zram apagado…» y <code>/proc/swaps</code> con solo <code>/var/dojo-swapfile</code>, prioridad 0."),
        jet("j4 presion-archivo", f"{SSH} 'python3 ~/dojo/memoria/presion.py --config archivo --con-camara'",
            "En la Jetson. ≈ 5–10 min: aquí la microSD es el cuello. Lo que deberías ver: trozos que tardan segundos en lugar de milisegundos, lo escrito en <code>mmcblk0</code> subiendo y la cámara lenta mientras."),
        jet("j4 sin-swap", f"{SSH} 'bash ~/dojo/memoria/swap.sh quitar-archivo && cat /proc/swaps && python3 ~/dojo/memoria/presion.py --config sin-swap --con-camara'",
            "En la Jetson. ≈ 1–2 min. Lo que deberías ver: «✓ sin /var/dojo-swapfile», un <code>/proc/swaps</code> vacío y la prueba deteniéndose por su guarda antes de llegar a lo que pide."),
        jet("j4 zram-on", f"{SSH} 'bash ~/dojo/memoria/swap.sh zram-on && bash ~/dojo/memoria/swap.sh ver'",
            "En la Jetson. Segundos. Lo que deberías ver: «✓ zram como de fábrica» y el mismo <code>swap.sh ver</code> del principio. Si algo se cortó en medio, reiniciar también la deja así."),
        cont(CONT_CMD("presion memoria", PROBAR_J), J("presion memoria"),
             f"La guarda, probada en el contenedor con un límite de 512 MiB ({FALSA}): pidió 1,024, se detuvo en 320 con 128 MiB todavía libres, y el OOM killer no mató a nadie (<code>oom_kill 0</code>). La cámara de aquí es la falsa: sus FPS no dicen nada."),
        cmd("for p in zram archivo sin-swap; do echo \"== presion-$p\"; sed -n '/^### alto/,/^### despues/p' entrada/presion-$p.txt | sed '1d;$d'; done", L("p4 presion"), "Por qué se detuvo cada prueba (MUESTRAS)."),
        cmd("sed -n '/^### trozos/,/^### alto/p' entrada/presion-archivo.txt | sed '1d;$d' | sed -n '1,3p;30,36p'", L("p4 trozos"), "Los trozos de la prueba con archivo (MUESTRA): rápidos mientras hay RAM; cuando empieza el swap, cada trozo tarda segundos y la microSD escribe."),
        cmd(PY("p4 resumen"), L("p4 resumen"), "Tus <code>leer_presion()</code>, <code>resumen_presion()</code> y <code>recomendar()</code> con las tres pruebas de MUESTRA."),
        cmd("python3 pipeline/swap.py", L("p4 swap")),
        cmd("cat swap.md", L("p4 md")),
        cmd(f"{V} swap", L("p4 verificar")),
    ],
    verifica="<code>verificar.py swap</code> en verde: con las muestras, zram para la banda y el archivo fuera (la cámara cae de 15 FPS y la tarjeta recibe más de 100 MB); y tu <code>swap-ver.txt</code> dice que la Jetson quedó como de fábrica.",
    ojo="Si algo se corta en medio de la prueba con archivo, el archivo sigue prendido hasta que corras <code>swap.sh quitar-archivo</code> o reinicies (no está en <code>/etc/fstab</code>). El último <code>swap.sh ver</code> es el que lo confirma: sin él, <code>swap.py</code> no sabe cómo quedó.",
    en_pagina={"conceptos": ["swap", "zram", "microsd", "oom"], "precalculos": ["microsd"]}))

G.append(dict(n=5, id="energia", titulo="La energía sostenida: 10 minutos por corrida",
    objetivo="Cinco corridas de sostenido.sh en la Jetson (MAXN y 5W, con y sin ventilador, y MAXN con jetson_clocks); corrida(): FPS, temperatura y energía por cuadro.",
    conceptos=["nvpmodel", "dvfs", "jetson-clocks", "energia-cuadro"],
    explica="Ahora la cámara corre <b>10 minutos seguidos</b> en cada configuración, con <code>registrar.py</code> anotando <code>tegrastats</code> cada segundo. <code>sostenido.sh &lt;modo&gt; &lt;ventilador&gt;</code> guarda cómo estaba la Jetson, la enfría (ventilador al máximo hasta 45 °C: las corridas tienen que empezar igual para compararse), pone el modo con <code>nvpmodel</code>, el ventilador y, con <code>--clocks</code>, <code>jetson_clocks</code>; espera 60 s en reposo, corre la cámara y la vigila cada 5 s: si llega a 95 °C la detiene. Al salir, aunque sea con Ctrl+C, regresa todo: modo 0, <code>jetson_clocks --restore</code>, ventilador en automático. "
            "Cinco corridas: <code>0 si</code>, <code>0 si --clocks</code>, <code>1 si</code>, <code>1 no</code> y <code>0 no</code> (la más caliente, al final). "
            "En tu Mac, <code>corrida()</code> saca los FPS por minuto (y el peor minuto), la temperatura por minuto y cuánto sube al final, la potencia media de <code>POM_5V_IN</code> y la energía por cuadro.",
    codigo=[{"lang": "python", "path": "pipeline/energia.py", "code": funciones("pipeline/energia.py", ["secciones", "kv", "corrida"]), "nota": "<code>corrida()</code> es tuya; <code>secciones()</code> y <code>kv()</code> vienen hechas. El archivo completo está en el paso 7."}],
    comandos=[
        cont(CONT_CMD("p5 simular"), L("p5 simular"), f"En el contenedor, {FALSA}: <code>--simular</code> dice qué haría la corrida <code>0 no</code>, en orden, sin sudo ni cámara."),
        jet("j5 m0-ven", f"{SSH} 'bash ~/dojo/memoria/sostenido.sh 0 si'",
            "En la Jetson. ≈ 12 min (enfriar, 60 s de reposo y 10 de cámara). Lo que deberías ver: el enfriado, «cámara corriendo (600 s, modo 0, ventilador si)», «== restaurando…» y «✓ …/capturas/sostenido-m0-ven.txt y sostenido-m0-ven.csv · abortada: no»."),
        jet("j5 m0-ven-clocks", f"{SSH} 'bash ~/dojo/memoria/sostenido.sh 0 si --clocks'",
            "En la Jetson. ≈ 12–17 min (espera a que se enfríe). Lo mismo, con «jetson_clocks» en la línea de la cámara y <code>jetson_clocks --restore</code> al final."),
        jet("j5 m1-ven", f"{SSH} 'bash ~/dojo/memoria/sostenido.sh 1 si'",
            "En la Jetson. ≈ 12–17 min. El modo 5W, con ventilador: menos FPS, menos potencia. Al final regresa al modo 0."),
        jet("j5 m1-sin", f"{SSH} 'bash ~/dojo/memoria/sostenido.sh 1 no'",
            "En la Jetson. ≈ 12–17 min. Al empezar dice «mira el ventilador»: míralo. Si sigue girando (algunos van a 5 V fijos), desconéctalo con la Jetson APAGADA y repite. Anota si se paró."),
        jet("j5 m0-sin", f"{SSH} 'bash ~/dojo/memoria/sostenido.sh 0 no'",
            "En la Jetson. ≈ 12–17 min. La más caliente, por eso va al final. Si llega a 95 °C, <code>sostenido.sh</code> detiene la cámara, sale con código 3 y regresa todo solo: se pega igual (es un resultado)."),
        cmd("sed -n '/^### antes/,/^### camara/p' entrada/sostenido-m0-sin.txt", L("p5 config"), "Cómo empezó la corrida m0-sin de MUESTRA: cómo estaba la Jetson, la configuración, el enfriado y la temperatura en reposo."),
        cmd("sed -n '/^### por-segundo/,/^### vigilancia/p' entrada/sostenido-m0-sin.txt | sed -n '2,5p'", L("p5 por-segundo"), "Los cuadros por segundo de <code>camara.py</code>, de <code>por_segundo.py</code> (MUESTRA)."),
        cmd(PY("p5 corridas"), L("p5 corridas"), "Tu <code>corrida()</code> con las 5 corridas de MUESTRA. Los topes de la GPU no bajan en ninguna: no hubo freno."),
        cont(CONT_CMD("sostenido ctrl-c", PROBAR_J), J("sostenido ctrl-c"),
             f"Ctrl+C a la mitad de una corrida <code>1 no --clocks</code>, en el contenedor ({FALSA}): sale con 130, pero regresa todo (<code>jetson_clocks --restore</code>, modo 0, <code>temp_control</code> 1) y no deja vivos ni la cámara ni el registrador. «cambios» es la lista de lo que tocó, en orden."),
    ],
    verifica="<code>verificar.py energia</code> todavía no: falta <code>throttling()</code> (paso 6) y <code>decidir()</code> (paso 7). Por ahora: tu <code>corrida()</code> da, con la MUESTRA, los FPS, las temperaturas por minuto y los mJ por cuadro de arriba.",
    ojo="No uses <code>--sin-esperar</code>: una corrida que empieza caliente no se compara con las demás (es una de las fallas). Y si una corrida sale «abortada», no la repitas a ciegas: es el dato.",
    en_pagina={"conceptos": ["nvpmodel", "dvfs", "jetson-clocks", "energia-cuadro"], "precalculos": ["energia", "modo-5w"]}))

G.append(dict(n=6, id="calor", titulo="Throttling y ventilador: ¿se frenó, y lo aguanta un turno?",
    objetivo="throttling(): el tope de frecuencia que baja o el freno de temperatura; qué dice dmesg; y la Jetson de vuelta como estaba.",
    conceptos=["throttling", "ventilador"],
    explica="Una Jetson que se calienta no truena: se <b>frena</b>. El kernel baja el <b>tope</b> de frecuencia, y desde fuera solo se ven menos FPS. Por eso <code>throttling()</code> no mira la frecuencia de ahora (DVFS la mueve todo el tiempo) sino los topes que <code>registrar.py</code> anota cada segundo (<code>cpu_max_mhz</code>, <code>gpu_max_mhz</code>), con carga, y si alguna temperatura llegó al freno (97 °C la CPU, 97.5 la GPU). "
            "Aparte, PLL-therm ≥ 70 °C no es un freno sino un aviso: la memoria se refresca el doble (dmesg dice «Enabling 2x refresh.»). Y <code>PMIC@100C</code> sale siempre: es fijo. "
            "El ventilador: <code>temp_control=1</code> es el automático de fábrica (prende cerca de 51 °C); para «sin ventilador», <code>sostenido.sh</code> pone <code>temp_control=0</code> y <code>target_pwm=0</code>, y al final regresa el automático. "
            f"Una corrida solo cuenta si al final la temperatura ya no sube (≤ {CASO['PENDIENTE_MAX']} °C por minuto): si sube, 10 minutos no dicen nada de 8 horas.",
    codigo=[{"lang": "python", "path": "pipeline/energia.py", "code": funciones("pipeline/energia.py", ["throttling"]), "nota": "<code>throttling()</code> es tuya."}],
    comandos=[
        cmd(PY("p6 throttling"), L("p6 throttling"), "Tu <code>throttling()</code> con filas inventadas a propósito (no son de ninguna corrida): todo igual, el tope de la GPU bajando, la CPU en el freno, PLL a 71 °C y un registro sin topes."),
        cmd("grep -n 'refresh\\|soctherm\\|throttl' entrada/sostenido-m0-sin.txt | cut -c1-140", L("p6 dmesg"), "Lo que <code>sostenido.sh</code> sacó de <code>dmesg</code> en la corrida m0-sin de MUESTRA: la memoria refrescando el doble."),
        cmd("for k in m0-ven m0-sin; do echo \"== $k\"; sed -n '/^### despues/,/^### cambios/p' entrada/sostenido-$k.txt | sed '1d;$d'; done", L("p6 ventilador"), "Cómo quedó la Jetson después de cada corrida (MUESTRA): modo 0 y el ventilador en automático."),
        cont(CONT_CMD("sostenido abortar", PROBAR_J), J("sostenido abortar"),
             f"El aborto, probado en el contenedor ({FALSA}): a los 8 s la zona de la CPU falsa se pone en 96 °C; <code>sostenido.sh</code> detiene la cámara, sale con código 3 y regresa todo. En tu Jetson ojalá no pase; si pasa, así se ve."),
        jet("j5 despues", "ssh jetson-dojo 'nvpmodel -q; cat /sys/devices/pwm-fan/temp_control; cat /proc/swaps; grep -c swap /etc/fstab'",
            "En la Jetson, después de las cinco corridas. Segundos. Lo que deberías ver: «NV Power Mode: MAXN» y 0, <code>temp_control</code> en 1, los 4 zram y un 0 (nada de swap en <code>/etc/fstab</code>): la Jetson como estaba."),
    ],
    verifica="Tu <code>throttling()</code> da lo de arriba: freno cuando baja un tope o cuando una temperatura llega a su freno, aviso de la memoria con PLL ≥ 70 °C, y «no se puede saber» si el registro no trae los topes. Con las muestras, ninguna corrida se frenó.",
    ojo="Si se corta algo a la mitad (Ctrl+C dos veces, la red, la Mac que se durmió) y la Jetson queda rara: <code>ssh -t jetson-dojo 'pkill -INT -f \"[c]amara.py\"; sudo nvpmodel -m 0; echo 1 | sudo tee /sys/devices/pwm-fan/temp_control; bash ~/dojo/memoria/swap.sh ver'</code>. Si <code>swap.sh ver</code> muestra <code>/var/dojo-swapfile</code> o no muestra los 4 zram: <code>bash ~/dojo/memoria/swap.sh quitar-archivo</code> y <code>bash ~/dojo/memoria/swap.sh zram-on</code>. El modo de <code>nvpmodel</code> sobrevive al reinicio (reiniciar no lo arregla); el swap de la prueba y <code>jetson_clocks</code>, no. <code>sostenido.sh</code> regresa todo solo aunque se corte la conexión, salvo lo que pide <code>sudo</code>: puede que <code>sudo</code> ya no recuerde tu contraseña (la recuerda por terminal, y esa terminal se fue), y entonces te lo dice («no pude regresar todo»). La cámara sí la detiene siempre, así que la Jetson no se queda calentándose.",
    en_pagina={"conceptos": ["throttling", "ventilador"], "precalculos": ["calor"]}))

G.append(dict(n=7, id="decision", titulo="La decisión: el modo, el ventilador y el swap de la banda",
    objetivo="decidir(): de las corridas válidas, la que gasta menos y sostiene la meta en su peor minuto; decision.json para las estaciones 5 y 7.",
    conceptos=["energia-cuadro", "throttling"],
    explica="<code>decidir()</code> descarta las corridas que no sirven: las que empezaron calientes, las que se abortaron, las que se frenaron, las que todavía subían al final y las que no sostienen 15 FPS en su <b>peor minuto</b>. De las que quedan, gana la que gasta <b>menos mW</b> (contando el ventilador, que no sale en <code>POM_5V_IN</code>: <code>FAN_MW</code>, un supuesto); si ninguna sin ventilador queda, dice «ventilador obligatorio». "
            "<code>energia.py</code> escribe <code>energia.json</code>, <code>energia.md</code> y <code>decision.json</code> (<code>borde/memoria v1</code>): lo libre con la pipeline, si cabe un segundo engine, el swap, el modo, el ventilador, los FPS sostenidos, los mJ por cuadro y las huellas de <code>presupuesto.json</code>, <code>swap.json</code> y <code>energia.json</code>. Es lo que leen la estación 5 (el contenedor) y la 7 (el modelo nuevo al lado del viejo).",
    codigo=[{"lang": "python", "path": "pipeline/energia.py", "code": code("pipeline/energia.py"), "nota": "<code>corrida()</code>, <code>throttling()</code> y <code>decidir()</code> son tuyas; lo demás viene hecho."}],
    comandos=[
        cmd("python3 pipeline/energia.py", L("p7 energia")),
        cmd("cat energia.md", L("p7 md"), f"Con las MUESTRAS gana {ELEGIDA}: 5W sin ventilador, la que menos gasta y todavía arriba de 15 FPS en su peor minuto. m0-sin queda fuera aunque no se frenó: todavía subía."),
        cmd(PY("p7 caliente"), L("p7 caliente"), "La misma decisión si m1-sin hubiera empezado caliente (una variante de MUESTRA, con <code>--sin-esperar</code>): queda fuera, y gana m1-ven (el ventilador se vuelve obligatorio)."),
        cmd(f"{V} energia", L("p7 verificar")),
        cmd("cat decision.json", L("p8 decision"), "Con las MUESTRAS."),
        cmd("shasum -a 256 presupuesto.json swap.json energia.json | cut -c1-16,65-; python3 -c \"import json; print(json.dumps(json.load(open('decision.json'))['huellas'], indent=1))\" | cut -c1-60", L("p8 huellas"), "Las mismas huellas en los archivos y en <code>decision.json</code>."),
    ],
    verifica="<code>verificar.py energia</code> en verde: con las muestras gana m1-sin, m0-sin queda fuera por no estabilizarse, y el freno se detecta por el tope; con la variante caliente, m1-sin queda fuera.",
    ojo="Si con tus corridas ninguna sostiene la meta, <code>decision.json</code> no se escribe y la estación lo dice: revisa el escritorio, el modo y que las corridas hayan empezado frías antes de bajar la meta.",
    en_pagina={}))

G.append(dict(n=8, id="listo", titulo="Tus capturas: traerlas y rehacer la decisión",
    objetivo="traer.sh las capturas de tu Jetson; registro, presupuesto, swap y energía con ellas; verificar.py completo, sin MUESTRAS.",
    conceptos=["memoria-unificada"],
    explica="Con tus capturas: <code>traer.sh</code> las copia a <code>entrada/</code> (las de muestra se van a <code>entrada/anteriores/</code>, nunca se borran) y se rehace todo en orden: <code>registro.py</code>, <code>presupuesto.py</code>, <code>swap.py</code> y <code>energia.py</code>. <code>verificar.py</code> revisa que cada captura sea de tu Jetson con el engine de la estación 3, y que <code>decision.json</code> salga de lo de hoy.",
    codigo=[],
    comandos=[
        jet("m8 traer", "bash mac/traer.sh", "En tu Mac. Segundos. Lo que deberías ver: una línea por captura con «completa» o «cerrado» y «✓ … archivos en entrada/ (las anteriores, en entrada/anteriores/)».", donde="mac-jetson"),
        jet("m8 verificar", "python3 pipeline/registro.py && python3 pipeline/presupuesto.py && python3 pipeline/swap.py && python3 pipeline/energia.py\npython3 verificar.py",
            "En tu Mac, con tus capturas: los 8 checks, y <code>listo</code> sin «MUESTRAS».", donde="mac-jetson"),
        cmd(f"{V}", L("final verificar"), "Con las MUESTRAS en entrada/: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> 8/8 con tus capturas: <code>listo</code> dice tu modo, tu ventilador, tus FPS sostenidos, tu swap y lo que queda libre, sin «MUESTRAS».",
    ojo="Una captura del contenedor (<code>--falso</code>) o de muestra no pasa por tuya: <code>verificar.py capturas</code> lo dice. Si falta una corrida, se corre esa sola; las demás no se repiten.",
    en_pagina={}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas, tu predicción, <code>caso.env</code> y los scripts de la Jetson y de la Mac no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu Jetson o de una muestra, y dicho cuál: una muestra no es tu Jetson.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: Python, las muestras y caso.env con un aborto antes del freno.", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts sanos: los de la Jetson en Python 3.6, con flush y fsync, MemAvailable, la guarda de presion.py, la restauración de sostenido.sh y nada en /etc/fstab.", "check": "scripts"},
        {"n": 3, "objetivo": "Las capturas completas, del engine de la estación 3, ninguna del contenedor, y la predicción con sus 6 partidas.", "check": "capturas"},
        {"n": 4, "objetivo": "El registro: parsear() de cualquier línea de tegrastats (también las raras) y leer_csv(), también de uno cortado.", "check": "registro", "pista": "¿Qué trae una línea donde un núcleo está apagado?"},
        {"n": 5, "objetivo": "El presupuesto: las partidas por escalón, tu predicción contra lo medido y el segundo engine; el escritorio y MemFree, detectados.", "check": "presupuesto", "pista": "¿Qué partida de tu predicción carga el escalón del engine?"},
        {"n": 6, "objetivo": "El swap: el resumen de cada prueba de presión, el swap para la banda y la Jetson de vuelta como de fábrica.", "check": "swap", "pista": "¿Qué escribió cada prueba en la microSD, y cómo terminó swap-ver.txt?"},
        {"n": 7, "objetivo": "La energía: cada corrida por minuto, el freno por el tope, y la decisión entre las corridas válidas.", "check": "energia", "pista": "¿Cuál de las corridas todavía subía al final?"},
        {"n": 8, "objetivo": "decision.json de lo de hoy, dentro de la meta.", "check": "listo"},
    ],
}

# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, arreglo):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(SH(f"{id_} confirma", PROBAR_F), F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check, seccion="sintoma"):
    return "«" + num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} {seccion}")) + "»"


def rehacer(id_):
    return "«" + num(r"(✓ \S+\.json: [^\n]*)", F(f"{id_} rehacer")) + "»"


e["fallas"] = [
    falla("memfree", "memavailable", "scripts",
          f"Los escalones nuevos dan mucho menos libre y nada truena. <code>verificar.py</code> dice: {sint('memfree', 'scripts')}, y {sint('memfree', 'capturas')}",
          ["la pipeline de la estación 3 creció", "escalones.py ya no mide lo mismo que antes", "la Jetson arrancó con algo prendido"],
          f"Volver a <code>MEDIDA = \"MemAvailable\"</code> en <code>jetson/escalones.py</code>, probarlo en el contenedor y llevarlo; con las muestras, la captura de <code>entrada/anteriores/</code> de vuelta a <code>entrada/escalones.txt</code>, y rehacer <code>presupuesto.py</code>. MemFree no cuenta la page cache, que Linux devuelve en cuanto alguien pide memoria: con MemFree la pipeline dejaba {MEMFREE_PIPE} MiB «libres» en lugar de {E_PIPE}. MemAvailable es lo que un programa nuevo puede pedir sin mandar a nadie al swap."),
    falla("escritorio", "memoria-unificada", "presupuesto",
          f"Nadie cambió el código. <code>verificar.py presupuesto</code> dice: {sint('escritorio', 'presupuesto')}. Al rehacer <code>presupuesto.py</code>: {rehacer('escritorio')}",
          ["la pipeline de la estación 3 creció", "la Jetson arrancó con algo que la banda no tiene", "MemAvailable se calculó mal"],
          f"<code>sudo systemctl set-default multi-user.target</code>, reiniciar y medir los escalones otra vez (con las muestras: la captura de <code>entrada/anteriores/</code> de vuelta). El escritorio (Xorg y GNOME) se come ≈ 800 MB según NVIDIA; en la variante, el reposo queda {ESCRITORIO_MIB} MiB más abajo, y como todo sale de la misma RAM, lo libre con la pipeline baja de {mil(P_LIBRE)} a {ESCRITORIO_LIBRE} MiB. La Jetson de la banda no tiene monitor: su presupuesto se mide sin escritorio."),
    falla("sin-flush", "flush-fsync", "capturas",
          f"El registrador de la prueba se cayó a los 18 s. <code>verificar.py</code> dice: {sint('sin-flush', 'capturas')}, y {sint('sin-flush', 'scripts')}",
          ["la microSD está fallando", "el registrador perdió lo que tenía en el búfer al morir", "tegrastats dejó de escribir"],
          "Volver a poner <code>f.flush()</code> después de cada fila en <code>jetson/registrar.py</code>, probarlo en el contenedor y llevarlo; con las muestras, el CSV de <code>entrada/anteriores/</code> de vuelta. Sin flush, las filas se quedan en el búfer de Python (≈ 8 KB) y un kill -9, el OOM killer o un corte de luz se las lleva. flush() no escribe en la microSD (eso es fsync(), cada 10 filas): no la desgasta."),
    falla("fstab", "microsd", "scripts",
          f"Después de reiniciar, la Jetson tiene más swap que antes. <code>verificar.py</code> dice: {sint('fstab', 'scripts')}. Al rehacer <code>swap.py</code>: {rehacer('fstab')}",
          ["nvzramconfig cambió con una actualización", "swap.sh dejó el archivo de swap escrito para cada arranque", "alguien prendió zram dos veces"],
          "Quitar de <code>jetson/swap.sh</code> la línea que escribe en <code>/etc/fstab</code> y llevarlo. En la Jetson: <code>sudo sed -i '/dojo-swapfile/d' /etc/fstab</code>, <code>bash ~/dojo/memoria/swap.sh quitar-archivo</code> y <code>swap.sh ver</code> otra vez (con las muestras: la captura de <code>entrada/anteriores/</code> de vuelta). Un swap en <code>/etc/fstab</code> se prende solo en cada arranque, en la microSD, y nadie se acuerda de que existe: la banda escribiría en la tarjeta cada vez que la memoria apriete."),
    falla("olvido-swap", "swap", "swap",
          f"<code>verificar.py swap</code> dice: {sint('olvido-swap', 'swap')}. Al rehacer <code>swap.py</code>: {rehacer('olvido-swap')}",
          ["zram no volvió a prender", "quedó prendido algo de la prueba de presión", "la microSD se llenó"],
          "En la Jetson: <code>bash ~/dojo/memoria/swap.sh quitar-archivo</code> y <code>swap.sh ver</code> otra vez (con las muestras: la captura de <code>entrada/anteriores/</code> de vuelta), y rehacer <code>swap.py</code> y <code>energia.py</code>. Prender el archivo para la prueba estuvo bien; dejarlo, no: cuando zram se llene, el kernel empieza a escribir en la microSD. El último <code>swap.sh ver</code> es la prueba de que la Jetson quedó como de fábrica."),
    falla("sin-enfriar", "throttling", "energia",
          f"<code>verificar.py energia</code> dice: {sint('sin-enfriar', 'energia')}. Al rehacer <code>energia.py</code>: {rehacer('sin-enfriar')}",
          ["la Jetson se calienta más que ayer", "esa corrida empezó con el calor de la anterior", "el ventilador se descompuso"],
          f"Repetir la corrida <code>1 no</code> dejando que <code>sostenido.sh</code> enfríe antes (sin <code>--sin-esperar</code>; con las muestras, la captura y su CSV de <code>entrada/anteriores/</code> de vuelta) y rehacer <code>energia.py</code>. La temperatura de una corrida depende de dónde empieza: una que arranca a 58.5 °C no se compara con las que arrancaron abajo de {CASO['TEMP_INICIO_MAX']}, y cambia la decisión (sale m1-sin y el ventilador se vuelve obligatorio)."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Un registrador de tegrastats en tu Jetson que sobrevive a un kill -9 y a un corte de luz, y tu lector del CSV en la Mac.",
    "El presupuesto de la memoria medido pieza por pieza con MemAvailable, contra tu predicción, con lo que queda libre y si cabe un segundo engine.",
    "Tres pruebas de presión con la cámara corriendo (zram, un archivo en la microSD y nada), el swap para la banda y la Jetson de vuelta como de fábrica.",
    "Cinco corridas de 10 minutos en MAXN y 5W, con y sin ventilador, con la energía por cuadro y el freno buscado en el tope.",
    "decision.json: el modo, el ventilador y el swap que se llevan las estaciones 5 y 7.",
]

e["repaso"] = {
    "memo": "<b>En la Jetson todo sale de los mismos 4 GB.</b> El costo de cada pieza es lo que cae <code>MemAvailable</code> (no MemFree, que no cuenta la page cache; no el RSS, que no ve la GPU), con <code>NvMapMemUsed</code> de testigo. "
            f"Lo caro no es el engine sino las bibliotecas de CUDA que carga (con la muestra, el escalón del engine costó {float(P_ENG):.0f} MiB por un archivo de 47). "
            "El swap no agranda la RAM: zram la comprime en la misma RAM y no toca la tarjeta; un archivo en la microSD congela la cámara y desgasta la tarjeta. "
            "La energía se mide por cuadro (mW ÷ FPS), en corridas que empiezan frías y terminan estables; el freno se ve en el tope de frecuencia, no en la frecuencia de ahora. "
            "Y la Jetson se deja como estaba: modo 0, ventilador en automático, zram, nada en <code>/etc</code>.",
    "trampa": "Lo que parece cierto y no lo es: que MemFree es lo que queda, que el RSS suma todo, que un engine cuesta lo que pesa, que «MB» de tegrastats son megabytes, que más swap es más memoria, que systemctl stop apaga zram, que una frecuencia baja es throttling, que 10 minutos sin freno prueban un turno, que target_pwm=0 apaga el ventilador y que quitar flush() cuida la microSD.",
    "entrevista": [
        {"q": "Tu modelo corre bien en la Jetson, pero cuando agregas un segundo modelo el sistema se cae. ¿Cómo haces el presupuesto de memoria?", "a": "En la Jetson la GPU usa la misma RAM, así que mido todo en una sola cuenta: levanto las piezas una por una y anoto cuánto cae MemAvailable con cada una (no MemFree ni el RSS), con NvMapMemUsed como testigo. Comparo contra una predicción por partida. Lo que casi siempre falta en la predicción son las bibliotecas de CUDA (cuBLAS, cuDNN, TensorRT: cientos de MiB) que un segundo proceso carga otra vez; en el mismo proceso, el segundo modelo cuesta sobre todo sus pesos y activaciones."},
        {"q": "¿Pondrías un archivo de swap en la microSD para que no te mate el OOM killer?", "a": "Para la operación normal, no: la microSD escribe páginas sueltas a unos pocos MB/s, la cámara se congela mientras el kernel saca páginas y la tarjeta se desgasta. Mejor zram (comprimido en la RAM, ya viene de fábrica), un presupuesto con margen y una guarda en la aplicación. Si hace falta para algo ocasional (compilar, construir un engine), se prende para eso y se quita, sin dejarlo en /etc/fstab."},
        {"q": "¿Cómo eliges entre el modo de 10 W y el de 5 W de una Jetson para producción?", "a": "Con corridas sostenidas en las condiciones del lugar (la caja, la temperatura), empezando frías: FPS en el peor minuto, temperatura que se estabiliza, sin freno por el tope de frecuencia, y energía por cuadro (mW ÷ FPS). Gana la que cumple la meta gastando menos; si sin ventilador ninguna se estabiliza, el ventilador es obligatorio."},
        {"q": "Ves la GPU de la Jetson a 76 MHz. ¿Está haciendo throttling?", "a": "No necesariamente: con poca carga, DVFS baja la frecuencia solo. El throttling se ve en el tope (scaling_max_freq de la CPU, max_freq de la GPU) que baja con carga, o en una temperatura en su freno (97 °C la CPU, 97.5 la GPU en la Nano). Lo registro cada segundo junto con la carga para poder distinguirlos."},
        {"q": "Tu registrador en el dispositivo pierde las últimas filas cuando se cae. ¿Qué cambias?", "a": "flush() después de cada fila, para que pase del búfer del programa al kernel y sobreviva a un kill -9, y fsync() cada N filas para que llegue al disco y sobreviva a un corte de luz, sin escribir en la flash cada segundo. Y una marca de cierre al terminar bien, para saber si un archivo está completo."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/borde-memoria/CLAUDE.md",
    "guiado": "content/estaciones/borde-memoria/prompts/guiado.md",
    "solo": "content/estaciones/borde-memoria/prompts/solo.md",
    "romper_ayuda": "content/estaciones/borde-memoria/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/borde-memoria/prompts/romper-solo.md",
}

(APP / "content/estaciones/borde-memoria.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
pendientes = [x for g in G for x in g["comandos"] if x["donde"] in ("jetson", "mac-jetson") and x["salida"] is None]
print("ok", len(json.dumps(e, ensure_ascii=False)), "· salidas pendientes de la Jetson:", len(pendientes), "·", ", ".join(SECCIONES_JETSON))
