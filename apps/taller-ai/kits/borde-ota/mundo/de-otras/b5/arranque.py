#!/usr/bin/env python3
"""El arranque de la banda dentro del contenedor (el ENTRYPOINT de la imagen). Corre en la Jetson, en Python 3.6, con lo que
trae la imagen (la biblioteca estándar, numpy, Pillow y el código de la estación 3) y lo que monta el host con
--runtime nvidia (CUDA, TensorRT y las bibliotecas de Tegra). No se toca.

    docker run --runtime nvidia … dojo/banda:<huella>                   # revisa la GPU, el engine y corre la pipeline
    docker run --runtime nvidia … dojo/banda:<huella> --solo-engine     # revisa la GPU y el engine (lo construye si falta) y sale
    docker run --runtime nvidia … dojo/banda:<huella> --revisar         # solo la GPU
    docker run --rm dojo/banda:<huella> --info                          # qué trae la imagen (corre en cualquier lado)

En orden:
  1. ### gpu       ¿hay GPU? (a) los dispositivos /dev/nvhost-* y /dev/nvmap, (b) libcudart.so.10.2 por ctypes y
                   cudaGetDeviceCount > 0, (c) import tensorrt y su versión contra la del contrato. Si falta (a) o (b): ### alto,
                   código 3 (corriste sin --runtime nvidia, o no es una Jetson: en la Mac es lo esperado). Si falta (c) o la
                   versión no es la del contrato: ### alto, código 4.
  2. ### contrato  el ONNX de la imagen contra su sha256 del contrato (contrato.json, lo escribió mac/contexto.sh). Si no: código 5.
  3. ### engine    la llave del engine = sha256 de (ONNX, versión de TensorRT, compute capability, modelo de la tarjeta,
                   precisión, workspace, forma de entrada). Si en /motores (el volumen) ya está resnet50-<p>-<llave12>.engine
                   con su .json y su sha256 cuadra: se reusa. Si no, se construye con la API de Python de TensorRT 8.2 a un
                   archivo temporal en /motores y se renombra al final (os.rename: un corte a la mitad nunca deja un engine
                   roto con el nombre bueno). Antes, la guarda de memoria de la estación 2 (MemAvailable y el límite del
                   contenedor ≥ WORKSPACE_MIB + RESERVA_CONSTRUIR_MIB): si no alcanza, código 6. Si TensorRT falla: código 7.
  4. ### cargar    el engine se carga con motor.py de la estación 2 (deserializar + una inferencia de ceros): s_cargar.
  5. ### arranque  el resumen: gpu_ok, engine construido|reusado, s_construir, s_cargar, llave, s_arranque.
  6. ### pipeline  y se reemplaza (os.execv) por camara.py de la estación 3 con el engine del volumen, --lector tubo (la imagen
                   no trae el OpenCV de JetPack) y la captura a /capturas.

Por qué el engine no va en la imagen: «TensorRT engines are compatible only with the version of TensorRT used to build them» y
«only compatible with the type of device where they were built» (documentación de TensorRT). La imagen se construye en una
Mac sin GPU de NVIDIA y la versión de TensorRT la pone el host al arrancar (--runtime nvidia): el engine solo puede nacer aquí.

Escrito para Python 3.6 (JetPack 4.6): sin dataclasses, sin «from __future__ import annotations», sin :=, sin capture_output.
"""
import argparse
import ctypes
import datetime
import hashlib
import io
import json
import os
import socket
import sys
import time

