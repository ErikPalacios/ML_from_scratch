"""Una Jetson de mentira para probar los scripts de jetson/ en un contenedor (Python 3.6, sin TensorRT ni CUDA).

    python3 jetson_falsa.py <carpeta jetson/> <script.py> [argumentos]

Mete en sys.modules un «tensorrt» falso (la misma API de 8.2.1 que usa motor.py) y cambia motor.Cuda por una memoria en un
diccionario. El engine falso acepta archivos que empiezan con b"FALSO" y da logits de una cuenta fija sobre el tensor
(promedios por canal en una rejilla de 4 × 4 por una matriz con semilla): sirven para probar la forma de las capturas y que
todo corra en Python 3.6, no la exactitud. NADA de lo que sale de aquí es una medición: el kit no lo usa como muestra.
"""
import os
import runpy
import sys
import types

import numpy as np

trt = types.ModuleType("tensorrt")
trt.__version__ = "0.0.0-falso"


class _Sev(object):
    WARNING = 2


class Logger(object):
    WARNING = _Sev.WARNING

    def __init__(self, nivel=None):
        self.nivel = nivel


class DataType(object):
    FLOAT, HALF, INT8, INT32, BOOL = "FLOAT", "HALF", "INT8", "INT32", "BOOL"


W = np.random.RandomState(0).randn(13, 48).astype(np.float32)
MEM = {}


class Contexto(object):
    def __init__(self, engine):
        self.formas = {0: (-1, 3, 224, 224), 1: (-1, 13)}

    def set_binding_shape(self, i, forma):
        self.formas[i] = tuple(forma)
        self.formas[1] = (forma[0], 13)
        return True

    def get_binding_shape(self, i):
        return self.formas[i]

    def execute_v2(self, punteros):
        x = MEM[punteros[0]].view(np.float32).reshape(1, 3, 224, 224)
        f = x.reshape(3, 4, 56, 4, 56).mean(axis=(2, 4)).reshape(48)
        MEM[punteros[1]][:] = (W.dot(f)).astype(np.float32).view(np.uint8)
        return True


class Engine(object):
    num_bindings = 2

    def get_binding_name(self, i):
        return ["input", "logits"][i]

    def binding_is_input(self, i):
        return i == 0

    def get_binding_shape(self, i):
        return [(-1, 3, 224, 224), (-1, 13)][i]

    def get_binding_dtype(self, i):
        return DataType.FLOAT

    def create_execution_context(self):
        return Contexto(self)


class Runtime(object):
    def __init__(self, logger):
        pass

    def deserialize_cuda_engine(self, datos):
        return Engine() if datos[:5] == b"FALSO" else None


class Builder(object):
    platform_has_fast_fp16 = True
    platform_has_fast_int8 = False
    num_DLA_cores = 0

    def __init__(self, logger):
        pass


for nombre, obj in (("Logger", Logger), ("DataType", DataType), ("Runtime", Runtime), ("Builder", Builder)):
    setattr(trt, nombre, obj)
sys.modules["tensorrt"] = trt


class CudaFalsa(object):
    nombre = "falsa"

    def malloc(self, nbytes):
        p = len(MEM) + 1
        MEM[p] = np.zeros(nbytes, dtype=np.uint8)
        return p

    def a_gpu(self, destino, arreglo):
        MEM[destino][:] = np.ascontiguousarray(arreglo).view(np.uint8).reshape(-1)

    def de_gpu(self, arreglo, origen):
        arreglo.reshape(-1).view(np.uint8)[:] = MEM[origen]

    def free(self, p):
        MEM.pop(p, None)

    def compute_capability(self, dispositivo=0):
        return "0.0"


if __name__ == "__main__":
    carpeta, script = sys.argv[1], sys.argv[2]
    sys.path.insert(0, os.path.abspath(carpeta))
    import motor
    motor.Cuda = CudaFalsa
    sys.argv = [script] + sys.argv[3:]
    if script == "motor.py":            # run_path crearía otro módulo motor, sin el parche
        motor.main()
    else:
        runpy.run_path(os.path.join(carpeta, script), run_name="__main__")
