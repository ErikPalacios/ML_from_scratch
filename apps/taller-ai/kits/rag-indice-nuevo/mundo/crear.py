"""Crea el mundo: el 24 de noviembre a las 17:00 de Ciudad de México, con lo que dejaron las estaciones 2 a 9.

    python mundo/crear.py                # desde cero (antes: python mundo/modelos.py, una vez)
    python mundo/crear.py --golden       # vuelve a bajar el golden set vigente del registro de la estación 4

Copia mundo/entrada/ a almacen/: el corpus (corpus/vigente.json: 152 chunks de 105 documentos con su ACL, leído cuando la
cola de permisos iba en el aviso 2), el directorio, el golden set y las calificaciones para el juez. Escribe la cola de
avisos (almacen/eventos.jsonl) con los tres primeros: el 3 llegó DESPUÉS de leer el corpus. Construye el índice vigente
c11-e5-2026-11-22 (BM25 y vectores de multilingual-e5-small) con el código de la estación 5, apunta el alias c11 a él y le
deja los tres avisos aplicados. Siempre crea lo mismo; si ya existía, lo reemplaza: para tus procesos y borra indices/,
cache/, corridas/ y sombra/. modelo/ no.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import (ALMACEN, CACHE, COLA, CONFIG, CORRIDAS, ENTRADA, INDICES, MUNDO, RELOJ, SOMBRA, TALLER, TOKENS, VIGENTE,  # noqa: E402
                         escribir_json, escribir_jsonl, hora, leer_json, leer_jsonl, modelos_faltantes)  # noqa: E402


def golden() -> tuple[str, int]:
    shutil.rmtree(ALMACEN / "golden", ignore_errors=True)
    shutil.copytree(ENTRADA / "registro-golden", ALMACEN / "golden")
    v = (ALMACEN / "golden" / "VIGENTE").read_text().strip()
    return v, len(leer_jsonl(ALMACEN / "golden" / v / "preguntas.jsonl"))


if __name__ == "__main__":
    if "--golden" in sys.argv:
        v, n = golden()
        print(f"✓ almacen/golden/ otra vez como en el registro de la estación 4: {v}, {n} preguntas")
        sys.exit(0)
    malos = modelos_faltantes()
    if malos:
        sys.exit(f"✗ faltan los modelos (o no son los del catálogo): {', '.join(malos)}\n  python mundo/modelos.py")
    if not CONFIG.exists():
        shutil.copy(Path(__file__).resolve().parent / "esqueleto" / "config.yaml", CONFIG)
    from mundo.procesos import parar_todo

    parar_todo(("azul", "verde", "carril"))
    shutil.rmtree(ALMACEN, ignore_errors=True)
    shutil.rmtree(INDICES, ignore_errors=True)
    shutil.rmtree(CACHE, ignore_errors=True)
    shutil.rmtree(CORRIDAS, ignore_errors=True)
    shutil.rmtree(SOMBRA, ignore_errors=True)
    shutil.rmtree(TALLER / "ref", ignore_errors=True)
    (ALMACEN / "corpus").mkdir(parents=True)
    shutil.copy(ENTRADA / "corpus" / "corpus-2026-11-22.json", ALMACEN / "corpus" / "vigente.json")
    shutil.copy(ENTRADA / "directorio.json", ALMACEN / "directorio.json")
    shutil.copy(ENTRADA / "calificaciones.jsonl", ALMACEN / "calificaciones.jsonl")
    v, n = golden()
    escribir_json(MUNDO, {"reloj": RELOJ})
    evs = leer_json(ENTRADA / "eventos.json")
    p = ALMACEN / "corpus" / "vigente.json"
    escribir_json(p, leer_json(p) | {"cola": evs["leido_hasta"]})       # hasta qué aviso llega la foto del corpus
    ya = [e | {"ocurrio": o} for e, o in zip(evs["avisos"], evs["ya_llegaron"])]
    escribir_jsonl(COLA, ya)
    # la llave de cada persona: en C11 la da el SSO de la empresa; aquí sale fija del correo, para que no cambie
    d = leer_json(ALMACEN / "directorio.json")
    escribir_json(TOKENS, {"dojo-" + hashlib.sha256(p.encode()).hexdigest()[:16]: p for p in d["personas"]})
    # lo de la estación 5, con su propio código (pipeline/construir.py y pipeline/alias.py vienen dados)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
    import alias
    import construir

    with contextlib.redirect_stdout(io.StringIO()):
        nombre = construir.construir("e5")
    assert nombre == VIGENTE, nombre
    # el vigente ya está inscrito en el carril y va al día (lo que dejó la estación 3)
    escribir_json(INDICES / nombre / "acl_viva.json", {"cursor": ya[-1]["n"], "docs": {
        e["doc_id"]: {"acl": e["acl"], "desde": e["ocurrio"]} for e in ya}})
    alias.apuntar("c11", nombre)
    c = leer_json(p)
    docs = {x["doc_id"] for x in c["chunks"].values()}
    print(f"✓ {hora(RELOJ)} (Ciudad de México): {c['version']} con {len(c['chunks'])} chunks de {len(docs)} documentos · "
          f"{len(d['personas'])} personas · {v} con {n} preguntas")
    print(f"  el alias c11 apunta a indices/{nombre}/ (e5-small, 384 dimensiones)")
    print(f"  la cola de permisos va en el aviso {ya[-1]['n']}; el corpus se leyó cuando iba en el {c['cola']}")
    print("  siguiente: python verificar.py mundo")
