"""Un turno de tu agente desde la terminal, con su trayectoria: cada llamada al modelo y cada tool call.

    python3 pipeline/turno.py "¿Qué trae mi pedido A-1003?"                 # cliente cli-01, contra llama-server
    python3 pipeline/turno.py --cliente cli-12 "¿Qué trae mi último pedido?"
    python3 pipeline/turno.py --temp 0 "Hola, buenas tardes."                # temperatura 0: sale igual cada vez
    python3 pipeline/turno.py --guion mundo/guiones/02-dos-llamadas.json     # contra el modelo de guion
    python3 pipeline/turno.py --guion mundo/guiones/02-dos-llamadas.json --peticiones   # y lo que le llegó
    python3 pipeline/turno.py --a-mano "¿Qué trae mi pedido A-1003?"         # paso 2: sin el campo tools

Viene dado: usa tu pipeline/bucle.py (correr_turno) y, con --a-mano, tu pipeline/a_mano.py. Con --guion levanta el
modelo de guion en un hilo, en un puerto libre, y el cliente y el mensaje salen del guion.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.guion import ServidorGuion, leer_guion  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402
from mundo.tools import Sesion  # noqa: E402


def corto(x, n=150) -> str:
    x = str(x).replace("\n", "⏎")
    return x if len(x) <= n else x[:n] + "…"


def mostrar(t: dict) -> None:
    for i, ll in enumerate(t["llamadas"], 1):
        print(f"· llamada {i}: {ll['tipo']} ({ll['finish_reason']}) en {ll['segundos']:.2f} s · "
              f"{ll['entrada']} tokens de entrada, {ll['salida']} de salida")
        for x in ll["llamadas"] or []:
            print(f"    pide {x['name']}({x['arguments']})  id {x['id']}")
    for x in t["tools"]:
        print(f"  → {x['name']} {'✓' if not x['error'] else '✗ ' + x['error']}: {corto(x['resultado'])}")
    print(f"\nfin: {t['fin']} · {t['pasos']} llamada(s) al modelo · {t['segundos']:.2f} s" + (f" · {corto(t['error'], 200)}" if t["error"] else ""))
    print(f"al cliente: {t['respuesta']}")


def a_mano(texto: str, cliente: str, temperatura: float) -> None:
    """Una sola llamada SIN el campo tools: tu prompt_tools() va en el mensaje de sistema y tu extraer() lee lo que el
    modelo escriba. No usa tu bucle.llamar() (eso es el paso 3): habla directo con llama-server."""
    import a_mano as am
    import bucle

    from mundo.comun import leer_env, pedir

    mensajes = bucle.mensajes_iniciales(Sesion(Tienda(), cliente))
    mensajes[0] = {"role": "system", "content": bucle.SISTEMA + "\n\n" + am.prompt_tools(bucle.TOOLS)}
    t0 = time.time()
    st, r = pedir("/v1/chat/completions", {"model": leer_env().get("ALIAS", "agente"), "messages": mensajes + [{"role": "user", "content": texto}],
                                            "temperature": temperatura, "seed": 0, "max_tokens": 512})
    if st != 200:
        sys.exit(f"✗ HTTP {st}: {r}")
    c, u = r["choices"][0], r.get("usage") or {}
    print(f"· sin el campo tools: {time.time() - t0:.2f} s · {u.get('prompt_tokens')} tokens de entrada, "
          f"{u.get('completion_tokens')} de salida · finish_reason {c.get('finish_reason')}")
    escrito = c["message"].get("content") or ""
    print(f"lo que escribió el modelo:\n{escrito}\n")
    llamadas, errores = am.extraer(escrito)
    print(f"extraer() → llamadas: {json.dumps(llamadas, ensure_ascii=False)}\n            errores: {errores}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Un turno de tu agente, con su trayectoria.")
    ap.add_argument("mensaje", nargs="?")
    ap.add_argument("--cliente", default=None, help="cli-01 … cli-12 (cli-01 si no se dice)")
    ap.add_argument("--guion", help="un guion de mundo/guiones/: el modelo de guion en vez de llama-server")
    ap.add_argument("--peticiones", action="store_true", help="con --guion: los mensajes role: tool que recibió cada petición")
    ap.add_argument("--temp", type=float, default=None, help="la temperatura de esta corrida (si no, la de agente.env)")
    ap.add_argument("--a-mano", dest="a_mano", action="store_true", help="una sola llamada sin el campo tools (paso 2)")
    a = ap.parse_args()

    import bucle

    if a.a_mano:
        a_mano(a.mensaje or "¿Qué trae mi pedido A-1003?", a.cliente or "cli-01", 0.7 if a.temp is None else a.temp)
        sys.exit(0)
    cfg = bucle.Config.cargar()
    if a.temp is not None:
        cfg = replace(cfg, temperatura=a.temp)
    if not a.guion:
        if not a.mensaje:
            sys.exit('✗ uso: python3 pipeline/turno.py "<mensaje del cliente>" [--cliente cli-01]')
        mostrar(bucle.correr_turno(a.mensaje, Sesion(Tienda(), a.cliente or "cli-01"), cfg))
        sys.exit(0)
    g = leer_guion(a.guion)
    with ServidorGuion(g, puerto=0) as s:
        print(f"modelo de guion «{g['nombre']}» · {g['descripcion']}\ncliente {g['cliente']}: {g['mensaje']}\n")
        t = bucle.correr_turno(a.mensaje or g["mensaje"], Sesion(Tienda(), a.cliente or g["cliente"]), replace(cfg, url=s.url, clave=None))
        mostrar(t)
        if a.peticiones:
            print("\nlo que recibió el modelo de guion, petición por petición (los role: tool nuevos de cada una):")
            for i, p in enumerate(s.peticiones, 1):
                ms = p["messages"]
                ult = max([k for k, m in enumerate(ms) if m["role"] == "assistant"], default=len(ms))
                tools = [m for m in ms[ult + 1:] if m["role"] == "tool"]
                print(f"  petición {i}: {len(p['messages'])} mensajes · " + ("; ".join(
                    f"tool_call_id {m.get('tool_call_id')} ← {corto(m['content'], 60)}" for m in tools) or "sin resultados de tools"))
