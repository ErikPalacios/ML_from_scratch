# /// script
# requires-python = "==3.13.*"
# dependencies = [
#   "torch==2.16.0",
#   "onnx==1.24.0",
#   "onnxscript==0.7.2",
#   "onnxruntime==1.32.0",
#   "numpy==2.6.0",
#   "pillow==13.0.0",
#   "tritonclient[http,grpc]==2.76.0",
# ]
# ///
"""Hoja rápida «De PyTorch a Triton»: dejar listo el modelo, ONNX, paridad, TensorRT, model repository, batching y medir.

Lo de PyTorch, ONNX y ONNX Runtime corre de verdad en CPU, con un clasificador chico de 4 clases que `mundo/entrenar.py` entrena
con semilla fija. Los `config.pbtxt` se leen con el esquema oficial de Triton (viene en tritonclient) en `mundo/revisar.py`. Los
clientes le hablan a `mundo/servidor_prueba.py`, que imita las rutas de Triton: no es Triton, y cada tarjeta lo dice. Lo que pide
GPU NVIDIA (trtexec, el engine, Triton, perf_analyzer) va con `sin_correr`.

    uv run generar.py [--mostrar] [--todo] [--solo onnx-1] [--render]

Usa los puertos 18100 a 18102.
"""

import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MUNDO = AQUI / "mundo"
sys.path.insert(0, str(AQUI.parents[2] / "tools"))
from hoja_rapida import PATH_LIMPIO, Hoja  # noqa: E402

SIN_GPU = "pide una GPU NVIDIA"
CONFIG = "modelos/clasificador/config.pbtxt"
REVISAR = "python revisar.py modelos/clasificador"
APAGAR = "kill $(cat servidor.pid)"


def servidor(opciones: str = "") -> str:
    """Prende el servidor de prueba y espera a que conteste."""
    return (f"python servidor_prueba.py {opciones} > /dev/null 2>&1 &\necho $! > servidor.pid\n"
            "for i in $(seq 150); do curl -sf localhost:18100/v2/health/ready && break; sleep 0.2; done\n")


