"""Arma content/estaciones/borde-tensorrt.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/b2 ~/dojo-a4 && bash probar-fallas.sh /ruta/b2 ~/dojo-a4   # deja /ruta/b2.log y /ruta/b2-fallas.log
    python3 contenido.py /ruta/b2 ~/dojo-a4                                         # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, el código de cada paso sale
de los archivos de esta solución (o del kit, si es del kit) y cada cifra del texto se lee de los logs con num(). Lo que
solo pasa en la Jetson (por SSH) y lo que la Mac hace con la Jetson va con «donde: jetson» o «donde: mac-jetson», y su
salida sale de corridas/jetson.log, o queda null hasta que el dueño corra la hoja de la fase B2
(docs/plan-dojo-gpu-casa-y-borde.md). Lo que sale de una muestra se dice muestra.
"""
import ast
import getpass
import json
import re
import sys
from pathlib import Path

if len(sys.argv) < 3:
    sys.exit("uso: python3 contenido.py <carpeta de probar.sh> <carpeta de la estación 4>")
CARPETA = Path(sys.argv[1])
A4 = str(Path(sys.argv[2]).resolve())
SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-tensorrt"
APP = SOL.parent.parent
RUTA = str(CARPETA)


def limpia(t: str) -> str:
    """Las rutas y el usuario de la máquina de prueba, como los vería la persona en su kit."""
    t = t.replace(RUTA + "-prueba", "/tmp/dojo-prueba").replace(RUTA + "-llevar", ".").replace(A4, "~/dojo-a4")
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


def L2(nombre: str, hasta: str) -> str:
    """Una sección cuya salida trae a su vez líneas «### …» (una captura): de su encabezado hasta el de la siguiente."""
    i = LOG.index(f"### {nombre}\n") + len(f"### {nombre}\n")
    return LOG[i:LOG.index(f"\n### {hasta}\n", i)].strip("\n")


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
    """Un comando que corre en la Jetson (o en la Mac con la Jetson): su salida sale de corridas/jetson.log o queda pendiente."""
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
assert CASO["OPSET_MAX"] == "13" and CASO["FPS_NVIDIA"] == "36" and CASO["FPS_META"] == "15" and CASO["LAT_META_MS"] == "100", CASO
assert CASO["WORKSPACE_MIB"] == "1024" and CASO["MODO_ENERGIA"] == "0" and CASO["PRECISIONES"] == "fp32,fp16", CASO

PRES = L("pc presupuesto")
META_MS = num(r"→ ([\d.]+) ms por foto", PRES)
NV_MS = num(r"FPS → ([\d.]+) ms solo la red", PRES)
RESTO_MS = num(r"lo que le queda al resto: ([\d.]+) ms", PRES)
WS = L("pc workspace")
WS_TOTAL = num(r"= ([\d,]+) MiB · sin escritorio", WS)
WS_MARGEN = num(r"margen: ([\d,]+) MiB", WS)
FP = L("pc fp16")
PESOS = num(r"FP32: ([\d,]+) pesos", FP)
MIB32 = num(r"FP32: [\d,]+ pesos × 4 B =\s+([\d.]+) MiB", FP)
MIB16 = num(r"FP16: [\d,]+ pesos × 2 B =\s+([\d.]+) MiB", FP)
EV = L("pc evaluar")
EV32 = num(r"fp32: .*?≈ ([\d.]+) min", EV)
EV16 = num(r"fp16: .*?≈ ([\d.]+) min", EV)
SESGO = L("p2 contenedor")
S_DMAX = num(r"dmax ([\d.]+)", SESGO)
S_DMED = num(r"diferencia media ([\d.]+)", SESGO)
S_PCT = num(r"valores distintos ([\d.]+) %", SESGO)
S_UNI = num(r"vale ≈ ([\d.]+)", SESGO)
S_NIV = f"{float(S_DMAX) / float(S_UNI):.0f}"
LLEVAR = L("p2 llevar")
VIAJA = num(r"lo que viaja: (\S+)", LLEVAR)
N_FOTOS = num(r"las fotos: (\d+) de test", LLEVAR)
MB_FOTOS = num(r"\(13 clases\),\s+(\S+)", LLEVAR)
ORT_DMAX = num(r"dmax ([\d.e-]+), top-1", LLEVAR)
CONS = L("p4 construccion")
MIB_E32 = num(r"fp32: ok · FP32 · [\d.]+ s · (\d+) MiB", CONS)
MIB_E16 = num(r"fp16: ok · FP32\+FP16 · [\d.]+ s · (\d+) MiB", CONS)
REN = L("p5 rendimiento")
Q32 = num(r"medir-fp32\s+MAXN\s+([\d.]+) qps", REN)
Q16 = num(r"medir-fp16\s+MAXN\s+([\d.]+) qps", REN)
Q5W = num(r"medir-fp16-5w\s+5W\s+([\d.]+) qps", REN)
EXA = L("p6 exactitud")
EX32 = num(r"\[fp32\] \d+/\d+ bien \(([\d.]+%)\)", EXA)
EX16 = num(r"\[fp16\] \d+/\d+ bien \(([\d.]+%)\)", EXA)
PE32 = num(r"\[fp32\].*?paridad del engine dmax ([\d.]+)", EXA)
PE16 = num(r"\[fp16\].*?paridad del engine dmax ([\d.]+)", EXA)
PP16 = num(r"\[fp16\].*?punta a punta dmax ([\d.]+)", EXA)
TAB = L("p7 tabla")
MS32 = num(r"\[fp32\] ([\d.]+) ms por foto · ([\d.]+) FPS", TAB)
MS16 = num(r"\[fp16\] ([\d.]+) ms por foto", TAB)
FPS16 = num(r"\[fp16\] [\d.]+ ms por foto · ([\d.]+) FPS", TAB)
P99_16 = num(r"p99 ([\d.]+) ms \(sí\)", L("p7 md"))
assert "elegida: fp16" in TAB and "BGR" not in TAB


def historia(falla: str) -> str:
    return num(r"⚠ Historia: (.*?)\n", F(f"{falla} romper") + "\n")


e = {
    "id": "tensorrt", "patron": "edge", "rama": "borde", "etapa": "modelo", "num": 2,
    "titulo": "Del modelo al borde: la ResNet-50 compilada con TensorRT en la Jetson", "nav": "Del modelo al borde",
    "pregunta": "Tienes un modelo que en tu Mac responde bien y un archivo ONNX con su contrato. ¿Cómo lo conviertes en algo que la Jetson corra rápido, "
                "cómo sabes que sigue respondiendo lo mismo, y con qué números decides entre FP32, FP16 e INT8?",
    "version": "2026-12-13",
}

e["mapa"] = {
    "resumen": "La Jetson que dejó lista la estación 1 todavía no sabe nada del súper. Aquí le llevas el modelo de la estación 4 de «Tu GPU en casa»: una <b>ResNet-50</b> de 13 clases, exportada a <b>ONNX</b> (un formato neutral) con <b>opset 13</b>, con su contrato (las clases en orden, la receta del preprocesado y lo que respondió PyTorch con 32 fotos). "
               "En la Jetson, <b>TensorRT</b> 8.2 (el compilador de modelos de NVIDIA que trae JetPack 4.6) convierte ese ONNX en un <b>engine</b>: un archivo hecho a la medida de esa GPU. Lo compilas tres veces: en <b>FP32</b>, en <b>FP16</b> y en <b>INT8</b> sin calibrar, para ver por qué no. "
               "Mides cada engine con <code>trtexec</code>, clasificas las 1,601 fotos de prueba en la Jetson con el mismo preprocesado de la estación 4, y comparas con lo que dio PyTorch. "
               "En tu Mac escribes tres programas: <code>motores.py</code> lee los logs de TensorRT, <code>exactitud.py</code> califica las fotos y la <b>paridad</b>, y <code>tabla.py</code> decide con una tabla de exactitud contra latencia qué engine se lleva la estación 3. "
               "<b>Dónde corre:</b> llevar y traer, y lo que escribes, en tu Mac; compilar, medir y clasificar, en la Jetson por SSH. Mientras no traigas lo tuyo, el kit trae <b>muestras</b> del laboratorio con la forma exacta de una captura real.",
    "entra": [
        "la Jetson Nano de la estación 1: JetPack 4.6.x (TensorRT 8.2.1, CUDA 10.2, Python 3.6.9), sin escritorio, en MAXN, con <code>ssh jetson-dojo</code>",
        "la carpeta de la estación 4 de «Tu GPU en casa» en tu Mac (<code>~/dojo-a4/</code>): <code>modelo/</code> con <code>model.onnx</code> (opset 13) y su contrato, las fotos del Grocery Store Dataset y su venv. Sin ella, el plan B: una ResNet-50 con los pesos públicos de ImageNet",
        "tu Mac con Python 3.10 o más nuevo y Docker (para probar los scripts de la Jetson en un Ubuntu 18.04 como el suyo)",
    ],
    "sale": [
        "en la Jetson: <code>~/dojo/motores/resnet50-fp32.engine</code>, <code>-fp16.engine</code> e <code>-int8.engine</code>, y sus capturas",
        "<code>pipeline/motores.py</code> → <code>motores.json</code> y <code>motores.md</code>: qué sabe hacer la GPU, cómo salió cada engine y qué tan rápido corre",
        "<code>pipeline/exactitud.py</code> → <code>exactitud.json</code> y <code>exactitud.md</code>: exactitud, paridad con PyTorch y milisegundos por foto",
        "<code>pipeline/tabla.py</code> → <code>tabla.md</code> (la tabla de exactitud contra latencia, contra los 36 FPS de NVIDIA) y <code>decision.json</code>: el engine que se lleva la estación 3",
    ],
    "escala": [
        {"que": "El modelo", "ref": "una ResNet-50 de 13 clases, entrenada en la GPU de la oficina y exportada a ONNX con opset 13",
         "taller": "la tuya, de la estación 4 (≈ 94 MB). Sin ella: la de ImageNet (1,000 clases), que mide velocidad pero no exactitud del súper"},
        {"que": "El compilador", "ref": "TensorRT 8.2.1 en cada Jetson: el engine se compila en el equipo que lo corre",
         "taller": "el mismo, en tu Jetson: <code>trtexec</code> en <code>/usr/src/tensorrt/bin/</code>"},
        {"que": "La meta", "ref": f"≥ {CASO['FPS_META']} FPS y ≤ {CASO['LAT_META_MS']} ms de la foto al veredicto, con 99 de cada 100 fotos",
         "taller": f"lo mismo, sin la cámara (llega en la estación 3). Con la muestra: FP16 a {FPS16} FPS de punta a punta"},
        {"que": "La prueba", "ref": f"las {N_FOTOS} fotos de prueba del súper, que el modelo nunca vio, y 32 con la respuesta exacta de PyTorch",
         "taller": f"las mismas: viajan a la Jetson ({MB_FOTOS}) con el modelo, ≈ {VIAJA} en total"},
    ],
}

