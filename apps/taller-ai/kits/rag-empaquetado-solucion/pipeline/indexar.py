"""Paso 2: el índice es un dato, no parte de la imagen. Lo corre el servicio «indexar» de compose.yaml, una vez y
antes de la API: arma el índice en el volumen de índices (o no hace nada si ya está el de este corpus y este modelo) y
apunta el alias c11. La API lo monta de solo lectura.

Contrato:
- huella() → dict con lo que decide qué índice sirve hoy: {"corpus": la versión de almacen/corpus/vigente.json,
  "corpus_sha256": el sha256 de ese archivo, "modelo": config embeddings.modelo, "revision": la del catálogo
  (mundo/modelos.json), "dimension": config indice.dimension}. Dos índices con la misma huella son el mismo índice.
- actual() → (nombre, huella) del índice al que apunta el alias c11, o (None, None) si no hay alias, si el índice no
  está sano (construir.revisar) o si no tiene huella. La huella de cada índice vive en indices/<nombre>/huella.json.
- indexar() → (nombre, construido): si actual() tiene la misma huella que huella(), no construye nada y devuelve
  (ese nombre, False). Si otro índice sano del volumen ya tiene esa huella (el corpus volvió a una versión de antes),
  mueve el alias a él sin construir: (ese, False). Si no, construye uno nuevo al lado (construir.construir con el
  modelo de config), le escribe su huella.json y mueve el alias (alias.apuntar, que antes lo revisa): (el nuevo, True).
  Nunca toca ni borra el que está sirviendo.
- python pipeline/indexar.py: corre indexar(), imprime una línea y sale con código 0. Si algo falla, con código 1: así
  compose no arranca la API con un índice a medias (depends_on con condition: service_completed_successfully).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alias  # noqa: E402
import construir  # noqa: E402
from _comun import ALMACEN, INDICES, config, escribir_json, leer_json, modelos, sha256_archivo  # noqa: E402

CORPUS = ALMACEN / "corpus" / "vigente.json"


def huella() -> dict:
    cfg = config()
    clave = cfg["embeddings"]["modelo"]
    return {"corpus": leer_json(CORPUS)["version"], "corpus_sha256": sha256_archivo(CORPUS), "modelo": clave,
            "revision": modelos()[clave]["revision"], "dimension": cfg["indice"]["dimension"]}


def actual() -> tuple[str | None, dict | None]:
    nombre = alias.resolver("c11")
    if not nombre or construir.revisar(nombre):
        return None, None
    h = leer_json(INDICES / nombre / "huella.json")
    return (nombre, h) if h else (None, None)


def indexar() -> tuple[str, bool]:
    h = huella()
    nombre, h_actual = actual()
    if nombre and h_actual == h:
        return nombre, False
    for p in sorted(INDICES.iterdir()) if INDICES.exists() else []:
        if p.is_dir() and leer_json(p / "huella.json") == h and not construir.revisar(p.name):
            alias.apuntar("c11", p.name)
            return p.name, False
    nuevo = construir.construir(h["modelo"])
    escribir_json(INDICES / nuevo / "huella.json", h)
    alias.apuntar("c11", nuevo)
    return nuevo, True


if __name__ == "__main__":
    t = time.perf_counter()
    antes = alias.resolver("c11")
    try:
        nombre, construido = indexar()
    except (Exception, SystemExit) as e:  # noqa: BLE001 — cualquier falla sale con código 1, con su motivo
        print(f"✗ no pude indexar: {e}", file=sys.stderr)
        sys.exit(1)
    h = leer_json(INDICES / nombre / "huella.json")
    if construido:
        print(f"✓ construí {nombre} en {time.perf_counter() - t:.1f} s ({h['corpus']}, {h['modelo']}) y el alias c11 apunta a él")
    elif nombre != antes:
        print(f"✓ el alias c11 vuelve a {nombre}, que ya tenía este corpus ({h['corpus']}); no construí nada ({time.perf_counter() - t:.1f} s)")
    else:
        print(f"✓ ya está: el alias c11 apunta a {nombre}, con el mismo corpus ({h['corpus']}, sha256 {h['corpus_sha256'][:12]}…) "
              f"y el mismo modelo ({h['modelo']}); no construí nada ({time.perf_counter() - t:.1f} s)")
