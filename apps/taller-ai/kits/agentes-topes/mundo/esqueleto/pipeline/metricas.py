"""Las métricas del agente en el formato de texto de Prometheus. Lo escribes tú.

Una traza cuenta UN turno con detalle; una MÉTRICA cuenta TODOS los turnos sin detalle: cuántos hubo, cuántos
tocaron un tope, cuánto tardaron (en cubetas), cuánto costaron. Es el tablero del taxímetro de toda la flotilla:
no dice a dónde fue cada taxi, pero sí cuántos llegaron al tope de la tarjeta esta hora. Prometheus lee ese
tablero cada tanto (scrape) y las ALERTAS son reglas sobre él (pipeline/alertas.yml).

    python3 pipeline/metricas.py corridas/<id>            # imprime el texto de las métricas de esa corrida
    python3 pipeline/metricas.py corridas/<id> --servir   # lo sirve en http://127.0.0.1:9945/metrics

Contrato (lo usan medir.py, verificar.py y romper.py; usa estos nombres):
- de_conversaciones(crudos) -> str: el texto (formato de exposición de Prometheus 0.0.4) de una lista de
  conversaciones (lo que devuelve mundo/escena.py guardable, o las líneas de crudo.jsonl). Con los nombres del caso,
  que siguen la guía de nombres de Prometheus (no son de OpenTelemetry):
    agent_conversations_started_total                    counter
    agent_turns_total{outcome}                           counter, outcome en OUTCOMES
    agent_step_limit_hits_total{limit}                   counter, limit en LIMITES
    agent_handoffs_total                                 counter
    agent_tool_calls_total{tool,outcome}                 counter, tool en las 8 del caso, outcome en TOOL_OUTCOMES
    agent_llm_input_tokens_total / _cached_tokens_total / _output_tokens_total   counters (de usage y timings)
    agent_turn_duration_seconds                          histogram, cubetas CUBETAS_S (con 4 y 12: las del caso)
    agent_first_response_seconds                         histogram, las mismas cubetas
    agent_conversation_cost_usd                          histogram, cubetas CUBETAS_USD (con 0.014 y 0.025)
  Reglas: cada contador con etiquetas empieza en 0 con TODOS sus valores (una serie que no existe no dispara una
  alerta: no hay nada que dividir); ninguna etiqueta lleva un id de cliente, de conversación ni de pedido; las
  cubetas en segundos y en dólares, con «le» como texto de un flotante ("4.0", "+Inf").
- series(texto) -> int: cuántas series (líneas de muestra) tiene el texto.
- servir(texto, puerto) -> el servidor HTTP (en un hilo) que contesta GET /metrics con
  Content-Type "text/plain; version=0.0.4; charset=utf-8": sin ese encabezado, Prometheus 3 no lo lee.
Solo biblioteca estándar.
"""
from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))


def de_conversaciones(crudos: list[dict]) -> str:
    raise NotImplementedError("paso 8: las métricas")


def series(texto: str) -> int:
    raise NotImplementedError("paso 8: las métricas")


def servir(texto: str, puerto: int = 9945) -> ThreadingHTTPServer:
    raise NotImplementedError("paso 8: las métricas")
