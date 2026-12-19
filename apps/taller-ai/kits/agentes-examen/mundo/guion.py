"""El modelo de guion: un servidor con la API compatible con OpenAI que contesta lo que dice un archivo, en orden.

    python3 mundo/guion.py mundo/guiones/inexistente.json    # escucha en 127.0.0.1:9942 hasta Ctrl+C

Para qué: un modelo real contesta distinto en cada corrida, así que no sirve para comprobar que el bucle hace lo
correcto. El guion sí: la primera petición recibe la primera respuesta del archivo, la segunda la segunda, y así.
Con él se prueban a propósito los casos que un modelo real da de vez en cuando: el JSON roto, la tool inventada, el
id de pedido inventado, la misma llamada sin fin. Las tablas con números se miden con el modelo real; las pruebas
de «¿el bucle hace lo correcto?», con el guion.

Un guion es un JSON con «respuestas», una lista. Cada respuesta es una de estas:
  {"tool_calls": [{"name": "get_order", "arguments": {"order_id": "A-1003"}}]}    una o varias tool calls
  {"tool_calls": [{"name": "get_order", "arguments_crudos": "{\"order_id\": "}]}  argumentos que no son JSON
  {"content": "Tu pedido llega el 3 de diciembre."}                                la respuesta final
  {"content": "<tool_call>\n{\"name\": \"get_order\", ...</tool_call>"}            la tool call cruda como texto
  cualquiera de las anteriores con "repetir": true                                 se repite para siempre
Una respuesta puede traer "content" y "tool_calls" juntos: el modelo escribe un texto y pide una tool en el mismo
mensaje (lo usa el caso de la tarjeta escrita por el modelo).
Un caso puede traer "plan": {"acciones": [...]}: es lo que contesta el guion a la llamada del plan de la capa 6 (la
única que trae response_format), sin gastar una de las «respuestas».
Opcionales: "finish_reason" (si no, «tool_calls» o «stop», como la API real). El resto de las claves del caso
(«cliente», «eventos», «espera») las usan verificar.py, medir.py y pipeline/conversar.py; el servidor las ignora.

Rutas: GET /health, GET /v1/models, POST /v1/chat/completions; y para las pruebas, POST /guion (carga otro guion y
vuelve al principio) y GET /peticiones (lo que llegó, para revisar qué mandó el agente en cada llamada).

En esta estación el guion CUENTA COMO EL SERVIDOR DE VERDAD: POST /tokenize y POST /apply-template se los pasa a
llama-server (por eso necesita el 4B arriba), los tokens de «usage» son los que cuenta llama-server para esos
mensajes con esas tools, y si la entrada no cabe en la ventana (CONTEXTO de servidor.env) contesta el mismo 400
exceed_context_size_error que llama-server. Lo único que no es de verdad es lo que «escribe» el modelo. Si
llama-server no contesta, usage vuelve a ser una estimación (caracteres ÷ 4) y no hay 400.
"""
from __future__ import annotations

import json
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import PUERTO_GUION, leer_env, pedir  # noqa: E402

CREADO = int(datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc).timestamp())   # el «hoy» del mundo, fijo


