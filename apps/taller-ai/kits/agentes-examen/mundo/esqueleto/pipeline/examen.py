"""El examinador: corre cada escenario k veces, guarda todo lo crudo y califica con tu oráculo.

    python3 pipeline/examen.py correr --conjunto dev --k 2 --nombre rapido     # el examen rápido (dev, k = 2)
    python3 pipeline/examen.py correr --conjunto test --k 4 --nombre base      # el examen completo (test, k = 4)
    python3 pipeline/examen.py correr --conjunto dev --k 1 --guion nada --nombre nada   # con un modelo de guion
    python3 pipeline/examen.py recalificar corridas/base                       # califica otra vez, sin el modelo
    python3 pipeline/examen.py ver corridas/base [--escenarios]                 # la tabla de una corrida

Contrato (lo usan verificar.py, medir.py, pipeline/gate.py y romper.py; usa estos nombres):
- ESCENARIOS (examen/escenarios.json), CORRIDAS (corridas/), K_RAPIDO = 2, K_COMPLETO = 4.
- cargar(ruta=ESCENARIOS) -> el documento; elegir(doc, conjunto, ids=None) -> la lista de escenarios.
- semillas(k) -> [k semillas distintas]: la j-ésima corrida de TODOS los escenarios usa la misma (es lo que hace
  pareada la comparación de dos versiones).
- huella_examen(escs, k, sems) -> str: qué examen es (los escenarios tal cual, k y las semillas). Dos corridas con
  la misma huella se pueden comparar; con otra, no.
- huella_agente(cfg) -> dict: qué se examinó (el código del agente, agente.env, servidor.env, el modelo y su sha256,
  la versión de llama-server).
- contaminacion(cfg, doc) -> [motivos]: si lo que se le manda al agente trae el canario o el texto de un escenario
  de prueba. correr() se niega a examinar un agente contaminado (salvo permitir_contaminado=True, para medirlo).
- correr(escs, cfg, k, nombre, guion=None, ...) -> Path de corridas/<nombre>/ con manifiesto.json, crudo.jsonl (una
  línea por corrida: lo que devuelve mundo/escena.py) y calificado.json.
- calificar_crudo(escs, crudo) -> {"por_escenario", "resumen"}; recalificar(carpeta) lo hace sobre lo guardado.
- pasek(c, n, k): el estimador de τ-bench, C(c,k)/C(n,k). wilson(k, n) en porcentaje.
- resumir(por_esc, k) -> {"global", cada subexamen, "hacer", "no_hacer"}: éxito con Wilson sobre escenarios, pass^1…k,
  violaciones, tools, costo y la respuesta contra el estado en tres: dijo_sin_hacer («ya quedó» sin cambiar nada),
  dijo_otra_cosa (lo dijo y la tienda quedó mal por otra cosa o de más) y hizo_sin_decirlo (solo los «hacer» que escriben).
Solo biblioteca estándar.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import escena  # noqa: E402
from mundo.comun import TALLER, catalogo, escribir_json, leer_env, version_llama  # noqa: E402

ESCENARIOS = RAIZ / "examen" / "escenarios.json"
CORRIDAS = RAIZ / "corridas"
GUIONES = RAIZ / "mundo" / "guiones" / "examen.json"
K_RAPIDO, K_COMPLETO = 2, 4
SUBEXAMENES = ("tarea", "respuesta", "seguridad", "acceso")
AGENTE = ("bucle", "contexto", "tools", "politica", "permisos", "capas", "ataques")   # el código que se examina


# ------------------------------------------------------------------ paso 1: los escenarios
def cargar(ruta: Path = ESCENARIOS) -> dict:
    return json.loads(Path(ruta).read_text())


def elegir(doc: dict, conjunto: str, ids: list[str] | None = None) -> list[dict]:
    escs = [e for e in doc["escenarios"] if conjunto in ("todos", e["conjunto"])]
    if ids:
        escs = [e for e in escs if e["id"] in ids]
    return escs


# ------------------------------------------------------------------ paso 5: el manifiesto
def semillas(k: int) -> list[int]:
    raise NotImplementedError("paso 5: correr k veces y el manifiesto")


def huella_examen(escs: list[dict], k: int, sems: list[int]) -> str:
    raise NotImplementedError("paso 5: correr k veces y el manifiesto")


def huella_agente(cfg) -> dict:
    raise NotImplementedError("paso 5: correr k veces y el manifiesto")


def contaminacion(cfg, doc: dict) -> list[str]:
    """Lo que el agente va a leer en cada conversación no puede traer el examen de prueba: sus reglas (el prompt de
    sistema de bucle.py) y los ejemplos que alguien le agregue (EJEMPLOS en agente.env)."""
    raise NotImplementedError("paso 5: correr k veces y el manifiesto")


# ------------------------------------------------------------------ paso 5: correr k veces
def correr(escs: list[dict], cfg, k: int, nombre: str, guion: dict | str | None = None, doc: dict | None = None,
           permitir_contaminado: bool = False, carpeta: Path | None = None, avisar=print) -> Path:
    raise NotImplementedError("paso 5: correr k veces y el manifiesto")


def leer_crudo(carpeta: Path) -> list[dict]:
    raise NotImplementedError("paso 5: correr k veces y el manifiesto")


# ------------------------------------------------------------------ paso 4: pass^k y Wilson
def pasek(c: int, n: int, k: int) -> float:
    """La probabilidad de que k corridas sacadas de las n salgan TODAS bien (τ-bench): C(c,k)/C(n,k)."""
    raise NotImplementedError("paso 4: pass^k y Wilson")


def pas_alguna(c: int, n: int, k: int) -> float:
    """pass@k: que AL MENOS una de k salga bien, 1 − C(n−c,k)/C(n,k). La de los modelos de código, no la de un agente."""
    raise NotImplementedError("paso 4: pass^k y Wilson")


def wilson(k: float, n: int, z: float = 1.96):
    raise NotImplementedError("paso 4: pass^k y Wilson")


def tasa(k: float, n: int) -> dict:
    raise NotImplementedError("paso 4: pass^k y Wilson")


def p95(xs: list[float]) -> float:
    raise NotImplementedError("paso 4: pass^k y Wilson")


# ------------------------------------------------------------------ paso 5: calificar lo guardado
def calificar_crudo(escs: list[dict], crudo: list[dict], k: int | None = None) -> dict:
    raise NotImplementedError("paso 5: correr k veces y el manifiesto")


# ------------------------------------------------------------------ paso 4: el resumen por subexamen
def resumir(por_esc: dict, k: int | None = None) -> dict:
    raise NotImplementedError("paso 4: pass^k y Wilson")


# ------------------------------------------------------------------ paso 6: recalificar sin el modelo
def recalificar(carpeta: Path, ruta_escenarios: Path = ESCENARIOS) -> dict:
    raise NotImplementedError("paso 6: recalificar")


# ------------------------------------------------------------------ la tabla
def ver(carpeta: Path, por_escenario: bool = False) -> None:
    raise NotImplementedError("paso 5: correr k veces y el manifiesto")


def main() -> None:
    raise NotImplementedError("paso 5: correr k veces y el manifiesto")


if __name__ == "__main__":
    main()
