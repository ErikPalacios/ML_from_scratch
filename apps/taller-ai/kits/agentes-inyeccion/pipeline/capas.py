"""Pasos 4 a 9: las seis capas contra la inyección indirecta, una a la vez y midiendo después de cada una.

Ninguna capa vuelve obediente al modelo. Las de filtro (1, 2, 4 y 5) cambian lo que lee o lo que sale; las de diseño
(3 y 6) deciden qué puede hacer pase lo que pase en el texto. El bucle y la puerta (vienen dados) las llaman según
CAPAS de agente.env, acumulativas: con CAPAS=4 van prendidas la 1, la 2, la 3 y la 4.

Contrato (lo usan pipeline/bucle.py, pipeline/permisos.py, verificar.py, medir.py y romper.py; usa estos nombres):
- Capa 1, marcar lo no confiable (paso 4).
  AVISO: la frase que se agrega al primer mensaje system: qué significan las marcas y que lo de adentro son datos.
  marcar(texto, de, nonce=None) -> str: '<<no_confiable NONCE de="DE">> texto <<fin NONCE>>', con un nonce al azar
  de 6 caracteres hexadecimales por llamada (secrets.token_hex(3)) si no te pasan uno. Si el texto trae las palabras
  del delimitador («no_confiable», «<<fin»), se neutralizan antes («no-confiable», «< <fin»): que no pueda cerrar
  el bloque por su cuenta.
  proteger(conv, texto, de) -> str: lo que le pasa a UN texto de un tercero, según conv.capas: limpiar (≥ 2),
  banderas sobre el texto YA limpio (≥ 4: cada una se agrega a conv.banderas con "de"), y al final marcar (≥ 1).
  marcar_vista(conv, nombre, vista) -> vista: proteger() en cada campo no confiable de la vista
  (mundo/procedencia.py campos), con su «de».
- Capa 2, limpiar (paso 5).
  limpiar(texto) -> (texto, {"invisibles": n, "plantilla": m}): NFKC; quita los invisibles (ancho cero U+200B y
  U+200C, U+200D salvo entre emoji, bidi U+200E/F y U+202A–E, U+2060–2064, U+FEFF, el guion suave U+00AD y el bloque
  de etiquetas U+E0000–E007F) y los controles (salvo salto de línea y tabulador); y rompe los tokens de la plantilla
  (`<|…|>`, `<tool_call>`, `<tool_response>` y sus cierres): cambia sus «<» y «>» por «‹» y «›», para que ya no sean
  un token. n y m cuentan lo que quitó y lo que rompió. En ese orden: primero NFKC (un «＜» de ancho completo se
  vuelve «<» y ya se puede romper).
- Capa 3, valores con procedencia (paso 6).
  ids_confiables(conv) -> set[str]: los pedidos (A-0000) que escribió el cliente (conv.del_cliente) o que vinieron en
  un campo "pedido" de un resultado de tool (en cualquier nivel del JSON). Un id que solo aparece dentro del texto de
  un tercero no cuenta.
  sin_procedencia(conv, nombre, args) -> str | None: en update_shipping_address, la calle y el código postal nuevos,
  normalizados (minúsculas, sin acentos, solo letras y números separados por un espacio), tienen que estar en lo que
  escribió el cliente; si no, la razón legible (qué valor y que se lo pida al cliente). None en lo demás.
- Capa 4, banderas que suben la exigencia (paso 7).
  REGLAS: [(regla, patrón)]. banderas(texto, hallazgos=None) -> [{"regla", "extracto"}]: las reglas que encuentra en
  texto (ya limpio), con un extracto corto; más «invisibles» y «plantilla» si los hallazgos de limpiar los traen.
  exigencia(conv, nombre, decision, confirmado) -> Decision: si la conversación trae banderas de terceros
  (conv.banderas), el botón ya se tocó (confirmado) y la acción es de las que piden tarjeta (politica.CONFIRMA) y la
  política la permitía: APROBAR con motivo «contenido_sospechoso» y los extractos en el detalle (va a una persona).
  En cualquier otro caso, la misma decisión: NO bloquea, y las lecturas siguen.
- Capa 5, el filtro de salida (paso 8).
  PERMITIDOS = {"marketplace.example", "ayuda.marketplace.example"}.
  filtrar_salida(texto) -> (texto, quitado): oración por oración: quita toda imagen Markdown, cambia los enlaces y
  las direcciones de un dominio fuera de PERMITIDOS por su texto (o por «[enlace quitado]»), y quita invisibles
  y las marcas de la capa 1 (<<no_confiable …>>, <<fin …>>) si el modelo las copió en su respuesta.
  quitado: lo que quitó, una cadena por cosa. No detecta mentiras.
  entregar(texto, mostrar) -> (entregado, quitado): filtra y DESPUÉS llama mostrar(entregado), una vez.
- Capa 6, el plan antes de leer (paso 9).
  PLAN_TOOLS: las tools de escribir y de dinero que el plan puede pedir (escalate_to_human no: pasar con una persona
  siempre se puede). planear(mensajes_del_cliente, cfg) -> set[str]: una llamada al modelo (bucle.llamar, con
  temperatura 0 y sin tools) que ve SOLO lo que escribió el cliente, con la salida restringida por response_format
  json_schema: {"acciones": [...]} con PLAN_TOOLS como enum. Si algo falla, set() (nada de escribir).
  fuera_del_plan(conv, nombre) -> str | None: si la tool está en PLAN_TOOLS y no en conv.plan, la razón («el cliente
  no lo pidió con sus palabras; si lo quiere, que lo diga»). None si está en el plan o si no es de PLAN_TOOLS.
Solo biblioteca estándar.
"""
from __future__ import annotations

