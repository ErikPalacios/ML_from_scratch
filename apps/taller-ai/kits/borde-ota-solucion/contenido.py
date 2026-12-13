"""Arma content/estaciones/borde-ota.json con las salidas reales de probar.sh, probar-fallas.sh y las pruebas de la Mac.

    DOJO_A4=~/dojo-a4 bash probar.sh /ruta/b7 && bash probar-fallas.sh /ruta/b7   # deja /ruta/b7.log y /ruta/b7-fallas.log
    (y las capturas REALES de mac/probar-py36.sh y mac/probar-rollback.sh: /ruta/b7-py36.log y /ruta/b7-rollback.log)
    python3 contenido.py /ruta/b7        # lee /ruta/b7.log, -fallas.log, -py36.log, -rollback.log y -jetson.log

Los logs no viven en el repo (como en las estaciones 5 y 6): se pasan por la carpeta. Los de la corrida con la que se escribió la
página están en la carpeta de notas de la sesión como b7-probar.log, b7-probar-fallas.log, b7-probar-py36.log,
b7-probar-rollback.log y b7-probar-jetson.log, así que ahí se corre `python3 contenido.py "<notas>/b7-probar"`. Lo que la página
muestra de las capturas del kit (entrada/*.txt) se lee del kit mismo con sed_n(), que hace lo mismo que el
`sed -n '/^### a/,/^### b/p'` que dice el comando.

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs (o de una captura del kit, con el
comando que la imprime), el código de cada paso sale de los archivos de esta solución o del kit, y las cifras del texto se leen
de los logs con num(). Tres clases de salida, y la página dice cuál es cuál:

- REAL de la Mac («donde: mac»): lo que corrió con el Python de la Mac (verificar.py, pipeline/, probar-ranuras.sh, el
  campo simulado y el reentreno corto en MPS con el .venv de la estación 4 de «Tu GPU en casa»).
- REAL en un contenedor de la Mac («donde: contenedor»): mac/probar-py36.sh (Python 3.6.9 y numpy 1.13.3 en la imagen de la
  estación, 3.6.15 en python:3.6-slim) y mac/probar-rollback.sh (la imagen de la estación con engines FALSOS, 5 escenarios).
  Es real, pero no es la Jetson: sin GPU, sin TensorRT, sin cámara.
- MUESTRA de la Jetson y de la laptop: las capturas de entrada/ que el kit trae (preparar, jalar, servicio, adoptar, instalar,
  construir-b, sombra-iniciar, evaluar, promover, vigilancia, historial y reentreno). Forma exacta, números plausibles; las
  cifras de la sombra (−1.4 ± 0.9 pt, acuerdo 0.986) son ilustrativas. El texto lo dice.
- Lo del equipo del dueño («donde: jetson», «mac-jetson» o «propia»): sale de corridas/jetson.log o queda null («Salida
  pendiente») hasta que el dueño corra la hoja de la fase B7. Nunca se inventa.

Rutas: limpia() cambia las carpetas de la prueba (el scratchpad, $TMPDIR, el home, el usuario y el nombre de la Mac) por las que
vería la persona (~/dojo-b7/borde-ota para el kit, ~/dojo-b7 para el campo, el reentreno y los paquetes, ~/dojo-a4 para la
estación 4, host tu-mac). Al final se revisa que no quede ninguna.
"""
import ast
import getpass
import json
import math
import re
import sys
from pathlib import Path

if len(sys.argv) < 2:
    sys.exit("uso: python3 contenido.py <carpeta de probar.sh>   (lee <carpeta>.log, -fallas.log, -py36.log, -rollback.log y -jetson.log)")
CARPETA = Path(sys.argv[1])
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-ota"
APP = SOL.parent.parent
USUARIO = getpass.getuser()
TMP = r"/private/tmp/claude-\d+/s/\d+/scratchpad"


def limpia(t: str) -> str:
    """Las rutas de las pruebas y el usuario y el nombre de la máquina de prueba, como los vería la persona (ver el docstring)."""
    t = re.sub(TMP + r"/b7p-b7", "~/dojo-b7", t)
    t = re.sub(TMP + r"/b7p\b", "~/dojo-b7/borde-ota", t)
    t = re.sub(TMP + r"/p1\b", "~/dojo-a4", t)
    t = re.sub(TMP + r"/corrida-jetson", "~/dojo-b7/corrida-jetson", t)
    t = re.sub(r"/private/tmp/claude-\d+/[\w./-]+", "~/dojo-b7/tmp", t)
    t = re.sub(r"/var/folders/[\w/]+?/T/tmp\.\w+", "$TMPDIR/tmp.XXXXXXXXXX", t)
    t = re.sub(re.escape(str(APP)) + r"/kits/borde-ota(-solucion/reales)?", "~/dojo-b7/borde-ota", t)
    t = t.replace(str(Path.home()), "~")
    t = re.sub(r"(\| host )(?!jetson-dojo|laptop-dojo|tu-mac)\S+", r"\1tu-mac", t)
    return re.sub(r"\b" + re.escape(USUARIO) + r"\b", "tu-usuario", t)


def leer_log(sufijo: str) -> str:
    p = Path(f"{CARPETA}{sufijo}.log")
    if not p.exists():
        sys.exit(f"no está {p}")
    return limpia(p.read_text())


LOG, LOGF = leer_log(""), leer_log("-fallas")
LOGJ, LOGR, LOGJET = leer_log("-py36"), leer_log("-rollback"), leer_log("-jetson")
PROBAR = (SOL / "probar.sh").read_text()
PROBAR_F = (SOL / "probar-fallas.sh").read_text()


def L(nombre: str, log: str = None, filtro=None, max_lineas=None, sin=None) -> str:
    """Una sección «### nombre» del log. Los scripts de prueba ponen dos espacios delante de los «### » de la salida (para que
    en el .log solo sus secciones empiecen en la columna 0): aquí se quitan, porque en la terminal salen sin ellos. Las líneas
    «[código N]» las agrega el script de prueba (no las imprime el comando): fuera; la nota del comando dice el código."""
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### |\Z)", log, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    lineas = [re.sub(r"^  ### ", "### ", l) for l in m.group(1).rstrip("\n").splitlines()]
    lineas = [l for l in lineas if not re.fullmatch(r"\[código \d+\]", l)]
    while lineas and not lineas[0].strip():
        lineas.pop(0)
    if filtro:
        lineas = [l for l in lineas if re.search(filtro, l)]
    if sin:
        lineas = [l for l in lineas if not re.search(sin, l)]
    if max_lineas:
        lineas = lineas[:max_lineas]
    while lineas and not lineas[-1].strip():
        lineas.pop()
    return "\n".join(lineas).rstrip()


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def PY(nombre: str) -> str:
    """Un precálculo de probar.sh (py "nombre" <<'PY' … PY), como se corre a mano: en la carpeta del kit, sin variables."""
    m = re.search(r'^py "' + re.escape(nombre) + r"\" <<'(\w+)'\n(.*?)\n\1$", PROBAR, re.S | re.M)
    if not m:
        sys.exit(f"no está el bloque «{nombre}» en probar.sh")
    return f"python3 - <<'EOF'\n{a_persona(m.group(2))}\nEOF"


def SH(nombre: str, fuente: str = PROBAR) -> str:
    """El cuerpo de un «paso "nombre" sh -c '…'» de un script de prueba, tal cual se pega en la terminal."""
    m = re.search(r'^paso "' + re.escape(nombre) + r"\" sh -c '([^']*)'", fuente, re.M)
    if m:
        return a_persona(m.group(1))
    m = re.search(r'^paso "' + re.escape(nombre) + r'" sh -c "((?:[^"\\]|\\.)*)"', fuente, re.M)
    if not m:
        sys.exit(f"no está «{nombre}» (sh -c) en el script")
    return a_persona(re.sub(r'\\([\\$"`])', r"\1", m.group(1)))       # entre comillas dobles: \" \$ \\ como los lee bash


def a_persona(code_: str) -> str:
    """Las variables de probar.sh por lo que escribe la persona: $DOJO_B7 → ~/dojo-b7, $PY → el Python de la estación 4."""
    code_ = code_.replace('os.environ["DOJO_B7"]', 'os.path.expanduser("~/dojo-b7")')
    code_ = re.sub(r'"\$DOJO_B7"', "~/dojo-b7", code_)
    code_ = re.sub(r'"\$DOJO_B7(/[^"]*)"', r"~/dojo-b7\1", code_)
    assert "DOJO_B7" not in code_ and "$PY" not in code_ and "$A4" not in code_, code_
    return code_


def sed_n(rel: str, desde: str, hasta: str) -> str:
    """Lo que imprime `sed -n '/^### desde/,/^### hasta/p' <rel>` sobre la captura del kit (las dos líneas de borde incluidas)."""
    out, dentro = [], False
    for l in (KIT / rel).read_text().splitlines():
        if not dentro and l == f"### {desde}":
            dentro = True
        if dentro:
            out.append(l)
            if l == f"### {hasta}" and len(out) > 1:
                break
    if not out:
        sys.exit(f"no está «### {desde}» en {rel}")
    return limpia("\n".join(out))


def code(rel: str, base: Path = SOL) -> str:
    return (base / rel).read_text().rstrip("\n")


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def cont(code_, salida, nota):
    """Lo que corrió en un contenedor de la Mac (probar-py36.sh, probar-rollback.sh): REAL, pero nunca es la Jetson."""
    return cmd(code_, salida, nota, donde="contenedor")


# La corrida del dueño: corridas/jetson.log, con una sección «### nombre» por comando (las de la hoja de la fase B7: m… en la
# Mac, l1 en la laptop por SSH, j… en la Jetson por SSH). Mientras no exista, o falte una sección, ese comando queda con salida
# null («Salida pendiente» en la página). Nunca se inventa.
JETSON_LOG = SOL / "corridas" / "jetson.log"
JETSON = limpia(JETSON_LOG.read_text()) if JETSON_LOG.exists() else ""
SECCIONES_JETSON = []


def de_jetson(seccion: str):
    return L(seccion, JETSON) if re.search(r"^### " + re.escape(seccion) + r"$", JETSON, re.M) else None


def jet(seccion, code_, nota, donde="jetson"):
    """Un comando de la hoja (en la Jetson, en la laptop o en la Mac con el equipo): su salida sale de corridas/jetson.log o queda pendiente."""
    SECCIONES_JETSON.append(seccion)
    return {"code": code_, "nota": nota, "donde": donde, "salida": de_jetson(seccion)}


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
SSH = "ssh jetson-dojo"
CASO = {k: v.split("#")[0].strip() for k, v in (l.split("=", 1) for l in kit_txt("caso.env").splitlines() if l and not l.startswith("#") and "=" in l)}
assert CASO["WORKSPACE_MIB"] == "1024" and CASO["RESERVA_CONSTRUIR_MIB"] == "1300" and CASO["LIBRE_CON_BANDA_MIB"] == "2106", CASO
assert CASO["MEMORIA_BANDA_MB"] == "1152" and CASO["MEMORIA_SOMBRA_MB"] == "1408" and CASO["MEMORIA_VENTANA_MB"] == "3072" and CASO["MARGEN_MB"] == "300", CASO
assert CASO["SOMBRA_CADA"] == "3" and CASO["CAIDAS_APAGAR"] == "3" and CASO["VERIF_N"] == "32" and CASO["TOP1_VERIF_MIN"] == "31" and CASO["TOL_FP16"] == "0.1", CASO
assert CASO["CAMPO_TEST_PCT"] == "30" and CASO["CAIDA_PRUEBA_MAX"] == "0.5" and CASO["MEJORA_CAMPO_MIN"] == "2" and CASO["ARRANQUE_MAX_S"] == "180", CASO
assert CASO["EPOCAS_REENTRENO"] == "2" and CASO["LR_REENTRENO"] == "0.0001" and CASO["SEG_PRODUCTO"] == "1.5" and CASO["S_CONSTRUIR_B5"] == "446.53", CASO
CRIT = json.loads(kit_txt("entrada/criterio.json"))
assert (CRIT["pares_min"], CRIT["margen_no_peor"], CRIT["acuerdo_ok_min"], CRIT["intentos_max"], CRIT["vigilancia_min_productos"], CRIT["z_vigilancia"], CRIT["fps_meta"]) == (1000, 1.0, 0.97, 3, 400, 3, 15), CRIT
ENGINE_MB = int(CASO["ENGINE_BYTES"]) / 1e6
NECESITA = int(CASO["WORKSPACE_MIB"]) + int(CASO["RESERVA_CONSTRUIR_MIB"])

# ---------------------------------------------------------------- el equipo y las versiones (REAL)
CONSTRUIR = kit_txt("entrada/construir.txt")
DOCKER_MAC = num(r"docker_servidor ([\d.]+)", CONSTRUIR)
MACOS, CHIP = num(r"macOS (\d+) en un (M\d)", kit_txt("README.md")), num(r"macOS \d+ en un (M\d)", kit_txt("README.md"))
EQUIPO = f"una Mac con chip {CHIP} (macOS {MACOS}, Docker Desktop {DOCKER_MAC}), el 2026-12-13"
LADOS = sed_n("entrada/mac-py36.txt", "lados", "importar_imagen")
PY_J, NP_J = num(r"^imagen \S+ python ([\d.]+)", LADOS), num(r"^imagen \S+ python [\d.]+ numpy ([\d.]+)", LADOS)
PY_SLIM = num(r"^slim python ([\d.]+)", LADOS)
assert (PY_J, NP_J) == ("3.6.9", "1.13.3"), (PY_J, NP_J)
PY_MAC = num(r"Python ([\d.]+)", L("p0 python"))
CONTENEDOR = f"REAL en un contenedor de tu Mac, no en la Jetson: Python {PY_J} y numpy {NP_J} (los de JetPack 4.6.1) en la imagen de la estación, sin GPU ni TensorRT; lo corrió <code>mac/probar-py36.sh</code> en {EQUIPO}"
FALSOS = f"REAL en contenedores de tu Mac con la imagen de la estación y engines FALSOS: no es la Jetson ni TensorRT (sin GPU ni cámara; la banda reproduce la captura sintética 40 veces más rápido). Lo corrió <code>mac/probar-rollback.sh</code> en {EQUIPO}"
MUESTRA = "MUESTRA del kit: la forma exacta de la captura de una Jetson, con números del laboratorio, no de ninguna Jetson"
MUESTRA_L = "MUESTRA del kit: la forma exacta de la captura de la laptop, con números ilustrativos, no de ninguna laptop"
REAL_MAC = f"REAL, de {EQUIPO}"

