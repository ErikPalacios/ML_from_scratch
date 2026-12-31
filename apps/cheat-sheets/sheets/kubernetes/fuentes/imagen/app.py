"""Los dos servicios de Alba, en miniatura: `clasificador` (el modelo) y `gateway` (la entrada). Solo librería estándar.

La respuesta del «modelo» es fija: lo que se prueba en la hoja es Kubernetes, no la predicción.
"""
import json
import os
import signal
import socket
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SERVICIO, MODELO = os.environ["SERVICIO"], os.environ["MODELO"]
PUERTO = 8000 if SERVICIO == "gateway" else 8080
CARGA_S = float(os.getenv("CARGA_S", "0"))              # cuánto tarda en cargar el modelo
INFERENCIA_MS = float(os.getenv("INFERENCIA_MS", "0"))  # cuánto tarda una predicción
listo, colgado, turno = threading.Event(), threading.Event(), threading.Lock()


def cargar():
    if SERVICIO == "clasificador":
        with open(f"/modelos/{MODELO}.pt", "rb") as pesos:
            pesos.read()
        time.sleep(CARGA_S)
        print(f"modelo {MODELO} cargado en {CARGA_S:.0f} s", flush=True)
    listo.set()


def quemar():
    """Un trabajo fijo de CPU: siempre las mismas vueltas."""
    inicio, x = time.perf_counter(), 0
    for i in range(3_000_000):
        x += i
    return {"vueltas": 3_000_000, "ms": round((time.perf_counter() - inicio) * 1000)}


class Servidor(ThreadingHTTPServer):
    address_family = socket.AF_INET6   # atiende IPv4 e IPv6: en un pod, localhost puede ser cualquiera de las dos


class Rutas(BaseHTTPRequestHandler):
    def do_GET(self):
        inicio = time.perf_counter()
        codigo, cuerpo = self.responder()
        datos = (json.dumps(cuerpo, ensure_ascii=False) + "\n").encode()
        self.send_response(codigo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)
        if self.path not in ("/healthz", "/readyz"):
            print(f"GET {self.path} {codigo} {(time.perf_counter() - inicio) * 1000:.0f} ms", flush=True)

    def responder(self):
        if self.path == "/colgar":
            colgado.set()
            return 200, {"colgado": True}
        if self.path == "/healthz":
            if colgado.is_set():
                time.sleep(60)
            return 200, {"vivo": True}
        if not listo.is_set():
            return 503, {"error": "cargando el modelo"}
        if self.path == "/readyz":
            return 200, {"listo": True}
        if self.path == "/quemar":
            return 200, quemar()
        if self.path.startswith("/clasificar/"):
            with urllib.request.urlopen("http://clasificador/predecir", timeout=5) as r:
                return 200, {"publicacion_id": self.path.rsplit("/", 1)[-1], **json.load(r)}
        if self.path == "/predecir":
            with turno:   # una predicción a la vez, como una GPU sin batching
                time.sleep(INFERENCIA_MS / 1000)
            return 200, {"modelo": MODELO, "top1": "Bicicletas", "prob": 0.94, "pod": socket.gethostname()}
        return 404, {"error": "no existe"}

    def log_message(self, *_):
        pass


def apagar(*_):
    print("SIGTERM: termino lo pendiente y salgo", flush=True)
    threading.Thread(target=servidor.shutdown).start()


if SERVICIO == "clasificador":
    open(f"/modelos/{MODELO}.pt", "rb").close()
servidor = Servidor(("::", PUERTO), Rutas)
signal.signal(signal.SIGTERM, apagar)
threading.Thread(target=cargar, daemon=True).start()
servidor.serve_forever()
