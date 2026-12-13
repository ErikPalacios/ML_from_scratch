"""Arma content/estaciones/borde-vigila.json con las salidas reales de probar.sh, probar-fallas.sh y las capturas del kit.

    DOJO_A4=~/dojo-a4 bash probar.sh /ruta/b8 && bash probar-fallas.sh /ruta/b8   # deja /ruta/b8.log y /ruta/b8-fallas.log
    python3 contenido.py /ruta/b8        # lee /ruta/b8.log y /ruta/b8-fallas.log

Los logs no viven en el repo (como en las estaciones 5 a 7): se pasan por la carpeta. Los de la corrida con la que se escribió
la página están en la carpeta de notas de la sesión como b8-probar.log y b8-probar-fallas.log, así que ahí se corre
`python3 contenido.py "<notas>/b8-probar"`. Las pruebas grandes de la Mac (mac/probar-py36.sh, mac/probar-vigila.sh y promtool)
dejan sus capturas REALES en el kit (entrada/mac-py36.txt, mac-vigila.txt y mac-reglas.txt): la página las lee del kit mismo con
sed_n(), que hace lo mismo que el `sed -n '/^### a/,/^### b/p'` que dice el comando.

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs (o de una captura del kit, con el
comando que la imprime), el código de cada paso sale de los archivos de esta solución o del kit, y las cifras del texto se leen
de los logs con num(). Tres clases de salida, y la página dice cuál es cuál:

- REAL de la Mac («donde: mac»): lo que corrió con el Python de la Mac (verificar.py, pipeline/ sobre la corrida de MUESTRA, el
  vigía contra un /sys falso, la referencia del entrenamiento medida con el .venv de la estación 4 de «Tu GPU en casa»).
- REAL en contenedores de la Mac («donde: contenedor»): mac/probar-py36.sh (Python 3.6.9, numpy 1.13.3 y SQLite 3.22.0 en
  dojo-camara-py36:jp46), promtool v3.16.0 y mac/probar-vigila.sh (la banda de la estación 7 con engines FALSOS, un /sys falso,
  el puente, Prometheus, Alertmanager y Grafana; 5 escenarios a escala). Es real, pero no es la Jetson.
- MUESTRA de la Jetson: las capturas de entrada/ que el kit trae (preparar, jalar, servicio, vigia-una-vez, estado, sin-red,
  cambiar-luz) y la corrida de 4 h de mundo/muestras/corrida/ (inventada con semilla fija). El texto lo dice.
- Lo del equipo del dueño («donde: jetson» o «mac-jetson»): sale de corridas/jetson.log o queda null («Salida pendiente») hasta
  que el dueño corra la hoja de la fase B8. Nunca se inventa.

Rutas: los logs y las capturas ya vienen con las rutas de la persona (~/dojo-b8, ~/dojo-b8/borde-vigila, $TMPDIR, host tu-mac).
limpia() cambia por si acaso el scratchpad, $TMPDIR, el home y el usuario; al final se revisa que no quede ninguna.
"""
import ast
import getpass
import json
import re
import sys
import textwrap
from pathlib import Path

if len(sys.argv) < 2:
    sys.exit("uso: python3 contenido.py <carpeta de probar.sh>   (lee <carpeta>.log y <carpeta>-fallas.log)")
CARPETA = Path(sys.argv[1])
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-vigila"
APP = SOL.parent.parent
USUARIO = getpass.getuser()
TMP = r"/private/tmp/claude-\d+/s/\d+/scratchpad"


def limpia(t: str) -> str:
    """Las rutas de las pruebas, el usuario y el nombre de la máquina de prueba, como los vería la persona."""
    t = re.sub(TMP + r"/b8p-b8", "~/dojo-b8", t)
    t = re.sub(TMP + r"/b8p\b", "~/dojo-b8/borde-vigila", t)
    t = re.sub(r"/private/tmp/claude-\d+/[\w./-]+", "~/dojo-b8/tmp", t)
    t = re.sub(r"/var/folders/[\w/]+?/T/tmp\.\w+", "$TMPDIR/tmp.XXXXXXXXXX", t)
    t = re.sub(re.escape(str(APP)) + r"/kits/borde-vigila(-solucion)?", "~/dojo-b8/borde-vigila", t)
    t = t.replace(str(Path.home()), "~")
    t = re.sub(r"(\| host )(?!jetson-dojo|tu-mac)\S+", r"\1tu-mac", t)
    return re.sub(r"\b" + re.escape(USUARIO) + r"\b", "tu-usuario", t)


def leer_log(sufijo: str) -> str:
    p = Path(f"{CARPETA}{sufijo}.log")
    if not p.exists():
        sys.exit(f"no está {p}")
    return limpia(p.read_text())


LOG, LOGF = leer_log(""), leer_log("-fallas")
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
    """Los scripts de prueba no deben dejar variables suyas en lo que se pega ($D, $PY, $A4)."""
    assert not re.search(r"\$(D|PY|A4|KIT|SOL)\b", code_), code_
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
    """Lo que corrió en un contenedor de la Mac (probar-py36.sh, promtool, probar-vigila.sh): REAL, pero nunca es la Jetson."""
    return cmd(code_, salida, nota, donde="contenedor")


# La corrida del dueño: corridas/jetson.log, con una sección «### nombre» por comando (las de la hoja de la fase B8: m… en la
# Mac, j… en la Jetson por SSH). Mientras no exista, o falte una sección, ese comando queda con salida null («Salida pendiente»
# en la página). Nunca se inventa.
JETSON_LOG = SOL / "corridas" / "jetson.log"
JETSON = limpia(JETSON_LOG.read_text()) if JETSON_LOG.exists() else ""
SECCIONES_JETSON = []


def de_jetson(seccion: str):
    return L(seccion, JETSON) if re.search(r"^### " + re.escape(seccion) + r"$", JETSON, re.M) else None


def jet(seccion, code_, nota, donde="jetson"):
    """Un comando de la hoja (en la Jetson o en la Mac con el equipo): su salida sale de corridas/jetson.log o queda pendiente."""
    SECCIONES_JETSON.append(seccion)
    return {"code": code_, "nota": nota, "donde": donde, "salida": de_jetson(seccion)}


def funciones(rel: str, nombres: list, base: Path = SOL) -> str:
    """Solo esas funciones del archivo, en su orden."""
    src = code(rel, base)
    arbol = ast.parse(src)
    partes = [ast.get_source_segment(src, n) for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name in nombres]
    assert len(partes) == len(nombres), (rel, nombres)
    return "\n\n\n".join(partes)


def metodo(rel: str, clase: str, nombre: str, base: Path = KIT) -> str:
    """Un método de una clase, con su sangría quitada."""
    src = code(rel, base)
    for n in ast.parse(src).body:
        if isinstance(n, ast.ClassDef) and n.name == clase:
            for f in n.body:
                if isinstance(f, ast.FunctionDef) and f.name == nombre:
                    lineas = src.splitlines()[f.lineno - 1:f.end_lineno]
                    return textwrap.dedent("\n".join(lineas))
    sys.exit(f"no está {clase}.{nombre} en {rel}")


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
assert (CASO["MUESTRA_S"], CASO["VENTANA_S"], CASO["IMAGEN_CADA"], CASO["LOTE_METRICAS"], CASO["PUENTE_CADA_S"], CASO["SILENCIO_S"]) == ("10", "60", "5", "200", "15", "180"), CASO
assert (CASO["OOO_VENTANA"], CASO["RETENCION"], CASO["QUERY_OFFSET"], CASO["DRIFT_VENTANA_MIN"], CASO["DRIFT_MIN_N"]) == ("7d", "15d", "2m", "60", "400"), CASO
assert (CASO["PSI_AVISO"], CASO["PSI_ALERTA"], CASO["REF_CAMPO_H"], CASO["REF_CAMPO_MIN_N"], CASO["Z_ALERTA"]) == ("0.1", "0.25", "2", "400", "3"), CASO
assert (CASO["TEMP_ALERTA"], CASO["MEM_MIN_MB"], CASO["RELOJ_MAX_S"], CASO["BUFFER_MAX_MB"], CASO["METRICAS_MAX_MB"]) == ("85", "300", "120", "500", "50"), CASO
assert (CASO["FPS_B4"], CASO["SEG_PRODUCTO"], CASO["EVENTOS_MB_DIA_B6"], CASO["LOTE_B6"], CASO["BYTES_EVENTO_BASE_B6"]) == ("18.8", "1.5", "1085", "50", "469"), CASO
assert (CASO["IMAGEN_PROMETHEUS"], CASO["IMAGEN_ALERTMANAGER"], CASO["IMAGEN_GRAFANA"]) == ("prom/prometheus:v3.16.0", "prom/alertmanager:v0.35.1", "grafana/grafana:13.4.0"), CASO
for _k, _p in (("PUERTO_PROMETHEUS", "9982"), ("PUERTO_ALERTMANAGER", "9983"), ("PUERTO_GRAFANA", "9984"), ("PUERTO_PUENTE", "9985"), ("PUERTO_BUZON", "9986")):
    assert CASO.get(_k) == _p, (_k, CASO.get(_k))
REGLAS = code("pipeline/reglas.yml")
assert "> 180" in REGLAS and "for: 10m" in REGLAS and "query_offset: 2m" in REGLAS and ">= 0.25" in REGLAS and ">= 400" in REGLAS and ">= 3" in REGLAS, "reglas.yml contra caso.env"
AM = kit_txt("mac/vigilancia/alertmanager.yml")
assert "repeat_interval: 1m" in AM and "equal: [banda]" in AM, "alertmanager.yml"

# ---------------------------------------------------------------- el equipo y las versiones (REAL)
CONSTRUIR = kit_txt("entrada/construir.txt")
DOCKER_MAC = num(r"docker_servidor ([\d.]+)", CONSTRUIR)
MACOS, CHIP = num(r"macOS (\d+) en un (M\d)", kit_txt("README.md")), num(r"macOS \d+ en un (M\d)", kit_txt("README.md"))
EQUIPO = f"una Mac con chip {CHIP} (macOS {MACOS}, Docker Desktop {DOCKER_MAC}), el 2026-12-13"
PY36 = kit_txt("entrada/mac-py36.txt")
VIG = kit_txt("entrada/mac-vigila.txt")
PY_MAC = num(r"Python ([\d.]+)", L("p0 python"))
assert "Python 3.6.9 + numpy 1.13.3" in PY36 and "sqlite 3.22.0" in VIG, "versiones de la imagen"
CONTENEDOR = f"REAL en un contenedor de tu Mac, no en la Jetson: Python 3.6.9, numpy 1.13.3 y SQLite 3.22.0 (los de JetPack 4.6.1) en la imagen de pruebas de la estación 2, sin GPU; lo corrió <code>mac/probar-py36.sh</code> en {EQUIPO}"
FALSOS = f"REAL en contenedores de tu Mac con un <code>/sys</code> falso y engines falsos: <b>no es la Jetson</b> (sin GPU ni cámara; la banda reproduce la captura sintética 40 veces más rápido y los relojes van a escala: Silencio a 20 s en lugar de 180). Lo corrió <code>mac/probar-vigila.sh</code> en {EQUIPO}"
PROMTOOL = f"REAL en un contenedor de tu Mac (<code>prom/prometheus:v3.16.0</code>, que trae promtool), en {EQUIPO}"
MUESTRA = "MUESTRA del kit: la forma exacta de la captura de una Jetson, con números del laboratorio, no de ninguna Jetson"
CORRIDA = "REAL en tu Mac, sobre la corrida de MUESTRA de 4 h (<code>mundo/muestras/corrida/</code>: los datos los inventó el kit con semilla fija; el cálculo es tuyo y de verdad)"
REAL_MAC = f"REAL, de {EQUIPO}"

# ---------------------------------------------------------------- las cifras (REALES de la Mac y MUESTRAS, de los logs)
P0V = L("p0 verificar")
assert "4/4 en verde" in P0V and "0/7 en verde" in L("p0 esqueleto"), "el arranque"
B7_IMG = num(r"la imagen de abajo: (dojo/banda-ota:\w+)", P0V)
UNA = L("p1 una-vez")
BYTES_UNA = num(r"### bytes\n(\d+)", UNA)
assert "### validar\nok" in UNA and "5W (sysfs)" in UNA, UNA
MED = sed_n("entrada/mac-py36.txt", "medidas", "gancho")
MS, P95, N_MS = num(r"mediana ([\d.]+) p95", MED), num(r"p95 ([\d.]+)", MED), num(r"\(n (\d+),", MED)
MED_S, PCT_NUC = num(r": ([\d.]+) medidas/s", MED), num(r"= ([\d.]+) % de un núcleo", MED)
MED_S_REF = float(CASO["FPS_B4"]) / int(CASO["IMAGEN_CADA"])
PCT_10X = MED_S_REF * float(MS) * 10 / 1000 * 100
BYTES_PY36 = num(r'"bytes": (\d+)', sed_n("entrada/mac-py36.txt", "vigia", "escritura"))
CAPAS_BASE, CAPAS_NUEVAS = num(r"capas_base (\d+)", CONSTRUIR), num(r"capas_nuevas (\d+)", CONSTRUIR)
B_IMG, B_BASE = num(r"^bytes (\d+)", CONSTRUIR), num(r"^bytes_base (\d+)", CONSTRUIR)
S_CONSTRUIR = num(r"### segundos\n([\d.]+)", CONSTRUIR)
IMAGEN = num(r"etiqueta (dojo/banda-vigila:\w+)", CONSTRUIR)
assert num(r"base (dojo/banda-ota:\w+)", CONSTRUIR) == B7_IMG, "la imagen de abajo"
DES = L("pc desfase")
ATR_MED, ATR_MAX = num(r"boot 448b88da: \d+ registros · atraso mediana ([\d.]+) s", DES), num(r"boot 448b88da: .*?máximo ([\d.]+) s", DES)
N_BOOT = num(r"boot 448b88da: (\d+) registros", DES)
RELOJ = num(r"boot 545b7677: .*?reloj de la Jetson ([-+\d]+) s", DES)
REG = L("p3 registro")
BYTES_REG = num(r"bytes_por_registro (\d+)", REG)
ESC = num(r"escritos_por_registro (\d+) B", REG)
MB_DIA, FRAC, MB_MUESTRA = num(r"a_la_microSD ([\d.]+) MB/día", REG), num(r"\(([\d.]+) % de lo que escriben", REG), num(r"serían (\d+) MB/día", REG)
EV_MB, MET_MB = num(r"eventos ([\d.]+) \+ métricas", REG), num(r"métricas ([\d.]+) MB/día →", REG)
DIAS_BUF, DIAS_MET = num(r"aguanta ([\d.]+) días sin red", REG), num(r"sola \(50 MB\): (\d+) días", REG)
SOLO_REC = num(r"\(([\d.]+) días más\)", REG)
LOTES_M, LOTES_E = num(r"= (\d+) lotes de métricas", REG), num(r"\+ (\d+) de eventos", REG)
REF = L("p4 referencia")
N_A4, TASA_A4 = num(r"entrenamiento (\d+) fotos", REF), num(r"entrenamiento .*?tasa_dudosos ([\d.]+)", REF)
CAMPO_N, TASA_CAMPO, CUADROS = num(r"campo .*? (\d+) productos", REF), num(r"campo .*?tasa_dudosos ([\d.]+)", REF), num(r"cuadros medidos (\d+)", REF)
DR = L("p5 drift")
FILAS_DR = {l.split()[0][11:16]: l.split() for l in DR.splitlines() if l.startswith("2026-")}
PSI_LUZ, Z_LUZ = FILAS_DR["10:00"][2], FILAS_DR["10:00"][5]
Z_MOD = FILAS_DR["11:00"][5]
assert FILAS_DR["10:00"][6:] == ["alerta", "imagenes"] and FILAS_DR["11:00"][6:] == ["alerta", "modelo"], FILAS_DR
DMD = L("p5 md")
FILA_08 = [x.strip() for x in next(l for l in DMD.splitlines() if l.startswith("| 2026-12-15T08:00")).strip("|").split("|")]
assert FILA_08[6] == "igual", FILA_08
ENT_NORMAL, PISO = FILA_08[8], num(r"\(([\d.]+)\)", FILA_08[2])
AZ = L("pc azar")
AZ30, AZ100, AZ400, AZ1000 = (num(rf"n = +{n} productos: PSI de azar ≈ ([\d.]+)", AZ) for n in (30, 100, 400, 1000))
HU = L("p6 huecos")
assert all(x in HU for x in (" red", " luz", " proceso", " ventana")), HU
assert "SUCCESS: 8 rules found" in L("p7 promtool") and "fallas 0" in L("p7 prueba-grande") and "ok 27/27" in L("p7 py36"), "las pruebas de la Mac"
S_VIG = num(r"### resultado\nsegundos ([\d.]+)", VIG)
assert S_VIG == num(r"segundos ([\d.]+)", L("p7 prueba-grande"))
T_LLEGA = num(r"### a-normal\n  \(en ([\d.]+) s\)", VIG)
REF_N_VIG = num(r"primeros (\d+) productos", VIG)
N_SERIES = len(num(r"^  series (.*)$", VIG).split())
T_LUZ, PSI_VIG, T_LUZ_OFF = num(r"### c-luz.*?\(en ([\d.]+) s\)", VIG), num(r"### c-luz.*?psi brillo ([\d.]+)", VIG), num(r"### c-luz.*?\(en [\d.]+ s\).*?\(en ([\d.]+) s\)", VIG)
T_MOD, Z_VIG = num(r"### d-modelo-peor.*?\(en ([\d.]+) s\)", VIG), num(r"### d-modelo-peor.*? z ([\d.]+)", VIG)
T_RED, S_SIN_RED, T_ATRASO = num(r"### b-red-caida.*?\(en ([\d.]+) s\)", VIG), num(r"· ([\d.]+) s sin red", VIG), num(r"s sin red\n  \(en ([\d.]+) s\)", VIG)
T_RELOJ, DESF_VIG = num(r"### e-corte-de-luz.*?\(en ([\d.]+) s\)", VIG), num(r"dojo_reloj_desfase_seconds (-[\d.]+)", VIG)
PU_MUESTRAS, PU_PET = num(r"dojo_puente_muestras_total (\d+)", VIG), num(r"dojo_puente_peticiones_total (\d+)", VIG)
DLL_REG, DLL_ADEL = num(r"hasta el lleno: (\d+)", VIG), num(r"adelgazó (\d+) sin enviar", VIG)
assert "fallas 0" in VIG and num(r"\(PSI ([\d.]+)", VIG) and "suppressed" in VIG, "mac-vigila"
assert "11/11 en verde" in L("p8 verificar") and "11/11 en verde" in L("final") and "11/11 en verde" in L("despues", LOGF), "verificar"
assert "0/7 en verde" in L("solo verificar"), "el esqueleto de Construir solo"

