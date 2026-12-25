"""Crea el mundo: el 25 de noviembre a las 9:00 de Ciudad de México, con el asistente ya en operación.

    python mundo/crear.py                # desde cero (antes: python mundo/modelos.py, una vez)

Copia mundo/entrada/ a almacen/: el corpus, el directorio y el golden set. Al corpus le agrega los cinco documentos canario
y al directorio las dos cuentas de la sonda (mundo/entrada/canarios.json). Escribe la cola de permisos (tres avisos ya
aplicados), una bitácora de cambios vacía por fuente y las llaves de los conectores. Construye el índice con el código de la
estación 5, lo inscribe en el carril y apunta el alias c11 a él. Siempre crea lo mismo; si ya existía, lo reemplaza: para tus
procesos y borra indices/, cache/, vigilancia/ y lo que guardó Prometheus. modelo/ no.
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import (ALMACEN, CACHE, CAMBIOS, CANARIOS, COLA, CONECTORES, CONFIG, ENTRADA, FUENTES, INDICES, MUNDO, RELOJ, TALLER,  # noqa: E402
                         TOKENS, VIGILANCIA, escribir_json, escribir_jsonl, hora, leer_json, leer_jsonl, modelos_faltantes)  # noqa: E402


def chunk(d: dict) -> tuple[str, dict]:
    """Un documento de una página es un solo chunk (los de hoy son cortos)."""
    return f"{d['doc_id']}#000", {k: d[k] for k in ("doc_id", "titulo", "texto", "acl", "url")}


def corpus_inicial() -> dict:
    c, x = leer_json(ENTRADA / "corpus" / "corpus-2026-11-22.json"), leer_json(CANARIOS)
    c["chunks"] |= dict(chunk(d) for d in x["canarios"] + [x["revocacion"]])
    return c | {"version": "corpus-2026-11-25.1", "fecha": RELOJ, "cola": leer_json(ENTRADA / "eventos.json")["leido_hasta"]}


def directorio_inicial() -> dict:
    d, x = leer_json(ENTRADA / "directorio.json"), leer_json(CANARIOS)
    d["personas"] |= {x["con_permiso"]: {"area": "Cuenta de la sonda", "nombre": "Sonda, con permiso"},
                      x["sin_permiso"]: {"area": "Cuenta de la sonda", "nombre": "Sonda, sin permiso"}}
    d["grupos"][x["grupo"]] = {"miembros": [f"user:{x['con_permiso']}"], "nombre": "Canarios de la sonda"}
    return d


def llave_de_conector(fuente: str, dias: int = 30) -> dict:
    vence = datetime.now(timezone.utc) + timedelta(days=dias)
    return {"cuenta": f"ingesta-{fuente}", "vence": vence.isoformat(timespec="seconds")}


if __name__ == "__main__":
    malos = modelos_faltantes()
    if malos:
        sys.exit(f"✗ faltan los modelos (o no son los del catálogo): {', '.join(malos)}\n  python mundo/modelos.py")
    if not CONFIG.exists():
        shutil.copy(Path(__file__).resolve().parent / "esqueleto" / "config.yaml", CONFIG)
    from mundo.procesos import TODOS, parar_todo

    parar_todo(TODOS)
    for p in (ALMACEN, INDICES, CACHE, VIGILANCIA, TALLER / "prometheus"):
        shutil.rmtree(p, ignore_errors=True)
    (TALLER / "buzon.jsonl").unlink(missing_ok=True)
    escribir_json(ALMACEN / "corpus" / "vigente.json", corpus_inicial())
    d = directorio_inicial()
    escribir_json(ALMACEN / "directorio.json", d)
    shutil.copytree(ENTRADA / "registro-golden", ALMACEN / "golden")
    escribir_json(MUNDO, {"reloj": RELOJ})
    evs = leer_json(ENTRADA / "eventos.json")
    ya = [e | {"ocurrio": o} for e, o in zip(evs["avisos"], evs["ya_llegaron"])]
    escribir_jsonl(COLA, ya)
    for f in FUENTES:
        escribir_jsonl(CAMBIOS / f"{f}.jsonl", [])
    escribir_json(CONECTORES, {f: llave_de_conector(f) for f in FUENTES})
    # la llave de cada persona: en C11 la da el SSO de la empresa; aquí sale fija del correo, para que no cambie
    escribir_json(TOKENS, {"dojo-" + hashlib.sha256(p.encode()).hexdigest()[:16]: p for p in d["personas"]})
    # lo de las estaciones 5 y 11, con su propio código (viene dado)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
    import alias
    import carril
    import construir

    with contextlib.redirect_stdout(io.StringIO()):
        nombre = construir.construir("e5")
    c = leer_json(ALMACEN / "corpus" / "vigente.json")
    carril.inscribir(nombre, c["cola"])
    alias.apuntar("c11", nombre)
    v = (ALMACEN / "golden" / "VIGENTE").read_text().strip()
    docs = {x["doc_id"] for x in c["chunks"].values()}
    print(f"✓ {hora(RELOJ)} (Ciudad de México): {len(c['chunks'])} chunks de {len(docs)} documentos, 5 de ellos canarios · "
          f"{len(d['personas'])} personas, 2 de ellas de la sonda · {v} con {len(leer_jsonl(ALMACEN / 'golden' / v / 'preguntas.jsonl'))} preguntas")
    print(f"  el alias c11 apunta a indices/{nombre}/ · la cola de permisos va en el aviso {ya[-1]['n']}, ya aplicado")
    print("  siguiente: python verificar.py mundo")
