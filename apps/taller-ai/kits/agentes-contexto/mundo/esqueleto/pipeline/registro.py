"""Paso 6: el registro de pasos (step log) en SQLite, para reanudar una conversación sin repetir efectos.

Contrato (lo usan pipeline/bucle.py, pipeline/conversar.py, medir.py, verificar.py y romper.py; usa estos nombres):
- Registro(ruta=ESTADO / "registro.sqlite"): .db es la conexión (sqlite3), con journal_mode=WAL,
  synchronous=FULL y fullfsync=ON (solo cambia algo en macOS: ahí FULL no basta para que el disco lo escriba). Dos
  tablas: conversaciones (id, cliente, modo, turno, mensajes y hechos en JSON, actualizada) y pasos (id, conversacion,
  turno, tool, argumentos, llave, llamada_id, estado "pendiente" | "hecho", resultado, empezo, termino). Las crea
  si no existen.
  .nuevo_id() -> str: el id de la próxima conversación («conv-0001», «conv-0002»…), contado en la base: dos procesos
  no repiten id.
  .guardar(conv): escribe el escritorio, los hechos y el turno de la conversación (reemplaza lo anterior).
  .antes(conv, llamada, llave) -> int: en UNA transacción, guarda el escritorio y anota el paso como «pendiente» con
  su llave de idempotencia, ANTES de ejecutar (write-ahead). Devuelve el id del paso.
  .despues(paso_id, resultado): lo marca «hecho» con el resultado (lo que devolvió tools.ejecutar).
  .pendientes(conversacion) -> list[dict] y .cargar(conversacion) -> dict | None: lo que quedó a medias y la
  conversación guardada.
- ejecutar_registrado(conv, llamada) -> dict: como bucle.ejecutar, pero una tool que escribe (CLASE "escribir" o
  "dinero") pasa por antes → ejecutar → despues, con la llave que calcula tools.llave para esta sesión. Las de
  lectura se ejecutan directo.
- reanudar(reg, conversacion, tienda, cfg) -> Conversacion: reconstruye la conversación desde el registro con la
  MISMA sesión (el mismo id de conversación, y por eso las mismas llaves), el escritorio y los hechos guardados. Para
  cada tool call que quedó sin resultado: si tiene un paso pendiente, primero pregunta a la tienda
  (tienda.consultar(llave)); si ya se aplicó, usa ese resultado sin volver a ejecutar; si no, la ejecuta con la misma
  llave. Agrega cada resultado al escritorio, lo anota en los hechos y marca el paso. Después, bucle.correr_turno(
  conv, None) sigue el turno.
Solo biblioteca estándar.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from bucle import Conversacion, argumentos_de, ejecutar, llamada_pendiente, tu  # noqa: E402
from mundo.apoyo import Sesion  # noqa: E402
from mundo.comun import ESTADO  # noqa: E402


def ahora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Registro:
    def __init__(self, ruta: Path = ESTADO / "registro.sqlite"):
        raise NotImplementedError("paso 6: el registro de pasos")

    def nuevo_id(self) -> str:
        raise NotImplementedError("paso 6: el registro de pasos")

    def guardar(self, conv: Conversacion) -> None:
        raise NotImplementedError("paso 6: el registro de pasos")

    def antes(self, conv: Conversacion, llamada: dict, llave: str | None) -> int:
        raise NotImplementedError("paso 6: el registro de pasos")

    def despues(self, paso_id: int, resultado: dict) -> None:
        raise NotImplementedError("paso 6: el registro de pasos")

    def pendientes(self, conversacion: str) -> list[dict]:
        raise NotImplementedError("paso 6: el registro de pasos")

    def cargar(self, conversacion: str) -> dict | None:
        raise NotImplementedError("paso 6: el registro de pasos")

    def cerrar(self) -> None:
        raise NotImplementedError("paso 6: el registro de pasos")


def ejecutar_registrado(conv: Conversacion, llamada: dict) -> dict:
    raise NotImplementedError("paso 6: el registro de pasos")


def reanudar(reg: Registro, conversacion: str, tienda, cfg) -> Conversacion:
    raise NotImplementedError("paso 6: el registro de pasos")
