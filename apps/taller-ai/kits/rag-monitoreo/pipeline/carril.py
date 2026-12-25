"""Lo que escribiste en la estación 11: viene dado. El carril de permisos con más de un índice vivo. Cuando una fuente avisa que alguien perdió (o ganó) acceso a
un documento, la ACL nueva tiene que llegar a TODOS los índices que alguien podría usar: el vigente, el que se está
preparando y el anterior, al que quizá regreses. Cada uno lleva su propia cuenta de hasta qué aviso va.

    python pipeline/carril.py             # una pasada: aplica lo pendiente en cada índice inscrito
    python pipeline/carril.py --seguir    # una pasada cada carril.cada_s, para siempre (así lo corre mundo/procesos.py)
    python pipeline/carril.py --estado    # hasta qué aviso va cada índice

Contrato:
- indices/<nombre>/acl_viva.json = {"cursor": n, "docs": {doc_id: {"acl", "desde"}}}: la ACL vigente de los documentos
  que han tenido avisos, a qué hora cambió, y el n del último aviso que ya revisó. El Buscador la lee encima de la ACL
  con la que se construyó. No entra en el manifiesto: los archivos del índice no se tocan.
- poner_al_dia(estado, eventos) → (estado nuevo, aplicados). Recorre los eventos con n > estado["cursor"], en orden de n.
  Para cada uno: si el documento no está en docs, o su "desde" es anterior o igual a "ocurrio", guarda {"acl", "desde": ocurrio}
  y lo cuenta como aplicado; si lo que hay es más nuevo, no lo toca (los avisos pueden llegar en desorden: gana el más
  nuevo). Aplicado o no, el cursor avanza. No cambia el estado que recibe: devuelve otro.
- inscribir(nombre, cursor) → los eventos aplicados. Crea acl_viva.json del índice ya puesto al día desde ese cursor, de
  un solo jalón. El cursor es el del corpus con el que se construyó (corpus()["cola"]), NO el último de la cola. Los
  avisos hasta ese cursor ya vienen en el corpus y no cuentan como aplicados, pero sí van a docs: sin su hora, un aviso
  viejo que llegue tarde le ganaría a lo que el corpus ya traía.
- inscritos() → los nombres de los índices con acl_viva.json, en orden alfabético.
- aplicar(nombre) → los eventos aplicados a ese índice. Si no había nada pendiente, no escribe; si
  el índice ya no está (lo acaban de retirar), devuelve []. Cada uno queda en
  indices/carril.jsonl: {"indice", "n", "doc_id", "ocurrio", "aplicado": reloj()}.
- pasada() → {nombre: aplicados} de los que toca config carril.indices: "todos" = inscritos(); "vigente" = solo el del
  alias de config servicio.alias.
- atraso(nombre) → cuántos avisos de la cola le faltan (n > cursor). Un índice sin inscribir: ValueError.
- seguir(cada_s): una pasada y un latido (indices/carril.json: {"latido": reloj(), "pid"}) cada cada_s segundos. Si una
  pasada falla, lo dice y sigue con la próxima, pero sin latido: así se nota desde afuera.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _comun import INDICES, config, escribir_json, eventos, leer_json, reloj  # noqa: E402
from alias import resolver  # noqa: E402

VIVA = "acl_viva.json"


def poner_al_dia(estado: dict, evs: list[dict]) -> tuple[dict, list[dict]]:
    docs, cursor, aplicados = dict(estado["docs"]), estado["cursor"], []
    for e in sorted(evs, key=lambda e: e["n"]):
        if e["n"] <= cursor:
            continue
        hay = docs.get(e["doc_id"])
        if hay is None or hay["desde"] <= e["ocurrio"]:
            docs[e["doc_id"]] = {"acl": e["acl"], "desde": e["ocurrio"]}
            aplicados.append(e)
        cursor = e["n"]
    return {"cursor": cursor, "docs": docs}, aplicados


def _anotar(nombre: str, aplicados: list[dict]) -> None:
    if aplicados:
        with open(INDICES / "carril.jsonl", "a") as f:
            for e in aplicados:
                f.write(json.dumps({"indice": nombre, "n": e["n"], "doc_id": e["doc_id"], "ocurrio": e["ocurrio"],
                                    "aplicado": reloj()}, ensure_ascii=False) + "\n")


def inscribir(nombre: str, cursor: int) -> list[dict]:
    evs = eventos()
    foto, _ = poner_al_dia({"cursor": 0, "docs": {}}, [e for e in evs if e["n"] <= cursor])
    estado, aplicados = poner_al_dia({"cursor": cursor, "docs": foto["docs"]}, evs)
    escribir_json(INDICES / nombre / VIVA, estado)
    _anotar(nombre, aplicados)
    return aplicados


def inscritos() -> list[str]:
    return sorted(p.parent.name for p in INDICES.glob(f"*/{VIVA}"))


def aplicar(nombre: str) -> list[dict]:
    viejo = leer_json(INDICES / nombre / VIVA)
    if viejo is None:
        return []
    estado, aplicados = poner_al_dia(viejo, eventos())
    if estado != viejo and (INDICES / nombre).exists():
        escribir_json(INDICES / nombre / VIVA, estado)
        _anotar(nombre, aplicados)
    return aplicados


def pasada() -> dict[str, list[dict]]:
    c = config()
    cuales = c["carril"]["indices"]
    if cuales not in ("todos", "vigente"):
        raise ValueError(f"carril.indices tiene que ser todos o vigente, no {cuales}")
    nombres = inscritos() if cuales == "todos" else [resolver(c["servicio"]["alias"])]
    return {n: aplicar(n) for n in nombres}


def atraso(nombre: str) -> int:
    estado = leer_json(INDICES / nombre / VIVA)
    if estado is None:
        raise ValueError(f"{nombre} no está inscrito en el carril (falta {VIVA})")
    return sum(e["n"] > estado["cursor"] for e in eventos())


def _decir(hechos: dict[str, list[dict]]) -> None:
    for nombre, evs in hechos.items():
        for e in evs:
            print(f"✓ aviso {e['n']} · {e['doc_id']} · {e['que']} → {nombre}", flush=True)


def seguir(cada_s: float) -> None:
    while True:
        try:
            _decir(pasada())
            escribir_json(INDICES / "carril.json", {"latido": reloj(), "pid": os.getpid()})
        except Exception as e:  # noqa: BLE001 — un aviso o un config.yaml a medio escribir no lo tiran
            print(f"✗ {type(e).__name__}: {e}", flush=True)
        time.sleep(cada_s)


if __name__ == "__main__":
    if "--seguir" in sys.argv:
        seguir(config()["carril"]["cada_s"])
    if "--estado" not in sys.argv:
        hechos = pasada()
        _decir(hechos)
        if not any(hechos.values()):
            print("✓ nada pendiente en los índices que toca el carril")
    for n in inscritos():
        x = leer_json(INDICES / n / VIVA)
        print(f"  {n}: va en el aviso {x['cursor']} · le faltan {atraso(n)} · {len(x['docs'])} documento(s) con avisos")
