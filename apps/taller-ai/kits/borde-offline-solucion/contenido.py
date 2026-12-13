"""Arma content/estaciones/borde-offline.json con las salidas reales de probar.sh, probar-fallas.sh y probar-jetson.sh.

    bash probar.sh /ruta/b6 && bash probar-fallas.sh /ruta/b6     # deja /ruta/b6.log y /ruta/b6-fallas.log (sin Docker)
    bash probar-jetson.sh /ruta/b6-py36.log                       # Docker en la Mac, ≈ 10 min (deja también reales/)
    python3 contenido.py /ruta/b6                                 # lee /ruta/b6.log, /ruta/b6-fallas.log y /ruta/b6-py36.log

Los logs no viven en el repo (como en la estación 5): se pasan por la carpeta. Los de la corrida con la que se escribió la página
están en la carpeta de notas de la sesión como b6-probar.log, b6-probar-fallas.log y b6-probar-py36.log, así que ahí se corre
`python3 contenido.py "<notas>/b6-probar"`. Lo que la página muestra de las capturas del kit (entrada/*.txt) se lee del kit
mismo con sed_n(), que hace lo mismo que el `sed -n '/^### a/,/^### b/p'` que dice el comando.

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs (o de una captura del kit, con el
comando que la imprime), el código de cada paso sale de los archivos de esta solución o del kit, y las cifras del texto se leen
de los logs con num(). Tres clases de salida, y la página dice cuál es cuál:

- REAL de la Mac («donde: mac»): lo que corrió con el Python de la Mac (verificar.py, pipeline/, las cuentas).
- REAL en un contenedor de la Mac («donde: contenedor»): lo que corrió con Python 3.6.9 y SQLite 3.22.0 (los de la Jetson) en
  la imagen de la estación y en dojo-camara-py36:jp46, y el receptor en python:3.6-slim, con mac/probar-py36.sh (2026-12-13,
  Mac con chip M4, Docker Desktop 29.2.0). Es real, pero no es la Jetson: sin cámara, GPU, microSD, ext4 ni systemd.
- MUESTRA de la Jetson: las capturas de entrada/ que el kit trae de la Jetson (preparar, jalar, servicio, sin-red, antes y
  después del corte, disco lleno). Forma exacta, números del laboratorio; el texto lo dice.
- Lo de la Jetson del dueño («donde: jetson» o «mac-jetson»): sale de corridas/jetson.log o queda null («Salida pendiente»)
  hasta que el dueño corra la hoja de la fase B6. Nunca se inventa.

Rutas: los logs ya vienen sin rutas de la máquina de prueba (probar.sh corre con rutas relativas y probar-jetson.sh limpia las
suyas); limpia() cambia lo que quede (la carpeta de prueba, el home, el usuario) y la carpeta de salida de probar-jetson.sh
(<repo>/…/reales) por la que vería la persona (~/dojo-b6/borde-offline/entrada). Al final se revisa que no quede ninguna.
"""
import ast
import getpass
import json
import re
import sys
from pathlib import Path

if len(sys.argv) < 2:
    sys.exit("uso: python3 contenido.py <carpeta de probar.sh>   (lee <carpeta>.log, <carpeta>-fallas.log y <carpeta>-py36.log)")
CARPETA = Path(sys.argv[1])
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-offline"
APP = SOL.parent.parent
RUTA = str(CARPETA)
USUARIO = getpass.getuser()


def limpia(t: str) -> str:
    """Las rutas de las pruebas y el usuario de la máquina de prueba, como los vería la persona (ver el docstring)."""
    t = t.replace("<repo>/apps/taller-ai/kits/borde-offline-solucion/reales", "~/dojo-b6/borde-offline/entrada")
    t = re.sub(r"/private/tmp/claude-\d+/[\w./-]+", "~/dojo-b6/tmp", t)
    t = re.sub(r"/var/folders/[\w/]+?/T/tmp\.\w+", "$T", t)
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    return re.sub(r"\b" + re.escape(USUARIO) + r"\b", "tu-usuario", t)


def leer_log(sufijo: str) -> str:
    p = Path(f"{CARPETA}{sufijo}.log")
    if not p.exists():
        sys.exit(f"no está {p}")
    return limpia(p.read_text())


LOG, LOGF, LOGJ = leer_log(""), leer_log("-fallas"), leer_log("-py36")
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
    """Lo que corrió con Python 3.6 en un contenedor de la Mac (mac/probar-py36.sh): REAL, pero nunca es la Jetson."""
    return cmd(code_, salida, nota, donde="contenedor")


# La corrida en la Jetson del dueño: corridas/jetson.log, con una sección «### nombre» por comando (las de la hoja de la fase B6).
# Mientras no exista, o falte una sección, ese comando queda con salida null («Salida pendiente» en la página). Nunca se inventa.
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


def metodos(rel: str, clase: str, nombres: list, base: Path = KIT) -> str:
    """Solo esos métodos de la clase, en su orden, con su sangría."""
    src = code(rel, base)
    lineas = src.splitlines()
    cl = next(n for n in ast.parse(src).body if isinstance(n, ast.ClassDef) and n.name == clase)
    partes = ["\n".join(lineas[n.lineno - 1:n.end_lineno]) for n in cl.body if isinstance(n, ast.FunctionDef) and n.name in nombres]
    assert len(partes) == len(nombres), (rel, clase, nombres)
    return f"class {clase}(object):\n    ...\n\n" + "\n\n".join(partes)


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
assert CASO["SQLITE_SYNC"] == "FULL" and CASO["PERDIDOS_LUZ_MAX"] == "1" and CASO["PERDIDOS_MAX"] == "0" and CASO["VIDEO_MBPS"] == "4", CASO
assert CASO["PUERTO_RECEPTOR"] == "8765" and CASO["SIN_RED_S"] == "300" and CASO["DISCO_PRUEBA_MB"] == "64" and CASO["RESERVA_ARCHIVO_MB"] == "1", CASO
assert CASO["LOTE"] == "50" and CASO["ESPERA_MAX_S"] == "60" and CASO["VACIAR_MAX_S"] == "120" and CASO["ARRANQUE_MAX_S"] == "180", CASO
assert CASO["BUFFER_MAX_MB"] == "500" and CASO["FOTO_MAX_HORA"] == "60" and CASO["FOTO_KB"] == "8" and CASO["ARGUS_ESPERA_S"] == "60", CASO

# ---------------------------------------------------------------- el equipo y las versiones (REAL)
CONSTRUIR = kit_txt("entrada/construir.txt")
DOCKER_MAC = num(r"docker_servidor ([\d.]+)", CONSTRUIR)
MACOS, CHIP = num(r"macOS (\d+) en un (M\d)", kit_txt("README.md")), num(r"macOS \d+ en un (M\d)", kit_txt("README.md"))
EQUIPO = f"una Mac con chip {CHIP} (macOS {MACOS}, Docker Desktop {DOCKER_MAC}), el 2026-12-13"
LADOS = sed_n("entrada/mac-py36.txt", "lados", "pruebas")
PY_J, SQL_J = num(r"jetson_imagen python ([\d.]+) sqlite ([\d.]+)", LADOS), num(r"jetson_imagen python [\d.]+ sqlite ([\d.]+)", LADOS)
PY_R, SQL_R = num(r"receptor python ([\d.]+) sqlite", LADOS), num(r"receptor python [\d.]+ sqlite ([\d.]+)", LADOS)
assert (PY_J, SQL_J) == ("3.6.9", "3.22.0"), (PY_J, SQL_J)
PY_MAC = num(r"Python ([\d.]+)", L("p0 python"))
CONTENEDOR = f"REAL en un contenedor de tu Mac, no en la Jetson: Python {PY_J} y SQLite {SQL_J} (los de JetPack 4.6.1) en la imagen de la estación, con la fuente sintética y sin cámara ni GPU; lo corrió <code>mac/probar-py36.sh</code> en {EQUIPO}"
MUESTRA = "MUESTRA del kit: la forma exacta de la captura de una Jetson, con números del laboratorio, no de ninguna Jetson"

# ---------------------------------------------------------------- las cifras (REALES de la Mac y MUESTRAS, de los logs)
BYTES = L("pc bytes")
EV_DIA = num(r"= ([\d,]+)\n", BYTES)
JB = num(r"un evento \(JSON, REAL de tu Mac\): (\d+) B", BYTES)
EV_MB = num(r"(\d+(?:\.\d+)?) MB/día\n", BYTES)
VIDEO_MB, VIDEO_GB, VECES = num(r"([\d,]+) MB/día = [\d.]+ GB", BYTES), num(r"MB/día = ([\d.]+) GB", BYTES), num(r"→ ([\d,]+) veces más", BYTES)
FOTOS_DIA, FOTOS_MB = num(r"= (\d+) × \d+ KB", BYTES), num(r"KB = ([\d.]+) MB/día", BYTES)
ESC = L("pc escrituras")
B_EV, COMMITS = num(r"bytes_por_evento\s+(\d+)", ESC), num(r"commits_por_s\s+(\d+)", ESC)
BASE_EV = num(r"base_bytes_por_evento\s+(\d+)", ESC)
ESC_DIA, AMPL = num(r"→ ([\d,]+) MB/día escritos", ESC), num(r"JSON útil \((\d+)×\)", ESC)
BUF_DIA, DIAS_BUF = num(r"la base crece (\d+) MB/día", ESC), num(r"aguantan ([\d.]+) días", ESC)
LOTES = L("pc lotes")
LOTE50_S = num(r"lote de 50: .*?= (\d+) s", LOTES)
CU = json.loads(L("p3 cuentas"))
assert CU["eventos_dia"] == int(EV_DIA.replace(",", "")) and CU["veces"] == int(VECES.replace(",", "")) and str(CU["dias_buffer"]) == DIAS_BUF, CU
DIAS_FOTOS = CU["dias_fotos"]
CAPAS = L("p2 construir")
CAPAS_BASE, CAPAS_NUEVAS = num(r"capas_base (\d+)", CAPAS), num(r"capas_nuevas (\d+)", CAPAS)
S_CONSTRUIR = num(r"### segundos\n([\d.]+)", CONSTRUIR)
ARR = L("p2 arranque")
assert "codigo 8" in ARR and "codigo 3" in ARR, ARR
HEALTHY_MAC = num(r"\n([\d.]+),running,healthy", sed_n("entrada/mac-servicio.txt", "espera", "inspect"))
HEALTHY_J = num(r"\n([\d.]+),running,healthy", L("p2 servicio"))
SEG = L("p2 seguridad")
assert "token_no_ascii 401" in SEG and "cuerpo_enorme 413" in SEG and "otra_red_con_token 403" in SEG and "token_en_env 0" in SEG, SEG
MACRED = L("p4 mac-red")
RED_CORTE, RED_VACIAR = num(r"corte_s ([\d.]+)", MACRED), num(r"vaciar_s ([\d.]+)", MACRED)
MD4 = L("p4 md")
MAC_ATRASO = num(r"## mac-red \(REAL\).*?atraso máximo (\d+) eventos", MD4)
MAC_GUARD, MAC_RECIB, MAC_DUP = num(r"## mac-red \(REAL\).*?guardó (\d+) eventos", MD4), num(r"## mac-red \(REAL\).*?la Mac recibió (\d+)", MD4), num(r"## mac-red \(REAL\).*?duplicados ignorados (\d+)", MD4)
M_CORTE, M_VACIAR, M_ATRASO = num(r"## sin-red \(MUESTRA.*?Corte de ([\d.]+) s", MD4), num(r"## sin-red \(MUESTRA.*?vació en ([\d.]+) s", MD4), num(r"## sin-red \(MUESTRA.*?atraso máximo (\d+)", MD4)
M_B_EV, M_ESC_DIA = num(r"bytes_por_evento (\d+)", L("p4 linea")), num(r"mb_dia (\d+)", L("p4 linea"))
KILL = L("p4 kill")
DUP_KILL = num(r"la Mac ya tenía (\d+) de este lote", KILL)
assert "reinicio_enviador si" in KILL, KILL
M5 = L("p5 mac")
RONDAS = len(re.findall(r"integrity_check ok", num(r"### kill_escrituras\n(.*?)### despues", M5)))
assert RONDAS == 5 and "despues_de_docker_kill exited exit=137" in M5 and "reinicio_banda si" in M5, M5
M_BOOT = num(r"desde_boot_s=([\d.]+)", L("p5 contenedores"))
M6 = L("p6 mac")
D_LLENAR, D_PRIMER = num(r"### tiempos\nllenar_s ([\d.]+)", M6), num(r"### tiempos\n.*?primer_perdido_s ([\d.]+)", M6)
D_PERD, D_PERD_ENV = num(r"### tiempos\n.*?perdidos_al_llenarse (\d+)", M6), num(r"### tiempos\n.*?perdidos_con_enviador (\d+)", M6)
assert "tracebacks 0" in M6 and "estado_banda running" in M6, M6
M_PERD = num(r"perdidos_al_llenarse (\d+)", L("p6 logs"))
DEC = L("p7 decision")
IMAGEN, BASE_B5 = num(r'"imagen": "([^"]+)"', DEC), num(r'"base_b5": "([^"]+)"', DEC)
HUELLA = IMAGEN.split(":")[1]
assert "10/10 en verde" in L("p7 verificar") and "10/10 en verde" in L("solo verificar") and "21/21" in LOGJ, "verificar"
FINAL_PY36 = num(r"(salud_sin_token 200 .*?)\n", LOGJ)

# Notas que se repiten
REAL_MAC = f"REAL, de {EQUIPO}"


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "offline", "patron": "edge", "rama": "borde", "etapa": "orquestacion", "num": 6,
    "titulo": "Sin internet: la banda que no pierde nada", "nav": "Sin internet",
    "pregunta": "La bodega no tiene internet confiable. ¿Cómo se entera tu Mac de cada producto revisado sin mandar video, sin perder ni "
                "duplicar nada cuando se va la red, se va la luz o se llena la microSD, y sin abrirle la puerta a nadie más de tu red?",
    "version": "2026-12-13",
}