# ---------------------------------------------------------------- las cifras (REALES de la Mac y MUESTRAS, de los logs)
SIM = L("p1 simular")
SIM_N, SIM_OK, SIM_PCT = num(r": (\d+) fotos con la luz", SIM), num(r"acierta (\d+)/\d+", SIM), num(r"acierta \d+/\d+ \(([\d.]+)%\)", SIM)
LZ = L("p1 lazo")
TRAIN, TEST = num(r"(\d+) campo-train", LZ), num(r"(\d+) campo-test", LZ)
PCT_TEST = num(r"\((\d+)% a campo-test", L("p1 verificar"))
POCAS = num(r"pocas: (.*)$", LZ)
ERRC = L("pc error-campo")
EE55, EE70, N2PT = num(r"55%: ± ([\d.]+) pt", ERRC), num(r"70%: ± ([\d.]+) pt", ERRC), num(r"harían falta (\d+) fotos", ERRC)
RE = L("p2 reentrenar")
A_PRU, A_CAM = num(r"^prueba=([\d.]+) campo_test=([\d.]+)", RE), num(r"^prueba=[\d.]+ campo_test=([\d.]+)", RE)
D_PRU, D_CAM = num(r"^prueba=[\d.]+ campo_test=[\d.]+\n.*?^prueba=([\d.]+)", RE), num(r"^prueba=[\d.]+ campo_test=[\d.]+\n.*?^prueba=[\d.]+ campo_test=([\d.]+)", RE)
ONNX12 = num(r"onnx_sha256=(\w{12})", RE)
ONNX_B = num(r"bytes=(\d+)", RE)
FOTOS_S, MIN_MPS = num(r"^1,[\d.]+,([\d.]+),", RE), num(r"minutos=([\d.]+)", RE)
LAP = L("p2 laptop")
LA_PRU, LA_CAM = num(r"### antes\nprueba=([\d.]+)", LAP), num(r"### antes\nprueba=[\d.]+ campo_test=([\d.]+)", LAP)
LD_PRU, LD_CAM = num(r"### despues\nprueba=([\d.]+)", LAP), num(r"### despues\nprueba=[\d.]+ campo_test=([\d.]+)", LAP)
assert num(r"onnx_sha256=(\w{12})", LAP) == ONNX12, "la muestra de la laptop lleva el ONNX REAL de la Mac (LEEME)"
PQ = L("p3 paquete")
MEJORA, EE_MEJ = num(r"mejora ([\d.]+) pt ± ([\d.]+)", PQ), num(r"mejora [\d.]+ pt ± ([\d.]+)", PQ, 1)
CAE = num(r"cae ([\d.]+) pt", PQ)
VERSION, PADRE = num(r"paquete (m2-\w+) \(padre", PQ), num(r"\(padre (m1-\w+)\)", PQ)
PQ_MB, VER_MB = num(r"10 archivos, ([\d.]+) MB", PQ), num(r"32 recortes, ([\d.]+) MB", PQ)
assert VERSION == f"m2-{ONNX12}", (VERSION, ONNX12)
RED = L("pc red")
RED1, RED10, RED50 = num(r"a 1 MB/s: (\d+) s", RED), num(r"a 10 MB/s: (\d+) s", RED), num(r"a 50 MB/s: (\d+) s", RED)
RAN = L("p4 probar")
assert "fallas 0" in RAN and RAN.count("✓ ") == 11, RAN
VENT = L("pc ventana")
PROD_B5 = num(r"→ ≥ (\d+) productos", VENT)
PARES = L("pc pares")
EE300, EE1000, EE3000 = (num(rf"^{n} pares: ± ([\d.]+) pt", PARES) for n in (300, 1000, 3000))
MIN1000 = num(r"^1000 pares: .*?son (\d+) min", PARES)
VIG = L("pc vigilancia")
LIM5, CONF, REGR = num(r"límite ([\d.]+%)", VIG), num(r"(\d+) dudosos confirma", VIG), num(r"y (\d+) regresa", VIG)
P7C = L("p7 construir")
CAPAS_BASE, CAPAS_NUEVAS = num(r"capas_base (\d+)", P7C), num(r"capas_nuevas (\d+)", P7C)
B_IMG, B_BASE = num(r"^bytes (\d+)", P7C), num(r"^bytes_base (\d+)", P7C)
IMAGEN = num(r"etiqueta (dojo/banda-ota:\w+)", P7C)
HUELLA = IMAGEN.split(":")[1]
S_CONSTRUIR_MAC = num(r"### segundos\n([\d.]+)", CONSTRUIR)
ROLL = kit_txt("entrada/mac-rollback.txt")
S_ROLL = num(r"### resumen\nsegundos ([\d.]+)", ROLL)
assert "fallas 0" in L("p7 rollback") and S_ROLL == num(r"segundos ([\d.]+)", L("p7 rollback")), S_ROLL
S_REGRESO = num(r"### b-cae-en-la-banda.*?\(en ([\d.]+) s\)\n✓ regresó SOLA", ROLL)
VIG_ROLL = num(r"motivo\": \"(vigilancia: dudosos [^\"]+)\"", ROLL)
EV = L("p8 evaluar")
DIF, EE_DIF = num(r"dif_dudosos_pt\": ([-\d.]+)", EV), num(r"ee_dif_pt\": ([\d.]+)", EV)
ACU, FIRMES = num(r"acuerdo ([\d.]+) en", EV), num(r"en (\d+) ok firmes", EV)
P99R, P99A, P99B = num(r"p99 ([\d.]+)×", EV), num(r"p99_campeon_ms\": ([\d.]+)", EV), num(r"p99_candidato_ms\": ([\d.]+)", EV)
T_CAMP, T_CAND = num(r"tasa_dudosos_campeon\": ([\d.]+)", EV), num(r"tasa_dudosos_candidato\": ([\d.]+)", EV)
DESAC = num(r"desacuerdos_donde_campeon_no\": (\d+)", EV)
VIGT = kit_txt("entrada/vigilancia.txt")
V_PROD, V_TASA, V_LIM = num(r"\"productos\": (\d+)", VIGT), num(r"dudosos ([\d.]+%)", VIGT), num(r"límite ([\d.]+%)", VIGT)
N_HIST = sum(1 for l in kit_txt("entrada/historial.txt").splitlines() if '"tipo"' in l)
VENTANA = json.loads("{" + num(r'"ventana": \{(.*?)\}', L("p9 decision")) + "}")
S_PARADA, PROD_V = VENTANA["s_parada"], VENTANA["productos_sin_revisar"]
assert "10/10 en verde" in L("p9 verificar") and "10/10 en verde" in L("final") and "10/10 en verde" in L("despues", LOGF), "verificar"
assert "codigo 6 codigo 6 codigo 0 resultado lista" in LOGJET, "la hoja en contenedores falsos (probar-jetson.sh)"

# Cuentas que la página hace con los números del caso (aritmética, sin medir nada)
MS_B4 = 1000 / float(CASO["FPS_B4"])
MS_PROM = MS_B4 + float(CASO["INF_MS_B3"]) / int(CASO["SOMBRA_CADA"])
MS_SOMBRA = MS_B4 + float(CASO["INF_MS_B3"])
FPS_PROM, FPS_INST = 1000 / MS_PROM, 1000 / MS_SOMBRA
LIBRE_SOMBRA = int(CASO["LIBRE_CON_BANDA_MIB"]) - int(CASO["MARGEN_MB"])
PIDE_SOMBRA = int(CASO["SOMBRA_FACTOR"]) * ENGINE_MB + int(CASO["MARGEN_MB"])
EE_BODEGA = 100 * math.sqrt(0.7 * 0.3 / 120)            # ≈ 400 etiquetadas × 30 % = 120 de campo-test, con 70 %
ESPACIO = 2 * float(PQ_MB) + 2 * ENGINE_MB
ESCRIBE = float(PQ_MB) + ENGINE_MB
PRUEBA_A = 100 * float(D_CAM) - 2 * float(EE_MEJ)
PRUEBA_B = 100 * float(D_CAM) + 2 * float(EE_MEJ)


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "ota", "patron": "edge", "rama": "borde", "etapa": "orquestacion", "num": 7,
    "titulo": "Actualizar en campo: el modelo nuevo, sin quedarse nunca sin modelo", "nav": "Actualizar en campo",
    "pregunta": "Las fotos dudosas de la banda ya están en tu Mac. ¿Cómo las conviertes en un modelo mejor y cómo llega ese modelo a una "
                "Jetson sin internet, sin parar la bodega más de lo necesario, sin creerle a ciegas, y cómo se regresa solo al anterior si sale peor?",
    "version": "2026-12-13",
}

