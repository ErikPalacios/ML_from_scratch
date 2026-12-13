"""Arma content/estaciones/gpu-casa-entrenar.json con las salidas reales de probar.sh y probar-fallas.sh.

    VENV=/ruta/venv bash probar.sh /ruta/a4 && VENV=/ruta/venv bash probar-fallas.sh /ruta/a4   # deja /ruta/a4.log y /ruta/a4-fallas.log
    python3 contenido.py /ruta/a4                                                               # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num(). Lo que
solo pasa en la laptop (bajar.sh y entrenar.sh por SSH, el contenedor con la GPU) va con «donde: propia» y su salida sale de
corridas/laptop.log, o queda null hasta que el dueño corra la hoja de la fase A4 (docs/plan-dojo-gpu-casa-y-borde.md).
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
KIT = SOL.parent / "gpu-casa-entrenar"
APP = SOL.parent.parent
RUTA = str(CARPETA)


def limpia(t: str) -> str:
    """Las rutas, el usuario y el nombre de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "/", "").replace(RUTA, ".").replace(str(Path.home()), "~")
    t = re.sub(r"(\| \d{4}-\d\d-\d\dT[\d:]+-\d\d:\d\d \| )\S+", r"\1tu-mac", t)   # la cabecera de cada captura: fecha | máquina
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


def L2(nombre: str, log: str = None) -> str:
    """Una sección del log que a su vez trae «### …» adentro (una captura): hasta la siguiente sección de probar.sh."""
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### (?:p\d|pc |final|antes|despues|dynamo|bf16|iconicas|etiquetas|sin-ipc|escalera-otra)|\Z)", log, re.S | re.M)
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
    if not re.search(r"^### " + re.escape(seccion) + r"$", LAPTOP, re.M):
        return None
    m = re.search(r"^### " + re.escape(seccion) + r"\n(.*?)(?=^### m\d|\Z)", LAPTOP, re.S | re.M)
    return m.group(1).strip("\n")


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
        sys.exit(f"no encuentro «{patron}» en:\n{texto[:600]}")
    return m.group(grupo)


V = "python verificar.py"
CASO = {k: v.split("#")[0].strip() for k, v in (l.split("=", 1) for l in (KIT / "caso.env").read_text().splitlines() if l and not l.startswith("#") and "=" in l)}
assert (CASO["BATCH_FP32"], CASO["BATCH_FP16"], CASO["BATCH_ACUM"], CASO["ACUMULAR"], CASO["OPSET"], CASO["EXPORTADOR"], CASO["DTYPE_MIXTO"]) == \
    ("48", "96", "16", "4", "13", "clasico", "float16"), CASO

# ---------------------------------------------------------------- las cifras, de los logs
PYV = L("p0 python")
DATOS = L("p2 datos")
TOTAL_FOTOS = num(r"✓ datos/manifest.csv \((\d+) fotos\)", DATOS)
assert TOTAL_FOTOS == "3486", TOTAL_FOTOS
ELEGIR = L("p1 elegir")
GRUESAS = num(r"classes.csv: (\d+) clases gruesas", ELEGIR)
CLASES_PC = L("pc clases")
ORANGE_PTS = num(r"perdería solo ([\d.]+) puntos", CLASES_PC)
FP16 = L("pc fp16")
FP16_MAX = num(r"FP16: máximo ([\d,]+)", FP16)
FP16_MIN = num(r"el más chico \(subnormal\) ([\d.e-]+)", FP16)
AUTO = L("p3 autocast")
BATCH = L("pc batch")
PB32, PB16 = num(r"FP32\s*: .*?→ batch (\d+)", BATCH), num(r"FP16 mixto: .*?→ batch (\d+)", BATCH)
PASOS = L("pc pasos")
PASOS48, PASOS96, PASOS16x4 = (num(rf"batch {b:>2} × acumular {a} .*?→\s+(\d+) pasos", PASOS) for b, a in ((48, 1), (96, 1), (16, 4)))
MAC_ESC = L2("p6 escalera")
MAC_GPU = num(r"gpu=(.*?) \(MPS\)", MAC_ESC)
MAC32 = num(r"### fp32\n[^\n]*\n(?:[^\n]*\n)*?32,([\d.]+),", MAC_ESC)
MAC16 = num(r"### fp16\n[^\n]*\n(?:[^\n]*\n)*?32,([\d.]+),", MAC_ESC)
MAC8_32, MAC8_16 = num(r"### fp32\n[^\n]*\n8,([\d.]+),", MAC_ESC), num(r"### fp16\n[^\n]*\n8,([\d.]+),", MAC_ESC)
ENS = L2("p6 ensayo")
CONF_REAL, CONF_PRED, CONF_N = (num(r"### confusiones\nreal,predicha,n\n([^,\n]+),([^,\n]+),(\d+)", ENS, g) for g in (1, 2, 3))
CONF_DE = num(rf"\n{re.escape(CONF_REAL)},\d+,(\d+)\n", ENS)
ENS_EXACT = num(r"### prueba\nexactitud=([\d.]+)", ENS)
ENS_FOTOS = num(r"### prueba\nexactitud=[\d.]+ fotos=(\d+)", ENS)
ENS_MIN = num(r"minutos_total=([\d.]+)", ENS)
ENS_BYTES = num(r"archivo=pesos.pt sha256=\w+ bytes=(\d+)", ENS)
COMP = L("p7 comparar")
C_RAZON = num(r"\(× ([\d.]+)\); el OOM", COMP)
C_V32, C_V16, C_ACEL = num(r"FP32 ([\d.]+) fotos/s, FP16", COMP), num(r"FP16 ([\d.]+) fotos/s \(", COMP), num(r"\(\*\*× ([\d.]+)\*\*\)", COMP)
C_E32, C_E16, C_DIF, C_EA = (num(r"FP32 ([\d.]+), FP16", COMP), num(r"FP16 ([\d.]+) \(", COMP), num(r"\(([-+\d.]+) puntos\)", COMP),
                             num(r"acumulando (\d+\.\d+)", COMP))
C_ACUM_MIB = num(r"batch efectivo \*\*64\*\* con ([\d.]+) MiB", COMP)
C_MAC32, C_LAP32, C_X32 = num(r"FP32 ([\d.]+) contra ([\d.]+) fotos/s \(× ([\d.]+)\)", COMP, 1), num(r"FP32 [\d.]+ contra ([\d.]+) fotos/s", COMP), num(r"FP32 [\d.]+ contra [\d.]+ fotos/s \(× ([\d.]+)\)", COMP)
C_X16 = num(r"FP16 [\d.]+ contra [\d.]+ \(× ([\d.]+)\)", COMP)
C_REC = num(r"Para entrenar de noche: \*\*(.*?)\*\*", COMP)
C_SALT = num(r"\| fp16 \| 96 \| 1 \| [\d.]+ \| [\d.]+ \| [\d.]+ \| (\d+) \|", COMP)
C_MIN32, C_MIN16 = num(r"\| fp32 \| 48 \| 1 \| [\d.]+ \| ([\d.]+) \|", COMP), num(r"\| fp16 \| 96 \| 1 \| [\d.]+ \| ([\d.]+) \|", COMP)
PAV = L("p7 pavilion")
PAV_ACEL, PAV_REC = num(r"\(\*\*× ([\d.]+)\*\*\)", PAV), num(r"de noche: \*\*(.*?)\*\*", PAV)
VIC = L("p7 victus")
VIC_REC = num(r"de noche: \*\*(.*?)\*\*", VIC)
EXP = L("p8 exportar")
EXP_MB, EXP_NODOS = num(r"model.onnx \(([\d.]+) MB\)", EXP), num(r"(\d+) nodos", EXP)
EXP_D1, EXP_DN = num(r"batch1: top-1 igual en \d+/\d+ · diferencia máxima ([\d.e+-]+)", EXP), num(r"batch32: top-1 igual en \d+/\d+ · diferencia máxima ([\d.e+-]+)", EXP)
EXP_ACIERTOS = num(r"(\d+/\d+) fotos de la paridad bien clasificadas", EXP)
DYN = L("p8 dynamo")
DYN_OPSET = num(r"escrito: opset (\d+)", DYN)
assert DYN_OPSET == "18", DYN

e = {
    "id": "entrenar", "patron": "hibrido", "rama": "gpu-casa", "etapa": "modelo", "num": 4,
    "titulo": "Entrenar en tu GPU", "nav": "Entrenar en tu GPU",
    "pregunta": "¿Cómo se entrena de verdad un modelo de visión en una GPU de laptop de 6 GB? Ajustar la ResNet-50 a 13 clases en FP32 y en FP16 mixto, "
                "medir qué batch cabe y qué tan rápido va cada una, acumular gradientes cuando el batch no cabe, y sacar el modelo a ONNX para la Jetson.",
    "version": "2026-12-12",
}

