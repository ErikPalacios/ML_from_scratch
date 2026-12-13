#!/usr/bin/env python3
"""La prueba del costo del swap: pide memoria en trozos (64 MiB por omisión) y la toca, hasta pedir <MB> o hasta que su guarda
la detenga, mientras la pipeline de la estación 3 corre. Mide por trozo cuánto tardó, cuánto entró y salió del swap y cuánto se
escribió en la microSD. Corre en la Jetson, en ~/dojo/memoria/. ≈ 2 min.

    python3 ~/dojo/memoria/presion.py --config zram --con-camara          # la de fábrica (zram), con la cámara corriendo
    python3 ~/dojo/memoria/presion.py 3000 --paso 64 --config archivo --con-camara
    python3 /jetson/presion.py 1024 --config contenedor --reserva 100     # en el contenedor de la Mac (docker run --memory=512m)

Qué hace, en orden:
  1. Se pone a sí mismo primero en la fila del OOM killer (oom_score_adj = 1000): si el kernel se queda sin memoria y tiene que
     matar a alguien, que sea a esta prueba y no a la cámara. No hace falta sudo para subirse el número, solo para bajarlo.
  2. Con --con-camara arranca camara.py (la pipeline de la estación 3, con el preprocesado de su decision.json) y espera
     --antes-s segundos de cuadros normales.
  3. Pide trozos y los toca: cada página de 4 KB lleva 2 KB al azar y 2 KB en cero (los datos de verdad se comprimen ≈ 2:1; si
     fueran puros ceros, zram los comprimiría casi a nada y la prueba mentiría). Una página que no se escribe, Linux no la
     entrega de verdad: por eso se tocan.
  4. LA GUARDA: antes de cada trozo, si lo que todavía se puede pedir (o lo que deja el límite del contenedor, si hay uno) menos
     el trozo quedaría por debajo de --reserva (RESERVA_PRESION_MB de caso.env), se detiene. Nunca llega al OOM. Lo que se
     puede pedir es MemAvailable más el swap libre, pero el de zram no cuenta completo: una página que sale a zram se queda
     en la RAM, comprimida (≈ la mitad), así que cada MiB libre de zram solo deja pedir ≈ medio MiB más (disponible()).
  5. Sostiene la memoria --sostener-s segundos, la suelta, espera y mide cómo quedó.
  6. Con la cámara: los FPS antes, durante y después de la presión, de la captura de camara.py.

Deja ~/dojo/memoria/capturas/presion-<config>.txt (y la de camara.py en presion-<config>-camara.txt).
Escrito para Python 3.6 (JetPack 4.6): sin dataclasses, sin «from __future__ import annotations», sin :=, sin capture_output.
"""
import argparse
import datetime
import glob
import io
import json
import os
import shlex
import signal
import socket
import subprocess
import sys
import tempfile
import time

VERSION = "presion.py v1"
AQUI = os.path.dirname(os.path.abspath(__file__))
DOJO = os.path.dirname(AQUI)
CAMARA = os.path.join(DOJO, "camara")
CAPTURAS = os.path.join(AQUI, "capturas")
MIB = 1024 * 1024


def leer_caso():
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


def meminfo_kb():
    d = {}
    with open("/proc/meminfo") as f:
        for l in f:
            k, _, v = l.partition(":")
            p = v.split()
            if p and p[0].isdigit():
                d[k] = int(p[0])
    return d


def vmstat():
    d = {}
    with open("/proc/vmstat") as f:
        for l in f:
            k, v = l.split()
            d[k] = int(v)
    return d.get("pswpin", 0), d.get("pswpout", 0)


def sectores_escritos(disco):
    """Sectores (512 bytes) escritos en el disco entero (/proc/diskstats, campo 10), o None si no existe ese disco."""
    with open("/proc/diskstats") as f:
        for l in f:
            p = l.split()
            if len(p) > 9 and p[2] == disco:
                return int(p[9])
    return None


def swaps():
    with open("/proc/swaps") as f:
        return [l.rstrip() for l in f]


def config_vista(lineas):
    """Qué swap hay prendido según /proc/swaps: zram, archivo, zram+archivo o sin-swap."""
    tipos = set()
    for l in lineas[1:]:
        nombre = l.split()[0] if l.split() else ""
        if not nombre:
            continue
        tipos.add("zram" if "/zram" in nombre else "archivo")
    return "+".join(sorted(tipos)) if tipos else "sin-swap"


