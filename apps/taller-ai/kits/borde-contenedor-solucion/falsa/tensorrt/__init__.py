"""Un «tensorrt» de MENTIRA para la Jetson falsa de la solución (no viaja en el zip): la API de TensorRT 8.2 que usan arranque.py
(Builder, OnnxParser, BuilderConfig, build_serialized_network) y motor.py de la estación 2 (Runtime, ICudaEngine, execute_v2),
sin GPU. Construir tarda DOJO_FALSA_S segundos (3 por omisión) y escribe un «engine» que empieza con b"FALSO". La inferencia lee
y escribe con ctypes en los punteros que dio la libcudart falsa (memoria de la CPU). Sus logits no significan nada. NADA de lo
que sale de aquí es una medición: se monta en /usr/lib/python3.6/dist-packages/tensorrt, donde JetPack pone el de verdad.
"""
import ctypes
import json
import os
import time

import numpy as np

__version__ = "8.2.1.8-FALSO"


class Logger(object):
    WARNING, INFO, ERROR = 2, 3, 1

    def __init__(self, nivel=None):
        self.nivel = nivel


class NetworkDefinitionCreationFlag(object):
    EXPLICIT_BATCH = 0


class BuilderFlag(object):
    FP16, INT8 = "FP16", "INT8"


class DataType(object):
    FLOAT, HALF, INT8, INT32, BOOL = "FLOAT", "HALF", "INT8", "INT32", "BOOL"


class _Tensor(object):
    def __init__(self, nombre, forma):
        self.name, self.shape = nombre, forma


class _Red(object):
    def __init__(self):
        self.entradas = [_Tensor("input", (-1, 3, 224, 224))]

    def get_input(self, i):
        return self.entradas[i]


class OnnxParser(object):
    num_errors = 0

    def __init__(self, red, logger):
        self.red = red

    def parse(self, datos):
        self.bytes = len(datos)
        return len(datos) > 0

    def get_error(self, i):
        return "sin errores"


class _Perfil(object):
    def set_shape(self, nombre, minimo, optimo, maximo):
        self.forma = (nombre, tuple(optimo))


class _Config(object):
    max_workspace_size = 0

    def __init__(self):
        self.banderas, self.perfiles = [], []

    def set_flag(self, f):
        self.banderas.append(f)

    def add_optimization_profile(self, p):
        self.perfiles.append(p)


class Builder(object):
    platform_has_fast_fp16 = True
    platform_has_fast_int8 = False
    num_DLA_cores = 0

    def __init__(self, logger):
        pass

    def create_network(self, banderas=0):
        return _Red()

    def create_builder_config(self):
        return _Config()

    def create_optimization_profile(self):
        return _Perfil()

    def build_serialized_network(self, red, config):
        time.sleep(float(os.environ.get("DOJO_FALSA_S", "3")))
        meta = {"falso": True, "banderas": config.banderas, "workspace": config.max_workspace_size,
                "perfil": [p.forma for p in config.perfiles]}
        return b"FALSO engine de mentira " + json.dumps(meta).encode() + b"\n" + b"\0" * 4096


class _Contexto(object):
    def __init__(self):
        self.formas = {0: (-1, 3, 224, 224), 1: (-1, 13)}

    def set_binding_shape(self, i, forma):
        self.formas[i] = tuple(forma)
        self.formas[1] = (forma[0], 13)
        return True

    def get_binding_shape(self, i):
        return self.formas[i]

    def execute_v2(self, punteros):
        n = 1 * 3 * 224 * 224
        x = np.frombuffer(ctypes.string_at(punteros[0], n * 4), dtype=np.float32).reshape(3, 224, 224)
        f = x[:, 56:168, 56:168].mean(axis=(1, 2))
        z = np.array([np.sin(3.0 * f[k % 3] + k) for k in range(13)], dtype=np.float32) * 4.0
        ctypes.memmove(punteros[1], z.tobytes(), z.nbytes)
        return True


class _Engine(object):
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
        return _Contexto()


class Runtime(object):
    def __init__(self, logger):
        pass

    def deserialize_cuda_engine(self, datos):
        return _Engine() if datos[:5] == b"FALSO" else None