# Cuentas que la página hace con los números del caso (aritmética, sin medir nada)
REG_DIA = 86400 // int(CASO["VENTANA_S"])
PROD_HORA = int(3600 / float(CASO["SEG_PRODUCTO"]))
PROD_REF = PROD_HORA * int(CASO["REF_CAMPO_H"])
PISO_HORA = 15 * (1 / PROD_HORA + 1 / PROD_REF)
EV_DIA = int(86400 / float(CASO["SEG_PRODUCTO"]))


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "vigila", "patron": "edge", "rama": "borde", "etapa": "monitoreo", "num": 8,
    "titulo": "Vigilar lo que no ves", "nav": "Vigilar lo que no ves",
    "pregunta": "La Jetson está en una bodega, sin pantalla, con una red que se cae y una luz que cambia, y nadie la ve. ¿Cómo sabe tu Mac "
                "si se está calentando, si la cámara ve distinto o si el modelo empeoró, sin preguntarle, sin perder lo que pasó mientras no "
                "había red y sin gritar cinco alertas por un solo problema?",
    "version": "2026-12-13",
}

e["mapa"] = {
    "resumen": "Las estaciones 6 y 7 hicieron que la banda no pierda nada y que el modelo se actualice solo. Aquí se cierra la rama: tu Mac <b>vigila</b> la Jetson sin verla. "
               f"Un <b>vigía</b> dentro del contenedor de la banda mide cada {CASO['MUESTRA_S']} s el equipo (temperaturas, memoria, GPU, modo de energía) y lo que ve la cámara (brillo y nitidez, con el mismo código que la referencia), y guarda <b>un registro por minuto</b> en el buffer de la estación 6. "
               "El enviador lo <b>empuja</b> a tu Mac <b>después</b> de los eventos. En tu Mac, el <b>puente</b> reconstruye la <b>hora de origen</b> de cada registro (el reloj de la Jetson no es confiable) y lo escribe en Prometheus por <b>remote write</b>, con su hora, aunque llegue días tarde. "
               "Encima, el <b>drift</b> (¿cambió lo que ve la cámara o cambió lo bien que decide el modelo?), los <b>silencios</b> con su causa (red, luz, proceso o la banda parada) y unas <b>alertas</b> que dicen una causa y no cinco. "
               "En tu Mac escribes cinco archivos y unas reglas: <code>hora.py</code>, <code>registro.py</code>, <code>referencia.py</code>, <code>drift.py</code>, <code>huecos.py</code> y <code>reglas.yml</code> con sus pruebas. "
               "<b>Decisión:</b> Prometheus v3.16.0 y Alertmanager v0.35.1 se reusan de la estación 7 de IA Privada (Observabilidad), con su forma y sus versiones, y las reglas se prueban con <code>promtool test rules</code>, como en la estación Monitoreo del tronco (<code>c01-monitoreo</code>). Grafana (13.4.0) es nuevo aquí: IA Privada 7 no lo tiene. "
               f"<b>Dónde corre:</b> el vigía, el enviador, el receptor, el puente y las alertas corrieron juntos <b>de verdad</b> en contenedores de tu Mac, con un <code>/sys</code> falso y engines falsos: <b>no es la Jetson</b>. El <code>/sys</code> de verdad, lo que cuesta medir en su CPU, la microSD, el reloj sin internet y tu cámara con otra luz solo pasan en tu equipo: mientras no traigas lo tuyo, el kit trae <b>muestras</b> con la forma exacta de una captura real, y sus números no son de ninguna Jetson.",
    "entra": [
        f"de la estación 7: la banda con sus ranuras corriendo en la Jetson con <code>dojo/banda-ota:&lt;huella&gt;</code>, <code>~/dojo/ota/</code> en la Jetson y su <code>decision.json</code> (de ahí sale la imagen de abajo)",
        "de la estación 6: el receptor en tu Mac con <code>~/dojo-b6/recibido/recibido.db</code>, <code>buffer.db</code> en la Jetson (volumen <code>dojo-datos</code>) y tu registro en el puerto 5005",
        "de la estación 4 de «Tu GPU en casa»: <code>~/dojo-a4</code> con su <code>.venv</code> y sus fotos, para medir la referencia del entrenamiento",
    ],
    "sale": [
        "la imagen <code>dojo/banda-vigila:&lt;huella&gt;</code>: la de la estación 7 más una capa con el vigía, el gancho, las medidas y el enviador de métricas",
        "en la Jetson: un registro por minuto (<code>metricas v1</code>) en la tabla <code>metricas</code> de <code>buffer.db</code>, que el enviador manda después de los eventos",
        f"en tu Mac: el receptor con <code>POST /metricas</code>, el puente, Prometheus, Alertmanager y Grafana en <code>127.0.0.1:{CASO['PUERTO_PROMETHEUS']}–{CASO['PUERTO_BUZON']}</code>, y el buzón de alertas en <code>~/dojo-b8/buzon.jsonl</code>",
        "<code>pipeline/vigila.py</code> → <code>vigila.md</code> y <code>decision.json</code> (<code>borde/vigila v1</code>): lo que cuesta vigilar, el drift por hora, los silencios con su causa y las reglas probadas. Es la última estación de la rama",
    ],
    "escala": [
        {"que": "Lo que se guarda", "ref": f"un registro de ≈ 1.1 KB por minuto ({REG_DIA:,} al día); cada commit en la microSD escribe ≈ 19 KB: ≈ {MB_DIA} MB al día, el {FRAC} % de lo que ya escriben los eventos",
         "taller": f"{mil(ESC)} B por commit, medidos en un contenedor de tu Mac con SQLite 3.22.0 (REAL, no es la microSD); guardar cada muestra serían {MB_MUESTRA} MB al día"},
        {"que": "Un corte de red", "ref": f"el buffer aguanta {DIAS_BUF} días sin red; Prometheus acepta lo que llegue hasta {CASO['OOO_VENTANA'][:-1]} días tarde, en su hora",
         "taller": f"a escala, en contenedores de tu Mac (REAL, no es la Jetson): {S_SIN_RED} s sin red, el atraso llegó en {T_ATRASO} s con su hora de origen, dentro del hueco"},
        {"que": "Las alertas", "ref": "Silencio ≈ 4 min después del corte; ImagenesCambiaron ≈ 12 min después de cambiar la luz, y sigue prendida ≈ 60 min después de arreglarla",
         "taller": f"5 escenarios en {S_VIG} s, fallas 0, con los relojes a escala: Silencio en {T_RED} s, ImagenesCambiaron en {T_LUZ} s, ModeloEmpeoro en {T_MOD} s"},
        {"que": "El drift", "ref": f"ventanas de {CASO['DRIFT_VENTANA_MIN']} min (≈ {PROD_HORA:,} productos) contra las primeras {CASO['REF_CAMPO_H']} h de la banda; nada con menos de {CASO['DRIFT_MIN_N']} productos",
         "taller": f"la corrida de MUESTRA de 4 h, calculada de verdad en tu Mac: PSI de brillo {PSI_LUZ} en la hora de la luz baja; z de los dudosos {Z_MOD} en la del modelo"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de escribir nada, las cuentas de servilleta: cuánto le cuesta a la Jetson medir las imágenes, cuánto se equivoca la hora reconstruida, cuánto escribe vigilar en la microSD, cuántos días aguanta un corte, cuánto tarda en ponerse al día, cuánto vale el PSI por puro azar, qué tan atrasado acepta Prometheus y cuánto tarda cada alerta. "
             "Cada una en la bodega (con los números del caso) y en tu equipo (con lo REAL de tu Mac; dice cuándo es una muestra).",
    "cuentas": [
        {"id": "cpu", "pregunta": "¿Cuánto le cuesta a la Jetson medir el brillo y la nitidez de las imágenes?",
         "formula": "medidas por segundo = FPS de la banda ÷ cada cuántos cuadros se mide; fracción de un núcleo = medidas por segundo × milisegundos por medida ÷ 1000",
         "ref": {"cuenta": f"{CASO['FPS_B4']} FPS (estación 4) ÷ {CASO['IMAGEN_CADA']} = {MED_S_REF:.2f} medidas por segundo; lo que tarda una medida en el Cortex-A57 con numpy 1.13 no se ha medido", "valor": f"≈ {PCT_10X:.1f} % de un núcleo si tarda 10 veces lo de la Mac [supuesto]; con 5 W hay 2 núcleos en línea"},
         "taller": {"cuenta": f"{MS} ms por medida (mediana de {N_MS}, p95 {P95}) en un contenedor de tu Mac con numpy 1.13.3", "valor": f"{MED_S} medidas/s = {PCT_NUC} % de un núcleo de la Mac"},
         "decide": "Medir 1 de cada 5 cuadros no se nota ni con un A57 diez veces más lento. Lo que importa es que una medida que truena no tumbe al modelo: el gancho atrapa el error y lo cuenta. El número de verdad lo da tu Jetson (<code>vigia-una-vez.sh</code>, <code>### imagen … ms</code>); si sale caro, se sube <code>IMAGEN_CADA</code>.",
         "conceptos": ["medidas"],
         "comprueba": cont("sed -n '/^### medidas/,/^### gancho/p' entrada/mac-py36.txt", MED, f"{CONTENEDOR}. Las imágenes falsas dan exactamente el brillo y la nitidez que se les pidió: las medidas hacen lo que dicen.")},
        {"id": "desfase", "pregunta": "Si el reloj de la Jetson no sirve, ¿qué tan bien se reconstruye la hora de cada registro?",
         "formula": "por cada arranque del kernel: desfase = el mínimo de (hora de llegada a tu Mac − segundos desde que arrancó el kernel); hora de origen = segundos del kernel + desfase. El error es lo que tardó la llegada más rápida",
         "ref": {"cuenta": "con la red bien, el enviador manda cada 2 s; después de un corte de 20 min, los registros de ese rato llegan con hasta 1,200 s de atraso", "valor": "con el mínimo, ≈ 1–2 s de error; con el máximo, ≈ 20 min"},
         "taller": {"cuenta": f"la corrida de MUESTRA: un arranque con {N_BOOT} registros y un corte de red de 20 min", "valor": f"atraso mediana {ATR_MED} s, máximo {ATR_MAX} s; en el arranque después del corte de luz, el reloj de la Jetson está a {RELOJ} s"},
         "decide": f"Se usa el <b>mínimo</b>: lo que tarda en llegar solo suma, nunca resta. Es la idea del filtro de NTP (la muestra con menos retraso). La hora de la Jetson nunca se grafica: solo se compara con la reconstruida (alerta RelojMal a más de {CASO['RELOJ_MAX_S']} s).",
         "conceptos": ["hora-origen", "reloj"],
         "comprueba": cmd(PY("pc desfase"), DES, f"{CORRIDA}. El «-0 s» es un cero redondeado.")},
        {"id": "escrituras", "pregunta": "¿Cuánto escribe vigilar en la microSD de la Jetson?",
         "formula": "MB al día = bytes que escribe un commit × registros al día ÷ 10⁶; registros al día = 86,400 ÷ segundos por registro",
         "ref": {"cuenta": f"un registro por minuto ({REG_DIA:,} commits al día), cada uno con WAL y <code>synchronous=FULL</code>, contra ≈ {mil(CASO['EVENTOS_MB_DIA_B6'])} MB al día que ya escriben los eventos (estación 6)", "valor": f"≈ {MB_DIA} MB al día, el {FRAC} % más; un commit por muestra (cada 10 s) serían ≈ {MB_MUESTRA}"},
         "taller": {"cuenta": f"el commit de un registro de ≈ 1.1 KB, medido con <code>/proc/self/io</code> en un contenedor de tu Mac", "valor": f"{mil(ESC)} B por commit (REAL, no es la microSD)"},
         "decide": "Un registro por ventana de 60 s, no uno por muestra: la microSD tiene ciclos de escritura contados. Lo que se arriesga es perder hasta 59 s de métricas en un corte de luz, y el registro siguiente (otro <code>boot_id</code>) dice que lo hubo. La microSD de verdad puede escribir más por su tamaño de página: por verificar en tu Jetson.",
         "conceptos": ["agregar"],
         "comprueba": cont("sed -n '/^### escritura/,/^### tope-propio/p' entrada/mac-py36.txt", sed_n("entrada/mac-py36.txt", "escritura", "tope-propio"), f"{CONTENEDOR}.")},
        {"id": "buffer", "pregunta": "Si la red se cae, ¿cuántos días aguanta la Jetson guardando sin perder nada?",
         "formula": "días sin red = tope del buffer ÷ (lo que crecen los eventos + lo que crecen las métricas al día)",
         "ref": {"cuenta": f"<code>buffer.db</code> hasta {CASO['BUFFER_MAX_MB']} MiB (estación 6); eventos {CASO['BYTES_EVENTO_BASE_B6']} B × {EV_DIA:,} al día = {EV_MB} MB; métricas {BYTES_REG} B × {REG_DIA:,} = {MET_MB} MB", "valor": f"≈ {DIAS_BUF} días; la tabla de métricas sola, con su tope de {CASO['METRICAS_MAX_MB']} MiB, ≈ {DIAS_MET} días"},
         "taller": {"cuenta": "la tabla llenando un disco chico (32 MB) en un contenedor de tu Mac", "valor": f"{mil(DLL_REG)} registros hasta el lleno; adelgazó {mil(DLL_ADEL)} sin enviar; 0 eventos sin enviar borrados"},
         "decide": "Las métricas casi no pesan junto a los eventos, pero tienen su propio tope: si el disco se llena, primero se adelgazan ellas (queda 1 de cada 2 de las viejas) y nunca un evento sin enviar. Un corte de más de 18 días ya es otro problema: alguien tiene que ir a la bodega.",
         "conceptos": ["downsampling"],
         "confirma": "el paso 3 (<code>registro.py</code>: la línea <code>buffer</code>) y el paso 7 (<code>entrada/mac-py36.txt</code>, <code>### disco-lleno</code>)"},
        {"id": "atraso", "pregunta": "Cuando vuelve la red después de un día, ¿cuánto tarda en ponerse al día y qué pasa primero?",
         "formula": "lotes = registros (o eventos) del atraso ÷ el tamaño del lote, hacia arriba",
         "ref": {"cuenta": f"un día sin red: {REG_DIA:,} registros en lotes de {CASO['LOTE_METRICAS']} y {EV_DIA:,} eventos en lotes de {CASO['LOTE_B6']}", "valor": f"{LOTES_M} lotes de métricas + {mil(LOTES_E)} de eventos"},
         "taller": {"cuenta": "a escala, en contenedores de tu Mac (REAL, no es la Jetson): la red cortada", "valor": f"{S_SIN_RED} s sin red; el atraso llegó en {T_ATRASO} s, con su hora de origen"},
         "decide": "Primero van los eventos (lo que decidió la banda, su trabajo) y después las métricas (lo que sirve para vigilar). Con una red mala, el tiempo se gasta en lo que importa; si se vuelve a caer, lo que quedó pendiente son métricas.",
         "conceptos": ["downsampling"],
         "confirma": "el paso 3 (<code>registro.py</code>: la línea <code>el_regreso</code>) y el paso 7 (la prueba grande, escenario b)"},
        {"id": "azar", "pregunta": "Si nada cambió, ¿cuánto vale el PSI por puro azar?",
         "formula": "PSI de azar ≈ (bins − 1) × (1 ÷ productos de la ventana + 1 ÷ productos de la referencia)",
         "ref": {"cuenta": f"16 bins, una ventana de {CASO['DRIFT_VENTANA_MIN']} min ≈ {PROD_HORA:,} productos (uno cada {CASO['SEG_PRODUCTO']} s) y una referencia de {CASO['REF_CAMPO_H']} h ≈ {PROD_REF:,}", "valor": f"≈ {PISO_HORA:.3f}: lejos de {CASO['PSI_AVISO']}"},
         "taller": {"cuenta": "la misma cuenta con ventanas de 30, 100, 400 y 1,000 productos", "valor": f"{AZ30}, {AZ100}, {AZ400} y {AZ1000}"},
         "decide": f"Con menos de {CASO['DRIFT_MIN_N']} productos la ventana dice «sin datos», nunca «igual» ni «alerta». Con 30 productos el azar solo ya pasa de 0.25. Y los cortes 0.1 y 0.25 son costumbre de los bancos (Lewis 1994; Siddiqi 2006), no una prueba estadística: por eso <code>drift.md</code> imprime el piso junto a cada PSI.",
         "conceptos": ["psi"],
         "comprueba": cmd(PY("pc azar"), AZ, "En tu Mac: aritmética, sin datos.")},
        {"id": "ooo", "pregunta": "¿Qué tan atrasado puede llegar algo y todavía entrar a Prometheus en su hora?",
         "formula": "lo más atrasado que se acepta = out_of_order_time_window, contado desde la muestra más nueva de Prometheus (≈ ahora); lo que solo vive en el receptor = días del buffer − esa ventana",
         "ref": {"cuenta": f"<code>out_of_order_time_window: {CASO['OOO_VENTANA']}</code> (retención {CASO['RETENCION']}); el buffer aguanta {DIAS_BUF} días", "valor": f"un corte de hasta 7 días se ve en Grafana en su hora; de ahí a {DIAS_BUF} días ({SOLO_REC} días más), solo en el receptor"},
         "taller": {"cuenta": "la prueba grande en contenedores de tu Mac (REAL, no es la Jetson)", "valor": f"{mil(PU_MUESTRAS)} muestras en {PU_PET} peticiones de remote write, 0 rechazadas por viejas"},
         "decide": "Lo que ya no cabe en la ventana, el puente lo aparta (<code>fuera_de_ventana</code>) en lugar de mandarlo: una sola muestra demasiado vieja haría que Prometheus rechazara el lote entero. Lo apartado sigue en <code>recibido.db</code>, y <code>drift.py</code> y <code>huecos.py</code> lo leen de ahí.",
         "conceptos": ["out-of-order"],
         "confirma": "el paso 7 (<code>prometheus.yml</code> y la prueba grande: <code>### puente</code>)"},
        {"id": "avisa", "pregunta": "¿Cuánto tarda en llegar cada alerta, y cuánto se queda prendida?",
         "formula": "tiempo hasta el aviso = lo que tarda en cumplirse la condición + query_offset + for; se apaga cuando la condición deja de cumplirse (con el drift: cuando la ventana de 60 min ya no tiene la hora mala)",
         "ref": {"cuenta": f"Silencio: {CASO['SILENCIO_S']} s sin nada + <code>for: 1m</code>, sin offset; ImagenesCambiaron: <code>query_offset: {CASO['QUERY_OFFSET']}</code> + <code>for: 10m</code>, con ventanas de drift de {CASO['DRIFT_VENTANA_MIN']} min", "valor": "Silencio ≈ 4 min; ImagenesCambiaron ≈ 12 min después de cambiar la luz, y sigue prendida ≈ 60 min después de arreglarla"},
         "taller": {"cuenta": "la prueba grande con los relojes a escala (Silencio a 20 s, <code>for</code> de 5 a 10 s, ventana de drift de 45 s)", "valor": f"Silencio en {T_RED} s; ImagenesCambiaron en {T_LUZ} s, y se apagó {T_LUZ_OFF} s después de volver la luz (≈ una ventana)"},
         "decide": "Que ImagenesCambiaron siga prendida una hora después de arreglar la luz es el precio de una ventana de 60 min: con una más corta habría más falsas alarmas. Quien la ve sabe que «se apaga sola cuando la ventana se limpia». Silencio no lleva offset: tiene que mirar «ahora».",
         "conceptos": ["for-minimo"],
         "confirma": "el paso 7 (la prueba grande) y, con tu equipo, <code>j6 sin-red</code> y <code>j7 cambiar-luz</code> del paso 8"},
    ],
}


# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("observabilidad", "Observabilidad, métricas y series de tiempo", "observability, monitoring, metric, time series",
      "Monitorear es mirar números que ya sabes que importan; observabilidad, poder saber qué pasa adentro sin ir a ver. Una métrica es un número con nombre y etiquetas; su historia, una serie de tiempo.",
      "El tablero del coche: no abres el motor para saber que está caliente; la aguja te lo dice, y la bitácora del taller guarda cómo se movió.",
      f"La Jetson está en una bodega sin pantalla y nadie de modelos está junto a ella. El vigía manda {N_SERIES} series (en la prueba grande): temperaturas por zona, memoria, GPU, modo de energía, productos, dudosos, brillo, nitidez… Los nombres llevan la unidad en inglés y en su base, como pide Prometheus: <code>dojo_temp_celsius</code>, <code>dojo_memoria_disponible_bytes</code>, <code>dojo_reloj_desfase_seconds</code>.",
      "Medir todo «por si acaso»: cada serie cuesta disco en la microSD y atención de quien mira. Aquí cada una contesta una pregunta: ¿está viva?, ¿se calienta?, ¿cambió la luz?, ¿decide peor?"),
    c("push-pull", "Jalar o empujar", "pull vs push, scrape",
      "Pull: el servidor de métricas le pregunta a cada equipo cada tantos segundos (scrape). Push: el equipo manda lo suyo cuando puede. Prometheus jala por diseño; desde el borde se empuja.",
      "Llamar a alguien cada 15 minutos para saber cómo está, contra que él te mande mensajes: si está en un sótano sin señal, tus llamadas fallan; sus mensajes salen cuando vuelve la señal.",
      "La Jetson no tiene IP fija ni puertos abiertos hacia tu Mac, y con la red caída cada scrape fallido es un hueco para siempre: nadie guardó lo de ese rato. Aquí todo empuja: <code>buffer.db</code> (estación 6) → el enviador → el receptor → el puente → remote write. Prometheus solo jala del puente, que está en tu Mac. Es lo que hacen los agentes de borde (Prometheus Agent mode, Grafana Alloy).",
      "Agregar a <code>prometheus.yml</code> un job que jale directo de la Jetson «porque Prometheus sabe hacerlo» (una de las fallas)."),
    c("hora-origen", "Hora de origen y hora de llegada", "event time vs ingestion time",
      "La hora de origen es cuándo pasó algo en la Jetson; la de llegada, cuándo lo recibió tu Mac. Con la red bien difieren segundos; tras un corte, horas. Gráficas, drift y huecos usan la de origen.",
      "El matasellos de una carta: dice cuándo se mandó, no cuándo llegó a tu buzón. Si juntas las cartas por el día en que llegaron, las de las vacaciones del cartero parecen escritas todas el mismo día.",
      f"En la corrida de muestra, un corte de 20 min hace que los registros de ese rato lleguen con hasta {ATR_MAX} s de atraso. Con la hora de llegada, esos 20 minutos se amontonan en el minuto en que volvió la red: la gráfica muestra un hueco y luego un pico, y el drift de esa hora cae en otra ventana.",
      "Mandar a Prometheus la hora de llegada «porque la de la Mac sí es buena» (una de las fallas): lo que ya entró con la hora mala, ahí se queda."),
    c("reloj", "Reloj monotónico, boot_id y desfase", "monotonic clock, boot_id, clock skew",
      "El reloj de pared de la Jetson puede estar mal (sin internet ni pila). El monotónico cuenta segundos desde que arrancó el kernel: no salta, pero vuelve a 0 en cada arranque, que boot_id identifica.",
      "Un cronómetro que se reinicia cada vez que se va la luz: sus segundos son exactos, pero necesitas saber cuándo lo echaron a andar, y eso lo dice el mensaje que llegó más rápido.",
      "<code>hora.py</code> agrupa por <code>boot_id</code> y toma el desfase = el mínimo de (llegada − <code>hora_mono</code>): el error es lo que tardó la llegada más rápida (≈ 1–2 s) más lo que se desvíe el cristal en días. Dentro de un contenedor, <code>boot_id</code>, <code>/proc/meminfo</code> y el monotónico son los del equipo: el contenedor no tiene su propio kernel.",
      f"Creerle a la hora de la Jetson: en la muestra, después de un corte de luz su reloj vuelve {RELOJ} s atrás. Se compara (<code>dojo_reloj_desfase_seconds</code>, alerta RelojMal), nunca se grafica. O usar el promedio en vez del mínimo: el atraso de un corte movería todo el arranque."),
    c("remote-write", "Remote write", "Prometheus remote write 1.0, protobuf, snappy",
      "La forma estándar de mandarle muestras a Prometheus en lugar de que él las jale: un POST con un protobuf (las series y sus muestras, cada una con su hora) comprimido con snappy.",
      "Mandar un paquete con la guía en el formato que pide la paquetería: el almacén lo acepta porque la guía viene como debe, no porque te conozca.",
      "El puente lo arma a mano, sin paquetes: snappy de bloque con puros literales es snappy válido (no comprime nada, pero cualquier receptor lo lee). Prometheus acepta un lote entero o lo rechaza entero: una muestra mala tira las demás, y un 400 no se reintenta igual, se parte. Dentro de una serie, las muestras van en orden de hora; si no, Prometheus puede tirar una sin decir nada.",
      "Reintentar un 400 una y otra vez, o mandar las muestras de una serie desordenadas: lo primero nunca entra; lo segundo pierde datos sin avisar."),
    c("out-of-order", "Datos atrasados", "out-of-order ingestion, out_of_order_time_window",
      "Por defecto Prometheus solo acepta, por serie, muestras más nuevas que la última que tiene. Con out_of_order_time_window acepta las atrasadas hasta ese margen y las pone en su hora.",
      "Un archivero que solo acepta documentos con fecha posterior al último que guardó; con la ventana, acepta los de la semana pasada y los mete en su lugar.",
      f"Aquí la ventana es de {CASO['OOO_VENTANA']} y se mide desde la muestra más nueva de Prometheus (≈ ahora), no desde la tuya. Ojo: una regla de alerta mira «ahora» hacia atrás un rato; lo que llega tarde con hora vieja ya no lo ve ninguna alerta. Por eso el puente calcula el drift en la hora de origen de lo que llega tarde, y <code>drift.py</code> lo revisa todo después.",
      "Quitar la ventana «porque es experimental» (una de las fallas): lo que llega después de un corte se rechaza entero y el hueco queda para siempre, aunque los datos estaban a salvo en la Jetson."),
    c("agregar", "Una muestra cada 10 s, un registro por minuto", "sampling, aggregation window",
      "El vigía mira el equipo cada 10 s (una muestra) pero guarda un solo registro por minuto con el mínimo, el promedio y el máximo de cada cosa. Así la microSD escribe 6 veces menos.",
      "El vigilante que da una vuelta cada 10 minutos pero llena la bitácora una vez por hora con lo que vio: no se le escapa nada y no se acaba el cuaderno.",
      f"Cada guardado es un commit con <code>synchronous=FULL</code>: WAL y fsync. Medido en un contenedor de tu Mac: {mil(ESC)} B escritos por commit aunque el registro pese ≈ 1.1 KB. Uno por minuto son {MB_DIA} MB al día; uno por muestra, {MB_MUESTRA}. Perder hasta 59 s en un corte de luz es aceptable: el registro siguiente (otro <code>boot_id</code>) dice que lo hubo.",
      "Guardar cada muestra al momento «para no perder nada» (una de las fallas): seis veces más escrituras en una tarjeta con ciclos contados, para salvar menos de un minuto."),
    c("downsampling", "Prioridad y adelgazar", "prioritization, downsampling",
      "Cuando falta red o disco, algo cede. Los eventos de la banda (su trabajo) van primero y nunca se borran sin enviar; las métricas esperan y, si el disco se llena, se adelgazan: queda 1 de cada 2.",
      "En una mudanza con camioneta chica, primero los muebles; las cajas de revistas viejas van al final y, si no caben, se tira la mitad.",
      f"Un día de atraso son {LOTES_M} lotes de métricas contra {mil(LOTES_E)} de eventos. La tabla de métricas tiene su propio tope ({CASO['METRICAS_MAX_MB']} MiB, el 10 % del buffer): se adelgaza antes de tocar el tope compartido. En SQLite el tope de tamaño (<code>max_page_count</code>) es de cada conexión, no del archivo: el vigía se lo pone igual que la estación 6.",
      "Mandar primero las métricas «porque son chiquitas y el tablero queda al día» (una de las fallas): con red mala, el tiempo se va en lo que menos importa."),
    c("contador", "Contadores, gauges y el reinicio", "counter, gauge, counter reset",
      "Un contador solo sube (productos vistos); un gauge sube y baja (temperatura). Si el proceso se reinicia, el contador vuelve a 0: rate() e increase() lo leen como un reinicio, no como una caída.",
      "El odómetro de un coche contra el velocímetro: si cambias el tablero, el odómetro marca 0 y nadie piensa que el coche viajó hacia atrás.",
      "<code>dojo_productos_total</code> y <code>dojo_dudosos_total</code> se mandan acumulados desde el arranque y bajan a 0 con cada reinicio; <code>dojo_productos_por_ventana</code> es la cuenta de cada minuto. En <code>huecos.py</code> el reinicio también dice algo: mismo <code>boot_id</code> con otro arranque del vigía es «proceso» (se cayó el contenedor); otro <code>boot_id</code> es «luz» (se apagó el equipo).",
      "Mandar la cuenta de cada minuto con nombre <code>_total</code>: <code>rate()</code> la leería como un contador que se reinicia cada minuto, y daría basura."),
    c("histograma", "Histograma de bins fijos", "fixed-bin histogram",
      "Contar cuántas medidas caen en cada cajón (bin) de bordes fijos. Con los mismos bordes en la Jetson y en la Mac, dos histogramas se suman y se comparan bin por bin, sin mandar cada medida.",
      "Separar la ropa en cajones fijos por talla: para comparar dos tiendas cuentas cuántas prendas hay en cada cajón; no anotas cada prenda.",
      "Brillo: 16 bins de 16 niveles (0–256). Nitidez: 16 de 0.25 entre 0.5 y 4.5. Confianza: 10 de 0.1. Los bordes viven en <code>caso.env</code>, iguales en los dos lados. Un registro lleva 16 números por medida, no las imágenes, y la referencia y cada ventana son sumas de registros.",
      "Bordes calculados con los datos (los cuantiles de cada hora): cada ventana tendría otros cajones y el PSI compararía cosas distintas."),
    c("drift", "Drift: cambió lo que entra o cambió el modelo", "data drift (covariate shift) vs performance drift",
      "Drift es que lo que entra al modelo, o lo bien que decide, cambie con el tiempo. Aquí se separan dos: cambió lo que ve la cámara (la luz) o el modelo duda más con imágenes iguales.",
      "Si un cliente ya no entiende tu letra, puede ser que cambió la luz de su oficina o que tú escribes peor: se arregla distinto, y no quieres cambiar de pluma cuando el problema era el foco.",
      f"Primero las imágenes: si el PSI de brillo o nitidez cambió, la alerta es ImagenesCambiaron aunque también suban los dudosos. ModeloEmpeoro solo si las imágenes siguen igual. Y dos referencias: la del entrenamiento (fotos de celular en tiendas, estación 4) solo informa: en la muestra da un PSI de brillo de ≈ {ENT_NORMAL} con la luz normal; las alertas comparan contra la de <b>campo</b>, las primeras {CASO['REF_CAMPO_H']} h de tu banda.",
      "Comparar contra el entrenamiento: la cámara de la banda no es un celular y la alerta nacería prendida desde el primer minuto. Y sin etiquetas en la bodega, «duda más» no es «se equivoca más»: eso lo dice una persona (estación 7)."),
    c("psi", "PSI", "Population Stability Index",
      "Una distancia entre dos histogramas: la suma por bin de (p − q)·ln(p/q). 0 es iguales. Por costumbre de los bancos: < 0.1 igual, 0.1–0.25 vigilar, ≥ 0.25 cambió.",
      "Comparar dos fotos de un estacionamiento por el porcentaje de coches de cada color: si los porcentajes casi no se mueven, nada cambió; si de pronto hay el doble de blancos, algo pasó.",
      f"Nunca da 0 con datos reales: sin ningún cambio vale en promedio (B − 1)(1/n + 1/m), {AZ400} con 400 productos y {AZ30} con 30. Por eso <code>DRIFT_MIN_N</code> = {CASO['DRIFT_MIN_N']} <b>productos</b> (cuadros seguidos del mismo producto son casi la misma foto). Un bin vacío cuenta como {CASO['PSI_EPS']} (si no, ln(0) truena). Los cortes 0.1 y 0.25 son costumbre de crédito (Lewis 1994; Siddiqi 2006), no una prueba estadística (Yurdakul y Naranjo, 2020).",
      "Calcular el PSI con unos cuantos productos «porque ya se ve» (una de las fallas): cada hora tranquila dispara una falsa alarma, y la gente aprende a ignorar la alerta."),
    c("medidas", "Las mismas medidas en los dos lados", "training-serving skew",
      "Brillo = el promedio del gris (pesos BT.601); nitidez = log10(1 + varianza del laplaciano). Si la Jetson y la referencia lo calculan con código distinto, el PSI sube sin que cambie nada.",
      "Pesar la fruta en la tienda con una báscula y en casa con otra calibrada distinto: la diferencia no es de la fruta.",
      f"El laplaciano responde a los bordes: una foto movida o desenfocada tiene bordes suaves y da menos varianza. <code>medidas.py</code> vive en la imagen y tu <code>referencia.py</code> lo importa tal cual, sobre el mismo preprocesado; <code>referencia.json</code> guarda el sha256 de los dos. Google lo pone como regla 29 de sus «Rules of Machine Learning». Medir cuesta {MS} ms en un contenedor de tu Mac.",
      "Cambiar el gris por un promedio simple «más honesto» en un solo lado (una de las fallas): un producto verde da otro brillo y el drift sube sin que nada cambie en la banda."),
    c("error-estandar", "Error estándar y z", "standard error, z-score",
      "El error estándar dice cuánto se movería una proporción medida con otra muestra igual: √(p(1−p)/n). z dice a cuántos errores estándar está la tasa de hoy de la de la referencia.",
      "Si un dado sale 6 tres veces seguidas no lo tiras; si sale 6 en 300 de 600 tiros, sí: el tamaño de la muestra decide qué es raro.",
      f"<code>z_dudosos</code> = (dudosos/n − p₀) ÷ √(p₀(1 − p₀)/n), con p₀ la tasa de la referencia de campo ({TASA_CAMPO} en la muestra). Alerta con z ≥ {CASO['Z_ALERTA']}, como la vigilancia de la estación 7: una banda sana cruza ese límite por azar ≈ 1 de cada 740 veces. En la muestra, la hora del modelo que duda más da z = {Z_MOD}.",
      "Comparar tasas sin su n: 9 % contra 7.4 % con 100 productos es z ≈ 0.6 (ruido); con 2,400 productos es z ≈ 3.0."),
    c("for-minimo", "for: y la evaluación atrasada", "alert for duration, pending, query_offset",
      "Una regla se evalúa cada 15 s; con for: 10m tiene que cumplirse 10 minutos seguidos antes de avisar (mientras, está «pending»). query_offset la evalúa unos minutos en el pasado.",
      "Un detector de humo que espera a que el humo siga unos segundos antes de sonar: no suena por la tostada.",
      f"Los datos del equipo y del modelo llegan ≈ 1–2 min tarde siempre (un registro por minuto + el puente cada {CASO['PUENTE_CADA_S']} s): sus grupos llevan <code>query_offset: {CASO['QUERY_OFFSET']}</code>. Silencio y PuenteCaido miran «ahora». Y una serie que deja de llegar se sigue viendo 5 min (el <i>lookback</i>): por eso, al cortarse la red, una alerta del modelo puede seguir prendida unos minutos si nadie la calla.",
      "<code>for</code> de cero para avisar rápido: cada minuto raro es una alerta. O <code>query_offset</code> en Silencio: avisaría 2 min tarde de algo que se ve en vivo."),
    c("inhibicion", "Compuerta e inhibición: una causa, una alerta", "inhibition, alert fatigue",
      "Cuando se cae la red, también parece que fallan el modelo y el equipo. La compuerta (unless en PromQL) y la inhibición de Alertmanager callan esas alertas para la banda en silencio.",
      "Si se va la luz del edificio no quieres 40 alarmas de «el refrigerador está caliente»; quieres una: «se fue la luz».",
      "Dos capas. La <b>compuerta</b> en cada alerta de equipo y de modelo: <code>unless on(banda) (…lo que dispara Silencio…)</code>; promtool la prueba. La <b>inhibición</b> de Alertmanager: Silencio calla a las de familia modelo y equipo de la misma banda (<code>equal: [banda]</code>); promtool no la evalúa, así que la prueba en vivo <code>probar-vigila.sh</code>: calla la de b1 y no la de b2. Es contra la fatiga de alertas: las que gritan de más se dejan de leer.",
      "Quitar la inhibición «porque es otra cosa que mantener» (una de las fallas): con la red caída llegan Silencio, ImagenesCambiaron y RelojMal juntas, y quien está de turno busca tres problemas cuando es uno."),
    c("ausencia", "Vigilar al vigilante", "absent(), dead man's switch, Watchdog",
      "Una alerta sobre algo que dejó de existir no dispara: no hay serie que comparar. absent() avisa cuando falta, y una alerta siempre prendida (Watchdog) prueba que el camino de los avisos sigue vivo.",
      "El guardia nocturno que llama cada hora para decir «todo bien»: si no llama, el problema es el guardia.",
      "Si el puente muere, <code>dojo_ultimo_contacto_timestamp_seconds</code> deja de existir y Silencio nunca dispararía. Por eso PuenteCaido: <code>up{job=\"puente\"} == 0 or absent(up{job=\"puente\"})</code>. Y Watchdog (<code>vector(1)</code>) llega al buzón cada minuto: si deja de llegar, lo que se cayó es Prometheus o Alertmanager. Fuera de tu Mac eso lo vigila un servicio aparte, como el <i>dead man's switch</i> de <code>c01-monitoreo</code>.",
      "Creer que «sin alertas» quiere decir «todo bien»: también puede querer decir que nadie está mirando."),
    c("aprovisionado", "El tablero como código", "dashboard provisioning, dashboards as code",
      "El tablero de Grafana y su conexión a Prometheus se escriben en archivos que Grafana lee al arrancar, no se arman con el mouse: se versionan, se revisan y se recrean iguales.",
      "La receta escrita contra el platillo que te sale «a ojo»: con la receta, cualquiera lo repite igual.",
      f"Grafana 13.4.0 es nuevo en esta estación (IA Privada 7 no lo tiene): <code>mac/vigilancia/grafana/</code> trae la fuente de datos y el tablero «Banda vigilada», en <code>127.0.0.1:{CASO['PUERTO_GRAFANA']}</code>, para ver sin usuario y solo lectura. Lee la carpeta cada 30 s (<code>updateIntervalSeconds</code>). Prometheus y Alertmanager van con la forma y las versiones de IA Privada 7.",
      "Editar el tablero en la página y no pasarlo al archivo: con el siguiente arranque, el cambio se pierde."),
]

