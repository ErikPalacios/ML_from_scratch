"""El buzón: a donde llegan las alertas de Prometheus. Toma el lugar de Alertmanager y del teléfono de quien está de turno.

    python mundo/buzon.py               # lo corre mundo/procesos.py, en 127.0.0.1:9936
    python mundo/buzon.py leer [N]      # los últimos N avisos (15 por omisión)

Prometheus no manda correos: cuando una alerta se prende, hace POST /api/v2/alerts a un Alertmanager con una lista de
alertas (labels, annotations, startsAt, endsAt), y la repite cada tanto mientras siga prendida. Alertmanager las agrupa,
las calla y decide a quién avisar. Eso ya lo configuraste en las estaciones de monitoreo del tronco (C01) y de
observabilidad de IA Privada; aquí basta con anotar cuándo se prende y cuándo se apaga cada una.
Todo queda en .taller/buzon.jsonl: {"hora", "estado": "prendida" | "apagada", "alerta", "nivel", "etiquetas", "resumen"}.
    GET /estado → {"prendidas": [...], "avisos": [...]}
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
from mundo.comun import PUERTO_BUZON, TALLER, ahora_utc, leer_jsonl  # noqa: E402

ARCHIVO = TALLER / "buzon.jsonl"
prendidas: dict[str, dict] = {}
candado = threading.Lock()


def _fecha(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def anotar(estado: str, a: dict) -> None:
    with open(ARCHIVO, "a") as f:
        f.write(json.dumps({"hora": ahora_utc(), "estado": estado} | {k: a[k] for k in ("alerta", "nivel", "etiquetas", "resumen")}, ensure_ascii=False) + "\n")


def recibir(alertas: list[dict]) -> None:
    ahora = datetime.now(timezone.utc)
    with candado:
        for x in alertas:
            et = dict(x.get("labels", {}))
            llave = json.dumps(et, sort_keys=True)
            fin = _fecha(x["endsAt"]) if x.get("endsAt") else None
            a = {"alerta": et.pop("alertname", "?"), "nivel": et.pop("nivel", "?"), "etiquetas": et,
                 "resumen": x.get("annotations", {}).get("resumen", ""), "fin": fin}
            if fin and fin <= ahora:                       # Prometheus avisa que se apagó
                if prendidas.pop(llave, None):
                    anotar("apagada", a)
                continue
            if llave not in prendidas:
                anotar("prendida", a)
            prendidas[llave] = a


def barrer() -> None:
    """Si Prometheus deja de repetir una alerta (se cayó), se da por apagada cuando pasa su endsAt, como en Alertmanager."""
    while True:
        time.sleep(5)
        with candado:
            for k in [k for k, a in prendidas.items() if a["fin"] and a["fin"] <= datetime.now(timezone.utc)]:
                anotar("apagada", prendidas.pop(k))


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
        cuerpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path != "/api/v2/alerts":
            return self.responder(404, {"error": "aquí solo se recibe POST /api/v2/alerts"})
        recibir(json.loads(cuerpo))
        self.responder(200, {})

    def do_GET(self) -> None:
        if self.path == "/health":
            return self.responder(200, {"ok": True})
        if self.path == "/estado":
            with candado:
                return self.responder(200, {"prendidas": [{k: a[k] for k in ("alerta", "nivel", "etiquetas", "resumen")} for a in prendidas.values()],
                                            "avisos": leer_jsonl(ARCHIVO)[-50:]})
        self.responder(404, {"error": "no existe"})


def leer(n: int) -> None:
    filas = leer_jsonl(ARCHIVO)[-n:]
    if not filas:
        print("(el buzón está vacío)")
    for e in filas:
        h = datetime.fromisoformat(e["hora"]).astimezone()
        et = ", ".join(f"{k}={v}" for k, v in e["etiquetas"].items())
        print(f"{h:%H:%M:%S}  {'🔔' if e['estado'] == 'prendida' else '  '} {e['estado']:<8} {e['nivel']:<7} {e['alerta']}" + (f"{{{et}}}" if et else "")
              + (f" · {e['resumen']}" if e["estado"] == "prendida" else ""))


if __name__ == "__main__":
    if sys.argv[1:2] == ["leer"]:
        leer(int(sys.argv[2]) if len(sys.argv) > 2 else 15)
        sys.exit(0)
    TALLER.mkdir(exist_ok=True)
    threading.Thread(target=barrer, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", PUERTO_BUZON), Buzon).serve_forever()