e["mapa"] = {
    "resumen": "En la estación 3 se calculó y se midió cuánta memoria pide la ResNet-50 en la laptop. Aquí se <b>entrena de verdad</b>: se toma la ResNet-50 con los pesos que ya aprendió de ImageNet y se <b>ajusta</b> (<i>fine-tuning</i>) a 13 clases de fotos de súper (jugos, yogures, leches, manzanas, peras, papas…) del Grocery Store Dataset. "
               "Se entrena dos veces: en <b>FP32</b> (cada número en 4 bytes) y en <b>FP16 mixto</b> (las cuentas pesadas en 2 bytes, con un escalador que evita que los gradientes chicos se vuelvan cero). Una <b>escalera de batches</b> hasta el OOM dice cuántas fotos caben con cada una y qué tan rápido van, y la <b>acumulación de gradientes</b> consigue el batch que no cabe. "
               "Al final, el modelo sale a <b>ONNX con opset 13</b>, lo que entiende la Jetson Nano, con su <b>paridad</b> contra PyTorch: es lo que la rama «IA en el borde» se lleva. "
               "Escribes cuatro programas: <code>datos.py</code>, <code>entrenar.py</code> (corre en tu Mac y en la laptop), <code>comparar.py</code> y <code>exportar.py</code>. Cada término se explica en el paso donde se usa. Mientras no traigas lo de tu laptop, el kit trae <b>muestras</b> con la forma exacta de las capturas reales: no son de ninguna laptop.",
    "entra": [
        "la laptop como quedó en la estación 2 (Docker Engine en WSL con el NVIDIA Container Toolkit, y tu Mac entrando con <code>ssh laptop-dojo</code>) y el batch que recomendó la estación 3",
        "la ficha de la estación 1 (<code>equipo.json</code>): el nombre de tu GPU y su VRAM",
        "tu Mac, con Python 3.11 o más nuevo y ≈ 1.5 GB libres (el venv, las fotos y los pesos de ImageNet)",
    ],
    "sale": [
        "<code>pipeline/datos.py</code> → <code>datos/manifest.csv</code> y <code>datos/labels.json</code>: las 3,486 fotos de las 13 clases, con su label",
        "<code>pipeline/entrenar.py</code> → en la laptop, <code>corridas/laptop-{fp32,fp16,acum}/</code>: los pesos ajustados y la captura de cada corrida; y la escalera de batches hasta el OOM",
        "<code>pipeline/comparar.py</code> → <code>comparacion.md</code>: FP32 contra FP16 (batch máximo, fotos/s, exactitud), la acumulación y la Mac contra la laptop; y con qué entrenar de noche",
        "<code>pipeline/exportar.py</code> → <code>modelo/</code>: <code>model.onnx</code> (opset 13), <code>labels.json</code>, <code>preprocesado.json</code>, <code>paridad.json</code> y <code>export.json</code>: lo que se lleva la Jetson",
    ],
    "escala": [
        {"que": "El modelo", "ref": "la ResNet-50 de torchvision con pesos de ImageNet (<code>IMAGENET1K_V2</code>), la capa final cambiada a 13 clases, todo entrenable",
         "taller": "igual"},
        {"que": "Los datos", "ref": "el Grocery Store Dataset (MIT): 13 clases gruesas, 1,710 fotos de train, 175 de val y 1,601 de test, todas de 348 px o más, sin las iconic images",
         "taller": "igual en la laptop; en tu Mac, un ensayo con 16 fotos por clase y 2 épocas"},
        {"que": "La GPU", "ref": "la RTX 2060 de 6 GB del laboratorio (Turing: tensor cores de FP16, no de BF16)",
         "taller": f"la tuya. En tu Mac, su GPU por MPS ({MAC_GPU}) para el ensayo; las capturas de la laptop, MUESTRAS hasta que traigas las tuyas"},
        {"que": "Para la Jetson", "ref": "ONNX con opset ≤ 13 (TensorRT 8.2 en JetPack 4.6), entrada <code>input</code> [batch, 3, 224, 224], salida <code>logits</code> [batch, 13]",
         "taller": f"igual: el exportador clásico de PyTorch 2.15 escribe opset 13; el nuevo escribe {DYN_OPSET} aunque le pidas 13"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Las cuentas de servilleta antes de entrenar: qué tan desbalanceadas están las clases, por qué FP16 necesita un escalador, qué batch debería caber en cada precisión, cuántos pasos da una época y cuánto tarda. "
             "Cada una con la referencia y con lo de tu Mac (o con las muestras del kit, hasta que traigas lo de tu laptop).",
    "cuentas": [
        {"id": "clases", "pregunta": "¿Las 13 clases tienen las mismas fotos?",
         "formula": "fotos de la clase ÷ fotos de train; y lo que pesa una clase en la exactitud promedio = sus fotos de test ÷ el total de test",
         "ref": {"cuenta": "Apple 278 y Orange 57 de 1,710 fotos de train", "valor": "16.3 % contra 3.3 %: casi 5 veces más manzanas"},
         "taller": {"cuenta": "un modelo que nunca dijera Orange", "valor": f"perdería solo {ORANGE_PTS} puntos de exactitud en test"},
         "decide": "La exactitud promedio esconde las clases chicas: por eso <code>comparar.py</code> y la captura traen la exactitud por clase y las confusiones más comunes.",
         "conceptos": ["clases-gruesas"],
         "comprueba": cmd(PY("pc clases"), CLASES_PC, "En tu Mac, con las cuentas de <code>datos.md</code>.")},
        {"id": "fp16", "pregunta": "¿Por qué FP16 necesita un escalador y BF16 no?",
         "formula": "FP16 = 5 bits de exponente: lo más chico que guarda es ≈ 6e-8; un gradiente más chico se vuelve 0. Multiplicar la pérdida por S (65,536) multiplica todos los gradientes por S",
         "ref": {"cuenta": "un gradiente de 1e-8, en FP16", "valor": "0 (se pierde); por 65,536 primero: 6.6e-4 (sobrevive), y se divide entre 65,536 antes de mover los pesos"},
         "taller": {"cuenta": "los rangos, en tu Mac", "valor": f"FP16: máximo {FP16_MAX}, lo más chico {FP16_MIN}; BF16 tiene el rango de FP32 pero menos precisión"},
         "decide": "En Turing, FP16 con GradScaler. BF16 no se desborda, pero la RTX 2060 no tiene tensor cores de BF16: llegaron con Ampere.",
         "conceptos": ["fp16", "gradscaler", "bf16"],
         "comprueba": cmd(PY("pc fp16"), FP16, "En tu Mac: la aritmética es la misma en cualquier máquina.")},
        {"id": "batch", "pregunta": "¿Qué batch debería caber en FP32 y en FP16 mixto?",
         "formula": "batch = (VRAM − Windows − contexto − estáticos × 1.15) ÷ (activaciones por foto × 1.15); en FP16 mixto las activaciones son ≈ la mitad y se suman las copias FP16 de los pesos",
         "ref": {"cuenta": "la RTX 2060 (6,144 MiB) con la cuenta de la estación 3: 81.9 MiB por foto en FP32, 41.7 en FP16 mixto (contados en la Mac con autocast)", "valor": f"FP32 → batch {PB32}; FP16 mixto → batch {PB16}"},
         "taller": {"cuenta": "la escalera de muestra del laboratorio", "valor": f"FP32 cupo hasta 48 y FP16 hasta 96 (× {C_RAZON}); el OOM, en 64 y 112"},
         "decide": "FP16 mixto casi duplica el batch: los pesos y AdamW siguen en FP32, lo que baja a la mitad son las activaciones guardadas, el bloque que crece con el batch.",
         "conceptos": ["autocast", "escalera"],
         "comprueba": cmd(PY("pc batch"), BATCH, "En tu Mac, con los números de la estación 3."), "confirma": "Paso 9: la escalera de tu laptop."},
        {"id": "pasos", "pregunta": "¿Cuántos pasos del optimizador da una época?",
         "formula": "batches = ⌈fotos ÷ batch⌉; pasos = ⌈batches ÷ acumular⌉ (el último batch cierra su paso aunque no complete el grupo)",
         "ref": {"cuenta": "1,710 fotos de train", "valor": f"batch 48: {PASOS48} pasos · batch 96: {PASOS96}"},
         "taller": {"cuenta": "16 fotos × acumular 4 (efectivo 64)", "valor": f"{PASOS16x4} pasos, con la memoria de un batch de 16"},
         "decide": "Menos pasos por época con batch grande: cada paso ve más fotos. Con acumulación se ve el batch de 64 sin que quepa en memoria.",
         "conceptos": ["acumulacion", "epoca"],
         "comprueba": cmd(PY("pc pasos"), PASOS, "En tu Mac."), "confirma": "Paso 4: <code>verificar.py epoca</code> cuenta los pasos con 10 fotos."},
        {"id": "tiempo", "pregunta": "¿Cuánto tarda una época?",
         "formula": "segundos ≈ fotos de train ÷ fotos por segundo (más la evaluación de val)",
         "ref": {"cuenta": f"la muestra del laboratorio: FP32 con batch 48 a {C_V32} fotos/s en la escalera", "valor": f"1,710 ÷ {C_V32} ≈ {1710 / float(C_V32):.0f} s por época; 5 épocas + test: {C_MIN32} min en la corrida de muestra"},
         "taller": {"cuenta": f"tu Mac ({MAC_GPU}), FP32 batch 32: {MAC32} fotos/s, medido", "valor": f"1,710 ÷ {MAC32} ≈ {1710 / float(MAC32):.0f} s por época: la laptop de muestra va × {C_X32}"},
         "decide": "Unos minutos por corrida: se pueden hacer las tres (FP32, FP16 y acumulando) en una tarde. Con el dataset completo, la Mac también entrenaría; la diferencia crece con FP16.",
         "conceptos": ["fotos-s", "mps"], "confirma": "Paso 6 (tu Mac) y paso 9 (tu laptop)."},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("fine-tuning", "Ajuste fino", "fine-tuning, transfer learning",
      "Tomar un modelo que ya aprendió de muchas fotos (ImageNet: 1.28 millones, 1000 clases) y seguir entrenándolo con las tuyas. Se cambia la última capa por una de tus clases.",
      "Como contratar a un chef con experiencia y enseñarle tu menú: no aprende a cocinar desde cero.",
      "Con 1,710 fotos no se entrena una ResNet-50 desde cero. Los pesos de partida (IMAGENET1K_V2, 97.8 MB, se bajan una vez) ya ven bordes, texturas y formas.",
      "Creer que «ajustar» es congelar todo menos la última capa: aquí se entrena toda la red, con una tasa de aprendizaje chica (learning rate: cuánto se mueve cada peso en un paso; aquí 3e-4)."),
    c("clases-gruesas", "Clases y label", "class label, label index",
      "El dataset tiene 81 clases finas (Golden Delicious, Granny Smith…) agrupadas en gruesas (Apple). El caso usa 13 gruesas; el label de cada una es su posición en CLASES_GRUESAS.",
      "Como los números de los casilleros: el 0 es de Juice porque así se repartieron el primer día.",
      "La salida k del modelo es «la clase k de la lista con la que se entrenó». El orden viaja con el modelo.",
      "Reordenar la lista después de entrenar: nada truena y el modelo dice otra fruta."),
    c("iconicas", "Las iconic images", "iconic images, dataset license",
      "Una foto de catálogo por producto que el dataset trae aparte. Los autores la bajaron de terceros: no es suya, y nada dice que la licencia MIT la cubra.",
      "Como el folleto del súper que venía en la caja: está ahí, pero no es tuyo para repartirlo.",
      "Un dataset trae su licencia; lo que no es de sus autores no se usa ni se redistribuye.",
      "Mezclarlas con las de train: además, una foto de estudio no se parece a la de la cámara del súper."),
    c("aumentacion", "Aumentación de datos", "data augmentation, RandomResizedCrop, horizontal flip",
      "Cambiar un poco cada foto en cada época al entrenar: un recorte al azar (35 % a 100 % del área) y un espejo horizontal. Al evaluar, siempre el mismo recorte central.",
      "Como estudiar un tema con ejercicios parecidos pero no iguales, para no memorizar las respuestas.",
      "Con pocas fotos, el modelo ve variaciones nuevas cada época y memoriza menos.",
      "Aumentar también val y test: la exactitud cambiaría de una corrida a otra sin que cambie el modelo."),
    c("dataloader", "DataLoader y workers", "DataLoader, num_workers, /dev/shm",
      "El DataLoader arma los batches: lee los JPEG, los recorta y los junta. Con workers, otros procesos lo hacen en paralelo y pasan los batches por memoria compartida (/dev/shm).",
      "Como los ayudantes que pican la verdura mientras el chef cocina: si no, el chef espera.",
      "Sin workers, la GPU espera al disco y al JPEG. En Docker, /dev/shm es de 64 MB: hace falta --ipc=host.",
      "Ver la GPU al 40 % y culpar al modelo: muchas veces es el DataLoader."),
    c("epoca", "Época", "epoch",
      "Una vuelta completa a las fotos de train. Al final de cada una se evalúa en val (fotos que no se entrenan) para ver si el modelo mejora o se está aprendiendo las de train de memoria.",
      "Como una vuelta completa al temario antes del examen de práctica.",
      "Aquí 5 épocas bastan: el modelo ya sabía ver; solo aprende las 13 clases.",
      "Medir la velocidad con la primera época: calienta (cuDNN elige algoritmos, arrancan los workers)."),
    c("fp16", "FP16", "half precision, float16",
      "Un número en 16 bits (2 bytes): 5 de exponente y 10 de mantisa. Ocupa la mitad que FP32 y los tensor cores (unidades que multiplican matrices de un golpe) lo hacen mucho más rápido. Rango corto: ≈ 6e-8 a 65,504.",
      "Como una regla de 30 cm: rápida y cómoda, pero no mide ni micras ni kilómetros.",
      "En la RTX 2060, los tensor cores trabajan en FP16: ahí está la aceleración.",
      "Convertir todo el modelo a FP16 (model.half()) para entrenar: los pesos y AdamW se quedan en FP32."),
    c("bf16", "BF16", "bfloat16",
      "Otro número de 16 bits: 8 de exponente (el rango de FP32) y 7 de mantisa (menos precisión). Casi no se desborda, por eso no necesita escalador. Tensor cores de BF16: desde Ampere.",
      "La misma regla, pero que mide de micras a kilómetros… con marcas cada centímetro.",
      "Es el de omisión en GPUs nuevas. En Turing corre emulado: sin la aceleración.",
      "Creerle a torch.cuda.is_bf16_supported(): por omisión cuenta la emulación y dice True en Turing."),
    c("autocast", "Precisión mixta", "automatic mixed precision, torch.autocast",
      "Dentro de torch.autocast, cada operación elige su tipo: convoluciones y matmul en FP16 (rápidas), sumas grandes y la pérdida en FP32 (precisas). Los pesos guardados siguen en FP32.",
      "Como un taller que hace el corte rápido con sierra y el acabado a mano.",
      "Casi la mitad de memoria por foto y más velocidad en tensor cores, sin tocar el modelo.",
      "Meter el backward dentro de autocast: no hace falta; el backward usa los tipos del forward."),
    c("gradscaler", "Escalador de la pérdida", "loss scaling, torch.amp.GradScaler",
      "Multiplica la pérdida por S (65,536 al arrancar) antes del backward para que los gradientes chicos no se vuelvan cero en FP16, y los divide entre S antes de mover los pesos.",
      "Como hablar más fuerte en un cuarto con ruido y que el que escucha divida entre el volumen.",
      "Si un gradiente sale inf o NaN, salta ese paso y baja S a la mitad; cada 2,000 pasos sanos lo sube.",
      "Asustarse por pasos saltados al principio: es el escalador buscando su S. Muchos todo el tiempo sí es un problema."),
    c("acumulacion", "Acumulación de gradientes", "gradient accumulation",
      "Hacer N batches chicos, sumar sus gradientes (cada pérdida dividida entre N) y mover los pesos una vez: el paso es el de un batch N veces más grande, con la memoria de uno chico.",
      "Como cargar una mudanza en varios viajes con un coche chico: llega lo mismo, tarda más.",
      "Si el batch que quieres no cabe, se acumula. Aquí: 16 × 4 = 64, que en FP32 no cabe.",
      "No dividir la pérdida entre N: los gradientes salen N veces más grandes."),
    c("escalera", "Escalera de batches", "batch size sweep, OOM search",
      "Probar batches cada vez más grandes con fotos al azar (3 pasos cada uno) y anotar memoria y velocidad, hasta el primer OOM. El último que cupo es el máximo.",
      "Como subir peso en el gimnasio de 5 en 5 hasta que ya no sale la repetición.",
      "La cuenta de la estación 3 predice; la escalera mide, con Windows y el contexto de CUDA de verdad.",
      "Entrenar con el máximo justo: lo que usa Windows cambia. Se deja un margen libre."),
    c("fotos-s", "Fotos por segundo", "throughput, images/s",
      "Cuántas fotos procesa el entrenamiento por segundo. La GPU trabaja en paralelo con Python: para medir bien hay que esperar a que termine (sincronizar) antes de leer el reloj.",
      "Como medir cuántos coches salen de la línea por hora, no cuánto tarda uno.",
      "Compara FP32 con FP16 y la Mac con la laptop en las mismas unidades.",
      "Medir sin sincronizar: el reloj mide lo que tardó Python en encargar, no lo que tardó la GPU."),
    c("mps", "MPS", "Metal Performance Shaders, device='mps'",
      "El camino de PyTorch a la GPU de las Mac con Apple Silicon. Comparte la RAM con el sistema. Sirve para probar el entrenamiento en tu Mac antes de mandarlo a la laptop.",
      "Como ensayar la obra en la sala de tu casa antes del teatro.",
      "El mismo entrenar.py corre en la Mac y en la laptop: solo cambia --dispositivo.",
      "Concluir de la Mac cómo irá FP16 en la laptop: en la Mac, FP16 no aceleró (medido en el paso 6); en los tensor cores de la RTX debería acelerar (NVIDIA lo documenta; tu escalera del paso 9 lo mide)."),
    c("exactitud", "Exactitud y matriz de confusión", "accuracy, confusion matrix",
      "Exactitud: fotos bien clasificadas ÷ fotos. La matriz de confusión cuenta, para cada clase real, qué predijo el modelo: ahí se ven los pares que confunde.",
      "Como la calificación del examen y, aparte, la lista de qué preguntas fallaste y con qué respuesta.",
      f"Dice si FP16 perdió algo contra FP32 y qué clases sufren: en el ensayo de la Mac, {CONF_N} de {CONF_DE} fotos de {CONF_REAL} salieron {CONF_PRED}.",
      "Ver solo la exactitud promedio: las clases chicas casi no la mueven."),
    c("onnx", "ONNX y opset", "ONNX, opset_version",
      "ONNX es un formato de archivo para modelos que leen otros motores (ONNX Runtime, TensorRT). El opset es la versión de su lista de operaciones: cada motor entiende hasta cierto opset.",
      "Como un archivo de Word guardado «compatible con la versión 2007» para que la computadora vieja lo abra.",
      "TensorRT 8.2, el de la Jetson Nano, entiende hasta el opset 13. Un opset mayor, su parser lo rechaza.",
      "Creer que opset_version=13 garantiza opset 13: el exportador nuevo escribe 18. Se lee el archivo."),
    c("exportador", "Exportador clásico y dynamo", "TorchScript exporter, torch.export-based exporter (dynamo=True)",
      "PyTorch tiene dos: el clásico (dynamo=False, basado en TorchScript, deprecado) y el nuevo (dynamo=True, de omisión desde la 2.9). En la 2.15, solo el clásico escribe opset 13.",
      "Como dos traductores: el nuevo es mejor, pero solo habla el idioma moderno.",
      "La Jetson del caso pide el clásico; un equipo con TensorRT nuevo podría usar el nuevo.",
      "Pedirle opset 13 al nuevo y no leer el warning: el archivo dice 18."),
    c("paridad", "Paridad", "numerical parity, PyTorch vs ONNX Runtime",
      "Correr las mismas fotos en PyTorch y en ONNX Runtime: misma clase ganadora (top-1) y diferencia máxima de los logits (los 13 números de salida) ≤ 0.001 (FP32 contra FP32), con batch 1 y con batch N.",
      "Como comparar la traducción de un contrato con el original, cláusula por cláusula.",
      "Prueba que el archivo es el mismo modelo. paridad.json viaja a la Jetson para comparar su engine.",
      "Probar solo con batch 1: el eje del batch es dinámico y también se prueba."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene dos mitades. <b>Para la laptop</b>: <code>datos/bajar.sh</code> (las fotos) y <code>laptop/entrenar.sh</code>, que corren en Ubuntu (WSL) lanzados desde tu Mac por SSH; <code>entrenar.sh</code> corre <b>tu</b> <code>pipeline/entrenar.py</code> en el contenedor de PyTorch con la GPU. "
               "<b>Para tu Mac</b>: lo que escribes en <code>pipeline/</code>, un venv con PyTorch, onnx y onnxruntime, los índices del dataset (<code>mundo/grocery/</code>) y 9 <b>muestras</b> (3 fichas y 6 capturas) con la forma exacta de las reales: no son de ninguna laptop. "
               "En <code>entrada/</code>, la ficha, la escalera y las 3 corridas de muestra del laboratorio, para que todo el Guiado corra antes de tocar tu laptop.",
    "trae": [
        {"que": "datos/bajar.sh", "detalle": "Baja el Grocery Store Dataset del commit fijado (<code>fc80ba90…</code>, ≈ 124 MB), revisa su sha256, lo descomprime con Python (sin <code>unzip</code>) en <code>datos/GroceryStoreDataset-&lt;commit&gt;/</code> y borra la carpeta de iconic images. Corre igual en la Mac (bash 3.2) y en Ubuntu."},
        {"que": "laptop/entrenar.sh", "detalle": "Cuatro modos: <code>escalera</code>, <code>fp32</code>, <code>fp16</code> y <code>acum</code>. Anota nvidia-smi de Windows, corre <code>datos.py</code> y tu <code>entrenar.py</code> en <code>pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime</code> con <code>--gpus all --ipc=host</code>, como tu usuario, con los pesos de ImageNet en <code>cache/</code>, y deja la captura y la carpeta de la corrida."},
        {"que": "mundo/preprocess.py", "detalle": "El preprocesado del contrato (EXIF → RGB → lado corto a 256 → recorte central de 224 → media y desviación de ImageNet) y la aumentación del entrenamiento. Solo numpy y Pillow, compatible con Python 3.6: la Jetson usará este mismo archivo."},
        {"que": "mundo/grocery/", "detalle": "<code>train.txt</code>, <code>val.txt</code>, <code>test.txt</code>, <code>classes.csv</code> y la <code>LICENSE</code> del dataset (MIT), del commit fijado: con eso <code>datos.py</code> elige las 13 clases aunque las fotos no estén."},
        {"que": "caso.env", "detalle": "Las 13 clases en su orden, el modelo y sus pesos, el tamaño, AdamW con lr 3e-4, 5 épocas, 4 workers, los batches (48 en FP32, 96 en FP16, 16 × 4 acumulando), las escaleras, el ensayo de la Mac, el opset 13 con el exportador clásico, la paridad y el margen libre. Cada uno con su fuente; los supuestos, marcados."},
        {"que": "mundo/muestras/", "detalle": "3 fichas y 6 capturas: la escalera del laboratorio (RTX 2060), la de una GTX 1660 Ti con NaN en FP16 y la de una RTX 2050 de 4 GB, y las 3 corridas del laboratorio (FP32, FP16 y acumulando). Escritas por el kit con la cuenta de la estación 3."},
        {"que": "verificar.py y romper.py", "detalle": "Los 11 checks (de <code>mundo</code> a <code>listo</code>) y las 6 fallas: el exportador nuevo, BF16 en Turing, iconic images en train, las clases reordenadas, el contenedor sin <code>--ipc=host</code> y la escalera de otra laptop."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/datos.py", "hace": "Pasos 1 y 2: las clases gruesas, los índices, las 13 clases con su label, las cuentas y los tamaños de las fotos → datos/manifest.csv y datos/labels.json."},
        {"archivo": "pipeline/entrenar.py", "hace": "Pasos 3 a 5: el modelo, un paso en FP32 o FP16 mixto con acumulación, una época, la evaluación y la escalera. Lo corren el paso 6 (tu Mac) y el 9 (la laptop)."},
        {"archivo": "pipeline/comparar.py", "hace": "Paso 7: las capturas en tablas; batch máximo, fotos/s, exactitud, FP16 sano, la acumulación, la Mac contra la laptop y qué usar de noche → comparacion.json."},
        {"archivo": "pipeline/exportar.py", "hace": "Paso 8: los pesos → model.onnx con opset 13, revisado; la paridad con ONNX Runtime; y lo que viaja con él a la Jetson."},
    ],
    "requisitos": [
        "Una Mac con Python 3.11 o más nuevo (se probó con 3.14.3 en una Mac con M4) y ≈ 1.5 GB libres: el venv (≈ 1 GB), las fotos (≈ 130 MB) y los pesos de ImageNet (97.8 MB)",
        "Para entrenar (paso 9): la laptop de la estación 2 (Docker Engine en WSL con el NVIDIA Container Toolkit, <code>ssh laptop-dojo</code> desde tu Mac), conectada a la corriente, con la imagen de PyTorch de la estación 3 (o ≈ 9 GB libres para bajarla) y ≈ 1 GB más para las fotos, los pesos y las corridas",
        "Internet: PyTorch en la Mac (≈ 1 a 3 min), las fotos (≈ 124 MB en cada máquina) y los pesos de ImageNet (97.8 MB en cada máquina, una vez)",
    ],
    "sustituciones": [
        {"nube": "Las capturas de tu laptop", "local": "Las MUESTRAS del laboratorio en entrada/, hasta que traigas las tuyas", "diferencia": "Tienen la forma exacta de una captura real, pero sus números los escribió el kit: comparacion.md lo dice («MUESTRA del kit») hasta que pongas las tuyas."},
        {"nube": "Entrenar con todas las fotos en la GPU", "local": "El ensayo en tu Mac: 16 fotos por clase, 2 épocas, en MPS", "diferencia": f"El mismo código y el mismo camino (datos, modelo, pesos, exportación), con {ENS_MIN} min de entrenamiento y prueba. Su exactitud ({ENS_EXACT} con {ENS_FOTOS} fotos de test) no es la del caso: pocas fotos, pocas épocas."},
        {"nube": "FP16 en tensor cores", "local": "FP16 en MPS (la Mac) o en la CPU (los checks)", "diferencia": f"autocast y GradScaler corren igual (la documentación de PyTorch solo lista cuda y cpu, pero en MPS funcionaron), y no aceleran: en tu Mac, FP16 fue {MAC16} fotos/s contra {MAC32} de FP32 con batch 32. La aceleración solo se ve en la laptop."},
    ],
    "arranque": "unzip gpu-casa-entrenar.zip && cd gpu-casa-entrenar\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\nbash datos/bajar.sh\ncp /ruta/a/gpu-casa-identifica/equipo.json entrada/equipo.json   # tu ficha de la estación 1, si ya la tienes\npython verificar.py mundo scripts entrada",
    "python": "python",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Un venv con PyTorch 2.15.0, torchvision, onnx y onnxruntime; las muestras y los índices del dataset; los scripts de la laptop sanos; y las capturas de muestra en entrada/.",
    conceptos=["mps"],
    explica="En esta estación tu Mac hace de todo menos el entrenamiento completo: escribe y prueba el código, corre un ensayo chico en su GPU (por <b>MPS</b>, el camino de PyTorch a la GPU de Apple) y exporta el modelo. Por eso el venv lleva más que en la estación 3: PyTorch y torchvision, y para la exportación <code>onnx</code>, <code>onnxruntime</code> y <code>onnxscript</code>. "
            "<code>verificar.py mundo scripts entrada</code> revisa las versiones, las muestras, los índices del dataset y <code>caso.env</code>; que <code>entrenar.sh</code> y <code>bajar.sh</code> tengan saltos de Linux, la imagen fija, <code>--gpus all</code> y <code>--ipc=host</code>; y que la ficha y las 4 capturas de <code>entrada/</code> sean de la misma tarjeta. Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython --version\npython -c \"import torch, torchvision, onnx, onnxruntime; print('torch', torch.__version__, '· torchvision', torchvision.__version__, '· onnx', onnx.__version__, '· onnxruntime', onnxruntime.__version__); print('MPS (la GPU de la Mac):', torch.backends.mps.is_available(), '· CUDA:', torch.cuda.is_available())\"",
            PYV, "En tu Mac (≈ 1 a 3 min la primera vez). Desde aquí, todo con el venv activo: <code>python</code>, no <code>python3</code>. En una Mac con Apple Silicon, «MPS: True»; con Intel, False (el ensayo del paso 6 corre en la CPU, más lento)."),
        cmd("find . -path ./.venv -prune -o -path ./.taller -prune -o -path ./mundo/muestras -prune -o -path ./mundo/grocery -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts entrada", L("p0 verificar")),
        cmd(f"{V} datos paso epoca escalera mac comparar exportar listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada (y las fotos todavía no están)."),
    ],
    verifica="<code>verificar.py mundo scripts entrada</code> en verde: las versiones del venv, las 9 muestras, los índices, <code>caso.env</code> del laboratorio, los scripts sanos y la ficha y las capturas de la misma tarjeta (si son muestras, lo dice).",
    ojo="Si <code>mundo</code> dice que no encuentra torch u onnx, el venv no está activo: <code>source .venv/bin/activate</code> (el prompt empieza con <code>(.venv)</code>). Y si <code>pip</code> dice que no encuentra <code>torchvision==0.29.2</code>: esa versión excluye Python 3.14.1 (lo dice su página de PyPI); crea el venv con otro Python (3.11 a 3.14, menos el 3.14.1).",
))

G.append(dict(n=1, id="elegir", titulo="Las fotos: bajarlas y elegir las 13 clases",
    objetivo="bajar.sh en tu Mac, y leer_clases(), leer_parte() y elegir(): de los índices del dataset a las fotos de las 13 clases, cada una con su label.",
    conceptos=["clases-gruesas", "iconicas"],
    explica="El Grocery Store Dataset tiene fotos de productos de súper tomadas con un celular, en 81 clases finas (Golden Delicious, Granny Smith, Pink Lady…) agrupadas en gruesas (Apple). Sus índices (<code>train.txt</code>, <code>val.txt</code>, <code>test.txt</code>) traen una línea por foto: la ruta, el id fino y el id grueso; <code>classes.csv</code> dice el nombre de cada id. "
            f"El caso usa 13 de sus {GRUESAS} clases gruesas. El <b>label</b> de cada foto es la posición de su clase en <code>CLASES_GRUESAS</code> (Juice = 0, Yoghurt = 1…): es lo que el modelo va a aprender a decir, y ese orden se vuelve un contrato. "
            "El dataset trae aparte las <b>iconic images</b>: una foto de catálogo por producto que los autores <i>bajaron</i> («we have downloaded», dice su README), no que tomaron. No son suyas, y nada dice que la licencia MIT las cubra: <code>bajar.sh</code> borra la carpeta y <code>elegir()</code> rechaza esas rutas. "
            "<code>bajar.sh</code> fija el dataset en un commit y revisa el <b>sha256</b> del zip: si alguien cambia el repositorio, el kit lo nota.",
    codigo=[{"lang": "python", "path": "pipeline/datos.py", "code": funciones("pipeline/datos.py", ["leer_clases", "leer_parte", "elegir"]),
             "nota": "Solo estas tres; el archivo completo, en el paso 2. <code>CABECERA</code> viene hecha: la primera fila de <code>classes.csv</code>."},
            archivo("datos/bajar.sh", "bash", "Viene en el kit.", base=KIT)],
    comandos=[
        cmd("bash datos/bajar.sh", L("p1 bajar"), "En tu Mac (≈ 124 MB). Si ya están y su marca coincide, no baja nada."),
        cmd("head -3 mundo/grocery/train.txt; echo\nhead -2 mundo/grocery/classes.csv | cut -c1-110; echo\nwc -l mundo/grocery/*.txt", L("p1 indices"), "Los índices que vienen en el kit."),
        cmd(PY("p1 elegir"), ELEGIR, "En tu Mac. La última línea es a propósito: una ruta de iconic images es un error, no una foto más."),
    ],
    verifica="El ValueError de la iconic image, y las 13 clases con su id y su label. El check <code>datos</code> pasa en el paso 2.",
    ojo="El label sale de <code>CLASES_GRUESAS</code>, no del id grueso del dataset: Juice tiene el id 19 y el label 0. Y la cabecera de <code>classes.csv</code> trae espacios después de las comas: compárala con <code>strip()</code>.",
    en_pagina={"conceptos": ["clases-gruesas", "iconicas"], "precalculos": ["clases"]}))

G.append(dict(n=2, id="datos", titulo="Contar, medir las fotos y escribir el manifest",
    objetivo="contar() y tamanos(): cuántas fotos de cada clase hay en cada parte, y de qué tamaño son → datos/manifest.csv, labels.json y datos.json.",
    conceptos=["epoca"],
    explica="Antes de entrenar se mira lo que hay. Las tres partes: <b>train</b> (con esas se entrena), <b>val</b> (se evalúa al final de cada época: no se entrena con ellas) y <b>test</b> (una sola vez, al final: la exactitud que se reporta). "
            "<code>contar()</code> deja todas las clases en cada parte aunque valgan 0: Soy-Milk no tiene fotos en val, y eso se dice en vez de esconderlo. "
            "<code>tamanos()</code> abre cada foto con Pillow (solo la cabecera: no decodifica el JPEG) y anota su tamaño: si alguna tuviera el lado corto menor a 224, el recorte la tendría que agrandar e inventaría pixeles. "
            "<code>main()</code> escribe el <b>manifest</b>: una fila por foto con su parte, ruta, clase y label. Es lo que leen <code>entrenar.py</code> y <code>exportar.py</code>, en la Mac y en la laptop.",
    codigo=[archivo("pipeline/datos.py", "python", "Completo. <code>todo()</code>, <code>markdown()</code> y <code>main()</code> vienen hechas.")],
    comandos=[
        cmd(PY("pc clases"), CLASES_PC, "Un precálculo: lo que pesa cada clase."),
        cmd("python pipeline/datos.py", DATOS, "En tu Mac (≈ 1 s). Escribe <code>datos/manifest.csv</code>, <code>labels.json</code>, <code>datos.json</code> y <code>datos.md</code>."),
        cmd(f"{V} datos", L("p2 verificar")),
    ],
    verifica="<code>verificar.py datos</code> en verde: 43 clases gruesas, las cuentas de las 13 contra las de los índices, las iconic images y una clase que no existe rechazadas, las 3,486 fotos en el disco con su tamaño, y el manifest al día.",
    ojo="Las cuentas de train, val y test vienen de los autores del dataset: no se rehacen. Si mezclas val con train «para tener más fotos», la exactitud de val deja de decir nada.",
    en_pagina={"conceptos": ["epoca"]}))

G.append(dict(n=3, id="paso", titulo="Un paso de entrenamiento: FP32, FP16 mixto y acumulación",
    objetivo="construir(), escalador() y paso(): la ResNet-50 con su capa nueva; un paso con autocast y GradScaler en FP16 (apagado en FP32); y la acumulación de gradientes.",
    conceptos=["fine-tuning", "fp16", "bf16", "autocast", "gradscaler", "acumulacion"],
    explica="<code>construir()</code> toma la ResNet-50 de torchvision con los <b>pesos de ImageNet</b> y cambia su última capa (<code>fc</code>, de 2048 entradas a 1000 clases) por una nueva de 2048 a 13, con pesos al azar. Eso es el <b>ajuste fino</b>: lo que la red ya sabe ver (bordes, texturas, formas) se queda; se entrena toda, con una tasa de aprendizaje (learning rate) chica, 3e-4, para que aprenda tus clases. "
            "Un <b>paso</b> es: forward (las fotos pasan por la red y salen 13 números por foto, los <b>logits</b>), pérdida (qué tan lejos quedaron de la clase correcta), backward (PyTorch calcula el gradiente de cada peso) y mover los pesos (AdamW). En <b>FP16 mixto</b>, el forward va dentro de <code>torch.autocast</code>: cada operación elige su tipo (convoluciones en FP16, la pérdida en FP32), y los pesos siguen en FP32. "
            "FP16 tiene un rango corto: un gradiente menor que ≈ 6e-8 se vuelve cero. El <b>GradScaler</b> multiplica la pérdida por 65,536 antes del backward y divide los gradientes antes de mover los pesos; si alguno sale inf o NaN, salta el paso y baja la escala a la mitad. En FP32 se apaga y el mismo código hace un paso normal. "
            "<b>BF16</b> no necesitaría escalador (tiene el rango de FP32), pero la RTX 2060 es Turing: sus tensor cores hacen FP16. "
            "La <b>acumulación</b>: con <code>acumular</code> = 4, cuatro batches suman sus gradientes (cada pérdida dividida entre 4) y el optimizador se mueve una vez.",
    codigo=[{"lang": "python", "path": "pipeline/entrenar.py", "code": funciones("pipeline/entrenar.py", ["construir", "escalador", "paso"]),
             "nota": "Solo estas tres; el archivo completo, en el paso 5."}],
    comandos=[
        cmd(PY("pc fp16"), FP16, "Un precálculo: por qué FP16 necesita el escalador."),
        cmd(PY("p3 autocast"), AUTO, "En tu Mac, en la CPU: lo que hace autocast con cada tipo. Mismo código que en la GPU."),
        cmd(f"{V} paso", L("p3 verificar")),
    ],
    verifica="<code>verificar.py paso</code> en verde: 23,534,669 parámetros, todos entrenables; acumular 2 batches de 4 deja los mismos pesos que 1 de 8; y en FP16, un inf salta el paso y baja la escala a la mitad sin mover los pesos.",
    ojo="El <code>zero_grad</code> va después del <code>step</code>, no al principio de cada micro-paso: si no, el segundo batch borra el gradiente del primero y la acumulación no acumula. Y <code>paso()</code> devuelve la pérdida sin dividir, para poder comparar corridas.",
    en_pagina={"conceptos": ["fine-tuning", "fp16", "bf16", "autocast", "gradscaler", "acumulacion"], "precalculos": ["fp16"]}))

G.append(dict(n=4, id="epoca", titulo="Una época y la evaluación",
    objetivo="epoca() y evaluar(): una vuelta a train contando pasos, saltados y fotos por segundo; y la exactitud con su matriz de confusión.",
    conceptos=["epoca", "aumentacion", "dataloader", "fotos-s", "exactitud"],
    explica="Una <b>época</b> es una vuelta a las fotos de train. El <b>DataLoader</b> (viene hecho) arma los batches: lee cada JPEG, lo pasa por <code>aumentar()</code> (un recorte al azar y un espejo: la <b>aumentación</b>, para que el modelo no memorice) y lo normaliza; con 4 <b>workers</b>, otros procesos preparan los siguientes mientras la GPU trabaja. "
            "<code>epoca()</code> llama a <code>paso()</code> por cada batch y cuenta: cuántos pasos dio el optimizador, cuántos saltó el escalador, cuántas pérdidas no fueron finitas, y las <b>fotos por segundo</b>. Para esa cuenta, el reloj se lee después de <code>sincronizar()</code>: la GPU trabaja en paralelo con Python, y sin esperar mides lo que tardó Python en encargar. "
            "Si el número de batches no es múltiplo de <code>acumular</code>, el último cierra su paso con lo que juntó. "
            "<code>evaluar()</code> va en <code>model.eval()</code> (BatchNorm usa sus promedios, no los del batch) y dentro de <code>torch.inference_mode()</code>: cuenta la <b>exactitud</b> y la <b>matriz de confusión</b>, la tabla de qué dijo el modelo para cada clase real.",
    codigo=[{"lang": "python", "path": "pipeline/entrenar.py", "code": funciones("pipeline/entrenar.py", ["epoca", "evaluar"]), "nota": "Solo estas dos."}],
    comandos=[
        cmd(PY("pc pasos"), PASOS, "Un precálculo: los pasos de una época."),
        cmd(f"{V} epoca", L("p4 verificar")),
    ],
    verifica="<code>verificar.py epoca</code> en verde: con 10 fotos en batches de 4, 3, 2 y 1 pasos del optimizador con acumular 1, 2 y 4; y la exactitud y la matriz de un modelo que siempre dice 0.",
    ojo="La primera época siempre va más lenta (cuDNN prueba algoritmos, los workers arrancan): por eso <code>comparar.py</code> usa la mediana de las épocas 2 en adelante.",
    en_pagina={"conceptos": ["aumentacion", "dataloader", "fotos-s", "exactitud"], "precalculos": ["pasos"]}))

G.append(dict(n=5, id="escalera", titulo="La escalera de batches hasta el OOM",
    objetivo="escalera(): para cada batch, 3 pasos con fotos al azar, la memoria y las fotos por segundo, hasta el primer OOM.",
    conceptos=["escalera"],
    explica="La estación 3 predijo y midió la memoria con un script del kit; ahora la <b>escalera</b> es tuya y mide también la velocidad, en FP32 y en FP16 mixto. "
            "Para cada batch: fotos al azar (se mide la GPU, no el disco), 3 pasos completos con <code>paso()</code>, y el reloj en los dos últimos (el primero calienta). Cada fila guarda el batch, las fotos por segundo, el pico de memoria de PyTorch y lo usado en toda la GPU, y si la pérdida fue finita. "
            "Se detiene en el primer <code>torch.OutOfMemoryError</code> y guarda su mensaje: el último batch que cupo es el máximo. En la Mac no se busca el OOM (la memoria de la GPU es la RAM de la Mac); en la laptop, sí.",
    codigo=[archivo("pipeline/entrenar.py", "python", "Completo. Lo de abajo de «lo que viene hecho» (<code>memoria</code>, <code>Fotos</code>, <code>Orden</code>, <code>main</code>…) viene en el kit.")],
    comandos=[
        cmd(PY("pc batch"), BATCH, "Un precálculo: lo que debería caber, con la cuenta de la estación 3."),
        cmd(f"{V} escalera", L("p5 verificar")),
    ],
    verifica="<code>verificar.py escalera</code> en verde: con una «GPU» de juguete que se llena con más de 4 fotos, la escalera anota el 2 y el 4 y se detiene en el OOM del 8, con su mensaje.",
    ojo="Después de un OOM hay que soltar lo que quedó (los tensores del batch, los gradientes) antes de seguir: por eso el <code>finally</code> y <code>vaciar()</code>. Si no, la siguiente precisión arranca con la GPU medio llena.",
    en_pagina={"conceptos": ["escalera"], "precalculos": ["batch"]}))

G.append(dict(n=6, id="mac", titulo="En tu Mac: la escalera chica y un ensayo con pocas fotos",
    objetivo="entrenar.py en la GPU de tu Mac (MPS): la escalera con batches 8, 16 y 32, y un ensayo de 2 épocas con 16 fotos por clase → corridas/mac/.",
    conceptos=["mps", "fine-tuning"],
    explica="Antes de mandarlo a la laptop, el mismo <code>entrenar.py</code> corre completo en tu Mac, en su GPU por <b>MPS</b>: es la prueba de que todo el camino funciona (el manifest, los workers, los pesos de ImageNet, la captura, los pesos guardados) y te da una referencia de velocidad. "
            "El ensayo usa 16 fotos por clase en cada parte y 2 épocas: unos 2 minutos, más la primera descarga de los pesos de ImageNet (97.8 MB). Su exactitud no es la del caso: con pocas fotos y pocas épocas sale más baja. "
            f"En MPS, autocast y GradScaler corren (la documentación de PyTorch solo lista cuda y cpu, pero funcionan), y FP16 no acelera: en tu Mac fue {MAC16} contra {MAC32} fotos/s en FP32 con batch 32. La aceleración de FP16 es de los tensor cores de la RTX.",
    codigo=[],
    comandos=[
        cmd("python pipeline/entrenar.py escalera --dispositivo mps --batches 8,16,32 --salida corridas/mac/escalera.txt", MAC_ESC, "En tu Mac (≈ 15 s). La primera vez baja los pesos de ImageNet. En MPS no hay OOM que buscar ni picos que leer: la memoria sale «nd» salvo lo que apartó el driver."),
        cmd("python pipeline/entrenar.py entrenar --dispositivo mps --precision fp32 --batch 16 --subconjunto 16 --epocas 2 --salida corridas/mac", ENS, f"En tu Mac (≈ 1.5 min). Una línea por época mientras corre; al final, la captura completa. La exactitud de prueba sale de {ENS_FOTOS} fotos."),
        cmd("ls -la corridas/mac/\npython -c \"import json; m = json.load(open('corridas/mac/metricas.json')); print({k: m[k] for k in ('dispositivo', 'precision', 'batch', 'subconjunto', 'epocas', 'exactitud_prueba')})\"", L("p6 archivos"), f"Los pesos ajustados pesan {int(ENS_BYTES) / 1e6:.1f} MB: 23.5 millones de parámetros × 4 bytes, más los buffers."),
        cmd(f"{V} mac", L("p6 verificar")),
    ],
    verifica="<code>verificar.py mac</code> en verde: las dos capturas de la Mac completas, en MPS (o CPU), con PyTorch 2.15, la exactitud del ensayo arriba de 0.5 y <code>pesos.pt</code> con la huella de su captura.",
    ojo="Si tu Mac es Intel, no hay MPS: usa <code>--dispositivo cpu</code> (el ensayo tarda más, ≈ 10 min). Y si el ensayo da una exactitud cerca de 1/13 (≈ 0.08), el modelo no aprendió: ¿se cargaron los pesos de ImageNet? ¿bajó la pérdida de la época 1 a la 2?",
    en_pagina={"conceptos": ["mps"], "precalculos": ["tiempo"]}))

G.append(dict(n=7, id="comparar", titulo="FP32 contra FP16 mixto, y la Mac contra la laptop",
    objetivo="tabla(), kv(), escalera(), entrenamiento() y comparar(): las capturas en números; el batch máximo, la velocidad, la exactitud, si FP16 está sano, la acumulación y qué usar de noche.",
    conceptos=["escalera", "gradscaler", "acumulacion", "exactitud"],
    explica="Con la escalera y las tres corridas de la laptop (por ahora, las MUESTRAS del laboratorio) y las dos de tu Mac, <code>comparar()</code> responde: ¿cuánto más batch cabe en FP16?, ¿qué tan rápido va cada una en el mismo batch?, ¿FP16 está <b>sano</b> (ninguna pérdida inf o NaN)?, ¿perdió exactitud contra FP32?, ¿qué memoria usó la <b>acumulación</b> para un batch efectivo que en FP32 directo no cabe?, y ¿cuántas veces va la laptop contra tu Mac? "
            "La recomendación: FP16 si está sano, no pierde más de 2 puntos de exactitud y no es más lento; si no, FP32. El batch: el más grande de la escalera que deja libres al menos 512 MiB (lo que usa Windows cambia). "
            "Los pasos saltados del GradScaler al principio de la corrida FP16 son normales: el escalador arranca en 65,536 y lo baja hasta que los gradientes caben.",
    codigo=[archivo("pipeline/comparar.py", "python", "Completo. <code>_gpu()</code>, <code>_en()</code>, <code>markdown()</code> y <code>main()</code> vienen hechas.")],
    comandos=[
        cmd("grep -n \"^### \" entrada/escalera-cruda.txt; echo\nsed -n \"/^### fp16$/,/^### fp16-oom/p\" entrada/escalera-cruda.txt", L2("p7 secciones"), "La escalera de muestra del laboratorio."),
        cmd("python pipeline/comparar.py", COMP, "En tu Mac, con las MUESTRAS de la laptop y tus dos corridas de la Mac."),
        cmd("python pipeline/comparar.py --muestra pavilion-gtx1660ti | grep \"^- \\|noche\"", PAV, "Otra Turing, sin tensor cores y con NaN en FP16 (en la muestra)."),
        cmd("python pipeline/comparar.py --muestra victus15-rtx2050 | grep \"^- \\*\\*Batch\\|noche\"", VIC, "Una RTX 2050 de 4 GB."),
        cmd(f"{V} comparar", L("p7 verificar")),
    ],
    verifica="<code>verificar.py comparar</code> en verde: las 3 escaleras de muestra dan el batch máximo, la aceleración, si FP16 está sano y la recomendación esperados; y una captura sin <code>### fin</code>, rechazada.",
    ojo=f"Con la muestra del laboratorio, FP16 es × {C_ACEL} más rápido y cabe × {C_RAZON} de batch, con {C_DIF} puntos de exactitud: casi lo mismo. Con la GTX 1660 Ti de muestra, FP16 apenas acelera (× {PAV_ACEL}) y da NaN: la recomendación cambia a {PAV_REC}. Que FP16 «siempre gana» depende de la tarjeta.",
))

G.append(dict(n=8, id="exportar", titulo="A ONNX con opset 13, y la paridad",
    objetivo="cargar(), exportar(), opset_escrito(), revisar() y paridad(): los pesos → modelo/model.onnx (opset ≤ 13), revisado, con su paridad contra PyTorch, y lo que viaja con él a la Jetson.",
    conceptos=["onnx", "exportador", "paridad", "clases-gruesas"],
    explica="La Jetson Nano no corre PyTorch para servir: corre <b>TensorRT</b> 8.2, que lee <b>ONNX</b>, un formato de archivo para modelos. Cada versión de ONNX tiene su lista de operaciones, el <b>opset</b>; TensorRT 8.2 entiende hasta el 13. "
            "PyTorch 2.15 trae dos <b>exportadores</b>. El nuevo (<code>dynamo=True</code>, el de omisión desde la 2.9) no tiene versiones tan viejas de los operadores: le pides 13 y escribe 18. El clásico (<code>dynamo=False</code>, basado en TorchScript, deprecado) sí escribe 13: es el que pide la Jetson. Por eso <code>revisar()</code> lee el opset <b>del archivo</b>. "
            "<code>cargar()</code> se niega a cargar pesos entrenados con otro orden de clases: la salida k es la clase k de la lista del entrenamiento. "
            "La <b>paridad</b>: 32 fotos de test (repartidas entre las clases) en PyTorch y en ONNX Runtime, una por una y todas juntas (el batch es dinámico); mismo top-1 y diferencia máxima ≤ 0.001. "
            "Con <code>model.onnx</code> viajan <code>labels.json</code>, <code>preprocesado.json</code>, <code>paridad.json</code> (los logits de PyTorch, para comparar el engine de la Jetson) y <code>export.json</code> (de qué pesos salió). Por ahora, los pesos del ensayo de la Mac: en el paso 10, los de la laptop.",
    codigo=[archivo("pipeline/exportar.py", "python", "Completo. <code>pesos_de_omision()</code>, <code>fotos_paridad()</code> y <code>main()</code> vienen hechas."),
            archivo("mundo/preprocess.py", "python", "Viene en el kit: el preprocesado del contrato, el mismo que usará la Jetson (solo numpy y Pillow).", base=KIT)],
    comandos=[
        cmd("python pipeline/exportar.py", EXP, f"En tu Mac, en la CPU (≈ 10 s). Con los pesos del ensayo: {EXP_ACIERTOS} de las fotos de la paridad bien clasificadas."),
        cmd(PY("p8 dynamo"), DYN, "El mismo modelo con el exportador nuevo: lo que pediste no es lo que quedó escrito."),
        cmd("ls -la modelo/\npython -c \"import json; e = json.load(open('modelo/export.json')); print(json.dumps({k: e[k] for k in ('pesos', 'opset', 'exportador', 'entrada', 'salida', 'paridad', 'aciertos_paridad')}, indent=1))\"\nhead -c 300 modelo/preprocesado.json; echo", L("p8 modelo"), "Lo que se lleva la Jetson."),
        cmd(f"{V} exportar", L("p8 verificar")),
    ],
    verifica=f"<code>verificar.py exportar</code> en verde: <code>model.onnx</code> con opset 13, <code>input</code> [batch, 3, 224, 224] → <code>logits</code> [batch, 13]; exportado otra vez con lo que dice <code>caso.env</code>, sigue en 13; y la paridad con 4 fotos al azar (diferencia máxima {EXP_D1} con batch 1 en la tuya).",
    ojo="El exportador nuevo, además, guarda los pesos aparte (un <code>model.onnx</code> de 0.2 MB y un <code>.data</code>): si copias solo el <code>.onnx</code> a la Jetson, le faltan los pesos. Y un warning que nadie lee es como no haberlo pedido: <code>revisar()</code> no confía, lee.",
    en_pagina={"conceptos": ["onnx", "exportador", "paridad"]}))

G.append(dict(n=9, id="laptop", titulo="En la laptop: la escalera y las tres corridas",
    objetivo="Copiar el kit a la laptop, bajar las fotos allá, y correr la escalera y las corridas FP32, FP16 y acumulando con entrenar.sh, desde tu Mac.",
    conceptos=["dataloader", "escalera", "autocast"],
    explica="La laptop corre <b>tu</b> <code>entrenar.py</code>: <code>entrenar.sh</code> lo lanza en el contenedor de PyTorch con la GPU, con <code>--ipc=host</code> (los workers del DataLoader pasan los batches por memoria compartida, y Docker le da solo 64 MB al contenedor), como tu usuario (los archivos quedan tuyos) y con los pesos de ImageNet en <code>cache/</code>. "
            "Cuatro corridas, una a la vez: la <b>escalera</b> en FP32 y FP16 hasta el OOM (≈ 3 min); <b>fp32</b> con batch 48, <b>fp16</b> con batch 96, y <b>acum</b> con 16 × 4, cada una de 5 épocas con todas las fotos (de 4 a 6 min). Los batches son los de <code>caso.env</code> (<code>BATCH_FP32</code>, <code>BATCH_FP16</code>, <code>BATCH_ACUM</code>): <code>entrenar.sh</code> solo recibe el modo. Si tu escalera dice otros, cámbialos en tu <code>caso.env</code> y cópialo otra vez a la laptop (<code>scp caso.env laptop-dojo:~/dojo/entrenar/</code>). "
            "Antes: cierra en Windows lo que use la GPU, deja la laptop conectada (no tiene batería) y que la Mac no se duerma (<code>caffeinate -i ssh …</code>). Las salidas de la laptop no están en esta página hasta la primera corrida: nada de lo que sale de tu equipo se inventa.",
    codigo=[archivo("laptop/entrenar.sh", "bash", "Viene en el kit.", base=KIT)],
    comandos=[
        cmd("bash -n laptop/entrenar.sh && bash -n datos/bajar.sh && echo \"entrenar.sh y bajar.sh: sintaxis ok\"\ngrep -n \"^IMAGEN=\\|docker run\\|--ipc\\|ARGS=(\" laptop/entrenar.sh", L("p9 bash"), "En tu Mac: qué corre en la laptop."),
        laptop("m9 copiar", "ssh laptop-dojo 'mkdir -p ~/dojo/entrenar'\ntar -czf - caso.env mundo pipeline laptop datos/bajar.sh | ssh laptop-dojo 'tar -xzf - -C ~/dojo/entrenar'\nssh laptop-dojo 'ls ~/dojo/entrenar ~/dojo/entrenar/pipeline'",
               "En tu Mac, desde la carpeta del kit. Lo que deberías ver: <code>caso.env</code>, <code>datos</code>, <code>laptop</code>, <code>mundo</code> y <code>pipeline</code> con tus 4 archivos. Si cambias <code>entrenar.py</code>, se copia otra vez."),
        laptop("m9 bajar", "ssh laptop-dojo 'bash ~/dojo/entrenar/datos/bajar.sh'",
               "En tu Mac (manda a la laptop): ≈ 124 MB, una vez. Lo que deberías ver: «sha256 ok» y las cuentas de fotos, como en tu Mac en el paso 1."),
        laptop("m9 escalera", "caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh escalera'",
               f"En tu Mac (manda a la laptop): ≈ 3 min (más la imagen de PyTorch, si no hiciste la estación 3). Lo que deberías ver (según la cuenta del precálculo «batch», no medido): FP32 subiendo hasta cerca de {PB32} y FP16 hasta cerca de {PB16}, cada una con su <code>-oom</code> y «CUDA out of memory»."),
        laptop("m9 fp32", "caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh fp32'",
               "≈ 5 min. Lo que deberías ver: una línea por época (la pérdida bajando y la exactitud de val subiendo), y al final la captura con <code>### prueba</code> y <code>### fin</code>. Si sale OOM, tu laptop aguanta menos que la muestra: pon en <code>BATCH_FP32</code> de tu <code>caso.env</code> el batch FP32 más grande de tu escalera que dejó ≥ 512 MiB libres, cópialo otra vez (<code>scp caso.env laptop-dojo:~/dojo/entrenar/</code>) y repite."),
        laptop("m9 fp16", "caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh fp16'",
               "≈ 4 min. Lo que deberías ver: lo mismo, más rápido; en la época 1, algunos pasos <code>saltados</code> y la <code>escala</code> bajando desde 65,536 (el GradScaler buscando su escala)."),
        laptop("m9 acum", "caffeinate -i ssh laptop-dojo 'bash ~/dojo/entrenar/laptop/entrenar.sh acum'",
               "≈ 6 min. Lo que deberías ver: <code>batch=16 acumular=4 batch_efectivo=64</code> en la config, menos pasos por época que batches, y mucha menos memoria que FP32 con batch 48."),
    ],
    verifica="En <code>~/dojo/entrenar/</code> de la laptop: <code>escalera-cruda.txt</code>, <code>entrenamiento-fp32.txt</code>, <code>entrenamiento-fp16.txt</code> y <code>entrenamiento-acum.txt</code>, cada uno terminado en <code>### fin</code>, y <code>corridas/laptop-fp16/pesos.pt</code>.",
    ojo="Si una corrida muere con «bus error» o habla de shared memory, al <code>docker run</code> le falta <code>--ipc=host</code>. Si dice que torch.cuda no está disponible, es la estación 2 (el Toolkit). Y si cambiaste <code>entrenar.py</code> en la Mac, la laptop sigue corriendo el viejo hasta que lo copies.",
))

G.append(dict(n=10, id="listo", titulo="Lo de la laptop en tu Mac: comparar, exportar y listo",
    objetivo="Las 4 capturas de la laptop en entrada/, los pesos FP16 en corridas/, comparacion.md con tus números, modelo/ exportado de tus pesos, y los 11 checks en verde.",
    conceptos=["paridad", "clases-gruesas"],
    explica="Se traen las capturas a <code>entrada/</code> (las muestras van a <code>entrada/anteriores/</code>) y los pesos de la corrida FP16 a <code>corridas/laptop-fp16/</code>. Con eso, <code>comparar.py</code> ya habla de tu laptop, y <code>exportar.py</code> toma esos pesos (si existen, son los de omisión) para el <code>modelo/</code> que se lleva la Jetson. "
            "El último check junta todo: <code>comparacion.json</code> de las capturas de hoy (por sus huellas), <code>modelo/</code> de los pesos de la laptop si ya están, y las 13 clases en el mismo orden en <code>caso.env</code>, <code>datos/labels.json</code>, <code>modelo/labels.json</code> y el meta de los pesos. "
            f"Con las MUESTRAS, la recomendación es <b>{C_REC}</b>; con las tuyas, la de tu tarjeta. Si <code>comparacion.md</code> recomienda FP32, exporta esos: <code>python pipeline/exportar.py --pesos corridas/laptop-fp32/pesos.pt</code> (y tráelos antes).",
    codigo=[],
    comandos=[
        cmd("shasum -a 256 entrada/*.txt corridas/mac/*.txt | cut -c1-16,65-\npython -c \"import json; print(json.dumps(json.load(open('comparacion.json'))['huellas'], indent=1))\" | cut -c1-48", L("p10 huellas"), "Las mismas huellas en los archivos y en <code>comparacion.json</code>."),
        laptop("m10 traer", "mkdir -p entrada/anteriores && mv entrada/escalera-cruda.txt entrada/entrenamiento-*.txt entrada/anteriores/\nscp 'laptop-dojo:~/dojo/entrenar/*.txt' entrada/\nmkdir -p corridas && scp -r laptop-dojo:~/dojo/entrenar/corridas/laptop-fp16 corridas/\ngrep -c \"^### fin\" entrada/*.txt",
               "En tu Mac. Lo que deberías ver: cada uno de los 4 archivos con 1 «### fin», y <code>corridas/laptop-fp16/</code> con <code>pesos.pt</code> (≈ 94 MB)."),
        cmd("python pipeline/comparar.py", de_laptop("m10 comparar"), "En tu Mac, con tus capturas: FP32 contra FP16 en tu laptop."),
        cmd("python pipeline/exportar.py", de_laptop("m10 exportar"), "En tu Mac: el modelo del caso, de los pesos FP16 de tu laptop."),
        cmd(f"{V}", de_laptop("m10 verificar"), "En tu Mac, con todo lo tuyo: los 11 checks, y <code>listo</code> diciendo «tu laptop»."),
        cmd(f"{V}", L("final verificar"), "Con las MUESTRAS en entrada/ y los pesos del ensayo: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> en verde con lo tuyo: <code>listo</code> dice «tu laptop», la recomendación, que <code>modelo/</code> salió de la corrida de la laptop, y las 13 clases en el mismo orden en todos lados.",
    ojo="Si traes otras capturas, se rehace en orden: <code>comparar.py</code> y, si cambiaron los pesos, <code>exportar.py</code>. Las capturas viejas no se borran: van a <code>entrada/anteriores/</code>. Los pesos (94 MB) y el ONNX no van a git.",
))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas, tus corridas, las fotos, <code>caso.env</code> y los scripts de la laptop no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu laptop, de tu Mac o de una muestra, y dicho cuál: una muestra no es tu laptop, y el ensayo de la Mac no es el modelo del caso.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: el venv con PyTorch 2.15.0, onnx y onnxruntime, las muestras, los índices y caso.env del laboratorio.", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts de la laptop sanos: la imagen fija, la GPU y la memoria compartida en el docker run, y bajar.sh sin iconic images.", "check": "scripts"},
        {"n": 3, "objetivo": "La ficha y las 4 capturas en entrada/, completas, de la misma tarjeta y cada una en su archivo.", "check": "entrada"},
        {"n": 4, "objetivo": "Las 13 clases elegidas de los índices, con su label, contadas y medidas → datos/manifest.csv.", "check": "datos", "pista": "¿De dónde sale el label: del id del dataset o de la lista del caso?"},
        {"n": 5, "objetivo": "El modelo con su capa nueva y un paso en FP32 o FP16 mixto, con escalador y acumulación.", "check": "paso", "pista": "¿Cuándo se borran los gradientes si quieres sumar 4 batches?"},
        {"n": 6, "objetivo": "Una época que cuenta pasos, saltados y fotos por segundo; y la evaluación con su matriz de confusión.", "check": "epoca", "pista": "¿Qué pasa con el último batch si no completa el grupo de acumulación?"},
        {"n": 7, "objetivo": "La escalera de batches hasta el primer OOM.", "check": "escalera", "pista": "¿Qué error lanza PyTorch cuando no cabe, y qué hay que soltar después?"},
        {"n": 8, "objetivo": "La escalera chica y el ensayo en tu Mac → corridas/mac/.", "check": "mac"},
        {"n": 9, "objetivo": "FP32 contra FP16 en las 3 escaleras de muestra: batch máximo, aceleración, FP16 sano y la recomendación.", "check": "comparar", "pista": "¿En qué batch se comparan las dos velocidades?"},
        {"n": 10, "objetivo": "modelo/model.onnx con opset ≤ 13, revisado, con su paridad.", "check": "exportar", "pista": "¿El opset que pediste es el que dice el archivo?"},
        {"n": 11, "objetivo": "comparacion.json de las capturas de hoy, modelo/ de los pesos de la laptop, y las clases en el mismo orden en todos lados.", "check": "listo"},
    ],
}

# ---------------------------------------------------------------- fallas
def historia(falla_: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla_} romper") + "\n")


def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, arreglo, confirma=None):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(confirma_code, confirma if confirma is not None else F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check):
    return num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} sintoma"))


