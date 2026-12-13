"""Escribe las MUESTRAS del kit (kits/borde-camara/mundo/muestras/ y entrada/): las capturas de probar-camara.sh y de
camara.py, con la forma exacta, la decisión de la estación 2 y el guion del video. No son de ninguna Jetson: sus números son
del kit, y su cabecera lo dice («MUESTRA del kit»).

    python3 hacer_muestras.py <guion.csv que dejó mac/hacer-video.py con las fotos de la estación 4>

- Las de camara.py se escriben con el MISMO código que usa camara.py para escribir las suyas (jetson/captura.py: cabecera, fila,
  resumen, texto, el voto) y la misma cadena de GStreamer (jetson/gst.py). Lo que cambia son los números: los tiempos y las
  predicciones de cada cuadro salen de una simulación con semilla (abajo), no de una Jetson.
- La simulación de la cámara: los cuadros llegan cada 1000 / CAP_FPS ms; Python toma el más nuevo cuando termina el anterior
  (appsink drop=true max-buffers=1) o espera al siguiente; sin drop, los toma todos en orden (la cola). Los ms de cada parte
  son supuestos razonados: inferencia ≈ 31.3 ms (la ms_inf de la muestra FP16 de la estación 2), preprocesado en la CPU ≈ 19.6 ms
  (Pillow redimensionando 1280 × 720 en un Cortex-A57: [supuesto]; en la Mac, en Docker, midió ≈ 10.5 ms), con el VIC ≈ 2.9 ms
  (solo voltear y normalizar 224 × 224), posproceso ≈ 0.45 ms.
- probar-camara.txt: la forma de los textos de Argus (GST_ARGUS…), fpsdisplaysink, dmesg y gst-inspect sale de las fuentes de
  mundo/muestras/LEEME.md; lo que no se pudo confirmar está marcado allí.
- La decisión de la estación 2 (entrada/estacion2/decision.json) es la que da el pipeline de la solución de la estación 2 con
  SUS muestras (se corre aquí mismo, en una carpeta temporal).
"""
import collections
import json
import math
import random
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-camara"
B2, B2SOL = SOL.parent / "borde-tensorrt", SOL.parent / "borde-tensorrt-solucion"
M = KIT / "mundo" / "muestras"
sys.path[:0] = [str(KIT / "jetson"), str(SOL / "pipeline"), str(KIT)]
import captura  # noqa: E402  (jetson/captura.py: lo mismo que usa camara.py)
import gst  # noqa: E402

MUESTRA = "MUESTRA del kit"
HOST = "jetson-dojo"
INICIO = datetime(2026, 12, 13, 10, 0, 0)
CLASES = ["Juice", "Yoghurt", "Milk", "Soy-Milk", "Soyghurt", "Apple", "Melon", "Pear", "Satsumas", "Orange", "Pepper", "Tomato", "Potato"]
PARECIDAS = {"Juice": ["Milk", "Soy-Milk"], "Yoghurt": ["Soyghurt", "Milk"], "Milk": ["Soy-Milk", "Yoghurt"], "Soy-Milk": ["Milk", "Juice"],
             "Soyghurt": ["Yoghurt", "Soy-Milk"], "Apple": ["Pear", "Tomato"], "Melon": ["Pear", "Potato"], "Pear": ["Apple", "Melon"],
             "Satsumas": ["Orange", "Apple"], "Orange": ["Satsumas", "Apple"], "Pepper": ["Tomato", "Apple"], "Tomato": ["Pepper", "Apple"],
             "Potato": ["Melon", "Pear"]}
L4T = "# R32 (release), REVISION: 7.1, GCID: 29818004, BOARD: t210ref, EABI: aarch64, DATE: Sat Feb 19 17:05:08 UTC 2022"
ENGINE_BYTES = 49208516      # el engine FP16 de las muestras de la estación 2


def leer_env(p):
    out = {}
    for linea in p.read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%S-06:00")


