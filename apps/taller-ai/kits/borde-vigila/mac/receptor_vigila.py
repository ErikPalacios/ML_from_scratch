#!/usr/bin/env python3
"""El receptor de tu Mac con métricas (estación 8 de «IA en el borde»): el de la estación 6, tal cual, más POST /metricas.
No se toca. Lo arranca mac/receptor.sh (en lugar del de la estación 6: mismo puerto, misma base, mismo token).

    python3 mac/receptor_vigila.py --escuchar 192.168.1.7:8765
    python3 mac/receptor_vigila.py --escuchar 127.0.0.1:8765 --red 127.0.0.0/8 --datos ~/dojo-b8/prueba/recibido   # pruebas

Qué agrega, sin tocar receptor.py (se importa; su copia vive en mundo/de-otras/b6/mac/ con su sha256):
  POST /metricas   {"banda": "b1", "metricas": [registro, …]} → {"aceptados", "duplicados", "rechazados"}, como /eventos.
                   Cada registro se valida con metricas.validar (el mismo archivo que corre en la Jetson) y se guarda con
                   INSERT OR IGNORE en la tabla metricas de LA MISMA base (recibido.db), con la hora a la que llegó
                   («recibido», el reloj de tu Mac): con ella pipeline/hora.py reconstruye la hora de origen.
  GET /metricas/resumen   cuántos registros por banda, arranque y boot_id, el primero y el último.
Las mismas reglas de la estación 6: solo las redes permitidas (RFC 1918 por omisión), token con hmac.compare_digest, cuerpo
con tope (MAX_CUERPO). Python 3.6 o más nuevo, biblioteca estándar.
"""
import argparse
import ipaddress
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(AQUI)
for _d in (os.path.join(KIT, "mundo", "de-otras", "b6", "offline"), os.path.join(KIT, "mundo", "de-otras", "b6", "mac"),
           os.path.join(KIT, "imagen", "vigila")):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import receptor as rec  # noqa: E402  (estación 6)
import metricas as met_mod  # noqa: E402  (el de la imagen)

VERSION = "receptor_vigila.py v1"
ESQUEMA = """
CREATE TABLE IF NOT EXISTS metricas (id TEXT PRIMARY KEY, banda TEXT NOT NULL, arranque TEXT NOT NULL, seq INTEGER NOT NULL,
                                     boot_id TEXT NOT NULL, hora TEXT NOT NULL, hora_mono REAL NOT NULL, json TEXT NOT NULL,
                                     recibido REAL NOT NULL);
CREATE INDEX IF NOT EXISTS metricas_recibido ON metricas(recibido);
CREATE INDEX IF NOT EXISTS metricas_boot ON metricas(banda, boot_id, hora_mono)
"""


class AlmacenVigila(rec.Almacen):
    def __init__(self, carpeta):
        rec.Almacen.__init__(self, carpeta)
        with self.candado:
            for s in ESQUEMA.split(";"):
                if s.strip():
                    self.db.execute(s)

    def metricas(self, banda, regs):
        aceptados, duplicados, rechazados = [], [], []
        ahora = time.time()
        with self.candado:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                for r in regs:
                    err = met_mod.validar(r)
                    if not err and r["banda"] != banda:
                        err = ["el registro es de la banda «{}» y el lote de «{}»".format(r["banda"], banda)]
                    if err:
                        rechazados.append({"id": r.get("id") if isinstance(r, dict) else None, "errores": err})
                        continue
                    c = self.db.execute("INSERT OR IGNORE INTO metricas (id, banda, arranque, seq, boot_id, hora, hora_mono, json, recibido) "
                                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                        (r["id"], r["banda"], r["arranque"], r["seq"], r["boot_id"], r["hora"], float(r["hora_mono"]),
                                         met_mod.a_json(r), ahora))
                    (aceptados if c.rowcount else duplicados).append(r["id"])
                self.sumar("metricas_aceptadas", len(aceptados))
                self.sumar("metricas_duplicadas", len(duplicados))
                self.sumar("metricas_rechazadas", len(rechazados))
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise
        return {"aceptados": aceptados, "duplicados": duplicados, "rechazados": rechazados}

    def resumen_metricas(self):
        with self.candado:
            filas = self.db.execute("SELECT banda, arranque, boot_id, COUNT(*), MIN(seq), MAX(seq), MIN(recibido), MAX(recibido) "
                                    "FROM metricas GROUP BY banda, arranque, boot_id ORDER BY MIN(recibido)").fetchall()
            total = self.db.execute("SELECT COUNT(*) FROM metricas").fetchone()[0]
        return {"version": VERSION, "metricas": total,
                "arranques": [{"banda": f[0], "arranque": f[1][:8], "boot_id": f[2][:8], "registros": f[3], "seq_min": f[4],
                               "seq_max": f[5], "primero": round(f[6], 1), "ultimo": round(f[7], 1)} for f in filas]}


