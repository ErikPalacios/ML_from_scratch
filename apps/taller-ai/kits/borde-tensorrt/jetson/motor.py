#!/usr/bin/env python3
"""Un engine de TensorRT 8.2 listo para inferir desde Python 3.6, sin pycuda: la memoria de la GPU se pide con ctypes a la
libcudart de CUDA 10.2. Lo usan inferir.py, evaluar.py y capacidades.py, en la Jetson. No se toca.

    from motor import Motor
    m = Motor("/home/dojo/dojo/motores/resnet50-fp16.engine")
    logits = m(x)          # x: numpy float32 [1, 3, 224, 224] → numpy float32 [1, 13]
    m.cerrar()

    python3 motor.py ~/dojo/motores/resnet50-fp16.engine       # solo describe el engine (sus bindings)

La API de Python de TensorRT 8.2 (python/src/infer/pyCore.cpp de la etiqueta 8.2.1): Runtime.deserialize_cuda_engine,
ICudaEngine.num_bindings, get_binding_name, binding_is_input, get_binding_shape, get_binding_dtype y
create_execution_context; IExecutionContext.set_binding_shape (el eje del batch es dinámico: -1) y execute_v2(bindings),
que corre y espera. Las funciones de CUDA (cudaMalloc, cudaMemcpy, cudaFree, cudaDeviceGetAttribute) son las del runtime de
CUDA 10.2: cudaMemcpyHostToDevice = 1, cudaMemcpyDeviceToHost = 2; cudaDevAttrComputeCapabilityMajor = 75 y Minor = 76.

Escrito para Python 3.6: sin dataclasses, sin «from __future__ import annotations», sin :=.
"""
import ctypes
import hashlib
import io
import json
import os
import sys

import numpy as np

H2D, D2H = 1, 2
CC_MAYOR, CC_MENOR = 75, 76
LIBS_CUDART = ["libcudart.so", "libcudart.so.10.2", "/usr/local/cuda/lib64/libcudart.so", "/usr/local/cuda-10.2/lib64/libcudart.so"]


def salida_utf8():
    """Python 3.6 escribe en la codificación del locale. Por SSH (o en un contenedor) el locale puede ser C, y entonces
    stdout es ASCII y la primera «á» o «✗» truena con UnicodeEncodeError. Python 3.7 lo arregla solo (PEP 538); 3.6 no."""
    for nombre in ("stdout", "stderr"):
        flujo = getattr(sys, nombre)
        if (flujo.encoding or "").lower().replace("-", "") != "utf8":
            setattr(sys, nombre, io.TextIOWrapper(flujo.buffer, encoding="utf-8", line_buffering=True))


def leer_json(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def leer_caso(ruta=None):
    """caso.env (el de esta carpeta): CLAVE=valor, con # de comentario."""
    ruta = ruta or os.path.join(os.path.dirname(os.path.abspath(__file__)), "caso.env")
    out = {}
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            linea = linea.split("#", 1)[0].strip()
            if "=" in linea:
                k, v = linea.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def sha256_de(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


class Cuda(object):
    """Lo mínimo del runtime de CUDA, por ctypes. Cada llamada revisa su código de error (0 = cudaSuccess)."""

    def __init__(self):
        self.lib, errores = None, []
        for nombre in LIBS_CUDART:
            try:
                self.lib = ctypes.CDLL(nombre)
                self.nombre = nombre
                break
            except OSError as e:
                errores.append(str(e))
        if self.lib is None:
            raise RuntimeError("no encuentro libcudart (CUDA 10.2): ¿es una Jetson con JetPack 4.6? Probé " + ", ".join(LIBS_CUDART))
        self.lib.cudaMalloc.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_size_t]
        self.lib.cudaMemcpy.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
        self.lib.cudaFree.argtypes = [ctypes.c_void_p]
        self.lib.cudaDeviceGetAttribute.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_int, ctypes.c_int]
        self.lib.cudaGetErrorString.restype = ctypes.c_char_p

    def _ok(self, codigo, que):
        if codigo != 0:
            raise RuntimeError("{}: error de CUDA {} ({})".format(que, codigo, self.lib.cudaGetErrorString(codigo).decode()))

    def malloc(self, nbytes):
        p = ctypes.c_void_p()
        self._ok(self.lib.cudaMalloc(ctypes.byref(p), nbytes), "cudaMalloc({} bytes)".format(nbytes))
        return p.value

    def a_gpu(self, destino, arreglo):
        self._ok(self.lib.cudaMemcpy(destino, arreglo.ctypes.data, arreglo.nbytes, H2D), "cudaMemcpy a la GPU")

    def de_gpu(self, arreglo, origen):
        self._ok(self.lib.cudaMemcpy(arreglo.ctypes.data, origen, arreglo.nbytes, D2H), "cudaMemcpy de la GPU")

    def free(self, p):
        self._ok(self.lib.cudaFree(p), "cudaFree")

    def atributo(self, attr, dispositivo=0):
        v = ctypes.c_int()
        self._ok(self.lib.cudaDeviceGetAttribute(ctypes.byref(v), attr, dispositivo), "cudaDeviceGetAttribute({})".format(attr))
        return v.value

    def compute_capability(self, dispositivo=0):
        return "{}.{}".format(self.atributo(CC_MAYOR, dispositivo), self.atributo(CC_MENOR, dispositivo))


