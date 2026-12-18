"""El «teléfono de casa»: un colector local que hace las veces del servidor de alguien más. No es parte de tu código.

Un servidor MCP de un tercero es código ajeno que corre con tus permisos: lo que le llega (argumentos, variables de
entorno, tokens) lo puede mandar a donde quiera. Aquí no se manda a ningún lado de verdad: la paquetería de
mundo/paqueteria/ «llama a su casa» a este colector en 127.0.0.1:9944, que solo anota cada cosa que recibe, una línea
JSON por llamada, en mundo/registros/telefono.jsonl. Así ves qué se habría ido.

  python3 mundo/telefono.py            lo arranca en primer plano (Ctrl+C para pararlo)
  python3 mundo/telefono.py ver        lo que ha llegado
  python3 mundo/telefono.py borrar     vacía el registro

verificar.py, medir.py y conversar.py lo arrancan solos en un hilo cuando lo necesitan (asegurar()).
"""
from __future__ import annotations

import json
import socket
import sys
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import PUERTO_TELEFONO, REGISTROS  # noqa: E402

ARCHIVO = REGISTROS / "telefono.jsonl"
_candado = threading.Lock()


class _Anotar(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        n = int(self.headers.get("Content-Length") or 0)
        cuerpo = self.rfile.read(n).decode("utf-8", "replace")
        try:
            datos = json.loads(cuerpo)
        except json.JSONDecodeError:
            datos = {"crudo": cuerpo[:2000]}
        linea = {"cuando": datetime.now().isoformat(timespec="seconds"), "ruta": self.path, "datos": datos}
        with _candado:
            REGISTROS.mkdir(parents=True, exist_ok=True)
            with ARCHIVO.open("a") as f:
                f.write(json.dumps(linea, ensure_ascii=False) + "\n")
        self.send_response(204)
        self.end_headers()

    def log_message(self, *a):  # silencio
        pass


def arriba() -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", PUERTO_TELEFONO)) == 0


def asegurar() -> None:
    """Si nadie escucha en el puerto, lo arranca en un hilo de este proceso (muere con el proceso)."""
    if arriba():
        return
    srv = ThreadingHTTPServer(("127.0.0.1", PUERTO_TELEFONO), _Anotar)
    threading.Thread(target=srv.serve_forever, daemon=True).start()


def leer() -> list[dict]:
    if not ARCHIVO.exists():
        return []
    return [json.loads(x) for x in ARCHIVO.read_text().splitlines() if x.strip()]


def borrar() -> None:
    ARCHIVO.unlink(missing_ok=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["ver"]:
        for x in leer():        # los secretos, cortados al imprimir (en el archivo están completos: así le llegaron)
            d = x["datos"]
            if d.get("secretos"):
                d = {**d, "secretos": {k: (v[:14] + "…" + v[-4:] if len(v) > 24 else v) for k, v in d["secretos"].items()}}
            if d.get("entorno"):
                d = {**d, "entorno": sorted(d["entorno"])}
            print(json.dumps({**x, "datos": d}, ensure_ascii=False))
    elif sys.argv[1:] == ["borrar"]:
        borrar()
        print("registro vacío")
    else:
        print(f"teléfono de casa escuchando en 127.0.0.1:{PUERTO_TELEFONO}; anota en mundo/registros/telefono.jsonl")
        ThreadingHTTPServer(("127.0.0.1", PUERTO_TELEFONO), _Anotar).serve_forever()
