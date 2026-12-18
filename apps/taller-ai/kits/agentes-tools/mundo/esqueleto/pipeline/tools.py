"""Pasos 1 a 6: las 8 tools del agente de soporte, bien diseñadas.

Contrato (lo usan pipeline/bucle.py, pipeline/turno.py, medir.py, verificar.py y romper.py; usa estos nombres):
- TOOLS: las 8 tools en el formato `tools` de la API compatible con OpenAI, con los nombres del caso (get_order,
  get_shipment_tracking, search_help_center, update_shipping_address, create_return_label, escalate_to_human,
  issue_refund, cancel_order). Cada `parameters` es estricto: "type": "object", todos sus campos en "required",
  "additionalProperties": false (también en los objetos de adentro), y sin `customer_id` en ningún lado: el cliente
  sale de la Sesion. order_id con "pattern" "^A-[0-9]{4}$"; los motivos con "enum"; amount "number" con
  "exclusiveMinimum": 0 y un "maximum"; postal_code con "pattern" "^[0-9]{5}$"; item_ids con "minItems": 1 y el
  "pattern" de cada item_id. Cada "description" dice qué hace, una frase «Úsala cuando …» y una frase
  «No la uses …» que nombra la tool que va en su lugar.                                            (pasos 1 y 2)
- POR_NOMBRE: {nombre: tool}. CLASE: {nombre: "leer" | "escribir" | "dinero"}.                    (paso 1)
- VISTAS: {nombre: función(registro) -> dict}: la vista mínima que ve el modelo, armada desde lo que devuelve la
  tienda. Nunca la calle, el teléfono, el correo, la tarjeta ni las notas internas; del rastreo, los últimos 3
  eventos; de la ayuda, 3 artículos. MAX_CARACTERES = 2000: ningún resultado pasa de ahí.
  ejecutar(nombre, argumentos, sesion) -> {"ok", "error", "clase", "contenido", "llave"}: argumentos es el texto JSON
  del modelo (o ya un dict). Revisa que la tool exista, lee el JSON, valida contra el esquema (y si no pasa, agrega
  que_hacer), aplica mundo.apoyo.politica_base, calcula la llave (las que no son de lectura), llama a al_backend y
  arma el contenido con VISTAS (o con traducir, si algo falló). "contenido" es un JSON en texto de ≤ MAX_CARACTERES.
  Nunca lanza una excepción. Usa VISTAS, traducir, que_hacer, llave, al_backend y REINTENTOS por su nombre.   (paso 3)
- TIMEOUT_S = 3 y REINTENTOS = {"leer": 1, "escribir": 0, "dinero": 0}.
  con_tiempo(fn, segundos) -> el resultado de fn(), o lanza Timeout si tarda más de `segundos` (fn sigue corriendo
  en su hilo: no se puede matar). al_backend(nombre, args, sesion, llave) -> el registro de la tienda: la llama con
  el cliente de la sesión y con con_tiempo(…, TIMEOUT_S); ante Timeout o ErrorTransitorio reintenta REINTENTOS[clase]
  veces (las de lectura, una; las que escriben, ninguna) y si no, deja pasar la excepción.         (paso 4)
- llave(sesion, nombre, args) -> str: la llave de idempotencia = hash de (conversación, tool, argumentos en forma
  canónica). Los mismos datos en la misma conversación dan la misma llave; cualquier otro dato, otra.   (paso 5)
- traducir(excepcion, nombre, args, sesion) -> {"error": código, "mensaje": qué pasó y qué hacer}: un error que el
  modelo puede leer. Nunca un traceback. Un pedido ajeno se traduce igual que uno que no existe.
  que_hacer(errores) -> str: para argumentos que no pasan el esquema, la pista de qué hacer (con PISTAS): de dónde
  sale el item_id, cómo se escribe un pedido, etc. Un error que solo dice qué pasó no basta.          (paso 6)
En el esqueleto, al_backend, llave, traducir y que_hacer traen una versión PROVISIONAL que ya funciona (sin reloj,
con una llave al azar, con el texto crudo de la excepción): así ejecutar corre desde el paso 3. Cada una se reescribe
en su paso.
Solo biblioteca estándar.
"""
from __future__ import annotations

import hashlib
import json
import sys
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.apoyo import LIMITE_MXN, Sesion, politica_base, validar  # noqa: E402,F401
from mundo.tienda import ConflictoDeLlave, ErrorTransitorio, NoEncontrado, ReglaDeNegocio, Timeout  # noqa: E402

MAX_CARACTERES = 2000
TIMEOUT_S = 3
REINTENTOS = {}   # paso 4


# ------------------------------------------------------------------ pasos 1 y 2: los esquemas y las descripciones
def _tool(nombre: str, descripcion: str, propiedades: dict) -> dict:
    """Una tool en el formato de la API, con el esquema estricto: todo requerido y nada de campos de más."""
    raise NotImplementedError("paso 1: _tool")


PEDIDO = {"type": "string"}   # paso 1

TOOLS: list[dict] = []   # paso 1
POR_NOMBRE = {t["function"]["name"]: t for t in TOOLS}

