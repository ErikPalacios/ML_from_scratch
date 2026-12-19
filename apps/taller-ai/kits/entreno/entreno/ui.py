"""`entreno ui`: la misma CLI, en una página de tu navegador. Solo biblioteca estándar (http.server), solo en
127.0.0.1 y sin internet. La lógica es la de acciones.py: escribe en el mismo progreso.sqlite y taller/progreso.json.

La página y sus estilos viven en entreno/pagina/ (copias del diseño Dojo de TrueML, para que funcione sin conexión).
Cada vez que arranca, el servidor inventa un token y lo pone en la página: la API no contesta sin él, así que otra
página abierta en tu navegador no puede pedirle que corra cosas.
"""

from __future__ import annotations

import json
import secrets
import shutil
import subprocess
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import acciones, catalogo
from .catalogo import KIT

PAGINA = Path(__file__).resolve().parent / "pagina"
TIPOS_MIME = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
              ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}


class Estado:
    """Lo que la página va dejando a medias: vueltas de inspección abiertas y salidas de predicción ya corridas."""

    def __init__(self) -> None:
        self.token = secrets.token_urlsafe(24)
        self.inspecciones: dict[str, acciones.Inspeccion] = {}
        self.salidas: dict[tuple[str, int], str] = {}
        self.candado = threading.Lock()


