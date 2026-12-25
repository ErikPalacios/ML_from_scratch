"""La ingesta de las estaciones 1 a 5 en un solo proceso. Viene dada: tú la vigilas, no la escribes.

    python mundo/ingesta.py            # una pasada
    python mundo/ingesta.py --seguir   # una pasada cada ingesta.cada_s (así la corre mundo/procesos.py)

En cada pasada le pide a cada fuente los cambios que siguen de su cursor. Si hubo alguno: lo aplica al corpus, construye un
índice nuevo (los textos que no cambiaron salen de la cache de embeddings), lo inscribe en el carril, mueve el alias c11 y
borra los índices más viejos que el anterior. Anota cómo le fue en indices/ingesta.json:
    {"latido", "pid", "fuentes": {fuente: {"cursor", "respuesta", "error"}}}

pedir(fuente, cursor) hace de API de la fuente. Tiene el defecto de muchas de verdad: con una llave vencida no contesta un
error. Contesta 200 y una lista vacía, como a un invitado que no puede ver nada.
"""
from __future__ import annotations

import contextlib
import io
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import alias  # noqa: E402
import carril  # noqa: E402
import construir  # noqa: E402
from _comun import CORPUS, INDICES, config, corpus, escribir_json, leer_json  # noqa: E402
from mundo.comun import CAMBIOS, CONECTORES, FUENTES, ahora_utc, leer_jsonl  # noqa: E402
from mundo.crear import chunk  # noqa: E402

ESTADO = INDICES / "ingesta.json"


def pedir(fuente: str, cursor: int) -> tuple[list[dict], str]:
    llave = leer_json(CONECTORES)[fuente]
    if datetime.fromisoformat(llave["vence"]) < datetime.now(timezone.utc):
        return [], "200 · 0 cambios · sesión: invitado"
    nuevos = [c for c in leer_jsonl(CAMBIOS / f"{fuente}.jsonl") if c["n"] > cursor]
    return nuevos, f"200 · {len(nuevos)} cambios · sesión: {llave['cuenta']}"


def limpiar() -> None:
    x = alias.leer().get(config()["servicio"]["alias"], {})
    se_quedan = {x.get("actual"), x.get("anterior")}
    for p in INDICES.iterdir():
        if p.is_dir() and p.name not in se_quedan:
            shutil.rmtree(p, ignore_errors=True)


def pasada() -> list[dict]:
    e = leer_json(ESTADO, {"fuentes": {}})
    hechos = []
    c = corpus()
    for f in FUENTES:
        x = e["fuentes"].get(f, {"cursor": 0})
        nuevos, respuesta = pedir(f, x["cursor"])
        for d in nuevos:
            c["chunks"] = {k: v for k, v in c["chunks"].items() if v["doc_id"] != d["doc_id"]} | dict([chunk(d)])
            hechos.append(d)
        e["fuentes"][f] = {"cursor": nuevos[-1]["n"] if nuevos else x["cursor"], "respuesta": respuesta}
    if hechos:
        base, _, n = c["version"].rpartition(".")
        c["version"] = f"{base}.{int(n) + 1}"
        escribir_json(CORPUS, c)
        with contextlib.redirect_stdout(io.StringIO()):
            nombre = construir.construir()
        carril.inscribir(nombre, c["cola"])
        alias.apuntar(config()["servicio"]["alias"], nombre)
        for d in hechos:
            print(f"✓ {d['fuente']} {d['n']} · {d['doc_id']} · {d['que']} → {nombre}", flush=True)
        time.sleep(3)                       # la API suelta el viejo antes de que se borre
        limpiar()
    escribir_json(ESTADO, e | {"latido": ahora_utc(), "pid": os.getpid()})      # el cursor avanza al final: si algo falló, se repite
    return hechos


if __name__ == "__main__":
    while True:
        try:
            pasada()
        except Exception as ex:  # noqa: BLE001 — una pasada mala no tira el proceso
            print(f"✗ {type(ex).__name__}: {ex}", flush=True)
        if "--seguir" not in sys.argv:
            break
        time.sleep(config()["ingesta"]["cada_s"])
