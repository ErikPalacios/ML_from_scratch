#!/usr/bin/env python3
"""El registrador de tegrastats: corre `tegrastats --interval <ms>` como proceso hijo y guarda cada línea en un CSV con
columnas fijas (y la línea cruda en un .txt aparte, para no perder lo que el parser no entienda). Corre en la Jetson, en
~/dojo/memoria/. Python 3.6, solo la biblioteca estándar.

    python3 ~/dojo/memoria/registrar.py --etiqueta prueba --segundos 30
        → ~/dojo/memoria/capturas/registrar-prueba.csv y registrar-prueba.tegrastats.txt
    python3 ~/dojo/memoria/registrar.py --salida ~/dojo/memoria/registros/turno --segundos 0     # sin fin: Ctrl+C lo para

Lo que hace por cada línea de tegrastats (una por intervalo):
  - parsear(): la línea → un dict con las COLUMNAS (vacío lo que no venga: un núcleo «off» en el modo de 5 W, un riel que esta
    Jetson no tenga). Nunca truena por una línea rara: la escribe cruda y sigue.
  - escribe la fila del CSV y la línea cruda («t=12.0 RAM …», como la estación 1), y hace flush() en las dos: si alguien mata
    el proceso (kill -9), el CSV queda completo hasta el último segundo. Cada FSYNC_CADA filas, además, os.fsync(): pide al
    kernel que lo baje a la microSD; así un corte de luz pierde a lo más esos segundos.
  - cada --rotar-s segundos (una hora por omisión) cierra el archivo y abre otro (<salida>-parte2.csv, -parte3…): un turno de
    8 horas no queda en un solo archivo enorme, y si uno se daña, los otros sirven.
  - Ctrl+C (SIGINT) o kill (SIGTERM): el manejador solo anota el motivo y detiene a tegrastats; el ciclo termina la fila que
    estaba escribiendo (nunca queda una a medias), escribe «# fin <motivo> filas N» y sale limpio.

Al inicio anota lo que dice el sistema (nvpmodel -q, el ventilador, el kernel, L4T y las frecuencias máximas), en líneas que
empiezan con «# ». Si tegrastats pide sudo (algunos campos, como los rieles de potencia, solo los da con sudo en algunas
versiones), corre igual y deja vacío lo que falte; para tenerlo todo: sudo -v antes y --sudo.

Escrito para Python 3.6 (JetPack 4.6): sin dataclasses, sin «from __future__ import annotations», sin :=, sin capture_output.
"""
import argparse
import datetime
import io
import os
import re
import signal
import socket
import subprocess
import sys
import time

VERSION = "registrar.py v1"
# Lo que sale de la línea de tegrastats (parsear()):
TEGRA = ["ram_mb", "ram_total_mb", "swap_mb", "swap_total_mb", "swap_cache_mb",
         "cpu1_pct", "cpu2_pct", "cpu3_pct", "cpu4_pct", "cpu1_mhz", "cpu2_mhz", "cpu3_mhz", "cpu4_mhz",
         "emc_pct", "gr3d_pct", "gr3d_mhz", "temp_cpu", "temp_gpu", "temp_pll", "temp_ao", "temp_thermal", "temp_pmic",
         "pin_mw", "pin_avg_mw", "pgpu_mw", "pcpu_mw"]
