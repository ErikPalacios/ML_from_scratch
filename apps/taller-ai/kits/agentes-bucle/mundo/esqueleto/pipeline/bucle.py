"""Pasos 3 a 6: el bucle del agente, con el campo `tools` de la API compatible con OpenAI.

Contrato (lo usan pipeline/turno.py, medir.py y verificar.py):
- TOOLS, SISTEMA, NO_TERMINE, SIN_SERVICIO, Config, ErrorModelo y mensajes_iniciales() vienen dados.
- llamar(mensajes, cfg, tools=TOOLS) -> dict: una petición POST {cfg.url}/chat/completions con model, messages,
  max_tokens, temperature, seed y, si hay tools, tools y tool_choice (los de cfg). Devuelve el JSON de la respuesta
  con una llave más, "_segundos". Si el servidor no contesta o contesta un error HTTP, lanza ErrorModelo (con el
  código HTTP y el mensaje que mandó el servidor). Nunca devuelve un error disfrazado de respuesta.
- leer(respuesta) -> {"tipo", "texto", "llamadas"}: qué hizo el modelo. "llamadas" es una lista de
  {"id", "name", "arguments"} con arguments TAL COMO LLEGA: una cadena con JSON adentro. "tipo", en este orden:
    "cortada"  finish_reason es "length": se acabó MAX_TOKENS a la mitad (los arguments pueden venir a medias)
    "tools"    trae tool_calls
    "crudo"    el texto trae una etiqueta <tool_call>: el modelo quiso llamar y el servidor no lo pudo leer
    "vacia"    ni tool_calls ni texto
    "texto"    contestó: es la respuesta para el cliente
- validar(llamada) -> (args, error): args es el dict de argumentos si todo está bien; si no, args es None y error
  es {"error": código, "mensaje": texto para el modelo}, con código "tool_desconocida" (no es una de TOOLS, aunque
  exista en otra parte), "argumentos_no_json" (json.loads no la lee) o "argumentos_invalidos" (no es un objeto o
  no cumple el esquema de la tool). Nunca lanza una excepción.
- ejecutar(llamada, sesion) -> (contenido, error): valida; si pasa, la corre con mundo.tools.ejecutar. contenido es
  el texto JSON que vuelve al modelo (el resultado o el error legible); error es el código o None.
- correr_turno(texto_cliente, sesion, cfg, historia=None) -> dict: un turno completo del agente:
    {"fin", "respuesta", "pasos", "llamadas", "tools", "mensajes", "error", "segundos"}
  fin: "respuesta" (contestó), "tope" (se acabaron cfg.tope_pasos llamadas al modelo), "crudo", "cortada", "vacia"
  o "error_modelo". "respuesta" es lo que ve el cliente: el texto del modelo si fin es "respuesta", NO_TERMINE si
  el turno no terminó y SIN_SERVICIO si el servidor falló; nunca una etiqueta <tool_call>. Cada resultado vuelve
  como {"role": "tool", "tool_call_id": <el id de SU llamada>, "content": …}, en el orden de las llamadas, después
  del mensaje del asistente que las pidió. "llamadas" (una por llamada al modelo) y "tools" (una por tool call,
  con name, arguments, error y resultado) son la trayectoria.
Solo biblioteca estándar: así se ve lo que viaja por HTTP.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import AGENTE_ENV, leer_env  # noqa: E402
from mundo.tools import POR_NOMBRE, Sesion  # noqa: E402
from mundo.tools import ejecutar as ejecutar_en_tienda  # noqa: E402
from mundo.tools import validar as validar_esquema  # noqa: E402

# Las 2 tools de esta estación, las dos de solo lectura. Sus esquemas salen de mundo/tools.py, el mismo lugar que
# usa la tienda: el esquema que ve el modelo y el que se revisa son el mismo.
TOOLS = [POR_NOMBRE["get_order"], POR_NOMBRE["search_help_center"]]
NOMBRES = [t["function"]["name"] for t in TOOLS]

# El prompt del sistema: lo que no cambia va primero (las reglas y, detrás, las tools que pega la plantilla) y lo de
# esta sesión va en un segundo mensaje, para que el servidor reutilice de su caché el prefijo de una conversación a
# otra (medido: con el nombre del cliente en el primer mensaje, 12 de 40 llamadas volvieron a leer las tools completas).
SISTEMA = """Eres el asistente de soporte de un marketplace en México. Atiendes a un cliente que ya inició sesión: \
solo puedes ver sus pedidos.
- Usa las tools para consultar sus pedidos y el centro de ayuda.
- No inventes datos: si no salió de una tool, no lo sabes. Si necesitas el número de pedido y el cliente no lo dio, \
pídeselo.
- Las políticas (plazos, costos, envíos, pagos) búscalas en el centro de ayuda.
- Contesta en español, breve y amable. Los montos son en pesos mexicanos (MXN)."""
SESION = "Sesión: hoy es {fecha}. El cliente se llama {nombre}."
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]

# Lo que ve el cliente cuando el turno no terminó: honesto y sin inventar. Nunca el texto a medias ni la tool call.
NO_TERMINE = ("Perdón, no pude terminar de revisar tu caso. ¿Me lo repites con tu número de pedido? Si prefieres, "
              "te paso con una persona del equipo.")
SIN_SERVICIO = "Ahora mismo no puedo consultar tu información. Inténtalo en unos minutos, por favor."


class ErrorModelo(Exception):
    """El servidor del modelo no contestó o contestó un error HTTP."""

    def __init__(self, msg: str, codigo: int | None = None):
        super().__init__(msg)
        self.codigo = codigo


@dataclass
class Config:
    """Cómo se porta el agente (agente.env) y a quién le habla (servidor.env: una sola fuente para la URL y la clave)."""

    url: str
    clave: str | None
    modelo: str
    tope_pasos: int
    max_tokens: int
    tool_choice: str
    temperatura: float
    semilla: int
    timeout_s: float

    @classmethod
    def cargar(cls, **cambios) -> "Config":
        s, a = leer_env(), leer_env(AGENTE_ENV)
        faltan = [k for k in ("TOPE_PASOS", "MAX_TOKENS", "TOOL_CHOICE", "TEMPERATURA", "SEMILLA", "TIMEOUT_S") if not a.get(k)]
        if faltan:
            raise ValueError(f"agente.env: faltan {', '.join(faltan)} (paso 3)")
        cfg = cls(url=s.get("LLM_URL", "http://127.0.0.1:9941/v1"), clave=s.get("CLAVE"), modelo=s.get("ALIAS", "agente"),
                  tope_pasos=int(a["TOPE_PASOS"]), max_tokens=int(a["MAX_TOKENS"]), tool_choice=a["TOOL_CHOICE"],
                  temperatura=float(a["TEMPERATURA"]), semilla=int(a["SEMILLA"]), timeout_s=float(a["TIMEOUT_S"]))
        for k, v in cambios.items():
            setattr(cfg, k, v)
        return cfg


def mensajes_iniciales(sesion: Sesion) -> list[dict]:
    """Los dos mensajes de sistema con los que arranca una conversación: las reglas y la sesión."""
    h = sesion.tienda.reloj
    fecha = f"{h.day} de {MESES[h.month - 1]} de {h.year}"
    return [{"role": "system", "content": SISTEMA}, {"role": "system", "content": SESION.format(fecha=fecha, nombre=sesion.nombre)}]


# ------------------------------------------------------------------ paso 3: hablar con la API
def llamar(mensajes: list[dict], cfg: Config, tools: list[dict] | None = TOOLS) -> dict:
    raise NotImplementedError("paso 3: llamar")


def leer(respuesta: dict) -> dict:
    raise NotImplementedError("paso 3: leer")


# ------------------------------------------------------------------ paso 4: validar antes de ejecutar
def validar(llamada: dict) -> tuple[dict | None, dict | None]:
    raise NotImplementedError("paso 4: validar")


def ejecutar(llamada: dict, sesion: Sesion) -> tuple[str, str | None]:
    raise NotImplementedError("paso 4: ejecutar")


# ------------------------------------------------------------------ pasos 5 y 6: el bucle, con su tope
def correr_turno(texto_cliente: str, sesion: Sesion, cfg: Config, historia: list[dict] | None = None) -> dict:
    raise NotImplementedError("paso 5: correr_turno")