# ---------------------------------------------------------------- precálculos
e["precalculos"] = {
    "intro": "Antes de compilar nada, las cuentas de servilleta del borde: cuánto tiempo hay por foto, si el builder cabe en la memoria, cuánto pesa el modelo en cada precisión, cuánto tarda clasificar las fotos de prueba y qué tanto cambia una foto en otra Pillow. "
             "Cada una en la bodega (con los supuestos del caso) y en tu equipo (con las muestras del kit, o tu Mac, hasta que traigas lo tuyo).",
    "cuentas": [
        {"id": "presupuesto", "pregunta": "¿Cuánto tiempo hay por foto?",
         "formula": "ms por foto = 1000 ÷ FPS. La meta de punta a punta contra lo que NVIDIA dice que tarda solo la red",
         "ref": {"cuenta": f"{CASO['FPS_META']} FPS de la meta; {CASO['FPS_NVIDIA']} FPS que publicó NVIDIA para la ResNet-50 de 224 × 224 en la Nano (FP16, batch 1, JetPack 4.2)", "valor": f"{META_MS} ms por foto en total; la red sola, {NV_MS} ms"},
         "taller": {"cuenta": "lo que le queda a leer la foto, preprocesarla y decidir", "valor": f"{META_MS} − {NV_MS} = {RESTO_MS} ms, si tu engine llega a lo de NVIDIA"},
         "decide": "Si la red sola se come casi todo el presupuesto, no hay espacio para el preprocesado en la CPU: por eso la tabla decide con la foto completa, no con lo que dice trtexec.",
         "conceptos": ["latencia-throughput", "punta-a-punta"],
         "comprueba": cmd(PY("pc presupuesto"), PRES, "En tu Mac, con caso.env.")},
        {"id": "workspace", "pregunta": "¿Cabe el builder en la Jetson?",
         "formula": "WORKSPACE_MIB + RESERVA_CONSTRUIR_MIB ≤ lo disponible sin escritorio (estación 1)",
         "ref": {"cuenta": "TensorRT prueba varias formas de calcular cada capa; el workspace es la memoria de trabajo que le dejas para eso", "valor": "trtexec 8.2 usa 16 MiB si no le dices otra cosa: algunas tácticas no caben"},
         "taller": {"cuenta": f"1,024 MiB de workspace + 1,300 del builder (supuestos del kit) contra ≈ 2,800 sin escritorio", "valor": f"{WS_TOTAL} MiB: cabe, con {WS_MARGEN} MiB de margen. Con 2,048 ya no"},
         "decide": "<code>construir.sh</code> revisa <code>MemAvailable</code> antes de llamar a trtexec y se detiene si no alcanza: un builder sin memoria muere a la mitad, después de minutos.",
         "conceptos": ["workspace"],
         "comprueba": cmd(PY("pc workspace"), WS, "En tu Mac, con caso.env.")},
        {"id": "fp16", "pregunta": "¿Cuánto pesa la ResNet-50 en FP32, FP16 e INT8?",
         "formula": "pesos × bytes por número: 4 en FP32, 2 en FP16, 1 en INT8",
         "ref": {"cuenta": f"{PESOS} pesos (la ResNet-50 de torchvision con la cabeza de 13 clases)", "valor": f"{MIB32} MiB en FP32, {MIB16} MiB en FP16"},
         "taller": {"cuenta": "los engines de la muestra", "valor": f"{MIB_E32} MiB el de FP32 y {MIB_E16} MiB el de FP16: los pesos más lo que TensorRT guarda de cada capa"},
         "decide": "FP16 pesa la mitad, lee la mitad de memoria por foto y la GPU de la Nano hace el doble de cuentas por segundo en FP16 (NVIDIA publica 472 GFLOPS en FP16; en FP32, la cuenta da ≈ 236: 128 núcleos × 2 operaciones × 921.6 MHz). INT8 pesaría la cuarta parte, pero sin calibración no sirve.",
         "conceptos": ["precision"],
         "comprueba": cmd(PY("pc fp16"), FP, "En tu Mac.")},
        {"id": "evaluar", "pregunta": "¿Cuánto tarda clasificar las fotos de prueba en la Jetson?",
         "formula": "fotos × (preprocesado + inferencia) por foto, más cargar el engine",
         "ref": {"cuenta": f"{N_FOTOS} fotos; ≈ 14 ms de preprocesado en la CPU (supuesto) y la red, de la medición de muestra", "valor": f"FP32 ≈ {EV32} min, FP16 ≈ {EV16} min"},
         "taller": {"cuenta": "tu evaluar.py lo dice al final («✓ 1601 fotos en … s»)", "valor": "dos corridas, una por engine: unos minutos, con la Jetson sin otra cosa corriendo"},
         "decide": "Es corto: se clasifican todas, no una muestra. Una prueba con <code>--limite</code> sirve para ver que corre, pero la tabla la rechaza.",
         "conceptos": ["punta-a-punta"],
         "comprueba": cmd(PY("pc evaluar"), EV, "En tu Mac. Los 14 ms son un supuesto: tu primera corrida los mide.")},
        {"id": "pillow", "pregunta": "¿Cuánto cambia una foto si la decodifica otra Pillow?",
         "formula": "un nivel de color (1 de 255) en el tensor normalizado vale 1/255 ÷ 0.229 (la desviación del rojo); dmax ÷ eso = niveles",
         "ref": {"cuenta": "el mismo preprocess.py, con la Pillow de tu Mac (libjpeg-turbo) y la 8.4.0 de la Jetson (libjpeg 9)", "valor": f"un nivel vale ≈ {S_UNI} en el tensor"},
         "taller": {"cuenta": "las 32 fotos de la paridad, en un contenedor como la Jetson (medido en la Mac)", "valor": f"dmax {S_DMAX} (≈ {S_NIV} niveles en algún pixel), diferencia media {S_DMED}; {S_PCT} % de los valores no son idénticos"},
         "decide": "La paridad del engine se mide con los tensores exactos de la Mac (si no, mezclarías el engine con el decodificador); la de punta a punta se reporta. Lo que sí sería un error es otro preprocess.py: eso lo revisa la huella.",
         "conceptos": ["skew", "paridad"],
         "comprueba": cmd("bash mac/llevar.sh ~/dojo-a4 --local /tmp/dojo-prueba\nbash mac/contenedor.sh --dojo /tmp/dojo-prueba python3 /mac/sesgo.py /root/dojo", SESGO,
                          "En tu Mac, con Docker: la primera vez <code>contenedor.sh</code> arma un Ubuntu 18.04 de ARM con lo que instala <code>preparar.sh</code> (≈ 1 min).")},
    ],
}

# ---------------------------------------------------------------- conceptos
def c(id_, termino, en, def_, analogia, importa, trampa):
    assert len(def_) <= 220, (id_, len(def_))
    return {"id": id_, "termino": termino, "en": en, "def": def_, "analogia": analogia, "importa": importa, "trampa": trampa}


