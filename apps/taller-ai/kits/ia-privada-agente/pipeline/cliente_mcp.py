"""El cliente MCP del agente: habla con tu servidor de expedientes por Streamable HTTP, con el token de la persona. Viene dado.

La biblioteca mcp es asíncrona (async/await) y el agente es síncrono (una cosa a la vez). El puente: un hilo con su
propio event loop, donde vive cada conexión abierta; desde el código síncrono se le manda trabajo y se espera la
respuesta. Una conexión se abre UNA vez por tarea (con el token de quien pidió la tarea) y se reusa para sus llamadas.

    Conexion(url, token, sesion="") -> .listar() -> [Tool]; .llamar(nombre, args) -> (texto, es_error); .cerrar()
        cada petición lleva «Authorization: Bearer <token>» (quién es: lo verifica el servidor) y
        «x-dojo-sesion: <id de la tarea>» (solo agrupa el registro; no es identidad).
    a_openai(tool) -> {"type": "function", "function": {...}}: la tool MCP en el formato `tools` de la API de OpenAI.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import threading
from contextlib import AsyncExitStack

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

TIMEOUT_S = 20
for _n in ("httpx", "httpx2", "mcp"):          # sin una línea por petición en la terminal
    logging.getLogger(_n).setLevel(logging.WARNING)


class _Puente:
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
    def __init__(self, url: str, token: str, sesion: str = "", timeout: float = TIMEOUT_S):
        self.url, self.timeout = url, timeout
        self._h = {"Authorization": f"Bearer {token}", "x-dojo-sesion": sesion}
        self._loop = puente().loop
        self._listo: concurrent.futures.Future = concurrent.futures.Future()
        asyncio.run_coroutine_threadsafe(self._vivir(), self._loop)
        self._listo.result(timeout + 20)             # si no abre (token malo, servidor parado), aquí sale la excepción

    async def _vivir(self) -> None:
        self._cola: asyncio.Queue = asyncio.Queue()
        try:
            async with AsyncExitStack() as pila:
                h = await pila.enter_async_context(httpx2.AsyncClient(headers=self._h, timeout=self.timeout))
                c = await pila.enter_async_context(Client(streamable_http_client(self.url, http_client=h),
                                                          read_timeout_seconds=self.timeout))
                self.version = c.protocol_version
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
        except BaseException as e:  # noqa: BLE001
            if not self._listo.done():
                self._listo.set_exception(e if isinstance(e, Exception) else RuntimeError(repr(e)))

    def _hacer(self, trabajo):
        fut: concurrent.futures.Future = concurrent.futures.Future()
        self._loop.call_soon_threadsafe(self._cola.put_nowait, (fut, trabajo))
        return fut.result(self.timeout + 5)

    def listar(self):
        return self._hacer(lambda c: c.list_tools(cache_mode="bypass")).tools

    def llamar(self, nombre: str, args: dict) -> tuple[str, bool]:
        r = self._hacer(lambda c: c.call_tool(nombre, args))
        texto = "".join(x.text for x in r.content if getattr(x, "type", None) == "text")
        return texto, bool(r.is_error)

    def cerrar(self) -> None:
        try:
            self._hacer(None)
        except Exception:  # noqa: BLE001
            pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.cerrar()


def a_openai(tool) -> dict:
    esquema = dict(tool.input_schema)
    esquema.get("properties", {}).pop("ctx", None)
    return {"type": "function", "function": {"name": tool.name, "description": tool.description, "parameters": esquema}}
