#!/usr/bin/env python3
"""El presupuesto de la memoria, medido por escalones: levanta las piezas de la pipeline de la estación 3 una por una y mide
lo que costó cada una como la caída de MemAvailable. Corre en la Jetson, en ~/dojo/memoria/. ≈ 2 min. Usa la cámara.

    ssh -t jetson-dojo 'sudo -v && python3 ~/dojo/memoria/escalones.py'     # con sudo: drop_caches y nvmap
    python3 ~/dojo/memoria/escalones.py --sin-drop                          # sin sudo (no vacía la page cache)
    python3 /jetson/escalones.py --falso                                    # en el contenedor de la Mac: sin GPU ni cámara

Los escalones (cada uno se suma al anterior, menos el último):
  0 reposo     nada del Dojo corriendo. Con sudo, antes vacía la page cache (sync; echo 3 > /proc/sys/vm/drop_caches) para
               empezar todos desde el mismo lugar.
  1 gstreamer  la cadena de cámara de la estación 3 (gst.py, con el preprocesado de su decision.json) hasta un fakesink, con
               gst-launch-1.0 en segundo plano. Incluye lo que crece nvargus-daemon al abrir la cámara.
  2 cuda       un proceso hijo (cuda_ctx.py) crea el contexto de CUDA con cudaFree(0) y se queda dormido.
  3 engine     el mismo hijo carga el engine de la estación 2 con motor.py (deserializar, contexto de ejecución, buffers) y
               corre una inferencia.
  4 pipeline   se apaga todo lo anterior y corre la pipeline completa de la estación 3 (camara.py con la cámara, 40 s); se
               mide a los 20 s de su primer cuadro.
En cada escalón: espera ASENTAR s a que se asiente, toma LECTURAS lecturas de MemAvailable, una por segundo, y guarda
/proc/meminfo completo, una línea de tegrastats, el RSS (VmRSS) de los procesos del Dojo y de nvargus-daemon, y, con sudo, lo
que cada proceso tiene en nvmap (/sys/kernel/debug/nvmap/iovmm/clients: la memoria que el driver de la GPU le dio).

Por qué MemAvailable y no MemFree: MemFree es la RAM que nadie usa, ni para la page cache (copias de archivos que Linux guarda
por si se vuelven a leer). La page cache se devuelve en cuanto alguien pide memoria, así que MemFree baja aunque haya lugar.
MemAvailable es la estimación del kernel de cuánto puede pedir un programa nuevo sin que nadie se vaya a swap. Y por qué no el
RSS: en la Jetson la memoria de la GPU es la misma RAM, y el RSS de un proceso no cuenta (o cuenta a medias) lo que el driver le
reservó para la GPU; MemAvailable y tegrastats sí lo ven.

Deja ~/dojo/memoria/capturas/escalones.txt (y la captura de camara.py del escalón 4 en capturas/escalones-camara.txt).
Escrito para Python 3.6 (JetPack 4.6): sin dataclasses, sin «from __future__ import annotations», sin :=, sin capture_output.
"""
import argparse
import datetime
import io
import json
import os
import select
import shlex
import signal
import socket
import subprocess
import sys
import tempfile
import time

VERSION = "escalones.py v1"
MEDIDA = "MemAvailable"          # la que se mide (no MemFree: la page cache se devuelve)
AQUI = os.path.dirname(os.path.abspath(__file__))
DOJO = os.path.dirname(AQUI)
CAMARA = os.path.join(DOJO, "camara")
CAPTURAS = os.path.join(AQUI, "capturas")
NVMAP = "/sys/kernel/debug/nvmap/iovmm/clients"
ORDEN_ARGS = ["--orden", "Milk"]


def ahora_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def salida_utf8():
    for nombre in ("stdout", "stderr"):
        flujo = getattr(sys, nombre)
        if (flujo.encoding or "").lower().replace("-", "") != "utf8":
            setattr(sys, nombre, io.TextIOWrapper(flujo.buffer, encoding="utf-8", line_buffering=True))


def aviso(texto):
    print(texto, file=sys.stderr, flush=True)


def comando(cmd, timeout=15):
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        return p.communicate(timeout=timeout)[0].strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def meminfo():
    """/proc/meminfo como lista de líneas y como {clave: kB}."""
    with open("/proc/meminfo") as f:
        lineas = [l.rstrip() for l in f]
    d = {}
    for l in lineas:
        k, _, v = l.partition(":")
        partes = v.split()
        if partes and partes[0].isdigit():
            d[k] = int(partes[0])
    return lineas, d


