"""Paso 2: el índice nuevo, al lado del vigente. Se construye con otro modelo de embeddings, se pone al día con los
permisos que cambiaron desde que se leyó el corpus y se deja detrás de su propio alias. Las personas ni se enteran.

    python pipeline/candidato.py                                  # con config candidato.modelo
    python pipeline/candidato.py --modelo e5 --nombre c11-e5-X    # otro modelo o un nombre exacto (para rehacer uno)

Contrato:
- preparar(clave=None, nombre=None, apuntar=True) → (nombre, aplicados). clave = config candidato.modelo si no se da.
  1. Anota ANTES de construir hasta qué aviso llega el corpus que va a leer: corpus()["cola"], y su versión.
  2. construir.construir(clave, nombre) (estación 5): deja el índice completo en indices/<nombre>/, sin tocar los demás.
  3. Si el manifiesto dice otra versión de corpus que la anotada, alguien lo cambió a media construcción: borra el
     índice nuevo y RuntimeError (la foto y la cola no corresponden).
  4. carril.inscribir(nombre, cola): los avisos posteriores a la foto se le aplican antes de que nadie lo use, y desde
     ahí tu carril lo mantiene. aplicados = lo que devolvió inscribir.
  5. Si apuntar, alias.apuntar(config candidato.alias, nombre). El alias de las personas (servicio.alias) no se toca.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alias  # noqa: E402
import carril  # noqa: E402
import construir  # noqa: E402
from _comun import INDICES, config, corpus, leer_json  # noqa: E402


def preparar(clave: str | None = None, nombre: str | None = None, apuntar: bool = True) -> tuple[str, list[dict]]:
    c = config()["candidato"]
    foto = corpus()
    cola, version = foto["cola"], foto["version"]
    nombre = construir.construir(clave or c["modelo"], nombre)
    if leer_json(INDICES / nombre / "manifiesto.json")["corpus"] != version:
        shutil.rmtree(INDICES / nombre)
        raise RuntimeError(f"el corpus cambió mientras se construía {nombre}: lo borré; vuelve a correrlo")
    aplicados = carril.inscribir(nombre, cola)
    if apuntar:
        alias.apuntar(c["alias"], nombre)
    return nombre, aplicados


if __name__ == "__main__":
    import argparse
    import time

    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo")
    ap.add_argument("--nombre", help="el nombre exacto del índice (para rehacer uno); no mueve ningún alias")
    a = ap.parse_args()
    t = time.perf_counter()
    nombre, aplicados = preparar(a.modelo, a.nombre, apuntar=a.nombre is None)
    m = leer_json(INDICES / nombre / "manifiesto.json")
    print(f"✓ indices/{nombre}/ listo en {time.perf_counter() - t:.1f} s: {m['n']} chunks de {m['corpus']} · "
          f"{m['dimension']} dimensiones ({m['modelo']['repo']} @ {m['modelo']['revision'][:12]})")
    print(f"  la foto del corpus llegaba al aviso {corpus()['cola']}; le apliqué {len(aplicados)} que vinieron después: "
          + (", ".join(f"{e['n']} ({e['doc_id']})" for e in aplicados) or "ninguno"))
    for al, x in alias.leer().items():
        print(f"  {al} → {x['actual']}")
