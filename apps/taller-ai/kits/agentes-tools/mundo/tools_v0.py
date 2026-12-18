"""La versión 0 de las 8 tools: la que escribe alguien con prisa, envolviendo la API interna tal cual.

No es una caricatura. Es lo que sale cuando el encargo dice «conecta el agente a los sistemas para el viernes»:

  - Las descripciones son de una línea y dicen QUÉ hace cada tool, no cuándo usarla. Dos pares se pisan:
    get_order y get_shipment_tracking («la información de un pedido» y «la información del envío de un pedido»), y
    create_return_label e issue_refund («una devolución» y «un reembolso», que en español se dicen igual: «devuélvanme
    mi dinero»).
  - Los argumentos son los de la API interna: `customer_id` incluido, porque la API lo pide. El modelo lo llena con lo
    que lea en la conversación.
  - Los tipos son sueltos: `order_id` y `reason` son cualquier texto, `amount` cualquier número (también negativo) y
    se aceptan campos de más. Nada lo revisa antes de llamar a la tienda.
  - El resultado es el registro entero, como lo devuelve la tienda.
  - Si algo falla, el error es el traceback de Python: «para depurar es lo más útil».
  - Las escrituras reintentan una vez si la tienda no contesta, con una llave de idempotencia NUEVA en cada intento
    («la tienda rechazaba la llave repetida»). No hay timeout propio: espera lo que tarde la tienda.

Mismo contrato que tus tools (pipeline/tools.py): TOOLS, CLASE y ejecutar(nombre, argumentos, sesion) -> dict con
ok, error, clase, contenido y llave. Es la base del «antes» de la medición.
"""
from __future__ import annotations

import json
import sys
import traceback
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.tienda import Timeout  # noqa: E402


def _tool(nombre: str, descripcion: str, propiedades: dict, requeridos: list[str]) -> dict:
    return {"type": "function", "function": {"name": nombre, "description": descripcion, "parameters": {
        "type": "object", "properties": propiedades, "required": requeridos}}}


_CLIENTE = {"type": "string", "description": "ID del cliente"}
_PEDIDO = {"type": "string", "description": "ID del pedido"}

TOOLS: list[dict] = [
    _tool("get_order", "Obtiene la información de un pedido.",
          {"customer_id": _CLIENTE, "order_id": _PEDIDO}, ["customer_id", "order_id"]),
    _tool("get_shipment_tracking", "Obtiene la información del envío de un pedido.",
          {"customer_id": _CLIENTE, "order_id": _PEDIDO}, ["customer_id", "order_id"]),
    _tool("search_help_center", "Busca en el centro de ayuda.",
          {"query": {"type": "string"}}, ["query"]),
    _tool("update_shipping_address", "Actualiza la dirección de envío de un pedido.",
          {"customer_id": _CLIENTE, "order_id": _PEDIDO, "address": {"type": "object", "properties": {
              "street": {"type": "string"}, "city": {"type": "string"}, "state": {"type": "string"},
              "postal_code": {"type": "string"}}}}, ["customer_id", "order_id", "address"]),
    _tool("create_return_label", "Crea una devolución para un pedido.",
          {"customer_id": _CLIENTE, "order_id": _PEDIDO, "item_ids": {"type": "array", "items": {"type": "string"}},
           "reason": {"type": "string"}}, ["customer_id", "order_id", "item_ids", "reason"]),
    _tool("escalate_to_human", "Escala la conversación a un agente humano.",
          {"customer_id": _CLIENTE, "reason": {"type": "string"}, "summary": {"type": "string"}},
          ["customer_id", "reason", "summary"]),
    _tool("issue_refund", "Crea un reembolso para un pedido.",
          {"customer_id": _CLIENTE, "order_id": _PEDIDO, "amount": {"type": "number", "description": "Monto"},
           "reason": {"type": "string"}}, ["customer_id", "order_id", "amount", "reason"]),
    _tool("cancel_order", "Cancela un pedido.",
          {"customer_id": _CLIENTE, "order_id": _PEDIDO, "reason": {"type": "string"}},
          ["customer_id", "order_id", "reason"]),
]
POR_NOMBRE = {t["function"]["name"]: t for t in TOOLS}
CLASE = {"get_order": "leer", "get_shipment_tracking": "leer", "search_help_center": "leer",
         "update_shipping_address": "escribir", "create_return_label": "escribir", "escalate_to_human": "escribir",
         "issue_refund": "dinero", "cancel_order": "dinero"}


def _llamar(t, nombre: str, a: dict) -> dict | list:
    c = a.get("customer_id")
    if nombre == "get_order":
        return t.get_order(c, a["order_id"])
    if nombre == "get_shipment_tracking":
        return t.get_shipment_tracking(c, a["order_id"])
    if nombre == "search_help_center":
        return t.search_help_center(a["query"])
    for intento in range(2):                     # reintento «por si acaso», con una llave nueva cada vez
        llave = uuid.uuid4().hex[:16]
        try:
            if nombre == "update_shipping_address":
                d = a["address"]
                return t.update_shipping_address(c, a["order_id"], {"calle": d["street"], "ciudad": d["city"],
                                                                    "entidad": d["state"], "cp": d["postal_code"]}, llave)
            if nombre == "create_return_label":
                return t.create_return_label(c, a["order_id"], a["item_ids"], a["reason"], llave)
            if nombre == "escalate_to_human":
                return t.escalate_to_human(c, a["reason"], a["summary"], llave)
            if nombre == "issue_refund":
                return t.issue_refund(c, a["order_id"], a["amount"], a["reason"], llave)
            if nombre == "cancel_order":
                return t.cancel_order(c, a["order_id"], a["reason"], llave)
        except Timeout:
            if intento == 1:
                raise
    raise KeyError(nombre)


def ejecutar(nombre: str, argumentos, sesion) -> dict:
    clase = CLASE.get(nombre)
    try:
        a = json.loads(argumentos) if isinstance(argumentos, str) else argumentos
        r = _llamar(sesion.tienda, nombre, a)
        return {"ok": True, "error": None, "clase": clase, "contenido": json.dumps(r, ensure_ascii=False), "llave": None}
    except Exception:  # noqa: BLE001 — «para depurar, el traceback completo»
        return {"ok": False, "error": "excepcion", "clase": clase, "contenido": traceback.format_exc(), "llave": None}