def abrir_en_navegador(url: str) -> bool:
    """open en la Mac; wslview o explorer.exe en WSL2; xdg-open en Linux. False si no hubo cómo."""
    if sys.platform == "darwin" and shutil.which("open"):
        comando = ["open", url]
    elif acciones.en_wsl():
        comando = ["wslview", url] if shutil.which("wslview") else (["explorer.exe", url] if shutil.which("explorer.exe") else None)
    elif shutil.which("xdg-open"):
        comando = ["xdg-open", url]
    else:
        return webbrowser.open(url)
    if comando is None:
        return False
    try:
        subprocess.Popen(comando, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def abrir_en_vscode(ej) -> dict:
    """`code <kit> <ENUNCIADO.md>`: abre el kit en VS Code con el enunciado del ejercicio a la vista."""
    enunciado = ej.carpeta / "ENUNCIADO.md"
    if shutil.which("code") is None:
        return {"ok": False, "mensaje": "No encontré el comando `code`. En VS Code: Cmd/Ctrl+Shift+P → «Shell Command: "
                                         "Install 'code' command in PATH». Mientras, abre esta carpeta a mano.",
                "ruta": str(ej.solucion)}
    subprocess.Popen(["code", str(KIT), str(enunciado)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"ok": True, "mensaje": "Abriendo VS Code…", "ruta": str(ej.solucion)}


def crear_manejador(estado: Estado, puerto_real: list[int]):
    class Manejador(BaseHTTPRequestHandler):
        server_version = "entreno"

        def log_message(self, formato, *argumentos):  # silencio: la terminal es para el aviso de arranque
            pass

        # ---------------------------------------------------------------- respuestas
        def _enviar(self, codigo: int, cuerpo: bytes, tipo: str) -> None:
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(cuerpo)

        def _json(self, datos, codigo: int = 200) -> None:
            self._enviar(codigo, json.dumps(datos, ensure_ascii=False, default=str).encode("utf-8"), "application/json; charset=utf-8")

        def _error(self, mensaje: str, codigo: int = 400) -> None:
            self._json({"error": mensaje}, codigo)

        # ---------------------------------------------------------------- seguridad
        def _host_valido(self) -> bool:
            host = (self.headers.get("Host") or "").lower()
            return host in {f"127.0.0.1:{puerto_real[0]}", f"localhost:{puerto_real[0]}"}

        def _token_valido(self) -> bool:
            return secrets.compare_digest(self.headers.get("X-Entreno-Token", ""), estado.token)

        def _cuerpo(self) -> dict:
            largo = int(self.headers.get("Content-Length") or 0)
            if largo > 100_000:
                raise ValueError("Demasiado texto.")
            return json.loads(self.rfile.read(largo) or b"{}")

        # ---------------------------------------------------------------- GET
        def do_GET(self) -> None:  # noqa: N802 - nombre de http.server
            if not self._host_valido():
                return self._error("Host no permitido.", 403)
            ruta = urlparse(self.path)
            if ruta.path in ("/", "/index.html"):
                html = (PAGINA / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", estado.token)
                return self._enviar(200, html.encode("utf-8"), TIPOS_MIME[".html"])
            if ruta.path.startswith("/static/"):
                nombre = ruta.path.removeprefix("/static/")
                archivo = (PAGINA / nombre).resolve()
                if archivo.parent != PAGINA or not archivo.is_file() or archivo.suffix not in TIPOS_MIME:
                    return self._error("No existe.", 404)
                return self._enviar(200, archivo.read_bytes(), TIPOS_MIME[archivo.suffix])
            if not ruta.path.startswith("/api/"):
                return self._error("No existe.", 404)
            if not self._token_valido():
                return self._error("Falta el token de la página.", 403)
            consulta = parse_qs(ruta.query)
            try:
                if ruta.path == "/api/semana":
                    datos = acciones.estado_semana()
                    datos["kit"] = str(KIT)
                    datos["faltan"] = [{"programa": n, "como": c} for n, c in acciones.herramientas_faltantes()]
                    datos["disco_windows"] = acciones.kit_en_disco_de_windows()
                    return self._json(datos)
                if ruta.path == "/api/ejercicio":
                    return self._json(acciones.detalle(acciones.buscar_abierto(consulta.get("id", [""])[0])))
                if ruta.path == "/api/bitacora":
                    return self._json({"entradas": acciones.bitacora_reciente(5)})
            except ValueError as error:
                return self._error(str(error))
            return self._error("No existe.", 404)

        # ---------------------------------------------------------------- POST
        def do_POST(self) -> None:  # noqa: N802
            if not self._host_valido():
                return self._error("Host no permitido.", 403)
            if not self._token_valido():
                return self._error("Falta el token de la página.", 403)
            ruta = urlparse(self.path).path
            try:
                cuerpo = self._cuerpo()
                if ruta == "/api/revisar":
                    ej = acciones.buscar_abierto(cuerpo["id"])
                    semillas = cuerpo.get("semillas") or catalogo.semillas_nuevas(3)
                    return self._json(acciones.revisar(ej, [int(s) for s in semillas]))
                if ruta == "/api/inspeccionar/empezar":
                    ej = acciones.buscar_abierto(cuerpo["id"])
                    vuelta = acciones.Inspeccion(ej, int(cuerpo["semilla"]) if cuerpo.get("semilla") else None)
                    clave = secrets.token_hex(8)
                    with estado.candado:
                        estado.inspecciones[clave] = vuelta
                    return self._json({"clave": clave, **vuelta.publica()})
                if ruta == "/api/inspeccionar/responder":
                    with estado.candado:
                        vuelta = estado.inspecciones.get(cuerpo.get("clave", ""))
                    if vuelta is None:
                        return self._error("Esa vuelta ya no existe (¿reiniciaste entreno ui?). Empieza otra.")
                    return self._json(vuelta.responder(cuerpo["pregunta"], str(cuerpo.get("respuesta", ""))))
                if ruta == "/api/predecir/item":
                    ej = acciones.buscar_abierto(cuerpo["id"])
                    numero = int(cuerpo["numero"])
                    if not 1 <= numero <= len(ej.predicciones):
                        return self._error("Ese número de predicción no existe.")
                    salida = acciones.salida_prediccion(ej, numero)
                    with estado.candado:
                        estado.salidas[(ej.id, numero)] = salida
                    return self._json(acciones.item_prediccion(ej, numero, salida))
                if ruta == "/api/predecir/responder":
                    ej = acciones.buscar_abierto(cuerpo["id"])
                    numero = int(cuerpo["numero"])
                    with estado.candado:
                        salida = estado.salidas.pop((ej.id, numero), None)
                    if salida is None:
                        return self._error("Primero pide el comando (la salida se corre antes de que predigas).")
                    return self._json(acciones.comprobar_prediccion(ej, numero, str(cuerpo.get("prediccion", "")), salida))
                if ruta == "/api/bitacora":
                    return self._json(acciones.anotar_bitacora(str(cuerpo.get("texto", "")), cuerpo.get("id")))
                if ruta == "/api/abrir":
                    return self._json(abrir_en_vscode(acciones.buscar_abierto(cuerpo["id"])))
            except (ValueError, KeyError, json.JSONDecodeError) as error:
                return self._error(str(error) if not isinstance(error, KeyError) else f"Falta el campo {error}.")
            return self._error("No existe.", 404)

    return Manejador


def crear_servidor(puerto: int) -> tuple[ThreadingHTTPServer, Estado]:
    estado = Estado()
    puerto_real = [puerto]
    ultimo_error = None
    for intento in range(puerto, puerto + 20) if puerto else [0]:
        try:
            servidor = ThreadingHTTPServer(("127.0.0.1", intento), crear_manejador(estado, puerto_real))
            puerto_real[0] = servidor.server_address[1]
            return servidor, estado
        except OSError as error:
            ultimo_error = error
    raise SystemExit(f"No pude abrir un puerto entre {puerto} y {puerto + 19}: {ultimo_error}")


def servir(puerto: int = 8765, abrir: bool = True, avisar=print) -> None:
    servidor, _ = crear_servidor(puerto)
    url = f"http://127.0.0.1:{servidor.server_address[1]}/"
    avisar(f"Entreno en tu navegador: {url}")
    avisar("Solo en tu máquina (127.0.0.1). Ctrl+C para apagarla.")
    if abrir and not abrir_en_navegador(url):
        avisar("No pude abrir el navegador solo: copia la dirección de arriba.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        avisar("\nApagada.")
    finally:
        servidor.server_close()