SECCIONES = [
    {
        "id": "pytorch",
        "titulo": "Dejar listo el modelo en PyTorch",
        "corto": "PyTorch",
        "que": "Antes de exportar: los pesos en su arquitectura, el modelo en modo inferencia, la foto preparada igual que al entrenar y el número que vas a defender.",
        "color": "#1F5FAE",
        "tarjetas": [
            {
                "titulo": "Cargar los pesos en su arquitectura",
                "fn": "load_state_dict",
                "py": """
                    import torch
                    from modelo import Clasificador

                    modelo = Clasificador()
                    pesos = torch.load("clasificador.pt", map_location="cpu",
                                       weights_only=True)
                    print(modelo.load_state_dict(pesos))
                    sum(p.numel() for p in modelo.parameters())
                """,
                "params": [("state_dict", "un diccionario: nombre de cada capa → su tensor de pesos, sin el código del modelo"),
                           ("weights_only=True", "solo tensores y tipos simples: un .pt puede traer código escondido"),
                           ("map_location", "a qué dispositivo; sin esto, uno guardado en GPU falla en una máquina sin GPU")],
                "ojo": "Si los nombres traen module. al principio, el modelo se guardó desde DataParallel o DDP (varias GPU): quita ese prefijo antes de cargar.",
            },
            {
                "titulo": "Ponerlo en modo inferencia",
                "fn": "eval",
                "py": """
                    import torch
                    from modelo import cargar

                    modelo = cargar()
                    foto = torch.ones(1, 3, 64, 64)
                    print(modelo.eval().training)
                    print((modelo(foto) == modelo(foto)).all())
                """,
                "params": [("eval()", "Dropout se apaga y BatchNorm usa los promedios que guardó al entrenar"),
                           ("training", "False = modo inferencia; train() lo regresa a True"),
                           ("cargar()", "la función de modelo.py: arma el modelo, le pone los pesos y ya regresa en eval()")],
                "ojo": "eval() no apaga los gradientes: eso es inference_mode, otra cosa aparte.",
            },
            {
                "titulo": "Correrlo sin guardar gradientes",
                "fn": "inference_mode",
                "py": """
                    import torch
                    from modelo import cargar

                    modelo, foto = cargar(), torch.ones(1, 3, 64, 64)
                    print("normal        ", modelo(foto).requires_grad)
                    with torch.inference_mode():
                        print("inference_mode", modelo(foto).requires_grad)
                """,
                "params": [("requires_grad", "True: PyTorch guardó los pasos intermedios para un backward que nunca va a llegar"),
                           ("no_grad()", "parecido; lo que sale sí se puede usar después para entrenar")],
                "ojo": "Vale solo en el hilo donde lo pones: en un servidor va adentro de la función que corre el modelo.",
            },
            {
                "titulo": "Preparar la foto igual que al entrenar",
                "fn": "preparar",
                "py": """
                    import numpy as np
                    from PIL import Image, ImageOps

                    MEDIA = np.array([0.485, 0.456, 0.406], np.float32)
                    DESVIACION = np.array([0.229, 0.224, 0.225], np.float32)

                    def preparar(ruta):
                        foto = ImageOps.exif_transpose(Image.open(ruta))
                        foto = foto.convert("RGB").resize((64, 64))
                        x = (np.asarray(foto, np.float32) / 255 - MEDIA) / DESVIACION
                        return x.transpose(2, 0, 1)
                """,
                "archivo": "preproceso.py",
                "correr": "python -c 'from preproceso import preparar; x = preparar(\"fotos/P-1001.jpg\"); print(x.shape, x.dtype)'",
                "params": [("exif_transpose", "endereza la foto del celular: la rotación viene aparte, en los metadatos"),
                           ("convert(\"RGB\")", "siempre 3 canales y en ese orden (OpenCV los da al revés, BGR)"),
                           ("MEDIA, DESVIACION", "los mismos números del entrenamiento"),
                           ("transpose(2, 0, 1)", "de alto × ancho × canales a canales primero, como lo pide PyTorch")],
                "ojo": "Un solo archivo que importan el entrenamiento, la evaluación y el gateway (la API que recibe la foto). Copiarlo «parecido» es la falla más común al servir.",
            },
            {
                "titulo": "El acierto de referencia",
                "fn": "argmax",
                "py": """
                    import numpy as np, torch
                    from modelo import cargar

                    lote = np.load("lote.npz")
                    with torch.inference_mode():
                        logits = cargar()(torch.from_numpy(lote["x"]))
                    print(logits.shape, logits.dtype)
                    (logits.argmax(1).numpy() == lote["y"]).mean()
                """,
                "params": [("lote.npz", "40 fotos que el modelo no vio, ya preparadas (x), con su categoría (y)"),
                           ("logits", "los 4 puntajes que da el modelo antes del softmax (la cuenta que los vuelve probabilidades), uno por categoría"),
                           ("argmax(1)", "la posición del puntaje más alto de cada foto")],
                "ojo": "Aquí da 1.0 porque son dibujos fáciles. Con tu modelo, guarda este número: cada paso que sigue se compara con él.",
            },
        ],
    },
    {
        "id": "onnx",
        "titulo": "Exportar a ONNX y revisarlo",
        "corto": "ONNX",
        "que": "ONNX es un archivo con la red completa (operaciones y pesos) que corre sin PyTorch. Exportar es una línea; revisar qué salió, tres más.",
        "color": "#3D5AFE",
        "tarjetas": [
            {
                "titulo": "Exportar con el batch libre",
                "fn": "dynamic_shapes",
                "py": """
                    import torch
                    from modelo import cargar

                    ejemplo = torch.randn(2, 3, 64, 64)
                    torch.onnx.export(cargar(), (ejemplo,), "nuevo.onnx",
                        input_names=["imagen"], output_names=["logits"],
                        dynamic_shapes={"x": {0: "batch"}},
                        external_data=False, verbose=False)
                """,
                "archivo": "exportar.py",
                "correr": "python exportar.py\nls nuevo.onnx",
                "params": [("ejemplo", "una entrada con la forma correcta; los valores no importan"),
                           ("\"x\"", "el nombre del argumento en forward(self, x), no el de input_names"),
                           ("{0: \"batch\"}", "el eje 0 (cuántas fotos) queda libre; los demás, fijos"),
                           ("input_names", "así se van a llamar en Triton y en el cliente"),
                           ("external_data=False", "todo en un archivo; si no, los pesos salen aparte, en nuevo.onnx.data")],
                "ojo": "Es el exportador nuevo (dynamo=True), el normal desde PyTorch 2.9. dynamic_axes es del viejo, dynamo=False.",
            },
            {
                "titulo": "¿Es un ONNX válido?",
                "fn": "check_model",
                "py": """
                    import onnx

                    modelo = onnx.load("clasificador.onnx")
                    onnx.checker.check_model(modelo, full_check=True)
                    print("válido, opset", modelo.opset_import[0].version)
                """,
                "params": [("check_model", "si está bien no dice nada; si no, lanza un error"),
                           ("full_check=True", "además calcula la forma de cada tensor y revisa que cuadren"),
                           ("opset", "la versión de la lista de operaciones de ONNX: quien lo lea tiene que conocerla")],
                "ojo": "Válido no quiere decir correcto: puede estar bien escrito y dar otros números. Eso lo ve la pestaña Paridad.",
            },
            {
                "titulo": "Ver nombres, formas y tipos",
                "fn": "get_inputs",
                "py": """
                    import onnxruntime as ort

                    sesion = ort.InferenceSession("clasificador.onnx")
                    for t in sesion.get_inputs() + sesion.get_outputs():
                        print(t.name, t.shape, t.type)
                """,
                "params": [("name", "va igual, letra por letra, en config.pbtxt y en el cliente"),
                           ("'batch'", "un texto en la forma = eje libre; un número = eje fijo"),
                           ("tensor(float)", "float32: en Triton se escribe TYPE_FP32")],
                "ojo": "Si aquí ves un 1 donde esperabas 'batch', el modelo solo acepta una foto a la vez.",
            },
            {
                "titulo": "Correrlo sin PyTorch",
                "fn": "InferenceSession",
                "py": """
                    import numpy as np, onnxruntime as ort

                    sesion = ort.InferenceSession(
                        "clasificador.onnx", providers=["CPUExecutionProvider"])
                    x = np.load("lote.npz")["x"]
                    for n in (1, 32):
                        logits = sesion.run(["logits"], {"imagen": x[:n]})[0]
                        print(n, "→", logits.shape)
                """,
                "params": [("ONNX Runtime", "el motor de Microsoft que corre archivos ONNX, en CPU o en GPU"),
                           ("providers", "dónde corre; en GPU, CUDAExecutionProvider (paquete onnxruntime-gpu)"),
                           ("run(salidas, entradas)", "qué salidas quieres (None = todas) y un diccionario nombre → arreglo")],
                "ojo": "Pruébalo con 1 y con el batch más grande que vayas a usar: así sabes que el eje libre funciona de verdad.",
            },
            {
                "titulo": "Qué operaciones quedaron",
                "fn": "op_type",
                "py": """
                    import onnx
                    from collections import Counter

                    grafo = onnx.load("clasificador.onnx").graph
                    Counter(nodo.op_type for nodo in grafo.node)
                """,
                "params": [("Conv, Relu", "las tres capas del modelo"), ("ReduceMean, Reshape", "el promedio final y quitarle los ejes que sobran"),
                           ("Gemm", "la capa lineal que da los 4 puntajes")],
                "ojo": "BatchNorm y Dropout ya no están: el exportador metió BatchNorm en los pesos de Conv y quitó Dropout, que al servir no hace nada.",
            },
            {
                "titulo": "Meter la normalización en el modelo",
                "fn": "uint8",
                "py": """
                    import torch
                    from modelo import Clasificador, cargar
                    from preproceso import DESVIACION, MEDIA

                    class Crudo(Clasificador):
                        def forward(self, x):                # x: de 0 a 255
                            m, d = (torch.tensor(v).view(3, 1, 1)
                                    for v in (MEDIA, DESVIACION))
                            return super().forward((x.float() / 255 - m) / d)

                    foto = torch.zeros(1, 3, 64, 64, dtype=torch.uint8)
                    torch.onnx.export(cargar(Crudo), (foto,), "crudo.onnx",
                                      verbose=False)
                """,
                "archivo": "crudo.py",
                "correr": "python crudo.py\npython -c 'import onnxruntime as o; print(o.InferenceSession(\"crudo.onnx\").get_inputs()[0].type)'",
                "params": [("Crudo", "el mismo modelo y los mismos pesos; solo cambia lo que hace primero"),
                           ("m, d", "la media y la desviación quedan escritas adentro del ONNX"),
                           ("uint8", "1 byte por número en vez de 4: la petición pesa la cuarta parte; en config.pbtxt es TYPE_UINT8")],
                "ojo": "El cliente ya no normaliza: si lo sigue haciendo, se normaliza dos veces y nada truena. En tu export pon también input_names y dynamic_shapes (tarjeta 1): aquí se quitaron para que quepa.",
            },
        ],
    },
    {
        "id": "paridad",
        "titulo": "Paridad: ¿predice lo mismo?",
        "corto": "Paridad",
        "que": "Paridad es comprobar que el archivo que vas a servir contesta igual que el modelo que evaluaste. Se hace con las mismas fotos en los dos lados.",
        "color": "#8E5BE6",
        "tarjetas": [
            {
                "titulo": "La mayor diferencia entre logits",
                "fn": "abs",
                "py": """
                    import numpy as np, onnxruntime as ort, torch
                    from modelo import cargar

                    x = np.load("lote.npz")["x"]
                    with torch.inference_mode():
                        a = cargar()(torch.from_numpy(x)).numpy()
                    sesion = ort.InferenceSession("clasificador.onnx")
                    b = sesion.run(None, {"imagen": x})[0]
                    print(f"{abs(a - b).max():.1e} en logits de {abs(a).max():.1f}")
                """,
                "params": [("a", "PyTorch, la referencia"), ("b", "el ONNX, lo que vas a servir"),
                           ("max()", "la peor de todas; el promedio esconde una foto muy mala")],
                "ojo": "Una diferencia diminuta es redondeo: otro motor suma en otro orden. Si se acerca al tamaño de los logits, el export está mal.",
            },
            {
                "titulo": "¿En cuántas fotos dicen lo mismo?",
                "fn": "argmax",
                "py": """
                    import numpy as np
                    from motores import con_onnx, con_torch

                    x = np.load("lote.npz")["x"]
                    a, b = con_torch(x), con_onnx(x)
                    igual = a.argmax(1) == b.argmax(1)
                    print("misma categoría:", igual.mean())
                    dos = np.sort(a, axis=1)[:, -2:]
                    print("menor margen:", (dos[:, 1] - dos[:, 0]).min().round(2))
                """,
                "params": [("con_torch, con_onnx", "las dos corridas de la tarjeta 1, guardadas como funciones en motores.py"),
                           ("misma categoría", "acuerdo top-1: en qué parte de las fotos coincide la primera opción"),
                           ("menor margen", "la foto más dudosa: la distancia entre su primer puntaje y el segundo; si se parece a la diferencia, la categoría puede cambiar")],
                "ojo": "Compara contra lo que dijo PyTorch, no contra la etiqueta: aquí la pregunta no es si acierta, es si contesta lo mismo.",
            },
            {
                "titulo": "Convertir el ONNX a FP16",
                "fn": "convert_float_to_float16",
                "py": """
                    import os, onnx
                    from onnxruntime.transformers import float16

                    chico = float16.convert_float_to_float16(
                        onnx.load("clasificador.onnx"), keep_io_types=True)
                    onnx.save(chico, "clasificador-fp16.onnx")
                    for f in ("clasificador.onnx", "clasificador-fp16.onnx"):
                        print(os.path.getsize(f), "bytes", f)
                """,
                "params": [("FP16", "números de 2 bytes en vez de 4 (FP32): los pesos ocupan la mitad"),
                           ("keep_io_types=True", "la entrada y la salida siguen en FP32: el cliente no cambia"),
                           ("bytes", "no baja justo a la mitad: el archivo también trae el grafo")],
                "ojo": "FP16 llega hasta 65,504: un valor mayor adentro de la red se vuelve infinito. Para TensorRT, NVIDIA recomienda su propio conversor (pestaña TensorRT).",
            },
            {
                "titulo": "Paridad del FP16",
                "fn": "float16",
                "antes": "python -c 'import onnx; from onnxruntime.transformers.float16 import convert_float_to_float16 as c; onnx.save(c(onnx.load(\"clasificador.onnx\"), keep_io_types=True), \"clasificador-fp16.onnx\")'",
                "py": """
                    import numpy as np
                    from motores import con_onnx

                    x = np.load("lote.npz")["x"]
                    a, b = con_onnx(x), con_onnx(x, "clasificador-fp16.onnx")
                    igual = a.argmax(1) == b.argmax(1)
                    print(f"diferencia máxima {abs(a - b).max():.1e}")
                    print("misma categoría  ", igual.mean())
                    print("paso de FP16 en 4", np.spacing(np.float16(4)))
                """,
                "params": [("clasificador-fp16.onnx", "el que hizo la tarjeta 3"),
                           ("diferencia máxima", "mucho mayor que en FP32: es lo normal al usar la mitad de los bits"),
                           ("spacing", "el hueco entre un número y el siguiente que FP16 puede escribir")],
                "ojo": "Si en FP16 cambian muchas categorías, no es redondeo: revisa primero que el FP32 pase, y luego busca la capa (pestaña Fallas).",
            },
            {
                "titulo": "Que el CI se detenga si no pasa",
                "fn": "SystemExit",
                "py": """
                    import sys, numpy as np
                    from motores import con_onnx, con_torch

                    x, tope = np.load("lote.npz")["x"], float(sys.argv[1])
                    a, b = con_torch(x), con_onnx(x)
                    igual = (a.argmax(1) == b.argmax(1)).mean()
                    if abs(a - b).max() > tope or igual < 0.995:
                        raise SystemExit("NO PASA")
                    print("pasa")
                """,
                "archivo": "paridad.py",
                "correr": "python paridad.py 0.01\npython paridad.py 1e-9",
                "params": [("0.01", "el tope de diferencia: más que el redondeo, mucho menos que un logit"),
                           ("0.995", "el acuerdo mínimo de categoría"),
                           ("SystemExit(texto)", "imprime el texto y sale con código 1: el CI (lo que corre en cada cambio) se detiene")],
                "ojo": "El segundo tope es imposible a propósito, para verlo fallar. Nunca subas el tope para que un modelo pase: busca por qué cambió.",
            },
        ],
    },
    {
        "id": "tensorrt",
        "titulo": "Compilar con TensorRT",
        "corto": "TensorRT",
        "que": "TensorRT convierte el ONNX en un engine (model.plan): el modelo ya compilado para un tipo de GPU NVIDIA. Corre más rápido, pero solo ahí.",
        "color": "#0C7A5B",
        "tarjetas": [
            {
                "titulo": "Pasar el ONNX a FP16 (TensorRT 11)",
                "fn": "autocast",
                "cmd": """
                    uvx --python 3.12 \\
                      --from 'nvidia-modelopt[onnx]==0.49.0' \\
                      python -m modelopt.onnx.autocast \\
                      --onnx_path clasificador.onnx \\
                      --output_path clasificador-fp16.onnx \\
                      --keep_io_types | tail -n 2
                """,
                "params": [("ModelOpt", "la herramienta de NVIDIA para bajar la precisión de un modelo; esta parte sí corre sin GPU"),
                           ("autocast", "pasa a FP16 los nodos donde es seguro y deja en FP32 los que se saldrían de rango"),
                           ("--keep_io_types", "la entrada y la salida siguen en FP32, como dice config.pbtxt"),
                           ("--calibration_data", "un .npz con fotos reales; sin esto, decide con datos al azar")],
                "ojo": "Desde TensorRT 11 la precisión viene en el ONNX. Este paso va antes de trtexec, y después se repite la paridad.",
            },
            {
                "titulo": "Compilar el engine (TensorRT 11)",
                "fn": "--minShapes",
                "cmd": """
                    docker run --rm --gpus all -v "$PWD:/alba" -w /alba \\
                      nvcr.io/nvidia/tensorrt:26.12-py3 trtexec \\
                      --onnx=clasificador-fp16.onnx \\
                      --saveEngine=model.plan \\
                      --minShapes=imagen:1x3x64x64 \\
                      --optShapes=imagen:8x3x64x64 \\
                      --maxShapes=imagen:32x3x64x64
                """,
                "sin_correr": SIN_GPU,
                "params": [("trtexec", "el programa de TensorRT que compila y mide; ya viene en la imagen"),
                           ("--minShapes / --maxShapes", "el batch más chico y el más grande que va a aceptar el engine"),
                           ("--optShapes", "el tamaño para el que se afina: el que de verdad llega, no el máximo"),
                           ("imagen", "el nombre de la entrada en el ONNX"),
                           ("26.12", "año.mes de la imagen; esta trae TensorRT 11.5")],
                "ojo": "Usa el mismo año.mes que tu imagen de Triton: por defecto, un engine solo carga con la versión de TensorRT y el tipo de GPU con que se compiló (nvidia-smi te dice cuál tienes).",
            },
            {
                "titulo": "Lo mismo con TensorRT 10",
                "fn": "--fp16",
                "cmd": """
                    docker run --rm --gpus all -v "$PWD:/alba" -w /alba \\
                      nvcr.io/nvidia/tensorrt:24.08-py3 trtexec \\
                      --onnx=clasificador.onnx --fp16 \\
                      --saveEngine=model.plan \\
                      --minShapes=imagen:1x3x64x64 \\
                      --optShapes=imagen:8x3x64x64 \\
                      --maxShapes=imagen:32x3x64x64
                """,
                "sin_correr": SIN_GPU,
                "params": [("--fp16", "deja que TensorRT use FP16 en las capas donde le conviene; parte del ONNX en FP32"),
                           ("24.08", "agosto de 2024: trae TensorRT 10.3")],
                "ojo": "En TensorRT 11 quitaron --fp16, --int8 y --best: el mismo comando termina en error. Allá se convierte antes, con autocast.",
            },
            {
                "titulo": "Medir el engine solo",
                "fn": "--loadEngine",
                "cmd": """
                    trtexec --loadEngine=model.plan \\
                      --shapes=imagen:1x3x64x64
                    trtexec --loadEngine=model.plan \\
                      --shapes=imagen:8x3x64x64 --dumpProfile
                """,
                "sin_correr": SIN_GPU,
                "params": [("trtexec", "se corre adentro del contenedor de TensorRT con que compilaste"),
                           ("--loadEngine", "usa el que ya está compilado, no lo vuelve a hacer"),
                           ("--shapes", "el batch con el que mide; tiene que caber entre el mínimo y el máximo"),
                           ("--dumpProfile", "cuánto tarda cada capa")],
                "ojo": "Es el mejor caso: sin red, sin cola y sin preparar la foto. Lo que ve la gente se mide con perf_analyzer (pestaña Medir).",
            },
        ],
    },
    {
        "id": "repositorio",
        "titulo": "El model repository y config.pbtxt",
        "corto": "Repositorio",
        "que": "Triton lee una carpeta con un formato fijo: un modelo por carpeta, una versión por subcarpeta y un config.pbtxt que describe la entrada y la salida.",
        "color": "#B4237A",
        "tarjetas": [
            {
                "titulo": "La carpeta que Triton espera",
                "fn": "model.onnx",
                "cmd": "mkdir -p modelos/clasificador/4\ncp clasificador.onnx modelos/clasificador/4/model.onnx\ntouch modelos/clasificador/config.pbtxt\nfind modelos | sort",
                "params": [("modelos", "el model repository: la carpeta que le pasas a Triton"), ("clasificador", "el nombre del modelo"),
                           ("4", "la versión, siempre un número; si hay varias, sirve la más alta"),
                           ("model.onnx", "el nombre que busca; con TensorRT es model.plan")],
                "ojo": "Una carpeta de versión llamada v4 se ignora, y también una que empieza con 0: el nombre tiene que ser solo el número.",
            },
            {
                "titulo": "El config.pbtxt para ONNX",
                "fn": "max_batch_size",
                "proto": """
                    name: "clasificador"
                    backend: "onnxruntime"
                    max_batch_size: 32
                    input [
                      { name: "imagen", data_type: TYPE_FP32,
                        dims: [ 3, 64, 64 ] }
                    ]
                    output [
                      { name: "logits", data_type: TYPE_FP32, dims: [ 4 ] }
                    ]
                """,
                "archivo": CONFIG,
                "correr": REVISAR,
                "params": [("backend", "quién lo corre; para un engine es \"tensorrt\", y el archivo de la versión, model.plan"),
                           ("max_batch_size", "el batch más grande (con un engine, no más que --maxShapes); si es mayor que 0, Triton le pone el eje del batch a cada forma"),
                           ("dims", "la forma de una sola foto, sin el batch; name y data_type, iguales que en el ONNX"),
                           ("revisar.py", "lo lee con el esquema oficial de Triton y lo compara con el ONNX; no es parte de Triton")],
                "ojo": "Aquí falta el bloque dynamic_batching. Con ONNX y TensorRT, Triton lo agrega por su cuenta, con espera 0; con PyTorch, no. Mejor escríbelo tú (pestaña Batching).",
            },
            {
                "titulo": "Calentar antes de recibir gente",
                "fn": "model_warmup",
                "proto": """
                    name: "clasificador"
                    backend: "onnxruntime"
                    max_batch_size: 32
                    model_warmup [
                      {
                        name: "lote de ceros"
                        batch_size: 32
                        count: 3
                        inputs {
                          key: "imagen"
                          value { data_type: TYPE_FP32, zero_data: true,
                                  dims: [ 3, 64, 64 ] }
                        }
                      }
                    ]
                """,
                "archivo": CONFIG,
                "correr": REVISAR,
                "params": [("model_warmup", "peticiones de prueba que Triton corre al cargar el modelo"),
                           ("count", "cuántas veces"), ("zero_data", "manda ceros; también hay random_data y un archivo"),
                           ("key", "el nombre de la entrada")],
                "ojo": "El modelo no sale como listo hasta que terminan bien. Aquí se quitaron input y output para que quepa: en tu archivo van.",
            },
        ],
    },
    {
        "id": "batching",
        "titulo": "Juntar peticiones: dynamic batching",
        "corto": "Batching",
        "que": "La GPU rinde más con varias fotos juntas. Triton puede esperar unos milisegundos, juntar las que lleguen de distintos clientes y correrlas de una vez. Para que quepan, estos config van sin input ni output; en tu archivo, déjalos.",
        "color": "#8F6210",
        "tarjetas": [
            {
                "titulo": "Prenderlo",
                "fn": "dynamic_batching",
                "proto": """
                    name: "clasificador"
                    backend: "onnxruntime"
                    max_batch_size: 32
                    dynamic_batching {
                      max_queue_delay_microseconds: 2000
                    }
                """,
                "archivo": CONFIG,
                "correr": REVISAR,
                "params": [("max_queue_delay_microseconds", "cuánto espera a que lleguen más: 2000 µs son 2 ms; sin ponerlo es 0"),
                           ("max_batch_size", "el tope: si se llena antes, sale de inmediato")],
                "ojo": "Con espera 0 también junta: agarra lo que se formó mientras el modelo estaba ocupado. Empieza ahí y súbela midiendo.",
            },
            {
                "titulo": "¿Cuántas alcanza a juntar la espera?",
                "fn": "espera_ms",
                "py": """
                    for por_segundo in (50, 500, 5000):
                        for espera_ms in (2, 10):
                            llegan = por_segundo * espera_ms / 1000
                            batch = min(32, 1 + llegan)
                            print(por_segundo, "por segundo, espera",
                                  espera_ms, "ms → batch de", round(batch, 1))
                """,
                "params": [("por_segundo", "las peticiones que llegan a esa copia de Triton"),
                           ("1 +", "la primera, que es la que abre la espera"),
                           ("llegan", "las que caen, en promedio, durante la espera"),
                           ("min(32, …)", "el tope es max_batch_size")],
                "ojo": "Con poco tráfico, esperar más solo agrega latencia: 10 ms para juntar 1.5 fotos. Es una cuenta de papel; el dato real sale de las métricas.",
            },
            {
                "titulo": "Preferir ciertos tamaños",
                "fn": "preferred_batch_size",
                "proto": """
                    name: "clasificador"
                    backend: "tensorrt"
                    max_batch_size: 32
                    dynamic_batching {
                      preferred_batch_size: [ 8, 32 ]
                      max_queue_delay_microseconds: 2000
                    }
                """,
                "archivo": CONFIG,
                "correr": REVISAR,
                "params": [("[ 8, 32 ]", "si puede formar uno de esos tamaños, lo manda sin esperar más"),
                           ("max_queue_delay_microseconds", "si no lo logra en ese tiempo, sale con lo que haya")],
                "ojo": "La documentación dice que casi nadie lo necesita: solo si compilaste el engine con varios perfiles y unos tamaños rinden mucho más.",
            },
            {
                "titulo": "Que la cola no crezca sin fin",
                "fn": "default_queue_policy",
                "proto": """
                    name: "clasificador"
                    backend: "onnxruntime"
                    max_batch_size: 32
                    dynamic_batching {
                      max_queue_delay_microseconds: 2000
                      default_queue_policy {
                        max_queue_size: 200
                        default_timeout_microseconds: 100000
                        timeout_action: REJECT
                      }
                    }
                """,
                "archivo": CONFIG,
                "correr": REVISAR,
                "params": [("max_queue_size", "cuántas pueden esperar; 0 = sin tope"),
                           ("default_timeout_microseconds", "cuánto puede esperar una: 100 000 µs son 100 ms; 0 = para siempre"),
                           ("REJECT", "al vencer, contesta con error; DELAY la deja para después")],
                "ojo": "El tiempo en la cola va menor que el del gateway: si el gateway ya se cansó, calcular esa foto es gastar GPU para nadie.",
            },
            {
                "titulo": "Más copias del modelo en la GPU",
                "fn": "instance_group",
                "proto": """
                    name: "clasificador"
                    backend: "onnxruntime"
                    max_batch_size: 32
                    dynamic_batching { max_queue_delay_microseconds: 2000 }
                    instance_group [
                      { count: 2, kind: KIND_GPU }
                    ]
                """,
                "archivo": CONFIG,
                "correr": REVISAR,
                "params": [("count", "copias del modelo por cada GPU: mientras una recibe datos, la otra calcula"),
                           ("KIND_GPU", "en GPU; KIND_CPU la corre en CPU (TensorRT no puede)"),
                           ("gpus: [ 0 ]", "en qué GPU; sin esto, en todas")],
                "ojo": "Cada copia ocupa su propia memoria de GPU. Sin este bloque hay una por GPU. Sube de una en una y mide: llega un punto en que ya no ayuda.",
            },
        ],
    },
    {
        "id": "clientes",
        "titulo": "Levantar Triton y pedirle una predicción",
        "corto": "Clientes",
        "que": "Un docker run, tres rutas para ver si está vivo y dos formas de llamarlo. Aquí los clientes le hablan a un servidor de prueba que imita esas rutas, no a Triton.",
        "color": "#0E7490",
        "tarjetas": [
            {
                "titulo": "Levantar Triton",
                "fn": "tritonserver",
                "cmd": """
                    docker run --rm --gpus all --name triton \\
                      -p 8000:8000 -p 8001:8001 -p 8002:8002 \\
                      -v "$PWD/modelos:/models" \\
                      nvcr.io/nvidia/tritonserver:26.12-py3 \\
                      tritonserver --model-repository=/models
                """,
                "sin_correr": "la imagen son más de 9 GB de descarga y aquí no hay GPU NVIDIA",
                "params": [("8000 / 8001 / 8002", "los puertos de HTTP, gRPC (tarjeta 5) y métricas"),
                           ("-v …:/models", "tu carpeta de modelos, vista adentro del contenedor"),
                           ("--gpus all", "quítalo en una máquina sin GPU: con backend onnxruntime también corre en CPU"),
                           ("26.12-py3", "el mismo año.mes con que compilaste el engine")],
                "ojo": "Al arrancar imprime una tabla con cada modelo: busca READY. Lee la carpeta una sola vez: si cambias un archivo, reinicia.",
            },
            {
                "titulo": "¿Ya puede atender?",
                "fn": "/v2/health/ready",
                "antes": servidor(),
                "despues": APAGAR,
                "cmd": """
                    curl -s -o /dev/null -w '%{http_code}\\n' \\
                      localhost:18100/v2/health/ready
                """,
                "params": [("200", "listo, con todos los modelos cargados; Triton contesta 400 si alguno falta"),
                           ("/v2/health/live", "solo si el proceso responde: es la que va en la livenessProbe de Kubernetes (la revisión que reinicia el contenedor si falla)"),
                           ("/v2/models/clasificador/ready", "un modelo en particular"),
                           ("18100", "el servidor de prueba, no Triton; en Triton es el 8000")],
                "ojo": "No pongas ready en la livenessProbe: si un modelo no carga, Kubernetes reinicia Triton una y otra vez, y eso no lo arregla.",
            },
            {
                "titulo": "Qué entradas y salidas tiene",
                "fn": "/v2/models",
                "antes": servidor(),
                "despues": APAGAR,
                "cmd": """
                    curl -s localhost:18100/v2/models/clasificador |
                      jq -c '.versions, .inputs[], .outputs[]'
                """,
                "params": [("versions", "las versiones que está sirviendo"), ("shape", "el −1 es el batch, libre"),
                           ("datatype", "aquí se escribe FP32, sin el TYPE_ de config.pbtxt"),
                           ("/config", "al final de la ruta: la configuración completa que Triton está usando")],
                "ojo": "Contra un servidor de prueba, no Triton. Antes de culpar al cliente, compara estos nombres y formas con los que mandas.",
            },
            {
                "titulo": "Llamarlo por HTTP",
                "fn": "InferInput",
                "antes": servidor(),
                "despues": APAGAR,
                "py": """
                    import tritonclient.http as triton
                    from preproceso import preparar

                    cliente = triton.InferenceServerClient("localhost:18100")
                    x = preparar("fotos/P-1001.jpg")[None]
                    entrada = triton.InferInput("imagen", x.shape, "FP32")
                    entrada.set_data_from_numpy(x)
                    cliente.infer("clasificador", [entrada]).as_numpy("logits")
                """,
                "params": [("tritonclient", "la librería oficial: pip install \"tritonclient[http]\""),
                           ("[None]", "agrega el eje del batch: de (3, 64, 64) a (1, 3, 64, 64)"),
                           ("InferInput", "nombre, forma con batch y tipo"),
                           ("as_numpy", "la salida, por su nombre")],
                "ojo": "Contra un servidor de prueba, no Triton. La dirección va sin http://. En Triton, el puerto es el 8000.",
            },
            {
                "titulo": "Llamarlo por gRPC",
                "fn": "tritonclient.grpc",
                "antes": servidor(),
                "despues": APAGAR,
                "py": """
                    import tritonclient.grpc as triton
                    from preproceso import preparar

                    cliente = triton.InferenceServerClient("localhost:18101")
                    x = preparar("fotos/P-1001.jpg")[None]
                    entrada = triton.InferInput("imagen", x.shape, "FP32")
                    entrada.set_data_from_numpy(x)
                    r = cliente.infer("clasificador", [entrada], client_timeout=0.5)
                    r.as_numpy("logits")
                """,
                "params": [("tritonclient.grpc", "lo demás se escribe igual que por HTTP; se instala con tritonclient[grpc]"),
                           ("gRPC", "un protocolo binario que deja la conexión abierta para muchas peticiones"),
                           ("client_timeout", "segundos que espera el cliente; si no llega, lanza un error"),
                           ("18101", "aquí; en Triton es el 8001")],
                "ojo": "Contra un servidor de prueba, no Triton. En Kubernetes, una conexión gRPC se queda pegada a un solo pod (una copia del servidor): los demás no reciben nada de ese cliente.",
            },
            {
                "titulo": "De logits a la respuesta de la API",
                "fn": "exp",
                "py": """
                    import json, numpy as np
                    from motores import con_onnx
                    from preproceso import preparar

                    logits = con_onnx(preparar("fotos/P-1001.jpg")[None])[0]
                    prob = np.exp(logits - logits.max())
                    prob /= prob.sum()
                    nombres = json.load(open("etiquetas.json"))
                    {nombres[i]: round(float(prob[i]), 3)
                     for i in prob.argsort()[::-1][:2]}
                """,
                "params": [("exp … / sum", "el softmax: puntajes → probabilidades que suman 1"),
                           ("- logits.max()", "para que exp no se desborde con un puntaje grande"),
                           ("argsort()[::-1][:2]", "las 2 más altas, de mayor a menor"),
                           ("etiquetas.json", "los nombres, en el orden del entrenamiento")],
                "ojo": "Si etiquetas.json está en otro orden, todo contesta 200 con la categoría equivocada: guárdalo junto al modelo, con su versión.",
            },
        ],
    },
    {
        "id": "medir",
        "titulo": "Medir: cuánto tarda y dónde se va el tiempo",
        "corto": "Medir",
        "que": "Primero el modelo solo, luego el servidor con carga. p99 es el tiempo que solo rebasa 1 de cada 100 peticiones.",
        "color": "#6150D9",
        "tarjetas": [
            {
                "titulo": "p50, p95 y p99 del modelo solo",
                "fn": "percentile",
                "py": """
                    import time, numpy as np, onnxruntime as ort

                    sesion = ort.InferenceSession("clasificador.onnx")
                    x, ms = np.load("lote.npz")["x"][:1], []
                    for _ in range(550):
                        t = time.perf_counter()
                        sesion.run(None, {"imagen": x})
                        ms.append((time.perf_counter() - t) * 1000)
                    print(np.percentile(ms[50:], [50, 95, 99]).round(2), "ms")
                """,
                "params": [("ms[50:]", "tira las primeras 50: son de calentamiento"),
                           ("p50", "la mitad de las veces tarda menos que esto"),
                           ("perf_counter", "el reloj para medir tiempos cortos")],
                "ojo": "Tus números van a ser otros: esto es CPU y un modelo de juguete. Reporta el p99 junto al p50: el promedio esconde las lentas.",
            },
            {
                "titulo": "Guardar fotos reales para la prueba",
                "fn": "b64",
                "py": """
                    import base64, json, numpy as np

                    datos = []
                    for foto in np.load("lote.npz")["x"].astype("<f4"):
                        b64 = base64.b64encode(foto.tobytes()).decode()
                        datos.append({"imagen": {"b64": b64}})
                    json.dump({"data": datos}, open("fotos.json", "w"))
                    print(len(datos), "fotos; la última empieza con", b64[:16])
                """,
                "params": [("data", "una lista: un elemento por petición, con todas sus entradas por nombre"),
                           ("b64", "los bytes del tensor escritos como texto"),
                           ("\"<f4\"", "float32 en el orden de bytes que pide perf_analyzer (little-endian)")],
                "ojo": "Cada elemento es una sola foto, sin el eje del batch. Sin este archivo, perf_analyzer manda números al azar.",
            },
            {
                "titulo": "¿Cuánto aguanta como máximo?",
                "fn": "--concurrency-range",
                "cmd": """
                    docker run --rm --net=host -v "$PWD:/alba" \\
                      nvcr.io/nvidia/tritonserver:26.12-py3-sdk \\
                      perf_analyzer -m clasificador -u localhost:8000 \\
                      --input-data /alba/fotos.json --percentile=99 \\
                      --concurrency-range 1:33:8
                """,
                "sin_correr": "mide a Triton, y aquí no hay GPU NVIDIA",
                "params": [("perf_analyzer", "el programa de NVIDIA que le manda carga a Triton; viene en la imagen -sdk"),
                           ("1:33:8", "de 1 a 33 clientes a la vez, de 8 en 8: 1, 9, 17, 25, 33"),
                           ("--percentile=99", "reporta el p99 y con ese decide si la medición ya es estable"),
                           ("throughput", "inferencias por segundo: busca dónde deja de subir y solo sube la latencia")],
                "ojo": "Cada cliente espera su respuesta antes de mandar otra: si Triton se frena, la carga también. Por eso este p99 sale mejor que el real.",
            },
            {
                "titulo": "¿Qué p99 da con mi tráfico?",
                "fn": "--request-rate-range",
                "cmd": """
                    perf_analyzer -m clasificador -u localhost:8000 \\
                      --input-data fotos.json --percentile=99 \\
                      --request-rate-range 200:600:200 \\
                      --request-distribution poisson --max-threads 64
                """,
                "sin_correr": "mide a Triton, y aquí no hay GPU NVIDIA",
                "params": [("200:600:200", "200, 400 y 600 peticiones por segundo, lleguen o no las respuestas"),
                           ("poisson", "llegan a ratos juntas y a ratos separadas, como la gente; el default es constant"),
                           ("perf_analyzer", "adentro de la imagen -sdk de la tarjeta 3, o en Linux con pip install perf-analyzer"),
                           ("--max-threads", "hilos para mandarlas; con pocos (4 por defecto) no alcanza a mandar todas"),
                           ("queue", "en el reporte: el tiempo en la cola. Si crece y el cómputo no, falta capacidad")],
                "ojo": "Este es el número para decir «cumple»: prueba con tu pico de tráfico, no con el promedio.",
            },
            {
                "titulo": "¿Se va en la cola o en el modelo?",
                "fn": "nv_inference_queue_duration_us",
                "antes": servidor("--espera-us 5000") + "python carga.py",
                "despues": APAGAR,
                "cmd": """
                    curl -s localhost:18102/metrics > m.txt
                    awk '/^nv_inference_request_success/ {n += $2} \\
                         /^nv_inference_queue_duration_us/ {cola += $2} \\
                         /^nv_inference_compute_infer_duration_us/ {mod += $2} \\
                         END {printf "cola %.1f ms, modelo %.1f ms\\n", \\
                              cola/n/1000, mod/n/1000}' m.txt
                """,
                "params": [("…queue_duration_us", "µs en la cola, sumados desde que arrancó; incluye la espera para juntar"),
                           ("…compute_infer…", "µs corriendo el modelo, también sumados"),
                           ("/ n", "entre las peticiones que salieron bien: el promedio de cada una"),
                           ("18102", "el servidor de prueba: estos ms no dicen nada de Triton; allá es el 8002")],
                "ojo": "Hay una línea por GPU y por modelo, y awk las suma: con varios modelos, filtra el tuyo con grep. Los contadores solo suben: en producción se mira cuánto subieron en los últimos minutos (rate en Prometheus), no el total.",
            },
            {
                "titulo": "El batch que de verdad se forma",
                "fn": "nv_inference_exec_count",
                "antes": servidor("--espera-us 5000") + "python carga.py",
                "despues": APAGAR,
                "cmd": """
                    curl -s localhost:18102/metrics > m.txt
                    grep -E '^nv_inference_(exec_)?count' m.txt
                    awk '/^nv_inference_count/ {n += $2} \\
                         /^nv_inference_exec_count/ {e += $2} \\
                         END {print n/e, "fotos por batch"}' m.txt
                """,
                "params": [("nv_inference_count", "fotos atendidas"), ("nv_inference_exec_count", "veces que corrió el modelo"),
                           ("n/e", "el batch promedio: 1.0 quiere decir que no está juntando nada"),
                           ("96 fotos", "las mandó antes un script, con 16 clientes a la vez, a un servidor de prueba, no Triton")],
                "ojo": "Suele quedar lejos de max_batch_size: ese es el tope, no lo que pasa. Afina el engine (--optShapes) para este número.",
            },
        ],
    },
    {
        "id": "diagnostico",
        "titulo": "Cuando algo falla",
        "corto": "Fallas",
        "que": "Los errores que vas a ver primero, con su mensaje real, y dónde mirar cuando el modelo no carga o contesta distinto.",
        "color": "#C9461C",
        "tarjetas": [
            {
                "titulo": "La forma o el tipo no son los que pide",
                "fn": "INVALID_ARGUMENT",
                "py": """
                    import numpy as np, onnxruntime as ort

                    sesion = ort.InferenceSession("clasificador.onnx")
                    x = np.load("lote.npz")["x"][:1]
                    for mala in (x[0], x.astype("float64")):
                        try:
                            sesion.run(None, {"imagen": mala})
                        except Exception as error:       # INVALID_ARGUMENT
                            print(error, "\\n")
                """,
                "params": [("Invalid rank", "le faltó el eje del batch: mandaste (3, 64, 64) y pide (1, 3, 64, 64)"),
                           ("tensor(double)", "es float64, lo que da NumPy si no dices nada; usa astype(\"float32\")"),
                           ("Got / Expected", "lo que mandaste / lo que pide el modelo")],
                "ojo": "Son mensajes de ONNX Runtime. Lo mejor es que falle así: los errores caros son los que no truenan (última pestaña).",
            },
            {
                "titulo": "El config no coincide con el modelo",
                "fn": "dims",
                "proto": """
                    name: "clasificador"
                    backend: "onnxruntime"
                    max_batch_size: 32
                    input [
                      { name: "imagen", data_type: TYPE_FP32,
                        dims: [ -1, 3, 64, 64 ] }
                    ]
                    output [
                      { name: "output", data_type: TYPE_FP32, dims: [ 4 ] }
                    ]
                """,
                "archivo": CONFIG,
                "correr": REVISAR,
                "params": [("[ -1, 3, 64, 64 ]", "sobra el −1: con max_batch_size mayor que 0, Triton ya pone el suyo y quedan 5 ejes"),
                           ("\"output\"", "el nombre se copia del ONNX, no se inventa: aquí es logits")],
                "ojo": "En Triton, el modelo no carga y el motivo sale en el log. Revisar el archivo antes toma un segundo; armar y levantar la imagen, minutos.",
            },
            {
                "titulo": "Un campo mal escrito",
                "fn": "max_batchsize",
                "proto": """
                    name: "clasificador"
                    backend: "onnxruntime"
                    max_batchsize: 32
                """,
                "archivo": CONFIG,
                "correr": REVISAR,
                "params": [("3:1", "línea 3, columna 1"), ("ModelConfig", "el esquema oficial de config.pbtxt, en model_config.proto"),
                           ("max_batch_size", "así se escribe")],
                "ojo": "El esquema no perdona un nombre que no conoce: por eso conviene revisar el archivo en el CI, sin GPU.",
            },
            {
                "titulo": "Nadie contesta en ese puerto",
                "fn": "-sS",
                "cmd": "curl -sS localhost:18119/v2/health/ready",
                "params": [("-sS", "sin barra de avance, pero con el error"),
                           ("(7)", "no hay nadie escuchando en ese puerto: Triton no arrancó, se cerró o es otro puerto")],
                "ojo": "Mientras carga los modelos, Triton todavía no abre el puerto: fallar en los primeros segundos es normal. Si corre con docker run -p, en vez del (7) sale (56) «Connection reset by peer».",
            },
            {
                "titulo": "¿Por qué no cargó el modelo?",
                "fn": "repository/index",
                "cmd": "docker logs triton 2>&1 | grep -iE 'error|failed'\ncurl -s -X POST localhost:8000/v2/repository/index | jq",
                "sin_correr": "le pregunta a un Triton de verdad",
                "params": [("docker logs", "el motivo sale en el log, un poco antes de que se cierre"),
                           ("repository/index", "cada modelo con su versión, su estado (READY o UNAVAILABLE) y el motivo; va con POST"),
                           ("--exit-on-error=false", "opción de tritonserver: arranca aunque un modelo falle, para poder preguntarle")],
                "ojo": "Por defecto, si un modelo falla al arrancar, Triton se cierra: con docker run --rm se va también el contenedor y su log. Quita --rm.",
            },
            {
                "titulo": "El engine no es de aquí",
                "fn": "not compatible",
                "texto": """
                    The engine plan file is not compatible with this version of
                    TensorRT, expecting library version … got …

                    The engine plan file is generated on an incompatible device,
                    expecting compute … got compute …
                """,
                "sin_correr": SIN_GPU,
                "params": [("not compatible … version", "subiste la imagen de Triton y no recompilaste: trae otro TensorRT"),
                           ("incompatible device", "se compiló en otro tipo de GPU: por ejemplo, en una L4 (8.9) y corre en una T4 (7.5)"),
                           ("expecting / got", "lo que pide esta máquina / lo que trae el archivo")],
                "ojo": "Se arregla recompilando en la GPU de destino, con la imagen de TensorRT del mismo año.mes. El ONNX sí se guarda: es la fuente.",
            },
            {
                "titulo": "¿En qué capa se separan?",
                "fn": "compare_intermediates",
                "py": """
                    import torch
                    from torch.onnx import verification
                    from modelo import cargar

                    ejemplo = (torch.randn(2, 3, 64, 64),)
                    programa = torch.onnx.export(cargar(), ejemplo, verbose=False)
                    for r in verification.verify_onnx_program(
                            programa, compare_intermediates=True):
                        print(f"{r.name:<10} {r.max_abs_diff:.0e}")
                """,
                "params": [("compare_intermediates", "compara también lo que sale de cada capa, no solo el final"),
                           ("max_abs_diff", "la mayor diferencia entre PyTorch y el ONNX en esa capa")],
                "ojo": "Aquí todas son redondeo. Si una salta de golpe, ahí está el problema. Para un engine, polygraphy (de NVIDIA) lo hace desde el ONNX: polygraphy run m.onnx --trt --onnxrt --trt-outputs '*' --onnx-outputs '*'.",
            },
        ],
    },
    {
        "id": "trampas",
        "titulo": "Trampas que no truenan",
        "corto": "Trampas",
        "que": "Corren sin error y dan un resultado malo. Arriba, así no; abajo, así sí.",
        "color": "#C2441D",
        "tarjetas": [
            {
                "titulo": "Usar el modelo sin eval()",
                "fn": "eval",
                "py": """
                    import numpy as np, torch
                    from modelo import Clasificador

                    x = torch.from_numpy(np.load("lote.npz")["x"])
                    modelo = Clasificador()
                    modelo.load_state_dict(torch.load("clasificador.pt"))
                    with torch.no_grad():
                        for _ in range(2):
                            print(modelo(x)[0])
                """,
                "bien": """
                    import numpy as np, torch
                    from modelo import Clasificador

                    x = torch.from_numpy(np.load("lote.npz")["x"])
                    modelo = Clasificador().eval()
                    modelo.load_state_dict(torch.load("clasificador.pt"))
                    with torch.no_grad():
                        for _ in range(2):
                            print(modelo(x)[0])
                """,
                "ojo": "Un modelo recién creado está en modo entrenamiento: la misma foto da otra cosa cada vez, y cada pasada mueve los promedios de BatchNorm. Si lo exportas o lo guardas después, ya no es el que evaluaste.",
            },
            {
                "titulo": "Exportar con el batch fijo en 1",
                "fn": "dynamic_shapes",
                "py": """
                    import onnxruntime as ort, torch
                    from modelo import cargar

                    ejemplo = torch.randn(1, 3, 64, 64)
                    torch.onnx.export(cargar(), (ejemplo,), "m.onnx",
                        external_data=False, verbose=False)
                    ort.InferenceSession("m.onnx").get_inputs()[0].shape
                """,
                "bien": """
                    import onnxruntime as ort, torch
                    from modelo import cargar

                    ejemplo = torch.randn(2, 3, 64, 64)
                    torch.onnx.export(cargar(), (ejemplo,), "m.onnx",
                        dynamic_shapes={"x": {0: "batch"}},
                        external_data=False, verbose=False)
                    ort.InferenceSession("m.onnx").get_inputs()[0].shape
                """,
                "ojo": "El export sale bien y tus pruebas de una foto también. El día que quieras juntar peticiones, no se puede: hay que volver a exportar.",
            },
            {
                "titulo": "Creer que salió el opset que pediste",
                "fn": "opset_version",
                "py": """
                    import onnx, torch
                    from modelo import cargar

                    ejemplo = torch.randn(2, 3, 64, 64)
                    torch.onnx.export(cargar(), (ejemplo,), "m.onnx",
                        opset_version=17, external_data=False, verbose=False)
                    opset = onnx.load("m.onnx").opset_import[0].version
                    print("opset", opset)
                """,
                "archivo": "exportar.py",
                "correr": "python exportar.py 2> avisos.txt",
                "bien": """
                    import onnx, torch
                    from modelo import cargar

                    ejemplo = torch.randn(2, 3, 64, 64)
                    torch.onnx.export(cargar(), (ejemplo,), "m.onnx",
                        opset_version=18, external_data=False, verbose=False)
                    opset = onnx.load("m.onnx").opset_import[0].version
                    assert opset == 18, f"salió el {opset}"
                    print("opset", opset)
                """,
                "bien_correr": "python exportar.py 2> avisos.txt",
                "ojo": "El exportador nuevo escribe del 18 en adelante. Si pides 17 intenta bajarlo; cuando no puede, deja el 18, lo avisa entre muchas líneas y sigue. Lee siempre el archivo que salió.",
            },
            {
                "titulo": "Preparar la foto «casi igual»",
                "fn": "preparar",
                "py": """
                    import numpy as np
                    from PIL import Image
                    from motores import acierto

                    def preparar(ruta):
                        foto = Image.open(ruta).resize((64, 64))
                        x = np.asarray(foto, np.float32) / 255
                        return x.transpose(2, 0, 1)      # faltó normalizar
                    print(f"acierta {acierto(preparar):.0%}")
                """,
                "bien": """
                    from motores import acierto
                    from preproceso import preparar      # el del entrenamiento

                    print(f"acierta {acierto(preparar):.0%}")
                """,
                "ojo": "Con los canales al revés (OpenCV da BGR) pasa lo mismo: todo contesta 200, con categorías equivocadas. La paridad del modelo no lo ve, porque usa el mismo tensor en los dos lados: prueba también con fotos que entren por el gateway.",
            },
            {
                "titulo": "Comparar solo la categoría",
                "fn": "argmax",
                "antes": "python - 2>/dev/null <<'FIN'\nimport torch\nfrom modelo import cargar\nm = torch.nn.Sequential(cargar(), torch.nn.Softmax(1)).eval()\ntorch.onnx.export(m, (torch.randn(2, 3, 64, 64),), 'otro.onnx', input_names=['imagen'], dynamic_shapes=({0: 'batch'},), external_data=False, verbose=False)\nFIN",
                "py": """
                    import numpy as np
                    from motores import con_onnx

                    x = np.load("lote.npz")["x"]
                    a, b = con_onnx(x), con_onnx(x, "otro.onnx")
                    print("misma:", (a.argmax(1) == b.argmax(1)).mean())
                """,
                "bien": """
                    import numpy as np
                    from motores import con_onnx

                    x = np.load("lote.npz")["x"]
                    a, b = con_onnx(x), con_onnx(x, "otro.onnx")
                    print("misma:", (a.argmax(1) == b.argmax(1)).mean())
                    print("diferencia máxima:", abs(a - b).max().round(2))
                """,
                "ojo": "otro.onnx ya trae el softmax adentro: la categoría nunca cambia, pero el gateway le aplica otro softmax y las probabilidades salen aplastadas. Mira siempre las dos cosas.",
            },
            {
                "titulo": "Medir sin calentar",
                "fn": "calentar",
                "py": """
                    import time, numpy as np, onnxruntime as ort

                    x = np.load("lote.npz")["x"][:1]
                    t = time.perf_counter()
                    sesion = ort.InferenceSession("clasificador.onnx")
                    sesion.run(None, {"imagen": x})
                    print(f"{(time.perf_counter() - t) * 1000:.1f} ms")
                """,
                "bien": """
                    import time, numpy as np, onnxruntime as ort

                    x = np.load("lote.npz")["x"][:1]
                    sesion = ort.InferenceSession("clasificador.onnx")
                    ms = []
                    for _ in range(550):
                        t = time.perf_counter()
                        sesion.run(None, {"imagen": x})
                        ms.append((time.perf_counter() - t) * 1000)
                    print(f"{np.median(ms[50:]):.1f} ms")    # 50 para calentar
                """,
                "ojo": "La primera vez carga el modelo y reserva memoria; en GPU la diferencia es mayor. Mide aparte el arranque: también importa, pero es otro número.",
            },
            {
                "titulo": "Poner max_batch_size y creer que ya junta",
                "fn": "dynamic_batching",
                "proto": """
                    name: "clasificador"
                    backend: "pytorch"
                    max_batch_size: 32
                """,
                "archivo": CONFIG,
                "correr": REVISAR,
                "bien": """
                    name: "clasificador"
                    backend: "pytorch"
                    max_batch_size: 32
                    dynamic_batching { }
                """,
                "bien_correr": REVISAR,
                "ojo": "max_batch_size solo es el tope: así, en el backend de PyTorch cada petición corre sola. Con ONNX y TensorRT, Triton agrega el bloque por su cuenta, salvo con --disable-auto-complete-config. Escríbelo siempre y compruébalo con nv_inference_exec_count.",
            },
            {
                "titulo": "timeout no es lo que espera el cliente",
                "fn": "timeout",
                "antes": servidor("--tarda 1"),
                "despues": APAGAR,
                "py": """
                    import time, numpy as np, tritonclient.http as triton

                    x = np.load("lote.npz")["x"][:1]
                    cliente = triton.InferenceServerClient("localhost:18100")
                    entrada = triton.InferInput("imagen", x.shape, "FP32")
                    entrada.set_data_from_numpy(x)
                    t = time.perf_counter()
                    cliente.infer("clasificador", [entrada], timeout=200)
                    print(f"esperó {time.perf_counter() - t:.1f} s")
                """,
                "bien": """
                    import numpy as np, tritonclient.http as triton

                    x = np.load("lote.npz")["x"][:1]
                    cliente = triton.InferenceServerClient(
                        "localhost:18100", network_timeout=0.2)
                    entrada = triton.InferInput("imagen", x.shape, "FP32")
                    entrada.set_data_from_numpy(x)
                    cliente.infer("clasificador", [entrada])
                """,
                "ojo": "timeout va en microsegundos y es para la cola de Triton, que por defecto lo ignora (para que cuente, default_queue_policy lleva allow_timeout_override: true y un default_timeout_microseconds mayor). El cliente sigue esperando. El límite del cliente es network_timeout por HTTP y client_timeout por gRPC, en segundos. Probado contra un servidor de prueba que tarda 1 s, no Triton.",
            },
        ],
    },
]


