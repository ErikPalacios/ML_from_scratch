#!/usr/bin/env python3
"""La cámara en tiempo real: cada cuadro de la banda → preprocesado → el engine de la estación 2 → veredicto («¿este producto
es el de la orden?»), con el tiempo de cada parte. Corre en la Jetson, en ~/dojo/camara/. Deja
~/dojo/camara/capturas/correr-<fuente>-<pre>.txt.

    python3 ~/dojo/camara/camara.py --info                                   # cv2 con GStreamer, versiones, engine
    python3 ~/dojo/camara/camara.py --fuente camara --pre cpu --orden Milk   # 60 s con la cámara (SEGUNDOS de caso.env)
    python3 ~/dojo/camara/camara.py --fuente camara --pre vic --orden Milk --ver 8080   # y míralo en http://jetson-dojo.local:8080/
    python3 ~/dojo/camara/camara.py --fuente video --pre cpu --cada-cuadro    # el video grabado (banda.mp4 y guion.csv), todos los cuadros

Las partes de cada cuadro (time.perf_counter, en ms):
  espera  lo que se queda bloqueado leyendo el siguiente cuadro (esperarlo y copiarlo a Python);
  pre     BGR → RGB, y con --pre cpu la receta de la estación 4 (lado corto a 256, centro de 224) en Pillow; normalizar;
  inf     el engine (Motor de la estación 2: copiar a la GPU, execute_v2, copiar de vuelta);
  pos     softmax, top-1, veredicto del cuadro, voto, y dibujar/guardar/servir el cuadro cuando toca.
  total = pre + inf + pos: desde que el cuadro llega a Python hasta su veredicto. FPS de punta a punta = cuadros / segundos de reloj.

Dos lectores de cuadros: «opencv» (cv2.VideoCapture con la cadena y CAP_GSTREAMER: el OpenCV 4.1.1 de JetPack trae GStreamer)
y «tubo» (gst-launch-1.0 escribe los cuadros crudos en un tubo y Python los lee: para cuando el cv2 que se importa no trae
GStreamer, como el de un pip install opencv-python, o en el contenedor de la Mac). Por omisión, opencv; si el cv2 dice
«GStreamer: NO», camara.py se detiene (### alto) y dice qué hacer. --lector tubo es el plan B, a propósito.

Ctrl+C cierra bien (suelta la cámara: si no, nvargus-daemon se queda con ella y la siguiente corrida no la abre).
Escrito para Python 3.6 (JetPack 4.6): time.perf_counter (perf_counter_ns es de 3.7), sin dataclasses, sin :=;
socketserver.ThreadingMixIn + HTTPServer (ThreadingHTTPServer es de 3.7).
"""
import argparse
import collections
import csv
import datetime
import io
import json
import os
import platform
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import captura  # noqa: E402
import gst  # noqa: E402
import motor  # noqa: E402
from preprocess import resize_center_crop, to_chw_normalized  # noqa: E402

DOJO = os.path.expanduser("~/dojo")
CAMARA = os.path.join(DOJO, "camara")
SIN_GST = ("el OpenCV de JetPack (paquetes libopencv y libopencv-python, OpenCV 4.1.1) es el que trae GStreamer; uno de pip "
           "(opencv-python) lo tapa y no lo trae: python3 -c 'import cv2; print(cv2.__file__)' dice cuál se importa "
           "(el de JetPack vive en /usr/lib/python3.6/dist-packages). Para probar sin él: --lector tubo")
ARREGLOS = [
    "¿Otro proceso tiene la cámara? (un gst-launch-1.0 o un camara.py que siguen corriendo): ps aux | grep -E 'gst-launch|camara.py'",
    "¿nvargus-daemon quedó colgado? sudo systemctl restart nvargus-daemon, y otra vez",
    "¿Se ve la cámara? bash ~/dojo/camara/probar-camara.sh (ls /dev/video0, dmesg | grep -i imx219)",
    "¿La cadena está bien escrita? python3 ~/dojo/camara/gst.py --imprimir camara cpu, y pruébala con gst-launch-1.0 … ! fakesink",
    "¿El cv2 trae GStreamer? python3 ~/dojo/camara/camara.py --info (o --lector tubo)",
]


# ---------------------------------------------------------------- versiones y lo que dice el sistema
def cv2_gstreamer():
    """(versión de cv2, la línea «GStreamer: …» de su getBuildInformation(), ¿trae GStreamer?)."""
    try:
        import cv2
    except ImportError as e:
        return None, "sin cv2 ({})".format(e), False
    info = cv2.getBuildInformation()
    lineas = [l.strip() for l in info.splitlines() if "GStreamer" in l]
    linea = lineas[0] if lineas else "GStreamer: (no aparece)"
    return cv2.__version__, " ".join(linea.split()), "YES" in linea


