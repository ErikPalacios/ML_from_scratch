"""Las 8 tools del mundo común (las de la medición base de la rama), solo sus esquemas y descripciones.

Se usan en medir.py como la fila del medio de «antes y después»: esquemas ya estrictos y sin customer_id, pero con
descripciones de una línea que dicen qué hace cada tool y no cuándo usarla. Como medir.py mira solo la PRIMERA
respuesta del modelo, de estas tools basta lo que ve el modelo: no hace falta ejecutarlas.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import MXN_POR_USD  # noqa: E402

LIMITE_USD = 50
LIMITE_MXN = round(LIMITE_USD * MXN_POR_USD, 2)     # 909.00

_PEDIDO = {"type": "string", "pattern": "^A-[0-9]{4}$", "description": "Número de pedido, por ejemplo A-1003"}


def _tool(nombre: str, descripcion: str, propiedades: dict) -> dict:
    """Una tool en el formato `tools` de la API compatible con OpenAI. Esquema estricto: todos los campos
    requeridos y nada de campos de más (additionalProperties false)."""
    return {"type": "function", "function": {"name": nombre, "description": descripcion, "parameters": {
        "type": "object", "properties": propiedades, "required": list(propiedades), "additionalProperties": False}}}


TOOLS: list[dict] = [
    _tool("get_order", "Consulta un pedido del cliente: estado, artículos (con su item_id), total, fecha de "
          "entrega y si ya tuvo reembolso.", {"order_id": _PEDIDO}),
    _tool("get_shipment_tracking", "Consulta el rastreo del envío de un pedido del cliente: paquetería, guía, "
          "fecha estimada de entrega y últimos movimientos.", {"order_id": _PEDIDO}),
    _tool("search_help_center", "Busca en el centro de ayuda (políticas y cómo hacer las cosas: devoluciones, "
          "reembolsos, envíos, cancelaciones, cambios de dirección).",
          {"query": {"type": "string", "minLength": 3, "maxLength": 200, "description": "Búsqueda corta en español"}}),
    _tool("update_shipping_address", "Cambia la dirección de entrega de un pedido. Solo se puede antes de que "
          "se envíe.", {"order_id": _PEDIDO, "address": {
              "type": "object", "additionalProperties": False,
              "required": ["street", "city", "state", "postal_code"],
              "properties": {
                  "street": {"type": "string", "minLength": 3, "maxLength": 120, "description": "Calle y número"},
                  "city": {"type": "string", "minLength": 2, "maxLength": 60},
                  "state": {"type": "string", "minLength": 2, "maxLength": 60, "description": "Estado de la república"},
                  "postal_code": {"type": "string", "pattern": "^[0-9]{5}$", "description": "Código postal de 5 dígitos"},
              }}}),
    _tool("create_return_label", "Genera una etiqueta de devolución para artículos de un pedido ya entregado.",
          {"order_id": _PEDIDO,
           "item_ids": {"type": "array", "minItems": 1, "maxItems": 10,
                        "items": {"type": "string", "pattern": "^I-[0-9]{1,3}$"},
                        "description": "Los item_id que se devuelven (salen de get_order), por ejemplo [\"I-2\"]"},
           "reason": {"type": "string", "enum": ["damaged", "wrong_item", "not_as_described"]}}),
    _tool("escalate_to_human", "Pasa el caso a una persona del equipo de soporte con un resumen corto.",
          {"reason": {"type": "string", "enum": ["customer_request", "policy_exception", "cannot_resolve", "other"]},
           "summary": {"type": "string", "minLength": 10, "maxLength": 600,
                       "description": "Qué necesita el cliente y qué se hizo"}}),
    _tool("issue_refund", "Reembolsa una parte o todo un pedido entregado, en pesos mexicanos (MXN). Más de "
          f"US${LIMITE_USD} ({LIMITE_MXN:.2f} MXN) necesita la aprobación de una persona.",
          {"order_id": _PEDIDO,
           "amount": {"type": "number", "exclusiveMinimum": 0, "maximum": 100000, "description": "Monto en MXN"},
           "reason": {"type": "string", "enum": ["damaged", "wrong_item", "not_as_described", "not_received"]}}),
    _tool("cancel_order", "Cancela un pedido que todavía no se envía. Es irreversible.",
          {"order_id": _PEDIDO,
           "reason": {"type": "string", "enum": ["changed_mind", "ordered_by_mistake", "delivery_too_slow", "other"]}}),
]
POR_NOMBRE = {t["function"]["name"]: t for t in TOOLS}
