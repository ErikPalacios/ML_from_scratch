"""Lo que pasa en las fuentes: alguien escribe una página, abre un ticket o corrige una política.

    python mundo/cambios.py                    # el siguiente cambio de documento que falte, con la hora de este momento
    python mundo/cambios.py --todos            # todos los que falten
    python mundo/cambios.py --ver              # los que ya pasaron
    python mundo/cambios.py --renovar wiki     # le da a la ingesta una llave nueva para esa fuente

Cada cambio se anota en almacen/cambios/<fuente>.jsonl: {"n", "ocurrio", "doc_id", "titulo", "texto", "acl", "url", "que"}. Es
la bitácora de la fuente (en C11, su registro de cambios): la ingesta los pide por su API, con una llave que vence.
"""
from __future__ import annotations

import fcntl
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import CAMBIOS, CONECTORES, ENTRADA, FUENTES, ahora_utc, escribir_json, leer_json, leer_jsonl  # noqa: E402


def anotar(c: dict, ocurrio: str | None = None) -> dict:
    p = CAMBIOS / f"{c['fuente']}.jsonl"
    with open(p, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        c = c | {"n": len(leer_jsonl(p)) + 1, "ocurrio": ocurrio or ahora_utc()}
        f.write(json.dumps(c, ensure_ascii=False, sort_keys=True) + "\n")
    return c


def ya() -> list[dict]:
    return sorted((c for f in FUENTES for c in leer_jsonl(CAMBIOS / f"{f}.jsonl")), key=lambda c: c["ocurrio"])


if __name__ == "__main__":
    if "--ver" in sys.argv:
        for c in ya():
            print(f"  {c['fuente']} {c['n']} · {c['ocurrio'][:19]} UTC · {c['doc_id']} · {c['que']}")
        sys.exit(0)
    if "--renovar" in sys.argv:
        from mundo.crear import llave_de_conector

        f = sys.argv[-1]
        if f not in FUENTES:
            sys.exit(f"✗ las fuentes son: {', '.join(FUENTES)}")
        escribir_json(CONECTORES, leer_json(CONECTORES) | {f: llave_de_conector(f)})
        print(f"✓ la ingesta tiene una llave nueva para {f}: vence en 30 días")
        sys.exit(0)
    todos, van = leer_json(ENTRADA / "cambios.json")["cambios"], {(c["doc_id"], c["que"]) for c in ya()}
    faltan = [c for c in todos if (c["doc_id"], c["que"]) not in van]
    if not faltan:
        print("  no queda ningún cambio por mandar")
    for c in faltan if "--todos" in sys.argv else faltan[:1]:
        c = anotar(c)
        print(f"✎ {c['fuente']}: {c['que']}")