def comando(cmd):
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        return p.communicate(timeout=10)[0].strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def versiones(lector):
    import PIL
    cv, linea, _ = cv2_gstreamer()
    gstv = comando(["gst-launch-1.0", "--version"]).splitlines()
    try:
        import tensorrt
        trt = tensorrt.__version__
    except ImportError:
        trt = "no hay"
    l4t = ""
    if os.path.exists("/etc/nv_tegra_release"):
        with open("/etc/nv_tegra_release") as f:
            l4t = f.readline().strip()
    return ["python {}".format(platform.python_version()), "numpy {}".format(np.__version__), "pillow {}".format(PIL.__version__),
            "cv2 {} · {}".format(cv or "no hay", linea), "gstreamer {}".format(gstv[1] if len(gstv) > 1 else "no hay gst-launch-1.0"),
            "tensorrt {}".format(trt), "l4t {}".format(l4t or "no es una Jetson (sin /etc/nv_tegra_release)"), "lector {}".format(lector),
            "preprocess_sha256 {}".format(motor.sha256_de(os.path.join(AQUI, "preprocess.py"))),
            "motor_sha256 {}".format(motor.sha256_de(os.path.join(AQUI, "motor.py")))]


def nvpmodel():
    q = comando(["nvpmodel", "-q"])
    modo = [l for l in q.splitlines() if "Power Mode" in l]
    ident = [l for l in q.splitlines() if l.strip().isdigit()]
    return (modo[0].split(":", 1)[1].strip() if modo else "desconocido"), (ident[0].strip() if ident else "?")


# ---------------------------------------------------------------- lectores de cuadros
class LectorOpenCV(object):
    def __init__(self, cadena):
        import cv2
        self.cap = cv2.VideoCapture(cadena, cv2.CAP_GSTREAMER)
        if not self.cap.isOpened():
            raise IOError("OpenCV no pudo abrir la cadena (cv2.VideoCapture … CAP_GSTREAMER)")

    def leer(self):
        ok, cuadro = self.cap.read()
        return cuadro if ok else None

    def cerrar(self):
        self.cap.release()


class LectorTubo(object):
    """gst-launch-1.0 -q <cadena> con fdsink fd=1: los cuadros BGR crudos, uno tras otro, por la salida estándar."""

    def __init__(self, cadena, ancho, alto):
        self.n = ancho * alto * 3
        self.forma = (alto, ancho, 3)
        self.err = tempfile.TemporaryFile()
        self.p = subprocess.Popen(["gst-launch-1.0", "-q"] + shlex.split(cadena), stdout=subprocess.PIPE, stderr=self.err, bufsize=0)

    def leer(self):
        trozos, falta = [], self.n
        while falta:
            b = self.p.stdout.read(falta)
            if not b:
                return None
            trozos.append(b)
            falta -= len(b)
        return np.frombuffer(b"".join(trozos), dtype=np.uint8).reshape(self.forma)

    def error(self):
        self.err.seek(0)
        return self.err.read().decode("utf-8", "replace").strip()

    def cerrar(self):
        if self.p.poll() is None:
            self.p.terminate()          # SIGTERM: gst-launch-1.0 cierra la cadena (y suelta la cámara)
            try:
                self.p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.p.kill()


# ---------------------------------------------------------------- ver desde la Mac: MJPEG por HTTP
class Escaparate(object):
    """El último cuadro en JPEG, para quien lo pida por HTTP (multipart/x-mixed-replace: el navegador lo muestra como video)."""

    def __init__(self):
        self.jpeg = None
        self.lock = threading.Condition()

    def poner(self, jpeg):
        with self.lock:
            self.jpeg = jpeg
            self.lock.notify_all()

    def esperar(self, timeout=2.0):
        with self.lock:
            self.lock.wait(timeout)
            return self.jpeg


def servir(escaparate, puerto, fps):
    import http.server
    import socketserver

    class Manejador(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path not in ("/", "/stream.mjpg"):
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=cuadro")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            try:
                while True:
                    jpeg = escaparate.esperar()
                    if jpeg is None:
                        continue
                    self.wfile.write(b"--cuadro\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n")
                    self.wfile.write(jpeg + b"\r\n")
                    time.sleep(1.0 / fps)
            except (BrokenPipeError, ConnectionResetError):
                pass

    class Servidor(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    s = Servidor(("0.0.0.0", puerto), Manejador)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def dibujar(rgb, texto, lado_max=640):
    """El cuadro (pequeño) con su veredicto escrito arriba, en JPEG, con Pillow."""
    from PIL import Image, ImageDraw
    im = Image.fromarray(np.ascontiguousarray(rgb))
    if max(im.size) > lado_max:
        k = lado_max / float(max(im.size))
        im = im.resize((int(im.size[0] * k), int(im.size[1] * k)))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, im.size[0], 22], fill=(0, 0, 0))
    d.text((6, 5), texto, fill=(255, 255, 255))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return b.getvalue()