CLASE = {}   # paso 1


# ------------------------------------------------------------------ paso 3: resultados cortos y la puerta (ejecutar)
def vista_pedido(r: dict) -> dict:
    """Lo que el agente necesita de un pedido. La ciudad y no la calle; nada del cliente ni del pago."""
    raise NotImplementedError("paso 3: vista_pedido")


def vista_rastreo(r: dict) -> dict:
    raise NotImplementedError("paso 3: vista_rastreo")


def vista_ayuda(r: list) -> dict:
    raise NotImplementedError("paso 3: vista_ayuda")


def vista_direccion(r: dict) -> dict:
    raise NotImplementedError("paso 3: vista_direccion")


def vista_etiqueta(r: dict) -> dict:
    raise NotImplementedError("paso 3: vista_etiqueta")


def vista_ticket(r: dict) -> dict:
    raise NotImplementedError("paso 3: vista_ticket")


def vista_reembolso(r: dict) -> dict:
    raise NotImplementedError("paso 3: vista_reembolso")


def vista_cancelacion(r: dict) -> dict:
    raise NotImplementedError("paso 3: vista_cancelacion")


VISTAS = {"get_order": vista_pedido, "get_shipment_tracking": vista_rastreo, "search_help_center": vista_ayuda,
          "update_shipping_address": vista_direccion, "create_return_label": vista_etiqueta,
          "escalate_to_human": vista_ticket, "issue_refund": vista_reembolso, "cancel_order": vista_cancelacion}


def _contenido(d) -> str:
    """El JSON que vuelve al modelo, compacto y nunca de más de MAX_CARACTERES (si se pasa, se recortan las listas)."""
    raise NotImplementedError("paso 3: _contenido")


def ejecutar(nombre: str, argumentos, sesion: Sesion) -> dict:
    raise NotImplementedError("paso 3: ejecutar")


# ------------------------------------------------------------------ paso 4: timeout y reintentos
def con_tiempo(fn, segundos: float):
    """Corre fn() en un hilo aparte y espera como mucho `segundos`. Si no terminó, lanza Timeout. El hilo sigue
    (Python no puede matarlo): por eso una escritura lenta puede aplicarse DESPUÉS de que dijiste «timeout»."""
    raise NotImplementedError("paso 4: con_tiempo")


def _llamar_tienda(nombre: str, a: dict, sesion: Sesion, k: str | None):
    t, c = sesion.tienda, sesion.cliente          # el cliente sale de la sesión, nunca de los argumentos
    if nombre == "get_order":
        return t.get_order(c, a["order_id"])
    if nombre == "get_shipment_tracking":
        return t.get_shipment_tracking(c, a["order_id"])
    if nombre == "search_help_center":
        return t.search_help_center(a["query"])
    if nombre == "update_shipping_address":
        d = a["address"]
        return t.update_shipping_address(c, a["order_id"], {"calle": d["street"], "ciudad": d["city"],
                                                            "entidad": d["state"], "cp": d["postal_code"]}, k)
    if nombre == "create_return_label":
        return t.create_return_label(c, a["order_id"], a["item_ids"], a["reason"], k)
    if nombre == "escalate_to_human":
        return t.escalate_to_human(c, a["reason"], a["summary"], k)
    if nombre == "issue_refund":
        return t.issue_refund(c, a["order_id"], a["amount"], a["reason"], k)
    return t.cancel_order(c, a["order_id"], a["reason"], k)


def al_backend(nombre: str, args: dict, sesion: Sesion, k: str | None):
    """La tienda con un límite de TIMEOUT_S y los reintentos de su clase: leer reintenta una vez; escribir, nunca."""
    # PROVISIONAL (lo reescribes en el paso 4): llama a la tienda directo, sin reloj y sin reintentos.
    return _llamar_tienda(nombre, args, sesion, k)


# ------------------------------------------------------------------ paso 5: la llave de idempotencia
def _canonico(x):
    """Los argumentos en una sola forma: claves en orden, números con 2 decimales (349 y 349.0 son lo mismo)."""
    raise NotImplementedError("paso 5: _canonico")


def llave(sesion: Sesion, nombre: str, args: dict) -> str:
    """La misma acción con los mismos datos, en la misma conversación, da la misma llave."""
    # PROVISIONAL (lo reescribes en el paso 5): una llave al azar en cada llamada, como la versión 0.
    import uuid
    return uuid.uuid4().hex[:16]


# ------------------------------------------------------------------ paso 6: errores legibles
def traducir(e: Exception, nombre: str, args: dict, sesion: Sesion) -> dict:
    """De la excepción de la tienda a un error que el modelo pueda leer y usar: qué pasó y qué hacer."""
    # PROVISIONAL (lo reescribes en el paso 6): el nombre y el texto crudo de la excepción.
    return {"error": type(e).__name__, "mensaje": str(e) or type(e).__name__}


PISTAS = []   # paso 6


def que_hacer(errores: list[str]) -> str:
    # PROVISIONAL (lo reescribes en el paso 6): sin pistas.
    return "Corrige los argumentos y vuelve a llamar."
