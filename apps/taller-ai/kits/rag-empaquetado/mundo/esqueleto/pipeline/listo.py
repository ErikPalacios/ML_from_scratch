"""Paso 4: «listo» de verdad. GET /listo (en api.py) llama revisar(): la API dice que está lista solo si puede contestar
una pregunta de verdad. Lo usan el HEALTHCHECK de la imagen y el depends_on de compose; GET /health solo dice que el
proceso está vivo.

Contrato:
- revisar() → (ok, detalle). detalle = {nombre: {"ok": bool, "msg": str}} con estas cuatro revisiones, en este orden:
  - "modelos": los archivos de e5 y del reranker del catálogo están en modelo/ con su tamaño (el sha256 lo revisa
    embeber al cargar).
  - "indice": el alias c11 apunta a un índice sano cuya huella.json es la de hoy (indexar.actual() contra
    indexar.huella(): el mismo corpus y el mismo modelo); si el corpus cambió y nadie reindexó, no está lista. Y
    el índice que la API tiene abierto es ese: api._recuperador() lo abre la primera vez (con e5 y el reranker,
    ≈ 7 s: así esa carga no la paga la primera persona) y después lo guarda; si el alias se movió después, la API
    sigue sirviendo el viejo hasta que se reinicie, y no está lista.
  - "llm": el LLM contesta GET /v1/models CON la llave (/health no pide llave: con la llave equivocada dice ok y
    cada pregunta falla con 401) y su ventana (llm.ventana()) es de al menos config empaque.ventana_min tokens.
  - "llaves": almacen/tokens.json y almacen/directorio.json se pueden leer y no están vacíos.
  ok = todas en verde. revisar() nunca lanza: cada problema es un ok False con su mensaje. El LLM se consulta con
  timeout de empaque.timeout_s (2 s): un healthcheck que se cuelga es peor que uno que dice que no.
"""

from __future__ import annotations
import sys
from pathlib import Path
import indexar
import llm as llm_
from _comun import ALMACEN, MODELO, TOKENS, config, leer_json, modelos


def revisar() -> tuple[bool, dict]:
    raise NotImplementedError("paso 4: revisar")


if __name__ == "__main__":
    ok, d = revisar()
    for k, x in d.items():
        print(f"{'✓' if x['ok'] else '✗'} {k}: {x['msg']}")
    sys.exit(0 if ok else 1)