def manejador(almacen, token, redes, max_cuerpo, max_foto, log):
    Base = rec.manejador(almacen, token, redes, max_cuerpo, max_foto, log)

    class M(Base):
        server_version = VERSION

        def do_GET(self):
            if self.path == "/metricas/resumen":
                if self.revisar():
                    self.responder(200, almacen.resumen_metricas())
                return
            Base.do_GET(self)

        def do_POST(self):
            if self.path != "/metricas":
                Base.do_POST(self)
                return
            if not self.revisar():
                return
            datos = self.cuerpo(max_cuerpo)
            if datos is None:
                return
            try:
                lote = json.loads(datos.decode("utf-8"))
                banda, regs = lote["banda"], lote["metricas"]
                if not isinstance(banda, str) or not isinstance(regs, list):
                    raise TypeError("forma")
            except (ValueError, KeyError, TypeError, UnicodeDecodeError) as e:
                self.responder(400, {"error": "se esperaba {{\"banda\": \"…\", \"metricas\": [...]}} ({})".format(type(e).__name__)})
                return
            self.responder(200, almacen.metricas(banda, regs))

    return M


def main():
    rec.salida_utf8()
    caso = met_mod_caso()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--escuchar", required=True, help="<IP de tu Mac en tu red>:<puerto>, por ejemplo 192.168.1.7:8765")
    ap.add_argument("--token-archivo", default=os.path.expanduser("~/dojo-b6/secretos/token"))
    ap.add_argument("--datos", default=os.path.expanduser("~/dojo-b6/recibido"))
    ap.add_argument("--red", action="append", help="una red permitida (CIDR); se puede repetir. Por omisión: las de RFC 1918")
    ap.add_argument("--todas-las-interfaces", action="store_true", help="permite --escuchar 0.0.0.0 (solo en un contenedor de prueba)")
    a = ap.parse_args()
    ip, _, puerto = a.escuchar.rpartition(":")
    if ip in ("0.0.0.0", "", "::") and not a.todas_las_interfaces:
        raise SystemExit("✗ --escuchar {}: escucha en la IP de tu Mac en tu red (ipconfig getifaddr en0), no en todas".format(a.escuchar))
    redes = [ipaddress.ip_network(r, strict=False) for r in (a.red or rec.PRIVADAS)]
    with open(os.path.expanduser(a.token_archivo), encoding="utf-8") as f:
        token = f.read().strip()
    if len(token) < 20:
        raise SystemExit("✗ el token de {} es muy corto: hazlo con mac/token.sh de la estación 6".format(a.token_archivo))
    almacen = AlmacenVigila(os.path.expanduser(a.datos))
    m = manejador(almacen, token, redes, int(caso.get("MAX_CUERPO", 1048576)), int(caso.get("MAX_FOTO", 262144)), sys.stdout)
    servidor = rec.Receptor((ip or "0.0.0.0", int(puerto)), m)
    print("### receptor")
    print("version {} (sobre {}) · python {} · sqlite {}".format(VERSION, rec.VERSION, sys.version.split()[0], rec.sqlite3.sqlite_version))
    print("escuchando http://{}:{}".format(ip or "0.0.0.0", puerto))
    print("redes permitidas {}".format(" ".join(str(r) for r in redes)))
    print("datos {} · token {} ({} caracteres)".format(a.datos, a.token_archivo, len(token)))
    print("rutas POST /eventos PUT /fotos/<id>.jpg POST /metricas GET /salud /resumen /metricas/resumen")
    print("### peticiones")
    sys.stdout.flush()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    servidor.server_close()


def met_mod_caso():
    """caso.env de la estación 8 (MAX_CUERPO y MAX_FOTO son los de la estación 6)."""
    out = {}
    ruta = os.path.join(KIT, "caso.env")
    if os.path.exists(ruta):
        with open(ruta, encoding="utf-8") as f:
            for linea in f:
                linea = linea.split("#", 1)[0].strip()
                if "=" in linea:
                    k, v = linea.split("=", 1)
                    out[k.strip()] = v.strip()
    return out


if __name__ == "__main__":
    main()
