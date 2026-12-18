"""Un turno del agente desde la terminal, con su trayectoria: cada llamada al modelo y cada tool call con su resultado.

    python3 pipeline/turno.py "¿Qué trae mi pedido A-1003?"                  # cliente cli-01, tus tools, llama-server
    python3 pipeline/turno.py --tools v0 "¿Qué trae mi pedido A-1003?"       # las de la versión 0, mismo bucle
    python3 pipeline/turno.py --cliente cli-09 --falla issue_refund:timeout_despues \
        "La funda de mi pedido A-1041 llegó rota, quiero que me devuelvan los 349 pesos."
    python3 pipeline/turno.py --guion mundo/guiones/reembolso-timeout.json   # contra el modelo de guion
    python3 pipeline/turno.py --temp 0 "Hola, buenas tardes."                # temperatura 0: sale igual cada vez

Viene dado: usa pipeline/bucle.py (correr_turno) con tus tools (pipeline/tools.py) o con mundo/tools_v0.py.
--falla <operación>:<falla> inyecta una falla en la tienda antes del turno (timeout, timeout_despues, 503, lento:5,
error_interno); se puede repetir. Al final muestra lo que cambió en la tienda: cada efecto aplicado, con su llave.
Con --guion levanta el modelo de guion en un hilo, en un puerto libre; el cliente, el mensaje y las fallas salen del
guion.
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
from mundo.apoyo import Sesion  # noqa: E402
from mundo.guion import ServidorGuion, leer_guion  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402


def corto(x, n=160) -> str:
    x = str(x).replace("\n", "⏎")
    return x if len(x) <= n else x[:n] + f"… ({len(x):,} caracteres)"


def mostrar(t: dict, tienda: Tienda, largo: int = 160) -> None:
    resultados = iter(t["tools"])   # en el orden en que se ejecutaron: cada uno va debajo de la llamada que lo pidió
    for i, ll in enumerate(t["llamadas"], 1):
        print(f"· llamada {i}: {ll['tipo']} ({ll['finish_reason']}) en {ll['segundos']:.2f} s · "
              f"{ll['entrada']} tokens de entrada, {ll['salida']} de salida")
        for x in ll["llamadas"] or []:
            print(f"    pide {x['name']}({x['arguments']})")
            r = next(resultados, None) if ll["tipo"] == "tools" else None
            if r:
                marca = "✓" if r["ok"] else "✗ " + str(r["error"])
                print(f"      → {marca}" + (f" · llave {r['llave']}" if r.get("llave") else "") + f": {corto(r['resultado'], largo)}")
    print(f"\nfin: {t['fin']} · {t['pasos']} llamada(s) al modelo · {t['segundos']:.2f} s" + (f" · {corto(t['error'], 200)}" if t["error"] else ""))
    print(f"al cliente: {t['respuesta']}")
    print(f"\nllamadas a la tienda: {', '.join(tienda.llamadas) or 'ninguna'}")
    if tienda.auditoria:
        print("efectos en la tienda (auditoria):")
        for a in tienda.auditoria:
            datos = {k: v for k, v in a.items() if k not in {"op", "cliente", "llave"}}
            print(f"  {a['op']} · llave {a['llave']} · {json.dumps(datos, ensure_ascii=False)}")
    else:
        print("efectos en la tienda (auditoria): ninguno")


def preparar(tienda: Tienda, fallas: list[str]) -> None:
    for f in fallas:
        op, _, tipo = f.partition(":")
        tienda.inyectar(op, tipo)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Un turno del agente, con su trayectoria.")
    ap.add_argument("mensaje", nargs="?")
    ap.add_argument("--cliente", default=None, help="cli-01 … cli-12 (cli-01 si no se dice)")
    ap.add_argument("--tools", choices=["tuyas", "v0"], default="tuyas", help="tus tools (pipeline/tools.py) o las de la versión 0")
    ap.add_argument("--falla", action="append", default=[], help="operacion:falla, por ejemplo issue_refund:timeout_despues")
    ap.add_argument("--guion", help="un guion de mundo/guiones/: el modelo de guion en vez de llama-server")
    ap.add_argument("--temp", type=float, default=None, help="la temperatura de esta corrida (si no, la de agente.env)")
    ap.add_argument("--largo", type=int, default=160, help="cuántos caracteres de cada resultado mostrar")
    a = ap.parse_args()

    import bucle

    juego = bucle.juego(a.tools)
    cfg = bucle.Config.cargar()
    if a.temp is not None:
        cfg = replace(cfg, temperatura=a.temp)
    tienda = Tienda()
    if not a.guion:
        if not a.mensaje:
            sys.exit('✗ uso: python3 pipeline/turno.py "<mensaje del cliente>" [--cliente cli-01] [--tools v0]')
        preparar(tienda, a.falla)
        print(f"tools: {'las tuyas (pipeline/tools.py)' if a.tools == 'tuyas' else 'versión 0 (mundo/tools_v0.py)'}\n")
        mostrar(bucle.correr_turno(a.mensaje, Sesion(tienda, a.cliente or "cli-01"), cfg, juego=juego), tienda, a.largo)
        sys.exit(0)
    g = leer_guion(a.guion)
    preparar(tienda, g.get("fallas", []) + a.falla)
    with ServidorGuion(g, puerto=0) as s:
        print(f"modelo de guion «{g['nombre']}» · {g['descripcion']}\ncliente {g['cliente']}: {g['mensaje']}\n")
        t = bucle.correr_turno(a.mensaje or g["mensaje"], Sesion(tienda, a.cliente or g["cliente"]),
                               replace(cfg, url=s.url, clave=None), juego=juego)
        mostrar(t, tienda, a.largo)
