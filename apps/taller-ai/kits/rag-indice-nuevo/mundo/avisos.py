"""Manda el siguiente cambio de permisos a la cola, como lo haría el webhook de la fuente, con la hora de este momento.

    python mundo/avisos.py              # el siguiente que falte
    python mundo/avisos.py --hasta 5    # los que falten, hasta ese
    python mundo/avisos.py --ver        # los que ya llegaron
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import COLA, ENTRADA, leer_json, leer_jsonl  # noqa: E402


def mandar(hasta: int | None = None) -> list[dict]:
    van = len(leer_jsonl(COLA))
    todos = leer_json(ENTRADA / "eventos.json")["avisos"]
    nuevos = todos[van:hasta if hasta is not None else van + 1]
    for e in nuevos:
        e["ocurrio"] = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        with open(COLA, "a") as f:
            f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
        print(f"✉ aviso {e['n']} de {e['fuente']}: {e['que']}", flush=True)
        time.sleep(0.05)
    return nuevos


if __name__ == "__main__":
    if "--ver" in sys.argv:
        for e in leer_jsonl(COLA):
            print(f"  {e['n']} · {e['ocurrio'][:19]} UTC · {e['doc_id']} · {e['que']}")
    elif not mandar(int(sys.argv[2]) if sys.argv[1:2] == ["--hasta"] else None):
        print("  no queda ningún aviso por mandar")
