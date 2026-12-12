"""Escribe las MUESTRAS de la estación 4 (kits/gpu-casa-entrenar/mundo/muestras/capturas/ y entrada/): capturas con la forma
exacta de las que deja entrenar.py en la laptop, para que todo el Guiado corra antes de tocar una GPU.

    python3 hacer_muestras.py

NO SON DE NINGUNA LAPTOP. La memoria sale de la cuenta de la estación 3 y de la Mac (359.3 MiB del modelo con AdamW; 81.9 MiB
por foto en FP32 y 41.7 con autocast FP16, contados con PyTorch 2.15.0 en la CPU) más gastos inventados para practicar (7 % de
pico sobre la cuenta, 45 MiB de la copia en FP16 de los pesos, lo de Windows y lo de fuera de PyTorch de la estación 3). Las
fotos por segundo y las exactitudes son inventadas, con una forma razonable: crecen con el batch hasta un techo; FP16 es más
rápido en una tarjeta con Tensor Cores y casi igual en una sin ellos; la GTX 1660 Ti da pérdidas NaN en FP16 (el reporte de
PyTorch #58123). Cada archivo lo dice en su primera línea.
"""
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent / "gpu-casa-entrenar"
CAP = KIT / "mundo" / "muestras" / "capturas"
MARCA = "MUESTRA del kit: no es de ninguna laptop"
MOD, ACT32, ACT16, COPIA16, PICO = 359.3, 81.9, 41.7, 45.0, 1.07
ESCALERA = [16, 32, 48, 64, 80, 96, 112, 128, 160, 192]
LABELS = ["Juice", "Yoghurt", "Milk", "Soy-Milk", "Soyghurt", "Apple", "Melon", "Pear", "Satsumas", "Orange", "Pepper", "Tomato", "Potato"]
TEST = [219, 172, 164, 58, 47, 276, 153, 108, 68, 56, 110, 100, 70]   # las fotos de test de cada clase (el dataset real)

EQUIPOS = {
    # nombre: (gpu, total, windows, fuera de PyTorch, driver, techo fp32, techo fp16, fp16 da NaN, host)
    "laboratorio-rtx2060": ("NVIDIA GeForce RTX 2060", 6144, 312, 404, "621.47", 92.0, 165.0, False, "laptop-lab"),
    "pavilion-gtx1660ti": ("NVIDIA GeForce GTX 1660 Ti", 6144, 296, 398, "621.47", 70.0, 76.0, True, "pavilion"),
    "victus15-rtx2050": ("NVIDIA GeForce RTX 2050", 4096, 208, 380, "621.47", 55.0, 95.0, False, "victus15"),
}


def mem(prec: str, b: int, windows: int, fuera: int) -> tuple[float, float, float]:
    alloc = (MOD + (COPIA16 if prec == "fp16" else 0) + (ACT16 if prec == "fp16" else ACT32) * b) * PICO
    res = alloc * 1.03 + 20
    return round(alloc, 1), round(res, 1), round(windows + fuera + res, 1)


def versiones(gpu: str, total: int) -> list[str]:
    return ["### versiones", "python=3.12.12", "torch=2.15.0+cu132", "torchvision=0.29.2", "dispositivo=cuda", "cuda=13.2", "cudnn=(muestra)",
            f"gpu={gpu}", f"cc={'8.6' if '2050' in gpu else '7.5'}", f"total_mib={total:.1f}"]


def oom_msg(b: int, total: int, alloc: float, usado: float) -> str:
    return (f"CUDA out of memory. Tried to allocate {ACT32 * 2 if b else 0:.2f} MiB. GPU 0 has a total capacity of {total / 1024:.2f} GiB of which "
            f"{max(total - usado + 300, 20):.2f} MiB is free. Of the allocated memory {alloc / 1024:.2f} GiB is allocated by PyTorch, and 61.30 MiB "
            "is reserved by PyTorch but unallocated. If reserved but unallocated memory is large try setting PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True "
            "to avoid fragmentation. See documentation for Memory Management (https://pytorch.org/docs/stable/notes/cuda.html#environment-variables)")


def escalera(n: str) -> str:
    gpu, total, win, fuera, drv, t32, t16, nan, host = EQUIPOS[n]
    out = [f"# escalera | entrenar.py v1 | 2026-12-12T21:05:11-06:00 | {host} | {MARCA}", "", "### windows",
           f"{gpu}, {total} MiB, {win} MiB, {drv}", *versiones(gpu, total),
           "modelo=resnet50 lado=224 clases=13 optimizador=adamw dtype_mixto=float16 pesos=IMAGENET1K_V2"]
    for prec, techo in (("fp32", t32), ("fp16", t16)):
        out += [f"### {prec}", "batch,fotos_s,max_allocated_mib,max_reserved_mib,usado_mib,total_mib,perdida_finita"]
        oom = None
        for b in ESCALERA:
            alloc, res, usado = mem(prec, b, win, fuera)
            if usado > total - 20:
                oom = (b, alloc, usado)
                break
            out.append(f"{b},{techo * b / (b + 6):.1f},{alloc},{res},{usado},{total:.1f},{'no' if nan and prec == 'fp16' else 'sí'}")
        out += [f"### {prec}-oom", f"batch={oom[0]}" if oom else "batch=ninguno"]
        if oom:
            out.append(f"mensaje={oom_msg(*oom[:1], total, oom[1], oom[2])}")
    return "\n".join(out + ["### fin"]) + "\n"


