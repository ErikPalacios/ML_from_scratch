#!/usr/bin/env python3
"""La banda de la estación 6: lo mismo que camara.py de la estación 3 (cámara → preprocesado → engine → veredicto), pero en vez
de una captura para medir, deja UN EVENTO POR PRODUCTO en el buffer local (/datos/buffer.db) y, de los dudosos, una muestra
chica de fotos (/datos/fotos/). No manda nada: eso lo hace enviador.py, en otro proceso (y otro contenedor). Si la red se cae,
la banda ni se entera. Python 3.6. No se toca.

En la Jetson lo arranca servicio.py (el ENTRYPOINT de la imagen), después de que arranque.py de la estación 5 deja el engine:
    python3 /opt/dojo/offline/servicio.py banda --banda b1                      # la cámara (lo de siempre)
Sin GPU ni cámara, reproduciendo una captura de la estación 3 (lo que corre en la Mac y en las pruebas):
    python3 banda.py --fuente sintetica --datos /tmp/datos --banda b1           # a su ritmo (un producto cada 1.5 s)
    python3 banda.py --fuente sintetica --datos /tmp/datos --ritmo 10           # 10 veces más rápido
    python3 banda.py --fuente sintetica --datos /tmp/datos --rapido --eventos 5000   # lo más rápido posible (llenar el disco)

Un producto = un evento:
  - con la cámara, el producto cambia cada SEG_PRODUCTO s (1.5 s, estación 3) [supuesto: por tiempo; en la vida real lo
    diría un sensor de la banda]; con video, el guion; con la fuente sintética, la columna «producto» de la captura (o el tiempo).
  - veredicto: el primer voto firme (ok o no) del producto, como la estación 3 (veredictos.py); si no hubo, dudoso.
  - top1: la clase que más dijo la red; confianza: su p media; p_min: la menor; cuadros: cuántos.
Fotos dudosas: el evento es candidato si su veredicto es dudoso o su confianza < UMBRAL_DUDA; se guarda la foto de 1 de cada
FOTO_CADA candidatos, hasta FOTO_MAX_HORA por hora (y FOTOS_MAX_MB en disco: eso lo cuida el buffer). La foto es el recorte de
224 × 224 que vio la red, en JPEG (calidad FOTO_CALIDAD). En la fuente sintética es un JPEG sintético, que lo dice.

Lo que imprime (docker logs): «### banda» al arrancar, una línea «resumen …» cada RESUMEN_CADA_S, y una línea «! …» cuando
cambia algo (fotos pausadas, disco lleno, un evento perdido). No una línea por producto: los logs de Docker también se
escriben en la microSD. Y /dev/shm/dojo-banda.json (memoria, no microSD) con las cuentas, para estado.sh y el HEALTHCHECK.

Escrito para Python 3.6: sin dataclasses, sin «from __future__ import annotations», sin :=, sin capture_output.
"""
import argparse
import base64
import collections
import csv
import io
import json
import os
import signal
import socket
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import buffer as buf_mod  # noqa: E402
import evento as ev_mod  # noqa: E402

VERSION = "banda.py v1"
CAMARA = os.environ.get("DOJO_CAMARA", "/opt/dojo/camara")          # camara.py, gst.py, captura.py, motor.py (estaciones 2–4)
SINTETICA = os.path.join(AQUI, "sintetica", "correr-video-vic.txt")  # una captura MUESTRA de la estación 3 (40 productos)
VIVO = "/dev/shm/dojo-banda.json"                                    # las cuentas, en memoria (tmpfs): ni una escritura a la microSD
FIRMES = ("ok", "no")
# Un JPEG de 8 × 8 gris, por si no hay Pillow (python:3.6-slim de las pruebas): la foto sintética más chica que sigue siendo JPEG.
JPEG_MINIMO = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDABALDA4MChAODQ4SERATGCgaGBYWGDEjJR0oOjM9PDkzODdASFxOQERXRTc4UG1RV19iZ2hnPk1xeXBkeFxlZ2P/"
    "wAALCAAIAAgBAREA/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEI"
    "I0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ip"
    "qrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/9oACAEBAAA/ACv/2Q==")


