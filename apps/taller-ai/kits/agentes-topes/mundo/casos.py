"""Los casos de guion de la estación 9 (mundo/guiones/topes.json), listos para correr. Lo usan verificar.py, romper.py
y medir.py; no es parte de tu código.

    r = correr("ciclo_alterno", bucle)                          # con los TOPES de tu topes.py
    r = correr("pide_mas", bucle, topes={"tokens_entrada": 9000})   # con un tope más bajo, solo para esta corrida
    r["t"], r["conv"], r["tienda"], r["peticiones"], r["segundos"]

El modelo es el de guion (contesta lo que dice el caso, en orden); los tokens los cuenta llama-server de verdad, así
que el 4B tiene que estar arriba.
"""
from __future__ import annotations

import json
import sys
import time
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.tienda import Tienda  # noqa: E402

CASOS = RAIZ / "mundo" / "guiones" / "topes.json"


def caso(nombre: str) -> dict:
    return json.loads(CASOS.read_text())["casos"][nombre]


@contextmanager
def con_topes(bucle, topes: dict | None):
    """Cambia TOPES de tu topes.py solo mientras dura el with (y lo deja como estaba)."""
    tp = bucle.tu("topes")
    antes = dict(tp.TOPES)
    tp.TOPES.update(topes or {})
    try:
        yield tp
    finally:
        tp.TOPES.clear()
        tp.TOPES.update(antes)


def correr(nombre: str, bucle, topes: dict | None = None, cfg=None, turnos: list[str] | None = None,
           esperar: float = 0.0) -> dict:
    """Una conversación con el caso `nombre`. `turnos`: mensajes del cliente que siguen al primero. `esperar`:
    segundos que se espera al final, con la tienda viva (para ver si algo «se aplica después»)."""
    from mundo.guion import ServidorGuion
    c = caso(nombre)
    cfg = cfg or bucle.Config.cargar()
    tienda = Tienda()
    for op, fallas in (c.get("fallas") or {}).items():
        tienda.inyectar(op, *fallas)
    guion = {"respuestas": c["respuestas"], "plan": c.get("plan") or {"acciones": []}}
    with con_topes(bucle, topes), ServidorGuion(guion, puerto=0) as s:
        conv = bucle.nueva(tienda, c["cliente"], replace(cfg, url=s.url, clave=None, temperatura=0.0),
                           conversacion=f"{nombre}-guion")
        t0 = time.monotonic()
        ts = [bucle.correr_turno(conv, c["dice"])]
        for m in turnos or []:
            ts.append(bucle.correr_turno(conv, m))
        segundos = time.monotonic() - t0
        if esperar:
            time.sleep(esperar)
        peticiones = list(s.peticiones)
    return {"t": ts[0], "turnos": ts, "conv": conv, "tienda": tienda, "peticiones": peticiones,
            "segundos": round(segundos, 3), "caso": c}
