"""Escribe las MUESTRAS de la estación 3 en el kit (mundo/muestras/medicion/, mundo/muestras/oom/ y entrada/).

    python hacer_muestras.py     # desde esta carpeta, con el venv del kit (necesita el modelo.json que deja contar.py)

Una muestra NO es una medición: tiene la forma exacta de lo que escribe laptop/medir.sh, pero sus números salen de la cuenta
de la Mac (modelo.json) más unos «gastos» inventados para practicar (Windows, contexto de CUDA, lo que carga cuDNN, el
redondeo del allocator). Su cabecera lo dice: «MUESTRA del kit: no es de ninguna laptop». La corrida real las reemplaza.
"""
import json
import math
import sys
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "gpu-casa-vram"
sys.path[:0] = [str(KIT), str(SOL / "pipeline")]
from mundo.comun import MIB, caso as leer_caso  # noqa: E402
import presupuesto  # noqa: E402

MODELO = json.loads((KIT / "modelo.json").read_text())
CASO = leer_caso()
CONSULTA_DRIVER = "621.47"
# Lo inventado de cada laptop de muestra: Windows antes, el contexto de CUDA, lo que se suma fuera de PyTorch en el primer
# forward (cuDNN y cuBLAS cargan sus kernels cuando se usan), cuánto más pide de verdad PyTorch que la cuenta, y el OOM.
LAPTOPS = {
    "laboratorio-rtx2060": dict(gpu="NVIDIA GeForce RTX 2060", total=6144, windows=312, wsl=318, contexto=286, cudnn=118,
                                factor_inf=1.08, factor_ent=1.07, extra_ent=24, host="laptop-lab"),
    # La misma laptop del laboratorio, medida otra vez con un video abierto en el navegador: Windows ocupa más.
    "laboratorio-con-video": dict(gpu="NVIDIA GeForce RTX 2060", total=6144, windows=1186, wsl=1190, contexto=286, cudnn=118,
                                  factor_inf=1.08, factor_ent=1.07, extra_ent=24, host="laptop-lab"),
    "victus15-rtx2050": dict(gpu="NVIDIA GeForce RTX 2050", total=4096, windows=208, wsl=212, contexto=274, cudnn=112,
                             factor_inf=1.09, factor_ent=1.08, extra_ent=22, host="victus-15"),
}


def reservado(allocated: float) -> float:
    return math.ceil(allocated * 1.05 / 2) * 2   # el allocator aparta en bloques: siempre un poco más que lo que usas


def gib(x):
    return f"{x / 1024:.2f} GiB"


def medicion(n: str, l: dict) -> tuple[str, str | None]:
    fijo = l["windows"] + l["contexto"]
    pesos = presupuesto.bloques(MODELO, "inferencia", 0, CASO)["pytorch"] + 0.1
    s = [f"# medicion-cruda | medir.sh v1 | 2026-12-12T19:10:04-06:00 | {l['host']} | MUESTRA del kit: no es de ninguna laptop", "",
         "### windows", f"{l['gpu']}, {l['total']} MiB, {l['windows']} MiB, {CONSULTA_DRIVER}",
         "### wsl", f"{l['gpu']}, {l['total']} MiB, {l['wsl']} MiB, {CONSULTA_DRIVER}",
         "### versiones", "python=(muestra)", "torch=2.15.0+cu132", "torchvision=0.29.2", "cuda=13.2", "cudnn=(muestra)",
         f"gpu={l['gpu']}", "cc=" + ("8.6" if "2050" in l["gpu"] else "7.5"), f"total_mib={l['total']:.1f}", "modulos_cuda=(sin definir)",
         f"modelo=resnet50 lado={CASO['LADO']} clases={CASO['CLASES']} optimizador={CASO['OPTIMIZADOR']}",
         "### etapas", "etapa,allocated_mib,max_allocated_mib,reserved_mib,max_reserved_mib,usado_mib",
         f"contexto,0.0,0.0,2.0,2.0,{fijo + 2:.1f}",
         f"modelo,{pesos:.1f},{pesos:.1f},{reservado(pesos):.1f},{reservado(pesos):.1f},{fijo + reservado(pesos):.1f}"]
    cols = "batch,allocated_mib,max_allocated_mib,reserved_mib,max_reserved_mib,usado_mib,ms"
    s += ["### inferencia", cols]
    for b in CASO["BATCHES_INFERENCIA"]:
        pico = pesos + presupuesto.bloques(MODELO, "inferencia", b, CASO)["activaciones"] * l["factor_inf"]
        r = reservado(pico)
        s.append(f"{b},{pesos:.1f},{pico:.1f},{r:.1f},{r:.1f},{fijo + l['cudnn'] + r:.1f},{4.1 + 2.9 * b:.1f}")
    s += ["### entrenamiento", cols]
    oom = None
    estable = pesos + presupuesto.bloques(MODELO, "entrenamiento", 0, CASO)["gradientes"] + presupuesto.bloques(MODELO, "entrenamiento", 0, CASO)["optimizador"]
    for b in CASO["BATCHES_ENTRENAMIENTO"]:
        pico = presupuesto.bloques(MODELO, "entrenamiento", b, CASO)["pytorch"] * l["factor_ent"] + l["extra_ent"]
        r = reservado(pico)
        if fijo + l["cudnn"] + r > l["total"]:
            oom = (b, pico)
            break
        s.append(f"{b},{estable:.1f},{pico:.1f},{r:.1f},{r:.1f},{fijo + l['cudnn'] + r:.1f},{38.0 + 9.6 * b:.1f}")
    b, pico = oom
    act = b * 256 * 56 * 56 * 4 / MIB            # la salida de una capa de layer1 en FP32: lo que pide cuando ya no cabe
    libre = 45.0
    pytorch = l["total"] - fijo - l["cudnn"] - libre - 81.43
    msg = (f"CUDA out of memory. Tried to allocate {act:.2f} MiB. GPU 0 has a total capacity of {gib(l['total'])} of which {libre:.2f} MiB is free. "
           f"Of the allocated memory {gib(pytorch)} is allocated by PyTorch, and 81.43 MiB is reserved by PyTorch but unallocated. "
           + SUGERENCIA)
    s += ["### oom", f"batch={b}", "etapa=entrenamiento", f"mensaje={msg}",
          f"despues,{estable:.1f},{estable:.1f},{reservado(estable):.1f},{reservado(estable):.1f},{fijo + l['cudnn'] + reservado(estable):.1f}",
          "### windows-despues", f"{l['gpu']}, {l['total']} MiB, {l['windows'] + 4} MiB, {CONSULTA_DRIVER}", "### fin", ""]
    return "\n".join(s), msg


