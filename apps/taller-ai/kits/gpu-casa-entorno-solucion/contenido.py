"""Arma content/estaciones/gpu-casa-entorno.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/a2 && bash probar-fallas.sh /ruta/a2   # deja /ruta/a2.log y /ruta/a2-fallas.log
    python3 contenido.py /ruta/a2                               # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num(). Lo que
solo pasa en la laptop (PowerShell, la terminal de Ubuntu y lo que la Mac le pide por SSH) va con «donde: propia» y su
salida sale de corridas/laptop.log, o queda null hasta que el dueño corra la hoja de la fase A2
(docs/plan-dojo-gpu-casa-y-borde.md). Lo que sale de una muestra se dice muestra.
"""
import ast
import getpass
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "gpu-casa-entorno"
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


def L2(nombre: str, **kw) -> str:
    """Una sección del log que a su vez trae «### …» adentro (una captura): hasta la siguiente sección de probar.sh."""
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### (?:p\d|pc |final)|\Z)", LOG, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    return m.group(1).strip("\n")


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


# La corrida en la laptop del dueño: corridas/laptop.log, con una sección «### nombre» por comando (las de abajo). Mientras
# no exista, o falte una sección, ese comando queda con salida null («Salida pendiente» en la página). Nunca se inventa.
LAPTOP_LOG = SOL / "corridas" / "laptop.log"
LAPTOP = limpia(LAPTOP_LOG.read_text()) if LAPTOP_LOG.exists() else ""


def de_laptop(seccion: str):
    return L(seccion, LAPTOP) if re.search(r"^### " + re.escape(seccion) + r"$", LAPTOP, re.M) else None


def laptop(seccion, code_, nota):
    """Un comando que corre en la laptop (o que la Mac le manda por SSH): su salida sale de corridas/laptop.log o queda pendiente."""
    return {"code": code_, "nota": nota, "donde": "propia", "salida": de_laptop(seccion)}


def archivo(rel: str, lang: str, nota: str = "", base: Path = SOL) -> dict:
    return {"lang": lang, "path": rel, "code": code(rel, base), "nota": nota}


def funciones(rel: str, nombres: list[str]) -> str:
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
RAM = L("pc ram")
RAM_LAB = num(r"laboratorio-rtx2060\s+RAM ([\d.]+) GiB", RAM)
MITAD_LAB = num(r"laboratorio-rtx2060\s+RAM [\d.]+ GiB · la mitad ([\d.]+) GiB", RAM)
MEM_PAV = num(r"memory=(\d+)GB", RAM)
IDLE = L("pc idle")
CARGA = L("pc carga")
CARGA_S = num(r"= (\d+) s ≈", CARGA)
CARGA_MIN_TXT = num(r"s ≈ ([\d.]+) min", CARGA)
FILAS = num(r"= (\d+) por tabla", CARGA)
CORRIDA_S = num(r"a 2,400 GFLOP/s: ([\d.]+) s por corrida", CARGA)
CORRIDAS = num(r"a 2,400 GFLOP/s: [\d.]+ s por corrida → ≈ (\d+) corridas", CARGA)
FLOPS = num(r"= ([\d.e+]+) flops", CARGA)
RECETA = L("p3 receta")
PASOS = num(r"la tuya: (\d+) pasos", L("p3 verificar"))
DRV_LAB = num(r"Tu driver es el ([\d.]+)", RECETA)
CALOR = L("p8 calor.py")
T_MAX = num(r"máximo ([\d.]+) °C", CALOR)
T_REPOSO = num(r"reposo ([\d.]+) °C", CALOR)
CAIDA = num(r"cae ([\d.]+) %", CALOR)
GF1 = num(r"nbody: ([\d.]+) GFLOP/s", CALOR)
RELOJ1 = num(r"Reloj de la GPU: ([\d.]+) MHz", CALOR)
RELOJ2 = num(r"MHz el primer minuto → ([\d.]+) MHz", CALOR)
FRENA = L("p8 frena")
CAIDA_FRENA = num(r"cae ([\d.]+) %", FRENA)
T_FRENA = num(r"máximo ([\d.]+) °C", FRENA)
RELOJ_FRENA = num(r"MHz el primer minuto → ([\d.]+) MHz", FRENA)
assert CASO["PUERTO_SSH"] == "2222" and CASO["INSTANCE_IDLE_MS"] == "-1" and CASO["DRIVER_MIN"] == "580", CASO


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "entorno", "patron": "hibrido", "rama": "gpu-casa", "etapa": "contenedor", "num": 2,
    "titulo": "WSL2, Docker y la GPU dentro del contenedor", "nav": "WSL2 y Docker",
    "pregunta": "¿Cómo se deja una laptop con Windows y una GPU NVIDIA lista para servir modelos: el driver al día, un Linux de verdad con Docker que ve la GPU, "
                "tu Mac entrando por SSH sin contraseña, y que no se apague ni se duerma cuando nadie la está usando?",
    "version": "2026-12-12",
}