def crear_mundo(raiz: Path) -> None:
    shutil.copytree(MUNDO, raiz, ignore=shutil.ignore_patterns("__pycache__"))
    r = subprocess.run([sys.executable, "entrenar.py"], cwd=raiz, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout + r.stderr)
    (raiz / "entrenar.py").unlink()
    shutil.rmtree(raiz / "__pycache__", ignore_errors=True)


def versiones() -> list[str]:
    import importlib.metadata as m
    import platform
    v = m.version
    return [f"Corrió en CPU, en una Mac con Apple Silicon: Python {platform.python_version()}, PyTorch {v('torch')}, ONNX {v('onnx')}, "
            f"onnxscript {v('onnxscript')}, ONNX Runtime {v('onnxruntime')}, NumPy {v('numpy')}, tritonclient {v('tritonclient')} "
            "y nvidia-modelopt 0.49.0.",
            "Los config.pbtxt se leyeron con el esquema oficial que viene en tritonclient. Los clientes y las métricas, contra un servidor de prueba, no Triton.",
            "Sin correr, revisado en la documentación de NVIDIA: Triton 26.12 (2.76.0), TensorRT 11.5 y 10.3, perf_analyzer 2.61."]


def normalizar(texto: str) -> str:
    """Quita los avisos del exportador sobre torchvision, que esta hoja no usa."""
    return "\n".join(x for x in texto.split("\n") if "torchvision is not installed" not in x)


