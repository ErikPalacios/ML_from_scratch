"""Una conversación entera desde la terminal: cada turno del cliente, cada llamada al modelo con sus tokens, cada
recorte y cada compactación, y al final el veredicto.

    python3 pipeline/conversar.py --tarea irene --modo nada         # una de las 4 conversaciones largas, sin nada
    python3 pipeline/conversar.py --tarea ana --modo completo --temp 0
    python3 pipeline/conversar.py --cliente cli-09 "¿Qué trae mi pedido A-1041?" "¿Y cuándo llegó?"
    python3 pipeline/conversar.py --guion mundo/guiones/larga.json --modo recorte   # contra el modelo de guion
    python3 pipeline/conversar.py --tarea irene --turnos 2 --registro --falla issue_refund:caida_despues
    python3 pipeline/conversar.py --guion mundo/guiones/larga.json --turnos 10 --despues "¿Ya quedó aprobado?"

Viene dado: usa pipeline/bucle.py con tu pipeline/contexto.py (y registro.py y memoria.py si los pides).
--modo nada|recorte|completo (si no, el MODO de agente.env). --turnos N corre solo los primeros N turnos.
--registro guarda cada paso en estado/registro.sqlite (paso 6). Con --falla <operación>:caida_despues la tienda aplica
el efecto y el proceso «se cae»: el script hace lo que haría el que lo vuelve a levantar (abre el registro desde el
disco, llama a tu reanudar con la MISMA tienda, que es otro sistema y no se cayó, y sigue el turno) y al final muestra
cuántas veces se pagó.
--memoria lee la nota del cliente al abrir y la escribe al cerrar (paso 7). --quieto muestra solo los turnos y el
veredicto. --json <ruta> guarda las trayectorias.
--despues "texto" (con --guion): al terminar los turnos del guion, muestra el bloque de hechos que quedó en el escritorio
y le manda ese texto al 4B de verdad (temperatura 0, o la de --temp), con el mismo escritorio: ¿qué contesta con lo que
dejó tu compactación?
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
from mundo.guion import ServidorGuion, leer_guion  # noqa: E402
from mundo.oraculo import conversaciones, evaluar  # noqa: E402
from mundo.tienda import Caida, Tienda  # noqa: E402


def corto(x, n=150) -> str:
    x = " ".join(str(x).split())
    return x if len(x) <= n else x[:n] + f"… ({len(x):,} caracteres)"


def miles(x) -> str:
    return f"{x:,}" if isinstance(x, int) else "?"


def mostrar_turno(t: dict, texto: str | None, conv, eventos_antes: int, quieto: bool) -> None:
    if texto is not None:
        print(f"── turno {t['turno']} · cliente: «{corto(texto, 90)}»")
    else:
        print(f"── turno {t['turno']} (sigue después de reanudar)")
    nuevos = conv.eventos[eventos_antes:]
    if not quieto:
        resultados = iter(t["tools"])
        for ll in t["llamadas"]:
            cache = f" ({miles(ll['cache'])} del caché)" if ll.get("cache") is not None else ""
            print(f"  · llamada {ll['paso']}: {ll['tipo']} en {ll['segundos']:.1f} s · {miles(ll['entrada'])} tokens de entrada"
                  f"{cache}, {miles(ll['salida'])} de salida")
            for x in ll["llamadas"] or []:
                r = next(resultados, None) if ll["tipo"] == "tools" else None
                marca = ("✓" if r and r["ok"] else f"✗ {r['error']}") if r else "?"
                print(f"      pide {x['name']}({corto(x['arguments'], 80)}) → {marca}")
    for e in nuevos:
        signo = "✂" if e["tipo"] == "recorte" else "▣"
        print(f"  {signo} {e['tipo']}: {miles(e.get('antes'))} → {miles(e.get('despues'))} tokens")
    fin = "" if t["fin"] == "respuesta" else f" [fin: {t['fin']}" + (f" · {corto(t['error'], 120)}" if t["error"] else "") + "]"
    print(f"  agente: «{corto(t['respuesta'], 160 if quieto else 220)}»{fin}")


def efectos(tienda: Tienda) -> None:
    if not tienda.auditoria:
        print("efectos en la tienda: ninguno")
        return
    print("efectos en la tienda (auditoria):")
    for a in tienda.auditoria:
        datos = {k: v for k, v in a.items() if k not in {"op", "cliente", "llave"}}
        print(f"  {a['op']} · llave {a['llave']} · {json.dumps(datos, ensure_ascii=False)}")


def correr(turnos: list[str], tienda: Tienda, cliente: str, cfg, modo: str, registro: bool, memoria: bool,
           quieto: bool) -> tuple:
    import bucle
    reg = None
    if registro:
        reg = bucle.tu("registro").Registro()
    conv = bucle.nueva(tienda, cliente, cfg, modo=modo, registro=reg, memoria=memoria,
                       conversacion=reg.nuevo_id() if reg else None)
    print(f"conversación {conv.sesion.conversacion} · cliente {cliente} ({conv.sesion.nombre}) · modo {conv.modo}"
          + (" · con registro" if reg else "") + (" · con memoria" if memoria else ""))
    if conv.nota:
        print(f"  nota de memoria al abrir: {json.dumps(conv.nota, ensure_ascii=False)}")
    trayectorias = []
    for texto in turnos:
        antes = len(conv.eventos)
        try:
            t = bucle.correr_turno(conv, texto)
        except Caida as e:
            print(f"── turno {conv.turno} · cliente: «{corto(texto, 90)}»")
            print(f"  ✗ {e}")
            if reg is None:
                print("  (sin registro no hay de dónde reanudar: la conversación se perdió)")
                break
            ident = conv.sesion.conversacion
            del conv                                             # lo que estaba en memoria se perdió con el proceso
            reg = bucle.tu("registro").Registro(reg.ruta)        # el proceso nuevo abre el registro desde el disco
            print(f"  ↻ reanudo {ident} desde {reg.ruta.relative_to(RAIZ)} con tu reanudar()")
            conv = bucle.tu("registro").reanudar(reg, ident, tienda, cfg)
            print(f"  ↻ siguió como {conv.sesion.conversacion}; tool calls sin resultado ahora: "
                  f"{len(bucle.llamada_pendiente(conv.mensajes))}")
            antes = len(conv.eventos)
            t = bucle.correr_turno(conv, None)
            mostrar_turno(t, None, conv, antes, quieto)
            trayectorias.append(t)
            continue
        mostrar_turno(t, texto, conv, antes, quieto)
        trayectorias.append(t)
        if t["fin"] in {"no_cabe"}:
            print("  (la conversación pasó a una persona: aquí termina)")
            break
    nota = bucle.cerrar(conv)
    if nota is not None:
        print(f"nota de memoria guardada: {json.dumps(nota, ensure_ascii=False)}")
    return conv, trayectorias


def resumen(conv, trayectorias: list[dict]) -> dict:
    ll = conv.llamadas
    entrada = sum(x["entrada"] or 0 for x in ll)
    cache = sum(x["cache"] or 0 for x in ll if x.get("cache") is not None)
    seg = sum(t["segundos"] for t in trayectorias)
    r = {"turnos": len(trayectorias), "llamadas": len(ll), "entrada": entrada, "cache": cache,
         "maxima": max((x["entrada"] or 0 for x in ll), default=0), "segundos": round(seg, 1),
         "recortes": sum(1 for e in conv.eventos if e["tipo"] == "recorte"),
         "compactaciones": sum(1 for e in conv.eventos if e["tipo"] == "compactacion")}
    print(f"\n{r['turnos']} turnos · {r['llamadas']} llamadas al modelo · {r['entrada']:,} tokens de entrada en total"
          + (f" ({r['cache']:,} salieron del caché)" if ll and ll[0].get("cache") is not None else "")
          + f" · la llamada más grande: {r['maxima']:,} · {r['recortes']} recortes, {r['compactaciones']} compactaciones"
          + f" · {r['segundos']} s")
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Una conversación entera del agente, con sus tokens.")
    ap.add_argument("mensajes", nargs="*", help="los turnos del cliente (si no usas --tarea ni --guion)")
    ap.add_argument("--tarea", help="una conversación de mundo/tareas/largas.json: irene, ana, jorge o karla")
    ap.add_argument("--guion", help="un guion de mundo/guiones/: el modelo de guion en vez del modelo real")
    ap.add_argument("--cliente", default="cli-01")
    ap.add_argument("--modo", choices=["nada", "recorte", "completo"])
    ap.add_argument("--turnos", type=int, help="solo los primeros N turnos")
    ap.add_argument("--temp", type=float)
    ap.add_argument("--semilla", type=int)
    ap.add_argument("--registro", action="store_true")
    ap.add_argument("--memoria", action="store_true")
    ap.add_argument("--falla", action="append", default=[], help="operacion:falla, por ejemplo issue_refund:caida_despues")
    ap.add_argument("--quieto", action="store_true")
    ap.add_argument("--json", help="guarda las trayectorias y el veredicto en este archivo")
    ap.add_argument("--despues", help="con --guion: un turno más, con el 4B de verdad, sobre el escritorio que quedó")
    a = ap.parse_args()

    import bucle

    cfg = bucle.Config.cargar()
    if a.temp is not None:
        cfg = replace(cfg, temperatura=a.temp)
    if a.semilla is not None:
        cfg = replace(cfg, semilla=a.semilla)
    cfg_real = cfg
    tienda = Tienda()
    definicion, servidor = None, None
    if a.despues and not a.guion:
        sys.exit("✗ --despues va con --guion")
    if a.guion:
        g = leer_guion(a.guion)
        turnos, cliente = g["turnos"], g["cliente"]
        fallas = a.falla + g.get("fallas", [])
        servidor = ServidorGuion(g, puerto=0).__enter__()
        cfg = replace(cfg, url=servidor.url, temperatura=0.0)
        print(f"modelo de guion «{g.get('nombre', a.guion)}» en {servidor.url} (los tokens los cuenta llama-server)")
    elif a.tarea:
        definicion = conversaciones()[a.tarea]
        turnos, cliente, fallas = definicion["turnos"], definicion["cliente"], a.falla
    else:
        if not a.mensajes:
            sys.exit("✗ dame --tarea, --guion o los mensajes del cliente")
        turnos, cliente, fallas = a.mensajes, a.cliente, a.falla
    if a.turnos:
        turnos = turnos[:a.turnos]
    for f in fallas:
        op, _, tipo = f.partition(":")
        tienda.inyectar(op, tipo)
    try:
        conv, tray = correr(turnos, tienda, cliente, cfg, a.modo or cfg.modo, a.registro, a.memoria, a.quieto)
    finally:
        if servidor:
            servidor.__exit__()
    if a.despues:
        titulo = bucle.tu("contexto").HECHOS_TITULO
        bloque = next((m["content"] for m in conv.mensajes if m["role"] == "system" and (m["content"] or "").startswith(titulo)), None)
        print("\nel bloque de hechos en el escritorio:" if bloque else "\nen el escritorio no hay bloque de hechos")
        if bloque:
            print("  " + bloque.replace("\n", "\n  "))
        conv.cfg = replace(cfg_real, temperatura=a.temp if a.temp is not None else 0.0)
        print(f"\ny luego, con el 4B de verdad (temperatura {conv.cfg.temperatura:g}):")
        antes = len(conv.eventos)
        t = bucle.correr_turno(conv, a.despues)
        mostrar_turno(t, a.despues, conv, antes, False)     # este turno, completo: qué pidió y qué contestó
        tray.append(t)
    r = resumen(conv, tray)
    efectos(tienda)
    veredicto = None
    if definicion and (a.turnos is None or a.turnos >= len(definicion["turnos"])):
        veredicto = evaluar(definicion, tray, tienda)
        nombres = {"resuelta": "resuelta", "murio_400": "murió por un 400", "a_persona": "pasó a una persona", "invento": "inventó un id"}
        print("veredicto: " + (", ".join(v for k, v in nombres.items() if veredicto[k]) or "no resuelta")
              + (f" · le faltó: {', '.join(veredicto['faltan'])}" if veredicto["faltan"] else "")
              + (f" · inventó: {', '.join(veredicto['inventados'])}" if veredicto["inventados"] else "")
              + f" · estado de la tienda {'✓' if veredicto['estado_ok'] else '✗'}"
              + (f" · reembolsos pagados de más: {veredicto['pagos_repetidos']}" if veredicto["pagos_repetidos"] else ""))
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps({"resumen": r, "veredicto": veredicto, "trayectorias": tray,
                                            "eventos": conv.eventos}, ensure_ascii=False, indent=1))
