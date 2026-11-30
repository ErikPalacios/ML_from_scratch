"""El simulacro (paso 6): se cae el motor grande y tu RAG tiene que seguir contestando, con el chico y con citas válidas.

    python mundo/red.py correr -- python pipeline/respaldo.py     # dentro de la zona, ≈ 1 min; para y vuelve a arrancar el motor grande

Contrato (lo revisa verificar.py respaldo):
- preguntas(n) → las primeras n preguntas «directa» de test del golden set: [{"id", "persona", "pregunta"}].
- una(q) → una pregunta a tu API (POST /v1/ask, con la llave de su persona, como la app de chat; sse.preguntar):
  {"id", "status" (200, o el código HTTP), "modelo", "respaldos", "citas" (los chunk_id citados), "invalidas",
  "fin" (el fin del evento fin, o "error: <motivo>"), "ttft_ms", "respuesta" (los primeros 160 caracteres)}.
- simulacro(n=5): 1) para el motor grande (python mundo/motores.py parar grande) y hace las n preguntas, una tras otra;
  2) lo vuelve a arrancar (python mundo/motores.py arrancar grande) y pregunta cada 5 s, hasta 90 s, hasta que conteste
  grande otra vez (el gateway lo tuvo fuera de la rotación cooldown_time segundos). Pase lo que pase, al final deja
  el motor grande arriba. Escribe resultados/respaldo.json: {"caido": [filas], "de_vuelta": {"fila", "segundos",
  "intentos"}, "fecha"}.
"""
from __future__ import annotations

import subprocess
import sys
import time
import urllib.error
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mundo.api import url  # noqa: E402
from mundo.comun import RESULTADOS, TOKENS, escribir_json, leer_json  # noqa: E402
from _comun import golden  # noqa: E402
from sse import preguntar  # noqa: E402


def motores(*args: str) -> None:
    subprocess.run([sys.executable, str(RAIZ / "mundo" / "motores.py"), *args], check=True, capture_output=True, text=True)


def preguntas(n: int) -> list[dict]:
    raise NotImplementedError("paso 6: preguntas")


def una(q: dict) -> dict:
    raise NotImplementedError("paso 6: una")


def simulacro(n: int = 5) -> dict:
    raise NotImplementedError("paso 6: simulacro")


if __name__ == "__main__":
    d = simulacro()
    c = d["caido"]
    v = d["de_vuelta"]
    print(f"\ncon el grande caído: {sum(f['modelo'] == 'chico' for f in c)} de {len(c)} contestó chico · con respaldo: {sum(f['respaldos'] >= 1 for f in c)} · "
          f"con citas válidas: {sum(bool(f['citas']) and not f['invalidas'] for f in c)}")
    print(f"de vuelta: contestó {v['fila']['modelo']} después de {v['segundos']} s ({v['intentos']} intentos)")
    print("✓ resultados/respaldo.json")
