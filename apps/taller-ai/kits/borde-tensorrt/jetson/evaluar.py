#!/usr/bin/env python3
"""Todas las fotos de prueba por un engine: la predicción de cada una y lo que tardó, más dos paridades con las 32 fotos de
paridad.json. Deja ~/dojo/tensorrt/capturas/evaluar-<precisión>.txt. La exactitud y la tabla se sacan en tu Mac.

    python3 ~/dojo/tensorrt/evaluar.py fp16              # las 1,601 fotos de test: minutos (cuántos, lo dice la captura)
    python3 ~/dojo/tensorrt/evaluar.py fp32 --limite 50  # una prueba corta: la captura lo dice y la Mac no la acepta

Lee ~/dojo/fotos/indice.csv (ruta,label,clase: las fotos de test de las 13 clases, que dejó llevar.sh), las fotos de
~/dojo/fotos/, de ~/dojo/modelo/ labels.json, paridad.json, export.json y tensores-paridad.npy, y el engine
~/dojo/motores/resnet50-<p>.engine. Cada foto: leer los bytes, preprocess() (la copia exacta del de la estación 4) y el
engine con batch 1. Se calienta con 10 pasadas antes de medir. Leer el archivo no cuenta en el tiempo.

Las secciones de la captura:
  paridad_engine   el engine con LOS MISMOS tensores que vio PyTorch (tensores-paridad.npy): mide solo el engine.
  paridad          el engine con los tensores que arma esta Jetson (de punta a punta): engine + preprocesado de aquí.
  preprocesado     cuánto se aleja el tensor de aquí del de la Mac, foto por foto (Pillow decodifica distinto).
  predicciones     una línea por foto: ruta,label,top1,logit_top1,ms_pre,ms_inf.
Escrito para Python 3.6 (JetPack 4.6): time.perf_counter (perf_counter_ns es de 3.7), sin dataclasses ni f"{x=}".
"""
import argparse
import csv
import datetime
import json
import os
import platform
import socket
import sys
import time

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import motor  # noqa: E402
from preprocess import preprocess  # noqa: E402

DOJO = os.path.expanduser("~/dojo")


def versiones():
    import PIL
    from PIL import features
    jpg = features.version("jpg") if hasattr(features, "version") else "?"
    try:
        turbo = features.check_feature("libjpeg_turbo")
    except (ValueError, KeyError):                      # Pillow viejo: no sabe preguntarlo
        turbo = False
    return ["python {}".format(platform.python_version()), "numpy {}".format(np.__version__), "pillow {}".format(PIL.__version__),
            "libjpeg {} turbo={}".format(jpg, "si" if turbo else "no"),
            "preprocess_sha256 {}".format(motor.sha256_de(os.path.join(AQUI, "preprocess.py")))]