# ---------------------------------------------------------------- la decisión de la estación 2 (su pipeline con sus muestras)
def decision_e2():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d) / "b2"
        shutil.copytree(B2, d, ignore=shutil.ignore_patterns(".taller", "__pycache__", ".respaldo", "pipeline"))
        shutil.copytree(B2SOL / "pipeline", d / "pipeline")
        for s in ("motores", "exactitud", "tabla"):
            subprocess.run([sys.executable, f"pipeline/{s}.py"], cwd=d, check=True, capture_output=True)
        return (d / "decision.json").read_text()


# ---------------------------------------------------------------- tegrastats (la forma de la estación 2, con VIC_FREQ)
def tegra(rng, n, *, ram0, ram1, gpu_pct, vic_pct, cpu0=(70, 98), temp0=33.0, temp1=46.0):
    out = []
    for i in range(n):
        f = i / max(1, n - 1)
        ram = int(ram0 + (ram1 - ram0) * f + rng.randint(-8, 8))
        cpus = [f"{rng.randint(*cpu0) if c == 0 else rng.randint(8, 35)}%@1479" for c in range(4)]
        g = max(0, min(99, gpu_pct + rng.randint(-6, 3)))
        v = max(0, min(99, vic_pct + rng.randint(-3, 3)))
        t = temp0 + (temp1 - temp0) * (1 - math.exp(-3 * f))
        pin = int(4300 + 2600 * g / 99 + rng.randint(-60, 60))
        pgpu, pcpu = int((pin - 1900) * 0.58), int(pin * 0.22)
        out.append(f"RAM {ram}/3956MB (lfb {rng.randint(60, 180)}x4MB) SWAP 0/1978MB (cached 0MB) IRAM 0/252kB(lfb 252kB) "
                   f"CPU [{','.join(cpus)}] EMC_FREQ 0%@1600 GR3D_FREQ {g}%@921 VIC_FREQ {v}%@627 APE 25 PLL@{t - 2:.1f}C CPU@{t:.1f}C "
                   f"PMIC@50C GPU@{t - 1.5:.1f}C AO@{t + 5:.1f}C thermal@{t - 1:.2f}C POM_5V_IN {pin}/{pin - 40} POM_5V_GPU {pgpu}/{pgpu - 20} "
                   f"POM_5V_CPU {pcpu}/{pcpu - 5}")
    return out


# ---------------------------------------------------------------- las predicciones de cada cuadro
def prediccion(rng, clase, j, por_prod, bien, forzar=None):
    """Lo que diría la red en el cuadro j de un producto de `clase`: entrando o saliendo (el 20 % de cada lado) se ve a medias
    y casi siempre duda; en el centro, su clase con probabilidad `bien`, o una parecida."""
    if forzar:
        return forzar
    borde = j < 0.2 * por_prod or j >= 0.8 * por_prod
    if borde:
        if rng.random() < 0.12:
            return rng.choice(CLASES), rng.uniform(0.6, 0.74)
        return rng.choice(CLASES), rng.uniform(0.18, 0.56)
    if rng.random() < bien:
        return clase, min(0.999, rng.uniform(0.72, 0.99))
    return rng.choice(PARECIDAS[clase]), rng.uniform(0.4, 0.72)


def video(rng, guion, *, pre, bien, flicker, bgr=None):
    """Los cuadros de una corrida --cada-cuadro del video: [(producto, orden, top1, p)]. flicker: {n: j} cuadros de borde con la
    clase de la orden a 0.66 (con ventana 1 un solo cuadro decide → falso ok). bgr: {n: clase} los productos que con los
    canales volteados la red ve como otra clase."""
    por_prod = round(float(guion[0]["t_fin"]) * 30)
    out = []
    for g in guion:
        n, clase, orden = int(g["n"]), g["clase"], g["orden"]
        for j in range(por_prod):
            forzar = None
            if n in flicker:
                if j < flicker[n]:
                    forzar = (rng.choice(CLASES), rng.uniform(0.18, 0.5))
                elif j == flicker[n]:
                    forzar = (orden, 0.66 if pre == "cpu" else 0.64)
            if bgr and n in bgr and 0.2 * por_prod <= j < 0.8 * por_prod:
                forzar = (bgr[n], rng.uniform(0.62, 0.9)) if rng.random() < 0.85 else None
            out.append((n, orden) + prediccion(rng, clase, j, por_prod, bien, forzar))
    return out


