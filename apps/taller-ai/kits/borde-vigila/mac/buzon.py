#!/usr/bin/env python3
"""El buzón de tu Mac: donde Alertmanager deja los avisos de la banda (en una planta: el correo, el chat de turno). No se toca.

    python3 mac/buzon.py                    # lo arranca mac/vigilancia.sh arrancar, en 127.0.0.1:PUERTO_BUZON
    python3 mac/buzon.py leer [N]           # los últimos N avisos (10 por omisión)

Recibe los webhooks de Alertmanager por familia: POST /red, /modelo, /equipo, /vigilancia y /latido (Watchdog, cada minuto).
GET /estado → {"avisos": [...], "ultimo_latido": …}. Todo queda en ~/dojo-b8/buzon.jsonl (DOJO_BUZON lo cambia), una línea
por alerta de cada aviso: hora, canal, estado (firing/resolved), nombre, banda y el resumen.
"""
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn

ARCHIVO = os.path.expanduser(os.environ.get("DOJO_BUZON", "~/dojo-b8/buzon.jsonl"))
CANALES = ("red", "modelo", "equipo", "vigilancia", "latido")
estado = {"ultimo_latido": None, "avisos": []}
candado = threading.Lock()


def ahora_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


class Buzon(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responder(self, code, cuerpo):
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_POST(self):
        canal = self.path.strip("/")
        if canal not in CANALES:
            return self.responder(404, {"error": "no hay buzón en " + self.path[:40]})
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except ValueError:
            return self.responder(400, {"error": "no es JSON"})
        with candado:
            if canal == "latido":
                estado["ultimo_latido"] = time.time()
            for a in d.get("alerts", []):
                e = {"hora": ahora_iso(), "canal": canal, "estado": a.get("status"), "alerta": a.get("labels", {}).get("alertname"),
                     "banda": a.get("labels", {}).get("banda"), "resumen": a.get("annotations", {}).get("resumen")}
                estado["avisos"].append(e)
                del estado["avisos"][:-500]
                if canal != "latido":
                    d_ = os.path.dirname(ARCHIVO)
                    if d_ and not os.path.isdir(d_):
                        os.makedirs(d_)
                    with open(ARCHIVO, "a") as f:
                        f.write(json.dumps(e, ensure_ascii=False) + "\n")
        self.responder(200, {"ok": True})

    def do_GET(self):
        if self.path.rstrip("/") == "/estado":
            with candado:
                return self.responder(200, {"avisos": estado["avisos"][-100:], "ultimo_latido": estado["ultimo_latido"]})
        self.responder(404, {"error": "GET /estado"})


class Servidor(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "leer":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        try:
            lineas = open(ARCHIVO).read().splitlines()[-n:]
        except OSError:
            lineas = []
        for l in lineas:
            e = json.loads(l)
            print("{hora} {canal:<10} {estado:<8} {alerta} {banda} · {resumen}".format(**{k: (v or "") for k, v in e.items()}))
        return 0
    escuchar = os.environ.get("DOJO_BUZON_ESCUCHAR", "127.0.0.1:9986")
    ip, _, puerto = escuchar.rpartition(":")
    print("### buzon\nescuchando http://{} · avisos en {}".format(escuchar, ARCHIVO))
    sys.stdout.flush()
    Servidor((ip, int(puerto)), Buzon).serve_forever()


if __name__ == "__main__":
    sys.exit(main())