# Cuánta RAM ocupa cada MiB que sale a zram mientras zram casi no guarda nada (y no se puede medir todavía): las páginas de
# esta prueba se comprimen ≈ 2:1 y zram suma sus tablas. Después se mide con mm_stat.
ZRAM_RAM_POR_MIB = 0.6


def zram_ram_por_mib():
    """Lo que cuesta en RAM cada MiB guardado en zram: mem_used_total / orig_data_size de /sys/block/zram*/mm_stat (lo que
    ocupa comprimido, con sus tablas, entre lo que guarda sin comprimir). Con menos de 16 MiB guardados, ZRAM_RAM_POR_MIB."""
    orig = usado = 0
    for ruta in glob.glob("/sys/block/zram*/mm_stat"):
        try:
            with open(ruta) as f:
                p = f.read().split()
            orig, usado = orig + int(p[0]), usado + int(p[2])
        except (OSError, IOError, ValueError, IndexError):
            continue
    if orig < 16 * MIB:
        return ZRAM_RAM_POR_MIB
    return min(1.0, max(0.0, usado / float(orig)))


def disponible(mi):
    """La guarda: los MiB que todavía se pueden pedir sin llegar al OOM killer. MemAvailable + el swap libre de cada dispositivo
    de /proc/swaps (Size − Used, en KiB); el libre de zram se multiplica por (1 − lo que cuesta en RAM): zram vive en la misma
    RAM, y llenarlo también la gasta. SwapFree a secas contaría los ≈ 1,978 MiB de zram como si no costaran nada."""
    k = zram_ram_por_mib()
    libre_kb = 0.0
    for l in swaps()[1:]:
        p = l.split()
        if len(p) >= 4 and p[2].isdigit() and p[3].isdigit():
            libre = int(p[2]) - int(p[3])
            libre_kb += libre * (1 - k) if "/zram" in p[0] else libre
    return (mi.get("MemAvailable", 0) + libre_kb) / 1024.0, k


def cgroup_disponible():
    """Lo que deja el límite de memoria del contenedor (cgroup v2 o v1), en MiB, o None si no hay límite."""
    for limite, uso in (("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current"),
                        ("/sys/fs/cgroup/memory/memory.limit_in_bytes", "/sys/fs/cgroup/memory/memory.usage_in_bytes")):
        try:
            with open(limite) as f:
                lim = f.read().strip()
            with open(uso) as f:
                usado = int(f.read().strip())
        except (OSError, IOError, ValueError):
            continue
        if lim == "max" or int(lim) >= 1 << 60:
            return None
        return (int(lim) - usado) / float(MIB)
    return None


def pagina():
    """Una página de 4 KB: 2 KB al azar y 2 KB en cero (≈ 2:1 al comprimir)."""
    return os.urandom(2048) + b"\0" * 2048


def esperar_primer_cuadro(p, err, limite_s=120):
    """camara.py avisa por stderr con su primer cuadro («  1 cuadros · 0 s …»). Su stderr va a un archivo (err): si fuera un tubo
    que nadie lee, se llenaría o, al cerrarlo, camara.py tronaría con «Broken pipe». Regresa la hora (time.time()) o None."""
    fin = time.time() + limite_s
    while time.time() < fin:
        err.seek(0)
        if any(l.strip().startswith("1 cuadros") for l in err.read().decode("utf-8", "replace").splitlines()):
            return time.time()
        if p.poll() is not None:
            return None
        time.sleep(0.25)
    return None


def fps_en(filas, ini, fin):
    n = sum(1 for t in filas if ini <= t < fin)
    return round(n / (fin - ini), 2) if fin > ini else None