e["conceptos"] = [
    c("onnx-opset", "ONNX y el opset", "ONNX, operator set version",
      "ONNX es un formato de archivo para redes neuronales que leen muchos programas. El opset es la versión del catálogo de operaciones que usa el archivo: cada número agrega o cambia operaciones.",
      "Como un documento guardado «compatible con Word 2010»: el que lo abre tiene que entender esa versión.",
      "TensorRT 8.2 documenta operaciones hasta el opset 13. Por eso la estación 4 exporta con opset_version=13 y el exportador clásico.",
      "Creer que el número no importa porque el parser no se queja: puede fallar a la mitad, o construir otra cosa."),
    c("tensorrt-engine", "TensorRT y el engine", "TensorRT, serialized engine (plan)",
      "TensorRT es el compilador de NVIDIA: lee el ONNX, junta capas, elige la forma más rápida de calcular cada una en esa GPU y guarda el resultado, el engine, un archivo binario listo para correr.",
      "Como una receta adaptada a una cocina concreta: con sus hornos, sus tiempos y sus atajos. En otra cocina no sirve.",
      "Es lo que hace que la Nano llegue a decenas de fotos por segundo. Se compila en la misma Jetson y con la misma versión de TensorRT que lo va a correr.",
      "Copiar un engine de otra máquina o de otra versión: no se puede leer, o corre con tácticas de otra GPU."),
    c("trtexec", "trtexec", "trtexec command-line tool",
      "El programa de línea de comandos que viene con TensorRT: compila un ONNX a engine (--onnx, --saveEngine) y mide un engine (--loadEngine), con un resumen de latencias al final.",
      "Como el banco de pruebas de un taller: arma el motor y luego lo pone a girar con un tacómetro.",
      "No hay que escribir código para compilar ni para medir: su log es lo que lees en la Mac.",
      "Leer la primera línea de latencia: es la de una sola corrida; el resumen («Performance summary») es la buena."),
    c("workspace", "El workspace del builder", "builder workspace size",
      "La memoria de trabajo que TensorRT puede usar mientras prueba cada forma de calcular una capa. En trtexec 8.2 es --workspace, en MiB; si no se dice, 16.",
      "Como la mesa de trabajo de un carpintero: con más mesa prueba más armados; si la mesa no cabe en el cuarto, no trabaja.",
      "En la Nano sale de los mismos 4 GB que usan el sistema y el builder: muy poco descarta tácticas; demasiado, y el builder muere.",
      "Subirlo «porque más es mejor» sin ver la memoria disponible: el kernel mata al builder tras minutos de trabajo."),
    c("precision", "FP32, FP16 e INT8", "floating point 32/16 bits, 8-bit integer",
      "Cuántos bits ocupa cada número del modelo: FP32 usa 32 (el de entrenar), FP16 usa 16 (menos decimales, menos rango) e INT8 usa 8 (enteros, con una escala por tensor).",
      "Como medir con regla de milímetros, de centímetros o a ojo: cada vez cabe más, y se pierde detalle.",
      "Menos bits = menos memoria y más velocidad, si la GPU tiene instrucciones para ese tamaño. La Nano corre FP16 rápido; INT8 no.",
      "Suponer que FP16 cambia la respuesta: en una CNN casi nunca. Se mide (paridad y acuerdo), no se adivina."),
    c("calibracion", "Calibración de INT8", "INT8 calibration, dynamic range",
      "Para pasar a INT8, TensorRT necesita el rango de valores de cada tensor. La calibración lo mide con fotos reales. Sin ella, trtexec pone rangos inventados (2 y 4): el engine corre, pero responde basura.",
      "Como cambiar de moneda sin saber el tipo de cambio: haces la cuenta, pero el resultado no vale.",
      "Por eso el engine INT8 de esta estación no compite en la tabla: es para ver qué dice TensorRT, no para clasificar.",
      "Ver un engine INT8 que «construyó bien» y creer que sirve: construir no es calibrar."),
    c("compute-capability", "Compute capability y Maxwell", "CUDA compute capability, Maxwell architecture",
      "Un número que dice qué instrucciones tiene una GPU de NVIDIA. La de la Nano es Maxwell, compute capability 5.3: tiene FP16 rápido, pero no instrucciones de INT8 rápidas ni Tensor Cores.",
      "Como el año de un coche: decide qué accesorios trae, sin importar cuánto le metas.",
      "TensorRT lo dice: platform_has_fast_fp16 y platform_has_fast_int8. capacidades.py lo lee en tu Jetson antes de compilar.",
      "Copiar los números de INT8 de una GPU moderna: en la Nano no hay de dónde salgan."),
    c("binding", "Bindings y la memoria de la GPU", "engine bindings, cudaMalloc/cudaMemcpy",
      "Cada entrada o salida del engine es un binding, con su forma. Para correrlo: reservar memoria en la GPU (cudaMalloc), copiar la foto (cudaMemcpy), ejecutar (execute_v2) y copiar la respuesta de vuelta.",
      "Como dejar la ropa en la tintorería: la llevas, la procesan allá y la recoges; no se lava en tu casa.",
      "motor.py lo hace con ctypes contra libcudart (la biblioteca de CUDA que trae JetPack), sin instalar pycuda.",
      "Olvidar que el batch es dinámico: hay que fijar la forma de la entrada (set_binding_shape) antes de ejecutar."),
    c("latencia-throughput", "Latencia, p99 y throughput", "latency percentiles, throughput (qps)",
      "Latencia: cuánto tarda una foto. p50 es la mediana; p99, la que solo 1 de cada 100 supera. Throughput: cuántas fotos por segundo (qps) salen en total.",
      "Como una caja del súper: cuánto esperas tú (latencia) contra cuántos clientes atiende por hora (throughput).",
      "La meta del caso habla de las dos: 15 FPS y ≤ 100 ms con el p99. Una banda no espera al promedio.",
      "Usar el promedio como si fuera lo peor: una foto lenta de cada 100 es una caja abierta en la banda."),
    c("paridad", "Paridad", "numerical parity (max abs diff, top-1 agreement)",
      "Comprobar que el engine responde lo mismo que el modelo original con las mismas entradas: la diferencia más grande entre logits (dmax) y si la clase ganadora (top-1) es la misma.",
      "Como comparar una traducción con el original frase por frase, no solo el título.",
      "Es la prueba de que compilar no rompió el modelo. La estación 4 dejó paridad.json con lo que dijo PyTorch para 32 fotos.",
      "Medirla con tensores hechos por otra Pillow: estarías midiendo el decodificador, no el engine."),
    c("skew", "Training-serving skew", "training-serving skew",
      "Cuando el sistema que sirve prepara los datos distinto del que entrenó: otro recorte, otro orden de canales, otro decodificador. El modelo ve fotos que nunca vio.",
      "Como entrenar a alguien con fotos a color y examinarlo con fotos en sepia.",
      "Por eso jetson/preprocess.py es byte por byte el de la estación 4, y la paridad de punta a punta se reporta.",
      "Copiar el preprocesado de un tutorial (OpenCV lee en BGR, no en RGB): nada truena y la exactitud cae."),
    c("punta-a-punta", "Latencia de punta a punta", "end-to-end latency",
      "Lo que tarda una foto completa: leerla, decodificarla y preprocesarla en la CPU, pasarla por la red en la GPU y leer la respuesta. trtexec solo mide la red.",
      "Como el tiempo de un envío: no es solo el camión, también empacar y entregar.",
      "La tabla decide con esto (de evaluar.py), no con los qps de trtexec: es lo que verá la banda.",
      "Prometer los FPS de trtexec: en la Nano, el preprocesado en la CPU también cuenta."),
    c("python36-paquetes", "numpy y Pillow en Python 3.6", "Python 3.6 packages (apt numpy, pip --user)",
      "La Jetson trae Python 3.6.9. El numpy va de apt (1.13.3): el 1.19.5 de pip truena con «Illegal instruction» en la Nano. Pillow 8.4.0 es la última para 3.6, y pide pip 21.3.1.",
      "Como comprar refacciones para un coche viejo: tienen que ser de su modelo, aunque haya más nuevas.",
      "preparar.sh instala exactamente eso, en --user, sin tocar lo de JetPack.",
      "pip install numpy en la Nano: instala uno que no corre ahí."),
    c("modo-energia", "El modo de energía en cada medición", "nvpmodel power mode",
      "La Nano mide distinto en MAXN (0, 10 W) que en 5W (1, 2 núcleos y la GPU a 640 MHz). medir.sh anota nvpmodel -q en cada captura.",
      "Como cronometrar a un corredor: con tenis o con botas no es la misma carrera.",
      "Una tabla que mezcla modos compara cosas distintas: tabla.py saca la medición que no es del modo del caso.",
      "Medir en 5W por ahorrar batería y concluir que FP16 «no llega»."),
]

# ---------------------------------------------------------------- el mundo
e["mundo"] = {
    "resumen": "El kit tiene tres mitades. <b>Para la Jetson</b> (Python 3.6 y bash, en <code>~/dojo/tensorrt/</code>): <code>preparar.sh</code> (numpy y Pillow, una vez), <code>capacidades.py</code>, <code>construir.sh</code> y <code>medir.sh</code> (trtexec con tegrastats al lado), <code>motor.py</code>, <code>inferir.py</code> y <code>evaluar.py</code> (el engine desde Python, sin pycuda), y <code>preprocess.py</code>, byte por byte el de la estación 4. "
               "<b>Para tu Mac, con la Jetson</b>: <code>llevar.sh</code> (el modelo, su contrato, las fotos y los scripts, por SSH) y <code>traer.sh</code> (las capturas, de vuelta). "
               "<b>Para tu Mac, solo</b>: lo que escribes, <code>contenedor.sh</code> (un Ubuntu 18.04 como la Jetson, en Docker) y 21 <b>muestras</b> (10 capturas del laboratorio, 5 variantes que salen mal a propósito y un contrato) con la forma exacta de las reales: no son de ninguna Jetson.",
    "trae": [
        {"que": "jetson/construir.sh y jetson/medir.sh", "detalle": "<code>trtexec --onnx … --saveEngine … --workspace=1024 --shapes=input:1x3x224x224 --buildOnly</code> (más <code>--fp16</code> o <code>--int8</code>), y <code>trtexec --loadEngine … --warmUp=2000 --duration=30</code>. Antes de compilar revisan el opset (≤ 13) y la memoria; cada captura lleva <code>nvpmodel -q</code> y <code>tegrastats</code>."},
        {"que": "jetson/motor.py, inferir.py y evaluar.py", "detalle": "El engine desde Python 3.6 con la API de TensorRT 8.2 (<code>deserialize_cuda_engine</code>, <code>execute_v2</code>) y la memoria de la GPU por <code>ctypes</code> contra <code>libcudart</code>. <code>evaluar.py</code> clasifica todas las fotos y hace dos paridades: con los tensores de la Mac (el engine) y con los suyos (punta a punta)."},
        {"que": "mac/llevar.sh, traer.sh, tensores.py y contenedor.sh", "detalle": f"<code>llevar.sh</code> revisa el opset, que el ONNX sea el de <code>export.json</code> y que los dos <code>preprocess.py</code> sean el mismo, arma los 32 tensores de la paridad con el venv de la estación 4 y manda ≈ {VIAJA}. <code>contenedor.sh</code> corre lo de <code>jetson/</code> en tu Mac con el Python, el numpy y la Pillow de la Jetson."},
        {"que": "caso.env", "detalle": "Los números del caso, cada uno con su fuente: el opset (13), el workspace y la reserva del builder, la memoria sin escritorio (de la estación 1), el calentamiento y la duración de las mediciones, los 36 FPS de NVIDIA, la meta (15 FPS, 100 ms), los umbrales de paridad, caída y acuerdo, y la huella del preprocesado."},
        {"que": "verificar.py y romper.py", "detalle": "Los 9 checks (de <code>mundo</code> a <code>listo</code>) y las 6 fallas: un ONNX de opset 18 aceptado, un workspace que no cabe, el preprocesado en BGR, un script de la Jetson con algo de Python 3.7, una medición en 5 W y las clases reordenadas."},
    ],
    "tu_pipeline": [
        {"archivo": "pipeline/motores.py", "hace": "Pasos 3 a 5: las secciones de una captura, cada línea del log de trtexec, la construcción, el rendimiento y lo que sabe hacer la GPU."},
        {"archivo": "pipeline/exactitud.py", "hace": "Paso 6: leer la captura de evaluar.py, la exactitud por clase, la paridad contra PyTorch y el acuerdo entre FP16 y FP32."},
        {"archivo": "pipeline/tabla.py", "hace": "Paso 7: una fila por precisión (¿compite?, ¿cuánto tarda la foto completa?) y la decisión."},
    ],
    "requisitos": [
        "Una Mac con Python 3.10 o más nuevo (se probó con 3.14.3), sin paquetes para tu código, y Docker para <code>contenedor.sh</code>",
        "La carpeta de la estación 4 de «Tu GPU en casa» (<code>~/dojo-a4/</code>, con su venv) o, si no la tienes, el plan B con ese mismo venv",
        "La Jetson de la estación 1, con ≈ 500 MB libres en la microSD (el modelo, las fotos y tres engines) y la fuente de barril: compilar la pone a trabajar varios minutos",
    ],
    "sustituciones": [
        {"nube": "La Jetson del laboratorio", "local": "Las MUESTRAS del laboratorio en entrada/, hasta que traigas tus capturas", "diferencia": "Tienen la forma exacta de las reales, pero ningún engine se compiló para escribirlas: motores, exactitud y tabla lo dicen («con MUESTRAS») hasta que pongas las tuyas."},
        {"nube": "Tu modelo de la estación 4", "local": "La ResNet-50 de ImageNet (mac/resnet50-imagenet.py, con el venv de la estación 4)", "diferencia": "Mismo tamaño y misma forma, 1,000 clases: compila y se mide igual, la paridad funciona, pero la exactitud del súper no se puede calcular (export.json dice \"imagenet\": true)."},
        {"nube": "trtexec para compilar", "local": "La API de Python de TensorRT (builder, parser de ONNX)", "diferencia": "Hace lo mismo con más código. trtexec ya viene en JetPack y su log es el material de lectura; el Python se queda para inferir."},
    ],
    "arranque": "unzip borde-tensorrt.zip && cd borde-tensorrt\npython3 verificar.py mundo scripts contrato capturas",
    "python": "python3",
}

