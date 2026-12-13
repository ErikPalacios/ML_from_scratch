#!/usr/bin/env python3
"""La forma de un evento de la banda: lo que sale de la Jetson por cada producto revisado (no video: unos 400 bytes de JSON).
Lo usan banda.py (lo arma), buffer.py (le pone su id), enviador.py (lo manda) y el receptor de la Mac (lo valida). Solo la
biblioteca estándar; corre en el Python 3.6 de la Jetson y en el de la Mac. No se toca.

Un evento:
  id          "<banda>-<arranque8>-<seq>": nace cuando el evento se GUARDA en el buffer (no cuando se manda). Reintentar manda
              el mismo id, y el receptor lo ignora si ya lo tiene (INSERT OR IGNORE): «al menos una vez» + id = «una vez» efectiva.
  banda       el nombre de esta banda (b1, b2…): diez bandas, diez Jetson, un receptor.
  arranque    un uuid4 por cada vez que arranca banda.py (tabla «arranques» del buffer): seq se cuenta dentro de él.
  seq         el contador de banda.py dentro de este arranque (1, 2, 3… uno por producto decidido), puesto ANTES de guardar: si
              un evento no cupo (disco lleno), su seq queda como hueco y el receptor lo ve (41, 42, 44: falta el 43). No es el
              AUTOINCREMENT de SQLite: ese no promete ser seguido y escribe más (revisión de hechos de la estación).
  hora        la hora de la Jetson, ISO 8601 con zona y milisegundos. Sin internet no hay NTP: puede estar mal. Por eso:
  hora_mono   segundos desde que arrancó el kernel (time.monotonic): no salta si alguien cambia el reloj; con arranque, ordena.
  producto    el número de producto dentro de este arranque (1, 2, 3…), y orden: la clase que pedía la orden.
  veredicto   ok | no | dudoso (el voto de la estación 3), top1 (lo que vio la red), confianza (la p media del top1 en el
              producto), p_min (la peor), cuadros (cuántos cuadros vio).
  modelo      sha256 corto del ONNX; engine: la llave corta del engine (estación 5). Así la estación 7 sabe qué modelo decidió.
  foto        null o "<id>.jpg": la foto dudosa de ESTE evento viaja aparte (PUT /fotos/<id>.jpg), después del evento.
  fuente      camara | video | sintetica (sintetica = reproducida de una captura de la estación 3: no es una banda de verdad).

Escrito para Python 3.6: sin dataclasses, sin «from __future__ import annotations», sin :=.
"""
import datetime
import json
import re

VERSION = "evento v1"
VEREDICTOS = ("ok", "no", "dudoso")
FUENTES = ("camara", "video", "sintetica")
# campo → (tipos válidos, ¿puede ser null?)
CAMPOS = {
    "id": (str, False), "banda": (str, False), "arranque": (str, False), "seq": (int, False), "hora": (str, False),
    "hora_mono": ((int, float), False), "producto": (int, False), "orden": (str, False), "veredicto": (str, False),
    "top1": (str, False), "confianza": ((int, float), False), "p_min": ((int, float), False), "cuadros": (int, False),
    "modelo": (str, False), "engine": (str, False), "foto": (str, True), "fuente": (str, False),
}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]{0,15}-[0-9a-f]{8}-[1-9][0-9]{0,11}$")
BANDA_RE = re.compile(r"^[a-z0-9][a-z0-9_]{0,15}$")


def hacer_id(banda, arranque, seq):
    """El id idempotente: «<banda>-<los 8 primeros del arranque>-<seq>». Lo llama buffer.guardar() (con el seq de banda.py),
    nunca el enviador."""
    return "{}-{}-{}".format(banda, arranque[:8], int(seq))


def hora_iso():
    """La hora de la Jetson, con su zona y milisegundos: 2026-12-13T10:42:31.205-06:00."""
    return datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")


def a_json(ev):
    """El evento en JSON compacto (sin espacios): es lo que se guarda y lo que viaja; su tamaño es el de la cuenta de bytes."""
    return json.dumps(ev, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def validar(ev):
    """Lo que el receptor revisa de cada evento → lista de errores (vacía = bueno). No confía en nada de lo que llega."""
    if not isinstance(ev, dict):
        return ["no es un objeto JSON"]
    errores = []
    for k, (tipos, nulo) in CAMPOS.items():
        if k not in ev:
            errores.append("falta «{}»".format(k))
        elif ev[k] is None:
            if not nulo:
                errores.append("«{}» no puede ser null".format(k))
        elif isinstance(ev[k], bool) or not isinstance(ev[k], tipos):
            errores.append("«{}» tiene otro tipo ({})".format(k, type(ev[k]).__name__))
    sobran = sorted(set(ev) - set(CAMPOS))
    if sobran:
        errores.append("campos que no conozco: {}".format(", ".join(sobran)))
    if errores:
        return errores
    if not BANDA_RE.match(ev["banda"]):
        errores.append("banda «{}»: minúsculas, números y _ (hasta 16)".format(ev["banda"][:20]))
    if not ID_RE.match(ev["id"]) or ev["id"] != hacer_id(ev["banda"], ev["arranque"], ev["seq"]):
        errores.append("id «{}» no es <banda>-<arranque8>-<seq>".format(ev["id"][:60]))
    if ev["veredicto"] not in VEREDICTOS:
        errores.append("veredicto «{}» no es ok, no ni dudoso".format(ev["veredicto"][:20]))
    if ev["fuente"] not in FUENTES:
        errores.append("fuente «{}» desconocida".format(ev["fuente"][:20]))
    if not 0.0 <= float(ev["confianza"]) <= 1.0 or not 0.0 <= float(ev["p_min"]) <= 1.0:
        errores.append("confianza y p_min van de 0 a 1")
    if ev["foto"] is not None and ev["foto"] != ev["id"] + ".jpg":
        errores.append("foto «{}»: se llama <id>.jpg".format(ev["foto"][:60]))
    return errores