# y, al final de cada fila, los TOPES de frecuencia que deja el kernel en ese momento (de /sys, no de tegrastats): la
# frecuencia actual (cpuN_mhz, gr3d_mhz) baja sola cuando no hay trabajo (DVFS: escalado dinámico de voltaje y frecuencia);
# el tope solo baja cuando la Jetson se frena por calor (throttling). Así se distinguen.
TOPES = ["cpu_max_mhz", "gpu_max_mhz"]
COLUMNAS = ["t_s"] + TEGRA + TOPES
FSYNC_CADA = 10
# Los rieles del INA3221: en la Nano B01 tegrastats los llama POM_5V_IN, POM_5V_GPU y POM_5V_CPU; la guía de L4T llama al de
# entrada VDD_IN. Se aceptan los dos nombres.
RIEL_ENTRADA = ("POM_5V_IN", "VDD_IN")
RIEL_GPU = ("POM_5V_GPU", "VDD_GPU")
RIEL_CPU = ("POM_5V_CPU", "VDD_CPU")
TEMPS = {"CPU": "temp_cpu", "GPU": "temp_gpu", "PLL": "temp_pll", "AO": "temp_ao", "thermal": "temp_thermal", "PMIC": "temp_pmic"}
AQUI = os.path.dirname(os.path.abspath(__file__))
CPU_MAX = "/sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq"
# (/sys/class/devfreq/57000000.gpu es la que usan jetson_clocks y jtop; las otras dos, la de nvpmodel y la de la guía de L4T.)
GPU_MAX = ("/sys/class/devfreq/57000000.gpu/max_freq", "/sys/devices/gpu.0/devfreq/57000000.gpu/max_freq",
           "/sys/devices/57000000.gpu/devfreq/57000000.gpu/max_freq")
FAN = os.path.join(os.environ.get("DOJO_FAN", "/sys/devices/pwm-fan"), "target_pwm")   # DOJO_FAN: solo para probar en el contenedor


def parsear(linea):
    """Una línea de tegrastats → {columna: número o None} (sin t_s). Lo que no viene queda en None; nunca truena."""
    d = dict((k, None) for k in TEGRA)
    m = re.search(r"RAM (\d+)/(\d+)MB", linea)
    if m:
        d["ram_mb"], d["ram_total_mb"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"SWAP (\d+)/(\d+)MB(?: \(cached (\d+)MB\))?", linea)
    if m:
        d["swap_mb"], d["swap_total_mb"] = int(m.group(1)), int(m.group(2))
        d["swap_cache_mb"] = int(m.group(3)) if m.group(3) is not None else None
    m = re.search(r"CPU \[([^\]]*)\]", linea)
    if m:
        for i, nucleo in enumerate(m.group(1).split(",")[:4]):
            nucleo = nucleo.strip()
            mm = re.match(r"(\d+)%@(\d+)", nucleo)
            if mm:                                   # «off» (núcleo apagado, el modo de 5 W) queda vacío
                d["cpu{}_pct".format(i + 1)], d["cpu{}_mhz".format(i + 1)] = int(mm.group(1)), int(mm.group(2))
    m = re.search(r"EMC_FREQ (\d+)%", linea)
    if m:
        d["emc_pct"] = int(m.group(1))
    m = re.search(r"GR3D_FREQ (\d+)%(?:@(\d+))?", linea)
    if m:
        d["gr3d_pct"] = int(m.group(1))
        d["gr3d_mhz"] = int(m.group(2)) if m.group(2) else None
    for nombre, valor in re.findall(r"\b([A-Za-z]+)@(-?\d+(?:\.\d+)?)C\b", linea):
        if nombre in TEMPS:
            d[TEMPS[nombre]] = float(valor)
    for nombre, ahora, prom in re.findall(r"\b([A-Z][A-Z0-9_]+) (\d+)/(\d+)\b", linea):
        if nombre in RIEL_ENTRADA:
            d["pin_mw"], d["pin_avg_mw"] = int(ahora), int(prom)
        elif nombre in RIEL_GPU:
            d["pgpu_mw"] = int(ahora)
        elif nombre in RIEL_CPU:
            d["pcpu_mw"] = int(ahora)
    return d


def fila_csv(t, d):
    """La fila del CSV: t con un decimal, los números tal cual, lo vacío como nada (no 0: un 0 sería una medición)."""
    def txt(v):
        if v is None:
            return ""
        return ("%g" % v) if isinstance(v, float) else str(v)
    return ",".join(["{:.1f}".format(t)] + [txt(d[k]) for k in COLUMNAS[1:]])


def topes():
    """Los topes de frecuencia de ahora, en MHz (None si no se pueden leer: no es una Jetson)."""
    c, g = leer(CPU_MAX), next((leer(r) for r in GPU_MAX if leer(r)), "")
    return {"cpu_max_mhz": round(int(c) / 1000.0, 1) if c.isdigit() else None,
            "gpu_max_mhz": round(int(g) / 1e6, 1) if g.isdigit() else None}


