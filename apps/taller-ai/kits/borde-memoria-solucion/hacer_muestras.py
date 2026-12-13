"""Escribe las muestras de la estación 4 (kits/borde-memoria/mundo/muestras/) y las copia a entrada/. NADA de esto es una
medición: son cifras plausibles con la física de la Nano (y con la revisión de hechos, b4-hechos.md), con la forma exacta que
dejan los scripts de jetson/. Cada captura dice «MUESTRA del kit» en su primera línea.

    python3 hacer_muestras.py

- Los CSV del registrador se escriben con jetson/registrar.py mismo (su clase Parte, su parsear() y su fila_csv()), a partir de
  líneas de tegrastats con la forma de la Nano.
- escalones.txt, presion-*.txt, swap-ver.txt y sostenido-*.txt copian la forma que dejan escalones.py, presion.py, swap.sh y
  sostenido.sh (probada en el contenedor: probar-jetson.sh).
- estacion3/decision.json: la que deja la solución de la estación 3 con sus muestras (se corre aquí mismo).
"""
from __future__ import annotations

import importlib.util
import json
import math
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-memoria"
LAB = KIT / "mundo" / "muestras" / "laboratorio"
VAR = KIT / "mundo" / "muestras" / "variantes"
HOST = "jetson-dojo"
L4T = "# R32 (release), REVISION: 7.1, GCID: 29818004, BOARD: t210ref, EABI: aarch64, DATE: Sat Feb 19 17:05:08 UTC 2022"
KERNEL = "4.9.253-tegra"
MEMTOTAL_KB = 4050944          # 3956 MiB: lo que dicen tegrastats (…/3956MB) y el zram de fábrica (4 × 506,368 kB = 1978 MiB)
ZRAM_KB = 506368
EPOCH0 = 1797150000.0          # una hora de muestra (diciembre de 2026)
MUESTRA = "MUESTRA del kit"

spec = importlib.util.spec_from_file_location("registrar", KIT / "jetson" / "registrar.py")
registrar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(registrar)


def fecha(seg: float) -> str:
    from datetime import datetime, timedelta, timezone
    return (datetime(2026, 12, 12, 10, 0, 0, tzinfo=timezone(timedelta(hours=-6))) + timedelta(seconds=seg)).isoformat()


def g(x: float) -> str:
    """Como tegrastats escribe las temperaturas: 27 o 24.5 (pasos de 0.5)."""
    x = round(x * 2) / 2
    return f"{x:g}"


def tegra(ram, cpus, gr3d, gr3d_mhz, t, pin, pin_avg, pgpu, pgpu_avg, pcpu, pcpu_avg, swap=0, emc=8, vic=0) -> str:
    """Una línea de tegrastats de la Nano (forma de b4-hechos.md §1: L4T 32.5, como root)."""
    cpu = ",".join("off" if c is None else f"{c[0]}%@{c[1]}" for c in cpus)
    return (f"RAM {ram}/3956MB (lfb {max(1, 160 - ram // 20)}x4MB) SWAP {swap}/1978MB (cached 0MB) IRAM 0/252kB(lfb 252kB) "
            f"CPU [{cpu}] EMC_FREQ {emc}%@1600 GR3D_FREQ {gr3d}%@{gr3d_mhz} VIC_FREQ {vic}%@627 APE 25 "
            f"PLL@{g(t - 1.5)}C CPU@{g(t)}C PMIC@100C GPU@{g(t + 0.5)}C AO@{g(t + 5.5)}C thermal@{(t + t + 0.5) / 2:.2f}C "
            f"POM_5V_IN {pin}/{pin_avg} POM_5V_GPU {pgpu}/{pgpu_avg} POM_5V_CPU {pcpu}/{pcpu_avg}")


def meta_registro(etiqueta: str, epoch: float, modo: int, fan: str) -> list[str]:
    return [f"# {registrar.VERSION} | etiqueta {etiqueta} | {MUESTRA} | {fecha(epoch - EPOCH0)} | host {HOST}",
            f"# inicio_epoch {epoch:.3f}", "# intervalo_ms 1000",
            f"# nvpmodel {'MAXN' if modo == 0 else '5W'} ({modo})", f"# fan_target_pwm {fan}", f"# kernel {KERNEL}", f"# l4t {L4T}",
            f"# cpu_max_khz {1479000 if modo == 0 else 921600}", f"# gpu_max_hz {921600000 if modo == 0 else 614400000}"]


def escribir_registro(base: Path, encabezado: list[str], filas: list[tuple], motivo: str, quitar_crudo: bool = False) -> None:
    """Con la clase Parte de registrar.py: filas = [(t, línea de tegrastats, topes)]."""
    p = registrar.Parte(str(base), 1, encabezado)
    for t, linea, tope in filas:
        p.escribir(t, linea, tope)
    p.cerrar(motivo)
    if quitar_crudo:
        Path(p.crudo_ruta).unlink()


