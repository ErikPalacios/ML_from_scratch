"""Los cambios de permisos: lo que manda el webhook de cada fuente cuando alguien gana o pierde acceso a un documento.

    python mundo/avisos.py              # el siguiente que falte, con la hora de este momento
    python mundo/avisos.py --ver        # los últimos 10 que llegaron

avisar(fuente, doc_id, acl, que) manda uno cualquiera: es lo que usa tu sonda para quitarse y devolverse el permiso de su
canario. Todos van a la misma cola (almacen/eventos.jsonl), la que lee el carril.
"""
from __future__ import annotations

import fcntl
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import COLA, ENTRADA, ahora_utc, leer_json, leer_jsonl  # noqa: E402


def avisar(fuente: str, doc_id: str, acl: list, que: str) -> dict:
    with open(COLA, "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)              # la sonda y tú pueden escribir a la vez
        evs = leer_jsonl(COLA)
        e = {"n": evs[-1]["n"] + 1 if evs else 1, "ocurrio": ahora_utc(), "fuente": fuente, "doc_id": doc_id, "acl": acl, "que": que}
        f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
    return e


if __name__ == "__main__":
    evs = leer_jsonl(COLA)
    if "--ver" in sys.argv:
        for e in evs[-10:]:
            print(f"  {e['n']} · {e['ocurrio'][:19]} UTC · {e['doc_id']} · {e['que']}")
        sys.exit(0)
    van = {e["que"] for e in evs}
    falta = next((e for e in leer_json(ENTRADA / "eventos.json")["avisos"] if e["que"] not in van), None)
    if not falta:
        sys.exit("  no queda ningún aviso por mandar")
    e = avisar(falta["fuente"], falta["doc_id"], falta["acl"], falta["que"])
    print(f"✉ aviso {e['n']} de {e['fuente']}: {e['que']}")
