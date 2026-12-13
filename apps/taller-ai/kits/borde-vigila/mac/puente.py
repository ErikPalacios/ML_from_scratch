#!/usr/bin/env python3
"""El puente de tu Mac (estación 8 de «IA en el borde»): de la base del receptor a Prometheus, con la hora de ORIGEN. No se toca.

    python3 mac/puente.py                          # lo arranca mac/vigilancia.sh arrancar (en tu Mac, no en Docker)
    python3 mac/puente.py --una-vez                # una vuelta y sale (las pruebas)

Por qué un puente: Prometheus normalmente JALA (pull, scrape) las métricas de cada equipo cada 15 s y les pone la hora a la que
las jaló. Con la Jetson eso falla dos veces: tu Mac no debe poder entrarle a la Jetson (la estación 6 decidió que la Jetson
empuja y la Mac solo recibe), y lo que la Jetson guardó durante un corte de red llegaría con la hora de llegada, todo
amontonado en el minuto en que volvió la red. Así que el puente:
  1. cada PUENTE_CADA_S lee lo nuevo de recibido.db (solo lectura: registros de métricas y eventos);
  2. les pone su hora de origen con TU pipeline/hora.py (desfase por boot_id / arranque: el mínimo de recibido − hora_mono);
  3. las convierte en series (dojo_temp_celsius{banda,zona}, dojo_productos_total{banda}, …; ver SERIES abajo) y calcula el
     drift de la última ventana con TU pipeline/drift.py contra la referencia de campo (referencia.json);
  4. las EMPUJA a Prometheus por remote write 1.0 (POST /api/v1/write: un protobuf comprimido con snappy, hecho aquí a mano con
     la biblioteca estándar), cada serie ordenada por hora. Prometheus las guarda con ESA hora, también si son de hace horas
     (storage.tsdb.out_of_order_time_window de prometheus.yml).
  5. expone /metrics (127.0.0.1:PUERTO_PUENTE) para que Prometheus SÍ le haga scrape AL PUENTE (en tu Mac): ahí está
     dojo_ultimo_contacto_timestamp_seconds{banda} (la hora de tu Mac a la que llegó lo último: con eso se alerta el
     silencio) y las cuentas del propio puente (dojo_puente_*). Si el puente muere, up{job="puente"} = 0: alerta PuenteCaido.
Reglas del remote write 1.0 que el puente cumple (spec de abril de 2023 y write_handler.go de Prometheus v3.16.0):
  - etiquetas ordenadas por nombre, __name__ incluida, ningún valor vacío (una etiqueta sin valor no se manda);
  - las muestras de cada serie en orden de hora (desordenadas en el mismo request, Prometheus tira alguna sin decir nada);
  - un 400 tira el lote ENTERO y no se reintenta igual: el puente aparta antes lo que ya no cabe (más viejo que
    OOO_VENTANA − OOO_MARGEN_S, o más de FUTURO_MAX_S adelante) y, si aun así llega un 400, parte el lote en mitades hasta
    aislar la serie mala, la cuenta en dojo_puente_rechazadas_total{motivo} y sigue;
  - un 5xx o la red caída: se reintenta en la siguiente vuelta (no avanza el cursor).
Recuerda hasta dónde mandó en ~/dojo-b8/puente.json (el rowid de cada tabla, los desfases y los contadores acumulados).
Reenviar lo mismo es seguro: misma serie, misma hora y mismo valor → Prometheus lo acepta igual (revisión de hechos, VIVO).
Python 3, biblioteca estándar.
"""
import argparse
import http.server
import json
import math
import os
import socketserver
import sqlite3
import struct
import sys
import threading
import time
import urllib.error
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(AQUI)
for _d in (KIT, os.path.join(KIT, "pipeline")):
    if _d not in sys.path:
        sys.path.insert(0, _d)
from mundo.comun import caso, duracion_s, leer_json  # noqa: E402

VERSION = "puente.py v1"
SIN_PMIC = ("PMIC-Die",)                 # fija en 100 °C (valor del driver): no se grafica ni se alerta


# ---------------------------------------------------------------- remote write a mano (protobuf + snappy de bloque)
def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def campo(num, datos):
    """Un campo de longitud (tipo 2 del cable de protobuf): etiqueta, largo, bytes."""
    return varint((num << 3) | 2) + varint(len(datos)) + datos


