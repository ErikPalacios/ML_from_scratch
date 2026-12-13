"""Arma content/estaciones/borde-contenedor.json con las salidas reales de probar.sh, probar-fallas.sh y probar-jetson.sh.

    bash probar.sh /ruta/b5 && bash probar-fallas.sh /ruta/b5     # deja /ruta/b5.log y /ruta/b5-fallas.log (sin Docker)
    bash probar-jetson.sh /ruta/b5-pj ~/dojo-a4                   # deja /ruta/b5-pj.log (Docker en la Mac, ≈ 5 min)
    python3 contenido.py /ruta/b5 /ruta/b5-pj                     # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale de los
archivos de esta solución (o del kit, si es del kit) y las cifras del texto se leen de los logs (o de las capturas del kit) con
num(). Tres clases de salida, y la página dice cuál es cuál:

- REAL de la Mac («donde: mac»): lo que Docker hizo de verdad en la Mac donde se escribió el kit (2026-12-13, Mac con chip M4,
  macOS 26.7.3, Docker Desktop 29.2.0, buildx v0.31.1). Ahí la imagen se llamó dojo-b5-banda (DOJO_IMAGEN) para no chocar con
  otras; la de la persona se llama dojo/banda. Lo que corrió en el Docker 20.10.21 que mac/viejo.sh levanta dentro de la Mac va
  con «donde: contenedor» y lo dice: es REAL, pero no es la Jetson.
- MUESTRA de la Jetson: las capturas de entrada/ que el kit trae de la Jetson (preparar, mandar, jalar, los arranques y el
  sobrecosto). Sus números son del laboratorio, no de ninguna Jetson, y el texto lo dice. Lo que la Jetson falsa de esta solución
  (falsa/) hizo en la Mac va con «donde: contenedor» y «no es medición».
- Lo de la Jetson del dueño («donde: jetson» o «mac-jetson»): sale de corridas/jetson.log o queda null («Salida pendiente») hasta
  que el dueño corra la hoja de la fase B5. Nunca se inventa.

Nota sobre las rutas: los logs de prueba traen la carpeta temporal donde corrieron las pruebas (bajo /private/tmp/…, o
/var/folders/… de mktemp) y la Mac de prueba. limpia() las cambia por lo que vería la persona, sin tocar nada más de la salida:
la carpeta de probar-jetson.sh → ~/dojo-b5 (su kit → «.», su ~/dojo de prueba → /tmp/dojo-prueba), el modelo de la estación 4 →
~/dojo-a4, la carpeta de mktemp → $T, la carpeta de probar.sh → «.», el home → ~ y el usuario → tu-usuario. El nombre de la Mac
ya viene como «tu-mac» en las capturas del kit (hacer_muestras.py). Al final se revisa que no quede ninguna de esas rutas.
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
KIT = SOL.parent / "borde-contenedor"
APP = SOL.parent.parent
RUTA = str(CARPETA)
USUARIO = getpass.getuser()


def limpia(t: str) -> str:
    """Las rutas de las pruebas y el usuario de la máquina de prueba, como los vería la persona (ver el docstring)."""
    t = t.replace(PJ + "/kit/", "./").replace(PJ + "/kit", ".").replace(PJ + "/dojo", "/tmp/dojo-prueba").replace(PJ + "/falsa", "/tmp/falsa")
    t = t.replace(PJ, "~/dojo-b5")
    t = re.sub(r"/private/tmp/claude-\d+/s/\d+/scratchpad/a4", "~/dojo-a4", t)
    t = re.sub(r"/var/folders/[\w/]+?/T/tmp\.\w+", "$T", t)
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    return re.sub(r"\b" + re.escape(USUARIO) + r"\b", "tu-usuario", t)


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
    m = re.search(r'^paso "' + re.escape(nombre) + r"\" sh -c '([^']*)'", fuente, re.M)
    if m:
        return m.group(1)
    m = re.search(r'^paso "' + re.escape(nombre) + r'" sh -c "((?:[^"\\]|\\.)*)"', fuente, re.M)
    if not m:
        sys.exit(f"no está «{nombre}» (sh -c) en el script")
    return re.sub(r'\\([\\$"`])', r"\1", m.group(1))       # entre comillas dobles: \" \$ \\ como los lee bash


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def cont(code_, salida, nota):
    """Lo que corrió en un contenedor de la Mac (el Docker 20.10 de viejo.sh o la Jetson falsa): nunca es la Jetson."""
    return cmd(code_, salida, nota, donde="contenedor")


# La corrida en la Jetson del dueño: corridas/jetson.log, con una sección «### nombre» por comando (las de abajo; la lista y
# su comando exacto están en la hoja de la fase B5). Mientras no exista, o falte una sección, ese comando queda con salida
# null («Salida pendiente» en la página). Nunca se inventa.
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


def funciones(rel: str, nombres: list, base: Path = SOL) -> str:
    """Solo esas funciones del archivo, en su orden."""
    src = code(rel, base)
    arbol = ast.parse(src)
    partes = [ast.get_source_segment(src, n) for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name in nombres]
    assert len(partes) == len(nombres), (rel, nombres)
    return "\n\n\n".join(partes)


def num(patron: str, texto: str, grupo: int = 1) -> str:
    m = re.search(patron, texto, re.S | re.M)
    if not m:
        sys.exit(f"no encuentro «{patron}» en:\n{texto[:500]}")
    return m.group(grupo)


def kit_txt(rel: str) -> str:
    return (KIT / rel).read_text()


def mil(x) -> str:
    return f"{float(str(x).replace(',', '')):,.0f}"


V = "python3 verificar.py"
CASO = {k: v.split("#")[0].strip() for k, v in (l.split("=", 1) for l in (KIT / "caso.env").read_text().splitlines() if l and not l.startswith("#") and "=" in l)}
assert CASO["PLATAFORMA"] == "linux/arm64" and CASO["REGISTRO_PUERTO"] == "5005" and CASO["MARGEN_MB"] == "300" and CASO["MEMORIA_PASO_MB"] == "64", CASO
assert CASO["ARRANQUE_REUSO_MAX_S"] == "30" and CASO["SOBRECOSTO_FPS_MAX_PCT"] == "5" and CASO["MEMORIA_PRUEBA_MB"] == "1536" and CASO["RED_MB_S"] == "10", CASO
assert CASO["WORKSPACE_MIB"] == "1024" and CASO["RESERVA_CONSTRUIR_MIB"] == "1300" and CASO["DOCKER_VIEJO"] == "docker:20.10.21-dind", CASO
DIGEST = CASO["BASE_DIGEST"]
DIG12 = DIGEST[7:19]

# ---------------------------------------------------------------- las cifras REALES de la Mac (probar-jetson.sh)
MACV = J("mac versiones")
MACOS = num(r"macOS ([\d.]+)", MACV)
DOCKER_MAC = num(r"docker ([\d.]+) /", MACV)
BUILDX = num(r"buildx (v[\d.]+)", MACV)
EQUIPO = f"una Mac con chip M4 (macOS {MACOS}, Docker Desktop {DOCKER_MAC}, buildx {BUILDX}), el 2026-12-13"
S_SIN_CACHE = num(r"código 0 · ([\d.]+) s", J("construir sin cache"))
S_APT = num(r"#6 \[2/7\] RUN apt-get.*?\n#6 DONE ([\d.]+)s", J("construir sin cache"))
S_PIP = num(r"#7 \[3/7\] RUN python3 -m pip.*?\n#7 DONE ([\d.]+)s", J("construir sin cache"))
S_CACHE = num(r"código 0 · ([\d.]+) s", J("construir"))
S_ACT = num(r"código 0 · ([\d.]+) s", J("actualizacion construir"))
H2 = num(r"dojo-b5-banda:(\w{12}) \(arm64\)", J("actualizacion construir"))
IMJ = L("p3 imagen.json")
IMG_MB, CAPAS, BASE_MB, CAPAS_BASE = num(r"(\d+) MB en (\d+) capas", IMJ), num(r"MB en (\d+) capas", IMJ), num(r"r32\.7\.1 (\d+) MB en", IMJ), num(r"(\d+) MB en (\d+) capas$", IMJ.splitlines()[0], 2)
PROPIOS_MB = num(r"de la base nvcr\.io/nvidia/l4t-base:r32\.7\.1, ([\d.]+) tuyos", L("p4 md"))
MODELO_MB = num(r"([\d.]+) MB  COPY modelo/", IMJ)
APT_MB = num(r"([\d.]+) MB  RUN /bin/sh -c apt-get", IMJ)
PIP_MB = num(r"([\d.]+) MB  RUN /bin/sh -c python3 -m pip", IMJ)
VIAJE = L("pc viaje")
GZ_MB, GZ_S = num(r"gzip -1: ([\d.]+) MB en ([\d.]+) s", VIAJE), num(r"gzip -1: [\d.]+ MB en ([\d.]+) s", VIAJE)
PRIMERA_S = num(r"a 10 MB/s son ≈ (\d+) s", VIAJE)
CODIGO_KB = num(r"la capa de arranque\.py, ([\d.]+) KB", VIAJE)
PESO = L("pc peso")
TRT_MAS, TRT_MAS_S, TRT_10 = num(r"→ ([\d,.]+) MB más por banda", PESO), num(r"≈ (\d+) s más por banda", PESO), num(r"10 bandas: ([\d.]+) GB más", PESO)
TRT_GZ = num(r"l4t-tensorrt ([\d,.]+) MB", PESO)
BASE_REG_MB = num(r"l4t-base ([\d.]+) MB", PESO)
REG = J("registro subir")
REG_S, REG_CAPAS, REG_BYTES = num(r"segundos ([\d.]+)", REG), num(r"· (\d+) capas ·", REG), num(r"· (\d+) bytes comprimidos", REG)
IP_MAC = num(r"ip_mac (\S+)", REG)
ACT_YA = num(r"(\d+) capas ya estaban", J("actualizacion registro"))
ACT_REG_S = num(r"\nsegundos ([\d.]+)", kit_txt("entrada/registro-actualizacion.txt").split("### push")[1])
ORDEN_B = num(r"capa \w+ (\d{6,}) bytes comprimidos", J("orden de capas"))
RESP = L("p5 respaldo")
RESP_B, RESP_S, RESP_CAPAS = num(r"^bytes (\d+)", RESP), num(r"### save\n.*?segundos ([\d.]+)", RESP), num(r"capas (\d+)", RESP)
VIEJO = J("viejo resumen")
LOAD_S, LOAD_MBS = num(r"### cargar\n.*?segundos ([\d.]+)", VIEJO), num(r"mb_s ([\d.]+)", VIEJO)
JALAR_S = num(r"segundos ([\d.]+)", L("p5 jalar"))
ACTUALIZAR_S = num(r"### actualizar\n.*?segundos ([\d.]+)", VIEJO)
YA_EXISTEN = num(r"(\d+) capas «Already exists»", VIEJO)
POR_TAG_S = num(r"### construir-por-tag\n.*?segundos ([\d.]+)", VIEJO)
assert "codigo 127" in VIEJO and "codigo 125" in L("p2 mac") and "HTTP response to HTTPS client" in VIEJO and "sigue running" in VIEJO

# ---------------------------------------------------------------- las cifras de las MUESTRAS de la Jetson (probar.sh)
ENG = L("p6 engine")
S_CONSTRUIR, S_CARGAR = num(r"s_construir ([\d.]+)", ENG), num(r"s_cargar ([\d.]+)", ENG)
S_ARR1, S_ARR2 = num(r"== arranque-1.*?s_arranque ([\d.]+)", ENG), num(r"== arranque-2.*?s_arranque ([\d.]+)", ENG)
LLAVE = num(r"llave (\w{12})\n", ENG)
NECESITA = num(r"necesita_mb (\d+)", ENG)
ENGINE_MB = f"{int(num(r'bytes (\d+)', ENG)) / 1e6:.1f}"
VECES = num(r"\(([\d.]+)× más rápido\)", L("p6 md"))
A1 = kit_txt("entrada/arranque-1.txt")
A1_PICO, A1_NVMAP, A1_MIN = num(r"cgroup_pico_mb (\d+)", A1), num(r"nvmap_max_mb (\d+)", A1), num(r"memavailable_min_mb (\d+)", A1)
SOB = L("p7 sobrecosto")
FPS_FUERA, FPS_DENTRO = num(r"### fuera\n.*?fps_punta ([\d.]+)", SOB), num(r"### dentro\n.*?fps_punta ([\d.]+)", SOB)
PICO, NVMAP = num(r"cgroup_pico_mb (\d+)", SOB), num(r"### dentro-memoria\n.*?nvmap_max_mb (\d+)", SOB)
PCT = num(r"dentro [\d.]+ \(([\d.]+) %\)", L("p7 contenedor"))
LIM = L("pc limite")
LIMITE, LIBRE_B4, TOPE = num(r"→ (\d+) MB", LIM), num(r"estación 4 \(([\d.]+)\)", LIM), num(r"= ([\d,.]+) MB → cabe", LIM)
MANDAR = kit_txt("entrada/mandar.txt")
MANDAR_S, MANDAR_MBS = num(r"segundos ([\d.]+)", MANDAR), num(r"mb_s ([\d.]+)", MANDAR)
JALAR_J = num(r"segundos ([\d.]+)", kit_txt("entrada/jalar.txt"))
HUELLA = num(r"dojo/banda:(\w{12})", L("p8 decision"))
assert "8/8 en verde" in L("final verificar") and LIMITE == "1152" and HUELLA == "9948ce17f47b"
assert int(A1_PICO) > int(LIMITE) and int(NECESITA) > int(LIMITE)

# Notas que se repiten
REAL_MAC = f"REAL: lo corrió {EQUIPO}. Ahí la imagen se llamaba <code>dojo-b5-banda</code> para no chocar con otras; la tuya se llama <code>dojo/banda</code>"
VIEJO_NOTA = f"REAL, pero no es la Jetson: es el Docker {CASO['DOCKER_VIEJO'].split(':')[1].split('-')[0]} que <code>mac/viejo.sh</code> levanta dentro de un contenedor de tu Mac, con el <code>daemon.json</code> de fábrica de JetPack y sin poder llegar a <code>nvcr.io</code>"
FALSA = "con la Jetson falsa de la solución del kit (una <code>libcudart</code> y un <code>tensorrt</code> de mentira, y los <code>/dev</code> de la GPU como archivos vacíos; no viene en el zip): prueba que los scripts corren y dejan la forma correcta; ningún número de ahí es una medición"
MUESTRA = "MUESTRA del kit: la forma exacta de la captura de una Jetson, con números del laboratorio, no de ninguna Jetson"


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "contenedor", "patron": "edge", "rama": "borde", "etapa": "contenedor", "num": 5,
    "titulo": "Un contenedor ARM64: la banda en una imagen para la Jetson", "nav": "Un contenedor ARM64",
    "pregunta": "La banda ya corre en la Jetson, instalada a mano. ¿Cómo la vuelves una imagen que construyes en tu Mac, llega igual a diez Jetson, "
                "recibe CUDA y TensorRT de cada Jetson al arrancar, construye su engine una sola vez y corre con un límite de memoria, sin perder FPS?",
    "version": "2026-12-13",
}

e["mapa"] = {
    "resumen": "Hasta aquí la banda vive en la Jetson como archivos sueltos: la estación 3 copió <code>camara.py</code> y sus piezas a <code>~/dojo/camara/</code>, y la estación 4 midió cuánta memoria y energía le cuesta. Para diez bandas eso no escala: cada Jetson se arma a mano y nadie sabe qué versión corre. "
               "Aquí la empacas en una <b>imagen de Docker</b>: una receta (<code>imagen/Dockerfile</code>) que tu Mac construye para <code>linux/arm64</code> (la arquitectura de la Jetson) y que cada Jetson corre igual. "
               "La imagen lleva Python, el modelo ONNX, la cámara y <code>arranque.py</code>; <b>no</b> lleva CUDA ni TensorRT (el runtime de NVIDIA los presta desde la Jetson) ni el engine (se construye en la Jetson la primera vez y se guarda en un volumen). "
               "La llevas a la Jetson de dos formas (por SSH, o con un registro en tu Mac), pruebas en un Docker 20.10 dentro de tu Mac lo que hará el Docker viejo de la Jetson, mides el primer arranque contra los demás y lo que el contenedor le cuesta a la banda. "
               "En tu Mac escribes tres programas: <code>imagen.py</code>, <code>arranques.py</code> y <code>contenedor.py</code> (que escribe <code>decision.json</code>). "
               "<b>Dónde corre:</b> construir, revisar y el registro, en tu Mac, <b>de verdad</b>: el kit trae lo que salió en la Mac donde se escribió. Los arranques y el sobrecosto, en la Jetson por SSH; mientras no traigas lo tuyo, el kit trae <b>muestras</b> del laboratorio con la forma exacta de una captura real: sus números no son de ninguna Jetson.",
    "entra": [
        "la Jetson Nano 4 GB de las estaciones 1 a 4: JetPack 4.6.1 (L4T R32.7.1, Python 3.6.9, TensorRT 8.2.1) con Docker y el runtime de NVIDIA de fábrica, <code>ssh jetson-dojo</code>, la estación 3 en <code>~/dojo/camara/</code> y la cámara en CAM0",
        "en tu Mac: Docker Desktop, el modelo de la estación 4 de «Tu GPU en casa» en <code>~/dojo-a4/modelo/</code> (el ONNX y su contrato) y la <code>decision.json</code> de la estación 4 de esta rama (<code>~/dojo-b4/</code>)",
        "una Mac con chip de Apple (arm64, como la Jetson): construye sin emular. Con una Mac Intel también se puede, más lento",
    ],
    "sale": [
        "en tu Mac: la imagen <code>dojo/banda:&lt;huella&gt;</code> para <code>linux/arm64</code>, tu copia de la imagen base (<code>~/dojo-b5/respaldo/</code>) y tu registro en el puerto 5005",
        "en la Jetson: la imagen, el volumen <code>dojo-motores</code> con su engine y su llave, <code>/etc/docker/daemon.json</code> con tu registro (sin perder el runtime de NVIDIA) y <code>~/dojo/contenedor/capturas/</code>",
        "<code>pipeline/imagen.py</code> → <code>imagen-revisada.json</code> e <code>imagen.md</code>: qué va dentro, qué no, y lo que viaja la primera vez contra una actualización",
        "<code>pipeline/arranques.py</code> → <code>arranques.json</code> y <code>arranques.md</code>: el primer arranque (construye) contra el segundo (reusa), y sin runtime",
        "<code>pipeline/contenedor.py</code> → <code>contenedor.json</code>, <code>contenedor.md</code> y <code>decision.json</code>: el sobrecosto, el límite de memoria y el <code>docker run</code> que se llevan las estaciones 6 y 7",
    ],
    "escala": [
        {"que": "La imagen", "ref": "una sola receta para las diez Jetson de la bodega, construida lejos de ellas",
         "taller": f"construida en tu Mac para linux/arm64: {IMG_MB} MB descomprimida en {CAPAS} capas, {BASE_MB} de ellos de la base de NVIDIA (REAL, de la Mac de prueba)"},
        {"que": "El viaje", "ref": f"diez bandas en una red de ≈ {CASO['RED_MB_S']} MB/s, con actualizaciones de código cada tanto",
         "taller": f"la primera vez {GZ_MB} MB comprimidos; una actualización de solo código, una capa de {CODIGO_KB} KB (REAL)"},
        {"que": "El arranque", "ref": "una Jetson nueva que se prende por primera vez, y las mismas que se reinician cada día",
         "taller": f"con las muestras: el primero construye el engine en {S_ARR1} s; el segundo lo reusa en {S_ARR2} s (≤ {CASO['ARRANQUE_REUSO_MAX_S']})"},
        {"que": "El costo", "ref": f"la banda a la misma velocidad dentro que fuera (≤ {CASO['SOBRECOSTO_FPS_MAX_PCT']} % menos) y con un límite de memoria",
         "taller": f"con las muestras: {FPS_FUERA} FPS fuera, {FPS_DENTRO} dentro ({PCT} %); <code>--memory {LIMITE}m</code>"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de construir, las cuentas de servilleta: lo que pesaría meter CUDA y TensorRT en la imagen, lo que viaja a la Jetson la primera vez y en cada actualización, lo que cuesta poner las capas en mal orden, cuánto tarda el primer arranque contra los demás y con qué límite de memoria corre la banda. "
             "Cada una en la bodega (con los números del caso) y en tu equipo (con lo REAL de la Mac de prueba o con las muestras de la Jetson, y dice cuál).",
    "cuentas": [
        {"id": "peso", "pregunta": "¿Cuánto más pesaría la imagen si trajera CUDA, cuDNN y TensorRT dentro?",
         "formula": "lo que pesa la imagen de NVIDIA con TensorRT dentro − lo que pesa la base sin ellos; por la red de la bodega, y por diez bandas",
         "ref": {"cuenta": f"l4t-tensorrt:r8.2.1-runtime ({TRT_GZ} MB comprimidos) contra l4t-base:r32.7.1 ({BASE_REG_MB} MB), las dos para JetPack 4.6.1", "valor": f"{TRT_MAS} MB más por banda; ≈ {TRT_MAS_S} s más a {CASO['RED_MB_S']} MB/s; {TRT_10} GB más por diez bandas"},
         "taller": {"cuenta": "la tuya, sin CUDA ni TensorRT dentro (REAL, docker save | gzip -1)", "valor": f"{GZ_MB} MB: la base y ≈ {num(r'lo tuyo ≈ ([\d.]+)', PESO)} MB tuyos"},
         "decide": "En JetPack 4 no hace falta pagar esos MB: el runtime de NVIDIA monta CUDA, cuDNN y TensorRT desde la Jetson en cada arranque. Meterlos además choca con los de la Jetson (versiones distintas en la misma ruta).",
         "conceptos": ["csv-montaje", "capas"],
         "comprueba": cmd(PY("pc peso"), PESO, "En tu Mac. Los bytes de las dos imágenes de NVIDIA están escritos en el bloque: son los de su manifiesto en <code>nvcr.io</code>, leídos el 2026-12-13. Los tuyos salen de tu <code>imagen.json</code> y tu <code>respaldo.txt</code> (REALES).")},
        {"id": "viaje", "pregunta": "¿Cuánto viaja a la Jetson la primera vez, y cuánto en una actualización de solo código?",
         "formula": "la primera vez, todas las capas comprimidas ÷ la velocidad de la red; después, solo las capas que cambiaron",
         "ref": {"cuenta": f"diez bandas a ≈ {CASO['RED_MB_S']} MB/s (RED_MB_S, un supuesto)", "valor": "la primera vez minutos por banda; una actualización de código, segundos"},
         "taller": {"cuenta": f"tu imagen (REAL): {GZ_MB} MB con docker save | gzip -1; la capa del código, {CODIGO_KB} KB", "valor": f"≈ {PRIMERA_S} s la primera vez; la actualización, milisegundos"},
         "decide": "Con un registro, cada Jetson baja solo las capas que no tiene. Por eso lo que cambia seguido (el código) va en la última capa, y lo pesado y estable (la base, apt, pip, el modelo) abajo.",
         "conceptos": ["save-load", "registro", "capas"],
         "comprueba": cmd(PY("pc viaje"), VIAJE, "En tu Mac, con tu <code>entrada/imagen.json</code> (REAL) y la red del caso.")},
        {"id": "orden", "pregunta": "¿Y si el código fuera antes que el modelo en el Dockerfile?",
         "formula": "cuando una capa cambia, todas las de arriba se vuelven a construir y a mandar: lo que va después de lo que cambia viaja otra vez",
         "ref": {"cuenta": f"el modelo pesa {MODELO_MB} MB sin comprimir; diez bandas, una actualización por semana", "valor": f"≈ {float(MODELO_MB) / int(CASO['RED_MB_S']):.0f} s más por banda en cada actualización, para mandar lo mismo otra vez"},
         "taller": {"cuenta": "lo probaste en tu Mac (REAL): el código antes del modelo y un cambio de una línea en el código", "valor": f"el push vuelve a mandar la capa del modelo: {mil(ORDEN_B)} bytes comprimidos"},
         "decide": "Orden de las capas: de lo que menos cambia a lo que más. El Dockerfile del kit pone apt, pip y el modelo antes que la cámara y el código.",
         "conceptos": ["capas"],
         "confirma": "el paso 4 (el experimento del orden de capas, REAL en la Mac)"},
        {"id": "arranque", "pregunta": "¿Cuánto tarda el primer arranque de una Jetson nueva, y cuánto los demás?",
         "formula": "primer arranque = construir el engine + cargarlo + arrancar la cámara; los demás = cargarlo + arrancar (el engine ya está en el volumen)",
         "ref": {"cuenta": "en la Nano, construir el engine FP16 tarda minutos (la estación 2 lo compiló ahí)", "valor": f"una vez por Jetson (y por versión de TensorRT); los demás, ≤ {CASO['ARRANQUE_REUSO_MAX_S']} s (ARRANQUE_REUSO_MAX_S)"},
         "taller": {"cuenta": f"con las muestras: construir {S_CONSTRUIR} s + cargar {S_CARGAR} s", "valor": f"el primero {S_ARR1} s; el segundo {S_ARR2} s ({VECES}× más rápido)"},
         "decide": "Si el engine no sobrevive al contenedor (sin volumen), cada reinicio cuesta minutos de banda parada. Con el volumen y la llave, se paga una vez.",
         "conceptos": ["volumen", "llave"],
         "confirma": "el paso 7 (<code>comparar()</code> con los tres arranques)"},
        {"id": "limite", "pregunta": "¿Con qué límite de memoria corre la banda en su contenedor?",
         "formula": "lo más que usó el contenedor (el pico de su cgroup) + el margen, redondeado hacia arriba a pasos de 64 MB; y que quepa en lo libre de la estación 4 más lo que la banda ya usa",
         "ref": {"cuenta": f"el margen de la bodega: {CASO['MARGEN_MB']} MB (MARGEN_MB); la estación 4 dejó su memoria libre medida", "valor": "un límite que no mata a la banda y deja memoria para el sistema y la GPU"},
         "taller": {"cuenta": f"con la muestra: pico {PICO} MB + {CASO['MARGEN_MB']}", "valor": f"{LIMITE} MB; tope {TOPE} MB → cabe"},
         "decide": f"Es el límite de la banda corriendo con su engine ya hecho. Construir el engine pide mucho más ({NECESITA} MiB): el primer arranque va sin límite (paso 8).",
         "conceptos": ["cgroup"],
         "comprueba": cmd(PY("pc limite"), LIM, "En tu Mac, con la MUESTRA de <code>sobrecosto.txt</code> y la <code>decision.json</code> de la estación 4.")},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("imagen-contenedor", "Imagen y contenedor", "image vs container",
      "Una imagen es un paquete de archivos de solo lectura: el sistema, las bibliotecas y tu programa. Un contenedor es un proceso de Linux que ve esa imagen como su disco, con una capa de escritura que se va con él.",
      "La imagen es el molde de un pastel; el contenedor, el pastel que sale de él. Del mismo molde salen muchos iguales, y si uno se cae el molde sigue intacto.",
      "No es una máquina virtual: el contenedor comparte el kernel de la Jetson y usa su CPU y su GPU directo. Por eso el sobrecosto en FPS debería ser casi cero (el paso 8 lo mide).",
      "Guardar algo importante dentro del contenedor (un engine, un registro): se pierde con <code>docker rm</code>. Lo que debe durar va en un volumen."),
    c("capas", "Capas y caché", "image layers, build cache",
      "Cada instrucción del Dockerfile que cambia archivos deja una capa, identificada por el sha256 de su contenido. Si una capa no cambió, Docker la reusa al construir y no la vuelve a mandar.",
      "Como una pila de hojas de acetato: cada una agrega algo encima. Si cambias la de en medio, hay que volver a poner todas las de arriba.",
      f"Por eso el orden importa: el modelo ({MODELO_MB} MB) va antes que el código ({CODIGO_KB} KB). Un cambio de código reconstruye y manda una sola capa; al revés, manda el modelo otra vez (paso 4).",
      "Creer que la caché sigue al archivo: sigue a la instrucción y a todo lo de abajo. Un <code>COPY . .</code> al principio invalida todo con cualquier cambio."),
    c("dockerfile", "Dockerfile y .dockerignore", "Dockerfile, build context, .dockerignore",
      "El Dockerfile es la receta de la imagen: FROM (de qué imagen parte), RUN (corre un comando), COPY (copia archivos del contexto), ENTRYPOINT (qué corre al arrancar). .dockerignore dice qué no entra al contexto.",
      "Como una receta escrita: cualquiera que la siga con los mismos ingredientes saca el mismo platillo.",
      "El contexto es la carpeta que se manda al constructor (<code>~/dojo-b5/contexto/</code>, la arma <code>mac/contexto.sh</code>). El <code>.dockerignore</code> del kit no deja pasar ningún <code>.engine</code> ni bibliotecas de CUDA, aunque alguien las copie ahí.",
      "Confiar en que «no lo copié»: lo que está en el contexto y no está en <code>.dockerignore</code> puede entrar con un COPY amplio."),
    c("arquitectura", "ARM64 (aarch64) contra amd64 (x86_64)", "CPU architecture, linux/arm64 vs linux/amd64",
      "Un programa compilado es para una arquitectura de CPU. La Jetson es ARM de 64 bits (arm64, aarch64); casi todas las PC y servidores son amd64 (x86_64). Una imagen trae binarios de una sola.",
      "Como un DVD de una región: entra en el reproductor de otra región, pero no se reproduce.",
      "Una imagen amd64 se carga en la Jetson sin quejarse y truena al arrancar con «exec format error» (deducción: no se pudo ver en la Mac, que emula amd64). Por eso todo se construye con <code>--platform linux/arm64</code> y <code>revisar()</code> lo revisa.",
      "Pensar que «Docker corre igual en todos lados»: corre igual en la misma arquitectura."),
    c("buildx", "buildx y la emulación", "docker buildx, --platform, QEMU emulation",
      "buildx es el constructor de Docker que puede construir para otra arquitectura con --platform. Si la Mac no es de esa arquitectura, emula la otra CPU con QEMU: funciona, pero mucho más lento.",
      "Como un traductor simultáneo: entiendes todo, pero cada frase tarda más.",
      f"Una Mac con chip M es arm64 como la Jetson: construye sin emular ({S_SIN_CACHE} s desde cero en la Mac de prueba, REAL). Con <code>--provenance=false --sbom=false</code> no agrega manifiestos de atestación que el Docker 20.10 de la Jetson no entiende.",
      "Leer «código 0» como «sirve»: pedirle amd64 con una base que solo existe para arm64 termina en 0, con un aviso (InvalidBaseImagePlatform) y binarios de ARM dentro."),
    c("digest", "Tag contra digest", "image tag vs content digest (sha256)",
      "Un tag (r32.7.1) es un nombre que el dueño del registro puede mover a otra imagen. Un digest (sha256:…) es la huella del contenido: si alguien cambia un byte, el digest ya no coincide.",
      "El tag es «el pastel de chocolate de la vitrina»; el digest, la foto de ese pastel exacto.",
      f"El Dockerfile pide la base por digest (<code>…:r32.7.1@sha256:{DIG12}…</code>): diez Jetson construidas en meses distintos tienen exactamente la misma base.",
      "Confiar en el tag porque «es una versión»: un tag es una etiqueta, no una garantía."),
    c("registro", "Registro de imágenes, insecure-registries y daemon.json", "container registry, insecure-registries, /etc/docker/daemon.json",
      "Un registro guarda imágenes por capas y las sirve: docker push sube, docker pull baja solo lo que falta. Docker habla con él por HTTPS; para usar uno sin TLS hay que declararlo en daemon.json.",
      "Como una bodega central: cada tienda pide lo que le falta del catálogo, no el catálogo entero.",
      f"Tu registro es <code>{CASO['REGISTRO_IMAGEN']}</code> en el puerto {CASO['REGISTRO_PUERTO']} de tu Mac, solo en tu red. En la Jetson, <code>daemon_json.py</code> agrega tu registro a lo que ya tiene <code>/etc/docker/daemon.json</code> (ahí vive el runtime de NVIDIA) y <code>sudo pkill -SIGHUP dockerd</code> lo recarga sin parar los contenedores.",
      "Sobrescribir <code>daemon.json</code> con solo el registro: se pierde <code>runtimes.nvidia</code> y ningún contenedor recibe la GPU."),
    c("save-load", "docker save y docker load", "docker save / docker load (image tarball)",
      "docker save escribe una imagen con todas sus capas en un archivo .tar; docker load la lee y la deja lista en otro Docker. Sin registro y sin red entre las dos: por SSH o en una USB.",
      "Como mandar el pastel entero por paquetería en lugar de mandar la receta.",
      f"La primera Jetson no tiene nada: <code>mac/mandar.sh</code> hace <code>docker save | gzip -1 | ssh | docker load</code> y compara el ID de la imagen allá con el de tu Mac. Manda todo cada vez ({GZ_MB} MB): para las actualizaciones conviene el registro.",
      "Usar <code>save</code> para cada cambio de código: manda la base y el modelo otra vez, aunque la Jetson ya los tenga."),
    c("runtime-oci", "El runtime de NVIDIA y su hook", "container runtime (runc), nvidia-container-runtime, OCI prestart hook",
      "El runtime es el programa que crea el contenedor (runc, el de siempre). nvidia-container-runtime es runc más un hook: un paso que corre justo antes de arrancar y monta en el contenedor cosas de la Jetson.",
      "Como el valet que, antes de entregarte el coche, le pone las placas del estado donde vas a manejar.",
      "Con <code>--runtime nvidia</code>, ese hook monta CUDA, cuDNN, TensorRT y los <code>/dev</code> de la GPU desde la Jetson. Sin él, el contenedor no ve la GPU y <code>arranque.py</code> se detiene con el código 3 (lo ves en tu Mac, REAL).",
      "Instalar otro Docker o cambiar el <code>default-runtime</code> en la Jetson «para que sea automático»: se arregla en el <code>docker run</code>, no tocando el Docker de fábrica."),
    c("csv-montaje", "Los .csv de montaje (JetPack 4 contra JetPack 5+)", "nvidia-container-runtime mount lists (host-files-for-container.d/*.csv)",
      "En JetPack 4, el hook lee los .csv de /etc/nvidia-container-runtime/host-files-for-container.d/: cada línea es tipo y ruta (lib, sym, dir, dev) de la Jetson que se monta en el contenedor.",
      "Como la lista de equipaje que el hotel ya tiene en el cuarto: no la cargas en la maleta.",
      "Por eso tu imagen no trae CUDA ni TensorRT y pesa la mitad. Desde JetPack 5 (r34.1) <code>l4t-base</code> ya no trae CUDA, cuDNN ni TensorRT del host: ahí van dentro de la imagen. Esta estación es JetPack 4.6.1.",
      "Si una ruta de los .csv no existe en la Jetson, el contenedor no arranca (<code>stat failed</code>); y meter CUDA en la imagen choca con la que el hook monta encima."),
    c("nvidia-visible", "--runtime nvidia y NVIDIA_VISIBLE_DEVICES", "--runtime nvidia, NVIDIA_VISIBLE_DEVICES",
      "--runtime nvidia le dice a Docker que use el runtime de NVIDIA. NVIDIA_VISIBLE_DEVICES es una variable de la imagen: si no está, el hook no monta nada. l4t-base trae =all.",
      "El runtime es el permiso de entrada; la variable, tu nombre en la lista. Sin las dos, no pasas.",
      "<code>correr.sh</code> pone <code>--runtime nvidia</code> y el Dockerfile no toca <code>NVIDIA_VISIBLE_DEVICES</code>; <code>revisar()</code> confirma que la imagen la trae en <code>all</code>. En una PC con NVIDIA se usa <code>--gpus</code>; en la Jetson con JetPack 4, <code>--runtime nvidia</code>.",
      "Copiar el <code>--gpus all</code> de una receta de PC: en la Jetson con JetPack 4 no es así."),
    c("volumen", "Volumen", "named volume (docker volume)",
      "Un volumen es una carpeta que Docker guarda fuera de los contenedores, con nombre propio. Se monta en el contenedor (-v nombre:/ruta) y sobrevive cuando el contenedor se borra o se reemplaza.",
      "Como el locker de un gimnasio: te cambias de ropa cada día, y lo que dejaste en el locker sigue ahí.",
      f"El engine vive en el volumen <code>{CASO['VOLUMEN']}</code>, montado en <code>/motores</code>: el primer arranque lo construye ahí y los demás lo reusan, aunque la imagen se actualice. Sin <code>-v</code>, cada arranque construye otra vez (minutos).",
      "Meter el engine en la imagen para «ahorrarse» el primer arranque: es de una Jetson y una versión de TensorRT, y pesa en cada envío."),
    c("llave", "La llave de caché del engine", "cache key (content hash)",
      "Una llave de caché es una huella de todo lo que cambia el resultado. Si la llave es la misma, lo guardado sirve; si algo cambió, la llave cambia y se reconstruye.",
      "Como la etiqueta de un frasco de conserva: dice qué fruta, qué día y qué receta. Si cambia algo, es otro frasco.",
      f"<code>arranque.py</code> arma la llave con el sha256 del ONNX, la versión de TensorRT, la compute capability, la tarjeta, la precisión, el workspace y el tamaño de la entrada. Con la muestra: <code>{LLAVE}</code>. Un modelo nuevo o un TensorRT nuevo → otra llave → otro engine.",
      "Dejar fuera de la llave algo que cambia el engine: Docker esconde <code>/proc/device-tree</code> (deducción), y sin <code>DOJO_TARJETA</code> la tarjeta saldría distinta y reconstruiría siempre."),
    c("atomica", "Escritura atómica", "atomic write (temp file, fsync, rename)",
      "Escribir atómico es escribir a un archivo temporal, forzar que llegue al disco (fsync) y luego renombrarlo al nombre bueno. El nombre bueno solo aparece cuando el archivo está completo.",
      "Como servir un plato hasta que está terminado: nadie se come uno a medias.",
      "Construir el engine tarda minutos. Si se va la luz a la mitad, queda un <code>.tmp-…</code> que el siguiente arranque borra, en lugar de un engine roto con el nombre bueno que alguien intente cargar.",
      "Escribir directo al nombre final «porque casi nunca se corta»: en una banda sin UPS, se corta."),
    c("cgroup", "cgroup y --memory", "control group (cgroup v1), docker run --memory",
      "Un cgroup es la forma en que Linux cuenta y limita lo que usa un grupo de procesos. --memory pone un tope a la memoria del cgroup del contenedor: si lo pasa, el kernel lo mata (OOMKilled, código 137).",
      "Como el tope de una tarjeta de crédito: puedes gastar hasta ahí; si lo pasas, te la cortan en ese momento.",
      f"Con la muestra, el cgroup de la banda llegó a {PICO} MB y la GPU tenía {NVMAP} MB aparte (nvmap). Que la memoria de la GPU no se cobre a <code>--memory</code> es una deducción, por medir: <code>sobrecosto.sh</code> captura las dos.",
      "Poner un límite «redondo» sin medir: muy bajo y la banda muere a los segundos (una de las fallas); sin límite, un proceso con fuga se come la memoria de la Jetson."),
    c("healthcheck", "HEALTHCHECK", "Docker HEALTHCHECK (healthy / unhealthy)",
      "HEALTHCHECK es un comando que Docker corre cada tanto dentro del contenedor para saber si sigue sano. Tres fallas seguidas y el contenedor queda «unhealthy».",
      "Como el guardia que pasa lista cada media hora: no arregla nada, pero avisa si alguien no contesta.",
      "El de la imagen revisa que <code>arranque.py</code> dejó la marca de lista y que <code>camara.py</code> corre, cada 30 s, con 15 minutos de gracia al arrancar (construir el engine tarda). Docker 20.10 no conoce <code>--start-interval</code>: no lo usa.",
      "Creer que Docker reinicia solo un contenedor «unhealthy»: solo lo marca. Quién lo reinicia se decide en la estación 6."),
    c("copia-base", "Imagen base fuera de soporte y tu copia", "end-of-life base image, offline backup (docker save)",
      "La imagen base es aquella de la que parte la tuya (FROM). Si su fabricante la retira del registro, nadie puede volver a construir tu imagen. Una copia propia con docker save lo evita.",
      "Como guardar el negativo de una foto: si la tienda cierra, todavía puedes imprimirla.",
      f"JetPack 4 ya no tiene soporte y <code>l4t-base r32.7.1</code> es la última de R32. <code>mac/respaldar-base.sh</code> guarda tu copia ({int(RESP_B) / 1e6:.1f} MB, REAL). Después de <code>docker load</code> la base no trae su digest del registro: se construye con <code>--build-arg BASE=…:r32.7.1</code> (por tag) y se compara el ID.",
      "Construir desde la copia con el <code>FROM …@sha256</code> de siempre: Docker intenta bajarla de <code>nvcr.io</code> y falla sin internet (lo ves en el paso 5, REAL)."),
]

# ---------------------------------------------------------------- mundo
e["mundo"] = {
    "resumen": "El kit tiene cuatro partes. <b>La imagen</b> (<code>imagen/</code>): el <code>Dockerfile</code>, su <code>.dockerignore</code>, <code>arranque.py</code> (lo primero que corre en el contenedor: revisa la GPU y el contrato, construye o reusa el engine y arranca la cámara) y las copias de la cámara de las estaciones 2 a 4. "
               "<b>Para tu Mac</b> (<code>mac/</code>): armar el contexto, construir, inspeccionar, respaldar la base, el registro, el Docker 20.10 de prueba, y la ida y vuelta con la Jetson. "
               "<b>Para la Jetson</b> (<code>jetson/</code>, Python 3.6 y bash, en <code>~/dojo/contenedor/</code>): <code>preparar.sh</code> (solo revisa), <code>daemon_json.py</code>, <code>jalar.sh</code>, <code>correr.sh</code>, <code>arranques.sh</code>, <code>sobrecosto.sh</code> y <code>muestrear.py</code>. "
               "<b>Lo que escribes</b> (<code>pipeline/</code>) y las capturas de <code>entrada/</code>: las de la Mac son <b>REALES</b> (de la Mac donde se escribió el kit); las de la Jetson, <b>muestras</b> del laboratorio con la forma exacta de las reales, más 4 variantes que salen mal a propósito.",
    "trae": [
        {"que": "imagen/Dockerfile, .dockerignore y arranque.py", "detalle": f"La base por digest, apt (<code>python3-numpy</code>, <code>python3-pip</code>), pip (<code>Pillow</code>), el modelo, la cámara y el código en ese orden, <code>VOLUME /motores</code>, <code>STOPSIGNAL SIGINT</code>, <code>HEALTHCHECK</code> y <code>ENTRYPOINT</code>. <code>arranque.py</code> escribe secciones <code>### gpu</code>, <code>### contrato</code>, <code>### engine</code>, <code>### arranque</code>; si falta algo, <code>### alto</code> con un código (3 GPU, 4 TensorRT, 5 contrato, 6 memoria, 7 engine)."},
        {"que": "mac/contexto.sh, construir.sh, inspeccionar.sh", "detalle": "El contexto en <code>~/dojo-b5/contexto/</code> con su <code>HUELLA</code> (los 12 primeros del sha256 de todo el contexto: la etiqueta de la imagen), <code>docker buildx build --platform linux/arm64 --load</code>, y lo que hay dentro, su tamaño por capa, lo que pesa el viaje y dos arranques en la Mac (sin GPU y con <code>--runtime nvidia</code>)."},
        {"que": "mac/respaldar-base.sh, registro.sh, mandar.sh y viejo.sh", "detalle": f"Tu copia de la base, tu registro (<code>{CASO['REGISTRO_IMAGEN']}</code> en el puerto {CASO['REGISTRO_PUERTO']}, sin TLS, solo en tu red), el envío sin registro, y un Docker {CASO['DOCKER_VIEJO'].split(':')[1].split('-')[0]} dentro de un contenedor de tu Mac con el <code>daemon.json</code> de fábrica de JetPack, para probar lo que hará la Jetson."},
        {"que": "jetson/preparar.sh, daemon_json.py, jalar.sh, correr.sh, arranques.sh, sobrecosto.sh y muestrear.py", "detalle": "Revisar sin cambiar nada, agregar tu registro a <code>daemon.json</code> sin perder el runtime de NVIDIA (con respaldo y <code>--deshacer</code>), el <code>docker pull</code>, el <code>docker run</code> completo de la banda, los tres arranques, fuera contra dentro, y la memoria cada segundo (MemAvailable, nvmap y el cgroup)."},
        {"que": "caso.env, verificar.py y romper.py", "detalle": "Los números del caso, cada uno con su fuente o <code>[supuesto]</code>: la base y su digest, la plataforma, la red (10 MB/s), el reuso (≤ 30 s), el sobrecosto (≤ 5 %), la memoria de prueba (1536 MB), el margen (300). Los 8 checks y las 7 fallas."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/imagen.py", "hace": "Pasos 3 y 4: <code>revisar()</code> (arquitectura, base por digest, nada de engine ni de CUDA, <code>NVIDIA_VISIBLE_DEVICES</code>, el volumen, el tamaño) y <code>viaje()</code> (lo que manda la primera vez contra una actualización de solo código)."},
        {"archivo": "pipeline/arranques.py", "hace": "Paso 7: <code>leer()</code> una captura de <code>correr.sh</code> y <code>comparar()</code> el primer arranque, el segundo, el de sin runtime y el de la Mac."},
        {"archivo": "pipeline/contenedor.py", "hace": "Paso 8: <code>sobrecosto()</code> (FPS fuera contra dentro, la memoria y si hubo OOM) y <code>limite()</code>; escribe <code>decision.json</code>."},
    ],
    "requisitos": [
        f"Una Mac con Python 3.10 o más nuevo (se probó con 3.14.3) y Docker Desktop (se probó con {DOCKER_MAC}); con chip de Apple construye sin emular",
        "Las estaciones 1 a 4 de esta rama hechas (la estación 3 en <code>~/dojo/camara/</code> de la Jetson; la decisión de la 4 en <code>~/dojo-b4/</code>) y la estación 4 de «Tu GPU en casa» (su modelo en <code>~/dojo-a4/modelo/</code>)",
        "La Jetson con JetPack 4.6.1 tal como la dejó la imagen de NVIDIA (Docker y el runtime de NVIDIA vienen de fábrica), tu usuario en el grupo <code>docker</code>, la cámara en CAM0 y ≈ 2 GB libres en la microSD. Para la Jetson: ≈ 45 min, de ellos ≈ 15 de arranques",
    ],
    "sustituciones": [
        {"nube": "Un servidor que construye imágenes (CI)", "local": "Tu Mac con chip de Apple y docker buildx", "diferencia": "Es arm64 como la Jetson: construye nativo, sin emular. Las capturas de la Mac que trae el kit son REALES (de la Mac donde se escribió)."},
        {"nube": "El registro de la empresa (con TLS y usuarios)", "local": f"<code>{CASO['REGISTRO_IMAGEN']}</code> en el puerto {CASO['REGISTRO_PUERTO']} de tu Mac, sin TLS", "diferencia": "Hace lo mismo (capas, push, pull, solo lo que falta), pero sin cifrado ni usuarios: solo sirve en tu red local, y la Jetson tiene que aceptarlo como «inseguro»."},
        {"nube": "El Docker de la Jetson, para probar antes", "local": f"<code>{CASO['DOCKER_VIEJO']}</code> dentro de un contenedor de tu Mac (mac/viejo.sh)", "diferencia": "Es la misma versión de Docker que trae Ubuntu 18.04 actualizado, con el <code>daemon.json</code> de fábrica de JetPack, pero sin GPU ni runtime de NVIDIA instalado: prueba el load, el pull, el SIGHUP y la base restaurada, no la GPU."},
        {"nube": "La Jetson del laboratorio", "local": "Las MUESTRAS en entrada/, hasta que traigas tus capturas", "diferencia": "Tienen la forma exacta de las reales, pero sus números son del laboratorio: los arranques, el sobrecosto y la memoria lo dicen («MUESTRAS»)."},
    ],
    "arranque": "unzip borde-contenedor.zip && cd borde-contenedor\npython3 verificar.py mundo scripts mac capturas",
    "python": "python3",
}

# ---------------------------------------------------------------- comandos de probar-jetson.sh, como los corre la persona
def pj(nombre: str, quitar=(), poner=()) -> str:
    """El cuerpo «sh -c» de un paso de probar-jetson.sh, con sus argumentos ("$0", "$1") como los escribiría la persona."""
    t = SH(nombre, PROBAR_J)
    for a, b in zip(quitar, poner):
        t = t.replace(a, b)
    assert '"$0"' not in t and '"$1"' not in t and "$1" not in t, (nombre, t)
    return t


ORDEN_CMD = pj("orden de capas", ['C="$0"; X="$1"; cp -R "$C" "$X"; cd "$X"'], ["cp -R ~/dojo-b5/contexto ~/dojo-b5/contexto-orden; cd ~/dojo-b5/contexto-orden"]).strip()
ORDEN_CMD = "\n".join(l.strip() for l in ORDEN_CMD.splitlines())
FALSA_ENV = 'DOJO_RUNTIME= DOJO_DOCKER_EXTRA="<la GPU falsa: libcudart, tensorrt y los /dev de mentira>"'

# ---------------------------------------------------------------- el guiado
SSH = "ssh jetson-dojo"
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.10 o más, las muestras completas, los scripts sanos y las capturas REALES de la Mac en su lugar.",
    conceptos=["imagen-contenedor"],
    explica="Lo que construye y revisa la imagen corre en tu Mac; lo que la arranca, en la Jetson, con los scripts del kit. Tu código no usa paquetes: solo Python. "
            "<code>verificar.py mundo scripts mac capturas</code> revisa Python, las muestras, las copias de la cámara, los <code>.csv</code> de JetPack, que el Dockerfile pida la base por digest y sin engine ni CUDA, que los scripts de la Jetson sean de Python 3.6, las capturas REALES de la Mac y las muestras de la Jetson. "
            "Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version", L("p0 python")),
        cmd("find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -path ./imagen/camara -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts mac capturas", L("p0 verificar")),
        cmd(f"{V} imagen arranques contenedor listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada."),
        cmd("grep -E '^[A-Z_]+=' caso.env", L("p0 caso"), "Los números del caso; cada uno trae su fuente en <code>caso.env</code>."),
    ],
    verifica="<code>verificar.py mundo scripts mac capturas</code> en verde.",
    ojo="Esta estación usa dos estaciones de antes: la 4 de esta rama (su <code>decision.json</code>: el límite de memoria parte de lo que dejó libre) y la 4 de «Tu GPU en casa» (el modelo ONNX que va en la imagen, en <code>~/dojo-a4/modelo/</code>). Y Docker Desktop prendido en tu Mac.",
))

G.append(dict(n=1, id="receta", titulo="La receta: el Dockerfile, y lo que el runtime de NVIDIA trae de la Jetson",
    objetivo="Leer el Dockerfile instrucción por instrucción, saber qué NO va dentro y por qué (los .csv de montaje), y que los scripts de la Jetson sean de Python 3.6.",
    conceptos=["imagen-contenedor", "dockerfile", "digest", "runtime-oci", "csv-montaje"],
    explica="Una <b>imagen</b> es un paquete de archivos de solo lectura; un <b>contenedor</b> es un proceso que la ve como su disco. La imagen se describe con una receta, el <b>Dockerfile</b>: parte de una imagen base (<code>FROM</code>), instala con <code>apt</code> y <code>pip</code> (<code>RUN</code>), copia el modelo, la cámara y el código (<code>COPY</code>) y dice qué correr al arrancar (<code>ENTRYPOINT</code>). "
            "La base es <code>l4t-base r32.7.1</code> de NVIDIA (Ubuntu 18.04 de ARM con lo mínimo de L4T, la versión de Linux de la Jetson), pedida por <b>digest</b>: la huella de su contenido, no su nombre. "
            "Lo que no está: CUDA, cuDNN y TensorRT. En JetPack 4, el runtime de NVIDIA los monta desde la Jetson en cada arranque, según unos <code>.csv</code> que dicen qué archivos de la Jetson se prestan al contenedor; el kit trae los de JetPack 4.6.1 en <code>mundo/csv-jetpack461/</code> (su <code>LEEME.md</code> dice cuáles son reales y cuáles reconstruidos). Tampoco el engine: se construye en la Jetson. "
            "Las copias de la cámara (<code>imagen/camara/</code>) son byte por byte las de las estaciones 2 a 4: sus sha256 están en <code>caso.env</code>.",
    codigo=[archivo("imagen/Dockerfile", "text", "Viene en el kit. Los comentarios de cada instrucción están en el archivo; aquí van completos.", base=KIT)],
    comandos=[
        cmd("grep -v '^#' imagen/Dockerfile | grep -v '^$'", L("p1 dockerfile"), "Solo las instrucciones. El modelo va antes que la cámara y el código: lo que menos cambia, abajo (paso 4)."),
        cmd("grep -v '^#' imagen/.dockerignore", L("p1 dockerignore"), "Lo que nunca entra al contexto, aunque alguien lo copie ahí: engines y bibliotecas de CUDA, TensorRT y cuDNN."),
        cmd(SH("p1 csv"), L("p1 csv"), "Los <code>.csv</code> de JetPack 4.6.1: cuántas líneas de cada tipo (<code>lib</code> un archivo, <code>sym</code> un enlace, <code>dir</code> una carpeta entera, <code>dev</code> un dispositivo) y las carpetas enteras que se montan: <code>/usr/local/cuda-10.2</code> y los paquetes de Python de TensorRT."),
        cmd(SH("p1 copias"), L("p1 copias"), "Las copias de la cámara contra los sha256 de <code>caso.env</code>."),
        cmd(SH("p1 bash"), L("p1 bash"), "<code>bash -n</code> lee el script sin correrlo: solo revisa la sintaxis."),
        cmd(f"{V} scripts", L("p1 verificar")),
        jet("m1 estacion4", "cp ~/dojo-b4/decision.json entrada/estacion4/ && python3 verificar.py mundo scripts",
            "En tu Mac. Segundos. Copia la decisión de TU estación 4 (la de muestra se reemplaza). Lo que deberías ver: «✓ mundo … la decisión de la estación 4» y «✓ scripts», 2/2 en verde.", donde="mac-jetson"),
    ],
    verifica="<code>verificar.py scripts</code> en verde: la base por digest, nada de engine ni de CUDA en el Dockerfile, el volumen y el runtime en <code>correr.sh</code>, <code>daemon.json</code> fusionado con respaldo, y los scripts de la Jetson sin nada de Python 3.7 o más.",
    ojo="Si la Jetson no es JetPack 4.6.x, esto cambia: desde JetPack 5, <code>l4t-base</code> ya no recibe CUDA ni TensorRT del host y hay que usar una imagen que los traiga. <code>preparar.sh</code> (paso 6) lee qué <code>.csv</code> tiene tu Jetson.",
    en_pagina={"conceptos": ["imagen-contenedor", "dockerfile", "digest", "runtime-oci", "csv-montaje"], "precalculos": ["peso"]}))

G.append(dict(n=2, id="construir", titulo="Construir en tu Mac para la Jetson (REAL)",
    objetivo="Armar el contexto, construir la imagen para linux/arm64 (desde cero y con caché) y ver qué pasa si se pide amd64.",
    conceptos=["capas", "arquitectura", "buildx"],
    explica="<code>mac/contexto.sh</code> junta en <code>~/dojo-b5/contexto/</code> lo que va a la imagen: la receta, <code>arranque.py</code>, las copias de la cámara, <code>caso.env</code> y el modelo de la estación 4 (revisado contra su <code>export.json</code>), y calcula la <b>huella</b>: los 12 primeros del sha256 de todo el contexto, que será la etiqueta (<code>dojo/banda:&lt;huella&gt;</code>). Mismo contenido, misma huella. "
            "<code>mac/construir.sh</code> corre <code>docker buildx build --platform linux/arm64</code>: construye para la arquitectura de la Jetson. Tu Mac con chip M ya es arm64, así que no emula. Cada instrucción deja una <b>capa</b>; si no cambió, se reusa de la <b>caché</b> («CACHED»). "
            f"Las salidas de este paso son REALES, de {EQUIPO}. Ahí la imagen se llamó <code>dojo-b5-banda</code> (para no chocar con otras); la tuya será <code>dojo/banda</code>.",
    codigo=[],
    comandos=[
        cmd(SH("mac versiones", PROBAR_J), J("mac versiones"), "REAL. La Mac de prueba: arm64, y buildx sabe construir para varias plataformas (las que no son arm64, emulando)."),
        cmd("bash mac/contexto.sh", J("contexto"), f"{REAL_MAC}. El modelo pesa 94 MB; lo demás, KB."),
        jet("m2 contexto", "bash mac/contexto.sh",
            "En tu Mac, con tu modelo de la estación 4. ≈ 10 s. Lo que deberías ver: seis ✓ de las copias, «✓ model.onnx … opset 13 · es el de export.json», los 16 archivos del contexto y «✓ huella … → la imagen será dojo/banda:…». Tu huella sale distinta si tu modelo es otro.", donde="mac-jetson"),
        cmd(pj("construir sin cache", [' --contexto "$0"'], [""]), J("construir sin cache"),
            f"{REAL_MAC}. Desde cero (con la base ya bajada): apt {S_APT} s y pip {S_PIP} s (bajan de internet), {S_SIN_CACHE} s en total."),
        cmd(pj("construir", [' --contexto "$0"'], [""]), J("construir"), f"REAL. La segunda vez, todo de la caché: {S_CACHE} s."),
        jet("m2 construir", "bash mac/construir.sh",
            "En tu Mac. 1–3 min la primera vez (baja <code>l4t-base</code>, ≈ 245 MB, y corre apt y pip); después, segundos. Lo que deberías ver: los pasos <code>[1/7]</code> a <code>[7/7]</code>, «→ …/entrada/construir.txt · código 0 · … s» y «✓ dojo/banda:&lt;huella&gt; (arm64)».", donde="mac-jetson"),
        cmd("sed -n '/^### comando/,/^### codigo/p' entrada/construir.txt | cut -c1-200; sed -n '/^### segundos/,$p' entrada/construir.txt", L("p2 construir"),
            "La captura REAL que trae el kit: el comando completo de buildx, cada paso, el ID de la imagen y su arquitectura."),
        cmd(pj("construir amd64", [' --contexto "$0"', '"dojo-b5-banda:$1-amd64"'], ["", f"dojo-b5-banda:{HUELLA}-amd64"]), J("construir amd64"),
            "REAL. El contraste: pedirle amd64 (una PC). <code>l4t-base</code> solo existe para arm64, así que buildx avisa (InvalidBaseImagePlatform), usa la base arm64, termina con código 0 y etiqueta el resultado como amd64… con binarios de ARM dentro (<code>uname -m</code>: aarch64). No es una imagen que sirva en ningún lado."),
    ],
    verifica="<code>entrada/construir.txt</code> con código 0 y la imagen <code>linux/arm64</code>; la segunda vez, todo «CACHED».",
    ojo="«Código 0» no quiere decir «sirve»: la de amd64 también terminó en 0. Lo que cuenta es la arquitectura que dice la imagen, y <code>revisar()</code> (paso 3) la revisa.",
    en_pagina={"conceptos": ["capas", "arquitectura", "buildx"]}))

G.append(dict(n=3, id="imagen", titulo="Qué va dentro de la imagen y qué no",
    objetivo="Inspeccionar la imagen (capas, tamaño, ENTRYPOINT, VOLUME, HEALTHCHECK), arrancarla en la Mac sin GPU, y revisar(): arquitectura, digest, nada de engine ni de CUDA.",
    conceptos=["runtime-oci", "healthcheck", "nvidia-visible"],
    explica="<code>mac/inspeccionar.sh</code> mira la imagen por dentro y deja <code>entrada/imagen.json</code>: arquitectura, base, cada capa con lo que pesa y qué instrucción la hizo, el <code>ENTRYPOINT</code>, el volumen, el <code>HEALTHCHECK</code>, los archivos del Dojo que lleva y los <b>sospechosos</b> (un <code>.engine</code>, <code>libcudart</code>, <code>libnvinfer</code>, <code>libcudnn</code>). También revisa qué rutas de los <code>.csv</code> ya existen en la imagen: si tu Dockerfile las agregara, chocarían con lo que el runtime monta encima. "
            "Luego la <b>arranca dos veces en tu Mac</b>: sin GPU, <code>arranque.py</code> se detiene con <code>### alto</code> y el código 3; con <code>--runtime nvidia</code>, Docker la rechaza antes de arrancar (código 125), porque tu Mac no tiene el <b>runtime</b> de NVIDIA, el programa que crea el contenedor y le monta la GPU. "
            "En tu Mac escribes <code>revisar()</code>: que sea <code>linux/arm64</code>, que la base sea la del digest, que no traiga nada que la base no traía, que <code>NVIDIA_VISIBLE_DEVICES</code> sea <code>all</code> y que no pase de 1,400 MB.",
    codigo=[{"lang": "python", "path": "pipeline/imagen.py", "code": funciones("pipeline/imagen.py", ["capas_propias", "revisar"]), "nota": "<code>revisar()</code> es tuya; <code>capas_propias()</code> viene hecha. El archivo completo, en el paso 4."}],
    comandos=[
        cmd("bash mac/inspeccionar.sh", J("inspeccionar"), f"{REAL_MAC}. ≈ 30 s, casi todo en <code>docker save | gzip -1</code> (para medir lo que viaja)."),
        jet("m3 inspeccionar", "bash mac/inspeccionar.sh",
            "En tu Mac. ≈ 30 s. Lo que deberías ver: «✓ imagen.json: dojo/banda:… linux/arm64 · … MB descomprimida en … capas (24 de la base) · … MB comprimida», «✓ mac-arranque.txt: código 3» y «✓ mac-runtime.txt: código 125».", donde="mac-jetson"),
        cmd(PY("p3 imagen.json"), L("p3 imagen.json"),
            f"Lo que dice tu <code>imagen.json</code> (REAL). De {IMG_MB} MB, {BASE_MB} son de la base. El único sospechoso (<code>libcudart_static.a</code>) y los cuatro choques con los <code>.csv</code> ya vienen en <code>l4t-base</code>: no los agregó tu Dockerfile. <code>NVIDIA_VISIBLE_DEVICES=all</code> también viene de la base."),
        cmd("sed -n '/^### alto/,/^### fin/p' entrada/mac-arranque.txt | cut -c1-200; echo; sed -n '/^### comando/,/^### fin/p' entrada/mac-runtime.txt", L("p2 mac"),
            "Los dos arranques en la Mac (REALES): sin GPU de NVIDIA, <code>arranque.py</code> para con el código 3 y dice qué revisar; con <code>--runtime nvidia</code>, Docker ni lo intenta (125)."),
        cmd(PY("p3 revisar"), L("p3 revisar"), "Tu <code>revisar()</code> con la imagen REAL y con dos variantes que salen mal a propósito: la de amd64 y una con el engine dentro."),
    ],
    verifica="Tu <code>revisar()</code>: la REAL sin problemas; la de amd64 y la del engine, atrapadas. <code>verificar.py imagen</code> todavía no: falta <code>viaje()</code> (paso 4).",
    ojo="Un sospechoso no siempre es tuyo: compara contra lo que ya trae la base (<code>de_la_base</code> en cada capa). Lo que importa es lo que agregó tu Dockerfile.",
    en_pagina={"conceptos": ["healthcheck"]}))

G.append(dict(n=4, id="viaje", titulo="El viaje: tu copia de la base, tu registro y lo que manda cada actualización",
    objetivo="Guardar tu copia de la base, subir la imagen a tu registro, ver que una actualización de código manda una sola capa (y qué pasa con las capas al revés); viaje() y imagen.md.",
    conceptos=["save-load", "registro", "capas"],
    explica="Primero, tu <b>copia de la base</b>: <code>mac/respaldar-base.sh</code> guarda <code>l4t-base r32.7.1</code> con <code>docker save | gzip -1</code> en <code>~/dojo-b5/respaldo/</code>, por si NVIDIA la quita algún día (el paso 5 la usa). "
            "Luego, dos formas de llevar la imagen. <b>Sin registro</b>: <code>docker save</code> la escribe entera a un archivo, que viaja por SSH (o en una USB) y <code>docker load</code> la carga allá; manda todo cada vez. <b>Con registro</b>: tu Mac corre un registro de imágenes (<code>registry:3</code>, puerto 5005, sin TLS, solo en tu red); <code>docker push</code> sube las capas y cada Jetson baja con <code>docker pull</code> solo las que no tiene. "
            "Una <b>actualización de solo código</b> cambia la última capa: el push sube esa, y las demás ya están («Layer already exists»). Y si las capas estuvieran al revés (el código antes del modelo), el mismo cambio volvería a mandar el modelo: lo pruebas. "
            "En tu Mac escribes <code>viaje()</code>: lo que pesa la primera vez, la capa del código y cuánto tardan a la red del caso.",
    codigo=[{"lang": "python", "path": "pipeline/imagen.py", "code": code("pipeline/imagen.py"), "nota": "<code>revisar()</code> y <code>viaje()</code> son tuyas; lo demás viene hecho."}],
    comandos=[
        cmd("bash mac/respaldar-base.sh", J("respaldar base"), f"{REAL_MAC}. {int(RESP_B) / 1e6:.1f} MB en {RESP_S} s: la base ya estaba en Docker; el respaldo se guardó en <code>~/dojo-b5/respaldo/</code>."),
        cmd("cat entrada/respaldo.txt", L("p5 respaldo"), f"La captura (REAL): el digest de la base, su ID (el sha256 de su config), {RESP_CAPAS} capas y el sha256 del archivo."),
        jet("m4 respaldar", "bash mac/respaldar-base.sh",
            "En tu Mac. ≈ 10 s. Lo que deberías ver: una línea con los segundos, los bytes (≈ 243 MB), el sha256, el <code>config_id</code> <code>sha256:7a58a57ab551…</code> y 16 capas, y «✓ ~/dojo-b5/respaldo/l4t-base-r32.7.1-arm64.tar.gz (y entrada/respaldo.txt)».", donde="mac-jetson"),
        cmd("bash mac/registro.sh subir", J("registro subir"),
            f"{REAL_MAC}. El registro vacío: {REG_CAPAS} capas, {REG_S} s (en la misma Mac, sin red de por medio). Al final dice la IP de esa Mac en su red local y las dos líneas para la Jetson."),
        jet("m4 registro", "bash mac/registro.sh subir",
            "En tu Mac. ≈ 10–30 s (baja <code>registry:3</code> la primera vez). Lo que deberías ver: «codigo 0», el manifiesto con sus capas y, en <code>### jetson</code>, <b>tu</b> <code>ip_mac</code> y las dos líneas para la Jetson: anótalas, el paso 6 las usa.", donde="mac-jetson"),
        cmd(pj("actualizacion construir", ['"$0"'], ["~/dojo-b5/contexto-actualizacion"]), J("actualizacion construir"),
            f"REAL. Una actualización de solo código: el mismo contexto con una línea más en <code>arranque.py</code> (una copia en <code>~/dojo-b5/contexto-actualizacion</code>). Otra huella ({H2}), 4 pasos de la caché y {S_ACT} s."),
        cmd(pj("actualizacion registro", ['"$0"'], [H2]), J("actualizacion registro"),
            f"REAL. El push de la actualización: {ACT_YA} capas ya estaban en el registro y sube <b>una</b> (la del código), en {ACT_REG_S} s."),
        cmd(ORDEN_CMD, J("orden de capas"),
            f"REAL. El experimento: el Dockerfile con el modelo <b>después</b> del código, y un cambio de una línea en el código. El push vuelve a mandar la capa del modelo ({mil(ORDEN_B)} bytes comprimidos) para mandar lo mismo otra vez."),
        cmd(SH("p4 registro"), L("p4 registro"), "Lo mismo, contado en las capturas REALES del kit."),
        cmd("python3 pipeline/imagen.py", L("p4 viaje")),
        cmd("cat imagen.md", L("p4 md")),
        cmd(f"{V} imagen", L("p4 verificar")),
    ],
    verifica=f"<code>verificar.py imagen</code> en verde: la REAL sin problemas, las variantes atrapadas, y la tuya con {GZ_MB} MB la primera vez y {CODIGO_KB} KB por actualización.",
    ojo="El registro de tu Mac es para tu red local: no tiene TLS ni usuarios. No lo abras a internet. Y la IP de tu Mac puede cambiar si el router le da otra: si un día la Jetson no lo encuentra, revisa <code>ip_mac</code> en <code>entrada/registro.txt</code>.",
    en_pagina={"conceptos": ["save-load", "registro"], "precalculos": ["viaje", "orden"]}))

G.append(dict(n=5, id="viejo", titulo="El Docker viejo de la Jetson, probado en tu Mac (REAL)",
    objetivo="Ver en un Docker 20.10 lo que hará la Jetson: load, run sin GPU, --runtime nvidia sin el runtime, pull sin y con insecure-registries, el SIGHUP, y la imagen reconstruida desde tu copia de la base sin nvcr.io.",
    conceptos=["copia-base", "registro", "digest"],
    explica=f"La Jetson trae un Docker de 2022 (la 20.10; la versión exacta la lee <code>preparar.sh</code>). Tu Mac trae uno de hoy ({DOCKER_MAC}). Para no descubrir las diferencias en la Jetson, <code>mac/viejo.sh</code> levanta <code>{CASO['DOCKER_VIEJO']}</code> (Docker dentro de Docker) con el <code>daemon.json</code> de fábrica de JetPack y <b>sin poder llegar a nvcr.io</b>, y prueba: "
            "cargar tu imagen (mismo ID que en tu Mac), arrancarla (código 3: no hay GPU), <code>--runtime nvidia</code> (el runtime está declarado en <code>daemon.json</code> pero no instalado: falla), jalar de tu registro sin declararlo (falla: Docker solo habla HTTPS) y con <code>daemon_json.py</code> + <code>SIGHUP</code> (funciona, y el contenedor que corría sigue vivo). "
            "Al final, lo más importante para dentro de unos años: borra todo, carga <b>tu copia de la base</b> y reconstruye. Por digest falla (Docker quiere bajarla de <code>nvcr.io</code> para confirmar el digest, porque una imagen cargada con <code>docker load</code> no trae el digest del registro); por tag pasa. "
            f"Todo esto es {VIEJO_NOTA}.",
    codigo=[archivo("jetson/daemon_json.py", "python", "Viene en el kit: corre en la Jetson con sudo. Fusiona (nunca sobrescribe), guarda respaldo, escribe atómico y se niega a escribir si el cambio quitaría algo.", base=KIT)],
    comandos=[
        cont(f"bash mac/viejo.sh --base ~/dojo-b5/respaldo/l4t-base-r32.7.1-arm64.tar.gz --actualizacion {H2}", J("viejo"),
             f"{VIEJO_NOTA}. ≈ 3–5 min. Cada línea de códigos es una prueba; el detalle queda en <code>entrada/viejo.txt</code>. <code>--actualizacion</code> jala también la actualización del paso 4."),
        cmd(SH("p5 viejo"), L("p5 viejo"), f"La captura REAL que trae el kit. El load: {LOAD_S} s a {LOAD_MBS} MB/s (dentro de la misma Mac). <code>--runtime nvidia</code>: «executable file not found», código 127. El pull sin <code>insecure-registries</code>: «http: server gave HTTP response to HTTPS client». Después del SIGHUP: el registro aceptado y el contenedor de prueba sigue corriendo."),
        cmd(SH("p5 jalar"), L("p5 jalar"), f"REAL. El pull después del SIGHUP: {JALAR_S} s. La actualización del paso 4 bajó en {ACTUALIZAR_S} s, con {YA_EXISTEN} capas «Already exists»."),
        cmd(SH("p5 base"), L("p5 base"), f"REAL. Tu copia de la base cargada en un Docker sin imágenes; por digest, el build falla sin <code>nvcr.io</code>; por tag pasa ({POR_TAG_S} s) y la imagen restaurada para con su código 3, como la original."),
        cmd(SH("p5 daemon_json"), L("p5 daemon_json"), f"<code>daemon_json.py</code> sobre una copia del <code>daemon.json</code> de fábrica en una carpeta temporal (<code>$T</code>): agrega tu registro y deja <code>runtimes.nvidia</code> como estaba, con un respaldo fechado. La IP es la de la Mac de prueba; la tuya sale en <code>entrada/registro.txt</code>."),
        cmd(f"{V} mac", L("p5 verificar")),
        jet("m5 viejo", "bash mac/viejo.sh --base ~/dojo-b5/respaldo/l4t-base-r32.7.1-arm64.tar.gz",
            "En tu Mac. ≈ 1–5 min (apt y pip bajan de internet al reconstruir). Lo que deberías ver: «cliente 20.10.21 … servidor 20.10.21», «igual si», los códigos 3, 127, 1 y 0 en ese orden, «sigue running», el build por digest con código 1 y el de tag con 0, y «✓ entrada/viejo.txt».", donde="mac-jetson"),
    ],
    verifica="<code>verificar.py mac</code> en verde: construir (arm64), el «### alto» 3 de la Mac, <code>--runtime nvidia</code> → 125, la copia de la base, el registro y el Docker 20.10 (load, run, pull con y sin <code>insecure-registries</code>, SIGHUP).",
    ojo="El Docker de prueba no tiene GPU ni el runtime de NVIDIA instalado: lo que prueba es Docker (load, pull, daemon.json, SIGHUP, la base restaurada), no la GPU. La GPU se prueba en la Jetson (pasos 6 y 7).",
    en_pagina={"conceptos": ["copia-base"]}))

G.append(dict(n=6, id="jetson", titulo="A la Jetson: preparar, mandar, tu registro y la GPU dentro del contenedor",
    objetivo="Llevar los scripts, revisar el Docker de la Jetson, mandarle la imagen sin registro, agregar tu registro a su daemon.json, jalar, y ver que --runtime nvidia monta TensorRT y la GPU.",
    conceptos=["nvidia-visible", "save-load", "registro"],
    explica="Ahora la Jetson. <code>mac/llevar.sh</code> lleva los scripts de <code>jetson/</code> y la decisión de la estación 4 a <code>~/dojo/contenedor/</code>. <code>preparar.sh</code> solo revisa: Docker, el runtime <code>nvidia</code>, tu usuario en el grupo <code>docker</code>, los <code>.csv</code>, la cámara y el disco. <code>j1 docker</code> lee lo que la Jetson tiene de verdad: su versión de Docker y sus <code>.csv</code> reales. "
            "La primera vez la imagen va <b>sin registro</b> (<code>mac/mandar.sh</code>: <code>save | gzip | ssh | load</code>) y compara el ID allá con el de tu Mac. Después, tu registro: <code>daemon_json.py</code> lo agrega a <code>/etc/docker/daemon.json</code> fusionando, <code>SIGHUP</code> recarga Docker, y <code>jalar.sh</code> baja la imagen (ya tiene las capas: «Already exists»). "
            "Por último, la prueba de la GPU: un contenedor con <code>--runtime nvidia</code> que solo mira. Si el runtime montó todo, dentro se ven los <code>/dev</code> de la GPU, <code>libnvinfer.so.8</code> y <code>libcudart</code> (que la imagen no trae) y <code>import tensorrt</code> funciona. Eso pasa solo porque la imagen trae <code>NVIDIA_VISIBLE_DEVICES=all</code>.",
    codigo=[],
    comandos=[
        jet("m6 llevar", "bash mac/llevar.sh",
            "En tu Mac, con la Jetson prendida. Segundos. Lo que deberías ver: lo que viaja (≈ 56K, 9 archivos) y «✓ en jetson-dojo:~/dojo/contenedor/».", donde="mac-jetson"),
        cont("bash mac/llevar.sh --local /tmp/dojo-prueba", J("falsa llevar"), "La misma ida, a una carpeta de tu Mac en lugar de la Jetson (así se probó el kit): lo que viaja."),
        jet("j1 preparar", f"{SSH} 'bash ~/dojo/contenedor/preparar.sh'",
            "En la Jetson. ≈ 5 s; no cambia nada. Lo que deberías ver: una línea ✓ por cosa (la versión de Docker, el runtime <code>nvidia</code>, tu usuario en <code>docker</code>, los <code>.csv</code> con sus líneas, <code>nvargus-daemon</code>, la estación 3, el disco) y «problemas 0». Si una dice ✗, trae su arreglo."),
        cmd("sed -n '/^### revisar/,/^### fin/p' entrada/preparar.txt", L("p6 preparar"), f"{MUESTRA}."),
        jet("j1 docker", f"{SSH} 'docker version; docker info 2>/dev/null | grep -iE \"runtimes|default runtime|cgroup|storage driver|insecure\" ; ls -la /etc/nvidia-container-runtime/host-files-for-container.d/; wc -l /etc/nvidia-container-runtime/host-files-for-container.d/*.csv; cat /etc/nvidia-container-runtime/host-files-for-container.d/{{cuda,cudnn,tensorrt,visionworks}}.csv; cat /etc/docker/daemon.json; dpkg -l | grep -E \"nvidia-container|nvidia-docker|docker.io\" | cut -c1-90'",
            "En la Jetson. Segundos; solo lee. Lo que deberías ver: la versión de Docker (20.10.algo), <code>Runtimes: … nvidia runc</code> y <code>Default Runtime: runc</code>, cgroup v1, los <code>.csv</code> con sus líneas (el kit supone 217 en <code>l4t.csv</code>), <code>daemon.json</code> con <code>runtimes.nvidia</code> y los paquetes <code>nvidia-container-*</code> y <code>nvidia-docker2</code>. Con esto se confirman los <code>.csv</code> que el kit reconstruyó."),
        jet("m7 mandar", "bash mac/mandar.sh",
            f"En tu Mac. Minutos (la microSD de la Jetson es lenta para escribir). Lo que deberías ver: «Loaded image: dojo/banda:…», los segundos y los MB/s, y «igual si» (el mismo ID allá que en tu Mac). La muestra del kit dice {MANDAR_S} s a {MANDAR_MBS} MB/s: no es de ninguna Jetson.", donde="mac-jetson"),
        jet("j2 daemon-json", "ssh -t jetson-dojo 'sudo python3 ~/dojo/contenedor/daemon_json.py --agregar <ip_mac>:5005 && sudo pkill -SIGHUP dockerd && sleep 2 && docker info 2>/dev/null | grep -A3 -iE \"runtimes|insecure\"'",
            "En la Jetson, con sudo (te pide la contraseña). Segundos. <code>&lt;ip_mac&gt;</code> es la de tu <code>entrada/registro.txt</code>. Lo que deberías ver: el <code>daemon.json</code> de después con <code>runtimes.nvidia</code> <b>y</b> tu registro, el respaldo fechado, y <code>Insecure Registries:</code> con tu registro y <code>127.0.0.0/8</code>."),
        jet("j2 jalar", f"{SSH} 'bash ~/dojo/contenedor/jalar.sh <ip_mac>:5005/dojo/banda:<huella>'",
            f"En la Jetson. ≈ 1–3 min. La línea exacta está en tu <code>entrada/registro.txt</code> (<code>### jetson</code>). Lo que deberías ver: capas «Already exists» (ya llegaron con <code>mandar</code>), el digest y «codigo 0». La muestra dice {JALAR_J} s."),
        jet("j3 nvidia", f"{SSH} 'docker run --rm --runtime nvidia --entrypoint sh dojo/banda:<huella> -c \"env | grep NVIDIA; ls /dev/nvhost-ctrl-gpu /dev/nvmap; ls /usr/lib/aarch64-linux-gnu/libnvinfer.so.8* /usr/local/cuda-10.2/lib64/libcudart.so*; python3 -c \\\"import tensorrt; print(tensorrt.__version__)\\\"; cat /proc/device-tree/model; echo; ls /sys/firmware\"'",
            "En la Jetson. ≈ 5 s. Un contenedor que solo mira. Lo que deberías ver: <code>NVIDIA_VISIBLE_DEVICES=all</code>, los dos <code>/dev</code>, <code>libnvinfer.so.8…</code> y <code>libcudart.so…</code> (montados por el runtime: la imagen no los trae), <code>8.2.1.…</code> de TensorRT, y qué pasa con <code>/proc/device-tree/model</code> (el kit supone que Docker lo esconde: por eso pasa <code>DOJO_TARJETA</code>)."),
    ],
    verifica="<code>preparar.sh</code> con «problemas 0», la imagen en la Jetson con el mismo ID que en tu Mac, tu registro en <code>Insecure Registries</code> sin perder el runtime <code>nvidia</code>, y TensorRT importándose dentro del contenedor.",
    ojo="En la Jetson no se instala nada (ni <code>apt</code>, ni otro Docker) y <code>daemon.json</code> solo se toca con <code>daemon_json.py</code>; nada de <code>default-runtime</code>. Si algo quedó mal: <code>ssh -t jetson-dojo 'sudo python3 ~/dojo/contenedor/daemon_json.py --deshacer && sudo pkill -SIGHUP dockerd'</code>.",
    en_pagina={"conceptos": ["nvidia-visible"]}))

G.append(dict(n=7, id="arranques", titulo="Los arranques: construye una vez, reusa siempre",
    objetivo="Los tres arranques en la Jetson (volumen vacío, el mismo otra vez, sin runtime); leer() y comparar().",
    conceptos=["volumen", "llave", "atomica"],
    explica="<code>arranques.sh</code> vacía el volumen <code>dojo-motores</code> a propósito (para medir una Jetson nueva) y corre la banda tres veces con <code>correr.sh</code>: el <code>docker run</code> completo (<code>--runtime nvidia</code>, el volumen en <code>/motores</code>, el socket de la cámara, <code>DOJO_TARJETA</code>). "
            "<b>Arranque 1</b>: <code>arranque.py</code> calcula la <b>llave</b> del engine (una huella de todo lo que lo cambia), no encuentra ninguno con esa llave, revisa que haya memoria para construir, lo construye con TensorRT (minutos), lo escribe <b>atómico</b> en el volumen y arranca la cámara. <b>Arranque 2</b>: la misma llave, el engine ya está: lo carga en segundos. <b>Sin runtime</b>: no llega CUDA ni TensorRT y se detiene con el código 3. "
            "En tu Mac escribes <code>leer()</code> (una captura de <code>correr.sh</code> a un diccionario) y <code>comparar()</code> (que el primero construya, el segundo reuse en ≤ 30 s, y el de sin runtime pare con 3).",
    codigo=[{"lang": "python", "path": "pipeline/arranques.py", "code": code("pipeline/arranques.py"), "nota": "<code>leer()</code> y <code>comparar()</code> son tuyas; lo demás viene hecho."},
            {"lang": "python", "path": "imagen/arranque.py", "code": funciones("imagen/arranque.py", ["llave_engine", "escribir_atomico"], base=KIT), "nota": "Viene en el kit (corre dentro del contenedor, Python 3.6): la llave y la escritura atómica."}],
    comandos=[
        jet("j3 arranques", "ssh -t jetson-dojo 'bash ~/dojo/contenedor/arranques.sh'",
            "En la Jetson. ≈ 10–15 min: el primero construye el engine. Usa la cámara (que nada más la tenga abierta). A la mitad, en otra terminal: <code>ssh jetson-dojo 'docker ps; docker stats --no-stream banda'</code> (pégalo también). Lo que deberías ver: «engine construido» con sus segundos, luego «engine reusado» con <code>s_arranque</code> de segundos, luego «codigo 3», y «✓ capturas/arranque-1.txt, arranque-2.txt, arranque-sin-runtime.txt»."),
        cont(f"{FALSA_ENV} \\\n  bash /tmp/dojo-prueba/contenedor/arranques.sh --segundos 4", J("falsa arranques"),
             f"En tu Mac, {FALSA}. Por eso el engine «se construye» en 3 s y la cámara da 29 FPS: es la forma de la captura, no la Jetson."),
        cmd("grep -n \"^### \" entrada/arranque-1.txt", L("p6 secciones"), f"Las secciones de una captura de <code>correr.sh</code> ({MUESTRA})."),
        cmd(SH("p6 engine"), L("p6 engine"), f"La sección <code>### engine</code> de los dos arranques (MUESTRAS): la llave, el volumen vacío, la memoria para construir ({NECESITA} MiB), los segundos; y en el segundo, «reusado»."),
        cmd(SH("p6 sin-runtime"), L("p6 sin-runtime"), "Sin <code>--runtime nvidia</code> (MUESTRA): ni los <code>/dev</code> de la GPU, ni <code>libcudart</code>, ni TensorRT. El volumen sí está: el engine de antes sigue ahí."),
        cmd(PY("p6 leer"), L("p6 leer"), "Tus <code>leer()</code> y <code>comparar()</code> con las cuatro capturas (tres MUESTRAS y la REAL de la Mac), y con una variante: el segundo arranque sin volumen."),
        cmd("python3 pipeline/arranques.py", L("p6 arranques")),
        cmd("cat arranques.md", L("p6 md")),
        cmd(f"{V} arranques", L("p6 verificar")),
    ],
    verifica=f"<code>verificar.py arranques</code> en verde: con las muestras, el primero construye ({S_ARR1} s), el segundo reusa ({S_ARR2} s, ≤ {CASO['ARRANQUE_REUSO_MAX_S']}) y sin runtime para con el 3; y la variante sin volumen, atrapada.",
    ojo="<code>arranques.sh</code> borra el engine del volumen para medir el primer arranque: si lo corres otra vez, vuelve a construir (minutos). Y la cámara es de un proceso a la vez: con la banda en su contenedor, nada de <code>camara.py</code> en otra terminal (<code>docker stop banda</code> primero).",
    en_pagina={"conceptos": ["volumen", "llave", "atomica"], "precalculos": ["arranque"]}))

G.append(dict(n=8, id="contenedor", titulo="El sobrecosto y el límite de memoria",
    objetivo="Los mismos 60 s de cámara fuera y dentro del contenedor; sobrecosto() y limite(); decision.json para las estaciones 6 y 7.",
    conceptos=["cgroup", "imagen-contenedor"],
    explica="¿El contenedor le cuesta algo a la banda? <code>sobrecosto.sh</code> corre los mismos 60 s de cámara <b>fuera</b> (la estación 3 tal cual) y <b>dentro</b> (con <code>correr.sh</code> y un límite de prueba de 1,536 MB), con el mismo lector y la misma orden, y <code>muestrear.py</code> anota cada segundo MemAvailable, la memoria de la GPU (nvmap) y lo que usa el <b>cgroup</b> del contenedor. "
            "Un contenedor no es una máquina virtual: comparte el kernel, así que el sobrecosto debería ser casi cero. "
            "En tu Mac escribes <code>sobrecosto()</code> (FPS fuera contra dentro, el pico del cgroup, si hubo OOM) y <code>limite()</code>: el pico + el margen, en pasos de 64 MB, que quepa en lo libre de la estación 4. <code>contenedor.py</code> escribe <code>decision.json</code> con el <code>docker run</code> completo y <code>--memory</code>.",
    codigo=[{"lang": "python", "path": "pipeline/contenedor.py", "code": code("pipeline/contenedor.py"), "nota": "<code>sobrecosto()</code> y <code>limite()</code> son tuyas; lo demás viene hecho."}],
    comandos=[
        jet("j4 sobrecosto", "ssh -t jetson-dojo 'bash ~/dojo/contenedor/sobrecosto.sh'",
            "En la Jetson. ≈ 3 min. Lo que deberías ver: los 60 s fuera con sus FPS, los 60 s dentro con «engine reusado», sus FPS, «oom no» y el pico del cgroup, y «→ …/capturas/sobrecosto.txt»."),
        cont(f"{FALSA_ENV} DOJO_FUERA_CMD=\"<la cámara fuera, en otro contenedor>\" \\\n  bash /tmp/dojo-prueba/contenedor/sobrecosto.sh --segundos 4 --memoria 1536", J("falsa sobrecosto"),
             f"En tu Mac, {FALSA}. Los «?» son esperados: Docker Desktop no tiene nvmap y su cgroup es otro."),
        cmd(SH("p7 sobrecosto"), L("p7 sobrecosto"), f"{MUESTRA}: fuera {FPS_FUERA} FPS, dentro {FPS_DENTRO}; el cgroup llegó a {PICO} MB y la GPU tenía {NVMAP} MB."),
        cmd(PY("p7 sobrecosto-fn"), L("p7 sobrecosto-fn"), "Tus <code>sobrecosto()</code> y <code>limite()</code> con la muestra, con una variante (la prueba con <code>--memory 512m</code>: el kernel la mató, código 137) y con un límite que no cabe."),
        cmd("python3 pipeline/contenedor.py", L("p7 contenedor")),
        cmd("cat contenedor.md", L("p7 md")),
        cmd(f"{V} contenedor", L("p7 verificar")),
        cmd("cat decision.json", L("p8 decision"), "Con las MUESTRAS. Es lo que leen las estaciones 6 (la banda sin internet) y 7 (el modelo nuevo): la imagen y su ID, la base por digest, el volumen, la llave, y el <code>docker run</code> con <code>DOJO_TARJETA</code> y <code>--memory</code>."),
        jet("j4 cgroup", f"{SSH} 'docker volume ls; docker system df; ls /sys/fs/cgroup/memory/docker | head -3; grep -i nvmap /proc/meminfo; ls ~/dojo/contenedor/capturas'",
            "En la Jetson. Segundos; solo lee. Lo que deberías ver: el volumen <code>dojo-motores</code>, cuánto ocupan las imágenes y los volúmenes, que el cgroup de memoria es v1 (<code>/sys/fs/cgroup/memory/docker</code> existe), <code>NvMapMemUsed</code> y las capturas de esta estación."),
    ],
    verifica=f"<code>verificar.py contenedor</code> en verde: con las muestras, {FPS_FUERA} → {FPS_DENTRO} FPS ({PCT} %, ≤ {CASO['SOBRECOSTO_FPS_MAX_PCT']}), límite {LIMITE} MB que cabe; y la variante OOM, atrapada.",
    ojo=f"El límite es para la banda corriendo con su engine ya hecho. Construir el engine pide mucho más: con la muestra, el cgroup del primer arranque llegó a {A1_PICO} MB, arriba de {LIMITE}. <code>arranque.py</code> lo revisa antes de construir (pide {NECESITA} MiB) y, si no cabe, se detiene con el código 6 y dice qué hacer: construir una vez sin límite (<code>correr.sh --solo-engine</code>) y luego correr con el límite.",
    en_pagina={"conceptos": ["cgroup"], "precalculos": ["limite"]}))

G.append(dict(n=9, id="listo", titulo="Tus capturas: traerlas y rehacer la decisión",
    objetivo="traer.sh las capturas de tu Jetson; imagen, arranques y contenedor con ellas; verificar.py completo, sin MUESTRAS.",
    conceptos=["imagen-contenedor"],
    explica="Con tus capturas: <code>traer.sh</code> las copia de <code>~/dojo/contenedor/capturas/</code> a <code>entrada/</code> (las de muestra se van a <code>entrada/anteriores/</code>, nunca se borran) y se rehace todo en orden: <code>imagen.py</code>, <code>arranques.py</code> y <code>contenedor.py</code>. <code>verificar.py</code> revisa que cada captura sea de tu imagen y tu ONNX, y que <code>decision.json</code> salga de lo de hoy.",
    codigo=[],
    comandos=[
        jet("m8 traer", "bash mac/traer.sh", "En tu Mac. Segundos. Lo que deberías ver: una línea por captura y «✓ … archivos en entrada/ (las anteriores, en entrada/anteriores/)».", donde="mac-jetson"),
        jet("m8 verificar", "python3 pipeline/imagen.py && python3 pipeline/arranques.py && python3 pipeline/contenedor.py && python3 verificar.py",
            "En tu Mac, con tus capturas: los 8 checks, y <code>listo</code> sin «MUESTRAS».", donde="mac-jetson"),
        cmd(f"{V}", L("final verificar"), "Con las MUESTRAS de la Jetson en <code>entrada/</code> (y lo REAL de la Mac): todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> 8/8 con tus capturas: <code>listo</code> dice tu imagen, tu primer arranque y el de reuso, tu <code>--memory</code>, tu sobrecosto y cómo llegó la imagen, sin «MUESTRAS».",
    ojo="Si falta una captura, se corre ese script solo; los demás no se repiten. Y <code>arranques.sh</code> vuelve a construir el engine: córrelo solo si de verdad falta un arranque.",
    en_pagina={}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas, <code>caso.env</code>, la imagen y los scripts de la Jetson y de la Mac no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu Mac, de tu Jetson o de una muestra, y dicho cuál: una muestra no es tu Jetson.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: Python, las muestras, las copias de la cámara, los .csv de JetPack y la decisión de la estación 4.", "check": "mundo"},
        {"n": 2, "objetivo": "La receta sana: la base por digest, nada de engine ni de CUDA, el volumen y el runtime en correr.sh, daemon.json fusionado y los scripts de la Jetson en Python 3.6.", "check": "scripts"},
        {"n": 3, "objetivo": "La imagen: arm64, la base del contrato, nada que no deba ir, y lo que viaja la primera vez contra una actualización de código.", "check": "imagen", "pista": "¿Qué trae tu imagen que la base no traía?"},
        {"n": 4, "objetivo": "Lo de la Mac: construir, los dos arranques en la Mac, tu copia de la base, el registro y el Docker 20.10.", "check": "mac", "pista": "¿Qué código da docker run --runtime nvidia en una máquina sin ese runtime?"},
        {"n": 5, "objetivo": "Las capturas de la Jetson completas, de la misma imagen y el mismo ONNX, con el runtime nvidia y daemon.json sano.", "check": "capturas"},
        {"n": 6, "objetivo": "Los arranques: el primero construye, el segundo reusa en segundos, y sin runtime para con su código.", "check": "arranques", "pista": "¿Qué dice en_el_volumen en el segundo arranque?"},
        {"n": 7, "objetivo": "El contenedor: el sobrecosto en FPS, el pico de memoria y el límite que cabe.", "check": "contenedor", "pista": "¿Qué pasó con la memoria del cgroup en la prueba de dentro?"},
        {"n": 8, "objetivo": "decision.json de lo de hoy, lista para las estaciones 6 y 7.", "check": "listo"},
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
    return "«" + num(r"\n  ✗ ([^\n]*)", "\n" + F(f"{id_} rehacer")) + "»"


e["fallas"] = [
    falla("engine-en-imagen", "volumen", "scripts",
          f"<code>verificar.py</code> dice: {sint('engine-en-imagen', 'scripts')}. Al rehacer <code>imagen.py</code>: {rehacer('engine-en-imagen')}",
          ["el modelo de la estación 4 cambió", "alguien metió en la imagen algo que es de una sola Jetson", "la base de NVIDIA trae un engine"],
          "Quitar el <code>COPY</code> del engine del Dockerfile, devolver <code>**/*.engine</code> a <code>.dockerignore</code> (con las muestras: el <code>imagen.json</code> de <code>entrada/anteriores/</code> de vuelta), construir e inspeccionar otra vez. Un engine es de una versión de TensorRT y una GPU (y una tarjeta): dentro de la imagen viaja a cada Jetson, pesa ≈ 49 MB en cada envío y, el día que una Jetson tenga otro TensorRT, no carga. Va en el volumen, con su llave: se construye una vez por Jetson."),
    falla("sin-digest", "digest", "scripts",
          f"<code>verificar.py</code> dice: {sint('sin-digest', 'scripts')}",
          ["NVIDIA cambió la imagen base", "el Dockerfile ya no amarra la base a un contenido", "caso.env tiene otra base"],
          f"Volver a <code>ARG BASE=nvcr.io/nvidia/l4t-base:r32.7.1@{DIGEST[:19]}…</code> (el <code>BASE_DIGEST</code> de <code>caso.env</code>). El tag es un nombre que se puede mover; el digest es el contenido. Con el digest, diez Jetson construidas en meses distintos tienen la misma base, y si alguien cambia la imagen del registro, Docker se niega a usarla en lugar de construir con otra sin avisar."),
    falla("amd64", "arquitectura", "imagen",
          f"<code>verificar.py imagen</code> dice: {sint('amd64', 'imagen')}. Al rehacer <code>imagen.py</code>: {rehacer('amd64')}",
          ["la imagen se construyó en otra máquina", "la base de NVIDIA cambió de arquitectura", "imagen.py lee mal la arquitectura"],
          "Construir otra vez con <code>--platform linux/arm64</code> (es lo que hace <code>mac/construir.sh</code>) e inspeccionar (con las muestras: el <code>imagen.json</code> de <code>entrada/anteriores/</code> de vuelta). La Jetson es aarch64: una imagen amd64 se carga sin quejarse y truena al arrancar con «exec format error» (deducción: la Mac emula amd64 y no se pudo ver). En una laptop Intel o en un CI de x86, el <code>--platform</code> no es opcional."),
    falla("sin-volumen", "volumen", "arranques",
          f"<code>verificar.py</code> dice: {sint('sin-volumen', 'scripts')}, y {sint('sin-volumen', 'arranques')}. Al rehacer <code>arranques.py</code>: {rehacer('sin-volumen')}",
          ["la llave del engine cambió entre arranques", "el engine no sobrevive al contenedor", "TensorRT no pudo leer el engine"],
          f"Volver a poner <code>-v \"$VOL:/motores\"</code> en <code>jetson/correr.sh</code>, llevarlo y correr los arranques otra vez (con las muestras: el <code>arranque-2.txt</code> de <code>entrada/anteriores/</code> de vuelta). Sin el volumen, <code>/motores</code> es un volumen nuevo y vacío en cada <code>docker run</code>: el engine se pierde con el contenedor y cada arranque construye otra vez ({S_ARR1} s con la muestra, en lugar de {S_ARR2})."),
    falla("daemon-json", "registro", "scripts",
          f"<code>verificar.py</code> dice: {sint('daemon-json', 'scripts')}",
          ["la Jetson no tiene el runtime de NVIDIA", "daemon_json.py ya no conserva lo que tenía el archivo", "falta el SIGHUP"],
          "Volver a <code>nuevo = json.loads(json.dumps(antes))</code> en <code>jetson/daemon_json.py</code>: empezar de una copia de lo que ya tiene <code>daemon.json</code> y solo agregar el registro. En JetPack ese archivo trae <code>runtimes.nvidia</code>, que puso <code>nvidia-docker2</code>: si se pierde, <code>--runtime nvidia</code> deja de existir y ningún contenedor ve la GPU. El script trae una segunda guarda que se niega a escribir un cambio que quita algo: por eso con la falla no rompe la Jetson, pero tampoco agrega tu registro."),
    falla("cuda-en-imagen", "csv-montaje", "scripts",
          f"<code>verificar.py</code> dice: {sint('cuda-en-imagen', 'scripts')}",
          ["a la imagen le falta CUDA", "el Dockerfile instala algo que el runtime ya monta desde la Jetson", "la base de NVIDIA cambió"],
          "Quitar <code>cuda-cudart-10-2</code> del <code>apt-get</code> del Dockerfile y construir otra vez. En JetPack 4 el runtime de NVIDIA monta CUDA, cuDNN y TensorRT desde la Jetson, según sus <code>.csv</code> (<code>cuda.csv</code> monta la carpeta entera <code>/usr/local/cuda-10.2</code>). Instalarla dentro pesa de más y choca con lo que se monta encima. El «no encuentra libcudart» de la Mac era el síntoma correcto: no hay GPU, y el arreglo es <code>--runtime nvidia</code> en la Jetson."),
    falla("memoria-corta", "cgroup", "contenedor",
          f"<code>verificar.py contenedor</code> dice: {sint('memoria-corta', 'contenedor')}. Al rehacer <code>contenedor.py</code>: {rehacer('memoria-corta')}",
          ["la banda tiene una fuga de memoria", "el límite de prueba quedó abajo de lo que la banda usa", "la Jetson se quedó sin memoria"],
          f"Volver a <code>MEMORIA_PRUEBA_MB=1536</code> en <code>caso.env</code> y correr <code>sobrecosto.sh</code> otra vez (con las muestras: la captura de <code>entrada/anteriores/</code> de vuelta). El cgroup de la banda llega a ≈ {PICO} MB con la muestra (Python, numpy, TensorRT y los búferes de la cámara): con 512 el kernel la mata a los segundos (código 137 = 128 + 9, SIGKILL). El límite se mide primero (con holgura) y se calcula después, del pico."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Una imagen para linux/arm64 construida en tu Mac, con la base por digest y sin CUDA, TensorRT ni engine dentro.",
    "Tu copia de la imagen base, y la prueba de que se puede reconstruir sin nvcr.io.",
    "Dos formas de llevarla a la Jetson (save por SSH y tu registro), y una actualización de código que manda una sola capa.",
    "El daemon.json de la Jetson con tu registro, sin perder el runtime de NVIDIA, y TensorRT montado dentro del contenedor.",
    "El engine construido una vez en un volumen con su llave, y reusado en segundos en cada arranque.",
    "decision.json: la imagen, el docker run y el límite de memoria que se llevan las estaciones 6 y 7.",
]

e["repaso"] = {
    "memo": "<b>La imagen es la receta; el contenedor, el proceso.</b> Se construye en la Mac para <code>linux/arm64</code> (la Jetson es aarch64), con la base por digest. "
            "En JetPack 4, CUDA, cuDNN y TensorRT no van dentro: <code>--runtime nvidia</code> los monta desde la Jetson según sus <code>.csv</code>, si la imagen trae <code>NVIDIA_VISIBLE_DEVICES</code>. "
            "El engine tampoco: se construye en el primer arranque y vive en un volumen, con una llave de todo lo que lo cambia, escrito atómico. "
            "Las capas van de lo que menos cambia a lo que más: una actualización de código es una capa de KB. "
            "<code>daemon.json</code> se fusiona, nunca se sobrescribe, y se recarga con SIGHUP. Y el límite de memoria se mide, no se adivina: el pico del cgroup más un margen.",
    "trampa": "Lo que parece cierto y no lo es: que Docker corre igual en cualquier arquitectura, que «código 0» quiere decir que la imagen sirve, que un tag fija una versión, que hay que instalar CUDA en la imagen de la Jetson, que el engine conviene traerlo hecho, que --gpus all sirve en la Jetson con JetPack 4, que daemon.json se puede escribir de cero, que Docker reinicia solo un contenedor unhealthy, que la memoria de la GPU cuenta contra --memory (por medir) y que un contenedor es una máquina virtual.",
    "entrevista": [
        {"q": "Tienes que desplegar un modelo en diez Jetson desde tu laptop. ¿Cómo armas la imagen?", "a": "La construyo para linux/arm64 con buildx (nativo si mi máquina es ARM, emulado si no), partiendo de la base de NVIDIA para esa versión de JetPack, pedida por digest. En JetPack 4 no meto CUDA ni TensorRT: el runtime de NVIDIA los monta desde la Jetson. Ordeno las capas de lo que menos cambia a lo que más (sistema, dependencias, modelo, código) para que una actualización de código sea una capa pequeña, y la distribuyo con un registro: cada Jetson baja solo lo que le falta."},
        {"q": "¿Pondrías el engine de TensorRT dentro de la imagen?", "a": "No: un engine es de una versión de TensorRT y una GPU concretas, y pesa en cada envío. Lo construyo en el primer arranque en cada dispositivo y lo guardo en un volumen con una llave (el hash del ONNX, la versión de TensorRT, la GPU, la precisión y la entrada), escrito de forma atómica. Los siguientes arranques lo reusan en segundos; si cambia algo de la llave, se reconstruye solo."},
        {"q": "Tu contenedor no ve la GPU en la Jetson. ¿Qué revisas?", "a": "Que corra con --runtime nvidia (en JetPack 4 no es --gpus), que docker info liste el runtime nvidia, que la imagen tenga NVIDIA_VISIBLE_DEVICES (sin ella el hook no monta nada), y que los .csv de host-files-for-container.d existan y sus rutas estén en la Jetson. Dentro, miro los /dev de la GPU, libcudart, libnvinfer e import tensorrt."},
        {"q": "Necesitas un registro sin TLS en una red local. ¿Qué cambias en los dispositivos?", "a": "Lo agrego a insecure-registries de /etc/docker/daemon.json fusionando con lo que ya tiene (en Jetson ahí está el runtime de NVIDIA), con respaldo, y recargo con SIGHUP a dockerd, que no detiene los contenedores. Lo pruebo antes en la misma versión de Docker. Y el registro sin TLS solo vive en la red local; para algo expuesto, TLS y autenticación."},
        {"q": "¿Cómo eliges el límite de memoria de un contenedor en un dispositivo con 4 GB?", "a": "Lo mido: corro la carga real con un límite holgado y anoto el pico del cgroup; el límite es ese pico más un margen, redondeado, y reviso que quepa en lo que el sistema deja libre. Cuidado con dos cosas: en una Jetson la memoria de la GPU probablemente no se cobra al cgroup (hay que medirla aparte), y construir un engine pide mucho más que correrlo, así que esa construcción va sin el límite de la carga normal."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/borde-contenedor/CLAUDE.md",
    "guiado": "content/estaciones/borde-contenedor/prompts/guiado.md",
    "solo": "content/estaciones/borde-contenedor/prompts/solo.md",
    "romper_ayuda": "content/estaciones/borde-contenedor/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/borde-contenedor/prompts/romper-solo.md",
}

texto = json.dumps(e, ensure_ascii=False, indent=2) + "\n"
for prohibido in ("/private/tmp", "/var/folders", "/Users/", "claude-501", "scratchpad", "host 192"):
    assert prohibido not in texto, prohibido
assert not re.search(r"\b" + re.escape(USUARIO) + r"\b", texto), "el usuario de la máquina de prueba"
(APP / "content/estaciones/borde-contenedor.json").write_text(texto)
pendientes = [x for g in G for x in g["comandos"] if x["donde"] in ("jetson", "mac-jetson") and x["salida"] is None]
print("ok", len(texto), "· salidas pendientes de la Jetson:", len(pendientes), "·", ", ".join(SECCIONES_JETSON))