# ---------------------------------------------------------------- el guiado
G = []
G.append(dict(n=0, id="mundo", titulo="El kit en tu Mac",
    objetivo="Python 3.10 o más, las 21 muestras, caso.env con las cifras del laboratorio, los scripts sanos y el contrato y las capturas en entrada/.",
    conceptos=["tensorrt-engine"],
    explica="Lo que se piensa en esta estación corre en tu Mac; lo que se compila y se mide, en la Jetson, con los scripts del kit. En la Mac no hace falta nada más que Python (y Docker para probar lo de la Jetson): tu código no usa paquetes. "
            "<code>verificar.py mundo scripts contrato capturas</code> revisa Python, las muestras y <code>caso.env</code>; que los scripts de la Jetson sean de Python 3.6, que <code>preprocess.py</code> sea el de la estación 4 y que <code>construir.sh</code> y <code>medir.sh</code> tengan sus guardas; que el contrato de <code>entrada/contrato/</code> sea el que dice <code>export.json</code>; y que las 10 capturas estén completas. Los demás checks fallan: el esqueleto todavía no hace nada.",
    codigo=[],
    comandos=[
        cmd("python3 --version", L("p0 python")),
        cmd("find . -path ./.taller -prune -o -path ./mundo/esqueleto -prune -o -path ./mundo/muestras -prune -o -name __pycache__ -prune -o -type f -print | sort", L("p0 arbol"), "Lo que trae el kit. Lo tuyo: <code>pipeline/</code>."),
        cmd(f"{V} mundo scripts contrato capturas", L("p0 verificar")),
        cmd(f"{V} construir medir exactitud tabla listo", L("p0 esqueleto"), "Es lo esperado: el esqueleto todavía no hace nada."),
    ],
    verifica="<code>verificar.py mundo scripts contrato capturas</code> en verde (si el contrato y las capturas son muestras, lo dice).",
    ojo="Esta estación necesita la estación 1 terminada (la Jetson sin escritorio, en MAXN y con <code>ssh jetson-dojo</code>) y el modelo de la estación 4. Sin ese modelo, el plan B del paso 2.",
))

G.append(dict(n=1, id="scripts", titulo="Los scripts: dónde corre cada uno, y los de la Jetson en su Python",
    objetivo="Saber qué hace cada script y en qué máquina corre, y probar los de la Jetson en un contenedor con su Python, su numpy y su Pillow.",
    conceptos=["python36-paquetes", "onnx-opset"],
    explica="La Jetson se maneja con scripts, no a mano: así se puede repetir y revisar. Siete corren <b>en la Jetson</b> (<code>~/dojo/tensorrt/</code>): <code>preparar.sh</code>, <code>capacidades.py</code>, <code>construir.sh</code>, <code>medir.sh</code>, <code>inferir.py</code>, <code>evaluar.py</code> y <code>onnx_info.py</code>, con <code>motor.py</code> y <code>preprocess.py</code> como piezas. Los de <code>mac/</code> corren <b>en tu Mac</b>. "
            "La Jetson trae <b>Python 3.6.9</b>: ahí no existen <code>subprocess.run(capture_output=True)</code>, <code>time.perf_counter_ns()</code> ni <code>dataclasses</code>. Y sus paquetes son otros: numpy 1.13.3 de apt y Pillow 8.4.0. "
            "<code>mac/contenedor.sh</code> arma en tu Mac un Ubuntu 18.04 de ARM con exactamente eso (la primera vez, ≈ 1 min) y corre ahí lo que le pidas: TensorRT y la GPU no están, pero el Python sí. "
            "<code>onnx_info.py</code> lee el ONNX sin el paquete <code>onnx</code> (que no hay en la Jetson): recorre el protobuf a mano y dice el opset que quedó escrito en el archivo. Aquí, con el modelo de la estación 4 con el que se probó el kit.",
    codigo=[archivo("jetson/onnx_info.py", "python", "Viene en el kit: corre en tu Mac (lo llama <code>llevar.sh</code>) y en la Jetson (lo llama <code>construir.sh</code>).", base=KIT)],
    comandos=[
        cmd("file jetson/* mac/*", L("p1 file"), "Los .sh y los .py, texto con saltos de Linux."),
        cmd("for f in jetson/*.sh mac/*.sh; do bash -n \"$f\" && echo \"$f: sintaxis ok\"; done", L("p1 bash"), "<code>bash -n</code> lee el script sin correrlo: solo revisa la sintaxis."),
        cmd("bash mac/contenedor.sh sh -c \\\n  'python3 --version; uname -m; python3 -c \"import numpy, PIL, PIL.features as f; print(\\\"numpy\\\", numpy.__version__, \\\"· Pillow\\\", PIL.__version__, \\\"· libjpeg\\\", f.version(\\\"jpg\\\"), \\\"· turbo\\\", f.check_feature(\\\"libjpeg_turbo\\\"))\"; for f in /jetson/*.py; do python3 -c \"import sys; compile(open(sys.argv[1], encoding=\\\"utf-8\\\").read(), sys.argv[1], \\\"exec\\\")\" \"$f\" && echo \"$f: compila en 3.6\"; done'",
            L("p1 contenedor"), "La primera vez, <code>contenedor.sh</code> arma la imagen (≈ 1 min, ≈ 280 MB). La Pillow de la Jetson trae libjpeg 9, sin turbo: el paso 2 muestra por qué importa."),
        cmd("python3 jetson/onnx_info.py --max 13 ~/dojo-a4/modelo/model.onnx", L("p1 onnx"), "En tu Mac, con el modelo de la estación 4 con el que se probó el kit (el tuyo tendrá otra huella)."),
        cmd("bash mac/contenedor.sh sh -c \\\n  'python3 /jetson/evaluar.py --help 2>&1 | head -3; echo; python3 /jetson/inferir.py 2>&1 | head -2; echo; python3 /jetson/motor.py 2>&1 | tail -1'", L("p1 ayuda")),
        cmd(f"{V} scripts", L("p1 verificar")),
    ],
    verifica="<code>verificar.py scripts</code> en verde: los scripts de la Jetson sin nada de Python 3.7 o más, los de bash con saltos LF, <code>preprocess.py</code> igual al de la estación 4 y las guardas de <code>construir.sh</code>, <code>medir.sh</code> y <code>evaluar.py</code>.",
    ojo="Si cambias algo de <code>jetson/</code>, la prueba es el contenedor, no tu Python de la Mac: en 3.14 todo corre.",
    en_pagina={"conceptos": ["python36-paquetes", "onnx-opset"]}))