def main():
    motor.salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("precision", help="fp32, fp16 o int8 (~/dojo/motores/resnet50-<p>.engine)")
    ap.add_argument("--motor", help="otra ruta de .engine")
    ap.add_argument("--fotos", default=os.path.join(DOJO, "fotos"))
    ap.add_argument("--modelo", default=os.path.join(DOJO, "modelo"))
    ap.add_argument("--salida")
    ap.add_argument("--limite", type=int, default=0, help="solo las primeras N fotos (para probar)")
    a = ap.parse_args()
    ruta_motor = a.motor or os.path.join(DOJO, "motores", "resnet50-{}.engine".format(a.precision))
    salida = a.salida or os.path.join(DOJO, "tensorrt", "capturas", "evaluar-{}.txt".format(a.precision))

    with open(os.path.join(a.fotos, "indice.csv"), encoding="utf-8") as f:
        fotos = list(csv.DictReader(f))
    if a.limite:
        fotos = fotos[:a.limite]
    paridad = motor.leer_json(os.path.join(a.modelo, "paridad.json"))
    rutas_paridad = [p["ruta"] for p in paridad["fotos"]]
    export = motor.leer_json(os.path.join(a.modelo, "export.json"))
    tensores = np.load(os.path.join(a.modelo, "tensores-paridad.npy"))
    if tensores.shape[0] != len(rutas_paridad):
        print("✗ tensores-paridad.npy trae {} tensores y paridad.json {} fotos: corre otra vez mac/llevar.sh".format(tensores.shape[0], len(rutas_paridad)))
        sys.exit(1)
    try:
        m = motor.Motor(ruta_motor)
    except (RuntimeError, OSError) as e:
        print("✗ {}".format(e))
        sys.exit(1)
    for _ in range(10):
        m(np.zeros((1, 3, 224, 224), dtype=np.float32))

    def una(ruta):
        with open(os.path.join(a.fotos, ruta), "rb") as f:
            datos = f.read()
        t0 = time.perf_counter()
        x = preprocess(datos)
        t1 = time.perf_counter()
        z = m(x[None])[0]
        t2 = time.perf_counter()
        return x, z, (t1 - t0) * 1000, (t2 - t1) * 1000

    def logits(z):
        return json.dumps([round(float(v), 5) for v in z])

    inicio = time.time()
    lin_engine, lin_punta, lin_pre = [], [], ["ruta,dmax,dmedia"]
    for i, r in enumerate(rutas_paridad):
        lin_engine.append('{{"ruta": "{}", "logits": {}}}'.format(r, logits(m(tensores[i:i + 1])[0])))
        x, z, _, _ = una(r)
        lin_punta.append('{{"ruta": "{}", "logits": {}}}'.format(r, logits(z)))
        d = np.abs(x - tensores[i])
        lin_pre.append("{},{:.5f},{:.6f}".format(r, float(d.max()), float(d.mean())))

    filas, aciertos, pre, inf = [], 0, [], []
    for n, f in enumerate(fotos, 1):
        _, z, ms_pre, ms_inf = una(f["ruta"])
        k = int(np.argmax(z))
        aciertos += int(k == int(f["label"]))
        pre.append(ms_pre)
        inf.append(ms_inf)
        filas.append("{},{},{},{:.4f},{:.2f},{:.2f}".format(f["ruta"], f["label"], k, float(z[k]), ms_pre, ms_inf))
        if n % 200 == 0:
            print("  {}/{} fotos · {:.0f} s".format(n, len(fotos), time.time() - inicio), file=sys.stderr, flush=True)
    segundos = time.time() - inicio
    m.cerrar()

    n = max(1, len(filas))
    ahora = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    lineas = ["# evaluar | evaluar.py v1 | {} | {} | host {}{}".format(a.precision, ahora, socket.gethostname(),
                                                                      " | limite {}".format(a.limite) if a.limite else ""), ""]
    lineas += ["### motor", "archivo {}".format(os.path.basename(ruta_motor)), "bytes {}".format(os.path.getsize(ruta_motor)),
               "sha256 {}".format(motor.sha256_de(ruta_motor))] + m.describir()
    lineas += ["### versiones"] + versiones()
    lineas += ["### contrato", "onnx_sha256 {}".format(export.get("onnx_sha256")),
               "labels_sha256 {}".format(motor.sha256_de(os.path.join(a.modelo, "labels.json"))),
               "paridad_sha256 {}".format(motor.sha256_de(os.path.join(a.modelo, "paridad.json"))),
               "tensores_sha256 {}".format(motor.sha256_de(os.path.join(a.modelo, "tensores-paridad.npy")))]
    lineas += ["### paridad_engine"] + lin_engine + ["### paridad"] + lin_punta + ["### preprocesado"] + lin_pre
    lineas += ["### predicciones", "ruta,label,top1,logit_top1,ms_pre,ms_inf"] + filas
    lineas += ["### resumen", "fotos {}".format(len(filas)), "aciertos {}".format(aciertos), "exactitud {:.4f}".format(aciertos / n),
               "pre_ms_media {:.2f}".format(sum(pre) / n), "inf_ms_media {:.2f}".format(sum(inf) / n),
               "segundos {:.1f}".format(segundos), "### fin"]
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    print("✓ {} fotos en {:.0f} s · {} bien ({:.2%}) · preprocesado {:.1f} ms · inferencia {:.1f} ms (medias) → {}".format(
        len(filas), segundos, aciertos, aciertos / n, sum(pre) / n, sum(inf) / n, salida))


if __name__ == "__main__":
    main()