def hay(programa):
    return any(os.access(os.path.join(d, programa), os.X_OK) for d in os.environ.get("PATH", "").split(os.pathsep) if d)


def leer(ruta):
    try:
        with open(ruta) as f:
            return f.read().strip()
    except (OSError, IOError):
        return ""


def comando(cmd):
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        return p.communicate(timeout=10)[0].strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def meta(etiqueta, intervalo):
    """Las líneas «# clave valor» del principio de cada parte: el estado del equipo cuando empezó a registrar."""
    q = comando(["nvpmodel", "-q"]).splitlines()
    modo = [l.split(":", 1)[1].strip() for l in q if "Power Mode" in l]
    ident = [l.strip() for l in q if l.strip().isdigit()]
    gpu_max = next((leer(r) for r in GPU_MAX if leer(r)), "")
    return ["# {} | etiqueta {} | {} | host {}".format(VERSION, etiqueta, datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                                                     socket.gethostname()),
            "# inicio_epoch {:.3f}".format(time.time()),
            "# intervalo_ms {}".format(intervalo),
            "# nvpmodel {} ({})".format(modo[0] if modo else "desconocido", ident[0] if ident else "?"),
            "# fan_target_pwm {}".format(leer(FAN) or "sin ventilador PWM"),
            "# kernel {}".format(os.uname()[2]),
            "# l4t {}".format(leer("/etc/nv_tegra_release").splitlines()[0] if leer("/etc/nv_tegra_release") else "no es una Jetson"),
            "# cpu_max_khz {}".format(leer(CPU_MAX) or "?"),
            "# gpu_max_hz {}".format(gpu_max or "?")]


class Parte(object):
    """Un par de archivos abiertos: <base>.csv y <base>.tegrastats.txt (o -parteN). Escribe y baja cada fila."""

    def __init__(self, base, n, encabezado):
        sufijo = "" if n == 1 else "-parte{}".format(n)
        self.csv_ruta = base + sufijo + ".csv"
        self.crudo_ruta = base + sufijo + ".tegrastats.txt"
        self.csv = io.open(self.csv_ruta, "w", encoding="utf-8")
        self.crudo = io.open(self.crudo_ruta, "w", encoding="utf-8")
        self.filas = 0
        for l in encabezado:
            self.csv.write(l + "\n")
        self.csv.write(",".join(COLUMNAS) + "\n")
        self.bajar(True)

    def escribir(self, t, linea, tope=None):
        self.crudo.write("t={:.1f} {}\n".format(t, linea))
        if "RAM " in linea:                          # una línea sin RAM (un aviso de tegrastats) va solo al crudo
            d = parsear(linea)
            d.update(tope or dict((k, None) for k in TOPES))
            self.csv.write(fila_csv(t, d) + "\n")
            self.filas += 1
        self.bajar(self.filas % FSYNC_CADA == 0)

    def bajar(self, fsync):
        for f in (self.csv, self.crudo):
            f.flush()                                # de Python al kernel: sobrevive a un kill -9
            if fsync:
                os.fsync(f.fileno())                 # del kernel a la microSD: sobrevive a un corte de luz

    def cerrar(self, motivo):
        self.csv.write("# fin {} filas {}\n".format(motivo, self.filas))
        self.bajar(True)
        self.csv.close()
        self.crudo.close()


