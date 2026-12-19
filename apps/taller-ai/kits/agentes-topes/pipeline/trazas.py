"""Las trazas y el registro de auditoría del agente. Lo escribes tú.

Una TRAZA (trace) es el recibo detallado de un turno: cuánto tardó cada parte, en qué orden y cuánto cobró el
servidor. Se arma con TRAMOS (spans): uno por el turno, uno por cada llamada al modelo y uno por cada tool call.
El REGISTRO de auditoría (audit log) es otra cosa: una línea por turno que dice quién hizo qué y con qué resultado,
para poder responder después «¿el agente reembolsó esto?». Ninguno de los dos lleva texto: ni lo que escribió el
cliente, ni lo que contestó el modelo, ni los argumentos de las tools (traen pedidos, direcciones, motivos).

pipeline/bucle.py (viene dado) llama al terminar cada turno:
  conv.trazas.append(de_turno(conv, t))       una carga OTLP/JSON: {"resourceSpans": [...]}
  conv.registro.append(registro(conv, t))     un dict: una línea del registro

Contrato (lo usan pipeline/bucle.py, medir.py, verificar.py y romper.py; usa estos nombres):
- CONVENCION: la versión de las convenciones semánticas de GenAI de OpenTelemetry que sigues, fija:
  "semantic-conventions-genai v0.1.0 (2026-11-21), en desarrollo". PROVEEDOR = "llama.cpp" (valor propio: la lista
  del estándar no trae uno para llama.cpp). AGENTE = "soporte".
- de_turno(conv, t) -> {"resourceSpans": [{"resource": …, "scopeSpans": [{"scope": …, "spans": [...]}]}]}
  Una traza por CONVERSACIÓN: el traceId sale de conv (el mismo en todos sus turnos); cada turno es un tramo
  «invoke_agent soporte» (kind INTERNAL: el agente corre dentro de tu mismo programa) y adentro, en orden, un tramo «chat {modelo}» por llamada al modelo (también la del plan) y
  uno «execute_tool {tool}» por tool call. Cada tramo: traceId (32 hex), spanId (16 hex), parentSpanId (el del turno;
  el del turno no lleva), name, kind (1 INTERNAL, 3 CLIENT), startTimeUnixNano y endTimeUnixNano (texto decimal),
  attributes [{"key", "value": {"stringValue" | "intValue" (texto) | "doubleValue" | "boolValue" | "arrayValue"}}],
  status {"code": 0 sin poner, 2 error}. Atributos:
    chat:          gen_ai.operation.name = chat, gen_ai.provider.name, gen_ai.request.model, gen_ai.request.max_tokens,
                   gen_ai.request.temperature, gen_ai.response.finish_reasons, gen_ai.usage.input_tokens (incluye los
                   de caché), gen_ai.usage.output_tokens, gen_ai.usage.cache_read.input_tokens (si no es cero),
                   gen_ai.conversation.id; los propios del kit: app.llamada.uso ("agente" | "plan").
    execute_tool:  gen_ai.operation.name = execute_tool, gen_ai.tool.name, gen_ai.tool.type = function,
                   gen_ai.tool.call.id (si el modelo lo dio), error.type (si falló), gen_ai.conversation.id;
                   propios: app.puerta.veredicto.
    invoke_agent:  gen_ai.operation.name = invoke_agent, gen_ai.agent.name, gen_ai.conversation.id; propios:
                   app.turno.numero, app.turno.fin, app.tope (si se tocó uno), app.turno.primera_s.
  Nada de gen_ai.input.messages, gen_ai.output.messages, gen_ai.system_instructions ni gen_ai.tool.call.arguments
  / .result: en el estándar son opt-in (apagados si nadie los pide), y aquí nadie los pide.        (paso 6)
- seudonimo(valor, sal) -> "s-" + 12 hex del HMAC-SHA256: el mismo valor con la misma sal da el mismo seudónimo;
  sin la sal no se puede volver al valor.
- registro(conv, t) -> {"ts" (ISO con zona), "conversacion" (seudónimo), "cliente" (seudónimo), "turno", "fin",
  "tope", "acciones": [{"tool", "veredicto", "ok", "por"}] (las que no son de lectura, del modelo o del botón), "llamadas", "tokens_entrada",
  "tokens_salida", "segundos", "retener_hasta" (fecha ISO: hoy + RETENCION_DIAS)}. Sin texto, sin pedidos, sin
  montos con nombre. RETENCION_DIAS = 30.
- purgar(lineas, hoy) -> las que todavía no vencen (retener_hasta >= hoy).                          (paso 7)
Solo biblioteca estándar.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))


# ------------------------------------------------------------------ paso 6: la traza del turno
def de_turno(conv, t: dict) -> dict:
    """PROVISIONAL (se reescribe en el paso 6): sin tramos."""
    return {"resourceSpans": []}


# ------------------------------------------------------------------ paso 7: el registro de auditoría
def seudonimo(valor: str, sal: str) -> str:
    raise NotImplementedError("paso 7: el registro de auditoría")


def registro(conv, t: dict) -> dict:
    """PROVISIONAL (se reescribe en el paso 7): una línea vacía."""
    return {}


def purgar(lineas: list[dict], hoy: date) -> list[dict]:
    """Lo que ya pasó su retención se borra. Lo que no tiene fecha de retención, también: no se guarda «por si acaso»."""
    raise NotImplementedError("paso 7: el registro de auditoría")


def jsonl(cargas: list[dict]) -> str:
    raise NotImplementedError("paso 6: las trazas")