# ---------------------------------------------------------------- el registrador: 30 s de prueba en reposo con algo de carga
def registrar_prueba(r: random.Random) -> None:
    filas = []
    for i in range(30):
        carga = 10 <= i < 20                       # a la mitad, la persona corrió algo (la página: un python3 -c que calcula)
        cpus = [((60 if carga else 4) + r.randint(0, 8), 1479 if carga else 102 + 102 * r.randint(0, 3)) for _ in range(4)]
        t = 38.0 + (3 if carga else 0) + r.random()
        filas.append((i * 1.0 + (0.1 if i % 7 == 6 else 0.0),
                      tegra(700 + r.randint(0, 6) + (40 if carga else 0), cpus, 0, 76, t, 2100 + (1300 if carga else 0) + r.randint(0, 60),
                            2150 + (400 if i > 10 else 0), 0, 0, 160 + (900 if carga else 0), 180 + (250 if i > 10 else 0)),
                      {"cpu_max_mhz": 1479.0, "gpu_max_mhz": 921.6}))
    escribir_registro(LAB / "registrar-prueba", meta_registro("prueba", EPOCH0, 0, "0"), filas, "segundos")
    # La variante sin flush: un kill -9 a los 18 s con el registrador sin flush() → el archivo se queda en el último bloque que
    # Python sí bajó (4 KB): la mitad de las filas y una cortada a la mitad, sin «# fin».
    txt = (LAB / "registrar-prueba.csv").read_text()
    corte = txt.index("\n", txt.index("\n11.0,")) + 37
    (VAR / "registrar-prueba-sin-flush.csv").write_text(txt[:corte])


# ---------------------------------------------------------------- escalones
def meminfo(avail: float, extra_cache: float, nvmap: float, swapfree_kb: int = 4 * ZRAM_KB) -> list[str]:
    """/proc/meminfo de la Nano (kernel 4.9 de L4T 32.7.1, con NvMapMemFree/NvMapMemUsed). El orden de las líneas y CmaTotal
    son [por verificar]."""
    a = int(avail * 1024)
    cached = int((560 + extra_cache) * 1024)
    free = a - cached - 40 * 1024 - 28 * 1024 + 50 * 1024
    v = [("MemTotal", MEMTOTAL_KB), ("MemFree", free), ("MemAvailable", a), ("Buffers", 40 * 1024), ("Cached", cached),
         ("SwapCached", 0), ("Active", 980000), ("Inactive", 420000), ("Active(anon)", 610000), ("Inactive(anon)", 18000),
         ("Active(file)", 370000), ("Inactive(file)", 402000), ("Unevictable", 0), ("Mlocked", 0), ("SwapTotal", 4 * ZRAM_KB),
         ("SwapFree", swapfree_kb), ("Dirty", 64), ("Writeback", 0), ("AnonPages", 628000), ("Mapped", 190000), ("Shmem", 18000),
         ("Slab", 98000), ("SReclaimable", 41000), ("SUnreclaim", 57000), ("KernelStack", 7600), ("PageTables", 9800),
         ("NFS_Unstable", 0), ("Bounce", 0), ("WritebackTmp", 0), ("CommitLimit", 4050944), ("Committed_AS", 2300000),
         ("VmallocTotal", 263061440), ("VmallocUsed", 0), ("VmallocChunk", 0), ("AnonHugePages", 0), ("ShmemHugePages", 0),
         ("ShmemPmdMapped", 0), ("NvMapMemFree", 18000), ("NvMapMemUsed", int(nvmap * 1024)), ("CmaTotal", 475136), ("CmaFree", 413000)]
    out = [f"meminfo {k + ':':<16}{n:>8} kB" for k, n in v]
    out += [f"meminfo {k + ':':<16}{n:>8}" for k, n in (("HugePages_Total", 0), ("HugePages_Free", 0), ("HugePages_Rsvd", 0), ("HugePages_Surp", 0))]
    return out + [f"meminfo {'Hugepagesize:':<16}{2048:>8} kB"]


CADENA = ("nvarguscamerasrc sensor-id=0 ! video/x-raw(memory:NVMM), width=1280, height=720, framerate=30/1, format=NV12 ! "
          "nvvidconv flip-method=0 interpolation-method=1 left=325 top=45 right=955 bottom=675 ! video/x-raw, width=224, height=224, "
          "format=BGRx ! videoconvert ! video/x-raw, format=BGR ! fakesink sync=false")