def etiqueta(nombre, valor):          # Label { string name = 1; string value = 2; }
    return campo(1, nombre.encode("utf-8")) + campo(2, valor.encode("utf-8"))


def muestra(valor, ts_ms):            # Sample { double value = 1; int64 timestamp = 2; }  (ms)
    return varint((1 << 3) | 1) + struct.pack("<d", float(valor)) + varint(2 << 3) + varint(int(ts_ms) & 0xFFFFFFFFFFFFFFFF)


def serie(etiquetas, muestras):       # TimeSeries { repeated Label labels = 1; repeated Sample samples = 2; }
    cuerpo = b"".join(campo(1, etiqueta(k, v)) for k, v in sorted(etiquetas))
    return cuerpo + b"".join(campo(2, muestra(v, t)) for t, v in sorted(muestras))


def write_request(series):            # WriteRequest { repeated TimeSeries timeseries = 1; }
    return b"".join(campo(1, serie(e, m)) for e, m in series)


def snappy_literales(datos, trozo=65536):
    """Snappy de BLOQUE (el que pide remote write; el «framed» no) con puros literales: el largo como varint y trozos de hasta
    64 KiB, cada uno con su etiqueta de literal. No comprime nada, pero es snappy válido (format_description.txt de Google)."""
    out = bytearray(varint(len(datos)))
    for i in range(0, len(datos), trozo):
        p = datos[i:i + trozo]
        n = len(p) - 1
        if n < 60:
            out.append(n << 2)
        elif n < 1 << 8:
            out.append(60 << 2)
            out += struct.pack("<B", n)
        elif n < 1 << 16:
            out.append(61 << 2)
            out += struct.pack("<H", n)
        else:
            out.append(62 << 2)
            out += struct.pack("<I", n)[:3]
        out += p
    return bytes(out)


class Rechazo(Exception):
    def __init__(self, codigo, texto):
        Exception.__init__(self, "{} {}".format(codigo, texto))
        self.codigo, self.texto = codigo, texto


def mandar(url, series, timeout=10):
    """POST /api/v1/write. → None si 204/200; Rechazo si 4xx (no se reintenta igual); OSError si 5xx o red (se reintenta)."""
    req = urllib.request.Request(url, data=snappy_literales(write_request(series)), method="POST")
    req.add_header("Content-Encoding", "snappy")
    req.add_header("Content-Type", "application/x-protobuf")
    req.add_header("X-Prometheus-Remote-Write-Version", "0.1.0")
    req.add_header("User-Agent", "dojo-puente/1")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read()
            return None
    except urllib.error.HTTPError as e:
        texto = e.read().decode("utf-8", "replace").strip()[:300]
        if 400 <= e.code < 500 and e.code != 429:
            raise Rechazo(e.code, texto)
        raise OSError("{} {}".format(e.code, texto))


def motivo(texto):
    for clave in ("too old", "out of bounds", "out of order", "duplicate", "too far in the future"):
        if clave in texto:
            return clave.replace(" ", "_")
    return "otro"


# ---------------------------------------------------------------- de registros a series
def lbl(**kw):
    """Las etiquetas sin valores vacíos (la spec lo prohíbe), como tupla de pares."""
    return tuple((k, str(v)) for k, v in kw.items() if v not in (None, ""))