def entrenamiento(prec: str, batch: int, acum: int, fotos_s: list[float], val: list[float], prueba: list[int], saltados: list[int],
                  escala: list[float], seg_extra: float) -> str:
    gpu, total, win, fuera, drv, *_ = EQUIPOS["laboratorio-rtx2060"]
    alloc, res, _ = mem(prec, batch, win, fuera)
    out = [f"# entrenamiento | entrenar.py v1 | 2026-12-12T21:{20 + batch % 30:02d}:40-06:00 | laptop-lab | {MARCA}", "", "### windows",
           f"{gpu}, {total} MiB, {win} MiB, {drv}", *versiones(gpu, total), "### config",
           f"modo=entrenar precision={prec} dtype_mixto={'float16' if prec == 'fp16' else 'no'} batch={batch} acumular={acum} batch_efectivo={batch * acum} "
           "epocas=5 lr=0.0003 optimizador=adamw pesos=IMAGENET1K_V2 workers=4 semilla=0 subconjunto=no",
           "fotos train=1710 val=175 test=1601 manifest_sha256=(muestra)", f"labels={','.join(LABELS)}",
           "### epocas", "epoca,perdida,exactitud_val,fotos_s,segundos,pasos,saltados,no_finitas,escala,max_allocated_mib,max_reserved_mib"]
    pasos = -(-(-(-1710 // batch)) // acum)
    perd = [1.05, 0.48, 0.33, 0.25, 0.19]
    for i in range(5):
        out.append(f"{i + 1},{perd[i] + (0.02 if prec == 'fp16' else 0):.4f},{val[i]:.4f},{fotos_s[i]:.1f},{1710 / fotos_s[i]:.1f},"
                   f"{pasos - saltados[i]},{saltados[i]},0,{escala[i]:.1f},{alloc},{res}")
    tot = sum(1710 / s for s in fotos_s) + seg_extra
    out += ["### prueba", f"exactitud={sum(prueba) / 1601:.4f} fotos=1601 minutos_total={tot / 60:.1f}", "clase,aciertos,total"]
    out += [f"{LABELS[k]},{prueba[k]},{TEST[k]}" for k in range(13)]
    conf = [("Satsumas", "Orange", 9), ("Orange", "Satsumas", 7), ("Soy-Milk", "Milk", 6), ("Apple", "Pear", 6), ("Milk", "Soy-Milk", 5),
            ("Yoghurt", "Soyghurt", 4), ("Potato", "Pear", 3), ("Juice", "Milk", 3)]
    out += ["### confusiones", "real,predicha,n", *(f"{a},{b},{n + (1 if prec == 'fp16' and n > 5 else 0)}" for a, b, n in conf)]
    out += ["### pesos", "archivo=pesos.pt sha256=(muestra: sin pesos) bytes=0", "### fin"]
    return "\n".join(out) + "\n"


def main() -> None:
    CAP.mkdir(parents=True, exist_ok=True)
    for n in EQUIPOS:
        (CAP / f"escalera-{n}.txt").write_text(escalera(n))
    base = [208, 160, 155, 54, 44, 255, 149, 96, 52, 45, 106, 93, 64]
    capt = {
        "fp32": entrenamiento("fp32", 48, 1, [61.8, 71.4, 72.0, 71.7, 72.2], [0.8114, 0.8686, 0.8914, 0.9029, 0.9086], base, [0] * 5, [1.0] * 5, 95),
        "fp16": entrenamiento("fp16", 96, 1, [96.5, 118.9, 119.6, 120.1, 119.2], [0.8000, 0.8629, 0.8857, 0.9029, 0.9029],
                              [b - (1 if k in (2, 8) else 0) for k, b in enumerate(base)], [3, 0, 0, 0, 0], [8192.0] * 5, 80),
        "acum": entrenamiento("fp32", 16, 4, [55.1, 63.0, 63.4, 62.8, 63.1], [0.8057, 0.8743, 0.8914, 0.9086, 0.9143],
                              [b + (1 if k in (0, 5) else 0) for k, b in enumerate(base)], [0] * 5, [1.0] * 5, 100),
    }
    for k, t in capt.items():
        (CAP / f"entrenamiento-laboratorio-{k}.txt").write_text(t)
        (KIT / "entrada" / f"entrenamiento-{k}.txt").write_text(t)
    (KIT / "entrada" / "escalera-cruda.txt").write_text((CAP / "escalera-laboratorio-rtx2060.txt").read_text())
    (CAP / "LEEME.md").write_text("# Capturas de MUESTRA\n\nEscritas por `hacer_muestras.py` de la solución: **no son de ninguna laptop**. Tienen la forma exacta de lo que deja "
                                  "`pipeline/entrenar.py` en la laptop. La memoria sale de la cuenta (estación 3 y la Mac) más gastos inventados; las fotos por segundo y las "
                                  "exactitudes son inventadas. Cada una lo dice en su primera línea.\n")
    for p in sorted(CAP.glob("*.txt")):
        print(p.relative_to(KIT), len(p.read_text().splitlines()), "líneas")


if __name__ == "__main__":
    main()