def nvmap_lineas(clientes: list[tuple]) -> list[str]:
    """/sys/kernel/debug/nvmap/iovmm/clients (con sudo): «CLIENT PROCESS PID SIZE», una fila por cliente y el total (KiB, con K)."""
    out = [f"nvmap {'CLIENT':<18} {'PROCESS':>18} {'PID':>8} {'SIZE':>11}"]
    out += [f"nvmap {'user':<18} {n:>18} {pid:>8} {kb:>10}K" for n, pid, kb in clientes]
    return out + [f"nvmap {'total':<18} {'':>18} {'':>8} {sum(kb for _, _, kb in clientes):>10}K"]


def escalones(d3: dict, r: random.Random, *, medida="MemAvailable", target="multi-user.target", escritorio_mb=0.0) -> str:
    MED = {"reposo": 3245.0, "gstreamer": 3117.2, "cuda": 2961.4, "engine": 2341.0, "pipeline": 2215.3}
    NV = {"reposo": 18.2, "gstreamer": 92.6, "cuda": 120.4, "engine": 205.8, "pipeline": 214.1}
    TG = {"reposo": 712, "gstreamer": 840, "cuda": 995, "engine": 1616, "pipeline": 1742}
    CACHE = {"reposo": 0, "gstreamer": 6, "cuda": 14, "engine": 22, "pipeline": 30}
    RSS = {"reposo": [("nvargus-daemon", 4410, 61240)],
           "gstreamer": [("gst-launch-1.0", 5122, 38712), ("nvargus-daemon", 4410, 142880)],
           "cuda": [("gst-launch-1.0", 5122, 38980), ("nvargus-daemon", 4410, 143020), ("python3:cuda_ctx.py", 5160, 155904)],
           "engine": [("gst-launch-1.0", 5122, 39004), ("nvargus-daemon", 4410, 143020), ("python3:cuda_ctx.py", 5160, 627312)],
           "pipeline": [("nvargus-daemon", 4410, 143300), ("python3:camara.py", 5214, 671436)]}
    NVC = {"reposo": [("nvargus-daemon", 4410, 76)], "gstreamer": [("nvargus-daemon", 4410, 76), ("gst-launch-1.0", 5122, 76020)],
           "cuda": [("nvargus-daemon", 4410, 76), ("gst-launch-1.0", 5122, 76020), ("python3", 5160, 28160)],
           "engine": [("nvargus-daemon", 4410, 76), ("gst-launch-1.0", 5122, 76020), ("python3", 5160, 115300)],
           "pipeline": [("nvargus-daemon", 4410, 76), ("python3", 5214, 201930)]}
    DET = {"reposo": ["nada del Dojo corriendo"], "gstreamer": ["gst-launch-1.0 -e " + CADENA], "cuda": ["cuda_ctx.py: listo cuda 1730"],
           "engine": ["cuda_ctx.py: listo engine 49208516 6840"],
           "pipeline": ["camara.py --fuente camara --pre vic --orden Milk --segundos 40 --salida /home/dojo/dojo/memoria/capturas/escalones-camara.txt",
                        "medido a los 20 s de su primer cuadro"]}
    s = [f"# escalones | escalones.py v1 | {MUESTRA} | {fecha(3600)} | host {HOST}", "", "### sistema", f"medida {medida}",
         f"default_target {target}", "nvpmodel MAXN (0)", f"l4t {L4T}", f"kernel {KERNEL}", "drop_caches si", "sudo si", "falso no",
         f"pre {d3['pre']}", "engine /home/dojo/dojo/motores/resnet50-fp16.engine", "engine_bytes 49208516",
         f"engine_sha256 {d3['engine_sha256']}", f"decision_engine_sha256 {d3['engine_sha256']}", "asentar_s 3", "lecturas 5"]
    res = []
    for k in ("reposo", "gstreamer", "cuda", "engine", "pipeline"):
        avail = MED[k] - escritorio_mb
        lect = [int(avail * 1024) + r.randint(-900, 900) for _ in range(5)]
        if medida == "MemFree":   # MemFree no cuenta la page cache: sale cientos de MiB más bajo, y la page cache crece al leer archivos
            lect = [x - (560 + CACHE[k] * 6) * 1024 for x in lect]
        media = round(sum(lect) / len(lect) / 1024, 1)
        res.append(f"{k} {media:.1f}")
        cpus = [(r.randint(2, 9), 102 * r.randint(1, 4)) for _ in range(4)] if k == "reposo" else [(r.randint(12, 48), 1479) for _ in range(4)]
        gr = (0, 76) if k in ("reposo", "gstreamer", "cuda") else (r.randint(0, 3) if k == "engine" else r.randint(86, 95), 921)
        s += [f"### escalon {k}", *[f"detalle {d}" for d in DET[k]], "lecturas_kb " + " ".join(map(str, lect)), f"media_mb {media:.1f}",
              *meminfo(avail, CACHE[k], NV[k]),
              "tegrastats " + tegra(TG[k] + int(escritorio_mb), cpus, gr[0], gr[1], 39.0 + list(MED).index(k) * 0.5,
                                    2300 + (3900 if k == "pipeline" else 300 * list(MED).index(k)), 2400, 0 if gr[0] == 0 else 2650, 300,
                                    300, 320, vic=21 if k in ("gstreamer", "pipeline") else 0),
              *[f"rss {n} {pid} {kb}" for n, pid, kb in RSS[k] + ([("Xorg", 3021, 98000)] if escritorio_mb else [])],
              *nvmap_lineas(NVC[k])]
        if k == "pipeline":
            s += ["camara cuadros 1121", "camara segundos 40.02", "camara fps_punta 28.01", "camara espera_ms_media 0.82",
                  "camara pre_ms_media 2.91", "camara inf_ms_media 31.35", "camara pos_ms_media 0.45", "camara total_ms_media 34.71",
                  "camara veredictos ok=1117 no=0 dudoso=4", "camara interrumpido no"]
    s += ["### resumen", "escalon media_mb", *res, "### fin"]
    return "\n".join(s) + "\n"


