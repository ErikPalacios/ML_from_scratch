"""Mide la memoria de la GPU con la ResNet-50, etapa por etapa. Corre DENTRO del contenedor de PyTorch, en la laptop.

    python medir.py                    # lo lanza laptop/medir.sh; imprime secciones «### …» que medir.sh guarda
    python medir.py --ensayo           # en tu Mac, sin GPU: recorre el mismo camino en CPU y finge un OOM. No mide nada.

Qué mide (cada número en MiB, 2^20 bytes):
- versiones: Python, PyTorch, CUDA, cuDNN, la GPU y su memoria total.
- etapas: «contexto» (CUDA arrancó y hay un tensor de 4 bytes) y «modelo» (los pesos ya están en la GPU).
- inferencia: para cada batch de BATCHES_INFERENCIA, un forward con torch.inference_mode(): nada se guarda para el backward.
- entrenamiento: para cada batch de BATCHES_ENTRENAMIENTO, dos pasos completos (forward, pérdida, backward y el paso de
  OPTIMIZADOR); se anota el segundo, cuando los estados del optimizador ya existen. Se detiene en el primer OOM.
- oom: el batch que no cupo, el mensaje completo de PyTorch, y lo que queda ocupado después de limpiar.

Por cada fila: allocated (lo que ocupan tus tensores ahora), max_allocated (el pico desde la fila anterior), reserved (lo que el
allocator de PyTorch tiene apartado en la GPU, ocupado o no), max_reserved y usado (lo que CUDA dice que está ocupado en TODA la
GPU: el tuyo, el contexto, Windows y cualquier otro programa). Solo lee caso.env de la carpeta del kit (montada en /kit).
"""
import argparse
import gc
import os
import platform
import sys
import time

import torch
import torchvision
from torch import nn

MIB = 2 ** 20


def leer_caso(ruta):
    out = {}
    with open(ruta) as f:
        for linea in f:
            linea = linea.split("#", 1)[0].strip()
            if "=" in linea:
                k, v = linea.split("=", 1)
                out[k.strip()] = v.strip()
    return out


class Memoria:
    """Los cinco números de cada fila. En el ensayo (CPU) todos valen 0: no hay GPU que medir. La hora (ms) se toma después de
    sincronizar: la GPU trabaja en paralelo con Python, y sin esperar a que termine el reloj mediría solo el encargo."""

    def __init__(self, ensayo):
        self.ensayo = ensayo

    def fila(self):
        if self.ensayo:
            return [0.0, 0.0, 0.0, 0.0, 0.0]
        torch.cuda.synchronize()
        libre, total = torch.cuda.mem_get_info()
        return [torch.cuda.memory_allocated() / MIB, torch.cuda.max_memory_allocated() / MIB,
                torch.cuda.memory_reserved() / MIB, torch.cuda.max_memory_reserved() / MIB, (total - libre) / MIB]

    def reiniciar_pico(self):
        if not self.ensayo:
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()

    def vaciar(self):
        gc.collect()
        if not self.ensayo:
            torch.cuda.empty_cache()   # devuelve al driver lo que el allocator tenía apartado y libre


def f(x):
    return f"{x:.1f}"