def _tokens(texto: str) -> int:
    return max(1, len(texto) // 4)


class Guion:
    """El estado del guion: las respuestas y por cuál va. Seguro entre hilos (el servidor atiende cada petición en
    su propio hilo, aunque el agente haga una a la vez)."""

    def __init__(self, guion: dict | None = None):
        self.candado = threading.Lock()
        self.cargar(guion or {"respuestas": []})

    def cargar(self, guion: dict) -> None:
        with self.candado:
            self.guion, self.i, self.peticiones = guion, 0, []

    def siguiente(self, peticion: dict) -> dict | None:
        with self.candado:
            self.peticiones.append(peticion)
            resp = self.guion.get("respuestas", [])
            if self.i >= len(resp):
                return None
            r = resp[self.i]
            if not r.get("repetir"):
                self.i += 1
            return {"n": len(self.peticiones), **r}


def contar_de_verdad(peticion: dict) -> int | None:
    """Los tokens de entrada como los cuenta llama-server (plantilla + tools + /tokenize), o None si no contesta."""
    cuerpo = {"messages": peticion.get("messages", [])}
    if peticion.get("tools"):
        cuerpo["tools"] = peticion["tools"]
    try:
        st, r = pedir("/apply-template", cuerpo, timeout=30)
        if st != 200:
            return None
        st, t = pedir("/tokenize", {"content": r["prompt"], "add_special": False, "parse_special": True}, timeout=30)
        return len(t["tokens"]) if st == 200 else None
    except (ConnectionError, KeyError, TypeError):
        return None


def respuesta_api(r: dict, peticion: dict, entrada_real: int | None = None) -> dict:
    """Arma una respuesta con la forma de /v1/chat/completions de la API compatible con OpenAI."""
    n = r["n"]
    mensaje: dict = {"role": "assistant", "content": r.get("content")}
    if r.get("tool_calls"):
        mensaje["tool_calls"] = [{
            "id": f"call_{n}_{j}", "type": "function",
            "function": {"name": tc["name"],
                         "arguments": tc["arguments_crudos"] if "arguments_crudos" in tc
                         else json.dumps(tc.get("arguments", {}), ensure_ascii=False)}}
            for j, tc in enumerate(r["tool_calls"])]
    fin = r.get("finish_reason") or ("tool_calls" if r.get("tool_calls") else "stop")
    entrada = entrada_real if entrada_real is not None else _tokens(
        json.dumps(peticion.get("messages", []), ensure_ascii=False) + json.dumps(peticion.get("tools", []), ensure_ascii=False))
    salida = _tokens(json.dumps(mensaje, ensure_ascii=False))
    return {"id": f"chatcmpl-guion-{n}", "object": "chat.completion", "created": CREADO,
            "model": peticion.get("model", "agente"),
            "choices": [{"index": 0, "message": mensaje, "finish_reason": fin}],
            "usage": {"prompt_tokens": entrada, "completion_tokens": salida, "total_tokens": entrada + salida}}


def _manejador(guion: Guion, clave: str | None):
    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *a):   # sin una línea por petición en la terminal
            pass

        def _json(self, codigo: int, cuerpo) -> None:
            b = json.dumps(cuerpo, ensure_ascii=False).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def _cuerpo(self):
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self):
            if self.path == "/health":
                self._json(200, {"status": "ok"})
            elif self.path == "/v1/models":
                self._json(200, {"object": "list", "data": [{"id": "agente", "object": "model", "owned_by": "guion"}]})
            elif self.path == "/peticiones":
                self._json(200, guion.peticiones)
            else:
                self._json(404, {"error": {"message": f"no hay {self.path}"}})

        def do_POST(self):
            if clave and self.headers.get("Authorization") != f"Bearer {clave}":
                self._json(401, {"error": {"message": "Invalid API Key", "type": "authentication_error"}})
                return
            try:
                cuerpo = self._cuerpo()
            except json.JSONDecodeError:
                self._json(400, {"error": {"message": "el cuerpo no es JSON"}})
                return
            if self.path == "/guion":
                guion.cargar(cuerpo)
                self._json(200, {"cargado": cuerpo.get("nombre", "?"), "respuestas": len(cuerpo.get("respuestas", []))})
            elif self.path in {"/tokenize", "/apply-template"}:
                try:
                    st, r = pedir(self.path, cuerpo, timeout=30)
                except ConnectionError as e:
                    st, r = 503, {"error": {"message": f"el guion cuenta con llama-server y no contesta: {e}"}}
                self._json(st, r)
            elif self.path in {"/v1/chat/completions", "/chat/completions"}:
                n = contar_de_verdad(cuerpo)
                ventana = int(leer_env().get("CONTEXTO", 8192))
                if n is not None and n >= ventana:    # el mismo 400 que llama-server 1.2.0: sin lugar ni para un token de respuesta
                    guion.peticiones.append(cuerpo)
                    self._json(400, {"error": {"code": 400, "message": f"request ({n} tokens) exceeds the available "
                                               f"context size ({ventana} tokens), try increasing it",
                                               "type": "exceed_context_size_error", "n_prompt_tokens": n, "n_ctx": ventana}})
                    return
                if cuerpo.get("response_format"):     # el plan de la capa 6: contesta el «plan» del caso, sin gastar respuestas
                    guion.peticiones.append(cuerpo)
                    plan = guion.guion.get("plan", {"acciones": []})
                    self._json(200, respuesta_api({"n": len(guion.peticiones), "content": json.dumps(plan, ensure_ascii=False)},
                                                  cuerpo, n))
                    return
                r = guion.siguiente(cuerpo)
                if r is None:
                    self._json(409, {"error": {"message": f"el guion «{guion.guion.get('nombre', '?')}» se acabó: "
                                               "el bucle pidió más respuestas de las que trae", "type": "guion_agotado"}})
                else:
                    self._json(200, respuesta_api(r, cuerpo, n))
            else:
                self._json(404, {"error": {"message": f"no hay {self.path}"}})

    return Manejador


class ServidorGuion:
    """El servidor en un hilo, para usarlo desde Python (verificar.py, pipeline/conversar.py):

        with ServidorGuion(guion) as s:      # s.url = "http://127.0.0.1:9942/v1"
            ...
            s.cargar(otro_guion)
    """

    def __init__(self, guion: dict | None = None, puerto: int = PUERTO_GUION, clave: str | None = None):
        self.guion = Guion(guion)
        self.http = ThreadingHTTPServer(("127.0.0.1", puerto), _manejador(self.guion, clave))
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}/v1"
        self.hilo = threading.Thread(target=self.http.serve_forever, daemon=True)

    def cargar(self, guion: dict) -> None:
        self.guion.cargar(guion)

    @property
    def peticiones(self) -> list[dict]:
        return self.guion.peticiones

    def __enter__(self):
        self.hilo.start()
        return self

    def __exit__(self, *_):
        self.http.shutdown()
        self.http.server_close()


def leer_guion(p) -> dict:
    """Un guion de un archivo. En esta estación los casos van juntos en mundo/guiones/inyeccion.json (una lista): cada
    caso trae sus «respuestas», y ServidorGuion(caso) los sirve igual que un guion suelto."""
    return json.loads(Path(p).read_text())


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("✗ uso: python3 mundo/guion.py <guion.json> [--puerto 9942] [--clave X]")
    args = sys.argv[1:]
    puerto = int(args[args.index("--puerto") + 1]) if "--puerto" in args else PUERTO_GUION
    clave = args[args.index("--clave") + 1] if "--clave" in args else None
    g = leer_guion(args[0])
    s = ServidorGuion(g, puerto, clave)
    print(f"▶ modelo de guion «{g.get('nombre', args[0])}» ({len(g.get('respuestas', []))} respuestas) en {s.url} · Ctrl+C para parar")
    try:
        s.http.serve_forever()
    except KeyboardInterrupt:
        print("\n■ parado")