def main():
    for nombre in ("stdout", "stderr"):            # Python 3.6 por SSH puede quedar en ASCII: la primera «á» truena
        flujo = getattr(sys, nombre)
        if (flujo.encoding or "").lower().replace("-", "") != "utf8":
            setattr(sys, nombre, io.TextIOWrapper(flujo.buffer, encoding="utf-8", line_buffering=True))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--etiqueta", default="registro")
    ap.add_argument("--salida", help="ruta sin extensión (por omisión, capturas/registrar-<etiqueta>)")
    ap.add_argument("--segundos", type=float, default=0, help="0 = hasta Ctrl+C")
    ap.add_argument("--intervalo", type=int, default=0, help="ms entre líneas (por omisión, TEGRA_MS de caso.env)")
    ap.add_argument("--rotar-s", type=float, default=3600, help="un archivo nuevo cada tantos segundos")
    ap.add_argument("--sudo", action="store_true", help="corre «sudo -n tegrastats» (haz sudo -v antes)")
    a = ap.parse_args()
    intervalo = a.intervalo or int(leer_caso().get("TEGRA_MS", 1000))
    base = os.path.expanduser(a.salida or os.path.join(AQUI, "capturas", "registrar-" + a.etiqueta))
    os.makedirs(os.path.dirname(os.path.abspath(base)), exist_ok=True)

    # sudo: sin root, tegrastats no lee debugfs y escribe «GR3D_FREQ 86%» sin la frecuencia (y sin ella no se ve el throttling).
    # stdbuf -oL: un programa que escribe a un tubo (pipe) suele juntar su salida en bloques de 4 KB (búfer de stdio) y las líneas
    # llegarían en ráfagas de ≈ 13; stdbuf le pide que suelte cada línea. Cada fila lleva la hora en que llegó su línea.
    # [por verificar en la Jetson: que tegrastats respete stdbuf; si llegan en ráfagas, los t_s del CSV salen en escalones]
    cmd = (["sudo", "-n"] if a.sudo and os.geteuid() != 0 else []) + (["stdbuf", "-oL"] if hay("stdbuf") else []) + ["tegrastats", "--interval", str(intervalo)]
    try:
        # start_new_session: Ctrl+C en la terminal le llega solo a este proceso, no a tegrastats; así lo detenemos nosotros,
        # después de escribir la última fila.
        tg = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, bufsize=1,
                              start_new_session=True)
    except OSError as e:
        sys.exit("✗ no pude correr tegrastats ({}): viene con JetPack en /usr/bin/tegrastats. ¿Es una Jetson?".format(e))
    senal = []

    def parar(num, _frame):
        senal.append("SIGINT" if num == signal.SIGINT else "SIGTERM")
        if tg.poll() is None:
            tg.terminate()                           # su salida se cierra y el ciclo de abajo termina solo

    signal.signal(signal.SIGINT, parar)
    signal.signal(signal.SIGTERM, parar)
    n, motivo = 1, "eof"
    parte = Parte(base, n, meta(a.etiqueta, intervalo))
    print("· registrando en {} (cada {} ms){}".format(parte.csv_ruta, intervalo, "" if a.segundos <= 0 else ", {:g} s".format(a.segundos)),
          file=sys.stderr, flush=True)
    inicio = inicio_parte = time.time()
    try:
        for linea in tg.stdout:
            linea = linea.rstrip("\n")
            if senal:
                break
            if not linea.strip():
                continue
            ahora = time.time()
            if ahora - inicio_parte >= a.rotar_s:
                parte.cerrar("rotacion")
                n += 1
                parte, inicio_parte = Parte(base, n, meta(a.etiqueta, intervalo)), ahora
            parte.escribir(ahora - inicio, linea, topes())
            if a.segundos > 0 and ahora - inicio >= a.segundos:
                motivo = "segundos"
                break
        else:
            motivo = "tegrastats terminó (código {})".format(tg.poll())
        if senal:
            motivo = senal[0]
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        if tg.poll() is None:
            tg.terminate()                           # tegrastats sale con SIGTERM; si no, a la fuerza
            try:
                tg.wait(timeout=5)
            except subprocess.TimeoutExpired:
                tg.kill()
        parte.cerrar(motivo)
    print("✓ {} filas · {} parte(s) · {} → {}".format(parte.filas, n, motivo, parte.csv_ruta), file=sys.stderr)


def leer_caso():
    """caso.env junto a este script (~/dojo/memoria/) o una carpeta arriba (en el kit)."""
    out = {}
    for ruta in (os.path.join(AQUI, "caso.env"), os.path.join(AQUI, "..", "caso.env"), "/caso.env"):
        if os.path.exists(ruta):
            with io.open(ruta, encoding="utf-8") as f:
                for l in f:
                    l = l.split("#", 1)[0].strip()
                    if "=" in l:
                        k, v = l.split("=", 1)
                        out[k.strip()] = v.strip()
            break
    return out


if __name__ == "__main__":
    main()
