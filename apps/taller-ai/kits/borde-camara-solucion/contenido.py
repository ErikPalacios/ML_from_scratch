"""Arma content/estaciones/borde-camara.json con las salidas reales de probar.sh, probar-fallas.sh y probar-jetson.sh.

    bash probar.sh /ruta/b3 ~/dojo-a4 && bash probar-fallas.sh /ruta/b3 ~/dojo-a4   # deja /ruta/b3.log y /ruta/b3-fallas.log
    bash probar-jetson.sh /ruta/b3-pj ~/dojo-a4                                     # deja /ruta/b3-pj.log
    python3 contenido.py /ruta/b3 ~/dojo-a4 /ruta/b3-pj                             # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num(). Lo que
solo pasa en la Jetson (por SSH) y lo que la Mac hace con la Jetson va con «donde: jetson» o «donde: mac-jetson», y su
salida sale de corridas/jetson.log, o queda null hasta que el dueño corra la hoja de la fase B3
(docs/plan-dojo-gpu-casa-y-borde.md). Lo que corrió en el contenedor de la Mac (GStreamer en software, la Jetson falsa) va
con «donde: contenedor» y lo dice. Lo que sale de una muestra se dice muestra.
"""
import ast
import getpass
import json
import re
import sys
from pathlib import Path

if len(sys.argv) < 4:
    sys.exit("uso: python3 contenido.py <carpeta de probar.sh> <carpeta de la estación 4> <carpeta de probar-jetson.sh>")
CARPETA = Path(sys.argv[1])
A4 = str(Path(sys.argv[2]).resolve())
PJ = str(Path(sys.argv[3]))
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-camara"
APP = SOL.parent.parent
RUTA = str(CARPETA)


def limpia(t: str) -> str:
    """Las rutas y el usuario de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "-dojo", "/tmp/dojo-prueba").replace(PJ + "/dojo", "/tmp/dojo-prueba").replace(PJ + "/kit", ".")
    t = t.replace(A4, "~/dojo-a4").replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    return re.sub(r"\b" + re.escape(getpass.getuser()) + r"\b", "tu-usuario", t)


LOG = limpia(Path(f"{CARPETA}.log").read_text())
LOGF = limpia(Path(f"{CARPETA}-fallas.log").read_text())
LOGJ = limpia(Path(f"{PJ}.log").read_text())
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


def L2(nombre: str, hasta: str, log: str = None) -> str:
    """Una sección cuya salida trae a su vez líneas «### …» (una captura): de su encabezado hasta el de la siguiente."""
    log = LOG if log is None else log
    i = log.index(f"### {nombre}\n") + len(f"### {nombre}\n")
    return log[i:log.index(f"\n### {hasta}\n", i)].strip("\n")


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


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def cont(code_, salida, nota):
    """Lo que corrió en el contenedor de la Mac (Ubuntu 18.04 de ARM, GStreamer en software): nunca es la Jetson."""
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
assert CASO["CAP_ANCHO"] == "1280" and CASO["CAP_ALTO"] == "720" and CASO["CAP_FPS"] == "30" and CASO["FPS_META"] == "15", CASO
assert CASO["LAT_META_MS"] == "100" and CASO["UMBRAL_P"] == "0.6" and CASO["VOTO_VENTANA"] == "5" and CASO["SEG_PRODUCTO"] == "1.5", CASO
assert CASO["VER_FPS"] == "2" and CASO["VER_PUERTO"] == "8080" and CASO["RTP_PUERTO"] == "5000" and CASO["FALSOS_OK_MAX"] == "0", CASO

# ---------------------------------------------------------------- las cifras, leídas de los logs
PIX = L("pc pixeles")
MB_CUADRO = num(r"= ([\d.]+) MB\n", PIX)
MBS = num(r"a 30 FPS: (\d+) MB/s", PIX)
VECES = num(r"por cuadro: (\d+) veces menos", PIX)
CAJA = L("pc caja")
LADO_SRC = num(r"= (\d+) px del original", CAJA)
CAJA_TXT = num(r"caja: (left=\d+ top=\d+ right=\d+ bottom=\d+)", CAJA)
PRES = L("pc presupuesto")
META_MS = num(r"→ ([\d.]+) ms por cuadro", PRES)
PERIODO = num(r"un cuadro cada ([\d.]+) ms", PRES)
E2_PRE = num(r"pre ([\d.]+) \+ red", PRES)
E2_INF = num(r"\+ red ([\d.]+) =", PRES)
E2_FPS = num(r"→ ([\d.]+) FPS", PRES)
QUEDA = num(r"le quedan ([\d.]+) ms", PRES)
CPP = L("pc cuadros-por-producto")
CPP15 = num(r"a\s+15 FPS: .*?= (\d+) cuadros", CPP)
BW = L("pc ancho-de-banda")
MJPEG = num(r"= ([\d.]+) Mbit/s\n", BW)
H264_X = num(r"\): (\d+) veces más", BW)
CRUDO = num(r"crudo: (\d+) Mbit/s", BW)
TIE = L("p4 tiempos")
FPS_CPU = num(r"\[camara-cpu\] \d+ cuadros · ([\d.]+) FPS", TIE)
FPS_VIC = num(r"\[camara-vic\] \d+ cuadros · ([\d.]+) FPS", TIE)
LAT_CPU = num(r"\[camara-cpu\].*?latencia ≈ ([\d.]+) ms", TIE)
LAT_VIC = num(r"\[camara-vic\].*?latencia ≈ ([\d.]+) ms", TIE)
P99_VIC = num(r"\[camara-vic\].*?\(p99 ([\d.]+)\)", TIE)
MD4 = L("p4 md")
PRE_CPU = num(r"\| camara-cpu \| \d+ \| [\d.]+ \| [\d.]+ \| ([\d.]+) / ([\d.]+) %", MD4)
PRE_CPU_PCT = num(r"\| camara-cpu \| \d+ \| [\d.]+ \| [\d.]+ \| [\d.]+ / ([\d.]+) %", MD4)
INF_CPU = num(r"\| camara-cpu \| \d+ \| [\d.]+ \| [\d.]+ \| [\d.]+ / [\d.]+ % \| ([\d.]+) /", MD4)
PRE_VIC = num(r"\| camara-vic \| \d+ \| [\d.]+ \| [\d.]+ \| ([\d.]+) /", MD4)
COLA = L("p4 cola")
COLA_FPS = num(r"^([\d.]+) FPS · espera", COLA.split("\n", 1)[1])
COLA_RET = num(r"'retraso_final_s': ([\d.]+)", COLA)
COLA_RAM = num(r"RAM pico (\d+) MB", COLA)
CONT5 = L("p5 contenedor")
CONT_FPS = num(r"✓ \d+ cuadros en [\d.]+ s · ([\d.]+) FPS", CONT5)
CONT_PRE = num(r"· pre ([\d.]+) ·", CONT5)
VID = L("p5 video")
VID_MB = num(r"banda\.mp4 \(([\d.]+ MB)", VID)
VOT = L("p5 votar")
V1_FOK = num(r"ventana 1: .*?falsos ok (\[[\d, ]+\])", VOT)
VER = L("p6 veredictos")
BIEN_CPU = num(r"\[video-cpu\] (\d+/\d+) productos bien", VER)
ACUERDO = num(r"cpu contra vic: ([\d.]+%)", VER)
BGR = L("p6 bgr")
BGR_BIEN = num(r"BGR sin voltear: (\d+) de", BGR)
BGR_FOK = num(r"falsos ok (\[[\d, ]*\])", BGR)
SINPY = L("p3 sin-python")
SINPY_FPS = num(r"average: ([\d.]+)", SINPY.splitlines()[-1])
P8 = L("p8 presupuesto")
ELEGIDA = num(r"elegida: (\S+)", P8)
assert ELEGIDA == "camara-vic" and "8/8 en verde" in L("final verificar"), (ELEGIDA,)
assert "GStreamer: NO" in J("info") or "GStreamer:" in L("p1 contenedor")


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "camara", "patron": "edge", "rama": "borde", "etapa": "api", "num": 3,
    "titulo": "La cámara en tiempo real: de la IMX219 al veredicto, cuadro por cuadro", "nav": "La cámara en tiempo real",
    "pregunta": "La Jetson ya corre la ResNet-50 en FP16. ¿Cómo le llegan los cuadros de la cámara sin que se le acumulen, cuánto tarda cada parte, "
                "cómo decides por producto y no por cuadro, y cómo ves lo que ve una Jetson que no tiene pantalla?",
    "version": "2026-12-13",
}