e["mundo"] = {
    "resumen": "El kit tiene cinco partes. <b>La imagen</b> (<code>imagen/</code>): un <code>Dockerfile</code> que parte de la imagen de la estación 7 y le pone una sola capa, <code>imagen/vigila/</code>, con el vigía, el gancho, las medidas, la tabla de métricas y el enviador (Python 3.6). "
               "<b>Para tu Mac</b> (<code>mac/</code>): el receptor con <code>/metricas</code>, el puente, el buzón, la vigilancia en Docker (Prometheus, Alertmanager y Grafana), un <code>/sys</code> falso y las dos pruebas grandes. "
               "<b>Para la Jetson</b> (<code>jetson/</code>, bash, en <code>~/dojo/vigila/</code>): revisar, jalar, el servicio, el vigía una vez, el estado, cortar la red un rato y marcar el cambio de luz. "
               "<b>Lo que escribes</b> (<code>pipeline/</code>). Y las capturas de <code>entrada/</code>: las de la Mac son <b>REALES</b>; las de la Jetson y la corrida de 4 h, <b>muestras</b> con la forma exacta de las reales.",
    "trae": [
        {"que": "imagen/Dockerfile e imagen/vigila/", "detalle": "<code>FROM</code> la imagen de la estación 7 y una sola <code>COPY</code>. <code>vigia.py</code> (lee <code>/sys</code> y <code>/proc</code>; una muestra cada 10 s y un registro por minuto), <code>gancho.py</code> (envuelve el modelo de la banda y mide 1 de cada 5 cuadros), <code>medidas.py</code> (brillo y nitidez: el mismo archivo que usa tu referencia), <code>metricas.py</code> (el registro <code>metricas v1</code> y su tabla en <code>buffer.db</code>, con tope propio) y <code>enviador_vigila.py</code> (eventos primero, métricas después)."},
        {"que": "mac/receptor.sh, puente.py y buzon.py", "detalle": "El receptor de la estación 6 con <code>POST /metricas</code> (misma base y mismo token); el puente que lee lo recibido, pone la hora de origen con tu <code>hora.py</code>, calcula el drift con tu <code>drift.py</code> y escribe en Prometheus por remote write, sin paquetes; y el buzón, que guarda cada alerta en <code>~/dojo-b8/buzon.jsonl</code>."},
        {"que": "mac/vigilancia.sh y mac/vigilancia/", "detalle": f"<code>arrancar</code>, <code>parar</code>, <code>estado</code>, <code>recargar</code> y <code>probar-reglas</code>. Prometheus v3.16.0 con <code>out_of_order_time_window: {CASO['OOO_VENTANA']}</code> y retención de {CASO['RETENCION']}, Alertmanager v0.35.1 con rutas por familia y la inhibición, y Grafana 13.4.0 con el tablero «Banda vigilada». Todo en <code>127.0.0.1</code>."},
        {"que": "mac/raiz_falsa.py, reproducir.py y las dos pruebas", "detalle": f"Un <code>/sys</code> y <code>/proc</code> falsos con la forma de la Nano; la corrida de muestra como si llegara ahora (para ver las alertas sin Jetson); <code>probar-py36.sh</code> (≈ 1 min: el vigía, la tabla y el enviador con Python 3.6.9) y <code>probar-vigila.sh</code> (≈ 12 min: todo junto y 5 escenarios, {S_VIG} s en la Mac donde se escribió el kit)."},
        {"que": "jetson/preparar.sh, jalar.sh, servicio.sh, vigia-una-vez.sh, estado.sh, sin-red.sh y cambiar-luz.sh", "detalle": "Revisar sin cambiar nada, el <code>docker pull</code>, reinstalar <code>banda</code> y <code>enviador</code> con la imagen nueva (envuelve el <code>servicio.sh</code> de la estación 7), el vigía una vez a mano, el estado, cortar la red hacia tu Mac unos minutos (con regreso automático) y marcar cuándo cambiaste la luz."},
        {"que": "caso.env, mundo/referencia-a4.json, verificar.py y romper.py", "detalle": "Los números del caso, cada uno con su fuente o <code>[supuesto]</code>; la referencia del entrenamiento medida en la Mac donde se escribió el kit; los 11 checks y las 8 fallas."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/hora.py", "hace": "Paso 2: <code>desfase_por_arranque()</code>, <code>hora_real()</code> y <code>desfase_reloj()</code>. La hora de origen de cada registro y cada evento. La usan el puente, el drift, los huecos y <code>vigila.py</code>."},
        {"archivo": "pipeline/registro.py", "hace": "Paso 3: <code>presupuesto()</code>. Los bytes, lo que se escribe en la microSD, los días que aguanta el buffer y los lotes para ponerse al día."},
        {"archivo": "pipeline/referencia.py", "hace": "Paso 4: <code>medir_foto()</code> y <code>referencia_campo()</code>. La referencia del entrenamiento (solo informa) y la de campo (contra ella comparan las alertas)."},
        {"archivo": "pipeline/drift.py", "hace": "Paso 5: <code>psi()</code>, <code>z_dudosos()</code> y <code>evaluar()</code>. Por ventana de 60 min de hora de origen: ¿cambiaron las imágenes o decide peor el modelo? Escribe <code>drift.md</code>."},
        {"archivo": "pipeline/huecos.py", "hace": "Paso 6: <code>silencios()</code> y <code>causa()</code>. Cada rato sin llegar nada y por qué: red, luz, proceso o la banda parada. Escribe <code>huecos.md</code>."},
        {"archivo": "pipeline/reglas.yml y pruebas.yml", "hace": "Paso 7: las 8 alertas (Silencio, PuenteCaido, Watchdog, Caliente, MemoriaBaja, RelojMal, ImagenesCambiaron y ModeloEmpeoro) con su compuerta, y sus pruebas de promtool. El esqueleto trae solo Caliente."},
    ],
    "requisitos": [
        f"Una Mac con Python 3.10 o más nuevo (se probó con {PY_MAC}) y Docker Desktop (se probó con {DOCKER_MAC}): promtool corre en un contenedor de <code>prom/prometheus:v3.16.0</code>, y la prueba grande baja Prometheus, Alertmanager, Grafana y <code>python:3.6-slim</code>",
        "Para medir de nuevo la referencia del entrenamiento: el kit de la estación 4 de «Tu GPU en casa» en <code>~/dojo-a4</code> con su <code>.venv</code> (sin él, el kit trae <code>mundo/referencia-a4.json</code>, REAL de la Mac donde se escribió)",
        "La estación 7 de esta rama hecha: la banda con sus ranuras corriendo en la Jetson, el receptor de la estación 6 y <code>~/dojo-b6/recibido/</code> en tu Mac, tu registro en el puerto 5005 y la <code>decision.json</code> de la 7 en <code>~/dojo-b7/borde-ota/</code>",
        "Para tu equipo: <code>ssh jetson-dojo</code> sin contraseña y con <code>sudo</code> para <code>iptables</code> (lo usa <code>sin-red.sh</code>). ≈ 3 h 30 min, casi todo esperando: ≈ 13 min de pruebas en la Mac, 2 h de banda para la referencia de campo, 20 min sin red y ≈ 30–40 min con la luz cambiada (estimaciones del kit: nada se midió en una Jetson). El orden: los pasos 2 a 7 con las muestras y después la hoja del paso 8, de arriba abajo",
    ],
    "sustituciones": [
        {"nube": "La Jetson de verdad: su /sys, su cámara y TensorRT", "local": f"Contenedores de tu Mac con un /sys falso (mac/raiz_falsa.py) y engines falsos, Python 3.6.9", "diferencia": "El vigía, el gancho, el enviador, el receptor, el puente y las alertas son el mismo código. Los nombres de las zonas térmicas, cómo se lee el modo de energía, lo que cuesta medir en el A57, lo que escribe la microSD y tu cámara con otra luz solo los dice tu Jetson."},
        {"nube": "Un agente en el equipo que empuja (Prometheus Agent mode, Grafana Alloy, un colector de OpenTelemetry)", "local": "El buffer de la estación 6 en la Jetson y puente.py en tu Mac (remote write 1.0 a mano)", "diferencia": "La idea es la misma: guardar en el equipo y empujar cuando hay red. Un agente guarda en su propio WAL y necesita otro binario y memoria en la Nano; aquí el buffer ya existía (<code>buffer.db</code>) y el que escribe en Prometheus es tu Mac."},
        {"nube": "Prometheus y Alertmanager administrados, con alta disponibilidad y almacenamiento largo (Amazon Managed Service for Prometheus, Grafana Cloud, Thanos, Mimir)", "local": "Prometheus v3.16.0 y Alertmanager v0.35.1 en Docker, en 127.0.0.1, con la forma y las versiones de IA Privada 7", "diferencia": f"Una sola copia, en tu disco, {CASO['RETENCION'].replace('d', ' días')} de retención y sin réplica: si tu Mac se apaga, la vigilancia también (lo que llegue después entra en su hora, gracias a la ventana de atrasados). Las reglas se prueban con <code>promtool test rules</code>, como en <code>c01-monitoreo</code>."},
        {"nube": "Grafana administrado", "local": "Grafana 13.4.0 en Docker, con el tablero aprovisionado desde archivos", "diferencia": "Nuevo en esta estación: IA Privada 7 no tiene Grafana. Sin usuarios ni permisos: anónimo, solo lectura y solo en 127.0.0.1."},
        {"nube": "PagerDuty, Opsgenie o un canal de Slack", "local": "mac/buzon.py: cada alerta, a un archivo", "diferencia": "Alertmanager manda el mismo webhook. Lo que cambia es quién se despierta: aquí nadie; lees el buzón (<code>python3 mac/buzon.py leer 20</code>)."},
        {"nube": "Comparar lo de producción contra los datos de entrenamiento (lo usual en un servicio en la nube)", "local": f"Una referencia de campo: las primeras {CASO['REF_CAMPO_H']} h de tu banda, con al menos {CASO['REF_CAMPO_MIN_N']} productos", "diferencia": f"La referencia del entrenamiento (estación 4) son fotos de celular tomadas en tiendas: el brillo y la nitidez de la cámara de la banda casi seguro marcan drift desde el primer día (en la muestra, PSI de brillo ≈ {ENT_NORMAL} contra el entrenamiento con la luz normal). Por eso solo informa («distancia al entrenamiento») y las alertas comparan contra la de campo. Si se cambia la cámara o el modelo, la de campo se vuelve a tomar."},
        {"nube": "Relojes sincronizados con NTP", "local": "La hora reconstruida: el monotónico de la Jetson + la llegada más rápida a tu Mac", "diferencia": "Sin internet en la bodega no hay NTP para la Jetson. El error es lo que tardó la llegada más rápida (≈ 1–2 s) más la deriva del cristal; con NTP en la bodega, la hora de la Jetson serviría directo."},
        {"nube": "Etiquetas de verdad que llegan después (la exactitud en producción)", "local": "La tasa de dudosos y su z contra la referencia de campo", "diferencia": "Dudar más no es equivocarse más: un modelo puede equivocarse muy seguro. La exactitud de verdad la da una persona etiquetando fotos (el lazo de la estación 7)."},
    ],
    "arranque": "unzip borde-vigila.zip && cd borde-vigila\npython3 verificar.py mundo scripts vigila capturas",
    "python": "python3",
}

# La tabla «En la nube / En el dojo» escapa las dos primeras columnas: van en texto plano.
for _s in e["mundo"]["sustituciones"]:
    _s["nube"], _s["local"] = (re.sub(r"</?(code|b|i)>", "", _s[k]) for k in ("nube", "local"))
    assert "<" not in _s["nube"] + _s["local"], _s

# ---------------------------------------------------------------- el guiado
P_UNA = ("env DOJO_OFFLINE=mundo/de-otras/b6/offline DOJO_VIGIA_IMAGEN=~/dojo-b8/imagen.json DOJO_BANDA_VIVO=~/dojo-b8/banda.json \\\n"
         "  DOJO_OTA_VIVO=~/dojo-b8/ota.json DOJO_VIGIA_VIVO=~/dojo-b8/vivo \\\n"
         "  python3 imagen/vigila/vigia.py --una-vez --raiz ~/dojo-b8/raiz --datos ~/dojo-b8/datos --modelos ~/dojo-b8/modelos")
assert 'paso "p1 una-vez" env DOJO_OFFLINE=mundo/de-otras/b6/offline DOJO_VIGIA_IMAGEN=' in PROBAR and "--una-vez --raiz" in PROBAR
assert 'paso "p1 raiz" python3 mac/raiz_falsa.py' in PROBAR and 'paso "p4 referencia-a4" "$PY" pipeline/referencia.py --a4 "$A4"' in PROBAR
PRUEBAS = code("pipeline/pruebas.yml")
PRUEBA_A = PRUEBAS[:PRUEBAS.index("  # (b)")].rstrip()

G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.10 o más, el caso con sus números, las copias de las estaciones 6 y 7 byte por byte, los scripts sanos, las pruebas REALES de la Mac en su lugar y la decisión de la estación 7.",
    conceptos=["observabilidad"],
    explica="Lo que reconstruye la hora, calcula el drift, explica los silencios y prueba las reglas corre en tu Mac; lo que mide, en la Jetson, dentro del contenedor de la banda. Tu código no usa paquetes: solo Python. "
            "<code>verificar.py mundo scripts vigila capturas</code> revisa Python, el caso, las 19 copias de las estaciones 6 y 7 (con su sha256), que el código de la imagen sea de Python 3.6 y los scripts de bash sanos, que Prometheus acepte lo atrasado y que las pruebas grandes de la Mac estén en verde, y las capturas de la Jetson. "
            "Los otros siete checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version", L("p0 python")),
        cmd(SH("p0 arbol"), L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>. Lo que recibe tu Mac, el estado del puente y el buzón viven fuera, en <code>~/dojo-b6/recibido/</code> y <code>~/dojo-b8/</code>; los datos de Prometheus y Grafana, en sus volúmenes de Docker."),
        cmd(f"{V} mundo scripts vigila capturas", P0V, f"{REAL_MAC}. <code>vigila</code> lee las capturas REALES de las pruebas grandes (<code>entrada/mac-vigila.txt</code> y <code>mac-py36.txt</code>); <code>capturas</code>, las MUESTRAS de la Jetson."),
        cmd(f"{V} hora registro referencia drift huecos reglas listo", L("p0 esqueleto"), "Es lo esperado (sale con código 1): el esqueleto todavía no hace nada. <code>reglas</code> ya dice qué escenarios fallan y por qué."),
        cmd(SH("p0 caso"), L("p0 caso"), "Los números del caso; cada uno trae su fuente o <code>[supuesto]</code> en <code>caso.env</code>."),
        cmd(SH("p0 de-otras"), L("p0 de-otras"), "Lo que se usa de las estaciones 3, 6 y 7 viene copiado byte por byte: el vigía usa el buffer y el enviador de la 6 y el supervisor de la 7 sin tocarlos."),
        cmd(SH("p0 estacion7"), L("p0 estacion7"), f"La decisión de la estación 7 que trae el kit es una MUESTRA (<code>True</code> al final): de ahí sale la imagen de abajo, <code>{B7_IMG}</code>. Con tu equipo, copias la tuya (fila m1 del paso 8)."),
    ],
    verifica="<code>verificar.py mundo scripts vigila capturas</code> en verde.",
    ojo="Con tu equipo, el orden no es el de esta página: primero los pasos 2 a 7 con las muestras (tu <code>hora.py</code>, tu <code>drift.py</code> y tus <code>reglas.yml</code> tienen que existir: la prueba grande y el puente los usan), y después la hoja del paso 8, de arriba abajo. Y la estación 7 tiene que estar corriendo: la imagen de esta estación se construye encima de la suya.",
))