# ---------------------------------------------------------------- presión
K_ZRAM = 0.52    # RAM por MiB guardado en zram con páginas mitad al azar y mitad en ceros (lzo ≈ 2:1 más las tablas): supuesto


def presion(config: str, r: random.Random) -> str:
    """La pipeline corre (≈ 2,215 MiB libres); se piden 3,000 MiB en trozos de 64, páginas que se comprimen 2:1.
    La guarda es la de presion.py: MemAvailable + el swap libre, el de zram × (1 − K_ZRAM), porque zram vive en la misma RAM.
    Cuando la RAM se acaba, MemAvailable ya no baja de ≈ 230–290 (el kernel saca páginas a swap para no quedarse sin nada):
    con zram, cada trozo de 64 MiB saca ≈ 64 / (1 − K) a zram, que siguen en la RAM comprimidas; con el archivo, 64 a la
    microSD. MemAvailable nunca es negativo (el kernel lo recorta en 0)."""
    swap_kb = {"zram": 4 * ZRAM_KB, "archivo": 2048 * 1024, "sin-swap": 0}[config]
    swaps = {"zram": [f"/dev/zram{i}                              partition\t{ZRAM_KB}\t0\t5" for i in range(4)],
             "archivo": ["/var/dojo-swapfile                      file\t\t2097148\t0\t0"], "sin-swap": []}[config]
    avail, swapfree = 2215.0 - r.uniform(0, 8), swap_kb / 1024
    reserva, paso, pedidos, n, t = 300, 64, 0, 0, 0.0
    pin = pout = 0
    escrito = 0.0
    trozos = ["n,t_s,mb,ms,memavailable_mb,swapfree_mb,pswpin,pswpout,escrito_mb"]
    motivo = None
    k = K_ZRAM if config == "zram" else 0.0
    while pedidos + paso <= 3000:
        disp = avail + swapfree * (1 - k)
        if disp - paso < reserva:
            zram = f", el de zram × {1 - k:.2f}" if config == "zram" else ""
            motivo = (f"guarda: quedan {disp:.0f} MiB (MemAvailable + el swap libre{zram}); otro trozo de {paso} dejaría menos de la "
                      f"reserva de {reserva} MiB")
            break
        n += 1
        pedidos += paso
        if avail - paso > 260:               # todavía cabe en RAM: tocar 64 MiB ≈ 40 ms
            avail -= paso + r.uniform(-1.5, 1.5)
            ms = 38 + r.uniform(0, 9)
        elif config == "zram":               # para hacer lugar a 64 MiB nuevos, el kernel saca 64 / (1 − K) a zram (que siguen en
            fuera = paso / (1 - k)           # la RAM, comprimidas a K): ≈ 133 MiB de swap por trozo; MemAvailable se queda abajo
            swapfree -= fuera
            avail = min(290.0, max(230.0, avail + r.uniform(-12, 8)))
            pout += int(fuera * 256)
            pin += r.randint(0, 300)
            ms = 150 + r.uniform(0, 80)
        elif config == "archivo":            # salen 64 MiB a la microSD: ≈ 2–8 MB/s de escritura aleatoria
            swapfree -= paso
            avail = max(230.0, avail - r.uniform(0, 2))
            pout += paso * 256
            pin += r.randint(200, 2400)
            escrito += paso * 1.048576 + r.uniform(0, 3)
            ms = 9000 + r.uniform(0, 14000)
        else:
            avail -= paso
            ms = 45
        t += ms / 1000 + 0.01
        trozos.append(f"{n},{t:.2f},{pedidos},{ms:.1f},{avail:.0f},{swapfree:.0f},{pin},{pout},{escrito + r.uniform(0, 0.4):.1f}")
    motivo = motivo or f"completo: {pedidos} MiB en trozos de {paso} (lo más cerca de 3000 sin pasarse)"
    fps_d = {"zram": 26.9, "archivo": 9.4, "sin-swap": 27.8}[config]
    p99 = {"zram": 61.8, "archivo": 1890.0, "sin-swap": 40.1}[config]
    antes = [f"swaps Filename\t\t\t\tType\t\tSize\tUsed\tPriority", *[f"swaps {l}" for l in swaps],
             f"config_vista {'zram' if config == 'zram' else ('archivo' if config == 'archivo' else 'sin-swap')}", "swappiness 60",
             "memavailable_mb 2215", f"swapfree_mb {swap_kb // 1024}", f"swaptotal_mb {swap_kb // 1024}", "cgroup_disponible_mb ",
             f"reserva_mb {reserva}", f"zram_ram_por_mib {0.6:.2f}", "disco mmcblk0 ok", "oom_score_adj 1000 (esta prueba es la primera que el OOM killer mataría)"]
    s = [f"# presion | presion.py v1 | config {config} | pide 3000 MB | paso 64 MB | {MUESTRA} | {fecha(7200)} | host {HOST}", "",
         "### antes", *antes, "### trozos", *trozos, "### alto", f"motivo {motivo}", f"pedidos_mb {pedidos}", "### despues",
         f"memavailable_mb {2208 if config != 'archivo' else 1460}", f"swapfree_mb {int(swap_kb / 1024 - (pout / 256 if config == 'archivo' else 0) * 0.62)}",
         f"pswpin_total {pin + (180000 if config == 'archivo' else 1200 if config == 'zram' else 0)}", f"pswpout_total {pout}",
         f"escrito_mb_total {escrito + (1.8 if config != 'archivo' else 6.2):.1f}", "### camara", f"captura presion-{config}-camara.txt",
         "presion_desde_s 20.0", f"presion_hasta_s {20 + t + 10:.1f}", f"fps_antes {28.1 + r.uniform(-0.1, 0.1):.2f}", f"fps_durante {fps_d}",
         f"fps_despues {28.0 + r.uniform(-0.1, 0.1) - (3.1 if config == 'archivo' else 0):.2f}", f"total_ms_p99_durante {p99}", "### fin"]
    return "\n".join(s) + "\n"