def salida_utf8():
    """Python 3.6 escribe en la codificación del locale; en un contenedor puede ser ASCII y la primera «á» truena."""
    for nombre in ("stdout", "stderr"):
        flujo = getattr(sys, nombre)
        if (flujo.encoding or "").lower().replace("-", "") != "utf8":
            setattr(sys, nombre, io.TextIOWrapper(flujo.buffer, encoding="utf-8", line_buffering=True))


def decir(texto):
    print(texto)
    sys.stdout.flush()


# ---------------------------------------------------------------- un producto
class Producto(object):
    """Los cuadros de un producto: lo que dijo la red en cada uno y el voto."""

    def __init__(self, n, orden):
        self.n, self.orden = n, orden
        self.top1, self.p = [], []
        self.firme = None
        self.ultimo_recorte = None
        self.inicio = time.monotonic()

    def agregar(self, top1, p, voto, recorte=None):
        self.top1.append(top1)
        self.p.append(float(p))
        if self.firme is None and voto in FIRMES:
            self.firme = voto
        if recorte is not None:
            self.ultimo_recorte = recorte

    def evento(self, base):
        """El evento de este producto (sin id ni seq: los pone el buffer al guardarlo)."""
        top1 = collections.Counter(self.top1).most_common(1)[0][0] if self.top1 else "-"
        suyas = [p for t, p in zip(self.top1, self.p) if t == top1] or [0.0]
        ev = dict(base)
        ev.update({"hora": ev_mod.hora_iso(), "hora_mono": round(time.monotonic(), 3), "producto": self.n, "orden": self.orden,
                   "veredicto": self.firme or "dudoso", "top1": top1, "confianza": round(sum(suyas) / len(suyas), 4),
                   "p_min": round(min(self.p) if self.p else 0.0, 4), "cuadros": len(self.p)})
        return ev


class Muestreo(object):
    """Qué fotos dudosas se guardan: 1 de cada `cada` candidatos y no más de `por_hora` en la última hora."""

    def __init__(self, umbral, cada, por_hora):
        self.umbral, self.cada, self.por_hora = float(umbral), max(1, int(cada)), int(por_hora)
        self.candidatos = 0
        self.tomadas = collections.deque()

    def candidato(self, ev):
        return ev["veredicto"] == "dudoso" or ev["confianza"] < self.umbral

    def tomar(self, ev):
        if not self.candidato(ev):
            return False
        self.candidatos += 1
        ahora = time.monotonic()
        while self.tomadas and ahora - self.tomadas[0] > 3600:
            self.tomadas.popleft()
        if (self.candidatos - 1) % self.cada or len(self.tomadas) >= self.por_hora:
            return False
        self.tomadas.append(ahora)
        return True


# ---------------------------------------------------------------- fuentes
def leer_cuadros(ruta):
    """Las filas de «### cuadros» de una captura de camara.py (estación 3)."""
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    if "### cuadros\n" not in texto:
        raise SystemExit("✗ {} no es una captura de camara.py (no tiene ### cuadros)".format(ruta))
    bloque = texto.split("### cuadros\n", 1)[1].split("\n### ", 1)[0]
    return list(csv.DictReader(io.StringIO(bloque)))