e["mapa"] = {
    "resumen": "Hasta la estación 5 la banda decide en la Jetson, dentro de su contenedor, y nadie más se entera. Aquí cada producto decidido se vuelve un <b>evento</b>: un JSON chico con el veredicto, la confianza, el modelo y la hora, que se <b>guarda primero</b> en un buffer SQLite en la microSD y <b>se manda después</b> a tu Mac, cuando hay red. "
               "Dos contenedores de la misma imagen: <code>banda</code> (decide y guarda) y <code>enviador</code> (manda, reintenta y confirma). Los dos con <code>--restart unless-stopped</code>, para que vuelvan solos después de un corte de luz. En tu Mac, un <b>receptor</b> que guarda cada evento una sola vez aunque llegue repetido, con un token y solo desde tu red local. "
               "Lo pruebas rompiéndolo tres veces: desconectas la red, cortas la luz y llenas un disco de prueba. "
               "En tu Mac escribes cuatro funciones: <code>cuentas()</code>, <code>entrega()</code>, <code>cortes()</code> y <code>disco()</code>, y <code>offline.py</code> deja la <code>decision.json</code> de las estaciones 7 y 8. "
               f"<b>Dónde corre:</b> el buffer, el enviador y el receptor se probaron <b>de verdad</b> con Python {PY_J} y SQLite {SQL_J} (los de la Jetson) en contenedores de tu Mac, con la red cortada, procesos muertos y un disco lleno. La cámara, un corte de luz de verdad y la microSD solo pasan en la Jetson: mientras no traigas lo tuyo, el kit trae <b>muestras</b> del laboratorio con la forma exacta de una captura real, y sus números no son de ninguna Jetson.",
    "entra": [
        "la Jetson Nano 4 GB de las estaciones 1 a 5: JetPack 4.6.1 (Python 3.6.9, SQLite 3.22.0, Docker 20.10), <code>ssh jetson-dojo</code>, la cámara en CAM0 y fuente de barril (vas a desconectarla)",
        "de la estación 5: la imagen <code>dojo/banda:&lt;huella&gt;</code> en tu Mac y en la Jetson, el volumen <code>dojo-motores</code> con el engine, tu registro en el puerto 5005 y su <code>decision.json</code> (el <code>docker run</code> de la banda, sin <code>--restart</code>: se dejó para aquí)",
        "en tu Mac: Docker Desktop, y la Mac y la Jetson en la misma red local",
    ],
    "sale": [
        "en la Jetson: <code>banda</code> y <code>enviador</code> corriendo con <code>--restart unless-stopped</code>, el volumen <code>dojo-datos</code> con <code>buffer.db</code> y las fotos dudosas, y <code>~/dojo/offline/capturas/</code>",
        "en tu Mac: el receptor en <code>http://&lt;tu IP&gt;:8765</code>, con lo recibido en <code>~/dojo-b6/recibido/</code> (la base y las fotos dudosas) y el token en <code>~/dojo-b6/secretos/</code>",
        "<code>pipeline/entrega.py</code>, <code>cortes.py</code> y <code>disco.py</code> → <code>entrega.md</code>, <code>cortes.md</code> y <code>disco.md</code>: lo que pasó en cada corte, con números",
        "<code>pipeline/offline.py</code> → <code>offline.md</code> y <code>decision.json</code> (<code>borde/offline v1</code>): lo que se llevan la estación 7 (las fotos dudosas para reentrenar) y la 8 (el mismo buffer para las métricas)",
    ],
    "escala": [
        {"que": "Lo que viaja", "ref": f"un producto cada {CASO['SEG_PRODUCTO']} s, 24 horas: {EV_DIA} eventos al día; el video a {CASO['VIDEO_MBPS']} Mb/s serían {VIDEO_GB} GB",
         "taller": f"eventos de {JB} B (REAL, en tu Mac): {EV_MB} MB al día, {VECES} veces menos que el video"},
        {"que": "Sin red", "ref": f"aguantar al menos {CASO['DIAS_MIN']} día de eventos si se cae la red, sin perder ninguno",
         "taller": f"un corte de {RED_CORTE} s en tu Mac (REAL): {MAC_ATRASO} eventos de atraso, vaciados en {RED_VACIAR} s, 0 perdidos; el buffer aguanta {DIAS_BUF} días"},
        {"que": "Sin luz", "ref": f"la banda vuelve sola, sin que nadie entre por SSH, y pierde a lo más el evento en curso",
         "taller": f"en tu Mac, {RONDAS} veces <code>docker kill</code> a media escritura: <code>integrity_check</code> ok las {RONDAS} (REAL); el corte de verdad, en la Jetson (la muestra: arriba a los {M_BOOT} s)"},
        {"que": "Disco lleno", "ref": "la banda sigue decidiendo aunque la microSD se llene",
         "taller": f"un disco de 16 MB en tu Mac (REAL): lleno en {D_LLENAR} s, {mil(D_PERD)} eventos perdidos como huecos, la banda corriendo y 0 errores"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de escribir nada, las cuentas de servilleta: cuánto viaja si mandas eventos y cuánto si mandaras video, cuántas fotos dudosas caben, cuántos días aguanta el buffer sin red, cuánto tarda en vaciarse el atraso, cuánto se escribe de verdad en la microSD por cada evento, y qué pasaría con commits por lotes. "
             "Cada una en la bodega (con los números del caso) y en tu equipo (con lo REAL de tu Mac, y dice cuándo es una muestra).",
    "cuentas": [
        {"id": "bytes", "pregunta": "¿Cuánto viaja al día si mandas eventos, y cuánto si mandaras el video?",
         "formula": "eventos al día = horas × 3600 ÷ segundos por producto; × lo que pesa un evento. El video: megabits por segundo × 10⁶ ÷ 8 × segundos del día",
         "ref": {"cuenta": f"una banda, un producto cada {CASO['SEG_PRODUCTO']} s, 24 h; el video de 1280 × 720 a 30 FPS en H.264 a {CASO['VIDEO_MBPS']} Mb/s (el valor de fábrica del codificador de la Jetson)", "valor": f"{EV_DIA} eventos; el video, {VIDEO_GB} GB al día"},
         "taller": {"cuenta": f"un evento de {JB} B: el JSON que guardó el buffer en tu Mac (REAL)", "valor": f"{EV_MB} MB al día: {VECES} veces menos que el video"},
         "decide": "Se mandan eventos. La Jetson ya vio el video y ya decidió: mandarlo sería pagar la red para que la Mac vea otra vez lo mismo. De los productos dudosos viaja una foto chica, con tope.",
         "conceptos": ["evento"],
         "comprueba": cmd(PY("pc bytes"), BYTES, f"En tu Mac. El evento sale de <code>entrada/mac-py36.txt</code> ({CONTENEDOR.split(';')[0]}); lo demás, de <code>caso.env</code>.")},
        {"id": "escrituras", "pregunta": "¿Cuánto se escribe de verdad en la microSD por cada evento?",
         "formula": "bytes que llegaron al disco ÷ eventos guardados (un commit por evento); × eventos al día. Contra lo que pesa el JSON",
         "ref": {"cuenta": "la revisión de hechos de la estación midió ≈ 9.9 KB de WAL por evento con SQLite 3.22, un commit por evento y sin AUTOINCREMENT (≈ 14 KB con él)", "valor": "≈ 570 MB al día solo de WAL, contra 17–21 MB de JSON (eventos de 300–370 B): ≈ 30 veces"},
         "taller": {"cuenta": f"este buffer, medido en tu Mac (REAL, SQLite {SQL_J} en un contenedor): {mil(B_EV)} B escritos por evento de {JB} B", "valor": f"{ESC_DIA} MB al día: {AMPL} veces el JSON. En la Jetson, por medir (la muestra dice {mil(M_B_EV)} B)"},
         "decide": "Es el precio de no perder nada en un corte: la página de la tabla, la del índice, el marco del WAL y un fsync por commit. Una microSD aguanta un número finito de escrituras (no hay cifra con fuente para las de consumo): por eso se mide en la Jetson y, si el ritmo sube, se agrupan commits.",
         "conceptos": ["wal", "fsync"],
         "comprueba": cmd(PY("pc escrituras"), ESC, f"En tu Mac, con la sección <code>### escrituras</code> de <code>entrada/mac-py36.txt</code>: 2000 commits con SQLite {SQL_J} y FULL en un contenedor de tu Mac (REAL, {EQUIPO}). Se mide con <code>/proc/self/io</code> (lo que el proceso mandó al disco): el WAL y también los checkpoints que pasan sus páginas a la base, por eso sale más que el WAL solo. El disco es el de la máquina virtual de Docker, no una microSD.")},
        {"id": "lotes", "pregunta": "¿Y si se hiciera un commit cada N eventos en lugar de uno por evento?",
         "formula": "un corte de luz se lleva hasta N eventos = N × segundos por producto de banda sin registro; las escrituras bajan, pero no N veces (las páginas de la tabla y del índice se escriben igual)",
         "ref": {"cuenta": f"un producto cada {CASO['SEG_PRODUCTO']} s", "valor": f"un lote de 50: hasta {LOTE50_S} s de banda sin registro en cada corte"},
         "taller": {"cuenta": "un commit por evento (decisión de la estación, sin el dueño)", "valor": f"un corte se lleva a lo más el evento en curso (PERDIDOS_LUZ_MAX = {CASO['PERDIDOS_LUZ_MAX']})"},
         "decide": "A 0.67 eventos por segundo, un commit por evento se paga. Si el ritmo subiera mucho, commits cada 1–2 s: se pierden a lo más esos segundos en un corte.",
         "conceptos": ["transaccion"],
         "comprueba": cmd(PY("pc lotes"), LOTES, "En tu Mac, con <code>caso.env</code>.")},
        {"id": "fotos", "pregunta": "¿Cuántas fotos dudosas viajan al día, y cuántos días caben en la Jetson?",
         "formula": "fotos al día = tope por hora × horas; × lo que pesa una. Días que caben = el tope en disco ÷ MB al día",
         "ref": {"cuenta": f"un JPEG de 224 × 224 a calidad 85 pesa 4.7–10.9 KB (medido con dos fotos ajenas al caso: por medir con la cámara); tope de {CASO['FOTO_MAX_HORA']} por hora", "valor": f"{mil(FOTOS_DIA)} fotos ≈ {FOTOS_MB} MB al día"},
         "taller": {"cuenta": f"1 de cada {CASO['FOTO_CADA']} candidatas, hasta {CASO['FOTO_MAX_HORA']} por hora y {CASO['FOTOS_MAX_MB']} MB en disco, de {CASO['FOTO_KB']} KB [supuestos]", "valor": f"{DIAS_FOTOS} días al tope"},
         "decide": "Con tope por hora y en disco, un día malo (todo dudoso) no llena la microSD de fotos ni la red. La estación 7 recibe una muestra de lo que la banda duda, no todo.",
         "conceptos": ["evento", "store-forward"],
         "confirma": "el paso 3 (<code>cuentas()</code>)"},
        {"id": "buffer", "pregunta": "¿Cuántos días aguanta el buffer si la red no vuelve?",
         "formula": "lo que crece la base por evento × eventos al día; el tope del buffer ÷ eso",
         "ref": {"cuenta": "el caso de la rama: «1 día de eventos guardados si se cae la red» (DIAS_MIN)", "valor": f"al menos {CASO['DIAS_MIN']} día"},
         "taller": {"cuenta": f"la base crece {BASE_EV} B por evento (REAL: con el índice y las páginas; el JSON son {JB}) → {BUF_DIA} MB al día; tope de {CASO['BUFFER_MAX_MB']} MB [supuesto]", "valor": f"{DIAS_BUF} días"},
         "decide": "Sobra. El tope del buffer no es para guardar más días: es para que el buffer nunca llene el disco del sistema (Docker, los logs y Linux también escriben en la microSD).",
         "conceptos": ["store-forward"],
         "confirma": "el paso 3 (<code>cuentas()</code>)"},
        {"id": "vaciar", "pregunta": "Cuando vuelve la red después de 5 minutos, ¿cuánto tarda en vaciarse el atraso?",
         "formula": "atraso = segundos sin red ÷ segundos por producto; vaciar ≈ lo que le falte a la espera del enviador (hasta ESPERA_MAX_S) + atraso ÷ LOTE vueltas, sin esperar entre vueltas mientras haya atraso",
         "ref": {"cuenta": f"{CASO['SIN_RED_S']} s sin red, lotes de {CASO['LOTE']}, espera de hasta {CASO['ESPERA_MAX_S']} s", "valor": f"200 eventos = 4 lotes; lo que más pesa es la espera (hasta {CASO['ESPERA_MAX_S']} s). Tope: {CASO['VACIAR_MAX_S']} s (VACIAR_MAX_S)"},
         "taller": {"cuenta": f"en tu Mac (REAL): {RED_CORTE} s sin red con la fuente sintética 10 veces más rápida que la banda", "valor": f"{MAC_ATRASO} de atraso, vaciados en {RED_VACIAR} s. La muestra de la Jetson: {M_ATRASO} en {M_VACIAR} s"},
         "decide": "Si vaciar tardara más que el tope, el atraso crecería más rápido de lo que baja: se sube LOTE o se baja ESPERA_MAX_S. Esperar hasta 60 s entre intentos es lo que evita que diez bandas golpeen la Mac cada segundo.",
         "conceptos": ["backoff"],
         "confirma": "el paso 4 (<code>entrega()</code>)"},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("evento", "Evento contra video", "event vs. video stream",
      "Un evento es un mensaje chico que dice qué pasó: este producto, este veredicto, esta confianza, a esta hora. El video es el flujo completo de cuadros, 30 por segundo, pase algo o no.",
      "El acta de una junta contra la grabación de la junta: el acta cabe en una hoja y dice lo que se decidió; la grabación pesa gigas y alguien tiene que volver a verla.",
      f"Un evento pesa {JB} B (REAL); el video a {CASO['VIDEO_MBPS']} Mb/s, {VIDEO_GB} GB al día. Cada evento lleva su id, la banda, el arranque, el <code>seq</code>, la hora, el modelo y el engine: lo que la estación 7 y la 8 necesitan saber.",
      "Creer que sin video no hay con qué revisar ni reentrenar: para eso viaja una foto chica de los dudosos, con tope por hora y en disco."),
    c("store-forward", "Guardar y reenviar, y el buffer", "store-and-forward, local buffer",
      "Guardar y reenviar es escribir primero cada evento en el disco del dispositivo y mandarlo después, cuando haya red. El buffer es ese lugar intermedio: aquí, una base SQLite en la microSD.",
      "El buzón de la esquina: echas la carta aunque el cartero no pase hoy; cuando pasa, se las lleva todas, en orden.",
      "La banda decide y guarda; otro proceso, el enviador, en su propio contenedor, manda. Si se va la red o el enviador truena, la banda ni se entera: sigue guardando. Los dos comparten el volumen <code>dojo-datos</code> (el mismo disco del mismo equipo: así SQLite sí puede compartir la base).",
      "Mandar directo desde la banda y «guardar solo si falla»: el evento que iba en camino cuando se fue la red no queda en ningún lado."),
    c("transaccion", "Transacción y commit", "transaction, commit",
      "Una transacción es un grupo de cambios a la base que pasa completo o no pasa. Empieza con BEGIN y termina con COMMIT; hasta el commit nada es definitivo, y si algo falla, ROLLBACK lo deshace.",
      "Una transferencia en el banco: el cargo y el abono van juntos. Nunca queda el dinero fuera de una cuenta sin llegar a la otra.",
      f"Cada evento es su propia transacción (<code>BEGIN IMMEDIATE</code> … <code>COMMIT</code>): la fila del evento y la de su foto entran juntas. Un corte de luz se lleva a lo más el evento cuyo commit no terminó (PERDIDOS_LUZ_MAX = {CASO['PERDIDOS_LUZ_MAX']}).",
      "Agrupar muchos eventos en una transacción «para escribir menos» sin decir el costo: un corte se lleva todos los del grupo (precálculo de los lotes)."),
    c("wal", "WAL y synchronous", "write-ahead log (WAL), PRAGMA synchronous",
      "En modo WAL, SQLite anota cada commit al final de un archivo aparte (el -wal) y después lo pasa a la base. synchronous dice cuánto espera a que eso llegue al disco: FULL, NORMAL u OFF.",
      "La libreta del mesero: anota cada orden al momento y después la pasa a la cuenta. FULL es esperar a que la tinta se seque antes de decir «anotado».",
      "WAL deja que la banda escriba mientras el enviador lee. La tabla de la documentación de SQLite, en WAL: FULL es durable; NORMAL no corrompe, pero un commit puede deshacerse en un corte; OFF puede corromper. Por eso FULL, aunque escribe más (precálculo de las escrituras).",
      "Bajar a NORMAL u OFF «porque fsync es lento en una microSD»: el costo de FULL se paga en escrituras; el de OFF, en una base que puede no abrir (una de las fallas)."),
    c("fsync", "fsync y el caché de páginas", "fsync, page cache",
      "Cuando un programa escribe, Linux guarda los bytes en memoria (el caché de páginas) y los baja al disco después, cuando puede. fsync obliga a bajarlos ya, y no regresa hasta que el disco los tiene.",
      "Dejar una carta en la bandeja de salida de la oficina contra ir al correo y esperar el sello.",
      "Sin fsync, un corte de luz se lleva lo que estaba en memoria aunque el programa ya «lo escribió». ext4 baja lo pendiente cada ≈ 5 s: esos segundos son los que se pierden. SQLite con FULL hace un fsync del WAL por commit; las fotos, el suyo antes de renombrarse.",
      "Probar un corte con <code>docker kill</code> en la Mac y creer que probaste un corte de luz: muere el proceso, pero el caché de la máquina sobrevive. Por eso <code>mac-corte.txt</code> no es un corte de luz."),
    c("atomica", "Escritura atómica", "atomic write (temp file, fsync, rename)",
      "Escribir a un temporal en la misma carpeta, fsync, renombrarlo al nombre bueno (rename) y fsync de la carpeta. El nombre bueno solo aparece cuando el archivo está completo y en el disco.",
      "Servir el plato hasta que está terminado: nadie se come uno a medias.",
      "Las fotos dudosas se escriben así, y antes que la fila de su evento: un corte nunca deja una fila que apunta a una foto a medias. Lo que sobre (un <code>.tmp</code> suelto, una foto sin fila) se borra al abrir el buffer.",
      "El temporal en <code>/tmp</code> y el destino en <code>/datos</code>: rename no cruza de un sistema de archivos a otro. Y renombrar sin fsync antes: el rename queda en el journal de ext4 y el contenido no (una de las fallas)."),
    c("idempotencia", "Idempotencia y llave idempotente", "idempotency, idempotency key",
      "Una operación es idempotente si hacerla dos veces deja lo mismo que hacerla una. La llave idempotente es el id con el que el receptor reconoce un mensaje repetido y lo ignora.",
      "El folio de una factura: si te llega dos veces la misma, el folio te dice que ya la pagaste.",
      "El id nace cuando el evento se <b>guarda</b> (<code>&lt;banda&gt;-&lt;arranque8&gt;-&lt;seq&gt;</code>), no cuando se manda: cada reenvío lleva el mismo id y la Mac hace <code>INSERT OR IGNORE</code>. SQLite 3.22, el de la Jetson, no tiene UPSERT (llegó en 3.24); <code>INSERT OR IGNORE</code> sí.",
      "Poner el id al mandar: cada reenvío sería un producto nuevo para las estaciones 7 y 8 (una de las fallas)."),
    c("al-menos-una-vez", "Al menos una vez, exactamente una vez, y la confirmación", "at-least-once vs. exactly-once delivery, acknowledgment (ack)",
      "Al menos una vez: nada se pierde, pero algo puede llegar repetido. Exactamente una vez es lo que se quiere y la red sola no lo da. La confirmación (ack) es el «ya lo tengo» del receptor.",
      "Mandar un mensaje que no muestra «entregado»: lo vuelves a mandar por si acaso; quien lo recibe ve dos iguales y sabe que es uno.",
      f"El enviador marca «enviado» solo lo que la Mac confirmó. Si muere entre el «ya lo tengo» de la Mac y marcar, el lote sale otra vez: REAL en tu Mac, {DUP_KILL} «duplicados ignorados». Al menos una vez + id idempotente = una vez efectiva. La documentación de Apache Kafka lo dice así: «At least once—Messages are never lost but may be redelivered».",
      "Prometer «exactamente una vez» sin un id estable: los reintentos, que son los que evitan perder, son los mismos que duplican."),
    c("backoff", "Espera creciente con jitter, y el atraso", "exponential backoff with jitter, backlog",
      "Tras una falla, esperar 1 s, luego 2, 4, 8… hasta un tope, y multiplicar cada espera por un número al azar (jitter). El atraso (backlog) es lo guardado que todavía falta mandar.",
      "Llamar a alguien que no contesta: no marcas cada segundo, esperas cada vez más. Y si diez personas llaman, mejor que no sea todas al mismo segundo.",
      f"El enviador espera 1, 2, 4… hasta {CASO['ESPERA_MAX_S']} s (ESPERA_MAX_S), por un factor entre 0.5 y 1. Si la Mac contesta 401 o 403 se detiene con <code>### alto</code>: reintentar no arregla un token malo. Con atraso, manda lote tras lote sin esperar.",
      "Atrapar solo <code>URLError</code>: en Python 3.6 el timeout de lectura es <code>socket.timeout</code>, que no lo es, y el enviador moriría en el primer timeout."),
    c("seq", "seq y los huecos", "sequence number, gaps",
      "seq es un contador que la banda pone a cada evento, 1, 2, 3…, desde que arranca. Si la Mac tiene el 7 y el 9 pero no el 8, hay un hueco: un evento que existió y no llegó.",
      "Los boletos foliados de una rifa: si falta el 8, sabes que falta, aunque no sepas qué decía.",
      "El seq se asigna <b>antes</b> de guardar: un evento que no cupo en el disco deja un hueco que la Mac ve (<code>GET /resumen</code>). No se usa el AUTOINCREMENT de SQLite: no promete números seguidos y escribe más.",
      "Contar solo lo que llegó: sin seq, un evento perdido es invisible. Y lo que no se ve ni con seq: el último evento antes de un corte de luz (el arranque siguiente empieza otro conteo, con otro id de arranque)."),
    c("restart", "Política de reinicio de Docker", "restart policy (--restart unless-stopped)",
      "La política de reinicio le dice a Docker qué hacer cuando un contenedor se detiene: no (nada), on-failure (si salió con error), always, o unless-stopped (siempre, salvo que alguien lo haya parado a mano).",
      "El despertador con «repetir todos los días»: suena solo cada mañana, hasta que tú lo apagas a propósito.",
      "Con <code>unless-stopped</code>, Docker arranca banda y enviador cuando arranca Docker (con la Jetson) y cuando el proceso sale ≠ 0, con espera creciente (0.1, 0.2, 0.4… hasta 60 s). <code>on-failure</code> no sirve aquí: después de un corte el contenedor queda con código 0 y no vuelve.",
      "Probar el reinicio con <code>docker kill</code>: Docker lo cuenta como «parado a mano» y no vuelve, ni al reiniciar la Jetson (REAL en tu Mac). Se prueba matando el proceso por dentro: <code>docker exec … kill -9</code>."),
    c("systemd", "systemd y docker.service", "systemd, docker.service unit",
      "systemd es el programa que arranca los servicios de Linux al prender el equipo, en orden. docker.service es el de Docker: si está «enabled», Docker arranca solo con la Jetson, y con él sus contenedores.",
      "El encargado que abre la bodega cada mañana: prende las luces y luego las bandas, en ese orden.",
      "El paquete de Docker de Ubuntu 18.04 lo deja habilitado; <code>preparar.sh</code> lo revisa. Un fallo al <b>crear</b> el contenedor durante el arranque no se reintenta: por eso todo «todavía no está listo» (el socket de la cámara, el engine) es una salida ≠ 0 dentro de <code>servicio.py</code>, nunca un error de <code>docker run</code>.",
      "Usar <code>--restart</code> y además una unidad de systemd para el mismo contenedor: los dos se pelean por él (la documentación de Docker dice no combinarlos)."),
    c("argus", "El socket de la cámara al arrancar", "nvargus-daemon socket, bind mount",
      "La cámara CSI se usa a través de nvargus-daemon, un servicio de la Jetson que abre un socket (un archivo para que dos procesos hablen) en /tmp/argus_socket. El contenedor tiene que verlo.",
      "La ventanilla de la cámara: si llegas antes de que abran, no hay a quién pedirle la foto; esperas un rato o regresas después.",
      f"Se monta la carpeta (<code>-v /tmp:/tmp</code>), no el archivo: si la banda arranca antes que <code>nvargus-daemon</code>, montar un archivo que no existe hace que Docker cree un <b>directorio</b> con ese nombre. <code>servicio.py</code> espera el socket hasta {CASO['ARGUS_ESPERA_S']} s y, si no llega, sale con 8 para que Docker reintente (REAL en tu Mac).",
      "Copiar el <code>-v /tmp/argus_socket:/tmp/argus_socket</code> de la estación 5 a un servicio que arranca solo: funciona a mano y falla después de un corte."),
    c("microsd", "El journal de ext4 y la microSD", "ext4 journal, SD card power loss",
      "ext4, el sistema de archivos de la Jetson, anota sus cambios en un journal antes de hacerlos: tras un corte se repara solo. Pero la microSD tiene su propio controlador, y ese puede fallar en un corte.",
      "La bitácora de un barco: con ella se sabe dónde se quedó. Si el casco se daña, la bitácora no lo repara.",
      "La SD Association pone la pérdida de energía mientras se escribe entre las causas de datos perdidos en una tarjeta; en SSD, que usan el mismo tipo de controlador, un estudio de USENIX FAST '13 vio fallas raras en 13 de 15 equipos. El software hace su parte (WAL, FULL, escritura atómica); lo demás es hardware: microSD industriales con protección contra cortes, o una UPS chica.",
      "Creer que «ext4 con journal» quiere decir «no se pierde nada»: protege el sistema de archivos, no los datos que no se bajaron ni la tarjeta misma."),
    c("reloj", "El reloj sin NTP ni pila", "RTC, NTP, monotonic clock",
      "La hora de la Jetson viene de NTP (por internet) o de su reloj de hardware (RTC), que sin pila se borra al cortar la luz. Un reloj monotónico solo cuenta segundos desde que arrancó: nunca salta.",
      "El reloj de pared que se para cuando se va la luz contra un cronómetro que echaste a andar al llegar: el cronómetro no sabe la hora, pero no miente sobre cuánto pasó.",
      "La Nano no trae pila en el RTC y la bodega no tiene NTP: después de un corte, la hora puede ser la de la última sincronización (días atrás). Cada evento lleva <code>hora_mono</code> y su <code>arranque</code>, la Mac anota su propia hora de llegada, y los tiempos de esta estación se miden con <code>/proc/uptime</code>.",
      "Medir «del arranque a la banda arriba» restando horas de reloj: si NTP llega a la mitad, la resta sale negativa o de horas."),
    c("disco-lleno", "Disco lleno y la reserva", "ENOSPC, SQLITE_FULL, reserve file",
      "Con el disco lleno, escribir un archivo falla con ENOSPC («No space left on device») y SQLite con «database or disk is full». Y en SQLite borrar también escribe: el WAL crece para anotar el borrado.",
      "Un clóset tan lleno que, para sacar algo, primero tienes que abrir la puerta, y la puerta ya no abre: por eso se deja un hueco vacío a propósito.",
      f"El buffer guarda una reserva de {CASO['RESERVA_ARCHIVO_MB']} MB que suelta al primer «no cabe»; luego borra fotos ya enviadas y lo enviado más viejo, en lotes de {CASO['PURGA_LOTE']}. Las fotos se pausan antes; un evento solo se pierde si nada alcanza, y deja hueco. El tope del buffer es <code>max_page_count</code>, puesto en cada apertura (no se guarda en el archivo).",
      "Dejar que el error suba y que Docker reinicie: el disco sigue lleno, la banda truena otra vez y mientras tanto no decide (una de las fallas)."),
    c("token", "Token Bearer en un archivo de solo lectura", "bearer token, read-only secret file",
      "Un token es una contraseña larga al azar que el enviador manda en cada petición (Authorization: Bearer …). «Bearer» quiere decir «el portador»: quien lo trae, pasa. No dice quién eres.",
      "La pulsera de un concierto: en la puerta no preguntan tu nombre, solo miran la pulsera. Si alguien te la quita, entra él.",
      "Lo crea <code>mac/token.sh</code> (32 bytes al azar, permisos 600, nunca se imprime) y entra al enviador como archivo de solo lectura (<code>--mount …,readonly</code>). Una variable de entorno sale en <code>docker inspect</code> y en los volcados de error. La Mac lo compara con <code>hmac.compare_digest</code> sobre bytes: tarda lo mismo acierte o no.",
      "Pasarlo con <code>-e</code> «como las demás variables» (una de las fallas), o pegarlo en un chat para pedir ayuda: si pasa, se cambia con <code>bash mac/token.sh --nuevo</code> y <code>--llevar</code>."),
    c("red-local", "Solo la red local, y HTTP en claro", "private addresses (RFC 1918), plaintext HTTP, firewall",
      "Las direcciones privadas (RFC 1918: 10/8, 172.16/12 y 192.168/16) son las de redes de casa y de oficina: no se alcanzan desde internet. El receptor solo acepta esas y escucha en la IP de tu Mac.",
      "El interfón de un edificio: suena desde la puerta de abajo, no desde la calle de al lado.",
      "El riesgo, en claro: el receptor habla HTTP sin cifrar. Alguien en tu misma red (tu misma Wi-Fi) puede leer el token y meter eventos y <b>fotos falsas</b>, y esas fotos alimentan el reentrenamiento de la estación 7. Lo que cambia en una bodega de verdad: firmar cada cuerpo con HMAC (el token ya no viaja) o TLS. Y nada de abrir puertos en el router.",
      "Usar <code>is_private</code> de Python como «red local»: también acepta 127/8, 169.254/16 y redes de documentación (una de las fallas). Y escuchar en 0.0.0.0: abre el puerto en cualquier red a la que se conecte tu Mac (el receptor se niega)."),
]

# ---------------------------------------------------------------- mundo
e["mundo"] = {
    "resumen": "El kit tiene cuatro partes. <b>La imagen</b> (<code>imagen/</code>): un <code>Dockerfile</code> que parte de la imagen de la estación 5 y le pone una sola capa, <code>imagen/offline/</code>, con el evento, el buffer, la banda, el enviador y <code>servicio.py</code> (el punto de entrada de los dos contenedores). "
               "<b>Para tu Mac</b> (<code>mac/</code>): construir y subir la imagen, el token, el receptor, la ida y la vuelta con la Jetson, y <code>probar-py36.sh</code>, que prueba todo con Python 3.6 en Docker. "
               "<b>Para la Jetson</b> (<code>jetson/</code>, bash y Python 3.6, en <code>~/dojo/offline/</code>): revisar, jalar, instalar el servicio y las tres pruebas de romper. "
               "<b>Lo que escribes</b> (<code>pipeline/</code>) y las capturas de <code>entrada/</code>: las de la Mac son <b>REALES</b>; las de la Jetson, <b>muestras</b> del laboratorio con la forma exacta de las reales, más 3 variantes que salen mal a propósito.",
    "trae": [
        {"que": "imagen/Dockerfile y imagen/offline/", "detalle": "<code>FROM</code> la imagen de la estación 5 y una sola <code>COPY</code> (una capa de KB), <code>VOLUME /datos</code>, un <code>HEALTHCHECK</code> sin <code>--start-interval</code> (Docker 20.10). <code>evento.py</code> (los campos y el id), <code>buffer.py</code> (SQLite en WAL con FULL, la escritura atómica, la reserva, la purga), <code>banda.py</code> (cámara o fuente sintética, un evento por producto, la muestra de fotos dudosas), <code>enviador.py</code> (lotes, confirmar, espera creciente) y <code>servicio.py</code>."},
        {"que": "mac/receptor.py y receptor.sh, token.sh", "detalle": f"El receptor (solo la biblioteca estándar; corre con Python 3.6 o más): escucha en la IP de tu Mac, puerto {CASO['PUERTO_RECEPTOR']}, revisa en orden 403 (de fuera de tu red), 401 (sin token), 413 (cuerpo enorme) y 400 (forma mala), guarda con <code>INSERT OR IGNORE</code> y las fotos con su sha256. <code>token.sh</code> crea el token con permisos 600 y lo lleva a la Jetson sin imprimirlo."},
        {"que": "mac/contexto.sh, construir.sh, subir.sh, llevar.sh, traer.sh, resumen.sh y probar-py36.sh", "detalle": "La imagen (una capa encima de la de la estación 5), tu registro del puerto 5005, los scripts a la Jetson y las capturas de vuelta, lo que la Mac recibió, y todas las pruebas con Docker: los mismos scripts de <code>jetson/</code> con la red cortada (<code>docker network disconnect</code>), <code>kill -9</code>, <code>docker kill</code> a media escritura y un disco de 16 MB."},
        {"que": "jetson/preparar.sh, jalar.sh, servicio.sh, estado.sh, sin-red.sh, despues-del-corte.sh y disco-lleno.sh", "detalle": f"Revisar sin cambiar nada, el <code>docker pull</code>, los dos contenedores con <code>--restart unless-stopped</code>, el atraso y el último envío, cortar la red {CASO['SIN_RED_S']} s y volverla a poner sola, lo que se ve antes y después de cortar la luz, y llenar un disco de prueba de {CASO['DISCO_PRUEBA_MB']} MB (nunca la microSD del sistema)."},
        {"que": "caso.env, verificar.py y romper.py", "detalle": "Los números del caso, cada uno con su fuente o <code>[supuesto]</code>: el ritmo de la banda, los topes de las fotos y del buffer, la espera del enviador, el puerto, los criterios de cada prueba. Los 10 checks y las 7 fallas."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/offline.py", "hace": "Paso 3: <code>cuentas()</code> (lo que viaja y lo que se escribe en un día, y cuántos días aguanta el buffer). Paso 7: correrlo completo, que escribe <code>offline.md</code> y <code>decision.json</code>."},
        {"archivo": "pipeline/entrega.py", "hace": "Paso 4: <code>entrega()</code>, el corte de red: el atraso, cuánto tardó en vaciarse, lo que la banda guardó contra lo que la Mac recibió, y los huecos."},
        {"archivo": "pipeline/cortes.py", "hace": "Paso 5: <code>cortes()</code>, el corte de luz: que los dos contenedores volvieran solos, en cuánto, con la base sana y sin perder nada ya guardado."},
        {"archivo": "pipeline/disco.py", "hace": "Paso 6: <code>disco()</code>, el disco lleno: qué se soltó y en qué orden, que la banda no se cayera y que el buffer volviera a aceptar."},
    ],
    "requisitos": [
        f"Una Mac con Python 3.10 o más nuevo (se probó con {PY_MAC}) y Docker Desktop (se probó con {DOCKER_MAC}), con las imágenes <code>dojo-camara-py36:jp46</code> (de la estación 2 de esta rama) y <code>python:3.6-slim</code> para las pruebas",
        "La estación 5 de esta rama hecha: su imagen en tu Mac y en la Jetson, el volumen <code>dojo-motores</code> con el engine, tu registro en el puerto 5005 y su <code>decision.json</code> en <code>~/dojo-b5/borde-contenedor/</code>",
        "La Jetson con JetPack 4.6.1, la cámara en CAM0, la fuente de barril (la vas a desconectar), en la misma red que tu Mac y sin nada más usando la cámara. Para la Jetson: ≈ 45 min, casi todo esperando las tres pruebas",
    ],
    "sustituciones": [
        {"nube": "La Jetson, para probar el buffer, el enviador y el receptor", "local": f"Python {PY_J} y SQLite {SQL_J} en un contenedor de tu Mac (la imagen de la estación y <code>dojo-camara-py36:jp46</code>); el receptor en <code>python:3.6-slim</code> (Python {PY_R}, SQLite {SQL_R})", "diferencia": "Las mismas versiones de la Jetson y los mismos scripts. No hay cámara, GPU, microSD, ext4 ni systemd: los tiempos y las escrituras son de la máquina virtual de Docker, no de la Jetson."},
        {"nube": "Un corte de luz de verdad", "local": "<code>docker kill</code> + <code>docker start</code> en tu Mac (<code>mac-corte.txt</code>)", "diferencia": "Mata el proceso, no la máquina: el caché de páginas sobrevive. Sirve para probar que SQLite no se corrompe a media escritura y que todo vuelve; el corte de verdad es el de la Jetson, con el cable (paso 5)."},
        {"nube": "El canal de una bodega de verdad (un servidor de mensajes, con TLS)", "local": f"<code>receptor.py</code> en tu Mac: HTTP en claro con token, solo en tu red", "diferencia": "La misma idea (al menos una vez + id), sin cifrar: quien esté en tu red puede leer el token. Lo que cambia: firmar cada cuerpo con HMAC-SHA256 (solo la biblioteca estándar de Python 3.6; el token ya no viaja y un cuerpo repetido no hace daño porque el id es idempotente) o TLS con un certificado propio (el módulo <code>ssl</code> de 3.6)."},
        {"nube": "Commits por lotes cuando el ritmo es alto", "local": "Un commit por evento (0.67 por segundo)", "diferencia": "Con lotes de 1–2 s se escribe menos en la microSD y un corte se lleva esos segundos. A este ritmo no hace falta (decisión de la estación)."},
        {"nube": "Un dispositivo con reloj de hardware con pila, o con su NTP local", "local": "La Nano sin pila en el RTC y sin internet", "diferencia": "Después de un corte la hora puede saltar. Lo que cambia: una pila para el RTC (en la Nano hay que soldarla, según el foro de NVIDIA), un servidor NTP en la red de la bodega, o <code>fake-hwclock</code> (guarda la última hora; pide internet para instalarse). Aquí: <code>hora_mono</code>, el arranque y la hora de llegada en la Mac."},
        {"nube": "Una tarjeta industrial con protección contra cortes, o una UPS", "local": "Tu microSD de 64 GB y el cable de corriente", "diferencia": "El software no puede prometer que una tarjeta de consumo sobreviva a un corte. Existen microSD industriales con protección contra cortes (sin cifra de precio aquí), y una UPS chica o un supercapacitor dan tiempo para apagar limpio."},
        {"nube": "Un orden de arranque garantizado (Docker después de la cámara)", "local": "La espera dentro de <code>servicio.py</code> (hasta 60 s por el socket) y el reintento de Docker", "diferencia": "Un archivo extra de systemd para <code>docker.service</code> con <code>After=nvargus-daemon.service</code> ayuda, pero no garantiza que el socket ya exista. No se toca systemd en esta estación."},
    ],
    "arranque": "unzip borde-offline.zip && cd borde-offline\npython3 verificar.py mundo scripts receptor py36 mac capturas",
    "python": "python3",
}

# La tabla «En la nube / En el dojo» escapa las dos primeras columnas: van en texto plano.
for _s in e["mundo"]["sustituciones"]:
    _s["nube"], _s["local"] = (re.sub(r"</?(code|b)>", "", _s[k]) for k in ("nube", "local"))
    assert "<" not in _s["nube"] + _s["local"].replace("&lt;", ""), _s

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.10 o más, las muestras completas, los scripts sanos, el receptor probado y las capturas REALES de la Mac en su lugar.",
    conceptos=["store-forward"],
    explica="Lo que construye la imagen, prueba el buffer y recibe los eventos corre en tu Mac; lo que guarda y manda, en la Jetson, con los scripts del kit. Tu código no usa paquetes: solo Python. "
            "<code>verificar.py mundo scripts receptor py36 mac capturas</code> revisa Python, las muestras, la decisión de la estación 5, que el código de la imagen y de la Jetson sea de Python 3.6 y no haya perdido sus guardas (el id al guardar, fsync + rename, synchronous, el token de solo lectura, <code>--restart</code>), levanta el receptor en tu Mac y le manda eventos repetidos y un token malo, y revisa las capturas REALES de la Mac y las muestras de la Jetson. "
            "Los otros cuatro checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version", L("p0 python")),
        cmd(SH("p0 arbol"), L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts receptor py36 mac capturas", L("p0 verificar")),
        cmd(f"{V} entrega cortes disco listo", L("p0 esqueleto"), "Es lo esperado (sale con código 1): el esqueleto todavía no hace nada."),
        cmd(SH("p0 caso"), L("p0 caso"), "Los números del caso; cada uno trae su fuente o <code>[supuesto]</code> en <code>caso.env</code>."),
    ],
    verifica="<code>verificar.py mundo scripts receptor py36 mac capturas</code> en verde.",
    ojo="Esta estación parte de la 5: su imagen tiene que estar en el Docker de tu Mac (la de esta estación se construye encima) y su <code>decision.json</code> en <code>entrada/estacion5/</code> (el kit trae la de muestra). Y Docker Desktop prendido.",
))

G.append(dict(n=1, id="evento", titulo="El evento, su id y el buffer",
    objetivo="Leer qué lleva un evento, dónde nace su id, cómo se guarda (SQLite en WAL con FULL, un commit por evento) y cómo se escribe una foto sin dejarla a medias; y verlo correr con el Python y el SQLite de la Jetson.",
    conceptos=["evento", "store-forward", "transaccion", "wal", "fsync", "atomica", "idempotencia"],
    explica="Por cada producto, <code>banda.py</code> arma un <b>evento</b>: un JSON con el veredicto, la confianza, el top1, el modelo, el engine y la hora. No lo manda: lo <b>guarda</b> en un buffer, una base SQLite en <code>/datos/buffer.db</code> (el volumen <code>dojo-datos</code> de la microSD). Mandarlo es trabajo de otro contenedor, el enviador (paso 4). "
            "Al guardarlo, <code>buffer.py</code> le pone su <b>id</b>: <code>&lt;banda&gt;-&lt;arranque8&gt;-&lt;seq&gt;</code>, la banda, los 8 primeros caracteres de un id al azar de este arranque, y el número de producto en este arranque. El id nace al guardar y nunca cambia: es lo que deja a la Mac reconocer un repetido. "
            "Cada evento es una <b>transacción</b> propia, en modo <b>WAL</b> con <code>synchronous=FULL</code>: cuando <code>COMMIT</code> regresa, el evento ya está en la microSD. Si el evento trae foto, la foto se escribe primero, de forma <b>atómica</b> (temporal, <code>fsync</code>, <code>rename</code>, <code>fsync</code> de la carpeta), y después la fila. "
            f"Todo esto es Python 3.6 (corre en la Jetson); la prueba de abajo lo corrió {CONTENEDOR}.",
    codigo=[{"lang": "python", "path": "imagen/offline/evento.py", "code": funciones("imagen/offline/evento.py", ["hacer_id"], base=KIT), "nota": "Viene en el kit. El id: la banda, el arranque y el seq."},
            {"lang": "python", "path": "imagen/offline/buffer.py", "code": funciones("imagen/offline/buffer.py", ["fsync_carpeta", "escribir_atomico"], base=KIT) + "\n\n\n" + metodos("imagen/offline/buffer.py", "Buffer", ["_intento"]),
             "nota": "Viene en el kit (Python 3.6). La escritura atómica y el intento de guardar un evento: 1. la foto, completa y en disco; 2. la fila; 3. el commit. Si no cabe, regresa «lleno» en lugar de tronar (paso 6)."}],
    comandos=[
        cmd(SH("p1 evento"), L("p1 evento"), "Los campos del evento (el segundo valor dice si puede ir vacío: solo la foto) y <code>hacer_id()</code>."),
        cmd(SH("p1 esquema"), L("p1 esquema"), "Las tablas del buffer: <code>eventos</code> (con <code>id UNIQUE</code> y <code>enviado</code> vacío hasta que la Mac lo confirma), <code>fotos</code>, <code>arranques</code> y <code>estado</code>. Sin AUTOINCREMENT: el seq lo pone la banda."),
        cmd(SH("p1 pragmas"), L("p1 pragmas"), "Lo que se le pide a SQLite al abrir: WAL, el <code>synchronous</code> de <code>caso.env</code> (FULL), la espera por el candado, las llaves foráneas y el tope del buffer (<code>max_page_count</code>, en cada apertura)."),
        cmd(SH("p1 guardar"), L("p1 guardar"), "<code>guardar()</code>: intenta; si no cupo, pausa las fotos, hace lugar y reintenta una vez sin foto; si aun así no cabe, el evento se pierde y deja un hueco. Nunca truena."),
        cont(SH("p1 py36"), L("p1 py36", sin=r"^### escrituras$"),
             f"{CONTENEDOR}. SQLite {SQL_J} no tiene UPSERT (por eso <code>INSERT OR IGNORE</code>); los ids salen con la forma del contrato; <code>revisar()</code> dice WAL, FULL e <code>integrity_check</code> ok; y al reabrir se borran el temporal y la foto sin fila que dejó un «corte» a propósito."),
        jet("m1 estacion5", "cp ~/dojo-b5/borde-contenedor/decision.json entrada/estacion5/ && python3 verificar.py mundo scripts receptor",
            "En tu Mac. Segundos. Copia la decisión de TU estación 5 (la de muestra se reemplaza). Lo que deberías ver: «✓ mundo … la decisión de la estación 5 (dojo/banda:&lt;tu huella&gt;)», «✓ scripts» y «✓ receptor», 3/3 en verde, como en el paso 0 pero con tu huella.", donde="mac-jetson"),
    ],
    verifica="Sabes decir dónde nace el id y por qué ahí, qué hace <code>COMMIT</code> con FULL y en qué orden se escriben la foto y la fila. <code>verificar.py scripts py36</code> en verde.",
    ojo="Los archivos de <code>imagen/offline/</code> corren en la Jetson con Python 3.6.9: nada de <code>capture_output=</code>, <code>dataclasses</code>, <code>fromisoformat</code> ni <code>ThreadingHTTPServer</code>, y SQLite 3.22: nada de UPSERT. <code>verificar.py scripts</code> lo revisa.",
    en_pagina={"conceptos": ["evento", "store-forward", "transaccion", "wal", "fsync", "atomica", "idempotencia"], "precalculos": ["bytes", "escrituras", "lotes"]}))

G.append(dict(n=2, id="imagen", titulo="La imagen encima de la estación 5, el receptor y el token (REAL en tu Mac)",
    objetivo="Construir la imagen como una capa encima de la de la estación 5, ver qué hace su arranque sin cámara ni GPU, levantar el receptor y el token, y probar todo con Python 3.6 en Docker.",
    conceptos=["token", "red-local", "argus"],
    explica="La imagen de esta estación no empieza de cero: parte de la de la estación 5 (<code>FROM</code>) y le agrega una sola capa, la carpeta <code>offline/</code>. A la Jetson solo viaja esa capa. Su punto de entrada es <code>servicio.py</code>: con <code>banda</code> espera el socket de la cámara, corre el <code>arranque.py</code> de la estación 5 (la GPU y el engine) y luego <code>banda.py</code>; con <code>enviador</code>, el enviador. "
            f"En tu Mac corre el <b>receptor</b>: un servidor HTTP chico (la biblioteca estándar) que escucha en la IP de tu Mac en tu red, puerto {CASO['PUERTO_RECEPTOR']}, y solo acepta a quien viene de tu red local y trae el <b>token</b>. El token es un archivo con 32 bytes al azar, permisos 600, que viaja a la Jetson por <code>scp</code> y entra al enviador como archivo de solo lectura. "
            "<b>El riesgo, dicho:</b> el receptor habla HTTP en claro. Alguien en tu misma red puede leer el token en el camino y meter eventos y fotos falsas; esas fotos alimentan el reentrenamiento de la estación 7. Firmar cada cuerpo con HMAC o usar TLS es «lo que cambia» (contexto opcional): aquí la defensa es token + solo tu red + ningún puerto abierto en el router. "
            f"Las salidas de este paso son REALES, de {EQUIPO}: la imagen, el receptor en <code>python:3.6-slim</code> y la banda y el enviador con Python {PY_J} y SQLite {SQL_J} en contenedores, unidos por una red de Docker.",
    codigo=[],
    comandos=[
        cmd(SH("p2 dockerfile"), L("p2 dockerfile"), "Solo las instrucciones: <code>FROM</code> la imagen de la estación 5 (su etiqueta llega como <code>--build-arg</code>), una <code>COPY</code>, el volumen, el <code>HEALTHCHECK</code> y el punto de entrada."),
        cmd("sed -n '/^### capas/,/^### historia/p' entrada/construir.txt", L("p2 construir"),
            f"La captura REAL de <code>mac/construir.sh</code>: {CAPAS_BASE} capas de la imagen de la estación 5 y {CAPAS_NUEVAS} nueva, en {S_CONSTRUIR} s con la caché."),
        jet("m2 construir", "bash mac/contexto.sh && bash mac/construir.sh",
            f"En tu Mac, con la imagen de la estación 5 en tu Docker. ≈ 10 s. Lo que deberías ver: «✓ huella … → la imagen será dojo/banda-offline:…», el build con una sola capa nueva y, al final, «→ …/entrada/construir.txt · código 0 · … s» y «✓ dojo/banda-offline:… · 1 capa(s) nueva(s) encima de dojo/banda:&lt;tu huella de la 5&gt;».", donde="mac-jetson"),
        jet("m2 subir", "bash mac/subir.sh",
            "En tu Mac, con tu registro de la estación 5 en el puerto 5005. Segundos. Lo que deberías ver: las capas de la estación 5 «Layer already exists», una sola que sube, y al final la línea para la Jetson: «en la Jetson: bash ~/dojo/offline/jalar.sh &lt;ip-de-tu-mac&gt;:5005/dojo/banda-offline:&lt;huella&gt;». Anótala: el paso 3 la usa.", donde="mac-jetson"),
        cont(SH("p2 arranque"), L("p2 arranque"),
             f"{CONTENEDOR}. Sin el socket de la cámara, <code>servicio.py banda</code> espera (aquí 3 s; en la Jetson {CASO['ARGUS_ESPERA_S']}) y sale con el código 8; con un socket de mentira pasa al <code>arranque.py</code> de la estación 5, que para con el 3 porque no hay GPU. Los dos son salidas ≠ 0: con <code>--restart</code>, Docker vuelve a intentar."),
        cmd(SH("p2 receptor"), L("p2 receptor"), "El principio de <code>mac/receptor.py</code>: lo que revisa y en qué orden, sus rutas, y el riesgo de HTTP en claro escrito en el código."),
        cont(SH("p2 seguridad"), L("p2 seguridad"),
             f"REAL en contenedores de tu Mac: el receptor en <code>python:3.6-slim</code> y los clientes con Python {PY_J}. Sin token, con otro token o con uno con «ñ»: 401 (no 500); un cuerpo de 2 MB: 413; desde otra red privada que no es la tuya: 403 aunque traiga el token; el token no aparece en el entorno del enviador y no se puede escribir. Y el receptor se niega a escuchar en 0.0.0.0."),
        cont("bash mac/probar-py36.sh", LOGJ.strip(),
             f"Lo que imprime la prueba completa (≈ 10 min, {EQUIPO}). Cada captura queda en <code>entrada/mac-*.txt</code>: son las salidas REALES de esta página. Las 8 partes: versiones, el arranque sin cámara, el servicio, la red cortada, procesos muertos, el «corte» con <code>docker kill</code>, el disco lleno y la seguridad."),
        jet("m3 probar-py36", "bash mac/probar-py36.sh",
            "En tu Mac, con Docker Desktop prendido y tu imagen ya construida. ≈ 10 min. Las mismas pruebas, con tu imagen. Lo que deberías ver: «ok 21/21 codigo 0», «codigo 8 codigo 8 codigo 3 codigo 3», un corte de ≈ 61 s vaciado en segundos, los dos «reinicio … si (RestartCount 0 → 1)», las 5 rondas con «integrity_check ok», el disco lleno con perdidos, y la fila de códigos 200 401 401 401 413 400 400 200 400 404 403 403. Tus segundos cambian; los códigos no deberían.", donde="mac-jetson"),
        jet("m4 token-receptor", "bash mac/token.sh && bash mac/receptor.sh arrancar && bash mac/token.sh --llevar && bash mac/llevar.sh",
            f"En tu Mac, con la Jetson prendida y en tu red. Segundos. Lo que deberías ver: «✓ token nuevo en ~/dojo-b6/secretos/token», «✓ receptor en http://&lt;la IP de tu Mac&gt;:{CASO['PUERTO_RECEPTOR']} (pid …)», «✓ token en jetson-dojo:~/dojo/offline/secretos/token (… no se imprimió)» y «✓ en jetson-dojo:~/dojo/offline/». El token nunca sale en la pantalla. Si tienes prendido el firewall de macOS (suele venir apagado; <code>receptor.sh</code> te dice cómo está), la primera vez pregunta si Python puede aceptar conexiones: sí.", donde="mac-jetson"),
        cmd(f"{V} scripts receptor py36 mac", L("p2 verificar")),
    ],
    verifica="<code>verificar.py scripts receptor py36 mac</code> en verde: la imagen con una capa nueva, el 8 sin socket y el 3 sin GPU, <code>kill -9</code> reinicia y <code>docker kill</code> no, y el receptor con 401, 403 y 413 donde van.",
    ojo="El receptor escucha en la IP de tu Mac en tu red, no en 0.0.0.0, y no se abre ningún puerto en el router: esto no se expone a internet. Si la IP de tu Mac cambia (otro router, otra red), <code>bash mac/receptor.sh arrancar</code> y <code>bash mac/llevar.sh</code> otra vez.",
    en_pagina={"conceptos": ["token", "red-local"]}))

G.append(dict(n=3, id="cuentas", titulo="La banda como servicio en la Jetson, y la cuenta de un día",
    objetivo="Instalar banda y enviador en la Jetson con --restart unless-stopped, ver que arrancan y mandan, y escribir cuentas(): lo que viaja, lo que se escribe y cuántos días aguanta el buffer.",
    conceptos=["restart", "systemd", "argus"],
    explica="<code>jetson/servicio.sh instalar</code> arma los dos contenedores con la misma imagen. <b>banda</b>: los flags de la <code>decision.json</code> de la estación 5 (<code>--runtime nvidia</code>, el volumen del engine, <code>DOJO_TARJETA</code>, <code>--memory</code>), con <code>-v /tmp:/tmp</code> en lugar del socket suelto, y el volumen <code>dojo-datos</code>. <b>enviador</b>: sin GPU ni cámara, 128 MB de memoria, el mismo volumen y el token como archivo de solo lectura. "
            "Los dos con <code>--restart unless-stopped</code>: Docker los arranca cuando arranca él (con la Jetson, porque <code>docker.service</code> está habilitado en <b>systemd</b>) y cuando el proceso sale con error. Y logs con tope (10 MB × 3): también se escriben en la microSD. "
            "Con la banda corriendo, la cuenta de un día: cuántos eventos y cuántos MB, contra el video; cuántas fotos dudosas al tope; cuánto crece la base y cuántos días caben; y lo que se escribe de verdad en la microSD. "
            "En tu Mac escribes <code>cuentas()</code>, con lo medido en <code>mac-py36.txt</code> (REAL) y, si ya está, lo que midió <code>sin-red.sh</code> en la Jetson.",
    codigo=[{"lang": "python", "path": "pipeline/offline.py", "code": funciones("pipeline/offline.py", ["cuentas"]), "nota": "<code>cuentas()</code> es tuya; el archivo completo, en el paso 7."}],
    comandos=[
        cmd(SH("p2 servicio"), L("p2 servicio"),
            f"{MUESTRA}: los dos <code>docker run</code>, la espera hasta «healthy» ({HEALTHY_J} s en la muestra) y lo que dice <code>docker inspect</code>: <code>restart=unless-stopped</code>, <code>/tmp</code> montado y el token con <code>rw=false</code>. La IP del receptor es la de la muestra; la tuya la pone <code>llevar.sh</code>."),
        cont("sed -n '/^### espera/,/^### linea/p' entrada/mac-servicio.txt", sed_n("entrada/mac-servicio.txt", "espera", "linea"),
             f"Lo mismo, REAL en contenedores de tu Mac (los mismos <code>servicio.sh</code>, con la fuente sintética): «healthy» a los {HEALTHY_MAC} s. Ahí no hay GPU (<code>runtime=runc</code>) ni el engine de la estación 5: el volumen de <code>/motores</code> es uno vacío."),
        jet("j1 preparar", f"{SSH} 'bash ~/dojo/offline/preparar.sh'",
            "En la Jetson. ≈ 5 s; no cambia nada. Lo que deberías ver (la forma está en <code>entrada/preparar.txt</code>, MUESTRA): Docker 20.10.algo linux/arm64 con <code>docker</code> y <code>containerd</code> «enabled active», python 3.6.9 y sqlite 3.22.0, el volumen <code>dojo-motores</code>, el token con permisos 600, el receptor con «salud ok», <code>/</code> en ext4, <code>argus_socket socket</code> y la sección del reloj. Dos cosas que la muestra supone y tu Jetson dice: si <code>NetworkManager-wait-online</code> está «enabled» y qué dice «System clock synchronized»."),
        jet("j1 jalar", f"{SSH} 'bash ~/dojo/offline/jalar.sh <ip_mac>:5005/dojo/banda-offline:<huella>'",
            "En la Jetson. Segundos: solo baja una capa. La línea exacta la dio <code>subir.sh</code>. Lo que deberías ver (MUESTRA en <code>entrada/jalar.txt</code>): las capas de la estación 5 «Already exists», <b>una</b> «Pull complete», «codigo 0» y <code>linux/arm64</code>."),
        jet("j2 servicio", f"{SSH} 'bash ~/dojo/offline/servicio.sh instalar'",
            f"En la Jetson. ≈ 1 min (espera el HEALTHCHECK, que corre cada 30 s). Lo que deberías ver: los dos <code>docker run</code> con <code>--restart unless-stopped</code> (el de banda con <code>--runtime nvidia</code> y <code>-v /tmp:/tmp</code>; el del enviador con <code>--mount …,readonly</code> y sin el token en <code>-e</code>), docker y containerd «enabled», la espera hasta «healthy» en los dos, e inspect con el token <code>rw=false</code>. La muestra dice «healthy» a los {HEALTHY_J} s."),
        jet("j2 estado", f"{SSH} 'sleep 60; bash ~/dojo/offline/estado.sh; ls -la /tmp/argus_socket; docker logs banda 2>&1 | head -30'",
            "En la Jetson. ≈ 1 min (espera 60 s a propósito). Lo que deberías ver: <code>estado.sh</code> con el atraso cerca de 0, la red bien y los dos contenedores arriba y «healthy»; <code>/tmp/argus_socket</code> como socket (la <code>s</code> al principio: <code>srw…</code>); y en los logs de la banda «argus_socket listo en N s», la salida de <code>arranque.py</code> de la estación 5 con el engine «reusado», y los productos. Si sale <code>### alto</code>, trae su código: 8 es el socket de la cámara, 3 la GPU."),
        cmd(PY("p3 cuentas"), L("p3 cuentas"),
            f"Tu <code>cuentas()</code> con lo medido: {EV_DIA} eventos al día, {EV_MB} MB contra {mil(VIDEO_MB)} de video, las fotos al tope, {DIAS_BUF} días de buffer, y lo escrito en la microSD: {ESC_DIA} MB al día con lo de tu Mac (REAL) y {M_ESC_DIA} con la MUESTRA de la Jetson."),
    ],
    verifica=f"<code>cuentas()</code> da {EV_DIA} eventos al día, {VECES} veces menos que el video y {DIAS_BUF} días de buffer (≥ {CASO['DIAS_MIN']}). El check <code>listo</code> la revisa con lo medido del laboratorio; termina de pasar en el paso 7.",
    ojo="La cámara es de un proceso a la vez: con la banda en su contenedor, nada de <code>camara.py</code> en otra terminal. Para parar el servicio a propósito: <code>bash ~/dojo/offline/servicio.sh quitar</code> (o <code>docker stop</code>), nunca <code>docker kill</code>: deja el contenedor «parado a mano» y no vuelve ni con un corte.",
    en_pagina={"conceptos": ["restart", "systemd", "argus"], "precalculos": ["fotos", "buffer"]}))

G.append(dict(n=4, id="entrega", titulo="Se va la red: nada se pierde, nada se duplica",
    objetivo="Cortar la red 5 minutos en la Jetson y ver crecer y vaciarse el atraso; ver un reenvío que la Mac ignora; escribir entrega().",
    conceptos=["al-menos-una-vez", "backoff", "seq"],
    explica="El enviador toma hasta 50 eventos pendientes, en el orden en que se guardaron, y los manda con un <code>POST /eventos</code>. La Mac contesta cuáles aceptó y cuáles ya tenía (duplicados); los dos cuentan como confirmados, y solo esos se marcan «enviado». Si no hay red, espera 1, 2, 4… hasta 60 s, con <b>jitter</b>, y vuelve a intentar: no tira nada. "
            "Eso es entrega <b>al menos una vez</b>: si el enviador muere después de que la Mac guardó y antes de marcar, el lote sale otra vez. Por eso el id del paso 1: la Mac lo ignora si ya lo tiene, y el resultado es <b>una vez efectiva</b>. "
            "El <b>seq</b> deja ver lo que no llegó: si la Mac tiene del 1 al 1439 de un arranque, sin huecos, no se perdió nada. "
            "<code>jetson/sin-red.sh</code> corta la red de la Jetson 5 minutos y la vuelve a poner sola (tu SSH se congela mientras tanto); en tu Mac, la misma prueba se hizo con <code>docker network disconnect</code> (REAL). "
            "En tu Mac escribes <code>entrega()</code>: lo que guardó la banda contra lo que recibió la Mac, los huecos, el atraso máximo y cuánto tardó en vaciarse.",
    codigo=[{"lang": "python", "path": "pipeline/entrega.py", "code": funciones("pipeline/entrega.py", ["entrega"]), "nota": "<code>entrega()</code> es tuya; lo demás del archivo viene hecho."},
            {"lang": "python", "path": "imagen/offline/enviador.py", "code": metodos("imagen/offline/enviador.py", "Enviador", ["pedir", "espera_tras_falla"]),
             "nota": "Viene en el kit (Python 3.6): primero <code>HTTPError</code> (401 y 403: alto; 5xx: reintento), después la red (<code>URLError</code>, <code>socket.timeout</code>, <code>OSError</code>), y la espera con jitter."}],
    comandos=[
        jet("j3 sin-red", f"ssh -t jetson-dojo 'sudo -v && bash ~/dojo/offline/sin-red.sh'\n# ≈ 7 min después, cuando vuelvas a entrar:\n{SSH} 'cat ~/dojo/offline/capturas/sin-red.log; tail -5 ~/dojo/offline/capturas/sin-red.txt'",
            f"En la Jetson; ≈ 7 min. Va con <code>ssh -t</code>: <code>sudo -v</code> te pide la contraseña y para eso necesita una terminal. <code>sin-red.sh</code> corre suelto: corta la red en 30 s, por {CASO['SIN_RED_S']} s, y la vuelve a poner solo (lo hace un «interruptor» que nace con tu <code>sudo</code> antes de soltarse: un proceso suelto ya no tiene tu terminal y sudo no le aceptaría tu contraseña). Tu SSH se congela: es normal. Pega lo de la segunda línea. Lo que deberías ver (la forma está en la MUESTRA de abajo): el atraso que crece mientras <code>red=no</code> y baja al volver; <code>corte_s</code> ≈ {CASO['SIN_RED_S']} y <code>vaciar_s</code> ≤ {CASO['VACIAR_MAX_S']}; huecos 0; y en <code>### escrituras</code> los bytes por evento de <b>tu</b> microSD (por medir: la muestra dice {mil(M_B_EV)})."),
        cmd(SH("p4 linea"), L("p4 linea"),
            f"{MUESTRA}. Antes del corte el atraso anda en 0–2; durante, crece y el enviador ve la red caída; al volver, {M_ATRASO} de atraso se vacían en {M_VACIAR} s. Y lo que escribió la microSD, que en tu Jetson se mide de verdad."),
        cont(SH("p4 mac-red"), L("p4 mac-red"),
             f"REAL en contenedores de tu Mac: {RED_CORTE} s sin red con <code>docker network disconnect</code>, y la fuente sintética 10 veces más rápida que la banda. El enviador ve la falla, espera, y al volver confirma 50 de un jalón y vacía el atraso en {RED_VACIAR} s."),
        cont(SH("p4 kill"), L("p4 kill"),
             f"REAL en contenedores de tu Mac: el peor momento a propósito. La Mac ya guardó un lote y el enviador se mata con SIGKILL antes de marcarlo; Docker lo reinicia y el lote sale otra vez: la Mac dice que ya tenía {DUP_KILL} (duplicados ignorados) y no los guarda dos veces."),
        jet("m5 resumen", "bash mac/resumen.sh; ls -la ~/dojo-b6/recibido/fotos | head; du -sh ~/dojo-b6/recibido/fotos",
            f"En tu Mac. Segundos. Lo que deberías ver: «✓ entrada/resumen-….json (N eventos, M duplicados ignorados)», las primeras fotos dudosas que llegaron y lo que pesan todas: divídelo entre cuántas son y tienes el tamaño real de una foto de tu cámara (el kit supone {CASO['FOTO_KB']} KB, por medir).", donde="mac-jetson"),
        cmd("python3 pipeline/entrega.py", L("p4 entrega"), "Tu <code>entrega()</code> con la muestra de la Jetson y con la prueba REAL de tu Mac."),
        cmd("cat entrega.md", L("p4 md"),
            f"En tu Mac (REAL): la banda guardó {MAC_GUARD} y la Mac tenía {MAC_RECIB} al momento de la captura (el último iba en camino); {MAC_DUP} duplicados ignorados, de la prueba de muerte."),
        cmd(f"{V} entrega", L("p4 verificar")),
    ],
    verifica=f"<code>verificar.py entrega</code> en verde: con la muestra, 0 perdidos y el atraso vaciado en {M_VACIAR} s (≤ {CASO['VACIAR_MAX_S']}); y la variante con huecos, atrapada.",
    ojo="Durante <code>sin-red.sh</code> tu SSH se congela: no lo mates ni reinicies la Jetson, el script vuelve a poner la red solo. Si algo sale mal y no vuelve: conecta el cable de red otra vez o, con monitor y teclado, <code>sudo nmcli networking on</code>.",
    en_pagina={"conceptos": ["al-menos-una-vez", "backoff", "seq"], "precalculos": ["vaciar"]}))

G.append(dict(n=5, id="cortes", titulo="Se va la luz: vuelve sola y no pierde lo guardado",
    objetivo="Cortar la luz de la Jetson a mitad del envío y ver que banda y enviador vuelven solos, con la base sana; escribir cortes().",
    conceptos=["microsd", "reloj", "restart"],
    explica="Ahora con el cable de corriente. <code>despues-del-corte.sh --antes</code> anota cuántos eventos hay guardados; desconectas la Jetson 10 s y la conectas; al volver el SSH, <b>sin arrancar nada a mano</b>, <code>despues-del-corte.sh</code> mira qué pasó: si los dos contenedores están arriba, cuántos segundos después de que arrancó Linux, si el socket de la cámara es un socket, si Docker falló al arrancar alguno, si la base pasa <code>integrity_check</code>, si quedaron temporales, y qué dijo ext4 de su <b>journal</b>. "
            f"Con un commit por evento y FULL, lo que ya tenía commit sigue ahí: se pierde a lo más el evento en curso (PERDIDOS_LUZ_MAX = {CASO['PERDIDOS_LUZ_MAX']}). Pero la <b>microSD</b> misma puede dañarse en un corte aunque el software haga todo bien: eso no se puede prometer desde el código. "
            "Los tiempos se miden con relojes monotónicos (<code>/proc/uptime</code> y los segundos de vida del proceso), no con la hora: la Jetson no tiene pila en su <b>reloj</b> y la bodega no tiene NTP. Y <code>RestartCount</code> vale 0 después de un corte (Docker lo reinicia al arrancar): no sirve como prueba. "
            "En tu Mac no se puede cortar la luz: se probó lo que sí, con <code>docker exec … kill -9</code> (Docker reinicia), <code>docker kill</code> (no reinicia: «parado a mano») y 5 <code>docker kill</code> a media escritura (REAL). En tu Mac escribes <code>cortes()</code>.",
    codigo=[{"lang": "python", "path": "pipeline/cortes.py", "code": funciones("pipeline/cortes.py", ["cortes"]), "nota": "<code>cortes()</code> es tuya; <code>contenedores()</code> y lo demás vienen hechos."}],
    comandos=[
        jet("j4 antes", f"{SSH} 'bash ~/dojo/offline/despues-del-corte.sh --antes'\n# y ahora, con la mano: desconecta la corriente de la Jetson, espera 10 s y conéctala",
            "En la Jetson, y luego el cable. Mejor con <code>estado.sh</code> mostrando atraso &gt; 0 (a mitad de un envío). Lo que deberías ver: «→ …/capturas/antes-del-corte.txt · ahora desconecta la corriente de la Jetson (el cable), espera 10 s y conéctala». Desconecta el barril, no apagues con el botón: se trata de un corte."),
        jet("j4 despues", f"{SSH} 'bash ~/dojo/offline/despues-del-corte.sh; date; timedatectl'",
            f"En la Jetson, cuando vuelva el SSH (≈ 1–2 min), sin arrancar nada. Lo que deberías ver (la forma está en la MUESTRA de abajo): banda y enviador «running» con <code>restart=unless-stopped</code> y <code>reinicios=0</code> (normal), <code>desde_boot_s</code> ≤ {CASO['ARRANQUE_MAX_S']} (ARRANQUE_MAX_S, un supuesto: tu número lo fija), <code>argus_socket socket</code>, <code>failed_to_start 0</code>, <code>integrity_check</code> ok, 0 temporales, un arranque nuevo con seq desde 1, y en ext4 «recovery complete» si el journal tuvo que reparar. <code>timedatectl</code> dice si la hora se fue atrás."),
        jet("j4 sin-cable", f"{SSH} 'bash ~/dojo/offline/despues-del-corte.sh --antes'\n# corta la luz, quita el cable de red, conecta la luz, espera 3 min, pon el cable\n{SSH} 'bash ~/dojo/offline/despues-del-corte.sh'",
            "Opcional, en la Jetson; ≈ 5 min. El mismo corte, pero arrancando sin red (como en una bodega sin internet). Lo que deberías ver: lo mismo, con <code>desde_boot_s</code> más grande si <code>NetworkManager-wait-online</code> espera una red que no hay (hasta 30 s en NetworkManager 1.10.6; si está habilitado en L4T: por verificar)."),
        cmd(SH("p5 contenedores"), L("p5 contenedores"),
            f"{MUESTRA}: el boot de ese corte (y el anterior, en <code>journalctl --list-boots</code>), los dos contenedores arriba a los {M_BOOT} s del arranque de Linux, el socket como socket, los servicios habilitados y ninguna falla al arrancar."),
        cont(SH("p5 mac"), L("p5 mac"),
             f"REAL en contenedores de tu Mac. <code>kill -9</code> a <code>banda.py</code> por dentro: Docker la reinicia y empieza otro arranque, sin huecos. <code>docker kill</code>: el contenedor queda <code>exited</code> y no vuelve hasta <code>docker start</code>. Y {RONDAS} veces <code>docker kill</code> a media escritura, con la banda lo más rápido posible: <code>integrity_check</code> ok las {RONDAS} y 0 temporales. No es un corte de luz (el caché de la máquina sobrevive), pero dice que SQLite no queda a medias si el proceso muere."),
        cmd("python3 pipeline/cortes.py", L("p5 cortes")),
        cmd("cat cortes.md", L("p5 md"), "La muestra de la Jetson y la prueba de tu Mac, que dice lo que es: <code>docker kill</code> + <code>docker start</code>, no un corte de luz."),
        cmd(f"{V} cortes", L("p5 verificar")),
    ],
    verifica=f"<code>verificar.py cortes</code> en verde: con la muestra, arriba a los {M_BOOT} s del boot, <code>integrity_check</code> ok y 0 perdidos de lo ya guardado; y la variante «no volvió», atrapada.",
    ojo="Tú cortas la luz con el cable; Claude nunca apaga ni reinicia la Jetson. Si después del corte la banda no vuelve: <code>bash ~/dojo/offline/servicio.sh estado</code> y <code>docker logs banda</code>. Si <code>/tmp/argus_socket</code> es un directorio (Docker lo creó), <code>sudo rmdir /tmp/argus_socket</code> y <code>sudo systemctl restart nvargus-daemon</code>.",
    en_pagina={"conceptos": ["microsd", "reloj"]}))

G.append(dict(n=6, id="disco", titulo="Se llena el disco: la banda sigue decidiendo",
    objetivo="Llenar un disco de prueba de 64 MB en la Jetson y ver en qué orden se suelta todo, sin que la banda se caiga; escribir disco().",
    conceptos=["disco-lleno", "seq"],
    explica=f"La microSD del sistema <b>no</b> se llena: si Linux se queda sin disco, el problema ya no es la banda. <code>jetson/disco-lleno.sh</code> crea un archivo de {CASO['DISCO_PRUEBA_MB']} MB con ext4 adentro (<code>mkfs.ext4 -m 0</code>, para que «lleno» sea lleno), lo monta en <code>/mnt/dojo-lleno</code>, corre una banda sintética lo más rápido posible con <code>/datos</code> ahí hasta llenarlo, luego el enviador, y desmonta y borra. "
            "Lo que debe pasar, en orden: primero se <b>pausan las fotos</b> (lo que más pesa); cuando ya no cabe ni un evento, se <b>hace lugar</b>: fotos ya enviadas, la reserva de 1 MB, lo enviado más viejo en lotes de 200; y solo si nada alcanza, el evento se <b>pierde</b> y deja un hueco en el seq. La banda sigue decidiendo todo el tiempo. Cuando llega el enviador y confirma, el buffer vuelve a aceptar. "
            "¿Por qué tanto cuidado? Porque con el disco lleno, en SQLite <b>borrar también escribe</b>: el WAL tiene que crecer para anotar el borrado. Sin la reserva, ni la purga ni el «enviado» del enviador caben. "
            "En tu Mac, la prueba se hizo con un volumen de 16 MB en memoria (REAL). Escribes <code>disco()</code>.",
    codigo=[{"lang": "python", "path": "pipeline/disco.py", "code": funciones("pipeline/disco.py", ["disco"]), "nota": "<code>disco()</code> es tuya; lo demás viene hecho."},
            {"lang": "python", "path": "imagen/offline/buffer.py", "code": metodos("imagen/offline/buffer.py", "Buffer", ["guardar", "hacer_lugar"]),
             "nota": "Viene en el kit (Python 3.6): lo que pasa cuando no cabe. Nunca se borra un evento que falta mandar."}],
    comandos=[
        jet("j5 disco-lleno", "ssh -t jetson-dojo 'sudo -v && bash ~/dojo/offline/disco-lleno.sh'",
            f"En la Jetson; ≈ 5 min; <code>sudo -v</code> te pide la contraseña una vez (el script la necesita para montar el archivo de prueba con <code>mount -o loop</code>, y sin ella se detiene: «primero: sudo -v»). Lo que deberías ver (la forma está en la MUESTRA de abajo): los avisos en orden, «! fotos pausadas…», «! disco lleno … hice lugar …», «! evento perdido …»; <code>estado_banda running</code> y <code>tracebacks 0</code>; los perdidos al llenarse; y que con el enviador vuelve a aceptar."),
        jet("j5 limpieza", f"{SSH} 'mount | grep dojo-lleno; docker ps -a; df -h /'",
            "En la Jetson. Segundos. Lo que deberías ver: nada de <code>dojo-lleno</code> en <code>mount</code>, ningún contenedor <code>dojo-lleno-*</code> en <code>docker ps -a</code> (banda y enviador sí, arriba), y <code>/</code> como estaba antes."),
        cmd(SH("p6 logs"), L("p6 logs"), f"{MUESTRA}: el disco de {CASO['DISCO_PRUEBA_MB']} MB se llena, la banda pierde {mil(M_PERD)} eventos al final (como huecos) y nunca se cae. Los avisos salen una vez por cambio, no uno por evento: con el disco lleno, una línea por evento llenaría los logs."),
        cont(SH("p6 mac"), L("p6 mac"),
             f"REAL en contenedores de tu Mac, en dos partes. Primero <code>pruebas_py36.py</code> con SQLite {SQL_J}: las fotos se pausan, la reserva se suelta, <code>confirmar()</code> todavía cabe gracias a ella, después se hace lugar con lo enviado y vuelve a aceptar 200 de 200, <code>integrity_check</code> ok y ningún pendiente borrado. Después <code>disco-lleno.sh</code> en 16 MB: lleno en {D_LLENAR} s, el primer perdido a los {D_PRIMER} s, {mil(D_PERD)} perdidos al llenarse y {mil(D_PERD_ENV)} más con el enviador, la banda corriendo y 0 tracebacks."),
        cmd("python3 pipeline/disco.py", L("p6 disco")),
        cmd("cat disco.md", L("p6 md"), "En tu Mac los huecos del buffer salen 0: la purga ya borró lo enviado alrededor de ellos. La Mac sí los ve, en su <code>/resumen</code>."),
        cmd(f"{V} disco", L("p6 verificar")),
    ],
    verifica="<code>verificar.py disco</code> en verde: con la muestra, el orden fotos → hacer lugar → perdido, la banda corriendo y el buffer otra vez aceptando; y la variante que se cayó, atrapada.",
    ojo=f"Nunca llenes la microSD de la Jetson para probar: <code>disco-lleno.sh</code> usa un archivo de {CASO['DISCO_PRUEBA_MB']} MB montado en <code>/mnt/dojo-lleno</code>. Si el script se corta a la mitad: <code>ssh -t jetson-dojo 'sudo umount /mnt/dojo-lleno; docker rm -f dojo-lleno-banda dojo-lleno-enviador'</code>.",
    en_pagina={"conceptos": ["disco-lleno"]}))

G.append(dict(n=7, id="decision", titulo="Lo que se llevan las estaciones 7 y 8",
    objetivo="Correr offline.py completo: las cuentas, lo que pasó en los tres cortes y decision.json (borde/offline v1).",
    conceptos=["evento", "store-forward", "token"],
    explica="<code>offline.py</code> junta todo: tus cuentas, lo que dijeron <code>entrega.py</code>, <code>cortes.py</code> y <code>disco.py</code>, y los dos <code>docker run</code> que instaló <code>servicio.sh</code>. Si algo no cumple, lo dice. Escribe <code>offline.md</code> y <code>decision.json</code>, la que leen las estaciones que siguen: "
            "la <b>7</b> (actualizar en campo) toma de aquí dónde quedan las fotos dudosas en tu Mac para reentrenar en la laptop, y los <code>docker run</code> para cambiar el modelo sin perder el <code>--restart</code>; la <b>8</b> (vigilar) manda sus métricas por este mismo buffer, porque sin red nadie puede ir a preguntarle a la Jetson. "
            "Con las MUESTRAS de la Jetson, la decisión dice <code>\"muestra\": true</code>: no es de tu Jetson.",
    codigo=[{"lang": "python", "path": "pipeline/offline.py", "code": code("pipeline/offline.py"), "nota": "<code>cuentas()</code> es tuya (paso 3); lo demás viene hecho."}],
    comandos=[
        cmd("python3 pipeline/offline.py", L("p7 offline")),
        cmd("cat offline.md", L("p7 md")),
        cmd("python3 -m json.tool decision.json | head -60", L("p7 decision"), "Las primeras 60 líneas. La ruta del token, nunca el token."),
        cmd(V, L("p7 verificar"), "Con las MUESTRAS de la Jetson en <code>entrada/</code> (y lo REAL de la Mac): 10/10, y <code>listo</code> dice que es con muestras."),
    ],
    verifica=f"<code>verificar.py</code> 10/10: {EV_MB} MB al día de eventos contra {mil(VIDEO_MB)} de video, {DIAS_BUF} días de buffer, y <code>decision.json</code> con los dos <code>docker run</code> y <code>--restart</code>.",
    ojo="<code>decision.json</code> lleva la ruta del token (en tu Mac, en la Jetson y en el contenedor), nunca su contenido. Si alguna vez ves el token en un archivo que no sea <code>secretos/token</code>, cámbialo: <code>bash mac/token.sh --nuevo</code> y <code>--llevar</code>.",
    en_pagina={}))

G.append(dict(n=8, id="listo", titulo="Tus capturas: traerlas y rehacer todo",
    objetivo="traer.sh las capturas de tu Jetson; entrega, cortes, disco y offline con ellas; verificar.py completo, sin MUESTRAS.",
    conceptos=["seq"],
    explica="Con tus capturas: <code>traer.sh</code> las copia de <code>~/dojo/offline/capturas/</code> a <code>entrada/</code> (las de muestra se van a <code>entrada/anteriores/</code>, nunca se borran) y se rehace todo en orden. Con ellas, <code>caso.env</code> deja de suponer: el tamaño de una foto, los segundos del arranque después de un corte, lo que tarda en vaciarse el atraso y lo que escribe tu microSD por evento.",
    codigo=[],
    comandos=[
        jet("m6 traer", "bash mac/traer.sh", "En tu Mac. Segundos. Lo que deberías ver: una línea por captura y «✓ N archivos en entrada/ (las anteriores, en entrada/anteriores/)».", donde="mac-jetson"),
        jet("m6 verificar", "python3 pipeline/entrega.py && python3 pipeline/cortes.py && python3 pipeline/disco.py && python3 pipeline/offline.py && python3 verificar.py",
            "En tu Mac, con tus capturas: los 10 checks, <code>capturas</code> sin «MUESTRA» y <code>listo</code> con lo que escribe de verdad tu microSD.", donde="mac-jetson"),
        cmd(V, L("solo verificar"), "Lo mismo con las MUESTRAS, después de <code>mundo/reiniciar.py</code> y de volver a escribir las cuatro funciones (la ronda Construir solo, resuelta)."),
    ],
    verifica="<code>verificar.py</code> 10/10 con tus capturas: <code>listo</code> sin «MUESTRAS», con tus segundos, tu atraso y tus escrituras.",
    ojo="Si falta una captura, se corre ese script solo; los demás no se repiten. Y el corte de luz se puede repetir cuando quieras: es la prueba que más dice de tu microSD.",
    en_pagina={}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas, <code>caso.env</code>, la imagen, el receptor y los scripts de la Jetson y de la Mac no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada función (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu Mac, de tu Jetson o de una muestra, y dicho cuál: una muestra no es tu Jetson, y <code>docker kill</code> en tu Mac no es un corte de luz.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: Python, las muestras, la fuente sintética y la decisión de la estación 5.", "check": "mundo"},
        {"n": 2, "objetivo": "El código de la imagen, de la Jetson y del receptor sano: Python 3.6, el id al guardar, fsync + rename, synchronous, la reserva, INSERT OR IGNORE, el token de solo lectura, RFC 1918 y --restart.", "check": "scripts"},
        {"n": 3, "objetivo": "El receptor de verdad: repetidos ignorados, 401 con un token malo (también con «ñ»), 413 con un cuerpo enorme y el hueco del seq.", "check": "receptor", "pista": "¿Con qué reconoce la Mac que un evento ya lo tenía?"},
        {"n": 4, "objetivo": "La prueba con el Python y el SQLite de la Jetson en tu Mac, y lo que se escribe por evento.", "check": "py36"},
        {"n": 5, "objetivo": "Lo de la Mac: la imagen con una capa nueva, el arranque sin cámara y sin GPU, los procesos muertos, docker kill a media escritura y la seguridad.", "check": "mac", "pista": "¿Por qué docker kill no sirve para probar --restart?"},
        {"n": 6, "objetivo": "Las capturas de la Jetson completas: Docker que arranca con la Jetson, el token 600, el receptor a la vista, y los dos contenedores con --restart.", "check": "capturas"},
        {"n": 7, "objetivo": "Se va la red: lo que guardó la banda contra lo que recibió la Mac, 0 huecos y el atraso vaciado a tiempo.", "check": "entrega", "pista": "¿Qué arranque del buffer es el que cuenta, y cómo lo encuentras en el resumen del receptor?"},
        {"n": 8, "objetivo": "Se va la luz: los dos contenedores arriba solos, a tiempo, con la base sana y sin perder lo ya guardado.", "check": "cortes", "pista": "¿Qué dice RestartCount después de un corte, y por qué no sirve?"},
        {"n": 9, "objetivo": "Se llena el disco: fotos, luego hacer lugar, luego perdidos con hueco, y la banda nunca se cae.", "check": "disco", "pista": "¿En qué orden aparecen los avisos «!» en los logs de la banda?"},
        {"n": 10, "objetivo": "Las cuentas de un día y decision.json lista para las estaciones 7 y 8.", "check": "listo", "pista": "¿Qué pesa más en la microSD: el JSON o lo que SQLite escribe por cada commit?"},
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
    return "«" + num(r"(✗ [^\n]*)", F(f"{id_} rehacer")) + "»"


e["fallas"] = [
    falla("id-al-enviar", "idempotencia", "scripts",
          f"<code>verificar.py</code> dice: {sint('id-al-enviar', 'scripts')}",
          ["la Mac guarda cada evento dos veces", "el enviador inventa un id nuevo en cada envío", "el receptor perdió INSERT OR IGNORE"],
          "Regresar a mandar el JSON tal cual lo guardó el buffer (<code>\",\".join(j for _, j in filas)</code> en <code>enviador.py</code>). El id nace en <code>buffer.guardar()</code>, con el seq de la banda, y nunca cambia. La entrega es «al menos una vez»: un lote puede salir dos veces (el enviador muere después de que la Mac guardó, o la red se cae justo después del «ya lo tengo»). Con un id nuevo en cada envío, la Mac no reconoce el repetido: las estaciones 7 y 8 verían productos que no existieron, y el buffer nunca marcaría nada como enviado, porque la Mac contesta con ids que él no tiene."),
    falla("sin-fsync", "fsync", "scripts",
          f"<code>verificar.py</code> dice: {sint('sin-fsync', 'scripts')}",
          ["las fotos salen corruptas de la cámara", "la escritura de la foto ya no espera a que llegue a la tarjeta", "la microSD está fallando"],
          "Regresar <code>os.fsync(f.fileno())</code> después de <code>f.flush()</code> en <code>escribir_atomico()</code>. <code>write</code> solo deja los bytes en el caché de páginas; Linux los baja a la microSD cuando puede (en ext4, segundos después). El <code>rename</code>, en cambio, queda en el journal: si la luz se va en medio, al volver hay una foto con el nombre bueno y el contenido vacío o a medias, y la fila del evento apuntándole. Con fsync antes del rename, el nombre bueno solo aparece cuando el contenido ya está en la tarjeta."),
    falla("token-en-env", "token", "scripts",
          f"<code>verificar.py</code> dice: {sint('token-en-env', 'scripts')}",
          ["el token se filtró por los logs del enviador", "el token entra al contenedor como variable de entorno", "el receptor ya no pide token"],
          "Regresar el <code>--mount \"type=bind,src=$TOKEN,dst=/run/secretos/token,readonly\"</code> en <code>jetson/servicio.sh</code>. Una variable de entorno queda en la configuración del contenedor: <code>docker inspect enviador</code> la muestra a cualquiera del grupo docker, sale en <code>/proc/&lt;pid&gt;/environ</code> y en lo que alguien copie para pedir ayuda, y no se cambia sin recrear el contenedor. Como archivo de solo lectura solo lo lee el proceso y no sale en inspect; y con <code>--mount</code>, si el archivo falta, <code>docker run</code> falla claro en vez de crear un directorio. Además el enviador lo lee de <code>/run/secretos/token</code>: con <code>-e</code> ni siquiera lo encuentra."),
    falla("is-private", "red-local", "scripts",
          f"<code>verificar.py</code> dice: {sint('is-private', 'scripts')}",
          ["la red de la bodega cambió", "el receptor acepta cualquier dirección que Python llame «privada»", "alguien abrió un puerto en el router"],
          "Regresar <code>return any(ip in r for r in redes)</code> en <code>mac/receptor.py</code>: solo las redes de <code>--red</code>, o las tres de RFC 1918. En Python 3.6, <code>is_private</code> no es «RFC 1918»: también es verdadero para 127/8, 169.254/16, 0.0.0.0/8, 198.18/15 y redes de documentación (el comando de arriba lo muestra), y se salta <code>--red</code>: una Mac conectada a la VPN de una empresa (10.x) o a otra red aceptaría eventos y fotos de ahí. Las fotos alimentan el reentrenamiento de la estación 7: quien meta fotos falsas, envenena el modelo."),
    falla("sin-restart", "restart", "cortes",
          f"<code>verificar.py</code> dice: {sint('sin-restart', 'scripts')}, y {sint('sin-restart', 'cortes')}. Al rehacer <code>cortes.py</code>: {rehacer('sin-restart')}",
          ["la Jetson no arrancó Docker después del corte", "la banda se creó sin política de reinicio", "la banda truena al arrancar porque la cámara no está lista"],
          "Regresar <code>--restart unless-stopped</code> al <code>docker run</code> de la banda en <code>jetson/servicio.sh</code> y reinstalar (con las muestras: la captura de <code>entrada/anteriores/</code> de vuelta). Sin política (la de fábrica es «no»), Docker arranca con la Jetson pero no arranca el contenedor: la bodega se queda sin revisión hasta que alguien entre por SSH, y en la madrugada nadie se entera. <code>on-failure</code> tampoco sirve: después de un corte, el contenedor queda con código 0."),
    falla("sincrono-off", "wal", "mundo",
          f"<code>verificar.py</code> dice: {sint('sincrono-off', 'mundo')}",
          ["la base del buffer se corrompió", "SQLite ya no espera a que el commit llegue a la tarjeta", "la microSD está llena"],
          "Regresar <code>SQLITE_SYNC=FULL</code> en <code>caso.env</code>. Con OFF, SQLite le entrega los datos al sistema y sigue sin esperar a que lleguen a la microSD: si se va la luz, la base puede quedar corrupta (en la tabla de la documentación de SQLite, OFF en WAL es «no consistente»). NORMAL no corrompe, pero un corte puede deshacer los últimos commits: eventos que la banda ya decidió y que la Mac nunca verá, sin hueco, porque su seq también se pierde. FULL cuesta escrituras (el precálculo), no datos."),
    falla("disco-sin-guarda", "disco-lleno", "disco",
          f"<code>verificar.py</code> dice: {sint('disco-sin-guarda', 'disco')}. Al rehacer <code>disco.py</code>: {rehacer('disco-sin-guarda')}",
          ["el disco de prueba era muy chico", "guardar() deja que el «disk is full» suba y tumbe la banda", "el enviador no estaba corriendo"],
          "La captura salió de otro <code>buffer.py</code>, uno que deja subir el error: regresa la tuya (con las muestras: la captura de <code>entrada/anteriores/</code>) y vuelve a correr <code>disco-lleno.sh</code>. Si <code>guardar()</code> truena, Docker reinicia la banda, pero el disco sigue lleno: truena otra vez, una y otra vez, con espera creciente, y mientras tanto los productos pasan sin revisión. Lo que debe pasar: se pausan las fotos, se hace lugar (fotos enviadas, la reserva, lo enviado más viejo en lotes de 200) y solo si nada alcanza se pierde el evento, con un hueco en el seq. La banda nunca deja de decidir."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Un evento chico por producto, con un id que nace al guardarse, y nunca el video.",
    "Un buffer SQLite en la microSD (WAL, synchronous=FULL, un commit por evento) y las fotos dudosas escritas de forma atómica, con tope.",
    "Un enviador que confirma solo lo que la Mac guardó y reintenta con espera creciente, y un receptor que ignora los repetidos, con token y solo desde tu red.",
    "Banda y enviador con --restart unless-stopped, que vuelven solos después de un corte de luz.",
    "Las tres pruebas de romper: la red cortada sin perder ni duplicar, la luz cortada con la base sana, y el disco lleno sin que la banda se caiga.",
    "decision.json: lo que se llevan las estaciones 7 (las fotos dudosas para reentrenar) y 8 (el mismo buffer para las métricas).",
]

e["repaso"] = {
    "memo": "<b>Se guarda primero y se manda después.</b> Un evento por producto (≈ 320 B), nunca el video. Cada evento es un commit en SQLite (WAL, synchronous=FULL): un corte de luz se lleva a lo más el que estaba en curso. "
            "El id nace al guardar (<code>&lt;banda&gt;-&lt;arranque8&gt;-&lt;seq&gt;</code>); el enviador manda al menos una vez y la Mac ignora el repetido (<code>INSERT OR IGNORE</code>): una vez efectiva. El seq deja ver los huecos. "
            "Las fotos se escriben atómicas (temporal, fsync, rename, fsync de la carpeta) y antes que su fila. Con el disco lleno: fotos pausadas, luego hacer lugar con la reserva, y solo al final un evento perdido, con hueco. "
            "<code>--restart unless-stopped</code> los trae de vuelta con la Jetson; se prueba matando el proceso, no con <code>docker kill</code>. Token en archivo de solo lectura, solo la red local, y el riesgo de HTTP en claro dicho: HMAC o TLS es lo que sigue.",
    "trampa": "Lo que parece cierto y no lo es: que sin video no hay con qué reentrenar, que poner el id al mandar es lo mismo que al guardar, que «exactamente una vez» sale solo, que write ya dejó el dato en la tarjeta, que synchronous=OFF solo es «más rápido», que borrar libera lugar con el disco lleno, que docker kill prueba un reinicio, que RestartCount en 0 después de un corte quiere decir que no volvió, que on-failure sirve para un corte de luz, que un journal de ext4 protege a la microSD, que la hora de la Jetson es confiable sin internet, y que is_private de Python quiere decir «mi red».",
    "entrevista": [
        {"q": "Un dispositivo en campo se queda sin red por horas. ¿Cómo diseñas que no se pierdan sus eventos?", "a": "Guardar y reenviar: cada evento se escribe primero en un buffer durable en el dispositivo (una base local con un commit por evento y fsync), y un proceso aparte lo manda cuando hay red, en orden, con espera creciente y jitter entre intentos. Solo se marca enviado lo que el servidor confirmó. Dimensiono el buffer para los días que el negocio pide (aquí, uno; cabe más de dos semanas) y le pongo tope para que nunca llene el disco del sistema."},
        {"q": "Si reintentas, vas a mandar cosas dos veces. ¿Cómo evitas duplicados?", "a": "Acepto que la entrega es al menos una vez y hago que el procesamiento sea idempotente: cada evento lleva un id que nace cuando se guarda, no cuando se manda (dispositivo, arranque y número de secuencia), y el servidor guarda por esa llave con INSERT OR IGNORE. Un reenvío es un duplicado ignorado, y el número de secuencia me deja ver huecos: lo que se perdió de verdad."},
        {"q": "¿Cómo haces que un contenedor vuelva solo después de un corte de luz, y cómo lo pruebas?", "a": "Con --restart unless-stopped y el servicio de Docker habilitado en systemd: Docker arranca con el equipo y levanta el contenedor, y si el proceso sale con error, lo reintenta con espera creciente. Lo que no está listo al arrancar (la cámara, el engine) lo reviso dentro del proceso y salgo con error, porque un fallo al crear el contenedor en el arranque no se reintenta. Lo pruebo cortando la luz de verdad; en una máquina de desarrollo, matando el proceso por dentro, no con docker kill, que lo deja parado a mano."},
        {"q": "¿Qué le pasa a una base SQLite en una microSD cuando se va la luz?", "a": "Con WAL y synchronous=FULL, cada commit hace fsync del WAL: lo confirmado sobrevive y se pierde a lo más la transacción en curso; con NORMAL no se corrompe pero puede perder los últimos commits, y con OFF se puede corromper. Para archivos propios uso escritura atómica: temporal, fsync, rename y fsync de la carpeta. Y digo lo que el software no cubre: la tarjeta misma puede dañarse en un corte; para eso hay tarjetas industriales con protección o una UPS."},
        {"q": "El disco del dispositivo se llena. ¿Qué haces para que siga funcionando?", "a": "Que nunca truene la parte que decide: primero dejo de guardar lo que más pesa y menos falta (las fotos), luego hago lugar con lo ya enviado, y solo si nada alcanza pierdo un evento dejando un hueco visible en la secuencia. En SQLite, con el disco lleno hasta borrar escribe (el WAL crece), así que dejo un archivo de reserva que suelto al primer error y purgo en lotes chicos. Y lo pruebo llenando un disco de prueba, nunca el del sistema."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/borde-offline/CLAUDE.md",
    "guiado": "content/estaciones/borde-offline/prompts/guiado.md",
    "solo": "content/estaciones/borde-offline/prompts/solo.md",
    "romper_ayuda": "content/estaciones/borde-offline/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/borde-offline/prompts/romper-solo.md",
}

texto = json.dumps(e, ensure_ascii=False, indent=2) + "\n"
for prohibido in ("/private/tmp", "/var/folders", "/Users/", "claude-501", "scratchpad", "<repo>", "[código"):
    assert prohibido not in texto, prohibido
assert not re.search(r"\b" + re.escape(USUARIO) + r"\b", texto), "el usuario de la máquina de prueba"
assert len(SECCIONES_JETSON) == len(set(SECCIONES_JETSON)), SECCIONES_JETSON
(APP / "content/estaciones/borde-offline.json").write_text(texto)
pendientes = [x for g in G for x in g["comandos"] if x["donde"] in ("jetson", "mac-jetson") and x["salida"] is None]
print("ok", len(texto), "· salidas pendientes de la Jetson:", len(pendientes), "·", ", ".join(SECCIONES_JETSON))