def codigo(nombre: str, desde: str, hasta: str | None = None) -> str:
    texto = (MUNDO / nombre).read_text(encoding="utf-8")
    texto = texto[texto.index(desde):]
    return texto[:texto.index(hasta)].rstrip() if hasta else texto


DATOS = [
    ("la carpeta", """\
modelo.py          el clasificador
preproceso.py      preparar(ruta)
clasificador.pt    los pesos
clasificador.onnx  el modelo ya exportado
etiquetas.json     las 4 categorías
fotos/             P-1001.jpg … P-1040.jpg
fotos.csv          la categoría de cada una
lote.npz           las 40 ya preparadas:
                   x (40, 3, 64, 64)
                   y (40,)"""),
    ("modelo.py", codigo("modelo.py", "def bloque")),
    ("los ayudantes de esta hoja", """\
motores.py
  con_torch(x), con_onnx(x, archivo)
  acierto(preparar): con las 40 fotos
revisar.py
  lee un config.pbtxt con el esquema
  oficial y lo compara con el ONNX
servidor_prueba.py
  imita las rutas de Triton, en CPU
  HTTP 18100 · gRPC 18101
  métricas 18102"""),
]

HOJA = Hoja(
    id="triton",
    titulo="De PyTorch a Triton",
    h1="De PyTorch a Triton",
    kicker="Serving de modelos · hoja rápida",
    descripcion="Hoja rápida para servir un modelo de PyTorch: exportar a ONNX, paridad, TensorRT, config.pbtxt, dynamic batching, clientes y perf_analyzer.",
    lead="%%N%% tarjetas en %%S%% pestañas, en el orden en que se hace. Cada salida es real: el código corrió en CPU sobre los archivos de "
         "abajo. <b>Triton</b> es el servidor de modelos de NVIDIA; lo que pide su GPU va sin salida y dice «Sin correr aquí». Lo resaltado en "
         "amarillo es lo que enseña la tarjeta, «Ojo» es lo que falla sin avisar y ← → cambian de pestaña.",
    datos_titulo="<b>Los archivos de partida</b> Alba clasifica fotos en 4 categorías: cada tarjeta corre en una copia nueva de esta carpeta. "
                 "Se cierra solo al cambiar de pestaña.",
    datos=DATOS,
    secciones=SECCIONES,
    fuentes=AQUI,
    crear_mundo=crear_mundo,
    versiones=versiones,
    entorno={"PATH": f"{Path(sys.executable).parent}:{PATH_LIMPIO}"},
    normalizar=normalizar,
)

if __name__ == "__main__":
    HOJA.main()
