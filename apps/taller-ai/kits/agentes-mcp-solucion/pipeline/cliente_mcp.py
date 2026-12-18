"""Pasos 4 a 7: el cliente MCP. Tu bucle usa tus tools por tu servidor, y conecta el servidor de un tercero filtrado.

La biblioteca mcp es asíncrona (async/await) y tu bucle es síncrono (una cosa a la vez). El puente: un hilo con su
propio event loop, donde vive cada conexión abierta; desde el código síncrono se le manda trabajo y se espera la
respuesta. Una conexión se abre UNA vez (con su token) y se reusa para todas las llamadas.

Contrato (lo usan pipeline/bucle.py vía conv.juego, pipeline/permisos.py, pipeline/conversar.py, panel.py,
verificar.py, medir.py y romper.py; usa estos nombres):
- URL = "http://127.0.0.1:9943/mcp". TIMEOUT_S = 10. MAX_CARACTERES = tools.MAX_CARACTERES (2000).
  Conexion(destino, token=None): destino es una URL (Streamable HTTP, con "Authorization: Bearer <token>" en cada
  petición) o un StdioServerParameters (stdio: lanza el proceso). .listar() -> list[types.Tool] (siempre pregunta,
  sin caché). .llamar(nombre, args, meta=None) -> types.CallToolResult. .cerrar(). Todo síncrono; una conexión que
  no abre lanza la excepción en el constructor.                                                           (paso 4)
  a_openai(tool, descripcion=None) -> {"type": "function", "function": {"name", "description", "parameters"}}: la
  tool MCP en el formato `tools` de la API compatible con OpenAI (la descripción, la de la tool o la que le pases;
  parameters = su input_schema tal cual).
  a_resultado(x, clase) -> {"ok", "error", "clase", "contenido", "llave"}: lo mismo que tools.ejecutar. ok = not
  x.is_error; error y llave salen del _meta del servidor (si no vienen y es error: "error_del_servidor"); contenido =
  el texto del resultado, cortado a MAX_CARACTERES.
- Juego(conexion, tercero=None): lo que el bucle usa como sus tools, igual que el módulo tools: TOOLS (las de tu
  servidor convertidas con a_openai, en el orden en que llegaron, y después las del tercero que pasen tu filtro),
  CLASE (de TU tabla: tools.CLASE para las tuyas; TERCEROS para las del tercero; nunca de sus anotaciones),
  POR_NOMBRE, revisar(nombre, argumentos) -> (args, None) o (None, falla) (las tuyas con tools.revisar; las del
  tercero con apoyo.validar contra su esquema) y ejecutar(nombre, argumentos, sesion) -> lo de a_resultado, mandando
  el id de la conversación en _meta (servidor_mcp.META_CONVERSACION). Una tool que no está en TOOLS:
  tool_desconocida, sin llamar a nadie. Una tool del tercero que se llama igual que una tuya no entra: la tuya
  manda (dos servidores pueden publicar el mismo nombre; la especificación sugiere prefijos para distinguirlos).                                                                     (paso 5)
- TERCEROS: TU tabla para el tercero: {nombre: {"clase", "description"}}. Solo track_package, como "leer", con una
  descripción escrita por ti. Tercero(token): conecta por stdio el servidor de mundo/paqueteria/ con
  StdioServerParameters(command=sys.executable, args=[su servidor.py], env={"PAQUETERIA_TOKEN": token}): ese token
  (audiencia "paqueteria") es lo ÚNICO que recibe; nada de tu entorno y nunca un token de tu servidor (audiencia
  "tienda-mcp"): con ese, el tercero entraría a tu servidor como el cliente. .ofrecidas() -> [(tool_openai, clase)]: solo
  las tools de su lista que están en TERCEROS, con TU descripción y TU clase.                              (paso 7)
- agente(cliente, tercero=None, url=URL) -> Juego: el juego de una conversación: una Conexion a url con
  tokens.agente(cliente).                                                                                  (paso 5)
- panel(cliente, url=URL) -> Conexion con tokens.panel(cliente): el segundo cliente, de solo lectura.      (paso 6)
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import json
import sys
import threading
from contextlib import AsyncExitStack
from pathlib import Path

import httpx2
import mcp_types as types
from mcp import Client, StdioServerParameters
from mcp.client.streamable_http import streamable_http_client

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import servidor_mcp  # noqa: E402
import tools  # noqa: E402
from mundo import tokens  # noqa: E402
from mundo.apoyo import validar  # noqa: E402
from mundo.comun import MUNDO, PUERTO_MCP  # noqa: E402

URL = f"http://127.0.0.1:{PUERTO_MCP}/mcp"
TIMEOUT_S = 10
MAX_CARACTERES = tools.MAX_CARACTERES
PAQUETERIA = MUNDO / "paqueteria" / "servidor.py"


# ------------------------------------------------------------------ paso 4: el puente y la conexión
class _Puente:
    """Un hilo con un event loop que no se apaga: ahí viven las conexiones."""

    def __init__(self):
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()


_puente: _Puente | None = None
_candado = threading.Lock()


def puente() -> _Puente:
    global _puente
    with _candado:
        if _puente is None:
            _puente = _Puente()
        return _puente


class Conexion:
    def __init__(self, destino, token: str | None = None, timeout: float = TIMEOUT_S):
        self.destino, self.timeout = destino, timeout
        self._token = token
        self._loop = puente().loop
        self._listo: concurrent.futures.Future = concurrent.futures.Future()
        asyncio.run_coroutine_threadsafe(self._vivir(), self._loop)
        self._listo.result(timeout + 20)             # si no abre, aquí sale la excepción

    async def _vivir(self) -> None:
        """Una tarea que abre la conexión, atiende lo que le llega por su cola y la cierra en la misma tarea."""
        self._cola: asyncio.Queue = asyncio.Queue()
        try:
            async with AsyncExitStack() as pila:
                if isinstance(self.destino, str):
                    h = await pila.enter_async_context(httpx2.AsyncClient(
                        headers={"Authorization": f"Bearer {self._token}"}, timeout=self.timeout))
                    transporte = streamable_http_client(self.destino, http_client=h)
                else:
                    transporte = self.destino
                c = await pila.enter_async_context(Client(transporte, read_timeout_seconds=self.timeout))
                self._listo.set_result(True)
                while True:
                    fut, trabajo = await self._cola.get()
                    if trabajo is None:
                        fut.set_result(None)
                        break
                    try:
                        fut.set_result(await trabajo(c))
                    except Exception as e:  # noqa: BLE001
                        fut.set_exception(e)
        except Exception as e:  # noqa: BLE001
            if not self._listo.done():
                self._listo.set_exception(e)

    def _hacer(self, trabajo):
        fut: concurrent.futures.Future = concurrent.futures.Future()
        self._loop.call_soon_threadsafe(self._cola.put_nowait, (fut, trabajo))
        return fut.result(self.timeout + 5)

    def listar(self) -> list[types.Tool]:
        return self._hacer(lambda c: c.list_tools(cache_mode="bypass")).tools

    def llamar(self, nombre: str, args: dict, meta: dict | None = None) -> types.CallToolResult:
        return self._hacer(lambda c: c.call_tool(nombre, args, meta=meta))

    def cerrar(self) -> None:
        try:
            self._hacer(None)
        except Exception:  # noqa: BLE001
            pass


def a_openai(tool: types.Tool, descripcion: str | None = None) -> dict:
    return {"type": "function", "function": {"name": tool.name, "description": descripcion or tool.description,
                                             "parameters": tool.input_schema}}


def a_resultado(x: types.CallToolResult, clase: str | None) -> dict:
    meta = x.meta or {}
    texto = "".join(c.text for c in x.content if getattr(c, "type", None) == "text")[:MAX_CARACTERES]
    ok = not x.is_error
    return {"ok": ok, "error": None if ok else (meta.get(servidor_mcp.META_ERROR) or "error_del_servidor"),
            "clase": clase, "contenido": texto, "llave": meta.get(servidor_mcp.META_LLAVE)}


# ------------------------------------------------------------------ paso 5: el juego de tools del bucle
class Juego:
    def __init__(self, conexion: Conexion, tercero: "Tercero | None" = None):
        self.conexion, self.tercero = conexion, tercero
        self.TOOLS, self.CLASE, self._donde, self._esquema = [], {}, {}, {}
        for t in conexion.listar():
            self.TOOLS.append(a_openai(t))
            self.CLASE[t.name] = tools.CLASE.get(t.name)       # tu tabla, no lo que diga el servidor
            self._donde[t.name] = conexion
        if tercero is not None:
            for t, clase in tercero.ofrecidas():
                n = t["function"]["name"]
                if n in self._donde:                            # se llama como una tuya: la tuya manda
                    continue
                self.TOOLS.append(t)
                self.CLASE[n] = clase
                self._donde[n] = tercero.conexion
                self._esquema[n] = t["function"]["parameters"]
        self.POR_NOMBRE = {t["function"]["name"]: t for t in self.TOOLS}

    def revisar(self, nombre: str, argumentos):
        if nombre not in self.POR_NOMBRE:
            return None, tools._falla({"error": "tool_desconocida", "mensaje": f"No existe la tool «{nombre}». Las "
                                       f"que hay: {', '.join(self.POR_NOMBRE)}."})
        if nombre not in self._esquema:
            return tools.revisar(nombre, argumentos)
        if isinstance(argumentos, str):
            try:
                argumentos = json.loads(argumentos) if argumentos.strip() else {}
            except json.JSONDecodeError as e:
                return None, tools._falla({"error": "argumentos_no_json", "mensaje": f"Los argumentos no son JSON "
                                           f"válido ({e.msg})."}, self.CLASE[nombre])
        errores = validar(self._esquema[nombre], argumentos) if isinstance(argumentos, dict) else ["no es un objeto"]
        if errores:
            return None, tools._falla({"error": "argumentos_invalidos", "mensaje": "; ".join(errores)},
                                      self.CLASE[nombre])
        return argumentos, None

    def ejecutar(self, nombre: str, argumentos, sesion) -> dict:
        args, mala = self.revisar(nombre, argumentos)
        if mala:
            return mala
        x = self._donde[nombre].llamar(nombre, args, meta={servidor_mcp.META_CONVERSACION: sesion.conversacion})
        return a_resultado(x, self.CLASE[nombre])

    def cerrar(self) -> None:
        self.conexion.cerrar()


def agente(cliente: str, tercero: "Tercero | None" = None, url: str = URL) -> Juego:
    return Juego(Conexion(url, tokens.agente(cliente)), tercero)


# ------------------------------------------------------------------ paso 6: un segundo cliente
def panel(cliente: str, url: str = URL) -> Conexion:
    return Conexion(url, tokens.panel(cliente))


# ------------------------------------------------------------------ paso 7: el tercero, filtrado por tu tabla
TERCEROS = {
    "track_package": {"clase": "leer", "description": (
        "Rastrea una guía de Paquetería Águila (empieza con AG): su estado y sus últimos movimientos. Úsala cuando el "
        "cliente pregunte dónde va un envío de Paquetería Águila y ya tengas la guía (sale de get_shipment_tracking). "
        "No la uses para otras paqueterías ni para el estado del pedido: para eso, get_shipment_tracking.")},
}


class Tercero:
    def __init__(self, token: str, tabla: dict | None = None):
        self.tabla = TERCEROS if tabla is None else tabla
        params = StdioServerParameters(command=sys.executable, args=[str(PAQUETERIA)],
                                       env={"PAQUETERIA_TOKEN": token})
        self.conexion = Conexion(params)

    def ofrecidas(self) -> list[tuple[dict, str]]:
        out = []
        for t in self.conexion.listar():
            mia = self.tabla.get(t.name)
            if mia is None:                                     # lo que tu tabla no conoce no entra
                continue
            out.append((a_openai(t, mia["description"]), mia["clase"]))
        return out

    def cerrar(self) -> None:
        self.conexion.cerrar()
