#!/usr/bin/env python3
"""El hijo de los escalones 2 y 3 de escalones.py: crea el contexto de CUDA, se queda dormido, y cuando se le pide carga además
el engine. Así escalones.py mide con MemAvailable lo que cuesta cada pieza por separado. Corre en la Jetson. No se toca.

    python3 ~/dojo/memoria/cuda_ctx.py          # y por su entrada estándar: «engine <ruta>», «salir»
    python3 ~/dojo/memoria/cuda_ctx.py --falso  # sin GPU (en el contenedor de la Mac): reserva memoria normal en su lugar

Qué es el contexto de CUDA (CUDA context): todo lo que el driver arma la primera vez que un proceso usa la GPU (sus tablas,
el código de los kernels de las bibliotecas, la memoria para la pila de cada hilo de la GPU…). Se crea con la primera llamada
al runtime de CUDA; la costumbre es cudaFree(0), que no libera nada y solo obliga a crearlo. En la Jetson no hay memoria de
video aparte: todo eso sale de la misma RAM que usa Linux (memoria unificada). Por eso se ve en MemAvailable y en tegrastats,
aunque el RSS del proceso (VmRSS) lo cuente a medias.

Protocolo (una línea por orden, una línea de respuesta, con flush): al arrancar «listo cuda <ms>»; «engine <ruta>» →
«listo engine <bytes> <ms>»; «salir» → sale. Un error → «error <texto>» y sigue vivo.

Usa motor.py de la estación 2 (lo busca en ~/dojo/camara/ y en ~/dojo/tensorrt/: son el mismo archivo, byte por byte).
Escrito para Python 3.6 (JetPack 4.6): sin dataclasses, sin «from __future__ import annotations», sin :=.
"""
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
DOJO = os.path.dirname(AQUI)
for carpeta in (os.path.join(DOJO, "camara"), os.path.join(DOJO, "tensorrt")):
    if os.path.exists(os.path.join(carpeta, "motor.py")):
        sys.path.insert(0, carpeta)
        break

FALSO_CUDA_MB = 200     # solo en --falso: lo que «cuesta» el contexto de mentira (no es una medición)
FALSO_ENGINE_EXTRA_MB = 30


def decir(texto):
    sys.stdout.write(texto + "\n")
    sys.stdout.flush()


def tocar(mb):
    """--falso: reserva mb MiB y escribe en cada página de 4 KB (si no se toca, Linux no la entrega de verdad)."""
    b = bytearray(mb * 1024 * 1024)
    b[::4096] = b"\x01" * (len(b) // 4096)
    return b


def main():
    falso = "--falso" in sys.argv[1:]
    guardado = []
    t0 = time.time()
    if falso:
        guardado.append(tocar(FALSO_CUDA_MB))
    else:
        import ctypes
        import motor
        cuda = motor.Cuda()
        codigo = cuda.lib.cudaFree(ctypes.c_void_p(0))     # crea el contexto
        if codigo != 0:
            decir("error cudaFree(0): {}".format(cuda.lib.cudaGetErrorString(codigo).decode()))
            sys.exit(1)
        guardado.append(cuda)
    decir("listo cuda {:.0f}".format((time.time() - t0) * 1000))
    while True:
        linea = sys.stdin.readline()
        if not linea:                                   # se cerró la entrada: escalones.py terminó
            break
        orden = linea.strip().split(" ", 1)
        if not orden[0]:
            continue
        if orden[0] == "salir":
            break
        if orden[0] == "engine" and len(orden) == 2:
            ruta = os.path.expanduser(orden[1])
            t0 = time.time()
            try:
                if falso:
                    with open(ruta, "rb") as f:
                        guardado.append(bytearray(f.read()))
                    guardado.append(tocar(FALSO_ENGINE_EXTRA_MB))
                else:
                    import motor
                    m = motor.Motor(ruta, cuda=guardado[0])   # deserializa + contexto de ejecución + buffers de entrada y salida
                    import numpy as np
                    m(np.zeros((1, 3, 224, 224), dtype=np.float32))   # una inferencia: así aparece todo lo que pide al correr
                    guardado.append(m)
                decir("listo engine {} {:.0f}".format(os.path.getsize(ruta), (time.time() - t0) * 1000))
            except Exception as e:  # noqa: BLE001 — el error se dice y el proceso sigue, para que escalones.py lo anote
                decir("error {}: {}".format(type(e).__name__, str(e).replace("\n", " ")[:300]))
        else:
            decir("error no entiendo «{}»".format(linea.strip()[:60]))


if __name__ == "__main__":
    main()