def main():
    for nombre in ("stdout", "stderr"):
        flujo = getattr(sys, nombre)
        if (flujo.encoding or "").lower().replace("-", "") != "utf8":
            setattr(sys, nombre, io.TextIOWrapper(flujo.buffer, encoding="utf-8", line_buffering=True))
    c = leer_caso()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mb", nargs="?", type=int, default=int(c.get("PRESION_MB", 3000)), help="cuánto pedir en total (MiB)")
    ap.add_argument("--paso", type=int, default=64, help="MiB por trozo")
    ap.add_argument("--reserva", type=int, default=int(c.get("RESERVA_PRESION_MB", 300)), help="la guarda: nunca dejar menos (MiB)")
    ap.add_argument("--config", required=True, help="zram, archivo o sin-swap (lo que prendiste con swap.sh); va en el nombre")
    ap.add_argument("--con-camara", action="store_true", help="corre camara.py de la estación 3 al mismo tiempo")
    ap.add_argument("--antes-s", type=float, default=20)
    ap.add_argument("--sostener-s", type=float, default=10)
    ap.add_argument("--disco", default=c.get("DISCO_SWAP", "mmcblk0"))
    ap.add_argument("--salida")
    a = ap.parse_args()
    salida = a.salida or os.path.join(CAPTURAS, "presion-{}.txt".format(a.config))
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    try:
        with open("/proc/self/oom_score_adj", "w") as f:
            f.write("1000")
        oom = "1000 (esta prueba es la primera que el OOM killer mataría)"
    except (OSError, IOError) as e:
        oom = "no se pudo ({})".format(e)

    sw = swaps()
    mi = meminfo_kb()
    with open("/proc/sys/vm/swappiness") as f:
        swappiness = f.read().strip()
    pin0, pout0 = vmstat()
    sec0 = sectores_escritos(a.disco)
    cg = cgroup_disponible()
    antes = ["swaps " + l for l in sw] + ["config_vista " + config_vista(sw), "swappiness " + swappiness,
             "memavailable_mb {:.0f}".format(mi.get("MemAvailable", 0) / 1024.0), "swapfree_mb {:.0f}".format(mi.get("SwapFree", 0) / 1024.0),
             "swaptotal_mb {:.0f}".format(mi.get("SwapTotal", 0) / 1024.0),
             "cgroup_disponible_mb " + ("{:.0f}".format(cg) if cg is not None else "sin límite"),
             "reserva_mb {}".format(a.reserva), "zram_ram_por_mib {:.2f}".format(zram_ram_por_mib()), "disco {} {}".format(a.disco, "sin ese disco" if sec0 is None else "ok"), "oom_score_adj " + oom]
    print("· presión {}: pedir {} MiB en trozos de {} (guarda: dejar ≥ {} MiB) · swap visto: {}".format(
        a.config, a.mb, a.paso, a.reserva, config_vista(sw)), file=sys.stderr, flush=True)

    cam, cam_salida, primero = None, None, None
    if a.con_camara:
        d3 = {}
        if os.path.exists(os.path.join(AQUI, "decision.json")):
            with io.open(os.path.join(AQUI, "decision.json"), encoding="utf-8") as f:
                d3 = json.load(f)
        cam_salida = os.path.join(os.path.dirname(os.path.abspath(salida)), "presion-{}-camara.txt".format(a.config))
        base = shlex.split(os.environ.get("DOJO_CAMARA", "{} {}".format(sys.executable, os.path.join(CAMARA, "camara.py"))))
        seg = a.antes_s + a.sostener_s + 1800      # de sobra: con el archivo en la microSD la presión puede tardar minutos; se detiene abajo
        err = tempfile.TemporaryFile()
        cam = subprocess.Popen(base + ["--fuente", "camara", "--pre", d3.get("pre", "vic"), "--orden", "Milk", "--segundos", "{:g}".format(seg),
                                       "--salida", cam_salida], stdout=subprocess.DEVNULL, stderr=err)
        primero = esperar_primer_cuadro(cam, err)
        if primero is None:
            sys.exit("✗ camara.py no dio su primer cuadro: corre la estación 3 sola para ver por qué")
        time.sleep(a.antes_s)

    trozos, guardados, motivo = ["n,t_s,mb,ms,memavailable_mb,swapfree_mb,pswpin,pswpout,escrito_mb"], [], None
    plantilla = pagina()
    t_ini = time.time()
    pedidos = 0
    while pedidos + a.paso <= a.mb:
        mi = meminfo_kb()
        disp, k = disponible(mi)
        cg = cgroup_disponible()
        if cg is not None:
            disp = min(disp, cg)
        if disp - a.paso < a.reserva:
            zram = "zram" in config_vista(swaps())
            motivo = "guarda: quedan {:.0f} MiB (MemAvailable + el swap libre{}{}); otro trozo de {} dejaría menos de la reserva de {} MiB".format(
                disp, ", el de zram × {:.2f}".format(1 - k) if zram else "", " y el límite del contenedor" if cg is not None else "",
                a.paso, a.reserva)
            break
        t0 = time.time()
        guardados.append(bytearray(plantilla) * (a.paso * MIB // len(plantilla)))   # repetir la plantilla escribe cada página
        ms = (time.time() - t0) * 1000
        pedidos += a.paso
        mi = meminfo_kb()
        pin, pout = vmstat()
        sec = sectores_escritos(a.disco)
        escrito = "" if sec is None or sec0 is None else "{:.1f}".format((sec - sec0) * 512.0 / MIB)
        trozos.append("{},{:.2f},{},{:.1f},{:.0f},{:.0f},{},{},{}".format(len(guardados), time.time() - t_ini, pedidos, ms,
                      mi.get("MemAvailable", 0) / 1024.0, mi.get("SwapFree", 0) / 1024.0, pin - pin0, pout - pout0, escrito))
        if len(guardados) % 8 == 0:
            print("  {} MiB · el último trozo {:.0f} ms · swap usado {:.0f} MiB".format(
                pedidos, ms, (mi.get("SwapTotal", 0) - mi.get("SwapFree", 0)) / 1024.0), file=sys.stderr, flush=True)
    motivo = motivo or "completo: {} MiB en trozos de {} (lo más cerca de {} sin pasarse)".format(pedidos, a.paso, a.mb)
    time.sleep(a.sostener_s)
    t_fin = time.time()
    del guardados[:]
    time.sleep(10)
    mi = meminfo_kb()
    pin, pout = vmstat()
    sec = sectores_escritos(a.disco)
    despues = ["memavailable_mb {:.0f}".format(mi.get("MemAvailable", 0) / 1024.0), "swapfree_mb {:.0f}".format(mi.get("SwapFree", 0) / 1024.0),
               "pswpin_total {}".format(pin - pin0), "pswpout_total {}".format(pout - pout0),
               "escrito_mb_total " + ("" if sec is None or sec0 is None else "{:.1f}".format((sec - sec0) * 512.0 / MIB))]

    camara = ["(sin --con-camara)"]
    if cam is not None:
        cam.send_signal(signal.SIGINT)              # Ctrl+C: camara.py cierra la cámara y escribe su captura
        try:
            cam.wait(timeout=30)
        except subprocess.TimeoutExpired:
            cam.kill()
            cam.wait()
        filas, total = [], []
        if os.path.exists(cam_salida):
            with io.open(cam_salida, encoding="utf-8") as f:
                txt = f.read()
            if "\n### cuadros\n" in txt:
                for l in txt.split("\n### cuadros\n")[1].split("\n### ")[0].splitlines()[1:]:
                    p = l.split(",")
                    if len(p) > 8:
                        filas.append(float(p[1]))
                        total.append((float(p[1]), float(p[8])))
        ini, fin = t_ini - primero, t_fin - primero
        durante = sorted(ms for t, ms in total if ini <= t < fin)
        p99 = durante[min(len(durante) - 1, int(0.99 * len(durante)))] if durante else None
        camara = ["captura " + os.path.basename(cam_salida), "presion_desde_s {:.1f}".format(ini), "presion_hasta_s {:.1f}".format(fin),
                  "fps_antes {}".format(fps_en(filas, 5.0, ini)), "fps_durante {}".format(fps_en(filas, ini, fin)),
                  "fps_despues {}".format(fps_en(filas, fin + 5, max(filas) if filas else fin + 5)),
                  "total_ms_p99_durante {}".format("{:.1f}".format(p99) if p99 is not None else "")]
    cab = "# presion | {} | config {} | pide {} MB | paso {} MB | {} | host {}".format(
        VERSION, a.config, a.mb, a.paso, datetime.datetime.now().astimezone().isoformat(timespec="seconds"), socket.gethostname())
    out = [cab, "", "### antes"] + antes + ["### trozos"] + trozos + ["### alto", "motivo " + motivo, "pedidos_mb {}".format(pedidos),
                                                                         "### despues"] + despues + ["### camara"] + camara + ["### fin"]
    with io.open(salida, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print("✓ {} MiB pedidos · {} → {}".format(pedidos, motivo.split(":")[0], salida), file=sys.stderr)


if __name__ == "__main__":
    main()
