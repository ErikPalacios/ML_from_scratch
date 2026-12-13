#!/usr/bin/env python3
# carga.py · Dojo TrueML · IA en el borde · estación 1 «Conoce la caja»
#
# La primera prueba de la fuente y del calor: 30 s de reposo, N minutos con los 4 núcleos de la CPU al 100 % y 60 s de
# enfriar. Mientras, anota tegrastats (memoria, CPU, GPU, temperaturas y potencia) y, cada segundo, el voltaje y la
# corriente de la entrada de 5 V (el riel POM_5V_IN del sensor INA3221). Al final, lo que el kernel dijo de sobrecorriente.
# La GPU no se carga aquí: eso llega en la estación 2, con TensorRT.
#
# Corre EN LA JETSON, con Python 3.6 y sin paquetes (ver leer-jetson.py: nada de capture_output ni de text=).
#
#   sudo python3 ~/dojo/jetson/carga.py 5        # 5 min de carga, ≈ 6.5 min en total → ~/dojo/carga-crudo.txt
#
# Con sudo por tegrastats (algunos campos) y dmesg. La captura queda a nombre de tu usuario.
import argparse
import datetime
import glob
import multiprocessing
import os
import pwd
import socket
import subprocess
import sys
import threading
import time

VERSION = "carga.py v1"
REPOSO_S, ENFRIAR_S = 30, 60
PATRON_DMESG = "oc alarm|over-current|under-voltage"


def quemar(hasta):
    """Un núcleo al 100 %: cuentas con decimales hasta la hora `hasta`."""
    x = 0.0001
    while time.time() < hasta:
        for _ in range(100000):
            x = x * 1.0000001 + 0.0000001


def riel_entrada():
    """La carpeta del INA3221 y el índice del riel de entrada: POM_5V_IN en la Nano (así lo nombra tegrastats). La guía
    de L4T R32.7 llama VDD_IN al canal 0: si tu Jetson lo nombra así, también sirve."""
    for nombre in sorted(glob.glob("/sys/bus/i2c/drivers/ina3221x/*/iio:device*/rail_name_*")):
        with open(nombre) as f:
            if f.read().strip() in ("POM_5V_IN", "VDD_IN"):
                return os.path.dirname(nombre), nombre.rsplit("_", 1)[1]
    return None, None


def leer_int(ruta):
    try:
        with open(ruta) as f:
            return f.read().strip()
    except (IOError, OSError):
        return "?"


def dmesg_total():
    p = subprocess.run(["sh", "-c", "dmesg | grep -ciE '{}'".format(PATRON_DMESG)], stdout=subprocess.PIPE, universal_newlines=True)
    return int(p.stdout.strip() or 0)


def main():
    ap = argparse.ArgumentParser(description="Reposo, carga de CPU y enfriar, con tegrastats y el voltaje de entrada.")
    ap.add_argument("minutos", type=int, nargs="?", default=5)
    ap.add_argument("--cada-ms", type=int, default=1000, help="cada cuánto anota tegrastats y el voltaje")
    ap.add_argument("--salida")
    a = ap.parse_args()
    if os.geteuid() != 0:
        sys.exit("Corre con sudo: sudo python3 {} {}".format(sys.argv[0], a.minutos))
    quien = os.environ.get("SUDO_USER") or "root"
    u = pwd.getpwnam(quien)
    salida = a.salida or os.path.join(u.pw_dir, "dojo", "carga-crudo.txt")
    d, i = riel_entrada()
    total_s = REPOSO_S + a.minutos * 60 + ENFRIAR_S
    print("carga.py: {} s de reposo, {} min de carga en los 4 núcleos y {} s de enfriar (≈ {:.1f} min). No la apagues.".format(
        REPOSO_S, a.minutos, ENFRIAR_S, total_s / 60), flush=True)

    t0 = time.time()
    tegra, volt = [], []
    dm0 = dmesg_total()
    proc = subprocess.Popen(["tegrastats", "--interval", str(a.cada_ms)], stdout=subprocess.PIPE, universal_newlines=True)

    def leer_tegra():
        for linea in proc.stdout:
            tegra.append("t={:.1f} {}".format(time.time() - t0, linea.rstrip("\n")))

    hilo = threading.Thread(target=leer_tegra, daemon=True)
    hilo.start()
    inicio_carga = t0 + REPOSO_S
    fin_carga = inicio_carga + a.minutos * 60
    trabajadores = []
    while time.time() - t0 < total_s:
        ahora = time.time()
        if not trabajadores and ahora >= inicio_carga:
            trabajadores = [multiprocessing.Process(target=quemar, args=(fin_carga,)) for _ in range(4)]
            for w in trabajadores:
                w.start()
            print("  carga: 4 núcleos al 100 % por {} min".format(a.minutos), flush=True)
        if d:
            volt.append("t={:.1f} mV={} mA={}".format(ahora - t0, leer_int(os.path.join(d, "in_voltage{}_input".format(i))),
                                                      leer_int(os.path.join(d, "in_current{}_input".format(i)))))
        time.sleep(a.cada_ms / 1000)
    for w in trabajadores:
        w.join()
    proc.terminate()
    proc.wait(timeout=10)
    hilo.join(timeout=5)
    dm1 = dmesg_total()
    nuevas = subprocess.run(["sh", "-c", "dmesg | grep -iE '{}' | tail -{}".format(PATRON_DMESG, max(dm1 - dm0, 0) or 1)],
                            stdout=subprocess.PIPE, universal_newlines=True).stdout.rstrip("\n") if dm1 > dm0 else ""

    ahora_iso = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    s = ["# carga-crudo | {} | {} | host {} | {} min | cada {} ms".format(VERSION, ahora_iso, socket.gethostname(), a.minutos, a.cada_ms), "",
         "### fases",
         "reposo 0 {}".format(REPOSO_S),
         "carga {} {}".format(REPOSO_S, REPOSO_S + a.minutos * 60),
         "enfriar {} {}".format(REPOSO_S + a.minutos * 60, total_s),
         "### tegrastats"] + tegra + ["### voltaje"] + (volt or ["[sin INA3221: no se pudo leer el voltaje]"]) + [
         "### dmesg"] + ([nuevas] if nuevas else []) + ["nuevas {}".format(max(dm1 - dm0, 0)), "### fin"]
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        f.write("\n".join(s) + "\n")
    os.chown(salida, u.pw_uid, u.pw_gid)
    print("✓ {}: {} líneas de tegrastats, {} de voltaje, {} avisos nuevos del kernel".format(salida, len(tegra), len(volt), max(dm1 - dm0, 0)))
    print("Llévala a tu Mac: scp jetson-dojo:~/dojo/carga-crudo.txt entrada/")


if __name__ == "__main__":
    main()