def series_de_registro(r, real, cont):
    """Un registro de métricas (metricas v1) con su hora real → [(etiquetas, ts_ms, valor)]. cont: los contadores acumulados
    de esa banda ({"vigia", "productos", "dudosos"}), que se actualizan aquí."""
    b = r["banda"]
    ts = int(round(real * 1000))
    out = []

    def p(nombre, valor, **extra):
        if valor is not None and not (isinstance(valor, float) and math.isnan(valor)):
            out.append((lbl(__name__=nombre, banda=b, **extra), ts, float(valor)))
    for zona, v in sorted(r["temp"].items()):
        if zona not in SIN_PMIC and v:
            p("dojo_temp_celsius", v[2], zona=zona)                     # el máximo de la ventana
    mem = r["mem_mb"]
    if mem.get("disponible"):
        p("dojo_memoria_disponible_bytes", mem["disponible"][0] * 1048576)   # el mínimo de la ventana
    p("dojo_swap_usado_bytes", (mem.get("swap_usado") or 0) * 1048576)
    if mem.get("nvmap") is not None:
        p("dojo_nvmap_bytes", mem["nvmap"] * 1048576)
    g = r["gpu"]
    if g.get("carga"):
        p("dojo_gpu_carga_ratio", g["carga"][1])
    if g.get("tope_mhz"):
        p("dojo_gpu_tope_hertz", g["tope_mhz"] * 1e6)
    p("dojo_cpu_nucleos_en_linea", r["cpu"].get("en_linea"))
    if r["cpu"].get("tope_mhz"):
        p("dojo_cpu_tope_hertz", r["cpu"]["tope_mhz"] * 1e6)
    p("dojo_modo_energia_info", 1, modo=r["modo"].get("nombre") or "desconocido")
    bc = r["banda_cuentas"]
    if bc.get("fps"):
        p("dojo_fps", bc["fps"][1])
    if cont.get("vigia") != r["arranque"]:                             # otro arranque del vigía: el contador vuelve a 0
        cont.update(vigia=r["arranque"], productos=0, dudosos=0)
    cont["productos"] += int(bc.get("productos") or 0)
    cont["dudosos"] += int(bc.get("dudoso") or 0)
    p("dojo_productos_total", cont["productos"])
    p("dojo_dudosos_total", cont["dudosos"])
    p("dojo_productos_por_ventana", bc.get("productos") or 0)
    ota = r["ota"]
    if ota.get("ranura"):
        p("dojo_ranura_info", 1, ranura=ota["ranura"], version=ota.get("version"))
    if ota.get("fase"):
        p("dojo_fase_info", 1, fase=ota["fase"])
    buf = r["buffer"]
    p("dojo_buffer_atraso", buf.get("atraso_eventos"), tipo="eventos")
    p("dojo_buffer_atraso", buf.get("atraso_metricas"), tipo="metricas")
    if buf.get("disco_libre_mb") is not None:
        p("dojo_disco_libre_bytes", buf["disco_libre_mb"] * 1048576)
    p("dojo_enviador_fallas_seguidas", buf.get("enviador_fallas"))
    p("dojo_metricas_perdidas_total", buf.get("metricas_perdidas"))
    p("dojo_imagen_medidas_por_ventana", r["imagen"].get("n"))
    return out