INICIO = time.time()
AQUI = os.path.dirname(os.path.abspath(__file__))
CAMARA = os.path.join(AQUI, "camara")                                  # camara.py, gst.py, captura.py, motor.py, preprocess.py
MODELO = os.environ.get("DOJO_MODELO", os.path.join(AQUI, "modelo"))  # model.onnx, labels.json, preprocesado.json, export.json
MOTORES = os.environ.get("DOJO_MOTORES", "/motores")                   # el volumen: aquí vive el engine de ESTA Jetson
CAPTURAS = os.environ.get("DOJO_CAPTURAS", "/capturas")                # lo que deja camara.py (un bind mount del host)
LISTA = "/tmp/banda.lista"                                             # el HEALTHCHECK la busca: el engine ya cargó
VERSION = "arranque.py v1"
DISPOSITIVOS = ("/dev/nvhost-ctrl-gpu", "/dev/nvhost-gpu", "/dev/nvhost-as-gpu", "/dev/nvmap")
LIBS_CUDART = ("libcudart.so.10.2", "/usr/local/cuda-10.2/targets/aarch64-linux/lib/libcudart.so.10.2",
               "/usr/local/cuda/lib64/libcudart.so.10.2")
CC_MAYOR, CC_MENOR = 75, 76                    # cudaDevAttrComputeCapabilityMajor / Minor (CUDA 10.2)
ALTO_GPU, ALTO_TENSORRT, ALTO_CONTRATO, ALTO_MEMORIA, ALTO_ENGINE = 3, 4, 5, 6, 7
CGROUP_LIMITE = ("/sys/fs/cgroup/memory/memory.limit_in_bytes", "/sys/fs/cgroup/memory.max")   # cgroup v1 (kernel 4.9) y v2


def salida_utf8():
    """Python 3.6 escribe en la codificación del locale; en un contenedor puede ser ASCII y la primera «á» truena."""
    for nombre in ("stdout", "stderr"):
        flujo = getattr(sys, nombre)
        if (flujo.encoding or "").lower().replace("-", "") != "utf8":
            setattr(sys, nombre, io.TextIOWrapper(flujo.buffer, encoding="utf-8", line_buffering=True))


def leer_caso():
    """caso.env de la estación 5: junto a este archivo (en la imagen, /opt/dojo/caso.env) o una carpeta arriba (en el kit)."""
    for ruta in (os.path.join(AQUI, "caso.env"), os.path.join(os.path.dirname(AQUI), "caso.env")):
        if os.path.exists(ruta):
            out = {}
            with open(ruta, encoding="utf-8") as f:
                for linea in f:
                    linea = linea.split("#", 1)[0].strip()
                    if "=" in linea:
                        k, v = linea.split("=", 1)
                        out[k.strip()] = v.strip()
            return out
    return {}


def leer_json(ruta, defecto=None):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def leer_texto(ruta, defecto=""):
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            return f.read().replace("\x00", "").strip()
    except OSError:
        return defecto