def swap_ver(*, archivo_prendido=False, fstab=False) -> str:
    sw = [f"/dev/zram{i}                              partition\t{ZRAM_KB}\t0\t5" for i in range(4)]
    if archivo_prendido:
        sw.append("/var/dojo-swapfile                      file\t\t2097148\t1024\t0")
    total = 1978 + (2048 if archivo_prendido else 0)
    s = [f"# swap-ver | swap.sh v1 | {MUESTRA} | {fecha(9000)} | host {HOST}", "", "### swapon",
         "Filename\t\t\t\tType\t\tSize\tUsed\tPriority", *sw, "### zram",
         *[f"zram{i} disksize {ZRAM_KB * 1024} comp_algorithm [lzo] lz4 mm_stat 4096 74 12288 0 12288 0 0" for i in range(4)],
         "### swappiness", "60", "### free",
         "              total        used        free      shared  buff/cache   available",
         "Mem:           3956         641        2671          17         643        3249",
         f"Swap:          {total:>4}           1        {total - 1:>4}", "### fstab",
         ("13:/var/dojo-swapfile none swap sw 0 0" if fstab else "(nada de swap en /etc/fstab)"), "### servicio",
         "nvzramconfig enabled enabled active inactive", "### archivo",
         ("-rw------- 1 root root 2147483648 dic 12 12:31 /var/dojo-swapfile" if archivo_prendido or fstab else "(no existe /var/dojo-swapfile)"),
         "### fin"]
    return "\n".join(s) + "\n"


# ---------------------------------------------------------------- sostenido
CORR = {  # modo, ventilador, clocks, T al empezar, T de reposo, meseta (°C de CPU), tau (s), FPS, mW con carga, mW por °C (fuga)
    "m0-ven": (0, "si", False, 36.5, 37.0, 52.0, 90, 28.2, 7350, 8),
    "m0-sin": (0, "no", False, 41.0, 41.5, 92.0, 480, 28.2, 7350, 8),
    "m1-ven": (1, "si", False, 35.5, 36.0, 43.0, 90, 18.8, 4560, 4),
    "m1-sin": (1, "no", False, 40.0, 40.5, 59.0, 200, 18.8, 4560, 4),
    "m0-ven-clocks": (0, "si", True, 36.0, 37.5, 55.0, 90, 28.4, 7720, 8),
}


