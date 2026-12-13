#!/usr/bin/env python3
"""El receptor de la oficina: corre en tu Mac y recibe los eventos (y las fotos dudosas) de cada banda. Solo la biblioteca
estándar; corre con el Python de tu Mac y con Python 3.6 (las pruebas lo corren en python:3.6-slim). Lo arranca mac/receptor.sh.

    python3 mac/receptor.py --escuchar 192.168.1.7:8765 --token-archivo ~/dojo-b6/secretos/token --datos ~/dojo-b6/recibido

Lo que revisa, en este orden, antes de tocar nada:
  403  la IP de quien llama no está en las redes permitidas (--red; por omisión las privadas de RFC 1918 y la Mac misma):
       aunque alguien llegara a este puerto desde fuera de la casa, no pasa.
  401  sin «Authorization: Bearer <token>» o con otro token (comparado con hmac.compare_digest: no deja adivinarlo por tiempos).
  413  el cuerpo pasa MAX_CUERPO (eventos) o MAX_FOTO (una foto): ni lo lee.
  400  el JSON no tiene la forma {"banda", "eventos": [...]}.
Rutas:
  GET  /salud                 → «ok» (sin token: para saber si está vivo)
  POST /eventos               → {"aceptados": [ids], "duplicados": [ids], "rechazados": [{"id", "errores"}]}
                                INSERT OR IGNORE por id: un evento que ya estaba es «duplicado» (y NO se vuelve a guardar).
                                Para el enviador, aceptado y duplicado son lo mismo: ya está aquí.
  PUT  /fotos/<id>.jpg        → 201 (X-Sha256 tiene que cuadrar; se escribe atómica: temporal, fsync, rename)
  GET  /resumen               → totales, duplicados ignorados y huecos de seq por arranque (con token)
Guarda en <datos>/recibido.db (SQLite, WAL) y <datos>/fotos/. Escucha en UNA IP (la de tu Mac en tu red), no en 0.0.0.0.

HTTP en claro con token, solo en tu red local (decisión de la estación). El riesgo, dicho: el token viaja sin cifrar; alguien en
la misma red (la misma Wi-Fi) lo puede leer y meter eventos y fotos falsas, y las fotos alimentan el reentrenamiento de la
estación 7 (envenenamiento de datos). Lo que cambia en una bodega de verdad: firmar cada cuerpo con HMAC (el token ya no viaja)
o TLS (https, un certificado propio). Aquí no se construyen: la lección es token + red privada + nada abierto hacia internet
(ningún port forwarding en el router). Y http.server es de laboratorio: la documentación de Python no lo recomienda en producción.

Escrito para Python 3.6: socketserver.ThreadingMixIn + HTTPServer (ThreadingHTTPServer es de 3.7), sin UPSERT (SQLite 3.24+).
"""
import argparse
import hashlib
import hmac
import http.server
import io
import ipaddress
import json
import os
import re
import socketserver
import sqlite3
import sys
import threading
import time

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _d in (os.path.join(KIT, "imagen", "offline"), os.path.dirname(os.path.abspath(__file__))):
    if os.path.exists(os.path.join(_d, "evento.py")):
        sys.path.insert(0, _d)
        break
import evento as ev_mod  # noqa: E402

VERSION = "receptor.py v1"
# Las redes privadas de RFC 1918, escritas a mano: ipaddress.is_private de Python 3.6 también dice «privada» a 0.0.0.0/8,
# 127/8, 169.254/16, las de documentación… La Mac misma (127.0.0.0/8) solo si se pide con --red (las pruebas).
PRIVADAS = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
FOTO_RE = re.compile(r"^/fotos/([a-z0-9_]{1,16}-[0-9a-f]{8}-[0-9]{1,12})\.jpg$")
ESQUEMA = """
CREATE TABLE IF NOT EXISTS eventos (id TEXT PRIMARY KEY, banda TEXT NOT NULL, arranque TEXT NOT NULL, seq INTEGER NOT NULL,
                                    hora TEXT NOT NULL, veredicto TEXT NOT NULL, foto TEXT, json TEXT NOT NULL, recibido REAL NOT NULL);
CREATE INDEX IF NOT EXISTS eventos_arranque ON eventos(banda, arranque, seq);
CREATE TABLE IF NOT EXISTS fotos (id TEXT PRIMARY KEY, bytes INTEGER NOT NULL, sha256 TEXT NOT NULL, recibida REAL NOT NULL);
CREATE TABLE IF NOT EXISTS contadores (clave TEXT PRIMARY KEY, valor INTEGER NOT NULL);
"""