G.append(dict(n=2, id="contrato", titulo="Lo que viaja: el modelo y su contrato",
    objetivo="llevar.sh revisa el ONNX y su contrato, arma los tensores de la paridad y manda todo a la Jetson; la Mac se queda una copia del contrato en entrada/contrato/.",
    conceptos=["paridad", "skew"],
    explica="El ONNX solo no basta: el <b>contrato</b> de la estación 4 dice qué significa cada salida (<code>labels.json</code>: la salida k es la clase k), cómo se prepara cada foto (<code>preprocesado.json</code> y <code>preprocess.py</code>) y qué respondió PyTorch con 32 fotos (<code>paridad.json</code>). <code>export.json</code> guarda la huella sha256 de cada uno. "
            "<code>llevar.sh</code> revisa todo antes de mandar nada: el opset (≤ 13), que el ONNX sea el de <code>export.json</code>, y que el <code>preprocess.py</code> de la estación 4 y el de <code>jetson/</code> sean el mismo archivo. "
            f"Luego arma, con el venv de la estación 4, los <b>32 tensores</b> exactos que vio PyTorch en la paridad: aquí se midió que la Pillow 8.4.0 de la Jetson (libjpeg 9) no decodifica el JPEG igual que la de tu Mac (libjpeg-turbo): dmax {S_DMAX} en el tensor normalizado. "
            "Con esos tensores, la Jetson prueba <b>solo el engine</b>; con los suyos, la foto completa. Las fotos de prueba viajan con su índice (<code>indice.csv</code>), y la copia del contrato se queda en <code>entrada/contrato/</code>: con ella la Mac califica lo que haga la Jetson.",
    codigo=[archivo("mac/llevar.sh", "bash", "Viene en el kit: corre en tu Mac (bash 3.2 de macOS).", base=KIT)],
    comandos=[
        cmd("bash mac/llevar.sh ~/dojo-a4 --local /tmp/dojo-prueba", L("p2 llevar"),
            "En tu Mac, sin Jetson: arma en <code>/tmp/dojo-prueba</code> lo que viajaría, con el modelo de la estación 4 con el que se probó el kit. Ojo: también deja su contrato en <code>entrada/contrato/</code> (el de muestra se va a <code>entrada/anteriores/</code>)."),
        cmd("cd /tmp/dojo-prueba && find . -maxdepth 2 -not -path './fotos/test/*' | sort && du -sh modelo fotos tensorrt .", L("p2 viaja"), "Lo que llega a <code>~/dojo/</code> en la Jetson."),
        cmd("python3 -c \"import json; t = json.load(open('entrada/contrato/tensores-paridad.json')); t['fotos'] = str(len(t['fotos'])) + ' fotos'; print(json.dumps(t, indent=1, ensure_ascii=False))\"", L("p2 tensores"), "Los tensores de la paridad: ONNX Runtime en tu Mac, con ellos, da lo mismo que PyTorch."),
        cmd("bash mac/contenedor.sh --dojo /tmp/dojo-prueba python3 /mac/sesgo.py /root/dojo", SESGO,
            "El mismo <code>preprocess.py</code> con la Pillow de la Jetson, contra los tensores de tu Mac. Medido en la Mac: el contenedor tiene la misma Pillow 8.4.0 que <code>preparar.sh</code> instala en la Jetson."),
        jet("m2 llevar", "bash mac/llevar.sh ~/dojo-a4",
            f"En tu Mac, con la Jetson prendida: lo mismo, ahora a <code>jetson-dojo:~/dojo/</code> por SSH. ≈ {VIAJA}: alrededor de un minuto por la red de casa. Lo que deberías ver: lo de arriba, y al final <code>ls</code> de <code>~/dojo</code> y «fotos: {N_FOTOS}».", donde="mac-jetson"),
        cmd("ls entrada/contrato/ && python3 -c \"import json; e = json.load(open('entrada/contrato/export.json')); print({k: e[k] for k in ('opset', 'exportador', 'entrada', 'salida', 'onnx_sha256')})\"", L("p2 contrato"), "El contrato de MUESTRA que trae el kit (con el tuyo, tu huella)."),
        cmd(f"{V} contrato", L("p2 verificar")),
    ],
    verifica="<code>verificar.py contrato</code> en verde: los seis archivos de <code>entrada/contrato/</code> con las huellas que dice <code>export.json</code>, las 13 clases en su orden, opset ≤ 13 con el exportador clásico y los tensores de la paridad de las mismas 32 fotos.",
    ojo="Si <code>llevar.sh</code> dice que el <code>preprocess.py</code> no es el mismo, no lo «arregles» copiando: el de la estación 4 es la verdad. Y si no tienes la estación 4: <code>~/dojo-a4/.venv/bin/python mac/resnet50-imagenet.py ~/dojo-a4 ~/dojo-b2-imagenet</code> y <code>bash mac/llevar.sh ~/dojo-b2-imagenet</code>.",
    en_pagina={"conceptos": ["paridad", "skew"], "precalculos": ["pillow"]}))

G.append(dict(n=3, id="capacidades", titulo="La Jetson lista: numpy, Pillow y lo que sabe su GPU",
    objetivo="preparar.sh una vez, capacidades.py, y secciones() y capacidades(): leer qué TensorRT hay y qué precisiones corre rápido la GPU.",
    conceptos=["python36-paquetes", "compute-capability"],
    explica="<code>evaluar.py</code> necesita numpy y Pillow; JetPack trae TensorRT y su API de Python, pero no esos dos. <code>preparar.sh</code> instala <b>numpy de apt</b> (1.13.3: el 1.19.5 de pip truena en la Nano con «Illegal instruction»), sube pip a 21.3.1 en tu usuario (el pip 9 de Ubuntu 18.04 no entiende las ruedas <code>manylinux2014</code>) e instala <b>Pillow 8.4.0</b>, la última para Python 3.6. Al final preprocesa una foto. "
            "<code>capacidades.py</code> le pregunta a TensorRT por la GPU: su versión, <code>platform_has_fast_fp16</code>, <code>platform_has_fast_int8</code> y los aceleradores DLA (la Nano no tiene), y a <code>libcudart</code> por la <b>compute capability</b>. Cada captura del kit tiene la misma forma: una cabecera <code># …</code> y secciones <code>### nombre</code>; <code>secciones()</code> las separa, y <code>capacidades()</code> saca lo que importa.",
    codigo=[{"lang": "python", "path": "pipeline/motores.py", "code": funciones("pipeline/motores.py", ["secciones", "capacidades"]), "nota": "Solo estas dos; el archivo completo, en el paso 5."}],
    comandos=[
        jet("j3 preparar", "ssh -t jetson-dojo 'bash ~/dojo/tensorrt/preparar.sh'",
            "En la Jetson, por SSH; te pide tu contraseña de la Jetson (sudo, para apt). De 1 a 3 min, según tu internet. Lo que deberías ver al final (así salió en el contenedor ubuntu:18.04 de ARM, 2026-12-12): «pillow 8.4.0 … exif_transpose=si», «numpy 1.13.3 /usr/lib/python3/dist-packages» y, en «prueba», «tensor 3x224x224 float32 media -0.3151 min -2.1179 max 1.6153»."),
        jet("j3 capacidades", "ssh jetson-dojo 'python3 ~/dojo/tensorrt/capacidades.py'",
            "En la Jetson. Segundos. Lo que deberías ver: TensorRT 8.2.1.x, <code>platform_has_fast_fp16 True</code>, <code>compute_capability 5.3</code> (la de la Nano, según NVIDIA) y, lo esperado por su GPU Maxwell (no confirmado en una Nano por el kit), <code>platform_has_fast_int8 False</code>."),
        cmd("sed -n '/^### despues/,/^### fin/p' entrada/preparar.txt", L2("p3 preparar", "p3 capacidades"), "La MUESTRA del laboratorio."),
        cmd("cat entrada/capacidades.txt", L2("p3 capacidades", "p3 secciones"), "La MUESTRA del laboratorio."),
        cmd(PY("p3 secciones"), L("p3 secciones"), "Tu código, con la muestra."),
        cmd(f"{V} capturas", L("p3 verificar")),
    ],
    verifica="<code>capacidades()</code> devuelve TensorRT 8.2.1, FP16 rápido sí, INT8 rápido no, 0 DLA y compute capability 5.3 con la muestra (<code>verificar.py construir</code> lo revisa en el paso 4).",
    ojo="Si <code>preparar.sh</code> dice que no encuentra <code>tensorrt</code> en Python, el JetPack no es el 4.6 completo: vuelve a la estación 1. No instales numpy con pip.",
    en_pagina={"conceptos": ["compute-capability"]}))

G.append(dict(n=4, id="construir", titulo="Compilar los engines: FP32, FP16 e INT8",
    objetivo="construir.sh en la Jetson, una precisión por corrida; linea() y construccion(): qué salió de cada una y qué avisó TensorRT.",
    conceptos=["trtexec", "workspace", "precision", "calibracion"],
    explica="<b>trtexec</b> lee el ONNX, junta capas y prueba varias formas de calcular cada una en esta GPU (las <b>tácticas</b>), con el <b>workspace</b> como mesa de trabajo, y guarda la más rápida en el engine. Tarda <b>minutos</b> y usa casi toda la memoria: uno a la vez. "
            "<code>construir.sh</code> se detiene antes si el ONNX dice un opset mayor que 13 o si la memoria disponible no alcanza (<code>### alto</code>), y si no, corre <code>trtexec --onnx … --saveEngine … --workspace=1024 --shapes=input:1x3x224x224 --buildOnly</code>, con <code>--fp16</code> o <code>--int8</code>. "
            "Con <code>--fp16</code>, TensorRT puede usar FP16 donde convenga (la línea <code>Precision: FP32+FP16</code>). Con <code>--int8</code> y sin <code>--calib</code>, pone rangos inventados (<code>Calibration: Dynamic</code>): sirve para ver qué dice TensorRT de INT8 en esta GPU, no para clasificar. "
            "Cada línea del log tiene fecha, nivel (<code>[I]</code> info, <code>[W]</code> aviso, <code>[E]</code> error) y, si viene de la biblioteca, <code>[TRT]</code>. El aviso de pesos INT64 es normal en un ONNX de PyTorch: TensorRT los pasa a INT32.",
    codigo=[archivo("jetson/construir.sh", "bash", "Viene en el kit: corre en la Jetson.", base=KIT),
            {"lang": "python", "path": "pipeline/motores.py", "code": funciones("pipeline/motores.py", ["linea", "construccion"]), "nota": "Las tuyas de este paso."}],
    comandos=[
        jet("j4 fp32", "ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh fp32'",
            "En la Jetson, sin nada más corriendo. Minutos: el kit estima de 4 a 8 por engine; una GoogLeNet FP32 tardó 128.5 s en una Nano con JetPack 4.6.1 (foro de NVIDIA, tema 229241) y la ResNet-50 es más grande. Lo que deberías ver: el aviso de INT64, «Engine built in … sec.», «&&&& PASSED TensorRT.trtexec [TensorRT v8201]» y «→ …/capturas/construir-fp32.txt»."),
        jet("j4 fp16", "ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh fp16'", "En la Jetson. Minutos. Lo mismo, con <code>--fp16</code>."),
        jet("j4 int8", "ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh int8'",
            "En la Jetson. Minutos. Puede aparecer «Int8 support requested on hardware without native Int8 support…» (está en foros con TensorRT 5 a 7; con 8.2.1 el kit no lo confirmó)."),
        cmd(PY("pc workspace"), WS, "En tu Mac."),
        cmd("grep -n \"^### \" entrada/construir-fp16.txt", L("p4 secciones"), "Las secciones de una captura de <code>construir.sh</code> (MUESTRA)."),
        cmd("sed -n '/^### onnx/,/^### memoria antes/p' entrada/construir-fp16.txt | sed '$d'", L2("p4 onnx", "p4 avisos"), "Lo que <code>onnx_info.py</code> leyó antes de compilar."),
        cmd("grep -hE \"\\] \\[(W|E)\\] \" entrada/construir-*.txt | cut -d\" \" -f2- | sort | uniq -c | cut -c1-170", L("p4 avisos"), "Los avisos de las tres construcciones de muestra."),
        cmd("for p in fp32 fp16 int8; do printf \"%s: \" \"$p\"; grep -h \"Engine built in\\|Precision:\" entrada/construir-$p.txt | sed \"s/^\\[[^]]*\\] \\[I\\] //\" | tr \"\\n\" \" \"; sed -n \"/^### engine/{n;p;}\" entrada/construir-$p.txt; done", L("p4 resultado")),
        cmd(PY("p4 linea"), L("p4 linea"), "Tu <code>linea()</code>: lo que no es del log de trtexec es <code>None</code>."),
        cmd(PY("p4 construccion"), CONS, "Tu <code>construccion()</code>, con las tres capturas y las dos variantes que se detienen antes."),
        cmd(f"{V} construir", L("p4 verificar")),
    ],
    verifica="<code>verificar.py construir</code> en verde: las secciones, las líneas del log, lo que sabe la GPU y las tres construcciones de muestra (banderas, MiB, calibración, el aviso de INT8), y las dos variantes «detenido».",
    ojo="Si la Jetson deja de responder a la mitad, espera: compilar usa casi toda la memoria. Si se reinicia sola, es la fuente (estación 1). Y si <code>construir.sh</code> dice <code>### alto</code> por memoria, ¿se prendió el escritorio?",
    en_pagina={"conceptos": ["trtexec", "workspace", "precision", "calibracion"], "precalculos": ["workspace", "fp16"]}))

