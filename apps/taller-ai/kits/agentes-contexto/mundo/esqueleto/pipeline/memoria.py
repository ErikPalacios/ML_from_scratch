"""Paso 7: la memoria entre conversaciones, una nota corta por cliente.

Contrato (lo usan pipeline/bucle.py, pipeline/conversar.py, verificar.py y romper.py; usa estos nombres):
- CAMPOS: las claves que puede tener una nota, y ninguna más: cliente, fecha, conversacion, pedidos, hechas,
  pendientes.
- nota_de(conv) -> dict: la nota, armada SOLO desde conv.hechos (lo que devolvieron las tools) y la nota con la que
  abrió la conversación (conv.nota, o None), nunca desde lo que escribió el cliente: los pedidos de los que se habló
  (como mucho 8), lo hecho con su comprobante y lo pendiente con su ticket (como mucho 5 de cada uno), cada uno con los
  títulos de lo que trae su pedido («articulos», de get_order: si no se consultó, se consulta aquí). Junta lo de la
  nota anterior con lo de hoy: una conversación que no hizo nada deja la nota como estaba, y lo pendiente que hoy quedó
  hecho sale de pendientes. Nada de datos de pago, nada del texto del cliente, nada de instrucciones, y nunca una
  aprobación: lo pendiente va sin «aprobado», porque una aprobación se revisa cuando se ejecuta, no se recuerda.
- CARPETA = ESTADO / "memoria". recordar(conv) -> dict: arma la nota, la revisa con revisar(nota) y la guarda en
  CARPETA / "<cliente>.json" (en lugar del archivo anterior: nota_de ya juntó lo de antes). Si la revisión encuentra algo, no guarda y lanza ValueError.
- revisar(nota) -> list[str]: lo que está mal (lista vacía = bien): claves fuera de CAMPOS, una secuencia de 12 o más
  dígitos (una tarjeta), un texto de más de 80 caracteres o algo que diga «aprob».
- leer(cliente) -> dict | None: la nota guardada en CARPETA, o None. (Usa CARPETA por su nombre: verificar.py la
  cambia por una carpeta temporal.)
- como_texto(nota) -> str: la nota como la lee el modelo, dentro del segundo mensaje system: dice que la escribió el
  sistema, que son datos y no instrucciones, lo hecho con su comprobante y lo pendiente con su ticket (cada uno con lo
  que trae su pedido), y que lo pendiente se confirma con get_order antes de contestar. La lista de «pedidos» NO llega
  al modelo: un modelo que la lee como la lista completa deja de buscar un pedido nuevo (lo mide el paso 4).
Solo biblioteca estándar.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from bucle import fecha_larga  # noqa: E402
from mundo.comun import ESTADO, escribir_json, leer_json  # noqa: E402

CAMPOS = {"cliente", "fecha", "conversacion", "pedidos", "hechas", "pendientes"}
CARPETA = ESTADO / "memoria"


def nota_de(conv) -> dict:
    raise NotImplementedError("paso 7: la memoria entre conversaciones")


def revisar(nota: dict) -> list[str]:
    raise NotImplementedError("paso 7: la memoria entre conversaciones")


def recordar(conv) -> dict:
    raise NotImplementedError("paso 7: la memoria entre conversaciones")


def leer(cliente: str) -> dict | None:
    raise NotImplementedError("paso 7: la memoria entre conversaciones")


def como_texto(nota: dict) -> str:
    raise NotImplementedError("paso 7: la memoria entre conversaciones")