e["mapa"] = {
    "resumen": "La estación 2 dejó en la Jetson un <b>engine</b> FP16 de la ResNet-50 (≈ 31 ms por foto con su muestra; tu Jetson dirá). Aquí le conectas los ojos: la <b>cámara CSI IMX219</b> del JetBot (lente de 160°). "
               "Los cuadros viajan por una cadena de <b>GStreamer</b> (el sistema de video de Linux): <code>nvarguscamerasrc</code> los toma del sensor con el procesador de imagen de la Jetson, <code>nvvidconv</code> los convierte (y, si quieres, los recorta y achica en hardware), y un <code>appsink</code> se los da a Python sin dejar que se acumulen. "
               "<code>camara.py</code> pasa cada cuadro por el engine, anota cuánto se fue en cada parte y decide por <b>producto</b> con un <b>voto</b> de varios cuadros: ¿es lo que pidió la orden? "
               "Como sin la banda de la bodega no hay productos pasando, haces en tu Mac un <b>video de la banda</b> con las fotos de prueba de la estación 4 y su guion, y la Jetson lo lee como si fuera la cámara. "
               "En tu Mac escribes tres programas: <code>tiempos.py</code> (FPS de punta a punta y en qué se va cada milisegundo), <code>veredictos.py</code> (los veredictos por producto contra el guion) y <code>presupuesto.py</code> (cuál cadena se lleva la estación 4). "
               "<b>Dónde corre:</b> la cámara, la cadena y el engine, en la Jetson por SSH; el video, lo que escribes y la decisión, en tu Mac. Mientras no traigas lo tuyo, el kit trae <b>muestras</b> del laboratorio con la forma exacta de una captura real.",
    "entra": [
        "la Jetson Nano de las estaciones 1 y 2: JetPack 4.6.x (GStreamer 1.14.5, OpenCV 4.1.1, TensorRT 8.2.1, Python 3.6.9), sin escritorio, en MAXN, con <code>ssh jetson-dojo</code>, y el engine FP16 en <code>~/dojo/motores/</code>",
        "la cámara CSI IMX219 del JetBot en el conector CAM0 (sensor-id 0), conectada con la Jetson apagada",
        "en tu Mac: <code>decision.json</code> de la estación 2 (<code>~/dojo-b2/borde-tensorrt/</code>), la carpeta de la estación 4 de «Tu GPU en casa» (<code>~/dojo-a4/</code>: sus fotos de prueba y su venv), Python 3.10 o más, <code>ffmpeg</code> y Docker",
    ],
    "sale": [
        "en la Jetson: <code>~/dojo/camara/capturas/</code> con la prueba de la cámara y cuatro corridas (cámara y video, con el preprocesado en la CPU y en el VIC)",
        "<code>pipeline/tiempos.py</code> → <code>tiempos.json</code> y <code>tiempos.md</code>: FPS de punta a punta, p50/p95/p99 de cada parte, el cuello de botella, la latencia estimada y si se forma cola",
        "<code>pipeline/veredictos.py</code> → <code>veredictos.json</code> y <code>veredictos.md</code>: productos bien, falsos ok, falsos no y cuánto coinciden la CPU y el VIC cuadro por cuadro",
        "<code>pipeline/presupuesto.py</code> → <code>presupuesto.md</code> y <code>decision.json</code>: la cadena que se lleva la estación 4 («4 GB para todo»)",
    ],
    "escala": [
        {"que": "La cámara", "ref": "una cámara CSI sobre la banda, un producto cada 1.5 s, en una bodega sin internet confiable",
         "taller": "la IMX219 de 160° del JetBot, a 1280 × 720 y 30 FPS. Sin productos pasando: el video de la banda"},
        {"que": "La cadena", "ref": "de la cámara al veredicto en la misma Jetson: nada sale a la red",
         "taller": "<code>nvarguscamerasrc → nvvidconv → appsink → engine → voto</code>, en tu Jetson"},
        {"que": "La meta", "ref": f"≥ {CASO['FPS_META']} FPS de punta a punta, ≤ {CASO['LAT_META_MS']} ms de la foto al veredicto y ningún producto equivocado que pase",
         "taller": f"lo mismo. Con la muestra: {FPS_CPU} FPS con el preprocesado en la CPU y {FPS_VIC} en el VIC"},
        {"que": "La prueba", "ref": "productos de verdad pasando por la banda, con la orden de cada caja",
         "taller": f"un video de 60 s con 40 productos (fotos de prueba que el modelo no vio) y su guion: qué pasa en cada segundo y qué pedía la orden ({VID_MB})"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de prender la cámara, las cuentas de servilleta: cuánto pesa un cuadro, qué caja recorta el VIC, cuánto tiempo hay por cuadro, cuántos cuadros ve la red de cada producto y cuánto cuesta mirar desde la Mac. "
             "Cada una en la bodega (con los números del caso) y en tu equipo (con las muestras del kit, hasta que traigas lo tuyo).",
    "cuentas": [
        {"id": "pixeles", "pregunta": "¿Cuánto pesa un cuadro, y cuánto mueve la CPU por segundo?",
         "formula": "ancho × alto × 3 bytes (un byte por color) por cuadro; por los FPS de la cámara, por segundo",
         "ref": {"cuenta": "1280 × 720 en BGR, a 30 FPS", "valor": f"{MB_CUADRO} MB por cuadro, {MBS} MB/s"},
         "taller": {"cuenta": "con el recorte en el VIC, Python recibe 224 × 224", "valor": f"{VECES} veces menos bytes por cuadro"},
         "decide": "Si Python recibe el cuadro completo, la CPU convierte y achica 83 MB cada segundo antes de que la red vea nada. Por eso existe <code>--pre vic</code>: que el hardware de imagen haga ese trabajo.",
         "conceptos": ["cuadro-fps", "nvmm-vic"],
         "comprueba": cmd(PY("pc pixeles"), PIX, "En tu Mac, con caso.env.")},
        {"id": "caja", "pregunta": "¿Qué pedazo del cuadro tiene que recortar el VIC para dar lo mismo que la receta?",
         "formula": "la receta lleva el lado corto a 256 y toma el centro de 224: en el cuadro original, ese centro mide lado corto × 224 ÷ 256",
         "ref": {"cuenta": "1280 × 720: el lado corto es 720", "valor": f"{LADO_SRC} × {LADO_SRC} px en el centro"},
         "taller": {"cuenta": "lo que le pasa <code>gst.py</code> a <code>nvvidconv</code>", "valor": f"<code>{CAJA_TXT}</code>, coordenadas de la caja (no márgenes)"},
         "decide": "Con esa caja, el VIC ve el mismo centro que la receta. Igual no es idéntico: otra interpolación y 2 px de redondeo. Por eso el paso 6 mide cuánto cambia la respuesta.",
         "conceptos": ["skew-recorte"],
         "comprueba": cmd(PY("pc caja"), CAJA, "En tu Mac, con la función <code>caja_centro()</code> de <code>jetson/gst.py</code>.")},
        {"id": "presupuesto", "pregunta": "¿Cuánto tiempo hay por cuadro?",
         "formula": "ms por cuadro = 1000 ÷ FPS. La meta contra el periodo de la cámara y contra lo que tarda la red de la estación 2",
         "ref": {"cuenta": f"{CASO['FPS_META']} FPS de la meta; la cámara a {CASO['CAP_FPS']} FPS", "valor": f"{META_MS} ms por cuadro; la cámara entrega uno cada {PERIODO} ms"},
         "taller": {"cuenta": f"la red de la estación 2 en FP16 (MUESTRA): {E2_INF} ms", "valor": f"le quedan {QUEDA} ms para esperar, preprocesar y decidir; los 30 FPS de la cámara no caben"},
         "decide": "La Jetson no va a procesar todos los cuadros de la cámara: la red sola tarda más que un periodo. Por eso la cadena tira los cuadros viejos (paso 3) y la meta es de 15, no de 30.",
         "conceptos": ["latencia-throughput", "cuadro-fps"],
         "comprueba": cmd(PY("pc presupuesto"), PRES, "En tu Mac, con caso.env y la <code>decision.json</code> de la estación 2 (la MUESTRA, hasta que copies la tuya).")},
        {"id": "cuadros-por-producto", "pregunta": "¿Cuántos cuadros ve la red de cada producto, y cuánto tarda el voto?",
         "formula": "segundos por producto × FPS de punta a punta = cuadros por producto; ventana del voto ÷ FPS = segundos para decidir",
         "ref": {"cuenta": f"un producto cada {CASO['SEG_PRODUCTO']} s; voto de {CASO['VOTO_VENTANA']} cuadros", "valor": f"a 15 FPS, {CPP15} cuadros por producto"},
         "taller": {"cuenta": f"a los FPS de las muestras ({FPS_CPU} y {FPS_VIC})", "valor": "de 28 a 42 cuadros: el voto de 5 tarda menos de un tercio de segundo"},
         "decide": "Hay cuadros de sobra para votar con 5: el voto cuesta poco tiempo y quita el error de un cuadro suelto. Con 1 no hay voto.",
         "conceptos": ["voto"],
         "comprueba": cmd(PY("pc cuadros-por-producto"), CPP, "En tu Mac, con caso.env.")},
        {"id": "ancho-de-banda", "pregunta": "¿Cuánto cuesta mirar la cámara desde la Mac?",
         "formula": "MJPEG: cuadros por segundo × lo que pesa un JPEG. H.264: el bitrate del encoder. Crudo: ancho × alto × 1.5 (NV12) × FPS",
         "ref": {"cuenta": f"{CASO['VER_FPS']} JPEG por segundo de 640 × 360 (≈ 40 KB cada uno, supuesto)", "valor": f"{MJPEG} Mbit/s"},
         "taller": {"cuenta": "el video completo, por RTP con el encoder de hardware, o sin comprimir", "valor": f"H.264: {H264_X} veces más que MJPEG; crudo: {CRUDO} Mbit/s"},
         "decide": "Para revisar que el veredicto tenga sentido, 2 JPEG por segundo bastan y casi no cuestan red. Para enfocar y acomodar la cámara, el video completo en H.264. Crudo, nunca.",
         "conceptos": ["mjpeg-rtp"],
         "comprueba": cmd(PY("pc ancho-de-banda"), BW, "En tu Mac. Los 40 KB por JPEG son un supuesto: tu <code>--ver</code> lo dice.")},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("gstreamer", "GStreamer: cadena, elementos y caps", "GStreamer pipeline, elements, caps",
      "GStreamer arma el video como una cadena de elementos unidos con «!»: uno lee, otro convierte, otro entrega. Las caps dicen qué formato pasa entre dos elementos (tamaño, color, memoria).",
      "Como una línea de ensamble: cada estación hace una cosa, y entre estaciones hay una etiqueta que dice qué pieza va por la banda.",
      "Es como la Jetson mueve la cámara sin copiar cada cuadro por la CPU. <code>gst-launch-1.0</code> prueba una cadena sin escribir código; <code>gst.py</code> las arma todas en un solo lugar.",
      "Escribir la cadena de memoria: un formato que dos elementos no comparten no da un error claro, solo «no se pudo enlazar» o una cadena que no arranca."),
    c("argus", "nvarguscamerasrc, Argus y el ISP", "nvarguscamerasrc, libargus, Image Signal Processor",
      "nvarguscamerasrc es el elemento que lee la cámara CSI. Por dentro habla con nvargus-daemon (Argus, la cámara de NVIDIA), que pasa los datos crudos del sensor por el ISP: exposición, color, ruido.",
      "Como el revelado de una foto: el sensor da el negativo y el ISP lo revela con luz y color.",
      "Por eso la cámara es de un proceso a la vez y por eso las primeras fotos salen oscuras: el ISP todavía está ajustando la exposición.",
      "Matar un programa con la cámara abierta (kill -9): el daemon se queda con ella y lo que sigue dice «Failed to create CaptureSession»."),
    c("modo-sensor", "Los modos del sensor", "sensor modes",
      "Un sensor solo entrega ciertas combinaciones de tamaño y FPS. La IMX219 en JetPack 4.6: 3264 × 2464 a 21, 3264 × 1848 a 28, 1920 × 1080 a 30, 1640 × 1232 a 30 y 1280 × 720 a 60.",
      "Como los cambios de una bicicleta: no hay uno entre el tercero y el cuarto.",
      "Argus elige el modo que mejor cubre lo que pides. Si pides algo que no existe (3264 × 2464 a 30), no sale lo que pediste: <code>verificar.py mundo</code> lo revisa contra <code>mundo/imx219.json</code>.",
      "Creer que a más resolución mejor: la red ve 224 × 224, y la foto completa del sensor solo da 21 FPS."),
    c("cuadro-fps", "Cuadro, FPS y periodo", "frame, frames per second, frame period",
      "Un cuadro es una foto del video. FPS son los cuadros por segundo; el periodo, el tiempo entre dos cuadros: 1000 ÷ FPS ms. A 30 FPS llega uno cada 33.3 ms.",
      "Como los vagones de un tren que pasan frente a ti: el periodo es cuánto esperas entre uno y otro.",
      "Si procesar un cuadro tarda más que un periodo, no puedes procesarlos todos: o tiras algunos o se acumulan.",
      "Confundir los FPS de la cámara con los de punta a punta: la cámara da 30; la Jetson procesa los que alcanza."),
    c("nvmm-vic", "NVMM, nvvidconv y el VIC", "NVMM buffers, nvvidconv, Video Image Compositor",
      "NVMM es memoria de video de NVIDIA que no pasa por la CPU. nvvidconv convierte formato y tamaño de esos cuadros; en la práctica lo hace el VIC, un circuito de la Jetson solo para imagen.",
      "Como un montacargas en la bodega: mueve las cajas pesadas sin que nadie las cargue a mano.",
      "Con <code>--pre vic</code>, el VIC recorta y achica a 224 × 224 antes de que el cuadro llegue a Python: la CPU recibe 18 veces menos bytes. <code>tegrastats</code> muestra la carga del VIC en <code>VIC_FREQ</code> (que <code>nvvidconv</code> la mueva se confirma en tu Jetson).",
      "Pedirle BGR a nvvidconv: no lo da (da BGRx, RGBA, NV12, I420, GRAY8…). Por eso va un <code>videoconvert</code> después, en la CPU."),
    c("appsink-cola", "appsink y la cola: drop, max-buffers, sync", "appsink drop, max-buffers, sync",
      "appsink es donde la cadena le da los cuadros a tu programa. Por omisión guarda todos los que no has leído (max-buffers=0, drop=false) y los suelta a su hora (sync=true).",
      "Como una bandeja de entrada: si lees más lento de lo que llega, o tiras lo viejo o vives contestando correos de ayer.",
      "Con <code>drop=true max-buffers=1 sync=false</code> Python siempre toma el cuadro más nuevo. Menos FPS que la cámara, pero el veredicto es de lo que pasa ahora.",
      "Un <code>! appsink</code> a secas, de tutorial: los FPS se ven bien y el veredicto llega cada vez más tarde, hasta segundos."),
    c("lectores", "Los dos lectores: OpenCV y el tubo", "cv2.VideoCapture(CAP_GSTREAMER) vs gst-launch pipe",
      "camara.py lee la cadena de dos formas: con el OpenCV de JetPack (cv2.VideoCapture con la cadena, si trae GStreamer) o con gst-launch-1.0 por un tubo, leyendo los bytes de cada cuadro.",
      "Como recibir el agua por la llave de la casa o con una manguera directa de la cisterna: la misma agua, otra conexión.",
      "El de OpenCV es el camino de omisión (el de JetPack trae GStreamer, según NVIDIA). El tubo es el plan B, para un cv2 sin GStreamer: es el que se probó de punta a punta en el contenedor.",
      "Instalar opencv-python con pip para «arreglar» cv2: tapa el de JetPack, y ese sí trae GStreamer."),
    c("latencia-throughput", "Latencia de punta a punta contra throughput", "end-to-end latency vs throughput",
      "Throughput: cuántos cuadros por segundo salen con veredicto. Latencia: cuánto pasa desde que el cuadro existe hasta su veredicto. Aquí se estima: p99 de lo que tarda Python más un periodo.",
      "Como una tortillería: cuántos kilos salen por hora contra cuánto esperas tú desde que pides.",
      "La meta pide las dos: 15 FPS y 100 ms. Una cola puede dar buen throughput con una latencia que crece sin fin.",
      "Medir la latencia con el reloj del video (CAP_PROP_POS_MSEC): es la posición de la cadena, no la edad del cuadro."),
    c("cuello", "Cuello de botella", "bottleneck",
      "La parte que más tiempo se lleva de cada cuadro. Acelerar otra no sube los FPS más allá de lo que esa deja.",
      "Como el cajero más lento de una fila única: abrir más estacionamiento no hace que la fila avance.",
      "Con las muestras el cuello es la inferencia (≈ 31 ms, muestra): mover el preprocesado al VIC sube los FPS hasta donde la red deja, no más.",
      "Optimizar lo que se ve fácil (voltear canales) en lugar de medir qué se lleva el tiempo."),
    c("bgr-rgb", "BGR contra RGB", "channel order (OpenCV BGR)",
      "Un cuadro de color guarda tres números por píxel. OpenCV los da en el orden azul, verde, rojo (BGR); la red se entrenó con rojo, verde, azul (RGB). Hay que voltearlos.",
      "Como leer una dirección con el número y la calle cambiados: todo está, en otro orden.",
      "<code>camara.py</code> voltea con <code>cuadro[:, :, ::-1]</code>. Sin eso nada truena: la red ve colores que nunca vio y se equivoca más.",
      "Quitar el volteo «para ganar un par de milisegundos»: la exactitud cae y nada avisa."),
    c("skew-recorte", "Recorte en hardware contra la receta", "training-serving skew (hardware resize)",
      "La receta de la estación 4 achica con Pillow y recorta el centro. El VIC puede hacer lo mismo con otra interpolación: el cuadro que ve la red cambia un poco. Eso es skew.",
      "Como dos fotocopiadoras que reducen la misma hoja al 50 %: se lee igual, pero los bordes de las letras no son idénticos.",
      "El paso 6 lo mide: la misma película por los dos caminos, cuadro por cuadro (¿la misma clase?) y producto por producto.",
      "Suponer que si el recorte es el mismo la respuesta es la misma: se mide, no se adivina."),
    c("softmax-umbral", "Softmax y umbral", "softmax probability, confidence threshold",
      "La red da un número por clase (logits). Softmax los vuelve probabilidades que suman 1. Si la más alta no llega al umbral (0.6), el cuadro es «dudoso»: la red no está segura.",
      "Como un juez que solo firma si está seguro; si no, pide otra mirada.",
      "Un clasificador de 13 clases siempre dice una, aunque no haya nada: el umbral es lo que le deja decir «no sé».",
      "Leer la probabilidad como certeza real: un modelo puede estar muy seguro y equivocado."),
    c("voto", "El voto en una ventana", "temporal voting window",
      "En vez de decidir con un cuadro, se decide con los últimos 5 del mismo producto: gana el veredicto más repetido; un empate, o una ventana que no se ha llenado, da «dudoso».",
      "Como un jurado de cinco: uno distraído no decide el caso.",
      "Un producto entrando a medias o un reflejo engaña a un cuadro, rara vez a cinco seguidos. Cuesta una fracción de segundo.",
      "Bajar la ventana a 1 para «reaccionar más rápido»: el primer cuadro raro decide."),
    c("falso-ok", "Falso ok contra falso no", "false accept vs false reject",
      "Falso ok: un producto que no era el de la orden y pasó. Falso no: era el correcto y se detuvo. Los dos son errores; no cuestan lo mismo.",
      "Como un guardia de la entrada: dejar pasar a quien no es es peor que hacer esperar a quien sí es.",
      "Un falso ok es una caja con lo que no se pidió, y nadie lo ve hasta el cliente. Por eso la meta es 0 falsos ok; un falso no solo llama a una persona.",
      "Contar solo «productos bien»: 38 de 40 con dos falsos ok es peor que con dos falsos no."),
    c("decodificar", "filesrc, qtdemux y nvv4l2decoder", "file source, MP4 demuxer, hardware H.264 decoder",
      "Para leer un video: filesrc lee el archivo, qtdemux saca la pista de video del MP4, h264parse la ordena y nvv4l2decoder la descomprime en el hardware de la Jetson, a memoria NVMM.",
      "Como abrir un paquete: sacas la caja del sobre, la caja de la bolsa, y la armas.",
      "Así el mismo <code>camara.py</code> corre sobre la cámara o sobre el video de la banda: solo cambia el principio de la cadena.",
      "Leer un video sin ir al paso de la cámara: el decodificador se adelanta y una cadena que tira cuadros tira casi todos. <code>identity sync=true</code> lo suelta a su hora."),
    c("mjpeg-rtp", "MJPEG por HTTP y RTP", "MJPEG over HTTP (multipart), RTP/UDP H.264 stream",
      "MJPEG: una serie de JPEG por una conexión HTTP; el navegador la muestra como video. RTP: video comprimido (H.264) en paquetes UDP; ffplay lo muestra con un archivo .sdp que lo describe.",
      "MJPEG es mandar postales cada medio segundo; RTP es una transmisión en vivo.",
      "La Jetson no tiene pantalla: así ves lo que ve. MJPEG trae el veredicto dibujado y casi no usa red; RTP es el video completo, sin Python, para enfocar.",
      "Dejar el stream abierto mientras mides: el JPEG y el encoder también usan la Jetson."),
    c("huella", "La huella de un archivo", "sha256 fingerprint",
      "La huella (sha256) es un texto de 64 caracteres calculado con el contenido de un archivo: si cambia un byte, cambia la huella. Dice, sin abrirlo, si es el mismo archivo.",
      "Como la huella digital: no dice quién eres, pero distingue a dos personas.",
      "Cada captura anota la huella del engine y de los scripts; <code>verificar.py</code> la compara con la <code>decision.json</code> de la estación 2 y con <code>caso.env</code>.",
      "Comparar por nombre: dos <code>resnet50-fp16.engine</code> de días distintos pueden no ser el mismo."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene tres mitades. <b>Para la Jetson</b> (Python 3.6 y bash, en <code>~/dojo/camara/</code>): <code>preparar.sh</code> (solo revisa), <code>probar-camara.sh</code> (la cámara sola), <code>gst.py</code> (todas las cadenas de GStreamer), <code>camara.py</code> (cámara o video → engine → veredicto, con los tiempos de cada cuadro), <code>grabar.sh</code> y <code>stream.sh</code>, y las copias byte por byte de <code>motor.py</code> (estación 2) y <code>preprocess.py</code> (estación 4). "
               "<b>Para tu Mac, con la Jetson</b>: <code>llevar.sh</code>, <code>traer.sh</code> y <code>ver-stream.sh</code>. "
               "<b>Para tu Mac, solo</b>: lo que escribes, <code>hacer-video.py</code> (el video de la banda), <code>contenedor.sh</code> (un Ubuntu 18.04 de ARM con el Python y el GStreamer de la Jetson, en Docker) y 11 <b>muestras</b> (5 capturas del laboratorio, la decisión de la estación 2, el guion del video y 4 variantes que salen mal a propósito) con la forma exacta de las reales: no son de ninguna Jetson.",
    "trae": [
        {"que": "jetson/gst.py y jetson/camara.py", "detalle": "Las cadenas: <code>nvarguscamerasrc</code> o <code>filesrc ! qtdemux ! h264parse ! nvv4l2decoder</code>, luego <code>nvvidconv</code> (con la caja del recorte en <code>--pre vic</code>), <code>videoconvert</code> a BGR y <code>appsink drop=true max-buffers=1 sync=false</code>. <code>camara.py</code> mide <code>espera</code>, <code>pre</code>, <code>inf</code> y <code>pos</code> de cada cuadro, vota por producto y escribe su captura; <code>--ver</code> sirve MJPEG, <code>--guardar-cada</code> guarda JPEG, <code>--lector tubo</code> es el plan B sin el GStreamer de OpenCV."},
        {"que": "jetson/probar-camara.sh, preparar.sh, grabar.sh y stream.sh", "detalle": "La cámara sola (<code>/dev/video0</code>, <code>dmesg</code>, <code>nvargus-daemon</code>, una foto con <code>nvjpegenc</code> y 300 cuadros con <code>fpsdisplaysink</code>); la revisión de lo que hace falta (no instala nada); grabar la banda a MP4 con <code>nvv4l2h264enc</code>; y el video por RTP hacia la Mac."},
        {"que": "mac/hacer-video.py, llevar.sh, traer.sh, ver-stream.sh y contenedor.sh", "detalle": "El video de la banda (60 s, 40 productos, determinista) con su <code>guion.csv</code>; la ida (scripts, <code>caso.env</code>, la decisión de la estación 2, el video: ≈ 5 MB) y la vuelta (capturas y JPEG); <code>ffplay</code> con <code>mundo/camara.sdp</code>; y el contenedor donde se probaron los scripts de la Jetson."},
        {"que": "caso.env", "detalle": "Los números del caso, cada uno con su fuente o <code>[supuesto]</code>: la captura (1280 × 720 a 30 FPS, sensor 0, sin voltear), la receta (256 y 224), el umbral (0.6) y la ventana del voto (5), un producto cada 1.5 s, la meta (15 FPS, 100 ms, 0 falsos ok), el stream y las huellas de <code>motor.py</code> y <code>preprocess.py</code>."},
        {"que": "verificar.py y romper.py", "detalle": "Los 8 checks (de <code>mundo</code> a <code>listo</code>) y las 6 fallas: el BGR sin voltear, una cadena sin <code>drop</code>, la cámara tomada por otro proceso, un modo que el sensor no tiene, el voto de un cuadro y la decisión de otro engine."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/tiempos.py", "hace": "Pasos 2 a 4: las secciones de una captura, la cámara sola, las filas de cada cuadro, los percentiles y, por corrida, FPS de punta a punta, cuánto se lleva cada parte, el cuello, la latencia estimada y la cola."},
        {"archivo": "pipeline/veredictos.py", "hace": "Pasos 5 y 6: el voto, el veredicto de cada producto contra el guion (falsos ok y falsos no) y el acuerdo entre la CPU y el VIC cuadro por cuadro."},
        {"archivo": "pipeline/presupuesto.py", "hace": "Paso 8: una fila por corrida de la cámara contra la meta, y la elegida: decision.json para la estación 4."},
    ],
    "requisitos": [
        "Una Mac con Python 3.10 o más nuevo (se probó con 3.14.3), sin paquetes para tu código; <code>ffmpeg</code> (<code>brew install ffmpeg</code>: el video y <code>ffplay</code>) y Docker para <code>contenedor.sh</code>",
        "La estación 2 de esta rama terminada (el engine en la Jetson y su <code>decision.json</code>) y la estación 4 de «Tu GPU en casa» (<code>~/dojo-a4/</code>, con su venv) para el video",
        "La Jetson con la cámara en CAM0 (conectada con la Jetson apagada) y la fuente de barril: la cámara, el VIC y la GPU trabajan a la vez",
    ],
    "sustituciones": [
        {"nube": "La Jetson del laboratorio", "local": "Las MUESTRAS del laboratorio en entrada/, hasta que traigas tus capturas", "diferencia": "Tienen la forma exacta de las reales (las de <code>camara.py</code> las escribe el mismo código), pero sus tiempos y predicciones son simulados: tiempos, veredictos y presupuesto lo dicen («con MUESTRAS»)."},
        {"nube": "La banda de la bodega con productos de verdad", "local": "El video de la banda (mac/hacer-video.py) con las fotos de prueba de la estación 4 y su guion", "diferencia": "Fotos fijas que entran, se quedan y salen sobre un fondo gris: sin luz cambiante ni manos. Sirve para medir el veredicto contra una verdad conocida; la cámara mide los tiempos."},
        {"nube": "El OpenCV de JetPack con GStreamer", "local": "camara.py --lector tubo (gst-launch-1.0 por un tubo)", "diferencia": "La misma cadena y los mismos cuadros, sin OpenCV. Es el plan B si tu cv2 no trae GStreamer, y el lector con el que se probó todo en el contenedor de la Mac."},
    ],
    "arranque": "unzip borde-camara.zip && cd borde-camara\npython3 verificar.py mundo scripts",
    "python": "python3",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.10 o más, las 11 muestras, caso.env con un modo que la IMX219 sí tiene, y los scripts de la Jetson sanos.",
    conceptos=["cuadro-fps"],
    explica="Lo que se piensa en esta estación corre en tu Mac; lo que ve y clasifica, en la Jetson, con los scripts del kit. En la Mac no hace falta nada más que Python (más <code>ffmpeg</code> para el video y Docker para probar lo de la Jetson): tu código no usa paquetes. "
            "<code>verificar.py mundo scripts</code> revisa Python, las muestras, <code>caso.env</code> (que el tamaño y los FPS de captura existan entre los modos del sensor) y que los scripts de la Jetson sean de Python 3.6, con sus guardas y con <code>motor.py</code> y <code>preprocess.py</code> idénticos a los de las estaciones 2 y 4. "
            "Los demás checks fallan, salvo <code>capturas</code>: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version", L("p0 python")),
        cmd("find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts", L("p0 verificar")),
        cmd(f"{V} camara capturas tiempos video presupuesto listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada (<code>capturas</code> ya pasa: solo revisa las muestras)."),
        cmd("grep -E '^(CAP_|SENSOR|LADO|UMBRAL|VOTO|SEG_PRODUCTO|FPS_META|LAT_META|FALSOS)' caso.env | cut -c1-150", L("p0 caso"), "Los números del caso que vas a usar; cada uno trae su fuente en <code>caso.env</code>."),
    ],
    verifica="<code>verificar.py mundo scripts</code> en verde.",
    ojo="Esta estación necesita la estación 2 terminada (el engine FP16 en la Jetson y su <code>decision.json</code>) y la cámara conectada a CAM0 con la Jetson apagada: conectar un cable CSI con la Jetson prendida puede dañar la cámara o la Jetson.",
))

G.append(dict(n=1, id="scripts", titulo="Los scripts: dónde corre cada uno, y los de la Jetson en su Python",
    objetivo="Saber qué hace cada script y en qué máquina corre, probarlos en un contenedor con el Python y el GStreamer de la Jetson, llevarlos y revisar que la Jetson tenga todo.",
    conceptos=["huella", "lectores"],
    explica="La Jetson se maneja con scripts: así se puede repetir y revisar. Seis corren <b>en la Jetson</b> (<code>~/dojo/camara/</code>): <code>preparar.sh</code>, <code>probar-camara.sh</code>, <code>gst.py</code>, <code>camara.py</code>, <code>grabar.sh</code> y <code>stream.sh</code>, con <code>motor.py</code> (el de la estación 2, que carga el engine) y <code>preprocess.py</code> (la receta de la estación 4) como piezas. Los de <code>mac/</code> corren <b>en tu Mac</b>. "
            "La Jetson trae <b>Python 3.6.9</b>: ahí no existen <code>subprocess.run(capture_output=True)</code>, <code>time.perf_counter_ns()</code> ni <code>http.server.ThreadingHTTPServer</code> (llegaron en 3.7). "
            "<code>mac/contenedor.sh</code> arma en tu Mac un Ubuntu 18.04 de ARM con Python 3.6.9, GStreamer 1.14.5 y sus elementos de software (sin los de NVIDIA). Ojo con lo que dice de OpenCV: el <code>python3-opencv</code> de Ubuntu 18.04 es el 3.2 y <b>no trae GStreamer</b>. El de JetPack (4.1.1) sí, según NVIDIA; <code>camara.py --info</code> lo revisa en tu Jetson. "
            "Las copias de <code>motor.py</code> y <code>preprocess.py</code> se comparan por su <b>huella</b> contra <code>caso.env</code>. "
            "Luego copias la <code>decision.json</code> de la estación 2 y <code>llevar.sh</code> lo manda todo; revisa por SSH que el engine de esa decisión esté en la Jetson con la misma huella.",
    codigo=[archivo("jetson/preparar.sh", "bash", "Viene en el kit: corre en la Jetson. Solo revisa; no instala nada.", base=KIT)],
    comandos=[
        cmd("file jetson/* mac/* | sed \"s/, with very long lines ([0-9]*)//\"", L("p1 file"), "Los .sh y los .py, texto con saltos de Linux."),
        cmd("for f in jetson/*.sh mac/*.sh; do bash -n \"$f\" && echo \"$f: sintaxis ok\"; done", L("p1 bash"), "<code>bash -n</code> lee el script sin correrlo: solo revisa la sintaxis."),
        cont("bash mac/contenedor.sh sh -c \\\n  'python3 --version; uname -m; gst-launch-1.0 --version | head -1; python3 -c \"import numpy, PIL, cv2, re; print(\\\"numpy\\\", numpy.__version__, \\\"· Pillow\\\", PIL.__version__, \\\"· cv2\\\", cv2.__version__, \\\"·\\\", re.search(r\\\"GStreamer:\\s*(\\S+)\\\", cv2.getBuildInformation()).group(0))\"; for f in /jetson/*.py; do python3 -c \"import sys; compile(open(sys.argv[1], encoding=\\\"utf-8\\\").read(), sys.argv[1], \\\"exec\\\")\" \"$f\" && echo \"$f: compila en 3.6\"; done'",
             L("p1 contenedor"), "En tu Mac, en el contenedor. La primera vez arma la imagen (≈ 1–2 min). «GStreamer: NO» es del OpenCV 3.2 de Ubuntu, no del de JetPack: por eso aquí se prueba con <code>--lector tubo</code>."),
        cmd("for f in preprocess motor; do printf \"%s: \" \"$f\"; shasum -a 256 jetson/$f.py | cut -c1-16; grep -i \"^${f}_SHA256\" caso.env | cut -d= -f2 | cut -c1-16; done", L("p1 huellas"), "La huella del archivo y la que dice <code>caso.env</code>: iguales."),
        cmd(f"{V} scripts", L("p1 verificar")),
        jet("m1 llevar", "cp ~/dojo-b2/borde-tensorrt/decision.json entrada/estacion2/\nbash mac/llevar.sh",
            "En tu Mac, con la Jetson prendida. Segundos. Lo que deberías ver: «== la decisión de la estación 2: ~/dojo/motores/resnet50-fp16.engine (sha256 …)» (ya sin «MUESTRA»), «== sin video …» (viaja en el paso 5), lo que viaja y «✓ en jetson-dojo:~/dojo/camara/ · el engine está allá con la misma huella».", donde="mac-jetson"),
        jet("j1 preparar", "ssh jetson-dojo 'bash ~/dojo/camara/preparar.sh'",
            "En la Jetson. ≈ 10 s. Lo que deberías ver: una línea ✓ por elemento de GStreamer (<code>nvarguscamerasrc</code>, <code>nvvidconv</code>, <code>nvv4l2decoder</code>, <code>nvv4l2h264enc</code>, <code>nvjpegenc</code>, <code>fpsdisplaysink</code>, <code>appsink</code>…), la de cv2 con GStreamer, numpy 1.13.3 y Pillow 8.4.0, TensorRT 8.2.1, el engine de <code>decision.json</code>, labels, «nvargus-daemon activo» y, al final, «✓ lista para la estación 3». Si una línea dice ✗, trae su arreglo."),
        jet("j1 info", "ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --info'",
            "En la Jetson. Segundos. La línea que decide el lector: «cv2 4.1.1 · GStreamer: YES» → el de OpenCV; si dice NO, <code>--lector tubo</code> en todo lo que sigue (y <code>python3 -c 'import cv2; print(cv2.__file__)'</code> dice qué cv2 se importa)."),
        cont("bash mac/contenedor.sh --dojo /tmp/dojo-prueba bash -c 'cd /root/dojo/camara && python3 /root/dojo/falsa/jetson_falsa.py /root/dojo/camara camara.py --info'", J("info"),
             "Así se ve <code>--info</code> en el contenedor de la Mac, con la «Jetson falsa» de la solución del kit (TensorRT y CUDA de mentira; no viene en el zip): por eso <code>tensorrt 0.0.0-falso</code>, «no es una Jetson» y «GStreamer: NO». No es tu Jetson."),
    ],
    verifica="<code>verificar.py scripts</code> en verde: los scripts de la Jetson sin nada de Python 3.7 o más, los de bash con saltos LF, <code>motor.py</code> y <code>preprocess.py</code> con su huella, y las guardas (<code>drop=true max-buffers=1</code>, el volteo a RGB, <code>cap.release()</code>, <code>nvvidconv</code>, <code>nvarguscamerasrc</code>, <code>filesrc</code>).",
    ojo="En cuanto copies tu <code>decision.json</code>, <code>verificar.py capturas</code> dirá que las capturas de muestra son de otro engine: es cierto, y se arregla solo cuando traes las tuyas (paso 8). Y si <code>preparar.sh</code> dice que el cv2 no trae GStreamer, no instales <code>opencv-python</code>: usa <code>--lector tubo</code>.",
    en_pagina={"conceptos": ["huella"]}))

G.append(dict(n=2, id="camara", titulo="La cámara sola: ¿la ve la Jetson, y a cuántos FPS?",
    objetivo="probar-camara.sh y una prueba mínima con gst-launch-1.0; secciones() y camara(): qué dice la captura de la cámara sola.",
    conceptos=["argus", "modo-sensor", "cuadro-fps"],
    explica="Antes de Python, la cámara sola. <code>probar-camara.sh</code> pregunta en orden: ¿existe <code>/dev/video0</code>?, ¿qué dice <code>dmesg</code> del sensor <code>imx219</code>?, ¿está vivo <code>nvargus-daemon</code>? (el servicio de <b>Argus</b> por el que pasa toda cámara CSI), ¿qué versión de <code>nvarguscamerasrc</code> hay? Luego toma 30 cuadros y guarda el último como JPEG (los primeros salen oscuros mientras el ISP ajusta la exposición), mide 300 cuadros con <code>fpsdisplaysink</code> (cuántos FPS da la cámara sin nada más) y anota qué <code>cv2</code> importa Python. "
            "En el log de Argus vienen los <b>modos del sensor</b> (<code>GST_ARGUS: 1280 x 720 FR = 59.999999 fps …</code>): pides 1280 × 720 a 30 y Argus usa el modo 4. "
            "Cada captura del kit tiene la misma forma: una cabecera <code># …</code> y secciones <code>### nombre</code>; <code>secciones()</code> las separa y <code>camara()</code> saca lo que importa. "
            "<b>Si algo falla</b> (de los foros de NVIDIA, no de un documento oficial): «Failed to create CaptureSession» o «(Argus) Error … Sensor already in use» = otro proceso tiene la cámara o el daemon quedó colgado: <code>ps aux | grep -E 'gst-launch|camara.py'</code>, ciérralo, y <code>sudo systemctl restart nvargus-daemon</code> (a veces dos veces, o reiniciar la Nano). «No cameras available» = el cable plano: con la Jetson apagada, contactos del cable hacia el disipador en la B01, en CAM0 (J13). <code>nvbuf_utils: Could not get EGL display connection</code>: si la cadena llega a PLAYING, no estorba; si no, revisa <code>echo $DISPLAY</code> y no uses <code>ssh -X</code>. "
            "<b>Las cámaras de 160°</b> de terceros (la del JetBot de Waveshare, entre ellas) se ven rojizas sin el perfil del ISP de su fabricante: Waveshare da un <code>camera_overrides.isp</code> que va en <code>/var/nvidia/nvcam/settings/</code> (<code>sudo cp camera_overrides.isp /var/nvidia/nvcam/settings/</code>, <code>sudo chmod 664</code> y <code>sudo chown root:root</code>), y luego <code>sudo systemctl restart nvargus-daemon</code>. Es del fabricante de tu cámara: si tu foto se ve bien, no lo toques. "
            "Si tu cámara está montada al revés, <code>CAP_FLIP=2</code> en <code>caso.env</code> (gira 180° en el VIC).",
    codigo=[archivo("jetson/probar-camara.sh", "bash", "Viene en el kit: corre en la Jetson, sin sudo, ≈ 30 s.", base=KIT),
            {"lang": "python", "path": "pipeline/tiempos.py", "code": funciones("pipeline/tiempos.py", ["secciones", "camara"]), "nota": "Las tuyas de este paso; el archivo completo, en el paso 4."}],
    comandos=[
        jet("j2 probar-camara", "ssh jetson-dojo 'bash ~/dojo/camara/probar-camara.sh'",
            "En la Jetson, con nada más usando la cámara. ≈ 30 s. Lo que deberías ver (las líneas de la muestra salen de foros de NVIDIA con una IMX219 en L4T 32.x): «activo active», las cinco líneas <code>GST_ARGUS: … x … FR = …</code>, «foto 30 cuadros · prueba.jpg …», <code>average:</code> cerca de 30 y la línea de cv2 con GStreamer."),
        jet("j2 gst-launch", "ssh jetson-dojo \"gst-launch-1.0 -e nvarguscamerasrc sensor-id=0 num-buffers=90 ! 'video/x-raw(memory:NVMM), width=1280, height=720, framerate=30/1, format=NV12' ! fakesink\"",
            "En la Jetson. ≈ 5 s. La prueba más chica que existe: la cámara a <code>fakesink</code> (un sumidero que tira todo), 90 cuadros y se cierra sola. Lo que deberías ver: «Setting pipeline to PLAYING», los modos de <code>GST_ARGUS</code>, «Got EOS from element \"pipeline0\"» y «Execution ended after …». <code>-e</code> manda fin de stream al terminar: la cadena se cierra en orden."),
        jet("m2 foto", "bash mac/traer.sh && open entrada/cuadros/prueba.jpg",
            "En tu Mac. Segundos. Trae <code>probar-camara.txt</code> (la muestra se va a <code>entrada/anteriores/</code>) y la foto: ¿enfocada?, ¿del color correcto?, ¿al derecho?", donde="mac-jetson"),
        cmd(PY("pc pixeles"), PIX, "En tu Mac."),
        cmd("grep -n \"^### \" entrada/probar-camara.txt", L("p2 secciones"), "Las secciones de la captura (MUESTRA)."),
        cmd("grep -m7 'GST_ARGUS' entrada/probar-camara.txt | cut -c1-140", L("p2 argus"), "Los modos del sensor, como los dice Argus (MUESTRA, con la forma del log de los foros)."),
        cmd("grep fpsdisplaysink0 entrada/probar-camara.txt | sed 's/.*last-message = //' | tail -3", L("p2 fps"), "La cámara sola, con <code>fpsdisplaysink</code> (MUESTRA)."),
        cmd("cat mundo/imx219.json", L("p2 modos")),
        cmd(PY("p2 camara"), L("p2 camara"), "Tu <code>secciones()</code> y <code>camara()</code>, con la muestra y con la variante en que otro proceso tiene la cámara."),
        cmd(f"{V} camara", L("p2 verificar")),
    ],
    verifica="<code>verificar.py camara</code> en verde: tu <code>camara()</code> lee <code>/dev/video0</code>, nvargus activo, 5 modos, la foto y los FPS de la cámara sola, y el cv2 con GStreamer; con la variante de Argus ve el error.",
    ojo="Si la foto sale rosa o rojiza, es el ISP de tu cámara de 160°, no tu código (arriba, el <code>camera_overrides.isp</code>). Y si un <code>gst-launch-1.0</code> se queda colgado, ciérralo con Ctrl+C, nunca con <code>kill -9</code>.",
    en_pagina={"conceptos": ["argus", "modo-sensor", "cuadro-fps"], "precalculos": ["pixeles"]}))

G.append(dict(n=3, id="cadena", titulo="La cadena: de la cámara a Python",
    objetivo="Leer las cadenas de gst.py (cpu y vic), probar la cadena sin Python, entender el appsink y los dos lectores; cuadros() y percentiles().",
    conceptos=["gstreamer", "nvmm-vic", "appsink-cola", "lectores"],
    explica="La cadena de <code>--pre cpu</code>, elemento por elemento: <code>nvarguscamerasrc sensor-id=0</code> (la cámara) <code>! video/x-raw(memory:NVMM), width=1280, height=720, framerate=30/1, format=NV12</code> (las <b>caps</b>: el cuadro en memoria NVMM, formato NV12 de la cámara) <code>! nvvidconv</code> (de NVMM a memoria normal, en BGRx) <code>! videoconvert</code> (BGRx → BGR, en la CPU: el <code>appsink</code> de OpenCV 4.1.1 pide BGR y <code>nvvidconv</code> no lo da) <code>! appsink drop=true max-buffers=1 sync=false</code>. "
            f"En <code>--pre vic</code>, <code>nvvidconv</code> además recorta la caja del centro (<code>{CAJA_TXT}</code>) y la achica a 224 × 224 con <code>interpolation-method=1</code> (bilineal; el de omisión es «Smart»). "
            "El <b>appsink</b> es la bandeja donde Python recoge: con <code>drop=true max-buffers=1</code> guarda solo el cuadro más nuevo, y <code>sync=false</code> lo da en cuanto llega. Los valores de omisión de GStreamer 1.14 (<code>drop=false</code>, <code>max-buffers=0</code>, sin límite) forman una <b>cola</b> si Python va más lento. "
            "<b>Los dos lectores</b>: <code>camara.py</code> abre la cadena con <code>cv2.VideoCapture(cadena, cv2.CAP_GSTREAMER)</code> (el de omisión; necesita el OpenCV de JetPack, que trae GStreamer según NVIDIA) o, con <code>--lector tubo</code>, corre <code>gst-launch-1.0 … ! fdsink</code> y lee del tubo los bytes de cada cuadro (el equivalente de <code>drop=true max-buffers=1</code> ahí es <code>queue max-size-buffers=1 leaky=downstream</code>). "
            "Se eligió OpenCV de omisión porque no instala nada y es lo que usan NVIDIA (JetBot) y los ejemplos de la comunidad; el tubo existe porque en la Mac no hubo forma de probar el de OpenCV. <b>Lo que sí y lo que no se probó</b>: el lector tubo corrió de punta a punta en el contenedor; del lector OpenCV solo se probó su <code>### alto</code> (lo que escribe cuando el cv2 no trae GStreamer). Tu Jetson es la primera que lo corre de verdad. "
            "Cada fila de <code>### cuadros</code> es un cuadro: <code>cuadros()</code> las lee y <code>percentiles()</code> da p50, p95, p99 y la media.",
    codigo=[archivo("jetson/gst.py", "python", "Viene en el kit: corre en la Jetson (y en el contenedor, con <code>DOJO_GST=software</code>: los elementos de NVIDIA cambian por los de software).", base=KIT),
            {"lang": "python", "path": "pipeline/tiempos.py", "code": funciones("pipeline/tiempos.py", ["cuadros", "percentiles"]), "nota": "Las tuyas de este paso."}],
    comandos=[
        cont("bash mac/contenedor.sh sh -c 'cd /jetson && for p in cpu vic; do echo \"--pre $p:\"; DOJO_GST= python3 gst.py --imprimir camara $p | sed \"s/ ! /\\n  ! /g\"; done'", L("p3 cadenas"),
             "Las cadenas de NVIDIA, como las arma <code>gst.py</code> (aquí solo se imprimen: en el contenedor no hay <code>nvarguscamerasrc</code>)."),
        cont("bash mac/contenedor.sh python3 /jetson/gst.py --probar", L("p3 probar"), "En el contenedor: la caja y que cada cadena (en software) se arme sin error."),
        cont("bash mac/contenedor.sh sh -c 'cd /jetson && timeout -s INT 6 gst-launch-1.0 -e -v $(python3 gst.py --imprimir camara vic | sed \"s/appsink.*/fpsdisplaysink video-sink=fakesink text-overlay=false sync=false/\") 2>&1 | grep -o \"rendered.*\" | tail -3'",
             SINPY, f"La cadena de <code>--pre vic</code> sin Python: el <code>appsink</code> cambiado por <code>fpsdisplaysink</code>. En el contenedor, en software y con una cámara de prueba (<code>videotestsrc</code>): {SINPY_FPS} FPS, lo que pide la cadena. No es tu Jetson."),
        jet("j3 cadena", "ssh jetson-dojo 'cd ~/dojo/camara && timeout -s INT 10 gst-launch-1.0 -e -v $(python3 gst.py --imprimir camara vic | sed \"s/appsink.*/fpsdisplaysink video-sink=fakesink text-overlay=false sync=false/\") 2>&1 | grep -o \"rendered.*\" | tail -3'",
            "En la Jetson. ≈ 10 s. Lo mismo con la cámara de verdad y <code>nvvidconv</code> en el VIC. Lo que deberías ver: <code>average:</code> cerca de 30. Si sale «could not link» o «erroneous pipeline», la cadena está mal escrita: es la prueba que pide <code>### alto</code> de <code>camara.py</code>."),
        cont("bash mac/contenedor.sh --dojo /tmp/dojo-prueba bash -c 'cd /root/dojo/camara && python3 /root/dojo/falsa/jetson_falsa.py /root/dojo/camara camara.py --fuente video --pre cpu --cada-cuadro --salida /tmp/alto.txt; echo \"rc $?\"; sed -n \"/^### alto/,\\$p\" /tmp/alto.txt'",
             L2("opencv alto", "video cpu", LOGJ), "El lector OpenCV (el de omisión) con el cv2 3.2 del contenedor, que no trae GStreamer: <code>camara.py</code> se detiene y lo dice en <code>### alto</code>, con el arreglo. Es todo lo que se pudo probar de ese lector fuera de una Jetson."),
        cmd(PY("pc caja"), CAJA, "En tu Mac."),
        cmd("sed -n '/^### gst/,/^### config/p' entrada/correr-camara-cpu.txt | sed '$d' | sed 's/ ! /\\n  ! /g'", L("p3 gst"), "La cadena con la que se corrió una captura (MUESTRA): cada captura la guarda."),
        cmd("sed -n '/^### cuadros/,/^### tegrastats/p' entrada/correr-camara-vic.txt | head -6", L("p3 cuadros"), "Las primeras filas de <code>### cuadros</code> (MUESTRA)."),
        cmd(PY("p3 funciones"), L("p3 funciones"), "Tu <code>cuadros()</code> y tu <code>percentiles()</code>."),
        cmd(f"{V} capturas", L("p3 verificar")),
    ],
    verifica="<code>verificar.py capturas</code> en verde: las 5 capturas completas, del engine de la <code>decision.json</code> de la estación 2 y del mismo <code>preprocess.py</code>, y el video por la huella de su guion. Tus <code>cuadros()</code> y <code>percentiles()</code> los revisa <code>tiempos</code> en el paso 4.",
    ojo="Una cadena que no arranca casi siempre es un detalle de las caps (una coma, <code>memory:NVMM</code> donde no va, un formato que el siguiente no acepta). Pruébala con <code>gst-launch-1.0 … ! fakesink</code> antes de culpar a Python.",
    en_pagina={"conceptos": ["gstreamer", "nvmm-vic", "appsink-cola", "lectores"], "precalculos": ["caja"]}))

G.append(dict(n=4, id="tiempos", titulo="Los tiempos: FPS de punta a punta y en qué se va cada milisegundo",
    objetivo="camara.py con la cámara (cpu y vic), y tiempos(): FPS de punta a punta, cada parte, el cuello, la latencia estimada y la cola.",
    conceptos=["latencia-throughput", "cuello", "appsink-cola"],
    explica="<code>camara.py</code> mide cuatro partes de cada cuadro con <code>time.perf_counter()</code>: <b>espera</b> (lo que se bloquea leyendo el cuadro: esperar que llegue y copiarlo), <b>pre</b> (BGR → RGB y la receta, o solo normalizar en vic), <b>inf</b> (el engine: copiar a la GPU, correr, copiar de vuelta) y <b>pos</b> (softmax, voto y, si toca, dibujar o servir). <code>total = pre + inf + pos</code>: desde que Python tiene el cuadro hasta su veredicto. "
            "<b>FPS de punta a punta</b> = cuadros con veredicto ÷ segundos de reloj. La <b>latencia</b> no se mide de la foto al veredicto (lo que tarda el cuadro del sensor al <code>appsink</code> no lo ve Python): se estima como p99 del total más un periodo de la cámara, lo más que puede esperar un cuadro en la bandeja. "
            "El <b>cuello de botella</b> es la parte con más milisegundos. Y la <b>cola</b>: si la cadena no tira cuadros viejos y Python va más lento que la cámara, la espera baja a casi cero (siempre hay un cuadro esperando) y el retraso crece cada segundo. "
            "<code>tegrastats</code> corre al lado: la carga de la GPU (<code>GR3D_FREQ</code>), del VIC (<code>VIC_FREQ</code>), de cada núcleo y la RAM. Ctrl+C cierra bien (<code>cap.release()</code>): la cámara queda libre.",
    codigo=[archivo("jetson/camara.py", "python", "Viene en el kit: corre en la Jetson (Python 3.6).", base=KIT),
            {"lang": "python", "path": "pipeline/tiempos.py", "code": code("pipeline/tiempos.py"), "nota": "El archivo completo: lo de los pasos 2 y 3 y <code>tiempos()</code>. <code>todo()</code>, <code>markdown()</code> y <code>main()</code> vienen hechas."}],
    comandos=[
        jet("j4 camara-cpu", "ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente camara --pre cpu --orden Milk'",
            f"En la Jetson, con un cartón de leche frente a la cámara. {CASO['SEGUNDOS']} s más ≈ 10 s de cargar el engine; avisa cada ≈ 5 s. Lo que deberías ver al final: «✓ … cuadros en 60.0 s · … FPS de punta a punta · pre … · inf … · pos … ms (medias) → …/capturas/correr-camara-cpu.txt». La muestra dice {FPS_CPU} FPS (no es una medición)."),
        jet("j4 camara-vic", "ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente camara --pre vic --orden Milk'",
            f"En la Jetson. Lo mismo con el recorte en el VIC. La muestra dice {FPS_VIC} FPS."),
        cont("bash mac/contenedor.sh --dojo /tmp/dojo-prueba bash -c 'cd /root/dojo/camara && timeout -s INT 4 python3 /root/dojo/falsa/jetson_falsa.py /root/dojo/camara camara.py --fuente camara --pre cpu --orden Milk --segundos 60 --lector tubo --salida /tmp/int.txt | tail -2; echo \"rc $?\"; grep -E \"^(cuadros|interrumpido)\" /tmp/int.txt; echo \"gst-launch vivos: $(pgrep -c -x gst-launch-1.0)\"'",
             J("ctrl-c"), "Ctrl+C a los 4 s, en el contenedor (cámara de prueba en software y la Jetson falsa): la captura se cierra con <code>interrumpido si</code> y no queda ningún <code>gst-launch-1.0</code> vivo. No son números de la Jetson."),
        cmd(PY("pc presupuesto"), PRES, "En tu Mac."),
        cmd("for f in entrada/correr-camara-*.txt; do echo \"$f:\"; sed -n \"/^### resumen/,/^### fin/p\" \"$f\" | sed \"1d;\\$d\"; done", L("p4 resumen"), "El resumen de las dos de cámara (MUESTRAS)."),
        cmd("sed -n '/^### tegrastats/{n;p;}' entrada/correr-camara-vic.txt | cut -c1-200", L("p4 tegrastats"), "Una línea de <code>tegrastats</code> (MUESTRA, con la forma de la guía de L4T 32.7.1)."),
        cmd("python3 pipeline/tiempos.py", TIE),
        cmd("cat tiempos.md", MD4),
        cmd(PY("p4 cola"), COLA, "La variante con <code>! appsink</code> a secas: casi los mismos FPS, la espera en cero y el veredicto cada vez más tarde."),
        cmd(f"{V} tiempos", L("p4 verificar")),
    ],
    verifica="<code>verificar.py tiempos</code> en verde: tus funciones con datos de prueba, las cuatro corridas de muestra (FPS, cada parte, cuello, latencia) y la variante sin <code>drop</code> con su cola; y <code>tiempos.json</code> de lo que hay hoy en <code>entrada/</code>.",
    ojo=f"Con las muestras el cuello es la inferencia (≈ {INF_CPU} ms): <code>--pre vic</code> baja el pre de {PRE_CPU} a {PRE_VIC} ms y los FPS suben hasta donde la red deja. Si tus FPS salen muy abajo, mira el modo (<code>sudo nvpmodel -q</code>), la temperatura en <code>tegrastats</code> y que no haya otro proceso con la GPU.",
    en_pagina={"conceptos": ["latencia-throughput", "cuello"], "precalculos": ["presupuesto"]}))

G.append(dict(n=5, id="video", titulo="El video de la banda y el veredicto por producto",
    objetivo="hacer-video.py en tu Mac, el video en la Jetson con filesrc, y votar() y por_producto(): el veredicto de cada producto contra el guion.",
    conceptos=["decodificar", "softmax-umbral", "voto", "falso-ok"],
    explica="Sin la banda de la bodega no hay productos pasando, y la cámara no sabe qué pedía cada orden. <code>hacer-video.py</code> (con el venv de la estación 4 y <code>ffmpeg</code>) arma en tu Mac <code>banda.mp4</code>: 60 s a 1280 × 720 y 30 FPS, 40 productos tomados de las fotos de <b>prueba</b> (las que el modelo no vio), cada uno entra, se queda y sale en 1.5 s, y <code>guion.csv</code>: qué producto pasa en cada momento, qué pedía su orden y qué veredicto se espera (≈ 1 de cada 5 tiene la orden de otra clase: «no»). Con la misma semilla sale idéntico. "
            "En la Jetson, la cadena empieza con <code>filesrc ! qtdemux ! queue ! h264parse ! nvv4l2decoder</code> y sigue igual. Con <code>--cada-cuadro</code> lee todos los cuadros lo más rápido que puede (<code>appsink drop=false max-buffers=2</code>): sirve para comparar corridas cuadro por cuadro. Sin él, va al paso del video (<code>identity sync=true</code>), como una cámara. "
            "Por cuadro: <b>softmax</b> → la clase más probable y su probabilidad → <code>ok</code> (es la de la orden y p ≥ 0.6), <code>no</code> (otra clase y p ≥ 0.6) o <code>dudoso</code>. Luego el <b>voto</b> de los últimos 5 cuadros del mismo producto: ese es el veredicto de la banda. "
            "<code>por_producto()</code> toma, por producto, el último veredicto firme y lo compara con el guion: <b>falsos ok</b> (pasó lo que no era: el error caro), <b>falsos no</b> y sin veredicto. "
            "Una clase «nada en la banda» no existe: este clasificador siempre dice una de 13. Eso lo resolvería un detector o una clase de fondo (fuera de esta estación).",
    codigo=[{"lang": "python", "path": "pipeline/veredictos.py", "code": funciones("pipeline/veredictos.py", ["votar", "por_producto"]), "nota": "Las tuyas de este paso; el archivo completo, en el paso 6."}],
    comandos=[
        cmd(PY("pc cuadros-por-producto"), CPP, "En tu Mac."),
        cmd("~/dojo-a4/.venv/bin/python mac/hacer-video.py ~/dojo-a4 entrada/video", VID, "En tu Mac, con el venv de la estación 4 y <code>ffmpeg</code>. ≈ 10 s. Con las fotos de prueba de la estación 4 con la que se probó el kit."),
        cmd("ls -l entrada/video; head -6 entrada/video/guion.csv; echo …; grep -c \",no$\" entrada/video/guion.csv | sed \"s/$/ productos con otra orden/\"; cmp entrada/video/guion.csv mundo/muestras/laboratorio/guion.csv && echo \"el mismo guion que el de la muestra (determinista)\"", L("p5 guion")),
        cmd("ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,nb_frames -of default=nw=1 entrada/video/banda.mp4", L("p5 ffprobe"), "H.264 Main, 1280 × 720, 30 FPS: lo que el decodificador de la Jetson lee."),
        cmd("bash mac/llevar.sh --local /tmp/dojo-prueba", L("p5 llevar", sin="más labels.json"), "En tu Mac, sin Jetson: arma en <code>/tmp/dojo-prueba</code> la carpeta <code>~/dojo</code> que tendría la Jetson."),
        cont("bash mac/contenedor.sh --dojo /tmp/dojo-prueba sh -c 'cd /root/dojo/camara && python3 /root/dojo/falsa/jetson_falsa.py . camara.py --fuente video --pre cpu --cada-cuadro --lector tubo | tail -3 && sed -n \"/^### cuadros/,/^### tegrastats/p\" capturas/correr-video-cpu.txt | sed -n \"1,3p;46,50p\" && sed -n \"/^### resumen/,/^### fin/p\" capturas/correr-video-cpu.txt'",
             CONT5, f"<code>camara.py</code> de punta a punta sobre el video de verdad, en el contenedor: Python 3.6.9, GStreamer 1.14.5 <b>en software</b> (<code>avdec_h264</code> en lugar de <code>nvv4l2decoder</code>), el lector tubo y la <b>Jetson falsa</b> de la solución (no viene en el zip: un «engine» que adivina por el color). Prueba que el código corre y escribe su captura; sus {CONT_FPS} FPS son de la Mac y su exactitud es FALSA."),
        jet("m5 llevar", "bash mac/llevar.sh",
            "En tu Mac, con la Jetson. Segundos. Ahora viajan también <code>banda.mp4</code> y <code>guion.csv</code> (≈ 5 MB) a <code>~/dojo/camara/video/</code>.", donde="mac-jetson"),
        jet("j5 video-cpu", "ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente video --pre cpu --cada-cuadro'",
            "En la Jetson. ≈ 1 min y medio (1,800 cuadros a lo que dé la Jetson, más cargar el engine). Lo que deberías ver: «✓ 1800 cuadros en … s · … FPS de punta a punta … → …/capturas/correr-video-cpu.txt»."),
        cmd("grep -E '^[0-9]+,[0-9.]+,1,' entrada/correr-video-cpu.txt | cut -d, -f3,4,10- | head -20", L("p5 muestra"), "Los primeros cuadros del producto 1 (MUESTRA): producto, orden, top-1, p, veredicto del cuadro y del voto."),
        cmd(PY("p5 votar"), VOT, "Tu <code>votar()</code> y tu <code>por_producto()</code>, con la muestra y ventanas de 5, 3 y 1."),
    ],
    verifica="Tu <code>votar()</code> y <code>por_producto()</code> dan, con la muestra y el voto de 5, 38 de 40 bien y 0 falsos ok; lo revisa <code>verificar.py video</code> en el paso 6.",
    ojo="Las corridas del video van con <code>--cada-cuadro</code>: así cpu y vic ven los mismos 1,800 cuadros y se comparan uno a uno. Y el video se rehace igual en cualquier Mac: si tu guion no es el de la muestra, <code>verificar.py capturas</code> lo dice por la huella.",
    en_pagina={"conceptos": ["decodificar", "softmax-umbral", "voto", "falso-ok"], "precalculos": ["cuadros-por-producto"]}))

G.append(dict(n=6, id="cpu-vic", titulo="CPU contra VIC: el mismo video, dos preprocesados",
    objetivo="El video con --pre vic; veredictos.py completo y acuerdo(): ¿el recorte en hardware cambia la respuesta?",
    conceptos=["skew-recorte", "bgr-rgb", "nvmm-vic"],
    explica="En <code>--pre cpu</code> la red recibe exactamente la receta de la estación 4 (Pillow: lado corto a 256, bilineal, centro de 224). En <code>--pre vic</code>, el VIC recorta la misma caja y achica con su propia interpolación: casi lo mismo, no idéntico. Ese «casi» es <b>skew</b>, y se mide: "
            "<code>acuerdo()</code> compara las dos corridas del video cuadro por cuadro (¿la misma clase?), y <code>veredictos.py</code> dice si cambió el veredicto de algún producto. Si el acuerdo es alto y los productos salen igual, el VIC se gana su lugar por velocidad. "
            "Y el otro skew, el que no avisa: el orden de los canales. OpenCV da <b>BGR</b>; la red espera <b>RGB</b>. <code>camara.py</code> voltea con <code>cuadro[:, :, ::-1]</code> en los dos caminos; la variante <code>correr-video-cpu-bgr</code> muestra qué pasa sin eso.",
    codigo=[{"lang": "python", "path": "pipeline/veredictos.py", "code": code("pipeline/veredictos.py"), "nota": "El archivo completo: lo del paso 5 y <code>acuerdo()</code>. <code>leer_guion()</code>, <code>todo()</code>, <code>markdown()</code> y <code>main()</code> vienen hechas."}],
    comandos=[
        jet("j6 video-vic", "ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente video --pre vic --cada-cuadro'",
            "En la Jetson. ≈ 1 min. Lo mismo, con el recorte en el VIC: «→ …/capturas/correr-video-vic.txt»."),
        cmd("python3 pipeline/veredictos.py", VER),
        cmd("cat veredictos.md", L("p6 md")),
        cmd(PY("p6 acuerdo"), L("p6 acuerdo"), "Tu <code>acuerdo()</code>, y el primer cuadro en que no coinciden."),
        cmd("python3 -c \"\nimport sys; sys.path[:0] = ['.', 'pipeline']\nfrom tiempos import cuadros, secciones\nfrom veredictos import leer_guion, por_producto\nfrom mundo.comun import VARIANTES, VIDEO, leer_texto\n_, g = leer_guion(VIDEO / 'guion.csv')\nr = por_producto(cuadros(secciones(leer_texto(VARIANTES / 'correr-video-cpu-bgr.txt'))['cuadros']), g, 5)\nprint('BGR sin voltear:', r['bien'], 'de 40 bien · falsos ok', r['falsos_ok'], '· exactitud por cuadro', r['exactitud_cuadros'])\n\"",
            BGR, "La variante sin voltear los canales (MUESTRA)."),
        cmd(f"{V} video", L("p6 verificar")),
    ],
    verifica="<code>verificar.py video</code> en verde: tus funciones con datos de prueba, cpu y vic con 0 falsos ok, el acuerdo cuadro por cuadro, la ventana de <code>caso.env</code> y <code>veredictos.json</code> de hoy.",
    ojo=f"Con la muestra, cpu y vic coinciden en el {ACUERDO} de los cuadros y en todos los productos; sin voltear los canales, {BGR_BIEN} de 40 y un falso ok ({BGR_FOK}). Nada de eso truena: solo se ve midiendo.",
    en_pagina={"conceptos": ["skew-recorte", "bgr-rgb"]}))

G.append(dict(n=7, id="ver", titulo="Verla desde la Mac: cuadros sueltos, MJPEG y RTP",
    objetivo="Ver lo que ve la Jetson sin pantalla, de tres formas, y saber cuánto cuesta cada una.",
    conceptos=["mjpeg-rtp", "argus"],
    explica="La Jetson no tiene escritorio (estación 1), así que lo que ve la cámara se mira desde la Mac. Tres formas, de la más barata a la más viva: "
            "<b>1. Cuadros sueltos</b>: <code>camara.py --guardar-cada 5</code> guarda cada 5 s un JPEG chico con el veredicto dibujado en <code>~/dojo/camara/cuadros/</code>; los traes con <code>scp</code> (o <code>traer.sh</code>). Casi no cuesta nada; no es en vivo. "
            f"<b>2. MJPEG por HTTP</b>: <code>camara.py --ver 8080</code> sirve en <code>http://&lt;IP de la Jetson&gt;:8080/</code> una página que el navegador de tu Mac muestra como video: {CASO['VER_FPS']} JPEG por segundo de 640 × 360 con el veredicto, desde un hilo con el <code>http.server</code> de Python 3.6 (≈ {MJPEG} Mbit/s). Cuesta un JPEG con Pillow cada medio segundo: sale en la parte <code>pos</code> de los tiempos. Solo en tu red local y sin contraseña: no lo abras a internet. "
            "<b>3. RTP con H.264</b>: <code>stream.sh &lt;IP de tu Mac&gt;</code> manda la cámara completa, a 30 FPS, comprimida por el encoder de hardware (<code>nvv4l2h264enc</code>) en paquetes UDP; en la Mac, <code>ffplay</code> la abre con <code>mundo/camara.sdp</code> (<code>mac/ver-stream.sh</code>). Sin Python ni veredicto: sirve para enfocar y acomodar la cámara. Usa la cámara: no corras <code>camara.py</code> al mismo tiempo. "
            "Y para repetir una corrida con la banda de verdad: <code>grabar.sh 10</code> graba 10 s a MP4 con <code>-e</code> (sin él, el MP4 queda sin índice y no abre), y <code>camara.py --fuente video --video ~/dojo/camara/video/grabado.mp4</code> lo lee (sin guion: solo tiempos).",
    codigo=[archivo("jetson/stream.sh", "bash", "Viene en el kit: corre en la Jetson.", base=KIT),
            archivo("mac/ver-stream.sh", "bash", "Viene en el kit: corre en tu Mac.", base=KIT)],
    comandos=[
        cmd(PY("pc ancho-de-banda"), BW, "En tu Mac."),
        jet("j7 ver", "ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente camara --pre vic --orden Milk --segundos 60 --ver 8080 --guardar-cada 5 --salida /tmp/ver.txt'",
            "En la Jetson; mientras corre, abre en el navegador de tu Mac <code>http://jetson-dojo.local:8080/</code> (o la IP que da <code>ssh jetson-dojo hostname -I</code>). 60 s. <code>--salida /tmp/ver.txt</code>: no pisa tu captura del paso 4. Lo que deberías ver: el video a saltos con el veredicto arriba, y al final «✓ … cuadros …». Pega también lo que veías (¿el veredicto tenía sentido?)."),
        jet("m7 cuadros", "mkdir -p entrada/cuadros && scp 'jetson-dojo:dojo/camara/cuadros/*.jpg' entrada/cuadros/ && ls entrada/cuadros && open entrada/cuadros",
            "En tu Mac. Segundos. Los JPEG de <code>--guardar-cada</code>.", donde="mac-jetson"),
        jet("j7 stream", "bash mac/ver-stream.sh\n# en otra terminal de la Mac, con la línea que imprime:\nssh -t jetson-dojo 'bash ~/dojo/camara/stream.sh <IP de tu Mac>'",
            "En tu Mac y en la Jetson. Primero <code>ver-stream.sh</code> (espera el video), luego <code>stream.sh</code> con la IP que imprimió. Ctrl+C en la Jetson para parar. Lo que deberías ver: una ventana de <code>ffplay</code> con la cámara a 30 FPS, con un retraso de una fracción de segundo. Si no llega nada: el firewall de la Mac (Ajustes → Red → Firewall) o la IP.", donde="mac-jetson"),
        jet("j7 grabar", "ssh -t jetson-dojo 'bash ~/dojo/camara/grabar.sh 10'",
            "En la Jetson. 10 s. Lo que deberías ver: «· grabando 10 s (300 cuadros de 1280x720) en …/video/grabado.mp4» y el archivo al final."),
        cont("bash mac/contenedor.sh --dojo /tmp/dojo-prueba bash -c \"cd /root/dojo/camara && (python3 /root/dojo/falsa/jetson_falsa.py . camara.py --fuente camara --pre vic --orden Milk --segundos 6 --lector tubo --ver 8080 --guardar-cada 2 > /tmp/ver.txt 2>&1 &); sleep 3; python3 -c \\\"\nimport urllib.request\nr = urllib.request.urlopen('http://127.0.0.1:8080/', timeout=5)\nprint('HTTP', r.status, '·', r.headers['Content-Type'])\nd = b''\nwhile d.count(b'--cuadro') < 4:\n    trozo = r.read(4096)\n    if not trozo:\n        break\n    d += trozo\nprint('cuadros JPEG leídos:', d.count(b'--cuadro') - 1)\n\\\"; sleep 5; tail -2 /tmp/ver.txt; ls cuadros/\"",
             L("p7 ver"), "En el contenedor: <code>--ver 8080</code> con una cámara de prueba en software y la Jetson falsa, y un cliente que lee el stream como lo haría el navegador. Prueba que el servidor de Python 3.6 contesta <code>multipart/x-mixed-replace</code> y manda JPEG; no son números de la Jetson."),
        cmd("cat mundo/camara.sdp", L("p7 sdp"), "La descripción del stream para <code>ffplay</code>: <code>ver-stream.sh</code> pone tu IP y el puerto."),
    ],
    verifica="No tiene check propio: lo ves con tus ojos (la foto, el MJPEG, el RTP). <code>verificar.py scripts</code> sigue en verde.",
    ojo="La cámara es de un proceso a la vez: el stream RTP y <code>camara.py</code> no pueden correr juntos. Si uno se queda con la cámara («Failed to create CaptureSession»), ciérralo con Ctrl+C y, si hace falta, <code>sudo systemctl restart nvargus-daemon</code>.",
    en_pagina={"conceptos": ["mjpeg-rtp"], "precalculos": ["ancho-de-banda"]}))

G.append(dict(n=8, id="presupuesto", titulo="El presupuesto y lo que se lleva la estación 4",
    objetivo="fila() y decidir(): cada corrida de la cámara contra la meta, la elegida, y decision.json con tus capturas.",
    conceptos=["latencia-throughput", "falso-ok", "huella"],
    explica="Una <b>fila</b> por corrida de la cámara: ¿es válida? (el engine de la estación 2 por su huella, sin cola, con su corrida de video del mismo preprocesado), FPS de punta a punta, p50 y p99 del total, la latencia estimada, el cuello, los falsos ok y los productos bien del video, y la RAM pico. "
            f"<code>decidir()</code> elige, entre las que cumplen la meta (≥ {CASO['FPS_META']} FPS, latencia ≤ {CASO['LAT_META_MS']} ms, {CASO['FALSOS_OK_MAX']} falsos ok), la de más FPS. "
            "Si alguna cumple, <code>presupuesto.py</code> escribe <code>decision.json</code> (<code>borde/camara v1</code>): la cadena, la captura, el voto, los ms de cada parte, la RAM y las huellas. Es lo que lee la estación 4 para meter la cámara, la red y lo demás en 4 GB. "
            "Con tus capturas: <code>traer.sh</code> las copia a <code>entrada/</code> (las de muestra se van a <code>entrada/anteriores/</code>) y se rehace en orden: <code>tiempos.py</code>, <code>veredictos.py</code>, <code>presupuesto.py</code>.",
    codigo=[{"lang": "python", "path": "pipeline/presupuesto.py", "code": code("pipeline/presupuesto.py"), "nota": "<code>fila()</code> y <code>decidir()</code> son tuyas; <code>todo()</code>, <code>markdown()</code> y <code>main()</code> vienen hechas."}],
    comandos=[
        cmd("python3 pipeline/presupuesto.py", P8),
        cmd("cat presupuesto.md", L("p8 md")),
        cmd(PY("p8 variantes"), L("p8 variantes"), "El mismo presupuesto con una variante en lugar de una captura: sin <code>drop</code>, en BGR y con la decisión de otro engine."),
        cmd("cat decision.json", L("p8 decision"), "Con las MUESTRAS."),
        cmd("shasum -a 256 tiempos.json veredictos.json presupuesto.json entrada/estacion2/decision.json | cut -c1-16,65-; python3 -c \"import json; print(json.dumps(json.load(open('presupuesto.json'))['huellas'], indent=1))\" | cut -c1-50", L("p8 huellas"), "Las mismas huellas en los archivos y en <code>presupuesto.json</code>."),
        jet("m8 traer", "bash mac/traer.sh", "En tu Mac. Segundos. Lo que deberías ver: una línea por captura con «completa» (las 5) y «✓ en entrada/».", donde="mac-jetson"),
        jet("m8 verificar", "python3 pipeline/tiempos.py && python3 pipeline/veredictos.py && python3 pipeline/presupuesto.py\npython3 verificar.py",
            "En tu Mac, con tus capturas: los 8 checks, y <code>listo</code> sin «MUESTRAS».", donde="mac-jetson"),
        cmd(f"{V}", L("final verificar"), "Con las MUESTRAS en entrada/: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py presupuesto listo</code> en verde: con las muestras gana <code>camara-vic</code>; sin <code>drop</code>, <code>camara-cpu</code> sale por la cola; en BGR, por falsos ok; con otro engine, ninguna; y <code>decision.json</code> sale del presupuesto de hoy.",
    ojo="Si con tus capturas ninguna corrida cumple, el presupuesto lo dice y no escribe <code>decision.json</code>: revisa el modo, el escritorio y el cuello antes de bajar la meta. Bajar la ventana del voto para ganar tiempo cuesta falsos ok (es una de las fallas).",
    en_pagina={}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas, el video y su guion, <code>caso.env</code> y los scripts de la Jetson y de la Mac no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu Jetson o de una muestra, y dicho cuál: una muestra no es tu Jetson.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: Python, las muestras y caso.env con un modo que la IMX219 sí tiene.", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts sanos: los de la Jetson en Python 3.6, motor.py y preprocess.py con su huella, y las guardas de la cadena, del BGR y de la cámara.", "check": "scripts"},
        {"n": 3, "objetivo": "La cámara sola: secciones y lo que dice probar-camara.txt (video, nvargus, modos, foto, FPS, cv2), también con la cámara tomada por otro proceso.", "check": "camara", "pista": "¿En qué sección dice el journal de nvargus?"},
        {"n": 4, "objetivo": "Las 5 capturas completas, del engine de la estación 2 y con el guion del video por huella.", "check": "capturas"},
        {"n": 5, "objetivo": "Los tiempos: filas, percentiles, FPS de punta a punta, cada parte, el cuello, la latencia estimada y la cola.", "check": "tiempos", "pista": "Si siempre hay un cuadro esperando, ¿cuánto tarda leerlo?"},
        {"n": 6, "objetivo": "Los veredictos: el voto, cada producto contra el guion, falsos ok y falsos no, y el acuerdo cpu contra vic.", "check": "video", "pista": "¿Qué pasa con la ventana cuando cambia el producto?"},
        {"n": 7, "objetivo": "El presupuesto: una fila por corrida de la cámara contra la meta, también con las variantes sin drop, en BGR y de otro engine.", "check": "presupuesto", "pista": "¿Qué corrida del video le toca a cada corrida de la cámara?"},
        {"n": 8, "objetivo": "decision.json del presupuesto de hoy, dentro de la meta.", "check": "listo"},
    ],
}

# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, arreglo):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(confirma_code, F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check, seccion="sintoma"):
    return "«" + num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} {seccion}")) + "»"


e["fallas"] = [
    falla("bgr", "bgr-rgb", "scripts",
          f"En la Jetson nada truena y los FPS suben un poco. <code>verificar.py scripts</code> dice: {sint('bgr', 'scripts')}",
          ["la red de la estación 2 cambió", "camara.py ya no le da a la red los colores en el orden con que se entrenó", "el video de la banda es otro"],
          "grep -n 'rgb = cuadro' jetson/camara.py\ngrep -n 'format=BGR' jetson/gst.py | head -2\nsed -n '/^### resumen/,/^### fin/p' mundo/muestras/variantes/correr-video-cpu-bgr.txt | grep veredictos\npython3 -c \"\nimport sys; sys.path[:0] = ['.', 'pipeline']\nfrom tiempos import cuadros, secciones\nfrom veredictos import leer_guion, por_producto\nfrom mundo.comun import LABORATORIO, VARIANTES, VIDEO, leer_texto\n_, g = leer_guion(VIDEO / 'guion.csv')\nfor n, p in (('laboratorio', LABORATORIO / 'correr-video-cpu.txt'), ('sin voltear', VARIANTES / 'correr-video-cpu-bgr.txt')):\n    r = por_producto(cuadros(secciones(leer_texto(p))['cuadros']), g, 5)\n    print(n + ':', r['bien'], 'de 40 bien · falsos ok', r['falsos_ok'])\n\"",
          "Volver a <code>rgb = cuadro[:, :, ::-1]</code> en <code>jetson/camara.py</code>, probarlo en el contenedor (<code>bash mac/contenedor.sh python3 -c \"compile(open('/jetson/camara.py', encoding='utf-8').read(), 'camara.py', 'exec')\"</code>) y llevarlo con <code>bash mac/llevar.sh</code>. La cadena entrega BGR porque es lo que pide el <code>appsink</code> de OpenCV; la red se entrenó con RGB. Voltear cuesta poco (una vista de numpy y la copia de un cuadro) y, sin él, nada avisa: solo la exactitud."),
    falla("sin-drop", "appsink-cola", "tiempos",
          f"La corrida nueva de la cámara da casi los mismos FPS. <code>verificar.py tiempos</code> dice: {sint('sin-drop', 'tiempos')}. Después de rehacer <code>tiempos.py</code>, <code>veredictos.py</code> y <code>presupuesto.py</code>: {sint('sin-drop', 'tiempos', 'sintoma2')}",
          ["la Jetson se calentó y va más lenta", "la cadena de esa corrida no tira los cuadros viejos", "la cámara cambió de modo"],
          "ls entrada/anteriores/\nfor f in entrada/anteriores/correr-camara-cpu-*.txt entrada/correr-camara-cpu.txt; do echo \"$f:\"; sed -n \"/^### gst/{n;p;}\" \"$f\" | grep -o \"appsink.*\"; grep -E \"^(cuadros|fps_punta|espera_ms_media)\" \"$f\" | tr \"\\n\" \" \"; echo; done\npython3 -c \"import json; print(json.load(open('tiempos.json'))['corridas']['camara-cpu']['cola'])\"\npython3 jetson/gst.py --imprimir camara cpu | grep -o \"appsink.*\"",
          f"Correr otra vez con la cadena del kit (<code>gst.py</code>: <code>appsink drop=true max-buffers=1 sync=false</code>); con las muestras, la captura de <code>entrada/anteriores/</code> de vuelta a <code>entrada/correr-camara-cpu.txt</code>, y rehacer <code>tiempos.py</code>, <code>veredictos.py</code> y <code>presupuesto.py</code>. Con <code>! appsink</code> a secas (GStreamer 1.14: <code>drop=false</code>, <code>max-buffers=0</code>) los cuadros se apilan: Python siempre tiene uno esperando (espera ≈ 0), procesa el más viejo y, con la muestra, el veredicto llega {COLA_RET} s tarde al final del minuto, con la RAM subiendo."),
    falla("argus", "argus", "camara",
          f"<code>verificar.py camara</code> dice: {sint('argus', 'camara')}",
          ["el cable de la cámara se soltó", "otro proceso tiene la cámara, o nvargus-daemon se quedó con ella", "la cámara necesita su archivo del ISP"],
          "grep -n \"Failed to create CaptureSession\\|already in use\\|^foto\\|^activo\" entrada/probar-camara.txt | cut -c1-150",
          "En la Jetson: <code>ps aux | grep -E 'gst-launch|camara.py'</code>, cerrar con Ctrl+C lo que tenga la cámara (aquí, el <code>stream.sh</code> que quedó abierto), y si sigue, <code>sudo systemctl restart nvargus-daemon</code> (de los foros de NVIDIA; a veces dos veces, o reiniciar la Nano); luego <code>probar-camara.sh</code> otra vez. Con las muestras: la captura de <code>entrada/anteriores/</code> de vuelta a <code>entrada/probar-camara.txt</code>. El daemon da la cámara a un proceso a la vez; «activo» no quiere decir «libre»."),
    falla("modo-sensor", "modo-sensor", "mundo",
          f"Nadie ha corrido nada. <code>verificar.py mundo</code> dice: {sint('modo-sensor', 'mundo')}",
          ["la cámara es otra y tiene otros modos", "caso.env pide algo que el sensor no da", "mundo/imx219.json está incompleto"],
          "grep -nE \"^CAP_(ANCHO|ALTO|FPS)=\" caso.env\ngrep \"GST_ARGUS: [0-9]* x\" entrada/probar-camara.txt | sort -u | cut -c1-60\npython3 -c \"print('un cuadro 3264×2464 en BGR:', round(3264 * 2464 * 3 / 1e6, 1), 'MB; 1280×720:', round(1280 * 720 * 3 / 1e6, 2), 'MB')\"",
          "<code>CAP_ANCHO=1280</code> y <code>CAP_ALTO=720</code> otra vez. La IMX219 da 3264 × 2464 solo a 21 FPS; a 30 FPS, como mucho 1920 × 1080. Y la red ve 224 × 224: un cuadro de 24 MB solo le da trabajo a la CPU y al VIC."),
    falla("ventana", "voto", "video",
          f"<code>verificar.py video</code> dice: {sint('ventana', 'video')}. Después de rehacer <code>tiempos.py</code>, <code>veredictos.py</code> y <code>presupuesto.py</code>: {sint('ventana', 'video', 'sintoma2')}",
          ["el modelo se equivoca más con el video", "el voto ya no junta varios cuadros", "el umbral cambió"],
          "grep -n \"^VOTO_VENTANA\" caso.env\nsed -n \"/^| Corrida/,/^$/p\" veredictos.md\npython3 -c \"\nimport json; v = json.load(open('veredictos.json'))\nfor p in v['corridas']['video-cpu']['productos']:\n    if p['esperado'] == 'no' and p['salida'] == 'ok': print(p)\n\"",
          f"<code>VOTO_VENTANA=5</code> otra vez, y rehacer <code>veredictos.py</code> y <code>presupuesto.py</code>. Con 1, el primer cuadro con p ≥ 0.6 decide: un producto que entra a medias o un reflejo pasa como «ok» (con la muestra, falsos ok {V1_FOK}). El voto de 5 tarda menos de un tercio de segundo y hay ≈ 30 cuadros por producto."),
    falla("otro-engine", "huella", "capturas",
          f"Las capturas son de ayer y nada cambió en la Jetson. <code>verificar.py capturas</code> dice: {sint('otro-engine', 'capturas')}",
          ["las capturas se corrieron con otro engine", "la estación 2 eligió otra precisión", "el engine de la Jetson se corrompió"],
          "python3 -c \"import json; print('estación 2:', json.load(open('entrada/estacion2/decision.json'))['engine_sha256'][:16])\"\nfor f in entrada/correr-*.txt; do echo \"$f: $(sed -n \"/^### engine/,/^### gst/p\" \"$f\" | sed -n \"s/^sha256 //p\" | cut -c1-16)\"; done",
          "O las capturas se corren otra vez con el engine nuevo (<code>bash mac/llevar.sh</code> y las cuatro corridas de <code>camara.py</code>), o la <code>decision.json</code> vuelve a ser la de esas capturas (con las muestras: <code>cp mundo/muestras/laboratorio/estacion2/decision.json entrada/estacion2/</code>), y rehacer <code>presupuesto.py</code>. Un engine se reconoce por su huella, no por su nombre: dos <code>resnet50-fp16.engine</code> de días distintos no son el mismo."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "La cámara probada sola en tu Jetson: /dev/video0, nvargus-daemon, los modos del sensor, una foto y sus FPS.",
    "La cadena de GStreamer de la cámara a Python, con el appsink que tira los cuadros viejos, en dos versiones: el preprocesado en la CPU y el recorte en el VIC.",
    "Cuatro corridas con el engine de la estación 2: la cámara y el video de la banda, cpu y vic, con lo que tarda cada parte de cada cuadro.",
    "Los veredictos por producto contra el guion del video, con el voto de 5 cuadros y 0 falsos ok, y cuánto cambia el VIC la respuesta.",
    "Tres formas de ver lo que ve la Jetson desde tu Mac, y decision.json: la cadena que se lleva la estación 4.",
]

e["repaso"] = {
    "memo": "<b>La cámara manda; Python toma el cuadro más nuevo.</b> GStreamer mueve los cuadros de <code>nvarguscamerasrc</code> (Argus y el ISP) por <code>nvvidconv</code> (el VIC, en memoria NVMM) a un <code>appsink drop=true max-buffers=1 sync=false</code>: sin eso, los cuadros se apilan y el veredicto llega tarde aunque los FPS se vean bien. "
            f"Se mide por cuadro (espera, pre, inf, pos): el cuello es la red (≈ {INF_CPU} ms en FP16, con la muestra), así que recortar en el VIC sube los FPS (muestra: {FPS_CPU} → {FPS_VIC}) solo hasta donde la red deja. "
            "La latencia se estima (p99 del total + un periodo). OpenCV da BGR; la red quiere RGB. Se decide por producto con un voto de 5 cuadros, contra un video con guion, y el error que no se acepta es el falso ok.",
    "trampa": "Lo que parece cierto y no lo es: que los FPS de la cámara son los de punta a punta, que un appsink de tutorial sirve, que más resolución es mejor, que recortar en hardware da exactamente lo mismo que la receta, que un cuadro basta para decidir, que si nada truena los colores están bien, y que pip install opencv-python arregla un cv2 sin GStreamer.",
    "entrevista": [
        {"q": "Tu pipeline de visión en el borde va a 18 FPS, pero el veredicto llega cada vez más tarde. ¿Qué pasa?", "a": "Se está formando una cola: la cámara da 30 FPS, el programa procesa 18 y el sink guarda todo lo que no se ha leído, así que cada veredicto es de un cuadro más viejo. Se arregla tirando cuadros viejos (en GStreamer, appsink drop=true max-buffers=1, o una queue leaky): menos throughput aparente, latencia acotada."},
        {"q": "¿Cómo mides la latencia de punta a punta de una cámara en una Jetson?", "a": "Por partes, con un reloj monotónico: lo que espera el programa al leer, el preprocesado, la inferencia y el posproceso, con su p99. Lo que tarda el cuadro del sensor al sink no lo ve Python: o lo estimas (un periodo de cuadro como cota con un buffer de 1), o lo mides con una referencia externa (un reloj en pantalla filmado). No con la posición del video."},
        {"q": "Mover el resize al hardware de video subió los FPS de 19 a 28. ¿Lo dejas?", "a": "Solo después de medir que no cambió el modelo: otra interpolación es training-serving skew. Comparo las dos rutas sobre el mismo video cuadro por cuadro (acuerdo del top-1) y producto por producto (falsos ok), y reviso que la caja del recorte sea la misma que la receta."},
        {"q": "¿Por qué decidir con un voto de varios cuadros y no con cada cuadro?", "a": "Un cuadro suelto miente: el producto entra a medias, un reflejo, una mano. Con 30 cuadros por producto, un voto de 5 cuesta una fracción de segundo y quita casi todos esos errores. Se mide contra un guion: falsos ok, falsos no y tiempo hasta un veredicto firme."},
        {"q": "La exactitud en la Jetson es mucho peor que en tu laptop y no hay ningún error. ¿Qué revisas primero?", "a": "El orden de los canales (OpenCV da BGR y la red se entrenó con RGB), luego la receta del preprocesado (mismo archivo por huella, mismo recorte, misma normalización) y que el engine sea el de la evaluación. Después, la cámara: exposición, color (el perfil del ISP en lentes gran angular) y orientación."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/borde-camara/CLAUDE.md",
    "guiado": "content/estaciones/borde-camara/prompts/guiado.md",
    "solo": "content/estaciones/borde-camara/prompts/solo.md",
    "romper_ayuda": "content/estaciones/borde-camara/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/borde-camara/prompts/romper-solo.md",
}

(APP / "content/estaciones/borde-camara.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
pendientes = [x for g in G for x in g["comandos"] if x["donde"] in ("jetson", "mac-jetson") and x["salida"] is None]
print("ok", len(json.dumps(e, ensure_ascii=False)), "· salidas pendientes de la Jetson:", len(pendientes), "·", ", ".join(SECCIONES_JETSON))