G.append(dict(n=1, id="vigia", titulo="El vigía: lo que mide la Jetson y cómo llega",
    objetivo="Entender qué mide el vigía, cada cuánto, qué guarda y por qué empuja en lugar de esperar a que le pregunten. Sin código tuyo: lo corres contra un /sys falso y lo comparas con la muestra de la Jetson.",
    conceptos=["observabilidad", "push-pull", "agregar", "histograma"],
    explica="En Linux, el equipo se describe a sí mismo en archivos: <code>/sys</code> (las zonas térmicas, la frecuencia y la carga de la GPU, los núcleos en línea) y <code>/proc</code> (la memoria, el <code>boot_id</code>). El <b>vigía</b> es un proceso dentro del contenedor de la banda que lee esos archivos cada 10 s (una <b>muestra</b>) y cada 60 s guarda <b>un registro</b> con el mínimo, el promedio y el máximo de cada cosa en la tabla <code>metricas</code> del mismo <code>buffer.db</code> de la estación 6. "
            "Junto, el <b>gancho</b> envuelve el modelo de la banda: 1 de cada 5 cuadros mide su <b>brillo</b> y su <b>nitidez</b> y los cuenta en histogramas de 16 bins. Así viajan 16 números por minuto, no las imágenes. "
            f"Nadie le pregunta nada a la Jetson: el enviador <b>empuja</b> los registros a tu Mac cuando hay red, <b>después</b> de los eventos. La imagen nueva es la de la estación 7 más una capa: {CAPAS_BASE} capas compartidas y {CAPAS_NUEVAS} nueva, {int(B_IMG) - int(B_BASE):,} B más. "
            "Aquí corres el vigía <b>una vez</b> en tu Mac, contra un <code>/sys</code> falso con la forma de la Nano: es REAL, pero no es la Jetson.",
    codigo=[{"lang": "python", "path": "imagen/vigila/medidas.py", "code": funciones("imagen/vigila/medidas.py", ["gris", "brillo", "nitidez"], base=KIT),
             "nota": "Viene en el kit (Python 3.6 + numpy): las medidas. El mismo archivo corre en la Jetson y en tu <code>referencia.py</code>."},
            {"lang": "python", "path": "imagen/vigila/vigia.py", "code": metodo("imagen/vigila/vigia.py", "Vigia", "paso"),
             "nota": "Viene en el kit: una muestra cada <code>MUESTRA_S</code> y un registro <b>guardado</b> cada <code>VENTANA_S</code>. Un commit por minuto, no por muestra."}],
    comandos=[
        cmd("python3 mac/raiz_falsa.py ~/dojo-b8/raiz", L("p1 raiz"), "Arma un <code>/sys</code> y un <code>/proc</code> falsos con la forma de la Nano en 5 W, e imprime su <code>boot_id</code> (falso)."),
        cmd(P_UNA, UNA, f"REAL en tu Mac contra el <code>/sys</code> falso: no es la Jetson. Sin banda corriendo, <code>fps</code> y la imagen salen vacíos. El registro pesa {BYTES_UNA} B y <code>validar</code> dice ok."),
        cmd(SH("p1 jetson"), L("p1 jetson"), f"{MUESTRA}. Lo mismo, como lo verías en la Jetson con <code>vigia-una-vez.sh</code>: PMIC-Die siempre en 100 °C (es un valor fijo del driver: ninguna alerta lo mira)."),
        cmd(SH("p1 medidas"), L("p1 medidas"), "Los pesos BT.601 del gris y la nitidez como log10 de la varianza del laplaciano: esto es lo que tiene que ser igual en los dos lados."),
        cmd("sed -n '/^### imagen/,/^### historia/p' entrada/construir.txt", sed_n("entrada/construir.txt", "imagen", "historia"),
            f"La captura REAL de <code>mac/construir.sh</code> ({EQUIPO}): la imagen {IMAGEN} sobre {B7_IMG}, en {S_CONSTRUIR} s con la caché."),
    ],
    verifica="<code>verificar.py scripts</code> en verde: el código de la imagen es Python 3.6 y la imagen es la de la estación 7 más una capa.",
    ojo="El vigía solo <b>mira</b>: nunca cambia <code>nvpmodel</code>, la hora ni nada del equipo. Y nada de jalar métricas desde tu Mac: la Jetson empuja.",
    en_pagina={"conceptos": ["observabilidad", "push-pull", "agregar", "histograma"], "precalculos": ["cpu"]}))