G.append(dict(n=5, id="medir", titulo="Medir cada engine",
    objetivo="medir.sh en la Jetson, una precisión por corrida; rendimiento(): qps, latencias y el modo; motores.json y motores.md.",
    conceptos=["latencia-throughput", "modo-energia"],
    explica="<code>medir.sh</code> carga el engine ya compilado (<code>--loadEngine</code>) y lo pone a correr: 2 s de calentamiento (<code>--warmUp=2000</code>, para que la GPU suba su reloj) y 30 s de medición (<code>--duration=30</code>). Al final, trtexec escribe el <b>resumen</b>: <b>throughput</b> (qps: fotos por segundo) y, para la latencia y el tiempo de GPU, el mínimo, el máximo, la media, la mediana y el <b>p99</b>. "
            "<code>H2D</code> es copiar la foto a la GPU; <code>GPU Compute Time</code>, la red; <code>Latency</code>, todo junto. Cada captura lleva <code>nvpmodel -q</code>: una medición en 5W no se compara con una en MAXN, aunque sea el mismo engine (la huella lo dice). "
            "<code>rendimiento()</code> saca todo eso; <code>motores.py</code> lo junta con la construcción y deja <code>motores.json</code> y <code>motores.md</code>.",
    codigo=[{"lang": "python", "path": "pipeline/motores.py", "code": code("pipeline/motores.py"), "nota": "El archivo completo: lo de los pasos 3 y 4 y <code>rendimiento()</code>. <code>todo()</code>, <code>markdown()</code> y <code>main()</code> vienen hechas."}],
    comandos=[
        jet("j5 fp32", "ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh fp32'",
            "En la Jetson. ≈ 1 min (cargar el engine, 2 s de calentamiento y 30 de medición). Lo que deberías ver: el «Performance summary» y «&&&& PASSED»."),
        jet("j5 fp16", "ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh fp16'",
            f"En la Jetson. ≈ 1 min. Como referencia, NVIDIA publicó {CASO['FPS_NVIDIA']} FPS para la ResNet-50 en FP16 (JetPack 4.2); la muestra del kit dice {Q16} qps (no es una medición)."),
        jet("j5 int8", "ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh int8'", "En la Jetson. ≈ 1 min. Sin INT8 rápido en la GPU, no debería ganarle a FP16."),
        cmd(PY("pc presupuesto"), PRES, "En tu Mac."),
        cmd("sed -n '/=== Performance summary ===/,/Total GPU Compute Time/p' entrada/medir-fp16.txt | sed 's/^\\[[^]]*\\] \\[I\\] //'", L("p5 resumen"), "El resumen de la MUESTRA de FP16."),
        cmd("for f in entrada/medir-fp16.txt mundo/muestras/variantes/medir-fp16-5w.txt; do echo \"$f: $(sed -n '/^### nvpmodel/,/^### comando/p' \"$f\" | grep 'Power Mode')\"; done", L("p5 nvpmodel"), "El mismo engine, medido en dos modos."),
        cmd(PY("p5 rendimiento"), REN, "Tu <code>rendimiento()</code>, con las tres muestras y la de 5W."),
        cmd("python3 pipeline/motores.py", L("p5 motores")),
        cmd("cat motores.md", L("p5 md")),
        cmd(f"{V} construir medir", L("p5 verificar")),
    ],
    verifica="<code>verificar.py medir</code> en verde: qps, latencias, tiempo de GPU, consultas y modo de las tres muestras y la de 5W, y <code>motores.json</code> de lo que hay hoy en <code>entrada/</code>, con cada medición del mismo engine que su construcción.",
    ojo="Si tus qps salen muy por debajo de la muestra, mira primero el modo (<code>sudo nvpmodel -q</code>) y la temperatura de la GPU en el tegrastats de la captura, antes que el engine.",
    en_pagina={"conceptos": ["latencia-throughput", "modo-energia"], "precalculos": ["presupuesto"]}))

G.append(dict(n=6, id="evaluar", titulo="Clasificar las fotos en la Jetson: exactitud y paridad",
    objetivo="inferir.py con unas fotos, evaluar.py con todas (FP32 y FP16); leer_evaluar(), exactitud(), paridad() y acuerdo(): exactitud.json y exactitud.md.",
    conceptos=["binding", "paridad", "punta-a-punta"],
    explica="<code>motor.py</code> carga el engine con la API de Python de TensorRT 8.2 (<code>deserialize_cuda_engine</code>), fija la forma de la entrada a una foto (el batch es dinámico), reserva la memoria de la GPU con <code>ctypes</code> contra <code>libcudart</code> y, por cada foto, copia, ejecuta (<code>execute_v2</code>) y copia de vuelta. "
            f"<code>evaluar.py</code> pasa las {N_FOTOS} fotos de prueba (preprocesadas en la Jetson con el <code>preprocess.py</code> de la estación 4) y anota, por foto, la clase real, la que dijo el engine y los milisegundos de preprocesado y de inferencia. "
            "Y hace dos <b>paridades</b> contra <code>paridad.json</code>: la <b>del engine</b> (con los tensores exactos de la Mac: decide) y la <b>de punta a punta</b> (con los que arma la Jetson: se reporta, por el decodificador). "
            "En la Mac, <code>exactitud()</code> cuenta aciertos por clase y las confusiones, <code>paridad()</code> mide dmax y top-1 contra PyTorch, y <code>acuerdo()</code> dice en cuántas fotos FP16 responde lo mismo que FP32.",
    codigo=[archivo("jetson/motor.py", "python", "Viene en el kit: corre en la Jetson (Python 3.6).", base=KIT),
            {"lang": "python", "path": "pipeline/exactitud.py", "code": code("pipeline/exactitud.py"), "nota": "<code>leer_evaluar()</code>, <code>exactitud()</code>, <code>paridad()</code> y <code>acuerdo()</code> son tuyas; <code>tiempos()</code>, <code>todo()</code>, <code>markdown()</code> y <code>main()</code> vienen hechas."}],
    comandos=[
        jet("j6 inferir", "ssh jetson-dojo 'cd ~/dojo/fotos && python3 ~/dojo/tensorrt/inferir.py fp16 test/Fruit/Apple/Golden-Delicious/Golden-Delicious_001.jpg test/Vegetables/Tomato/Vine-Tomato/Vine-Tomato_040.jpg'",
            "En la Jetson. Segundos. Lo que deberías ver: por foto, «pre … ms · inferencia … ms» y el top-3 con su probabilidad (Apple y Tomato arriba, si tu modelo es bueno)."),
        jet("j6 fp32", "ssh jetson-dojo 'python3 ~/dojo/tensorrt/evaluar.py fp32'",
            f"En la Jetson. Minutos (el precálculo dice ≈ {EV32} min); avisa el avance cada tanto. Lo que deberías ver al final: «✓ {N_FOTOS} fotos en … s · … bien (…) · preprocesado … ms · inferencia … ms (medias) → …/capturas/evaluar-fp32.txt»."),
        jet("j6 fp16", "ssh jetson-dojo 'python3 ~/dojo/tensorrt/evaluar.py fp16'", f"En la Jetson. ≈ {EV16} min."),
        cmd(PY("pc evaluar"), EV, "En tu Mac."),
        cmd("grep -n \"^### \" entrada/evaluar-fp16.txt\nsed -n '/^### versiones/,/^### contrato/p' entrada/evaluar-fp16.txt | sed '$d'\nsed -n '/^### resumen/,/^### fin/p' entrada/evaluar-fp16.txt", L2("p6 secciones", "p6 funciones"), "La captura de MUESTRA de FP16: dónde está cada cosa."),
        cmd(PY("p6 funciones"), L("p6 funciones"), "Tus funciones con datos chicos."),
        cmd("python3 pipeline/exactitud.py", EXA),
        cmd("sed -n '1,/^## Por clase/p' exactitud.md", L("p6 md")),
        cmd(f"{V} exactitud", L("p6 verificar")),
    ],
    verifica="<code>verificar.py exactitud</code> en verde: tus funciones con datos de prueba, las dos capturas de muestra leídas completas (y la corta, con su límite), y la paridad del engine dentro de su umbral en FP32 y FP16.",
    ojo=f"La paridad de punta a punta sale más alta que la del engine (con la muestra, {PP16} contra {PE16} en FP16): es el decodificador JPEG, no el engine. Si la del engine no pasa, ese sí es el engine.",
    en_pagina={"conceptos": ["binding", "punta-a-punta"], "precalculos": ["evaluar"]}))