def productos_sinteticos(ruta, seg_producto):
    """La captura agrupada en productos: [(segundos que dura, orden, [(top1, p, voto)])]. Con «producto» > 0 (el video con
    guion), por esa columna; si todos son 0 (la cámara), cada seg_producto segundos."""
    filas = leer_cuadros(ruta)
    por_columna = any(f["producto"] not in ("0", "") for f in filas)
    grupos = collections.OrderedDict()
    for f in filas:
        k = f["producto"] if por_columna else str(int(float(f["t"]) // seg_producto))
        if por_columna and k == "0":
            continue
        grupos.setdefault(k, []).append(f)
    out = []
    for fs in grupos.values():
        dura = max(float(fs[-1]["t"]) - float(fs[0]["t"]), 0.0) + 1.0 / 30
        out.append((dura, fs[0]["orden"], [(f["top1"], float(f["p"]), f["veredicto_voto"]) for f in fs]))
    return out


def foto_sintetica(texto):
    """Un JPEG de 224 × 224 que dice que es sintético (Pillow, si está); si no, el JPEG mínimo."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return JPEG_MINIMO
    im = Image.new("RGB", (224, 224), (90, 90, 90))
    d = ImageDraw.Draw(im)
    for i, linea in enumerate(["SINTETICA", "no es una foto"] + texto.split("|")):
        d.text((8, 8 + 16 * i), linea[:34], fill=(255, 255, 255))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def a_jpeg(recorte, calidad):
    """El recorte que vio la red (numpy RGB o una imagen de Pillow) en JPEG."""
    from PIL import Image
    import numpy as np
    im = recorte if hasattr(recorte, "save") else Image.fromarray(np.ascontiguousarray(recorte))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=int(calidad))
    return b.getvalue()


# ---------------------------------------------------------------- la banda
class Banda(object):
    def __init__(self, a, caso):
        self.a, self.caso = a, caso
        self.buf = buf_mod.abrir(a.datos, banda=a.banda, caso=caso)
        self.limpiados = self.buf.limpiar()
        self.arranque = self.buf.nuevo_arranque()
        self.muestreo = Muestreo(caso.get("UMBRAL_DUDA", 0.7), caso.get("FOTO_CADA", 2), caso.get("FOTO_MAX_HORA", 60))
        self.cuentas = collections.Counter()
        self.bytes_eventos = 0
        self.inicio = time.monotonic()
        self.proximo_resumen = self.inicio + float(caso.get("RESUMEN_CADA_S", 60))
        self.parar = False
        self.perdido_dicho = 0.0
        self.pausa_antes = None
        self.dicho = {}          # motivo → cuándo se avisó (reloj monotónico)
        self.n = 0
        self.seq = 0          # el contador de este arranque: uno por producto decidido, ANTES de guardar (si no cabe, hueco)

    def base(self, modelo, engine):
        return {"banda": self.a.banda, "arranque": self.arranque, "modelo": modelo, "engine": engine, "fuente": self.a.fuente}

    def cabecera(self, extra):
        c = self.buf.contar()
        decir("### banda")
        for l in ["version {}".format(VERSION), "host {}".format(socket.gethostname()), "banda {}".format(self.a.banda),
                  "arranque {}".format(self.arranque), "fuente {}".format(self.a.fuente), "datos {}".format(self.a.datos),
                  "sqlite {} · synchronous {}".format(buf_mod.sqlite3.sqlite_version, self.buf.sync),
                  "buffer guardados={} pendientes={} arranques={} reserva={}".format(c["guardados"], c["pendientes"], c["arranques"],
                                                                                 "si" if c["reserva"] else "no"),
                  "limpiados temporales={} fotos_sin_fila={}".format(self.limpiados["temporales"], self.limpiados["fotos_sin_fila"]),
                  "topes buffer_max_mb={} (max_page_count {})".format(self.caso.get("BUFFER_MAX_MB"),
                                                                     self.buf.db.execute("PRAGMA max_page_count").fetchone()[0]),
                  "fotos umbral_duda={} cada={} max_hora={} max_mb={} reserva_mb={}".format(
                      self.caso.get("UMBRAL_DUDA"), self.caso.get("FOTO_CADA"), self.caso.get("FOTO_MAX_HORA"),
                      self.caso.get("FOTOS_MAX_MB"), self.caso.get("DISCO_RESERVA_MB"))] + extra:
            decir(l)
        decir("### corre")

    def producto(self, prod, base, hacer_foto):
        """Cierra un producto: su evento (y quizá su foto) al buffer."""
        ev = prod.evento(base)
        foto = hacer_foto(prod, ev) if self.muestreo.tomar(ev) else None
        self.seq += 1
        r = self.buf.guardar(ev, self.seq, foto)
        self.n += 1
        self.cuentas["productos"] += 1
        self.cuentas[ev["veredicto"]] += 1
        if r["guardado"]:
            self.cuentas["guardados"] += 1
            self.bytes_eventos += r["bytes"]
            if r["foto"]:
                self.cuentas["fotos"] += 1
            elif foto is not None:
                self.cuentas["fotos_no_guardadas"] += 1
        if foto is not None and self.muestreo.candidato(ev):
            self.cuentas["candidatos_tomados"] += 1
        # Solo cuando cambia el motivo (no los MB que quedan: «reserva: quedan 3 MB…» y «…2 MB…» son el mismo motivo), y cada
        # motivo a lo más una vez por minuto: con el disco lleno, «reserva» y «disco lleno» se turnan en cada vuelta de hacer_lugar.
        motivo = (self.buf.fotos_pausadas or "").split(":")[0] or None
        if motivo != self.pausa_antes:
            ahora = time.monotonic()
            if ahora - self.dicho.get(motivo, -1e9) >= 60:
                decir("! fotos {}".format("pausadas: " + self.buf.fotos_pausadas if self.buf.fotos_pausadas else "otra vez activas"))
                self.dicho[motivo] = ahora
            self.pausa_antes = motivo
        if r.get("purgados") and any(r["purgados"].values()):     # solo si de verdad liberó algo; también una vez por minuto
            ahora = time.monotonic()
            if ahora - self.dicho.get("lugar", -1e9) >= 60:
                decir("! disco lleno en el producto {}: hice lugar {}".format(self.n, json.dumps(r["purgados"], sort_keys=True)))
                self.dicho["lugar"] = ahora
        if not r["guardado"]:
            self.cuentas["perdidos_disco"] += 1
            p = self.cuentas["perdidos_disco"]
            # El primero, uno de cada 100 y uno por minuto: con el disco lleno, una línea por evento llenaría también los logs.
            if p == 1 or p % 100 == 0 or time.monotonic() - self.perdido_dicho >= 60:
                decir("! evento perdido por disco lleno (seq {} queda como hueco; {} en total): la banda sigue decidiendo".format(
                    self.seq, p))
                self.perdido_dicho = time.monotonic()
        self.vivo(r)
        if self.a.verboso:
            decir("evento {} {} {} foto={}".format(r.get("id", "-"), ev["veredicto"], ev["confianza"], r.get("foto")))
        if time.monotonic() >= self.proximo_resumen:
            self.resumen()
        return r

    def vivo(self, r=None):
        """Las cuentas en /dev/shm (memoria): estado.sh y el HEALTHCHECK las leen. Si no se puede, no pasa nada."""
        d = dict(self.cuentas)
        d.update({"arranque": self.arranque, "banda": self.a.banda, "s": round(time.monotonic() - self.inicio, 1),
                  "ultimo_id": (r or {}).get("id"), "fotos_pausadas": self.buf.fotos_pausadas, "hora": ev_mod.hora_iso(),
                  "bytes_evento_medio": round(self.bytes_eventos / max(1, self.cuentas["guardados"]), 1)})
        try:
            tmp = VIVO + ".tmp"
            with open(tmp, "w") as f:
                json.dump(d, f, sort_keys=True)
            os.rename(tmp, VIVO)
        except OSError:
            pass

    def resumen(self, final=False):
        c = self.cuentas
        s = time.monotonic() - self.inicio
        decir("{} s={:.0f} productos={} guardados={} ok={} no={} dudoso={} fotos={} perdidos_disco={} bytes_evento_medio={:.0f} "
              "eventos_por_s={:.2f}{}".format("final" if final else "resumen", s, c["productos"], c["guardados"], c["ok"], c["no"],
                                              c["dudoso"], c["fotos"], c["perdidos_disco"],
                                              self.bytes_eventos / max(1, c["guardados"]), c["productos"] / max(s, 1e-9),
                                              " fotos_pausadas" if self.buf.fotos_pausadas else ""))
        self.proximo_resumen = time.monotonic() + float(self.caso.get("RESUMEN_CADA_S", 60))

    # ------------------------------------------------------------ sintética: reproduce una captura de la estación 3
    def sintetica(self):
        prods = productos_sinteticos(self.a.desde, float(self.caso.get("SEG_PRODUCTO", 1.5)))
        modelo = "sintetica"
        self.cabecera(["desde {} ({} productos por vuelta)".format(self.a.desde, len(prods)),
                       "ritmo {}".format("lo más rápido posible" if self.a.rapido else "x{}".format(self.a.ritmo))])
        base = self.base(modelo, "sintetica")

        def foto(prod, ev):
            return foto_sintetica("{}|producto {}|{} {:.2f}".format(self.a.banda, prod.n, ev["top1"], ev["confianza"]))

        n, vuelta = 0, 0
        while not self.parar:
            for dura, orden, cuadros in prods:
                if self.parar or (self.a.eventos and n >= self.a.eventos):
                    self.parar = True
                    break
                n += 1
                t0 = time.monotonic()
                p = Producto(n, orden)
                for top1, pr, voto in cuadros:
                    p.agregar(top1, pr, voto)
                if not self.a.rapido:
                    espera = dura / self.a.ritmo - (time.monotonic() - t0)
                    while espera > 0 and not self.parar:
                        time.sleep(min(espera, 0.5))
                        espera = dura / self.a.ritmo - (time.monotonic() - t0)
                if not self.parar:
                    self.producto(p, base, foto)
            vuelta += 1
            if self.a.vueltas and vuelta >= self.a.vueltas:
                break

    # ------------------------------------------------------------ cámara o video: el ciclo de la estación 3
    def camara(self):
        sys.path.insert(0, CAMARA)
        import numpy as np
        import captura
        import gst
        import motor
        from preprocess import resize_center_crop, to_chw_normalized
        from camara import LectorTubo, leer_guion, producto_en, softmax

        cfg = gst.leer_caso()                                            # el caso.env de la estación 3 (dentro de /opt/dojo/camara/)
        labels = motor.leer_json(self.a.labels)
        if self.a.fuente == "camara" and self.a.orden not in labels:
            raise SystemExit("✗ --orden es una de las clases: {}".format(", ".join(labels)))
        guion = []
        if self.a.fuente == "video":
            g = self.a.guion or os.path.join(os.path.dirname(self.a.video), "guion.csv")
            if not os.path.exists(self.a.video) or not os.path.exists(g):
                raise SystemExit("✗ con --fuente video hacen falta {} y {}".format(self.a.video, g))
            guion = leer_guion(g)[1]
        cadena = gst.cadena(self.a.fuente, self.a.pre, cfg, self.a.video, False, "tubo")
        ancho, alto = gst.tamano_salida(self.a.pre, cfg)
        m = motor.Motor(self.a.engine)
        decision = motor.leer_json(self.a.decision) if self.a.decision and os.path.exists(self.a.decision) else {}
        modelo = str(decision.get("onnx_sha256") or "?")[:12]
        llave = (decision.get("llave") or "?")[:12]
        self.cabecera(["engine {}".format(self.a.engine), "modelo {} · llave {}".format(modelo, llave),
                       "cadena {}".format(cadena), "pre {} · orden {}".format(self.a.pre, self.a.orden or "(del guion)")])
        base = self.base(modelo, llave)
        calidad = int(self.caso.get("FOTO_CALIDAD", 85))
        seg = float(self.caso.get("SEG_PRODUCTO", 1.5))
        umbral, voto = float(cfg["UMBRAL_P"]), captura.Voto(cfg["VOTO_VENTANA"])

        def foto(prod, ev):
            return a_jpeg(prod.ultimo_recorte, calidad) if prod.ultimo_recorte is not None else None

        lector = LectorTubo(cadena, ancho, alto)
        actual, inicio, i = None, time.monotonic(), 0
        try:
            while not self.parar:
                cuadro = lector.leer()
                if cuadro is None:
                    if i == 0:
                        raise SystemExit("✗ la fuente no dio ni un cuadro: " + lector.error()[-300:])
                    break
                reloj = time.monotonic() - inicio
                if self.a.fuente == "video":
                    g = producto_en(guion, reloj)
                    n, orden = (int(g["n"]), g["orden"]) if g else (0, "-")
                else:
                    n, orden = int(reloj // seg) + 1, self.a.orden
                if actual is not None and n != actual.n:
                    self.producto(actual, base, foto)
                    actual = None
                if n and actual is None:
                    actual = Producto(n, orden)
                rgb = cuadro[:, :, ::-1]
                if self.a.pre == "cpu":
                    from PIL import Image
                    recorte = resize_center_crop(Image.fromarray(rgb))
                    x = to_chw_normalized(recorte)
                else:
                    recorte = rgb
                    x = to_chw_normalized(rgb)
                pr = softmax(m(x[None])[0].astype(np.float64))
                k = int(pr.argmax())
                top1, p = labels[k], float(pr[k])
                if actual is not None:
                    vc = captura.veredicto_cuadro(top1, p, orden, umbral)
                    actual.agregar(top1, p, voto(vc, n), recorte)
                i += 1
                if self.a.segundos and reloj >= self.a.segundos:
                    break
        finally:
            lector.cerrar()
            m.cerrar()
        if actual is not None and actual.p:
            self.producto(actual, base, foto)


def main():
    salida_utf8()
    caso = buf_mod.leer_caso()
    env = os.environ.get
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banda", default=env("DOJO_BANDA", "b1"), help="el nombre de esta banda (minúsculas y números)")
    ap.add_argument("--datos", default=env("DOJO_DATOS", "/datos"), help="la carpeta del buffer (el volumen dojo-datos)")
    ap.add_argument("--fuente", choices=("camara", "video", "sintetica"), default=env("DOJO_FUENTE", "camara"))
    ap.add_argument("--desde", default=SINTETICA, help="sintetica: la captura de camara.py que se reproduce")
    ap.add_argument("--ritmo", type=float, default=1.0, help="sintetica: x veces más rápido que la captura")
    ap.add_argument("--rapido", action="store_true", help="sintetica: sin esperar (para llenar un disco)")
    ap.add_argument("--eventos", type=int, default=0, help="sintetica: parar después de N eventos (0 = nunca)")
    ap.add_argument("--vueltas", type=int, default=0, help="sintetica: parar después de N vueltas a la captura (0 = nunca)")
    ap.add_argument("--pre", choices=("cpu", "vic"), default=env("DOJO_PRE", "vic"))
    ap.add_argument("--orden", default=env("DOJO_ORDEN", "Milk"))
    ap.add_argument("--video", default=env("DOJO_VIDEO", "/video/banda.mp4"))
    ap.add_argument("--guion")
    ap.add_argument("--engine", help="el engine (lo pasa servicio.py, del volumen /motores)")
    ap.add_argument("--decision", help="el .json del engine (su llave y el sha256 del ONNX)")
    ap.add_argument("--labels", default="/opt/dojo/modelo/labels.json")
    ap.add_argument("--segundos", type=float, default=0, help="cámara o video: parar después de S segundos (0 = nunca)")
    ap.add_argument("--verboso", action="store_true", help="una línea por evento (para probar; no en la Jetson)")
    a = ap.parse_args()
    if not ev_mod.BANDA_RE.match(a.banda):
        raise SystemExit("✗ --banda «{}»: minúsculas, números y _ (hasta 16)".format(a.banda))
    if a.ritmo <= 0:
        raise SystemExit("✗ --ritmo es mayor que 0")
    b = Banda(a, caso)

    def alto(signum, _frame):           # docker stop manda SIGINT (STOPSIGNAL de la imagen) o SIGTERM: termina el producto y sale
        b.parar = True
        if signum == signal.SIGINT:
            raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, alto)
    try:
        b.sintetica() if a.fuente == "sintetica" else b.camara()
    except KeyboardInterrupt:
        pass
    b.resumen(final=True)
    c = b.buf.contar()
    decir("buffer eventos={} pendientes={} fotos={} buffer_mb={} libre_mb={}".format(c["eventos"], c["pendientes"], c["fotos"],
                                                                                    c["buffer_mb"], c["libre_mb"]))
    b.buf.cerrar()


if __name__ == "__main__":
    main()