G.append(dict(n=2, id="hora", titulo="La hora de origen, sin creerle al reloj de la Jetson",
    objetivo="Escribir desfase_por_arranque(), hora_real() y desfase_reloj(): la hora de verdad de cada registro y cada evento, por arranque, con el mínimo de lo que tardó en llegar.",
    conceptos=["hora-origen", "reloj"],
    explica="Cada registro trae tres horas. <code>hora</code>: el reloj de la Jetson, que sin internet ni pila puede estar mal por minutos o por años. <code>hora_mono</code>: los segundos desde que arrancó su kernel (el reloj <b>monotónico</b>), que no salta pero vuelve a 0 en cada arranque. <code>recibido</code>: la hora de tu Mac al llegar, que es buena (tu Mac tiene NTP) pero llega <b>tarde</b> si la red se cayó. "
            "Dentro de un mismo arranque (mismo <code>boot_id</code>), <code>recibido − hora_mono</code> = (la hora de tu Mac cuando arrancó ese kernel) + (lo que tardó en llegar). Lo que tardó nunca es negativo: la <b>llegada más rápida</b> es la que menos tardó. Así, el <b>desfase</b> de un arranque es el <b>mínimo</b> de esa resta, y la hora de origen es <code>hora_mono + desfase</code>. "
            "Los eventos de la estación 6 no traen <code>boot_id</code>: se agrupan por su <code>arranque</code> de la banda, que siempre cae dentro de un mismo boot. Y la hora de la Jetson no se tira: se compara con la reconstruida (<code>desfase_reloj()</code>), y eso es la alerta RelojMal.",
    codigo=[{"lang": "python", "path": "pipeline/hora.py", "code": funciones("pipeline/hora.py", ["desfase_por_arranque", "hora_real", "desfase_reloj"]),
             "nota": "Las tres son tuyas; leer los datos, agrupar y escribir <code>hora.json</code> viene hecho."}],
    comandos=[
        cmd("python3 pipeline/hora.py", L("p2 hora"), f"{CORRIDA}. <code>b:</code> son métricas por <code>boot_id</code>; <code>a:</code>, eventos por arranque de la banda. El arranque <code>545b7677</code> es el de después del corte de luz: su reloj está {RELOJ} s atrás."),
        cmd(f"{V} hora", L("p2 verificar"), "El check revisa también que <code>mac/puente.py</code> mande cada registro con tu <code>hora_real</code>."),
    ],
    verifica="<code>verificar.py hora</code> en verde: el desfase es el mínimo, la hora de origen sale del monotónico, el reloj malo se mide y el puente manda la hora de origen.",
    ojo="Nunca el promedio ni el máximo: el atraso de un corte de red movería todo el arranque. Y nunca la hora de la Jetson en una gráfica.",
    en_pagina={"conceptos": ["hora-origen", "reloj"], "precalculos": ["desfase"]}))