def linea_tegrastats():
    """Una línea de tegrastats (espera hasta 3 s), o un texto que dice por qué no hay."""
    try:
        p = subprocess.Popen((como_root([]) if puede_sudo() else []) + ["tegrastats", "--interval", "1000"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             universal_newlines=True, start_new_session=True)
    except OSError:
        return "(sin tegrastats: no es una Jetson)"
    try:
        listo, _, _ = select.select([p.stdout], [], [], 3.0)
        return p.stdout.readline().strip() if listo else "(tegrastats no escribió en 3 s)"
    finally:
        p.terminate()
        try:
            p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            p.kill()


def procesos():
    """[(nombre, pid, VmRSS kB)] de los procesos que importan: los del Dojo, gst-launch-1.0 y nvargus-daemon."""
    out = []
    for pid in sorted((int(x) for x in os.listdir("/proc") if x.isdigit())):
        try:
            with open("/proc/{}/comm".format(pid)) as f:
                comm = f.read().strip()
            with open("/proc/{}/cmdline".format(pid), "rb") as f:
                cmd = f.read().replace(b"\0", b" ").decode("utf-8", "replace")
            if pid == os.getpid():
                continue
            nombre = None
            if comm in ("gst-launch-1.0", "nvargus-daemon", "tegrastats"):
                nombre = comm
            else:
                for s in ("cuda_ctx.py", "camara.py", "presion.py"):
                    if s in cmd:
                        nombre = "python3:" + s
            if not nombre:
                continue
            rss = None
            with open("/proc/{}/status".format(pid)) as f:
                for l in f:
                    if l.startswith("VmRSS:"):
                        rss = int(l.split()[1])
            if rss is not None:
                out.append((nombre, pid, rss))
        except (OSError, IOError, ValueError):
            continue                                 # el proceso terminó mientras se leía
    return out


def como_root(cmd):
    """Un comando con permisos de root: tal cual si ya eres root; si no, con «sudo -n» (sin preguntar: haz sudo -v antes)."""
    return cmd if os.geteuid() == 0 else ["sudo", "-n"] + cmd


def puede_sudo():
    if os.geteuid() == 0:
        return True
    try:
        return subprocess.call(["sudo", "-n", "true"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0
    except OSError:
        return False


def nvmap(sudo):
    if not sudo:
        return ["(sin sudo: no se lee {})".format(NVMAP)]
    t = comando(como_root(["cat", NVMAP]))
    return t.splitlines() or ["(vacío o no existe {} en este kernel)".format(NVMAP)]


def medir(nombre, sudo, asentar, lecturas, detalle):
    """Un escalón: espera, toma las lecturas de MEDIDA y guarda la foto de la memoria. Regresa sus líneas y la media en MiB."""
    if asentar:
        time.sleep(asentar)
    valores = []
    for i in range(lecturas):
        valores.append(meminfo()[1].get(MEDIDA, 0))
        if i < lecturas - 1:
            time.sleep(1)
    lineas, _ = meminfo()
    media = sum(valores) / float(len(valores)) / 1024.0
    out = ["detalle " + d for d in detalle]
    out += ["lecturas_kb " + " ".join(str(v) for v in valores), "media_mb {:.1f}".format(media)]
    out += ["meminfo " + l for l in lineas]
    out.append("tegrastats " + linea_tegrastats())
    out += ["rss {} {} {}".format(n, p, r) for n, p, r in procesos()] or ["rss (ningún proceso del Dojo)"]
    out += ["nvmap " + l for l in nvmap(sudo)]
    aviso("  {:<10} {} = {:,.0f} MiB".format(nombre, MEDIDA, media))
    return out, media


class Hijo(object):
    """cuda_ctx.py: el contexto de CUDA (y luego el engine) en un proceso aparte que se queda vivo."""

    def __init__(self, falso):
        cmd = [sys.executable, os.path.join(AQUI, "cuda_ctx.py")] + (["--falso"] if falso else [])
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  universal_newlines=True, bufsize=1)

    def respuesta(self, timeout=180):
        listo, _, _ = select.select([self.p.stdout], [], [], timeout)
        r = self.p.stdout.readline().strip() if listo else "error sin respuesta en {} s".format(timeout)
        if not r.startswith("listo"):
            raise RuntimeError("cuda_ctx.py: " + (r or "terminó sin decir nada (¿libcudart? ¿TensorRT?)"))
        return r

    def orden(self, texto):
        self.p.stdin.write(texto + "\n")
        self.p.stdin.flush()
        return self.respuesta()

    def cerrar(self):
        if self.p.poll() is None:
            try:
                self.p.stdin.write("salir\n")
                self.p.stdin.flush()
                self.p.wait(timeout=10)
            except (OSError, IOError, subprocess.TimeoutExpired):
                self.p.kill()


def parar(p, senal=signal.SIGINT, espera=10):
    """Detiene un proceso con la señal dada (SIGINT: gst-launch -e cierra la cadena en orden y suelta la cámara)."""
    if p is None or p.poll() is not None:
        return
    p.send_signal(senal)
    try:
        p.wait(timeout=espera)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()


def leer_decisiones(ruta3):
    """La decisión de la estación 3 (pre, engine_sha256) y la de la estación 2 que dejó la 3 en ~/dojo/camara/ (la ruta)."""
    with io.open(ruta3, encoding="utf-8") as f:
        d3 = json.load(f)
    ruta2 = os.path.join(CAMARA, "decision.json")
    d2 = {}
    if os.path.exists(ruta2):
        with io.open(ruta2, encoding="utf-8") as f:
            d2 = json.load(f)
    return d3, d2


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


def sha256_de(ruta):
    import hashlib
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def main():
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--falso", action="store_true", help="sin GPU ni cámara: en el contenedor de la Mac (nada es una medición)")
    ap.add_argument("--sin-drop", action="store_true", help="no vaciar la page cache antes del reposo")
    ap.add_argument("--decision", default=os.path.join(AQUI, "decision.json"), help="la decisión de la estación 3")
    ap.add_argument("--asentar", type=float, default=3)
    ap.add_argument("--lecturas", type=int, default=5)
    ap.add_argument("--pipeline-s", type=float, default=40, help="cuánto corre camara.py en el escalón 4")
    ap.add_argument("--medir-a", type=float, default=20, help="a cuántos segundos de su primer cuadro se mide el escalón 4")
    ap.add_argument("--salida", default=os.path.join(CAPTURAS, "escalones.txt"))
    a = ap.parse_args()

    if not os.path.exists(os.path.join(CAMARA, "camara.py")):
        sys.exit("✗ no está la estación 3 en {}: corre su llevar.sh (y su hoja de corrida) antes".format(CAMARA))
    sys.path.insert(0, CAMARA)
    import gst  # noqa: E402  (las cadenas de la estación 3, con su caso.env)
    d3, d2 = leer_decisiones(a.decision)
    pre = d3.get("pre", "vic")
    engine = os.path.expanduser(d2.get("engine") or "~/dojo/motores/resnet50-fp16.engine")
    if not os.path.exists(engine):
        sys.exit("✗ no está el engine {} (lo dice ~/dojo/camara/decision.json, de la estación 2)".format(engine))
    sha = sha256_de(engine)
    if sha != d3.get("engine_sha256") and not a.falso:
        sys.exit("✗ el engine {} (sha256 {}…) no es el de la decisión de la estación 3 ({}…): ¿se reconstruyó? Corre la estación 3 "
                 "con este engine o trae su decision.json".format(engine, sha[:16], str(d3.get("engine_sha256"))[:16]))
    otros = [n for n, _, _ in procesos() if n.startswith("python3:") or n == "gst-launch-1.0"]
    if otros:
        sys.exit("✗ ya hay algo del Dojo corriendo ({}): ciérralo antes; el reposo tiene que ser reposo".format(", ".join(otros)))
    cfg = gst.leer_caso()
    cadena = gst.cadena("camara", pre, cfg, None, False, "opencv")
    cadena = cadena[:cadena.index("appsink")] + "fakesink sync=false"
    camara_cmd = shlex.split(os.environ.get("DOJO_CAMARA", "{} {}".format(sys.executable, os.path.join(CAMARA, "camara.py"))))
    sudo = puede_sudo()

    q = comando(["nvpmodel", "-q"]).splitlines()
    modo = [l.split(":", 1)[1].strip() for l in q if "Power Mode" in l]
    ident = [l.strip() for l in q if l.strip().isdigit()]
    l4t = ""
    if os.path.exists("/etc/nv_tegra_release"):
        with open("/etc/nv_tegra_release") as f:
            l4t = f.readline().strip()
    drop = "no (--sin-drop)" if a.sin_drop else ("si" if sudo else "no (sin sudo: corre sudo -v antes)")
    if drop == "si" and subprocess.call(como_root(["sh", "-c", "sync; echo 3 > /proc/sys/vm/drop_caches"]), stderr=subprocess.DEVNULL) != 0:
        drop = "no (falló: ¿un contenedor sin permiso para /proc/sys/vm?)"
    sistema = ["medida " + MEDIDA, "default_target " + (comando(["systemctl", "get-default"]) or "?"),
               "nvpmodel {} ({})".format(modo[0] if modo else "desconocido", ident[0] if ident else "?"),
               "l4t " + (l4t or "no es una Jetson"), "kernel " + os.uname()[2], "drop_caches " + drop, "sudo " + ("si" if sudo else "no"),
               "falso " + ("si: sin GPU ni cámara, NADA de esto es una medición" if a.falso else "no"),
               "pre " + pre, "engine " + engine, "engine_bytes {}".format(os.path.getsize(engine)), "engine_sha256 " + sha,
               "decision_engine_sha256 {}".format(d3.get("engine_sha256")), "asentar_s {:g}".format(a.asentar),
               "lecturas {}".format(a.lecturas)]
    secciones = [("sistema", sistema)]
    resumen = []
    gstp = hijo = cam = None
    aviso("· escalones ({}): {} lecturas de {} por escalón".format("FALSO" if a.falso else "Jetson", a.lecturas, MEDIDA))
    try:
        lineas, m = medir("reposo", sudo, a.asentar, a.lecturas, ["nada del Dojo corriendo"])
        secciones.append(("escalon reposo", lineas))
        resumen.append("reposo {:.1f}".format(m))

        gstp = subprocess.Popen(["gst-launch-1.0", "-e", "-q"] + shlex.split(cadena), stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, start_new_session=True)
        time.sleep(2)
        if gstp.poll() is not None:
            raise RuntimeError("gst-launch-1.0 terminó al arrancar: " + gstp.stderr.read().decode("utf-8", "replace")[-300:])
        lineas, m = medir("gstreamer", sudo, a.asentar, a.lecturas, ["gst-launch-1.0 -e " + cadena])
        secciones.append(("escalon gstreamer", lineas))
        resumen.append("gstreamer {:.1f}".format(m))

        hijo = Hijo(a.falso)
        r = hijo.respuesta()
        lineas, m = medir("cuda", sudo, a.asentar, a.lecturas, ["cuda_ctx.py: " + r])
        secciones.append(("escalon cuda", lineas))
        resumen.append("cuda {:.1f}".format(m))

        r = hijo.orden("engine " + engine)
        lineas, m = medir("engine", sudo, a.asentar, a.lecturas, ["cuda_ctx.py: " + r])
        secciones.append(("escalon engine", lineas))
        resumen.append("engine {:.1f}".format(m))

        hijo.cerrar()
        parar(gstp)
        hijo = gstp = None
        time.sleep(a.asentar)
        salida_cam = os.path.join(CAPTURAS, "escalones-camara.txt")
        cmd = camara_cmd + ["--fuente", "camara", "--pre", pre] + ORDEN_ARGS + ["--segundos", "{:g}".format(a.pipeline_s), "--salida", salida_cam]
        err = tempfile.TemporaryFile()
        cam = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=err)
        primero = esperar_primer_cuadro(cam, err)
        if primero is None:
            raise RuntimeError("camara.py no dio su primer cuadro (código {}): corre la estación 3 sola para ver por qué".format(cam.poll()))
        espera = max(0.0, primero + a.medir_a - time.time())
        lineas, m = medir("pipeline", sudo, espera, a.lecturas,
                          [" ".join(os.path.basename(x) if x.endswith(".py") else x for x in cmd[1:]),
                           "medido a los {:g} s de su primer cuadro".format(a.medir_a)])
        cam.wait()
        if os.path.exists(salida_cam):
            with io.open(salida_cam, encoding="utf-8") as f:
                res = f.read().split("\n### resumen\n")
            lineas += ["camara " + l for l in (res[1].split("\n### fin")[0].splitlines() if len(res) > 1 else ["(sin ### resumen)"])]
        secciones.append(("escalon pipeline", lineas))
        resumen.append("pipeline {:.1f}".format(m))
        cam = None
    finally:
        if hijo:
            hijo.cerrar()
        parar(gstp)
        parar(cam)
    secciones.append(("resumen", ["{} {}".format("escalon", "media_mb")] + resumen))
    cab = "# escalones | {} | {} | host {}{}".format(VERSION, ahora_iso(), socket.gethostname(), " | FALSO (contenedor)" if a.falso else "")
    out = [cab, ""]
    for nombre, lineas in secciones:
        out.append("### " + nombre)
        out.extend(lineas)
    out.append("### fin")
    os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
    with io.open(a.salida, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    aviso("✓ {} escalones → {}".format(len(resumen), a.salida))


if __name__ == "__main__":
    main()