def sostenido(etq: str, d3: dict, r: random.Random, *, caliente: float | None = None) -> tuple[str, list[str]]:
    """La captura de sostenido.sh y su CSV (hecho con registrar.py). 60 s de reposo y 600 s de cámara con la orden Milk."""
    modo, ven, clocks, t_emp, t_rep, meseta, tau, fps, mw, fuga = CORR[etq]
    if caliente is not None:
        t_emp, t_rep = caliente, caliente + 0.5
    epoch = EPOCH0 + 20000 + 4000 * list(CORR).index(etq)
    cam0 = 61.3                                     # el primer cuadro: 60 s de reposo y ≈ 1.3 s de arranque de camara.py
    seg = 600
    cmax, gmax = (1479, 921) if modo == 0 else (921, 614)
    filas, temps = [], []
    for i in range(int(cam0 + seg + 1)):
        t = i * 1.0 + (0.1 if i % 9 == 8 else 0.0)
        carga = cam0 <= t < cam0 + seg
        if not carga and t < cam0:
            temp = t_rep - 0.5 + 0.5 * t / cam0
        else:
            tc = min(t, cam0 + seg) - cam0
            temp = meseta - (meseta - t_rep) * math.exp(-tc / tau)
        temp += r.uniform(-0.25, 0.25)
        temps.append(temp)
        if carga:
            cpus = [(r.randint(38, 62), cmax if not clocks else cmax) for _ in range(2)] + \
                   ([(r.randint(20, 40), cmax) for _ in range(2)] if modo == 0 else [None, None])
            gr = (r.randint(86, 95) if modo == 0 else r.randint(94, 99), gmax)
            pin = int(mw + fuga * (temp - 45) + r.randint(-120, 120))
        else:
            cpus = [(r.randint(2, 8), 102 * r.randint(1, 4)) for _ in range(2)] + ([(r.randint(0, 5), 102 * r.randint(1, 4)) for _ in range(2)]
                                                                                    if modo == 0 else [None, None])
            gr = (0, 76 if not clocks else gmax)
            if clocks:
                cpus = [(c[0], cmax) if c else None for c in cpus]
            pin = 1900 + (450 if clocks else 0) + r.randint(-40, 40)
        pgpu = int(pin * (0.38 if carga else 0.02))
        pcpu = int(pin * (0.2 if carga else 0.08))
        filas.append((t, tegra(1655 + r.randint(0, 25) if carga else 705 + r.randint(0, 6), cpus, gr[0], gr[1], temp, pin, pin - 60, pgpu,
                               pgpu - 20, pcpu, pcpu - 10, vic=21 if carga else 0),
                      {"cpu_max_mhz": 1479.0 if modo == 0 else 921.6, "gpu_max_mhz": 921.6 if modo == 0 else 614.4}))
    with tempfile.TemporaryDirectory() as tmp:
        escribir_registro(Path(tmp) / "x", meta_registro(f"sostenido-{etq}", epoch, modo, "255" if ven == "si" else "0"), filas,
                          "SIGTERM", quitar_crudo=True)
        csv_lineas = (Path(tmp) / "x.csv").read_text().splitlines()
    # por segundo: cuadros enteros alrededor de los FPS de la corrida
    por_seg, acum = [], 0.0
    for s in range(seg):
        acum += fps + r.uniform(-0.15, 0.15)
        n = int(acum)
        acum -= n
        inf = (31.3 if modo == 0 else 46.9) + r.uniform(-0.4, 0.4)
        por_seg.append(f"{s},{n},{inf:.2f},{inf + 3.4 + r.uniform(-0.2, 0.2):.2f}")
    cuadros = sum(int(x.split(",")[1]) for x in por_seg)
    tmax = max(temps)
    lab = f"m{modo}-{'ven' if ven == 'si' else 'sin'}{'-clocks' if clocks else ''}"
    conf = "/home/dojo/dojo/memoria/clocks-antes.conf"
    fan = "/sys/devices/pwm-fan"
    cambios = [f"sudo sh -c echo 0 > {fan}/temp_control", f"sudo sh -c echo 255 > {fan}/target_pwm"]
    if clocks:
        cambios = [f"sudo rm -f {conf}", f"sudo jetson_clocks --store {conf}"] + cambios
    cambios += [f"sudo nvpmodel -m {modo}"] + (["sudo jetson_clocks"] if clocks else []) + \
               [f"sudo sh -c echo 0 > {fan}/temp_control", f"sudo sh -c echo {255 if ven == 'si' else 0} > {fan}/target_pwm"]
    cambios += ([f"sudo jetson_clocks --restore {conf}"] if clocks else []) + ["sudo nvpmodel -m 0", f"sudo sh -c echo 0 > {fan}/target_pwm",
                                                                               f"sudo sh -c echo 1 > {fan}/temp_control", "sudo dmesg"]
    espero = 0 if t_emp < 45 or caliente is not None else 120   # con --sin-esperar no espera
    alarmas = ["[ 4821.337102] tegra210-emc 7001b000.external-memory-controller: Enabling 2x refresh."] if tmax - 1.5 >= 70 else ["(ninguna)"]
    s = [f"# sostenido | sostenido.sh v1 | {lab} | modo {modo} | ventilador {ven} | clocks {'si' if clocks else 'no'} | 10 min | {MUESTRA} | "
         f"{fecha(epoch - EPOCH0 + 700)} | host {HOST}", "",
         "### antes", "nvpmodel NVPM WARN: fan mode is not set! NV Power Mode: MAXN 0", "fan_target_pwm 0", "fan_temp_control 1", "dmesg_lineas 1187",
         "### config", f"etiqueta {lab}", f"modo {modo}", f"ventilador {ven}", f"clocks {'si' if clocks else 'no'}", "minutos 10", "segundos 600",
         f"pre {d3['pre']}", f"engine_sha256 {d3['engine_sha256']}", "temp_abortar 95", "temp_inicio_max 45", "reposo_s 60", "simulado no",
         "### enfriar", f"espero_s {espero}", f"temp_al_empezar {t_emp:.1f}", "esperar " + ("si" if caliente is None else "no (--sin-esperar)"),
         "### reposo", f"temp_inicio {t_rep + 0.5:.1f}",
         "### camara", f"inicio_epoch {epoch + cam0:.9f}", f"cuadros {cuadros}", "segundos 600.02", f"fps_punta {cuadros / 600.02:.2f}",
         "espera_ms_media 0.81", "pre_ms_media 2.92", f"inf_ms_media {31.3 if modo == 0 else 46.9}", "pos_ms_media 0.46",
         f"total_ms_media {34.7 if modo == 0 else 50.3}", f"veredictos ok={cuadros - 4} no=0 dudoso=4", "interrumpido no",
         "### por-segundo", "s,cuadros,inf_ms_media,total_ms_media", *por_seg,
         "### vigilancia", f"temp_max_vista {round(tmax + 0.5, 1)}", "abortada no", "etapa fin", "restaurado si",
         "### alarmas", *alarmas,
         "### registro", f"csv sostenido-{lab}.csv", f"filas {len(filas)}", f"inicio_epoch {epoch:.3f}",
         "### despues", "nvpmodel NVPM WARN: fan mode is not set! NV Power Mode: MAXN 0", "fan_target_pwm 0", "fan_temp_control 1",
         "### cambios", *cambios, "### fin"]
    return "\n".join(s) + "\n", csv_lineas


