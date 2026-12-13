#!/usr/bin/env python3
"""Cómo escribe camara.py su captura (capturas/correr-<fuente>-<pre>.txt) y cómo decide cada cuadro. Solo la biblioteca
estándar: lo importa camara.py en la Jetson (Python 3.6) y lo importa el kit para escribir sus MUESTRAS con la misma forma.
No se toca.

La captura, por secciones («### nombre», como las de la estación 2):
  # correr | camara.py v1 | <fuente> | <pre> | <fecha> | host <nombre>
  ### versiones   python, numpy, pillow, cv2, gstreamer, tensorrt, l4t, lector, preprocess_sha256, motor_sha256
  ### engine      ruta, bytes, sha256, precision, labels_sha256 y lo que dice decision.json de la estación 2
  ### gst         la cadena de GStreamer, tal cual
  ### config      tamaños, FPS, umbral, ventana, orden (o el guion del video y su sha256), modo de energía
  ### cuadros     CSV: una fila por cuadro procesado (COLUMNAS)
  ### tegrastats  una línea por segundo mientras corre (si hay tegrastats: solo en la Jetson)
  ### resumen     cuadros, segundos, FPS de punta a punta, medias de cada parte, veredictos
  ### fin
"""
import collections

VERSION = "camara.py v1"
COLUMNAS = "i,t,producto,orden,espera_ms,pre_ms,inf_ms,pos_ms,total_ms,top1,p,veredicto_cuadro,veredicto_voto"
OK, NO, DUDOSO = "ok", "no", "dudoso"


def veredicto_cuadro(top1, p, orden, umbral):
    """Un cuadro: ok si la red dice la clase de la orden con p ≥ umbral; no si dice otra con p ≥ umbral; dudoso si p < umbral."""
    if p < umbral:
        return DUDOSO
    return OK if top1 == orden else NO


class Voto(object):
    """El voto de los últimos `ventana` cuadros del mismo producto: gana el veredicto más repetido; empate → dudoso; y
    mientras la ventana no se llena, dudoso (un solo cuadro no decide). Con producto nuevo, la ventana empieza vacía."""

    def __init__(self, ventana):
        self.ventana = max(1, int(ventana))
        self.ultimos = collections.deque(maxlen=self.ventana)
        self.producto = None

    def __call__(self, veredicto, producto=0):
        if producto != self.producto:
            self.ultimos.clear()
            self.producto = producto
        self.ultimos.append(veredicto)
        if len(self.ultimos) < self.ventana:
            return DUDOSO
        cuenta = collections.Counter(self.ultimos).most_common()
        if len(cuenta) > 1 and cuenta[0][1] == cuenta[1][1]:
            return DUDOSO
        return cuenta[0][0]


def cabecera(fuente, pre, fecha, host, extra=""):
    return "# correr | {} | {} | {} | {} | host {}{}".format(VERSION, fuente, pre, fecha, host, extra)


def fila(i, t, producto, orden, espera, pre, inf, pos, top1, p, vc, vv):
    """Una fila de ### cuadros. Los tiempos en milisegundos; total = pre + inf + pos (desde que el cuadro llega a Python)."""
    return "{},{:.3f},{},{},{:.2f},{:.2f},{:.2f},{:.2f},{:.2f},{},{:.4f},{},{}".format(
        i, t, producto, orden, espera, pre, inf, pos, pre + inf + pos, top1, p, vc, vv)


def resumen(n, segundos, sumas, veredictos, interrumpido=False):
    """sumas: {"espera": ms, "pre": ms, "inf": ms, "pos": ms} acumulados; veredictos: Counter de veredicto_voto."""
    m = max(1, n)
    lineas = ["cuadros {}".format(n), "segundos {:.2f}".format(segundos),
              "fps_punta {:.2f}".format(n / segundos if segundos > 0 else 0.0)]
    for k in ("espera", "pre", "inf", "pos"):
        lineas.append("{}_ms_media {:.2f}".format(k, sumas.get(k, 0.0) / m))
    lineas.append("total_ms_media {:.2f}".format(sum(sumas.get(k, 0.0) for k in ("pre", "inf", "pos")) / m))
    lineas.append("veredictos " + " ".join("{}={}".format(k, veredictos.get(k, 0)) for k in (OK, NO, DUDOSO)))
    lineas.append("interrumpido {}".format("si" if interrumpido else "no"))
    return lineas


def texto(cab, secciones):
    """secciones: lista de (nombre, [líneas]) en orden. Termina con ### fin."""
    out = [cab, ""]
    for nombre, lineas in secciones:
        out.append("### " + nombre)
        out.extend(lineas)
    out.append("### fin")
    return "\n".join(out) + "\n"