def sha256_de(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def seccion(nombre, lineas=()):
    print("### " + nombre)
    for l in lineas:
        print(l)
    sys.stdout.flush()


def alto(codigo, motivo, significa, arreglos):
    seccion("alto", ["codigo {}".format(codigo), "motivo {}".format(motivo), "significa {}".format(significa), "arreglos:"]
            + ["  - " + a for a in arreglos] + ["s_arranque {:.2f}".format(time.time() - INICIO)])
    sys.exit(codigo)


def meminfo():
    out = {}
    try:
        with open("/proc/meminfo") as f:
            for l in f:
                k, v = l.split(":", 1)
                out[k] = int(v.split()[0]) // 1024          # kB (KiB) → MiB
    except (OSError, ValueError):
        pass
    return out


def limite_cgroup_mb():
    """El límite de memoria del contenedor (docker run --memory), o None si no tiene (un número enorme o «max»)."""
    for ruta in CGROUP_LIMITE:
        t = leer_texto(ruta)
        if t and t != "max":
            try:
                n = int(t)
            except ValueError:
                continue
            return None if n >= (1 << 60) else n // (1 << 20)
    return None


# ---------------------------------------------------------------- 1. la GPU
def revisar_gpu(caso):
    hay = [d for d in DISPOSITIVOS if os.path.exists(d)]
    lineas = ["dev {} {}".format(d, "si" if d in hay else "no") for d in DISPOSITIVOS]
    cudart, errores, n, rc, cc = None, [], 0, None, ""
    for nombre in LIBS_CUDART:
        try:
            cudart = ctypes.CDLL(nombre)
            break
        except OSError as e:
            errores.append(str(e))
    if cudart is None:
        lineas.append("cudart no ({})".format(errores[0]))
    else:
        lineas.append("cudart {}".format(nombre))
        cudart.cudaGetErrorString.restype = ctypes.c_char_p
        cuenta = ctypes.c_int(0)
        rc = cudart.cudaGetDeviceCount(ctypes.byref(cuenta))
        n = cuenta.value if rc == 0 else 0
        lineas.append("cuda_dispositivos {} (cudaGetDeviceCount: {} {})".format(n, rc, cudart.cudaGetErrorString(rc).decode()))
        if n:
            v = ctypes.c_int(0)
            partes = []
            for attr in (CC_MAYOR, CC_MENOR):
                cudart.cudaDeviceGetAttribute(ctypes.byref(v), attr, 0)
                partes.append(str(v.value))
            cc = ".".join(partes)
            lineas.append("compute_capability {}".format(cc))
    try:
        import tensorrt as trt
        trt_version = trt.__version__
        lineas.append("tensorrt {} ({})".format(trt_version, os.path.dirname(trt.__file__)))
    except ImportError as e:
        trt, trt_version = None, None
        lineas.append("tensorrt no ({})".format(e))
    l4t = leer_texto("/etc/nv_tegra_release").splitlines()
    # Docker esconde /sys/firmware (y con él /proc/device-tree) dentro del contenedor: correr.sh pasa el modelo de la tarjeta en
    # DOJO_TARJETA (lo lee en la Jetson, fuera) y monta /etc/nv_tegra_release de solo lectura.
    modelo = leer_texto("/proc/device-tree/model") or os.environ.get("DOJO_TARJETA", "")
    lineas += ["l4t {}".format(l4t[0] if l4t else "no hay /etc/nv_tegra_release"), "tarjeta {}".format(modelo or "desconocida"),
               "NVIDIA_VISIBLE_DEVICES {}".format(os.environ.get("NVIDIA_VISIBLE_DEVICES", "(no está)"))]
    esperada = caso.get("TRT_VERSION_ESPERADA", "8.2")
    gpu_ok = len(hay) == len(DISPOSITIVOS) and n > 0
    trt_ok = bool(trt_version) and (trt_version + ".").startswith(esperada + ".")
    lineas += ["gpu_ok {}".format("si" if gpu_ok else "no"), "tensorrt_ok {}".format("si" if trt_ok else "no")]
    seccion("gpu", lineas)
    if not gpu_ok:
        faltan = []
        if len(hay) < len(DISPOSITIVOS):
            faltan.append("los dispositivos de la GPU ({})".format(", ".join(d for d in DISPOSITIVOS if d not in hay)))
        if n == 0:
            faltan.append("libcudart con una GPU ({})".format("no se pudo cargar" if cudart is None else "cudaGetDeviceCount = 0"))
        if not trt_version:
            faltan.append("TensorRT")
        alto(ALTO_GPU, "no hay GPU de NVIDIA en este contenedor: faltan " + "; ".join(faltan),
             "corriste sin --runtime nvidia, o no estás en una Jetson. La imagen NO trae CUDA ni TensorRT: el runtime de NVIDIA "
             "los monta desde la Jetson al arrancar (los .csv de /etc/nvidia-container-runtime/host-files-for-container.d/). "
             "Y solo monta si el contenedor pide GPU con NVIDIA_VISIBLE_DEVICES (l4t-base trae =all; vacía, «void» o ausente = "
             "no monta nada aunque uses --runtime nvidia). En una Mac este alto es lo esperado: no hay GPU de NVIDIA que montar",
             ["en la Jetson: docker run --runtime nvidia … (o bash ~/dojo/contenedor/correr.sh, que ya lo pone)",
              "¿NVIDIA_VISIBLE_DEVICES? docker image inspect <imagen> --format '{{.Config.Env}}'   (debe decir =all; el Dockerfile no la pisa)",
              "¿el runtime existe? docker info | grep -i runtimes   (debe decir nvidia)",
              "¿están los .csv? ls /etc/nvidia-container-runtime/host-files-for-container.d/   (l4t.csv, cuda.csv, cudnn.csv, tensorrt.csv, visionworks.csv)"])
    if not trt_ok:
        alto(ALTO_TENSORRT, "TensorRT {} y el contrato pide {}".format(trt_version or "no está", esperada),
             "hay GPU, pero el host no montó el TensorRT de JetPack 4.6.1 (sin tensorrt.csv, sin python3-libnvinfer) o trae otra "
             "versión (otro JetPack): un engine solo sirve con la versión de TensorRT con que se construyó",
             ["cat /etc/nv_tegra_release   (R32 REVISION 7.1 = JetPack 4.6.1, TensorRT 8.2.1)",
              "dpkg -l | grep -E 'nvinfer|tensorrt'   (en la Jetson, fuera del contenedor)",
              "ls /etc/nvidia-container-runtime/host-files-for-container.d/tensorrt.csv"])
    return {"trt": trt, "version": trt_version, "cc": cc, "tarjeta": modelo or "desconocida"}


# ---------------------------------------------------------------- 2. el contrato del modelo
def revisar_contrato():
    contrato = leer_json(os.path.join(AQUI, "contrato.json"), {})
    onnx = os.path.join(MODELO, "model.onnx")
    if not os.path.exists(onnx) or not contrato:
        alto(ALTO_CONTRATO, "falta {} o contrato.json".format(onnx if not os.path.exists(onnx) else "contrato.json"),
             "la imagen se armó sin el contrato del modelo", ["en la Mac: bash mac/contexto.sh y bash mac/construir.sh otra vez"])
    sha = sha256_de(onnx)
    ok = sha == contrato.get("onnx_sha256")
    seccion("contrato", ["onnx {}".format(onnx), "onnx_bytes {}".format(os.path.getsize(onnx)), "onnx_sha256 {}".format(sha),
                         "contrato_onnx_sha256 {}".format(contrato.get("onnx_sha256")), "opset {}".format(contrato.get("opset")),
                         "labels_sha256 {}".format(sha256_de(os.path.join(MODELO, "labels.json"))),
                         "huella_imagen {}".format(contrato.get("huella", "?")), "contrato_ok {}".format("si" if ok else "no")])
    if not ok:
        alto(ALTO_CONTRATO, "el ONNX de la imagen no es el del contrato", "alguien cambió model.onnx sin rehacer contrato.json",
             ["bash mac/contexto.sh y bash mac/construir.sh otra vez"])
    return contrato, sha


# ---------------------------------------------------------------- 3. el engine: reusar o construir
def llave_engine(onnx_sha, gpu, caso):
    lado = int(caso.get("LADO", 224))
    partes = ["onnx={}".format(onnx_sha), "tensorrt={}".format(gpu["version"]), "cc={}".format(gpu["cc"]),
              "tarjeta={}".format(gpu["tarjeta"]), "precision={}".format(caso.get("PRECISION", "fp16")),
              "workspace_mib={}".format(caso.get("WORKSPACE_MIB", 1024)), "entrada=1x3x{}x{}".format(lado, lado)]
    return hashlib.sha256("|".join(partes).encode()).hexdigest(), partes


def escribir_atomico(ruta, datos):
    """A un temporal en la misma carpeta, fsync, y os.rename: el nombre bueno solo aparece cuando el archivo está completo."""
    tmp = "{}.tmp-{}".format(ruta, os.getpid())
    with open(tmp, "wb") as f:
        f.write(datos)
        f.flush()
        os.fsync(f.fileno())
    os.rename(tmp, ruta)
    try:
        fd = os.open(os.path.dirname(ruta), os.O_RDONLY)
        os.fsync(fd)                                     # y la carpeta: que el rename también llegue a la microSD
        os.close(fd)
    except OSError:
        pass


def construir(trt, onnx, salida, caso, nombre_entrada):
    """El engine con la API de Python de TensorRT 8.2: Builder, red con batch explícito, OnnxParser, BuilderConfig con
    max_workspace_size y FP16, un perfil de optimización fijo en 1x3xLADOxLADO, build_serialized_network."""
    logger = trt.Logger(trt.Logger.WARNING)
    builder = trt.Builder(logger)
    red = builder.create_network(1 << int(trt.NetworkDefinitionCreationFlag.EXPLICIT_BATCH))
    parser = trt.OnnxParser(red, logger)
    with open(onnx, "rb") as f:
        if not parser.parse(f.read()):
            errores = [str(parser.get_error(i)) for i in range(parser.num_errors)]
            raise RuntimeError("el parser de ONNX no pudo: " + " | ".join(errores))
    config = builder.create_builder_config()
    config.max_workspace_size = int(caso.get("WORKSPACE_MIB", 1024)) << 20
    precision = caso.get("PRECISION", "fp16")
    if precision == "fp16":
        if not builder.platform_has_fast_fp16:
            raise RuntimeError("esta GPU no dice tener FP16 rápido (platform_has_fast_fp16 = False)")
        config.set_flag(trt.BuilderFlag.FP16)
    lado = int(caso.get("LADO", 224))
    entrada = red.get_input(0)
    perfil = builder.create_optimization_profile()
    forma = (1, 3, lado, lado)
    perfil.set_shape(entrada.name or nombre_entrada, forma, forma, forma)
    config.add_optimization_profile(perfil)
    serializado = builder.build_serialized_network(red, config)
    if serializado is None:
        raise RuntimeError("build_serialized_network regresó None (mira los avisos de TensorRT arriba)")
    escribir_atomico(salida, bytes(serializado))


def engine(gpu, contrato, onnx_sha, caso):
    llave, partes = llave_engine(onnx_sha, gpu, caso)
    precision = caso.get("PRECISION", "fp16")
    ruta = os.path.join(MOTORES, "resnet50-{}-{}.engine".format(precision, llave[:12]))
    meta_ruta = ruta[:-len(".engine")] + ".json"
    meta = leer_json(meta_ruta, {})
    lineas = ["motores {}".format(MOTORES), "llave {}".format(llave)] + ["  " + p for p in partes] + ["ruta {}".format(ruta)]
    viejos = sorted(n for n in os.listdir(MOTORES) if n.endswith(".engine")) if os.path.isdir(MOTORES) else []
    lineas.append("en_el_volumen {}".format(" ".join(viejos) or "(vacío)"))
    tmps = [n for n in (os.listdir(MOTORES) if os.path.isdir(MOTORES) else []) if ".tmp-" in n]
    if tmps:
        lineas.append("temporales {} (un arranque anterior se cortó a la mitad: se borran)".format(" ".join(tmps)))
        for n in tmps:
            os.remove(os.path.join(MOTORES, n))
    if os.path.exists(ruta) and meta.get("llave") == llave and meta.get("engine_sha256") == sha256_de(ruta):
        seccion("engine", lineas + ["estado reusado", "s_construir_entonces {}".format(meta.get("s_construir")),
                                    "construido_el {}".format(meta.get("fecha"))])
        return ruta, "reusado", 0.0, llave
    if not os.path.isdir(MOTORES):
        alto(ALTO_ENGINE, "no existe {}".format(MOTORES), "el contenedor arrancó sin el volumen de los engines",
             ["docker run … -v dojo-motores:/motores … (correr.sh ya lo pone)"])
    lineas.append("estado construir ({})".format("no hay engine con esta llave" if not os.path.exists(ruta) else "el .json o el sha256 no cuadran"))
    mem = meminfo()
    necesita = int(caso.get("WORKSPACE_MIB", 1024)) + int(caso.get("RESERVA_CONSTRUIR_MIB", 1300))
    limite = limite_cgroup_mb()
    lineas += ["memavailable_mb {}".format(mem.get("MemAvailable", "?")), "limite_contenedor_mb {}".format(limite or "sin límite"),
               "necesita_mb {} (WORKSPACE_MIB + RESERVA_CONSTRUIR_MIB)".format(necesita)]
    seccion("engine", lineas)
    if mem.get("MemAvailable", necesita) < necesita or (limite is not None and limite < necesita):
        alto(ALTO_MEMORIA, "construir el engine pide {} MiB y hay {} (MemAvailable) con un límite de contenedor de {}".format(
            necesita, mem.get("MemAvailable"), limite or "ninguno"),
             "construir pide mucha más memoria que correr: con el límite de la banda (--memory) no cabe, o la Jetson está ocupada",
             ["construye una vez sin límite: bash ~/dojo/contenedor/correr.sh --solo-engine (y después corre con el límite)",
              "¿otro proceso usa la GPU? (la estación 3 corriendo fuera del contenedor, el escritorio): tegrastats"])
    print("· construyendo el engine ({}, workspace {} MiB): minutos en una Nano…".format(precision, caso.get("WORKSPACE_MIB")), flush=True)
    t0 = time.time()
    try:
        construir(gpu["trt"], os.path.join(MODELO, "model.onnx"), ruta, caso, caso.get("ENTRADA", "input"))
    except (RuntimeError, AttributeError, TypeError, OSError) as e:
        alto(ALTO_ENGINE, "TensorRT no pudo construir el engine: {}".format(e),
             "el ONNX no es el que espera TensorRT 8.2 (opset ≤ 13) o la API cambió",
             ["revisa el ONNX con la estación 2 (onnx_info.py) y el opset del contrato"])
    s = round(time.time() - t0, 2)
    meta = {"llave": llave, "partes": partes, "engine_sha256": sha256_de(ruta), "bytes": os.path.getsize(ruta), "s_construir": s,
            "fecha": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "host": socket.gethostname(),
            "precision": precision, "onnx_sha256": onnx_sha, "tensorrt": gpu["version"], "huella_imagen": contrato.get("huella")}
    escribir_atomico(meta_ruta, (json.dumps(meta, ensure_ascii=False, indent=2) + "\n").encode())
    seccion("construido", ["s_construir {}".format(s), "bytes {}".format(meta["bytes"]), "engine_sha256 {}".format(meta["engine_sha256"]),
                           "meta {}".format(meta_ruta)])
    return ruta, "construido", s, llave


def cargar(ruta, caso):
    sys.path.insert(0, CAMARA)
    import numpy as np
    import motor
    t0 = time.time()
    try:
        m = motor.Motor(ruta, int(caso.get("LADO", 224)))
        m(np.zeros((1, 3, int(caso.get("LADO", 224)), int(caso.get("LADO", 224))), dtype=np.float32))
    except (RuntimeError, OSError) as e:
        alto(ALTO_ENGINE, "no se pudo cargar {}: {}".format(ruta, e), "el engine del volumen no sirve en esta Jetson",
             ["bórralo y vuelve a arrancar: docker run --rm -v dojo-motores:/motores --entrypoint rm <imagen> /motores/<engine>"])
    s = round(time.time() - t0, 2)
    seccion("cargar", ["s_cargar {}".format(s)] + m.describir())
    m.cerrar()
    return s


# ---------------------------------------------------------------- info
def info(caso):
    contrato = leer_json(os.path.join(AQUI, "contrato.json"), {})
    archivos = []
    for raiz, _, nombres in os.walk(AQUI):
        for n in sorted(nombres):
            p = os.path.join(raiz, n)
            archivos.append("{} {}".format(os.path.relpath(p, AQUI), os.path.getsize(p)))
    seccion("info", ["huella {}".format(contrato.get("huella", "?")), "python {}".format(sys.version.split()[0]),
                     "contrato " + json.dumps(contrato, ensure_ascii=False, sort_keys=True),
                     "trt_esperada {} · precision {} · workspace_mib {}".format(caso.get("TRT_VERSION_ESPERADA"), caso.get("PRECISION"),
                                                                               caso.get("WORKSPACE_MIB"))] + sorted(archivos))


def main():
    salida_utf8()
    caso = leer_caso()
    env = os.environ.get
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--revisar", action="store_true", help="solo la GPU y sale")
    g.add_argument("--solo-engine", action="store_true", help="la GPU y el engine (lo construye si falta) y sale")
    g.add_argument("--info", action="store_true", help="qué trae la imagen (no pide GPU)")
    ap.add_argument("--fuente", choices=("camara", "video"), default=env("DOJO_FUENTE", "camara"))
    ap.add_argument("--pre", choices=("cpu", "vic"), default=env("DOJO_PRE", caso.get("PRE_BANDA", "vic")))
    ap.add_argument("--orden", default=env("DOJO_ORDEN", caso.get("ORDEN_BANDA", "Milk")))
    ap.add_argument("--segundos", type=float, default=float(env("DOJO_SEGUNDOS", caso.get("SEGUNDOS_BANDA", 60))))
    ap.add_argument("--video", default=env("DOJO_VIDEO", "/video/banda.mp4"))
    ap.add_argument("--cada-cuadro", action="store_true")
    ap.add_argument("--lector", choices=("opencv", "tubo"), default=env("DOJO_LECTOR", "tubo"))
    a = ap.parse_args()
    ahora = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    print("# arranque | {} | {} | host {}".format(VERSION, ahora, socket.gethostname()))
    print()
    if a.info:
        return info(caso)
    gpu = revisar_gpu(caso)
    if a.revisar:
        seccion("arranque", ["gpu_ok si", "s_arranque {:.2f}".format(time.time() - INICIO)])
        return
    contrato, onnx_sha = revisar_contrato()
    ruta, estado, s_construir, llave = engine(gpu, contrato, onnx_sha, caso)
    s_cargar = cargar(ruta, caso)
    seccion("arranque", ["gpu_ok si", "engine {}".format(estado), "s_construir {}".format(s_construir), "s_cargar {}".format(s_cargar),
                         "llave {}".format(llave[:12]), "engine_ruta {}".format(ruta), "engine_sha256 {}".format(sha256_de(ruta)),
                         "s_arranque {:.2f}".format(time.time() - INICIO)])
    if a.solo_engine:
        return
    with open(LISTA, "w") as f:
        f.write(ahora + "\n")
    salida = os.path.join(CAPTURAS, "correr-{}-{}-contenedor.txt".format(a.fuente, a.pre))
    cmd = [sys.executable, os.path.join(CAMARA, "camara.py"), "--fuente", a.fuente, "--pre", a.pre, "--lector", a.lector,
           "--engine", ruta, "--decision", ruta[:-len(".engine")] + ".json", "--labels", os.path.join(MODELO, "labels.json"),
           "--segundos", str(a.segundos), "--salida", salida]
    cmd += ["--video", a.video] if a.fuente == "video" else ["--orden", a.orden]
    if a.cada_cuadro:
        cmd.append("--cada-cuadro")
    seccion("pipeline", [" ".join(cmd)])
    os.execv(sys.executable, cmd)                        # el proceso se vuelve camara.py: las señales (docker stop) le llegan a él


if __name__ == "__main__":
    main()