def prediccion() -> dict:
    return {"esquema": "borde/memoria-prediccion v1", "muestra": True, "unidad": "MiB",
            "nota": "MUESTRA del kit: la predicción del laboratorio, hecha antes de medir con las fuentes de la página",
            "partidas": {"sistema": 700, "gstreamer": 100, "cuda": 250, "bibliotecas": 600, "engine": 50, "resto_pipeline": 150},
            "fuentes": {"sistema": "estación 1: la Jetson sin escritorio (≈ 650–700 MiB usados en reposo)",
                        "gstreamer": "[supuesto] la cámara y sus búferes NVMM; nvargus-daemon crece al abrirla",
                        "cuda": "[sin fuente] el contexto de CUDA solo: no hay cifra publicada para la Nano; se mide",
                        "bibliotecas": "NVIDIA (foro): cargar cuBLAS/cuDNN/TensorRT en la Nano cuesta 600–800 MiB",
                        "engine": "el archivo del engine FP16 de la estación 2: 49,208,516 B ≈ 47 MiB",
                        "resto_pipeline": "[supuesto] Python, numpy, OpenCV y los cuadros en cola de camara.py"}}


def decision_b3() -> dict:
    """La decisión de la estación 3: su solución con sus muestras, en una carpeta temporal."""
    b3, b3s = SOL.parent / "borde-camara", SOL.parent / "borde-camara-solucion"
    with tempfile.TemporaryDirectory() as tmp:
        k = Path(tmp) / "k"
        shutil.copytree(b3, k, ignore=shutil.ignore_patterns(".taller", "__pycache__", ".respaldo", "pipeline", "banda.mp4", "cuadros"))
        shutil.copytree(b3s / "pipeline", k / "pipeline")
        for s in ("tiempos", "veredictos", "presupuesto"):
            subprocess.run([sys.executable, f"pipeline/{s}.py"], cwd=k, check=True, capture_output=True, text=True)
        return json.loads((k / "decision.json").read_text())


