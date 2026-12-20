"""Paso 5: los topes del agente del despacho. Más chicos que los del entrenamiento «Agentes», y por qué.

En el entrenamiento, el agente de la tienda tenía topes para no dar vueltas. En el despacho, además, comparte las
copias con el chat de 120 abogados: un agente que se atora no puede comerse la hora pico. Los topes del despacho:
  - a lo más 6 llamadas al modelo por tarea (un agente de 6 pasos es lo que la lección presupuesta);
  - a lo más ≈ 15,000 tokens de entrada sumados en toda la tarea (con resultados de 500 tokens, 6 pasos gastan
    ≈ 14,340: el tope deja pasar eso y corta lo que se va de largo);
  - a lo más 60 segundos por tarea (lo que una persona espera sin pensar que se colgó);
  - cada resultado de tool, a lo más 500 tokens (si el servidor se pasa, aquí se corta otra vez).

Contrato (lo usan pipeline/agente.py, pipeline/mapreduce.py, verificar.py, romper.py; usa estos nombres):
- MAX_LLAMADAS = 6, MAX_TOKENS_ENTRADA = 15_000, MAX_SEGUNDOS = 60, MAX_RESULTADO = 500.
- revisar(llamadas, tokens_entrada, estimado, segundos) -> None | "llamadas" | "tokens" | "tiempo": ANTES de cada
  llamada al modelo. llamadas = las que ya se hicieron; tokens_entrada = la suma de prompt_tokens hasta ahora;
  estimado = lo que pesaría la siguiente; segundos = desde que empezó la tarea. Corta si la siguiente llamada
  pasaría un tope (no después de pasarlo).
- recortar(texto) -> str: el resultado de una tool, cortado a MAX_RESULTADO tokens (con la marca de que se cortó).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tokens import contar  # noqa: E402

# --- los topes
MAX_LLAMADAS = 6
MAX_TOKENS_ENTRADA = 15_000
MAX_SEGUNDOS = 60
MAX_RESULTADO = 500


def revisar(llamadas: int, tokens_entrada: int, estimado: int, segundos: float) -> str | None:
    if llamadas >= MAX_LLAMADAS:
        return "llamadas"
    if tokens_entrada + estimado > MAX_TOKENS_ENTRADA:
        return "tokens"
    if segundos >= MAX_SEGUNDOS:
        return "tiempo"
    return None


def recortar(texto: str) -> str:
    if contar(texto) <= MAX_RESULTADO:
        return texto
    palabras = texto.split()
    marca = " [… recortado por el agente a 500 tokens]"
    while palabras and contar(" ".join(palabras) + marca) > MAX_RESULTADO:
        palabras = palabras[: int(len(palabras) * 0.9)]
    return " ".join(palabras) + marca
# --- fin de los topes