# ---------------------------------------------------------------- el guion del video (hecho en la Mac con hacer-video.py)
def leer_guion(ruta):
    cab, filas = [], []
    with open(ruta, encoding="utf-8") as f:
        for l in f:
            (cab if l.startswith("#") else filas).append(l)
    return cab, list(csv.DictReader(filas))


def producto_en(guion, t):
    for g in guion:
        if float(g["t_ini"]) <= t < float(g["t_fin"]):
            return g
    return None


def softmax(z):
    e = np.exp(z - z.max())
    return e / e.sum()


def alto(salida, cab, motivo, extra, arreglos=None):
    """No se pudo abrir la fuente: la captura dice por qué y qué revisar (### alto), para que la Mac lo lea."""
    arreglos = ARREGLOS if arreglos is None else arreglos
    lineas = [motivo] + extra + (["arreglos:"] + ["  - " + a for a in arreglos] if arreglos else [])
    escribir(salida, captura.texto(cab, [("alto", lineas)]))
    print("✗ " + motivo)
    for x in extra + ["  - " + a for a in arreglos]:
        print(x)
    sys.exit(1)


def escribir(salida, contenido):
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        f.write(contenido)


# ---------------------------------------------------------------- correr
def main():
    motor.salida_utf8()
    cfg = gst.leer_caso()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--info", action="store_true", help="versiones, cv2 con GStreamer, el engine y la decisión de la estación 2")
    ap.add_argument("--fuente", choices=("camara", "video"), default="camara")
    ap.add_argument("--video", default=os.path.join(CAMARA, "video", "banda.mp4"))
    ap.add_argument("--guion", help="el guion.csv del video (por omisión, junto al video)")
    ap.add_argument("--pre", choices=("cpu", "vic"), default="cpu", help="cpu: la receta en Pillow; vic: nvvidconv recorta y escala")
    ap.add_argument("--orden", help="con la cámara: la clase que pide la orden (Milk, Apple…)")
    ap.add_argument("--segundos", type=float, default=float(cfg.get("SEGUNDOS", 60)))
    ap.add_argument("--cada-cuadro", action="store_true", help="con video: todos los cuadros, lo más rápido posible")
    ap.add_argument("--guardar-cada", type=float, default=0, help="cada S segundos, el cuadro con su veredicto en cuadros/")
    ap.add_argument("--ver", type=int, default=0, metavar="PUERTO", help="sirve el video con veredictos en http://<jetson>:PUERTO/")
    ap.add_argument("--engine", help="por omisión, el de decision.json (la estación 2)")
    ap.add_argument("--decision", default=os.path.join(CAMARA, "decision.json"))
    ap.add_argument("--labels", default=os.path.join(DOJO, "modelo", "labels.json"))
    ap.add_argument("--lector", choices=("auto", "opencv", "tubo"), default="auto", help="auto = opencv; tubo = gst-launch-1.0 por un tubo")
    ap.add_argument("--salida")
    a = ap.parse_args()

    cv, linea_gst, cv_gst = cv2_gstreamer()
    lector = a.lector if a.lector != "auto" else "opencv"
    decision = motor.leer_json(a.decision) if os.path.exists(a.decision) else {}
    engine = os.path.expanduser(a.engine or decision.get("engine") or os.path.join(DOJO, "motores", "resnet50-fp16.engine"))
    if a.info:
        for l in versiones(lector):
            print(l)
        print("engine {} ({})".format(engine, "existe" if os.path.exists(engine) else "NO EXISTE"))
        if decision:
            print("decision.json: {} · engine_sha256 {}… · {} FPS de punta a punta en la estación 2".format(
                decision.get("precision"), str(decision.get("engine_sha256"))[:16], decision.get("fps_punta")))
        print("cv2 con GStreamer: {}".format("sí" if cv_gst else "NO: " + SIN_GST))
        return

    salida = a.salida or os.path.join(CAMARA, "capturas", "correr-{}-{}.txt".format(a.fuente, a.pre))
    ahora = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    cab = captura.cabecera(a.fuente, a.pre, ahora, socket.gethostname(), " | cada-cuadro" if a.cada_cuadro else "")
    labels = motor.leer_json(a.labels)
    guion, guion_cab, guion_ruta = [], [], None
    if a.fuente == "video":
        guion_ruta = a.guion or os.path.join(os.path.dirname(a.video), "guion.csv")
        if not os.path.exists(a.video):
            alto(salida, cab, "no existe el video {}".format(a.video), ["hazlo en la Mac con mac/hacer-video.py y llévalo con mac/llevar.sh"], [])
        if os.path.exists(guion_ruta):
            guion_cab, guion = leer_guion(guion_ruta)
    elif a.orden not in labels:
        sys.exit("✗ con la cámara, --orden es una de las 13 clases: {}".format(", ".join(labels)))

    if lector == "opencv" and not cv_gst:
        alto(salida, cab, "el cv2 que importa este Python no trae GStreamer ({}: {})".format(cv or "sin cv2", linea_gst), [SIN_GST], [])
    cadena = gst.cadena(a.fuente, a.pre, cfg, a.video, a.cada_cuadro, lector)
    ancho, alto_px = gst.tamano_salida(a.pre, cfg)
    try:
        m = motor.Motor(engine)
    except (RuntimeError, OSError) as e:
        alto(salida, cab, "no se pudo cargar el engine {}: {}".format(engine, e), ["¿es el de esta Jetson y de TensorRT 8.2.1? python3 ~/dojo/camara/camara.py --info; si no, construir.sh de la estación 2"], [])
    for _ in range(10):
        m(np.zeros((1, 3, cfg["LADO"], cfg["LADO"]), dtype=np.float32))

    try:
        fuente = LectorOpenCV(cadena) if lector == "opencv" else LectorTubo(cadena, ancho, alto_px)
    except IOError as e:
        m.cerrar()
        alto(salida, cab, str(e), ["cadena: " + cadena])

    tegra_txt, tegra = tempfile.TemporaryFile(mode="w+"), None
    if shutil.which("tegrastats"):
        tegra = subprocess.Popen(["tegrastats", "--interval", str(cfg.get("TEGRA_MS", 1000))], stdout=tegra_txt, stderr=subprocess.STDOUT)
    escaparate = Escaparate() if a.ver else None
    servidor = servir(escaparate, a.ver, cfg.get("VER_FPS", 2)) if a.ver else None
    if a.ver:
        print("· viendo en http://{}.local:{}/ (o la IP de la Jetson): solo en tu red".format(socket.gethostname(), a.ver), file=sys.stderr)
    cuadros_dir = os.path.join(CAMARA, "cuadros")
    if a.guardar_cada:
        os.makedirs(cuadros_dir, exist_ok=True)

    umbral, voto = float(cfg["UMBRAL_P"]), captura.Voto(cfg["VOTO_VENTANA"])
    fps_video = float(cfg["CAP_FPS"])
    filas, sumas, veredictos = [], collections.defaultdict(float), collections.Counter()
    proximo_ver = proximo_guardar = proximo_aviso = 0.0
    interrumpido, i = False, 0
    inicio = time.perf_counter()
    try:
        while True:
            t0 = time.perf_counter()
            cuadro = fuente.leer()
            t1 = time.perf_counter()
            if cuadro is None:
                if i == 0:
                    raise IOError("la fuente no dio ni un cuadro" + (": " + fuente.error()[-300:] if lector == "tubo" else ""))
                break                                              # se acabó el video
            reloj = t1 - inicio
            t = i / fps_video if (a.fuente == "video" and a.cada_cuadro) else reloj
            if a.fuente == "video":
                g = producto_en(guion, t) if guion else None
                producto, orden = (int(g["n"]), g["orden"]) if g else (0, "-")
            else:
                producto, orden = 0, a.orden
            rgb = cuadro[:, :, ::-1]                                # OpenCV da BGR; la red se entrenó con RGB
            if a.pre == "cpu":
                from PIL import Image
                x = to_chw_normalized(resize_center_crop(Image.fromarray(rgb)))
            else:
                x = to_chw_normalized(rgb)                          # nvvidconv ya recortó y escaló a 224 × 224
            t2 = time.perf_counter()
            z = m(x[None])[0]
            t3 = time.perf_counter()
            pr = softmax(z.astype(np.float64))
            k = int(pr.argmax())
            top1, p = labels[k], float(pr[k])
            vc = captura.veredicto_cuadro(top1, p, orden, umbral) if orden != "-" else captura.DUDOSO
            vv = voto(vc, producto)
            if a.ver and reloj >= proximo_ver:
                escaparate.poner(dibujar(rgb, "{} {:.2f} · {} · {}".format(top1, p, vc, vv)))
                proximo_ver = reloj + 1.0 / cfg.get("VER_FPS", 2)
            if a.guardar_cada and reloj >= proximo_guardar:
                with open(os.path.join(cuadros_dir, "{}-{}-{:05d}.jpg".format(a.fuente, a.pre, i)), "wb") as f:
                    f.write(dibujar(rgb, "{} {:.2f} · orden {} · {}".format(top1, p, orden, vv)))
                proximo_guardar = reloj + a.guardar_cada
            t4 = time.perf_counter()
            ms = [(t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000, (t4 - t3) * 1000]
            for nombre, v in zip(("espera", "pre", "inf", "pos"), ms):
                sumas[nombre] += v
            veredictos[vv] += 1
            filas.append(captura.fila(i, t, producto, orden, ms[0], ms[1], ms[2], ms[3], top1, p, vc, vv))
            i += 1
            if reloj >= proximo_aviso:
                print("  {} cuadros · {:.0f} s · {:.1f} FPS · último: {} {:.2f} → {}".format(i, reloj, i / max(reloj, 1e-9), top1, p, vv),
                      file=sys.stderr, flush=True)
                proximo_aviso = reloj + 5
            if reloj >= a.segundos and not (a.fuente == "video" and a.cada_cuadro):
                break
    except KeyboardInterrupt:
        interrumpido = True
    except IOError as e:
        fuente.cerrar()
        m.cerrar()
        alto(salida, cab, str(e), ["cadena: " + cadena])
    finally:
        segundos = time.perf_counter() - inicio
        fuente.cerrar()                                             # cap.release(): suelta la cámara (nvargus)
        if tegra:
            tegra.terminate()
            tegra.wait()
        if servidor:
            servidor.shutdown()
    m.cerrar()

    tegra_txt.seek(0)
    tegra_lineas = [l.rstrip() for l in tegra_txt if l.strip()] or ["(sin tegrastats: no es una Jetson)"]
    modo, modo_id = nvpmodel()
    config = ["fuente {}".format(a.fuente), "pre {}".format(a.pre), "cada_cuadro {}".format("si" if a.cada_cuadro else "no"),
              "captura {}x{}@{} flip {} sensor {}".format(cfg["CAP_ANCHO"], cfg["CAP_ALTO"], cfg["CAP_FPS"], cfg.get("CAP_FLIP", 0),
                                                         cfg.get("SENSOR_ID", 0)),
              "a_python {}x{}".format(ancho, alto_px), "entrada {}".format(cfg["LADO"]), "umbral {}".format(umbral),
              "ventana {}".format(cfg["VOTO_VENTANA"]), "segundos_pedidos {}".format(a.segundos),
              "nvpmodel {} ({})".format(modo, modo_id)]
    if a.fuente == "video":
        config += ["video {}".format(a.video), "video_sha256 {}".format(motor.sha256_de(a.video)),
                   "guion {}".format(guion_ruta if guion else "no hay (sin exactitud por producto)")]
        if guion:
            config += ["guion_sha256 {}".format(motor.sha256_de(guion_ruta))] + [l.rstrip() for l in guion_cab]
    else:
        config.append("orden {}".format(a.orden))
    labels_sha = motor.sha256_de(a.labels)
    secciones = [
        ("versiones", versiones(lector)),
        ("engine", ["ruta {}".format(engine), "bytes {}".format(os.path.getsize(engine)), "sha256 {}".format(motor.sha256_de(engine)),
                    "precision {}".format(decision.get("precision", "?")), "labels_sha256 {}".format(labels_sha),
                    "decision_engine_sha256 {}".format(decision.get("engine_sha256", "?"))] + m.describir()),
        ("gst", [cadena]),
        ("config", config),
        ("cuadros", [captura.COLUMNAS] + filas),
        ("tegrastats", tegra_lineas),
        ("resumen", captura.resumen(i, segundos, sumas, veredictos, interrumpido)),
    ]
    escribir(salida, captura.texto(cab, secciones))
    print("✓ {} cuadros en {:.1f} s · {:.1f} FPS de punta a punta · pre {:.1f} · inf {:.1f} · pos {:.1f} ms (medias){} → {}".format(
        i, segundos, i / segundos if segundos else 0, sumas["pre"] / max(i, 1), sumas["inf"] / max(i, 1), sumas["pos"] / max(i, 1),
        " · interrumpido con Ctrl+C" if interrumpido else "", salida))


if __name__ == "__main__":
    main()