def tiempos_cuadro(rng, pre):
    p = max(1.5, rng.gauss(19.6, 1.1) + (rng.uniform(4, 9) if rng.random() < 0.012 else 0)) if pre == "cpu" else max(1.8, rng.gauss(2.9, 0.25))
    return p, max(29.5, rng.gauss(31.3, 0.45) + (rng.uniform(2, 6) if rng.random() < 0.008 else 0)), max(0.25, rng.gauss(0.45, 0.07))


def simular_camara(rng, pre, segundos, fps, drop=True):
    """La cámara da un cuadro cada periodo; Python lo toma cuando termina el anterior. Con drop, el más nuevo (o espera el
    siguiente); sin drop, todos en orden (se apilan). Regresa [(t, espera, pre, inf, pos)] con t en segundos de reloj."""
    periodo = 1000.0 / fps
    copia = 1.5 if pre == "cpu" else 0.6
    ahora, ultimo, out = 0.0, -1, []
    while ahora < segundos * 1000:
        if drop:
            nuevo = int(ahora // periodo)
            if nuevo > ultimo:
                espera, ultimo = copia + abs(rng.gauss(0, 0.25)), nuevo
            else:
                ultimo += 1
                espera = ultimo * periodo - ahora + copia + abs(rng.gauss(0, 0.2))
        else:
            ultimo += 1
            espera = max(0.0, ultimo * periodo - ahora) + 0.25 + abs(rng.gauss(0, 0.05))
        p, i, q = tiempos_cuadro(rng, pre)
        out.append((ahora / 1000 + espera / 1000, espera, p, i, q))
        ahora += espera + p + i + q
    return out


# ---------------------------------------------------------------- una captura de camara.py
def correr(rng, cfg, e2, *, fuente, pre, t0, filas_pred, tiempos, cada_cuadro, guion_txt=None, guion_path=None, orden=None,
           gst_txt=None, ram=(1610, 1690), segundos=None, vic=None):
    cab = captura.cabecera(fuente, pre, iso(t0), HOST, " | cada-cuadro" if cada_cuadro else "") + " | " + MUESTRA
    voto = captura.Voto(int(cfg["VOTO_VENTANA"]))
    umbral = float(cfg["UMBRAL_P"])
    filas, sumas, ver = [], collections.defaultdict(float), collections.Counter()
    for i, ((t, espera, p_ms, i_ms, q_ms), (producto, orden_f, top1, p)) in enumerate(zip(tiempos, filas_pred)):
        vc = captura.veredicto_cuadro(top1, p, orden_f, umbral)
        vv = voto(vc, producto)
        filas.append(captura.fila(i, t, producto, orden_f, espera, p_ms, i_ms, q_ms, top1, p, vc, vv))
        for k, v in zip(("espera", "pre", "inf", "pos"), (espera, p_ms, i_ms, q_ms)):
            sumas[k] += v
        ver[vv] += 1
    n = len(filas)
    seg = segundos if segundos else (tiempos[-1][0] + (tiempos[-1][2] + tiempos[-1][3] + tiempos[-1][4]) / 1000)
    c_int = {k: int(v) if str(v).isdigit() else v for k, v in cfg.items()}
    cadena = gst_txt or gst.cadena(fuente, pre, c_int, "/home/dojo/dojo/camara/video/banda.mp4", cada_cuadro, "opencv")
    ancho, alto = gst.tamano_salida(pre, c_int)
    config = [f"fuente {fuente}", f"pre {pre}", f"cada_cuadro {'si' if cada_cuadro else 'no'}",
              f"captura {cfg['CAP_ANCHO']}x{cfg['CAP_ALTO']}@{cfg['CAP_FPS']} flip {cfg['CAP_FLIP']} sensor {cfg['SENSOR_ID']}",
              f"a_python {ancho}x{alto}", f"entrada {cfg['LADO']}", f"umbral {umbral}", f"ventana {cfg['VOTO_VENTANA']}",
              f"segundos_pedidos {float(cfg['SEGUNDOS']) if fuente == 'camara' else 60.0}", "nvpmodel MAXN (0)"]
    if fuente == "video":
        import hashlib
        config += ["video /home/dojo/dojo/camara/video/banda.mp4", "video_sha256 " + hashlib.sha256(b"muestra banda.mp4").hexdigest(),
                   "guion /home/dojo/dojo/camara/video/guion.csv", "guion_sha256 " + hashlib.sha256(guion_path.read_bytes()).hexdigest()]
        config += [l for l in guion_txt.splitlines() if l.startswith("#")]
    else:
        config.append(f"orden {orden}")
    versiones = ["python 3.6.9", "numpy 1.13.3", "pillow 8.4.0", "cv2 4.1.1 · GStreamer: YES (1.14.5)", "gstreamer GStreamer 1.14.5",
                 "tensorrt 8.2.1.8", f"l4t {L4T}", "lector opencv", f"preprocess_sha256 {cfg['PREPROCESS_SHA256']}",
                 f"motor_sha256 {cfg['MOTOR_SHA256']}"]
    engine = ["ruta /home/dojo/dojo/motores/resnet50-fp16.engine", f"bytes {ENGINE_BYTES}", f"sha256 {e2['engine_sha256']}", "precision fp16",
              f"labels_sha256 {e2['labels_sha256']}", f"decision_engine_sha256 {e2['engine_sha256']}", "entrada input 1x3x224x224 float32",
              "salida logits 1x13 float32"]
    vic_pct = vic if vic is not None else (24 if pre == "vic" else 9)
    tg = tegra(rng, max(2, int(seg)), ram0=ram[0], ram1=ram[1], gpu_pct=int(99 * 31.3 / (1000 * seg / max(n, 1))), vic_pct=vic_pct)
    secs = [("versiones", versiones), ("engine", engine), ("gst", [cadena]), ("config", config), ("cuadros", [captura.COLUMNAS] + filas),
            ("tegrastats", tg), ("resumen", captura.resumen(n, seg, sumas, ver))]
    return captura.texto(cab, secs)


# ---------------------------------------------------------------- probar-camara.sh
ARGUS_MODOS = [(3264, 2464, "21.000000", 47619048), (3264, 1848, "28.000001", 35714284), (1920, 1080, "29.999999", 33333334),
               (1640, 1232, "29.999999", 33333334), (1280, 720, "59.999999", 16666667)]


def argus_modos():
    out = ["GST_ARGUS: Creating output stream", "CONSUMER: Waiting until producer is connected...", "GST_ARGUS: Available Sensor modes :"]
    for w, h, fr, dur in ARGUS_MODOS:
        out.append(f"GST_ARGUS: {w} x {h} FR = {fr} fps Duration = {dur} ; Analog Gain range min 1.000000, max 10.625000; "
                   "Exposure Range min 13000, max 683709000;")
    out += ["GST_ARGUS: Running with following settings:", "   Camera index = 0 ", "   Camera mode  = 4 ", "   Output Stream W = 1280 H = 720 ",
            "   seconds to Run    = 0 ", "   Frame Rate = 59.999999 ", "GST_ARGUS: Setup Complete, Starting captures for 0 seconds",
            "GST_ARGUS: Starting repeat capture requests.", "CONSUMER: Producer has connected; continuing."]
    return out


def probar_camara(t0, falla=False):
    caps = "video/x-raw(memory:NVMM), width=1280, height=720, framerate=30/1, format=NV12"
    inicio = ["Setting pipeline to PAUSED ...", "Pipeline is live and does not need PREROLL ...", "Setting pipeline to PLAYING ...",
              "New clock: GstSystemClock"]
    error = ("Error generated. /dvs/git/dirty/git-master_linux/multimedia/nvgstreamer/gst-nvarguscamera/gstnvarguscamerasrc.cpp, "
             "execute:645 Failed to create CaptureSession")
    cierre = ["Got EOS from element \"pipeline0\".", "Execution ended after 0:00:{}", "Setting pipeline to PAUSED ...",
              "Setting pipeline to READY ...", "Setting pipeline to NULL ...", "Freeing pipeline ..."]
    L = [f"# probar-camara | probar-camara.sh v1 | {iso(t0)} | host {HOST} | {MUESTRA}", "", "### l4t", L4T, "### video",
         "crw-rw----+ 1 root video 81, 0 Dec 13 09:41 /dev/video0", "### dmesg",
         "[    5.484815] imx219 7-0010: tegracam sensor driver:imx219_v2.0.6", "[    5.512367] vi 54080000.vi: subdev imx219 7-0010 bound",
         "### nvargus", "activo active", "-- Logs begin at Sat 2026-12-13 09:41:02 CST, end at Sat 2026-12-13 10:02:31 CST. --",
         "Dec 13 09:41:09 jetson-dojo systemd[1]: Started Argus daemon."]
    if falla:
        L += ["Dec 13 10:01:47 jetson-dojo nvargus-daemon[5713]: === gst-launch-1.0[7342]: CameraProvider initialized (0x7f7c9b0e60)",
              "Dec 13 10:02:30 jetson-dojo nvargus-daemon[5713]: (Argus) Error InvalidState: Sensor already in use "
              "(in src/api/CameraDriver.cpp, function createSession(), line 1037)"]
    L += ["### gst-inspect", "Factory Details:", "  Rank                     primary (256)", "  Long-name                NvArgusCameraSrc",
          "  Klass                    Video/Capture", "  Description              nVidia ARGUS Camera Source",
          "  Author                   Viranjan Pagar <vpagar@nvidia.com>, Amit Pandya <apandya@nvidia.com>", "", "Plugin Details:",
          "  Name                     nvarguscamerasrc", "  Description              nVidia ARGUS Source Component",
          "  Filename                 /usr/lib/aarch64-linux-gnu/gstreamer-1.0/libgstnvarguscamerasrc.so", "### foto",
          f"gst-launch-1.0 -e nvarguscamerasrc sensor-id=0 num-buffers=30 ! '{caps}' ! nvvidconv flip-method=0 ! 'video/x-raw(memory:NVMM), format=I420' ! nvjpegenc ! multifilesink location=/tmp/tmp.Xq3/f-%02d.jpg"]
    if falla:
        L += inicio + [error] + [c.format("00.041293811") if "{}" in c else c for c in cierre] + ["codigo 0", "foto ninguna"]
    else:
        L += inicio + argus_modos() + [c.format("01.384022140") if "{}" in c else c for c in cierre] + \
            ["GST_ARGUS: Cleaning up", "CONSUMER: Done Success", "GST_ARGUS: Done Success", "codigo 0", "foto 30 cuadros · prueba.jpg 96214 bytes"]
    L += ["### fps", f"gst-launch-1.0 -v -e nvarguscamerasrc sensor-id=0 num-buffers=300 ! '{caps}' ! fpsdisplaysink video-sink=fakesink "
          "text-overlay=false sync=false"]
    if falla:
        L += ["codigo 0"] + inicio + [error] + [c.format("00.038871204") if "{}" in c else c for c in cierre]
    else:
        L += ["codigo 0"] + inicio + argus_modos()
        rend = 0
        for k, cur in enumerate((29.71, 30.02, 29.98, 30.01, 30.00, 29.99, 30.01, 30.00, 29.98, 30.02, 30.00, 29.99, 30.01, 30.00, 30.00,
                                 29.99, 30.01, 29.98, 30.02)):
            rend += 15 if k else 14
            avg = 29.71 + (30.0 - 29.71) * (1 - math.exp(-k / 3))
            L.append(f"/GstPipeline:pipeline0/GstFPSDisplaySink:fpsdisplaysink0: last-message = rendered: {rend}, dropped: 0, current: {cur:.2f}, "
                     f"average: {avg:.2f}")
        L += [c.format("10.124803502") if "{}" in c else c for c in cierre] + ["GST_ARGUS: Cleaning up", "CONSUMER: Done Success",
                                                                                 "GST_ARGUS: Done Success"]
    L += ["### opencv", "cv2 4.1.1 /usr/lib/python3.6/dist-packages/cv2/python-3.6/cv2.cpython-36m-aarch64-linux-gnu.so", "GStreamer: YES (1.14.5)",
          "### fin"]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- todo
def main():
    if len(sys.argv) != 2:
        sys.exit("uso: python3 hacer_muestras.py <guion.csv de mac/hacer-video.py>")
    from veredictos import leer_guion, por_producto  # la solución: para revisar que las muestras enseñen lo que deben
    from tiempos import cuadros, secciones
    guion_src = Path(sys.argv[1])
    cfg = leer_env(KIT / "caso.env")
    rng = random.Random(13)
    lab, var = M / "laboratorio", M / "variantes"
    for d in (lab, var):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    (lab / "estacion2").mkdir()
    e2_txt = decision_e2()
    (lab / "estacion2" / "decision.json").write_text(e2_txt)
    e2 = json.loads(e2_txt)
    shutil.copy(guion_src, lab / "guion.csv")
    guion_txt = (lab / "guion.csv").read_text()
    _, guion = leer_guion(lab / "guion.csv")
    fps = int(cfg["CAP_FPS"])

    (lab / "probar-camara.txt").write_text(probar_camara(INICIO + timedelta(minutes=2)))
    (var / "probar-camara-argus.txt").write_text(probar_camara(INICIO + timedelta(minutes=2), falla=True))

    no = [int(g["n"]) for g in guion if g["esperado"] == "no"]
    flicker = {n: 5 for n in no[:3]}
    cpu = video(rng, guion, pre="cpu", bien=0.93, flicker=flicker)
    vic = [((n, o, t, p) if rng.random() > 0.03 else (n, o, rng.choice(PARECIDAS.get(t, CLASES)), max(0.3, p - 0.2)))
           for n, o, t, p in video(random.Random(13), guion, pre="vic", bien=0.93, flicker=flicker)]
    ok_clases = {"Apple": "Tomato", "Orange": "Pepper", "Tomato": "Apple", "Pepper": "Tomato", "Satsumas": "Pepper", "Juice": "Milk"}
    bgr = {int(g["n"]): ok_clases[g["clase"]] for g in guion if g["clase"] in ok_clases}
    victima = next(int(g["n"]) for g in guion if g["esperado"] == "no" and int(g["n"]) not in flicker)
    bgr[victima] = next(g["orden"] for g in guion if int(g["n"]) == victima)
    cpu_bgr = video(random.Random(17), guion, pre="cpu", bien=0.93, flicker={}, bgr=bgr)

    def cada_cuadro(pre, n):
        out = []
        for i in range(n):
            esp = max(0.4, rng.gauss(2.1, 0.45)) if pre == "cpu" else max(0.3, rng.gauss(1.0, 0.25))
            out.append((i / fps, esp) + tiempos_cuadro(rng, pre))
        return out

    t = INICIO + timedelta(minutes=5)
    vc = cada_cuadro("cpu", len(cpu))
    (lab / "correr-video-cpu.txt").write_text(correr(rng, cfg, e2, fuente="video", pre="cpu", t0=t, filas_pred=cpu, tiempos=vc, cada_cuadro=True,
                                                     guion_txt=guion_txt, guion_path=lab / "guion.csv",
                                                     segundos=sum(x[1] + x[2] + x[3] + x[4] for x in vc) / 1000))
    vv = cada_cuadro("vic", len(vic))
    (lab / "correr-video-vic.txt").write_text(correr(rng, cfg, e2, fuente="video", pre="vic", t0=t + timedelta(minutes=3), filas_pred=vic, tiempos=vv,
                                                     cada_cuadro=True, guion_txt=guion_txt, guion_path=lab / "guion.csv",
                                                     segundos=sum(x[1] + x[2] + x[3] + x[4] for x in vv) / 1000))
    vb = cada_cuadro("cpu", len(cpu_bgr))
    (var / "correr-video-cpu-bgr.txt").write_text(correr(rng, cfg, e2, fuente="video", pre="cpu", t0=t + timedelta(minutes=40), filas_pred=cpu_bgr,
                                                         tiempos=vb, cada_cuadro=True, guion_txt=guion_txt, guion_path=lab / "guion.csv",
                                                         segundos=sum(x[1] + x[2] + x[3] + x[4] for x in vb) / 1000))

    def camara_pred(n):
        return [(0, "Milk") + ((("Milk", rng.uniform(0.78, 0.98)) if rng.random() < 0.95 else (rng.choice(["Soy-Milk", "Yoghurt"]), rng.uniform(0.4, 0.66))))
                for _ in range(n)]

    seg = float(cfg["SEGUNDOS"])
    for k, pre in enumerate(("cpu", "vic")):
        tc = simular_camara(rng, pre, seg, fps)
        (lab / f"correr-camara-{pre}.txt").write_text(correr(rng, cfg, e2, fuente="camara", pre=pre, t0=t + timedelta(minutes=8 + 2 * k),
                                                             filas_pred=camara_pred(len(tc)), tiempos=tc, cada_cuadro=False, orden="Milk",
                                                             segundos=seg + 0.01, ram=(1630, 1702) if pre == "cpu" else (1598, 1655)))
    c_int = {k: int(v) if str(v).isdigit() else v for k, v in cfg.items()}
    sin_drop = gst.cadena("camara", "cpu", c_int).replace("appsink drop=true max-buffers=1 sync=false", "appsink")
    tc = simular_camara(rng, "cpu", 30, fps, drop=False)
    (var / "correr-camara-cpu-sin-drop.txt").write_text(correr(rng, cfg, e2, fuente="camara", pre="cpu", t0=t + timedelta(minutes=30),
                                                               filas_pred=camara_pred(len(tc)), tiempos=tc, cada_cuadro=False, orden="Milk",
                                                               gst_txt=sin_drop, segundos=30.01, ram=(1640, 2585)))
    otra = dict(e2, engine_sha256="9d1e0b3f6a27c4e58b10f2a7d36c95e4b8a01f7c2e6d93b45a8c17f0e2b6d4a3",
                huella_tabla="5b7f1c2e9a04d38e6f12b7c5a90e3d4f8c61b2a7e05d9f34c8a1b6e2d7f03c95")
    (var / "decision-otro-engine.json").write_text(json.dumps(otra, ensure_ascii=False, indent=2) + "\n")

    # revisar que enseñen lo que deben (con el código de la solución)
    def pp(p, ventana):
        return por_producto(cuadros(secciones(p.read_text())["cuadros"]), guion, ventana)
    a, b, z, w = pp(lab / "correr-video-cpu.txt", 5), pp(lab / "correr-video-vic.txt", 5), pp(var / "correr-video-cpu-bgr.txt", 5), pp(lab / "correr-video-cpu.txt", 1)
    assert not a["falsos_ok"] and not b["falsos_ok"], (a["falsos_ok"], b["falsos_ok"])
    assert z["falsos_ok"] and len(w["falsos_ok"]) >= 2, (z["falsos_ok"], w["falsos_ok"])

    ent = KIT / "entrada"
    for x in ent.glob("*.txt"):
        x.unlink()
    for x in sorted(lab.glob("*.txt")):
        shutil.copy(x, ent / x.name)
    (ent / "estacion2").mkdir(parents=True, exist_ok=True)
    shutil.copy(lab / "estacion2" / "decision.json", ent / "estacion2" / "decision.json")
    (ent / "video").mkdir(parents=True, exist_ok=True)
    shutil.copy(lab / "guion.csv", ent / "video" / "guion.csv")
    print(f"✓ muestras: {len(list(lab.glob('*.txt')))} capturas del laboratorio + decisión de la estación 2 + guion, "
          f"{len(list(var.iterdir()))} variantes · video cpu {a['bien']}/40 bien, vic {b['bien']}/40, bgr {z['bien']}/40 (falsos ok {z['falsos_ok']}); "
          f"con ventana 1: falsos ok {w['falsos_ok']}")


if __name__ == "__main__":
    main()