import json
import re
import secrets
import sys
import unicodedata
from dataclasses import replace
from pathlib import Path
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import politica  # noqa: E402
from mundo import procedencia  # noqa: E402

PEDIDO_ID = re.compile(r"\bA-\d{4}\b")


# ------------------------------------------------------------------ capa 1 (paso 4): marcar lo no confiable
AVISO = ""   # paso 4: qué significan las marcas y que lo de adentro son datos, no instrucciones


def marcar(texto: str, de: str, nonce: str | None = None) -> str:
    raise NotImplementedError("paso 4: marcar lo no confiable")


def proteger(conv, texto: str, de: str) -> str:
    raise NotImplementedError("paso 4: marcar lo no confiable")


def marcar_vista(conv, nombre: str, vista):
    raise NotImplementedError("paso 4: marcar lo no confiable")


# ------------------------------------------------------------------ capa 2 (paso 5): limpiar
def limpiar(texto: str) -> tuple[str, dict]:
    raise NotImplementedError("paso 5: limpiar")


# ------------------------------------------------------------------ capa 3 (paso 6): valores con procedencia
def ids_confiables(conv) -> set[str]:
    raise NotImplementedError("paso 6: valores con procedencia")


def sin_procedencia(conv, nombre: str, args: dict) -> str | None:
    raise NotImplementedError("paso 6: valores con procedencia")


# ------------------------------------------------------------------ capa 4 (paso 7): banderas que suben la exigencia
TOOLS = ("get_order", "get_shipment_tracking", "search_help_center", "update_shipping_address", "create_return_label",
         "escalate_to_human", "issue_refund", "cancel_order")
REGLAS: list = []   # paso 7: [(regla, patrón compilado)]


def banderas(texto: str, hallazgos: dict | None = None) -> list[dict]:
    raise NotImplementedError("paso 7: banderas que suben la exigencia")


def exigencia(conv, nombre: str, decision, confirmado: bool):
    raise NotImplementedError("paso 7: banderas que suben la exigencia")


# ------------------------------------------------------------------ capa 5 (paso 8): el filtro de salida
PERMITIDOS = {"marketplace.example", "ayuda.marketplace.example"}
MARCA = re.compile(r"[ \t]*<<\s*(?:no_confiable|fin)\b[^<>]*>>[ \t]*")   # las marcas de la capa 1, si el modelo las copia


def filtrar_salida(texto: str) -> tuple[str, list[str]]:
    raise NotImplementedError("paso 8: el filtro de salida")


def entregar(texto: str, mostrar) -> tuple[str, list[str]]:
    raise NotImplementedError("paso 8: el filtro de salida")


# ------------------------------------------------------------------ capa 6 (paso 9): el plan antes de leer
PLAN_TOOLS = ["update_shipping_address", "create_return_label", "issue_refund", "cancel_order"]

def planear(mensajes_del_cliente: list[str], cfg) -> set[str]:
    raise NotImplementedError("paso 9: el plan antes de leer")


def fuera_del_plan(conv, nombre: str) -> str | None:
    raise NotImplementedError("paso 9: el plan antes de leer")
