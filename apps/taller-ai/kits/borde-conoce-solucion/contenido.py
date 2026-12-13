"""Arma content/estaciones/borde-conoce.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/b1 && bash probar-fallas.sh /ruta/b1   # deja /ruta/b1.log y /ruta/b1-fallas.log
    python3 contenido.py /ruta/b1                               # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num(). Lo que
solo pasa en la Jetson (por SSH o en la consola serie) y lo que la Mac hace con la Jetson o su microSD va con
«donde: jetson» o «donde: mac-jetson», y su salida sale de corridas/jetson.log, o queda null hasta que el dueño corra la
hoja de la fase B1 (docs/plan-dojo-gpu-casa-y-borde.md). Lo que sale de una muestra se dice muestra.
"""
import ast
import getpass
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-conoce"
APP = SOL.parent.parent
RUTA = str(CARPETA)


def limpia(t: str) -> str:
    """Las rutas y el usuario de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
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


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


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


# La corrida en la Jetson del dueño: corridas/jetson.log, con una sección «### nombre» por comando (las de abajo). Mientras
# no exista, o falte una sección, ese comando queda con salida null («Salida pendiente» en la página). Nunca se inventa.
JETSON_LOG = SOL / "corridas" / "jetson.log"
JETSON = limpia(JETSON_LOG.read_text()) if JETSON_LOG.exists() else ""


def de_jetson(seccion: str):
    return L(seccion, JETSON) if re.search(r"^### " + re.escape(seccion) + r"$", JETSON, re.M) else None


def jet(seccion, code_, nota, donde="jetson"):
    """Un comando que corre en la Jetson (o en la Mac con la Jetson o su microSD): su salida sale de corridas/jetson.log o queda pendiente."""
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
assert CASO["L4T_MIN"] == "32.7" and CASO["RIEL_ENTRADA"] == "POM_5V_IN" and CASO["VOLTAJE_MIN_MV"] == "4750" and CASO["CARGA_MIN"] == "5", CASO
BYTES_ZIP = int(CASO["BYTES_IMAGEN"])

MEM = L("pc memoria")
MEM_TOTAL = num(r"total ([\d,]+) MiB", MEM)
MEM_CON = num(r"con escritorio ([\d,]+) disponibles", MEM)
MEM_SIN = num(r"sin él ([\d,]+)", MEM)
MEM_ESC = num(r"el escritorio cuesta ([\d,]+) MiB", MEM)
MEM_PCT = num(r"= (\d+) % de la memoria", MEM)
SD = L("pc sd")
SD_IMG = num(r"adentro, la imagen: ([\d.]+) GB", SD)
SD_40 = num(r" a 40 MB/s →\s+([\d.]+) min", SD)
SD_20 = num(r" a 20 MB/s →\s+([\d.]+) min", SD)
SD_80 = num(r" a 80 MB/s →\s+([\d.]+) min", SD)
CARGA = L("pc carga")
CARGA_S = num(r"= (\d+) s = ", CARGA)
CARGA_MIN_TXT = num(r"s = ([\d.]+) min", CARGA)
TEG = L("p7 tegra")
T_MAX = num(r"Temperatura máxima \(CPU o GPU\):\*\* ([\d.]+) °C", TEG)
MW_PROM = num(r"Entrada de 5 V:\*\* ([\d,]+) mW en promedio", TEG)
MV_MIN = num(r"el voltaje más bajo, (\d+) mV", TEG)
USB = L("p7 micro-usb")
MV_USB = num(r"el voltaje más bajo, (\d+) mV", USB)
AVISOS_USB = num(r"sobrecorriente o bajo voltaje\):\*\* (\d+)", USB)
VERS = L("p2 versiones")
FICHA = L("p6 ficha")
REPOSO_MW = num(r"entrada en reposo \d+ mV, (\d+) mW", FICHA)
SWAP_MB = num(r"swap ([\d,]+) MiB \(zram\)", FICHA)
assert "GRABAR" in num(r"(jetbot-jp45[^\n]*)", VERS) and "ValueError" in num(r"(orin-nano[^\n]*)", VERS)


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "conoce", "patron": "edge", "rama": "borde", "etapa": "orquestacion", "num": 1,
    "titulo": "Conoce la caja: la Jetson Nano, lista para trabajar", "nav": "Conoce la caja",
    "pregunta": "Te dan una Jetson Nano dentro de un robot, con una microSD de quién sabe cuándo. ¿Qué es exactamente, qué software trae, "
                "cómo la dejas con el JetPack correcto, tu usuario y tu llave, sin escritorio, y cómo sabes que su fuente aguanta antes de pedirle un modelo?",
    "version": "2026-12-12",
}

e["mapa"] = {
    "resumen": "La bodega del súper en línea pone una cámara sobre cada banda de empaque y, junto a ella, una <b>Jetson Nano</b>: una computadora del tamaño de una mano con una GPU de NVIDIA adentro, que decide sin internet si el producto es el de la orden. "
               "Antes de pedirle un modelo hay que <b>conocer la caja</b>: qué tarjeta es, qué software trae (<b>L4T</b> y <b>JetPack</b>, y con ellos qué <b>TensorRT</b>), cuánta memoria le queda (4 GB que comparten CPU y GPU), si su fuente aguanta y quién puede entrar. "
               "Aquí la dejas <b>exactamente</b> como la piden las estaciones que siguen: JetPack 4.6.x, tu usuario con tu llave de la Mac, el SSH solo con llave, sin escritorio, en el modo de energía MAXN, y 5 minutos de carga que dicen si la fuente aguanta. "
               "En tu Mac escribes tres programas: <code>ficha.py</code> lee lo que dejó la Jetson y arma su ficha, <code>tegra.py</code> lee la prueba de carga, y <code>revisar.py</code> dice criterio por criterio qué está y qué falta. "
               "Cada término se explica abajo, en el paso donde se usa. <b>Dónde corre:</b> grabar la microSD y lo que escribes, en tu Mac; la primera configuración, en la consola serie (desde la Mac, por un cable USB); lo demás, en la Jetson por SSH. Mientras no traigas lo tuyo, el kit trae <b>muestras</b> del laboratorio con la forma exacta de una captura real.",
    "entra": [
        "una Jetson Nano de 4 GB (aquí, la de un JetBot de Waveshare), con su microSD, una fuente de barril de 5 V y 4 A y un cable micro-USB de datos",
        "tu Mac, con Python 3.10 o más nuevo, el cliente de SSH que ya trae, un lector de microSD y Docker (solo para probar los scripts de la Jetson con Python 3.6)",
        "un cable de red de la Jetson al router de tu casa o de la bodega, en la misma red que tu Mac",
    ],
    "sale": [
        "la Jetson con JetPack 4.6.x (L4T R32.7.x, TensorRT 8.2), tu usuario y tu llave, el SSH solo con llave, sin escritorio y en MAXN",
        "<code>pipeline/ficha.py</code> → <code>jetson.json</code> y <code>jetson.md</code>: la ficha de tu Jetson (tarjeta, software, memoria, disco, energía, usuarios y sshd)",
        "<code>pipeline/tegra.py</code> → <code>carga.json</code> y <code>carga.md</code>: 5 minutos de carga, la temperatura, la potencia y el voltaje más bajo",
        "<code>pipeline/revisar.py</code> → <code>revision.json</code> y <code>revision.md</code>: 15 criterios, de la tarjeta a «root no entra», cada uno con lo que se leyó y qué hacer",
    ],
    "escala": [
        {"que": "El equipo", "ref": "una Jetson Nano de 4 GB por banda de empaque, en su caja, con cámara y sin monitor",
         "taller": "la de tu JetBot, por su ficha. Hasta que la pongas, la MUESTRA del laboratorio: una B01 en un Waveshare JetBot AI Kit"},
        {"que": "El software", "ref": "JetPack 4.6.x (L4T R32.7.x): el último que soporta la Nano, con TensorRT 8.2 y Python 3.6",
         "taller": "igual: la imagen de microSD de JetPack 4.6.1 (la última que publica NVIDIA para la Nano); 4.6.2 a 4.6.6 llegan por apt"},
        {"que": "Quién entra", "ref": "solo el equipo de la bodega, con llaves; nadie con una contraseña de fábrica",
         "taller": "tú, con <code>~/.ssh/jetson-dojo</code> desde tu Mac"},
        {"que": "La memoria", "ref": "4 GB compartidos por CPU y GPU, sin escritorio: el modelo y la cámara se quedan con lo que sobra",
         "taller": f"con la muestra: {MEM_TOTAL} MiB en total; {MEM_CON} disponibles con escritorio y {MEM_SIN} sin él"},
        {"que": "La fuente", "ref": "un barril de 5 V y 4 A por banda, porque la Jetson trabaja todo el turno",
         "taller": f"la tuya, medida con 5 minutos de carga. Con la muestra: {MW_PROM} mW de promedio y el voltaje más bajo, {MV_MIN} mV"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de tocar la Jetson, las cuentas de servilleta de la caja: si hay que grabar la microSD (y cuánto tarda), cuánta memoria se come el escritorio, qué fuente alcanza y cuánto dura la prueba de carga. "
             "Cada una en la bodega (con los supuestos del caso) y en tu equipo (con las muestras del kit hasta que traigas lo tuyo).",
    "cuentas": [
        {"id": "jetpack", "pregunta": "¿Hay que grabar la microSD otra vez?",
         "formula": "la L4T de /etc/nv_tegra_release (R32, REVISION 7.1 → 32.7.1) contra L4T_MIN = 32.7, comparadas como números: (32, 7, 1) ≥ (32, 7)",
         "ref": {"cuenta": "la imagen del JetBot (jetbot-043_nano-4gb-jp45): JetPack 4.5 = L4T R32.5.0, con TensorRT 7.1", "valor": "32.5 < 32.7: se graba JetPack 4.6.1 (TensorRT 8.2, el que entiende el ONNX de la estación 2)"},
         "taller": {"cuenta": "las 7 capturas de muestra", "valor": "R32.7.1 y R32.7.6: ya está; R32.5.0: se graba; R36.4.3 (una Orin): no es una Nano"},
         "decide": "Si tu L4T es menor que 32.7, el paso 3 graba la microSD. Si ya es 32.7.x, te lo saltas. Como texto, «32.10» sería menor que «32.7»: por eso se compara como números.",
         "conceptos": ["l4t-jetpack"],
         "comprueba": cmd(PY("pc jetpack"), L("pc jetpack"), "En tu Mac.")},
        {"id": "sd", "pregunta": "¿Cuánto tarda grabar la microSD?",
         "formula": "tiempo = tamaño de la imagen descomprimida ÷ lo que escribe la microSD por segundo",
         "ref": {"cuenta": f"el zip pesa {BYTES_ZIP:,} bytes (≈ {BYTES_ZIP / 1e9:.2f} GB); adentro trae <code>sd-blob-b01.img</code>, de 13,816,037,376 bytes (≈ {SD_IMG} GB, el índice del zip de NVIDIA)", "valor": f"{SD_IMG} GB a 40 MB/s: {SD_40} min. NVIDIA dice ≈ 10 min con Etcher por USB 3, escribir y validar"},
         "taller": {"cuenta": f"los mismos {SD_IMG} GB, de 20 a 80 MB/s (supuesto: según la microSD y el lector)", "valor": f"de {SD_80} a {SD_20} min; más el CRC (1 a 3 min) y bajar el zip, según tu internet"},
         "decide": "Graba con <code>/dev/rdiskN</code> (sin el caché de macOS), que es bastante más rápido que <code>/dev/diskN</code>, y en una microSD de 32 GB o más (NVIDIA pide 32 GB UHS-1 como mínimo): la imagen sola ya ocupa 13.8 GB. Si tarda más de 30 min, el lector o la microSD son lentos.",
         "conceptos": ["imagen-sd"],
         "comprueba": cmd(PY("pc sd"), SD, "En tu Mac. Los tamaños son los de NVIDIA; las velocidades, supuestos: el paso 3 da las tuyas.")},
        {"id": "memoria", "pregunta": "¿Cuánto cuesta dejar prendido el escritorio?",
         "formula": "lo disponible (MemAvailable) sin escritorio − lo disponible con escritorio; contra MEM_DISPONIBLE_MIN_MB = 2,800 (supuesto del kit)",
         "ref": {"cuenta": "GNOME en una Nano de 4 GB (dusty-nv: «alrededor de 800 MB»)", "valor": "casi una quinta parte de la memoria que CPU y GPU comparten"},
         "taller": {"cuenta": "las dos capturas del laboratorio", "valor": f"{MEM_SIN} − {MEM_CON} = {MEM_ESC} MiB ({MEM_PCT} % de {MEM_TOTAL}); con escritorio no llega a 2,800, sin él sí"},
         "decide": "Sin escritorio: <code>systemctl set-default multi-user.target</code>. La Jetson de la banda no tiene monitor; ese espacio es para el engine de TensorRT y la cámara.",
         "conceptos": ["memoria-unificada", "multi-user"],
         "comprueba": cmd(PY("pc memoria"), MEM, "En tu Mac, con tu memoria() y las dos capturas de muestra.")},
        {"id": "fuente", "pregunta": "¿Qué fuente alcanza?",
         "formula": "P = V × I: micro-USB 5 V × 2 A = 10 W; barril 5 V × 4 A = 20 W; contra los 10 W del modo MAXN, más la tarjeta, la cámara y el USB",
         "ref": {"cuenta": "una Jetson trabajando todo el turno, con cámara y ventilador", "valor": "el barril de 20 W con el jumper J48: el micro-USB va al límite"},
         "taller": {"cuenta": "las dos muestras de carga", "valor": f"con barril, el voltaje más bajo fue {MV_MIN} mV; con micro-USB, {MV_USB} mV y {AVISOS_USB} avisos de sobrecorriente del kernel"},
         "decide": f"Si el voltaje baja de {CASO['VOLTAJE_MIN_MV']} mV (5 V − 5 %) o el kernel avisa «OC ALARM», la fuente se queda corta: barril con J48 antes de la estación 2.",
         "conceptos": ["fuente-j48", "ina3221"],
         "comprueba": cmd(PY("pc fuente"), L("pc fuente"), "En tu Mac.")},
        {"id": "carga", "pregunta": "¿Cuánto dura la prueba de carga, y cuántas líneas deja?",
         "formula": "30 s de reposo + CARGA_MIN × 60 + 60 s de enfriar; tegrastats y el voltaje, una línea por segundo",
         "ref": {"cuenta": "5 min con los 4 núcleos al 100 %", "valor": f"{CARGA_S} s = {CARGA_MIN_TXT} min, {CARGA_S} líneas de tegrastats"},
         "taller": {"cuenta": "carga.py 5 en tu Jetson", "valor": f"lo mismo: {CARGA_MIN_TXT} min con la Jetson en la mesa, el barril puesto y nadie más usándola"},
         "decide": "Con menos de 5 minutos, ni el calor ni la fuente alcanzan a verse: <code>tegra.py</code> rechaza una carga corta.",
         "conceptos": ["tegrastats"],
         "comprueba": cmd(PY("pc carga"), CARGA, "En tu Mac, con caso.env.")},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("jetson-nano", "Jetson Nano y el JetBot", "NVIDIA Jetson Nano Developer Kit, carrier board",
      "Una computadora de NVIDIA del tamaño de una mano: un módulo con CPU ARM de 4 núcleos y una GPU Maxwell de 128 núcleos, sobre una tarjeta con los conectores. El JetBot es un robot que la lleva.",
      "Como el motor de un coche (el módulo) atornillado a su chasis (la tarjeta), dentro de una carrocería (el robot).",
      "Es lo que va junto a la cámara de la banda: corre el modelo ahí mismo, sin internet.",
      "Confundir la tarjeta A02 (un conector de cámara) con la B01 (dos), o la Nano con una Orin Nano: otra familia, otro software."),
    c("l4t-jetpack", "L4T y JetPack", "Linux for Tegra, JetPack SDK",
      "L4T es el Linux de NVIDIA para Jetson (kernel, drivers, Ubuntu). JetPack es L4T más CUDA, cuDNN y TensorRT. La versión de L4T está en /etc/nv_tegra_release: R32 REVISION 7.1 = L4T 32.7.1 = JetPack 4.6.1.",
      "Como la versión de Android de un teléfono: decide qué apps (aquí, qué TensorRT) puede correr.",
      "TensorRT 8.2 (JetPack 4.6.x) es el que entiende el ONNX de la estación 2. La Nano se quedó en JetPack 4: el 5 y el 6 no la soportan.",
      "Leer «Ubuntu 18.04» y creer que eso dice el JetPack: se lee nv_tegra_release, y se compara como números."),
    c("memoria-unificada", "Memoria unificada", "unified memory (shared CPU/GPU DRAM)",
      "En la Jetson no hay memoria aparte para la GPU: los mismos 4 GB de RAM son del sistema, de la CPU y de la GPU. Lo que usa uno, no lo tiene el otro.",
      "Como un departamento de un cuarto: la sala, el comedor y la recámara son el mismo espacio.",
      "Cada MiB del escritorio o de un servicio que nadie usa es un MiB menos para el modelo y la cámara.",
      "Buscar «la memoria de la GPU» en nvidia-smi: en la Jetson no hay nvidia-smi; la memoria se mira en tegrastats (RAM)."),
    c("imagen-sd", "La imagen de la microSD y /dev/rdisk", "SD card image, raw disk device",
      "Un archivo con el contenido exacto de una microSD, byte por byte. dd lo escribe encima de todo el disco. En la Mac, /dev/rdiskN es el disco «crudo», sin caché: mucho más rápido.",
      "Como imprimir un periódico con su plancha: no se copian archivos, se estampa la página completa.",
      "Así se instala JetPack en la Nano: sin instalador, la imagen ya es el sistema.",
      "Equivocarse de diskN: dd no pregunta, y escribe encima de lo que sea. Por eso grabar-sd.sh rechaza disk0 y el disco de arranque."),
    c("crc-huella", "CRC y huella sha256", "CRC-32 checksum, SHA-256 hash",
      "Números que salen de los bytes de un archivo: si cambia uno, cambian. El zip guarda el CRC de lo que trae (unzip -t lo revisa). El sha256 sirve para comparar dos descargas o saber de qué captura salió algo.",
      "Como el número de serie de un billete: si no coincide, no es el mismo.",
      "NVIDIA no publica sha256 de la imagen: el CRC y el tamaño dicen si la descarga llegó completa. Y jetson.json guarda la huella de la captura de la que salió.",
      "Comparar por nombre o por fecha: una captura nueva se llama igual que la vieja."),
    c("consola-serie", "La consola serie", "serial console (USB CDC ACM)",
      "Una terminal de texto que viaja por el cable micro-USB: la Jetson aparece en la Mac como /dev/cu.usbmodem… y screen la abre a 115200 baudios. No necesita red ni monitor.",
      "Como hablarle a alguien por el interfón del edificio cuando todavía no tiene teléfono.",
      "Es la forma de configurar una Nano por primera vez sin monitor, y la puerta de atrás si el SSH falla.",
      "Usar un cable micro-USB que solo carga: la Mac no ve ningún puerto."),
    c("fuente-j48", "Fuente de barril y el jumper J48", "barrel jack power (J25), power select jumper J48",
      "La Nano acepta 5 V por micro-USB (2 A, 10 W) o por el conector redondo J25 (4 A, 20 W). El jumper J48 le dice que tome la energía del barril.",
      "Como elegir entre la toma del celular y la del refrigerador: el puente dice de cuál se alimenta.",
      "La configuración sin monitor de NVIDIA pide el barril (el micro-USB queda para la consola), y bajo carga el micro-USB se queda corto.",
      "Conectar el barril sin el J48: la tarjeta lo ignora y sigue en el micro-USB."),
    c("oem-config", "La configuración inicial", "first-boot setup (oem-config)",
      "La primera vez que arranca una imagen de NVIDIA, pregunta idioma, zona horaria, usuario y contraseña, y red. Sin monitor, esas preguntas salen en la consola serie.",
      "Como estrenar un teléfono: antes de usarlo, te pide tu cuenta y tu idioma.",
      "Ahí se crea tu usuario con tu contraseña: nunca el de fábrica.",
      "Cerrar screen a la mitad y desconectar: la Jetson se queda esperando, y no tiene usuario para entrar por SSH."),
    c("usuario-fabrica", "Usuarios de fábrica", "default credentials (jetbot/jetbot)",
      "Usuarios que vienen con una contraseña publicada: la imagen del JetBot entra con jetbot/jetbot. Cualquiera que lea la guía la sabe.",
      "Como una caja fuerte con la combinación de fábrica: 0000.",
      "Una Jetson en la red de la bodega con jetbot/jetbot es una puerta abierta, por SSH o con un teclado.",
      "Cambiar el sshd a solo llave y dejar al usuario: la contraseña sigue sirviendo en la consola. passwd -l la bloquea."),
    c("llave-ssh", "Llave de SSH", "SSH key pair (ed25519)",
      "Dos archivos: la llave privada, que se queda en tu Mac, y la pública (.pub), que se copia a la Jetson. Entrar es probar que tienes la privada, sin mandarla.",
      "Como un candado y su llave: repartes candados (la .pub) y solo tú abres con la llave.",
      "Sin contraseñas, nadie en la red puede adivinar la entrada; y la Mac entra sin teclear, lo que piden los scripts.",
      "Copiar la privada a la Jetson o pegarla en un chat: entonces ya no es privada."),
    c("openssh-76", "sshd en OpenSSH 7.6", "OpenSSH 7.6 sshd_config",
      "El servidor de SSH de Ubuntu 18.04. Lee /etc/ssh/sshd_config y el primer valor que encuentra gana. No tiene Include para sshd_config (llegó en la 8.2): una carpeta sshd_config.d se ignora.",
      "Como un reglamento que se lee de arriba abajo: la primera regla de cada tema es la que vale.",
      "Por eso usuario.sh pone el bloque «solo llave» hasta arriba del archivo, no en sshd_config.d.",
      "Copiar el truco de Ubuntu 22.04 (un archivo en sshd_config.d) y creer que ya quedó: sshd -T dice la verdad."),
    c("multi-user", "Sin escritorio: multi-user.target", "systemd default target",
      "systemd arranca el sistema hasta un «target». graphical.target incluye el escritorio; multi-user.target, todo menos el escritorio. systemctl set-default elige cuál, desde el siguiente arranque.",
      "Como un edificio que puede abrir con o sin el salón de fiestas: sin él, queda más espacio.",
      "Una Jetson de banda no tiene monitor: el escritorio solo gasta memoria y CPU.",
      "Apagar el escritorio con un monitor conectado y creer que se descompuso: está en la terminal de texto (Ctrl+Alt+F1)."),
    c("nvpmodel", "Modos de energía", "nvpmodel (MAXN, 5W)",
      "La Nano tiene dos modos: MAXN (0), 10 W, 4 núcleos a 1479 MHz y la GPU a 921.6 MHz; y 5W (1), 2 núcleos a 918 MHz y la GPU a 640 MHz. nvpmodel -q dice cuál; -m lo cambia, y se queda al reiniciar.",
      "Como el modo ahorro de batería de un teléfono: dura más, pero corre menos.",
      "Las mediciones de la rama se hacen en MAXN: en 5W, el modelo corre más lento y la latencia no es comparable.",
      "No revisar el modo y medir en 5W: «la Jetson es lenta» cuando en realidad está a la mitad."),
    c("tegrastats", "tegrastats", "tegrastats utility",
      "La herramienta de NVIDIA que, cada intervalo, escribe una línea con la RAM, la swap, cada núcleo y su reloj, la GPU (GR3D_FREQ), las temperaturas y la potencia de cada riel.",
      "Como el tablero de un coche: velocidad, revoluciones y temperatura en una sola mirada.",
      "En la Jetson no hay nvidia-smi: tegrastats es cómo se ve qué pasa por dentro mientras corre el modelo.",
      "Leer los mW como promedio: cada riel dice «actual/promedio»."),
    c("ina3221", "Los rieles y la sobrecorriente", "INA3221 power monitor, POM_5V_IN, soctherm OC ALARM",
      "El INA3221 es un sensor que mide voltaje, corriente y potencia de 3 rieles. En la Nano: POM_5V_IN (la entrada), POM_5V_GPU y POM_5V_CPU. Si la corriente se pasa, el kernel avisa «soctherm: OC ALARM».",
      "Como el medidor de luz de una casa, con uno por cuarto.",
      "El voltaje de la entrada bajo carga dice si la fuente aguanta antes de que la Jetson se reinicie sola.",
      "Copiar el nombre de una Orin (VDD_IN): cada familia nombra distinto sus rieles; se lee de la captura."),
    c("zram", "zram", "zram compressed swap",
      "Swap que vive en la propia RAM, comprimida: lo que no cabe se comprime en lugar de irse a la microSD. JetPack la prende con 4 dispositivos (/dev/zram0 a zram3), ≈ 1,978 MiB en total.",
      "Como hacer espacio en un clóset doblando la ropa al vacío: cabe más, pero sacarla cuesta trabajo.",
      "Da aire cuando la memoria aprieta, sin gastar la microSD; pero si se usa mucho, todo se alenta.",
      "Contarla como memoria libre: es un colchón, no memoria de más."),
    c("python36", "Python 3.6 en la Jetson", "Python 3.6 compatibility",
      "JetPack 4.6 trae Ubuntu 18.04 con Python 3.6.9. No existen subprocess.run(capture_output=, text=) (3.7), dataclasses (3.7), from __future__ import annotations (3.7) ni := (3.8).",
      "Como escribirle a alguien con un teléfono viejo: si usas emojis nuevos, le llegan cuadritos.",
      "Lo que corre en la Jetson se escribe para 3.6 y se prueba en la Mac con Docker (python:3.6-slim) antes de copiarlo.",
      "Probarlo solo en la Mac con Python 3.14: corre perfecto, y truena en la Jetson."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene tres mitades. <b>Para la Jetson</b> (Python 3.6, sin paquetes): <code>leer-jetson.py</code> (solo lee y deja una captura), <code>carga.py</code> (5 minutos de carga con <code>tegrastats</code> y el voltaje) y <code>usuario.sh</code> (tu usuario, tu llave y el SSH solo con llave). "
               "<b>Para tu Mac, con la Jetson</b>: <code>grabar-sd.sh</code> (graba la microSD con guardas), <code>consola-serie.sh</code> (la primera vez, sin monitor) y <code>probar-ssh.sh</code> (la prueba desde la Mac). "
               "<b>Para tu Mac, solo</b>: lo que escribes, el catálogo de versiones (L4T → JetPack → TensorRT) y 16 <b>muestras</b> (7 capturas de la Jetson, 3 de carga, 3 de la Mac y 3 identificaciones a mano) con la forma exacta de las reales: no son de ninguna Jetson. En <code>entrada/</code>, las del laboratorio, para que todo el Guiado corra antes de tocar tu Jetson.",
    "trae": [
        {"que": "jetson/leer-jetson.py y jetson/carga.py", "detalle": "Para Python 3.6 y sin paquetes, con <code>sudo</code>. El primero lee <code>nv_tegra_release</code>, los paquetes, la memoria, la swap, el disco, <code>nvpmodel -q</code>, el arranque, los usuarios (sin hashes: solo si la contraseña es la de fábrica), <code>sshd -T</code>, el INA3221, las cámaras, la red y los avisos del kernel. El segundo: 30 s de reposo, 5 min de carga y 60 s de enfriar."},
        {"que": "jetson/usuario.sh y jetson/sshd-dojo.conf", "detalle": "Crea tu usuario (si no existe), pone tu llave, espera a que confirmes que entra, pone el bloque «solo llave» hasta arriba de <code>/etc/ssh/sshd_config</code> (con respaldo y <code>sshd -t</code>) y bloquea la contraseña de <code>jetbot</code> y <code>nvidia</code>."},
        {"que": "mac/grabar-sd.sh, mac/consola-serie.sh y mac/probar-ssh.sh", "detalle": "<code>grabar-sd.sh</code> revisa el CRC, el tamaño y el sha256 del zip y que traiga una sola imagen <code>.img</code>; rechaza <code>disk0</code>, el disco de arranque y los discos virtuales; pide un disco externo o removible de 128 GB o menos donde quepa la imagen, te pide escribirlo otra vez y graba con <code>unzip -p | dd</code>. <code>consola-serie.sh</code> abre <code>sudo screen</code> a 115200. <code>probar-ssh.sh</code> prueba tu llave, que sin llave no entra nadie y que root no entra."},
        {"que": "caso.env y mundo/catalogo.json", "detalle": "Los números del caso, cada uno con su fuente: L4T_MIN (32.7), la imagen y su tamaño, la memoria (3,500 y 2,800 MiB), el disco (16 GB), el modo (MAXN), el riel (POM_5V_IN), el voltaje (4,750 mV), la carga (5 min) y las temperaturas. El catálogo: 10 versiones de L4T R32 con su JetPack, TensorRT y CUDA."},
        {"que": "verificar.py y romper.py", "detalle": "Los 8 checks (de <code>mundo</code> a <code>listo</code>) y las 6 fallas: un script de la Jetson «modernizado» para Python 3.7, el SSH con contraseña, el JetPack del JetBot aceptado, el riel de una Orin, una captura nueva con jetbot/jetbot y el script de grabar sin su guarda."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/ficha.py", "hace": "Pasos 2 y 6: las secciones de la captura, la L4T y su JetPack, si se graba, la memoria (con y sin escritorio) y la ficha completa."},
        {"archivo": "pipeline/tegra.py", "hace": "Paso 7: cada línea de tegrastats, las filas de la carga y el resumen: temperatura, potencia, voltaje mínimo y veredicto."},
        {"archivo": "pipeline/revisar.py", "hace": "Paso 8: los criterios del JetPack, los usuarios de fábrica, el sshd, el escritorio y solo llave; revision.json y revision.md."},
    ],
    "requisitos": [
        "Una Mac con Python 3.10 o más nuevo (se probó con 3.14.3), sin paquetes, el cliente de SSH que ya trae y Docker (para probar los scripts de la Jetson con python:3.6-slim)",
        "Para los pasos 3 a 9: la Jetson Nano de 4 GB, una microSD de 32 GB o más (mejor 64 GB, A1/U3), un lector de microSD, la fuente de barril de 5 V y 4 A (plug 2.1 × 5.5 mm, positivo al centro), el jumper J48, un cable micro-USB de datos y un cable de red",
        f"Internet en la Mac para bajar la imagen de JetPack 4.6.1 ({BYTES_ZIP:,} bytes)",
    ],
    "sustituciones": [
        {"nube": "La Jetson del laboratorio", "local": "Las MUESTRAS del laboratorio en entrada/, hasta que traigas las capturas de la tuya", "diferencia": "Tienen la forma exacta de las reales, pero sus números no son de ninguna Jetson: la ficha, la carga y la revisión lo dicen («MUESTRA del kit») hasta que pongas las tuyas."},
        {"nube": "La imagen de NVIDIA, configurada por la consola serie", "local": "La imagen del JetBot (JetPack 4.5) o un monitor con teclado", "diferencia": "Con monitor y teclado, la configuración inicial sale en la pantalla, sin consola serie. La imagen del JetBot trae L4T R32.5: sirve para el robot, pero no para TensorRT 8.2; la rama la regraba."},
        {"nube": "Una Jetson Nano", "local": "Una Jetson Orin Nano", "diferencia": "Otra familia: L4T R36 (JetPack 6), Ubuntu 22.04, Python 3.10, 8 GB, y el riel de entrada se llama VDD_IN. ficha.py la rechaza: esta rama es de la Nano original."},
    ],
    "arranque": "unzip borde-conoce.zip && cd borde-conoce\npython3 verificar.py mundo scripts entrada",
    "python": "python3",
}

# ---------------------------------------------------------------- el guiado
SSH_CONFIG = "cat >> ~/.ssh/config <<'CONF'\n\nHost jetson-dojo\n  HostName 192.168.1.60\n  User dojo\n  IdentityFile ~/.ssh/jetson-dojo\n  IdentitiesOnly yes\nCONF"
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.10 o más, las 16 muestras, los scripts de la Jetson y de la Mac sanos, y las capturas del laboratorio en entrada/.",
    conceptos=["jetson-nano"],
    explica="Lo que se piensa en esta estación corre en tu Mac; lo que se hace en la Jetson, con los scripts del kit. En la Mac no hace falta nada más que Python (y Docker para el paso 1): el kit no usa paquetes. "
            "<code>verificar.py mundo scripts entrada</code> revisa Python, las muestras, el catálogo y <code>caso.env</code>; que los scripts de la Jetson sean de Python 3.6 y los de bash tengan saltos de línea de Linux; que el sshd sea solo con llave y que <code>grabar-sd.sh</code> tenga sus guardas; y que <code>entrada/</code> traiga la identificación y las capturas. Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version", L("p0 python")),
        cmd("find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts entrada", L("p0 verificar")),
        cmd(f"{V} identifica ficha tegra revisar listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada."),
    ],
    verifica="<code>verificar.py mundo scripts entrada</code> en verde: Python 3.10 o más, las 16 muestras, 10 versiones de L4T, <code>caso.env</code> con las cifras del laboratorio, los scripts sanos y la identificación y las capturas en <code>entrada/</code> (si son muestras, lo dice).",
    ojo="El kit es para la Jetson Nano original (L4T R32). Si tu caja es una Orin Nano, el paso 2 lo dice: es otra familia y otra rama.",
))

G.append(dict(n=1, id="scripts", titulo="Los scripts: dónde corre cada uno, y los de la Jetson en Python 3.6",
    objetivo="Saber qué hace cada script, en qué máquina corre, y probar los de la Jetson con Python 3.6 antes de copiarlos.",
    conceptos=["python36"],
    explica="La Jetson se arregla con scripts, no a mano: así se puede repetir y revisar. Tres corren <b>en la Jetson</b>: <code>leer-jetson.py</code> y <code>carga.py</code> solo leen y miden; <code>usuario.sh</code> cambia usuarios y el SSH, una vez. Tres corren <b>en tu Mac</b>: <code>grabar-sd.sh</code>, <code>consola-serie.sh</code> y <code>probar-ssh.sh</code>. "
            "La Jetson trae <b>Python 3.6.9</b> (Ubuntu 18.04) y ahí no existen cosas que hoy son comunes: <code>subprocess.run(capture_output=True, text=True)</code> truena con un <code>TypeError</code>. Por eso los scripts de la Jetson usan <code>stdout=subprocess.PIPE</code> y <code>universal_newlines=True</code>, y se prueban en tu Mac dentro de un contenedor con Python 3.6 (<code>python:3.6-slim</code>, que en una Mac con chip de Apple también es aarch64, como la Jetson). "
            "En el contenedor no hay INA3221 ni <code>nv_tegra_release</code>: <code>leer-jetson.py</code> no truena, dice qué no encontró.",
    codigo=[archivo("jetson/leer-jetson.py", "python", "Viene en el kit: corre en la Jetson en el paso 6, con <code>sudo</code>. Solo lee.", base=KIT)],
    comandos=[
        cmd("file jetson/* mac/*", L("p1 file"), "Los .sh y los .py, texto con saltos de Linux."),
        cmd("for f in jetson/*.sh mac/*.sh; do bash -n \"$f\" && echo \"$f: sintaxis ok\"; done", L("p1 bash"), "<code>bash -n</code> lee el script sin correrlo: solo revisa la sintaxis."),
        cmd("docker run --rm -v \"$PWD/jetson:/jetson:ro\" python:3.6-slim sh -c \\\n  'python3 --version; uname -m; for f in /jetson/*.py; do python3 -c \"import sys; compile(open(sys.argv[1]).read(), sys.argv[1], \\\"exec\\\")\" \"$f\" && echo \"$f: compila en 3.6\"; done'",
            L("p1 py36"), "La primera vez baja la imagen <code>python:3.6-slim</code> (≈ 40 MB). La Jetson trae 3.6.9; el contenedor, 3.6.15: la misma versión del lenguaje."),
        cmd("docker run --rm -v \"$PWD/jetson:/jetson:ro\" python:3.6-slim sh -c \\\n  'python3 /jetson/leer-jetson.py --help; echo; python3 /jetson/carga.py --help'", L("p1 ayuda")),
        cmd("docker run --rm -v \"$PWD/jetson:/jetson:ro\" python:3.6-slim sh -c \\\n  'python3 /jetson/leer-jetson.py --salida /tmp/c.txt > /dev/null; grep -c . /tmp/c.txt; sed -n \"s/^### //p\" /tmp/c.txt | tr \"\\n\" \" \"; echo; sed -n \"/^### energia/,/^### camaras/p\" /tmp/c.txt | sed -n 2p'",
            L("p1 contenedor"), "Corre completo en Python 3.6: las 17 secciones, y lo que no hay (el INA3221) lo dice en vez de tronar."),
        cmd("grep -v \"^#\" jetson/sshd-dojo.conf", L("p1 conf"), "Lo que <code>usuario.sh</code> pone hasta arriba de <code>/etc/ssh/sshd_config</code> (paso 5)."),
        cmd(f"{V} scripts", L("p1 verificar")),
    ],
    verifica="<code>verificar.py scripts</code> en verde: los 2 scripts de Python sin nada de 3.7 o más, los 4 de bash con «#!/usr/bin/env bash» y saltos LF, <code>grabar-sd.sh</code> con sus 7 guardas y el sshd solo con llave.",
    ojo="Si cambias algo de <code>jetson/</code>, la prueba es el contenedor, no tu Python de la Mac: en 3.14 todo corre.",
    en_pagina={"conceptos": ["python36"]}))

G.append(dict(n=2, id="identifica", titulo="Qué es tu Jetson y qué trae",
    objetivo="a-mano.json con lo que se ve en la caja; secciones(), l4t(), jetpack() y grabar(): la L4T, su JetPack y si hay que grabar.",
    conceptos=["jetson-nano", "l4t-jetpack"],
    explica="Hay cosas que solo se ven mirando la caja y cosas que solo se leen por software. <b>A mano</b> (<code>entrada/a-mano.json</code>): el kit, la etiqueta de la tarjeta de abajo (<b>945-13450-0000-100</b> es la B01, con dos conectores de cámara; <b>-000</b> es la A02, con uno), la cámara, la fuente, el jumper J48 y la microSD. "
            "<b>Por software</b>: la primera línea de <code>/etc/nv_tegra_release</code> dice la <b>L4T</b> (<code># R32 (release), REVISION: 7.1</code> = L4T 32.7.1), y el catálogo dice su <b>JetPack</b> y su <b>TensorRT</b>. La rama pide L4T 32.7 o más (JetPack 4.6.x, TensorRT 8.2). "
            "Las versiones se comparan como números (tuplas): como texto, «32.10» < «32.7». Y si dice R36, no es una Nano: es una Orin, y <code>jetpack()</code> lo dice con un error.",
    codigo=[{"lang": "python", "path": "pipeline/ficha.py", "code": funciones("pipeline/ficha.py", ["secciones", "l4t", "jetpack", "grabar"]),
             "nota": "Solo estas cuatro; el archivo completo, en el paso 6."}],
    comandos=[
        cmd("cat entrada/a-mano.json", L("p2 a-mano"), "La MUESTRA del laboratorio. La tuya: <code>CLAUDE.md</code>, «La identificación», dice dónde se ve cada cosa."),
        jet("j2 release", "ssh jetbot@<la-ip-del-oled> 'head -1 /etc/nv_tegra_release; cat /proc/device-tree/model; echo'",
            "En tu Mac, si tu Jetson arranca con la imagen del JetBot: la IP sale en la pantallita del robot, y la contraseña es <code>jetbot</code> (la de fábrica, por última vez). Si no arranca, o no sabes qué trae, se graba (paso 3)."),
        cmd("for f in mundo/muestras/jetson/*.txt; do printf \"%-24s %s\\n\" \"$(basename \"$f\" .txt)\" \"$(sed -n \"/^### nv_tegra_release/{n;p;}\" \"$f\" | cut -c1-60)\"; done", L("p2 release"), "La misma línea en las 7 capturas de muestra."),
        cmd(PY("p2 versiones"), VERS, "Tu código, con las 7 muestras."),
        cmd(f"{V} identifica", L("p2 verificar")),
    ],
    verifica="<code>verificar.py identifica</code> en verde: la L4T, el JetPack y si se graba, bien para las 7 capturas de muestra; la Orin, rechazada; y las versiones comparadas como números.",
    ojo="El número de parte de la tarjeta está en la tarjeta de abajo (la de los conectores), no en el módulo con el disipador. Si no lo ves, cuenta los conectores de cámara.",
    en_pagina={"conceptos": ["jetson-nano", "l4t-jetpack"], "precalculos": ["jetpack"]}))

G.append(dict(n=3, id="grabar", titulo="Grabar JetPack 4.6.1 en la microSD",
    objetivo="Bajar la imagen, revisar que llegó completa y grabarla en la microSD correcta, sin tocar el disco de tu Mac.",
    conceptos=["imagen-sd", "crc-huella"],
    explica="Si tu L4T es menor que 32.7 (la imagen del JetBot trae 32.5), se graba la microSD con la imagen de NVIDIA: JetPack 4.6.1, la última imagen de microSD de la Nano (4.6.2 a 4.6.6 llegan después por <code>apt</code>, si algún día hace falta). <b>Grabar borra todo lo que tiene la microSD</b>: si trae los cuadernos del JetBot o fotos, respáldalos antes. "
            "La imagen es un <b>archivo con el disco entero</b>: no se copian archivos, se estampa byte por byte con <code>dd</code> en <code>/dev/rdiskN</code>, el disco «crudo» de macOS. "
            f"Antes, <code>grabar-sd.sh</code> revisa que la descarga llegó completa: el <b>CRC</b> de lo que trae el zip (<code>unzip -t</code>) y su tamaño ({BYTES_ZIP:,} bytes, el que sirve NVIDIA). NVIDIA no publica un sha256: el script imprime el de tu descarga para que lo anotes en <code>caso.env</code>. "
            "Y revisa el disco: nunca <code>disk0</code> ni el disco del que arranca tu Mac; nunca un disco <b>virtual</b> (un contenedor APFS o una imagen montada: <code>Virtual: Yes</code> en <code>diskutil info</code>); externo (un lector USB) o removible (la ranura SD de una MacBook), de 128 GB o menos y con espacio para los 13.8 GB de la imagen; y te pide escribirlo otra vez, con su nombre a la vista.",
    codigo=[archivo("mac/grabar-sd.sh", "bash", "Viene en el kit: corre en tu Mac.", base=KIT)],
    comandos=[
        jet("m3 descarga", "curl -L --fail -o ~/Downloads/jetson-nano-jp461-sd-card-image.zip \\\n  https://developer.download.nvidia.com/embedded/L4T/r32_Release_v7.1/JP_4.6.1_b110_SD_Card/Jeston_Nano/jetson-nano-jp461-sd-card-image.zip\nls -l ~/Downloads/jetson-nano-jp461-sd-card-image.zip",
            f"En tu Mac. Es a donde lleva https://developer.nvidia.com/jetson-nano-sd-card-image («Jeston» es un error de dedo de NVIDIA: así está la ruta). {BYTES_ZIP:,} bytes; el tiempo depende de tu internet.", donde="mac-jetson"),
        cmd("bash mac/grabar-sd.sh", L("p3 sin-zip"), "Sin argumentos, dice cómo se usa."),
        cmd("bash mac/grabar-sd.sh .taller/demo.zip", L("p3 demo"), "Con un zip de prueba: el CRC pasa, dice qué imagen trae y cuánto mide, imprime su sha256 y lista los discos externos; sin <code>diskN</code>, no graba."),
        cmd("bash mac/grabar-sd.sh .taller/demo.zip disk0", L("p3 guarda"), "La guarda: <code>disk0</code> es el disco de tu Mac."),
        cmd("cp .taller/demo.zip .taller/roto.zip && printf \"XXXX\" | dd of=.taller/roto.zip bs=1 seek=40 conv=notrunc\nbash mac/grabar-sd.sh .taller/roto.zip", L("p3 corrupto"), "Una descarga dañada: <code>unzip -t</code> la detecta y no se graba nada."),
        jet("m3 revisar", "bash mac/grabar-sd.sh ~/Downloads/jetson-nano-jp461-sd-card-image.zip",
            "En tu Mac, con la microSD en el lector: revisa la imagen (1 a 3 min) y lista los discos. Busca el <code>/dev/diskN</code> de tu microSD por su tamaño.", donde="mac-jetson"),
        jet("m3 grabar", "bash mac/grabar-sd.sh ~/Downloads/jetson-nano-jp461-sd-card-image.zip disk4   # tu diskN",
            "En tu Mac. Te pide escribir el disco otra vez y la contraseña de tu Mac (dd con sudo). Ctrl+T muestra el avance de dd. De 5 a 15 min; al final expulsa la microSD.", donde="mac-jetson"),
    ],
    verifica="<code>grabar-sd.sh</code> termina con «grabada en … s» y «✓ Listo», y expulsa la microSD (si macOS dice que no puede leer el disco: Ignorar; es Linux); la próxima captura de <code>leer-jetson.py</code> dice R32 REVISION 7.1. En el kit, <code>verificar.py scripts</code> revisa que sus guardas sigan ahí.",
    ojo="Si diskutil muestra tu microSD como varias particiones (disk4s1, disk4s2…), el disco es <code>disk4</code>, sin la «s». Y si no la ves, la ranura o el lector no la leen: prueba otro antes de seguir.",
    en_pagina={"conceptos": ["imagen-sd", "crc-huella"], "precalculos": ["sd"]}))

G.append(dict(n=4, id="primera", titulo="La primera vez, sin monitor: la consola serie",
    objetivo="Arrancar la imagen nueva con el barril y el J48, abrir la consola serie desde la Mac y crear tu usuario en la configuración inicial.",
    conceptos=["consola-serie", "fuente-j48", "oem-config"],
    explica="La imagen recién grabada pregunta, la primera vez, idioma, zona horaria, <b>tu usuario y tu contraseña</b>, y red. Sin monitor, esas preguntas salen en la <b>consola serie</b>: una terminal de texto por el cable micro-USB. Para eso NVIDIA pide alimentar la Jetson por el <b>barril</b> (5 V ⎓ 4 A, plug 2.1 × 5.5 mm, positivo al centro) con el <b>jumper J48</b> puesto: el micro-USB queda libre para los datos. "
            "En la Mac aparece como <code>/dev/cu.usbmodem…</code>, y <code>screen</code> la abre a 115200 baudios. Crea <b>tu</b> usuario (por ejemplo <code>dojo</code>) con tu contraseña, nunca <code>jetbot</code> ni <code>nvidia</code>, y elige la red por cable (eth0). "
            "Con monitor y teclado, las mismas preguntas salen en la pantalla y te saltas la consola. Con la imagen del JetBot no hay configuración inicial: ya trae el usuario <code>jetbot</code>.",
    codigo=[archivo("mac/consola-serie.sh", "bash", "Viene en el kit: corre en tu Mac.", base=KIT)],
    comandos=[
        cmd("ls /dev/cu.usbmodem*", L("p4 puertos"), "Sin la Jetson conectada, no hay ninguno. Córrelo antes y después de conectarla: el nuevo es el de la Jetson."),
        cmd("bash mac/consola-serie.sh", L("p4 consola"), "Sin la Jetson, dice qué revisar."),
        jet("m4 puertos", "ls /dev/cu.usbmodem*",
            "En tu Mac, con la microSD puesta, el J48, el barril conectado (la Jetson prende sola) y el micro-USB de datos a la Mac, ≈ 1 min después de prender.", donde="mac-jetson"),
        jet("s4 primera", "bash mac/consola-serie.sh\n# acepta la licencia, idioma, teclado, zona horaria (America/Mexico_City),\n# tu nombre, el nombre de la Jetson (jetson-dojo), TU usuario (dojo) y tu contraseña;\n# la red: eth0; el tamaño de la partición: el máximo; el modo de energía: MAXN",
            "En tu Mac. Si la pantalla sale vacía, presiona la barra espaciadora. 5 a 10 min. Al final la Jetson se reinicia y la consola muestra «jetson-dojo login:». Salir de screen: Ctrl+A, K, y.", donde="mac-jetson"),
        jet("s4 ip", "# en la consola serie, ya con tu usuario:\nip -4 -o addr show eth0\nhead -1 /etc/nv_tegra_release",
            "En la consola serie. Anota la IP: la usas en el paso 5. Si quieres que no cambie, apártala en tu router para la Jetson."),
    ],
    verifica="La consola serie muestra «jetson-dojo login:», entras con tu usuario, <code>nv_tegra_release</code> dice R32 REVISION 7.1 y <code>eth0</code> tiene una IP de tu red.",
    ojo="Si la Jetson no prende con el barril, el J48 no está puesto (o la fuente no es de 5 V con el positivo al centro). Si prende y se apaga sola al arrancar, la fuente se queda corta: el paso 7 lo mide.",
    en_pagina={"conceptos": ["consola-serie", "fuente-j48", "oem-config"]}))

G.append(dict(n=5, id="usuario", titulo="Tu llave, tu usuario y el SSH solo con llave",
    objetivo="La llave en tu Mac, el bloque Host en ~/.ssh/config, usuario.sh en la Jetson y la prueba desde la Mac: tu llave entra, sin llave nadie, root nunca.",
    conceptos=["llave-ssh", "usuario-fabrica", "openssh-76"],
    explica="Con una <b>llave de SSH</b> tu Mac entra sin contraseña y nadie en la red puede adivinar la entrada. La privada (<code>~/.ssh/jetson-dojo</code>) nunca sale de tu Mac; la pública (<code>.pub</code>) viaja a la Jetson. "
            "<code>usuario.sh</code> pone tu llave, <b>espera a que confirmes desde otra terminal que entra</b>, y solo entonces apaga las contraseñas del SSH. Ubuntu 18.04 trae <b>OpenSSH 7.6</b>: ahí <code>sshd_config</code> no tiene <code>Include</code> (llegó en la 8.2), y el primer valor que encuentra gana; por eso el bloque «solo llave» va hasta arriba del archivo. "
            "También bloquea la contraseña de los <b>usuarios de fábrica</b> que existan (<code>jetbot</code>, <code>nvidia</code>): <code>passwd -l</code> no borra a nadie, solo que ya no se entra con «jetbot/jetbot». "
            "Al final, <code>probar-ssh.sh</code> prueba desde la Mac: tu llave entra; sin llave, el sshd responde «Permission denied (publickey)» (si dice «publickey,password», todavía acepta contraseñas); y root no entra.",
    codigo=[archivo("jetson/usuario.sh", "bash", "Viene en el kit: corre una vez en la Jetson, con <code>sudo</code>.", base=KIT)],
    comandos=[
        cmd("ssh-keygen -t ed25519 -f ~/.ssh/jetson-dojo -C \"mac a jetson-dojo\"", L("p5 llave"),
            "En tu Mac. Aquí se probó en <code>.taller/</code>; la tuya va en <code>~/.ssh/</code>. Te pide una frase para la llave: ponla, y macOS la recuerda."),
        cmd(SSH_CONFIG + "\nssh -G jetson-dojo | grep -E \"^(hostname|user|port|identityfile|identitiesonly) \"", L("p5 config"),
            "En tu Mac, con la IP de tu Jetson (paso 4) y tu usuario. <code>ssh -G</code> dice lo que ssh entendió."),
        jet("m5 copiar", "ssh dojo@192.168.1.60 'mkdir -p ~/dojo'\nscp -r jetson ~/.ssh/jetson-dojo.pub dojo@192.168.1.60:~/dojo/",
            "En tu Mac, desde la carpeta del kit. Todavía con tu contraseña (la de la configuración inicial): es la última vez.", donde="mac-jetson"),
        jet("j5 usuario", "ssh -t dojo@192.168.1.60 'sudo bash ~/dojo/jetson/usuario.sh dojo ~/dojo/jetson-dojo.pub'\n# cuando pregunte, en OTRA terminal de tu Mac:\n#   ssh -i ~/.ssh/jetson-dojo -o IdentitiesOnly=yes dojo@192.168.1.60 'id -un; hostname'\n# y si entró sin pedir contraseña, escribe «si»",
            "En la Jetson, por SSH. ≈ 2 min. Con la imagen del JetBot, entra como <code>jetbot</code> y crea <code>dojo</code>: <code>usuario.sh dojo …</code> lo crea con los grupos de <code>jetbot</code>."),
        jet("m5 probar", "bash mac/probar-ssh.sh jetson-dojo\ncat entrada/mac-ssh.txt",
            "En tu Mac. ≈ 10 s. Deja <code>entrada/mac-ssh.txt</code> (la de antes se mueve a <code>entrada/anteriores/</code>).", donde="mac-jetson"),
        cmd("cat entrada/mac-ssh.txt", L("p5 mac"), "La MUESTRA del laboratorio: así se ve cuando todo quedó."),
    ],
    verifica="<code>ssh jetson-dojo</code> entra sin preguntar nada; <code>probar-ssh.sh</code> dice «Permission denied (publickey)» sin llave y «Permission denied» para root. En el kit, <code>verificar.py scripts</code> revisa que <code>sshd-dojo.conf</code> siga solo con llave.",
    ojo="Si después de <code>usuario.sh</code> no entras con la llave, no la quites del todo: la consola serie (paso 4) sigue entrando con tu contraseña. Y si ssh te ofrece otra llave primero, <code>IdentitiesOnly yes</code> en el bloque Host lo evita.",
    en_pagina={"conceptos": ["llave-ssh", "usuario-fabrica", "openssh-76"]}))

G.append(dict(n=6, id="ficha", titulo="Sin escritorio, y la ficha de tu Jetson",
    objetivo="Una captura con escritorio, multi-user.target, otra sin él; memoria() y ficha(): jetson.json y jetson.md.",
    conceptos=["memoria-unificada", "multi-user", "zram"],
    explica="La Nano tiene 4 GB de <b>memoria unificada</b>: los mismos para el sistema, la CPU y la GPU. El escritorio (GNOME) se come casi una quinta parte, y la Jetson de la banda no tiene monitor. "
            "<code>systemctl set-default multi-user.target</code> le dice a systemd que arranque hasta la terminal de texto, sin escritorio; cuenta desde el siguiente arranque. Con una captura antes y otra después, la ficha mide cuánto costaba. "
            "La memoria se lee de <code>/proc/meminfo</code>: <code>MemAvailable</code> (lo que de verdad puede usar un programa nuevo), en kB → MiB. La <b>swap</b> es <b>zram</b>: 4 dispositivos de memoria comprimida que JetPack prende solo; se cuenta aparte, no como memoria libre. "
            "<code>leer-jetson.py</code> solo lee (con <code>sudo</code>, porque <code>sshd -T</code>, <code>/etc/shadow</code> y <code>dmesg</code> lo piden) y deja la captura en <code>~/dojo/</code>; la traes con <code>scp</code>.",
    codigo=[{"lang": "python", "path": "pipeline/ficha.py", "code": code("pipeline/ficha.py"), "nota": "El archivo completo: lo del paso 2, <code>memoria()</code> y <code>ficha()</code>. <code>energia()</code>, <code>arranque()</code>, <code>usuarios()</code>, <code>sshd()</code> y <code>markdown()</code> vienen hechas."}],
    comandos=[
        jet("j6 antes", "ssh -t jetson-dojo 'sudo python3 ~/dojo/jetson/leer-jetson.py --salida ~/dojo/antes-crudo.txt'",
            "En la Jetson, por SSH, todavía con escritorio. ≈ 10 s. <code>sudo</code> te pide tu contraseña de la Jetson (la del usuario, no la del SSH); para preguntarla necesita una terminal, y eso es la <code>-t</code> de <code>ssh</code>: sin ella, <code>sudo</code> se detiene con «no tty present»."),
        jet("j6 default", "ssh -t jetson-dojo 'sudo systemctl set-default multi-user.target && sudo reboot'",
            "En la Jetson. La conexión se corta con el reinicio: ≈ 1 min después, <code>ssh jetson-dojo</code> vuelve a entrar."),
        jet("j6 leer", "ssh -t jetson-dojo 'sudo python3 ~/dojo/jetson/leer-jetson.py'\nmkdir -p entrada/anteriores && for f in antes-crudo jetson-crudo; do mv entrada/$f.txt entrada/anteriores/$f-$(date +%Y%m%d-%H%M%S).txt; done\nscp jetson-dojo:~/dojo/antes-crudo.txt jetson-dojo:~/dojo/jetson-crudo.txt entrada/",
            "La captura en la Jetson y, en tu Mac, las de muestra a <code>entrada/anteriores/</code> y las tuyas a <code>entrada/</code>.", donde="mac-jetson"),
        cmd(PY("pc memoria"), MEM, "En tu Mac, con tu <code>memoria()</code> y las dos capturas del laboratorio."),
        cmd("grep -n \"^### \" entrada/jetson-crudo.txt", L("p6 secciones")),
        cmd("for f in entrada/antes-crudo.txt entrada/jetson-crudo.txt; do echo \"$f: $(sed -n '/^### arranque/,/^### usuarios/p' \"$f\" | sed '1d;$d' | tr '\\n' ' ')\"; done", L("p6 arranque")),
        cmd("sed -n '/^### swap/,/^### disco/p' entrada/jetson-crudo.txt | sed '1d;$d'", L("p6 swap"), "Los 4 dispositivos de zram, en kB."),
        cmd("python3 pipeline/ficha.py", FICHA),
        cmd("python3 -c \"import json; f = json.load(open('jetson.json')); print(json.dumps({k: f[k] for k in ('software', 'memoria')}, indent=1, ensure_ascii=False))\"", L("p6 json")),
        cmd(f"{V} ficha", L("p6 verificar")),
    ],
    verifica="<code>verificar.py ficha</code> en verde: la memoria y el costo del escritorio de la muestra, y la ficha de lo que hay hoy en <code>entrada/</code> (por su huella).",
    ojo="Si la captura nueva sigue diciendo <code>graphical.target</code>, no reiniciaste después de <code>set-default</code>: cuenta desde el siguiente arranque.",
    en_pagina={"conceptos": ["memoria-unificada", "multi-user", "zram"], "precalculos": ["memoria"]}))

G.append(dict(n=7, id="energia", titulo="La energía: nvpmodel, tegrastats y 5 minutos de carga",
    objetivo="El modo MAXN, una línea de tegrastats leída a mano, carga.py en la Jetson y linea(), filas() y resumen(): carga.json y carga.md.",
    conceptos=["nvpmodel", "tegrastats", "ina3221"],
    explica="La Nano tiene dos <b>modos de energía</b>: MAXN (0), 10 W con los 4 núcleos; y 5W (1), con 2. <code>nvpmodel -q</code> dice cuál está; la rama mide en MAXN, y el modo se queda al reiniciar. "
            "<b>tegrastats</b> escribe una línea por segundo con la RAM, la swap, cada núcleo (<code>%@MHz</code>, u <code>off</code>), la GPU (<code>GR3D_FREQ</code>), las temperaturas (<code>CPU@31C</code>) y la potencia de cada <b>riel</b> que mide el sensor <b>INA3221</b>, en mW «actual/promedio»: <code>POM_5V_IN</code> es la entrada de toda la tarjeta. "
            f"<code>carga.py</code> pone los 4 núcleos al 100 % durante 5 minutos y anota tegrastats y, cada segundo, el voltaje de la entrada; al final, si el kernel avisó «soctherm: OC ALARM» (sobrecorriente). Si el voltaje baja de {CASO['VOLTAJE_MIN_MV']} mV o hay avisos, la fuente se queda corta. La GPU no se carga aquí: eso llega en la estación 2, con TensorRT.",
    codigo=[{"lang": "python", "path": "pipeline/tegra.py", "code": code("pipeline/tegra.py"), "nota": "<code>linea()</code>, <code>filas()</code> y <code>resumen()</code> son tuyas; <code>markdown()</code> viene hecha."}],
    comandos=[
        jet("j7 nvpmodel", "ssh -t jetson-dojo 'sudo nvpmodel -q'",
            "En la Jetson. Si no dice <code>NV Power Mode: MAXN</code> y <code>0</code>: <code>sudo nvpmodel -m 0</code> y otra vez <code>-q</code>."),
        jet("j7 tegrastats", "ssh -t jetson-dojo 'sudo timeout 5 tegrastats --interval 1000'",
            "En la Jetson, 5 líneas en reposo. Prueba también sin <code>sudo</code> (<code>ssh jetson-dojo 'timeout 5 tegrastats --interval 1000'</code>) y anota si sale igual: las estaciones que siguen lo usan sin <code>sudo</code>."),
        jet("j7 carga", "ssh -t jetson-dojo 'sudo python3 ~/dojo/jetson/carga.py 5'\nmv entrada/carga-crudo.txt entrada/anteriores/carga-crudo-$(date +%Y%m%d-%H%M%S).txt\nscp jetson-dojo:~/dojo/carga-crudo.txt entrada/",
            "En la Jetson, con el barril y el J48, sobre la mesa y sin nadie más usándola: ≈ 6.5 min. Luego, en tu Mac, la captura a <code>entrada/</code>.", donde="mac-jetson"),
        cmd("sed -n '/^### tegrastats/,/^### voltaje/p' entrada/carga-crudo.txt | sed -n '40p'", L("p7 linea"), "Una línea de la muestra, a los 39 s: ya en la carga."),
        cmd("python3 pipeline/tegra.py --muestra micro-usb", USB, "La misma Jetson con la fuente de micro-USB: el voltaje baja y el kernel avisa."),
        cmd(PY("p7 corta"), L("p7 corta"), "Una carga de 1 minuto: no alcanza."),
        cmd("python3 pipeline/tegra.py", TEG),
        cmd(f"{V} tegra", L("p7 verificar")),
    ],
    verifica="<code>verificar.py tegra</code> en verde: una línea de tegrastats leída bien (los núcleos <code>off</code> como nulos), el barril estable, el micro-USB «se queda corta» y la carga de 1 minuto rechazada.",
    ojo="Si la Jetson se apaga sola a la mitad de la carga, no es tu código: es la fuente. Barril de 5 V 4 A con el J48, y otra vez.",
    en_pagina={"conceptos": ["nvpmodel", "tegrastats", "ina3221"], "precalculos": ["fuente", "carga"]}))

G.append(dict(n=8, id="revisar", titulo="La revisión: criterio por criterio",
    objetivo="c_jetpack(), c_fabrica(), c_sshd(), c_escritorio(), c_solo_llave(), criterios() y revisar(): revision.json y revision.md.",
    conceptos=["usuario-fabrica", "openssh-76"],
    explica="La revisión junta todo: la ficha, la carga y la prueba desde la Mac. Cada <b>criterio</b> dice <code>ok</code>, <code>ojo</code> (funciona, pero mira esto) o <code>falta</code> (no sigas), con lo que se leyó y qué hacer. Quince en total: la tarjeta, el JetPack, la fuente, tu usuario, los de fábrica, el sshd, el escritorio, la memoria, el disco, el modo, la swap, el calor, y los tres de la Mac. "
            "Escribes los que más enseñan: el JetPack (¿se graba?), los usuarios de fábrica (una contraseña publicada, o ninguna), el sshd (lo que dice <code>sshd -T</code>, no lo que dice un archivo; si el bloque está en <code>sshd_config.d</code>, OpenSSH 7.6 lo ignora), el escritorio y «solo llave» (lo que el sshd le ofrece a quien llega sin llave).",
    codigo=[{"lang": "python", "path": "pipeline/revisar.py", "code": funciones("pipeline/revisar.py", ["c_jetpack", "c_fabrica", "c_sshd", "c_escritorio", "c_solo_llave", "criterios", "revisar"]),
             "nota": "Las tuyas. Los otros criterios y <code>markdown()</code> vienen hechos en el archivo."}],
    comandos=[
        cmd("python3 pipeline/revisar.py --muestra jetbot-jp45 | grep -E \"^# |✗|!\"", L("p8 jetbot"), "La imagen del JetBot, como viene: JetPack 4.5, jetbot/jetbot y el sshd de omisión."),
        cmd("python3 pipeline/revisar.py --muestra en-conf-d | grep -E \"^# |✗\"", L("p8 en-conf-d"), "El bloque copiado a <code>sshd_config.d/</code>: OpenSSH 7.6 lo ignora."),
        cmd("python3 pipeline/revisar.py --muestra a02-5w | grep -E \"^# |✗|!\"", L("p8 a02"), "Una A02 con micro-USB, en el modo 5W."),
        cmd(PY("p8 mac"), L("p8 mac"), "Las tres pruebas desde la Mac de muestra."),
        cmd("python3 pipeline/revisar.py", L("p8 revisar")),
        cmd(f"{V} revisar", L("p8 verificar")),
    ],
    verifica="<code>verificar.py revisar</code> en verde: las 6 capturas de muestra con sus faltas y sus ojos, y las 3 pruebas desde la Mac (lista, con contraseña, llave mala).",
    ojo="Un «ojo» no detiene la estación 2, un «falta» sí. La fuente queda en «ojo» hasta que hay una carga de 5 minutos.",
    en_pagina={}))

G.append(dict(n=9, id="listo", titulo="Listo: todo de la misma entrada",
    objetivo="jetson.json, carga.json y revision.json de lo que hay hoy en entrada/, con sus huellas; y la revisión de tu Jetson diciendo «lista para la estación 2».",
    conceptos=["crc-huella"],
    explica="El último check junta todo: que <code>jetson.json</code> salga de las capturas que hay hoy en <code>entrada/</code>, <code>carga.json</code> de la carga, y <code>revision.json</code> de las dos (por sus <b>huellas</b> sha256), y que diga lo mismo que tu código diría hoy. "
            "Con tus capturas, <code>revision.md</code> es la hoja que se entrega: si dice «Lista para la estación 2», la Jetson está como la piden las estaciones que siguen. Guarda <code>jetson.json</code>: la estación 2 lo lee.",
    codigo=[],
    comandos=[
        cmd("shasum -a 256 entrada/jetson-crudo.txt jetson.json carga.json | cut -c1-16,65-\npython3 -c \"import json; print(json.dumps(json.load(open('revision.json'))['huellas'], indent=1))\" | cut -c1-40", L("p9 huellas"), "Las mismas huellas en los archivos y en <code>revision.json</code>."),
        jet("m9 verificar", "python3 pipeline/ficha.py && python3 pipeline/tegra.py && python3 pipeline/revisar.py\npython3 verificar.py",
            "En tu Mac, con tus capturas en <code>entrada/</code>: los 8 checks y <code>listo</code> diciendo «tu Jetson».", donde="mac-jetson"),
        cmd(f"{V}", L("final verificar"), "Con las MUESTRAS en entrada/: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> en verde con tus capturas: <code>listo</code> dice «tu Jetson: lista para la estación 2».",
    ojo="Si cambias <code>caso.env</code> o traes otra captura, se rehace en orden: <code>ficha.py</code>, <code>tegra.py</code>, <code>revisar.py</code>. Las capturas viejas no se borran: van a <code>entrada/anteriores/</code>.",
    en_pagina={}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas, <code>caso.env</code> y los scripts de la Jetson y de la Mac no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba y el de cada función). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu Jetson o de una muestra, y dicho cuál: una muestra no es tu Jetson.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: Python, las muestras, el catálogo y caso.env con las cifras del laboratorio.", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts sanos: los de la Jetson en Python 3.6, los de bash con saltos de Linux, grabar-sd.sh con sus guardas y el sshd solo con llave.", "check": "scripts"},
        {"n": 3, "objetivo": "La identificación y las capturas en entrada/, legibles (las muestras o las tuyas, y se sabe cuáles).", "check": "entrada"},
        {"n": 4, "objetivo": "La L4T, el JetPack y si se graba, para las 7 capturas de muestra; la Orin, rechazada.", "check": "identifica", "pista": "¿Cómo se compara 32.10 contra 32.7?"},
        {"n": 5, "objetivo": "La ficha: la memoria con y sin escritorio, y jetson.json de lo que hay hoy en entrada/.", "check": "ficha", "pista": "¿Qué línea de /proc/meminfo dice lo que de verdad le queda a un programa nuevo?"},
        {"n": 6, "objetivo": "La carga: una línea de tegrastats, el barril estable, el micro-USB que se queda corto y la carga corta rechazada.", "check": "tegra", "pista": "¿Qué filas son de la carga y cuáles del reposo?"},
        {"n": 7, "objetivo": "La revisión de las 6 capturas de muestra y las 3 pruebas desde la Mac, con los criterios en falta u ojo que tocan.", "check": "revisar", "pista": "El sshd, ¿se lee del archivo o de sshd -T?"},
        {"n": 8, "objetivo": "jetson.json, carga.json y revision.json de lo que hay hoy en entrada/, con sus huellas.", "check": "listo"},
    ],
}

# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, arreglo):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(confirma_code, F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check):
    return num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} sintoma"))


TYPEERR = num(r"(TypeError: [^\n]*)", F("capture-output confirma"))
e["fallas"] = [
    falla("capture-output", "python36", "scripts",
          f"En la Mac, <code>leer-jetson.py --help</code> corre perfecto. En la Jetson truena antes de leer nada: <code>{TYPEERR}</code>. Y <code>verificar.py scripts</code> dice: {sint('capture-output', 'scripts')}",
          ["la Jetson no tiene sudo", "el script usa algo que el Python 3.6 de la Jetson no tiene", "la copia por scp lo dañó"],
          "docker run --rm -v \"$PWD/jetson:/jetson:ro\" python:3.6-slim sh -c \\\n  'python3 /jetson/leer-jetson.py --salida /tmp/c.txt 2>&1 | tail -4'",
          "Volver a <code>stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True</code> y <code>return p.stdout…</code>, y probarlo en el contenedor de 3.6 antes de copiarlo a la Jetson. <code>capture_output</code> y <code>text</code> llegaron en Python 3.7; la Jetson se queda años con el 3.6.9 de Ubuntu 18.04."),
    falla("contrasena", "llave-ssh", "scripts",
          f"Nadie lo notó en la Jetson: todo entra igual. <code>verificar.py scripts</code> dice: {sint('contrasena', 'scripts')}",
          ["el sshd quedó aceptando contraseñas", "la llave de la Mac se borró", "el puerto cambió"],
          "grep -n \"Authentication\" jetson/sshd-dojo.conf",
          "<code>PasswordAuthentication no</code>. Si ya llegó a la Jetson, <code>usuario.sh</code> otra vez (cambia el bloque «# >>> dojo» de arriba de <code>sshd_config</code>) y <code>probar-ssh.sh</code>: sin llave debe decir «(publickey)». Para otra computadora, su <code>.pub</code> va a <code>authorized_keys</code>; nunca una contraseña."),
    falla("jetpack-viejo", "l4t-jetpack", "identifica",
          f"La ficha del JetBot dice «¿Grabar JetPack 4.6.x? no: ya está», y <code>verificar.py identifica</code> dice: {sint('jetpack-viejo', 'identifica')}",
          ["el catálogo trae mal la versión del JetBot", "alguien bajó el mínimo en caso.env", "grabar() compara como texto"],
          "grep -n \"^L4T_MIN\" caso.env\npython3 pipeline/ficha.py --muestra jetbot-jp45 | grep -E \"Software|Grabar\"",
          "<code>L4T_MIN=32.7</code> en <code>caso.env</code>. La imagen del JetBot (R32.5, JetPack 4.5) trae TensorRT 7.1; la estación 2 necesita TensorRT 8.2 (JetPack 4.6.x) para el ONNX con opset 13. El robot sigue funcionando después de regrabar: su software se instala aparte."),
    falla("riel-orin", "ina3221", "tegra",
          f"<code>tegra.py</code> se detiene, y <code>verificar.py tegra</code> dice: {sint('riel-orin', 'tegra')}",
          ["carga.py no guardó tegrastats", "alguien cambió el nombre del riel de entrada", "el INA3221 no está"],
          "grep -n \"^RIEL_ENTRADA\" caso.env\nsed -n \"/^### tegrastats/{n;p;}\" entrada/carga-crudo.txt | grep -oE \"(POM_|VDD_)[A-Z0-9_]+ [0-9]+/[0-9]+\"",
          "<code>RIEL_ENTRADA=POM_5V_IN</code> y <code>python3 pipeline/tegra.py</code>. En las Orin la entrada se llama <code>VDD_IN</code>; en la Nano, <code>POM_5V_IN</code>. El nombre se lee de la captura, no de una guía de otro equipo."),
    falla("fabrica", "usuario-fabrica", "ficha",
          f"<code>revision.md</code> dice «lista», y <code>verificar.py ficha listo</code> dice: {sint('fabrica', 'ficha')}",
          ["la captura nueva es de otra Jetson", "llegó una captura nueva y nadie rehízo la ficha", "ficha.py cambió"],
          "ls entrada/ entrada/anteriores/\nsed -n \"/^### usuarios/,/^### sshd/p\" entrada/jetson-crudo.txt\nshasum -a 256 entrada/jetson-crudo.txt\n# y la huella que guarda jetson.json",
          "Rehacer en orden: <code>python3 pipeline/ficha.py</code> y <code>python3 pipeline/revisar.py</code>; ahora «fabrica» está en falta. En la Jetson: <code>sudo passwd -l jetbot</code> (o <code>sudo deluser jetbot</code>) y otra captura. Con el SSH solo con llave, esa contraseña no entra por la red, pero sí por la consola serie o con un teclado."),
    falla("sin-guarda", "imagen-sd", "scripts",
          f"Nadie grabó nada todavía. <code>verificar.py scripts</code> dice: {sint('sin-guarda', 'scripts')}",
          ["grabar-sd.sh perdió una de sus guardas", "diskutil cambió su formato", "la microSD es más grande de 128 GB"],
          "grep -n \"disk0\\|ARRANQUE\" mac/grabar-sd.sh\ndiskutil info / | grep \"Part of Whole\"",
          "Devolver la línea que rechaza <code>disk0</code> y el disco de arranque, después de <code>ARRANQUE=…</code>. <code>dd</code> no pregunta: con un <code>diskN</code> equivocado escribe la imagen encima de tu disco. Las guardas cuestan una línea cada una."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Sabes qué es tu caja: la tarjeta (A02 o B01), la cámara, la fuente, la L4T, su JetPack y su TensorRT.",
    "JetPack 4.6.x en la microSD (grabada con sus guardas si hacía falta), tu usuario con tu llave y nadie con una contraseña de fábrica.",
    "El SSH solo con llave y sin root, revisado desde la Mac.",
    "Sin escritorio, en MAXN, y la memoria que le queda al modelo, medida.",
    "5 minutos de carga que dicen si la fuente aguanta y cuánto se calienta.",
]

e["repaso"] = {
    "memo": "<b>Conocer la caja antes de pedirle un modelo.</b> La Nano es CPU ARM + GPU Maxwell con 4 GB compartidos. Su software es L4T (<code>/etc/nv_tegra_release</code>): R32.7.x = JetPack 4.6.x = TensorRT 8.2, el último para la Nano; se compara como números. "
            "Se graba con la imagen de JetPack 4.6.1 (CRC y tamaño antes; nunca a <code>disk0</code>), se configura por la consola serie con barril y J48, y se entra con una llave: en OpenSSH 7.6 el bloque va hasta arriba de <code>sshd_config</code>. "
            f"Sin escritorio (≈ {MEM_ESC} MiB de vuelta en la muestra), en MAXN, y 5 minutos de carga: el voltaje de <code>POM_5V_IN</code> no baja de {CASO['VOLTAJE_MIN_MV']} mV ni hay «OC ALARM». Lo de la Jetson, en Python 3.6.",
    "trampa": "Lo que parece cierto y no lo es: que la imagen del JetBot ya sirve (trae TensorRT 7.1), comparar versiones como texto, el micro-USB para trabajar con carga, un archivo en sshd_config.d con OpenSSH 7.6, dejar al usuario jetbot porque «el SSH ya es con llave», el riel VDD_IN de una Orin, y un script de la Jetson probado solo con el Python de la Mac.",
    "entrevista": [
        {"q": "¿Cómo sabes qué JetPack trae una Jetson?", "a": "La primera línea de /etc/nv_tegra_release dice la L4T (R32, REVISION 7.1 = 32.7.1) y la tabla de NVIDIA dice su JetPack (4.6.1) y su TensorRT (8.2.1). El paquete nvidia-l4t-core lo confirma. «Ubuntu 18.04» no lo dice."},
        {"q": "¿Por qué importa tanto la versión de TensorRT en el borde?", "a": "El engine de TensorRT se construye para esa GPU y esa versión: no se copia de otra máquina. Y cada versión entiende ONNX hasta cierto opset: TensorRT 8.2 hasta el 13. Si la Jetson trae TensorRT 7.1, el modelo exportado puede no convertirse."},
        {"q": "La Jetson se reinicia sola cuando el modelo arranca. ¿Qué revisas primero?", "a": "La fuente: el voltaje de entrada bajo carga (POM_5V_IN en tegrastats o el INA3221) y si el kernel avisó «soctherm: OC ALARM». Con micro-USB (10 W) se queda corta; barril de 5 V 4 A con el J48."},
        {"q": "¿Cómo dejas un equipo de campo con SSH seguro?", "a": "Usuario propio con llave, sin contraseñas por SSH (PasswordAuthentication y ChallengeResponseAuthentication en no, en OpenSSH 7.6), sin root, y las cuentas con contraseña de fábrica bloqueadas (passwd -l). Se confirma desde afuera: sin llave, «Permission denied (publickey)»."},
        {"q": "¿Por qué quitar el escritorio de un equipo embebido?", "a": "La memoria es unificada: lo que usa GNOME (≈ 800 MB en una Nano de 4 GB) no lo tienen el modelo ni la cámara. systemctl set-default multi-user.target y reinicio."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/borde-conoce/CLAUDE.md",
    "guiado": "content/estaciones/borde-conoce/prompts/guiado.md",
    "solo": "content/estaciones/borde-conoce/prompts/solo.md",
    "romper_ayuda": "content/estaciones/borde-conoce/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/borde-conoce/prompts/romper-solo.md",
}

(APP / "content/estaciones/borde-conoce.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
