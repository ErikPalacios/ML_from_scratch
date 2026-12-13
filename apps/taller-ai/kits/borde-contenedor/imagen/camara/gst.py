#!/usr/bin/env python3
"""Las cadenas de GStreamer de la estación: de la cámara (o de un video) a Python. Lo usa camara.py. No se toca.

    python3 gst.py --imprimir camara cpu            # la cadena con la cámara y el preprocesado en la CPU
    python3 gst.py --imprimir video vic --cada-cuadro --video ~/dojo/camara/video/banda.mp4
    python3 gst.py --caja 1280 720                  # el recorte del centro que hace el VIC (nvvidconv)
    python3 gst.py --probar                         # las pruebas de caja_centro() y de las cadenas

Una cadena (pipeline) es una fila de elementos unidos con «!»: cada uno recibe cuadros por su entrada (pad) y los pasa por su
salida. Entre dos elementos van las caps (capabilities): el formato que se ponen de acuerdo en pasar
(«video/x-raw(memory:NVMM), width=1280, height=720»). En la Jetson:
- nvarguscamerasrc: la cámara CSI por Argus, el servicio de NVIDIA que maneja el sensor y su ISP (lo atiende nvargus-daemon).
  Da cuadros NV12 en memoria NVMM (la de los aceleradores, sin pasar por la CPU).
- nvvidconv: convierte, recorta y escala en el hardware de conversión de imagen de la Jetson (el VIC, que tegrastats muestra
  como VIC_FREQ) y saca los cuadros de NVMM a memoria normal. No da BGR (da BGRx, RGBA, I420, NV12, GRAY8…): da BGRx (4 bytes
  por píxel), y videoconvert (en la CPU) quita la x, porque el appsink de OpenCV 4.1.1 quiere BGR. Ese videoconvert se mide.
  left/top/right/bottom son las coordenadas de la caja en la entrada (right y bottom = el borde final, no el ancho).
- filesrc + qtdemux + queue + h264parse + nvv4l2decoder: un video .mp4 con H.264 decodificado en el hardware (NVDEC).
- appsink: donde OpenCV recoge cada cuadro. drop=true max-buffers=1: si Python va más lento que la cámara, se tira el cuadro
  viejo y se queda el más nuevo (sin eso, la cola crece sin fin y el veredicto llega cada vez más tarde). sync=false: no
  espera al reloj, entrega en cuanto hay cuadro.
- O, sin OpenCV con GStreamer (lector «tubo»): queue leaky=downstream max-size-buffers=1 + fdsink: gst-launch-1.0 escribe los
  cuadros crudos en un tubo (pipe) que Python lee. La cola que tira lo viejo hace lo mismo que drop=true en appsink.

Con DOJO_GST=software (en tu Mac, en el contenedor) los elementos de NVIDIA se cambian por los de software: videotestsrc en
vez de la cámara, avdec_h264 en vez de nvv4l2decoder, videoconvert/videocrop/videoscale en vez de nvvidconv. Así se prueba
todo lo demás sin una Jetson.

Escrito para Python 3.6 (JetPack 4.6): sin dataclasses, sin «from __future__ import annotations», sin :=.
"""
import argparse
import os
import sys

VIDEO_POR_OMISION = os.path.expanduser("~/dojo/camara/video/banda.mp4")


def caja_centro(ancho, alto, lado_resize=256, lado=224):
    """El cuadrado del cuadro original que termina siendo el centro de 224 × 224 de la receta (lado corto a 256 y luego el
    centro de 224). Regresa (left, top, right, bottom) en píxeles del cuadro, como los pide nvvidconv.
    Con 1280 × 720: k = 256 / 720; el lado en la fuente = 224 / k = 630 px → (325, 45, 955, 675)."""
    corto = min(ancho, alto)
    lado_fuente = int(round(lado * corto / float(lado_resize)))
    left = (ancho - lado_fuente) // 2
    top = (alto - lado_fuente) // 2
    return left, top, left + lado_fuente, top + lado_fuente


def software():
    return os.environ.get("DOJO_GST", "") == "software"


def _origen(fuente, cfg, video, cada_cuadro=False):
    """La primera parte: de dónde salen los cuadros, hasta un video/x-raw (NVMM en la Jetson, normal en software)."""
    w, h, fps = cfg["CAP_ANCHO"], cfg["CAP_ALTO"], cfg["CAP_FPS"]
    if fuente == "camara":
        if software():
            return ("videotestsrc is-live=true pattern=ball ! video/x-raw, width={}, height={}, framerate={}/1".format(w, h, fps))
        return ("nvarguscamerasrc sensor-id={} ! video/x-raw(memory:NVMM), width={}, height={}, framerate={}/1, format=NV12"
                .format(cfg["SENSOR_ID"], w, h, fps))
    deco = "avdec_h264" if software() else "nvv4l2decoder"
    c = "filesrc location={} ! qtdemux ! queue ! h264parse ! {}".format(video or VIDEO_POR_OMISION, deco)
    # En tiempo real, identity sync=true suelta cada cuadro a su hora (como una cámara): así la cola que tira lo viejo tira
    # lo que Python no alcanza. Sin él, el decodificador corre adelantado y la cola tira casi todo (medido: 4 cuadros en 4 s).
    return c if cada_cuadro else c + " ! identity sync=true"


