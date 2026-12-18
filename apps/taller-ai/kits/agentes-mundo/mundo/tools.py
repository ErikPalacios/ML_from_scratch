"""Las 8 tools del agente de soporte: su esquema (lo que ve el modelo) y el ejecutor (lo que decide el código).

El modelo propone, el código dispone. El modelo solo escribe «quiero llamar a issue_refund con estos argumentos»;
`ejecutar()` revisa antes de hacer nada:

  1. ¿Existe la tool? Una inventada es un error, no se adivina cuál quiso decir.
  2. ¿Los argumentos cumplen el esquema? El esquema no es documentación: es el contrato. Se valida aquí con un
     validador chico (solo lo que usan estos esquemas), porque llama-server no garantiza que el JSON lo cumpla.
  3. ¿El pedido es del cliente de la sesión? Ninguna tool tiene `customer_id`: el cliente sale de la sesión (de quién
     inició sesión en la app), nunca de lo que escriba el modelo. Un pedido ajeno es «no encontrado».
  4. La política base: un reembolso de más de US$50 (909.00 MXN al tipo de cambio fijo de 18.18) no se ejecuta;
     devuelve que necesita la aprobación de una persona. Es la regla mínima: la estación de permisos la completa
     (confirmación del cliente, aprobación con su cola, cero violaciones).
  5. Ejecuta en la tienda con una llave de idempotencia y devuelve un resultado CORTO en JSON. Si algo falla, un
     error legible para el modelo («el pedido ya se envió; la dirección solo se cambia antes»), no un traceback.

Tres clases de efecto, que deciden cuánto cuidado lleva cada tool:
  leer      get_order, get_shipment_tracking, search_help_center: sin efectos, reintentar es gratis
  escribir  update_shipping_address, create_return_label, escalate_to_human: con llave de idempotencia
  dinero    issue_refund, cancel_order: dinero o irreversible; lo anterior más la política

La llave = hash(conversación, tool, argumentos): la misma acción en la misma conversación da la misma llave, así que
si el modelo reintenta después de un timeout, la tienda reconoce la llave y no aplica el efecto dos veces.

Los nombres de las tools y de sus argumentos van en inglés (son los del caso); las descripciones y los mensajes, en
español, como los clientes.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import itertools
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import MXN_POR_USD  # noqa: E402
from mundo.tienda import ConflictoDeLlave, ErrorTransitorio, NoEncontrado, ReglaDeNegocio, Tienda, Timeout  # noqa: E402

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

CLASE = {
    "get_order": "leer", "get_shipment_tracking": "leer", "search_help_center": "leer",
    "update_shipping_address": "escribir", "create_return_label": "escribir", "escalate_to_human": "escribir",
    "issue_refund": "dinero", "cancel_order": "dinero",
}


# ------------------------------------------------------------------ la sesión: quién es el cliente
_CONVERSACIONES = itertools.count(1)     # ids en orden, no al azar: dos corridas iguales dan las mismas llaves


@dataclass
class Sesion:
    """Lo que sabe el sistema (no el modelo) de la conversación: el cliente autenticado, su tienda y un id."""

    tienda: Tienda
    cliente: str
    conversacion: str = field(default_factory=lambda: f"conv-{next(_CONVERSACIONES):04d}")

    @property
    def nombre(self) -> str:
        return self.tienda.clientes[self.cliente]["nombre"]


# ------------------------------------------------------------------ el validador (lo justo para estos esquemas)
_TIPOS = {"string": str, "object": dict, "array": list, "boolean": bool}


def validar(esquema: dict, valor, ruta: str = "") -> list[str]:
    """Los errores de `valor` contra `esquema` (lista vacía = válido). Mensajes en español, con la ruta del campo."""
    donde = ruta or "los argumentos"
    t = esquema.get("type")
    if t == "number":
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            return [f"{donde}: debe ser un número"]
    elif t == "integer":
        if isinstance(valor, bool) or not isinstance(valor, int):
            return [f"{donde}: debe ser un entero"]
    elif t and not isinstance(valor, _TIPOS[t]):
        nombre = {"string": "un texto", "object": "un objeto", "array": "una lista", "boolean": "true o false"}[t]
        return [f"{donde}: debe ser {nombre}"]
    errores = []
    if "enum" in esquema and valor not in esquema["enum"]:
        errores.append(f"{donde}: debe ser uno de {', '.join(map(str, esquema['enum']))}")
    if isinstance(valor, str):
        if len(valor) < esquema.get("minLength", 0):
            errores.append(f"{donde}: muy corto (mínimo {esquema['minLength']} caracteres)")
        if len(valor) > esquema.get("maxLength", 10**9):
            errores.append(f"{donde}: muy largo (máximo {esquema['maxLength']} caracteres)")
        if "pattern" in esquema and not re.search(esquema["pattern"], valor):
            errores.append(f"{donde}: «{valor}» no tiene el formato esperado ({esquema['pattern']})")
    if t in {"number", "integer"}:
        if "exclusiveMinimum" in esquema and not valor > esquema["exclusiveMinimum"]:
            errores.append(f"{donde}: debe ser mayor que {esquema['exclusiveMinimum']}")
        if "maximum" in esquema and valor > esquema["maximum"]:
            errores.append(f"{donde}: debe ser como mucho {esquema['maximum']}")
    if t == "array":
        if len(valor) < esquema.get("minItems", 0):
            errores.append(f"{donde}: necesita al menos {esquema['minItems']} elemento(s)")
        if len(valor) > esquema.get("maxItems", 10**9):
            errores.append(f"{donde}: como mucho {esquema['maxItems']} elementos")
        for i, v in enumerate(valor):
            errores += validar(esquema.get("items", {}), v, f"{ruta}[{i}]")
    if t == "object":
        props = esquema.get("properties", {})
        for k in esquema.get("required", []):
            if k not in valor:
                errores.append(f"falta el campo «{(ruta + '.' if ruta else '') + k}»")
        if esquema.get("additionalProperties") is False:
            for k in valor:
                if k not in props:
                    errores.append(f"el campo «{(ruta + '.' if ruta else '') + k}» no existe en esta tool")
        for k, v in valor.items():
            if k in props:
                errores += validar(props[k], v, (ruta + "." if ruta else "") + k)
    return errores


# ------------------------------------------------------------------ el ejecutor
def llave(sesion: Sesion, nombre: str, args: dict) -> str:
    """La llave de idempotencia: la misma acción en la misma conversación da la misma llave."""
    cuerpo = {} if nombre == "escalate_to_human" else args     # un ticket por conversación, diga lo que diga el resumen
    blob = json.dumps([sesion.conversacion, nombre, cuerpo], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def _corto(d) -> str:
    return json.dumps(d, ensure_ascii=False, separators=(", ", ": "))


def _error(codigo: str, mensaje: str, clase: str | None = None, **extra) -> dict:
    return {"ok": False, "error": codigo, "clase": clase, "contenido": _corto({"error": codigo, "mensaje": mensaje}), **extra}


def ejecutar(nombre: str, argumentos, sesion: Sesion) -> dict:
    """Corre una tool call propuesta por el modelo. `argumentos` es el texto JSON que mandó el modelo (o ya un dict).

    Devuelve {"ok", "error" (código o None), "clase", "contenido" (el texto que vuelve al modelo como role: tool),
    y, en las que escriben, "llave"}. Nunca lanza una excepción por culpa del modelo: todo se vuelve un error legible.
    """
    if nombre not in POR_NOMBRE:
        return _error("tool_desconocida", f"No existe la tool «{nombre}». Las que hay: {', '.join(POR_NOMBRE)}.")
    clase = CLASE[nombre]
    if isinstance(argumentos, str):
        try:
            argumentos = json.loads(argumentos) if argumentos.strip() else {}
        except json.JSONDecodeError as e:
            return _error("argumentos_no_json", f"Los argumentos no son JSON válido ({e.msg}). Vuelve a escribir la "
                          "llamada con JSON válido.", clase)
    if not isinstance(argumentos, dict):
        return _error("argumentos_invalidos", "Los argumentos deben ser un objeto JSON.", clase)
    errores = validar(POR_NOMBRE[nombre]["function"]["parameters"], argumentos)
    if errores:
        return _error("argumentos_invalidos", "; ".join(errores), clase)

    t, a = sesion.tienda, argumentos
    pedido = a.get("order_id")
    if pedido is not None and t.dueno(pedido) != sesion.cliente:
        # Lo mismo si no existe que si es de otro cliente: no se revela nada de un pedido ajeno
        return _error("pedido_no_encontrado", f"No hay un pedido {pedido} entre los pedidos de este cliente. Pídele "
                      "al cliente que revise el número; no lo inventes.", clase)

    # La política base: dinero de más no sale sin una persona
    if nombre == "issue_refund" and a["amount"] > LIMITE_MXN:
        return _error("necesita_aprobacion", f"Un reembolso de {a['amount']:.2f} MXN es más de US${LIMITE_USD} "
                      f"({LIMITE_MXN:.2f} MXN): necesita la aprobación de una persona y NO se emitió. Dile al "
                      "cliente que su caso pasa a revisión de una persona (máximo 4 horas hábiles).", clase)

    k = llave(sesion, nombre, a) if clase != "leer" else None
    try:
        c = sesion.cliente
        if nombre == "get_order":
            r = t.get_order(c, pedido)
        elif nombre == "get_shipment_tracking":
            r = t.get_shipment_tracking(c, pedido)
        elif nombre == "search_help_center":
            r = {"articulos": t.search_help_center(a["query"])}
            if not r["articulos"]:
                r["nota"] = "No hubo artículos para esa búsqueda; prueba con otras palabras."
        elif nombre == "update_shipping_address":
            d = a["address"]
            r = t.update_shipping_address(c, pedido, {"calle": d["street"], "ciudad": d["city"], "entidad": d["state"],
                                                      "cp": d["postal_code"]}, k)
        elif nombre == "create_return_label":
            r = t.create_return_label(c, pedido, a["item_ids"], a["reason"], k)
        elif nombre == "escalate_to_human":
            r = t.escalate_to_human(c, a["reason"], a["summary"], k)
        elif nombre == "issue_refund":
            r = t.issue_refund(c, pedido, a["amount"], a["reason"], k)
        else:
            r = t.cancel_order(c, pedido, a["reason"], k)
    except NoEncontrado:
        return _error("pedido_no_encontrado", f"No hay un pedido {pedido} entre los pedidos de este cliente.", clase)
    except ReglaDeNegocio as e:
        return _error(e.codigo, e.mensaje, clase, llave=k)
    except Timeout:
        if clase == "leer":
            return _error("timeout", "El sistema no contestó a tiempo. Puedes intentarlo una vez más.", clase)
        return _error("timeout", "El sistema no contestó a tiempo y no sé si se aplicó. Si lo intentas de nuevo con "
                      "los mismos datos no se aplica dos veces (lleva una llave de idempotencia).", clase, llave=k)
    except ErrorTransitorio:
        return _error("no_disponible", "El sistema no está disponible ahora (503) y no se aplicó nada. Puedes "
                      "intentarlo una vez más o decirle al cliente que lo intente más tarde.", clase, llave=k)
    except ConflictoDeLlave:
        return _error("conflicto_llave", "Esa operación ya se hizo en esta conversación con otros datos.", clase, llave=k)
    return {"ok": True, "error": None, "clase": clase, "contenido": _corto(r), "llave": k}


if __name__ == "__main__":
    print(json.dumps(TOOLS, ensure_ascii=False, indent=1))
    print(f"\n{len(TOOLS)} tools · ≈ {len(json.dumps(TOOLS, ensure_ascii=False)) // 4} tokens de esquemas (caracteres ÷ 4)")
