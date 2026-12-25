"""Paso 4: el tráfico en sombra (shadow). La API azul contesta a la persona y, aparte, le pasa una copia de la pregunta a la
API verde. Lo que conteste la verde no lo ve nadie: solo se compara. La regla de oro: la sombra nunca hace esperar ni
falla a la persona.

    python pipeline/sombra.py             # el resumen del par vigente → candidato y las preguntas que más cambiaron

Contrato:
- comparar(azul, verde) → {"solape", "primero", "entran", "salen"}: dos listas de chunk_ids. solape = cuántos comparten ÷
  el largo de la más larga (1.0 si las dos están vacías); primero = el primero es el mismo (True si las dos están
  vacías); entran = los de verde que no están en azul, salen = al revés (en su orden).
- preguntar_verde(pregunta, llave) → {"indice", "top", "ms"}: POST /v1/recuperar de la API verde con la llave de la misma
  persona (así aplica sus permisos) y «Cache-Control: no-cache», con timeout de config sombra.timeout_s.
- Sombra(preguntar=None, archivo=None, cola_max=None): por omisión preguntar_verde, sombra/comparaciones.jsonl y
  config sombra.cola_max. Arranca un hilo daemon que saca de la cola, pregunta, compara y escribe una línea:
  {"cuando", "pregunta", "persona", "azul": {"indice", "top"}, "verde": {"indice", "top", "ms"} o None, "error" (o None),
  "fugas": [chunk_id que la persona no puede ver, según _comun.acl_de_hoy(); incluye un aviso tan nuevo que el
  carril todavía no lo aplica]} más lo de comparar (si no hubo error). La
  llave de la persona nunca se escribe.
  - .ofrecer(pregunta, llave, persona, indice, top) → True si entró a la cola; False si estaba llena y se tiró. Nunca
    espera y nunca lanza.
  - .contadores() → {"ofrecidas", "tiradas", "comparadas", "errores"}.
- ultimas(azul, verde, archivo=None) → las últimas config sombra.ventana líneas de ese par de índices. Las que fallaron no
  dicen qué índice iba a contestar: cuentan si su azul es ese.
- resumen(azul, verde, archivo=None) → sobre ultimas(): {"n" (comparadas), "errores", "fugas" (líneas con alguna),
  "solape" (promedio), "primero" (fracción), "p50_ms" (de la verde), "pasa", "motivos"}. pasa = n ≥ sombra.minimo,
  0 errores, 0 fugas y solape ≥ sombra.solape_min; motivos = lo que no se cumplió.
"""

from __future__ import annotations
import json
import queue
import statistics
import sys
import threading
import urllib.request
from pathlib import Path
from _comun import RAIZ, acl_de_hoy, config, directorio, leer_jsonl, principals, puede_ver, reloj
from alias import resolver

ARCHIVO = RAIZ / "sombra" / "comparaciones.jsonl"


def comparar(azul: list[str], verde: list[str]) -> dict:
    raise NotImplementedError("paso 4: comparar")


def preguntar_verde(pregunta: str, llave: str) -> dict:
    raise NotImplementedError("paso 4: preguntar_verde")


class Sombra:

    def __init__(self, preguntar=None, archivo: Path | None = None, cola_max: int | None = None):
        raise NotImplementedError("paso 4: Sombra.__init__")

    def ofrecer(self, pregunta: str, llave: str, persona: str, indice: str, top: list[str]) -> bool:
        raise NotImplementedError("paso 4: Sombra.ofrecer")

    def contadores(self) -> dict:
        raise NotImplementedError("paso 4: Sombra.contadores")


def ultimas(azul: str, verde: str, archivo: Path | None = None) -> list[dict]:
    raise NotImplementedError("paso 4: ultimas")


def resumen(azul: str, verde: str, archivo: Path | None = None) -> dict:
    raise NotImplementedError("paso 4: resumen")


if __name__ == "__main__":
    c = config()
    azul, verde = resolver(c["servicio"]["alias"]), resolver(c["candidato"]["alias"])
    if len(sys.argv) == 3:                        # python pipeline/sombra.py <azul> <verde>: otro par
        azul, verde = sys.argv[1:]
    r = resumen(azul, verde)
    print(f"{azul} (azul) contra {verde} (verde): {r['n']} preguntas comparadas, {r['errores']} errores, {r['fugas']} con fuga")
    if r["n"]:
        print(f"  coinciden en {r['solape']:.0%} del top-8 en promedio · el primero es el mismo en {r['primero']:.0%} · la verde tarda {r['p50_ms']:.0f} ms (p50)")
        vistas = {f["pregunta"]: f for f in ultimas(azul, verde) if not f["error"]}
        for f in sorted(vistas.values(), key=lambda f: (f["solape"], f["pregunta"]))[:5]:
            print(f"  {f['solape']:.0%} «{f['pregunta']}» ({f['persona'].split('@')[0]})")
            print(f"      primero: {(f['azul']['top'] or ['—'])[0]} → {(f['verde']['top'] or ['—'])[0]} · entran {', '.join(f['entran'][:3]) or '—'} · salen {', '.join(f['salen'][:3]) or '—'}")
    print("✓ la sombra no ve problema" if r["pasa"] else "✗ " + " · ".join(r["motivos"]))
    sys.exit(0 if r["pasa"] else 1)