G.append(dict(n=7, id="tabla", titulo="La tabla y la decisión",
    objetivo="fila() y decidir(): exactitud contra latencia por precisión, cuál se lleva la estación 3 y si llega a la meta.",
    conceptos=["punta-a-punta", "calibracion", "modo-energia"],
    explica="Una <b>fila</b> por precisión: ¿compite? (se construyó y se midió el mismo engine, en el modo del caso, con una evaluación completa y una paridad que pasa; INT8 sin calibración nunca compite), y sus números de <b>punta a punta</b>: preprocesado + inferencia (medianas de <code>evaluar.py</code>), los FPS que eso da, el p99, la exactitud, cuánto pierde contra FP32 y en cuántas fotos responde lo mismo. "
            f"<code>decidir()</code> elige, entre las que compiten, la más rápida que no pierda más de {CASO['CAIDA_MAX_PTS']} puntos ni responda distinto en más del {100 - 100 * float(CASO['ACUERDO_MIN']):.0f} % de las fotos; dice si llega a la meta ({CASO['FPS_META']} FPS, p99 ≤ {CASO['LAT_META_MS']} ms) y compara sus qps con los {CASO['FPS_NVIDIA']} de NVIDIA. "
            "Si gana alguna, <code>tabla.py</code> escribe <code>decision.json</code>: el engine y sus huellas, para la estación 3.",
    codigo=[{"lang": "python", "path": "pipeline/tabla.py", "code": code("pipeline/tabla.py"), "nota": "<code>fila()</code> y <code>decidir()</code> son tuyas; <code>markdown()</code> y <code>main()</code> vienen hechas."}],
    comandos=[
        cmd("python3 pipeline/tabla.py", TAB),
        cmd("cat tabla.md", L("p7 md")),
        cmd(PY("p7 variantes"), L("p7 variantes"), "La misma tabla con una variante en lugar de una captura: en 5W, en BGR y con una evaluación corta."),
        cmd(f"{V} tabla", L("p7 verificar")),
    ],
    verifica="<code>verificar.py tabla</code> en verde: con las muestras gana FP16 y cumple; con la medición en 5W, FP16 queda fuera y FP32 no llega a la meta; con el preprocesado en BGR, FP16 pierde demasiado; sin una FP32 completa no hay contra qué comparar; y <code>tabla.json</code> es de los <code>motores.json</code> y <code>exactitud.json</code> de hoy.",
    ojo="Si con tus capturas ninguna llega a la meta, la tabla lo dice y no escribe nada falso: revisa el modo, el escritorio y el tiempo de preprocesado (es la CPU) antes de culpar al engine.",
    en_pagina={}))

G.append(dict(n=8, id="listo", titulo="Listo: lo que se lleva la estación 3",
    objetivo="Tus capturas en entrada/, motores, exactitud y tabla rehechos en orden, y decision.json de tu Jetson con su engine y sus huellas.",
    conceptos=["tensorrt-engine"],
    explica="El último check junta todo: que <code>decision.json</code> salga de la <code>tabla.json</code> de hoy (por su <b>huella</b>), que hable del mismo engine que se construyó, y que llegue a la meta del caso. "
            "Con tus capturas, <code>traer.sh</code> las copia a <code>entrada/</code> (las de muestra se van a <code>entrada/anteriores/</code>) y se rehace en orden: <code>motores.py</code>, <code>exactitud.py</code>, <code>tabla.py</code>. "
            "<code>decision.json</code> es lo que lee la estación 3: qué engine, con qué preprocesado y qué clases, y cuántos milisegundos le quedan a la cámara.",
    codigo=[],
    comandos=[
        jet("m8 traer", "bash mac/traer.sh", "En tu Mac. Segundos. Lo que deberías ver: una línea por captura con «completa», y «✓ en entrada/».", donde="mac-jetson"),
        jet("m8 verificar", "python3 pipeline/motores.py && python3 pipeline/exactitud.py && python3 pipeline/tabla.py\npython3 verificar.py",
            "En tu Mac, con tus capturas: los 9 checks, y <code>listo</code> diciendo «tu Jetson».", donde="mac-jetson"),
        cmd("cat decision.json", L("p8 decision"), "Con las MUESTRAS."),
        cmd("shasum -a 256 motores.json exactitud.json tabla.json | cut -c1-16,65-\npython3 -c \"import json; print(json.dumps(json.load(open('tabla.json'))['huellas'], indent=1))\" | cut -c1-44", L("p8 huellas"), "Las mismas huellas en los archivos y en <code>tabla.json</code>."),
        cmd(f"{V}", L("final verificar"), "Con las MUESTRAS en entrada/: todo en verde, y lo dice."),
    ],
    verifica="<code>verificar.py</code> en verde con tus capturas: <code>listo</code> dice «tu Jetson: … lista para la estación 3».",
    ojo="Guarda los engines de <code>~/dojo/motores/</code>: la estación 3 usa el elegido. Si actualizas JetPack o TensorRT, se compilan otra vez.",
    en_pagina={"conceptos": ["tensorrt-engine"]}))

e["guiado"] = G

# ---------------------------------------------------------------- solo
e["solo"] = {
    "reglas": [
        "Empiezas con <code>python3 mundo/reiniciar.py</code>: respalda lo tuyo en <code>.respaldo/</code> y pone el esqueleto. Tus capturas, el contrato, <code>caso.env</code> y los scripts de la Jetson y de la Mac no se tocan.",
        "Solo con <code>OBJETIVOS.md</code> y el contrato de cada archivo (el docstring de arriba). Claude no te da código; corre <code>verificar.py</code> cuando se lo pidas.",
        "Las cifras que digas, de tu Jetson o de una muestra, y dicho cuál: una muestra no es tu Jetson.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "El kit en tu Mac: Python, las muestras y caso.env con las cifras del laboratorio.", "check": "mundo"},
        {"n": 2, "objetivo": "Los scripts sanos: los de la Jetson en Python 3.6, preprocess.py igual al de la estación 4 y las guardas de construir y medir.", "check": "scripts"},
        {"n": 3, "objetivo": "El contrato en entrada/contrato/, con las huellas de export.json.", "check": "contrato"},
        {"n": 4, "objetivo": "Las 10 capturas completas, del mismo ONNX y del mismo contrato (las muestras o las tuyas, y se sabe cuáles).", "check": "capturas"},
        {"n": 5, "objetivo": "Las construcciones: secciones, líneas del log, capacidades, y las tres de muestra más las dos que se detienen.", "check": "construir", "pista": "¿Qué línea dice la precisión del engine, y cuál cuánto tardó?"},
        {"n": 6, "objetivo": "Las mediciones: qps, latencias y modo; motores.json de lo que hay hoy en entrada/.", "check": "medir", "pista": "¿En qué sección dice el modo de energía?"},
        {"n": 7, "objetivo": "La exactitud, la paridad y el acuerdo; exactitud.json de hoy, con la paridad del engine dentro del umbral.", "check": "exactitud", "pista": "¿Con qué tensores se mide el engine solo?"},
        {"n": 8, "objetivo": "La tabla y la decisión, también con las variantes de 5W, BGR y la evaluación corta.", "check": "tabla", "pista": "¿Contra qué precisión se mide la caída de exactitud?"},
        {"n": 9, "objetivo": "decision.json de la tabla de hoy, del engine construido y dentro de la meta.", "check": "listo"},
    ],
}

# ---------------------------------------------------------------- fallas
def falla(id_, concepto, check, sintoma, hipotesis, confirma_code, arreglo):
    t = num(r"\[solo para Claude\] falla: \S+ · tipo: (\S+) · (.*?)\n", F(f"{id_} romper") + "\n", 0)
    return {"id": id_, "titulo": num(r"tipo: \S+ · (.*)", t).strip(), "tipo": num(r"tipo: (\S+)", t), "historia": historia(id_), "sintoma": sintoma,
            "hipotesis": hipotesis, "confirma": cmd(confirma_code, F(f"{id_} confirma")), "arreglo": arreglo, "concepto": concepto, "check": check}


def sint(id_, check):
    return num(r"✗ " + check + r"\s+([^\n]*)", F(f"{id_} sintoma"))