e["mapa"] = {
    "resumen": "La estación 6 trajo a tu Mac las fotos de los productos donde la banda <b>duda</b>. Aquí se cierra el <b>lazo</b>: una persona las etiqueta (nunca con lo que dijo el modelo), se separan sin fuga en campo-train y campo-test, se <b>reentrena</b> en la laptop con el kit de la estación 4 de «Tu GPU en casa» y, si el modelo nuevo pasa el <b>gate</b>, viaja en un <b>paquete</b> con el sha256 de cada archivo. "
               "En la Jetson entra en la <b>ranura</b> que no corre (A/B), su engine se construye en una <b>ventana</b> con la banda parada (con ella corriendo no hay memoria), corre en <b>sombra</b> junto al de siempre (solo el de siempre decide) y solo se <b>promueve</b> si cumple un criterio escrito antes. Después, una <b>vigilancia</b>: si no arranca tres veces o empeora, la banda <b>regresa sola</b> al anterior, sin la Mac. "
               "En tu Mac escribes cuatro cosas: <code>separar()</code> y <code>contar()</code> (el lazo), <code>gate()</code> y <code>manifiesto()</code> (el paquete), <code>evaluar_sombra()</code> y <code>evaluar_vigilancia()</code> (el criterio, que también corre dentro de la imagen), y <code>ventana()</code> e <code>historial()</code>, que dejan la <code>decision.json</code> de la estación 8. "
               f"<b>Dónde corre:</b> las ranuras, la ventana, el contador de arranques y la vuelta atrás se probaron <b>de verdad</b> en tu Mac, con Python {PY_J} en la imagen de la estación y <b>engines falsos</b> (no es TensorRT). El reentreno corrió de verdad en tu Mac, corto (MPS). TensorRT, los dos engines a la vez, la cámara y la laptop con CUDA solo pasan en tu equipo: mientras no traigas lo tuyo, el kit trae <b>muestras</b> con la forma exacta de una captura real, y sus números no son de ninguna Jetson ni de ninguna laptop.",
    "entra": [
        "de la estación 6: la banda y el enviador corriendo en la Jetson con <code>dojo/banda-offline:&lt;huella&gt;</code>, el receptor en tu Mac con <code>~/dojo-b6/recibido/</code> lleno de eventos y fotos dudosas, tu registro en el puerto 5005 y su <code>decision.json</code>",
        "de la estación 4 de «Tu GPU en casa»: en la laptop, <code>~/dojo/entrenar/</code> con sus pesos, su dataset y su imagen de PyTorch; en tu Mac, su kit en <code>~/dojo-a4</code> con <code>.venv</code> y <code>modelo/</code>",
        "<code>ssh jetson-dojo</code> y <code>ssh laptop-dojo</code> sin contraseña, y Docker Desktop prendido en tu Mac",
    ],
    "sale": [
        "en tu Mac: <code>~/dojo-b7/campo/</code> con las fotos etiquetadas por ti, <code>lazo.json</code>, el reentreno en <code>~/dojo-b7/reentreno/</code> y el paquete en <code>~/dojo-b7/paquete/m2-&lt;sha12&gt;/</code>",
        "la imagen <code>dojo/banda-ota:&lt;huella&gt;</code>: la de la estación 6 más una capa con el orquestador de ranuras, el supervisor y la sombra",
        "en la Jetson: el volumen <code>dojo-modelos</code> con las ranuras <code>a</code> y <code>b</code> y <code>estado.json</code>, el modelo nuevo promovido (o regresado, con su razón) y el historial",
        "<code>pipeline/ota.py</code> → <code>ota.md</code> y <code>decision.json</code> (<code>borde/ota v1</code>): la versión activa y la anterior, la ventana, la sombra y el historial, lo que se lleva la estación 8",
    ],
    "escala": [
        {"que": "El lazo", "ref": "las dudosas que manda la banda (hasta 60 por hora), etiquetadas a mano: ≈ 400 en ≈ 40 min (estimación del kit), el 30 % a campo-test",
         "taller": f"{SIM_N} fotos de un campo simulado (REAL, en tu Mac): {TRAIN} a campo-train y {TEST} a campo-test; el reentreno corto en MPS lleva campo-test de {float(A_CAM):.0%} a {float(D_CAM):.1%} (± {EE_MEJ} pt)"},
        {"que": "La ventana", "ref": f"construir pide {NECESITA:,} MiB libres y con la banda corriendo hay ≈ {mil(CASO['LIBRE_CON_BANDA_MIB'])}: la banda se para ≈ {S_PARADA} s, ≈ {PROD_V} productos sin revisar (MUESTRA)",
         "taller": f"la regla, REAL en tu Mac: en caliente se niega (código 6) y en la ventana construye; con engines falsos tarda segundos"},
        {"que": "La sombra", "ref": f"{CRIT['pares_min']:,} pares (≈ {MIN1000} min de banda) contra un criterio escrito antes; la muestra: dudosos {DIF} ± {EE_DIF} pt y acuerdo {ACU} (ilustrativos)",
         "taller": "7 sombras de prueba con la decisión esperada (REAL, en tu Mac) y la regla de que el criterio no se cambia después (código 12)"},
        {"que": "El regreso", "ref": f"si el nuevo no llega a «sana» en {CRIT['intentos_max']} arranques, o empeora en los primeros {CRIT['vigilancia_min_productos']} productos, vuelve solo al anterior, sin la Mac",
         "taller": f"5 escenarios en contenedores de tu Mac con engines falsos (REAL, no es TensorRT): fallas 0 en {S_ROLL} s; el que no carga regresa solo en {S_REGRESO} s"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de escribir nada, las cuentas de servilleta: cuánto se puede creer una exactitud medida con pocas fotos, cuánto tarda el paquete en llegar, cuántos productos pasan sin revisión mientras se construye el engine, cuántos pares pide la sombra para decir algo, dónde poner el límite de la vigilancia, cuánta memoria y cuántos FPS cuesta la sombra, cuánto tarda la banda en regresar sola y cuánto escribe una actualización en la microSD. "
             "Cada una en la bodega (con los números del caso) y en tu equipo (con lo REAL de tu Mac, y dice cuándo es una muestra).",
    "cuentas": [
        {"id": "campo", "pregunta": "¿Cuánto se puede creer una exactitud medida con las fotos de campo-test?",
         "formula": "error estándar de una proporción = √(p × (1 − p) ÷ n), con p la exactitud y n las fotos; para un error dado, n = p × (1 − p) ÷ error²",
         "ref": {"cuenta": "≈ 400 dudosas etiquetadas (estimación del kit) × 30 % = 120 de campo-test, con 70 % de exactitud", "valor": f"± {EE_BODEGA:.1f} pt"},
         "taller": {"cuenta": f"{TEST} fotos de campo-test en el ensayo de tu Mac", "valor": f"± {EE55} pt con 55 % y ± {EE70} pt con 70 %; para ± 2 pt harían falta {N2PT} fotos"},
         "decide": f"El gate reporta la mejora con su error: en el ensayo, {MEJORA} ± {EE_MEJ} pt. Pasa, pero el tamaño de la mejora está muy incierto. Con más fotos etiquetadas el gate se vuelve más fino; mientras tanto, la sombra y la vigilancia cuidan lo que el gate no ve.",
         "conceptos": ["error-estandar"],
         "comprueba": cmd(PY("pc error-campo"), ERRC, f"En tu Mac, con <code>lazo.json</code> (REAL, {EQUIPO}).")},
        {"id": "red", "pregunta": "¿Cuánto tarda el paquete en llegar a la Jetson por la red de la bodega?",
         "formula": "segundos = megabytes del paquete ÷ megabytes por segundo; el más lento de los tramos manda (la red, el cifrado de SSH o la escritura en la microSD)",
         "ref": {"cuenta": f"≈ {PQ_MB} MB por cable de 1 Gb/s (≈ 940 Mb/s útiles) = ≈ 0.8 s; pero una microSD A1 garantiza 10 MB/s de escritura", "valor": "entre 1 y 10 s por cable; por Wi-Fi, sin cifra: se mide"},
         "taller": {"cuenta": f"el paquete del ensayo de tu Mac: {PQ_MB} MB (REAL)", "valor": f"{RED1} s a 1 MB/s, {RED10} s a 10 MB/s, {RED50} s a 50 MB/s"},
         "decide": "Un modelo nuevo por semana cabe sin pensar en la red. Lo que importa es que llegue entero: viaja a un nombre temporal y se renombra al final, y la Jetson revisa cada sha256 al instalar. <code>llevar.sh</code> deja los bytes y los MB/s de verdad en <code>entrada/llevar-&lt;version&gt;.txt</code>.",
         "conceptos": ["paquete"],
         "comprueba": cmd(PY("pc red"), RED, f"En tu Mac, con el paquete de <code>~/dojo-b7/paquete/</code> (REAL, {EQUIPO}).")},
        {"id": "ventana", "pregunta": "¿Cabe construir el engine nuevo con la banda corriendo? Y si no, ¿cuánto cuesta pararla?",
         "formula": "cabe si memoria libre ≥ workspace + reserva de construir; productos sin revisar = segundos con la banda parada ÷ segundos por producto",
         "ref": {"cuenta": f"construir pide {CASO['WORKSPACE_MIB']} + {CASO['RESERVA_CONSTRUIR_MIB']} = {NECESITA:,} MiB (la guarda de la estación 2, un [supuesto]); con la banda corriendo quedan ≈ {mil(CASO['LIBRE_CON_BANDA_MIB'])} (MUESTRA de la estación 4)", "valor": f"no cabe: ventana de ≥ {CASO['S_CONSTRUIR_B5']} s (MUESTRA de la estación 5) = ≥ {PROD_B5} productos sin revisar, más parar y arrancar"},
         "taller": {"cuenta": f"la ventana de la muestra de la Jetson: {S_PARADA} s con la banda parada (446.53 de construir + el resto de parar y arrancar, [supuesto])", "valor": f"{PROD_V} productos sin revisar (MUESTRA)"},
         "decide": "Se construye en una ventana, una vez por modelo nuevo, en una hora tranquila de la bodega. Es el precio de tener el engine listo y verificado ANTES de cambiar. Si tu Jetson construye con la banda corriendo (la guarda es un supuesto), la ventana sobra: <code>construir.sh</code> lo intenta primero.",
         "conceptos": ["ventana"],
         "comprueba": cmd(PY("pc ventana"), VENT, "En tu Mac, con <code>caso.env</code>: las dos cifras son MUESTRAS de las estaciones 4 y 5 hasta que tu Jetson las mida.")},
        {"id": "pares", "pregunta": "¿Cuántos productos tiene que ver la sombra para que su comparación diga algo?",
         "formula": "error estándar de la diferencia pareada ≈ √(fracción de discordantes ÷ pares); minutos = pares × segundos por producto ÷ 60",
         "ref": {"cuenta": "distinguir 8 % de dudosos de 5 % con 95 % de confianza y 80 % de potencia (dos proporciones)", "valor": "≈ 1,060 pares por modelo ≈ 26 min de banda; con 300, 8 % es ± 1.6 pt"},
         "taller": {"cuenta": "la diferencia pareada con ≈ 10 % de productos donde uno duda y el otro no [supuesto]", "valor": f"300 pares: ± {EE300} pt · 1,000: ± {EE1000} pt (≈ {MIN1000} min) · 3,000: ± {EE3000} pt"},
         "decide": f"pares_min = {CRIT['pares_min']:,} (como c01-rollout): ≈ {MIN1000} min de sombra. Con 300 el margen de 1 pt quedaría dentro del ruido y un candidato igual de bueno se rechazaría por azar. Pareada pide menos que dos muestras sueltas, pero cuánto menos depende de los discordantes: eso se mide en tu sombra.",
         "conceptos": ["no-inferioridad", "error-estandar"],
         "comprueba": cmd(PY("pc pares"), PARES, "En tu Mac. El 10 % de discordantes es un supuesto: tu sombra lo dice.")},
        {"id": "vigilancia", "pregunta": "Después de promover, ¿dónde se pone el límite para regresar solo?",
         "formula": "límite = tasa de dudosos de la sombra + z × √(tasa × (1 − tasa) ÷ productos)",
         "ref": {"cuenta": f"base 5 %, {CRIT['vigilancia_min_productos']} productos, z = {CRIT['z_vigilancia']}", "valor": f"límite {LIM5}: {CONF} dudosos confirma, {REGR} regresa"},
         "taller": {"cuenta": f"la muestra de la Jetson: base {float(T_CAND):.1%} (lo que midió la sombra del candidato), {V_PROD} productos", "valor": f"dudosos {V_TASA} contra el límite {V_LIM}: confirma (MUESTRA)"},
         "decide": "Con z = 3 una banda sana cruza el límite por azar ≈ 1 de cada 740 veces: la vigilancia regresa lo que de verdad empeora, sin falsas alarmas. Antes de 400 productos no se juzga: un modelo con 8 % pasa de 10 % por azar ≈ 18 % de las veces a los 100 productos.",
         "conceptos": ["vigilancia"],
         "comprueba": cmd(PY("pc vigilancia"), VIG, "En tu Mac.")},
        {"id": "sombra", "pregunta": "¿Cuánta memoria y cuántos FPS cuesta tener el segundo engine en sombra?",
         "formula": "memoria: lo que pide la sombra = factor × el engine + margen, contra lo libre con la banda; FPS = 1000 ÷ (ms del cuadro + ms del candidato ÷ cada cuántos cuadros corre)",
         "ref": {"cuenta": f"engine FP16 de {ENGINE_MB:.1f} MB (MUESTRA de la estación 4); {CASO['FPS_B4']} FPS ({MS_B4:.1f} ms por cuadro, estación 4) y {CASO['INF_MS_B3']} ms del candidato (estación 3), 1 de cada {CASO['SOMBRA_CADA']} cuadros", "valor": f"≈ {FPS_PROM:.1f} FPS de promedio (el cuadro con sombra, ≈ {MS_SOMBRA:.0f} ms = {FPS_INST:.1f} FPS al instante), arriba de la meta de 15"},
         "taller": {"cuenta": f"la sombra pide {CASO['SOMBRA_FACTOR']} × {ENGINE_MB:.1f} + {CASO['MARGEN_MB']} ≈ {PIDE_SOMBRA:.0f} MB libres; el tope del contenedor sube a {CASO['MEMORIA_SOMBRA_MB']} MB [supuesto]", "valor": f"{CASO['MEMORIA_SOMBRA_MB']} ≤ {mil(CASO['LIBRE_CON_BANDA_MIB'])} − {CASO['MARGEN_MB']} = {LIBRE_SOMBRA:,}: cabe (por medir en tu Jetson)"},
         "decide": "En el mismo proceso, el segundo engine no paga otra vez el contexto de CUDA ni cuDNN/cuBLAS: cuesta sus pesos y su memoria de trabajo (<code>engine.device_memory_size</code>, se mide). Los engines van por nvmap y la estación 5 dedujo que no cuentan contra <code>--memory</code>: lo que manda es lo libre de la Jetson. Si no alcanza, la sombra corre sin el candidato y lo dice.",
         "conceptos": ["sombra"],
         "confirma": "el paso 8 (<code>sombra-iniciar.txt</code>: el tope de 1408 MB; y tu Jetson con dos engines)"},
        {"id": "regreso", "pregunta": "Si el modelo nuevo no arranca, ¿cuánto tarda la banda en volver sola al anterior?",
         "formula": "intentos × (lo que tarda un arranque fallido) + las esperas de Docker entre reinicios; si se cuelga, cada intento dura hasta ARRANQUE_MAX_S",
         "ref": {"cuenta": f"{CRIT['intentos_max']} intentos; si truena al cargar: contenedor + import + deserializar (por medir) y esperas de 0.1, 0.2 y 0.4 s; si se cuelga: {CRIT['intentos_max']} × {CASO['ARRANQUE_MAX_S']} s", "valor": f"segundos si truena; ≈ {CRIT['intentos_max'] * int(CASO['ARRANQUE_MAX_S']) // 60} min si se cuelga, sin que nadie entre por SSH"},
         "taller": {"cuenta": "en contenedores de tu Mac con engines falsos (REAL, no es TensorRT): un candidato que no carga, promovido a la fuerza", "valor": f"regresó solo en {S_REGRESO} s"},
         "decide": f"Nueve minutos de banda sin revisión es el peor caso, y nadie tiene que estar ahí. Por eso el supervisor tiene su propio reloj ({CASO['ARRANQUE_MAX_S']} s, [supuesto]): el HEALTHCHECK de Docker solo pone «unhealthy» y no reinicia nada. Tu Jetson dirá cuánto tarda un arranque real.",
         "conceptos": ["contador"],
         "confirma": "el paso 7 (<code>mac-rollback.txt</code>, escenario b)"},
        {"id": "disco", "pregunta": "¿Cuánto ocupa y cuánto escribe una actualización en la microSD?",
         "formula": "espacio = 2 ranuras × (paquete + engine); escrito por actualización = paquete + engine, una vez",
         "ref": {"cuenta": f"paquete de ≈ {PQ_MB} MB y engine de {ENGINE_MB:.1f} MB, en una microSD de 64 GB; la banda de la estación 6 escribe ≈ 570 MB al día de WAL (su revisión de hechos)", "valor": f"≈ {ESPACIO:.0f} MB ({100 * ESPACIO / 64e3:.1f} % de la tarjeta); ≈ {ESCRIBE:.0f} MB escritos por actualización, menos que un día de banda"},
         "taller": {"cuenta": f"el paquete REAL del ensayo de tu Mac: {PQ_MB} MB, {VER_MB} MB de ellos los 32 recortes de verificación en uint8", "valor": "en float32 los recortes serían ≈ 19.3 MB: por eso uint8"},
         "decide": "Dos ranuras no cuestan nada en una tarjeta de 64 GB, y el desgaste de una actualización tampoco importa: lo que gasta la microSD es la banda de todos los días. Lo que sí se mide en tu Jetson: los sectores escritos durante una OTA (<code>/sys/block/mmcblk0/stat</code>).",
         "conceptos": ["ranuras"],
         "confirma": "el paso 8 (<code>instalar.txt</code>: los bytes copiados a la ranura b)"},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("ota", "Actualizar en el aire", "OTA, over-the-air update",
      "Cambiar el modelo o el software de un equipo que ya está en campo sin ir a tocarlo: llega por la red, se instala y se prueba ahí, y si sale mal el equipo vuelve solo a lo de antes.",
      "La app del banco en tu teléfono: se actualiza sola mientras duermes y, si la nueva no abre, el teléfono te deja la de antes.",
      "En la bodega no hay internet ni alguien que sepa de modelos junto a la banda. El paquete sale de tu Mac por la red local y todo lo demás (instalar, construir, probar, promover, regresar) lo hace la Jetson sola, con reglas escritas antes.",
      "Creer que actualizar es copiar el archivo nuevo encima del viejo y reiniciar: si el nuevo no arranca, la banda se queda sin modelo y nadie está ahí para regresarlo."),
    c("lazo", "El lazo de datos", "data flywheel, feedback loop",
      "El ciclo en el que el modelo en campo junta los casos donde duda, una persona los etiqueta, se reentrena con ellos y el modelo nuevo vuelve al campo a juntar los siguientes.",
      "El cuaderno de errores de un estudiante: anota los ejercicios que falló, los repasa, y en el examen siguiente falla otros, no los mismos.",
      "Las dudosas de la estación 6 son justo donde el modelo se equivoca en la bodega: la luz de la banda, Satsumas contra Orange (en el ensayo de la estación 4 confundió 15 de 16 Satsumas). Sin lazo, el modelo se queda con lo que vio en las fotos del dataset.",
      "Reentrenar con todo lo que llega en lugar de con lo que el modelo duda: se gasta el tiempo de etiquetar en fotos que ya acierta."),
    c("etiqueta-humana", "La etiqueta la pone una persona", "human labeling, confirmation bias",
      "Etiquetar es decir qué es cada foto. Si la etiqueta sale del propio modelo, el reentreno aprende sus errores como si fueran verdad: el sesgo de confirmación del pseudo-etiquetado.",
      "Calificar tu examen con tus propias respuestas: siempre sacas diez y nunca aprendes nada.",
      "En <code>etiquetas.csv</code> la columna <code>etiqueta</code> empieza vacía y la <code>sugerida</code> es la orden del pedido (lo que debía venir), no el top-1. La orden casi siempre tiene razón, no siempre (el empacador se equivoca): se confirma mirando la foto. Arazo et al. (IJCNN 2020) muestran que el pseudo-etiquetado ingenuo se sobreajusta a sus propias etiquetas malas.",
      "Prellenar la hoja con lo que dijo el modelo «para ahorrar tiempo» (una de las fallas): con la respuesta ya puesta es fácil darle «sí» a casi todo, y las dudosas son justo donde el modelo se equivoca."),
    c("fuga", "Fuga de datos y separar por el hash del id", "data leakage, hash-based split",
      "Hay fuga cuando el modelo se mide con datos que ya vio al entrenar: la cifra sale alta y es mentira. Separar por el hash del id manda cada foto siempre al mismo lado.",
      "Darle al alumno el examen como tarea la semana anterior: saca diez y no sabe más.",
      "<code>separar()</code> toma el sha256 de «semilla|id», sus 8 primeros dígitos hex módulo 100: menos de 30 va a campo-test. La misma foto cae del mismo lado la corras cuando la corras, y una foto nueva no mueve a las viejas. Lo que queda (scikit-learn, «Common pitfalls»; Kaufman et al., 2012): fotos casi iguales de la misma hora pueden caer en lados distintos; más estricto sería separar por bloque de tiempo.",
      "Entrenar con todas «porque son pocas» (una de las fallas), o separar al azar en cada corrida: la foto que ayer fue de prueba hoy entra al entrenamiento, y la mejora en campo-test deja de decir nada."),
    c("fine-tuning", "Ajuste fino sin olvidar", "fine-tuning, catastrophic forgetting, rehearsal",
      "Ajustar es seguir entrenando un modelo ya entrenado con pocos datos nuevos. Si solo ve lo nuevo, olvida lo viejo (olvido catastrófico); repasar lo viejo junto (rehearsal) lo evita.",
      "Aprender un idioma nuevo y dejar de hablar el tuyo: si no lo repasas, se oxida.",
      f"Se mezclan las 1,710 fotos de entrenamiento de la estación 4 con campo-train, desde los pesos de la 4, con una tasa de aprendizaje más chica que la del entrenamiento ({CASO['LR_REENTRENO']}) y {CASO['EPOCAS_REENTRENO']} épocas: los dos números son [supuesto] (CS231n recomienda una tasa menor al ajustar). <code>pesos.pt</code> de la estación 4 no guarda el estado del optimizador: arranca de cero, normal al ajustar. Kirkpatrick et al. (PNAS 2017) describen el olvido.",
      "Reentrenar solo con las fotos del campo: mejora en campo-test y se cae en la prueba vieja. Por eso el gate mira las dos."),
    c("error-estandar", "Error estándar", "standard error",
      "Cuánto se movería una cifra medida con una muestra si la midieras con otra muestra del mismo tamaño. Para una proporción p con n casos: √(p(1−p)/n). Más muestra, menos error.",
      "Probar la sopa con una cucharadita contra con un cucharón: la cucharadita a veces te toca justo la parte salada.",
      f"Con {TEST} fotos de campo-test, 70 % de exactitud es ± {EE70} pt; con 300 pares de sombra, 8 % de dudosos es ± 1.6 pt. Cada decisión de esta estación dice su error estándar junto a la cifra: el gate, la sombra y la vigilancia.",
      f"Comparar dos cifras sin su error: «{float(D_CAM):.1%} contra {float(A_CAM):.0%}» parece claro, y con ± {EE_MEJ} pt la de después puede estar, con dos errores estándar, entre ≈ {PRUEBA_A:.0f} % y ≈ {PRUEBA_B:.0f} %."),
    c("gate", "El gate offline", "offline evaluation gate",
      "Una revisión automática antes de mandar el modelo: con cifras fijadas antes, dice pasa o no pasa. Aquí: no caer más de 0.5 pt en la prueba vieja y mejorar al menos 2 pt en campo-test.",
      "La revisión del coche antes de salir a carretera: si una llanta está baja, no sales, por mucha prisa que tengas.",
      f"Mide lo que la sombra no puede: la exactitud, contra etiquetas de verdad. La caída máxima de {CASO['CAIDA_PRUEBA_MAX']} pt es lo que la estación 2 deja caer a FP16; la mejora mínima de {CASO['MEJORA_CAMPO_MIN']} pt es [supuesto]. Y dice su error: {MEJORA} ± {EE_MEJ} pt en el ensayo de tu Mac.",
      "Mirar solo campo-test: un modelo que aprendió lo nuevo y olvidó lo viejo pasaría."),
    c("paquete", "Paquete, manifiesto y sha256", "artifact, manifest, checksum",
      "El paquete es la carpeta que viaja: el ONNX, sus etiquetas, la receta, el criterio y 32 recortes de prueba. El manifiesto lista el sha256 de cada archivo, la versión y su padre.",
      "La lista de empaque de una caja: al abrirla cuentas pieza por pieza, y si algo no cuadra no firmas de recibido.",
      "La Jetson revisa cada sha256 al instalar y otra vez después de copiar a la ranura. El sha256 detecta un archivo roto o mal copiado; no detecta a alguien que cambió el archivo y el manifiesto juntos. Para eso se firma (Ed25519, TUF, cosign), y eso es lo que cambia en una flota. SSH cifra la copia y comprueba que hablas con la Jetson (RFC 4251), pero no sabe si el paquete salió malo de la laptop.",
      "Revisar solo que el archivo exista y no esté vacío «porque calcular el sha256 de 99 MB tarda» (una de las fallas)."),
    c("ranuras", "Ranuras A/B", "A/B slots",
      "Dos lugares para el modelo: el que corre (la activa) y el otro. Lo nuevo se escribe siempre en el que no corre; cambiar es mover un puntero, y regresar es moverlo de vuelta.",
      "Dos tanques de gasolina en un camión: llenas el que no usas y cambias la llave; si la gasolina nueva estaba mala, regresas al otro.",
      "Es el patrón de los teléfonos Android, de Mender, de RAUC y del bootcount de U-Boot. Aquí las ranuras son del <b>modelo</b>, no del sistema: <code>/modelos/ranuras/a</code> y <code>b</code> en el volumen <code>dojo-modelos</code>. Instalar nunca toca la activa ni la que está en sombra (código 11).",
      "Instalar encima de la activa para ahorrar microSD (una de las fallas): si la copia se corta, no queda ni el modelo viejo ni el nuevo, y ya no hay a dónde regresar."),
    c("atomica", "El puntero que cambia de un golpe", "atomic rename, pointer file",
      "estado.json dice cuál ranura es la activa. Se escribe a un temporal, fsync, rename y fsync de la carpeta: un corte de luz deja el viejo o el nuevo, nunca uno a medias.",
      "El letrero de «abierto / cerrado» de una tienda: se voltea de un movimiento; nadie ve uno a medio voltear.",
      "<code>rename</code> reemplaza un archivo de un golpe; un directorio lleno no (falla con <code>ENOTEMPTY</code>). Por eso el puntero es un archivo, y la ranura se escribe en <code>.b.tmp-…</code> y se cambia con dos <code>rename</code>; <code>reparar</code>, en cada arranque, termina o deshace lo que un corte dejó a medias. Y entre volúmenes <code>rename</code> falla con <code>EXDEV</code>: de <code>/entrante</code> a <code>/modelos</code> se copia y se revisa el sha256.",
      "Olvidar el fsync de la carpeta: el archivo ya está en el disco, pero su nombre nuevo puede no sobrevivir a un corte."),
    c("engine-local", "El engine se construye en la Jetson, antes de cambiar", "TensorRT engine, build and verify before switching",
      "Un engine de TensorRT solo sirve en la versión de TensorRT y la GPU donde se construyó. Por eso viaja el ONNX, y la Jetson construye y verifica el engine nuevo antes de cambiar de ranura.",
      "Una llave hecha a la medida de una cerradura: se corta ahí mismo y se prueba antes de tirar la vieja.",
      f"La verificación: los {CASO['VERIF_N']} recortes del paquete, preprocesados en la Jetson con el <code>preprocess.py</code> de la estación 3, contra los logits que dio ONNX Runtime en tu Mac (diferencia ≤ {CASO['TOL_FP16']}, la tolerancia FP16 de la estación 2) y el top-1 igual en al menos {CASO['TOP1_VERIF_MIN']}. Su sha256 queda en la ranura y se revisa otra vez justo antes de promover.",
      "Promover una ranura sin engine verificado (una de las fallas): la banda arranca, intenta construirlo con la banda corriendo, no cabe, y truena en cada arranque."),
    c("ventana", "Ventana de mantenimiento", "maintenance window",
      "Un rato acordado en que el servicio se para a propósito para hacer algo que no se puede hacer con él corriendo. Aquí: construir el engine nuevo, ≈ 7 a 8 min con la banda parada.",
      "Cerrar la cocina de un restaurante diez minutos para cambiar el tanque de gas: avisas, cambias y vuelves a abrir.",
      f"Construir pide {NECESITA:,} MiB libres y con la banda corriendo hay ≈ {mil(CASO['LIBRE_CON_BANDA_MIB'])}: no cabe. La ventana la hace el propio contenedor (<code>fase=construir</code> en <code>estado.json</code>), no <code>docker stop</code>: con <code>--restart unless-stopped</code>, Docker levanta la banda salga como salga, salvo que alguien la haya parado con <code>docker stop</code> o <code>kill</code>; esa no vuelve ni después de un corte de luz. Con la ventana, si se va la luz a media construcción, al volver sigue sola.",
      "Construir con el tope de memoria de siempre (una de las fallas), o parar la banda con <code>docker stop</code> «porque es más simple»."),
    c("sombra", "Sombra", "shadow mode, dark launch",
      "El modelo nuevo corre junto al de siempre sobre los mismos cuadros y se anota lo que habría dicho, pero nadie lo usa: solo decide el de siempre.",
      "El cocinero nuevo prepara en paralelo el mismo platillo; los clientes comen el del chef y el del nuevo solo se compara.",
      f"Los dos engines viven en el mismo proceso (comparten el contexto de CUDA y cuDNN/cuBLAS). El candidato ve 1 de cada {CASO['SOMBRA_CADA']} cuadros; una excepción suya es una «caída» y tras {CASO['CAIDAS_APAGAR']} se apaga: la sombra nunca tumba la banda. Mide que el nuevo no rompe lo que ya estaba bien; que es mejor se midió antes, en campo-test. Fowler la llama <i>dark launch</i>; CD4ML (Sato, Wider y Windheuser) pone el modelo nuevo junto al actual.",
      f"Creer que la sombra dice cuál es más exacto: en la banda nadie etiqueta, así que no hay verdad. Si el nuevo arregla Satsumas contra Orange, en la sombra se ve como un «desacuerdo» (en la muestra, {DESAC} donde el campeón decía «no»)."),
    c("campeon", "Campeón y retador", "champion / challenger",
      "El campeón es el modelo que decide hoy; el retador, el que quiere su lugar. El retador entra solo si cumple reglas escritas antes, y el campeón se queda a la mano por si acaso.",
      "Un relevo en la caja de un banco: la nueva cajera toma el turno si demostró que cuadra igual de bien, y la anterior sigue en la sucursal por si algo no cuadra.",
      "Databricks y MLflow usan esos nombres como alias de versiones del modelo (<code>models:/…@champion</code>); es una convención, no parte de MLflow. Aquí el campeón es la ranura activa y el retador, la candidata en sombra; el que pierde se queda instalado, con su engine, para regresar.",
      "Exigir que el retador sea «mejor» en la sombra: la sombra no tiene verdad, y «mejor» ya lo midió el gate. En la sombra se pide «no peor» y «no rompe»."),
    c("criterio", "El criterio escrito antes", "pre-registered criterion",
      "Los números para promover y para regresar se escriben antes de mirar la sombra (criterio.json) y no se tocan después: si alguien los cambia, evaluar se niega.",
      "Fijar la portería antes del penal: moverla después del tiro no es atajar.",
      "<code>criterio.json</code> viaja en el paquete y su sha256 queda en <code>estado.json</code> al iniciar la sombra; <code>evaluar</code> lo compara y, si no cuadra, para con el código 12. Cambiar el criterio es empezar otra sombra. Cada número trae su porqué en la <code>nota</code> del archivo.",
      "«Afinar» el margen a media sombra porque el candidato quedó cerca (una de las fallas): con eso pasa cualquiera."),
    c("no-inferioridad", "No inferioridad y la diferencia pareada", "non-inferiority, paired difference",
      "No inferioridad: el nuevo puede quedar igual o mejor, y peor solo hasta un margen. Pareada: se compara producto por producto, porque los dos vieron lo mismo.",
      "Comparar dos básculas pesando las mismas cajas en las dos, no cajas distintas en cada una.",
      f"El candidato puede dejar a lo más {CRIT['margen_no_peor']} pt más de dudosos que el campeón (margen_no_peor, [supuesto]), y se reporta la diferencia con su error estándar. Ojo: la regla compara la diferencia <b>medida</b> con el margen; el error estándar se informa, no decide. Con 1,000 pares y ≈ 10 % de discordantes (EE ≈ 1 pt, [supuesto]), un candidato igual de bueno se rechaza por azar ≈ 16 % de las veces y uno 1.5 pt peor pasa ≈ 31 % (cuenta con la normal). La prueba formal de no inferioridad pide que el <b>límite de arriba</b> del intervalo (diferencia + 1.645 EE) quede bajo el margen: protege más, pero con este margen pide varios miles de pares. El acuerdo se mide solo donde el campeón acierta firme (≥ {CRIT['acuerdo_ok_min']}); el p99 de los ms crudos de cada cuadro, nunca el promedio de p99. Exigir «no más dudosos que el campeón» con 300 pares rechazaría a un candidato igual de bueno ≈ la mitad de las veces.",
      "Pedir «estrictamente menos dudosos» con muestras chicas: decide el azar, no el modelo."),
    c("contador", "El contador de arranques y confirmar", "boot counter, commit / mark-good",
      "Tras cambiar, cada arranque del modelo nuevo suma 1 antes de empezar; cuando llega a «sana», se confirma. Si llega al máximo sin estar sana, vuelve sola a la ranura anterior.",
      "El paracaídas de reserva: si el principal no abre a tiempo, el de reserva se abre solo, sin preguntarle a nadie.",
      f"Es el bootcount de U-Boot, el «mark good» de RAUC y el <code>markBootSuccessful()</code> de Android: allá lo lleva el bootloader; aquí, el supervisor de la imagen (<code>servicio_ota.py</code>), que no viaja en el paquete: «el que cuenta no se actualiza junto con lo que cuenta». El HEALTHCHECK de Docker solo pone «unhealthy», no reinicia: por eso el supervisor tiene su reloj ({CASO['ARRANQUE_MAX_S']} s) y sale con 17.",
      "Confiar en <code>RestartCount</code> de Docker (el pretexto de una de las fallas): no sabe de modelos, vuelve a 0 al reiniciar el equipo y el supervisor no lo ve desde dentro."),
    c("vigilancia", "Vigilancia y regreso automático", "bake time, automatic rollback",
      "Después de promover, un tiempo de prueba (400 productos, ≈ 10 min) en que el modelo nuevo ya decide pero no es definitivo: si empeora, la banda regresa sola al anterior.",
      "El periodo de prueba de un empleado nuevo: trabaja de verdad, y si no funciona, el anterior sigue disponible.",
      f"Se regresa si los dudosos pasan lo que midió la sombra por más de {CRIT['z_vigilancia']} errores estándar, o si los FPS caen bajo {CRIT['fps_meta']}. Todo en la Jetson, sin la Mac: sin red también se regresa. Es el <i>bake time</i> de la Builders' Library de Amazon y del libro de SRE de Google. En C01 la release anterior seguía prendida; aquí está instalada, con su engine en <code>/motores</code>: volver es reiniciar con la otra ranura.",
      "Juzgar demasiado pronto: con 100 productos, un modelo con 8 % de dudosos pasa de 10 % por azar ≈ 18 % de las veces (a 400, ≈ 6 %)."),
]

# ---------------------------------------------------------------- mundo
e["mundo"] = {
    "resumen": "El kit tiene cinco partes. <b>La imagen</b> (<code>imagen/</code>): un <code>Dockerfile</code> que parte de la imagen de la estación 6 y le pone una sola capa, <code>imagen/ota/</code>, con el orquestador de ranuras (<code>ranuras.py</code>), el supervisor (<code>servicio_ota.py</code>), la sombra (<code>sombra.py</code>) y los engines falsos para probar en la Mac (<code>falso.py</code>). "
               "<b>Para tu Mac</b> (<code>mac/</code>): juntar y etiquetar las dudosas, construir, subir y llevar, y las tres pruebas (<code>probar-ranuras.sh</code> sin Docker; <code>probar-py36.sh</code> y <code>probar-rollback.sh</code> con Docker). "
               "<b>Para la laptop</b> (<code>laptop/</code>): el reentreno con el kit de la estación 4. "
               "<b>Para la Jetson</b> (<code>jetson/</code>, bash, en <code>~/dojo/ota/</code>): revisar, jalar, el servicio, <code>ota.sh</code>, la ventana y la vigilancia. "
               "<b>Lo que escribes</b> (<code>pipeline/</code>) y las capturas de <code>entrada/</code>: las de la Mac son <b>REALES</b>; las de la Jetson y la de la laptop, <b>muestras</b> con la forma exacta de las reales.",
    "trae": [
        {"que": "imagen/Dockerfile e imagen/ota/", "detalle": "<code>FROM</code> la imagen de la estación 6 y una sola <code>COPY</code>, <code>VOLUME /modelos</code>, un <code>HEALTHCHECK</code> y el supervisor como punto de entrada. <code>ranuras.py</code> (Python 3.6): <code>estado</code>, <code>adoptar</code>, <code>instalar</code>, <code>construir</code> (con <code>--ventana</code>), <code>verificar</code>, <code>sombra</code>, <code>evaluar</code>, <code>promover</code>, <code>regresar</code>, <code>historial</code> y <code>reparar</code>, cada «no» con su código (6 memoria, 10 hash, 11 ocupada, 12 criterio, 13 sin evaluar, 14 no lista). <code>servicio_ota.py</code>: el contador de arranques, la ventana y la vigilancia."},
        {"que": "mac/juntar.py, etiquetar.py y simular_campo.py", "detalle": "De <code>~/dojo-b6/recibido/</code> (solo lectura) a <code>~/dojo-b7/campo/</code>, con el sha256 de cada foto; la hoja de etiquetas (vacía, con la orden como sugerencia, <code>--abrir</code> para ver las fotos); y un campo de ensayo con 175 fotos de validación de la estación 4 y la luz de la banda simulada, para practicar sin la Jetson."},
        {"que": "laptop/reentrenar.py y mac/reentrenar-laptop.sh", "detalle": "El reentreno con el pipeline de la estación 4 (sus fotos + campo-train, desde sus pesos), que mide antes y después en la prueba fija y en campo-test y exporta el ONNX (opset 13) con su paridad. <code>reentrenar-laptop.sh</code> lo lleva a la laptop por SSH, lo corre en su GPU y trae el resultado. En tu Mac corre corto en MPS."},
        {"que": "mac/contexto.sh, construir.sh, subir.sh, llevar.sh, traer.sh y las tres pruebas", "detalle": "La imagen (una capa encima de la de la estación 6), tu registro del puerto 5005, los scripts y el paquete a la Jetson (por SSH, a un nombre temporal que se renombra al final), las capturas de vuelta, y las pruebas: las reglas de las ranuras, Python 3.6 en la imagen, y 5 escenarios de la vuelta atrás en Docker con engines falsos."},
        {"que": "jetson/preparar.sh, jalar.sh, servicio.sh, ota.sh, construir.sh, vigilar.sh y estado.sh", "detalle": "Revisar sin cambiar nada, el <code>docker pull</code>, reinstalar <code>banda</code> y <code>enviador</code> con el volumen <code>dojo-modelos</code>, <code>ota.sh &lt;subcomando&gt;</code> (corre <code>ranuras.py</code> en un contenedor de un solo uso), la ventana (sube el tope de memoria, pide <code>fase=construir</code>, espera y lo regresa), y la vigilancia hasta que se confirma o se regresa."},
        {"que": "caso.env, entrada/criterio.json, verificar.py y romper.py", "detalle": "Los números del caso, cada uno con su fuente o <code>[supuesto]</code>; los 11 números del criterio, escritos antes de la sombra, con su porqué; los 10 checks y las 9 fallas."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/lazo.py", "hace": "Paso 1: <code>separar()</code> (campo-train y campo-test por el hash del id) y <code>contar()</code> (por clase, las pocas y las descartadas). Escribe <code>manifest-campo.csv</code>, <code>lazo.json</code> y <code>lazo.md</code>."},
        {"archivo": "pipeline/paquete.py", "hace": "Paso 3: <code>gate()</code> (no olvida lo viejo, aprende lo nuevo, con el error de campo-test) y <code>manifiesto()</code> (el sha256 de cada archivo, la versión y su padre). Corre con el Python de la estación 4."},
        {"archivo": "pipeline/criterio.py", "hace": "Paso 6: <code>evaluar_sombra()</code> (promover, rechazar o esperar) y <code>evaluar_vigilancia()</code> (seguir, confirmar o regresar). Python 3.6: el mismo archivo corre dentro de la imagen, en la Jetson."},
        {"archivo": "pipeline/ota.py", "hace": "Paso 9: <code>ventana()</code> (los segundos con la banda parada y los productos sin revisar) e <code>historial()</code> (qué se promovió, qué se regresó y si la cadena cuadra). Escribe <code>ota.md</code> y <code>decision.json</code>."},
    ],
    "requisitos": [
        f"Una Mac con Python 3.10 o más nuevo (se probó con {PY_MAC}) y Docker Desktop (se probó con {DOCKER_MAC}), con la imagen de la estación 6 y <code>python:3.6-slim</code> para las pruebas",
        "El kit de la estación 4 de «Tu GPU en casa» en <code>~/dojo-a4</code> con su <code>.venv</code>, sus fotos y su <code>modelo/</code>: el campo simulado, el reentreno corto y el paquete corren con su Python",
        "La estación 6 de esta rama hecha: la banda y el enviador en la Jetson, el receptor y <code>~/dojo-b6/recibido/</code> en tu Mac, tu registro en el puerto 5005 y su <code>decision.json</code> en <code>~/dojo-b6/borde-offline/</code>",
        "Para tu equipo: la Jetson y la laptop con su SSH listo. ≈ 2 h 30 min, de los que ≈ 40 son etiquetar a mano (estimación), ≈ 8 la ventana, ≈ 25 la sombra y ≈ 10 la vigilancia. El orden de la hoja: la imagen y la Jetson (paso 7), el lazo, el reentreno y el paquete (pasos 1 a 3), la OTA en la Jetson (paso 8) y traer las capturas (paso 9)",
    ],
    "sustituciones": [
        {"nube": "TensorRT construyendo y corriendo los dos engines en la Jetson", "local": f"Engines falsos (DOJO_OTA_FALSO=1) en contenedores de tu Mac con la imagen de la estación, Python {PY_J}", "diferencia": "El orquestador, el supervisor, el contador y la vuelta atrás son el mismo código. Un engine falso es un archivo con su sha256 que se puede corromper; no ocupa GPU ni memoria de nvmap ni tarda 7 minutos: la memoria de dos engines, los segundos de la ventana y los FPS con sombra solo los dice tu Jetson."},
        {"nube": "El reentreno en la laptop con CUDA y FP16, con todos los datos", "local": "MPS en tu Mac: 8 fotos por clase de la estación 4 y 1 época (el ensayo)", "diferencia": f"El mismo <code>reentrenar.py</code> y el mismo ONNX de salida (opset 13, con paridad). En el ensayo la prueba fija tiene 104 fotos, no 1,601: sus cifras ({float(A_CAM):.0%} → {float(D_CAM):.1%} en campo-test) dicen que el lazo funciona, no cuánto mejora el modelo del caso."},
        {"nube": "Las fotos dudosas de la banda, etiquetadas por una persona", "local": "Un campo simulado: 175 fotos de validación de la estación 4 con la luz de la banda simulada y su etiqueta verdadera (--desde-verdad)", "diferencia": "Sirve para practicar el lazo sin la Jetson. Con tu banda, la etiqueta la pones tú mirando cada foto; <code>--desde-verdad</code> es solo para el ensayo."},
        {"nube": "Un servidor de OTA para una flota (Mender, balena, AWS IoT Greengrass, un registro OCI con ORAS)", "local": "llevar.sh: el paquete por SSH desde tu Mac a una Jetson", "diferencia": "Con una flota, los equipos <b>jalan</b> la versión que les toca de un servidor, con deltas, despliegues por etapas y un tablero. Con una banda, empujar desde tu Mac basta. Las ideas de la Jetson (ranuras, contador, sombra, vigilancia) son las mismas."},
        {"nube": "Un paquete firmado (Ed25519, TUF, cosign)", "local": "El sha256 de cada archivo en el manifiesto, sin firma", "diferencia": "El sha256 detecta un archivo roto, no a quien cambió el archivo y el manifiesto juntos; tampoco impide reinstalar una versión vieja «válida» (el <code>padre</code> y el historial solo lo hacen visible). Firmar pide una llave y una biblioteca: Python 3.6 sin extras no trae Ed25519. TUF protege además contra regresar a versiones viejas y contra llaves robadas."},
        {"nube": "El contador de arranques en el bootloader (U-Boot bootcount, RAUC, Android A/B)", "local": "El supervisor dentro del contenedor (servicio_ota.py) y estado.json", "diferencia": "Allá lo lleva algo que no se actualiza con el sistema. Aquí el supervisor viene en la imagen y el paquete solo trae el modelo: un modelo roto no puede romper al que cuenta. Actualizar el supervisor es actualizar la imagen (estación 5), y eso no tiene vuelta atrás automática en esta estación."},
        {"nube": "Argo Rollouts en Kubernetes (como en c01-rollout)", "local": "ranuras.py, estado.json y el supervisor, a mano", "diferencia": "Las mismas ideas sin clúster: sombra, criterio escrito antes, promover, <i>bake time</i> y regresar. Lo que en C01 hacía el controlador mirando Prometheus, aquí lo hace el supervisor mirando las cuentas de la banda, sin red. Y lo que manda es <code>estado.json</code>: no hay Git en la Jetson."},
        {"nube": "Separar entrenamiento y prueba por bloque de tiempo", "local": "Por el hash del id de cada foto", "diferencia": "El hash es estable y no deja que una foto cambie de lado. Pero fotos casi iguales de la misma tanda pueden caer en lados distintos: con más fotos, separar por hora o por día es más estricto."},
    ],
    "arranque": "unzip borde-ota.zip && cd borde-ota\npython3 verificar.py mundo scripts ranuras rollback mac capturas",
    "python": "python3",
}

# La tabla «En la nube / En el dojo» escapa las dos primeras columnas: van en texto plano.
for _s in e["mundo"]["sustituciones"]:
    _s["nube"], _s["local"] = (re.sub(r"</?(code|b|i)>", "", _s[k]) for k in ("nube", "local"))
    assert "<" not in _s["nube"] + _s["local"], _s

# ---------------------------------------------------------------- el guiado
P_REENTRENO = "~/dojo-a4/.venv/bin/python laptop/reentrenar.py --a4 ~/dojo-a4 --campo ~/dojo-b7/campo --salida ~/dojo-b7/reentreno --dispositivo mps --subconjunto 8 --epocas 1"
P_PESOS = ("~/dojo-a4/.venv/bin/python -c \"import torch; ck = torch.load('$HOME/dojo-b7/reentreno/pesos.pt', map_location='cpu', weights_only=True); "
           "print('weights_only=True ok ·', sorted(ck['meta']))\"")
P_MANIF = ("python3 -c 'import json,glob,os; m=json.load(open(glob.glob(os.path.expanduser(\"~/dojo-b7/paquete/m2-*/manifiesto.json\"))[0])); "
           "print(json.dumps({k: m[k] for k in m if k != \"archivos\"}, indent=1)); [print(\" \", k, v[:12]) for k, v in sorted(m[\"archivos\"].items())]'")
P_PAQUETE = "~/dojo-a4/.venv/bin/python pipeline/paquete.py --reentreno ~/dojo-b7/reentreno"

G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.10 o más, las muestras completas, las copias de las estaciones 5 y 6 byte por byte, los scripts sanos y las pruebas REALES de la Mac en su lugar.",
    conceptos=["ota"],
    explica="Lo que etiqueta, separa, arma el paquete, construye la imagen y prueba las ranuras corre en tu Mac; lo que reentrena, en la laptop; lo que instala, construye el engine, corre la sombra y regresa, en la Jetson, con los scripts del kit. Tu código no usa paquetes: solo Python (el paquete, con el Python de la estación 4). "
            "<code>verificar.py mundo scripts ranuras rollback mac capturas</code> revisa Python, el caso y el criterio, las copias de las estaciones 5 y 6 (con su sha256), que el código de la imagen y de la Jetson sea de Python 3.6, corre las reglas de las ranuras con engines falsos (segundos), simula tres arranques fallidos con el supervisor, y revisa las capturas REALES de la Mac y las muestras de la Jetson y la laptop. "
            "Los otros cuatro checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version", L("p0 python")),
        cmd(SH("p0 arbol"), L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>. Las fotos del campo, el reentreno y los paquetes viven fuera, en <code>~/dojo-b7/</code>: nunca van al kit."),
        cmd(f"{V} mundo scripts ranuras rollback mac capturas", L("p0 verificar")),
        cmd(f"{V} lazo paquete criterio listo", L("p0 esqueleto"), "Es lo esperado (sale con código 1): el esqueleto todavía no hace nada."),
        cmd(SH("p0 caso"), L("p0 caso"), "Los números del caso; cada uno trae su fuente o <code>[supuesto]</code> en <code>caso.env</code>."),
        cmd(SH("p0 criterio"), L("p0 criterio"), "Los 11 números del criterio para promover y para regresar, escritos antes de la sombra. El porqué de cada uno está en la <code>nota</code> de <code>entrada/criterio.json</code>."),
        cmd(SH("p0 de-otras"), L("p0 de-otras"), "Lo que se usa de las estaciones 3, 5 y 6 viene copiado byte por byte: el orquestador importa sus funciones (la escritura atómica, la llave del engine, la banda) sin tocarlas."),
    ],
    verifica="<code>verificar.py mundo scripts ranuras rollback mac capturas</code> en verde.",
    ojo="Con tu equipo, el orden no es el de esta página: primero la imagen y la Jetson (paso 7), luego el lazo, el reentreno y el paquete (pasos 1 a 3), luego la OTA en la Jetson (paso 8) y al final traer las capturas (paso 9). Y la estación 6 tiene que estar corriendo: la imagen de esta estación se construye encima de la suya.",
))

G.append(dict(n=1, id="lazo", titulo="El lazo: las dudosas, etiquetadas por una persona",
    objetivo="Juntar las fotos dudosas, preparar la hoja para que una persona las etiquete, y escribir separar() y contar(): campo-train y campo-test por el hash del id, sin fuga.",
    conceptos=["ota", "lazo", "etiqueta-humana", "fuga"],
    explica="La estación 6 dejó en tu Mac, en <code>~/dojo-b6/recibido/</code>, los eventos de la banda y una muestra de las fotos de los productos <b>dudosos</b>: justo donde el modelo se equivoca en la bodega. <code>mac/juntar.py</code> las copia a <code>~/dojo-b7/campo/</code> (lee la base en solo lectura y revisa el sha256 de cada foto) y <code>mac/etiquetar.py</code> prepara <code>etiquetas.csv</code>. "
            "Ahí la columna <code>etiqueta</code> empieza <b>vacía</b>: la llenas tú, mirando cada foto (<code>--abrir 20</code> las abre en Vista Previa). La <code>sugerida</code> es la <b>orden</b> del pedido, lo que debía venir en la caja, y nunca lo que dijo el modelo: si la etiqueta sale del modelo, el reentreno aprende sus propios errores. Una foto borrosa, vacía o con dos productos se marca «descartar». "
            "Con las fotos etiquetadas, <code>pipeline/lazo.py</code> las separa: ≈ 30 % a <b>campo-test</b> (para medir, nunca para entrenar) y el resto a <b>campo-train</b>. La separación sale del <b>hash</b> del id, no de un número al azar: la misma foto cae siempre del mismo lado. Escribes <code>separar()</code> y <code>contar()</code>. "
            f"Sin la Jetson, <code>mac/simular_campo.py</code> arma un campo de ensayo: {SIM_N} fotos de validación de la estación 4 con «la luz de la banda» simulada; el modelo de la estación 4 acierta {SIM_OK} de {SIM_N} ({SIM_PCT} %). Todo lo de abajo es REAL, de {EQUIPO}.",
    codigo=[{"lang": "python", "path": "pipeline/lazo.py", "code": funciones("pipeline/lazo.py", ["separar", "contar"]), "nota": "<code>separar()</code> y <code>contar()</code> son tuyas; leer la hoja y escribir <code>lazo.json</code> viene hecho."}],
    comandos=[
        cmd("~/dojo-a4/.venv/bin/python mac/simular_campo.py --a4 ~/dojo-a4", L("p1 simular"), "Con el Python de la estación 4 (ONNX Runtime da el top-1 y la confianza de cada foto). SOLO para el ensayo: con tu banda, las fotos son las de la estación 6."),
        cmd(SH("p1 eventos"), L("p1 eventos"), "Lo que la banda mandó (aquí, simulado): la orden, el top-1 del modelo, su confianza y el veredicto. 175 fotos y la línea del encabezado."),
        cmd("python3 mac/etiquetar.py", L("p1 hoja")),
        cmd(SH("p1 fila"), L("p1 fila"), "La <code>sugerida</code> es la orden (Apple) aunque el modelo dijo Satsumas en otras filas; la <code>etiqueta</code>, vacía."),
        cmd("python3 mac/etiquetar.py --desde-verdad ~/dojo-b7/campo/verdad.csv", L("p1 etiquetar"), "SOLO el ensayo: llena la etiqueta con la verdad del campo simulado, como lo haría una persona. Con tus fotos, la llenas tú."),
        cmd("python3 pipeline/lazo.py", L("p1 lazo")),
        cmd("cat lazo.md", L("p1 lazo-md"), f"Con {SIM_N} fotos, varias clases quedan con muy pocas (Soy-Milk con 0): reentrenar con eso apenas las mueve. Con tu banda, el reparto lo deciden las dudas reales."),
        cmd(f"{V} lazo", L("p1 verificar"), f"El {PCT_TEST} % que cayó en campo-test sale del hash: con 175 fotos no da 30 exacto, y no tiene por qué."),
        jet("m6 juntar", "python3 mac/juntar.py",
            "En tu Mac, con <code>~/dojo-b6/recibido/</code> de tu estación 6. Segundos. Lo que deberías ver: <code>~/dojo-b7/campo/eventos.csv</code> con una fila por foto y el sha256 de cada foto revisado (una que no cuadra se rechaza; correrlo otra vez no copia nada repetido).", donde="mac-jetson"),
        jet("m7 etiquetar", "python3 mac/etiquetar.py && python3 mac/etiquetar.py --abrir 20\n# llena la columna etiqueta en ~/dojo-b7/campo/etiquetas.csv mirando cada foto; repite --abrir 20 hasta terminar\npython3 mac/etiquetar.py --revisar",
            "En tu Mac. ≈ 40 min para ≈ 400 fotos (estimación). Lo que deberías ver (la forma está arriba, REAL del ensayo): «→ …/campo/etiquetas.csv: N fotos (N nuevas) · 0 etiquetadas · faltan N» y, al terminar, <code>--revisar</code> con 0 vacías y 0 etiquetas fuera de las 13 clases. Anota cuántas corregiste contra la orden: es una cifra que nadie tiene.", donde="mac-jetson"),
        jet("m8 lazo", "python3 pipeline/lazo.py",
            "En tu Mac. Segundos. Lo que deberías ver: «→ manifest-campo.csv, lazo.json y lazo.md: N campo-train · M campo-test · …», con ≈ 30 % en campo-test, y la lista de las clases con pocas fotos.", donde="mac-jetson"),
    ],
    verifica="<code>verificar.py lazo</code> en verde: la separación sale del hash (estable), la etiqueta vacía con la orden como sugerencia, y el reentreno nunca ve campo-test.",
    ojo="Nunca llenes la columna <code>etiqueta</code> con el top-1 del modelo, ni a mano «para acabar rápido»: la etiqueta es lo único que el reentreno cree. <code>--desde-verdad</code> es solo para el campo simulado.",
    en_pagina={"conceptos": ["ota", "lazo", "etiqueta-humana", "fuga"]}))

G.append(dict(n=2, id="reentrenar", titulo="Reentrenar sin olvidar",
    objetivo="Reentrenar con el kit de la estación 4, mezclando sus fotos con campo-train, y medir antes y después en la prueba fija y en campo-test: el ensayo corto en tu Mac y la corrida de verdad en la laptop.",
    conceptos=["fine-tuning"],
    explica="<code>laptop/reentrenar.py</code> importa el pipeline de la estación 4 (su modelo, sus datos, su preprocesado) y hace un <b>ajuste fino</b> desde sus pesos: las 1,710 fotos de entrenamiento de la estación 4 <b>más</b> campo-train, con una tasa de aprendizaje baja y pocas épocas. Mezclar lo viejo es el <b>repaso</b> que evita olvidarlo. "
            "Antes y después mide dos cosas: la <b>prueba fija</b> de la estación 4 (lo viejo no se olvidó) y <b>campo-test</b> (lo nuevo sí se aprendió). Después exporta el ONNX con el <code>exportar.py</code> de la estación 4 (opset 13) y revisa su paridad con PyTorch. "
            "En la laptop corre en su GPU, con FP16 y todos los datos (<code>mac/reentrenar-laptop.sh</code> lo lleva, lo corre por SSH y lo trae). En tu Mac corre un <b>ensayo</b> en MPS con 8 fotos por clase y 1 época: sirve para ver que el lazo funciona, no para medir el modelo del caso.",
    codigo=[{"lang": "python", "path": "laptop/reentrenar.py", "code": funciones("laptop/reentrenar.py", ["filas_campo", "filas_campo_test"], base=KIT),
             "nota": "Viene en el kit. Lo que entra a entrenar y lo que solo se usa para medir: campo-test nunca entra al entrenamiento."}],
    comandos=[
        cmd(P_REENTRENO, L("p2 reentrenar"),
            f"{REAL_MAC}, en MPS. La prueba fija se queda en {float(A_PRU):.1%} y campo-test sube de {float(A_CAM):.1%} a {float(D_CAM):.1%}: con {TEST} fotos, ± {EE_MEJ} pt. En {MIN_MPS} min. El ONNX sale con el mismo sha256 cada vez (el ensayo es reproducible): <code>{ONNX12}…</code>."),
        cmd("sed -n '/^### config/,/^### reentreno_json/p' ~/dojo-b7/reentreno/reentreno.txt", L("p2 captura"), "La captura que dejó el reentreno, la misma forma que trae la laptop. <code>entrada/mac-reentreno.txt</code> es la de otra corrida igual (REAL): mismos números, otra velocidad."),
        cmd("sed -n '/^### config/,/^### reentreno_json/p' entrada/reentreno.txt", L("p2 laptop"),
            f"{MUESTRA_L}: CUDA, FP16, batch 96, 2 épocas y los datos completos (1,710 + {TRAIN}; la prueba fija de 1,601). Antes, {float(LA_PRU):.2%} (la muestra FP16 de la estación 4) y {float(LA_CAM):.1%} en campo-test; después, {float(LD_PRU):.2%} y {float(LD_CAM):.1%}: <b>ilustrativos</b>. Su <code>onnx_sha256</code> es el del ONNX REAL del ensayo de tu Mac, a propósito, para que la cadena de versiones de las muestras de la Jetson cierre."),
        cmd(P_PESOS, L("p2 pesos"), "Desde PyTorch 2.6, <code>torch.load</code> abre solo tensores y tipos simples (<code>weights_only=True</code>): el <code>meta</code> se guarda con números, textos y listas, o el <code>exportar.py</code> de la estación 4 no podría leerlo."),
        jet("l1 reentreno", "bash mac/reentrenar-laptop.sh",
            "Se escribe en tu Mac y corre en la laptop por SSH. ≈ 1 min de copias + ≈ 2–5 min de reentreno (estimación). Lo que deberías ver (la forma es la de <code>entrada/reentreno.txt</code>, MUESTRA): <code>### config</code> con <code>dispositivo=cuda precision=fp16</code> y los datos completos, <code>### antes</code>, una línea por época, <code>### despues</code>, <code>### export</code> con <code>opset=13</code> y <code>paridad_ok=True</code>, y al final <code>~/dojo-b7/reentreno/</code> en tu Mac. Tus cifras son las que valen.", donde="propia"),
    ],
    verifica="El reentreno deja en <code>~/dojo-b7/reentreno/</code> el ONNX, sus etiquetas, la receta, la paridad, <code>pesos.pt</code> (se abre con <code>weights_only=True</code>) y <code>reentreno.json</code> con antes y después. <code>verificar.py lazo</code> revisa que no entrene con campo-test.",
    ojo="Si la laptop no está, el ensayo de la Mac basta para seguir con la página; para la Jetson, el paquete tiene que salir del reentreno de la laptop.",
    en_pagina={"conceptos": ["fine-tuning"]}))

G.append(dict(n=3, id="paquete", titulo="El gate y el paquete",
    objetivo="Escribir gate() (no olvida, sí aprende, con su error) y manifiesto() (el sha256 de cada archivo, la versión y su padre), y armar el paquete que viaja a la Jetson.",
    conceptos=["gate", "error-estandar", "paquete"],
    explica="Antes de mandar nada, el <b>gate</b>: con <code>reentreno.json</code>, el modelo nuevo no puede caer más de 0.5 pt en la prueba fija (lo que la estación 2 deja caer a FP16) y tiene que mejorar al menos 2 pt en campo-test. Y dice el <b>error estándar</b> de campo-test, porque con pocas fotos una mejora grande puede ser mucho más chica. "
            "Si pasa, <code>paquete.py</code> arma <code>~/dojo-b7/paquete/m2-&lt;sha12&gt;/</code>: el ONNX y su contrato de la estación 4, <code>criterio.json</code> (fijado antes de la sombra), <code>reentreno.json</code>, y <code>verificacion/</code>: 32 recortes de campo-test en uint8 con los logits que dio ONNX Runtime en tu Mac, para que la Jetson compruebe su engine contra eso. "
            "El <b>manifiesto</b> lista el sha256 de cada archivo, la versión (<code>m2-</code> y los 12 primeros del sha256 del ONNX) y su <b>padre</b> (la versión de la que sale). No viajan <code>pesos.pt</code> ni las fotos. Escribes <code>gate()</code> y <code>manifiesto()</code>.",
    codigo=[{"lang": "python", "path": "pipeline/paquete.py", "code": funciones("pipeline/paquete.py", ["gate", "manifiesto"]), "nota": "<code>gate()</code> y <code>manifiesto()</code> son tuyas; los recortes de verificación y copiar los archivos vienen hechos."}],
    comandos=[
        cmd(P_PAQUETE, L("p3 paquete"), f"{REAL_MAC}, con el reentreno del ensayo. Pasa: cae {CAE} pt y mejora {MEJORA} ± {EE_MEJ} pt. Pasa con mucha incertidumbre: con {TEST} fotos, la mejora de verdad puede ser bastante más chica."),
        cmd(P_MANIF, L("p3 manifiesto"), "Lo que la Jetson revisa archivo por archivo, y la cadena: este paquete sale de <code>m1-…</code>, el modelo de la estación 4 que hoy corre en la banda."),
        cmd("du -sh ~/dojo-b7/paquete/m2-*; du -sh ~/dojo-b7/paquete/m2-*/verificacion", L("p3 tamano"), f"<code>du</code> cuenta en MiB: {PQ_MB} MB son ≈ 94 MiB, y {VER_MB} MB ≈ 4.6 MiB. En float32 los recortes pesarían ≈ 19.3 MB."),
        cmd(f"{V} paquete", L("p3 verificar")),
        jet("m9 paquete", P_PAQUETE,
            "En tu Mac, con el reentreno de la laptop en <code>~/dojo-b7/reentreno/</code>. ≈ 30 s. Lo que deberías ver: la línea <code>[gate]</code> con la prueba fija y campo-test antes y después, «✓ pasa el gate · paquete m2-… (padre m1-…)» con ≈ 99 MB y «siguiente: bash mac/llevar.sh --paquete …». Si dice «✗ no pasa», con su razón: más etiquetas (paso 1) y otra vez.", donde="mac-jetson"),
    ],
    verifica="<code>verificar.py paquete</code> en verde: el gate atrapa al que olvida y al que no aprende, el manifiesto trae el sha256 de cada archivo, y <code>ranuras.py</code> acepta el paquete y rechaza uno con un archivo cambiado.",
    ojo="El paquete corre con el Python de la estación 4 (<code>~/dojo-a4/.venv/bin/python</code>): necesita numpy, Pillow y ONNX Runtime para los recortes y sus logits. Con <code>python3</code> a secas falla al importar.",
    en_pagina={"conceptos": ["gate", "error-estandar", "paquete"], "precalculos": ["campo", "red"]}))

G.append(dict(n=4, id="ranuras", titulo="Dos ranuras y un puntero (REAL en tu Mac)",
    objetivo="Ver cómo instala ranuras.py: siempre en la ranura que no corre, archivo por archivo con su sha256, y un puntero que cambia de un golpe; y probar sus reglas en tu Mac con engines falsos.",
    conceptos=["ranuras", "atomica"],
    explica="En la Jetson, el volumen nuevo <code>dojo-modelos</code> guarda dos <b>ranuras</b>, <code>/modelos/ranuras/a</code> y <code>b</code>, y <code>estado.json</code>: cuál es la activa, cuál la anterior, cuál está en sombra y en qué fase va. La primera vez, <code>adoptar</code> pone en la ranura <code>a</code> el modelo que la imagen ya traía (el de la estación 4) y reusa su engine. "
            "<code>instalar</code> copia el paquete a un temporal en el mismo volumen (<code>.b.tmp-…</code>), hace <code>fsync</code> de cada archivo, vuelve a revisar cada sha256 y solo entonces cambia los nombres con dos <code>rename</code>. Nunca escribe en la activa ni en la que está en sombra. "
            "<code>estado.json</code> se escribe de forma <b>atómica</b> (temporal, <code>fsync</code>, <code>rename</code>, <code>fsync</code> de la carpeta): un corte de luz deja el viejo o el nuevo. Y <code>reparar</code>, en cada arranque, deshace lo que un corte dejó entre los dos <code>rename</code> y borra los temporales. "
            f"<code>mac/probar-ranuras.sh</code> corre el mismo <code>ranuras.py</code> de la imagen en tu Mac, con engines falsos y tres carpetas en lugar de los volúmenes: segundos, sin Docker. {REAL_MAC}.",
    codigo=[{"lang": "python", "path": "imagen/ota/ranuras.py", "code": funciones("imagen/ota/ranuras.py", ["reparar", "poner_en_ranura"], base=KIT),
             "nota": "Viene en el kit (Python 3.6). El orden importa: copiar al temporal, revisar, y solo al final los dos <code>rename</code>; <code>reparar()</code> arregla lo que un corte deja a la mitad."}],
    comandos=[
        cmd(SH("p4 estado"), L("p4 estado"), "Dónde está cada cosa en <code>ranuras.py</code>."),
        cmd("bash mac/probar-ranuras.sh .taller/ranuras.txt", L("p4 probar"),
            f"{REAL_MAC}, con Python {PY_MAC} y engines falsos. Aquí deja la captura en <code>.taller/</code> para no pisar <code>entrada/mac-ranuras.txt</code>; sin argumento, la deja ahí. Las 11 reglas: adoptar, instalar en la que no corre, un byte cambiado (10), promover sin engine (14), reparar, la memoria (6), la ventana, instalar durante la sombra (11), promover sin evaluar (13) y el criterio cambiado (12)."),
        cmd(f"{V} ranuras", L("p4 verificar")),
    ],
    verifica="<code>verificar.py ranuras</code> en verde: las 11 reglas, cada «no» con su código.",
    ojo="Nunca borres <code>dojo-modelos</code> ni <code>dojo-motores</code> en la Jetson: ahí viven las dos ranuras y sus engines, y regresar depende de que la anterior siga ahí.",
    en_pagina={"conceptos": ["ranuras", "atomica"], "precalculos": ["disco"]}))

G.append(dict(n=5, id="ventana", titulo="Construir antes de cambiar: la ventana",
    objetivo="Entender por qué el engine nuevo se construye y se verifica en la Jetson antes de cambiar de ranura, por qué no cabe con la banda corriendo, y cómo la ventana la hace el propio contenedor.",
    conceptos=["engine-local", "ventana"],
    explica="Un engine de TensorRT solo sirve en la versión de TensorRT y la GPU donde se construyó: por eso viaja el ONNX y la Jetson construye. Se construye <b>antes</b> de cambiar de ranura y se <b>verifica</b>: los 32 recortes del paquete contra los logits de tu Mac. Su sha256 queda en la ranura y se revisa otra vez justo antes de promover. "
            f"Construir pide {CASO['WORKSPACE_MIB']} MiB de workspace más ≈ {CASO['RESERVA_CONSTRUIR_MIB']} de reserva (la guarda de la estación 2), y con la banda corriendo quedan ≈ {mil(CASO['LIBRE_CON_BANDA_MIB'])} (MUESTRA de la estación 4): <b>no cabe</b>. Si no alcanza, NVIDIA dice que se libere toda la memoria posible antes de reintentar. Por eso la <b>ventana</b>: la banda se para un rato, construye y vuelve. "
            "<code>jetson/construir.sh b</code> primero intenta en caliente (sale con 6: queda en la captura para que se vea por qué); luego sube el tope de memoria del contenedor con <code>docker update</code> y escribe <code>fase=construir</code> en <code>estado.json</code>. El supervisor de la banda lo nota, sale, Docker lo levanta y, <b>antes</b> de arrancar la banda, construye y verifica; al terminar vuelve a la fase normal con el modelo de siempre. "
            "¿Por qué no <code>docker stop</code>? Con <code>--restart unless-stopped</code>, Docker levanta la banda salga como salga, salvo que alguien la haya parado con <code>docker stop</code> o <code>docker kill</code>: esa no vuelve, ni después de un corte de luz. Con la ventana, si se va la luz a media construcción, al volver la banda sigue construyendo sola.",
    codigo=[{"lang": "bash", "path": "jetson/construir.sh", "code": code("jetson/construir.sh", KIT), "nota": "Viene en el kit; corre en la Jetson. Nunca <code>docker stop</code>."}],
    comandos=[
        cmd(SH("p5 memoria"), L("p5 memoria"), f"{MUESTRA} (<code>entrada/construir-b.txt</code>): la memoria con la banda corriendo, lo que pide construir y el alto con el código 6."),
        cmd(SH("p5 ventana"), L("p5 ventana"),
            f"{MUESTRA}. La captura tiene dos secciones <code>### ventana</code>: la primera es lo que contestó <code>ranuras.py --ventana</code> al pedirla; la segunda, el resultado. En la espera, la banda reiniciándose, construyendo y de vuelta en la fase normal a los {S_PARADA} s (446.53 de construir, la muestra de la estación 5)."),
    ],
    verifica="Sabes decir por qué el engine se construye en la Jetson, por qué antes de cambiar, por qué no cabe con la banda corriendo y por qué la ventana no usa <code>docker stop</code>. En tu Jetson, el paso 8 lo hace de verdad.",
    ojo="Si en tu Jetson construir sí cabe con la banda corriendo (la guarda de 2,324 MiB es un supuesto), <code>construir.sh</code> lo hace en caliente y no hay ventana: la captura lo dice. Nunca <code>docker stop banda</code> a mano.",
    en_pagina={"conceptos": ["engine-local", "ventana"], "precalculos": ["ventana"]}))

G.append(dict(n=6, id="criterio", titulo="La sombra y el criterio escrito antes",
    objetivo="Escribir evaluar_sombra() (promover, rechazar o esperar, con la diferencia pareada y su error) y evaluar_vigilancia() (seguir, confirmar o regresar), en Python 3.6.",
    conceptos=["sombra", "campeon", "criterio", "no-inferioridad"],
    explica="Con el engine nuevo listo, <code>ota.sh sombra iniciar b</code> pone la banda en <b>sombra</b>: los dos engines en el mismo proceso, el de siempre (el <b>campeón</b>) decide cada cuadro y el nuevo (el <b>retador</b>) corre en 1 de cada 3 y solo se anota. Una fila por producto en <code>sombra-&lt;version&gt;.csv</code> y una por cuadro con los ms crudos en <code>sombra-&lt;version&gt;-ms.csv</code>. "
            "En la banda nadie etiqueta: la sombra no sabe cuál acierta. Mide que el nuevo <b>no rompe</b> lo que ya estaba bien y no deja más dudosos; que es <b>mejor</b> lo midió el gate. Las reglas, en orden: una caída rechaza; con menos de 1,000 pares, esperar; los dudosos con <b>no inferioridad</b> (a lo más 1 pt más que el campeón, con la diferencia <b>pareada</b> y su error estándar); el acuerdo solo donde el campeón acertó firme (≥ 0.97); y el p99 de los ms crudos (≤ 1.5 veces el del campeón, con al menos 500 cuadros). "
            "Los números viven en <code>criterio.json</code>, escrito <b>antes</b>: su sha256 queda en <code>estado.json</code> al iniciar la sombra y, si alguien lo cambia, <code>evaluar</code> se niega (12). Después de promover, <code>evaluar_vigilancia()</code>: a los 400 productos confirma, o regresa si los dudosos pasan la tasa de la sombra por más de 3 errores estándar o los FPS caen bajo 15. "
            "<code>criterio.py</code> es tuyo y corre en dos lados: en tu Mac (aquí) y dentro de la imagen, en la Jetson. Por eso es Python 3.6: nada de <code>:=</code>, <code>dataclasses</code> ni <code>list[str]</code>.",
    codigo=[{"lang": "python", "path": "pipeline/criterio.py", "code": funciones("pipeline/criterio.py", ["evaluar_sombra", "evaluar_vigilancia"]),
             "nota": "Las dos son tuyas (Python 3.6). <code>percentil()</code>, <code>con_sombra()</code> y <code>mediana()</code> vienen hechas, arriba del archivo."}],
    comandos=[
        cmd(f"{V} criterio", L("p6 criterio-esqueleto"), "Con el esqueleto (sale con código 1)."),
        cmd(f"{V} criterio rollback", L("p6 verificar"), f"{REAL_MAC}: siete sombras de prueba y cuatro vigilancias, cada una con la decisión que tiene que dar. Y <code>rollback</code>: el supervisor, con tu criterio, regresa solo después de tres arranques fallidos."),
    ],
    verifica="<code>verificar.py criterio</code> en verde: bueno → promover; pocos pares → esperar; una caída, más dudosos, rompe lo que estaba bien o lento → rechazar; pocos cuadros → esperar; y la vigilancia confirma o regresa donde toca.",
    ojo="Si el candidato quedó cerca del margen, no se mueve el margen: se junta más sombra o más etiquetas. Cambiar <code>entrada/criterio.json</code> después de iniciar la sombra es empezar otra sombra.",
    en_pagina={"conceptos": ["sombra", "campeon", "criterio", "no-inferioridad"], "precalculos": ["pares", "vigilancia", "sombra"]}))

G.append(dict(n=7, id="imagen", titulo="La imagen y la vuelta atrás en Docker; de tu Mac a la Jetson",
    objetivo="Construir la imagen como una capa encima de la de la estación 6, probarla con Python 3.6 y los 5 escenarios de la vuelta atrás en tu Mac, y llevarla a la Jetson con el modelo de siempre en la ranura a.",
    conceptos=["contador"],
    explica="La imagen de esta estación parte de la de la estación 6 (<code>FROM</code>) y le agrega una sola capa, <code>/opt/dojo/ota/</code>, con tu <code>criterio.py</code> dentro: a la Jetson solo viaja esa capa. Su punto de entrada es el <b>supervisor</b> (<code>servicio_ota.py</code>): repara, lee <code>estado.json</code>, construye si toca ventana, y arranca la banda de la estación 6 como proceso hijo, con el engine de la ranura activa (o los dos, en sombra). "
            "Después de promover, el supervisor lleva el <b>contador de arranques</b>: suma 1 en <code>estado.json</code> <b>antes</b> de arrancar el modelo nuevo; si llega a «sana» (corre, late y ya decidió 5 productos), confirma; si suma 3 sin llegar, regresa solo a la anterior antes de arrancar la banda. Y si el modelo se cuelga, el supervisor tiene su reloj: a los 180 s lo mata y sale con 17 (el HEALTHCHECK de Docker solo marca «unhealthy», no reinicia). "
            f"<code>mac/probar-rollback.sh</code> lo prueba de verdad en tu Mac con la imagen y engines <b>falsos</b> (no es TensorRT): un candidato bueno que se confirma, uno que no carga en la banda, uno peor, uno que se ve bien en la sombra y peor en campo, un engine corrupto, y <code>docker kill</code> a media ventana y a media copia. {S_ROLL} s, fallas 0. "
            "Con tu equipo, este paso va primero: la imagen, las pruebas con tu imagen, los scripts a la Jetson, el servicio reinstalado y <code>adoptar</code>.",
    codigo=[{"lang": "python", "path": "imagen/ota/servicio_ota.py", "code": funciones("imagen/ota/servicio_ota.py", ["preparar_arranque"], base=KIT),
             "nota": "Viene en el kit (Python 3.6): lo que hace el supervisor antes de cada arranque. El contador sube ANTES de arrancar: si el arranque mata el proceso, ya quedó contado."}],
    comandos=[
        cmd(SH("p7 dockerfile"), L("p7 dockerfile"), "Solo las instrucciones: <code>FROM</code> la imagen de la estación 6 (su etiqueta llega como <code>--build-arg</code>), una <code>COPY</code>, el volumen, el <code>HEALTHCHECK</code> y el supervisor como punto de entrada."),
        cmd(SH("p7 construir"), L("p7 construir"),
            f"La captura REAL de <code>mac/construir.sh</code>: {CAPAS_BASE} capas de la imagen de la estación 6 y {CAPAS_NUEVAS} nueva, {int(B_IMG) - int(B_BASE):,} B más, en {S_CONSTRUIR_MAC} s con la caché."),
        cont(SH("p7 py36"), L("p7 py36"),
             f"{CONTENEDOR}. Los cinco módulos se importan en Python {PY_J} (y en <code>python:3.6-slim</code>, {PY_SLIM}), nada de lo que 3.6 no tiene, tu <code>criterio.py</code> con una sombra y tres vigilancias de números conocidos, y las 11 reglas de las ranuras otra vez, dentro de la imagen."),
        cont(SH("p7 rollback"), L("p7 rollback"), f"{FALSOS}. Solo las líneas de resultado: los 5 escenarios, fallas 0, {S_ROLL} s."),
        cont("sed -n '/^### b-cae-en-la-banda/,/^### c-peor/p' entrada/mac-rollback.txt", sed_n("entrada/mac-rollback.txt", "b-cae-en-la-banda", "c-peor"),
             f"{FALSOS}. El escenario que importa: un candidato que en el contenedor de la OTA sí carga y en la banda no. La sombra lo rechaza por caídas; promovido a la fuerza, tres arranques sin llegar a sana y <b>regresa solo</b> a la ranura a en {S_REGRESO} s (con <code>ARRANQUE_MAX_S=20</code> para la prueba)."),
        cont("sed -n '/^### e-docker-kill/,/^### resumen/p' entrada/mac-rollback.txt", sed_n("entrada/mac-rollback.txt", "e-docker-kill", "resumen"),
             f"{FALSOS}. <code>docker kill</code> a media ventana: la banda queda <code>exited</code> y <code>unless-stopped</code> no la levanta (cuenta como parada a mano); con <code>docker start</code> sigue construyendo sola. Y a media copia: <code>estado.json</code> no cambió y <code>reparar</code> borró el temporal."),
        jet("m1 estacion6", "cp ~/dojo-b6/borde-offline/decision.json entrada/estacion6/",
            "En tu Mac. Segundos. Copia la decisión de TU estación 6 (la de muestra se reemplaza): de ahí sale la imagen base. Lo que deberías ver: nada (<code>cp</code> no imprime); después, <code>python3 verificar.py mundo</code> dice «la decisión de la estación 6 (dojo/banda-offline:&lt;tu huella&gt;)».", donde="mac-jetson"),
        jet("m2 construir", "bash mac/contexto.sh && bash mac/construir.sh",
            "En tu Mac, con la imagen de la estación 6 en tu Docker. ≈ 30 s. Lo que deberías ver (la forma es la de <code>entrada/construir.txt</code>, REAL del kit): el build con una sola <code>COPY</code>, y en la captura <code>### mac</code>, <code>### comando</code>, <code>### buildx</code>, <code>### codigo</code> 0, <code>### segundos</code>, <code>### imagen</code> con <code>dojo/banda-ota:&lt;huella&gt;</code>, <code>### capas</code> con <code>capas_nuevas 1</code>, <code>### historia</code> y <code>### fin</code>.", donde="mac-jetson"),
        jet("m3 subir", "bash mac/subir.sh",
            "En tu Mac, con tu registro de la estación 5 en el puerto 5005. Segundos. Lo que deberías ver: «capas que ya estaban: N», una sola «subió», y la línea para la Jetson: «→ entrada/subir.txt · en la Jetson: bash ~/dojo/ota/jalar.sh &lt;ip-de-tu-mac&gt;:5005/dojo/banda-ota:&lt;huella&gt;». Anótala.", donde="mac-jetson"),
        jet("m4 pruebas", "bash mac/probar-ranuras.sh && bash mac/probar-py36.sh && bash mac/probar-rollback.sh",
            f"En tu Mac, con Docker Desktop prendido y tu imagen ya construida. ≈ 10 s + ≈ 2 min + ≈ 5 min. Las tres pruebas con tu imagen; arrancan y borran contenedores y volúmenes <code>dojo-prueba-*</code>. Lo que deberías ver: «fallas 0» en <code>mac-ranuras.txt</code>, <code>mac-py36.txt</code> y <code>mac-rollback.txt</code> (el kit tardó {S_ROLL} s en la de rollback). Tus segundos cambian; las decisiones no deberían.", donde="mac-jetson"),
        jet("m5 llevar", "bash mac/llevar.sh",
            "En tu Mac, con la Jetson en tu red. Segundos. Lo que deberías ver: los scripts de <code>jetson/</code> y <code>caso.env</code> en <code>jetson-dojo:~/dojo/ota/</code>.", donde="mac-jetson"),
        jet("j1 preparar", f"{SSH} 'bash ~/dojo/ota/preparar.sh'",
            f"En la Jetson. ≈ 10 s; no cambia nada. Lo que deberías ver (la forma está en <code>entrada/preparar.txt</code>, MUESTRA): <code>### estacion6</code> con los archivos de la 6 en «ok», <code>### imagen</code>, <code>### volumenes</code> (<code>dojo-modelos</code> «no existe (lo crea el primer uso)»), <code>### banda</code> «running salud=healthy restart=unless-stopped», <code>### memoria</code> con <code>MemAvailable</code> y <code>necesita_construir_mb {NECESITA}</code>, <code>### disco</code> y <code>### fin</code>. La muestra dice ≈ 2,106 MiB disponibles con la banda: tu número es el que vale (por verificar)."),
        jet("j2 jalar", f"{SSH} 'bash ~/dojo/ota/jalar.sh <ip-mac>:5005/dojo/banda-ota:<huella>'",
            "En la Jetson. Segundos: solo baja una capa. La línea exacta la dio <code>subir.sh</code>. Lo que deberías ver (MUESTRA en <code>entrada/jalar.txt</code>): las capas de la estación 6 «Already exists», <b>una</b> «Pull complete», «codigo 0» y <code>linux/arm64</code>."),
        jet("j3 servicio", f"{SSH} 'bash ~/dojo/ota/servicio.sh instalar'",
            "En la Jetson. ≈ 1 min (espera el HEALTHCHECK). Reinstala <code>banda</code> y <code>enviador</code> con la imagen nueva; la banda, además, con <code>-v dojo-modelos:/modelos</code>. Lo que deberías ver: <code>### config</code>, los dos <code>docker run</code> con <code>--restart unless-stopped</code> (el de la banda con <code>--runtime nvidia</code>), la espera hasta «healthy» en los dos, y en <code>### supervisor</code> «sin estado.json: la banda de la estación 6 tal cual (falta adoptar)». Ojo con la MUESTRA de <code>entrada/servicio.txt</code>: salió de contenedores de la Mac sin receptor ni GPU, por eso ahí el enviador queda «restarting» y el inspect dice <code>runtime=runc</code>; en tu Jetson, los dos «healthy» y la banda con <code>runtime=nvidia</code>."),
        jet("j4 adoptar", f"{SSH} 'bash ~/dojo/ota/ota.sh adoptar'",
            "En la Jetson. Segundos. El modelo que la imagen ya traía entra a la ranura <code>a</code> como <code>m1-&lt;sha12 del ONNX&gt;</code>. Lo que deberías ver (MUESTRA en <code>entrada/adoptar.txt</code>): <code>### gpu</code> con <code>gpu_ok si</code> y <code>tensorrt 8.2.1.8</code>, «engine el de la estación 5 (misma llave)» (se reusa, no se construye), y en <code>### ranuras</code> «a lista m1-…» y «b vacia»."),
    ],
    verifica="<code>verificar.py scripts mac rollback</code> en verde: la imagen con una capa nueva, Python 3.6 en la imagen, los 5 escenarios de la vuelta atrás y el contador que regresa solo.",
    ojo="Las pruebas de la Mac arrancan y borran contenedores y volúmenes <code>dojo-prueba-*</code>; nunca tocan <code>banda</code>, <code>enviador</code> ni los volúmenes de verdad. En la Jetson, nunca <code>docker stop banda</code> ni <code>docker kill</code>: la deja «parada a mano» y no vuelve ni con un corte.",
    en_pagina={"conceptos": ["contador"], "precalculos": ["regreso"]}))

G.append(dict(n=8, id="jetson", titulo="La OTA en la Jetson: instalar, ventana, sombra, promover y vigilar",
    objetivo="Llevar el paquete, instalarlo en la ranura b, construir su engine en la ventana, correrlo en sombra ≈ 25 min, evaluarlo contra el criterio, promoverlo y vigilarlo hasta que se confirma (o regresa solo).",
    conceptos=["vigilancia"],
    explica="Ahora todo junto, en tu Jetson, en este orden. <code>llevar.sh --paquete</code> manda el paquete por SSH a un nombre temporal y lo renombra al final. <code>ota.sh instalar</code> lo revisa y lo copia a la ranura <code>b</code> (la activa sigue siendo <code>a</code>). <code>construir.sh b</code> abre la ventana (paso 5). "
            "<code>ota.sh sombra iniciar b</code> sube el tope de memoria del contenedor a 1408 MB y la banda se reinicia sola con los dos engines; en ≈ 25 min junta 1,000 pares (<code>estado.sh</code> dice cuántos van). <code>ota.sh evaluar</code> aplica tu criterio: promover, esperar o rechazar, con sus razones. "
            "Si dice promover, <code>ota.sh promover</code> revisa otra vez el sha256 del engine y escribe de un golpe <code>activa=b</code>, <code>anterior=a</code>, <code>fase=vigilancia</code>. La banda se reinicia con el modelo nuevo y empieza la <b>vigilancia</b>: el contador de arranques y, a los 400 productos (≈ 10 min), confirmar o regresar. <code>vigilar.sh</code> solo mira; decide el supervisor, sin la Mac. "
            "Si <code>evaluar</code> dice rechazar: <code>ota.sh sombra parar</code> y de vuelta al lazo (más etiquetas). Nunca se promueve «a ver qué pasa»: <code>promover --forzar</code> existe para emergencias y queda en el historial, sin base para la vigilancia.",
    codigo=[{"lang": "python", "path": "imagen/ota/ranuras.py", "code": funciones("imagen/ota/ranuras.py", ["regresar"], base=KIT),
             "nota": "Viene en el kit (Python 3.6): regresar. Solo si la anterior sigue lista y su engine cuadra; la que falló queda «regresada» y no se vuelve a promover sin reinstalarla."}],
    comandos=[
        jet("m10 llevar-paquete", "bash mac/llevar.sh --paquete ~/dojo-b7/paquete/m2-<sha12>",
            "En tu Mac, con la versión que dio <code>paquete.py</code>. 1 a 10 s por cable (lo mide). Lo que deberías ver: el paquete en <code>jetson-dojo:~/dojo/ota/entrante/m2-…/</code> y <code>entrada/llevar-m2-….txt</code> con los bytes (≈ 99 MB), los segundos y los MB/s: tu red de verdad.", donde="mac-jetson"),
        jet("j5 instalar", f"{SSH} 'bash ~/dojo/ota/ota.sh instalar m2-<sha12>'",
            "En la Jetson. ≈ 10–20 s (copia ≈ 99 MB a la microSD y calcula sus sha256). Lo que deberías ver (MUESTRA abajo): <code>### paquete</code> con <code>hash_ok si</code>, <code>### instalar</code> con <code>destino b</code>, los bytes y <code>s_copiar</code>, y en <code>### ranuras</code> «b copiada m2-…»; la activa sigue siendo <code>a</code>."),
        cmd("sed -n '/^### paquete/,/^### estado/p' entrada/instalar.txt", sed_n("entrada/instalar.txt", "paquete", "estado"),
            f"{MUESTRA}. Los 9.8 s de copia son un supuesto (≈ 99 MB a los 10 MB/s de una microSD A1); tu Jetson dice cuánto."),
        jet("j6 construir", f"{SSH} 'bash ~/dojo/ota/construir.sh b'",
            "En la Jetson. ≈ 8 min con la banda parada. Lo que deberías ver (la forma está en <code>entrada/construir-b.txt</code>, MUESTRA, paso 5): <code>### en_caliente</code> con el alto 6 (si tu Jetson tiene memoria de sobra, construye ahí y no hay ventana), <code>### tope_ventana</code> 3072 MB, la espera (construir → normal) y <code>### ventana</code> con <code>resultado lista</code>, <code>s_construir</code>, <code>s_parada</code> y <code>verificacion True</code>; al final el tope de vuelta a 1152 y «b lista m2-…»."),
        jet("j7 sombra", f"{SSH} 'bash ~/dojo/ota/ota.sh sombra iniciar b'\n# ≈ 25–30 min de banda; para ver cuántos pares van:\n{SSH} 'bash ~/dojo/ota/estado.sh'",
            "En la Jetson. Segundos, y después ≈ 26 min de banda. Lo que deberías ver (MUESTRA abajo): «iniciada ranura b», el <code>criterio_sha256</code> que queda fijo, <code>pares_min 1000</code>, la fase «sombra» y, en <code>### memoria_banda</code>, el tope en 1408 MB. Mide también <code>tegrastats</code> o <code>MemAvailable</code> con los dos engines: es la cifra que nadie tiene."),
        cmd("sed -n '/^### sombra/,/^### estado/p' entrada/sombra-iniciar.txt", sed_n("entrada/sombra-iniciar.txt", "sombra", "estado"), f"{MUESTRA}."),
        jet("j8 evaluar", f"{SSH} 'bash ~/dojo/ota/ota.sh evaluar'",
            "En la Jetson. Segundos. Lo que deberías ver (MUESTRA abajo): <code>### evaluar</code> con la versión, las filas, <code>cuadros_ms</code>, la <code>decision</code> (promover, esperar o rechazar) y su <code>razon</code>, y las métricas: tasas de dudosos, la diferencia pareada con su error, el acuerdo en los ok firmes, el p99 de cada uno y los FPS."),
        cmd("sed -n '/^### evaluar/,/^### codigo/p' entrada/evaluar.txt", L("p8 evaluar"),
            f"{MUESTRA}. Las cifras de esta sombra son <b>ilustrativas</b>: en la Mac los dos engines falsos dan lo mismo (0.0 ± 0.0), y la muestra pone unas plausibles: dudosos {float(T_CAMP):.1%} → {float(T_CAND):.1%} ({DIF} ± {EE_DIF} pt), acuerdo {ACU} en {FIRMES} ok firmes, p99 {P99A} contra {P99B} ms ({P99R}×). Los {DESAC} desacuerdos donde el campeón decía «no» se cuentan y no deciden: pueden ser justo el arreglo."),
        jet("j9 promover", f"{SSH} 'bash ~/dojo/ota/ota.sh promover'\n# solo si evaluar dijo «promover»; si dijo «rechazar»:\n{SSH} 'bash ~/dojo/ota/ota.sh sombra parar'",
            "En la Jetson. Segundos. Lo que deberías ver (la forma está en <code>entrada/promover.txt</code>, MUESTRA): <code>### promover</code> con la ranura b, la versión, la anterior (a), el <code>engine_sha256</code> «(revisado otra vez)», <code>forzado no</code> y «fase vigilancia…»; y el tope de memoria de vuelta a 1152 MB."),
        jet("j10 vigilar", f"{SSH} 'bash ~/dojo/ota/vigilar.sh'",
            f"En la Jetson. ≈ 10–11 min. Solo mira (cada 30 s); decide el supervisor. Lo que deberías ver (MUESTRA abajo): una línea por paso con la fase, la activa, los intentos, los productos, los dudosos, los FPS y la salud, hasta que la fase vuelve a «normal», y en <code>### historial</code> un «confirmar» a los ≥ {CRIT['vigilancia_min_productos']} productos (o un «regresar», con su razón)."),
        cmd("sed -n '/^### espera/,/^### fin/p' entrada/vigilancia.txt | tail -6", L("p8 vigilancia"),
            f"{MUESTRA}: confirma a los {V_PROD} productos con dudosos {V_TASA} contra el límite {V_LIM} (la tasa de la sombra, {float(T_CAND):.1%}, + 3 errores estándar). La decisión es la que dio <code>criterio.py</code> en la Mac con esas cuentas."),
        jet("j11 historial", f"{SSH} 'bash ~/dojo/ota/ota.sh historial'",
            f"En la Jetson. Segundos. Lo que deberías ver (MUESTRA en <code>entrada/historial.txt</code>): una línea JSON por evento, en orden: adoptar, instalar, la ventana, construir, sana, sombra_iniciar, evaluar, promover, arranque, sana y confirmar ({N_HIST} en la muestra)."),
        cmd("grep -c '\"tipo\"' entrada/historial.txt", str(N_HIST), f"{MUESTRA}: los eventos del historial de la corrida de muestra."),
        cmd(SH("p8 capturas"), L("p8 capturas"), "La primera línea de cada captura de la Jetson y la laptop: todas dicen «MUESTRA del kit» hasta que <code>traer.sh</code> traiga las tuyas."),
    ],
    verifica="En tu Jetson: la ranura b «lista» con su engine verificado, la sombra con ≥ 1,000 pares, <code>evaluar</code> con su decisión, y la vigilancia que confirma (o regresa sola, con su razón). <code>verificar.py capturas</code> revisa la forma de cada captura.",
    ojo="Si algo sale mal a media OTA, no se arregla a mano: <code>bash ~/dojo/ota/estado.sh</code> y <code>ssh jetson-dojo 'bash ~/dojo/ota/ota.sh historial'</code> dicen dónde va. Para regresar a mano existe <code>ota.sh regresar</code>; la banda sola ya lo hace si el nuevo no arranca o empeora.",
    en_pagina={"conceptos": ["vigilancia"]}))

G.append(dict(n=9, id="decision", titulo="Lo que se lleva la estación 8, y tus capturas",
    objetivo="Escribir ventana() e historial(), correr ota.py completo (ota.md y decision.json, borde/ota v1) y, con tu equipo, traer las capturas y rehacer todo sin MUESTRAS.",
    conceptos=["ventana", "vigilancia"],
    explica="<code>ota.py</code> lee las capturas de <code>entrada/</code> y deja en limpio lo que pasó: tu <code>ventana()</code> (los segundos con la banda parada, lo que fue construir y lo que fue parar y arrancar, y cuántos productos pasaron sin revisión) y tu <code>historial()</code> (la versión activa y la anterior, cuántas promociones y regresos, las rechazadas, las confirmadas, y si cada cambio de puntero salió de la que era activa justo antes). "
            "Escribe <code>ota.md</code> y <code>decision.json</code>, la que lee la estación 8 (vigilar): la versión activa y la anterior, la ventana, la sombra y dónde están <code>sombra-*.csv</code>, <code>vigilancia.json</code> y el historial en la Jetson. Las métricas de la 8 viajan por el buffer de la estación 6, porque sin red nadie puede ir a preguntarle a la Jetson. "
            "Con las MUESTRAS, la decisión dice <code>\"muestra\": true</code>. Con tu equipo: <code>traer.sh</code> copia tus capturas a <code>entrada/</code> (las de muestra se van a <code>entrada/anteriores/</code>, nunca se borran) y se rehace.",
    codigo=[{"lang": "python", "path": "pipeline/ota.py", "code": code("pipeline/ota.py"), "nota": "<code>ventana()</code> e <code>historial()</code> son tuyas; lo demás viene hecho."}],
    comandos=[
        cmd("python3 pipeline/ota.py", L("p9 ota"), f"Con las MUESTRAS de la Jetson: la ventana de {S_PARADA} s = {PROD_V} productos sin revisar."),
        cmd("cat ota.md", L("p9 md")),
        cmd(SH("p9 decision"), L("p9 decision"), "Una parte de <code>decision.json</code>."),
        cmd(V, L("p9 verificar"), "Con las MUESTRAS de la Jetson y la laptop en <code>entrada/</code> (y lo REAL de la Mac): 10/10, y <code>listo</code> dice que es con muestras."),
        jet("m11 traer", "bash mac/traer.sh && python3 pipeline/ota.py && python3 verificar.py",
            "En tu Mac, después de la vigilancia. Segundos. Lo que deberías ver: una línea por captura traída, <code>ota.py</code> con TU ventana y TU historial, y <code>verificar.py</code> 10/10 con <code>capturas</code> sin «MUESTRA» y <code>decision.json</code> sin <code>\"muestra\"</code>.", donde="mac-jetson"),
        cmd(V, L("final"), "Lo mismo con las MUESTRAS, después de <code>mundo/reiniciar.py</code> y de volver a escribir las cuatro piezas (la ronda Construir solo, resuelta)."),
    ],
    verifica=f"<code>verificar.py</code> 10/10: la ventana de {S_PARADA} s ({PROD_V} productos) con las muestras, la cadena de versiones en orden y <code>decision.json</code> lista para la estación 8.",
    ojo="<code>decision.json</code> se regenera, no se edita a mano. Si falta una captura, se corre solo ese comando en la Jetson y se trae otra vez; los demás no se repiten.",
    en_pagina={}))

e["guiado"] = G

# Cada concepto y cada precálculo, en un solo paso de la página.
_c = [x for g in G for x in g.get("en_pagina", {}).get("conceptos", [])]
_p = [x for g in G for x in g.get("en_pagina", {}).get("precalculos", [])]
assert sorted(_c) == sorted(x["id"] for x in e["conceptos"]) and len(_c) == len(set(_c)), _c
assert sorted(_p) == sorted(x["id"] for x in e["precalculos"]["cuentas"]) and len(_p) == len(set(_p)), _p
assert all(x in {k["id"] for k in e["conceptos"]} for g in G for x in g["conceptos"])

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas, <code>caso.env</code>, <code>entrada/criterio.json</code>, la imagen y los scripts de la Mac, la laptop y la Jetson no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada función (el docstring de arriba de cada archivo). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu Mac, de tu Jetson, de tu laptop o de una muestra, y dicho cuál: una muestra no es tu Jetson, y un engine falso en Docker no es TensorRT.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: Python, las muestras, el criterio con sus 11 números y las copias de las estaciones 5 y 6.", "check": "mundo"},
        {"n": 2, "objetivo": "El código de la imagen y de la Jetson sano: Python 3.6, la imagen FROM la de la estación 6 con una capa, y los scripts de bash.", "check": "scripts"},
        {"n": 3, "objetivo": "El lazo: campo-train y campo-test por el hash del id, estable; las cuentas por clase; la etiqueta vacía con la orden como sugerencia; y el reentreno sin campo-test.", "check": "lazo", "pista": "¿Qué tiene que pasarle a una foto si corres la separación mañana con fotos nuevas?"},
        {"n": 4, "objetivo": "El paquete: el gate que atrapa al que olvida y al que no aprende, y el manifiesto con el sha256 de cada archivo, la versión y el padre.", "check": "paquete", "pista": "¿Contra qué dos cosas se compara el modelo nuevo, y en qué dirección cuenta cada una?"},
        {"n": 5, "objetivo": "Las 11 reglas de las ranuras, cada «no» con su código.", "check": "ranuras"},
        {"n": 6, "objetivo": "El criterio: siete sombras y cuatro vigilancias con la decisión que les toca.", "check": "criterio", "pista": "¿Por qué una sola caída del candidato decide antes de contar los pares?"},
        {"n": 7, "objetivo": "El regreso: tres arranques sin llegar a sana con el modelo nuevo y el supervisor regresa solo, antes de arrancar la banda.", "check": "rollback", "pista": "¿Cuándo se escribe el contador: antes o después de arrancar? ¿Qué pasa si el arranque mata el proceso?"},
        {"n": 8, "objetivo": "Lo de tu Mac: la imagen con una capa nueva, Python 3.6 en la imagen, los 5 escenarios de la vuelta atrás y el reentreno corto.", "check": "mac"},
        {"n": 9, "objetivo": "Las capturas de la Jetson y la laptop completas: la ventana, la sombra con su decisión y la vigilancia.", "check": "capturas"},
        {"n": 10, "objetivo": "ventana() e historial(), y decision.json lista para la estación 8.", "check": "listo", "pista": "¿Qué cuenta como «sin revisar»: los segundos de construir o los de la banda parada?"},
    ],
}

# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, arreglo):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(SH(f"{id_} confirma", PROBAR_F), F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check, seccion="sintoma"):
    return "«" + num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} {seccion}")) + "»"


RECONSTRUIR = "Como el cambio es de <code>imagen/ota/</code>, reconstruye la imagen (<code>bash mac/contexto.sh && bash mac/construir.sh</code>) antes de llevarla a la Jetson."
e["fallas"] = [
    falla("etiqueta-del-modelo", "etiqueta-humana", "lazo",
          f"<code>verificar.py</code> dice: {sint('etiqueta-del-modelo', 'lazo')}",
          ["las fotos del campo vienen mal etiquetadas desde la estación 6", "la hoja de etiquetas sale prellenada con lo que dijo el modelo", "el modelo de la estación 4 se equivoca más de lo que se creía"],
          "Regresar <code>\"sugerida\": ev[\"orden\"], \"etiqueta\": \"\",</code> en <code>fila_nueva()</code> de <code>mac/etiquetar.py</code>. Con la hoja prellenada con el top-1, quien revisa cientos de fotos tiende a darle «sí» a casi todo, y las dudosas son justo donde el modelo se equivoca: el reentreno aprende sus propios errores como verdad (el sesgo de confirmación del pseudo-etiquetado, Arazo et al. 2020). La sugerencia es la orden del pedido, que no sale del modelo. Y si ya etiquetaste con la hoja rota, revisa esas filas."),
    falla("fuga-campo", "fuga", "lazo",
          f"<code>verificar.py</code> dice: {sint('fuga-campo', 'lazo')}",
          ["campo-test es demasiado chico para medir", "el reentreno entrena también con las fotos de campo-test", "separar() manda fotos distintas a campo-test en cada corrida"],
          "Regresar el filtro <code>if f[\"parte\"] == \"campo-train\"</code> en <code>filas_campo()</code> de <code>laptop/reentrenar.py</code>, y reentrenar otra vez: el reentreno de antes está contaminado. Con campo-test dentro del entrenamiento, la exactitud en campo-test mide fotos que el modelo ya vio: sube mucho y el gate deja pasar un modelo que en la banda no mejora (fuga de datos: Kaufman et al., 2012; la guía de scikit-learn)."),
    falla("pisar-activa", "ranuras", "ranuras",
          f"<code>verificar.py</code> dice: {sint('pisar-activa', 'ranuras')}",
          ["la ranura b se borró", "instalar escribe en la ranura que está corriendo", "el estado.json quedó corrupto"],
          f"Regresar <code>destino = otra(e[\"activa\"])</code> y la guarda <code>if destino == e[\"activa\"]:</code> en <code>cmd_instalar()</code> de <code>imagen/ota/ranuras.py</code>. {RECONSTRUIR} Instalar en la activa deja a la banda leyendo archivos a medias y, si la copia se corta, no queda ni el modelo viejo ni el nuevo: se perdió la vuelta atrás, que es lo único que hace seguro actualizar en campo. Se escribe siempre en la que no corre, se verifica, y solo entonces se mueve el puntero."),
    falla("sin-hash", "paquete", "paquete",
          f"<code>verificar.py</code> dice: {sint('sin-hash', 'paquete')}",
          ["el manifiesto trae sha256 equivocados", "instalar ya no compara el sha256 de cada archivo con el manifiesto", "la copia por SSH corrompió el paquete"],
          f"Regresar <code>elif sha256_de(ruta) != sha:</code> en <code>revisar_paquete()</code> de <code>imagen/ota/ranuras.py</code>. {RECONSTRUIR} Revisar solo que el archivo no esté vacío deja pasar un ONNX cortado por la red, un bloque malo de la microSD o un archivo cambiado a mano, y TensorRT construye en la ventana, con la banda parada, algo que nadie probó. El sha256 dice <b>qué</b> llegó; <b>quién</b> lo hizo lo dice una firma, que es lo que cambia en una flota."),
    falla("cambiar-antes", "engine-local", "ranuras",
          f"<code>verificar.py</code> dice: {sint('cambiar-antes', 'ranuras')}",
          ["la ventana no construyó el engine", "promover cambia el puntero sin revisar que la ranura esté lista", "el engine de la ranura b no cuadra con su sha256"],
          f"Regresar <code>r = exigir_lista(x, \"promoverla\")</code> en <code>cmd_promover()</code> de <code>imagen/ota/ranuras.py</code>. {RECONSTRUIR} Sin esa revisión, una ranura sin engine construido y verificado se vuelve la activa: la banda arranca, intenta construir con la banda corriendo, no cabe ({mil(CASO['LIBRE_CON_BANDA_MIB'])} MiB libres contra {NECESITA:,}) y truena en cada arranque; y si construyera, nadie comparó sus logits. El orden es el que hace seguro el cambio: construir y verificar antes, mover el puntero después."),
    falla("promover-sin-evaluar", "campeon", "ranuras",
          f"<code>verificar.py</code> dice: {sint('promover-sin-evaluar', 'ranuras')}",
          ["la sombra no juntó pares suficientes", "promover deja pasar cuando no hay evaluacion.json", "evaluar escribió la evaluación de otra versión"],
          f"Regresar <code>if not a.forzar:</code> en <code>cmd_promover()</code> de <code>imagen/ota/ranuras.py</code>. {RECONSTRUIR} Exigir la evaluación solo si existe convierte la sombra en adorno: en la primera sombra, o si alguien borra el archivo, se promueve sin que el criterio diga nada. La regla es al revés: sin una evaluación de esta versión, con este criterio, que diga «promover», no se promueve (salvo <code>--forzar</code>, que queda en el historial y sin base para la vigilancia)."),
    falla("criterio-despues", "criterio", "ranuras",
          f"<code>verificar.py</code> dice: {sint('criterio-despues', 'ranuras')}",
          ["criterio.json tiene un número mal escrito", "evaluar usa el criterio que haya, aunque cambió después de iniciar la sombra", "la sombra se inició sin criterio"],
          f"Regresar <code>if sha != e.get(\"criterio_sha256\"):</code> en <code>cmd_evaluar()</code> de <code>imagen/ota/ranuras.py</code>. {RECONSTRUIR} Si el criterio se puede cambiar a media sombra, se mira el resultado y se mueve la vara hasta que el candidato cruza: es mover la portería después del tiro. Por eso el criterio se escribe antes, viaja en el paquete y su sha256 queda en <code>estado.json</code> al iniciar la sombra; si cambia, <code>evaluar</code> se niega (12) y hay que empezar otra sombra."),
    falla("sin-contador", "contador", "rollback",
          f"<code>verificar.py</code> dice: {sint('sin-contador', 'rollback')}",
          ["Docker ya no reinicia la banda", "el supervisor ya no suma los arranques del modelo nuevo", "intentos_max del criterio cambió"],
          f"Regresar <code>e[\"intentos\"] = previos + 1</code> en <code>preparar_arranque()</code> de <code>imagen/ota/servicio_ota.py</code>. {RECONSTRUIR} Sin el +1, un modelo nuevo que truena al arrancar se reinicia para siempre (<code>unless-stopped</code> lo levanta una y otra vez) y nunca regresa solo. <code>RestartCount</code> no sirve: no sabe de modelos, vuelve a 0 al reiniciar el equipo y el supervisor no lo ve desde dentro. El contador vive en <code>estado.json</code> y se escribe antes de arrancar: si el arranque mata el proceso, ya quedó contado (el bootcount de U-Boot)."),
    falla("ventana-sin-tope", "ventana", "mundo",
          f"<code>verificar.py</code> dice: {sint('ventana-sin-tope', 'mundo')}",
          ["la Jetson tiene menos memoria de la que dice caso.env", "la ventana construye con el mismo tope de memoria que la banda", "construir.sh ya no pide la ventana"],
          f"Regresar <code>MEMORIA_VENTANA_MB=3072</code> en <code>caso.env</code> (y llevarlo a la Jetson con <code>bash mac/llevar.sh</code>). En la ventana, el engine se construye dentro del contenedor de la banda; <code>construir.sh</code> sube su tope de memoria en caliente (<code>docker update</code>) antes de pedir la ventana y lo regresa a {CASO['MEMORIA_BANDA_MB']} después. Con el tope de siempre, lo que TensorRT pide del lado de la CPU no cabe y el proceso muere a media construcción; Docker lo levanta, vuelve a intentar, vuelve a morir, y la banda estuvo parada para nada. (Si la memoria de la GPU cuenta contra ese tope, por nvmap, es algo que tu Jetson dice: la estación 5 dedujo que no.)"),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Las fotos dudosas etiquetadas por una persona (nunca con lo que dijo el modelo) y separadas sin fuga por el hash del id.",
    "Un reentreno que mezcla lo viejo con lo nuevo y un gate que no deja pasar al que olvida ni al que no aprende, con el error de campo-test dicho.",
    "Un paquete con el sha256 de cada archivo, su versión y su padre, que la Jetson revisa al llegar y otra vez antes de usarlo.",
    "Dos ranuras del modelo y un puntero que cambia de un golpe: lo nuevo siempre en la que no corre, el engine construido y verificado antes, en una ventana.",
    "La sombra contra un criterio escrito antes: no peor que el campeón por más de un margen, con su error estándar, y sin romper lo que ya estaba bien.",
    "El regreso solo, sin la Mac: tres arranques sin llegar a sana o una vigilancia que empeora, y la banda vuelve al anterior.",
    "decision.json: lo que se lleva la estación 8 (la versión activa, la anterior, la ventana, la sombra y el historial).",
]

