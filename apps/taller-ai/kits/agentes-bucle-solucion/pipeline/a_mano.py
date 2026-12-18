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
    lineas = ["# Herramientas", "",
              "Puedes llamar herramientas (tools) para consultar información. Estas son las que hay:", ""]
    for t in tools:
        f = t["function"]
        lineas.append(json.dumps({"name": f["name"], "description": f["description"], "parameters": f["parameters"]},
                                 ensure_ascii=False))
    lineas += ["", "Para llamar una, escribe SOLO esto, un bloque por llamada:",
               "<tool_call>", '{"name": "<nombre>", "arguments": {<argumentos en JSON>}}', "</tool_call>", "",
               "El programa la ejecuta y te devuelve el resultado en el siguiente mensaje. Si no hace falta ninguna "
               "herramienta, contesta normal, sin etiquetas."]
    return "\n".join(lineas)


def extraer(texto: str) -> tuple[list[dict], list[str]]:
    llamadas, errores = [], []
    for i, m in enumerate(BLOQUE.finditer(texto or ""), 1):
        crudo = m.group(1).strip()
        try:
            d = json.loads(crudo)
        except json.JSONDecodeError as e:
            errores.append(f"bloque {i}: JSON roto ({e.msg}, carácter {e.pos}): {crudo[:80]}")
            continue
        if not isinstance(d, dict) or not isinstance(d.get("name"), str):
            errores.append(f"bloque {i}: falta «name»: {crudo[:80]}")
            continue
        args = d.get("arguments", {})
        if isinstance(args, str):                      # algunos modelos mandan los argumentos como cadena
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                pass
        if not isinstance(args, dict):
            errores.append(f"bloque {i}: «arguments» no es un objeto: {crudo[:80]}")
            continue
        llamadas.append({"name": d["name"], "arguments": args})
    # una etiqueta que abre y ya no cierra (el modelo se cortó, o la escribió mal)
    resto = BLOQUE.sub("", texto or "")
    if "<tool_call>" in resto:
        errores.append("una etiqueta <tool_call> abre y no cierra: " + resto[resto.index("<tool_call>"):][:80])
    return llamadas, errores
