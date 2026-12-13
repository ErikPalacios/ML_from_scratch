#!/usr/bin/env python3
"""Mira la memoria mientras corre la banda, cada segundo, hasta que lo detienen (SIGTERM o Ctrl+C), y entonces escribe el resumen.
Python 3.6, sin paquetes. Lo usan correr.sh y sobrecosto.sh; no hace falta llamarlo a mano.

    python3 muestrear.py --salida /tmp/mem.txt [--contenedor <id>] [--cada 1]

- MemAvailable y NvMapMemUsed de /proc/meminfo (de toda la Jetson; NvMapMemUsed = lo que tiene pedido la GPU por nvmap: el
  engine, sus activaciones y los búferes de la cámara, estación 4).
- Con --contenedor: lo que el cgroup de memoria del contenedor dice que usa (docker run --memory pone su límite). En JetPack 4
  (kernel 4.9, cgroup v1): /sys/fs/cgroup/memory/docker/<id>/memory.usage_in_bytes y memory.max_usage_in_bytes (el pico).
  [por medir] La memoria de nvmap probablemente NO cuenta contra ese cgroup (el kernel de L4T no la carga): por eso se miran las
  dos, y la diferencia es la lección.
"""
import argparse
import os
import signal
import sys
import time

CGROUP_V1 = ("/sys/fs/cgroup/memory/docker/{id}", "/sys/fs/cgroup/memory/system.slice/docker-{id}.scope")
CGROUP_V2 = ("/sys/fs/cgroup/system.slice/docker-{id}.scope", "/sys/fs/cgroup/docker/{id}")


def meminfo():
    out = {}
    try:
        with open("/proc/meminfo") as f:
            for l in f:
                k, v = l.split(":", 1)
                out[k] = int(v.split()[0]) // 1024
    except (OSError, ValueError):
        pass
    return out


def leer_int(ruta):
    try:
        with open(ruta) as f:
            t = f.read().strip()
        return None if t == "max" else int(t)
    except (OSError, ValueError):
        return None


def carpeta_cgroup(cid, forzada):
    if forzada:
        return forzada
    if not cid:
        return None
    for patron in CGROUP_V1 + CGROUP_V2:
        d = patron.format(id=cid)
        if os.path.isdir(d):
            return d
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    ap.add_argument("--contenedor", default="")
    ap.add_argument("--cgroup", default="", help="la carpeta del cgroup (para probar)")
    ap.add_argument("--cada", type=float, default=1.0)
    a = ap.parse_args()
    seguir = [True]

    def parar(*_):
        seguir[0] = False

    signal.signal(signal.SIGTERM, parar)
    signal.signal(signal.SIGINT, parar)
    n, disp_min, nvmap_max, uso_max, pico, limite, carpeta = 0, None, None, None, None, None, None
    while seguir[0]:
        m = meminfo()
        if "MemAvailable" in m:
            disp_min = m["MemAvailable"] if disp_min is None else min(disp_min, m["MemAvailable"])
        if "NvMapMemUsed" in m:
            nvmap_max = m["NvMapMemUsed"] if nvmap_max is None else max(nvmap_max, m["NvMapMemUsed"])
        carpeta = carpeta or carpeta_cgroup(a.contenedor, a.cgroup)
        if carpeta:
            uso = leer_int(os.path.join(carpeta, "memory.usage_in_bytes"))
            if uso is None:
                uso = leer_int(os.path.join(carpeta, "memory.current"))
            p = leer_int(os.path.join(carpeta, "memory.max_usage_in_bytes"))
            if p is None:
                p = leer_int(os.path.join(carpeta, "memory.peak"))
            lim = leer_int(os.path.join(carpeta, "memory.limit_in_bytes"))
            if lim is None:
                lim = leer_int(os.path.join(carpeta, "memory.max"))
            if uso is not None:
                uso_max = uso if uso_max is None else max(uso_max, uso)
            if p is not None:
                pico = p if pico is None else max(pico, p)
            if lim is not None and lim < (1 << 60):
                limite = lim
        n += 1
        time.sleep(a.cada)
    mb = lambda b: "?" if b is None else str(b // (1 << 20))
    lineas = ["muestras {}".format(n),
              "memavailable_min_mb {}".format("?" if disp_min is None else disp_min),
              "nvmap_max_mb {}".format("?" if nvmap_max is None else nvmap_max),
              "cgroup {}".format(carpeta or ("no lo encontré" if a.contenedor else "(sin contenedor)")),
              "cgroup_uso_max_mb {}".format(mb(uso_max)),
              "cgroup_pico_mb {}".format(mb(pico if pico is not None else uso_max)),
              "cgroup_limite_mb {}".format(mb(limite) if limite is not None else "sin límite")]
    with open(a.salida, "w") as f:
        f.write("\n".join(lineas) + "\n")


if __name__ == "__main__":
    sys.exit(main())
