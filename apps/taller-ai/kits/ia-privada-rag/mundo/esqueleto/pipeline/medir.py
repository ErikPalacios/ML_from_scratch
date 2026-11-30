"""Cuánto cuesta el gateway (paso 4): las mismas preguntas directo al motor grande y por el gateway.

    python mundo/red.py correr -- python pipeline/medir.py     # dentro de la zona, ≈ 1 min

Las preguntas de dev del golden set (las de test son del examen: no se gastan en medir), cada una con el prompt real
de tu RAG (el top-8 de su persona y prompt.armar, contado con el tokenizer de Qwen). Primero todas directo al motor
(127.0.0.1:8101, con la clave de los motores y su alias), después todas por el gateway (con la clave de rag.env y
chat-grande). Cada petición lleva "cache_prompt": false: llama-server guarda los prompts que ya vio (en su slot y en
una cache en RAM) y la segunda vuelta, con los mismos prompts, saldría casi gratis; el gateway parecería más rápido
que el motor. LiteLLM deja pasar ese campo hasta el motor.

Contrato (lo revisa verificar.py medir):
- prompts(n) → [{"id", "mensajes"}]: las primeras n preguntas de dev (en el orden del golden), con el top-k de la
  estación 6 y prompt.armar(…, contar_tokens y ventana de ClienteDespacho, llm.max_tokens y prompt.reserva de config.yaml).
- SinCache: lo que se mezcla con un cliente para que su cuerpo lleve "cache_prompt": false (Directo y PorGateway).
- una(cliente, mensajes) → {"ttft_ms", "total_ms", "texto", "tokens_prompt", "tokens_salida", "modelo", "overhead_ms"}:
  una pregunta en streaming con cliente.chat_stream (llm.max_tokens, temperatura 0). modelo = x-litellm-model-id
  (None directo al motor); overhead_ms = x-litellm-overhead-duration-ms (lo que LiteLLM dice que agregó; None directo).
- medir(n=14) → escribe resultados/medir.json: {"meta": {"n", "max_tokens", "motor", "gateway", "fecha"},
  "directo": [filas], "gateway": [filas], "resumen": {"directo": {"ttft_p50", "ttft_p95"}, "gateway": {"ttft_p50",
  "ttft_p95"}, "sobrecosto_p50_ms" (p50 gateway − p50 directo), "sobrecosto_pareado_ms" (la mediana, pregunta por
  pregunta, de gateway − directo: con 14 preguntas, menos ruidosa que restar dos p50), "overhead_p50_ms" (p50 de overhead_ms),
  "presupuesto_ms": 20 (la ficha: ≈ 20 ms de red y gateway), "iguales" (cuántas dieron el mismo texto), "n"}}.
  Antes de medir, una pregunta de calentamiento por cada camino (no cuenta). Los percentiles, de rango más cercano.
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mundo.comun import RESULTADOS, escribir_json, motores_env  # noqa: E402
from _comun import config, corpus, golden  # noqa: E402
import prompt as prompt_  # noqa: E402
from despacho import ClienteDespacho  # noqa: E402
from llm import Cliente  # noqa: E402

PRESUPUESTO_MS = 20   # la ficha (presupuesto_latencia): ≈ 20 ms de red y gateway dentro de los 2,000 ms del primer token


def p_rango(xs: list[float], q: float) -> float:
    s = sorted(xs)
    return s[max(1, math.ceil(q / 100 * len(s))) - 1]


def prompts(n: int) -> list[dict]:
    raise NotImplementedError("paso 4: prompts")


class SinCache:
    def _cuerpo(self, *a, **k) -> dict:
        return {**super()._cuerpo(*a, **k), "cache_prompt": False}


class Directo(SinCache, Cliente):
    pass


class PorGateway(SinCache, ClienteDespacho):
    pass


def una(cliente: Cliente, mensajes: list[dict]) -> dict:
    raise NotImplementedError("paso 4: una")


def medir(n: int = 14) -> dict:
    raise NotImplementedError("paso 4: medir")


if __name__ == "__main__":
    r = medir()["resumen"]
    for k in ("directo", "gateway"):
        print(f"{k:<8} TTFT p50 {r[k]['ttft_p50']:.0f} ms · p95 {r[k]['ttft_p95']:.0f} ms")
    print(f"sobrecosto del gateway: p50 contra p50 {r['sobrecosto_p50_ms']:+.1f} ms · pregunta por pregunta (mediana) {r['sobrecosto_pareado_ms']:+.1f} ms · "
          f"lo que LiteLLM dice que agregó (p50): {r['overhead_p50_ms']} ms · "
          f"presupuesto de red y gateway: ≈ {r['presupuesto_ms']} ms")
    print(f"mismo texto con temperatura 0: {r['iguales']} de {r['n']}")
    print("✓ resultados/medir.json")