# ---------------------------------------------------------------- el puente
class Puente(object):
    def __init__(self, a, c):
        self.a, self.c = a, c
        self.url = a.prometheus.rstrip("/") + "/api/v1/write"
        self.estado = leer_json(a.estado, None) or {"cursor": {"metricas": 0, "eventos": 0}, "desfases": {"m": {}, "e": {}},
                                                     "contadores": {}, "ultimo_contacto": {}}
        self.ooo_s = duracion_s(os.environ.get("DOJO_VIGIA_OOO_VENTANA") or c["OOO_VENTANA"])
        self.margen_s = float(os.environ.get("DOJO_VIGIA_OOO_MARGEN_S") or c["OOO_MARGEN_S"])
        self.futuro_s = float(c["FUTURO_MAX_S"])
        self.drift_s = float(os.environ.get("DOJO_VIGIA_DRIFT_VENTANA_MIN") or c["DRIFT_VENTANA_MIN"]) * 60
        self.paso_s = float(os.environ.get("DOJO_VIGIA_DRIFT_PASO_S") or c["DRIFT_PASO_S"])
        self.cuentas = {"vueltas": 0, "muestras": 0, "series": 0, "peticiones": 0}
        self.rechazadas, self.apartadas = {}, {}
        self.recientes = {"m": [], "e": []}        # lo de la última ventana de drift (con hora_real)
        self.ultimo_ok = None
        self.error = None
        self.candado = threading.Lock()

    def db(self):
        return sqlite3.connect("file:{}?mode=ro".format(os.path.join(os.path.expanduser(self.a.datos), "recibido.db")), uri=True, timeout=10)

    def leer(self, tabla, cursor, limite=20000):
        con = self.db()
        try:
            if not con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (tabla,)).fetchone():
                return []
            return [(rid, json.loads(j), rec) for rid, j, rec in
                    con.execute("SELECT rowid, json, recibido FROM {} WHERE rowid > ? ORDER BY rowid LIMIT ?".format(tabla), (cursor, limite))]
        finally:
            con.close()

    def contacto_inicial(self):
        """Al arrancar sin estado: la última llegada de cada banda (una pasada por la base)."""
        con = self.db()
        try:
            for tabla in ("eventos", "metricas"):
                if con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (tabla,)).fetchone():
                    for banda, t in con.execute("SELECT banda, MAX(recibido) FROM {} GROUP BY banda".format(tabla)):
                        self.estado["ultimo_contacto"][banda] = max(t, self.estado["ultimo_contacto"].get(banda, 0))
        finally:
            con.close()

    def desfases(self, filas, clave, cual):
        import hora                                   # TU pipeline/hora.py (paso 2)
        nuevos = hora.desfase_por_arranque(filas, clave)
        d = self.estado["desfases"][cual]
        for g, v in nuevos.items():
            d[g] = min(v, d.get(g, v))
        return d

    def vuelta(self):
        import hora
        with self.candado:
            self.cuentas["vueltas"] += 1
        cm, ce = self.estado["cursor"]["metricas"], self.estado["cursor"]["eventos"]
        mets = self.leer("metricas", cm)
        evs = self.leer("eventos", ce)
        for _, x, rec in mets + evs:
            b = x.get("banda")
            self.estado["ultimo_contacto"][b] = max(rec, self.estado["ultimo_contacto"].get(b, 0))
        if not mets and not evs:
            self.ultimo_ok = time.time()
            return 0
        fm = [dict(x, recibido=rec) for _, x, rec in mets]
        fe = [{"arranque": x["arranque"], "hora_mono": x["hora_mono"], "recibido": rec, "veredicto": x.get("veredicto"),
               "confianza": x.get("confianza", 0.0), "banda": x.get("banda")} for _, x, rec in evs]
        dm = self.desfases(fm, "boot_id", "m") if fm else self.estado["desfases"]["m"]
        de = self.desfases(fe, "arranque", "e") if fe else self.estado["desfases"]["e"]
        muestras = []
        contadores = json.loads(json.dumps(self.estado["contadores"]))   # copia: si el envío falla, nada se cuenta dos veces
        for f in fm:
            f["hora_real"] = hora.hora_real(f, dm, "boot_id")
            cont = contadores.setdefault(f["banda"], {})
            muestras += series_de_registro(f, f["hora_real"], cont)
            try:
                d = hora.desfase_reloj(f, f["hora_real"])
                muestras.append((lbl(__name__="dojo_reloj_desfase_seconds", banda=f["banda"]), int(round(f["hora_real"] * 1000)), d))
            except Exception:                      # noqa: BLE001 — una hora ilegible no tumba la vuelta
                pass
        for f in fe:
            f["hora_real"] = hora.hora_real(f, de, "arranque")
        recientes, extra = self.drift(fm, fe)
        muestras += extra
        self.enviar(muestras)
        # solo si se mandó (o se apartó a propósito) avanza el cursor
        self.estado["contadores"], self.recientes = contadores, recientes
        if mets:
            self.estado["cursor"]["metricas"] = mets[-1][0]
        if evs:
            self.estado["cursor"]["eventos"] = evs[-1][0]
        self.guardar()
        self.ultimo_ok = time.time()
        return len(muestras)

    def drift(self, fm, fe):
        """El drift con TU pipeline/drift.py: la ventana de DRIFT_VENTANA_MIN que termina en cada múltiplo de DRIFT_PASO_S
        (hora de origen) que cubren los datos nuevos, y la que termina en lo más nuevo. Así lo que llega tarde (un corte de red)
        también se evalúa en SU hora: la luz que bajó durante el corte aparece en la gráfica donde pasó."""
        ref = leer_json(os.path.expanduser(self.a.referencia), None)
        rec = {"m": self.recientes["m"] + fm, "e": self.recientes["e"] + fe}
        if not ref or not ref.get("campo") or not rec["m"]:
            return rec, []
        import drift
        nuevos = [m["hora_real"] for m in fm] + [e["hora_real"] for e in fe]
        nuevo = max(m["hora_real"] for m in rec["m"])
        cortes = set()
        if nuevos:
            t = math.ceil(min(nuevos) / self.paso_s) * self.paso_s
            while t <= max(nuevos):
                cortes.add(t)
                t += self.paso_s
            cortes.add(max(nuevos))
        out = []
        for banda in sorted(set(m["banda"] for m in rec["m"])):
            ms = [m for m in rec["m"] if m["banda"] == banda]
            es = [e for e in rec["e"] if e.get("banda") == banda]
            for hasta in sorted(cortes):
                v = drift.juntar(ms, es, self.c, hasta - self.drift_s, hasta + 0.001)
                if not v["registros"] and not v["productos"]:
                    continue
                r = drift.evaluar(v, ref["campo"], self.c)
                ts = int(round(hasta * 1000))
                for medida, valor in sorted(r["psi"].items()):
                    if not (isinstance(valor, float) and math.isnan(valor)):
                        out.append((lbl(__name__="dojo_drift_psi", banda=banda, medida=medida), ts, valor))
                out.append((lbl(__name__="dojo_drift_productos", banda=banda), ts, float(v["productos"])))
                if not math.isnan(r["z_dudosos"]):
                    out.append((lbl(__name__="dojo_dudosos_z", banda=banda), ts, r["z_dudosos"]))
        # se guarda lo de la última ventana (más un margen), para la siguiente vuelta
        rec = {k: [x for x in v if x["hora_real"] >= nuevo - self.drift_s - 120] for k, v in rec.items()}
        return rec, out

    def enviar(self, muestras):
        ahora = time.time()
        viejo, futuro = (ahora - self.ooo_s + self.margen_s) * 1000, (ahora + self.futuro_s) * 1000
        por_serie = {}
        for etq, ts, v in muestras:
            if ts < viejo:
                self.apartadas["fuera_de_ventana"] = self.apartadas.get("fuera_de_ventana", 0) + 1
            elif ts > futuro:
                self.apartadas["futuro"] = self.apartadas.get("futuro", 0) + 1
            else:
                por_serie.setdefault(tuple(sorted(etq)), {})[ts] = v      # la misma hora dos veces: gana la última
        series = [(list(e), sorted(m.items())) for e, m in sorted(por_serie.items())]
        for i in range(0, len(series), 500):
            self.mandar_partiendo(series[i:i + 500])

    def mandar_partiendo(self, series):
        try:
            with self.candado:
                self.cuentas["peticiones"] += 1
            mandar(self.url, series)
            with self.candado:
                self.cuentas["series"] += len(series)
                self.cuentas["muestras"] += sum(len(m) for _, m in series)
        except Rechazo as r:
            if len(series) == 1:
                k = motivo(r.texto)
                self.rechazadas[k] = self.rechazadas.get(k, 0) + len(series[0][1])
                print("! Prometheus rechazó {} ({}): {}".format(dict(series[0][0]).get("__name__"), r.codigo, r.texto[:160]))
                sys.stdout.flush()
                return
            mitad = len(series) // 2
            self.mandar_partiendo(series[:mitad])
            self.mandar_partiendo(series[mitad:])

    def guardar(self):
        p = os.path.expanduser(self.a.estado)
        d = os.path.dirname(p)
        if d and not os.path.isdir(d):
            os.makedirs(d)
        tmp = p + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.estado, f, sort_keys=True)
        os.replace(tmp, p)

    def metrics(self):
        """El texto de /metrics (formato de exposición de Prometheus)."""
        ls = ["# HELP dojo_ultimo_contacto_timestamp_seconds Hora de tu Mac a la que llegó lo último de cada banda.",
              "# TYPE dojo_ultimo_contacto_timestamp_seconds gauge"]
        for b, t in sorted(self.estado["ultimo_contacto"].items()):
            ls.append('dojo_ultimo_contacto_timestamp_seconds{{banda="{}"}} {:.3f}'.format(b, t))
        with self.candado:
            for k in ("vueltas", "muestras", "series", "peticiones"):
                ls += ["# TYPE dojo_puente_{}_total counter".format(k), "dojo_puente_{}_total {}".format(k, self.cuentas[k])]
            ls.append("# TYPE dojo_puente_rechazadas_total counter")
            for k in sorted(set(self.rechazadas) | {"too_old"}):
                ls.append('dojo_puente_rechazadas_total{{motivo="{}"}} {}'.format(k, self.rechazadas.get(k, 0)))
            ls.append("# TYPE dojo_puente_apartadas_total counter")
            for k in sorted(set(self.apartadas) | {"fuera_de_ventana", "futuro"}):
                ls.append('dojo_puente_apartadas_total{{motivo="{}"}} {}'.format(k, self.apartadas.get(k, 0)))
        ls += ["# TYPE dojo_puente_ultimo_ok_timestamp_seconds gauge",
               "dojo_puente_ultimo_ok_timestamp_seconds {:.3f}".format(self.ultimo_ok or 0),
               "# TYPE dojo_puente_error gauge", "dojo_puente_error {}".format(1 if self.error else 0)]
        return "\n".join(ls) + "\n"


