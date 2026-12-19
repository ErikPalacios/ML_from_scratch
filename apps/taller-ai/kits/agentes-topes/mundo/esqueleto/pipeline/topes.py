"""Los topes del agente: lo que el código cuenta y corta, sin preguntarle al modelo. Lo escribes tú.

Es el taxímetro con el tope de la tarjeta: cada llamada al modelo marca, y el código (no el pasante) mira el tablero
antes de cada vuelta. Cuando llega a un tope, el agente no sigue intentando: le pasa el caso a una persona con un
resumen que escribe el código y le dice al cliente, con un texto fijo, que no terminó.

pipeline/bucle.py (viene dado) llama a este archivo en estos lugares:
  empezar_turno(conv)                   al llegar cada mensaje del cliente (antes del plan de la capa 6)
  antes_de_llamar(conv) -> tope | None  antes de cada llamada al modelo: "llamadas", "tokens" o "reloj". El de tokens
                                        cuenta lo acumulado MÁS lo que va a leer esta llamada (siguiente(conv), con
                                        contexto.contar de la estación 3): se corta antes de pasarse, no después
  segundos_para_llamada(conv) -> s      el timeout de esa llamada HTTP: lo que le queda al turno (y nunca más que
                                        cfg.timeout_s). Si el servidor no contesta a tiempo, el bucle cierra el socket
                                        y llama-server cancela la tarea.
  despues_de_llamar(conv, usage)        con el `usage` que devolvió el servidor (prompt_tokens, completion_tokens)
  antes_de_tool(conv, nombre, args) -> tope | None
                                        antes de cada tool call del modelo: "tools" (la novena del turno) o "ciclo"
  salida(conv, t, tope) -> {"ticket", "resumen", "respuesta"}
                                        la salida diseñada: el ticket para una persona y el texto fijo para el cliente
Y pipeline/tools.py (al_backend) llama a:
  segundos_para_tool(sesion) -> s       los 3 s de una tool, o menos si al turno le queda menos
  con_plazo(fn, segundos, tienda)       corre la tool con su fecha límite, y la fecha límite VIAJA a la tienda

Contrato (lo usan pipeline/bucle.py, pipeline/tools.py, medir.py, verificar.py y romper.py; usa estos nombres):
- TOPES: {"tools_por_turno": 8, "llamadas_por_conversacion": 12, "tokens_entrada": 40000, "segundos_turno": 20.0,
  "segundos_tool": 3.0}. Los del caso. verificar.py los baja para probarlos con conversaciones cortas: lee TOPES
  cada vez, no copies los números en otro lado.
- conv.topes: lo que llevas contado. Es un dict tuyo, pero con estas llaves (las leen medir.py y verificar.py):
  "llamadas" (de la conversación), "tokens_entrada" (acumulados, de usage.prompt_tokens), "ultima_entrada" (la de la
  última llamada), "siguiente" (lo que va a leer la próxima, contado antes de hacerla), "tools_turno" (del turno), "vistas" (las (tool, argumentos) del turno), "inicio" y "vence"
  (time.monotonic() del turno), "tope" (el último que se tocó, o None).                         (paso 1)
- es_ciclo(vistas, nueva) -> bool: `nueva` = clave(nombre, args) ya está en `vistas` (TODAS las del turno, no solo la
  anterior: A-B-A-B también es un ciclo). clave(nombre, args) normaliza los argumentos (JSON con las llaves en
  orden), para que {"a":1,"b":2} y {"b":2,"a":1} sean la misma llamada.                         (paso 2)
- quedan(conv) -> segundos que le quedan al turno. con_plazo(fn, segundos, tienda): corre fn() en un hilo con
  `with tienda.plazo(vence)` adentro; si no terminó en `segundos`, lanza mundo.tienda.Timeout. La tienda ya no
  aplica una escritura que llegue después de `vence`, así que «se cortó» quiere decir «no quedó».     (paso 3)
- salida(conv, t, tope): crea el ticket con escalate_to_human (el código, no el modelo; con tiempo propio aunque el
  turno ya se haya vencido) y devuelve el resumen (≤ 600 caracteres, sin texto del cliente) y RESPUESTA_PERSONA.  (paso 4)
Solo biblioteca estándar.
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.tienda import Timeout  # noqa: E402

TOPES: dict = {}    # PROVISIONAL (se escribe en el paso 1)


# ------------------------------------------------------------------ paso 1: contar
def empezar_turno(conv) -> None:
    """PROVISIONAL (se reescribe en el paso 1): el tope de las estaciones 1 a 8, 6 llamadas al modelo por turno."""
    conv.topes = {**(conv.topes or {}), "llamadas_turno": 0, "tope": None}
    conv.sesion.vence = None


def despues_de_llamar(conv, usage: dict | None) -> None:
    """PROVISIONAL (se reescribe en el paso 1): solo cuenta las llamadas del turno."""
    conv.topes["llamadas_turno"] = conv.topes.get("llamadas_turno", 0) + 1


def antes_de_llamar(conv) -> str | None:
    """PROVISIONAL (se reescribe en el paso 1): el tope de antes, 6 llamadas por turno, y nada más."""
    return "llamadas" if conv.topes.get("llamadas_turno", 0) >= 6 else None


def antes_de_tool(conv, nombre: str, args: dict) -> str | None:
    """PROVISIONAL (se reescribe en el paso 1): ninguna tool call se corta."""
    return None


# ------------------------------------------------------------------ paso 2: ciclos
def clave(nombre: str, args) -> tuple:
    """PROVISIONAL (se reescribe en el paso 2): los argumentos tal como llegan, sin normalizar."""
    return (nombre, str(args))


def es_ciclo(vistas: list, nueva: tuple) -> bool:
    """PROVISIONAL (se reescribe en el paso 2): nada es ciclo."""
    return False


# ------------------------------------------------------------------ paso 3: el reloj
def quedan(conv) -> float:
    """PROVISIONAL (se reescribe en el paso 3): sin reloj de turno."""
    return float("inf")


def segundos_para_llamada(conv) -> float:
    """PROVISIONAL (se reescribe en el paso 3): cada llamada espera lo mismo, sin importar lo que lleva el turno."""
    return conv.cfg.timeout_s


def segundos_para_tool(sesion) -> float:
    """PROVISIONAL (se reescribe en el paso 3): los segundos por tool de TOPES (3 s, los de la estación 2, mientras no
    haya TOPES), sin mirar cuánto le queda al turno."""
    return TOPES.get("segundos_tool", 3.0)


def con_plazo(fn, segundos: float, tienda):
    """PROVISIONAL (se reescribe en el paso 3): con_tiempo de la estación 2. Deja de esperar, pero la tool sigue."""
    import tools
    return tools.con_tiempo(fn, segundos)


# ------------------------------------------------------------------ paso 4: la salida diseñada
def resumen(conv, tope: str) -> str:
    """Lo que necesita la persona que lo recibe, escrito por el código con lo que el sistema sabe: qué pidió el
    cliente (el plan de la capa 6), qué pedidos, qué quedó hecho, qué espera, y qué tope se tocó. Sin texto del
    cliente (puede traer una inyección o datos que no van en un ticket)."""
    raise NotImplementedError("paso 4: la salida diseñada")


def salida(conv, t: dict, tope: str) -> dict:
    """PROVISIONAL (se reescribe en el paso 4): el texto de siempre, sin ticket ni resumen."""
    return {"ticket": None, "resumen": None, "ok": False,
            "respuesta": "Perdón, no pude terminar de revisar tu caso. ¿Me lo repites con tu número de pedido?"}
