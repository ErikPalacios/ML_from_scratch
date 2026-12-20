"""Paso 7: el registro de las tool calls. Quién (con seudónimo), qué tool, qué expediente y cuánto devolvió; sin texto.

Lo escribe el servidor MCP (pipeline/servidor_mcp.py llama a anotar en cada tool call): es el único lugar donde se
sabe a la vez quién pregunta (del token) y qué expediente tocó. Sirve para contestar «¿quién leyó el expediente
EXP-0412 en marzo?» sin guardar lo que se leyó ni lo que se preguntó: la pregunta, el resultado y la consulta son texto
de expedientes y no se guardan. Se guarda 90 días.

Contrato (lo usan pipeline/servidor_mcp.py, verificar.py, romper.py; usa estos nombres):
- REGISTRO = mundo.comun.REGISTRO (.taller/registro.jsonl). DIAS = 90. CAMPOS = ("ts", "quien", "tool",
  "expedientes", "tokens", "sesion"): una línea JSON por llamada, con esos campos y ninguno más.
- seudonimo(oid) -> str: "p-" + los primeros 12 hex de HMAC-SHA256(sal, oid). La sal vive en .taller/registro.sal
  (se crea sola, 32 bytes al azar, permisos 600) y no está en el registro: con el registro solo, no se sabe quién es;
  con la sal y el directorio, quien audita sí puede saberlo.
- anotar(oid, tool, expedientes, tokens, sesion="", args=None, ahora=None) -> dict: agrega la línea y la devuelve.
  expedientes: lista de ids que la tool devolvió; tokens: cuántos devolvió; sesion: el id de la tarea (o ""); args:
  los argumentos de la tool tal como llegaron (la consulta puede traer datos del cliente: de args NO se guarda nada;
  el expediente ya va en expedientes, y solo si la persona podía verlo).
- purgar(ahora=None) -> int: borra las líneas de más de DIAS días y dice cuántas borró.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import REGISTRO, TALLER  # noqa: E402

DIAS = 90
CAMPOS = ("ts", "quien", "tool", "expedientes", "tokens", "sesion")
SAL = TALLER / "registro.sal"


def _sal() -> bytes:
    if not SAL.exists():
        TALLER.mkdir(exist_ok=True)
        SAL.write_text(secrets.token_hex(32))
        SAL.chmod(0o600)
    return bytes.fromhex(SAL.read_text().strip())


# --- el registro
def seudonimo(oid: str) -> str:
    raise NotImplementedError("paso 7: seudonimo")


def anotar(oid: str, tool: str, expedientes: list[str], tokens: int, sesion: str = "", args: dict | None = None,
           ahora: float | None = None) -> dict:
    raise NotImplementedError("paso 7: anotar (mientras no esté, el servidor no anota nada)")


def purgar(ahora: float | None = None) -> int:
    raise NotImplementedError("paso 7: purgar")
# --- fin del registro
