"""Una Jetson de mentira para probar los scripts de jetson/ en el contenedor de la Mac (Python 3.6, sin tegrastats, nvpmodel,
jetson_clocks, zonas térmicas ni ventilador). NADA de lo que sale de aquí es una medición: solo sirve para que los scripts
corran de punta a punta y escriban la forma correcta.

    python3 falsos.py <carpeta>

Deja en <carpeta>:
  bin/tegrastats      imprime una línea con la forma de la Nano cada --interval ms (números que se mueven con el reloj);
                      SIGTERM o Ctrl+C la detienen
  bin/nvpmodel        -q dice el modo guardado en <carpeta>/modo; -m N lo cambia (y lo anota en <carpeta>/llamadas)
  bin/jetson_clocks   anota la llamada (--store/--restore escriben/leen el archivo que se les da)
  thermal/thermal_zone0..5/{type,temp}   las zonas de la Nano (AO, CPU, GPU, PLL, PMIC, thermal-fan-est), a 38 °C
  fan/{target_pwm,temp_control}           el ventilador PWM
Uso en el contenedor: PATH=<carpeta>/bin:$PATH DOJO_THERMAL=<carpeta>/thermal DOJO_FAN=<carpeta>/fan …
Escrito para correr con el Python 3.6 del contenedor (y con el de la Mac).
"""
import os
import stat
import sys

TEGRASTATS = r'''#!/usr/bin/env python3
# tegrastats FALSO (kit de la estación 4): la forma de una Nano B01 con JetPack 4.6, números de mentira.
import signal, sys, time
ms = 1000
if "--interval" in sys.argv:
    ms = int(sys.argv[sys.argv.index("--interval") + 1])
signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
i = 0
try:
    while True:
        r = 1600 + (i * 7) % 40
        g = 85 + i % 7
        t = 40.0 + (i % 20) * 0.5
        cpu = "off,off" if open(sys.argv[0].rsplit("/bin/", 1)[0] + "/modo").read().strip() == "1" else "%d%%@1479,%d%%@1479" % (20 + i % 9, 15 + i % 5)
        print("RAM %d/3956MB (lfb 120x4MB) SWAP 0/1978MB (cached 0MB) IRAM 0/252kB(lfb 252kB) CPU [%d%%@1479,%d%%@1479,%s] "
              "EMC_FREQ 0%%@1600 GR3D_FREQ %d%%@921 VIC_FREQ 20%%@627 APE 25 PLL@%.1fC CPU@%.1fC PMIC@50C GPU@%.1fC AO@%.1fC "
              "thermal@%.2fC POM_5V_IN %d/%d POM_5V_GPU %d/%d POM_5V_CPU %d/%d"
              % (r, 70 + i % 11, 30 + i % 13, cpu, g, t - 2, t, t + 0.5, t + 5, t + 0.2, 6500 + i % 90, 6480, 2700 + i % 30, 2690, 1440, 1435),
              flush=True)
        i += 1
        time.sleep(ms / 1000.0)
except KeyboardInterrupt:
    pass
'''

NVPMODEL = r'''#!/usr/bin/env bash
# nvpmodel FALSO (kit de la estación 4)
D="$(cd "$(dirname "$0")/.." && pwd)"
echo "nvpmodel $*" >> "$D/llamadas"
case "${1:-}" in
  -q) M="$(cat "$D/modo")"; echo "NVPM WARN: fan mode is not set!"; [ "$M" = 1 ] && echo "NV Power Mode: 5W" || echo "NV Power Mode: MAXN"; echo "$M" ;;
  -m) echo "${2:?}" > "$D/modo" ;;
esac
'''

JETSON_CLOCKS = r'''#!/usr/bin/env bash
# jetson_clocks FALSO (kit de la estación 4)
D="$(cd "$(dirname "$0")/.." && pwd)"
echo "jetson_clocks $*" >> "$D/llamadas"
case "${1:-}" in
  --store) echo "# FALSO" > "${2:-$HOME/l4t_dfs.conf}" ;;
  --restore) test -f "${2:-$HOME/l4t_dfs.conf}" || { echo "no existe ${2:-}"; exit 1; } ;;
  "") echo 255 > "$D/fan/target_pwm" ;;
esac
'''

ZONAS = ["AO-therm", "CPU-therm", "GPU-therm", "PLL-therm", "PMIC-Die", "thermal-fan-est"]


def escribir(p, texto, ejecutable=False):
    with open(p, "w") as f:
        f.write(texto)
    if ejecutable:
        os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def main():
    d = os.path.abspath(sys.argv[1])
    for sub in ("bin", "fan", "thermal"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    escribir(os.path.join(d, "bin", "tegrastats"), TEGRASTATS, True)
    escribir(os.path.join(d, "bin", "nvpmodel"), NVPMODEL, True)
    escribir(os.path.join(d, "bin", "jetson_clocks"), JETSON_CLOCKS, True)
    escribir(os.path.join(d, "modo"), "0\n")
    escribir(os.path.join(d, "llamadas"), "")
    escribir(os.path.join(d, "fan", "target_pwm"), "0\n")
    escribir(os.path.join(d, "fan", "temp_control"), "1\n")
    for i, z in enumerate(ZONAS):
        os.makedirs(os.path.join(d, "thermal", "thermal_zone{}".format(i)), exist_ok=True)
        escribir(os.path.join(d, "thermal", "thermal_zone{}".format(i), "type"), z + "\n")
        escribir(os.path.join(d, "thermal", "thermal_zone{}".format(i), "temp"), ("100000" if z == "PMIC-Die" else "38000") + "\n")
    print("Jetson FALSA en {}: bin/ (tegrastats, nvpmodel, jetson_clocks), thermal/, fan/".format(d))


if __name__ == "__main__":
    main()