G.append(dict(n=3, id="registro", titulo="Lo que cuesta guardar: la microSD, el buffer y el regreso",
    objetivo="Escribir presupuesto(): cuánto escribe vigilar en la microSD, cuántos días aguanta un corte y cuántos lotes son un día de atraso.",
    conceptos=["downsampling"],
    explica=f"La Jetson escribe todo en una microSD, que se gasta con cada escritura. Lo que cuesta un registro no es lo que pesa (≈ 1.1 KB): cada commit de SQLite con <code>synchronous=FULL</code> escribe el WAL y hace fsync, y eso son ≈ 19 KB. <code>presupuesto()</code> pone las cuentas en un lugar: los registros al día, los MB escritos al día (y lo que serían guardando cada muestra), los días que aguanta <code>buffer.db</code> sin red (con los eventos de la estación 6, que pesan mucho más), los de la tabla de métricas sola, y cuántos lotes son un día de atraso. "
            "Los topes de <code>caso.env</code> están en MiB (× 1,048,576): se pasan a MB antes de dividir. "
            f"El enviador manda <b>primero los eventos</b> y después las métricas; si el disco se llena, se sacrifican métricas (adelgazando), nunca un evento sin enviar.",
    codigo=[{"lang": "python", "path": "pipeline/registro.py", "code": funciones("pipeline/registro.py", ["presupuesto"]),
             "nota": "<code>presupuesto()</code> es tuya; leer los bytes de los datos y de <code>entrada/mac-py36.txt</code> viene hecho."}],
    comandos=[
        cmd("python3 pipeline/registro.py", REG, f"Los bytes por registro salen de la corrida de MUESTRA (la mediana de 227); los escritos, de la captura REAL de <code>mac-py36.txt</code> (en la VM de Docker de tu Mac, no en la microSD)."),
        cont(SH("p3 escritura"), L("p3 escritura"), f"{CONTENEDOR}."),
        cmd(f"{V} registro", L("p3 verificar"), f"El check prueba tu <code>presupuesto()</code> con números redondos (1,100 B y 19,000 B): por eso dice 27.4 y no {MB_DIA}. También revisa que el vigía guarde uno por ventana y que el enviador mande primero los eventos."),
    ],
    verifica="<code>verificar.py registro</code> en verde: las cuentas con números conocidos, un registro por ventana y los eventos primero.",
    ojo="Los topes son MiB y las cuentas en MB: sin pasarlos, la tabla de métricas sale con 31.6 días en lugar de 33.1.",
    en_pagina={"conceptos": ["downsampling"], "precalculos": ["escrituras", "buffer", "atraso"]}))

G.append(dict(n=4, id="referencia", titulo="Contra qué se compara: la referencia",
    objetivo="Escribir medir_foto() y referencia_campo(): la referencia del entrenamiento (solo informa) y la de campo (las primeras 2 h de la banda, contra la que comparan las alertas).",
    conceptos=["medidas", "drift"],
    explica="Para decir que algo <b>cambió</b> hace falta un «antes». Hay dos, y no contestan lo mismo. La del <b>entrenamiento</b>: las fotos con las que se entrenó el modelo en la estación 4 de «Tu GPU en casa». <code>medir_foto()</code> les mide brillo y nitidez exactamente como la Jetson: el mismo preprocesado de la cámara y el mismo <code>medidas.py</code>. Son fotos de celular en tiendas: la cámara de la banda casi seguro se ve distinta desde el primer minuto, así que esta referencia solo <b>informa</b>. "
            f"La de <b>campo</b>: lo que vio tu banda las primeras {CASO['REF_CAMPO_H']} h después de instalar (o de cambiar de ranura en la estación 7), con al menos {CASO['REF_CAMPO_MIN_N']} productos. Contra esta comparan las alertas: «hoy contra los primeros días», no «la banda contra internet». "
            "<code>referencia_campo()</code> toma el rango desde que entró el modelo activo y suma, bin por bin, los histogramas de los registros y las cuentas de los eventos. Con menos productos, devuelve <code>None</code>: todavía no hay referencia y no se alerta.",
    codigo=[{"lang": "python", "path": "pipeline/referencia.py", "code": funciones("pipeline/referencia.py", ["medir_foto", "referencia_campo"]),
             "nota": "Las dos son tuyas; medir la carpeta de la estación 4 y escribir <code>referencia.json</code> viene hecho."}],
    comandos=[
        cmd("~/dojo-a4/.venv/bin/python pipeline/referencia.py --a4 ~/dojo-a4", L("p4 referencia-a4"), f"Con el Python de la estación 4 (numpy, Pillow y ONNX Runtime): mide de nuevo las {N_A4} fotos de entrenamiento, REAL en {EQUIPO}. La tasa de dudosos de {TASA_A4} es del modelo corto que se entrenó en la Mac, no del tuyo."),
        cmd("python3 pipeline/referencia.py", L("p4 referencia"), f"Sin <code>--a4</code> usa <code>mundo/referencia-a4.json</code>. La de campo sale de la corrida de MUESTRA: {CAMPO_N} productos y {CUADROS} cuadros medidos en 2 h."),
        cmd(f"{V} referencia", L("p4 verificar")),
    ],
    verifica="<code>verificar.py referencia</code> en verde: la de campo empieza con el modelo activo, <code>medir_foto()</code> usa las medidas de la Jetson y <code>referencia.json</code> guarda el sha256 del mismo <code>medidas.py</code>.",
    ojo="No escribas tu propia función de brillo «más simple»: si tu referencia mide distinto que la Jetson, el drift sube sin que cambie nada.",
    en_pagina={"conceptos": ["medidas", "drift"]}))

G.append(dict(n=5, id="drift", titulo="¿Cambiaron las imágenes o empeoró el modelo?",
    objetivo="Escribir psi(), z_dudosos() y evaluar(): por ventana de 60 min de hora de origen, el PSI de brillo, nitidez y confianza y la z de los dudosos, con «sin datos» si hay pocos productos.",
    conceptos=["psi", "error-estandar"],
    explica="Para comparar dos histogramas se pasan a <b>proporciones</b> (cuentas ÷ total) y se calcula el <b>PSI</b>: por cada bin, (p − q) × ln(p ÷ q), y se suman. Un bin vacío cuenta como <code>PSI_EPS</code>. Para los dudosos, la <b>z</b>: cuántos errores estándar está la tasa de la ventana arriba de la de referencia. "
            f"<code>evaluar()</code> decide en este orden: con menos de {CASO['DRIFT_MIN_N']} productos, «sin datos»; si el PSI de brillo o de nitidez pasa {CASO['PSI_ALERTA']}, «alerta» por <b>imágenes</b> (primero se arregla lo que ve la cámara, aunque el modelo también dude más); si las imágenes siguen igual y la z pasa {CASO['Z_ALERTA']}, «alerta» por <b>modelo</b>; si algún PSI pasa {CASO['PSI_AVISO']}, «aviso»; si no, «igual». "
            "Las ventanas son por hora de <b>origen</b>: lo que llegó tarde cae en su hora.",
    codigo=[{"lang": "python", "path": "pipeline/drift.py", "code": funciones("pipeline/drift.py", ["psi", "z_dudosos", "evaluar"]),
             "nota": "Las tres son tuyas; juntar las ventanas, el piso y <code>drift.md</code> vienen hechos."}],
    comandos=[
        cmd("python3 pipeline/drift.py", DR, f"{CORRIDA}. 10:00 es la hora de la luz baja (PSI de brillo {PSI_LUZ}: imágenes, aunque la z también subió a {Z_LUZ}); 11:00, la del modelo que duda más con las imágenes iguales (z {Z_MOD})."),
        cmd("head -30 drift.md", DMD, f"Junto a cada PSI, su piso: lo que daría por puro azar ({PISO} con ≈ 2,400 productos). La última columna es la distancia al entrenamiento: ≈ {ENT_NORMAL} con la luz normal. Contra esa referencia, la alerta estaría prendida todo el día."),
        cmd(f"{V} drift", L("p5 verificar")),
    ],
    verifica="<code>verificar.py drift</code> en verde: PSI y z con números conocidos, «sin datos» con menos de 400 productos, e imágenes antes que modelo.",
    ojo="Con pocos productos nunca «igual»: «sin datos». Y los cortes 0.1 y 0.25 son costumbre de los bancos, no una prueba: el piso dice qué tan lejos está cada número del azar.",
    en_pagina={"conceptos": ["psi", "error-estandar"], "precalculos": ["azar"]}))

G.append(dict(n=6, id="huecos", titulo="Los silencios y su causa",
    objetivo="Escribir silencios() y causa(): cada rato de más de 180 s sin llegar nada, y por qué: red, luz, proceso o la banda parada.",
    conceptos=["contador", "hora-origen"],
    explica=f"En vivo, tu Mac solo sabe «no llega nada» (la alerta Silencio). La causa se sabe <b>después</b>, cuando vuelve a llegar, mirando las horas de origen. <code>silencios()</code> busca, por hora de <b>llegada</b>, los pares de llegadas seguidas separadas por más de {CASO['SILENCIO_S']} s. <code>causa()</code> mira qué pasó en medio: "
            "<b>red</b> si hay registros con hora de origen dentro del silencio que llegaron después (la Jetson siguió midiendo, lo guardó y lo mandó: nada se perdió); <b>luz</b> si no hay nada dentro y el <code>boot_id</code> de antes y el de después son distintos (el equipo se apagó: lo de ese rato no existe); <b>proceso</b> si es el mismo <code>boot_id</code> (se cayó o reinició el contenedor); y <b>ventana</b> si solo callaron los eventos y las métricas siguieron llegando a tiempo con 0 productos (la banda estaba parada: no es una falla). "
            "Se revisan dos flujos: las métricas (una por minuto, pase lo que pase) y los eventos (uno por producto).",
    codigo=[{"lang": "python", "path": "pipeline/huecos.py", "code": funciones("pipeline/huecos.py", ["silencios", "causa"]),
             "nota": "Las dos son tuyas; leer, agrupar por flujo y escribir <code>huecos.md</code> viene hecho."}],
    comandos=[
        cmd("python3 pipeline/huecos.py", HU, f"{CORRIDA}. Están los cuatro: el corte de red de las 10:00, la banda parada de las 11:05, el corte de luz de las 11:20 y el reinicio del contenedor de las 11:35."),
        cmd("cat huecos.md", L("p6 md")),
        cmd(f"{V} huecos", L("p6 verificar")),
    ],
    verifica="<code>verificar.py huecos</code> en verde: silencios por hora de llegada, y red, luz, proceso y ventana bien distinguidos.",
    ojo="Un silencio se encuentra por la hora de <b>llegada</b> (es lo que ve tu Mac) y se explica por la de <b>origen</b>. Al revés, el corte de red no aparece: sus registros tienen horas de origen seguidas.",
    en_pagina={"conceptos": ["contador"]}))

G.append(dict(n=7, id="reglas", titulo="Las alertas: una causa, una alerta, probadas antes de prenderlas",
    objetivo="Escribir reglas.yml (Silencio, PuenteCaido, Watchdog, las de equipo y las de modelo, con su compuerta) y probarlas con promtool; ver la vigilancia completa correr en tu Mac.",
    conceptos=["remote-write", "out-of-order", "for-minimo", "inhibicion", "ausencia", "aprovisionado"],
    explica="Una <b>regla de alerta</b> es una consulta de PromQL que Prometheus evalúa cada 15 s; si da algo durante <code>for</code>, manda la alerta a <b>Alertmanager</b>, que la agrupa, decide a quién (por la etiqueta <code>familia</code>) y qué callar. Escribes tres familias: <b>red</b> (Silencio), <b>vigilancia</b> (PuenteCaido y Watchdog: vigilar al vigilante), <b>equipo</b> (Caliente, MemoriaBaja, RelojMal) y <b>modelo</b> (ImagenesCambiaron y ModeloEmpeoro). "
            "Cada alerta de equipo y de modelo lleva la <b>compuerta</b> <code>unless on(banda) (…lo que dispara Silencio…)</code>: con la red caída no gritan las que dependen de datos que no llegan. Sus grupos llevan <code>query_offset: 2m</code>: sus datos llegan un par de minutos tarde siempre. "
            "Las reglas se prueban <b>antes</b> de prenderlas con <code>promtool test rules</code>: series inventadas minuto a minuto y lo que debe disparar en cada momento (como en <code>c01-monitoreo</code>). promtool no evalúa la inhibición de Alertmanager: esa la prueba en vivo <code>mac/probar-vigila.sh</code>. "
            f"Esa prueba grande junta todo en contenedores de tu Mac: la banda, el vigía, el enviador, el receptor, el <b>puente</b> (remote write a mano), Prometheus v3.16.0, Alertmanager v0.35.1, Grafana 13.4.0 y el buzón, y corre 5 escenarios con los relojes a escala. {S_VIG} s, fallas 0. No es la Jetson.",
    codigo=[{"lang": "yaml", "path": "pipeline/reglas.yml", "code": REGLAS, "nota": "Tuyo. El esqueleto trae solo Caliente (sin compuerta) como ejemplo de la forma. Los números son los de <code>caso.env</code>."},
            {"lang": "yaml", "path": "pipeline/pruebas.yml", "code": PRUEBA_A, "nota": "Tuyo: la primera de las 6 pruebas. La red se cae con las imágenes cambiadas: Silencio sí, ImagenesCambiaron se calla (la compuerta)."},
            {"lang": "python", "path": "mac/puente.py", "code": funciones("mac/puente.py", ["serie", "write_request", "snappy_literales"], base=KIT),
             "nota": "Viene en el kit: remote write a mano. Las etiquetas ordenadas por nombre, las muestras de cada serie en orden de hora, y snappy de bloque con puros literales."}],
    comandos=[
        cmd(f"{V} reglas", L("p7 verificar"), "<code>verificar.py</code> usa promtool como evaluador: corre escenarios propios contra TUS reglas y revisa qué disparó. Con Docker apagado, lee <code>entrada/mac-reglas.txt</code>."),
        cmd(SH("p7 prometheus"), L("p7 prometheus"), "La ventana de atrasados y la retención van en el archivo (la bandera de retención está en desuso en v3.16.0). Prometheus jala solo de sí mismo y del puente, en tu Mac: nunca de la Jetson."),
        cmd(SH("p7 inhibicion"), L("p7 inhibicion"), "La segunda capa: Silencio calla a las de familia modelo y equipo de la misma banda."),
        cont("bash mac/vigilancia.sh probar-reglas && cat entrada/mac-reglas.txt", L("p7 promtool"), f"{PROMTOOL}. <code>probar-reglas</code> deja la captura en <code>entrada/mac-reglas.txt</code>."),
        cont(SH("p7 prueba-grande"), L("p7 prueba-grande"), f"{FALSOS}. Solo las líneas de resultado: los 5 escenarios, fallas 0, {S_VIG} s."),
        cont("sed -n '/^### c-luz/,/^### d-modelo-peor/p' entrada/mac-vigila.txt", sed_n("entrada/mac-vigila.txt", "c-luz", "d-modelo-peor"),
             f"{FALSOS}. La luz baja: ImagenesCambiaron en {T_LUZ} s (PSI de brillo {PSI_VIG}, z ≈ 0), sin ModeloEmpeoro; con la luz de vuelta se apaga en {T_LUZ_OFF} s, lo que tarda en limpiarse la ventana de drift (45 s a escala; 60 min en la bodega)."),
        cont("sed -n '/^### b-red-caida/,/^### e-corte-de-luz/p' entrada/mac-vigila.txt", sed_n("entrada/mac-vigila.txt", "b-red-caida", "e-corte-de-luz"),
             f"{FALSOS}. La red cortada: Silencio en {T_RED} s, ninguna de modelo (la compuerta), la inhibición calla una alerta de prueba de b1 y no la de b2, y al volver la red ({S_SIN_RED} s sin red) el atraso llega en {T_ATRASO} s con su hora de origen, dentro del hueco."),
        cont("sed -n '/^### e-corte-de-luz/,/^### f-disco-lleno/p' entrada/mac-vigila.txt", sed_n("entrada/mac-vigila.txt", "e-corte-de-luz", "f-disco-lleno"),
             f"{FALSOS}. El corte de luz: otro <code>boot_id</code> y el reloj 300 s atrás. La hora se reconstruye con el desfase de ese arranque y <code>dojo_reloj_desfase_seconds</code> marca {DESF_VIG} en {T_RELOJ} s; <code>huecos.py</code> dice «luz»."),
        cont(SH("p7 py36"), L("p7 py36"), f"{CONTENEDOR}. Solo las líneas de resultado: 27/27."),
    ],
    verifica="<code>verificar.py reglas vigila</code> en verde: 6 escenarios de promtool contra tus reglas, la inhibición en su lugar, la ventana de atrasados de 7 días y las pruebas grandes de la Mac en verde.",
    ojo="Una alerta de modelo sin compuerta grita cuando se cae la red; una ventana de drift más corta, cuando pasa una nube. Y ImagenesCambiaron sigue prendida ≈ 60 min después de arreglar la luz: es la ventana, no un error.",
    en_pagina={"conceptos": ["remote-write", "out-of-order", "for-minimo", "inhibicion", "ausencia", "aprovisionado"], "precalculos": ["ooo", "avisa"]}))

