"""El servidor del visor: solo la biblioteca estándar de Python, sin instalar nada.

    python3 visor/servidor.py              # y abre http://localhost:8137
    python3 visor/servidor.py --puerto 9000 --abrir

Recibe lo que publica tu programa (POST /publica) y se lo pasa a la página (GET /eventos, un flujo de eventos). Solo
escucha en tu propia compu. Guarda la última pieza, para que la veas aunque abras la página después.
"""
import argparse
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

PAGINA = Path(__file__).resolve().parent / "pagina"
LOCALES = {"localhost", "127.0.0.1"}
MEMORIA = 40_000_000                                   # bytes de eventos que se guardan, como mucho


class Bitacora:
    """Los eventos en orden, cada uno con su número. Cada página abierta va leyendo a su paso."""

    def __init__(self):
        self.aviso, self.lista, self.n, self.bytes, self.paginas = threading.Condition(), [], 0, 0, 0

    def pon(self, cuerpo, tipo="sigue"):
        with self.aviso:
            self.n += 1
            self.lista.append((self.n, tipo, b"id: %d\ndata: %s\n\n" % (self.n, cuerpo)))
            self.bytes += len(cuerpo)
            if tipo in ("programa", "pieza") or self.bytes > MEMORIA:
                self._olvida()
            self.aviso.notify_all()

    def _olvida(self):
        """Se queda con el nombre del programa y las dos últimas piezas."""
        piezas = [i for i, x in enumerate(self.lista) if x[1] == "pieza"]
        programas = [i for i, x in enumerate(self.lista) if x[1] == "programa"]
        desde = max(piezas[-2] if len(piezas) > 1 else 0, programas[-1] if programas else 0)
        if self.bytes > MEMORIA:
            desde = max(desde, len(self.lista) // 2)
        cabeza = [self.lista[programas[-1]]] if programas and programas[-1] < desde else []
        self.lista = cabeza + self.lista[desde:]
        self.bytes = sum(len(x[2]) for x in self.lista)

    def desde(self, visto, espera):
        with self.aviso:
            if not self.lista or self.lista[-1][0] <= visto:
                self.aviso.wait(espera)
            return [x for x in self.lista if x[0] > visto]

    def inicio(self):
        """Una página recién abierta empieza en la última pieza."""
        with self.aviso:
            piezas = [x[0] for x in self.lista if x[1] == "pieza"]
            return piezas[-1] - 1 if piezas else 0, [x for x in self.lista if x[1] == "programa"][-1:]


BITACORA = Bitacora()


class Manejador(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    publico = despedido = False
    extensions_map = {".js": "text/javascript", ".css": "text/css", ".html": "text/html; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml", "": "application/octet-stream"}

    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(PAGINA), **k)

    def log_message(self, *a):
        pass

    def _de_casa(self):
        """Otra página abierta en tu navegador no puede leer ni escribir aquí."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        origen = self.headers.get("Origin")
        if host in LOCALES and (origen is None or urlsplit(origen).hostname in LOCALES):
            return True
        self.send_error(403)
        self.close_connection = True
        return False

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_GET(self):
        if not self._de_casa():
            return
        if urlsplit(self.path).path == "/eventos":
            return self._eventos()
        super().do_GET()

    def do_POST(self):
        largo = int(self.headers.get("Content-Length") or 0)
        tipo = self.headers.get("X-Visor")              # una página ajena no puede mandar este encabezado sin permiso
        if self.path != "/publica" or not tipo or largo > 50_000_000 or not self._de_casa():
            if not self.close_connection:
                self.send_error(400)
                self.close_connection = True
            return
        cuerpo = self.rfile.read(largo)
        self.publico = True
        self.despedido = b'{"k":"fin"}' in cuerpo[-40:]
        BITACORA.pon(cuerpo, tipo)
        self.send_response(204)
        self.end_headers()

    def finish(self):
        if self.publico and not self.despedido:         # se cortó sin despedirse: el programa tronó o lo cerraste a la fuerza
            BITACORA.pon(b'[{"k":"se_corto"}]')
        try:
            super().finish()
        except OSError:
            pass

    def _eventos(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            visto = int(self.headers.get("Last-Event-ID") or -1)
            if visto < 0 or visto > BITACORA.n:         # página nueva, o el servidor se reinició
                visto, programa = BITACORA.inicio()
                for x in programa:
                    self.wfile.write(x[2])
            BITACORA.paginas += 1
            while True:
                nuevos = BITACORA.desde(visto, 5.0)
                for n, _, linea in nuevos:
                    self.wfile.write(linea)
                    visto = n
                if not nuevos:
                    self.wfile.write(b": sigo aqui\n\n")
                self.wfile.flush()
        except OSError:                                 # cerraron la página
            pass
        finally:
            BITACORA.paginas -= 1


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):    # una página que se cierra a media descarga no es un error
        pass


def main():
    a = argparse.ArgumentParser(description="El visor: tu programa mueve la escena 3D.")
    a.add_argument("--puerto", type=int, default=8137)
    a.add_argument("--abrir", action="store_true", help="abre la página en tu navegador")
    a = a.parse_args()
    try:
        srv = Servidor(("127.0.0.1", a.puerto), Manejador)
    except OSError:
        raise SystemExit(f"El puerto {a.puerto} ya está ocupado. ¿Ya tienes otro visor abierto? Si no, usa --puerto con otro número.")
    print(f"Visor listo: http://localhost:{a.puerto}\nDéjalo abierto y corre tu programa en otra terminal. Para cerrarlo: Ctrl + C.", flush=True)
    if a.abrir:
        import webbrowser
        threading.Timer(0.3, webbrowser.open, [f"http://localhost:{a.puerto}"]).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nVisor cerrado.")


if __name__ == "__main__":
    main()
