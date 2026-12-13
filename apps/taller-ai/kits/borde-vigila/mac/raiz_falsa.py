#!/usr/bin/env python3
"""Un /sys y un /proc FALSOS con la forma de los de la Jetson Nano, para probar el vigía en tu Mac (DOJO_VIGIA_RAIZ). Python 3.6.

    python3 mac/raiz_falsa.py ~/dojo-b8/raiz                      # 5W, 45 °C, un boot_id nuevo
    python3 mac/raiz_falsa.py ~/dojo-b8/raiz --modo MAXN --cpu 88 # más caliente
    python3 mac/raiz_falsa.py ~/dojo-b8/raiz --reiniciar          # otro boot_id (lo que ve el vigía tras un corte de luz)
    python3 mac/raiz_falsa.py ~/dojo-b8/raiz --reloj -86400       # el reloj de esta «Jetson» un día atrás (sin NTP ni pila)
    python3 mac/raiz_falsa.py ~/dojo-b8/raiz --escena oscura      # la escena de las imágenes falsas (falso_imagen.py)

Los NOMBRES y las UNIDADES son los de la Jetson (estación 4 y revisión de hechos de la estación 8): zonas AO-therm, CPU-therm,
GPU-therm, PLL-therm, PMIC-Die (fija en 100 °C: el driver da ese valor siempre) y thermal-fan-est, en milésimas de °C;
/proc/meminfo en kB con NvMapMemUsed; gpu.0/load en ‰; devfreq en Hz; scaling_max_freq en kHz. Los VALORES son inventados
(plausibles, no medidos): esto prueba la tubería, no la Jetson.
"""
import argparse
import os
import uuid

MODOS = {"MAXN": {"online": "0-3", "gpu_max": 921600000, "cpu_max": 1479000},
         "5W": {"online": "0-1", "gpu_max": 640000000, "cpu_max": 918000}}


def escribir(raiz, ruta, texto):
    p = os.path.join(raiz, ruta.lstrip("/"))
    d = os.path.dirname(p)
    if not os.path.isdir(d):
        os.makedirs(d)
    tmp = p + ".tmp"
    with open(tmp, "w") as f:
        f.write(texto if texto.endswith("\n") else texto + "\n")
    os.rename(tmp, p)


def crear(raiz, modo="5W", cpu=45.0, gpu_carga=0.62, mem_disp_mb=1400.0, reiniciar=False, reloj=None, escena=None):
    m = MODOS[modo]
    zonas = [("AO-therm", cpu - 3.5), ("CPU-therm", cpu), ("GPU-therm", cpu - 1.0), ("PLL-therm", cpu - 2.0),
             ("PMIC-Die", 100.0), ("thermal-fan-est", cpu - 0.5)]
    for i, (nombre, t) in enumerate(zonas):
        escribir(raiz, "/sys/devices/virtual/thermal/thermal_zone{}/type".format(i), nombre)
        escribir(raiz, "/sys/devices/virtual/thermal/thermal_zone{}/temp".format(i), str(int(round(t * 1000))))
    total = 4059196
    escribir(raiz, "/proc/meminfo", "\n".join([
        "MemTotal:        {} kB".format(total), "MemFree:          {} kB".format(int(mem_disp_mb * 1024 * 0.4)),
        "MemAvailable:    {} kB".format(int(mem_disp_mb * 1024)), "Buffers:           61324 kB",
        "SwapTotal:       2029580 kB", "SwapFree:        1946412 kB", "NvMapMemUsed:     318720 kB"]))
    escribir(raiz, "/sys/devices/gpu.0/load", str(int(round(gpu_carga * 1000))))
    escribir(raiz, "/sys/devices/gpu.0/devfreq/57000000.gpu/max_freq", str(m["gpu_max"]))
    escribir(raiz, "/sys/devices/gpu.0/devfreq/57000000.gpu/cur_freq", str(m["gpu_max"]))
    escribir(raiz, "/sys/devices/system/cpu/online", m["online"])
    escribir(raiz, "/sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq", str(m["cpu_max"]))
    bid = os.path.join(raiz, "proc/sys/kernel/random/boot_id")
    if reiniciar or not os.path.exists(bid):
        escribir(raiz, "/proc/sys/kernel/random/boot_id", str(uuid.uuid4()))
    if reloj is not None:
        escribir(raiz, "/reloj_desfase_s", str(float(reloj)))
    if escena is not None:
        escribir(raiz, "/escena", escena)
    with open(bid) as f:
        return f.read().strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raiz")
    ap.add_argument("--modo", choices=sorted(MODOS), default="5W")
    ap.add_argument("--cpu", type=float, default=45.0, help="°C de CPU-therm (las otras zonas, cerca)")
    ap.add_argument("--gpu", type=float, default=0.62, help="carga de la GPU, 0–1")
    ap.add_argument("--mem", type=float, default=1400.0, help="MB disponibles")
    ap.add_argument("--reiniciar", action="store_true", help="otro boot_id")
    ap.add_argument("--reloj", type=float, help="segundos que el reloj de esta «Jetson» está corrido")
    ap.add_argument("--escena", choices=("normal", "oscura", "borrosa", "brillante"))
    a = ap.parse_args()
    print(crear(a.raiz, a.modo, a.cpu, a.gpu, a.mem, a.reiniciar, a.reloj, a.escena))


if __name__ == "__main__":
    main()