def leer_caso():
    for d in (KIT, os.path.dirname(os.path.abspath(__file__))):
        p = os.path.join(d, "caso.env")
        if os.path.exists(p):
            out = {}
            with open(p, encoding="utf-8") as f:
                for l in f:
                    l = l.split("#", 1)[0].strip()
                    if "=" in l:
                        k, v = l.split("=", 1)
                        out[k.strip()] = v.strip()
            return out
    return {}


def escribir_atomico(ruta, datos):
    tmp = "{}.tmp-{}".format(ruta, threading.get_ident())
    with open(tmp, "wb") as f:
        f.write(datos)
        f.flush()
        os.fsync(f.fileno())
    os.rename(tmp, ruta)
    fd = os.open(os.path.dirname(ruta), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Almacen(object):
    """recibido.db: una conexión para todos los hilos, con un candado (SQLite escribe de a uno; así es simple y seguro)."""

    def __init__(self, carpeta):
        self.carpeta = carpeta
        self.fotos = os.path.join(carpeta, "fotos")
        if not os.path.isdir(self.fotos):
            os.makedirs(self.fotos)
        self.db = sqlite3.connect(os.path.join(carpeta, "recibido.db"), check_same_thread=False, isolation_level=None, timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.candado = threading.Lock()
        with self.candado:
            for s in ESQUEMA.split(";"):
                if s.strip():
                    self.db.execute(s)

    def sumar(self, clave, n):
        if n:
            # INSERT OR IGNORE + UPDATE: lo mismo que un UPSERT («ON CONFLICT DO UPDATE»), que SQLite tiene desde 3.24;
            # Ubuntu 18.04 (la Jetson, y la prueba en Python 3.6) trae 3.22.
            self.db.execute("INSERT OR IGNORE INTO contadores (clave, valor) VALUES (?, 0)", (clave,))
            self.db.execute("UPDATE contadores SET valor = valor + ? WHERE clave = ?", (n, clave))

    def eventos(self, banda, evs):
        aceptados, duplicados, rechazados = [], [], []
        ahora = time.time()
        with self.candado:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                for ev in evs:
                    err = ev_mod.validar(ev)
                    if not err and ev["banda"] != banda:
                        err = ["el evento es de la banda «{}» y el lote de «{}»".format(ev["banda"], banda)]
                    if err:
                        rechazados.append({"id": ev.get("id") if isinstance(ev, dict) else None, "errores": err})
                        continue
                    cur = self.db.execute(
                        "INSERT OR IGNORE INTO eventos (id, banda, arranque, seq, hora, veredicto, foto, json, recibido) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (ev["id"], ev["banda"], ev["arranque"], ev["seq"], ev["hora"], ev["veredicto"], ev["foto"],
                         ev_mod.a_json(ev), ahora))
                    (aceptados if cur.rowcount == 1 else duplicados).append(ev["id"])
                self.sumar("aceptados", len(aceptados))
                self.sumar("duplicados_ignorados", len(duplicados))
                self.sumar("rechazados", len(rechazados))
                self.sumar("lotes", 1)
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise
        return {"aceptados": aceptados, "duplicados": duplicados, "rechazados": rechazados}

    def foto(self, foto_id, datos, sha):
        with self.candado:
            ya = self.db.execute("SELECT sha256 FROM fotos WHERE id = ?", (foto_id,)).fetchone()
            if ya and ya[0] == sha:
                self.sumar("fotos_duplicadas", 1)
                return 200
            escribir_atomico(os.path.join(self.fotos, foto_id + ".jpg"), datos)
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("INSERT OR REPLACE INTO fotos (id, bytes, sha256, recibida) VALUES (?, ?, ?, ?)", (foto_id, len(datos), sha, time.time()))
            self.sumar("fotos", 1)
            self.db.execute("COMMIT")
            return 201

    def resumen(self):
        with self.candado:
            q = lambda sql, *a: self.db.execute(sql, a).fetchall()   # noqa: E731
            cont = dict(q("SELECT clave, valor FROM contadores"))
            arranques = []
            for banda, arr, n, smin, smax, primero, ultimo in q(
                    "SELECT banda, arranque, COUNT(*), MIN(seq), MAX(seq), MIN(recibido), MAX(recibido) FROM eventos "
                    "GROUP BY banda, arranque ORDER BY MIN(recibido)"):
                seqs = [r[0] for r in q("SELECT seq FROM eventos WHERE banda = ? AND arranque = ? ORDER BY seq", banda, arr)]
                huecos, ant = [], None
                for s in seqs:
                    if ant is not None and s > ant + 1:
                        huecos.append([ant + 1, s - 1])
                    ant = s
                arranques.append({"banda": banda, "arranque": arr, "recibidos": n, "seq_min": smin, "seq_max": smax,
                                  "huecos": huecos[:20], "n_huecos": sum(b - a + 1 for a, b in huecos),
                                  "primero": round(primero, 3), "ultimo": round(ultimo, 3)})
            hace_1h = time.time() - 3600
            ver = dict(q("SELECT veredicto, COUNT(*) FROM eventos GROUP BY veredicto"))
            anunciadas = q("SELECT COUNT(*) FROM eventos WHERE foto IS NOT NULL")[0][0]
            fotos = q("SELECT COUNT(*), COALESCE(SUM(bytes), 0) FROM fotos")[0]
            return {"version": VERSION, "hora": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "sqlite": sqlite3.sqlite_version,
                    "eventos": q("SELECT COUNT(*) FROM eventos")[0][0], "ultima_hora": q("SELECT COUNT(*) FROM eventos WHERE recibido > ?", hace_1h)[0][0],
                    "aceptados": cont.get("aceptados", 0), "duplicados_ignorados": cont.get("duplicados_ignorados", 0),
                    "rechazados": cont.get("rechazados", 0), "lotes": cont.get("lotes", 0), "veredictos": ver,
                    "fotos_anunciadas": anunciadas, "fotos_recibidas": fotos[0], "fotos_bytes": fotos[1],
                    "fotos_duplicadas": cont.get("fotos_duplicadas", 0), "rechazos_http": dict((k[5:], v) for k, v in cont.items() if k.startswith("http_")),
                    "arranques": arranques}

    def http(self, codigo):
        with self.candado:
            self.sumar("http_{}".format(codigo), 1)


class Receptor(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def manejador(almacen, token, redes, max_cuerpo, max_foto, log):
    class M(http.server.BaseHTTPRequestHandler):
        server_version = VERSION
        sys_version = ""

        def log_message(self, formato, *a):
            log.write("{} {} {}\n".format(time.strftime("%Y-%m-%dT%H:%M:%S"), self.client_address[0], formato % a))
            log.flush()

        def responder(self, codigo, datos, tipo="application/json"):
            cuerpo = datos if isinstance(datos, bytes) else (json.dumps(datos, ensure_ascii=False) + "\n").encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            if codigo >= 400:
                self.send_header("Connection", "close")       # no leímos el cuerpo: que el cliente no reuse la conexión
                self.close_connection = True
            self.end_headers()
            self.wfile.write(cuerpo)
            if codigo >= 400:
                almacen.http(codigo)

        def origen_ok(self):
            try:
                ip = ipaddress.ip_address(self.client_address[0])
            except ValueError:
                return False
            if getattr(ip, "ipv4_mapped", None):
                ip = ip.ipv4_mapped
            return any(ip in r for r in redes)

        def revisar(self, con_token=True):
            """403 → 401. → True si sigue."""
            if not self.origen_ok():
                self.responder(403, {"error": "tu IP ({}) no está en las redes permitidas".format(self.client_address[0])})
                return False
            if con_token:
                h = self.headers.get("Authorization", "")
                dado = h[7:].strip() if h.startswith("Bearer ") else ""
                try:
                    # En bytes: compare_digest con str no ASCII lanza TypeError (y http.server decodifica las cabeceras como
                    # latin-1: un cliente podría mandar «ñ» y tumbar la petición con un 500).
                    igual = bool(dado) and hmac.compare_digest(dado.encode("latin-1"), token.encode("utf-8"))
                except (TypeError, UnicodeError):
                    igual = False
                if not igual:
                    self.responder(401, {"error": "sin token o con otro token"})
                    return False
            return True

        def cuerpo(self, maximo):
            """413 si pasa del máximo (sin leerlo). → bytes o None."""
            try:
                n = int(self.headers.get("Content-Length", "-1"))
            except ValueError:
                n = -1
            if n < 0:
                self.responder(411, {"error": "falta Content-Length"})
                return None
            if n > maximo:
                self.responder(413, {"error": "el cuerpo pesa {} bytes y el máximo es {}".format(n, maximo)})
                return None
            return self.rfile.read(n)

        def do_GET(self):
            if self.path == "/salud":
                if self.revisar(con_token=False):
                    self.responder(200, b"ok\n", "text/plain; charset=utf-8")
            elif self.path == "/resumen":
                if self.revisar():
                    self.responder(200, almacen.resumen())
            else:
                if self.revisar(con_token=False):
                    self.responder(404, {"error": "no hay {}".format(self.path[:60])})

        def do_POST(self):
            if not self.revisar():
                return
            if self.path != "/eventos":
                self.responder(404, {"error": "no hay {}".format(self.path[:60])})
                return
            datos = self.cuerpo(max_cuerpo)
            if datos is None:
                return
            try:
                lote = json.loads(datos.decode("utf-8"))
                banda, evs = lote["banda"], lote["eventos"]
                if not isinstance(banda, str) or not isinstance(evs, list):
                    raise TypeError("forma")
            except (ValueError, KeyError, TypeError, UnicodeDecodeError) as e:
                self.responder(400, {"error": "se esperaba {{\"banda\": \"…\", \"eventos\": [...]}} ({})".format(type(e).__name__)})
                return
            self.responder(200, almacen.eventos(banda, evs))

        def do_PUT(self):
            if not self.revisar():
                return
            m = FOTO_RE.match(self.path)
            if not m:
                self.responder(404, {"error": "las fotos van a /fotos/<id>.jpg"})
                return
            datos = self.cuerpo(max_foto)
            if datos is None:
                return
            sha = hashlib.sha256(datos).hexdigest()
            if sha != self.headers.get("X-Sha256", ""):
                self.responder(400, {"error": "la foto llegó incompleta o distinta (X-Sha256 no cuadra)"})
                return
            if not datos.startswith(b"\xff\xd8"):
                self.responder(400, {"error": "no es un JPEG"})
                return
            self.responder(almacen.foto(m.group(1), datos, sha), {"ok": True, "id": m.group(1)})

    return M


def salida_utf8():
    for nombre in ("stdout", "stderr"):
        flujo = getattr(sys, nombre)
        if (flujo.encoding or "").lower().replace("-", "") != "utf8":
            setattr(sys, nombre, io.TextIOWrapper(flujo.buffer, encoding="utf-8", line_buffering=True))


def main():
    salida_utf8()
    caso = leer_caso()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--escuchar", required=True, help="<IP de tu Mac en tu red>:<puerto>, por ejemplo 192.168.1.7:8765")
    ap.add_argument("--token-archivo", default=os.path.expanduser("~/dojo-b6/secretos/token"))
    ap.add_argument("--datos", default=os.path.expanduser("~/dojo-b6/recibido"))
    ap.add_argument("--red", action="append", help="una red permitida (CIDR), p. ej. 192.168.1.0/24; se puede repetir. "
                                                   "Por omisión: las privadas de RFC 1918")
    ap.add_argument("--todas-las-interfaces", action="store_true",
                    help="permite --escuchar 0.0.0.0 (solo dentro de un contenedor de prueba: en tu Mac, escucha en su IP)")
    a = ap.parse_args()
    ip, _, puerto = a.escuchar.rpartition(":")
    if ip in ("0.0.0.0", "", "::") and not a.todas_las_interfaces:
        raise SystemExit("✗ --escuchar {}: escuchar en todas las interfaces abre el puerto también en las redes que no son tu casa "
                         "(el Wi-Fi de un café, una VPN). Usa la IP de tu Mac en tu red: ipconfig getifaddr en0".format(a.escuchar))
    redes = [ipaddress.ip_network(r, strict=False) for r in (a.red or PRIVADAS)]
    with open(os.path.expanduser(a.token_archivo), encoding="utf-8") as f:
        token = f.read().strip()
    if len(token) < 20:
        raise SystemExit("✗ el token de {} es muy corto: hazlo con mac/token.sh".format(a.token_archivo))
    almacen = Almacen(os.path.expanduser(a.datos))
    m = manejador(almacen, token, redes, int(caso.get("MAX_CUERPO", 1048576)), int(caso.get("MAX_FOTO", 262144)), sys.stdout)
    servidor = Receptor((ip or "0.0.0.0", int(puerto)), m)
    print("### receptor")
    print("version {} · python {} · sqlite {}".format(VERSION, sys.version.split()[0], sqlite3.sqlite_version))
    print("escuchando http://{}:{}".format(ip or "0.0.0.0", puerto))
    print("redes permitidas {}".format(" ".join(str(r) for r in redes)))
    print("datos {} · token {} ({} caracteres)".format(a.datos, a.token_archivo, len(token)))
    print("max_cuerpo {} · max_foto {}".format(caso.get("MAX_CUERPO", 1048576), caso.get("MAX_FOTO", 262144)))
    print("### peticiones")
    sys.stdout.flush()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    servidor.server_close()


if __name__ == "__main__":
    main()