ATTR = num(r"(AttributeError: [^\n]*)", F("py37 confirma"))
BGR_EX = num(r"exactitud ([\d.]+)", F("bgr confirma"))
e["fallas"] = [
    falla("opset18", "onnx-opset", "mundo",
          f"Nadie compiló nada todavía. <code>verificar.py mundo</code> dice: {sint('opset18', 'mundo')}",
          ["el exportador nuevo de PyTorch escribe otro opset", "alguien subió el límite en caso.env", "onnx_info.py lee mal el opset"],
          "grep -n \"^OPSET_MAX\" caso.env\nsed -n \"/^### onnx/,/^### alto/p\" mundo/muestras/variantes/construir-opset18.txt | grep -E \"^(productor|opset|✗)\"",
          "<code>OPSET_MAX=13</code> en <code>caso.env</code>, y el ONNX de opset 18 se exporta otra vez en la estación 4 con <code>opset_version=13</code> y el exportador clásico (<code>dynamo=False</code>). TensorRT 8.2 documenta hasta el 13: la guarda es para que el error salga antes, con un mensaje claro, y no a la mitad de la compilación."),
    falla("workspace", "workspace", "mundo",
          f"<code>verificar.py mundo</code> dice: {sint('workspace', 'mundo')}",
          ["el workspace no cabe en la memoria que queda", "la estación 1 dejó el escritorio prendido", "la reserva del builder está mal"],
          "grep -nE \"^(WORKSPACE_MIB|RESERVA_CONSTRUIR_MIB|LIBRE_SIN_ESCRITORIO_MIB)=\" caso.env\nawk -F\"[=#]\" '/^WORKSPACE_MIB=/ {w = $2} /^RESERVA_CONSTRUIR_MIB=/ {r = $2} /^LIBRE_SIN_ESCRITORIO_MIB=/ {l = $2} END {print \"workspace + reserva = \" w + r \" MiB; sin escritorio quedan \" l}' caso.env",
          "<code>WORKSPACE_MIB=1024</code>. El aviso de las tácticas sin memoria suficiente es de trtexec con su valor de omisión (16 MiB); con 1 GiB, la ResNet-50 tiene de sobra, y el builder, el sistema y CUDA necesitan el resto de los 4 GB."),
    falla("bgr", "skew", "scripts",
          f"En la Jetson, <code>evaluar.py</code> corrió sin un error, la paridad del engine pasa y la exactitud bajó a {float(BGR_EX):.0%}. <code>verificar.py scripts</code> dice: {sint('bgr', 'scripts')}",
          ["el engine FP16 perdió exactitud", "el preprocesado de la Jetson ya no es el de la estación 4", "las fotos que viajaron son otras"],
          "grep -n 'convert(\"RGB\")' jetson/preprocess.py\nshasum -a 256 jetson/preprocess.py ~/dojo-a4/mundo/preprocess.py | cut -c1-16,65-\nsed -n '/^### resumen/,/^### fin/p' mundo/muestras/variantes/evaluar-fp16-bgr.txt | sed -n '2,4p'",
          "<code>cp ~/dojo-a4/mundo/preprocess.py jetson/preprocess.py</code> (o de <code>kits/gpu-casa-entrenar/mundo/</code>), y <code>bash mac/llevar.sh ~/dojo-a4</code> para que llegue a la Jetson. La red se entrenó con RGB; el BGR es de OpenCV (<code>cv2.imread</code>), y PIL ya da RGB. La paridad del engine no lo ve porque usa los tensores de la Mac: lo ven la huella y la exactitud."),
    falla("py37", "python36-paquetes", "scripts",
          f"En la Mac todo corre. En la Jetson, <code>evaluar.py</code> truena después de cargar el engine: <code>{ATTR}</code>. Y <code>verificar.py scripts</code> dice: {sint('py37', 'scripts')}",
          ["el engine no carga", "el script usa algo que el Python 3.6 de la Jetson no tiene", "falta numpy en la Jetson"],
          "docker run --rm python:3.6-slim python3 -c \"import time; print(time.perf_counter_ns())\"",
          "De vuelta a <code>time.perf_counter()</code>: segundos con decimales, de sobra para milisegundos. <code>perf_counter_ns</code> llegó en Python 3.7; la Jetson se queda con el 3.6.9 de Ubuntu 18.04. Lo de <code>jetson/</code> se prueba en el contenedor (<code>bash mac/contenedor.sh …</code>) antes de llevarlo."),
    falla("5w", "modo-energia", "medir",
          f"La captura nueva dice {Q5W} qps en FP16 (antes, {Q16}). <code>verificar.py medir</code> dice: {sint('5w', 'medir')}",
          ["el engine FP16 se compiló otra vez y salió peor", "la Jetson midió en otro modo de energía", "la Jetson se calentó"],
          "ls entrada/anteriores/\nfor f in entrada/anteriores/medir-fp16-*.txt entrada/medir-fp16.txt; do echo \"$f: $(grep 'NV Power Mode' \"$f\") · $(grep -o 'Throughput: [0-9.]* qps' \"$f\") · engine $(sed -n '/^### engine/,/^### nvpmodel/p' \"$f\" | sed -n 's/^sha256 //p' | cut -c1-16)\"; done",
          "En la Jetson, <code>sudo nvpmodel -m 0</code> y <code>medir.sh fp16</code> otra vez (con las muestras: la captura de <code>entrada/anteriores/</code> de vuelta a <code>entrada/medir-fp16.txt</code>), y rehacer en orden: <code>motores.py</code>, <code>exactitud.py</code>, <code>tabla.py</code>. Al rehacer con la de 5W, la tabla saca a FP16 («se midió en el modo 5W») y FP32 no llega a 15 FPS: el modo va en cada medición."),
    falla("labels", "paridad", "contrato",
          f"Nada truena, pero <code>verificar.py contrato capturas</code> dice: {sint('labels', 'contrato')}",
          ["labels.json cambió después de exportar", "evaluar.py usó otro modelo", "indice.csv está mal"],
          "head -c 120 entrada/contrato/labels.json; echo\nshasum -a 256 entrada/contrato/labels.json | cut -c1-16\npython3 -c \"import json; print('export.json dice:', json.load(open('entrada/contrato/export.json'))['labels_sha256'][:16])\"",
          "Traerlo otra vez con <code>bash mac/llevar.sh ~/dojo-a4</code> (con las muestras: <code>cp mundo/muestras/contrato/labels.json entrada/contrato/</code>) y rehacer <code>exactitud.py</code> y <code>tabla.py</code>. <code>labels.json</code> no es una lista para ordenar: es el contrato «la salida k es la clase k». Un contrato se compara por huella, no a ojo."),
]

# ---------------------------------------------------------------- listo, repaso y prompts
e["listo"] = [
    "El ONNX de la estación 4 en la Jetson, con su contrato revisado por huella y los tensores de su paridad.",
    "Tres engines compilados en tu Jetson con TensorRT 8.2 (FP32, FP16 e INT8 sin calibrar), con lo que avisó TensorRT de cada uno.",
    "Cada engine medido en MAXN: qps, latencia media y p99, y tiempo de GPU.",
    f"Las {N_FOTOS} fotos de prueba clasificadas en la Jetson, con la paridad del engine y la de punta a punta contra PyTorch.",
    "La tabla de exactitud contra latencia y decision.json: el engine que se lleva la estación 3, y si llega a la meta.",
]

e["repaso"] = {
    "memo": "<b>Del ONNX al engine, en el equipo que lo corre.</b> El ONNX (opset ≤ 13 para TensorRT 8.2) se compila en la Jetson con <code>trtexec</code>: el engine es de esa GPU y esa versión. El workspace sale de los 4 GB compartidos: 1 GiB y sin escritorio. "
            f"FP16 pesa la mitad y la Maxwell de la Nano lo corre al doble; INT8 sin calibración tiene rangos inventados y la Nano no tiene INT8 rápido. Se mide en MAXN (con la muestra: FP16 {Q16} qps contra FP32 {Q32}) y se decide con la foto completa (preprocesado + red: {MS16} ms en FP16). "
            "La paridad del engine se mide con los tensores exactos de la Mac; la de punta a punta, con los de la Jetson, porque otra Pillow decodifica distinto.",
    "trampa": "Lo que parece cierto y no lo es: que un opset más nuevo «es el mismo modelo», que más workspace siempre es mejor, que un engine INT8 que compiló ya sirve, que los FPS de trtexec son los de la banda, que la misma receta de preprocesado da el mismo tensor en cualquier máquina, y que un script que corre en tu Mac corre en la Jetson.",
    "entrevista": [
        {"q": "¿Por qué el engine de TensorRT se compila en el dispositivo y no en tu laptop?", "a": "Porque TensorRT elige tácticas midiendo en la GPU que tiene enfrente y guarda el resultado para esa arquitectura y esa versión de TensorRT. Un engine de otra GPU o de otra versión no se puede leer, o corre con decisiones de otra máquina. Lo portable es el ONNX."},
        {"q": "Compilaste en INT8 y el engine funciona. ¿Lo mandas a producción?", "a": "No sin calibrar: sin un calibrador con datos reales, los rangos de cada tensor son inventados y la exactitud no dice nada. Y antes, revisar si la GPU tiene INT8 rápido (platform_has_fast_int8): en una Maxwell como la de la Nano no gana tiempo."},
        {"q": "FP16 en una CNN: ¿cómo demuestras que no cambió el modelo?", "a": "Paridad con las mismas entradas que PyTorch (dmax de logits y top-1), exactitud con el set de prueba completo, y acuerdo FP16 contra FP32 foto por foto. Si la paridad falla con tensores idénticos, es el engine; si solo falla de punta a punta, mira el preprocesado."},
        {"q": "trtexec dice 33 qps y la banda necesita 15 FPS. ¿Listo?", "a": "Todavía no: trtexec mide la red con datos que ya están en memoria. La banda paga también decodificar y preprocesar en la CPU, y se mide con el p99, no con la media. La decisión sale de la latencia de punta a punta."},
        {"q": "La exactitud en el dispositivo bajó 15 puntos y no hay ningún error. ¿Qué revisas?", "a": "El preprocesado: orden de canales (RGB contra BGR), normalización, redimensión, y que el archivo sea el mismo que en el entrenamiento (por huella). Es training-serving skew: nada truena, y el modelo ve fotos que nunca vio."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/borde-tensorrt/CLAUDE.md",
    "guiado": "content/estaciones/borde-tensorrt/prompts/guiado.md",
    "solo": "content/estaciones/borde-tensorrt/prompts/solo.md",
    "romper_ayuda": "content/estaciones/borde-tensorrt/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/borde-tensorrt/prompts/romper-solo.md",
}

(APP / "content/estaciones/borde-tensorrt.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
pendientes = sum(1 for g in G for x in g["comandos"] if x["donde"] != "mac" and x["salida"] is None)
print("ok", len(json.dumps(e, ensure_ascii=False)), "· salidas pendientes de la Jetson:", pendientes)