def main() -> None:
    r = random.Random(4)
    for d in (LAB, VAR):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    (LAB / "estacion3").mkdir()
    d3 = decision_b3()
    (LAB / "estacion3" / "decision.json").write_text(json.dumps(d3, ensure_ascii=False, indent=2) + "\n")
    (LAB / "prediccion.json").write_text(json.dumps(prediccion(), ensure_ascii=False, indent=2) + "\n")
    registrar_prueba(r)
    (LAB / "escalones.txt").write_text(escalones(d3, random.Random(41)))
    (VAR / "escalones-memfree.txt").write_text(escalones(d3, random.Random(41), medida="MemFree"))
    (VAR / "escalones-escritorio.txt").write_text(escalones(d3, random.Random(41), target="graphical.target", escritorio_mb=812.0))
    for c in ("zram", "archivo", "sin-swap"):
        (LAB / f"presion-{c}.txt").write_text(presion(c, random.Random(len(c))))
    (LAB / "swap-ver.txt").write_text(swap_ver())
    (VAR / "swap-ver-olvido.txt").write_text(swap_ver(archivo_prendido=True))
    (VAR / "swap-ver-fstab.txt").write_text(swap_ver(fstab=True))
    for etq in CORR:
        txt, csv_l = sostenido(etq, d3, random.Random(etq))
        (LAB / f"sostenido-{etq}.txt").write_text(txt)
        (LAB / f"sostenido-{etq}.csv").write_text("\n".join(csv_l) + "\n")
    txt, csv_l = sostenido("m1-sin", d3, random.Random("m1-sin"), caliente=58.5)
    (VAR / "sostenido-m1-sin-caliente.txt").write_text(txt)
    (VAR / "sostenido-m1-sin-caliente.csv").write_text("\n".join(csv_l) + "\n")
    # preparar.txt: la forma de jetson/preparar.sh con todo en orden
    (LAB / "preparar.txt").write_text(preparar(d3))
    # entrada/ = el laboratorio (como el kit recién descomprimido)
    ent = KIT / "entrada"
    for p in list(ent.glob("*.txt")) + list(ent.glob("*.csv")) + [ent / "prediccion.json"]:
        p.unlink(missing_ok=True)
    shutil.rmtree(ent / "anteriores", ignore_errors=True)
    for p in LAB.iterdir():
        if p.is_file():
            shutil.copy2(p, ent / p.name)
    (ent / "estacion3").mkdir(exist_ok=True)
    shutil.copy2(LAB / "estacion3" / "decision.json", ent / "estacion3" / "decision.json")
    print(f"✓ {len(list(LAB.rglob('*.*')))} muestras en laboratorio/, {len(list(VAR.iterdir()))} variantes, copiadas a entrada/")


def preparar(d3: dict) -> str:
    ok = [f"✓ estación 3: ~/dojo/camara/{f}" for f in ("camara.py", "gst.py", "captura.py", "motor.py", "preprocess.py", "decision.json", "caso.env")]
    s = [f"# preparar | preparar.sh v1 | {MUESTRA} | {fecha(600)} | host {HOST}", "", "### revisar", *ok,
         "✓ labels.json en ~/dojo/modelo/", f"✓ decision.json de la estación 3: pre {d3['pre']} (MUESTRA del kit: trae la tuya)",
         "✓ engine /home/dojo/dojo/motores/resnet50-fp16.engine: el de la decisión de la estación 3",
         *[f"✓ comando {c}" for c in ("tegrastats", "nvpmodel", "jetson_clocks", "gst-launch-1.0", "free", "swapon")],
         "✓ Python 3.6.9", "· nvpmodel -q: NVPM WARN: fan mode is not set! NV Power Mode: MAXN 0 ",
         "✓ ventilador PWM: /sys/devices/pwm-fan/target_pwm = 0 · temp_control = 1",
         "· zona thermal_zone0: AO-therm 41.5 °C", "· zona thermal_zone1: CPU-therm 36.5 °C", "· zona thermal_zone2: GPU-therm 37.0 °C",
         "· zona thermal_zone3: PLL-therm 35.0 °C", "· zona thermal_zone4: PMIC-Die 100.0 °C", "· zona thermal_zone5: thermal-fan-est 36.8 °C",
         f"· swap: " + "".join(f"/dev/zram{i} {ZRAM_KB} kB prio 5; " for i in range(4)),
         "· swappiness 60 · MemAvailable 3249 MiB", "✓ arranca sin escritorio (multi-user.target)",
         "✓ 41873 MB libres en /var (el archivo de swap de la prueba pide 2 GB + 1 GB de holgura)", "✓ la cámara está libre",
         "· sudo pide contraseña: los pasos con sudo van con «ssh -t» (te la pide una vez)", "✓ lista para la estación 4", "### fin"]
    return "\n".join(s) + "\n"


if __name__ == "__main__":
    main()
