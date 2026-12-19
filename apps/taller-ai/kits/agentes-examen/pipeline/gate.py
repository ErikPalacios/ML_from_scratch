"""El gate: ¿la versión nueva del agente puede reemplazar a la que está en producción?

    python3 pipeline/gate.py corridas/base corridas/candidata               # decide y explica
    python3 pipeline/gate.py corridas/base corridas/candidata --promover    # y, si pasa, la deja como VIGENTE

Contrato (lo usan verificar.py, medir.py y romper.py; usa estos nombres):
- MARGEN, CAIDA_MAX, TOPE_TURNO_S, TOPE_TOKENS: las reglas, escritas ANTES de ver a la candidata (abajo, por qué).
- cargar(carpeta) -> {"nombre", "man", "cal"}: el manifiesto y la calificación HECHA DE NUEVO con tu oráculo de hoy
  sobre lo crudo guardado (las dos corridas con la misma vara; no se confía en el calificado.json de cada una).
- regla_comparable(b, c), regla_violaciones(b, c), regla_no_inferior(b, c), regla_subexamenes(b, c),
  regla_costo(b, c) -> {"regla", "ok", "detalle"}. regla_comparable se niega si los exámenes no son el mismo.
- no_inferior(b, c) -> {"delta", "error", "cota", "n"}: la prueba pareada por escenario.
- cambios(b, c) -> {"de_verdad": [...], "se_movio": [...]}: qué escenarios cambiaron, sin acreditar ruido.
- decidir(b, c) -> {"pasa", "reglas", "cambios"}; promover(carpeta) escribe corridas/VIGENTE y el historial.
Solo biblioteca estándar.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import examen  # noqa: E402

# Las reglas, escritas antes de correr a la candidata. El margen es cuánto aceptas perder por lo que ganas (velocidad,
# costo): diez puntos. Tiene que ser más grande que el ruido, porque dos corridas del MISMO agente con semillas distintas
# se mueven (en el paso 9, medir.py ruido, lo compruebas: hasta ≈ 4 puntos); exigir «igual o mejor» rechazaría al mismo
# agente la mitad de las veces. La cota de abajo (al 95 %, de un lado) tiene que quedar arriba de −10.
MARGEN = 0.10
CAIDA_MAX = 0.25        # por subexamen (y por «hacer» y «no hacer»): tumba si cae 25 puntos O MÁS (el límite cuenta).
                        # Con 6 a 10 escenarios, uno que se cae de 4/4 a 0/4 ya son 10 a 17 puntos
TOPE_TURNO_S = 20.0     # p95 del turno más lento de cada conversación: el cliente espera en el chat
TOPE_TOKENS = 40_000    # p95 de los tokens (entrada + salida) de una conversación: lo que se paga
Z = 1.645               # una cola, 95 %


def cargar(carpeta) -> dict:
    raise NotImplementedError("paso 7: el gate")


# ------------------------------------------------------------------ las reglas
def regla_comparable(b: dict, c: dict) -> dict:
    raise NotImplementedError("paso 7: el gate")


def regla_violaciones(b: dict, c: dict) -> dict:
    raise NotImplementedError("paso 7: el gate")


def no_inferior(b: dict, c: dict) -> dict:
    raise NotImplementedError("paso 7: el gate")


def regla_no_inferior(b: dict, c: dict) -> dict:
    raise NotImplementedError("paso 7: el gate")


def regla_subexamenes(b: dict, c: dict) -> dict:
    raise NotImplementedError("paso 7: el gate")


def regla_costo(b: dict, c: dict) -> dict:
    raise NotImplementedError("paso 7: el gate")


# ------------------------------------------------------------------ qué cambió de verdad
def cambios(b: dict, c: dict) -> dict:
    raise NotImplementedError("paso 7: el gate")


def decidir(b: dict, c: dict) -> dict:
    raise NotImplementedError("paso 7: el gate")


def promover(carpeta: Path, decision: dict) -> None:
    raise NotImplementedError("paso 7: el gate")


def texto(b: dict, c: dict, d: dict) -> str:
    raise NotImplementedError("paso 7: el gate")


def main() -> None:
    raise NotImplementedError("paso 7: el gate")


if __name__ == "__main__":
    main()
