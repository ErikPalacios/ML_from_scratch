"""Arma content/estaciones/gpu-casa-vram.json con las salidas reales de probar.sh y probar-fallas.sh.

    VENV=/ruta/venv bash probar.sh /ruta/a3 && VENV=/ruta/venv bash probar-fallas.sh /ruta/a3   # deja /ruta/a3.log y /ruta/a3-fallas.log
    python3 contenido.py /ruta/a3                                                               # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num(). Lo que
solo pasa en la laptop (medir.sh por SSH, el contenedor con la GPU) va con «donde: propia» y su salida sale de
corridas/laptop.log, o queda null hasta que el dueño corra la hoja de la fase A3 (docs/plan-dojo-gpu-casa-y-borde.md).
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
KIT = SOL.parent / "gpu-casa-vram"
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


def L2(nombre: str) -> str:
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


V = "python verificar.py"
CASO = {k: v.split("#")[0].strip() for k, v in (l.split("=", 1) for l in (KIT / "caso.env").read_text().splitlines() if l and not l.startswith("#") and "=" in l)}
assert CASO["WINDOWS_MIB"] == "300" and CASO["CONTEXTO_MIB"] == "400" and CASO["MARGEN_PCT"] == "15" and CASO["OPTIMIZADOR"] == "adamw", CASO

CONTAR = L("p2 contar")
PARAMS = num(r"parámetros: ([\d,]+)", CONTAR)
ACT = num(r"= ([\d.]+) MiB\n", CONTAR)
BN_MIB, BN_PCT = num(r"BatchNorm2d\s+([\d.]+) MiB", CONTAR), num(r"BatchNorm2d\s+[\d.]+ MiB\s+\((\d+) %\)", CONTAR)
RELU_MIB, RELU_PCT = num(r"ReLU\s+([\d.]+) MiB", CONTAR), num(r"ReLU\s+[\d.]+ MiB\s+\((\d+) %\)", CONTAR)
PICO, PICO_CAPA = num(r"pico de inferencia: [\d,]+ bytes por foto = ([\d.]+) MiB", CONTAR), num(r"\(en (\S+)\)", CONTAR)
PESOS = L("pc pesos")
EST_ENT = num(r"\+ buffers [\d.]+ = ([\d.]+) MiB antes", PESOS)
EST_INF = num(r"\+ buffers = ([\d.]+) MiB", PESOS)
ACT1 = L("pc activaciones")
CONV1 = num(r"= [\d,]+ B = ([\d.]+) MiB por foto", ACT1)
BATCH = L("pc batch")
FIJO, FOTO = num(r"\(6144 − ([\d.]+)\) / ([\d.]+)", BATCH, 1), num(r"\(6144 − [\d.]+\) / ([\d.]+)", BATCH)
B6, B4 = num(r"RTX 2060 6 GB: .*?→ batch (\d+)", BATCH), num(r"RTX 2050 4 GB: .*?→ batch (\d+)", BATCH)
PRED = L("p3 presupuesto")
INF6 = num(r"## Inferencia · batch máximo: (\d+)", PRED)
assert num(r"## Entrenamiento · batch máximo: (\d+)", PRED) == B6
INF4 = num(r"## Inferencia · batch máximo: (\d+)", L("p3 victus"))
COMP = L("p5 comparar")
WIN = num(r"Windows ya ocupaba \*\*(\d+) MiB", COMP)
CTX = num(r"el contexto de CUDA apartó \*\*(\d+) MiB", COMP)
RECALC, MEDIDO, OOMB = num(r"recalculado \*\*(\d+)\*\*", COMP), num(r"medido \*\*(\d+)\*\*", COMP), num(r"y el \*\*(\d+)\*\* ya no cupo", COMP)
RECOM = num(r"Para la estación 4: batch \*\*(\d+)\*\*", COMP)
FUERA_ENT = num(r"## Entrenamiento.*?\| 1 \| [\d.]+ \| [\d.]+ \| [-\d.]+ % \| [\d.]+ \| ([\d.]+) \|", COMP)
ERR1 = num(r"## Entrenamiento.*?\| 1 \| [\d.]+ \| [\d.]+ \| ([-\d.]+) %", COMP)
ERR48 = num(r"\| 48 \| [\d.]+ \| [\d.]+ \| ([-\d.]+) %", COMP)
VIDEO = L("p5 video")
WIN_V, MED_V, REC_V = num(r"ocupaba \*\*(\d+) MiB", VIDEO), num(r"medido \*\*(\d+)\*\*", VIDEO), num(r"estación 4: batch \*\*(\d+)\*\*", VIDEO)
VIC = L("p5 victus")
MED_4, REC_4 = num(r"medido \*\*(\d+)\*\*", VIC), num(r"estación 4: batch \*\*(\d+)\*\*", VIC)
OOM = L("p6 oom")
O_PED, O_LIB, O_PT, O_SU, O_FU = (num(rf"{k}\s+([\d.]+)", OOM) for k in ("pedido_mib", "libre_mib", "pytorch_mib", "sin_usar_mib", "fuera_mib"))
FRAG = L("p6 fragmentado")
F_PED, F_SU = num(r"pedido_mib\s+([\d.]+)", FRAG), num(r"sin_usar_mib\s+([\d.]+)", FRAG)
SIN_IM = F("sin-inference-mode demo")
SIN_IM_MIB = num(r"sin inference_mode: autograd guardó ([\d.]+) MiB", SIN_IM)
ENSAYO_MS = num(r"### entrenamiento\nbatch[^\n]*\n1,[\d.,]*?,([\d.]+)\n", L2("p4 ensayo") + "\n")


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "vram", "patron": "hibrido", "rama": "gpu-casa", "etapa": "modelo", "num": 3,
    "titulo": "El presupuesto de VRAM", "nav": "Presupuesto de VRAM",
    "pregunta": "¿Cuánta memoria de la GPU pide un modelo de visión antes de correrlo, y qué batch cabe en una laptop de 6 GB? "
                "Primero con una cuenta: pesos, gradientes, estados del optimizador y activaciones. Después midiendo, y con un OOM provocado a propósito.",
    "version": "2026-12-12",
}

e["mapa"] = {
    "resumen": "En la estación 2 la laptop quedó con Docker y la GPU dentro del contenedor. Antes de entrenar ahí (estación 4) hace falta saber <b>cuánta memoria de la GPU</b> (la <b>VRAM</b>) pide la ResNet-50 del caso con fotos de 224 × 224, y <b>qué batch cabe</b>. "
               "Se responde dos veces. <b>Con una cuenta, en tu Mac</b>: los pesos, los gradientes, los estados de AdamW y las activaciones que cada foto deja guardadas para el backward (la pasada de regreso que calcula los gradientes), contadas con PyTorch en la CPU; más lo que ya usa Windows, el contexto de CUDA y un margen. "
               "<b>Midiendo, en la laptop</b>: un script del kit corre la misma red en el contenedor, sube el batch hasta que la GPU se llena (un <b>OOM</b>, a propósito) y anota lo que dicen PyTorch y <code>nvidia-smi</code>. "
               "Escribes cuatro programas: <code>presupuesto.py</code> (la cuenta), <code>contar.py</code> (los parámetros y las activaciones), <code>comparar.py</code> (la cuenta contra lo medido) y <code>oom.py</code> (el mensaje del OOM, leído). "
               "Cada término se explica en el paso donde se usa. Mientras no traigas tu medición, el kit trae <b>muestras</b> con la forma exacta de una real: no son de ninguna laptop.",
    "entra": [
        "la ficha de la estación 1 (<code>equipo.json</code>): el nombre de tu GPU y su VRAM",
        "la laptop como quedó en la estación 2: Docker Engine en WSL con el NVIDIA Container Toolkit, y tu Mac entrando con <code>ssh laptop-dojo</code>",
        "tu Mac, con Python 3.11 o más nuevo y ≈ 1 GB libre para un venv con PyTorch para CPU",
    ],
    "sale": [
        "<code>pipeline/contar.py</code> → <code>modelo.json</code>: los parámetros, los buffers y las activaciones por foto de la ResNet-50, contados",
        "<code>pipeline/presupuesto.py</code> → <code>prediccion.json</code> y <code>prediccion.md</code>: la memoria bloque por bloque y el batch máximo, al inferir y al entrenar",
        "<code>laptop/medir.sh</code> (del kit) → <code>medicion-cruda.txt</code>: lo medido en la laptop, del contexto de CUDA al OOM",
        "<code>pipeline/comparar.py</code> → <code>comparacion.json</code> y <code>comparacion.md</code>: la cuenta contra lo medido y el batch para la estación 4",
        "<code>pipeline/oom.py</code>: el OOM explicado: cuánto se pidió, cuánto había y si fue «no cabe» o fragmentación",
    ],
    "escala": [
        {"que": "El modelo", "ref": "una ResNet-50 de torchvision con 13 clases (las del dataset de la fase 0), fotos de 224 × 224, en FP32",
         "taller": f"igual: {PARAMS} parámetros, contados en tu Mac"},
        {"que": "La GPU", "ref": "la RTX 2060 de 6 GB (6,144 MiB) del laboratorio",
         "taller": "la de tu ficha. Hasta que la pongas, la MUESTRA del laboratorio; el kit trae también una RTX 2050 de 4 GB"},
        {"que": "El entrenamiento", "ref": "AdamW, FP32, sin trucos para ahorrar memoria (precisión mixta y acumular gradientes son de la estación 4)",
         "taller": f"igual. La cuenta: hasta batch {B6} en 6 GB; la muestra midió {MEDIDO} y el OOM en {OOMB}"},
        {"que": "Lo que mide", "ref": "PyTorch 2.15.0 con CUDA 13.2 en un contenedor (<code>pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime</code>), y nvidia-smi de Windows y de WSL",
         "taller": "igual, con <code>laptop/medir.sh</code>. En tu Mac, PyTorch 2.15.0 para CPU: la cuenta no necesita GPU"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Las cuentas de servilleta antes de medir: cuánto ocupa el modelo antes de ver una foto, cuánto suma cada foto al entrenar, qué batch cabe, cuánto cabe al inferir, cuánto aparta CUDA para sí y qué dice un OOM. "
             "Cada una con la ResNet-50 de referencia y con la del caso (y con las muestras del kit hasta que traigas tu medición).",
    "cuentas": [
        {"id": "pesos", "pregunta": "¿Cuánto ocupa la ResNet-50 antes de ver una sola foto?",
         "formula": "parámetros × 4 bytes (FP32); al entrenar con AdamW: pesos + gradientes + 2 estados = 4 × 4 = 16 bytes por parámetro",
         "ref": {"cuenta": "la ResNet-50 de ImageNet (1000 clases): 25,557,032 parámetros (la tabla de torchvision)", "valor": "≈ 97.5 MiB para inferir; ≈ 390 MiB para entrenar con AdamW"},
         "taller": {"cuenta": f"la del caso, con 13 clases: {PARAMS} parámetros, más 0.2 MiB de buffers de BatchNorm", "valor": f"{EST_INF} MiB para inferir; {EST_ENT} MiB para entrenar con AdamW, antes de la primera foto"},
         "decide": "Al entrenar, el modelo ocupa 4 veces más que al inferir, sin contar las fotos. Cambiar la capa final de 1000 a 13 clases ahorra ≈ 2 millones de parámetros.",
         "conceptos": ["fp32", "estados-optimizador"],
         "comprueba": cmd(PY("pc pesos"), PESOS, "En tu Mac, con el venv activo. Los números de la ResNet-50 del caso.")},
        {"id": "activaciones", "pregunta": "¿Cuánta memoria deja guardada cada foto para el backward?",
         "formula": "cada capa guarda lo que necesita para su gradiente: canales × alto × ancho × 4 bytes, por foto; se suman las 50+ capas",
         "ref": {"cuenta": "solo la primera capa: 64 canales de 112 × 112", "valor": f"{CONV1} MiB por foto, y BatchNorm y ReLU guardan cada una el suyo"},
         "taller": {"cuenta": "toda la red, contada con PyTorch en la CPU de tu Mac (<code>contar.py</code>)", "valor": f"{ACT} MiB por foto: {BN_PCT} % de BatchNorm y {RELU_PCT} % de ReLU"},
         "decide": "Las activaciones crecen con el batch; lo demás no. Con batch 32 ya son ≈ 2.6 GB: el bloque que decide si cabe.",
         "conceptos": ["activaciones"],
         "comprueba": cmd(PY("pc activaciones"), ACT1, "En tu Mac: la cuenta a mano de la primera capa.")},
        {"id": "batch", "pregunta": "¿Qué batch cabe al entrenar?",
         "formula": "batch = (VRAM − Windows − contexto − estáticos × 1.15) ÷ (activaciones por foto × 1.15), hacia abajo; 1.15 es el margen de 15 %",
         "ref": {"cuenta": f"6,144 MiB, con los supuestos de caso.env (Windows 300, contexto 400, margen 15 %)", "valor": f"({6144} − {FIJO}) ÷ {FOTO} → batch {B6}"},
         "taller": {"cuenta": "una RTX 2050 de 4,096 MiB (una ficha de muestra)", "valor": f"batch {B4}"},
         "decide": "Si la cuenta da menos de 16, la estación 4 tendrá que ahorrar memoria (precisión mixta, acumular gradientes). Con 6 GB, alcanza para batches de 32 a 48.",
         "conceptos": ["batch", "margen"],
         "comprueba": cmd(PY("pc batch"), BATCH, "En tu Mac, con tu modelo.json (paso 2) y caso.env.")},
        {"id": "inferencia", "pregunta": "¿Y al inferir, cuánto cabe?",
         "formula": "pesos + el pico de una capa × batch (sin gradientes, sin optimizador y sin guardar activaciones: cada capa suelta la anterior)",
         "ref": {"cuenta": f"6,144 MiB, pico de {PICO} MiB por foto (en {PICO_CAPA})", "valor": f"batch {INF6}: ≈ 10 veces lo que cabe al entrenar"},
         "taller": {"cuenta": "la RTX 2050 de 4,096 MiB", "valor": f"batch {INF4}"},
         "decide": "Servir el modelo pide mucho menos que entrenarlo, siempre que la inferencia vaya sin autograd (<code>torch.inference_mode()</code>). Si no, se guarda todo como al entrenar.",
         "conceptos": ["inference-mode"], "confirma": "Paso 3: la tabla «Inferencia» de <code>prediccion.md</code>, y la falla «sin-inference-mode»."},
        {"id": "contexto", "pregunta": "¿Cuánto aparta CUDA para sí, fuera de PyTorch?",
         "formula": "en la etapa «contexto» de la medición: lo usado según nvidia-smi − lo que ya usaba Windows − lo que reservó PyTorch",
         "ref": {"cuenta": "sin cifra oficial: depende de la GPU, el driver y la versión de CUDA", "valor": "el supuesto del kit: 400 MiB, hasta medir"},
         "taller": {"cuenta": "la medición de muestra del laboratorio", "valor": f"{CTX} MiB; y después del primer forward, lo de fuera de PyTorch sube a {FUERA_ENT}"},
         "decide": "Con lo medido se recalcula el batch máximo (en comparar.py). Si lo de fuera de PyTorch crece después de la primera foto, el recálculo queda optimista y el margen lo cubre.",
         "conceptos": ["contexto-cuda", "nvidia-smi-usado"],
         "comprueba": cmd(PY("pc contexto"), L("pc contexto"), "En tu Mac, con los números de la sección «etapas» de la muestra.")},
        {"id": "oom", "pregunta": "Cuando llega el OOM, ¿faltaba memoria o estaba en pedazos?",
         "formula": "fuera de PyTorch = total − libre − lo de tus tensores − lo reservado sin usar; es fragmentación si lo reservado sin usar alcanzaba para lo pedido",
         "ref": {"cuenta": f"el OOM de la muestra en batch {OOMB}: pidió {O_PED} MiB con {O_LIB} libres, {O_PT} de tensores y {O_SU} reservados sin usar", "valor": f"fuera de PyTorch: {O_FU} MiB; {O_SU} < {O_PED}: no cabe"},
         "taller": {"cuenta": "el mensaje de muestra «fragmentado»", "valor": f"{F_SU} MiB reservados sin usar ≥ {F_PED} pedidos: fragmentación"},
         "decide": "Si no cabe, se baja el batch (o se ahorra memoria en la estación 4). Si es fragmentación, primero <code>PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True</code>.",
         "conceptos": ["oom", "fragmentacion"], "confirma": "Paso 6: <code>oom.py</code> con la medición y con <code>--muestra fragmentado</code>."},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("vram", "VRAM", "video RAM, GPU memory",
      "La memoria propia de la GPU, aparte de la RAM de la computadora. Todo lo que la GPU calcula tiene que estar ahí: pesos, fotos, resultados. La RTX 2060 de laptop trae 6 GB.",
      "Como la mesa de trabajo de un carpintero: lo que no cabe en la mesa, no se trabaja, aunque haya bodega.",
      "Es el límite duro de una GPU de casa: si no cabe, no corre (o corre en la CPU, decenas de veces más lento).",
      "Sumar la RAM de la laptop: la GPU no usa los 16 GB de la computadora para entrenar."),
    c("fp32", "FP32: 4 bytes por número", "32-bit floating point, float32",
      "La forma de omisión de guardar un número con decimales en PyTorch: 32 bits = 4 bytes. Un parámetro, un gradiente o un pixel de una activación en FP32 ocupa 4 bytes.",
      "Como escribir cada cantidad con 7 cifras significativas: alcanza para casi todo, pero ocupa su lugar.",
      "Por eso la cuenta es «cuántos números × 4». En FP16 o BF16 son 2 bytes (estación 4).",
      "Confundir MB con MiB: PyTorch y nvidia-smi cuentan en MiB (1,048,576 bytes), no en millones."),
    c("gradiente", "Gradiente", "gradient (.grad)",
      "Para cada parámetro, cuánto y hacia dónde moverlo para que la pérdida baje. Lo calcula el backward (la pasada de regreso, de la pérdida a la primera capa) y lo deja en .grad: un número por parámetro.",
      "Como la nota que le deja el maestro a cada respuesta: «súbele un poco», «bájale mucho».",
      "Al entrenar, los gradientes ocupan lo mismo que el modelo; al inferir, no existen.",
      "Olvidar que los gradientes siguen en la GPU entre un paso y otro, hasta el siguiente zero_grad."),
    c("estados-optimizador", "Estados del optimizador", "optimizer states (AdamW exp_avg, exp_avg_sq)",
      "Lo que el optimizador recuerda de un paso a otro. AdamW guarda 2 números por parámetro: el promedio del gradiente y el de su cuadrado. SGD sin momentum, ninguno; con momentum, 1.",
      "Como un entrenador que lleva una libreta por jugador con su promedio de la temporada.",
      "Con AdamW pesan el doble que el modelo: el entrenamiento cuesta 16 bytes por parámetro antes de ver una foto.",
      "Creer que el optimizador «no ocupa»: cambiar de AdamW a SGD cambia cientos de MiB."),
    c("buffers", "Buffers de BatchNorm", "buffers (running_mean, running_var)",
      "Números que viven en el modelo y se guardan con él, pero no se entrenan: el promedio y la varianza de cada canal que lleva BatchNorm. No tienen gradiente ni estado del optimizador.",
      "Como el cuentakilómetros de un coche: viaja con él, cambia, pero nadie lo ajusta a mano.",
      "Entran en los pesos (0.2 MiB en la ResNet-50), no en lo que se multiplica por 4.",
      "Contarlos como parámetros: <code>model.parameters()</code> no los trae; <code>model.buffers()</code> sí."),
    c("activaciones", "Activaciones guardadas", "saved activations, saved tensors for backward",
      "Lo que cada capa calcula en el forward (la pasada de ida: entra la foto, sale la predicción) y deja guardado porque el backward lo necesita para su gradiente. Se guarda por cada foto: crece con el batch.",
      "Como las hojas de cálculo de un examen: para revisar cada paso al final, hay que guardar cada paso.",
      "Es el bloque más grande al entrenar y el único que crece con el batch: decide qué batch cabe.",
      "Contar solo las salidas de las convoluciones: en la ResNet-50, BatchNorm y ReLU guardan el 97 %."),
    c("batch", "Batch", "batch size",
      "Cuántas fotos pasan juntas por la red en un paso. La memoria de las activaciones se multiplica por el batch; lo demás (pesos, gradientes, optimizador) no.",
      "Como cuántas charolas metes al horno a la vez: más charolas, mismo horno, más espacio.",
      "El batch es lo único que se ajusta para que el entrenamiento quepa sin cambiar el modelo.",
      "Pensar que el batch más grande que cabe es el mejor: también cambia cómo aprende (estación 4)."),
    c("inference-mode", "inference_mode y eval()", "torch.inference_mode(), model.eval()",
      "inference_mode apaga autograd (lo que anota el forward para calcular gradientes): nada se guarda para un backward. model.eval() es otra cosa: cambia BatchNorm y Dropout, pero sigue guardando todo.",
      "Como copiar un examen a pluma (sin borrador) o a lápiz con todas las cuentas: eval() solo cambia la letra.",
      "Sin inference_mode, la inferencia ocupa casi lo que el entrenamiento: un servidor atiende un batch 10 veces menor.",
      "Creer que <code>model.eval()</code> basta para servir el modelo."),
    c("contexto-cuda", "Contexto de CUDA", "CUDA context",
      "Lo que el driver y las librerías (runtime de CUDA, cuBLAS, cuDNN) apartan en la GPU para tu proceso. No es de PyTorch: torch.cuda no lo cuenta, pero ocupa VRAM.",
      "Como el espacio que ocupa la caja de herramientas en la mesa: no es tu trabajo, pero ahí está.",
      "Son cientos de MiB en una GPU de 6 GB: si la cuenta no lo incluye, promete un batch que no cabe.",
      "Medirlo justo al crear el contexto y creer que no cambia: crece cuando se usan cuDNN y cuBLAS."),
    c("allocator", "allocated contra reserved", "caching allocator, memory_allocated, memory_reserved",
      "PyTorch pide VRAM en bloques y no la devuelve al terminar un tensor: la guarda para el siguiente. memory_allocated es lo de tus tensores; memory_reserved, todo lo que apartó.",
      "Como un restaurante que aparta mesas para clientes que vienen: ocupadas (allocated) y apartadas (reserved).",
      "max_memory_allocated es el pico de tus tensores: lo que se compara con la cuenta. reserved es lo que ve el resto.",
      "Ver lo apartado en nvidia-smi y creer que hay una fuga: es la caché de PyTorch, a propósito."),
    c("nvidia-smi-usado", "Lo que ve nvidia-smi", "nvidia-smi memory.used",
      "nvidia-smi dice la VRAM usada por todos: Windows, el contexto de CUDA de cada proceso y lo que PyTorch reservó. No distingue lo que tus tensores usan de lo apartado.",
      "Como la báscula de la entrada: pesa el camión completo, no sabe qué es carga y qué es el camión.",
      "Restando lo de Windows y lo reservado por PyTorch, sale lo de fuera: el contexto de CUDA.",
      "Comparar nvidia-smi con memory_allocated y concluir que la cuenta está mal."),
    c("windows-gpu", "Lo que ya usa Windows", "WDDM, Desktop Window Manager",
      "En Windows, la GPU la comparten todos: el escritorio, el navegador, un video. Lo que ya usan sale de la misma VRAM que tu entrenamiento, aunque corras dentro de WSL.",
      "Como una cocina compartida: si alguien dejó ollas en la estufa, a ti te quedan menos hornillas.",
      "Cambia de un momento a otro: un video abierto puede tomar casi 1 GB y el batch que cabía ya no cabe.",
      "Medir con el navegador abierto y tomar ese número como fijo."),
    c("margen", "Margen", "headroom, safety margin",
      "Lo que se suma a la cuenta por lo que no se cuenta uno por uno: tensores temporales del backward, el espacio de trabajo de cuDNN y el redondeo del allocator. Aquí, 15 % (un supuesto).",
      "Como pedir 15 % más de material de lo que dice el plano: siempre hay cortes y desperdicio.",
      "La cuenta cuenta lo guardado; el pico real es un poco mayor. Sin margen, el batch predicho termina en OOM.",
      "Subir el margen hasta que «cuadre»: si la cuenta falla por más que el margen, le falta un bloque."),
    c("oom", "OOM", "CUDA out of memory, torch.OutOfMemoryError",
      "El error cuando PyTorch pide VRAM y no hay. El mensaje dice cuánto pidió, cuánto había libre, cuánto ocupan tus tensores y cuánto está reservado sin usar.",
      "Como querer estacionarte y que el letrero diga «lleno»: y además cuántos lugares hay, cuántos ocupas tú y cuántos apartaste.",
      "Leído completo, dice si faltó memoria o si estaba en pedazos; y dónde está el límite de tu GPU.",
      "Leer solo la primera línea y bajar el batch a la mitad «por si acaso»."),
    c("fragmentacion", "Fragmentación y expandable_segments", "memory fragmentation, PYTORCH_CUDA_ALLOC_CONF",
      "Cuando hay memoria reservada libre pero en pedazos más chicos que lo que se pide. expandable_segments:True deja que PyTorch agrande sus bloques en vez de pedir otros nuevos.",
      "Como un librero con huecos de 10 cm por todos lados: suman un metro, pero no cabe un libro de 30.",
      "Si el OOM dice mucho reservado sin usar, el arreglo es una variable de entorno, no un batch más chico.",
      "Prender expandable_segments sin leer el OOM: si no cabe, no cabe."),
    c("huella", "Huella (sha256)", "SHA-256 hash, fingerprint",
      "Un número de 64 caracteres que sale de los bytes de un archivo: si cambia un byte, cambia toda. Guardarla dice de qué archivo salió un resultado.",
      "Como el número de serie de un billete.",
      "comparacion.json guarda las huellas de la medición, del modelo y de la predicción: si llega una medición nueva y nadie compara otra vez, se nota.",
      "Comparar por fecha o por nombre: la medición nueva se llama igual que la vieja."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene dos mitades. <b>Para la laptop</b>: <code>laptop/medir.sh</code>, que corre en Ubuntu (WSL) lanzado desde tu Mac por SSH, y <code>laptop/medir.py</code>, la medición, que corre dentro del contenedor de PyTorch con la GPU. "
               "<b>Para tu Mac</b>: lo que escribes en <code>pipeline/</code>, un venv con PyTorch para CPU (la cuenta cuenta con la red de verdad) y 10 <b>muestras</b> (3 fichas, 3 mediciones y 4 mensajes de OOM) con la forma exacta de las reales: no son de ninguna laptop. "
               "En <code>entrada/</code>, la ficha y la medición de muestra del laboratorio, para que todo el Guiado corra antes de tocar tu laptop.",
    "trae": [
        {"que": "laptop/medir.sh", "detalle": "Anota nvidia-smi de Windows (<code>nvidia-smi.exe</code>) y de WSL, baja la imagen <code>pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime</code> la primera vez (≈ 3.3 GB comprimida), corre <code>medir.py</code> con <code>--gpus all</code> y el kit montado en <code>/kit</code> (solo lectura), y deja <code>~/dojo/vram/medicion-cruda.txt</code>. No instala nada fuera de Docker."},
        {"que": "laptop/medir.py", "detalle": "En el contenedor: el contexto de CUDA, el modelo, la inferencia por batch (con <code>torch.inference_mode()</code>) y el entrenamiento por batch con AdamW (2 pasos por batch; se anota el segundo, cuando ya existen los estados del optimizador) hasta el primer OOM. Por fila: allocated, max allocated, reserved, max reserved y lo usado según nvidia-smi. <code>--ensayo</code> recorre el mismo camino en la CPU de tu Mac, sin medir nada."},
        {"que": "caso.env", "detalle": "El modelo (resnet50, 224, 13 clases), los 4 bytes de FP32, el optimizador (adamw), los supuestos (Windows 300 MiB, contexto 400 MiB, margen 15 %, 512 MiB libres al recomendar, tolerancia 20 %) y las escaleras de batches."},
        {"que": "mundo/muestras/", "detalle": "3 fichas (la RTX 2060 del laboratorio, una GTX 1660 Ti y una RTX 2050 de 4 GB), 3 mediciones (el laboratorio, el laboratorio con un video abierto y la RTX 2050) y 4 mensajes de OOM (no cabe, fragmentado, con la memoria del proceso y un error que no es OOM). Escritas por el kit."},
        {"que": "verificar.py y romper.py", "detalle": "Los 9 checks (de <code>mundo</code> a <code>listo</code>) y las 6 fallas: el contexto en cero, el optimizador equivocado, la inferencia sin inference_mode, una medición cortada, la ficha de otra laptop y una medición nueva sin comparar."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/presupuesto.py", "hace": "Pasos 1 y 3: los bloques estáticos, los bloques por batch, el batch máximo y prediccion.json."},
        {"archivo": "pipeline/contar.py", "hace": "Paso 2: los parámetros y buffers, las activaciones que cada foto deja guardadas (por tipo de capa) y el pico de la inferencia → modelo.json."},
        {"archivo": "pipeline/comparar.py", "hace": "Paso 5: la medición en tablas; el contexto, lo de fuera de PyTorch, el error de la cuenta, el batch recalculado y el recomendado → comparacion.json."},
        {"archivo": "pipeline/oom.py", "hace": "Paso 6: el mensaje del OOM en números y su causa: no cabe o fragmentación."},
    ],
    "requisitos": [
        "Una Mac con Python 3.11 o más nuevo (se probó con 3.14.3) y ≈ 1 GB libre: el venv con PyTorch 2.15.0 para CPU queda en ≈ 820 MB",
        "Para medir (pasos 4 a 7): la laptop de la estación 2 (Docker Engine en WSL con el NVIDIA Container Toolkit, <code>ssh laptop-dojo</code> desde tu Mac), conectada a la corriente, con ≈ 9 GB libres en WSL para la imagen",
        "Internet: en la Mac, PyTorch (≈ 1 a 3 min); en la laptop, la imagen de PyTorch la primera vez (≈ 3.3 GB comprimida)",
    ],
    "sustituciones": [
        {"nube": "La medición de tu laptop", "local": "Las MUESTRAS del laboratorio en entrada/, hasta que traigas la tuya", "diferencia": "Tienen la forma exacta de una captura real, pero sus números los escribió el kit: la predicción, la comparación y el OOM lo dicen («MUESTRA del kit») hasta que pongas la tuya."},
        {"nube": "Contar las activaciones en la GPU", "local": "Contarlas con PyTorch en la CPU de tu Mac", "diferencia": "Lo que se guarda para el backward depende de la red, no del aparato: la cuenta en CPU sirve para la GPU. Lo que no se ve en la CPU (el contexto de CUDA, los temporales de cuDNN) es lo que cubren el supuesto y el margen, y lo que dice la medición."},
        {"nube": "Una GPU de 6 GB", "local": "Una de 4 GB (la ficha de muestra de la RTX 2050), u 8 GB", "diferencia": "La misma cuenta con otra VRAM: en 4 GB la cuenta da batch 31 al entrenar. Con menos de 16, la estación 4 tendrá que ahorrar memoria."},
    ],
    "arranque": "unzip gpu-casa-vram.zip && cd gpu-casa-vram\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\ncp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # tu ficha de la estación 1, si ya la tienes\npython verificar.py mundo scripts entrada",
    "python": "python",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Un venv con PyTorch 2.15.0 para CPU, las 10 muestras, los scripts de la laptop sanos y la ficha y la medición del laboratorio en entrada/.",
    conceptos=["vram"],
    explica="La cuenta corre en tu Mac, con PyTorch de verdad: para saber cuánto guarda la red se corre la red. Por eso esta estación sí lleva paquetes: un <b>venv</b> (una carpeta con su propio Python y sus paquetes, sin tocar el del sistema) con PyTorch y torchvision para CPU. "
            "<code>verificar.py mundo scripts entrada</code> revisa el venv, las muestras y <code>caso.env</code>; que <code>medir.sh</code> tenga saltos de Linux y la imagen fija; que <code>medir.py</code> haga la inferencia sin autograd; y que la ficha y la medición de <code>entrada/</code> sean de la misma tarjeta. "
            "Si ya hiciste la estación 1, copia tu <code>equipo.json</code>. Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython --version\npython -c \"import torch, torchvision; print('torch', torch.__version__, '· torchvision', torchvision.__version__, '· CUDA en esta Mac:', torch.cuda.is_available())\"",
            L("p0 python"), "En tu Mac (≈ 1 a 3 min la primera vez). Desde aquí, todo con el venv activo: <code>python</code>, no <code>python3</code>. «CUDA en esta Mac: False» es lo esperado."),
        cmd("find . -path ./.venv -prune -o -path ./.taller -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts entrada", L("p0 verificar")),
        cmd(f"{V} estaticos contar prediccion comparar oom listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada."),
    ],
    verifica="<code>verificar.py mundo scripts entrada</code> en verde: PyTorch 2.15.0 en el venv, las 10 muestras, <code>caso.env</code> del laboratorio, los scripts de la laptop sanos y la ficha y la medición de la misma tarjeta (si son muestras, lo dice).",
    ojo="Si <code>mundo</code> dice que no encuentra torch, el venv no está activo: <code>source .venv/bin/activate</code> (el prompt empieza con <code>(.venv)</code>). Y si <code>pip</code> dice que no encuentra <code>torchvision==0.29.2</code>: esa versión excluye Python 3.14.1 (lo dice su página de PyPI); crea el venv con otro Python (3.11 a 3.14, menos el 3.14.1).",
))

G.append(dict(n=1, id="estaticos", titulo="Lo que ocupa el modelo antes de la primera foto",
    objetivo="estaticos(): los pesos, los gradientes y los estados del optimizador en bytes, según el modo y el optimizador.",
    conceptos=["vram", "fp32", "gradiente", "estados-optimizador", "buffers"],
    explica="La <b>VRAM</b> es la memoria de la GPU: todo lo que calcula tiene que estar ahí. Lo primero que ocupa es el modelo, y eso no depende de cuántas fotos pasen. "
            "Cada parámetro es un número en <b>FP32</b>: 4 bytes. Al inferir, eso es todo: los pesos, más los <b>buffers</b> de BatchNorm (el promedio y la varianza de cada canal, que viajan con el modelo pero no se entrenan). "
            "Al entrenar se suman dos bloques del mismo tamaño que los pesos, o más: el <b>gradiente</b> de cada parámetro (cuánto moverlo) y los <b>estados del optimizador</b>: AdamW recuerda dos números por parámetro; SGD con momentum, uno; sin momentum, ninguno. "
            "Con AdamW: 4 + 4 + 8 = 16 bytes por parámetro.",
    codigo=[{"lang": "python", "path": "pipeline/presupuesto.py", "code": funciones("pipeline/presupuesto.py", ["estaticos"]),
             "nota": "Solo esta función; el archivo completo, en el paso 3. <code>ESTADOS</code> viene hecha: cuántos números guarda cada optimizador por parámetro."}],
    comandos=[
        cmd(PY("p1 estaticos"), L("p1 estaticos"), "En tu Mac. La última línea es a propósito: un optimizador que no conoce es un error, no un cero."),
        cmd(f"{V} estaticos", L("p1 verificar")),
    ],
    verifica="<code>verificar.py estaticos</code> en verde: los tres bloques por modo y por optimizador, los buffers solo en los pesos, y un modo u optimizador desconocido rechazado.",
    ojo="Los buffers van en los pesos, una sola vez: no tienen gradiente ni estado del optimizador. Y los gradientes y el optimizador valen cero al inferir, no «no aplica».",
    en_pagina={"conceptos": ["vram", "fp32", "gradiente", "estados-optimizador", "buffers"], "precalculos": ["pesos"]}))

G.append(dict(n=2, id="contar", titulo="Contar en tu Mac: parámetros y activaciones",
    objetivo="contar.py: los parámetros y buffers de la ResNet-50 del caso, las activaciones que cada foto deja guardadas (por tipo de capa) y el pico de la inferencia → modelo.json.",
    conceptos=["activaciones", "batch"],
    explica="El bloque grande no es el modelo: son las <b>activaciones guardadas</b>. En el forward, cada capa calcula su salida; las que la necesitan para su gradiente la dejan guardada hasta el backward. Eso es por cada foto del <b>batch</b> (cuántas fotos pasan juntas): crece con él. "
            "Contarlas a mano en 50+ capas es lento y fácil de errar; PyTorch dice exactamente qué guarda con <code>torch.autograd.graph.saved_tensors_hooks</code>: un gancho que ve cada tensor que autograd se queda. "
            "<code>contar.py</code> corre la red en la CPU con batch 1 y 2 y resta (así salen solo las cosas que crecen con el batch), no cuenta los pesos (también se «guardan», pero ya están contados) ni dos veces el mismo tensor, y anota de qué tipo de capa vino cada uno. "
            "Para la inferencia cuenta otra cosa: el <b>pico</b>, el momento en que más memoria hay viva a la vez, porque ahí cada capa suelta la anterior.",
    codigo=[archivo("pipeline/contar.py", "python", "Completo. <code>construir()</code> y <code>main()</code> vienen hechas.")],
    comandos=[
        cmd("python pipeline/contar.py", L("p2 contar"), "En tu Mac (≈ 2 s). Escribe <code>modelo.json</code>."),
        cmd("python -c \"import json; d = json.load(open('modelo.json')); print(json.dumps({k: d[k] for k in ('parametros', 'buffers_bytes', 'activaciones_por_imagen', 'pico_inferencia_por_imagen', 'pico_inferencia_capa')}, indent=1))\"", L("p2 modelo")),
        cmd(f"{V} contar", L("p2 verificar")),
    ],
    verifica=f"<code>verificar.py contar</code> en verde: {PARAMS} parámetros exactos, las activaciones y el pico dentro del 1 % de la cuenta de referencia, BatchNorm como el tipo que más guarda, y <code>modelo.json</code> al día.",
    ojo="Si te da el doble, contaste un tensor dos veces (ReLU con <code>inplace=True</code> guarda el mismo que su BatchNorm le pasó: mismo almacenamiento). Si te da ≈ 90 MiB más, contaste los pesos.",
    en_pagina={"conceptos": ["activaciones", "batch"], "precalculos": ["activaciones"]}))

G.append(dict(n=3, id="prediccion", titulo="La predicción: bloque por bloque y el batch máximo",
    objetivo="bloques(), batch_maximo() y prediccion(): la memoria de cada batch, sumando lo de Windows, el contexto de CUDA y el margen; el batch más grande que cabe.",
    conceptos=["margen", "batch"],
    explica="Con <code>modelo.json</code> y los estáticos, cada batch es una suma: lo que ya usa Windows, el contexto de CUDA (los dos, supuestos de <code>caso.env</code> hasta medir), pesos, gradientes, optimizador, activaciones por foto × batch, y un <b>margen</b> de 15 % sobre lo de PyTorch, por lo que no se cuenta uno por uno (temporales del backward, el espacio de trabajo de cuDNN, el redondeo de la memoria). "
            "El <b>batch máximo</b> es el más grande cuya suma no pasa la VRAM de tu ficha. Al inferir no hay gradientes ni optimizador, y las activaciones son solo el pico: por eso cabe ≈ 10 veces más. "
            "<code>prediccion.json</code> guarda los supuestos que usó y las huellas de <code>modelo.json</code> y de la ficha.",
    codigo=[archivo("pipeline/presupuesto.py", "python", "Completo. <code>markdown()</code> y <code>main()</code> vienen hechas.")],
    comandos=[
        cmd("python pipeline/presupuesto.py", L("p3 presupuesto"), "En tu Mac. Con la ficha de muestra del laboratorio: dice «MUESTRA»."),
        cmd("python pipeline/presupuesto.py --muestra victus15-rtx2050 | grep \"^## \"", L("p3 victus"), "La misma cuenta en una RTX 2050 de 4 GB."),
        cmd(f"{V} prediccion", L("p3 verificar")),
    ],
    verifica="<code>verificar.py prediccion</code> en verde: el batch máximo de las dos fichas contra una cuenta independiente, los bloques del batch 32, y <code>prediccion.json</code> al día con sus huellas.",
    ojo="El total se suma sin redondear: si sumas los bloques ya redondeados a 1 decimal, un batch en el borde puede caber o no caber por una décima.",
    en_pagina={"conceptos": ["margen"], "precalculos": ["batch", "inferencia"]}))

G.append(dict(n=4, id="medir", titulo="En la laptop: medir hasta el OOM",
    objetivo="medir.sh en la laptop, desde tu Mac: el contexto, el modelo, la inferencia y el entrenamiento por batch hasta el primer OOM, y la captura de vuelta en entrada/.",
    conceptos=["inference-mode", "contexto-cuda", "windows-gpu"],
    explica="La medición la hace un script del kit. <code>medir.sh</code> corre en Ubuntu de la laptop y lo lanzas desde tu Mac por SSH: anota cuánta VRAM ya usa <b>Windows</b> (el escritorio, el navegador: la GPU se comparte, aunque corras en WSL), corre <code>medir.py</code> en el contenedor de PyTorch y deja una captura. "
            "<code>medir.py</code> va por etapas: primero crea el <b>contexto de CUDA</b> (lo que el driver y las librerías apartan para el proceso, que PyTorch no cuenta) y anota; luego sube el modelo; luego la inferencia por batch, dentro de <code>torch.inference_mode()</code> (sin eso, autograd guarda todo, aunque hayas hecho <code>model.eval()</code>); y luego el entrenamiento por batch, 2 pasos cada uno, hasta que la GPU se llena. Ese OOM es a propósito: dice dónde está el límite. "
            "Antes de medir, cierra en Windows lo que use la GPU. Las salidas de la laptop no están en esta página hasta la primera corrida: nada de lo que sale de tu equipo se inventa.",
    codigo=[archivo("laptop/medir.py", "python", "Viene en el kit. Corre dentro del contenedor; en tu Mac, solo con <code>--ensayo</code>.", base=KIT)],
    comandos=[
        cmd("python laptop/medir.py --ensayo --caso caso.env", L2("p4 ensayo"),
            f"En tu Mac: el mismo camino en la CPU, para ver la forma de la captura. Todos los números de memoria son 0 y el OOM es fingido (en el 24): lo dice. Los ms sí son reales, de la CPU (el batch 1 tardó {ENSAYO_MS} ms)."),
        cmd("bash -n laptop/medir.sh && echo \"laptop/medir.sh: sintaxis ok\"\ngrep -n \"^IMAGEN=\\|docker run\\|nvidia-smi\" laptop/medir.sh", L("p4 bash"), "Qué corre en la laptop y con qué imagen."),
        laptop("m4 copiar", "ssh laptop-dojo 'mkdir -p ~/dojo/vram'\nscp -r laptop caso.env laptop-dojo:~/dojo/vram/",
               "En tu Mac, desde la carpeta del kit. Lo que deberías ver: los dos archivos de <code>laptop/</code> y <code>caso.env</code> copiados, sin errores."),
        laptop("m4 medir", "caffeinate -i ssh laptop-dojo 'bash ~/dojo/vram/laptop/medir.sh'",
               f"En tu Mac (manda a la laptop). La primera vez baja la imagen (≈ 3.3 GB: de 5 a 30 min según tu internet); después ≈ 2 min. Lo que deberías ver (según la cuenta del paso 3, no medido): las secciones de la captura, el entrenamiento subiendo hasta un batch cercano a {B6}, y la sección <code>### oom</code> con «CUDA out of memory». <code>caffeinate -i</code> evita que la Mac se duerma a la mitad: si se duerme, la sesión de SSH se corta y la captura queda sin <code>### fin</code>."),
        laptop("m4 traer", "mkdir -p entrada/anteriores && mv entrada/medicion-cruda.txt entrada/anteriores/medicion-cruda-muestra.txt\nscp laptop-dojo:~/dojo/vram/medicion-cruda.txt entrada/\ngrep -n \"^### \" entrada/medicion-cruda.txt",
               "En tu Mac. La muestra queda en <code>entrada/anteriores/</code>. Lo que deberías ver: las 10 secciones, de <code>### windows</code> a <code>### fin</code>; si falta <code>### fin</code>, se cortó."),
        cmd(f"{V} scripts", L("p4 verificar")),
    ],
    verifica="La captura de tu laptop en <code>entrada/medicion-cruda.txt</code>, completa (termina en <code>### fin</code>), y <code>verificar.py scripts entrada</code> en verde: dice «tu laptop» en vez de «MUESTRA».",
    ojo="Si <code>docker run</code> dice «could not select device driver», es la estación 2 (el Toolkit). Si dice que el driver es muy viejo para CUDA 13.2, actualiza el de Windows a la rama 580 o más. Y si el OOM no llega (la escalera termina en 128), tu GPU tiene más de 12 GB: no pasa con una de laptop de 2020.",
    en_pagina={"conceptos": ["inference-mode", "contexto-cuda", "windows-gpu"]}))

G.append(dict(n=5, id="comparar", titulo="La cuenta contra lo medido",
    objetivo="smi(), tabla(), medicion() y comparar(): la captura en tablas; lo de Windows, el contexto, el error de la cuenta por batch, el batch recalculado y el recomendado.",
    conceptos=["allocator", "nvidia-smi-usado", "contexto-cuda"],
    explica="Tres números distintos, y cada uno dice otra cosa. <code>memory_allocated</code> es lo que ocupan tus tensores; <code>max_memory_allocated</code>, su pico: eso es lo que se compara con la cuenta. "
            "<code>memory_reserved</code> es lo que PyTorch apartó: su <b>caching allocator</b> no devuelve la memoria al terminar un tensor, la guarda para el siguiente (pedirla otra vez al driver es lento). "
            "Y <b>nvidia-smi</b> ve lo usado por todos: Windows, el contexto de CUDA y lo reservado por PyTorch. Restando, sale lo que no es de PyTorch: en la etapa «contexto», el contexto de CUDA. "
            "<code>comparar()</code> pone la cuenta (sin margen) junto al pico medido, recalcula el batch máximo con lo de Windows y el contexto medidos en vez de los supuestos, y recomienda el batch medido más grande que deja libres al menos 512 MiB.",
    codigo=[archivo("pipeline/comparar.py", "python", "Completo. <code>markdown()</code> y <code>main()</code> vienen hechas.")],
    comandos=[
        cmd("grep -n \"^### \" entrada/medicion-cruda.txt", L("p5 secciones"), "Con la muestra; con tu captura, lo mismo."),
        cmd("sed -n '/^### windows$/,/^### wsl/p' entrada/medicion-cruda.txt | sed '$d'\nsed -n '/^### etapas/,/^### inferencia/p' entrada/medicion-cruda.txt | sed '$d'", L2("p5 etapas"), "Lo que ya usaba Windows y las dos primeras etapas."),
        cmd("python pipeline/comparar.py", L("p5 comparar"), "En tu Mac, con la muestra del laboratorio."),
        cmd("python pipeline/comparar.py --muestra laboratorio-con-video | grep \"^- \"", L("p5 video"), "La misma laptop con un video abierto en el navegador."),
        cmd("python pipeline/comparar.py --muestra victus15-rtx2050 | grep \"^- \"", L("p5 victus"), "Una RTX 2050 de 4 GB."),
        cmd("python pipeline/presupuesto.py && python pipeline/comparar.py", de_laptop("m5 comparar"), "En tu Mac, con tu ficha y tu captura en <code>entrada/</code>: tu predicción contra tu laptop."),
        cmd(f"{V} comparar", L("p5 verificar")),
    ],
    verifica="<code>verificar.py comparar</code> en verde: las 3 mediciones de muestra dan lo esperado (lo de Windows, el contexto, el batch medido, el recomendado), la cuenta dentro de la tolerancia, y el ensayo de la CPU rechazado.",
    ojo=f"Con la muestra, la cuenta queda {ERR48} % abajo del pico medido en batch 48 y {ERR1} % en batch 1: es lo que cubre el margen. Si con tu captura pasa de 20 %, a la cuenta le falta (o le sobra) un bloque entero: no subas el margen.",
    en_pagina={"conceptos": ["allocator", "nvidia-smi-usado"], "precalculos": ["contexto"]}))

G.append(dict(n=6, id="oom", titulo="El OOM a propósito, leído",
    objetivo="a_mib(), leer() y explicar(): el mensaje del OOM en números, lo que no es de PyTorch, y si fue «no cabe» o fragmentación.",
    conceptos=["oom", "fragmentacion"],
    explica="Un <b>OOM</b> no es solo «no cupo». El mensaje de PyTorch dice cuánto pidió, cuánta VRAM tiene la GPU y cuánta estaba libre, cuánto ocupan tus tensores y cuánto tiene apartado el allocator sin usar. Con eso se sabe dos cosas. "
            "Cuánto ocupa lo que <b>no</b> es tu PyTorch (Windows, el contexto de CUDA, otros programas): el total menos todo lo demás. Y la causa: si lo apartado sin usar alcanzaba para lo pedido, sí había memoria, pero en pedazos: <b>fragmentación</b>, y el arreglo es <code>PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True</code>. Si no alcanzaba, no cabe: se baja el batch. "
            "PyTorch escribe los tamaños en potencias de 2: 1 GiB = 1,024 MiB. La línea «this process has … in use» puede no venir: la saca de NVML, y en WSL o en un contenedor puede faltar.",
    codigo=[archivo("pipeline/oom.py", "python", "Completo. <code>mensaje_de()</code> y <code>main()</code> vienen hechas.")],
    comandos=[
        cmd("sed -n '/^### oom/,/^### windows-despues/p' entrada/medicion-cruda.txt | sed '$d' | fold -w 120", L2("p6 mensaje"), "El OOM de la muestra, completo."),
        cmd("python pipeline/oom.py", L("p6 oom")),
        cmd("python pipeline/oom.py --muestra fragmentado", L("p6 fragmentado")),
        cmd("python pipeline/oom.py --muestra con-proceso", L("p6 con-proceso"), "Con la línea de NVML: cuánto usa el proceso entero, contexto incluido."),
        cmd("python pipeline/oom.py --muestra no-es-oom", L("p6 no-es-oom"), "Otro error de CUDA no es un OOM: se rechaza."),
        cmd("python pipeline/oom.py", de_laptop("m6 oom"), "En tu Mac, con tu captura: el OOM de tu laptop."),
        cmd(f"{V} oom", L("p6 verificar")),
    ],
    verifica="<code>verificar.py oom</code> en verde: las unidades (bytes, KiB, MiB, GiB), los 3 mensajes de muestra con su causa, y un error de CUDA que no es OOM, rechazado.",
    ojo="Que el mensaje sugiera expandable_segments no quiere decir que sea fragmentación: PyTorch lo pone siempre. Lo dice la cuenta: lo reservado sin usar contra lo pedido.",
    en_pagina={"conceptos": ["oom", "fragmentacion"], "precalculos": ["oom"]}))

G.append(dict(n=7, id="listo", titulo="El batch para la estación 4: todo de la misma entrada",
    objetivo="modelo.json, prediccion.json y comparacion.json salidos de lo que hay hoy en entrada/, con sus huellas, y los 9 checks en verde.",
    conceptos=["huella", "windows-gpu"],
    explica="El último check junta todo: que <code>prediccion.json</code> salga de tu <code>modelo.json</code> y tu ficha, y <code>comparacion.json</code> de la medición que hay hoy en <code>entrada/</code> (por sus <b>huellas</b>), y que digan lo mismo que tu código diría hoy. "
            f"Con tu captura, <code>comparacion.md</code> es la hoja que se lleva a la estación 4: el batch recomendado y por qué. Con la muestra: {RECOM}. Con un video abierto en Windows, la misma laptop bajaba a {REC_V}: lo de Windows cambia, por eso se deja libre un margen.",
    codigo=[],
    comandos=[
        cmd("shasum -a 256 entrada/medicion-cruda.txt modelo.json prediccion.json | cut -c1-16,65-\npython -c \"import json; print(json.dumps(json.load(open('comparacion.json'))['huellas'], indent=1))\" | cut -c1-40", L("p7 huellas"), "Las mismas huellas en los archivos y en <code>comparacion.json</code>."),
        cmd(f"{V}", de_laptop("m7 verificar"), "En tu Mac, con tu ficha y tu captura en <code>entrada/</code>: los 9 checks y <code>listo</code> diciendo «tu laptop»."),
        cmd(f"{V}", L("final verificar"), "Con las MUESTRAS en entrada/: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> en verde con tu captura: <code>listo</code> dice «tu laptop», lo predicho, lo medido, el OOM y el batch para la estación 4.",
    ojo="Si cambias <code>caso.env</code> o traes otra captura, se rehace en orden: <code>contar.py</code> (si cambió el modelo), <code>presupuesto.py</code>, <code>comparar.py</code>. Las capturas viejas no se borran: van a <code>entrada/anteriores/</code>.",
    en_pagina={"conceptos": ["huella"]}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tu captura, <code>caso.env</code> y los scripts de la laptop no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu laptop, de la cuenta de la Mac o de una muestra, y dicho cuál: una muestra no es tu laptop.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: el venv con PyTorch 2.15.0, las muestras y caso.env del laboratorio.", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts de la laptop sanos: medir.sh con la imagen fija, medir.py con la inferencia sin autograd.", "check": "scripts"},
        {"n": 3, "objetivo": "La ficha y la medición en entrada/, completas y de la misma tarjeta (las muestras o las tuyas, y se sabe cuáles).", "check": "entrada"},
        {"n": 4, "objetivo": "Los bloques estáticos por modo y por optimizador, en bytes.", "check": "estaticos", "pista": "¿Qué bloques existen al inferir? ¿Cuántos números por parámetro guarda cada optimizador?"},
        {"n": 5, "objetivo": "Los parámetros, los buffers y las activaciones por foto de la ResNet-50 del caso, contados en la CPU → modelo.json.", "check": "contar", "pista": "¿Qué tensores crecen con el batch? ¿Y cuáles son el mismo tensor guardado dos veces?"},
        {"n": 6, "objetivo": "La predicción bloque por bloque y el batch máximo de cada ficha de muestra → prediccion.json.", "check": "prediccion", "pista": "¿Qué se suma fuera de PyTorch?"},
        {"n": 7, "objetivo": "La cuenta contra las 3 mediciones de muestra: Windows, el contexto, el error, el batch recalculado y el recomendado.", "check": "comparar", "pista": "nvidia-smi, reserved y allocated: ¿qué resta da lo que no es de PyTorch?"},
        {"n": 8, "objetivo": "Los mensajes de OOM leídos: cuánto se pidió, cuánto había y la causa.", "check": "oom", "pista": "¿Qué cantidad del mensaje se compara con lo pedido?"},
        {"n": 9, "objetivo": "modelo.json, prediccion.json y comparacion.json de lo que hay hoy en entrada/, con sus huellas.", "check": "listo"},
    ],
}

# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, arreglo, confirma=None):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(confirma_code, confirma if confirma is not None else F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check):
    return num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} sintoma"))


CTX0 = F("contexto-cero confirma")
B_CTX0 = num(r"Entrenamiento · batch máximo: (\d+)", CTX0)
SGD = F("sgd confirma")
e["fallas"] = [
    falla("contexto-cero", "contexto-cuda", "prediccion",
          f"<code>prediccion.md</code> dice que cabe hasta el {B_CTX0}, y la laptop se llenó en el {OOMB}. <code>verificar.py prediccion</code> dice: {sint('contexto-cero', 'prediccion')}",
          ["la ficha trae otra VRAM", "a la cuenta le falta un bloque fuera de PyTorch", "el margen es muy chico"],
          "grep -n \"^CONTEXTO_MIB\" caso.env\npython pipeline/presupuesto.py --muestra laboratorio-rtx2060-al-dia | grep \"^## \\|^| 56 \"",
          f"<code>CONTEXTO_MIB=400</code> (el supuesto del kit) y <code>python pipeline/presupuesto.py</code>. El contexto de CUDA no es de PyTorch, pero ocupa la misma VRAM: nvidia-smi lo ve. Con tu captura, <code>comparacion.md</code> dice el tuyo (en la muestra, {CTX} MiB) y recalcula el batch con él."),
    falla("sgd", "estados-optimizador", "comparar",
          f"La cuenta del entrenamiento queda muy abajo de lo medido con batches chicos. <code>verificar.py comparar</code> dice: {sint('sgd', 'comparar')}",
          ["medir.py usó otro optimizador", "la cuenta usa un optimizador distinto al de la medición", "faltan las activaciones"],
          "grep -n \"^OPTIMIZADOR\" caso.env\ngrep -m1 \"^modelo=\" entrada/medicion-cruda.txt\npython pipeline/comparar.py --muestra laboratorio-rtx2060 | sed -n '/^## Entrenamiento/,$p' | grep \"^| 1 |\\|^| 8 |\"",
          "<code>OPTIMIZADOR=adamw</code> y <code>python pipeline/presupuesto.py && python pipeline/comparar.py</code>. AdamW guarda 2 números por parámetro (≈ 180 MiB en la ResNet-50); SGD sin momentum, ninguno. El error es más grande con batches chicos porque ahí el optimizador pesa más que las activaciones. La cuenta y la medición tienen que usar el mismo optimizador."),
    falla("sin-inference-mode", "inference-mode", "scripts",
          f"Nadie lo notaría en la Mac: la inferencia de la laptop mediría casi lo mismo que el entrenamiento. <code>verificar.py scripts</code> dice: {sint('sin-inference-mode', 'scripts')}",
          ["model.eval() ya apaga autograd", "a la inferencia le falta inference_mode (o no_grad)", "la imagen de PyTorch cambió"],
          "grep -n \"inference_mode\\|no_grad\\|modelo.eval\\|y = modelo(x)\" laptop/medir.py",
          f"De vuelta el <code>with torch.inference_mode():</code> alrededor de <code>y = modelo(x)</code> en la sección de inferencia, y medir otra vez si ya mediste así. En la CPU se ve: con <code>eval()</code> y sin inference_mode, autograd guarda {SIN_IM_MIB} MiB con una sola foto (pesos incluidos); con inference_mode, 0. <code>eval()</code> solo cambia BatchNorm y Dropout."),
    falla("cortada", "oom", "entrada",
          f"<code>comparar.py</code> da un batch medido más chico de lo esperado, o se queja. <code>verificar.py entrada</code> dice: {sint('cortada', 'entrada')}",
          ["la GPU se llenó antes", "la captura quedó a la mitad", "medir.py tuvo un error"],
          "grep -n \"^### \" entrada/medicion-cruda.txt\ntail -3 entrada/medicion-cruda.txt",
          "Traer la captura completa otra vez (<code>scp laptop-dojo:~/dojo/vram/medicion-cruda.txt entrada/</code>) o volver a medir, y <code>python pipeline/comparar.py</code>. Una captura sin <code>### fin</code> ni <code>### oom</code> no dice dónde está el límite: el último batch que alcanzó a escribir no es el último que cupo. Para que la Mac no se duerma a la mitad: <code>caffeinate -i ssh …</code>."),
    falla("ficha-4gb", "vram", "entrada",
          f"<code>prediccion.md</code> dice {B4} y la laptop aguantó {MEDIDO}. <code>verificar.py entrada</code> dice: {sint('ficha-4gb', 'entrada')}",
          ["la cuenta está mal", "la ficha es de otra laptop", "la medición es de otra laptop"],
          "grep -m2 '\"nombre\"\\|vram_mib' entrada/equipo.json\nsed -n '/^### windows$/{n;p;}' entrada/medicion-cruda.txt\nls entrada/anteriores/",
          "La ficha buena está en <code>entrada/anteriores/</code>: de vuelta a <code>entrada/equipo.json</code>, y <code>python pipeline/presupuesto.py && python pipeline/comparar.py</code>. La predicción usa la VRAM de la ficha; la medición, la de la tarjeta que corrió: tienen que ser la misma."),
    falla("medicion-vieja", "huella", "listo",
          f"<code>comparacion.md</code> recomienda {RECOM}, y <code>verificar.py listo</code> dice: {sint('medicion-vieja', 'listo')}",
          ["la medición nueva es de otra laptop", "llegó una medición nueva y nadie comparó otra vez", "comparar.py cambió"],
          "ls entrada/ entrada/anteriores/\nsed -n '/^### windows$/{n;p;}' entrada/medicion-cruda.txt\nshasum -a 256 entrada/medicion-cruda.txt | cut -c1-16\npython -c \"import json; c = json.load(open('comparacion.json')); print('comparacion.json:', c['huellas']['medicion'][:16], '· recomienda', c['recomendado'])\"",
          f"Decidir cuál medición vale y comparar otra vez: <code>python pipeline/comparar.py</code>. La nueva se midió con un video abierto: Windows ya usaba {WIN_V} MiB, el batch medido baja a {MED_V} y el recomendado a {REC_V}. Para entrenar de noche, la que se midió sin nada abierto; si la laptop va a tener otras cosas abiertas, la nueva."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "La cuenta de la memoria de la GPU antes de correr: pesos, gradientes, estados del optimizador, activaciones por foto, y lo de fuera de PyTorch.",
    "Los parámetros y las activaciones de la ResNet-50 contados con PyTorch, no a ojo: qué capas guardan qué.",
    "La medición en la laptop: lo que usa Windows, el contexto de CUDA, allocated contra reserved contra nvidia-smi, inferencia contra entrenamiento.",
    "Un OOM provocado y leído: cuánto se pidió, cuánto había, y si fue «no cabe» o fragmentación.",
    "El batch para la estación 4, con su porqué, en comparacion.md.",
]

e["repaso"] = {
    "memo": f"<b>La memoria de entrenar, en una servilleta.</b> FP32 = 4 bytes por número. Inferir: los pesos ({EST_INF} MiB en la ResNet-50 de 13 clases) y el pico de una capa por foto ({PICO} MiB). "
            f"Entrenar con AdamW: 16 bytes por parámetro ({EST_ENT} MiB) más las activaciones guardadas por foto ({ACT} MiB: BatchNorm y ReLU, casi todo). Fuera de PyTorch: lo de Windows y el contexto de CUDA (cientos de MiB). Más un margen. "
            f"En 6 GB, la cuenta da batch {B6}; la muestra midió {MEDIDO}. allocated = tus tensores; reserved = lo que apartó PyTorch; nvidia-smi = todo. Un OOM se lee: si lo reservado sin usar alcanzaba, es fragmentación.",
    "trampa": "Lo que parece cierto y no lo es: que model.eval() apaga autograd, que el optimizador no ocupa, que el contexto de CUDA es cero, que lo que muestra nvidia-smi es lo que ocupan tus tensores, que lo de Windows no cuenta porque corres en WSL, y que el OOM se arregla siempre bajando el batch.",
    "entrevista": [
        {"q": "¿Cuánta memoria pide entrenar un modelo de 25 millones de parámetros con Adam en FP32, sin contar los datos?", "a": "16 bytes por parámetro: 4 de los pesos, 4 del gradiente y 8 de los dos estados de Adam. ≈ 400 MB. Luego van las activaciones, que crecen con el batch y suelen ser el bloque más grande, y lo de fuera del framework (contexto de CUDA)."},
        {"q": "nvidia-smi dice que tu proceso usa 5 GB y torch.cuda.memory_allocated dice 3. ¿Dónde está el resto?", "a": "En la caché del caching allocator (memory_reserved: apartado pero sin tensores) y en el contexto de CUDA (driver, cuBLAS, cuDNN), que PyTorch no cuenta. No es una fuga."},
        {"q": "Tu servicio de inferencia ocupa casi lo mismo que el entrenamiento. ¿Qué revisas?", "a": "Que el forward vaya dentro de torch.inference_mode() o torch.no_grad(). model.eval() solo cambia BatchNorm y Dropout: sin desactivar autograd, cada capa guarda sus activaciones para un backward que nunca llega."},
        {"q": "Te sale un CUDA out of memory. ¿Bajas el batch?", "a": "Primero leo el mensaje: si lo reservado sin usar por PyTorch es mayor que lo que pidió, es fragmentación y pruebo expandable_segments:True. Si no, no cabe: bajo el batch, o ahorro memoria con precisión mixta, acumulación de gradientes o checkpointing de activaciones."},
        {"q": "¿Cómo eliges el batch para entrenar en una GPU de 6 GB?", "a": "Hago la cuenta (estáticos + activaciones por foto × batch + contexto + lo del sistema + margen), mido con una escalera de batches hasta el OOM, y me quedo con el más grande que deja un margen libre, porque lo que usa el sistema cambia."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/gpu-casa-vram/CLAUDE.md",
    "guiado": "content/estaciones/gpu-casa-vram/prompts/guiado.md",
    "solo": "content/estaciones/gpu-casa-vram/prompts/solo.md",
    "romper_ayuda": "content/estaciones/gpu-casa-vram/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/gpu-casa-vram/prompts/romper-solo.md",
}

(APP / "content/estaciones/gpu-casa-vram.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