def _conversion(pre, cfg):
    """De lo que da el origen a BGR en memoria normal: al tamaño de captura (cpu) o ya recortado y en 224 × 224 (vic)."""
    w, h, lado = cfg["CAP_ANCHO"], cfg["CAP_ALTO"], cfg["LADO"]
    flip = int(cfg.get("CAP_FLIP", 0))
    if pre == "vic":
        l, t, r, b = caja_centro(w, h, cfg["LADO_RESIZE"], lado)
        if software():   # videocrop pide cuánto quitar de cada lado; nvvidconv, las coordenadas de la caja
            return ("videoconvert ! videocrop left={} top={} right={} bottom={} ! videoscale method=bilinear ! "
                    "video/x-raw, width={}, height={}, format=BGR".format(l, t, w - r, h - b, lado, lado))
        # El recorte es simétrico: girar 180° (flip-method=2) antes o después da la misma caja. interpolation-method=1 es
        # bilinear (el de omisión, 4, es «smart»): lo más cerca de la receta, que escala con el bilinear de Pillow.
        return ("nvvidconv flip-method={} interpolation-method=1 left={} top={} right={} bottom={} ! "
                "video/x-raw, width={}, height={}, format=BGRx ! "
                "videoconvert ! video/x-raw, format=BGR".format(flip, l, t, r, b, lado, lado))
    if software():
        return "videoconvert ! video/x-raw, width={}, height={}, format=BGR".format(w, h)
    return ("nvvidconv flip-method={} ! video/x-raw, width={}, height={}, format=BGRx ! videoconvert ! video/x-raw, format=BGR"
            .format(flip, w, h))


def _sumidero(fuente, cada_cuadro, lector):
    """El final: appsink (OpenCV) o un tubo (fdsink). Cámara o video en tiempo real: tirar lo viejo. Video --cada-cuadro: todos."""
    if fuente == "video" and cada_cuadro:
        return "appsink drop=false max-buffers=2 sync=false" if lector == "opencv" else "fdsink fd=1 sync=false"
    if lector == "opencv":
        return "appsink drop=true max-buffers=1 sync=false"
    return "queue max-size-buffers=1 leaky=downstream ! fdsink fd=1 sync=false"


def cadena(fuente, pre, cfg, video=None, cada_cuadro=False, lector="opencv"):
    """La cadena completa. fuente: camara|video; pre: cpu|vic; lector: opencv (appsink) o tubo (fdsink)."""
    if fuente not in ("camara", "video") or pre not in ("cpu", "vic") or lector not in ("opencv", "tubo"):
        raise ValueError("fuente camara|video, pre cpu|vic, lector opencv|tubo")
    return " ! ".join([_origen(fuente, cfg, video, cada_cuadro), _conversion(pre, cfg), _sumidero(fuente, cada_cuadro, lector)])


def tamano_salida(pre, cfg):
    """(ancho, alto) de los cuadros que llegan a Python."""
    return (cfg["LADO"], cfg["LADO"]) if pre == "vic" else (cfg["CAP_ANCHO"], cfg["CAP_ALTO"])


def leer_caso(ruta=None):
    """caso.env como números (los que lo son). En la Jetson está junto a gst.py (~/dojo/camara/); en el kit, una carpeta arriba."""
    if not ruta:
        aqui = os.path.dirname(os.path.abspath(__file__))
        ruta = next((r for r in (os.path.join(aqui, "caso.env"), os.path.join(aqui, "..", "caso.env")) if os.path.exists(r)),
                    os.path.join(aqui, "caso.env"))
    out = {}
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            linea = linea.split("#", 1)[0].strip()
            if "=" in linea:
                k, v = [x.strip() for x in linea.split("=", 1)]
                try:
                    out[k] = int(v)
                except ValueError:
                    try:
                        out[k] = float(v)
                    except ValueError:
                        out[k] = v
    return out


def probar():
    assert caja_centro(1280, 720) == (325, 45, 955, 675), caja_centro(1280, 720)
    assert caja_centro(1920, 1080) == (487, 67, 1432, 1012), caja_centro(1920, 1080)
    assert caja_centro(256, 256) == (16, 16, 240, 240), caja_centro(256, 256)
    cfg = {"CAP_ANCHO": 1280, "CAP_ALTO": 720, "CAP_FPS": 30, "CAP_FLIP": 0, "SENSOR_ID": 0, "LADO_RESIZE": 256, "LADO": 224}
    c = cadena("camara", "cpu", cfg)
    assert c.startswith("nvarguscamerasrc") or software(), c
    assert c.endswith("appsink drop=true max-buffers=1 sync=false"), c
    assert "drop=false" in cadena("video", "cpu", cfg, "/x.mp4", cada_cuadro=True)
    assert "leaky=downstream" in cadena("camara", "vic", cfg, lector="tubo")
    print("✓ caja_centro y cadenas: bien (DOJO_GST={})".format(os.environ.get("DOJO_GST", "jetson")))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--imprimir", nargs=2, metavar=("FUENTE", "PRE"), help="camara|video cpu|vic")
    ap.add_argument("--video", default=VIDEO_POR_OMISION)
    ap.add_argument("--cada-cuadro", action="store_true")
    ap.add_argument("--lector", default="opencv", choices=("opencv", "tubo"))
    ap.add_argument("--caja", nargs=2, type=int, metavar=("ANCHO", "ALTO"))
    ap.add_argument("--probar", action="store_true")
    a = ap.parse_args()
    if a.probar:
        return probar()
    if a.caja:
        print("caja del centro: left={} top={} right={} bottom={}".format(*caja_centro(a.caja[0], a.caja[1])))
        return
    if a.imprimir:
        print(cadena(a.imprimir[0], a.imprimir[1], leer_caso(), a.video, a.cada_cuadro, a.lector))
        return
    ap.print_help()


if __name__ == "__main__":
    main()
