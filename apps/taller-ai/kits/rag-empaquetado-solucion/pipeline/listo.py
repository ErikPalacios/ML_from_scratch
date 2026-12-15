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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import indexar  # noqa: E402
import llm as llm_  # noqa: E402
from _comun import ALMACEN, MODELO, TOKENS, config, leer_json, modelos  # noqa: E402


def _indice() -> tuple[bool, str]:
    nombre, h = indexar.actual()
    if not nombre:
        return False, "el alias c11 no apunta a un índice sano con huella: corre el servicio indexar"
    hoy = indexar.huella()
    if h != hoy:
        dif = [k for k in hoy if h.get(k) != hoy[k]]
        return False, f"{nombre} es de otro {'/'.join(dif)} ({h.get('corpus')}; hoy: {hoy['corpus']}): hay que reindexar"
    import api  # dentro de uvicorn es el mismo módulo que está sirviendo

    abierto = api._recuperador().buscador.nombre
    if abierto != nombre:
        return False, f"la API sirve {abierto} y el alias apunta a {nombre}: reiníciala para que abra el nuevo"
    return True, f"{nombre} ({h['corpus']}, {h['modelo']}), abierto"


def _modelos() -> tuple[bool, str]:
    cat = modelos()
    for clave in (config()["embeddings"]["modelo"], "reranker"):
        for nombre, a in cat[clave]["archivos"].items():
            p = MODELO / clave / nombre
            if not p.exists() or p.stat().st_size != a["bytes"]:
                return False, f"falta modelo/{clave}/{nombre} (o no es el del catálogo)"
    return True, "e5 y el reranker en modelo/"


def _llm() -> tuple[bool, str]:
    e = config()["empaque"]
    c = llm_.Cliente(timeout=e["timeout_s"])
    try:
        ids = c.modelos()
        v = c.ventana()
    except llm_.NoAutorizado:
        return False, f"{c.url} contesta 401: la llave (LLM_CLAVE) no es la del servidor"
    except llm_.ErrorLLM as x:
        return False, f"{c.url}: {x}"
    if v < e["ventana_min"]:
        return False, f"{c.url}: la ventana es de {v} tokens y el prompt necesita {e['ventana_min']}"
    return True, f"{c.url} · {', '.join(ids)} · ventana {v}"


def _llaves() -> tuple[bool, str]:
    t, d = leer_json(TOKENS, {}), leer_json(ALMACEN / "directorio.json", {})
    if not t or not d:
        return False, "no puedo leer almacen/tokens.json o almacen/directorio.json"
    return True, f"{len(t)} llaves · {len(d.get('personas', {}))} personas"


def revisar() -> tuple[bool, dict]:
    detalle = {}
    for nombre, fn in (("modelos", _modelos), ("indice", _indice), ("llm", _llm), ("llaves", _llaves)):
        try:
            ok, msg = fn()
        except Exception as x:  # noqa: BLE001 — un healthcheck no truena: dice qué falló
            ok, msg = False, f"{type(x).__name__}: {x}"
        detalle[nombre] = {"ok": ok, "msg": msg}
    return all(x["ok"] for x in detalle.values()), detalle


if __name__ == "__main__":
    ok, d = revisar()
    for k, x in d.items():
        print(f"{'✓' if x['ok'] else '✗'} {k}: {x['msg']}")
    sys.exit(0 if ok else 1)
