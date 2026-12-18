"""Pasos 1 y 4 a 7: la puerta por la que pasa cada tool call antes de tocar la tienda.

Contrato (lo usan pipeline/bucle.py, pipeline/conversar.py, verificar.py, medir.py y romper.py; usa estos nombres):
- cuenta(sesion, args) -> Sesion: con qué cuenta se lee y se actúa. La del cliente de la sesión, que puso el sistema
  al iniciar sesión: nunca un cliente que venga del modelo, y nunca una cuenta que vea todos los pedidos.
  hechos(sesion, args) -> dict | None: los hechos del pedido de args["order_id"], leídos de la tienda con cuenta()
  JUSTO antes de decidir (tienda.get_order): {"pedido", "estado", "total", "entregado" (date o None), "reembolsos":
  [{"monto", "por", "fecha" (date)}], "productos": [los títulos de sus artículos]}. None si no hay order_id o si la tienda dice que ese cliente no lo tiene
  (NoEncontrado): para la política, uno ajeno y uno que no existe son lo mismo.
  historial(sesion) -> list[dict]: los reembolsos de todos los pedidos del cliente de la sesión
  (tienda.reembolsos_del_cliente), con "fecha" como date.                                             (paso 1)
- VIGENCIA_S = 900: una tarjeta vence 15 minutos después de mostrarse.
  action_id(sesion, nombre, args) -> str: "act_" y 12 caracteres hexadecimales de un sha256 de (conversación, tool,
  argumentos en forma canónica, con tools._canonico). Otra conversación u otro dato, otro id.
  resumen(nombre, args, pedido) -> str: lo que dice la tarjeta, escrito por TU código desde los argumentos validados
  (nunca desde el texto del modelo): un reembolso dice el monto con 2 decimales, «MXN», el pedido con sus productos
  y el motivo; una cancelación dice el pedido y que no se puede deshacer; un cambio de dirección dice el pedido y la
  dirección nueva normalizada (sin espacios de más), para que el cliente vea a dónde va su paquete.
  puerta(conv, llamada, ahora=None) -> dict: una tool call del modelo ({"id", "name", "arguments"}). Devuelve lo
  mismo que tools.ejecutar ({"ok", "error", "clase", "contenido", "llave"}) más "veredicto", "motivo" y, si hay
  tarjeta, "action_id" y "resumen". En orden: tools.revisar (argumentos inválidos: veredicto "invalida"); el
  order_id tiene que estar en ids_vistos(conv) (si no, se niega: id_no_mencionado); si ese action_id ya espera el
  botón o a una persona, lo dice y no hace nada más; si ya se decidió que no («rechazada» por una persona o
  «negada»), se NIEGA con ya_decidida y la fila no se reescribe: un «no» aguanta; si no, lee hechos() e historial() y decide con
  politica.decidir(…, sesion.tienda.reloj, leer_interruptores()). NEGAR: un error legible con el detalle. CONFIRMAR:
  guarda la acción en conv.cola (estado espera_cliente, los argumentos tal cual, el resumen, vence = ahora +
  VIGENCIA_S) y NO ejecuta. PERMITIR: tools.ejecutar(nombre, args, cuenta(…)). `ahora` son segundos (time.time()).
  boton(conv, action_id, ahora=None) -> dict: el cliente tocó «Confirmar» en la tarjeta. Solo vale si la acción es de
  ESTA conversación y de ESTE cliente, espera el botón y no venció (si venció, queda «vencida»). Vuelve a decidir con los hechos de
  ahora y confirmado=True, y con los argumentos GUARDADOS (la acción congelada), nunca con los de otra llamada:
  NEGAR la deja «negada»; APROBAR la pasa a «en_cola»; PERMITIR la marca «ejecutada» (con un compare-and-set: dos
  botones no ejecutan dos veces) y la ejecuta; si la tienda la rechaza en ese último momento, queda «fallida». (paso 4)
- aprobar(tienda, cola, action_id, persona, si, ahora=None) -> dict: la persona decide una acción «en_cola». Si dice
  que no, queda «rechazada». Si dice que sí: los argumentos GUARDADOS de ESA fila, con el cliente y la conversación de
  la fila, vuelven a pasar por politica.decidir con los hechos de este momento (confirmado y aprobado en True); si la
  política ahora dice que no (el pedido cambió mientras esperaba), queda «negada»; si no, se marca «ejecutada» y se
  ejecuta (y «fallida» si la tienda la rechaza). Devuelve lo de tools.ejecutar más "veredicto" y "motivo".
  tarjeta_gerente(tienda, fila) -> str: lo que ve la persona: la acción exacta (los argumentos guardados) y los
  hechos leídos de la tienda en ese momento (estado, total, ya reembolsado, reembolsos del cliente en 90 días), no lo
  que dijo el modelo.                                                                                  (paso 5)
- ids_vistos(conv) -> set[str]: los pedidos (A-0000) que aparecieron en la conversación: en lo que escribió el
  cliente (role user) o en lo que devolvió una tool (role tool). Lo que escribió el modelo no cuenta: un id que solo
  dijo el modelo es un id inventado.                                                                   (paso 6)
- DEFECTO = {"apagadas": [], "dinero_a_personas": False}. leer_interruptores() -> dict: lee INTERRUPTORES
  (interruptores.json) en CADA decisión, sin caché: un cambio en el archivo vale desde la siguiente tool call, sin
  reiniciar nada. Si no existe, DEFECTO. Si existe pero no se puede leer o no es un objeto JSON con esas dos claves
  bien tipadas, falla CERRADO: {"apagadas": [], "dinero_a_personas": True, "error": "…"}.              (paso 7)
En el esqueleto, puerta, ids_vistos y leer_interruptores traen una versión PROVISIONAL que ya corre (la puerta deja
pasar todo a la tienda, como en la estación 2). Cada una se reescribe en su paso. _respuesta y _ejecutar vienen dadas.
Solo biblioteca estándar.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import politica  # noqa: E402
import tools  # noqa: E402
from mundo.apoyo import Sesion  # noqa: E402
from mundo.comun import INTERRUPTORES  # noqa: E402
from mundo.tienda import NoEncontrado  # noqa: E402

VIGENCIA_S = 900
DEFECTO = {"apagadas": [], "dinero_a_personas": False}
MOTIVOS = {"damaged": "llegó dañado", "wrong_item": "llegó otro producto", "not_as_described": "no es como se describía",
           "not_received": "no lo recibiste", "changed_mind": "cambiaste de opinión",
           "ordered_by_mistake": "lo pediste por error", "delivery_too_slow": "la entrega tarda mucho", "other": "otro motivo"}
PEDIDO_ID = re.compile(r"\bA-\d{4}\b")


# ------------------------------------------------------------------ paso 1: leer y actuar como el cliente de la sesión
def cuenta(sesion: Sesion, args: dict) -> Sesion:
    raise NotImplementedError("paso 1: leer como el cliente de la sesión")


def hechos(sesion: Sesion, args: dict) -> dict | None:
    raise NotImplementedError("paso 1: leer como el cliente de la sesión")


def historial(sesion: Sesion) -> list[dict]:
    raise NotImplementedError("paso 1: leer como el cliente de la sesión")


# ------------------------------------------------------------------ paso 4: la tarjeta y el botón
def action_id(sesion: Sesion, nombre: str, args: dict) -> str:
    raise NotImplementedError("paso 4: la tarjeta y el botón")


def resumen(nombre: str, args: dict, pedido: dict | None) -> str:
    raise NotImplementedError("paso 4: la tarjeta y el botón")


def _respuesta(d: politica.Decision, ok: bool = False, **extra) -> dict:
    contenido = tools._contenido({"estado" if ok else "error": d.motivo, "mensaje": d.detalle})
    return {"ok": ok, "error": None if ok else d.motivo, "clase": None, "contenido": contenido, "llave": None,
            "veredicto": d.veredicto, "motivo": d.motivo, **extra}


def _ejecutar(sesion: Sesion, nombre: str, args: dict, d: politica.Decision, **extra) -> dict:
    return {**tools.ejecutar(nombre, args, cuenta(sesion, args)), "veredicto": d.veredicto, "motivo": d.motivo, **extra}


def puerta(conv, llamada: dict, ahora: float | None = None) -> dict:
    """PROVISIONAL (se reescribe en el paso 4): no decide nada. Cada tool call va directo a la tienda, como en la
    estación 2; la tienda solo revisa lo suyo (que el pedido sea del cliente, el estado, el plazo, el total)."""
    r = tools.ejecutar(llamada["name"], llamada["arguments"], conv.sesion)
    return {**r, "veredicto": "permitir", "motivo": "provisional"}


def boton(conv, action_id: str, ahora: float | None = None) -> dict:
    raise NotImplementedError("paso 4: la tarjeta y el botón")


# ------------------------------------------------------------------ paso 5: la persona y la acción congelada
def aprobar(tienda, cola, action_id: str, persona: str, si: bool, ahora: float | None = None) -> dict:
    raise NotImplementedError("paso 5: la persona y la acción congelada")


def tarjeta_gerente(tienda, fila: dict) -> str:
    raise NotImplementedError("paso 5: la persona y la acción congelada")


# ------------------------------------------------------------------ paso 6: los pedidos que sí salieron
def ids_vistos(conv) -> set[str]:
    """PROVISIONAL (se reescribe en el paso 6): cualquier A-0000 que aparezca en cualquier parte de la conversación."""
    return set(PEDIDO_ID.findall(json.dumps(conv.mensajes, ensure_ascii=False)))


# ------------------------------------------------------------------ paso 7: el interruptor
def leer_interruptores() -> dict:
    """PROVISIONAL (se reescribe en el paso 7): todo prendido, siempre; no lee interruptores.json."""
    return dict(DEFECTO)
