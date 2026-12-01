"""El buzón del despacho: donde llegan los avisos de Alertmanager (en el despacho, el correo de Microsoft 365).

    python mundo/buzon.py               # lo corre mundo/despacho.py arrancar, en segundo plano, en 127.0.0.1:9975
    python mundo/buzon.py leer [N]      # los últimos N avisos (10 por omisión), como los vería quien está de turno

Recibe los webhooks de Alertmanager en tres direcciones:
  POST /ahora    el correo urgente a quien está de turno
  POST /manana   el correo que se lee al llegar
  POST /latido   el «sigo vivo»: una alerta que siempre está prendida (SigoVivo) y llega cada tanto
y lleva la cuenta del latido como un dead man's switch (Healthchecks.io, Dead Man's Snitch): si pasan más de 3 min
sin latido, anota «SIN LATIDO»: Prometheus o Alertmanager están caídos, y ninguno de los dos puede avisar de sí mismo.
En el despacho el latido es un correo diario, y el dead man's switch es la persona que nota que no llegó.

    GET /estado    {"latido": {...}, "avisos": [...]}: lo que leen verificar.py y tu simulacro
Todo queda en .taller/buzon.jsonl, una línea por aviso, sin texto de preguntas (los avisos no lo traen).
"""
from __future__ import annotations

import json
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import BUZON, LATIDO_MAX_S, TALLER  # noqa: E402

ARCHIVO = TALLER / "buzon.jsonl"
CANALES = {"/ahora": "ahora", "/manana": "manana", "/latido": "latido"}
estado = {"ultimo_latido": None, "sin_latido_desde": None, "avisos": []}
candado = threading.Lock()


def ahora_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def anotar(e: dict) -> None:
    with candado:
        estado["avisos"].append(e)
        del estado["avisos"][:-200]
        with open(ARCHIVO, "a") as f:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")


def vigia() -> None:
    """El dead man's switch: cada 10 s revisa cuánto lleva sin latido."""
    while True:
        time.sleep(10)
        u = estado["ultimo_latido"]
        if u is None:
            continue
        hace = time.time() - u
        if hace > LATIDO_MAX_S and estado["sin_latido_desde"] is None:
            estado["sin_latido_desde"] = time.time()
            anotar({"hora": ahora_iso(), "canal": "buzon", "estado": "SIN LATIDO", "alertas": ["SinLatido"],
                    "nota": f"{hace:.0f} s sin el «sigo vivo»: ¿se cayó Prometheus o Alertmanager?"})


class Buzon(BaseHTTPRequestHandler):
    def log_message(self, *a) -> None:
        pass

    def responder(self, code: int, cuerpo) -> None:
        datos = json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_POST(self) -> None:
        canal = CANALES.get(self.path.rstrip("/") or "/")
        if not canal:
            return self.responder(404, {"error": f"no hay buzón en {self.path}"})
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except json.JSONDecodeError:
            return self.responder(400, {"error": "no es JSON"})
        alertas = d.get("alerts") or []
        if canal == "latido":
            estado["ultimo_latido"] = time.time()
            if estado["sin_latido_desde"] is not None:
                anotar({"hora": ahora_iso(), "canal": "buzon", "estado": "LATIDO DE VUELTA", "alertas": ["SigoVivo"]})
            estado["sin_latido_desde"] = None
        anotar({"hora": ahora_iso(), "canal": canal, "estado": d.get("status", "?"), "receptor": d.get("receiver"),
                "alertas": sorted({a.get("labels", {}).get("alertname", "?") for a in alertas}),
                "detalle": [{"alerta": a.get("labels", {}).get("alertname"), "estado": a.get("status"), "desde": a.get("startsAt"),
                             "etiquetas": {k: v for k, v in a.get("labels", {}).items() if k != "alertname"},
                             "resumen": a.get("annotations", {}).get("resumen")} for a in alertas]})
        self.responder(200, {"ok": True})

    def do_GET(self) -> None:
        if self.path == "/health":
            return self.responder(200, {"ok": True})
        if self.path == "/estado":
            u = estado["ultimo_latido"]
            hace = None if u is None else round(time.time() - u)
            return self.responder(200, {"latido": {"hace_s": hace, "vivo": hace is not None and hace <= LATIDO_MAX_S, "max_s": LATIDO_MAX_S},
                                        "avisos": estado["avisos"][-50:]})
        self.responder(404, {"error": "no existe"})


def leer(n: int) -> None:
    if not ARCHIVO.exists():
        print("(el buzón está vacío)")
        return
    for linea in ARCHIVO.read_text().splitlines()[-n:]:
        e = json.loads(linea)
        print(f"{e['hora'][11:19]}  {e['canal']:<7} {e['estado']:<17} {', '.join(e['alertas'])}"
              + (f" · {e['nota']}" if e.get("nota") else ""))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "leer":
        leer(int(sys.argv[2]) if len(sys.argv) > 2 else 10)
        sys.exit(0)
    TALLER.mkdir(exist_ok=True)
    threading.Thread(target=vigia, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", BUZON), Buzon)
    srv.daemon_threads = True
    print(f"buzón en http://127.0.0.1:{BUZON} (/ahora, /manana, /latido, /estado)", flush=True)
    srv.serve_forever()
