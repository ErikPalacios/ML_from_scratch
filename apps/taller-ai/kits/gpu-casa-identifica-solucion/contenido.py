"""Arma content/estaciones/gpu-casa-identifica.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/a1 && bash probar-fallas.sh /ruta/a1   # deja /ruta/a1.log y /ruta/a1-fallas.log
    python3 contenido.py /ruta/a1                               # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num(). Lo que
solo pasa en la laptop (PowerShell, leer-equipo.ps1) va con «donde: propia» y sin salida: queda pendiente hasta que el
dueño corra la hoja de la fase A1 (docs/plan-dojo-gpu-casa-y-borde.md). Lo que sale de la muestra se dice muestra.
"""
import ast
import getpass
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "gpu-casa-identifica"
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
    return f"python - <<'EOF'\n{m.group(2)}\nEOF"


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
    """Un comando de PowerShell en la laptop: su salida sale de corridas/laptop.log o queda pendiente."""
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


V = "python verificar.py"
CAT = json.loads((KIT / "mundo/catalogo.json").read_text())
CASO = {k: v for k, v in (l.split("=", 1) for l in (KIT / "caso.env").read_text().splitlines() if l and not l.startswith("#"))}
ADAPTER = L("pc adapterram")
ADAPTER_MIB = num(r"= ([\d,]+) MiB =", ADAPTER)
DRIVER = L("pc driver")
DRV_VIEJO = num(r"27\.21\.14\.5671\s+→ últimos 5 dígitos \d+ → NVIDIA (\S+)", DRIVER)
KV = L("pc kv")
KV_TOK = num(r"= ([\d,]+) bytes\n", KV)
KV_CONV = num(r"tokens: ([\d.]+) GiB", KV)
PRES = num(r"= ([\d.]+) GiB\n", KV)
PESOS = L("pc pesos")
P_BF16 = num(r"\| Qwen/Qwen3-4B \| [^|]+\| ([\d.]+) \|", PESOS)
P_AWQ = num(r"\| Qwen/Qwen3-4B-AWQ \| [^|]+\| ([\d.]+) \|", PESOS)
P_GGUF = num(r"\| Qwen/Qwen3-4B-GGUF:Q4_K_M \| [^|]+\| ([\d.]+) \|", PESOS)
C_AWQ = num(r"\| Qwen/Qwen3-4B-AWQ \| [^|]+\| [\d.]+ \| (\d+) \|", PESOS)
C_06 = num(r"\| Qwen/Qwen3-0.6B \| [^|]+\| [\d.]+ \| (\d+) \|", PESOS)
FICHA = L("p4 ficha")
RAM = num(r"RAM ([\d.]+) GiB", FICHA)
CARGADOR_W = num(r"= ([\d.]+) W", FICHA)
HUELLA = num(r"huella de la entrada (\w+)…", FICHA)
PRED = L("p6 prediccion")
MEJOR = num(r"\*\*El más grande que cabe:\*\* (\S+)", PRED)
CTX40 = num(r"≈ ([\d.]+) GiB de KV", F("contexto-del-modelo romper"))
SHA_UTF16 = num(r"(\w{64})\s+entrada/equipo-crudo.txt", F("utf16 arreglo"))
UTIL_UNO = num(r"\| Qwen/Qwen3-4B-AWQ \| [^|]+\| [\d.]+ \| (\d+) \|", F("util-uno confirma"))
DESCARGAS = sum(d[1] for d in CAT["descargas"])
assert str(DESCARGAS) == CASO["DISCO_GB"], (DESCARGAS, CASO["DISCO_GB"])
assert SHA_UTF16.startswith(HUELLA), "después de iconv la huella tiene que ser la de antes"


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "identifica", "patron": "hibrido", "rama": "gpu-casa", "etapa": "orquestacion", "num": 1,
    "titulo": "¿Qué GPU tengo y cuánto me cabe?", "nav": "Qué GPU tengo",
    "pregunta": "Antes de instalar nada en la laptop del laboratorio: ¿qué GPU tiene de verdad, cuánta memoria, con qué driver y qué Windows, "
                "y con eso, qué LLM le cabe para atender a 2 estudiantes a la vez y qué hay que arreglar antes de la estación 2?",
    "version": "2026-12-12",
}