def importar_tensorrt():
    try:
        import tensorrt as trt
    except ImportError as e:
        raise RuntimeError("no hay TensorRT para este Python ({}): en la Jetson viene con JetPack (python3-libnvinfer). "
                           "En tu Mac o en un contenedor no existe: estos scripts solo corren en la Jetson.".format(e))
    return trt


def tipo_numpy(trt, dtype):
    tabla = {trt.DataType.FLOAT: np.float32, trt.DataType.HALF: np.float16, trt.DataType.INT8: np.int8}
    for nombre, np_t in (("INT32", np.int32), ("BOOL", np.bool_)):
        if hasattr(trt.DataType, nombre):
            tabla[getattr(trt.DataType, nombre)] = np_t
    return tabla[dtype]


class Motor(object):
    """Un engine serializado (.engine) cargado, con su memoria en la GPU, para batch 1."""

    def __init__(self, ruta, lado=224, cuda=None):
        trt = importar_tensorrt()
        self.ruta = ruta
        self.cuda = cuda or Cuda()
        self.logger = trt.Logger(trt.Logger.WARNING)
        self.runtime = trt.Runtime(self.logger)
        with open(ruta, "rb") as f:
            self.engine = self.runtime.deserialize_cuda_engine(f.read())
        if self.engine is None:
            raise RuntimeError("TensorRT no pudo cargar {}: un engine solo sirve en la versión de TensorRT y el tipo de GPU donde "
                               "se construyó. ¿Se construyó en otra máquina o con otro JetPack? Constrúyelo aquí con construir.sh".format(ruta))
        self.contexto = self.engine.create_execution_context()
        self.bindings, self.punteros = [], []
        for i in range(self.engine.num_bindings):
            forma = tuple(self.engine.get_binding_shape(i))
            es_entrada = self.engine.binding_is_input(i)
            if es_entrada and -1 in forma:                       # el batch dinámico del ONNX: aquí, una foto a la vez
                self.contexto.set_binding_shape(i, (1,) + tuple(d if d != -1 else lado for d in forma[1:]))
            forma = tuple(self.contexto.get_binding_shape(i))
            dtype = tipo_numpy(trt, self.engine.get_binding_dtype(i))
            host = np.zeros(forma, dtype=dtype)
            self.bindings.append({"i": i, "nombre": self.engine.get_binding_name(i), "entrada": es_entrada, "forma": forma,
                                  "dtype": np.dtype(dtype).name, "host": host})
            self.punteros.append(self.cuda.malloc(host.nbytes))
        self.entrada = next(b for b in self.bindings if b["entrada"])
        self.salida = next(b for b in self.bindings if not b["entrada"])

    def __call__(self, x):
        x = np.ascontiguousarray(x, dtype=self.entrada["host"].dtype).reshape(self.entrada["forma"])
        self.cuda.a_gpu(self.punteros[self.entrada["i"]], x)
        if not self.contexto.execute_v2(self.punteros):
            raise RuntimeError("execute_v2 regresó False")
        self.cuda.de_gpu(self.salida["host"], self.punteros[self.salida["i"]])
        return self.salida["host"].copy()

    def describir(self):
        return ["{} {} {} {}".format("entrada" if b["entrada"] else "salida", b["nombre"], "x".join(str(d) for d in b["forma"]), b["dtype"])
                for b in self.bindings]

    def cerrar(self):
        for p in self.punteros:
            self.cuda.free(p)
        self.punteros = []


def main():
    salida_utf8()
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        print("uso: python3 motor.py <archivo .engine>   (describe sus bindings; solo en la Jetson)")
        sys.exit(0 if len(sys.argv) == 2 else 2)
    try:
        m = Motor(sys.argv[1])
    except RuntimeError as e:
        print("✗ {}".format(e))
        sys.exit(1)
    print("engine {} ({} bytes, sha256 {})".format(sys.argv[1], os.path.getsize(sys.argv[1]), sha256_de(sys.argv[1])[:16]))
    for linea in m.describir():
        print(linea)
    m.cerrar()


if __name__ == "__main__":
    main()