e["mapa"] = {
    "resumen": "En la estación 1 quedó la ficha de la laptop del laboratorio (una RTX 2060 de 6 GB con Windows). Aquí se deja <b>exactamente</b> como la piden las estaciones que siguen y el camino de IA Privada: "
               "el <b>driver</b> de NVIDIA al día en Windows; <b>WSL2</b>, un Linux de verdad dentro de Windows, con Ubuntu 24.04; <b>Docker Engine</b> dentro de ese Linux, con el <b>NVIDIA Container Toolkit</b> para que cada contenedor vea la GPU; "
               "tu Mac entrando por <b>SSH</b> con una llave, al puerto 2222; WSL que no se apaga sola y la laptop que no se duerme; y 5 minutos de carga con la temperatura anotada. "
               "Casi todo pasa en la laptop, con scripts que trae el kit. En tu Mac escribes tres programas: <code>receta.py</code> convierte la ficha en los pasos exactos para <b>tu</b> laptop, <code>revisar.py</code> lee lo que dejaron los scripts y dice criterio por criterio qué está y qué falta, y <code>calor.py</code> lee la carga y dice si la GPU frenó. "
               "Cada término se explica abajo, en el paso donde se usa. <b>Dónde corre:</b> el driver, WSL y el script de Windows, en la laptop (PowerShell); <code>sshd.sh</code>, en la terminal de Ubuntu; lo demás, desde tu Mac. Mientras no traigas lo tuyo, el kit trae <b>muestras</b> del laboratorio con la forma exacta de una captura real.",
    "entra": [
        "la ficha de la estación 1 (<code>equipo.json</code>): el driver, el build de Windows y la RAM de tu laptop",
        "la laptop: Windows 10 21H2 o más nuevo (mejor Windows 11 22H2 o más), conectada a la corriente y en la misma red que tu Mac",
        "tu Mac, con Python 3.10 o más nuevo y el cliente de SSH que ya trae",
    ],
    "sale": [
        "<code>pipeline/receta.py</code> → <code>receta/RECETA.md</code>, <code>receta/wslconfig</code> y <code>receta/receta.json</code>: los pasos de tu laptop, en orden, con su máquina y sus comandos",
        "la laptop como la piden IA Privada 7 y 8: driver 580 o más nuevo, Ubuntu 24.04 en WSL2, Docker Engine con el Toolkit, sshd en el 2222 solo con llave, WSL siempre prendida",
        "<code>pipeline/revisar.py</code> → <code>entorno.json</code> y <code>entorno.md</code>: 19 criterios, de Ubuntu a «sigue prendida», cada uno con lo que se leyó y qué hacer",
        "<code>pipeline/calor.py</code> → <code>calor.json</code> y <code>calor.md</code>: 5 minutos de carga, la temperatura, el reloj, los GFLOP/s y si la GPU frenó",
    ],
    "escala": [
        {"que": "La laptop", "ref": "la RTX 2060 de 6 GB del laboratorio, con su driver de fábrica (456.71), Windows 11 23H2 y 16 GB de RAM (supuestos del caso hasta la primera corrida)",
         "taller": "la tuya, por su ficha. Hasta que la pongas, la MUESTRA del laboratorio que trae el kit"},
        {"que": "El Linux", "ref": "Ubuntu 24.04 en WSL2, con systemd, y el driver solo en Windows",
         "taller": "igual: <code>wsl --install -d Ubuntu-24.04</code>"},
        {"que": "Los contenedores", "ref": "Docker Engine 29.10.2 dentro de WSL, con el NVIDIA Container Toolkit 1.20.2 (Docker Desktop queda como alternativa)",
         "taller": "igual, con <code>wsl/instalar.sh</code>, que fija esas versiones"},
        {"que": "La red", "ref": "mirrored (Windows 11 22H2 o más): la Mac llega directo a Ubuntu en el puerto 2222",
         "taller": "la de tu build. En Windows 10: NAT, y un reenvío de puerto en Windows que se rehace en cada arranque"},
        {"que": "El calor", "ref": "5 minutos de nbody con nvidia-smi cada 5 s: la primera lectura antes de entrenar en la estación 4",
         "taller": f"la tuya. Con la muestra: {T_REPOSO} °C en reposo, {T_MAX} °C de máximo, el rendimiento cae {CAIDA} %"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de instalar nada, las cuentas de servilleta del entorno: qué driver hace falta, cuánta RAM le toca a Linux, cuánto tarda WSL en apagarse sola, qué puerto y qué red, cuánto dura la carga y cuánto trabajo es, y cuánto puede caer el rendimiento antes de decir que la laptop frena. "
             "Cada una en el laboratorio (con los supuestos del caso) y en tu equipo (con las muestras del kit hasta que traigas lo tuyo).",
    "cuentas": [
        {"id": "driver-rama", "pregunta": "¿Hay que actualizar el driver de NVIDIA?",
         "formula": "la rama es el número antes del punto (456.71 → 456); hace falta la rama ≥ DRIVER_MIN = 580, porque la imagen de vLLM de IA Privada 8 trae CUDA 13",
         "ref": {"cuenta": "el driver de fábrica de una laptop de 2020 (45x), contra 580", "valor": "sí: se actualiza en Windows al Game Ready de hoy (621.47 para RTX 2060 de laptop, del 1 de diciembre de 2026)"},
         "taller": {"cuenta": "el driver de tu ficha", "valor": f"con la muestra: {DRV_LAB} → rama {DRV_LAB.split('.')[0]}, menor que 580: la receta empieza por el driver"},
         "decide": "Si la rama es menor, el primer paso de la receta es el driver, en Windows. Nunca dentro de WSL: ahí el driver de Windows ya está, y uno de Linux lo taparía.",
         "conceptos": ["driver-wsl"], "confirma": "Paso 3: la receta de la muestra empieza con «El driver de NVIDIA, a la rama 580 o más nueva»."},
        {"id": "ram-wsl", "pregunta": "¿Cuánta RAM le toca a Linux, y hay que cambiarla?",
         "formula": "WSL2 toma la mitad de la RAM de Windows; si la mitad no llega a RAM_WSL_MIN_GB (6), memory = RAM − RAM_WINDOWS_GB (3), hacia abajo",
         "ref": {"cuenta": "16 GB ≈ 15.9 GiB que reporta Windows ÷ 2", "valor": "≈ 7.95 GiB ≥ 6: se queda la omisión, sin <code>memory</code>"},
         "taller": {"cuenta": "la RAM de las muestras", "valor": f"el laboratorio: {RAM_LAB} GiB → {MITAD_LAB} GiB, alcanza. Una de 8 GB (7.9 GiB): la mitad no llega, <code>memory={MEM_PAV}GB</code>, y Windows se queda con ≈ 3.9 GiB"},
         "decide": "Solo se escribe <code>memory</code> cuando hace falta: subirla de más deja a Windows sin aire; bajarla, a Docker y vLLM.",
         "conceptos": ["wslconfig"],
         "comprueba": cmd(PY("pc ram"), RAM, "En tu Mac, con tu memoria_gb() y dos fichas de muestra.")},
        {"id": "idle", "pregunta": "Si nadie usa WSL, ¿cuánto tarda en apagarse?",
         "formula": "instanceIdleTimeout, en milisegundos: 15000 por omisión; -1 la desactiva (documentación de Microsoft)",
         "ref": {"cuenta": "15000 ms ÷ 1000", "valor": "15 s después de cerrar la última terminal, Ubuntu se apaga, con sshd y Docker adentro"},
         "taller": {"cuenta": "los 120 s de espera de probar-ssh.sh contra los 15 s de omisión", "valor": "8 veces más: con la omisión, la segunda conexión ya no encuentra a nadie; con -1, sigue"},
         "decide": "<code>instanceIdleTimeout=-1</code> en <code>[general]</code> del <code>.wslconfig</code>. Que sshd o Docker estén corriendo no cuenta como uso: según Microsoft, los servicios no mantienen viva la distro.",
         "conceptos": ["wslconfig"],
         "comprueba": cmd(PY("pc idle"), IDLE, "En tu Mac.")},
        {"id": "red", "pregunta": "¿La Mac llega directo a Ubuntu, o hay que reenviar el puerto?",
         "formula": "build ≥ 22621 (Windows 11 22H2) → mirrored; ≥ 19044 (Windows 10 21H2) → NAT con reenvío; menos → no hay GPU en WSL",
         "ref": {"cuenta": "la laptop del laboratorio con Windows 11 23H2 (build 22631)", "valor": "mirrored: Ubuntu escucha en la IP de la laptop"},
         "taller": {"cuenta": "el build de cada ficha de muestra", "valor": "22631, 22621 y 26200: mirrored; la ENVY con Windows 10 22H2 (19045): NAT; una con 1909 (18363): ni GPU"},
         "decide": "Se decide por el build, como número. Con NAT, la IP de Ubuntu cambia en cada arranque: el reenvío de Windows se rehace cada vez (<code>reenvio.ps1</code>).",
         "conceptos": ["mirrored", "nat-portproxy"],
         "comprueba": cmd(PY("p2 builds"), L("p2 builds"), "En tu Mac, con tu red() y las 6 fichas de muestra.")},
        {"id": "carga", "pregunta": "¿Cuánto dura la prueba de carga, y cuánto trabajo hace?",
         "formula": "30 s de reposo + CARGA_MIN × 60 + 60 s de enfriar; nbody hace 20 operaciones por pareja de cuerpos, por iteración: 20 × N² × iteraciones",
         "ref": {"cuenta": "5 min de carga con nvidia-smi cada 5 s; 262,144 cuerpos y 50 iteraciones", "valor": f"{CARGA_S} s ≈ {CARGA_MIN_TXT} min; {FILAS} filas por tabla; {FLOPS} operaciones por corrida"},
         "taller": {"cuenta": f"a ≈ 2,400 GFLOP/s (una RTX 2060 en FP32, por medir)", "valor": f"≈ {CORRIDA_S} s por corrida → ≈ {CORRIDAS} corridas en la carga"},
         "decide": "Con ≈ 10 corridas se puede comparar el primer minuto contra el último. Si tu laptop es más lenta, salen menos corridas, y la caída sigue siendo comparable.",
         "conceptos": ["gflops"],
         "comprueba": cmd(PY("pc carga"), CARGA, "En tu Mac, con caso.env.")},
        {"id": "caida", "pregunta": "¿Cuándo se dice que la laptop «frena» por calor?",
         "formula": "caída = (GFLOP/s del primer minuto − los del último) ÷ los del primero × 100; frena si pasa de CAIDA_MAX_PCT (10 %, un supuesto) o si nvidia-smi marcó un freno térmico",
         "ref": {"cuenta": "una laptop gamer bien ventilada: la GPU sube de temperatura y el reloj baja un poco", "valor": "unos puntos de caída: «estable»; la estación 7 afina el umbral"},
         "taller": {"cuenta": "las dos muestras de calor", "valor": f"el laboratorio: {GF1} GFLOP/s, cae {CAIDA} % y {T_MAX} °C: estable. La que frena: cae {CAIDA_FRENA} %, {T_FRENA} °C y el reloj baja a {RELOJ_FRENA} MHz"},
         "decide": "Si frena, antes de entrenar (estación 4) se mira la ventilación y la potencia, no el código. Si es estable, la estación 4 puede usar toda la GPU.",
         "conceptos": ["throttling"], "confirma": "Paso 8: <code>calor.py</code> con las muestras «laboratorio-estable» y «frena»."},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("wsl2", "WSL2 y la distro", "Windows Subsystem for Linux 2, distribution",
      "Un Linux de verdad (su propio kernel) dentro de una máquina virtual ligera de Windows. La «distro» es cuál Linux: aquí, Ubuntu 24.04. Ve la GPU por el driver de Windows.",
      "Como un departamento dentro de una casa: tiene su propia puerta y sus muebles, pero usa la luz de la casa.",
      "Docker, vLLM y PyTorch corren en Linux. Con WSL2 la laptop con Windows sirve de servidor sin borrar Windows.",
      "Confundir WSL1 con WSL2: la 1 no tiene kernel propio ni GPU. <code>wsl -l -v</code> dice VERSION 2."),
    c("systemd", "systemd", "systemd (init system)",
      "El programa que arranca primero en Linux (el proceso 1) y prende y apaga los servicios: sshd, Docker. Ubuntu en WSL lo trae prendido desde que se instala con wsl --install.",
      "Como el encargado que abre el edificio en la mañana y prende cada oficina.",
      "Sin systemd, Docker y sshd no arrancan solos; con él, <code>systemctl enable</code> los deja listos.",
      "Creer que un servicio prendido mantiene viva la distro: WSL se apaga igual si nadie la usa."),
    c("driver-wsl", "El driver, solo en Windows", "NVIDIA driver for WSL, libcuda",
      "En WSL2 el driver de NVIDIA se instala solo en Windows; dentro de Ubuntu aparece solo, como /usr/lib/wsl/lib/libcuda.so y nvidia-smi. No se instala ningún driver de Linux.",
      "Como el agua de un edificio: la toma está en la calle; en cada departamento solo hay una llave.",
      "Un driver de Linux dentro de WSL (por ejemplo, nvidia-driver-550) puede tapar la libcuda que pone Windows, y la GPU deja de verse en WSL. NVIDIA lo dice directo: «Do not install any Linux display driver in WSL».",
      "Seguir una guía de Ubuntu normal y hacer <code>apt install nvidia-driver</code> dentro de WSL."),
    c("mirrored", "Red mirrored de WSL2", "WSL mirrored networking mode",
      "Una forma de red de WSL2 en la que Ubuntu usa las mismas direcciones IP que Windows: la Mac le habla a la IP de la laptop y llega a Ubuntu. Desde Windows 11 22H2.",
      "Como que el departamento comparta el timbre de la casa: quien toca la casa, llega.",
      "Con mirrored, la Mac entra al 2222 de la laptop sin reenvíos, y la IP no cambia con cada arranque de WSL.",
      "Olvidar el firewall: en mirrored, el que deja entrar es el de Hyper-V, no el de siempre."),
    c("nat-portproxy", "NAT y el reenvío de puerto", "NAT networking, netsh interface portproxy",
      "La red de omisión de WSL2: Ubuntu vive en una red interna con su propia IP, que cambia en cada arranque. Para llegar desde fuera, Windows reenvía un puerto suyo a esa IP.",
      "Como un conmutador: llamas al número de la oficina y la recepcionista te pasa a la extensión de hoy.",
      "En Windows 10 es la única forma: <code>reenvio.ps1</code> apunta el 2222 de Windows al 2222 de Ubuntu.",
      "Configurar el reenvío una vez y olvidarlo: al reiniciar WSL la IP cambia y el reenvío apunta a nadie."),
    c("wslconfig", ".wslconfig e instanceIdleTimeout", ".wslconfig, instanceIdleTimeout",
      "El archivo de configuración de WSL2 en tu carpeta de Windows (%UserProfile%). instanceIdleTimeout dice cuántos ms espera WSL sin uso antes de apagar la distro; -1 la deja prendida.",
      "Como el temporizador de la luz del pasillo: si nadie pasa en 15 s, se apaga; con -1, se queda prendida.",
      "Un servidor que se apaga a los 15 s de que sales no es servidor. Y WSL solo lee el archivo después de <code>wsl --shutdown</code>.",
      "Poner la llave en <code>[wsl2]</code> en vez de <code>[general]</code>, o usar vmIdleTimeout, que no se documenta como desactivable."),
    c("firewall-hyperv", "El firewall de Hyper-V", "Hyper-V firewall, New-NetFirewallHyperVRule",
      "En mirrored, el tráfico que entra a WSL lo filtra el firewall de Hyper-V, con sus propias reglas. Una regla «deja entrar TCP al 2222» con el VMCreatorId de WSL abre la puerta.",
      "Como una caseta de vigilancia propia del edificio, además de la de la entrada del fraccionamiento.",
      "Sin esa regla, el sshd escucha pero la Mac se queda esperando (timeout).",
      "Abrir el puerto en el firewall de Windows de siempre y no entender por qué no llega."),
    c("llave-ssh", "Llave de SSH", "SSH key pair (ed25519)",
      "Dos archivos: la llave privada, que se queda en tu Mac, y la pública (.pub), que se copia a la laptop. Entrar es probar que tienes la privada, sin mandarla.",
      "Como un candado y su llave: repartes candados (la .pub) y solo tú abres con la llave.",
      "Sin contraseñas, nadie en la red puede adivinar la entrada; y la Mac entra sin teclear, lo que piden los scripts.",
      "Copiar la privada a la laptop o pegarla en un chat: entonces ya no es privada."),
    c("sshd-socket", "sshd y la activación por socket", "OpenSSH server, systemd socket activation",
      "sshd es el servidor de SSH. En Ubuntu 24.04 no está corriendo todo el tiempo: systemd escucha el puerto (ssh.socket) y lo arranca cuando llega alguien.",
      "Como un timbre que despierta al portero solo cuando alguien toca.",
      "Por eso, al cambiar el puerto se hace <code>systemctl daemon-reload</code> y se reinicia <code>ssh.socket</code>, no solo ssh.",
      "Cambiar Port y reiniciar solo ssh.service: el socket sigue escuchando en el 22."),
    c("tunel-ssh", "Túnel de SSH", "SSH local port forwarding (-L)",
      "Con <code>ssh -L 8300:127.0.0.1:8000</code>, lo que tu Mac manda a su puerto 8300 viaja cifrado por SSH y sale en el 8000 de la laptop, aunque ese puerto no esté abierto a la red.",
      "Como un tubo neumático privado entre dos oficinas: lo que metes en un lado sale en el otro.",
      "Así usa IA Privada 7 el servidor del modelo: sin abrir más puertos que el 2222.",
      "Abrir el 8000 a toda la red para «probar rápido»."),
    c("docker-engine", "Docker Engine y Docker Desktop", "Docker Engine, Docker Desktop",
      "Docker Engine es el servidor de contenedores de Linux, instalado dentro de Ubuntu. Docker Desktop es una app de Windows que trae su propio Docker y lo conecta a WSL.",
      "Como cocinar en la cocina del departamento (Engine) o pedirle al restaurante de la planta baja (Desktop).",
      "IA Privada 8 asume Docker Engine dentro de WSL, controlado por SSH. Desktop funciona, pero Docker pide no tener los dos.",
      "Instalar los dos «por si acaso»: dos Docker distintos y no sabes cuál contesta."),
    c("container-toolkit", "NVIDIA Container Toolkit", "NVIDIA Container Toolkit, nvidia-ctk",
      "El puente entre Docker y la GPU: cuando un contenedor pide <code>--gpus all</code>, el Toolkit le pone adentro el driver y los dispositivos de la GPU.",
      "Como el electricista que conecta cada departamento nuevo a la luz del edificio.",
      "Sin él, <code>docker run --gpus all</code> dice «could not select device driver»: el contenedor no ve la GPU.",
      "Instalarlo y no correr <code>nvidia-ctk runtime configure --runtime=docker</code> y reiniciar Docker."),
    c("energia", "Suspensión y la tapa", "power plan, powercfg",
      "Windows suspende o hiberna la laptop tras un rato sin uso, o al cerrar la tapa. powercfg cambia esos tiempos y la acción de la tapa, conectada a la corriente (AC).",
      "Como la televisión que se apaga sola si no tocas el control.",
      "Una laptop dormida no contesta el SSH. Sin batería, siempre está en AC: esas son las líneas que importan.",
      "Cambiar solo lo de batería (DC): la laptop sin batería usa la configuración de AC."),
    c("saltos-linea", "Saltos de línea de Windows y de Linux", "line endings, CRLF vs LF",
      "Windows termina cada línea con dos bytes, CR y LF (\\r\\n); Linux, solo con LF (\\n). bash no entiende el CR: lo toma como parte del comando.",
      "Como un formulario que trae un espacio invisible al final de cada renglón: la máquina lo lee y no coincide.",
      "Un .sh editado en el Bloc de notas truena en Ubuntu con «$'\\r': command not found».",
      "Arreglarlo a mano línea por línea: <code>sed -i 's/\\r$//'</code> o el selector «LF» del editor."),
    c("throttling", "Frenos de reloj", "clock throttling, clocks_event_reasons",
      "Cuando la GPU se calienta o llega a su límite de potencia, baja su reloj para protegerse. nvidia-smi dice por qué: freno térmico (thermal) o de potencia (power cap).",
      "Como un corredor que baja el paso cuando se acalora.",
      "En una laptop sin batería y con poca ventilación, el entrenamiento de la estación 4 puede ir cada vez más lento.",
      "Ver «sw_power_cap» y pensar que está mal: llegar al límite de potencia bajo carga es normal."),
    c("gflops", "GFLOP/s", "giga floating-point operations per second",
      "Miles de millones de operaciones con decimales por segundo: cuánto trabajo hace la GPU. nbody lo reporta en cada corrida.",
      "Como los kilómetros por hora de un coche: la misma ruta, más o menos rápido.",
      "Comparar los GFLOP/s del primer minuto con los del último dice si la GPU frenó, mejor que la temperatura sola.",
      "Comparar los GFLOP/s de nbody con los de la ficha técnica: cada programa aprovecha la GPU distinto."),
    c("huella", "Huella (sha256)", "SHA-256 hash, fingerprint",
      "Un número de 64 caracteres que sale de los bytes de un archivo: si cambia un byte, cambia toda. Guardarla dice de qué archivo salió un resultado.",
      "Como el número de serie de un billete.",
      "entorno.json guarda las huellas de las dos capturas y de la receta: si llega una captura nueva y nadie rehace la auditoría, se nota.",
      "Comparar por fecha o por nombre: una captura nueva se llama igual que la vieja."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene tres mitades. <b>Para la laptop, en Windows</b>: <code>preparar-windows.ps1</code> (el <code>.wslconfig</code>, el firewall y la energía) y <code>reenvio.ps1</code> (solo con red NAT). "
               "<b>Para la laptop, en Ubuntu</b>: <code>sshd.sh</code> (el SSH en el 2222, solo con llave), <code>instalar.sh</code> (Docker Engine y el Toolkit, con versiones fijas), <code>revisar-entorno.sh</code> (solo lee y deja una captura) y <code>carga.sh</code> (5 minutos de nbody con nvidia-smi). "
               "<b>Para tu Mac</b>: <code>mac/probar-ssh.sh</code> y lo que escribes, más 19 <b>muestras</b> (6 fichas, 7 capturas del entorno, 3 de la Mac y 3 de calor) con la forma exacta de las reales: no son de ninguna laptop. En <code>entrada/</code>, las del laboratorio, para que todo el Guiado corra antes de tocar tu laptop. "
               "En tu Mac no hay contenedores ni paquetes: solo Python.",
    "trae": [
        {"que": "windows/preparar-windows.ps1 y windows/reenvio.ps1", "detalle": "En ASCII para Windows PowerShell 5.1, como administrador. El primero escribe el <code>.wslconfig</code> en UTF-8 sin BOM (respalda el anterior en <code>.wslconfig.antes-dojo</code>), la regla del firewall (de Hyper-V con mirrored, de Windows con NAT) y la energía con <code>powercfg</code>; revisa antes que el driver sea de la rama 580 o más. <code>-SoloMostrar</code> no cambia nada."},
        {"que": "wsl/sshd.sh y wsl/sshd-dojo.conf", "detalle": "openssh-server, el puerto 2222, solo llave, sin root; tu <code>.pub</code> en <code>~/.ssh/authorized_keys</code> con permisos 600; <code>sshd -t</code> antes de reiniciar <code>ssh.socket</code>."},
        {"que": "wsl/instalar.sh", "detalle": "Los pasos oficiales de Docker para Ubuntu 24.04 (Docker Engine 29.10.2) y del NVIDIA Container Toolkit (1.20.2), con las versiones fijas; se detiene si no es 24.04, si hay Docker Desktop o si hay un driver de NVIDIA de Linux. Al final, <code>nvidia-smi</code> en un contenedor."},
        {"que": "wsl/revisar-entorno.sh, wsl/carga.sh y mac/probar-ssh.sh", "detalle": "Los que dejan las capturas: el entorno (21 secciones), 5 minutos de carga (nvidia-smi de Windows y de WSL cada 5 s, y los GFLOP/s de cada corrida de nbody) y la prueba desde la Mac (SSH, la GPU, el túnel y 2 minutos sin nadie)."},
        {"que": "caso.env", "detalle": "Los números del caso, cada uno con su fuente: el driver mínimo (580), los builds (19044 y 22621), el puerto (2222), instanceIdleTimeout (-1), la RAM de WSL, la carga (5 min, cada 5 s, la tabla de Windows) y los umbrales de calor (10 % y 85 °C, supuestos)."},
        {"que": "verificar.py y romper.py", "detalle": "Los 8 checks (de <code>mundo</code> a <code>listo</code>) y las 6 fallas: un .sh con saltos de Windows, el puerto 22, el SSH con contraseña, el apagado de omisión, una captura nueva sin auditar y el calor leído de WSL."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/receta.py", "hace": "Pasos 2 y 3: la red, la memoria y el .wslconfig de tu laptop; los pasos de la receta, en orden, con su máquina y sus comandos."},
        {"archivo": "pipeline/revisar.py", "hace": "Pasos 6 y 7: las capturas en secciones; los criterios del driver, la GPU en el contenedor, el .wslconfig y «sigue prendida»; entorno.json y entorno.md."},
        {"archivo": "pipeline/calor.py", "hace": "Paso 8: la tabla de nvidia-smi, las corridas de nbody y el resumen: temperatura, reloj, caída y frenos."},
    ],
    "requisitos": [
        "Una Mac con Python 3.10 o más nuevo (se probó con 3.14.3), sin paquetes, y el cliente de SSH que ya trae",
        "Para los pasos 4 a 9: la laptop con GPU NVIDIA, Windows 10 21H2 o más nuevo (mejor Windows 11 22H2 o más), conectada a la corriente, en la misma red que tu Mac, con ≈ 15 GB libres y permisos de administrador",
        "Internet en la laptop: el driver (≈ 1 GB: el instalador del 621.47 para laptop pesa 1,035,605,192 bytes), Ubuntu, Docker y el Toolkit, y la imagen de la carga (≈ 122 MB)",
    ],
    "sustituciones": [
        {"nube": "La laptop del laboratorio", "local": "Las MUESTRAS del laboratorio en entrada/, hasta que traigas las capturas de la tuya", "diferencia": "Tienen la forma exacta de las reales, pero sus números no son de ninguna laptop: la receta, la auditoría y el calor lo dicen («MUESTRA del kit») hasta que pongas las tuyas."},
        {"nube": "Docker Engine dentro de WSL", "local": "Docker Desktop, si ya lo tienes", "diferencia": "Funciona (la auditoría lo marca «ojo»), pero IA Privada 8 asume Docker Engine dentro de WSL, y Docker pide no tener los dos. instalar.sh se detiene si ve Docker Desktop: o lo quitas, o te quedas con él y te saltas instalar.sh."},
        {"nube": "Windows 11 con red mirrored", "local": "Windows 10 21H2 o 22H2 con red NAT", "diferencia": "La Mac entra igual, pero por un reenvío de Windows que apunta a la IP de hoy de Ubuntu: después de cada arranque de WSL hay que correr reenvio.ps1 otra vez."},
    ],
    "arranque": "unzip gpu-casa-entorno.zip && cd gpu-casa-entorno\ncp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # tu ficha de la estación 1, si ya la tienes\npython3 verificar.py mundo scripts entrada",
    "python": "python3",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.10 o más, las 19 muestras, los scripts de la laptop sanos y las capturas del laboratorio en entrada/.",
    conceptos=["wsl2"],
    explica="Lo que se piensa en esta estación corre en tu Mac; lo que se instala, en la laptop, con los scripts del kit. En la Mac no hace falta nada más que Python: el kit no usa paquetes. "
            "<code>verificar.py mundo scripts entrada</code> revisa Python, las muestras y <code>caso.env</code>; que los scripts de Ubuntu tengan saltos de línea de Linux y los de Windows estén en ASCII; que el sshd sea solo con llave; y que <code>entrada/</code> tenga la ficha y las tres capturas. "
            "Si ya hiciste la estación 1, copia tu <code>equipo.json</code> a <code>entrada/</code>: la receta sale de esa ficha. Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version", L("p0 python")),
        cmd("find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts entrada", L("p0 verificar")),
        cmd(f"{V} wslconfig receta revisar calor listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada."),
    ],
    verifica="<code>verificar.py mundo scripts entrada</code> en verde: Python 3.10 o más, las 19 muestras, <code>caso.env</code> con las cifras del laboratorio, los scripts sanos y la ficha y las capturas en <code>entrada/</code> (si son muestras, lo dice).",
    ojo="Si copiaste tu <code>equipo.json</code> y <code>entrada</code> dice «MUESTRA», copiaste el de otra carpeta: el de la estación 1 dice <code>\"muestra\": false</code> cuando salió de tu captura.",
))

G.append(dict(n=1, id="scripts", titulo="Los scripts de la laptop: qué hace cada uno y dónde corre",
    objetivo="Saber qué cambia cada script en la laptop, en qué máquina corre, y por qué los de Ubuntu van con saltos de Linux y los de Windows en ASCII.",
    conceptos=["systemd", "sshd-socket", "saltos-linea"],
    explica="La laptop se arregla con scripts, no a mano: así se puede repetir y revisar. En Windows, <code>preparar-windows.ps1</code> escribe el <code>.wslconfig</code>, abre el puerto en el firewall y cambia la energía; va en ASCII porque Windows PowerShell 5.1 lee un .ps1 sin BOM en la codificación vieja de Windows. "
            "En Ubuntu, <code>sshd.sh</code> instala el servidor de SSH: en Ubuntu 24.04 no corre todo el tiempo; <b>systemd</b>, el proceso que arranca los servicios, escucha el puerto con <code>ssh.socket</code> y lo despierta cuando llega alguien (<b>activación por socket</b>). Por eso, al cambiar el puerto se hace <code>daemon-reload</code> y se reinicia el socket. "
            "El <code>sshd-dojo.conf</code> va primero (<code>10-dojo.conf</code>): en sshd, el primer valor que encuentra gana. <code>instalar.sh</code> sigue las guías oficiales de Docker y de NVIDIA con las versiones fijas, y <code>revisar-entorno.sh</code> solo lee. "
            "Los de Ubuntu llevan <b>saltos de línea de Linux</b> (LF): si alguien los guarda en el Bloc de notas, quedan con CR LF y bash truena.",
    codigo=[archivo("wsl/sshd.sh", "bash", "Viene en el kit: corre una vez en la terminal de Ubuntu, en el paso 4.", base=KIT),
            archivo("windows/preparar-windows.ps1", "text", "Viene en el kit: corre como administrador en el paso 4. <code>-SoloMostrar</code> enseña lo que haría sin cambiar nada.", base=KIT)],
    comandos=[
        cmd("file wsl/*.sh wsl/*.conf mac/*.sh windows/*.ps1", L("p1 file"), "Los .sh en UTF-8 sin «CRLF»; los .ps1, «ASCII text»."),
        cmd("for f in wsl/*.sh mac/*.sh; do bash -n \"$f\" && echo \"$f: sintaxis ok\"; done", L("p1 bash"), "<code>bash -n</code> lee el script sin correrlo: solo revisa la sintaxis."),
        cmd("grep -v \"^#\" wsl/sshd-dojo.conf", L("p1 conf")),
        cmd("sed -n '/^param(/,/^)/p' windows/preparar-windows.ps1", L("p1 param"), "Los parámetros: los llena tu receta (paso 3)."),
        cmd("grep -n \"^DOCKER_VERSION\\|^NVIDIA_CONTAINER_TOOLKIT_VERSION\" wsl/instalar.sh", L("p1 versiones"), "Fijas a propósito: la misma versión en tu laptop y en la del laboratorio."),
        cmd("python3 -c \"import re; print(' · '.join(m.strip('\\\"') for m in re.findall(r'^\\s*seccion (\\\"[^\\\"]+\\\"|\\S+)', open('wsl/revisar-entorno.sh').read(), re.M)))\"", L("p1 secciones"), "Lo que lee <code>revisar-entorno.sh</code>, una sección por cosa."),
        cmd(f"{V} scripts", L("p1 verificar")),
    ],
    verifica="<code>verificar.py scripts</code> en verde: los 5 scripts de bash con «#!/usr/bin/env bash» y saltos LF, los 2 .ps1 en ASCII, y el sshd en el puerto de <code>caso.env</code>, solo con llave y sin root.",
    ojo="Si abres un .sh en Windows para leerlo, no lo guardes. Y si lo editas, en VS Code abajo a la derecha tiene que decir «LF», no «CRLF».",
    en_pagina={"conceptos": ["systemd", "sshd-socket", "saltos-linea"]}))

G.append(dict(n=2, id="wslconfig", titulo="La red, la memoria y el .wslconfig de tu laptop",
    objetivo="red(), memoria_gb() y wslconfig(): mirrored o NAT por el build, memory solo si hace falta, e instanceIdleTimeout=-1.",
    conceptos=["mirrored", "nat-portproxy", "wslconfig"],
    explica="Tres decisiones que salen de la ficha. La <b>red</b>: con Windows 11 22H2 o más (build ≥ 22621), <b>mirrored</b>: Ubuntu usa la IP de la laptop. Con Windows 10 21H2 o 22H2 (≥ 19044), <b>NAT</b>: Ubuntu vive en una red interna y Windows reenvía el puerto. Con menos, no hay GPU en WSL y <code>red()</code> lo dice con un error. "
            "La <b>memoria</b>: WSL2 toma la mitad de la RAM; si eso no llega a 6 GB, se le da todo menos 3 para Windows. Y el <b>apagado</b>: por omisión WSL apaga Ubuntu 15 s después de que se cierra la última terminal o sesión, y un sshd o Docker corriendo no cuenta como uso. "
            "<code>instanceIdleTimeout=-1</code> en <code>[general]</code> lo desactiva (documentación de Microsoft). Todo eso es el <code>.wslconfig</code>, que va en tu carpeta de Windows y WSL lee al arrancar.",
    codigo=[{"lang": "python", "path": "pipeline/receta.py", "code": funciones("pipeline/receta.py", ["rama", "red", "memoria_gb", "wslconfig"]),
             "nota": "Solo estas cuatro; el archivo completo, en el paso 3. <code>rama()</code> viene hecha."}],
    comandos=[
        cmd(PY("p2 builds"), L("p2 builds"), "Las 6 fichas de muestra, por su build."),
        cmd("python3 pipeline/receta.py --muestra envy-rtx2060-maxq-win10 | sed -n '/^```ini/,/^```$/p'", L("p2 envy"), "Windows 10: sin <code>networkingMode</code> (NAT es la omisión) y con 16 GB, sin <code>memory</code>: <code>[wsl2]</code> no se escribe."),
        cmd("python3 pipeline/receta.py --muestra pavilion-gtx1660ti | sed -n '/^```ini/,/^```$/p'", L("p2 pavilion"), "Una de 8 GB: <code>memory</code> sí."),
        cmd(f"{V} wslconfig", L("p2 verificar")),
    ],
    verifica="<code>verificar.py wslconfig</code> en verde: la red de las 5 fichas por su build, el <code>.wslconfig</code> exacto de cada una, y Windows 10 1909 rechazado con un error que dice «GPU_WSL_BUILD».",
    ojo="Las llaves del <code>.wslconfig</code> van sin espacios alrededor del «=», una por línea, y en ASCII. Y la llave es <code>instanceIdleTimeout</code>, en <code>[general]</code>: <code>vmIdleTimeout</code> es otra cosa (cuánto vive la máquina virtual cuando ya no hay distros) y no se documenta que acepte -1.",
    en_pagina={"conceptos": ["mirrored", "nat-portproxy", "wslconfig"], "precalculos": ["ram-wsl", "idle", "red"]}))

G.append(dict(n=3, id="receta", titulo="La receta: los pasos de tu laptop, en orden",
    objetivo="pasos() y receta(): de las plantillas a los comandos exactos de tu laptop, con su máquina, y RECETA.md para tenerlo a la mano en el celular.",
    conceptos=["driver-wsl"],
    explica="Las <code>PLANTILLAS</code> de <code>receta.py</code> ya traen cada paso: dónde corre (Windows, Windows como administrador, WSL o tu Mac), su título, sus comandos con huecos (<code>{PUERTO_SSH}</code>, <code>{red}</code>…) y su porqué. "
            "<code>pasos()</code> elige cuáles van y los llena: el <b>driver</b> solo si tu rama es menor que 580 (y solo en Windows: dentro de WSL el driver ya aparece solo); el <b>reenvío</b> solo con NAT. "
            "<code>receta()</code> junta todo con la huella de tu ficha, y <code>markdown()</code> (ya hecha) escribe <code>RECETA.md</code>. Desde ahí, los comandos de la laptop salen de tu receta, no de esta página: así llevan tu red, tu puerto y tu <code>.wslconfig</code>.",
    codigo=[archivo("pipeline/receta.py", "python")],
    comandos=[
        cmd("python3 pipeline/receta.py --muestra envy-rtx2060-maxq-win10 | grep \"^## \"", L("p3 envy"), "La ENVY de muestra: driver viejo y Windows 10, con el reenvío."),
        cmd("python3 pipeline/receta.py --muestra laboratorio-rtx2060-al-dia | grep \"^## \"", L("p3 al dia"), "La del laboratorio con el driver al día: sin el paso del driver."),
        cmd("python3 pipeline/receta.py", num(r"(✓ receta/[^\n]*)", RECETA), "Con tu <code>entrada/equipo.json</code> (por ahora, la MUESTRA): escribe <code>receta/</code>."),
        cmd("cat receta/wslconfig; echo \"($(wc -c < receta/wslconfig | tr -d ' ') bytes, $(LC_ALL=C grep -c $'\\r' receta/wslconfig) CR)\"", L("p3 wslconfig"), "Sin CR: preparar-windows.ps1 lo escribe así en Windows."),
        cmd("sed -n '/^## 4\\./,/^## 5\\./p' receta/RECETA.md", L("p3 windows"), "Un paso de la receta, como lo vas a leer en la laptop."),
        cmd(f"{V} receta", L("p3 verificar")),
    ],
    verifica="<code>verificar.py receta</code> en verde: los pasos de las 5 fichas de muestra en su orden, cada uno con su máquina, sus comandos llenos y su porqué; y <code>receta/</code> igual a lo que da tu código hoy, con la huella de tu <code>equipo.json</code>.",
    ojo=f"La receta de la muestra tiene {PASOS} pasos y empieza con el driver. Si tu ficha dice un driver de la rama 580 o más, la tuya no lo trae: ya está al día.",
    en_pagina={"conceptos": ["driver-wsl"], "precalculos": ["driver-rama"]}))

G.append(dict(n=4, id="windows", titulo="En la laptop: el driver, WSL, Windows y el SSH",
    objetivo="El driver 580 o más en Windows, Ubuntu 24.04 en WSL2, el .wslconfig, el firewall y la energía, el sshd en el 2222 y tu Mac entrando con su llave.",
    conceptos=["wsl2", "firewall-hyperv", "llave-ssh", "energia"],
    explica="Ahora la laptop, con tu <code>RECETA.md</code> abierto. Primero el <b>driver</b>, en Windows (nvidia.com, «Game Ready», instalación limpia, ≈ 10 a 20 min con su reinicio). Después <code>wsl --install -d Ubuntu-24.04</code> en PowerShell como administrador: pide reiniciar la primera vez, y al abrir Ubuntu te pide un usuario y una contraseña de Linux. "
            "En tu Mac, tu <b>llave de SSH</b>: la privada se queda ahí; la <code>.pub</code> viaja a la carpeta Descargas de la laptop (USB o correo: no es secreta). "
            "<code>preparar-windows.ps1</code>, como administrador, deja el <code>.wslconfig</code>, la regla del <b>firewall de Hyper-V</b> para el 2222 (con mirrored, el tráfico a WSL lo filtra ese firewall, no el de siempre) y la <b>energía</b>: sin suspender, sin hibernar y sin dormirse al cerrar la tapa, conectada a la corriente. Después, <code>wsl --shutdown</code> y 8 segundos, para que WSL lea el archivo. "
            "En la terminal de Ubuntu, <code>sshd.sh</code> con tu <code>.pub</code>. Y en tu Mac, la laptop en <code>~/.ssh/config</code>: desde ahí, todo se hace desde la Mac. "
            "Las salidas de la laptop no están en esta página hasta la primera corrida: nada de lo que sale de tu equipo se inventa.",
    codigo=[archivo("wsl/sshd-dojo.conf", "text", "Lo que instala <code>sshd.sh</code> en <code>/etc/ssh/sshd_config.d/10-dojo.conf</code>.", base=KIT)],
    comandos=[
        laptop("w4 driver", "nvidia-smi --query-gpu=name,driver_version --format=csv,noheader",
               "En PowerShell de la laptop, después de instalar el driver y reiniciar. Lo que deberías ver: tu GPU y un driver de la rama 580 o más (por ejemplo, 621.47)."),
        laptop("w4 wsl", "wsl --install -d Ubuntu-24.04\n# reinicia si lo pide; abre «Ubuntu 24.04» desde Inicio y crea tu usuario y tu contraseña de Linux\nwsl --update\nwsl --version\nwsl -l -v\ncd $HOME\\Downloads\nInvoke-WebRequest https://dojo.trueml.app/kits/gpu-casa-entorno.zip -OutFile gpu-casa-entorno.zip -UseBasicParsing\nExpand-Archive gpu-casa-entorno.zip -DestinationPath .",
               "En PowerShell como administrador (clic derecho → «Ejecutar como administrador»; ≈ 10 a 20 min, más un reinicio). Anota tu usuario de Linux: va en <code>~/.ssh/config</code>. <code>wsl -l -v</code> tiene que decir <code>Ubuntu-24.04</code> con VERSION 2. Las tres últimas líneas bajan el kit a Descargas: de ahí salen los scripts de los pasos que siguen."),
        cmd("ssh-keygen -t ed25519 -f ~/.ssh/laptop-dojo -C \"mac a laptop-dojo\"\ncat ~/.ssh/laptop-dojo.pub",
            L("p4 llave"), "En tu Mac. Aquí se corrió con <code>-N \"\"</code> (sin frase) en una carpeta de prueba, para ver la forma: la privada con permisos <code>-rw-------</code>, la pública en una línea que empieza con <code>ssh-ed25519</code>. La tuya puede llevar frase."),
        laptop("w4 preparar", "cd $HOME\\Downloads\\gpu-casa-entorno\\windows\npowershell -ExecutionPolicy Bypass -File .\\preparar-windows.ps1 -Red mirrored -Puerto 2222 -InactivoMs -1 -MemoriaGB 0 -SoloMostrar\npowershell -ExecutionPolicy Bypass -File .\\preparar-windows.ps1 -Red mirrored -Puerto 2222 -InactivoMs -1 -MemoriaGB 0\nwsl --shutdown\nStart-Sleep 8; wsl --list --running\nGet-Content $HOME\\.wslconfig\npowercfg /q SCHEME_CURRENT SUB_SLEEP STANDBYIDLE",
               "En PowerShell como administrador, con los parámetros de TU receta (paso «windows»). La primera línea con <code>-SoloMostrar</code> enseña lo que haría sin cambiar nada; la segunda lo hace. Lo que deberías ver: el driver revisado, el .wslconfig escrito (y su respaldo), la regla WSL-SSH y los tres powercfg; después de los 8 s, «There are no running distributions.» (o lo mismo en español), tu <code>.wslconfig</code> y, en la última, el índice de AC en <code>0x00000000</code> (0 = nunca suspender: se confirma con esta corrida)."),
        laptop("w4 reenvio", "cd $HOME\\Downloads\\gpu-casa-entorno\\windows\npowershell -ExecutionPolicy Bypass -File .\\reenvio.ps1 -Puerto 2222",
               "Solo si tu receta dice red NAT (Windows 10), como administrador, y otra vez después de cada arranque de WSL: la IP de Ubuntu cambia."),
        laptop("u4 sshd", "bash /mnt/c/Users/<tu-usuario-de-Windows>/Downloads/gpu-casa-entorno/wsl/sshd.sh /mnt/c/Users/<tu-usuario-de-Windows>/Downloads/laptop-dojo.pub\nwslinfo --networking-mode",
               "En la terminal de Ubuntu (pide tu contraseña de Linux para sudo). Tu usuario de Windows sale de <code>ls /mnt/c/Users</code>. Lo que deberías ver: <code>sshd -t</code> sin errores, «LISTEN … :2222», tu IP en la última línea de <code>sshd.sh</code> (con mirrored, la misma que <code>ipconfig</code> en Windows) y el modo de red: <code>mirrored</code> o <code>nat</code>."),
        cmd("sed -n '/^## 6\\./,/^## 7\\./p' receta/RECETA.md | sed -n '/^Host/,/^EOF/p'", L("p4 config"), "En tu Mac: el bloque que tu receta agrega a <code>~/.ssh/config</code>. Cambia la IP y tu usuario de Linux."),
        laptop("m4 ssh", "ssh laptop-dojo 'uname -r && grep PRETTY /etc/os-release'",
               "En tu Mac. La primera vez pregunta si confías en la huella de la laptop: «yes». Lo que deberías ver: un kernel que termina en <code>microsoft-standard-WSL2</code> y «Ubuntu 24.04»."),
    ],
    verifica="Desde tu Mac, <code>ssh laptop-dojo</code> entra sin pedir contraseña (o solo la frase de tu llave) y dice Ubuntu 24.04 con un kernel WSL2. No hay check todavía: lo revisa <code>revisar.py</code> en el paso 6.",
    ojo="Si <code>ssh</code> se queda esperando (timeout), es el firewall o la IP: la regla de Hyper-V (mirrored) o el reenvío (NAT). Si dice «Connection refused», llegó a la laptop pero nadie escucha: WSL apagada o sshd sin arrancar. Si dice «Permission denied (publickey)», la .pub no está en <code>authorized_keys</code> o usaste otra llave.",
    en_pagina={"conceptos": ["wsl2", "firewall-hyperv", "llave-ssh", "energia"]}))

G.append(dict(n=5, id="docker", titulo="Docker Engine y el NVIDIA Container Toolkit",
    objetivo="Docker Engine dentro de Ubuntu, con el Toolkit configurado, y nvidia-smi respondiendo dentro de un contenedor.",
    conceptos=["docker-engine", "container-toolkit"],
    explica="<b>Docker Engine</b> es el servidor de contenedores de Linux; va dentro de Ubuntu, como lo piden IA Privada 7 y 8, y se maneja desde la Mac por SSH. <b>Docker Desktop</b> (la app de Windows) es la alternativa, pero no los dos: <code>instalar.sh</code> se detiene si lo ve. "
            "El <b>NVIDIA Container Toolkit</b> es el puente: cuando un contenedor pide <code>--gpus all</code>, le pone adentro el driver de Windows (que en WSL aparece como <code>/usr/lib/wsl/lib</code>). "
            "El script sigue las guías oficiales: quita los paquetes que chocan, agrega el repositorio de Docker con su llave, instala la versión fija, agrega el de NVIDIA, instala el Toolkit, corre <code>nvidia-ctk runtime configure --runtime=docker</code>, reinicia Docker y prueba <code>nvidia-smi</code> en un contenedor. Te agrega al grupo <code>docker</code>: desde la siguiente sesión, sin sudo.",
    codigo=[archivo("wsl/instalar.sh", "bash", "Viene en el kit. Corre en Ubuntu; se lanza desde tu Mac por SSH.", base=KIT)],
    comandos=[
        cmd("grep -n '^echo \"== ' wsl/instalar.sh", L("p5 pasos"), "En tu Mac: las 4 partes del script."),
        cmd("grep -n \"exit 1\" wsl/instalar.sh", L("p5 guardias"), "Donde se detiene antes de cambiar nada: otro Ubuntu, Docker Desktop, un driver de Linux."),
        laptop("m5 copiar", "ssh laptop-dojo 'mkdir -p ~/dojo'\nscp -r wsl laptop-dojo:~/dojo/",
               "En tu Mac, en la carpeta del kit: los scripts de Ubuntu, a <code>~/dojo/wsl/</code> de la laptop."),
        laptop("m5 instalar", "ssh -t laptop-dojo 'bash ~/dojo/wsl/instalar.sh'",
               "En tu Mac (≈ 3 a 8 min, según tu internet; <code>-t</code> porque pide tu contraseña de Linux). Lo que deberías ver al final: la tabla de <code>nvidia-smi</code> impresa desde un contenedor <code>ubuntu:24.04</code>."),
        laptop("m5 gpu", "ssh laptop-dojo 'docker run --rm --gpus all ubuntu:24.04 nvidia-smi --query-gpu=name,memory.total,compute_cap,driver_version --format=csv,noheader'",
               "En tu Mac, ya sin sudo (es otra sesión). La misma GPU y el mismo driver que fuera del contenedor."),
    ],
    verifica="<code>docker run --rm --gpus all ubuntu:24.04 nvidia-smi</code> responde con tu GPU y tu driver, sin sudo. Lo revisa <code>revisar.py</code> (criterios docker, grupo-docker, toolkit y gpu-contenedor) en el paso 6.",
    ojo="«could not select device driver \"\" with capabilities: [[gpu]]» = falta el Toolkit o configurarlo. «permission denied … docker.sock» = la sesión es de antes de entrar al grupo docker: sal y vuelve a entrar. «NVIDIA-SMI has failed» dentro y fuera = un driver de Linux dentro de WSL.",
    en_pagina={"conceptos": ["docker-engine", "container-toolkit"]}))

G.append(dict(n=6, id="revisar", titulo="La auditoría: revisar.py",
    objetivo="secciones(), los criterios del driver, de la GPU en el contenedor y del .wslconfig, criterios() y revisar(): entorno.json con 16 criterios de la laptop.",
    conceptos=["huella"],
    explica="<code>revisar-entorno.sh</code> lee todo lo de la laptop en ≈ 30 s y lo deja en una captura de texto, una sección por cosa (<code>### sshd</code>, <code>### firewall</code>…). En la Mac, <code>secciones()</code> la parte, y cada criterio lee su sección y dice <b>ok</b>, <b>falta</b> u <b>ojo</b>, con lo que leyó (<code>dato</code>) y qué hacer (<code>texto</code>). "
            "Escribes cuatro: el <b>driver</b> (de la rama 580 o más, leído dentro de WSL), que <b>no haya driver de Linux</b>, la <b>GPU en el contenedor</b> (la misma GPU y el mismo driver que afuera) y el <b>.wslconfig</b> igual al de tu receta. Los otros doce vienen hechos: léelos como ejemplo. "
            "<code>revisar()</code> junta todo con las <b>huellas</b> de las capturas y de la receta: si mañana llega otra captura y nadie vuelve a correr la auditoría, <code>verificar.py</code> lo nota.",
    codigo=[{"lang": "python", "path": "pipeline/revisar.py", "code": funciones("pipeline/revisar.py", ["secciones", "c_driver", "c_sin_driver_linux", "c_gpu_contenedor", "c_wslconfig", "criterios", "revisar"]),
             "nota": "Lo tuyo de este paso. El archivo completo, con los demás criterios, en el paso 7."}],
    comandos=[
        laptop("m6 revisar", "ssh -t laptop-dojo 'bash ~/dojo/wsl/revisar-entorno.sh'\nscp laptop-dojo:~/dojo/entorno-crudo.txt entrada/",
               "En tu Mac (≈ 30 s; pide tu contraseña de Linux una vez, para <code>sshd -T</code>). Antes, mueve la muestra: <code>mkdir -p entrada/anteriores && mv entrada/entorno-crudo.txt entrada/anteriores/</code>."),
        cmd("grep -n \"^### \" entrada/entorno-crudo.txt", L("p6 secciones"), "La captura del laboratorio (MUESTRA): 21 secciones."),
        cmd("sed -n '/^### sshd/,/^### llaves/p' entrada/entorno-crudo.txt", L("p6 sshd"), "Lo que dice <code>sshd -T</code>: la configuración que de verdad usa sshd, ya combinada."),
        cmd("python3 pipeline/revisar.py --muestra driver-linux | grep -E \"^# |✗|!\"", L("p6 driver-linux"), "Alguien siguió una guía de Ubuntu normal: un driver de Linux dentro de WSL."),
        cmd("python3 pipeline/revisar.py --muestra sin-toolkit | grep -E \"^# |✗|!\"", L("p6 sin-toolkit")),
        cmd("python3 pipeline/revisar.py --muestra docker-desktop | grep -E \"^# |✗|!\"", L("p6 docker-desktop"), "Docker Desktop: lista, con dos «ojo»."),
        cmd("python3 pipeline/revisar.py --muestra driver-viejo | grep -E \"^# |✗|!\"", L("p6 driver-viejo"), "Un driver de 2024: funciona, pero no con CUDA 13."),
        cmd("python3 pipeline/revisar.py", L("p6 revisar"), "Con las capturas de <code>entrada/</code> y tu receta: escribe <code>entorno.json</code> y <code>entorno.md</code>."),
        cmd(f"{V} revisar", L("p6 verificar")),
    ],
    verifica="<code>verificar.py revisar</code> en verde: con las 7 capturas de muestra, los criterios en su orden y los que quedan en falta u ojo en cada una (driver de Linux, sin Toolkit, Docker Desktop, Windows 10 con reenvío, se apaga, driver viejo y la lista).",
    ojo="Dentro de WSL, <code>nvidia-smi</code> no está en <code>/usr/bin</code>: está en <code>/usr/lib/wsl/lib</code>. Si la captura dice <code>/usr/bin/nvidia-smi</code>, alguien instaló <code>nvidia-utils</code> de Linux.",
    en_pagina={"conceptos": ["huella"]}))

G.append(dict(n=7, id="mac", titulo="Desde tu Mac: SSH, la GPU, el túnel y «sigue prendida»",
    objetivo="probar-ssh.sh corrido desde tu Mac, c_sigue_prendida() escrito, y la auditoría con los 19 criterios.",
    conceptos=["tunel-ssh"],
    explica="La prueba de fuego es la que va a hacer IA Privada 7: <code>mac/probar-ssh.sh</code> entra por SSH, pide la GPU en un contenedor, levanta un servidor de prueba en el 8000 de la laptop (solo en <code>127.0.0.1</code>, invisible para la red) y lo alcanza con un <b>túnel</b> desde el 8300 de tu Mac. "
            "Después espera 2 minutos sin ninguna sesión abierta y vuelve a entrar. Si WSL se apagó, la segunda conexión falla, o entra pero Linux acaba de arrancar: lo dice el <b>uptime</b> (los segundos que lleva prendido Linux). "
            "<code>c_sigue_prendida()</code> compara los dos uptimes: después de 120 s, el segundo tiene que ser ≈ 120 s mayor que el primero.",
    codigo=[archivo("pipeline/revisar.py", "python"), archivo("mac/probar-ssh.sh", "bash", "Viene en el kit. Corre en tu Mac.", base=KIT)],
    comandos=[
        laptop("m7 probar-ssh", "bash mac/probar-ssh.sh laptop-dojo",
               "En tu Mac, en la carpeta del kit (≈ 3 min). Escribe <code>entrada/mac-ssh.txt</code>; antes, aparta la muestra: <code>mv entrada/mac-ssh.txt entrada/anteriores/</code>. Lo que deberías ver: las 4 partes y cada <code>[código 0]</code>."),
        cmd("cat entrada/mac-ssh.txt", L2("p7 mac"), "La MUESTRA del laboratorio."),
        cmd("python3 pipeline/revisar.py --muestra se-apaga | grep -E \"^# |✗|!\"", L("p7 se-apaga"), "Una laptop sin el <code>.wslconfig</code> ni la energía: 2 minutos después, nadie contesta."),
        cmd(PY("p7 envy"), L("p7 envy"), "La ENVY de muestra con Windows 10: red NAT y el reenvío apuntando a la IP de hoy."),
        cmd(f"{V} revisar", L("p7 verificar")),
    ],
    verifica="<code>verificar.py revisar</code> en verde, con «sigue-prendida» incluido. Con tu laptop: <code>entorno.md</code> dice «lista para IA Privada 7 y 8».",
    ojo="Si la segunda conexión falla, no es el SSH: es WSL que se apagó. Revisa <code>instanceIdleTimeout=-1</code> en <code>[general]</code>, <code>wsl --update</code> y <code>wsl --shutdown</code> (WSL solo lee el archivo al arrancar). Si el túnel da «http 000», algo en tu Mac ya ocupa el 8300: <code>lsof -i :8300</code>.",
    en_pagina={"conceptos": ["tunel-ssh"]}))

G.append(dict(n=8, id="calor", titulo="5 minutos de carga: calor.py",
    objetivo="carga.sh corrido en la laptop, y tabla(), corridas() y resumen(): cuánto se calentó la GPU, cuánto bajó el reloj y si frenó.",
    conceptos=["throttling", "gflops"],
    explica="La primera lectura de calor, antes de entrenar en la estación 4. <code>carga.sh</code> corre <b>nbody</b> (una simulación de gravedad de los ejemplos de CUDA de NVIDIA) en un contenedor, una y otra vez, 5 minutos; cada corrida dice sus <b>GFLOP/s</b>. "
            "Mientras, anota <code>nvidia-smi</code> cada 5 s dos veces: el de Windows y el de WSL. Dentro de WSL, nvidia-smi no da la utilización de la GPU (NVIDIA lo documenta): por eso la tabla que manda es la de Windows (<code>FUENTE_CALOR=windows</code>). "
            "<code>tabla()</code> convierte el CSV de nvidia-smi (quita unidades, <code>[N/A]</code> es <code>None</code>, «Active» es <code>True</code>), <code>corridas()</code> saca los GFLOP/s de cada corrida, y <code>resumen()</code> compara el primer minuto con el último: si el rendimiento cae más de 10 % o hubo un <b>freno</b> térmico, «frena».",
    codigo=[archivo("pipeline/calor.py", "python"), archivo("wsl/carga.sh", "bash", "Viene en el kit. Corre en Ubuntu; se lanza desde tu Mac.", base=KIT)],
    comandos=[
        laptop("m8 carga", "ssh laptop-dojo 'bash ~/dojo/wsl/carga.sh 5 5'\nscp laptop-dojo:~/dojo/calor-crudo.txt entrada/",
               f"En tu Mac (≈ {CARGA_MIN_TXT} min, más la primera descarga de la imagen, ≈ 122 MB). Con la laptop conectada, en una mesa dura y con las rejillas libres. Lo que deberías ver: «corrida 1 … N» y al final <code>Listo</code>."),
        cmd("sed -n '/^### windows/,/^### wsl/p' entrada/calor-crudo.txt | sed -n '1,4p'", L2("p8 calor"), "La MUESTRA: la tabla de Windows, la de WSL (sin utilización) y la primera corrida de nbody."),
        cmd("python3 pipeline/calor.py --muestra frena", L("p8 frena"), "Una laptop que se calienta: el reloj baja y los GFLOP/s también."),
        cmd("python3 pipeline/calor.py --muestra corta", L("p8 corta"), "1 minuto de carga no alcanza: el calor de una laptop se ve después de minutos."),
        cmd("python3 pipeline/calor.py", L("p8 calor.py"), "Con <code>entrada/calor-crudo.txt</code>: escribe <code>calor.json</code> y <code>calor.md</code>."),
        cmd(f"{V} calor", L("p8 verificar")),
    ],
    verifica="<code>verificar.py calor</code> en verde: <code>tabla()</code> con unidades, <code>[N/A]</code> y «Active»; la muestra estable, la que frena, la corta rechazada, y la tabla de WSL rechazada por no tener utilización.",
    ojo=f"Con la muestra del laboratorio el reloj baja de {RELOJ1} a {RELOJ2} MHz y aparece «sw_power_cap»: llegar al límite de potencia bajo carga es normal. Lo que no es normal es un freno térmico (thermal_slowdown) o una caída grande.",
    en_pagina={"conceptos": ["throttling", "gflops"], "precalculos": ["carga", "caida"]}))

G.append(dict(n=9, id="listo", titulo="Lista para IA Privada: todo de la misma entrada",
    objetivo="receta/, entorno.json y calor.json salidos de lo que hay hoy en entrada/, con sus huellas, y los 8 checks en verde.",
    conceptos=["huella", "wslconfig"],
    explica="El último check junta todo: que <code>entorno.json</code> salga de las capturas que hay hoy en <code>entrada/</code> y de tu receta (por sus huellas), que diga lo mismo que tu código diría hoy, y lo mismo con <code>calor.json</code>. "
            "Con tus capturas, <code>entorno.md</code> es la hoja que se entrega: si dice «lista para IA Privada 7 y 8», la laptop está como la piden las estaciones que siguen. "
            "<b>Si la laptop se reinicia</b> (un apagón, Windows Update), WSL no arranca sola: alguien inicia sesión en Windows y corre <code>wsl -d Ubuntu-24.04 --exec true</code> (o abre Ubuntu); con <code>instanceIdleTimeout=-1</code>, después sigue prendida.",
    codigo=[],
    comandos=[
        cmd("shasum -a 256 entrada/entorno-crudo.txt entrada/mac-ssh.txt receta/receta.json | cut -c1-16,65-\npython3 -c \"import json; print(json.dumps(json.load(open('entorno.json'))['huellas'], indent=1))\" | cut -c1-40", L("p9 huellas"), "Las mismas huellas en los archivos y en <code>entorno.json</code>."),
        cmd("python3 pipeline/revisar.py && python3 pipeline/calor.py\npython3 verificar.py", de_laptop("m9 verificar"),
            "En tu Mac, con tus tres capturas en <code>entrada/</code>: los 8 checks y <code>listo</code> diciendo «tu laptop»."),
        cmd(f"{V}", L("final verificar"), "Con las MUESTRAS en entrada/: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> en verde con tus capturas: <code>listo</code> dice «tu laptop: lista para IA Privada 7 y 8» y el veredicto del calor.",
    ojo="Si cambias <code>caso.env</code> o traes otra captura, se rehace en orden: <code>receta.py</code>, <code>revisar.py</code>, <code>calor.py</code>. Las capturas viejas no se borran: van a <code>entrada/anteriores/</code>.",
    en_pagina={}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas, <code>caso.env</code> y los scripts de la laptop no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba y el de cada función). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu laptop o de una muestra, y dicho cuál: una muestra no es tu laptop.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: Python, las muestras y caso.env con las cifras del laboratorio.", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts de la laptop sanos: saltos de Linux, ASCII en Windows, sshd solo con llave.", "check": "scripts"},
        {"n": 3, "objetivo": "La ficha y las tres capturas en entrada/, legibles (las muestras o las tuyas, y se sabe cuáles).", "check": "entrada"},
        {"n": 4, "objetivo": "La red y el .wslconfig de cada ficha de muestra, y la que no tiene GPU en WSL, rechazada.", "check": "wslconfig", "pista": "¿Qué dice el build? ¿Y en qué sección va la llave del apagado?"},
        {"n": 5, "objetivo": "Los pasos de cada ficha, en orden, con su máquina y sus comandos; tu receta/ al día.", "check": "receta", "pista": "¿Cuándo sobra el paso del driver? ¿Y el del reenvío?"},
        {"n": 6, "objetivo": "La auditoría de las 7 capturas de muestra, con los criterios en falta u ojo que tocan.", "check": "revisar", "pista": "La GPU dentro del contenedor, ¿contra qué se compara?"},
        {"n": 7, "objetivo": "El calor de las muestras: estable, frena, la corta y la tabla sin utilización.", "check": "calor", "pista": "¿Qué filas son de la carga y cuáles del reposo?"},
        {"n": 8, "objetivo": "entorno.json y calor.json de lo que hay hoy en entrada/, con sus huellas.", "check": "listo"},
    ],
}

# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, arreglo):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(confirma_code, F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check):
    return num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} sintoma"))


CRLF_BASH = F("crlf bash")
e["fallas"] = [
    falla("crlf", "saltos-linea", "scripts",
          f"En la laptop, <code>instalar.sh</code> truena antes de instalar nada (<code>{CRLF_BASH.split(': ', 1)[1]}</code>), y <code>verificar.py scripts</code> dice: {sint('crlf', 'scripts')}",
          ["el script se cortó al copiarlo", "el script quedó con saltos de línea de Windows", "la laptop no tiene bash"],
          "file wsl/instalar.sh\nLC_ALL=C grep -c $'\\r' wsl/instalar.sh\nhead -1 wsl/instalar.sh | xxd | head -2",
          "<code>sed -i '' 's/\\r$//' wsl/instalar.sh</code> (en Linux, <code>sed -i</code> sin las comillas vacías). Los <code>0d 0a</code> vuelven a ser <code>0a</code>. Y la causa: editar un .sh en el Bloc de notas, o Git en Windows con <code>core.autocrlf=true</code>; un <code>.gitattributes</code> con <code>*.sh text eol=lf</code> lo evita."),
    falla("puerto-22", "sshd-socket", "scripts",
          f"La receta abre el 22, y <code>verificar.py scripts receta</code> dice: {sint('puerto-22', 'scripts')}",
          ["alguien cambió sshd-dojo.conf", "alguien cambió el puerto en caso.env", "la receta perdió su plantilla"],
          "grep -n \"^PUERTO_SSH\" caso.env\ngrep -n \"^Port\" wsl/sshd-dojo.conf\npython3 pipeline/receta.py --muestra laboratorio-rtx2060 | grep -E \"preparar-windows|^  Port\"",
          "<code>PUERTO_SSH=2222</code> en <code>caso.env</code> y <code>python3 pipeline/receta.py</code>. Con mirrored, WSL y Windows comparten los puertos: el 22 puede ser del OpenSSH de Windows, y el que arranca primero se lo queda. El 2222 no esconde nada (la llave es la que protege); evita el choque y es el que esperan IA Privada 7 y 8."),
    falla("contrasena", "llave-ssh", "scripts",
          f"Nadie lo notó en la laptop: todo entra igual. <code>verificar.py scripts</code> dice: {sint('contrasena', 'scripts')}",
          ["el sshd quedó aceptando contraseñas", "la llave de la Mac se borró", "el puerto cambió"],
          "grep -n \"Authentication\" wsl/sshd-dojo.conf",
          "<code>PasswordAuthentication no</code> y <code>KbdInteractiveAuthentication no</code>. Si ya se copió a la laptop, <code>sshd.sh</code> otra vez y <code>sudo sshd -T | grep -i passwordauth</code>. Para otra computadora, su <code>.pub</code> va a <code>authorized_keys</code>; nunca una contraseña."),
    falla("idle", "wslconfig", "wslconfig",
          "La Mac entra, sale, y a los pocos segundos ya no encuentra a nadie («Connection refused»). <code>verificar.py wslconfig</code> dice que el <code>.wslconfig</code> de la receta trae <code>instanceIdleTimeout=15000</code> y se esperaba <code>-1</code>.",
          ["el sshd se cae", "WSL se apaga sola cuando nadie la usa", "el router cambió la IP de la laptop"],
          "grep -n \"^INSTANCE_IDLE_MS\" caso.env\npython3 pipeline/receta.py --muestra laboratorio-rtx2060 | sed -n '/^```ini/,/^```$/p'\npython3 pipeline/revisar.py --muestra se-apaga | grep \"sigue-prendida\"",
          "<code>INSTANCE_IDLE_MS=-1</code>, <code>python3 pipeline/receta.py</code>, el <code>receta/wslconfig</code> nuevo a <code>%UserProfile%\\.wslconfig</code> (con <code>preparar-windows.ps1</code>) y <code>wsl --shutdown</code>. 15000 es la omisión de WSL: 15 s sin terminales ni sesiones, y Ubuntu se apaga con su sshd adentro."),
    falla("entorno-viejo", "huella", "listo",
          f"<code>entorno.md</code> dice «lista», y <code>verificar.py listo</code> dice: {sint('entorno-viejo', 'listo')}",
          ["la captura nueva es de otra laptop", "llegó una captura nueva y nadie rehízo la auditoría", "revisar.py cambió"],
          "ls entrada/ entrada/anteriores/\nhead -1 entrada/entorno-crudo.txt\nshasum -a 256 entrada/entorno-crudo.txt\n# y la huella que guarda entorno.json",
          "Decidir cuál captura vale y rehacer la auditoría: <code>python3 pipeline/revisar.py</code>. La captura nueva dice que falta el Toolkit (alguien «limpió» Docker): en la laptop, <code>instalar.sh</code> otra vez y una captura nueva. Un informe sin huellas no dice de qué entrada salió."),
    falla("fuente-wsl", "throttling", "calor",
          f"<code>calor.py</code> se detiene, y <code>verificar.py calor</code> dice: {sint('fuente-wsl', 'calor')}",
          ["carga.sh no corrió nbody", "la tabla elegida no trae la utilización", "nvidia-smi falló a la mitad"],
          "grep -n \"^FUENTE_CALOR\" caso.env\nfor t in windows wsl; do echo \"$t: $(sed -n \"/^### $t\\$/,/^### /p\" entrada/calor-crudo.txt | sed -n 40p | cut -d, -f6)\"; done",
          "<code>FUENTE_CALOR=windows</code> y <code>python3 pipeline/calor.py</code>. Las dos tablas se miden al mismo tiempo, pero dentro de WSL nvidia-smi no da <code>utilization.gpu</code> (NVIDIA lo documenta): sin ella no se sabe si la GPU trabajaba. La de Windows ve todo."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "El driver de NVIDIA solo en Windows, de la rama 580 o más, y ninguno dentro de Ubuntu.",
    "Ubuntu 24.04 en WSL2 con Docker Engine y el NVIDIA Container Toolkit: nvidia-smi responde dentro de un contenedor.",
    "Tu Mac entrando por SSH al 2222 con una llave, un túnel al 8000, y la laptop que sigue ahí 2 minutos después.",
    "Una receta escrita desde la ficha (red, memoria, .wslconfig y pasos) y una auditoría que dice criterio por criterio qué falta.",
    "La primera lectura de calor: temperatura, reloj, GFLOP/s y si la GPU frena.",
]

e["repaso"] = {
    "memo": "<b>Un servidor en una laptop con Windows.</b> El driver de NVIDIA va solo en Windows (rama 580 o más para CUDA 13); dentro de WSL2 aparece solo. Ubuntu 24.04 con systemd, Docker Engine y el Container Toolkit: <code>--gpus all</code> y nvidia-smi responde adentro. "
            "La Mac entra con una llave al 2222 (el 22 es de Windows), por mirrored desde Windows 11 22H2, o por un reenvío con NAT en Windows 10. "
            f"WSL se apaga 15 s después de que nadie la usa: <code>instanceIdleTimeout=-1</code> en <code>[general]</code>, y la laptop sin suspenderse en AC. La carga: {T_REPOSO} → {T_MAX} °C y {CAIDA} % de caída en la muestra del laboratorio.",
    "trampa": "Lo que parece cierto y no lo es: instalar el driver de NVIDIA dentro de Ubuntu, Docker Desktop y Docker Engine a la vez, el puerto 22, un sshd corriendo que «mantiene viva» la distro, vmIdleTimeout en vez de instanceIdleTimeout, un .sh guardado en el Bloc de notas, y la utilización de la GPU leída dentro de WSL.",
    "entrevista": [
        {"q": "¿Dónde va el driver de NVIDIA cuando usas la GPU desde WSL2?", "a": "Solo en Windows. WSL2 expone el driver de Windows dentro de Linux (libcuda en /usr/lib/wsl/lib y nvidia-smi). Si instalas un driver de Linux dentro, lo tapa y nvidia-smi deja de responder."},
        {"q": "Tu contenedor dice «could not select device driver with capabilities: [[gpu]]». ¿Qué falta?", "a": "El NVIDIA Container Toolkit, o configurarlo: nvidia-ctk runtime configure --runtime=docker y reiniciar Docker. Docker no sabe darle la GPU al contenedor sin ese runtime."},
        {"q": "Entras por SSH a WSL, sales, y al rato ya no puedes entrar. ¿Por qué?", "a": "WSL apaga la distro cuando nadie la usa: 15 s por omisión, y un sshd corriendo no cuenta como uso. instanceIdleTimeout=-1 en [general] del .wslconfig, wsl --shutdown para que lo lea, y que la laptop no se duerma."},
        {"q": "¿Mirrored o NAT? ¿Qué cambia para entrar desde otra máquina?", "a": "Con mirrored (Windows 11 22H2+), WSL usa la IP de Windows: entras directo, con una regla en el firewall de Hyper-V. Con NAT, WSL tiene una IP interna que cambia en cada arranque: Windows reenvía un puerto (netsh portproxy) y hay que rehacerlo cada vez."},
        {"q": "¿Cómo sabes si una laptop aguanta carga sostenida?", "a": "La cargas 5 minutos o más con algo repetible (nbody) y comparas el primer minuto contra el último: temperatura, reloj y rendimiento, y los motivos de freno de nvidia-smi. Un power cap es normal; un freno térmico o una caída grande dicen que la ventilación no alcanza."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/gpu-casa-entorno/CLAUDE.md",
    "guiado": "content/estaciones/gpu-casa-entorno/prompts/guiado.md",
    "solo": "content/estaciones/gpu-casa-entorno/prompts/solo.md",
    "romper_ayuda": "content/estaciones/gpu-casa-entorno/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/gpu-casa-entorno/prompts/romper-solo.md",
}

(APP / "content/estaciones/gpu-casa-entorno.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