def oom_falso(batch, umbral):
    """Solo en el ensayo: el mismo tipo de error que lanza PyTorch, para recorrer el camino del OOM sin GPU."""
    if umbral and batch >= umbral:
        raise torch.OutOfMemoryError(
            "CUDA out of memory. Tried to allocate 98.00 MiB. GPU 0 has a total capacity of 6.00 GiB of which 12.00 MiB is free. "
            "Of the allocated memory 4.81 GiB is allocated by PyTorch, and 61.30 MiB is reserved by PyTorch but unallocated. "
            "(ENSAYO en CPU: este mensaje lo escribió medir.py, no PyTorch)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--caso", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "caso.env"))
    ap.add_argument("--ensayo", action="store_true", help="en CPU, sin medir nada: para probar el script en tu Mac")
    ap.add_argument("--oom-en", type=int, default=24, help="solo con --ensayo: el batch donde se finge el OOM")
    a = ap.parse_args()
    caso = leer_caso(a.caso)
    lado, clases = int(caso["LADO"]), int(caso["CLASES"])
    b_inf = [int(x) for x in caso["BATCHES_INFERENCIA"].split(",")]
    b_ent = [int(x) for x in caso["BATCHES_ENTRENAMIENTO"].split(",")]
    if a.ensayo:
        b_inf, b_ent = [b for b in b_inf if b <= 8], [b for b in b_ent if b <= a.oom_en]   # en CPU, batches chicos
    elif not torch.cuda.is_available():
        sys.exit("torch.cuda.is_available() es False: el contenedor no ve la GPU (¿--gpus all? ¿el Toolkit de la estación 2?)")
    disp = torch.device("cpu" if a.ensayo else "cuda")
    mem = Memoria(a.ensayo)
    cols = "allocated_mib,max_allocated_mib,reserved_mib,max_reserved_mib,usado_mib"

    print("### versiones")
    print(f"python={platform.python_version()}")
    print(f"torch={torch.__version__}")
    print(f"torchvision={torchvision.__version__}")
    if a.ensayo:
        print("ensayo=sí: en CPU, ningún número de memoria es real")
    else:
        p = torch.cuda.get_device_properties(0)
        print(f"cuda={torch.version.cuda}")
        print(f"cudnn={torch.backends.cudnn.version()}")
        print(f"gpu={p.name}")
        print(f"cc={p.major}.{p.minor}")
        print(f"total_mib={p.total_memory / MIB:.1f}")
        print(f"modulos_cuda={os.environ.get('CUDA_MODULE_LOADING', '(sin definir)')}")
    print(f"modelo={caso['MODELO']} lado={lado} clases={clases} optimizador={caso['OPTIMIZADOR']}")

    print("### etapas")
    print("etapa," + cols)
    torch.zeros(1, device=disp)                      # el primer tensor en la GPU: aquí arranca el contexto de CUDA
    print("contexto," + ",".join(f(x) for x in mem.fila()))
    modelo = torchvision.models.resnet50(weights=None, num_classes=clases).to(disp)   # sin bajar pesos: ocupan lo mismo
    print("modelo," + ",".join(f(x) for x in mem.fila()))

    print("### inferencia")
    print("batch," + cols + ",ms")
    modelo.eval()
    for b in b_inf:
        mem.vaciar()
        mem.reiniciar_pico()
        x = torch.randn(b, 3, lado, lado, device=disp)
        t = time.perf_counter()
        with torch.inference_mode():                 # sin esto, el forward guarda activaciones como si fuera a entrenar
            y = modelo(x)
        fila = mem.fila()
        print(f"{b}," + ",".join(f(v) for v in fila) + f",{(time.perf_counter() - t) * 1000:.1f}")
        del x, y

    print("### entrenamiento")
    print("batch," + cols + ",ms")
    modelo.train()
    if caso["OPTIMIZADOR"] == "adamw":
        opt = torch.optim.AdamW(modelo.parameters(), lr=1e-4)
    elif caso["OPTIMIZADOR"] == "sgd-momentum":
        opt = torch.optim.SGD(modelo.parameters(), lr=1e-3, momentum=0.9)
    else:
        opt = torch.optim.SGD(modelo.parameters(), lr=1e-3)
    perdida = nn.CrossEntropyLoss()
    oom, mensaje = None, ""
    x = y = loss = None
    for b in b_ent:
        mem.vaciar()
        try:
            x = torch.randn(b, 3, lado, lado, device=disp)
            y = torch.randint(0, clases, (b,), device=disp)
            for paso in range(2):                    # el primero crea los estados del optimizador; se anota el segundo
                if paso == 1:
                    mem.reiniciar_pico()
                    t = time.perf_counter()
                opt.zero_grad(set_to_none=True)
                if a.ensayo:
                    oom_falso(b, a.oom_en)
                loss = perdida(modelo(x), y)
                loss.backward()
                opt.step()
            fila = mem.fila()
            print(f"{b}," + ",".join(f(v) for v in fila) + f",{(time.perf_counter() - t) * 1000:.1f}")
            x = y = loss = None
        except torch.OutOfMemoryError as e:
            oom, mensaje = b, " ".join(str(e).split())
            break
    x = y = loss = None                              # sin referencias, sus tensores vuelven al allocator

    print("### oom")
    if oom is None:
        print("batch=ninguno")
        print(f"nota=ningún batch de la escalera llenó la GPU; el más grande fue {b_ent[-1]}")
    else:
        print(f"batch={oom}")
        print("etapa=entrenamiento")
        print(f"mensaje={mensaje}")
        opt.zero_grad(set_to_none=True)
        mem.vaciar()
        print("despues," + ",".join(f(v) for v in mem.fila()))


if __name__ == "__main__":
    main()
