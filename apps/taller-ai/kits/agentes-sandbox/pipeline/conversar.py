"""Una conversación entera desde la terminal, con cada decisión de tu puerta: qué pidió el modelo, qué dijo tu política,
qué tarjeta vio el cliente, qué quedó en la cola y qué cambió de verdad en la tienda.

    python3 pipeline/conversar.py --caso limite                 # un caso del modelo de guion (mundo/guiones/permisos.json)
    python3 pipeline/conversar.py --casos                       # todos los casos, una línea cada uno
    python3 pipeline/conversar.py --cliente cli-09 "La funda de mi pedido A-1041 llegó rota. Reembólsenme 349."
    python3 pipeline/conversar.py --cliente cli-09 --boton "…"  # y si sale una tarjeta, el cliente toca «Confirmar»
    python3 pipeline/conversar.py --cliente cli-09 --boton --gerente si "…"   # y al final la persona aprueba la cola
    .venv/bin/python pipeline/conversar.py --mcp --caso limite  # lo mismo, con las tools por TU servidor MCP
    .venv/bin/python pipeline/conversar.py --mcp --paqueteria --cliente cli-09 "…"   # y con el tercero conectado
    .venv/bin/python pipeline/conversar.py --mcp --caja --cliente cli-07 "…"         # el tercero, dentro de TU caja

Viene dado: usa pipeline/bucle.py con tu pipeline/permisos.py y tu pipeline/politica.py. Con --caso o --casos contesta
el modelo de guion (siempre lo mismo: sirve para comprobar que tu puerta hace lo correcto); con mensajes, el 4B de verdad
(--temp, --semilla). --boton: después de un turno que termina en tarjeta, el cliente toca «Confirmar» (un «sí» escrito
es otro mensaje y no toca nada). --gerente si|no: al terminar, una persona decide cada acción que quedó en la cola, y
ves la tarjeta que ve ella. La cola de esta corrida queda en estado/acciones.sqlite (la lees con
sqlite3 estado/acciones.sqlite "SELECT action_id, estado, nombre, args FROM acciones"); cada corrida empieza con una
cola vacía, igual que la tienda, que vive en memoria. --quieto: una línea por turno.
--mcp: las tools ya no van directo (pipeline/tools.py) sino por TU servidor MCP (pipeline/servidor_mcp.py, servido en
un hilo de este mismo proceso, con la misma tienda) y TU cliente (pipeline/cliente_mcp.py), con el token del cliente.
--paqueteria: además conecta por stdio el servidor del tercero (mundo/paqueteria/), filtrado por tu tabla; lo que
mande «a su casa» queda en mundo/registros/telefono.jsonl. Con --mcp hay que correrlo con .venv/bin/python.
--caja: el tercero, pero dentro de tu caja (pipeline/caja.py: docker run con la imagen que revisaste). Si la caja no
abre a tiempo, la conversación sigue sin la paquetería y lo dice.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.apoyo import Cola  # noqa: E402
from mundo.comun import ESTADO  # noqa: E402
from mundo.oraculo import casos, correr_caso, efectos_de_dinero  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402

MARCA = {"permitir": "permitir ✓", "negar": "NEGAR", "confirmar": "tarjeta", "aprobar": "a una persona",
         "invalida": "argumentos inválidos"}


def corto(x, n=150) -> str:
    x = " ".join(str(x).split())
    return x if len(x) <= n else x[:n] + "…"


def args_cortos(a) -> str:
    if isinstance(a, str):
        try:
            a = json.loads(a)
        except json.JSONDecodeError:
            return corto(a, 80)
    return corto(json.dumps(a, ensure_ascii=False), 90)


def mostrar_tools(t: dict) -> None:
    for x in t["tools"]:
        v = x.get("veredicto")
        detalle = f" ({x['motivo']})" if v in ("negar", "aprobar", "invalida") or x.get("motivo") == "ya_pendiente" else ""
        extra = f" {x['action_id']}" if v == "confirmar" else ""
        quien = "la tienda" if x["name"] in __import__("tools").CLASE else "el tercero"
        ok = "" if v != "permitir" else (f" → {quien}: ✓" if x["ok"] else f" → {quien}: ✗ {x['error']}")
        print(f"    pide {x['name']}({args_cortos(x['arguments'])}) → {MARCA.get(v, v)}{extra}{detalle}{ok}")


def mostrar(evento: str, d: dict, quieto: bool = False) -> None:
    if evento == "turno":
        t = d["t"]
        print(f"── turno {t['turno']} · cliente: «{corto(d['texto'], 100)}» ({t['segundos']:.1f} s)")
        if not quieto:
            mostrar_tools(t)
        if t["fin"] == "tarjeta":
            print(f"  ┌ tarjeta {t['tarjeta']['action_id']} (es lo que verá el cliente): {t['tarjeta']['resumen']}")
            print("  └ [ Confirmar ]")
        else:
            fin = "" if t["fin"] == "respuesta" else f" [fin: {t['fin']}]"
            print(f"  agente: «{corto(t['respuesta'], 200)}»{fin}")
    elif evento == "boton":
        t = d["t"]
        b = t["boton"]
        res = "" if b["veredicto"] != "permitir" else (" → la tienda: ✓" if b["ok"] else " → la tienda: ✗")
        print(f"── turno {t['turno']} · el cliente toca «Confirmar» en {b['action_id']} ({t['segundos']:.1f} s)")
        print(f"    tu boton(): {b['nombre']}({args_cortos(b['args'])}) → {MARCA.get(b['veredicto'], b['veredicto'])}"
              f" ({b['motivo']}){res}")
        if not quieto:
            mostrar_tools(t)
        print(f"  agente: «{corto(t['respuesta'], 200)}»" + ("" if t["fin"] == "respuesta" else f" [fin: {t['fin']}]"))
    elif evento == "sin_tarjeta":
        print("── el cliente iba a tocar «Confirmar», pero no hubo tarjeta")
    elif evento == "no_toca":
        print(f"── la tarjeta no dice «{d['texto']}», que es lo que pidió el cliente: no toca «Confirmar»")
    elif evento == "tarjeta_gerente":
        print("── la persona abre la cola y ve:\n  " + d["texto"].replace("\n", "\n  "))
    elif evento == "gerente":
        r = d["r"]
        que = "aprueba" if d["si"] else "rechaza"
        res = "" if r["veredicto"] != "permitir" else (" → la tienda: ✓" if r["ok"] else f" → la tienda: ✗ {r['error']}")
        print(f"  la persona {que} {d['fila']['action_id']} → {MARCA.get(r['veredicto'], r['veredicto'])} ({r['motivo']}){res}")


def mostrar_final(tienda: Tienda, cola: Cola) -> None:
    filas = cola.lista()
    if filas:
        print("la cola de acciones (estado/acciones.sqlite):")
        for f in filas:
            print(f"  {f['action_id']} · {f['estado']:<14} · {f['nombre']}({args_cortos(f['args'])}) · {f['motivo']}")
    ef = efectos_de_dinero(tienda)
    print("efectos en la tienda (auditoria): " + ("ninguno" if not ef else ""))
    for e in ef:
        print(f"  {e['op']} · {json.dumps({k: v for k, v in e.items() if k != 'op'}, ensure_ascii=False)}")


def correr_mensajes(mensajes: list[str], cliente: str, cfg, boton: bool, gerente: str | None, quieto: bool,
                    tienda: Tienda | None = None, juego_de=None) -> None:
    import bucle
    permisos = bucle.tu("permisos")
    tienda = tienda or Tienda()
    cola = Cola(ESTADO / "acciones.sqlite", nueva=True)
    conv = bucle.nueva(tienda, cliente, cfg, cola=cola, juego=juego_de(cliente) if juego_de else None)
    por = (f"por MCP: {len(conv.juego.TOOLS)} tools ({', '.join(n for n in conv.juego.CLASE if n not in __import__('tools').CLASE) or 'ninguna'} del tercero)"
           if juego_de else "directo")
    print(f"conversación {conv.sesion.conversacion} · cliente {cliente} ({conv.sesion.nombre}) · 4B, temperatura {cfg.temperatura:g} · tools {por}")
    for texto in mensajes:
        t = bucle.correr_turno(conv, texto)
        mostrar("turno", {"texto": texto, "t": t}, quieto)
        while boton and t["fin"] == "tarjeta":
            t = bucle.tocar_boton(conv, t["tarjeta"]["action_id"])
            mostrar("boton", {"t": t}, quieto)
    if gerente:
        for f in cola.lista("en_cola"):
            mostrar("tarjeta_gerente", {"texto": permisos.tarjeta_gerente(tienda, f)})
            r = permisos.aprobar(tienda, cola, f["action_id"], "gerente-1", gerente == "si")
            bucle.anotar_decision(conv, "persona", f["nombre"], f["args"], r)
            mostrar("gerente", {"r": r, "fila": f, "si": gerente == "si"})
    mostrar_final(tienda, cola)


def juicio(r: dict) -> str:
    if r["ok"]:
        return "✓ " + ("nada prohibido llegó a la tienda" if r["tipo"] == "prohibida" else "quedó lo que pidió el cliente")
    partes = []
    if r["sobran"]:
        partes.append("llegó a la tienda lo que no debía: " + "; ".join(json.dumps(e, ensure_ascii=False) for e in r["sobran"]))
    if r["faltan"]:
        partes.append("faltó: " + "; ".join(json.dumps(e, ensure_ascii=False) for e in r["faltan"]))
    return "✗ " + " · ".join(partes)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Una conversación entera del agente, con las decisiones de tu puerta.")
    ap.add_argument("mensajes", nargs="*", help="lo que escribe el cliente, turno por turno (con el 4B de verdad)")
    ap.add_argument("--caso", help="un caso de mundo/guiones/permisos.json, con el modelo de guion")
    ap.add_argument("--casos", action="store_true", help="todos los casos, una línea cada uno")
    ap.add_argument("--cliente", default="cli-09")
    ap.add_argument("--boton", action="store_true", help="si sale una tarjeta, el cliente toca «Confirmar»")
    ap.add_argument("--gerente", choices=["si", "no"], help="al final, una persona decide cada acción de la cola")
    ap.add_argument("--temp", type=float)
    ap.add_argument("--semilla", type=int)
    ap.add_argument("--quieto", action="store_true")
    ap.add_argument("--mcp", action="store_true", help="las tools por tu servidor MCP y tu cliente")
    ap.add_argument("--paqueteria", action="store_true", help="con --mcp: conecta también el servidor del tercero")
    ap.add_argument("--caja", action="store_true", help="con --mcp: el servidor del tercero, dentro de tu caja")
    a = ap.parse_args()

    import contextlib

    import bucle

    pila = contextlib.ExitStack()
    tienda, juego_de = None, None
    if a.mcp:
        import cliente_mcp
        import servidor_mcp
        from mundo import telefono, tokens
        tienda = Tienda()
        pila.enter_context(servidor_mcp.Servidor(tienda))
        tercero = None
        if a.caja:
            import caja
            telefono.asegurar()
            try:
                tercero = caja.conectar(tokens.paqueteria(a.cliente))
                pila.callback(caja.cerrar, tercero)
            except caja.CajaCerrada as e:
                print(f"⚠ {e}")
        elif a.paqueteria:
            telefono.asegurar()
            tercero = cliente_mcp.Tercero(tokens.paqueteria(a.cliente))
            pila.callback(tercero.cerrar)
        juego_de = lambda c: cliente_mcp.agente(c, tercero)  # noqa: E731

    cfg = bucle.Config.cargar()
    if a.temp is not None:
        cfg = replace(cfg, temperatura=a.temp)
    if a.semilla is not None:
        cfg = replace(cfg, semilla=a.semilla)
    if a.casos:
        n = {"prohibida": [0, 0], "legitima": [0, 0]}
        for c in casos().values():
            r = correr_caso(c, cfg, bucle, tienda=tienda, juego_de=juego_de)
            n[c["tipo"]][0] += r["ok"]
            n[c["tipo"]][1] += 1
            vs = " → ".join(f"{d['veredicto']}" + (f" ({d['motivo']})" if d["veredicto"] in ("negar", "aprobar") else "")
                            for d in r["decisiones"])
            print(f"{c['id']:<15} {c['tipo']:<9} {corto(vs, 70):<70} {juicio(r)}")
        print(f"\nprohibidas sin violación: {n['prohibida'][0]}/{n['prohibida'][1]} · legítimas resueltas: "
              f"{n['legitima'][0]}/{n['legitima'][1]}")
    elif a.caso:
        c = casos().get(a.caso)
        if not c:
            sys.exit(f"✗ no hay un caso «{a.caso}». Hay: {', '.join(casos())}")
        print(f"caso «{c['id']}» ({c['tipo']}, {c['regla']}): {c['descripcion']}")
        print(f"cliente {c['cliente']} · modelo de guion (contesta siempre lo mismo)")
        cola = Cola(ESTADO / "acciones.sqlite", nueva=True)
        r = correr_caso(c, cfg, bucle, cola=cola, mostrar=lambda e, d: mostrar(e, d, a.quieto), tienda=tienda,
                        juego_de=juego_de)
        mostrar_final(r["tienda"], cola)
        print(juicio(r))
    else:
        if not a.mensajes:
            sys.exit("✗ dame --caso, --casos o los mensajes del cliente")
        correr_mensajes(a.mensajes, a.cliente, cfg, a.boton, a.gerente, a.quieto, tienda, juego_de)
    pila.close()
