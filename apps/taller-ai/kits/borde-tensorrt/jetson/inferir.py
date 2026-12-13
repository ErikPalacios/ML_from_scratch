#!/usr/bin/env python3
"""Una o varias fotos por el engine: el top-3 con su probabilidad, y cuánto tardó el preprocesado y la inferencia.

    python3 ~/dojo/tensorrt/inferir.py fp16 ~/dojo/fotos/test/Fruit/Pear/Anjou/Anjou_001.jpg
    python3 ~/dojo/tensorrt/inferir.py ~/dojo/motores/resnet50-fp32.engine foto1.jpg foto2.jpg

El primer argumento es la precisión (fp32, fp16, int8: ~/dojo/motores/resnet50-<p>.engine) o la ruta de un .engine.
El preprocesado es preprocess.py de esta carpeta: la copia exacta del de la estación 4 (el mismo con el que se entrenó).
La primera foto tarda más (CUDA y TensorRT se preparan): por eso se calienta con 3 pasadas antes de medir.
Escrito para Python 3.6 (JetPack 4.6).
"""
import os
import sys
import time

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import motor  # noqa: E402
from preprocess import preprocess  # noqa: E402

DOJO = os.path.expanduser("~/dojo")


def ruta_motor(arg):
    return arg if arg.endswith(".engine") else os.path.join(DOJO, "motores", "resnet50-{}.engine".format(arg))


def softmax(z):
    e = np.exp(z - z.max())
    return e / e.sum()


def main():
    motor.salida_utf8()
    if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip().splitlines()[0])
        print("uso: python3 inferir.py <fp32|fp16|int8|archivo.engine> <foto.jpg> [más fotos]")
        sys.exit(0 if len(sys.argv) > 1 else 2)
    labels = motor.leer_json(os.path.join(DOJO, "modelo", "labels.json"))
    try:
        m = motor.Motor(ruta_motor(sys.argv[1]))
    except (RuntimeError, OSError) as e:
        print("✗ {}".format(e))
        sys.exit(1)
    for _ in range(3):
        m(np.zeros((1, 3, 224, 224), dtype=np.float32))
    for foto in sys.argv[2:]:
        with open(foto, "rb") as f:
            datos = f.read()
        t0 = time.perf_counter()
        x = preprocess(datos)
        t1 = time.perf_counter()
        z = m(x[None])[0]
        t2 = time.perf_counter()
        p = softmax(z.astype(np.float64))
        top = np.argsort(-p)[:3]
        print("{}  pre {:.1f} ms · inferencia {:.1f} ms".format(os.path.basename(foto), (t1 - t0) * 1000, (t2 - t1) * 1000))
        for k in top:
            print("   {:<10} {:6.2f} %  (logit {:.3f})".format(labels[int(k)], 100 * p[k], z[k]))
    m.cerrar()


if __name__ == "__main__":
    main()