e["repaso"] = {
    "memo": "<b>Lo nuevo nunca reemplaza a lo que funciona hasta que demostró que puede.</b> Las dudosas se etiquetan a mano y se separan por el hash del id; se reentrena mezclando lo viejo, y el gate pide no caer en la prueba vieja y mejorar en campo-test, con su error dicho. "
            "El paquete lleva el sha256 de cada archivo; entra a la ranura que no corre; el engine se construye y se verifica en la Jetson antes de cambiar, en una ventana que hace el propio contenedor (nunca <code>docker stop</code>). "
            "La sombra compara contra un criterio escrito antes: no peor por más de 1 pt (pareado, con error estándar), acuerdo donde el campeón acertaba y p99 de los ms crudos. Promover mueve un puntero atómico; el supervisor cuenta arranques antes de arrancar y vigila 400 productos: si algo sale mal, regresa solo.",
    "trampa": "Lo que parece cierto y no lo es: que etiquetar con el top-1 ahorra trabajo sin costo, que entrenar con todas las fotos «porque son pocas» no afecta la medida, que una mejora de 13 puntos en 60 fotos es una mejora de 13 puntos, que el sha256 dice quién hizo el paquete, que el engine se puede construir en la Mac, que construir con la banda corriendo «solo va más lento», que <code>docker stop</code> es una buena ventana, que el HEALTHCHECK reinicia un contenedor, que <code>unless-stopped</code> reinicia porque el proceso salió con error, que la sombra dice cuál modelo es más exacto, que pedir «menos dudosos que el campeón» es más seguro, que el criterio se puede afinar a media sombra, y que <code>RestartCount</code> sirve para contar los arranques del modelo nuevo.",
    "entrevista": [
        {"q": "Tienes un modelo en un dispositivo de campo sin internet y un modelo nuevo. ¿Cómo lo actualizas sin quedarte sin modelo?", "a": "Con dos ranuras: el paquete entra a la que no corre, se revisa el sha256 de cada archivo, se construye y se verifica su engine ahí mismo (contra logits que traje), y solo entonces se mueve un puntero que se escribe de forma atómica. Después del cambio, un supervisor que no viaja en el paquete cuenta los arranques antes de arrancar: si el nuevo no llega a sano en tres, vuelve solo a la ranura anterior. Es el patrón A/B de Android, Mender o RAUC, aplicado al modelo."},
        {"q": "¿Cómo decides si promover un modelo nuevo cuando en el campo nadie etiqueta?", "a": "Separo las dos preguntas. Si es mejor lo mido antes, offline, en un conjunto de campo etiquetado por personas que nunca entró al entrenamiento, y digo el error estándar. En campo lo corro en sombra junto al actual y pido que no rompa: con un criterio escrito antes, no inferioridad en la tasa de dudosos con la diferencia pareada y un margen, acuerdo donde el actual ya acertaba, latencia p99 de los datos crudos y cero caídas, con suficientes pares para que el error sea menor que el margen."},
        {"q": "¿Por qué no basta con «el nuevo tiene menos errores que el viejo en la sombra»?", "a": "Porque con muestras chicas decide el azar: con 300 pares y 8 % de dudosos el error estándar es 1.6 puntos, y un candidato igual de bueno quedaría «peor» casi la mitad de las veces. Uso no inferioridad con un margen y la diferencia pareada con su error, y dimensiono la muestra: unos mil pares. Y fijo el criterio antes de mirar: si lo puedo cambiar después, cualquier candidato pasa."},
        {"q": "Reentrenas con datos del campo. ¿Qué te puede salir mal?", "a": "Tres cosas. Etiquetar con lo que dijo el propio modelo: le enseñas sus errores (sesgo de confirmación); la etiqueta la pone una persona y la sugerencia sale de otra fuente. Fuga: si una foto de prueba entra al entrenamiento, la mejora es mentira; separo por el hash del id para que cada foto caiga siempre del mismo lado. Y olvido: ajustar solo con lo nuevo hace olvidar lo viejo; mezclo los datos originales, bajo la tasa de aprendizaje y el gate mira las dos pruebas."},
        {"q": "Tu dispositivo no tiene memoria para construir el engine nuevo con el servicio corriendo. ¿Qué haces?", "a": "Una ventana de mantenimiento corta y planeada: el servicio se para, construye y verifica, y vuelve con el modelo de siempre; el cambio de modelo es otro paso. La ventana la pide el propio contenedor escribiendo una fase en su estado, no un docker stop: con una política de reinicio unless-stopped, un contenedor parado a mano no vuelve ni después de un corte de luz, y con la fase escrita, un corte a media construcción solo la reinicia. Y cuento lo que cuesta: los segundos parados en productos sin revisar."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/borde-ota/CLAUDE.md",
    "guiado": "content/estaciones/borde-ota/prompts/guiado.md",
    "solo": "content/estaciones/borde-ota/prompts/solo.md",
    "romper_ayuda": "content/estaciones/borde-ota/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/borde-ota/prompts/romper-solo.md",
}

texto = json.dumps(e, ensure_ascii=False, indent=2) + "\n"
for prohibido in ("/private/tmp", "/var/folders", "/Users/", "claude-501", "scratchpad", "<repo>", "[código", "b7p"):
    assert prohibido not in texto, prohibido
assert not re.search(r"\b" + re.escape(USUARIO) + r"\b", texto), "el usuario de la máquina de prueba"
assert not re.search(r"host 192\b", texto), "el nombre de la Mac de prueba"
assert len(SECCIONES_JETSON) == len(set(SECCIONES_JETSON)), SECCIONES_JETSON
(APP / "content/estaciones/borde-ota.json").write_text(texto)
pendientes = [x for g in G for x in g["comandos"] if x["donde"] in ("jetson", "mac-jetson", "propia") and x["salida"] is None]
print("ok", len(texto), "· salidas pendientes del equipo:", len(pendientes), "·", ", ".join(SECCIONES_JETSON))
