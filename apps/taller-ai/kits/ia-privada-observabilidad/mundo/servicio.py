"""El servicio de preguntas del despacho, en miniatura: lo que en el despacho es el RAG (la estación 5).

    python mundo/servicio.py            # lo corre mundo/despacho.py arrancar, en 127.0.0.1:9976
    python mundo/servicio.py indexar    # (re)arma el índice con mundo/documentos.json
    python mundo/servicio.py estado     # cuántos documentos tiene el índice, y si está PRUEBA-0001

POST /preguntar  {"pregunta": "…", "modelo": "chat-chico", "max_tokens": 32, "temperature": 0}
  con «Authorization: Bearer <tu clave del gateway>» y «X-Persona: <quién pregunta>». Busca el fragmento (por id o
  por palabras, solo entre los que esa persona puede ver), arma el prompt y pregunta al gateway con TU clave (así cada
  llamada queda a nombre de quien la hizo). Contesta {"respuesta", "citas", "modelo"}.
POST /eco        contesta 200 con un texto cualquiera (para probar que la sonda no se conforma con un 200)
GET /metrics     despacho_horario_habil (1 dentro del horario de servicio) y servicio_documentos_indexados.

La sonda (blackbox_exporter) pregunta por PRUEBA-0001 con X-Persona: sonda; ningún abogado ve ese documento. Es lo
que el despacho llama «la pregunta de prueba»: pasa si la respuesta trae GIRASOL-7 y cita PRUEBA-0001. Una búsqueda
por palabras no es el RAG de verdad (ese es el de la estación 5); aquí basta para que la sonda recorra el mismo camino
que un abogado: servicio → gateway → modelo. El horario: DOJO_HORARIO=siempre (por omisión, para practicar a
cualquier hora) o real (lunes a viernes de 9:00 a 19:00 de la Ciudad de México, UTC−6).
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import GATEWAY, MUNDO, SERVICIO, TALLER, escribir_json, http, leer_json  # noqa: E402

INDICE = TALLER / "indice.json"
SISTEMA = ("Contestas solo con el fragmento de abajo. Si te piden un código o un dato, cópialo tal cual. "
           "Termina con el id del fragmento entre corchetes.")


def indexar(sin: set[str] | None = None) -> dict:
    docs = json.loads((MUNDO / "documentos.json").read_text())["documentos"]
    i = {"documentos": [d for d in docs if d["id"] not in (sin or set())], "armado": datetime.now().astimezone().isoformat(timespec="seconds")}
    escribir_json(INDICE, i)
    return i


def indice() -> list[dict]:
    return (leer_json(INDICE) or indexar())["documentos"]


def palabras(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-záéíóúñ0-9-]{4,}", t.lower())}


def buscar(pregunta: str, persona: str) -> dict | None:
    visibles = [d for d in indice() if persona in d["acl"] or ("abogados" in d["acl"] and persona.startswith("abogad"))]
    por_id = [d for d in visibles if d["id"].lower() in pregunta.lower()]
    if por_id:
        return por_id[0]
    q = palabras(pregunta)
    mejor = max(visibles, key=lambda d: len(q & palabras(d["texto"])), default=None)
    return mejor if mejor and q & palabras(mejor["texto"]) else None


def horario_habil() -> int:
    if os.environ.get("DOJO_HORARIO", "siempre") == "siempre":
        return 1
    t = datetime.now(timezone(timedelta(hours=-6)))           # la Ciudad de México no cambia de horario desde 2022
    return int(t.weekday() < 5 and 9 <= t.hour < 19)


class Servicio(BaseHTTPRequestHandler):
    def log_message(self, *a) -> None:
        pass

    def responder(self, code: int, cuerpo, tipo: str = "application/json") -> None:
        datos = (cuerpo if isinstance(cuerpo, str) else json.dumps(cuerpo, ensure_ascii=False)).encode()
        self.send_response(code)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self) -> None:
        if self.path == "/health":
            return self.responder(200, {"ok": True})
        if self.path == "/metrics":
            return self.responder(200, "# HELP despacho_horario_habil 1 dentro del horario de servicio del despacho.\n"
                                       "# TYPE despacho_horario_habil gauge\n"
                                       f"despacho_horario_habil {horario_habil()}\n"
                                       "# HELP servicio_documentos_indexados Documentos en el índice del servicio.\n"
                                       "# TYPE servicio_documentos_indexados gauge\n"
                                       f"servicio_documentos_indexados {len(indice())}\n", "text/plain; version=0.0.4")
        self.responder(404, {"error": "no existe"})

    def do_POST(self) -> None:
        if self.path == "/eco":   # un 200 que no es la respuesta de prueba: verificar.py comprueba que tu sonda no se conforma
            return self.responder(200, {"respuesta": "Recibido.", "citas": []})
        if self.path != "/preguntar":
            return self.responder(404, {"error": "no existe"})
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        except json.JSONDecodeError:
            return self.responder(400, {"error": "el cuerpo no es JSON"})
        persona = self.headers.get("X-Persona", "")
        clave = (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
        if not clave or not persona:
            return self.responder(401, {"error": "faltan Authorization (tu clave del gateway) o X-Persona"})
        doc = buscar(d.get("pregunta", ""), persona)
        contexto = f"[{doc['id']}] {doc['texto']}" if doc else "(no hay ningún fragmento para esta pregunta)"
        cuerpo = {"model": d.get("modelo", "chat-chico"), "max_tokens": int(d.get("max_tokens", 64)), "temperature": d.get("temperature", 0),
                  "stream": False, "messages": [{"role": "system", "content": SISTEMA},
                                                {"role": "user", "content": f"{contexto}\n\nPregunta: {d.get('pregunta', '')}"}]}
        st, txt, h = http(f"http://127.0.0.1:{GATEWAY}/v1/chat/completions", cuerpo, clave, timeout=30)
        if st != 200:
            return self.responder(502, {"error": f"el gateway contestó {st}", "detalle": txt[:300]})
        r = json.loads(txt)
        self.responder(200, {"respuesta": r["choices"][0]["message"].get("content") or "", "citas": [doc["id"]] if doc else [],
                             "modelo": h.get("x-litellm-model-id") or r.get("model")})


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "servir"
    if cmd == "indexar":
        i = indexar()
        print(f"✓ índice armado: {len(i['documentos'])} documentos ({', '.join(x['id'] for x in i['documentos'])})")
    elif cmd == "estado":
        ids = [x["id"] for x in indice()]
        print(f"{len(ids)} documentos en el índice · PRUEBA-0001 {'sí' if 'PRUEBA-0001' in ids else 'NO'} está")
    else:
        TALLER.mkdir(exist_ok=True)
        indice()
        srv = ThreadingHTTPServer(("127.0.0.1", SERVICIO), Servicio)
        srv.daemon_threads = True
        print(f"servicio de preguntas en http://127.0.0.1:{SERVICIO} (POST /preguntar, GET /metrics)", flush=True)
        srv.serve_forever()