e["fallas"] = [
    falla("dynamo", "exportador", "exportar",
          f"<code>exportar.py</code> termina en ✗ y el archivo nuevo pesa 0.2 MB. <code>verificar.py exportar</code> dice: {sint('dynamo', 'exportar')}",
          ["la paridad falló", "el exportador escribió otro opset del que se pidió", "los pesos están mal"],
          "grep -n \"^OPSET\\|^EXPORTADOR\" caso.env\npython pipeline/exportar.py 2>&1 | grep -v \"^\\[paridad\\]\"\nls -la modelo/",
          f"<code>EXPORTADOR=clasico</code> en <code>caso.env</code>, borrar el <code>modelo/model.onnx.data</code> que dejó el nuevo y <code>python pipeline/exportar.py</code>. En PyTorch 2.15, <code>dynamo=True</code> escribe opset {DYN_OPSET} aunque le pidas 13 (lo avisa en un warning), y TensorRT 8.2 entiende hasta el 13. Bajarlo después con <code>onnx.version_converter</code> tampoco sale. El clásico está deprecado, pero es el que la Jetson del caso puede leer."),
    falla("bf16", "bf16", "paso",
          f"Nada truena en la Mac: BF16 corre en la CPU y en MPS. <code>verificar.py paso</code> dice: {sint('bf16', 'paso')}",
          ["la Mac no soporta BF16", "la laptop no tiene BF16 en hardware aunque PyTorch diga que sí", "el GradScaler no funciona con BF16"],
          "grep -n \"^DTYPE_MIXTO\" caso.env",
          "<code>DTYPE_MIXTO=float16</code>, con su GradScaler. BF16 no se desborda (tiene el rango de FP32) y por eso no pide escalador, pero los tensor cores de BF16 llegaron con Ampere (capacidad 8.0); la RTX 2060 es Turing (7.5). <code>torch.cuda.is_bf16_supported()</code> dice True porque por omisión cuenta la emulación: corre, sin la aceleración. Para saberlo de verdad: <code>is_bf16_supported(including_emulation=False)</code> o <code>torch.cuda.get_device_capability() &gt;= (8, 0)</code>.",
          confirma=F("bf16 confirma") + "\n" + F("bf16 demo")),
    falla("iconicas", "iconicas", "datos",
          f"<code>datos.py</code> ya no escribe el manifest. <code>verificar.py datos</code> dice: {sint('iconicas', 'datos')}",
          ["bajar.sh no bajó todas las fotos", "alguien agregó rutas que no son del dataset fijado", "classes.csv cambió"],
          "grep -n iconic mundo/grocery/train.txt\npython pipeline/datos.py --imprime 2>&1 | tail -1\nls datos/GroceryStoreDataset-*/dataset/",
          "<code>sed -i '' '/iconic/d' mundo/grocery/train.txt</code> y <code>python pipeline/datos.py</code>. Las iconic images son fotos de catálogo que los autores bajaron de terceros: no son suyas, y nada dice que la licencia MIT las cubra; <code>bajar.sh</code> ni siquiera las deja en el disco. Además, una foto de estudio no se parece a la que va a ver la cámara del súper."),
    falla("etiquetas", "clases-gruesas", "listo",
          f"Todo corre; <code>datos.md</code> trae las clases en orden alfabético. <code>verificar.py</code> dice en <code>datos</code>: {sint('etiquetas', 'datos')}",
          ["el modelo se entrenó mal", "la lista de clases cambió de orden después de entrenar", "datos.py tiene un bug"],
          "grep -n \"^CLASES_GRUESAS\" caso.env\ncat modelo/labels.json\npython pipeline/datos.py | tail -1\npython verificar.py listo",
          "El orden con el que se entrenó (está en <code>modelo/labels.json</code> y en el meta de <code>pesos.pt</code>) de vuelta en <code>CLASES_GRUESAS</code>, y <code>python pipeline/datos.py</code>. El modelo no sabe nombres: su salida 0 es «lo que tuvo label 0 al entrenar», y ese label salió de la posición en la lista. Con la lista reordenada, la Jetson diría Apple al ver un jugo, sin un solo error en pantalla. Cambiar el orden de verdad es volver a entrenar."),
    falla("sin-ipc", "dataloader", "scripts",
          f"En la laptop, la corrida FP16 muere a la mitad de la primera época. <code>verificar.py scripts</code> dice: {sint('sin-ipc', 'scripts')}",
          ["la GPU se quedó sin memoria", "al contenedor le falta memoria compartida para los workers", "el disco de WSL se llenó"],
          "grep -n -A2 \"docker run\" laptop/entrenar.sh",
          "De vuelta <code>--ipc=host</code> en el <code>docker run</code> (o <code>--shm-size=2g</code>, si prefieres un límite), y copiar <code>laptop/</code> otra vez a la laptop. Los 4 workers del DataLoader son otros procesos y le pasan los batches al principal por <code>/dev/shm</code>; Docker le da 64 MB al contenedor, y un batch de 96 fotos de 224 × 224 en float32 ya pesa ≈ 55 MiB. El README de PyTorch lo pide para usar su imagen con multiprocessing. <code>WORKERS=0</code> también lo evita, pero entonces el JPEG frena a la GPU."),
    falla("escalera-otra", "escalera", "entrada",
          f"<code>comparar.py</code> dice que FP16 da NaN y recomienda FP32. <code>verificar.py entrada</code> dice: {sint('escalera-otra', 'entrada')}",
          ["FP16 no sirve en tu laptop", "la escalera es de otra tarjeta", "el GradScaler está apagado"],
          "grep -A1 \"^### windows\" entrada/*.txt | grep -v \"^--\"\nls entrada/anteriores/",
          "La tuya está en <code>entrada/anteriores/</code>: de vuelta a <code>entrada/escalera-cruda.txt</code> y <code>python pipeline/comparar.py</code>. Cada captura dice de qué tarjeta es (la sección <code>windows</code>); antes de comparar, se revisa. Mezclar el batch máximo de una tarjeta con la exactitud de otra da una recomendación que no es de ninguna."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "Un ajuste fino de verdad: la ResNet-50 con pesos de ImageNet a 13 clases, con datos elegidos con su licencia y su orden de clases como contrato.",
    "FP32 contra FP16 mixto en la misma GPU: batch máximo, fotos por segundo, exactitud, y el GradScaler saltando pasos al principio.",
    "La acumulación de gradientes: el batch que no cabe, con la memoria de uno chico.",
    "El mismo entrenar.py en tu Mac (MPS) y en la laptop (CUDA en un contenedor), con capturas que dicen de qué tarjeta son.",
    "El modelo en ONNX con opset 13, revisado leyendo el archivo, con su paridad y todo lo que la Jetson necesita para servirlo.",
]

e["repaso"] = {
    "memo": f"<b>Entrenar en una GPU de casa, en una servilleta.</b> Ajuste fino: pesos de ImageNet + capa nueva de 13 clases, todo entrenable, AdamW con tasa chica, 5 épocas. "
            f"FP16 mixto = <code>autocast</code> (cuentas pesadas en FP16, pesos en FP32) + <code>GradScaler</code> (×65,536 para que los gradientes chicos no sean cero; salta el paso si hay inf). Casi duplica el batch (la cuenta: {PB32} → {PB16}) y en tensor cores acelera (la muestra: × {C_ACEL}). "
            "BF16 no necesita escalador, pero en Turing no tiene hardware. Acumular N batches = un batch N veces más grande con la memoria de uno; la pérdida se divide entre N. "
            f"Para la Jetson: ONNX con opset 13; en PyTorch 2.15, solo el exportador clásico lo escribe (el nuevo escribe {DYN_OPSET}). Paridad: mismo top-1 y ≤ 0.001. El orden de las clases viaja con el modelo.",
    "trampa": "Lo que parece cierto y no lo es: que FP16 siempre acelera (en MPS o en una GTX 16 no), que is_bf16_supported() dice si hay BF16 en hardware, que opset_version=13 garantiza opset 13, que reordenar la lista de clases es cosmético, que la primera época dice la velocidad, y que un DataLoader con workers funciona igual dentro de Docker.",
    "entrevista": [
        {"q": "¿Qué hace exactamente la precisión mixta con autocast y GradScaler?", "a": "autocast corre cada operación en el tipo que le conviene: convoluciones y matmul en FP16 (más rápidas en tensor cores, la mitad de memoria por activación), reducciones y la pérdida en FP32; los pesos maestros siguen en FP32. GradScaler multiplica la pérdida antes del backward para que los gradientes chicos no se vuelvan cero en FP16, los desescala antes del step, salta los pasos con inf o NaN y ajusta la escala."},
        {"q": "¿FP16 o BF16?", "a": "BF16 tiene el rango de FP32, no necesita loss scaling y es lo normal en Ampere o más nuevo. En Turing (RTX 20, GTX 16) no hay tensor cores de BF16: corre emulado, sin acelerar. Ahí FP16 con GradScaler. Y ojo: is_bf16_supported() cuenta la emulación por omisión."},
        {"q": "Tu batch ideal no cabe en la GPU. ¿Qué haces?", "a": "Precisión mixta (casi la mitad de memoria por foto), acumulación de gradientes (N micro-batches, pérdida ÷ N, un step) y, si hace falta, checkpointing de activaciones. Ojo con BatchNorm: con micro-batches chicos, sus estadísticas son del micro-batch, no del efectivo."},
        {"q": "Exportas a ONNX con opset_version=13 y el runtime del dispositivo lo rechaza. ¿Qué revisas?", "a": "El opset que quedó escrito en el archivo (onnx.load(...).opset_import), no el que pedí. Con el exportador nuevo de PyTorch (dynamo=True) puede salir uno mayor; para opsets viejos, el exportador TorchScript (dynamo=False). Y la paridad contra PyTorch con batch 1 y con batch N."},
        {"q": "¿Cómo sabes que el modelo exportado es el mismo que entrenaste?", "a": "Paridad: las mismas fotos preprocesadas igual en PyTorch y en el runtime, mismo top-1 y diferencia máxima de logits bajo un umbral (FP32 contra FP32, ~1e-3). Y huellas: de qué pesos salió el ONNX, con qué orden de clases y qué preprocesado viajan con él."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/gpu-casa-entrenar/CLAUDE.md",
    "guiado": "content/estaciones/gpu-casa-entrenar/prompts/guiado.md",
    "solo": "content/estaciones/gpu-casa-entrenar/prompts/solo.md",
    "romper_ayuda": "content/estaciones/gpu-casa-entrenar/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/gpu-casa-entrenar/prompts/romper-solo.md",
}

(APP / "content/estaciones/gpu-casa-entrenar.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
