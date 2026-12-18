"""Pasos 1 a 3: tus 8 tools detrás de un servidor MCP propio, escritas una vez y usadas por cualquier cliente.

Un servidor MCP es un programa que ofrece tools con un protocolo estándar (JSON-RPC sobre Streamable HTTP o stdio):
cualquier cliente que hable MCP (tu bucle, el panel de soporte, Claude Code) pide la lista (tools/list) y llama
(tools/call) igual. Aquí el servidor NO reescribe nada: envuelve pipeline/tools.py tal cual, con las mismas
descripciones, los mismos esquemas y el mismo orden, y decide quién es el cliente por el token, no por un argumento.

Contrato (lo usan pipeline/cliente_mcp.py, verificar.py, medir.py, romper.py y mundo/fondo.py; usa estos nombres):
- AUDIENCIA = "tienda-mcp" (tokens.TIENDA), HOST = "127.0.0.1", PUERTO = 9943, RUTA = "/mcp".
  META_CONVERSACION, META_ERROR, META_LLAVE: las llaves de `_meta` con que viajan el id de la conversación (del
  cliente al servidor: la llave de idempotencia sale de ahí), el código de error y la llave (del servidor al cliente).
- anotaciones(nombre) -> ToolAnnotations: read_only_hint=True solo si TU tabla (tools.CLASE) dice "leer".
  destructive_hint (como lo define la especificación: True si puede cambiar o borrar lo que ya existe, False si solo
  agrega): True en update_shipping_address (reemplaza la dirección), cancel_order e issue_refund; False en las demás.
  idempotent_hint (repetirla con los MISMOS argumentos no cambia nada más): True en las de leer, en
  update_shipping_address y en cancel_order; False en create_return_label, escalate_to_human e issue_refund (aquí la
  llave de idempotencia sale de la conversación, no de los argumentos: en otra conversación, otro reembolso).
  open_world_hint=False en todas.
  lista(alcance) -> list[types.Tool]: las tools de tools.TOOLS en ESE orden, con su name, description y
  parameters (como input_schema) idénticos. Con "actuar" en el alcance, las 8; sin "actuar", solo las de "leer".
  Mismo alcance, misma lista, byte por byte, en cada llamada.                                              (paso 1)
- Verificador().verify_token(token) -> AccessToken | None (async): abre el token con tokens.abrir (firma y fecha) y
  SOLO lo acepta si su "aud" es AUDIENCIA y su alcance trae "leer". AccessToken(token, client_id=sub,
  scopes=alcance, expires_at=exp, subject=sub, resource=AUDIENCIA).
  quien() -> (cliente, alcance): del token de la petición en curso (get_access_token), nunca de los argumentos.
  resultado(r) -> types.CallToolResult: lo de tools.ejecutar ({"ok", "error", "clase", "contenido", "llave"}) como
  resultado MCP: content = [el contenido como texto], is_error = not ok, _meta con META_ERROR y META_LLAVE.  (paso 2)
- crear(tienda, host=None, puerto=PUERTO) -> la app ASGI (Starlette): un Server de bajo nivel con on_list_tools
  (lista(alcance del token)) y on_call_tool (una tool que no está en la lista de ESE token: is_error con
  "no_permitida", sin tocar la tienda; si está, tools.ejecutar con Sesion(tienda, cliente del token, conversación de
  _meta), en un hilo aparte para no frenar al servidor), servida con streamable_http_app(host=host, auth=…,
  token_verifier=Verificador()). host None es HOST. Con host 127.0.0.1 (o localhost, o ::1) la biblioteca revisa
  además los encabezados Host y Origin (protección contra DNS rebinding); con 0.0.0.0, no. El token se revisa antes:
  sin token, 401; con token válido y un Host ajeno, 421.                                        (paso 3)
- Servidor(tienda, puerto=PUERTO, host=None, escucha="127.0.0.1"): viene dado. `with Servidor(tienda) as s:` sirve
  crear(tienda, host) en un hilo de este proceso (s.url), escuchando siempre en 127.0.0.1 (así el verificador prueba
  lo que haría tu HOST sin abrir tu Mac a la red). Así el agente y el servidor comparten la MISMA tienda en memoria
  (en producción, los dos verían la misma base de datos).
- `.venv/bin/python pipeline/servidor_mcp.py` lo sirve solo, en primer plano, con su propia tienda (mundo/fondo.py lo
  arranca en segundo plano).
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import anyio
import mcp_types as types
import uvicorn
from mcp.server import Server
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import tools  # noqa: E402
from mundo import tokens  # noqa: E402
from mundo.apoyo import Sesion  # noqa: E402
from mundo.comun import PUERTO_MCP  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402

AUDIENCIA = tokens.TIENDA
HOST = "127.0.0.1"
PUERTO = PUERTO_MCP
RUTA = "/mcp"
META_CONVERSACION = "dojo.trueml.app/conversacion"
META_ERROR = "dojo.trueml.app/error"
META_LLAVE = "dojo.trueml.app/llave"


# ------------------------------------------------------------------ paso 1: la lista, escrita una vez
def anotaciones(nombre: str) -> types.ToolAnnotations:
    leer = tools.CLASE[nombre] == "leer"                   # tu tabla de la estación 2
    return types.ToolAnnotations(
        read_only_hint=leer,
        destructive_hint=nombre in {"update_shipping_address", "cancel_order", "issue_refund"},   # cambian lo que hay
        idempotent_hint=leer or nombre in {"update_shipping_address", "cancel_order"},           # repetirla no hace más
        open_world_hint=False)


def lista(alcance: list[str]) -> list[types.Tool]:
    out = []
    for t in tools.TOOLS:                                  # el orden de tools.TOOLS, siempre el mismo
        f = t["function"]
        if "actuar" not in alcance and tools.CLASE[f["name"]] != "leer":
            continue
        out.append(types.Tool(name=f["name"], description=f["description"], input_schema=f["parameters"],
                              annotations=anotaciones(f["name"])))
    return out


# ------------------------------------------------------------------ paso 2: quién llama y qué contesta
class Verificador:
    async def verify_token(self, token: str) -> AccessToken | None:
        datos = tokens.abrir(token)                        # firma y fecha: las revisa el emisor
        if datos is None or datos.get("aud") != AUDIENCIA or "leer" not in datos.get("alcance", []):
            return None                                    # un token que no es para este servidor no entra
        return AccessToken(token=token, client_id=datos["sub"], scopes=list(datos["alcance"]),
                           expires_at=datos["exp"], subject=datos["sub"], resource=AUDIENCIA)


def quien() -> tuple[str, list[str]]:
    a = get_access_token()
    return a.subject, list(a.scopes)


def resultado(r: dict) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(type="text", text=r["contenido"])], is_error=not r["ok"],
                                _meta={META_ERROR: r["error"], META_LLAVE: r["llave"]})


# ------------------------------------------------------------------ paso 3: el servidor
def crear(tienda: Tienda, host: str | None = None, puerto: int = PUERTO):
    host = host or HOST
    async def listar(ctx, params) -> types.ListToolsResult:
        _, alcance = quien()
        return types.ListToolsResult(tools=lista(alcance))

    async def llamar(ctx, params) -> types.CallToolResult:
        cliente, alcance = quien()
        if params.name not in {t.name for t in lista(alcance)}:
            return resultado({"ok": False, "error": "no_permitida", "llave": None, "contenido":
                              tools._contenido({"error": "no_permitida", "mensaje": f"Este token no puede usar "
                                               f"«{params.name}». No se hizo nada."})})
        meta = dict(params.meta or {})
        sesion = Sesion(tienda, cliente, meta.get(META_CONVERSACION) or f"mcp-{cliente}")
        r = await anyio.to_thread.run_sync(tools.ejecutar, params.name, params.arguments or {}, sesion)
        return resultado(r)

    srv = Server("tienda-mcp", version="5.0", on_list_tools=listar, on_call_tool=llamar)
    # validate_token_resource=False: la biblioteca no compara el «resource» del token con su URL, porque la audiencia
    # ya la revisa tu Verificador (paso 2). Sin tu Verificador, nada la revisaría.
    auth = AuthSettings(issuer_url="http://127.0.0.1/emisor-del-dojo", resource_server_url=f"http://{HOST}:{puerto}{RUTA}",
                        required_scopes=["leer"], validate_token_resource=False)
    return srv.streamable_http_app(host=host, streamable_http_path=RUTA, auth=auth, token_verifier=Verificador())


# ------------------------------------------------------------------ viene dado: servirlo en un hilo
class Servidor:
    def __init__(self, tienda: Tienda, puerto: int = PUERTO, host: str | None = None, escucha: str = "127.0.0.1"):
        self.tienda, self.puerto, self.host, self.escucha = tienda, puerto, host or HOST, escucha
        self.url = f"http://127.0.0.1:{puerto}{RUTA}"

    def __enter__(self) -> "Servidor":
        cfg = uvicorn.Config(crear(self.tienda, self.host, self.puerto), host=self.escucha, port=self.puerto,
                             log_level="error", lifespan="on")
        self.u = uvicorn.Server(cfg)
        self.hilo = threading.Thread(target=self.u.run, daemon=True)
        self.hilo.start()
        t0 = time.monotonic()
        while not self.u.started:
            if not self.hilo.is_alive() or time.monotonic() - t0 > 10:
                raise RuntimeError(f"el servidor MCP no arrancó en el puerto {self.puerto} (¿ya está ocupado?)")
            time.sleep(0.02)
        return self

    def __exit__(self, *_) -> None:
        self.u.should_exit = True
        self.hilo.join(5)


if __name__ == "__main__":
    tienda = Tienda()
    print(f"servidor MCP en http://{HOST}:{PUERTO}{RUTA} (Ctrl+C para pararlo)", flush=True)
    uvicorn.run(crear(tienda, HOST, PUERTO), host=HOST, port=PUERTO, log_level="warning")
