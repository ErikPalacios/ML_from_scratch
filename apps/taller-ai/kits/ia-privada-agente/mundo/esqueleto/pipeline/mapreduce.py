"""Paso 6: la tarea grande (las penalizaciones de los 12 contratos de un cliente) como map-reduce, no como agente.

Un agente que hace esa tarea arrastra todo lo que leyó en cada llamada: 12 búsquedas y 12 lecturas son ≈ 25
llamadas, cada una con todo lo anterior adentro (en la lección, ≈ 193,000 tokens; y antes de eso, no cabe en 8,192).
Aquí el CÓDIGO hace el recorrido, no el modelo:
  map:    por cada contrato, el código busca su cláusula con TU servidor MCP (con el token de la persona: la ACL
          sigue mandando) y le pide al modelo, en una llamada NUEVA y sin historia, solo las cifras de ese extracto;
  reduce: una llamada final arma la tabla con las 12 filas cortas.
Cada llamada lleva lo suyo y nada más: ≈ 1,500 tokens el map y ≈ 1,700 el reduce (en la lección, 19,700 en total).

Contrato (lo usan pipeline/medir.py, verificar.py; usa estos nombres):
- MAPA = el mensaje de sistema del map; REDUCE = el del reduce (los dos, cortos y sin tools).
- mapear(exp, cliente, mcp, llamar) -> dict {"expediente", "pagina", "pct_dia", "tope"} (cifras como texto, o None
  si el modelo no las encontró): busca con mcp.llamar("buscar_expedientes", …) las líneas de ESE expediente y hace
  UNA llamada llamar(mensajes) -> (texto, usage) con solo esas líneas.
- reducir(filas, llamar) -> str: la tabla Markdown (Expediente | Página | % por día | Tope), de una llamada.
- doce(token, expedientes, cliente, llamar=None) -> dict {"tabla", "filas", "llamadas", "tokens_entrada",
  "tokens_salida", "segundos", "prompts"}: todo junto; llamar por omisión = el gateway con el nombre «agente», la clave
  de agente de la persona y un id de sesión para toda la tarea.
"""
from __future__ import annotations

import json
import re
import sys
import time
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import agente  # noqa: E402
from cliente_mcp import Conexion  # noqa: E402
from mundo import emisor  # noqa: E402
from mundo.comun import peticion  # noqa: E402

# --- map-reduce
MAPA = ""
REDUCE = ""


def mapear(exp: str, cliente: str, mcp: Conexion, llamar) -> dict:
    raise NotImplementedError("paso 6: mapear (una llamada sin historia por contrato)")


def reducir(filas: list[dict], llamar) -> str:
    raise NotImplementedError("paso 6: reducir (una llamada que arma la tabla)")


def doce(token: str, expedientes: list[str], cliente: str, llamar=None) -> dict:
    raise NotImplementedError("paso 6: doce (map de cada contrato + reduce, contando llamadas y tokens)")
# --- fin de map-reduce
