"""Contar tokens con el tokenizador de Qwen3, sin preguntarle al motor. Viene dado.

El servidor MCP no le habla al modelo (ni tiene su clave): para saber si un resultado cabe en ≈ 500 tokens cuenta con
el tokenizador de la familia Qwen3 (modelo/tokenizer/tokenizer.json, el mismo para 0.6B, 4B y 32B), igual que el
cliente del despacho en «Tu RAG, al despacho». Lo que cuesta de verdad una llamada (con la plantilla y el sobre de
cada mensaje) lo dice el servidor del modelo; eso se cuenta en el paso 5.

    contar(texto) -> int
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import MODELO  # noqa: E402


@lru_cache(maxsize=1)
def _tok():
    from tokenizers import Tokenizer
    p = MODELO / "tokenizer" / "tokenizer.json"
    if not p.exists():
        raise RuntimeError("falta modelo/tokenizer/tokenizer.json: python mundo/modelos.py")
    return Tokenizer.from_file(str(p))


def contar(texto: str) -> int:
    return len(_tok().encode(texto, add_special_tokens=False).ids)
