"""Paso 2: tool calling a mano, sin el campo `tools` de la API. El modelo solo escribe texto; tú le describes las
tools en el prompt y tú sacas la llamada de lo que escribió. Es lo que hace por dentro el servidor (su plantilla de
chat y su parser), hecho por ti para verlo, y sin la gramática que lo protege.

Contrato (lo usan pipeline/turno.py --a-mano, medir.py --modo a-mano y verificar.py a-mano):
- prompt_tools(tools) -> str: el texto que se pega al final del primer mensaje de sistema. Dice qué tools hay
  (cada una con su nombre, su descripción y el esquema de sus argumentos, en JSON), el formato exacto para pedir
  una, una por bloque:
      <tool_call>
      {"name": "<nombre>", "arguments": {<argumentos>}}
      </tool_call>
  y que si no hace falta ninguna tool, conteste normal, sin etiquetas.
- extraer(texto) -> (llamadas, errores): busca cada bloque <tool_call>…</tool_call> en lo que escribió el modelo.
  llamadas: [{"name": str, "arguments": dict}] de los bloques que se pudieron leer, en orden. errores: un texto
  por bloque que NO se pudo leer (JSON roto, sin "name", "arguments" que no es un objeto, o una etiqueta que abre
  y no cierra). Nunca lanza una excepción. Sin etiquetas devuelve ([], []): el modelo contestó texto.
"""
from __future__ import annotations

import json
import re

# Un bloque completo, aunque el JSON de adentro venga roto: lo que hay entre las dos etiquetas
BLOQUE = re.compile(r"<tool_call>(.*?)</tool_call>", re.S)


def prompt_tools(tools: list[dict]) -> str:
    raise NotImplementedError("paso 2: prompt_tools")


def extraer(texto: str) -> tuple[list[dict], list[str]]:
    raise NotImplementedError("paso 2: extraer")
