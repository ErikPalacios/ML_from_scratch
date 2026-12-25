# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14"]
# ///
"""Graba demos/*.jsonl.gz: lo que errores.py le manda al visor, para repetirlo sin numpy, sin internet y sin la solución.

    uv run herramientas/graba_demos.py

Cada renglón es [segundos desde que empezó, eventos]. Para que pesen poco, el fondo de las fotos queda en 0 y el brillo va de
16 en 16; va una foto de cada cinco. Las alturas se redondean a 16 µm: para verlas alcanza, para medir no.
"""
import base64
import gzip
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DEMOS = Path(__file__).resolve().parent.parent / "demos"
GRABA = {"demo": ["buena", "bien"], "calibracion": ["calibracion"], "escala": ["escala"], "pixel": ["pixel"], "escalera": ["escalera"], "disparo": ["disparo"], "silencio": ["silencio"]}
LLEGA = []
NADA = -32768


class Oreja(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        LLEGA.append((time.monotonic(), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *a):
        pass


def aligera(lote, cuenta):
    sale = []
    for x in lote:
        if x["k"] == "toma" and "img" in x:
            cuenta[0] += 1
            if cuenta[0] % 5:
                continue
            for donde in (x, x["lupa"]):
                img = np.frombuffer(base64.b64decode(donde["img"]), np.uint8)
                donde["img"] = base64.b64encode(np.where(img < 14, 0, (img // 16) * 16 + 8).astype(np.uint8).tobytes()).decode()
        for k, cada in (("d", 8), ("perfil", 8), ("real", 16)):
            if k in x:
                e = np.frombuffer(base64.b64decode(x[k]), "<i2")
                x[k] = base64.b64encode(np.where(e == NADA, e, np.rint(e / cada) * cada).astype("<i2").tobytes()).decode()
        sale.append(x)
    return sale


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Oreja)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    os.environ["VISOR"] = f"http://127.0.0.1:{srv.server_port}"
    import numpy as np

    import errores as E
    for nombre, casos in GRABA.items():
        LLEGA.clear()
        v = E.Visor(paso=0.1, nombre="grabación")
        assert v.abierto
        for c in casos:
            cam = E.mirar(E.CamaraSim(E.leer_config(), semilla=3), v)
            E.una(E.sin_moteado(cam) if c == "escalera" else cam, v, c)
        v.cerrar()
        t0, cuenta = LLEGA[0][0], [0]
        renglones = [json.dumps([round(t - t0, 3), lote], ensure_ascii=False, separators=(",", ":")) for t, lote in ((t, aligera(lote, cuenta)) for t, lote in LLEGA) if lote]
        ruta = DEMOS / f"{nombre}.jsonl.gz"
        ruta.write_bytes(gzip.compress("\n".join(renglones).encode(), 9, mtime=0))
        print(f"{ruta.name:<24}{ruta.stat().st_size / 1024:>7.0f} KB{LLEGA[-1][0] - t0:>7.1f} s")
    srv.shutdown()