e["mapa"] = {
    "resumen": "El laboratorio tiene una laptop gamer de 2020 con una RTX 2060 de 6 GB, y sobre ella va a vivir todo lo de esta rama: el LLM de la clase y los entrenamientos de noche. "
               "Antes de instalar nada, hay que saber <b>qué es exactamente esa laptop</b>: cuánta memoria tiene su GPU (la <b>VRAM</b>), de qué generación es (su <b>compute capability</b>), qué driver trae, qué Windows, cuánta RAM y disco, y qué cargador la alimenta (no tiene batería). "
               "En esta estación escribes un script de PowerShell que <b>solo lee</b> (no instala ni cambia nada) y deja todo en un archivo de texto, y en tu Mac dos programas: <code>ficha.py</code> convierte ese texto en <code>equipo.json</code>, una ficha validada con un <b>JSON Schema</b>, y <code>predecir.py</code> dice con cuentas qué modelos caben y qué falta antes de la estación 2. "
               "Cada término se explica abajo, en el paso donde se usa. <b>Dónde corre:</b> el script, en la laptop (PowerShell); todo lo demás, en tu Mac. Mientras no corras el script en tu laptop, el kit trae una <b>muestra</b> del laboratorio con la forma exacta de una captura real.",
    "entra": [
        "la laptop del laboratorio: Windows, el driver de NVIDIA (con su nvidia-smi) y nada más instalado",
        "la etiqueta del cargador: los voltios y amperes de su línea OUTPUT",
        f"el caso: 2 conversaciones de 4,096 tokens a la vez, y las estaciones 2 a 8 por delante (≈ {DESCARGAS} GB en disco)",
    ],
    "sale": [
        "<code>windows/leer-equipo.ps1</code> corrido en la laptop: <code>equipo-crudo.txt</code> en UTF-8",
        "<code>equipo.schema.json</code>: el contrato de la ficha, que leen las 7 estaciones que siguen",
        "<code>pipeline/ficha.py</code> → <code>equipo.json</code>, validado y con la huella (sha256) de la captura de la que salió",
        "<code>pipeline/predecir.py</code> → <code>prediccion.json</code> y <code>prediccion.md</code>: la fila de la tabla de la rama, la escalera de LLMs y lo que falta antes de la estación 2",
    ],
    "escala": [
        {"que": "La laptop", "ref": "una laptop gamer de 2020 con RTX 2060 de 6 GB, 16 GB de RAM, sin batería y con un cargador de 200 W (supuestos del caso hasta la primera captura)",
         "taller": "la tuya: la lee leer-equipo.ps1. Hasta que lo corras, la MUESTRA del laboratorio que trae el kit"},
        {"que": "Quién la lee", "ref": "el profesor, en PowerShell 5.1 (el que trae Windows), sin instalar nada",
         "taller": "tú, igual: el script solo lee nvidia-smi, CIM/WMI, el registro y Windows Update"},
        {"que": "Dónde se piensa", "ref": "otra computadora: la laptop queda limpia para la estación 2",
         "taller": "tu Mac: ficha.py y predecir.py con Python y jsonschema"},
        {"que": "La predicción", "ref": f"Qwen3 4B en 4 bits (AWQ o GGUF) con 2 conversaciones de 4,096 tokens; antes de la estación 2, el driver a la rama 580 o más nueva",
         "taller": f"la de tu ficha. Con la muestra: {MEJOR}, {C_AWQ} conversaciones; el driver y las actualizaciones, pendientes"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de escribir nada, las cuentas de servilleta de conocer un equipo: por qué la VRAM no se le pregunta a Windows, cómo se traduce el número de driver, cuánta potencia da el cargador, "
             "cuánto deja la VRAM para el modelo, cuánto pesa Qwen3 4B en cada formato, cuánto KV cache pide una conversación, y si alcanzan el disco, la RAM de WSL2 y el Windows. "
             "Cada una en el laboratorio (con los supuestos del caso) y en tu equipo (con la muestra del kit hasta que corras tu captura).",
    "cuentas": [
        {"id": "adapterram", "pregunta": "¿Por qué no basta lo que Windows dice de la tarjeta?",
         "formula": "AdapterRAM es un entero sin signo de 32 bits: su tope es 2³² − 1 bytes ≈ 4 GiB, tenga la tarjeta lo que tenga",
         "ref": {"cuenta": "una RTX 2060 de 6 GB (6,144 MiB) contra el tope de 4 GiB", "valor": "Windows dice ≈ 4 GB: un tercio menos de lo que hay"},
         "taller": {"cuenta": "AdapterRAM de la muestra: 4,293,918,720 bytes", "valor": f"{ADAPTER_MIB} MiB; nvidia-smi dice 6,144 MiB"},
         "decide": "La VRAM se lee siempre de nvidia-smi (<code>memory.total</code>). AdapterRAM solo sirve para ver que la tarjeta existe; con una tarjeta de 6 GB, creerle haría que la escalera saliera en ceros.",
         "conceptos": ["vram"],
         "comprueba": cmd(PY("pc adapterram"), ADAPTER, "En tu Mac, con el número de la muestra.")},
        {"id": "driver", "pregunta": "Windows dice que el driver es 27.21.14.5671. ¿Cuál es?",
         "formula": "los últimos 5 dígitos de DriverVersion, con un punto antes de los 2 últimos: 27.21.1<b>4.5671</b> → 456.71 (una regla de uso común, sin documento de NVIDIA; nvidia-smi da el número directo)",
         "ref": {"cuenta": "el driver de fábrica de una laptop de 2020, contra la rama 580 que pide la imagen de vLLM", "valor": "un driver 45x o 46x: hay que actualizarlo en la estación 2"},
         "taller": {"cuenta": "27.21.14.5671 y 32.0.15.8157 de las muestras", "valor": f"{DRV_VIEJO} (CUDA hasta 11.1) y 581.57 (CUDA 13.0)"},
         "decide": "El número de NVIDIA se lee de <code>nvidia-smi</code> (<code>driver_version</code>); el de Windows queda en la ficha solo para reconocerlo en el Administrador de dispositivos.",
         "conceptos": ["driver"],
         "comprueba": cmd(PY("pc driver"), DRIVER, "En tu Mac, con los dos números de las muestras.")},
        {"id": "cargador", "pregunta": "Sin batería, ¿cuánta potencia tiene la laptop para todo?",
         "formula": "watts = voltios × amperes (la línea OUTPUT de la etiqueta del cargador)",
         "ref": {"cuenta": "HP OMEN 15 con RTX 2060: cargador de 200 W según HP; 19.5 V × 10.3 A según su guía de servicio", "valor": "≈ 200.9 W para la GPU, el procesador (45 W de diseño en el i7-9750H de esas OMEN) y la pantalla"},
         "taller": {"cuenta": "19.5 V × 10.3 A, los de la muestra", "valor": f"{CARGADOR_W} W. Los de tu cargador: pendientes (paso 7)"},
         "decide": "Sin batería, el cargador es la única fuente: si la GPU y el procesador piden más de lo que da, la laptop baja la velocidad o se apaga. La estación 7 lo compara con lo que la laptop pide bajo carga.",
         "conceptos": ["tgp"], "confirma": "Paso 7: leer-equipo.ps1 -Voltios -Amperes, con la etiqueta de tu cargador."},
        {"id": "presupuesto", "pregunta": "De los 6 GB, ¿cuánto queda para el modelo y sus conversaciones?",
         "formula": "presupuesto = VRAM (MiB) ÷ 1024 × UTIL − lo que pide el programa (PROGRAMA_GIB)",
         "ref": {"cuenta": "6,144 ÷ 1024 × 0.90 − 1.5 GiB (el 1.5 es un supuesto: CUDA y PyTorch ya cargados)", "valor": "≈ 3.9 GiB; el 10 % que no se da es para el escritorio de Windows"},
         "taller": {"cuenta": "la misma cuenta con la VRAM de tu ficha", "valor": f"con la muestra: {PRES} GiB. La estación 3 mide cuánto ocupan de verdad Windows y el programa"},
         "decide": "Todo lo que sigue sale de esos ≈ 3.9 GiB, no de los 6 GB de la caja. Si la estación 3 mide otra cosa, se cambia <code>caso.env</code> y la predicción se vuelve a hacer.",
         "conceptos": ["gpu-memory-utilization"],
         "comprueba": cmd(PY("pc kv"), KV, "En tu Mac, con caso.env y el catálogo de modelos.")},
        {"id": "pesos-4b", "pregunta": "¿Cuánto pesa Qwen3 4B en cada formato?",
         "formula": "pesos (GiB) = bytes de los archivos ÷ 2³⁰; en 16 bits ≈ 2 bytes por parámetro, en 4 bits ≈ medio byte más las escalas",
         "ref": {"cuenta": "≈ 4 mil millones de parámetros × 2 bytes contra × ≈ 0.5", "valor": "≈ 7.5 GiB en BF16: no cabe ni sin conversaciones; ≈ 2.5 GiB en 4 bits"},
         "taller": {"cuenta": "los bytes reales de Hugging Face (catálogo del kit)", "valor": f"BF16 {P_BF16} GiB · AWQ {P_AWQ} GiB · GGUF Q4_K_M {P_GGUF} GiB"},
         "decide": "En 6 GB, un 4B solo entra cuantizado. El 1.7B en 16 bits pesa más que el 4B en 4 bits: más parámetros no siempre es más memoria.",
         "conceptos": ["cuantizacion"],
         "comprueba": cmd("python pipeline/predecir.py --muestra laboratorio-rtx2060 | grep \"^| \"", PESOS, "La escalera completa con la muestra del laboratorio.")},
        {"id": "kv-conversacion", "pregunta": "¿Cuánta memoria pide una conversación de 4,096 tokens?",
         "formula": "KV por token = 2 (K y V) × capas × cabezas KV × dimensión de cabeza × 2 bytes; por conversación, × CONTEXTO",
         "ref": {"cuenta": "Qwen3 4B: 2 × 36 × 8 × 128 × 2 = 147,456 bytes × 4,096 tokens", "valor": "0.5625 GiB por conversación: con 3.9 − 2.48 GiB, caben 2"},
         "taller": {"cuenta": "la misma, hecha por tu kv_por_token()", "valor": f"{KV_TOK} bytes por token, {KV_CONV} GiB por conversación; con CONTEXTO = 40,960 (el máximo del modelo), ≈ {CTX40} GiB: ni una"},
         "decide": "El contexto se escribe (4,096), no se deja en el máximo del modelo: es la cuenta que decide cuántos estudiantes atiende la laptop a la vez.",
         "conceptos": ["kv-cache"], "confirma": "Paso 6: tu escalera, y la falla «contexto-del-modelo»."},
        {"id": "disco", "pregunta": "¿Alcanza el disco para las estaciones 2 a 8?",
         "formula": "suma de lo que ocupa cada estación: Ubuntu + Docker + Toolkit, la imagen de PyTorch, las imágenes de los motores (vLLM y llama.cpp), los modelos, las copias que guarda cada kit y LiteLLM con Postgres. Las imágenes de Docker bajan comprimidas (compressed) y en disco ocupan más",
         "ref": {"cuenta": "5 + 9 + 16 + 13 + 13 + 2 + 2 GB: Ubuntu y Docker (supuesto), PyTorch (≈ 3.3 GB comprimida, ≈ 9 en disco), vLLM ≈ 10 + llama.cpp ≈ 6 (comprimidas), los 4 modelos de la estación 5 (13.06), las copias del AWQ y del GGUF en las estaciones 6 a 8 (12.84), LiteLLM y Postgres (≈ 1.5) y un margen (supuesto)", "valor": f"≈ {DESCARGAS} GB libres en C: antes de la estación 2 (un supuesto: la estación 2 lo mide)"},
         "taller": {"cuenta": "lo libre en C: de tu ficha", "valor": "con las muestras: 183.5 GB alcanza; la ENVY con 31.4 GB, no. Lo tuyo: pendiente (paso 7)"},
         "decide": "Si no alcanza, se libera espacio antes de empezar: un disco lleno a la mitad de una descarga de 10 GB deja WSL o Docker en un estado raro.",
         "conceptos": ["wsl2"], "confirma": "Paso 5: el aviso «disco»."},
        {"id": "ram-wsl", "pregunta": "¿Cuánta RAM le toca a Linux dentro de Windows?",
         "formula": "WSL2 toma por omisión la mitad de la RAM de Windows (documentación de Microsoft)",
         "ref": {"cuenta": "16 GB ≈ 15.9 GiB que reporta Windows ÷ 2", "valor": "≈ 8 GiB para Docker, vLLM y PyTorch del lado de Linux"},
         "taller": {"cuenta": "la RAM de tu ficha ÷ 2", "valor": f"con la muestra: {RAM} GiB → ≈ {float(RAM) / 2:.1f} GiB. Una de 8 GB deja ≈ 4 GiB: el aviso «ram»"},
         "decide": "Con 8 GB en Windows, la estación 2 tendrá que subir el límite de WSL2 en <code>.wslconfig</code>, y Windows se queda con poco.",
         "conceptos": ["wsl2"], "confirma": "Paso 5: el aviso «ram»."},
        {"id": "build-mirrored", "pregunta": "¿Puede la Mac hablarle directo a Linux dentro de la laptop?",
         "formula": "modo mirrored de WSL2 = Windows 11 22H2 o más nuevo = build ≥ 22621",
         "ref": {"cuenta": "una laptop de 2020 actualizada a Windows 11 23H2 (build 22631)", "valor": "sí: WSL2 usa las mismas direcciones de red que Windows"},
         "taller": {"cuenta": "el build de tu ficha", "valor": "con las muestras: 22631 sí; la ENVY con Windows 10 22H2 (19045), no, aunque diga «22H2»"},
         "decide": "La versión «22H2» sola no dice qué Windows es; el build sí. Sin mirrored, la estación 2 usa un reenvío de puerto en Windows.",
         "conceptos": ["mirrored"], "confirma": "Paso 5: el aviso «mirrored»."},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("vram", "VRAM (la memoria de la GPU)", "video memory, VRAM",
      "La memoria que la GPU tiene para ella sola. Los pesos del modelo, sus conversaciones y los datos de entrenamiento tienen que caber ahí; la RAM de la computadora es otra.",
      "Como la mesa de trabajo de un carpintero: el almacén (la RAM) puede ser enorme, pero solo trabaja con lo que cabe en la mesa.",
      "Es el límite de toda la rama: qué modelo cabe, con qué batch se entrena y a cuántas personas se atiende a la vez.",
      "Leerla de Windows: AdapterRAM no pasa de ≈ 4 GB. La de verdad, de nvidia-smi."),
    c("compute-capability", "Compute capability", "CUDA compute capability",
      "La generación de una GPU NVIDIA en un número: 7.5 es Turing (RTX 20 y GTX 16), 8.6 Ampere de consumo, 8.9 Ada (RTX 40). Dice qué tipos de dato y qué instrucciones tiene.",
      "Como la versión de un sistema operativo: un programa nuevo puede pedir una mínima.",
      "vLLM pide 7.5 o más; BF16 y FlashAttention piden 8.0. Una RTX 2060 (7.5) sirve con FP16 y otro backend de atención.",
      "Esperar que nvidia-smi la diga siempre: un driver viejo no conoce el campo compute_cap. Entonces se deduce del chip, con la tabla de la rama."),
    c("tgp", "Potencia de la GPU (TGP) y el cargador", "Total Graphics Power, power limit",
      "Los watts que el fabricante deja gastar a la GPU de una laptop. La misma RTX 2060 va de 65 W (Max-Q) a 80–90 W o más: más watts, más velocidad y más calor.",
      "Como el mismo motor en dos coches con distinto tanque de gasolina: el que puede gastar más, corre más.",
      "Dos laptops con «RTX 2060» rinden distinto, y sin batería todo sale del cargador: la estación 7 mide cuánto aguanta.",
      "Creer que «[Not Supported]» es un error: en muchas laptops nvidia-smi no reporta el límite. Se anota como desconocido, no se inventa."),
    c("driver", "Driver de NVIDIA y su CUDA", "NVIDIA driver, CUDA version",
      "El programa de Windows que deja usar la GPU. Su número (456.71, 581.57) dice qué tan nuevo es; el «CUDA Version» de nvidia-smi es el CUDA más nuevo que ese driver soporta.",
      "Como el traductor entre los programas y la tarjeta: uno viejo no conoce las palabras nuevas.",
      "La imagen de vLLM trae CUDA 13 y pide la rama 580 o más nueva: un driver de 2020 no la corre. Se actualiza en la estación 2, solo en Windows.",
      "Confundir el «CUDA Version» de nvidia-smi con el CUDA instalado: es el máximo que soporta el driver, no algo que esté instalado."),
    c("graficas-hibridas", "Dos gráficas en una laptop", "hybrid graphics (NVIDIA Optimus)",
      "Muchas laptops traen dos GPUs: la del procesador (Intel o AMD), para el escritorio, y la NVIDIA, para el trabajo pesado. Windows las lista a las dos.",
      "Como una casa con dos calentadores: uno chico para diario y uno grande que se prende cuando hace falta.",
      "La ficha guarda la NVIDIA como «la GPU» y las demás aparte: la que corre los modelos es la NVIDIA.",
      "Tomar la primera tarjeta que lista Windows: puede ser la Intel UHD, sin CUDA."),
    c("codificacion", "Codificación de texto (UTF-8, UTF-16, BOM)", "text encoding, byte order mark",
      "Cómo se guardan las letras en bytes. UTF-8 usa 1 byte para cada letra de ASCII; UTF-16 usa 2. El BOM son bytes al inicio (FF FE, EF BB BF) que avisan cuál es.",
      "Como escribir el mismo recado en dos alfabetos: el texto es igual, pero quien no sabe cuál es lee basura.",
      "El «>» de Windows PowerShell 5.1 guarda en UTF-16: Python, en la Mac, no lo lee como UTF-8. El script escribe UTF-8 a propósito.",
      "Guardar el .ps1 con acentos y sin BOM: PowerShell 5.1 lo lee en otra codificación y rompe las letras. Por eso el script va en ASCII."),
    c("execution-policy", "Política de ejecución de PowerShell", "PowerShell execution policy",
      "La regla de Windows que decide si se pueden correr scripts .ps1. En Windows 10 y 11 (las versiones de escritorio y laptop; Windows Server no) viene en Restricted: ningún script corre si no se pide.",
      "Como una puerta con llave: «-ExecutionPolicy Bypass» la abre solo para esta visita, sin cambiar la cerradura.",
      "Con «powershell -ExecutionPolicy Bypass -File …» el script corre una vez, sin cambiar nada de la laptop: la regla de no tocarla.",
      "Correr «Set-ExecutionPolicy Unrestricted» para que funcione: eso sí cambia la máquina, para siempre y para cualquier script."),
    c("json-schema", "JSON Schema", "JSON Schema (Draft 2020-12)",
      "Un archivo JSON que describe cómo tiene que ser otro: qué campos, de qué tipo, con qué límites. Un validador dice si un JSON lo cumple y por qué no.",
      "Como el formulario de una oficina: si falta un dato o está en el renglón equivocado, ahí mismo lo regresan.",
      "La ficha la leen las 7 estaciones que siguen: con el esquema, «6144 MiB» como texto o una ficha sin driver se rechazan aquí y no truenan lejos.",
      "Aflojar el esquema para que pase una ficha mala: el error no desaparece, se muda a quien la lea."),
    c("huella", "Huella (sha256)", "SHA-256 hash, fingerprint",
      "Un número de 64 caracteres que sale de los bytes de un archivo: si cambia un solo byte, cambia toda la huella. Guardarla dice de qué archivo salió un resultado.",
      "Como el número de serie de un billete: dos billetes iguales a la vista se distinguen por él.",
      "equipo.json guarda la huella de la captura y prediccion.json la de equipo.json: si alguien cambia la captura y no rehace la ficha, se nota.",
      "Comparar por fecha o por nombre de archivo: una captura nueva puede llamarse igual que la vieja."),
    c("tensor-cores", "Tensor Cores", "Tensor Cores",
      "Partes de la GPU hechas para multiplicar matrices en precisión baja (FP16) muy rápido. Las RTX 20 los tienen; las GTX 16, también Turing, no.",
      "Como una calculadora especial para el trabajo que más se repite en una red neuronal.",
      "En la estación 4, FP16 mixto en una RTX 2060 ahorra memoria y gana velocidad; en una GTX 1660 Ti ahorra memoria pero no gana tanto.",
      "Creer que «Turing» basta: la fila de la tabla dice si tu tarjeta los tiene."),
    c("build-windows", "Versión y build de Windows", "Windows version, OS build",
      "El build es el número exacto de Windows (19045, 22631, 26100). La versión («22H2») dice el año y la mitad del año en que salió (22H2 = 2022, segunda mitad), y se repite entre Windows 10 y 11.",
      "Como el modelo de un coche: «2022» no dice si es el sedán o la camioneta; el número de serie sí.",
      "Lo que pide WSL2 (mirrored, por ejemplo) se decide por build. Windows 11 empieza en el 22000.",
      "Leer ProductName del registro: en Windows 11 sigue diciendo «Windows 10». El build no miente."),
    c("wsl2", "WSL2", "Windows Subsystem for Linux 2",
      "Un Linux de verdad que corre dentro de Windows, con acceso a la GPU NVIDIA por el driver de Windows. Ahí corren Docker, vLLM y PyTorch desde la estación 2.",
      "Como un departamento dentro de una casa: tiene su propia puerta (su red), pero usa la luz (la GPU) de la casa.",
      "Sin rentar nada, la laptop con Windows sirve como servidor de Linux. Por omisión le toca la mitad de la RAM.",
      "Instalar un driver de NVIDIA para Linux dentro de WSL: el driver va en Windows; dentro, solo se usa."),
    c("mirrored", "Modo mirrored de WSL2", "WSL mirrored networking mode",
      "Una forma de red de WSL2 en la que Linux usa las mismas direcciones que Windows: la Mac le habla a la laptop y llega directo a Linux. Desde Windows 11 22H2.",
      "Como que el departamento comparta el timbre de la casa: quien toca la puerta de la casa, llega.",
      "Con mirrored, la estación 2 entra por SSH desde la Mac sin reenvíos de puerto; sin él, hay que configurar uno en Windows.",
      "Ver «22H2» en winver y dar por hecho que hay mirrored: Windows 10 también tuvo una 22H2, y no lo tiene."),
    c("kv-cache", "KV cache", "key-value cache",
      "Lo que el modelo guarda de cada token ya leído (sus claves y valores) para no recalcularlo. Crece con cada token de cada conversación, y vive en la VRAM.",
      "Como las notas al margen de un libro: ahorran releer, pero cada página leída agrega notas.",
      "Después de los pesos, es lo que decide cuántas conversaciones caben a la vez: 0.56 GiB por conversación de 4,096 tokens con Qwen3 4B.",
      "Dejar el contexto en el máximo del modelo (40,960): una sola conversación pide más que toda la VRAM que queda."),
    c("gpu-memory-utilization", "La parte de la VRAM para el modelo", "--gpu-memory-utilization",
      "La fracción de la VRAM que un motor como vLLM se aparta para los pesos y el KV cache. El resto queda para los demás programas.",
      "Como apartar mesas en un restaurante: si apartas todas, no queda lugar para los de siempre.",
      "En la laptop la GPU también pinta el escritorio de Windows: la predicción usa 0.90, y la estación 3 mide cuánto ocupa Windows.",
      "Ponerla en 1.0 para «sacarle todo»: la predicción promete conversaciones que no caben y el motor no arranca."),
    c("cuantizacion", "Cuantización (AWQ, GGUF)", "quantization",
      "Guardar los pesos con menos bits: de 16 a ≈ 4 por número. El modelo pesa ≈ 4 veces menos y pierde un poco de calidad. AWQ es para vLLM; GGUF, para llama.cpp.",
      "Como guardar una foto en JPG en vez de en RAW: pesa mucho menos y casi no se nota.",
      "Es lo que hace que un modelo de 4 mil millones de parámetros quepa en 6 GB.",
      "Creer que el modelo con menos parámetros siempre cabe mejor: el 1.7B en 16 bits pesa más que el 4B en 4 bits."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene dos mitades. <b>Para la laptop</b>, un solo archivo: <code>windows/leer-equipo.ps1</code>, que solo lee y escribe <code>equipo-crudo.txt</code> (≈ 1 a 5 min, según cuánto tarde Windows Update en contestar). "
               "<b>Para tu Mac</b>, lo demás: el catálogo de la rama (las tarjetas de laptop que caben en la tabla, los modelos de la escalera con sus bytes reales de Hugging Face, la tabla de drivers y de builds), "
               "7 <b>muestras</b> de capturas con la forma exacta de una real (no son de ninguna laptop: el kit las escribió para practicar) y, en <code>entrada/</code>, la del laboratorio, para que todo el Guiado corra antes de que toques tu laptop. "
               "No hay contenedores ni servidores: solo Python y un validador de JSON Schema.",
    "trae": [
        {"que": "windows/leer-equipo.ps1", "detalle": "El script de la laptop, en ASCII para PowerShell 5.1. Lee nvidia-smi (consulta y tabla), CIM/WMI (Windows, equipo, procesador, disco, gráficas, batería), el registro y Windows Update. Escribe UTF-8 sin BOM. <code>-Voltios</code>, <code>-Amperes</code>, <code>-SinActualizaciones</code> y <code>-Salida</code>."},
        {"que": "mundo/catalogo.json", "detalle": "La tabla de la rama (RTX 2060, 2070, 2080, GTX 1660 Ti, GTX 1650 y RTX 2050 de laptop, con su chip, cc, Tensor Cores y potencia), lo que Turing no tiene, los 6 modelos de la escalera, el CUDA de cada driver, los builds de Windows y lo que ocupan en disco las estaciones 2 a 8. Cada dato con su fuente."},
        {"que": "mundo/muestras/ y entrada/equipo-crudo.txt", "detalle": "7 capturas de muestra: el laboratorio con su driver de fábrica y ya al día, una ENVY con Windows 10, una Pavilion con GTX 1660 Ti, una Victus con GTX 1650, una con RTX 2050 y una sin driver. En <code>entrada/</code>, la del laboratorio, hasta que pongas la tuya."},
        {"que": "caso.env", "detalle": "Los números del caso: 2 conversaciones a la vez, 4,096 tokens, UTIL 0.90, 1.5 GiB de programa, el driver mínimo (580), el build de mirrored (22621), 60 GB de disco (un supuesto) y 6 GiB de RAM para WSL2. Cada uno con su porqué."},
        {"que": "verificar.py y romper.py", "detalle": "Los 8 checks (de <code>mundo</code> a <code>prediccion</code>) y las 6 fallas: la captura en UTF-16, una ficha vieja, UTIL en 1.0, el contexto del modelo, la «22H2» de Windows 10 y un esquema aflojado."},
    ],
    "tu_pipeline": [
        {"archivo": "windows/leer-equipo.ps1", "hace": "Pasos 1, 2 y 7: ya viene escrito; lo lees, entiendes cada fuente y lo corres en tu laptop."},
        {"archivo": "equipo.schema.json", "hace": "Paso 3: el contrato de la ficha (tipos, límites, campos obligatorios, nada de más)."},
        {"archivo": "pipeline/ficha.py", "hace": "Paso 4: la captura → equipo.json, validado, con la huella de la captura."},
        {"archivo": "pipeline/predecir.py", "hace": "Pasos 5 y 6: la fila de la tabla, los avisos, la escalera de LLMs y prediccion.md."},
    ],
    "requisitos": [
        "Una Mac con Python 3.10 o más nuevo (se probó con 3.14.3) e internet para instalar jsonschema",
        "Para el paso 7: tu laptop o PC con Windows 10 u 11 y una GPU NVIDIA con su driver (cualquier versión), PowerShell (ya viene) y la etiqueta del cargador a la vista. Nada se instala en ella",
        "Una forma de pasar un archivo de texto de la laptop a la Mac: una memoria USB, o mandártelo por correo",
    ],
    "sustituciones": [
        {"nube": "La laptop del laboratorio, leída por el profesor", "local": "La MUESTRA del laboratorio en entrada/, hasta que corras leer-equipo.ps1 en la tuya", "diferencia": "La muestra tiene la forma exacta de una captura real, pero sus números no son de ninguna laptop: la ficha y la predicción lo dicen («MUESTRA del kit») hasta que pongas la tuya."},
        {"nube": "Una GPU de la tabla de la rama", "local": "La que tengas", "diferencia": "Si tu tarjeta no está en la tabla, la predicción usa su compute capability y su VRAM, y lo dice: «fuera de la tabla de la rama»."},
    ],
    "arranque": "unzip gpu-casa-identifica.zip && cd gpu-casa-identifica\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython verificar.py mundo entrada",
    "python": "python",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python con jsonschema, el catálogo íntegro, las 7 muestras y la captura del laboratorio en entrada/.",
    conceptos=["vram"],
    explica="Todo lo que se piensa en esta estación corre en tu Mac; la laptop solo se lee (paso 7). El entorno lleva un solo paquete, <b>jsonschema</b>, el validador de JSON Schema. "
            "<code>verificar.py mundo entrada</code> revisa que el catálogo no cambió (por su huella), que están las muestras, que el script de la laptop está en ASCII y que <code>entrada/equipo-crudo.txt</code> se deja leer. "
            "Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython --version && pip show jsonschema | grep -E \"^(Name|Version)\"", L("p0 venv")),
        cmd("find . -path ./.venv -prune -o -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>equipo.schema.json</code> y <code>pipeline/</code>."),
        cmd(f"{V} mundo entrada", L("p0 verificar")),
        cmd(f"{V} esquema ficha fila escalera avisos prediccion", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada."),
    ],
    verifica="<code>verificar.py mundo entrada</code> en verde: Python 3.10 o más, jsonschema 4.18 o más, el catálogo íntegro, las 7 muestras, el script en ASCII y la captura en UTF-8.",
    ojo="Si <code>pip</code> no encuentra jsonschema, el venv no está activo: <code>source .venv/bin/activate</code> (la línea del prompt empieza con <code>(.venv)</code>).",
))

G.append(dict(n=1, id="leer", titulo="Leer la laptop: qué dice cada fuente",
    objetivo="Saber de dónde sale cada dato de la ficha y cuál fuente manda: nvidia-smi para la GPU, el build para Windows, la etiqueta para el cargador.",
    conceptos=["vram", "compute-capability", "tgp", "driver", "graficas-hibridas"],
    explica="Una laptop dice lo mismo de varias formas, y no todas son ciertas. La <b>VRAM</b> la dice bien <code>nvidia-smi</code> (viene con el driver de NVIDIA, no se instala nada); Windows la guarda en un campo de 32 bits que no pasa de 4 GB. "
            "La <b>compute capability</b> también sale de nvidia-smi (<code>compute_cap</code>), pero un driver viejo no conoce ese campo: entonces se deduce del chip con la tabla de la rama. "
            "El <b>driver</b> se lee en el número de NVIDIA (456.71), no en el de Windows (27.21.14.5671), y la tabla de nvidia-smi dice el CUDA más nuevo que soporta. "
            "La potencia (<code>power.limit</code>) muchas laptops no la reportan: queda como desconocida. Y Windows lista <b>dos gráficas</b>: la Intel del escritorio y la NVIDIA. "
            "En la laptop, cada fuente es un comando de PowerShell; aquí los ves uno por uno, y en la Mac, lo que dejaron en la muestra del laboratorio.",
    codigo=[],
    comandos=[
        laptop("w1 consulta", "nvidia-smi --query-gpu=name,memory.total,compute_cap,driver_version,power.limit,power.max_limit --format=csv",
               "En PowerShell de la laptop (Inicio → escribe «PowerShell» → Enter, sin «Ejecutar como administrador»). La GPU en una línea de CSV (texto separado por comas). Lo que deberías ver: una cabecera y una fila por GPU NVIDIA, con la forma «NVIDIA GeForce RTX 2060, 6144 MiB, 7.5, …» (la forma de <code>--format=csv</code>; los números serán los de tu tarjeta). Con un driver viejo, «Field \"compute_cap\" is not a valid field to query.»: quita ese campo y vuelve a correrlo."),
        laptop("w1 nvidia-smi", "nvidia-smi", "La tabla completa: arriba, el driver y el «CUDA Version» (desde el driver 595 se llama «CUDA UMD Version»); abajo, quién usa la GPU."),
        laptop("w1 windows", "Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture\nGet-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion' | Select-Object ProductName, DisplayVersion, CurrentBuild, UBR",
               "Windows y su build. En Windows 11, ProductName del registro sigue diciendo «Windows 10»: manda el build (≥ 22000 es Windows 11)."),
        laptop("w1 equipo", "Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, TotalPhysicalMemory, HypervisorPresent\nGet-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, VirtualizationFirmwareEnabled",
               "El equipo, la RAM (en bytes) y la virtualización. Si Hyper-V o WSL ya están prendidos, VirtualizationFirmwareEnabled puede decir False aunque esté prendida: HypervisorPresent True lo confirma."),
        laptop("w1 disco video bateria", "Get-CimInstance Win32_LogicalDisk -Filter \"DeviceID='C:'\" | Select-Object Size, FreeSpace\nGet-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM, DriverVersion\nGet-CimInstance Win32_Battery",
               "El disco C: en bytes, las gráficas que ve Windows (la Intel y la NVIDIA, con el AdapterRAM que se queda en 4 GB) y la batería: sin batería, el último no imprime nada."),
        cmd("grep -n \"^### \" entrada/equipo-crudo.txt", L("p1 secciones"), "En tu Mac: las secciones de la captura del laboratorio (la MUESTRA de entrada/), una por fuente."),
        cmd("sed -n '/^### nvidia-smi-consulta/,/^### nvidia-smi$/p' entrada/equipo-crudo.txt | tr -d '\\r' | sed '$d'", L("p1 consulta"), "El driver de fábrica de la muestra no conoce <code>compute_cap</code>: el script repitió la consulta sin él. La cc se deduce del chip."),
        cmd("sed -n '/^### nvidia-smi$/,/^### windows/p' entrada/equipo-crudo.txt | tr -d '\\r' | sed -n '2,13p'", L("p1 tabla"), "El «CUDA Version» de arriba: lo más nuevo que soporta ese driver."),
        cmd("sed -n '/^### video/,/^### bateria/p' entrada/equipo-crudo.txt | tr -d '\\r' | sed '$d'", L("p1 video"), "Dos gráficas; la NVIDIA con 4,293,918,720 bytes de AdapterRAM y su driver con el número de Windows."),
        cmd("sed -n '/^### nvidia-smi-consulta/,/^### nvidia-smi$/p' mundo/muestras/laboratorio-rtx2060-al-dia.txt | tr -d '\\r' | sed '$d'", L("p1 al dia"), "La misma laptop de muestra con el driver al día: ahora sí dice la cc y la potencia."),
    ],
    verifica="Sabes, para cada dato de la ficha, qué comando lo da y cuál fuente manda. No hay check: lo que se lee aquí lo usan <code>ficha.py</code> (paso 4) y <code>verificar.py ficha</code>.",
    ojo="Las comillas: en PowerShell, <code>'…'</code> es texto tal cual y <code>\"…\"</code> expande variables. El filtro del disco va con comillas dobles afuera y simples adentro, como está.",
    en_pagina={"conceptos": ["vram", "compute-capability", "tgp", "driver", "graficas-hibridas"], "precalculos": ["adapterram", "driver", "cargador"]}))

G.append(dict(n=2, id="script", titulo="El script que solo lee, y lo que escribe",
    objetivo="leer-equipo.ps1 entendido: corre sin cambiar la política de la laptop, en ASCII para PowerShell 5.1, y escribe UTF-8 que Python lee.",
    conceptos=["execution-policy", "codificacion"],
    explica="Los comandos del paso 1 juntos, en un archivo, con una sección <code>### nombre</code> por fuente. Tres decisiones del script que importan. "
            "Uno: <b>no cambia la política de ejecución</b>. Windows viene con scripts prohibidos (Restricted); <code>-ExecutionPolicy Bypass</code> en la línea de comandos vale solo para esa corrida. "
            "Dos: <b>va en ASCII</b>, sin acentos. PowerShell 5.1 (el que trae Windows) lee un .ps1 sin BOM en la codificación vieja de Windows, no en UTF-8: un acento se volvería basura. "
            "Tres: <b>escribe en UTF-8</b> con .NET (<code>WriteAllLines</code> con <code>UTF8Encoding($false)</code>, sin BOM). Si en vez de eso alguien guarda con <code>&gt;</code>, PowerShell 5.1 escribe UTF-16, con dos bytes por letra y FF FE al principio, y Python en la Mac no lo lee. "
            "Los saltos de línea quedan como los de Windows (CR LF): <code>ficha.py</code> los acepta.",
    codigo=[archivo("windows/leer-equipo.ps1", "text", "Viene en el kit: no lo escribes, lo lees y lo corres en el paso 7.", base=KIT)],
    comandos=[
        laptop("w2 politica", "Get-ExecutionPolicy -List", "La política de cada nivel. Lo que deberías ver en una laptop que nadie configuró: Undefined en todos; si todos dicen Undefined, la que vale es Restricted, la de Windows de escritorio (documentación de Microsoft, about_Execution_Policies). El script no cambia ninguna."),
        cmd("python -c \"b = open('windows/leer-equipo.ps1', 'rb').read(); print(f'leer-equipo.ps1: {len(b):,} bytes · {sum(x > 127 for x in b)} fuera de ASCII · BOM: {b[:3] == bytes([0xEF, 0xBB, 0xBF])}')\"", L("p2 ascii")),
        cmd("sed -n '/^param(/,/^)/p' windows/leer-equipo.ps1", L("p2 param"), "Los voltios y amperes del cargador van como parámetros: no hay forma de leerlos desde Windows."),
        cmd("grep -n \"WriteAllLines\\|UTF8Encoding\" windows/leer-equipo.ps1", L("p2 escribe")),
        cmd("xxd entrada/equipo-crudo.txt | head -2", L("p2 xxd"), "UTF-8: «#» es 23 y cada letra un byte. Los <code>0d 0a</code> (CR LF) son los saltos de Windows."),
        cmd("printf \"\\377\\376\" > .taller/u16.txt; iconv -f UTF-8 -t UTF-16LE entrada/equipo-crudo.txt >> .taller/u16.txt\nxxd .taller/u16.txt | head -2\npython -c \"open('.taller/u16.txt', encoding='utf-8').read()\" 2>&1 | tail -1", L("p2 utf16"), "Así quedaría con el «&gt;» de PowerShell 5.1: FF FE y un 00 después de cada letra. Python no lo lee como UTF-8."),
        cmd(f"{V} entrada", L("p2 verificar")),
    ],
    verifica="<code>verificar.py entrada</code> en verde: la captura en UTF-8 (con o sin BOM), con la cabecera de leer-equipo.ps1 y sus secciones; si es la muestra, lo dice.",
    ojo="Si un día la captura llega en UTF-16, se convierte en la Mac con <code>iconv -f UTF-16 -t UTF-8</code>; no se reescribe a mano. Y nunca «arregles» la laptop con <code>Set-ExecutionPolicy</code>: eso sí la cambia.",
    en_pagina={"conceptos": ["execution-policy", "codificacion"]}))

G.append(dict(n=3, id="esquema", titulo="El contrato: equipo.schema.json",
    objetivo="Un JSON Schema (Draft 2020-12) que acepta las fichas buenas y rechaza las 10 malas de verificar.py.",
    conceptos=["json-schema"],
    explica="La ficha la van a leer las 7 estaciones que siguen. Si un día dice <code>\"vram_mib\": \"6144 MiB\"</code>, la estación 3 tronaría haciendo cuentas, lejos de donde nació el error. "
            "Un <b>JSON Schema</b> es el contrato: qué campos hay, de qué tipo, con qué límites, cuáles son obligatorios y que no haya de más (<code>additionalProperties: false</code>). "
            "<code>ficha.py</code> valida contra él antes de escribir. Las decisiones: <code>vram_mib</code> entero entre 1,024 y 262,144; <code>cc</code> número o <code>null</code> (si no se sabe, se dice); "
            "<code>driver</code> con el patrón de NVIDIA (<code>^\\d{3}\\.\\d{2}$</code>, no el de Windows); el build entero; la huella de 64 hexadecimales; el cargador, objeto con voltios, amperes y watts, o <code>null</code>.",
    codigo=[archivo("equipo.schema.json", "json", "Draft 2020-12. Cada objeto con sus <code>required</code> y sin propiedades de más.")],
    comandos=[
        cmd(f"{V} esquema", L("p3 verificar")),
        cmd(PY("p3 una mala"), L("p3 una mala"), "El validador dice qué campo y por qué: así se arregla la ficha, no el contrato."),
    ],
    verifica="<code>verificar.py esquema</code> en verde: un JSON Schema válido que declara Draft 2020-12, acepta las fichas de las muestras y rechaza las 10 malas (la VRAM con unidad, la cc sin punto, el driver de Windows, una ficha sin driver, una llave de más, el build como texto, disco negativo, una huella que no es SHA-256, un cargador sin voltios ni amperes y otra versión del esquema).",
    en_pagina={"conceptos": ["json-schema"]}))

G.append(dict(n=4, id="ficha", titulo="ficha.py: de la captura a equipo.json",
    objetivo="equipo.json desde la captura: la VRAM de nvidia-smi, la cc de nvidia-smi o del catálogo, Windows por su build, validado y con la huella de la captura.",
    conceptos=["huella", "compute-capability"],
    explica="<code>ficha.py</code> lee la captura (rechaza UTF-16 con un mensaje que dice cómo convertirla), la parte en secciones, convierte la consulta de nvidia-smi en diccionarios (quita las unidades; <code>[N/A]</code> y <code>[Not Supported]</code> quedan como <code>None</code>), "
            "y arma la ficha: la GPU NVIDIA (si no hay nvidia-smi, se detiene: no se adivina la VRAM con AdapterRAM), la cc de nvidia-smi o, con un driver viejo, la del catálogo por el nombre del chip, Windows por su build, la RAM en GiB, el disco en GB, el cargador y las actualizaciones. "
            "Guarda la <b>huella</b> (sha256) de la captura: si mañana alguien pone otra en <code>entrada/</code> y no rehace la ficha, <code>verificar.py</code> lo nota. Valida contra tu esquema y solo entonces escribe.",
    codigo=[archivo("pipeline/ficha.py", "python")],
    comandos=[
        cmd("python pipeline/ficha.py --muestra pavilion-gtx1660ti", L("p4 pavilion"), "Con <code>--muestra</code> imprime y no escribe nada. «el registro dice Windows 10» en un Windows 11: por eso manda el build."),
        cmd("python pipeline/ficha.py --muestra sin-driver", L("p4 sin driver"), "Sin driver de NVIDIA no hay ficha: se instala el driver y se vuelve a capturar."),
        cmd("python pipeline/ficha.py", L("p4 ficha"), "Con la captura de <code>entrada/</code>: la MUESTRA del laboratorio, hasta el paso 7."),
        cmd("python -c \"import json; f = json.load(open('equipo.json')); print(json.dumps({k: f[k] for k in ('muestra', 'fuente', 'gpu', 'windows')}, ensure_ascii=False, indent=2))\"", L("p4 json")),
        cmd("shasum -a 256 entrada/equipo-crudo.txt", L("p4 huella"), "La misma huella que guarda <code>fuente.sha256</code>."),
        cmd(f"{V} ficha", L("p4 verificar")),
    ],
    verifica="<code>verificar.py ficha</code> en verde: con las 6 muestras, la VRAM de nvidia-smi, la cc de nvidia-smi o del catálogo, el driver de NVIDIA, Windows por build, la RAM, el disco, el cargador y las actualizaciones; UTF-16 rechazado; sin driver, un error claro.",
    ojo="Un número con unidad («6144 MiB») se convierte en entero; el driver («456.71») y el nombre se quedan como texto. Y la RAM de 16 GB sale ≈ 15.9 GiB: Windows reporta lo que queda después de lo que se reserva el equipo.",
    en_pagina={"conceptos": ["huella"]}))

G.append(dict(n=5, id="fila", titulo="La fila de la tabla y lo que falta antes de la estación 2",
    objetivo="Para cada ficha, su fila de la tabla de la rama (o «fuera de la tabla») y los avisos: driver, mirrored, disco, RAM, virtualización, batería, cargador y actualizaciones.",
    conceptos=["tensor-cores", "build-windows", "wsl2", "mirrored"],
    explica="La tabla de la rama tiene las tarjetas de laptop que se pensaron para esta rama: la RTX 2060 (el caso base), la 2070 y la 2080 (más memoria), la GTX 1660 Ti y la GTX 1650 (Turing <b>sin Tensor Cores</b>) y la RTX 2050 (con nombre de la serie 20, pero Ampere por dentro). "
            "<code>fila()</code> la encuentra por el nombre (con una expresión regular: «RTX 2060» no es «RTX 2060 SUPER») y dice qué cambia para esa tarjeta. "
            "<code>avisos()</code> revisa lo que hay que arreglar antes de la estación 2, donde se instalan <b>WSL2</b>, Docker y el driver nuevo: el driver contra la rama 580; el <b>build</b> contra el del modo <b>mirrored</b> (22621: Windows 11 22H2); el disco contra los ≈ 60 GB que ocupan las estaciones 2 a 8; la RAM (WSL2 toma la mitad); la virtualización; la batería; el cargador y las actualizaciones pendientes.",
    codigo=[{"lang": "python", "path": "pipeline/predecir.py", "code": funciones("pipeline/predecir.py", ["fila", "avisos"]),
             "nota": "Solo <code>fila()</code> y <code>avisos()</code>; el archivo completo, en el paso 6."}],
    comandos=[
        cmd(PY("p5 filas"), L("p5 filas"), "Las 6 muestras con driver: la fila de cada una."),
        cmd(PY("p5 avisos win10"), L("p5 avisos win10"), "La ENVY de muestra con Windows 10 «22H2»: sin mirrored y con poco disco."),
        cmd(f"{V} fila avisos", L("p5 verificar")),
    ],
    verifica="<code>verificar.py fila avisos</code> en verde: la fila correcta para cada muestra (y para una tarjeta fuera de la tabla, por su cc), y los avisos de cada muestra con su estado: ✓ ok, ✗ falta, ! ojo.",
    ojo="Comparar la versión de Windows como texto («22H2»): Windows 10 y 11 tienen una. Se compara el build, como número.",
    en_pagina={"conceptos": ["tensor-cores", "build-windows", "wsl2", "mirrored"], "precalculos": ["disco", "ram-wsl", "build-mirrored"]}))

G.append(dict(n=6, id="escalera", titulo="La escalera: qué LLM cabe y con cuántas conversaciones",
    objetivo="Para cada modelo del catálogo, sus pesos, el KV cache de una conversación y cuántas caben en el presupuesto; el más grande que cabe para 2 a la vez; prediccion.json y prediccion.md.",
    conceptos=["kv-cache", "gpu-memory-utilization", "cuantizacion"],
    explica="La cuenta de la rama: de la VRAM, el motor se aparta una parte (<code>UTIL</code>, 0.90); de eso se quita lo que pide el programa (1.5 GiB, un supuesto que mide la estación 3) y los pesos del modelo; lo que queda es para el <b>KV cache</b>. "
            "Una conversación de 4,096 tokens con Qwen3 4B pide 2 × 36 capas × 8 cabezas × 128 × 2 bytes por token. La escalera va del modelo más grande al más chico: el 8B y el 4B en 4 bits (<b>cuantizados</b>: AWQ para vLLM, GGUF para llama.cpp), el 4B, el 1.7B y el 0.6B en 16 bits. "
            "En una tarjeta Turing, BF16 no existe: esos modelos se cargan en FP16 (mismo tamaño). Y si la cc es menor que 7.5, vLLM no corre: queda solo llama.cpp. "
            "<code>predecir()</code> junta la fila, la escalera, el mejor modelo y los avisos, con la huella de <code>equipo.json</code>; <code>informe()</code> lo escribe en Markdown.",
    codigo=[archivo("pipeline/predecir.py", "python")],
    comandos=[
        cmd("python pipeline/predecir.py --muestra victus-gtx1650", L("p6 1650"), "Una GTX 1650 de 4 GB: ningún modelo con 2 conversaciones; el 0.6B con una."),
        cmd("python pipeline/predecir.py", L("p6 prediccion"), "Con tu <code>equipo.json</code> (por ahora, la MUESTRA del laboratorio): escribe <code>prediccion.json</code> y <code>prediccion.md</code>."),
        cmd(f"{V} escalera prediccion", L("p6 verificar")),
    ],
    verifica="<code>verificar.py escalera prediccion</code> en verde: caso.env con los valores del laboratorio, 147,456 bytes de KV por token para Qwen3 4B, las escaleras de 4, 6 y 8 GB y de una tarjeta sin vLLM; y <code>prediccion.json</code> igual a lo que da tu código hoy, con la huella de tu <code>equipo.json</code>.",
    ojo="Las conversaciones se redondean hacia abajo: 2.5 son 2, porque media conversación no se atiende. Y no dejar el contexto en el máximo del modelo (40,960): una sola conversación ya no cabe.",
    en_pagina={"conceptos": ["kv-cache", "gpu-memory-utilization", "cuantizacion"], "precalculos": ["presupuesto", "pesos-4b", "kv-conversacion"]}))

G.append(dict(n=7, id="tu-equipo", titulo="Tu laptop: la captura de verdad",
    objetivo="leer-equipo.ps1 corrido en tu laptop, la captura en entrada/ de tu Mac, y tu ficha y tu predicción en verde.",
    conceptos=["execution-policy", "huella", "tgp"],
    explica="Ahora la laptop de verdad. En ella: bajar el kit (un zip; no se instala nada), abrir PowerShell <b>sin</b> permisos de administrador y correr el script con los voltios y amperes de la etiqueta del cargador (la línea OUTPUT; la guía de servicio de una HP OMEN 15 con RTX 2060 dice 19.5 V y 10.3 A, pero vale lo que diga la etiqueta de la tuya). "
            "La búsqueda de actualizaciones puede tardar unos minutos; si se cuelga, <code>-SinActualizaciones</code> la salta. Después, <code>equipo-crudo.txt</code> pasa a tu Mac (USB o correo: es texto y no lleva contraseñas) y reemplaza a la muestra en <code>entrada/</code>. "
            "<code>ficha.py</code> y <code>predecir.py</code> hacen lo mismo que con la muestra, y la ficha deja de decir «MUESTRA». "
            "Las salidas de la laptop no están en esta página hasta que se haga la primera corrida: nada de lo que sale de tu equipo se inventa.",
    codigo=[],
    comandos=[
        laptop("w7 descarga", "cd $HOME\\Downloads\nInvoke-WebRequest https://dojo.trueml.app/kits/gpu-casa-identifica.zip -OutFile gpu-casa-identifica.zip -UseBasicParsing\nExpand-Archive gpu-casa-identifica.zip -DestinationPath .\ncd gpu-casa-identifica\\windows\npwd",
               "En PowerShell de la laptop (Inicio → «PowerShell», sin «Ejecutar como administrador»). Baja y descomprime el kit; nada se instala. <code>pwd</code> dice en qué carpeta quedaste: tiene que terminar en <code>gpu-casa-identifica\\windows</code>."),
        laptop("w7 script", "powershell -ExecutionPolicy Bypass -File .\\leer-equipo.ps1 -Voltios 19.5 -Amperes 10.3",
               "Con los números de TU cargador. Lo que deberías ver: las secciones en pantalla y al final «Listo: …\\equipo-crudo.txt». Dura de 1 a 5 min, casi todo la búsqueda de actualizaciones."),
        laptop("w7 cabecera", "Get-Content .\\equipo-crudo.txt -TotalCount 12",
               "La cabecera y la consulta de nvidia-smi: que diga tu GPU y su VRAM, y que la cabecera NO diga «MUESTRA»."),
        cmd("cp /Volumes/<tu-USB>/equipo-crudo.txt entrada/equipo-crudo.txt   # o desde Descargas, si te lo mandaste por correo\npython verificar.py entrada",
            de_laptop("m7 entrada"), "En tu Mac. <code>entrada</code> tiene que decir «tu captura» y no «la MUESTRA»."),
        cmd("python pipeline/ficha.py && python pipeline/predecir.py\npython verificar.py", de_laptop("m7 ficha"),
            "En tu Mac, con tu captura: tu ficha, tu predicción y los 8 checks. La salida es la de tu laptop; con la muestra salió la del paso 6."),
        cmd("for m in laboratorio-rtx2060-al-dia envy-rtx2060-maxq-win10 pavilion-gtx1660ti victus15-rtx2050; do\n  python pipeline/predecir.py --muestra $m | grep -E \"^# |El más grande|✗\"; echo\ndone",
            L("p7 todas"), "Mientras tanto, con las muestras: lo que diría la predicción de otras laptops."),
        cmd(f"{V}", L("final verificar"), "Con la MUESTRA en entrada/: todo en verde y la predicción lo dice."),
    ],
    verifica="<code>verificar.py</code> en verde con tu captura: <code>entrada</code> dice «tu captura», <code>prediccion</code> dice tu GPU y tu mejor modelo, y los avisos ✗ son tu lista para antes de la estación 2.",
    ojo="Si PowerShell dice «running scripts is disabled on this system», faltó <code>-ExecutionPolicy Bypass</code> en esa misma línea. Si la captura dice que no hay nvidia-smi, falta el driver de NVIDIA: esta estación no lo instala. La estación 2 instala el driver nuevo (y con él nvidia-smi); después vuelves a capturar.",
    en_pagina={}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da el esquema ni código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu ficha o de una muestra, y dicho cuál: una muestra no es tu laptop.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: Python con jsonschema, el catálogo íntegro y las muestras.", "check": "mundo"},
        {"n": 2, "objetivo": "Una captura en entrada/ que Python lee, con su cabecera y sus secciones (la muestra o la tuya, y se sabe cuál).", "check": "entrada"},
        {"n": 3, "objetivo": "El contrato de la ficha: acepta las buenas y rechaza las malas que no ves.", "check": "esquema", "pista": "¿Qué pasa con un campo que no está en el esquema? ¿Y con la VRAM como texto?"},
        {"n": 4, "objetivo": "La ficha de cada muestra con la VRAM, la cc, el driver y Windows de la fuente que manda.", "check": "ficha", "pista": "Con un driver viejo, ¿de dónde sale la cc?"},
        {"n": 5, "objetivo": "La fila de la tabla para cada tarjeta, y una tarjeta fuera de la tabla por su cc.", "check": "fila"},
        {"n": 6, "objetivo": "La escalera de 4, 6 y 8 GB con los números del laboratorio.", "check": "escalera", "pista": "Pesos y KV en GiB (2³⁰); las conversaciones, hacia abajo."},
        {"n": 7, "objetivo": "Los avisos de antes de la estación 2, con su estado, en las muestras.", "check": "avisos"},
        {"n": 8, "objetivo": "equipo.json y prediccion.json de la captura que está en entrada/, con sus huellas.", "check": "prediccion"},
    ],
}

# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, arreglo):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(confirma_code, F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check):
    return num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} sintoma"))


e["fallas"] = [
    falla("utf16", "codificacion", "entrada",
          f"<code>ficha.py</code> no arranca y <code>verificar.py entrada</code> dice: {sint('utf16', 'entrada')}",
          ["la captura está incompleta (el script se cortó)", "la captura se guardó en otra codificación", "el disco de la Mac está lleno"],
          "xxd entrada/equipo-crudo.txt | head -2\nfile entrada/equipo-crudo.txt",
          "<code>iconv -f UTF-16 -t UTF-8 entrada/equipo-crudo.txt &gt; .taller/c.txt &amp;&amp; mv .taller/c.txt entrada/equipo-crudo.txt</code>: los bytes y la huella vuelven a ser los de antes. En la laptop, la causa se quita usando <code>leer-equipo.ps1</code> (que escribe UTF-8) en vez del «&gt;» de PowerShell 5.1."),
    falla("ficha-vieja", "huella", "prediccion",
          f"La predicción manda actualizar un driver que ya está al día, y <code>verificar.py prediccion</code> dice: {sint('ficha-vieja', 'prediccion')}",
          ["el script leyó mal el driver nuevo", "la captura cambió y nadie rehízo la ficha", "el catálogo de drivers está viejo"],
          "ls entrada/ entrada/anteriores/\nhead -1 entrada/equipo-crudo.txt\nshasum -a 256 entrada/equipo-crudo.txt\n# y la huella y el driver que guarda equipo.json",
          "Decidir cuál captura vale (la nueva, si es de tu laptop y de hoy) y rehacer todo: <code>python pipeline/ficha.py &amp;&amp; python pipeline/predecir.py</code>. La huella existe para esto: dice de qué captura salió cada ficha."),
    falla("util-uno", "gpu-memory-utilization", "escalera",
          f"La escalera promete {UTIL_UNO} conversaciones del 4B AWQ en la misma tarjeta, y <code>verificar.py escalera</code> dice: {sint('util-uno', 'escalera')}",
          ["cambió el catálogo de modelos", "alguien cambió caso.env", "kv_por_token() tiene un error"],
          "grep -n \"^UTIL\" caso.env\npython pipeline/predecir.py | grep -E \"^\\| Qwen/Qwen3-4B-AWQ|^## La escalera\"",
          "<code>UTIL=0.90</code> en <code>caso.env</code> y <code>python pipeline/predecir.py</code>. La GPU de la laptop también pinta el escritorio: lo que se da al modelo va escrito y por debajo de 1.0; la estación 3 mide cuánto ocupa Windows."),
    falla("contexto-del-modelo", "kv-cache", "escalera",
          f"La escalera queda en ceros, hasta el 0.6B, y <code>verificar.py escalera</code> dice: {sint('contexto-del-modelo', 'escalera')}",
          ["la ficha dice menos VRAM", "el contexto de cada conversación cambió", "los pesos del catálogo están mal"],
          "grep -n \"^CONTEXTO\" caso.env\npython pipeline/predecir.py | grep -E \"^\\| Qwen|El más grande\"",
          f"<code>CONTEXTO=4096</code> y <code>python pipeline/predecir.py</code>. 40,960 es lo más que el modelo puede leer, no lo que pide el caso: con ese contexto, una sola conversación del 4B pide ≈ {CTX40} GiB de KV cache."),
    falla("windows-22h2", "mirrored", "avisos",
          f"La predicción le promete mirrored a la ENVY con Windows 10, y <code>verificar.py avisos</code> dice: {sint('windows-22h2', 'avisos')}",
          ["el build de la ficha está mal leído", "alguien cambió el build mínimo en caso.env", "Microsoft llevó mirrored a Windows 10"],
          "grep -n \"^MIRRORED_BUILD\" caso.env\npython pipeline/predecir.py --muestra envy-rtx2060-maxq-win10 | grep -E \"mirrored\"",
          "<code>MIRRORED_BUILD=22621</code> y <code>python pipeline/predecir.py</code>. «22H2» no dice qué Windows es: Windows 10 22H2 es el build 19045; mirrored empieza en Windows 11 22H2, el 22621."),
    falla("esquema-flojo", "json-schema", "esquema",
          f"Una ficha con «6144 MiB» pasaría sin error, y <code>verificar.py esquema</code> dice: {sint('esquema-flojo', 'esquema')}",
          ["la muestra cambió", "alguien aflojó el esquema", "jsonschema cambió de versión"],
          "python -c \"import json; g = json.load(open('equipo.schema.json'))['properties']['gpu']; print('vram_mib:', json.dumps(g['properties']['vram_mib'])); print('required:', g['required'])\"",
          "<code>vram_mib</code> de vuelta a entero con su mínimo y su máximo, <code>driver</code> de vuelta en <code>required</code>, y rehacer la ficha y la predicción. Si una ficha no pasa, se arregla la ficha, no el contrato."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Un script de PowerShell que lee una laptop sin instalar ni cambiar nada, y deja un archivo de texto que Python lee.",
    "La VRAM de nvidia-smi, la compute capability (o deducida del chip), el driver de NVIDIA y Windows por su build: cada dato de la fuente que manda.",
    "Una ficha con contrato: equipo.schema.json la valida y la huella dice de qué captura salió.",
    "La escalera de LLMs para tu VRAM, con cuentas: pesos, KV cache por conversación y cuántas caben.",
    "La lista de lo que hay que arreglar antes de la estación 2: driver, Windows, disco, RAM, virtualización y actualizaciones.",
]

e["repaso"] = {
    "memo": "<b>Antes de instalar nada, la ficha.</b> La VRAM sale de nvidia-smi (Windows se queda en ≈ 4 GB); la compute capability, de nvidia-smi o del chip; el driver, en su número de NVIDIA; Windows, por su build (la «22H2» se repite). "
            f"De los 6 GB de una RTX 2060 quedan ≈ {PRES} GiB para el modelo y sus conversaciones; Qwen3 4B pesa {P_BF16} GiB en 16 bits y {P_AWQ} en AWQ, y cada conversación de 4,096 tokens pide {KV_CONV} GiB de KV: caben {C_AWQ}. "
            "La captura viaja en UTF-8, la ficha se valida con un JSON Schema y guarda la huella de la captura.",
    "trampa": "Lo que parece cierto y no lo es: el AdapterRAM de Windows, el ProductName del registro, la «22H2» sin build, el «CUDA Version» como CUDA instalado, UTIL en 1.0, el contexto máximo del modelo y un esquema aflojado para que pase una ficha.",
    "entrevista": [
        {"q": "Te dan una laptop con GPU NVIDIA. ¿Cómo sabes qué LLM le cabe, antes de instalar nada?", "a": f"Leo la VRAM con nvidia-smi, saco el presupuesto (VRAM × 0.9 menos lo del programa), le resto los pesos del modelo y divido lo que queda entre el KV cache de una conversación. En 6 GB: ≈ {PRES} GiB; Qwen3 4B en AWQ pesa {P_AWQ} y cada conversación de 4,096 tokens pide {KV_CONV} GiB: caben {C_AWQ}. En 16 bits no cabe."},
        {"q": "¿Qué te dice la compute capability y por qué importa?", "a": "La generación de la GPU. 7.5 es Turing: tiene FP16 y Tensor Cores (en las RTX), pero no BF16 ni FlashAttention, que piden 8.0. Decide el tipo de dato con que cargas el modelo y qué backend de atención usa el motor; vLLM pide 7.5 o más."},
        {"q": "nvidia-smi dice «CUDA Version: 11.1». ¿Tienes CUDA 11.1 instalado?", "a": "No necesariamente: es el CUDA más nuevo que soporta ese driver. Una imagen con CUDA 13 necesita un driver de la rama 580 o más nueva; con ese driver, no corre. Se actualiza el driver en Windows, no dentro de WSL."},
        {"q": "¿Por qué validar la ficha con un esquema si tú mismo la generas?", "a": "Porque la leen otras etapas. Si un día sale «6144 MiB» como texto, el esquema lo rechaza donde nació y no truena en la cuenta de VRAM de la etapa siguiente. Y la huella de la captura dice de qué archivo salió: si alguien cambia la captura sin rehacer la ficha, se nota."},
        {"q": "La laptop dice Windows 22H2. ¿Puedes usar el modo mirrored de WSL2?", "a": "No lo sé hasta ver el build: Windows 10 también tuvo una 22H2 (build 19045). Mirrored es de Windows 11 22H2 en adelante, el build 22621. Sin mirrored, la otra computadora entra con un reenvío de puerto."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/gpu-casa-identifica/CLAUDE.md",
    "guiado": "content/estaciones/gpu-casa-identifica/prompts/guiado.md",
    "solo": "content/estaciones/gpu-casa-identifica/prompts/solo.md",
    "romper_ayuda": "content/estaciones/gpu-casa-identifica/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/gpu-casa-identifica/prompts/romper-solo.md",
}

(APP / "content/estaciones/gpu-casa-identifica.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