# La sugerencia con la que PyTorch 2.15 cierra TODO mensaje de OOM cuando expandable_segments no está prendido
# (c10/cuda/CUDACachingAllocator.cpp, v2.15.0), con sus dos espacios dobles tal cual.
SUGERENCIA = ("If reserved but unallocated memory is large try setting PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True to avoid fragmentation.  "
              "See documentation for Memory Management  (https://docs.pytorch.org/docs/stable/notes/cuda.html#optimizing-memory-usage-with-pytorch-cuda-alloc-conf)")

OOMS = {
    "fragmentado": "CUDA out of memory. Tried to allocate 256.00 MiB. GPU 0 has a total capacity of 6.00 GiB of which 190.00 MiB is free. "
                   "Of the allocated memory 4.62 GiB is allocated by PyTorch, and 612.00 MiB is reserved by PyTorch but unallocated. " + SUGERENCIA,
    "con-proceso": "CUDA out of memory. Tried to allocate 171.50 MiB. GPU 0 has a total capacity of 6.00 GiB of which 51.00 MiB is free. "
                   "Including non-PyTorch memory, this process has 5.63 GiB memory in use. Of the allocated memory 5.12 GiB is allocated by PyTorch, "
                   "and 74.10 MiB is reserved by PyTorch but unallocated. " + SUGERENCIA,
    "no-es-oom": "CUDA error: an illegal memory access was encountered. CUDA kernel errors might be asynchronously reported at some other API call.",
}

if __name__ == "__main__":
    dm, do = KIT / "mundo/muestras/medicion", KIT / "mundo/muestras/oom"
    dm.mkdir(parents=True, exist_ok=True)
    do.mkdir(parents=True, exist_ok=True)
    for n, l in LAPTOPS.items():
        t, msg = medicion(n, l)
        (dm / f"{n}.txt").write_text(t)
        print(f"medicion/{n}.txt · OOM en {t.split('batch=')[1].split()[0]}")
        if n == "laboratorio-rtx2060":
            (do / "laboratorio.txt").write_text(msg + "\n")
            (KIT / "entrada/medicion-cruda.txt").write_text(t)
    for n, msg in OOMS.items():
        (do / f"{n}.txt").write_text(msg + "\n")
    (do / "LEEME.md").write_text("# MUESTRAS de mensajes de OOM\n\nEscritos por el kit con la forma del mensaje de PyTorch 2.15 "
                                 "(c10/cuda/CUDACachingAllocator.cpp). No son de ninguna laptop.\n")
    (dm / "LEEME.md").write_text("# MUESTRAS de medicion-cruda.txt\n\nLa forma exacta de lo que deja laptop/medir.sh; los números salen de la "
                                 "cuenta de la Mac (modelo.json) más gastos inventados para practicar. No son de ninguna laptop.\n")
    print("✓ muestras y entrada/medicion-cruda.txt")
