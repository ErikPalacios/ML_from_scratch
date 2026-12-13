#!/usr/bin/env python3
"""Qué sabe hacer esta Jetson, dicho por TensorRT y por CUDA: versión, FP16 e INT8 rápidos, DLA y compute capability.
Solo lee. Deja ~/dojo/tensorrt/capturas/capacidades.txt (o --salida). ≈ 5 s (importar TensorRT tarda).

    python3 ~/dojo/tensorrt/capacidades.py

Lo que pregunta (API de Python de TensorRT 8.2.1, python/src/infer/pyCore.cpp): Builder.platform_has_fast_fp16,
platform_has_fast_int8 y num_DLA_cores; y a la libcudart de CUDA 10.2, cudaDeviceGetAttribute con 75 y 76 (la compute
capability: mayor y menor). Sin TensorRT o sin CUDA (tu Mac, un contenedor) no truena: dice qué no encontró.
Escrito para Python 3.6 (JetPack 4.6): sin capture_output, text=, dataclasses ni «from __future__ import annotations».
"""
import argparse
import datetime
import os
import platform
import socket
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import motor  # noqa: E402


def correr(cmd):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=30)
        return p.stdout.rstrip("\n")
    except (OSError, subprocess.TimeoutExpired) as e:
        return "(no se pudo: {})".format(e)


def leer(ruta):
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            return f.read().replace("\x00", "").rstrip("\n")
    except OSError as e:
        return "(no se pudo leer {}: {})".format(ruta, e.strerror)


def secciones():
    out = []
    try:
        trt = motor.importar_tensorrt()
        b = trt.Builder(trt.Logger(trt.Logger.WARNING))
        out.append(("tensorrt", ["version {}".format(trt.__version__)]))
        out.append(("builder", ["platform_has_fast_fp16 {}".format(b.platform_has_fast_fp16),
                                "platform_has_fast_int8 {}".format(b.platform_has_fast_int8),
                                "num_DLA_cores {}".format(b.num_DLA_cores)]))
    except RuntimeError as e:
        out.append(("tensorrt", ["no hay: {}".format(e)]))
        out.append(("builder", ["sin TensorRT no se puede preguntar"]))
    try:
        c = motor.Cuda()
        out.append(("cuda", ["libcudart {}".format(c.nombre), "compute_capability {}".format(c.compute_capability(0))]))
    except RuntimeError as e:
        out.append(("cuda", ["no hay: {}".format(e)]))
    out.append(("modelo", [leer("/proc/device-tree/model")]))
    out.append(("l4t", [leer("/etc/nv_tegra_release").splitlines()[0] if os.path.exists("/etc/nv_tegra_release") else "(no hay /etc/nv_tegra_release)"]))
    mem = [l for l in leer("/proc/meminfo").splitlines() if l.split(":")[0] in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree")]
    out.append(("memoria", mem))
    out.append(("nvpmodel", correr(["nvpmodel", "-q"]).splitlines()))
    out.append(("python", ["{} {}".format(platform.python_version(), platform.machine())]))
    return out


def main():
    motor.salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", default=os.path.expanduser("~/dojo/tensorrt/capturas/capacidades.txt"))
    a = ap.parse_args()
    ahora = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    lineas = ["# capacidades | capacidades.py v1 | {} | host {}".format(ahora, socket.gethostname()), ""]
    for nombre, cuerpo in secciones():
        lineas.append("### " + nombre)
        lineas.extend(cuerpo)
    lineas.append("### fin")
    texto = "\n".join(lineas) + "\n"
    os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
    with open(a.salida, "w", encoding="utf-8") as f:
        f.write(texto)
    print(texto, end="")
    print("→ {}".format(a.salida))


if __name__ == "__main__":
    main()