HOJA = [
    jet("m1 estacion7", "cp ~/dojo-b7/borde-ota/decision.json entrada/estacion7/",
        f"En tu Mac. Segundos. Copia la decisión de TU estación 7 (la de muestra se reemplaza): de ahí sale la imagen de abajo. Lo que deberías ver: nada (<code>cp</code> no imprime); después, <code>python3 verificar.py mundo</code> en verde con «la imagen de abajo: dojo/banda-ota:&lt;tu huella&gt;» (fuente: tu <code>decision.json</code>; en el kit, la MUESTRA <code>{B7_IMG.split(':')[1]}</code>).", donde="mac-jetson"),
    jet("m2 construir", "bash mac/contexto.sh && bash mac/construir.sh && bash mac/subir.sh",
        f"En tu Mac, con la imagen de la estación 7 en tu Docker y tu registro en el 5005. ≈ 1 min (en la Mac del kit, {S_CONSTRUIR} s de buildx con la caché). Lo que deberías ver (fuente: <code>entrada/construir.txt</code>, REAL): <code>capas_nuevas 1</code> y las de la estación 7 compartidas ({CAPAS_BASE} de {int(CAPAS_BASE) + 1} en el kit); <code>subir.sh</code> sube solo la capa nueva (≈ 100 KB, lo que pesa <code>imagen/vigila/</code>) y dice la línea para <code>jalar.sh</code>. Anótala.", donde="mac-jetson"),
    jet("m3 pruebas", "bash mac/probar-py36.sh && bash mac/probar-vigila.sh",
        f"En tu Mac, con Docker Desktop prendido, tu imagen construida y tu <code>pipeline/</code> de los pasos 2 a 7. ≈ 1 min + ≈ 12 min. Arrancan y borran contenedores y volúmenes <code>dojo-prueba-*</code> (puertos 9992–9997). Lo que deberías ver (fuente: las capturas REALES del kit): <code>ok 27/27</code> en <code>entrada/mac-py36.txt</code> y <code>fallas 0</code> en <code>entrada/mac-vigila.txt</code> (el kit tardó {S_VIG} s). Tus segundos cambian; los ✓ no deberían.", donde="mac-jetson"),
    jet("m4 receptor y vigilancia", "bash ~/dojo-b6/borde-offline/mac/receptor.sh parar; bash mac/receptor.sh arrancar && bash mac/vigilancia.sh arrancar && bash mac/vigilancia.sh estado",
        "En tu Mac. ≈ 1 min (la primera vez baja las imágenes de Prometheus, Alertmanager y Grafana). El receptor de esta estación reemplaza al de la 6 en el mismo puerto y la misma base: la Jetson no nota el cambio. Lo que deberías ver: el receptor en el 8765 con <code>/metricas</code>; Prometheus, Alertmanager y Grafana en <code>127.0.0.1:9982–9984</code>; en <code>### alertas</code>, Watchdog prendida; y en <code>python3 mac/buzon.py leer 5</code>, un latido por minuto (fuente: <code>alertmanager.yml</code>, <code>repeat_interval: 1m</code> en la ruta del latido).", donde="mac-jetson"),
    jet("m5 llevar", "bash mac/llevar.sh",
        "En tu Mac, con la Jetson en tu red. Segundos. Lo que deberías ver: los scripts de <code>jetson/</code> y <code>caso.env</code> en <code>jetson-dojo:~/dojo/vigila/</code> (fuente: <code>llevar.sh</code>).", donde="mac-jetson"),
    jet("j1 preparar", f"{SSH} 'bash ~/dojo/vigila/preparar.sh'",
        "En la Jetson. ≈ 10 s; no cambia nada. Lo que deberías ver (la forma está en <code>entrada/preparar.txt</code>, MUESTRA): las secciones <code>### estaciones</code> a <code>### fin</code>; en <code>### zonas</code>, AO-therm, CPU-therm, GPU-therm, PLL-therm, PMIC-Die (siempre 100000: valor fijo del driver, según los foros de NVIDIA) y thermal-fan-est; en <code>### reloj</code>, «System clock synchronized: no» si la bodega no tiene internet; y en 5 W, 2 núcleos en línea y la GPU a 640 MHz (guía de L4T 32.7.1). <b>Pega todo</b>: es la primera vez que se ve el <code>/sys</code> de verdad."),
    jet("j2 jalar", f"{SSH} 'bash ~/dojo/vigila/jalar.sh <ip-de-tu-mac>:5005/dojo/banda-vigila:<huella>'",
        "En la Jetson. Segundos: solo baja una capa. La línea exacta la dio <code>subir.sh</code>. Lo que deberías ver (MUESTRA en <code>entrada/jalar.txt</code>): todas las capas «Already exists» menos <b>una</b> «Pull complete» (fuente: <code>construir.txt</code>, 1 capa nueva)."),
    jet("j3 servicio", f"{SSH} 'bash ~/dojo/vigila/servicio.sh instalar'",
        "En la Jetson. ≈ 1–2 min (espera el HEALTHCHECK). Reinstala <code>banda</code> y <code>enviador</code> con la imagen nueva, con el <code>servicio.sh</code> de la estación 7. Lo que deberías ver: los dos «healthy» con <code>banda-vigila</code>; en <code>### supervisor</code>, «activa &lt;ranura&gt; &lt;versión&gt; · fase normal»; y en <code>### vigia</code>, el proceso <code>vigia.py --banda b1</code> y <code>vigia_banda.py</code> como hijo (fuente: la misma sección en <code>mac-vigila.txt</code>, REAL en contenedores de la Mac)."),
    jet("j4 vigia-una-vez", f"{SSH} 'bash ~/dojo/vigila/vigia-una-vez.sh'",
        f"En la Jetson. ≈ 2 s. Lo que deberías ver (MUESTRA en <code>entrada/vigia-una-vez.txt</code>): <code>### validar</code> ok, <code>### modo</code> «5W (sysfs)», <code>### imagen</code> con «n … errores 0 ms …» y un registro de ≈ 1.1 KB (fuente: <code>mac-py36.txt</code>, {BYTES_PY36} B, REAL en la Mac). <b>Anota los ms de <code>### imagen</code></b>: es lo que cuesta medir una imagen en tu Jetson. En la Mac fueron {MS} ms; la muestra pone 0.94, pero en el A57 puede ser bastante más (por verificar)."),
    jet("m6 hora y registro", "python3 pipeline/hora.py && python3 pipeline/registro.py",
        "En tu Mac, después de ≥ 10 min de banda (con <code>DOJO_RECIBIDO=~/dojo-b6/recibido/recibido.db</code> delante si el kit no lo encuentra solo). Segundos. Lo que deberías ver: un <code>boot_id</code> con atraso mediana ≈ 1 s y <code>reloj_jetson_s</code> ≈ 0 si tu Jetson tiene NTP (o su desfase real si no); un registro de ≈ 1.1 KB y ≈ 27 MB/día escritos (fuente: <code>mac-py36.txt</code>, medido en la VM de la Mac; la microSD puede escribir más, por verificar).", donde="mac-jetson"),
    jet("j5 estado", f"{SSH} 'bash ~/dojo/vigila/estado.sh'",
        "En la Jetson. Segundos. Lo que deberías ver (MUESTRA en <code>entrada/estado.txt</code>): los dos contenedores «healthy» con <code>banda-vigila</code>, en <code>### metricas</code> «registros N · sin_enviar 0» y en <code>### enviador</code> <code>\"atraso_metricas\": 0</code>. En <code>### logs_banda</code>, los FPS de la banda con el gancho: deberían seguir cerca de 18.8 (por verificar)."),
    jet("m7 referencia", "~/dojo-a4/.venv/bin/python pipeline/referencia.py --a4 ~/dojo-a4",
        f"En tu Mac, después de {CASO['REF_CAMPO_H']} h de banda. ≈ 1 min. Lo que deberías ver: la línea <code>campo …</code> con ≥ {CASO['REF_CAMPO_MIN_N']} productos (fuente: <code>referencia.py</code>) y, después del paso 5, la distancia al entrenamiento: un PSI de brillo alto contra la referencia del entrenamiento es normal, la cámara de la banda no es un celular (en la muestra, ≈ {ENT_NORMAL}).", donde="mac-jetson"),
    jet("j6 sin-red", "ssh -t jetson-dojo 'sudo -v && bash ~/dojo/vigila/sin-red.sh 20'",
        "En la Jetson. Pide <code>sudo</code> para <code>iptables</code>: <code>sudo -v</code> te pide tu contraseña al empezar, y por eso va <code>ssh -t</code> (sin una terminal, <code>sudo</code> no puede preguntarla). La regla se quita sola a los 20 min aunque se corte tu SSH: la quita un proceso de root que el script deja al empezar, porque el <code>sudo</code> de Ubuntu 18.04 recuerda tu contraseña solo 15 min y solo en esa terminal. 20 min. Lo que deberías ver (MUESTRA en <code>entrada/sin-red.txt</code>): en la Jetson, el atraso creciendo minuto a minuto; en tu Mac, Silencio en el buzón a los ≈ 4 min (180 s + <code>for: 1m</code>, fuente: tus <code>reglas.yml</code>) y ninguna de modelo ni de equipo; al volver, las métricas de esos 20 min en Grafana en su hora (no amontonadas) y <code>huecos.py</code> dice «red» (fuente: <code>mac-vigila.txt</code>, escenario b, REAL en contenedores de la Mac a escala)."),
    jet("j7 cambiar-luz", f"ssh -t jetson-dojo 'bash ~/dojo/vigila/cambiar-luz.sh'",
        "En la Jetson, y tú junto a la banda: el script marca con Enter cuándo cambiaste la luz y cuándo la regresaste. ≈ 30–40 min con la luz cambiada. Lo que deberías ver (MUESTRA en <code>entrada/cambiar-luz.txt</code>): el PSI de brillo pasa 0.25 y ImagenesCambiaron llega ≈ 12 min después de cambiar la luz (<code>query_offset</code> 2 min + <code>for: 10m</code>, fuente: tus <code>reglas.yml</code>), <b>no</b> ModeloEmpeoro; sigue prendida ≈ 60 min después de regresar la luz (la ventana de drift); <code>huecos.py</code> no ve nada (la banda no paró)."),
    jet("m8 drift, huecos y reglas", "python3 pipeline/drift.py && python3 pipeline/huecos.py && bash mac/vigilancia.sh probar-reglas && bash mac/vigilancia.sh recargar",
        "En tu Mac. Segundos. Lo que deberías ver: <code>drift.md</code> con la hora de la luz en «alerta» por imágenes; <code>huecos.md</code> con el silencio de j6 como «red»; SUCCESS de promtool (fuente: <code>mac-reglas.txt</code>, REAL); y «✓ recargado» con la ventana de atrasados de 7 d.", donde="mac-jetson"),
    jet("m9 traer y cerrar", "bash mac/traer.sh && python3 pipeline/vigila.py && python3 verificar.py",
        "En tu Mac, al final. Segundos. Lo que deberías ver: una línea por captura traída (las de muestra se van a <code>entrada/anteriores/</code>, nunca se borran), <code>vigila.py</code> con TUS números y <code>verificar.py</code> 11/11 con <code>capturas</code> sin «MUESTRA» y <code>decision.json</code> sin <code>\"muestra\": true</code> (fuente: <code>pipeline/vigila.py</code>).", donde="mac-jetson"),
]

G.append(dict(n=8, id="jetson", titulo="Con tu Jetson: la hoja de corrida, y lo que queda",
    objetivo="Correr vigila.py (decision.json, borde/vigila v1) con las muestras y, con tu equipo, la hoja de corrida de arriba abajo: la imagen, las pruebas, la vigilancia, la Jetson, un corte de red y un cambio de luz de verdad.",
    conceptos=["observabilidad"],
    explica="<code>pipeline/vigila.py</code> viene hecho: junta lo de los pasos 2 a 7 en <code>vigila.md</code> (lo que cuesta, el drift, los silencios y las reglas) y en <code>decision.json</code>: la imagen, la de la estación 7, dónde vive la vigilancia, la ventana de atrasados, la retención y el silencio. Con las MUESTRAS, la decisión dice <code>\"muestra\": true</code>. "
            "Con tu equipo va la <b>hoja de corrida</b>, en orden: la decisión de tu estación 7, la imagen y las pruebas de tu Mac, el receptor y la vigilancia, los scripts a la Jetson, la Jetson (revisar, jalar, el servicio, el vigía una vez), esperar 2 h de banda (la hora, el registro, el estado y la referencia de campo), 20 min sin red, la luz cambiada a mano, y traer las capturas. "
            "Cada comando dice en qué máquina va, cuánto tarda y lo que deberías ver, con su fuente. Lo que salga, pégalo en <code>kits/borde-vigila-solucion/corridas/jetson.log</code> con su encabezado (<code>### m1 estacion7</code>, …): con eso, esta página cambia las «Salida pendiente» por tus salidas.",
    codigo=[],
    comandos=[
        cmd(SH("p8 capturas"), L("p8 capturas"), "La primera línea de cada captura de la Jetson: las siete dicen «MUESTRA del kit»."),
        cmd("python3 pipeline/vigila.py", L("p8 vigila")),
        cmd("cat vigila.md", L("p8 md"), f"{CORRIDA}."),
        cmd(SH("p8 decision"), L("p8 decision"), "Una parte de <code>decision.json</code>."),
        cmd(V, L("p8 verificar"), "Con las MUESTRAS de la Jetson en <code>entrada/</code> (y lo REAL de la Mac): 11/11, y <code>listo</code> dice que es con muestras."),
        *HOJA,
        cmd(V, L("final"), "Lo mismo con las MUESTRAS, después de <code>mundo/reiniciar.py</code> y de volver a escribir los seis archivos (la ronda Construir solo, resuelta)."),
    ],
    verifica="<code>verificar.py</code> 11/11: la hora, el registro, la referencia, el drift, los huecos, las reglas, la vigilancia completa y <code>decision.json</code> lista.",
    ojo="En la Jetson, solo lo de esta estación: nada de <code>apt</code>, systemd, <code>daemon.json</code>, <code>timedatectl</code> ni <code>nvpmodel</code> (el vigía solo mira), nunca <code>docker stop banda</code>, y nunca borres <code>dojo-modelos</code>, <code>dojo-motores</code> ni <code>dojo-datos</code>. <code>sin-red.sh</code> es lo único que toca la red, y se quita solo. El corte de luz de verdad no está en la hoja: apagar en caliente arriesga la microSD, y la estación 6 ya lo probó.",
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
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas, <code>caso.env</code>, la imagen, la vigilancia y los scripts de la Mac y de la Jetson no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada función (el docstring de arriba de cada archivo). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu Mac, de un contenedor de tu Mac, de tu Jetson o de una muestra, y dicho cuál: un <code>/sys</code> falso en Docker no es la Jetson.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: Python, el caso con sus números, las copias de las estaciones 6 y 7 y la decisión de la 7.", "check": "mundo"},
        {"n": 2, "objetivo": "El código de la imagen y de la Jetson sano: Python 3.6, la imagen FROM la de la estación 7 con una capa, y la vigilancia que solo recibe.", "check": "scripts"},
        {"n": 3, "objetivo": "La hora de origen: el desfase por arranque, la hora real y lo que se equivoca el reloj de la Jetson.", "check": "hora", "pista": "Lo que tarda en llegar algo, ¿puede ser negativo? Entonces, ¿qué llegada dice mejor la hora del arranque?"},
        {"n": 4, "objetivo": "El presupuesto: lo que escribe la microSD, los días que aguanta el buffer y los lotes de un día de atraso.", "check": "registro", "pista": "¿En qué unidad están los topes de caso.env y en cuál haces las cuentas?"},
        {"n": 5, "objetivo": "La referencia: medir_foto() como la Jetson y la referencia de campo desde que entró el modelo activo.", "check": "referencia", "pista": "¿Desde cuándo cuenta «el principio» si la estación 7 cambió de ranura a media corrida?"},
        {"n": 6, "objetivo": "El drift: PSI y z con números conocidos, «sin datos» con pocos productos, e imágenes antes que modelo.", "check": "drift", "pista": "Si cambió la luz, el modelo también duda más. ¿Cuál alerta debería ver quien está de turno?"},
        {"n": 7, "objetivo": "Los silencios: por hora de llegada, con su causa (red, luz, proceso o ventana).", "check": "huecos", "pista": "¿Qué tiene que pasar dentro de un silencio para que sea la red y no la luz?"},
        {"n": 8, "objetivo": "Las reglas: 6 escenarios de promtool en verde contra tus reglas, con la compuerta, PuenteCaido y la inhibición en su lugar.", "check": "reglas", "pista": "Si el puente muere, ¿qué serie deja de existir y qué le pasa a Silencio?"},
        {"n": 9, "objetivo": "La vigilancia completa: Prometheus acepta lo atrasado y las pruebas grandes de la Mac en verde.", "check": "vigila"},
        {"n": 10, "objetivo": "Las capturas de la Jetson completas: el vigía valida en la Jetson y la banda corre con la imagen nueva.", "check": "capturas"},
        {"n": 11, "objetivo": "decision.json lista: la vigilancia, el drift, los silencios y lo que cuesta.", "check": "listo"},
    ],
}


# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, arreglo):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(SH(f"{id_} confirma", PROBAR_F), F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check, seccion="sintoma"):
    return "«" + num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} {seccion}")) + "»"


RECONSTRUIR = "Como el cambio es de <code>imagen/vigila/</code>, en la Jetson haría falta reconstruir la imagen (<code>bash mac/contexto.sh && bash mac/construir.sh && bash mac/subir.sh</code>) y jalarla otra vez."
RECARGAR = "y <code>bash mac/vigilancia.sh recargar</code> (corre promtool y amtool antes de recargar, y revisa que Prometheus leyó el archivo nuevo)"
e["fallas"] = [
    falla("hora-de-llegada", "hora-origen", "hora",
          f"<code>verificar.py</code> dice: {sint('hora-de-llegada', 'hora')}",
          ["el reloj de la Jetson se fue después de un corte de luz", "el puente manda cada registro con la hora a la que llegó a la Mac", "hora.py calcula mal el desfase del arranque"],
          "Regresar <code>f[\"hora_real\"] = hora.hora_real(f, dm, \"boot_id\")</code> en <code>mac/puente.py</code> y reiniciar el puente (<code>bash mac/vigilancia.sh parar && bash mac/vigilancia.sh arrancar</code>). Con la hora de llegada casi no se nota con la red bien (llega en segundos); con un corte de 2 h, las 120 muestras de esas 2 h se amontonan en el minuto en que volvió la red: la gráfica muestra un hueco y un pico, el drift de esa hora cae en la ventana equivocada, y lo que ya entró a Prometheus con la hora mala ahí se queda. La hora de origen sale de tu <code>hora.py</code>: el monotónico más el desfase de su arranque."),
    falla("pull-a-la-jetson", "push-pull", "scripts",
          f"<code>verificar.py</code> dice: {sint('pull-a-la-jetson', 'scripts')}",
          ["Prometheus no alcanza el puente de la Mac", "alguien agregó un job que jala las métricas directo de la Jetson", "la Jetson cambió de IP"],
          f"Quitar el job <code>jetson</code> (el que jala de <code>192.168.1.50:9100</code>) de <code>mac/vigilancia/prometheus.yml</code> {RECARGAR}. El modelo pull supone que el objetivo está siempre alcanzable: con la red caída cada scrape falla y lo de ese rato no existe (un scrape fallido es un hueco para siempre). Y la Jetson no tiene IP fija ni puertos abiertos hacia la Mac. Por eso aquí todo empuja: la Jetson guarda en <code>buffer.db</code>, el enviador lo manda cuando puede y el puente lo escribe con su hora de origen."),
    falla("sin-inhibir", "inhibicion", "reglas",
          f"<code>verificar.py</code> dice: {sint('sin-inhibir', 'reglas')}",
          ["tus reglas perdieron la compuerta", "Alertmanager ya no calla a las de modelo y equipo cuando la banda está en silencio", "la ruta de la familia modelo cambió de buzón"],
          f"Regresar el bloque <code>inhibit_rules</code> (Silencio calla a <code>familia=~\"modelo|equipo\"</code>, <code>equal: [banda]</code>) al final de <code>mac/vigilancia/alertmanager.yml</code> {RECARGAR}. Tus reglas ya traen la compuerta en PromQL, que promtool prueba; la inhibición es la segunda capa: cubre las alertas que alguien agregue mañana sin compuerta. Sin ella, cuando se cae la red llegan juntas Silencio, ImagenesCambiaron y RelojMal, y quien está de turno busca tres problemas cuando es uno (la red): las alertas que gritan de más se dejan de leer."),
    falla("sin-minimo", "psi", "mundo",
          f"<code>verificar.py</code> dice: {sint('sin-minimo', 'mundo')}",
          ["la cámara de la banda cambió", "el drift se calcula con cualquier número de productos", "la referencia de campo es demasiado chica"],
          f"Regresar <code>DRIFT_MIN_N=400</code> en <code>caso.env</code> (y reiniciar el puente, que lo lee al arrancar). Con 16 bins y pocos productos, el PSI sale alto por puro azar: sin ningún cambio vale en promedio ≈ 15 × (1/n + 1/m), ≈ {AZ30} con 30 productos y ≈ {AZ400} con 400; con 3, casi todos los bins quedan vacíos y el PSI sale enorme. Cada hora de poco movimiento (el arranque del turno, la comida) dispararía ImagenesCambiaron: una falsa alarma que enseña a ignorar la alerta. Con menos de <code>DRIFT_MIN_N</code>, «sin datos», nunca «igual» ni «alerta»."),
    falla("medidas-distintas", "medidas", "referencia",
          f"<code>verificar.py</code> dice: {sint('medidas-distintas', 'referencia')}",
          ["la referencia del entrenamiento se midió con otras fotos", "la Jetson calcula el gris con otros pesos que la referencia", "el preprocesado de la cámara cambió en la estación 3"],
          f"Regresar <code>g += PESOS_GRIS[c] * (x[c] * desv[c] + media[c])</code> en <code>gris()</code> de <code>imagen/vigila/medidas.py</code>: el sha256 vuelve a ser el que guarda <code>referencia.json</code>. {RECONSTRUIR} Con un promedio simple, el brillo de la Jetson ya no es el mismo número que el de la referencia (un producto verde da otro brillo) y el PSI sube sin que cambie nada en la banda. Las dos medidas tienen que ser exactamente el mismo código: es el <i>training-serving skew</i> (Google, «Rules of Machine Learning», regla 29)."),
    falla("metricas-antes", "downsampling", "registro",
          f"<code>verificar.py</code> dice: {sint('metricas-antes', 'registro')}",
          ["el enviador se atora con los lotes de eventos", "el enviador manda las métricas antes que los eventos", "el receptor rechaza las métricas"],
          f"En <code>vuelta()</code> de <code>imagen/vigila/enviador_vigila.py</code>, poner primero <code>n, mas = Base.vuelta(self)</code> (los eventos y las fotos, la vuelta de la estación 6 tal cual) y después las métricas. {RECONSTRUIR} Al volver la red con un día de atraso son {LOTES_M} lotes de métricas contra {mil(LOTES_E)} de eventos: con la red mala de la bodega, el tiempo se va en lo que menos importa y, si se vuelve a caer, lo que quedó sin mandar son las decisiones de la banda. Las métricas sirven para vigilar; los eventos son el trabajo."),
    falla("sin-ooo", "out-of-order", "vigila",
          f"<code>verificar.py</code> dice: {sint('sin-ooo', 'vigila')}",
          ["el puente manda horas en el futuro", "Prometheus ya no acepta datos atrasados", "la retención de Prometheus es muy corta"],
          f"Regresar <code>out_of_order_time_window: 7d</code> bajo <code>storage: tsdb:</code> en <code>mac/vigilancia/prometheus.yml</code> {RECARGAR}. Sin la ventana, Prometheus solo acepta muestras más nuevas que la última de cada serie: lo que llega tarde después de un corte se rechaza entero (400, «out of bounds»; el puente lo cuenta en <code>dojo_puente_rechazadas_total</code>) y el hueco queda en las gráficas para siempre, aunque los datos estuvieron a salvo en <code>buffer.db</code> todo el tiempo (y siguen en <code>recibido.db</code>)."),
    falla("fsync-por-muestra", "agregar", "registro",
          f"<code>verificar.py</code> dice: {sint('fsync-por-muestra', 'registro')}",
          ["el reloj del vigía va más rápido", "el vigía guarda cada muestra en lugar de un registro por minuto", "MUESTRA_S cambió en caso.env"],
          f"Regresar <code>if t >= self.proxima_ventana and self.muestras:</code> en <code>Vigia.paso()</code> de <code>imagen/vigila/vigia.py</code>. {RECONSTRUIR} Cada guardado es un commit con <code>synchronous=FULL</code>: ≈ {round(int(ESC) / 1000)} KB escritos. 8,640 al día son ≈ {MB_MUESTRA} MB contra {MB_DIA}, en una microSD con ciclos de escritura contados. Perder hasta 59 s de métricas en un corte de luz es aceptable: el registro siguiente dice que hubo un corte (otro <code>boot_id</code>) y <code>huecos.py</code> lo explica."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Un vigía dentro de la banda que mide el equipo y lo que ve la cámara y guarda un registro por minuto, no uno por muestra.",
    "Todo empuja desde la Jetson (buffer, enviador, receptor, puente) y los eventos van antes que las métricas.",
    "La hora de origen de cada registro, reconstruida con el monotónico y la llegada más rápida, sin creerle al reloj de la Jetson.",
    "Prometheus que acepta lo atrasado en su hora (remote write y una ventana de 7 días) y Grafana con el tablero en archivos.",
    "El drift contra la referencia de campo: imágenes antes que modelo, con su piso y «sin datos» con pocos productos.",
    "Los silencios explicados: red, luz, proceso o la banda parada.",
    "Alertas probadas con promtool, con compuerta e inhibición (una causa, una alerta) y alguien que vigila al vigilante.",
    "decision.json (borde/vigila v1): la rama completa, de la cámara a la vigilancia.",
]

e["repaso"] = {
    "memo": "<b>Lo que no ves se vigila con lo que te manda, y en la hora en que pasó.</b> El vigía mide cada 10 s y guarda un registro por minuto (la microSD); el enviador empuja primero los eventos y después las métricas; el puente pone la hora de origen (monotónico + la llegada más rápida, por arranque) y escribe por remote write en un Prometheus que acepta lo atrasado. "
            "El drift compara contra la referencia de campo, no contra el entrenamiento: PSI de brillo y nitidez con su piso y un mínimo de 400 productos, y z de los dudosos; imágenes antes que modelo. "
            "Los silencios se ven en vivo y se explican después. Las alertas se prueban con promtool, llevan compuerta e inhibición para que una causa sea una alerta, y Watchdog y PuenteCaido vigilan al vigilante.",
    "trampa": "Lo que parece cierto y no lo es: que Prometheus puede jalar de un equipo detrás de una red que se cae, que la hora de la Jetson sirve, que la hora de llegada es la buena porque la Mac tiene NTP, que el promedio del atraso da la hora, que guardar cada muestra no cuesta nada, que las métricas deben ir primero porque son chiquitas, que el PSI es 0 si nada cambió, que 0.1 y 0.25 son una prueba estadística, que se puede comparar contra el entrenamiento, que un promedio simple da el mismo brillo, que «duda más» es «se equivoca más», que sin alertas todo está bien, y que una alerta que sigue prendida una hora después de arreglar la luz es un error.",
    "entrevista": [
        {"q": "Tienes modelos corriendo en equipos de campo con una red que se cae. ¿Cómo los monitoreas?", "a": "Empujando, no jalando. Un scrape fallido es un hueco para siempre, y el equipo no tiene IP fija. En el equipo, un proceso mide y guarda en un buffer local (un registro por minuto, por la tarjeta), un enviador lo manda cuando hay red, primero los eventos del negocio y después las métricas, y del lado del servidor se escribe por remote write con la hora de origen en un Prometheus con ventana de datos atrasados. Es lo que hacen Prometheus Agent mode o Grafana Alloy."},
        {"q": "El reloj del equipo no es confiable. ¿Cómo sabes a qué hora pasó cada cosa?", "a": "Con el reloj monotónico, que no salta pero vuelve a cero en cada arranque, y la hora de llegada al servidor, que es buena pero llega tarde. Por arranque del kernel (boot_id), llegada menos monotónico es el desfase más lo que tardó; lo que tardó nunca es negativo, así que el mínimo es la mejor estimación del desfase, como el filtro de NTP. El error es lo que tardó la llegada más rápida más la deriva del cristal. La hora del equipo solo se compara, como alerta."},
        {"q": "¿Cómo detectas drift en un modelo de visión sin etiquetas en producción?", "a": "Separo dos preguntas. ¿Cambió lo que entra? Histogramas de bins fijos de brillo y nitidez medidos con el mismo código que la referencia, y PSI por ventana contra una referencia de campo, no contra el entrenamiento, con un mínimo de muestras porque el PSI de azar vale (B − 1)(1/n + 1/m). ¿Decide peor con lo mismo? La tasa de baja confianza con su z. Si cambió la entrada, alerto eso primero. Y digo que 0.1 y 0.25 son costumbre, no una prueba."},
        {"q": "Se cae la red y te llegan cinco alertas. ¿Qué cambiarías?", "a": "Que una causa sea una alerta. Las alertas que dependen de datos que no llegan llevan una compuerta en la propia consulta (unless el silencio de esa banda), que puedo probar con promtool, y además una regla de inhibición en Alertmanager por si alguien agrega una sin compuerta. Y vigilo al vigilante: una alerta si el puente desaparece (absent, porque sin la serie el silencio nunca dispara) y un Watchdog siempre prendido."},
        {"q": "Una alerta de drift se quedó prendida una hora después de que arreglaron la luz. ¿Es un bug?", "a": "No necesariamente: el drift se calcula sobre una ventana de 60 minutos, y mientras la ventana tenga la hora mala, sigue alto. Es el precio de una ventana que no da falsas alarmas con cada nube. Lo explico en la alerta, y si la operación lo necesita, agrego una ventana corta solo para decir «ya se ve normal» sin apagar la larga."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/borde-vigila/CLAUDE.md",
    "guiado": "content/estaciones/borde-vigila/prompts/guiado.md",
    "solo": "content/estaciones/borde-vigila/prompts/solo.md",
    "romper_ayuda": "content/estaciones/borde-vigila/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/borde-vigila/prompts/romper-solo.md",
}

texto = json.dumps(e, ensure_ascii=False, indent=2) + "\n"
for prohibido in ("/private/tmp", "/var/folders", "/Users/", "claude-501", "scratchpad", "<repo>", "[código", "b8p"):
    assert prohibido not in texto, prohibido
assert not re.search(r"\b" + re.escape(USUARIO) + r"\b", texto), "el usuario de la máquina de prueba"
assert not re.search(r"host 192\b", texto), "el nombre de la Mac de prueba"
assert len(SECCIONES_JETSON) == len(set(SECCIONES_JETSON)), SECCIONES_JETSON
(APP / "content/estaciones/borde-vigila.json").write_text(texto)
pendientes = [x for g in G for x in g["comandos"] if x["donde"] in ("jetson", "mac-jetson", "propia") and x["salida"] is None]
print("ok", len(texto), "· salidas pendientes del equipo:", len(pendientes), "·", ", ".join(SECCIONES_JETSON))