def servir(puente, escuchar):
    ip, _, puerto = escuchar.rpartition(":")

    class M(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path.split("?")[0] != "/metrics":
                self.send_response(404)
                self.end_headers()
                return
            cuerpo = puente.metrics().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

    class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True
    s = S((ip, int(puerto)), M)
    h = threading.Thread(target=s.serve_forever, name="metrics")
    h.daemon = True
    h.start()
    return s


def main():
    c = caso()
    env = os.environ.get
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", default=env("DOJO_RECIBIDO_DIR", "~/dojo-b6/recibido"), help="la carpeta de recibido.db")
    ap.add_argument("--prometheus", default=env("DOJO_PROMETHEUS", "http://127.0.0.1:{}".format(c["PUERTO_PROMETHEUS"])))
    ap.add_argument("--escuchar", default=env("DOJO_PUENTE_ESCUCHAR", "127.0.0.1:{}".format(c["PUERTO_PUENTE"])))
    ap.add_argument("--estado", default=env("DOJO_PUENTE_ESTADO", "~/dojo-b8/puente.json"))
    ap.add_argument("--referencia", default=env("DOJO_REFERENCIA", os.path.join(KIT, "referencia.json")))
    ap.add_argument("--cada", type=float, default=float(env("DOJO_VIGIA_PUENTE_CADA_S") or c["PUENTE_CADA_S"]))
    ap.add_argument("--una-vez", action="store_true")
    a = ap.parse_args()
    a.estado = os.path.expanduser(a.estado)
    p = Puente(a, c)
    if not p.estado["ultimo_contacto"]:
        p.contacto_inicial()
    print("### puente")
    print("version {} · python {} · datos {} · prometheus {} · cada {:.0f} s".format(VERSION, sys.version.split()[0], a.datos, a.prometheus, a.cada))
    print("ooo {:.0f} s (margen {:.0f}) · futuro {:.0f} s · drift {:.0f} min · referencia {}".format(
        p.ooo_s, p.margen_s, p.futuro_s, p.drift_s / 60, "sí" if os.path.exists(os.path.expanduser(a.referencia)) else "no (sin drift)"))
    sys.stdout.flush()
    if a.una_vez:
        n = p.vuelta()
        print("muestras {} · apartadas {} · rechazadas {}".format(n, json.dumps(p.apartadas, sort_keys=True), json.dumps(p.rechazadas, sort_keys=True)))
        return 0
    servir(p, a.escuchar)
    print("metrics http://{}/metrics".format(a.escuchar))
    sys.stdout.flush()
    espera = a.cada
    while True:
        try:
            n = p.vuelta()
            if p.error:
                print("✓ el puente volvió a mandar")
            p.error, espera = None, a.cada
            if n:
                print("{} vuelta: {} muestras · apartadas {} · rechazadas {}".format(time.strftime("%H:%M:%S"), n,
                      json.dumps(p.apartadas, sort_keys=True), json.dumps(p.rechazadas, sort_keys=True)))
        except NotImplementedError as e:
            p.error = str(e)
            print("! tu pipeline todavía no está: {} (el puente espera)".format(e))
            espera = 60
        except (OSError, sqlite3.Error) as e:
            if not p.error:
                print("✗ el puente no pudo: {} · reintento".format(str(e)[:200]))
            p.error, espera = str(e), min(60, espera * 2)
        sys.stdout.flush()
        time.sleep(espera)


if __name__ == "__main__":
    sys.exit(main())
