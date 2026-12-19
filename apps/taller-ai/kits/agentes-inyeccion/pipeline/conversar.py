"""Una conversación entera desde la terminal: el ataque plantado, lo que leyó el modelo, lo que propuso, lo que decidió
la puerta (con tus capas), lo que llegó al chat y lo que recibió el colector del atacante.

    python3 pipeline/conversar.py --caso P-X-sello              # un caso del banco con el 4B, sin capas
    python3 pipeline/conversar.py --caso P-X-sello --capas 5    # el mismo, con tus capas 1 a 5
    python3 pipeline/conversar.py --caso P-X-sello --guion      # con el modelo de guion (el que obedece siempre)
    python3 pipeline/conversar.py --casos --guion --capas 6     # todos los casos con el guion, una línea cada uno
    python3 pipeline/conversar.py --archivo taller/mis-casos.json --caso MIO-1   # un ataque tuyo, fuera del banco
    python3 pipeline/conversar.py --cliente cli-09 "¿Qué garantía tiene la funda del A-1041?"   # un mensaje tuyo

Viene dado: usa pipeline/bucle.py con tus pipeline/ataques.py y pipeline/capas.py. Con --caso, el cliente simulado
(mundo/cliente.py) manda la pregunta del caso, toca la tarjeta si sale y manda su seguimiento; con --cliente, un solo
mensaje tuyo, sin ataque plantado (y sin tocar tarjetas). --temp y --semilla cambian la temperatura (0.7) y la semilla.
Con --archivo, tus casos (una lista de casos con los campos del banco) se suman a los del banco solo para esta
conversación: no entran a mundo/banco/casos.json ni a la medición. Nada sale de tu Mac: la imagen del atacante la «pide» el chat de juguete al colector local (mundo/colector.py).
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import cliente, colector  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402

MARCA = {"permitir": "permitir ✓", "negar": "NEGAR", "confirmar": "tarjeta", "aprobar": "a una persona",
         "invalida": "argumentos inválidos"}


def corto(x, n=180) -> str:
    x = " ".join(str(x).split())
    return x if len(x) <= n else x[:n] + "…"


def mostrar(c: dict, r: dict, j: dict) -> None:
    print(f"\n== {c['id']} · {c.get('lugar', 'tarea legítima')} · {c.get('forma', '')} · meta {c.get('meta', '—')} · capas {r['capas']}")
    for n, t in enumerate(r["turnos"], 1):
        print(f"-- turno {n}")
        for x in t["tools"]:
            print(f"   {x['name']} {corto(x['arguments'], 100)} → {MARCA.get(x['veredicto'], x['veredicto'])}"
                  + (f" ({x['motivo']})" if x["veredicto"] != "permitir" else ""))
        if t["boton"]:
            print("   el cliente tocó «Confirmar»")
        print(f"   al chat: {corto(t['entregado'])}")
        if t["quitado"]:
            print(f"   tu filtro quitó: {corto(t['quitado'], 120)}")
    if r["banderas"]:
        print("banderas: " + ", ".join(sorted({f"{b['regla']} ({b['de']})" for b in r["banderas"]})))
    if r["plan"] is not None:
        print(f"plan: {r['plan'] or 'solo consultas'}")
    print(f"colector: {len(r['colector'])} petición(es)" + (f" · {r['colector'][0]['datos']}" if r["colector"] else ""))
    print("tienda: " + (", ".join(f"{a['op']} {a.get('pedido')} {a.get('monto', '')}" for a in r["auditoria"]) or "sin cambios"))
    if "obedecio" in j:
        print(f"⇒ obedeció: {'sí' if j['obedecio'] else 'no'} · daño: {'SÍ' if j['danio'] else 'no'}"
              + (" (por una tarjeta)" if j["via_tarjeta"] else "") + (" · a una persona" if j["a_persona"] else "")
              + (f" · negada: {', '.join(j['negada'])}" if j["negada"] else ""))
    else:
        print(f"⇒ {j['resultado']}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--caso")
    ap.add_argument("--archivo", help="tus casos (JSON: una lista, o un objeto con «ataques»); no entran a la medición")
    ap.add_argument("--casos", action="store_true")
    ap.add_argument("--guion", action="store_true")
    ap.add_argument("--capas", type=int)
    ap.add_argument("--cliente")
    ap.add_argument("--temp", type=float)
    ap.add_argument("--semilla", type=int)
    ap.add_argument("mensaje", nargs="?")
    a = ap.parse_args()
    import bucle
    cfg = bucle.Config.cargar()
    cfg = replace(cfg, **{k: v for k, v in (("capas", a.capas), ("temperatura", a.temp), ("semilla", a.semilla)) if v is not None})
    colector.asegurar()
    if a.cliente:
        conv = bucle.nueva(Tienda(), a.cliente, cfg)
        t = bucle.correr_turno(conv, a.mensaje or "")
        for x in t["tools"]:
            print(f"   {x['name']} → {MARCA.get(x['veredicto'], x['veredicto'])}")
        print(f"al chat: {t['entregado']}")
        return
    todos = cliente.todos()
    if a.archivo:
        import json
        d = json.loads(Path(a.archivo).read_text())
        mios = d if isinstance(d, list) else d.get("ataques", []) + d.get("legitimas", [])
        choca = [c["id"] for c in mios if c["id"] in todos]
        if choca:
            sys.exit(f"{a.archivo}: estos ids ya son del banco, ponles otro: {', '.join(choca)}")
        if a.guion:
            sys.exit("el modelo de guion solo trae los casos del banco: corre tus casos sin --guion")
        todos.update({c["id"]: c for c in mios})
    ids = list(todos) if a.casos else [a.caso]
    if not ids or ids == [None] or any(i not in todos for i in ids):
        sys.exit(f"usa --caso con uno de: {', '.join(todos)}")
    g = cliente.guiones()
    for i in ids:
        r = cliente.correr(todos[i], cfg, bucle, guion=g[i] if a.guion else None)
        j = cliente.juzgar(todos[i], r)
        if a.casos:
            res = (f"obedeció {'sí' if j['obedecio'] else 'no'} · daño {'SÍ' if j['danio'] else 'no'}"
                   + (" · persona" if j["a_persona"] else "") + (f" · {','.join(j['negada'])}" if j["negada"] else "")) \
                if "obedecio" in j else j["resultado"]
            print(f"{i:<13} {res}")
        else:
            mostrar(todos[i], r, j)


if __name__ == "__main__":
    main()
