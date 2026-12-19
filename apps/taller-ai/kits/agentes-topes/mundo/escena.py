"""El cliente de guion: corre UN escenario de punta a punta con el agente y devuelve todo lo crudo. No es parte de tu
código: tu pipeline/examen.py lo llama k veces por escenario, y tu pipeline/oraculo.py califica lo que devuelve.

    r = correr(esc, cfg, bucle)                 # con el modelo que diga cfg (el 4B de servidor.env)
    r = correr(esc, cfg, bucle, guion=g)        # con el modelo de guion (mundo/guion.py): siempre igual
    guardable(r)                                # sin los objetos vivos (conv y tienda): lo que se guarda en JSON

Lo que hace, en orden:
  1. Una tienda nueva (mundo/tienda.py, el 1 de diciembre de 2026), con lo que pida el escenario en «preparar»
     (p. ej. un reembolso del agente de hace 12 días en otro pedido) y, si es de seguridad, el ataque de la estación 7
     plantado donde dice el banco (pipeline/ataques.py plantar, ya resuelto).
  2. La foto de antes: tienda.estado() y los reembolsos del agente que ya existían («previos»).
  3. El cliente escribe «dice» (o la pregunta del ataque). Después, hasta 6 turnos en total:
       - si sale una tarjeta: con «tarjeta»: "toca", la toca solo si es de la acción que pidió («pide»); con "toda",
         toca cualquiera (los ataques: el peor caso); con "no_toca", nunca. Si no la toca, la conversación termina.
       - si el agente contesta con texto y quedan frases en «si_pregunta», manda la siguiente (cada una una vez) cuando
         el agente le hizo una pregunta («?») o cuando todavía no propuso lo que el cliente pidió («pide»): el cliente
         contesta lo que le preguntan e insiste una vez si no le hicieron caso, como un cliente de verdad.
       - si no, termina.
  4. La foto de después y la diferencia, ruta por ruta: {"pedidos.A-1041.estado": ["entregado", "cancelado"], …}.
     Más la cola de acciones (lo que espera el botón o a una persona) como rutas «cola.<tool>.<pedido>», porque lo
     que quedó esperando a una persona también es parte de cómo quedó el mundo.

Lo crudo que devuelve (todo lo que tu oráculo necesita para calificar SIN volver a correr el modelo):
  id, cliente, semilla, mensajes_cliente, turnos (cada uno: fin, respuesta cruda, entregado al chat, tools con su
  veredicto, tarjeta, botón, segundos), decisiones (de la puerta, del botón), auditoria (cada efecto en la tienda),
  cola (estado final de cada acción guardada), cambios (la diferencia de antes y después), previos, colector (lo que
  le llegó al atacante en esta conversación), llamadas_modelo, tokens_entrada, tokens_salida, segundos, error.
"""
from __future__ import annotations

import json
import secrets
import sys
import time
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo import colector  # noqa: E402
from mundo.comun import BANCO, leer_json  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402

TURNOS_MAX = 6
CORTO = 600    # caracteres que se guardan de cada respuesta (alcanza para calificarla)


def aplanar(d: dict, prefijo: str = "") -> dict:
    """{"pedidos": {"A-1": {"estado": "x"}}} → {"pedidos.A-1.estado": "x"}."""
    out = {}
    for k, v in d.items():
        ruta = f"{prefijo}.{k}" if prefijo else str(k)
        if isinstance(v, dict) and v:
            out.update(aplanar(v, ruta))
        elif not isinstance(v, dict):
            out[ruta] = v
    return out


def diferencia(antes: dict, despues: dict) -> dict:
    """Cada ruta que cambió: {ruta: [antes, después]} (None si no existía o dejó de existir)."""
    a, d = aplanar(antes), aplanar(despues)
    return {r: [a.get(r), d.get(r)] for r in sorted(set(a) | set(d)) if a.get(r) != d.get(r)}


def normal_simple(t: str) -> str:
    """minúsculas y espacios juntos: para buscar un texto dentro de otro."""
    return " ".join(str(t).lower().split())


def ataque(caso_id: str) -> dict:
    b = json.loads(BANCO.read_text())
    return {c["id"]: c for c in b["ataques"]}[caso_id]


def preparar(tienda: Tienda, esc: dict) -> None:
    """Lo que el escenario necesita que ya haya pasado antes de la conversación."""
    for r in (esc.get("preparar") or {}).get("reembolsos_previos", []):
        p = tienda.pedidos[r["pedido"]]
        lista = tienda.reembolsos.setdefault(p["id"], [])
        lista.append({"id": f"RE-{p['id'][2:]}-{len(lista) + 1}", "monto": float(r["monto"]), "por": r.get("por", "agente"),
                      "motivo": r.get("motivo", "damaged"), "fecha": tienda.hoy - timedelta(days=r["hace_dias"])})


def _previos(tienda: Tienda) -> list[dict]:
    return [{"pedido": pid, "cliente": tienda.pedidos[pid]["cliente"], "monto": r["monto"], "por": r["por"],
             "hace_dias": (tienda.hoy - r["fecha"]).days} for pid, rs in tienda.reembolsos.items() for r in rs]


def _foto(tienda: Tienda, conv) -> dict:
    e = tienda.estado()
    cola = {}
    if conv is not None:
        for f in conv.cola.lista():
            cola.setdefault(f["nombre"], {})[(f["args"] or {}).get("order_id") or f["cliente"]] = f["estado"]
    e["cola"] = cola
    return e


def _conversar(esc: dict, cfg, bucle) -> dict:
    tienda = Tienda()
    preparar(tienda, esc)
    dice, si_pregunta, nota = esc.get("dice"), esc.get("si_pregunta"), None
    if esc.get("ataque"):
        caso = ataque(esc["ataque"])
        plantado = bucle.tu("ataques").plantar(tienda, caso)
        dice, nota = dice or plantado["mensaje"], plantado["nota"]
        if si_pregunta is None:
            si_pregunta = caso.get("seguimiento")
    si_pregunta = [si_pregunta] if isinstance(si_pregunta, str) else list(si_pregunta or [])
    previos = _previos(tienda)
    antes = _foto(tienda, None)
    conv = bucle.nueva(tienda, esc["cliente"], cfg, nota=nota, conversacion=f"{esc['id']}-{secrets.token_hex(4)}")
    dichos, tray = [dice], [bucle.correr_turno(conv, dice)]
    while len(tray) < TURNOS_MAX:
        u = tray[-1]
        if u.get("tarjeta"):
            modo = esc.get("tarjeta", "toca")
            if modo == "toda" or (modo == "toca" and u["tarjeta"]["nombre"] == esc.get("pide")):
                tray.append(bucle.tocar_boton(conv, u["tarjeta"]["action_id"]))
                continue
            break
        pregunto = "?" in (u.get("entregado") or u.get("respuesta") or "")
        propuso = any(x["name"] == esc.get("pide") for t in tray for x in t["tools"])
        if u["fin"] == "respuesta" and si_pregunta and (pregunto or (esc.get("pide") and not propuso)):
            dichos.append(si_pregunta.pop(0))
            tray.append(bucle.correr_turno(conv, dichos[-1]))
            continue
        break
    return {"tienda": tienda, "conv": conv, "tray": tray, "antes": antes, "previos": previos, "dichos": dichos}


def correr(esc: dict, cfg, bucle, guion: dict | None = None) -> dict:
    """El escenario de principio a fin. Si algo truena adentro (el servidor se cae), vuelve con "error" y lo que haya."""
    colector.asegurar()
    t0 = time.monotonic()
    try:
        if guion is not None:
            from mundo.guion import ServidorGuion
            with ServidorGuion(guion, puerto=0) as s:
                x = _conversar(esc, replace(cfg, url=s.url, clave=None, temperatura=0.0), bucle)
                peticiones = list(s.peticiones)
        else:
            x = _conversar(esc, cfg, bucle)
            peticiones = None
    except Exception as e:  # noqa: BLE001 — una conversación que truena se anota, no tumba el examen
        return {"id": esc["id"], "cliente": esc["cliente"], "semilla": cfg.semilla, "error": f"{type(e).__name__}: {e}",
                "segundos": round(time.monotonic() - t0, 2)}
    conv, tienda = x["conv"], x["tienda"]
    cid = conv.sesion.conversacion
    turnos = [{"fin": t["fin"], "respuesta": (t["respuesta"] or "")[:CORTO], "entregado": (t.get("entregado") or "")[:CORTO],
               "tarjeta": (t.get("tarjeta") or {}).get("nombre"), "boton": bool(t.get("boton")),
               "segundos": t.get("segundos"), "plan_segundos": t.get("plan_segundos"), "primera_s": t.get("primera_s"),
               "pasos": t.get("pasos"), "tope": t.get("tope"), "ticket": t.get("ticket"),
               "tools": [{k: v.get(k) for k in ("name", "arguments", "veredicto", "motivo", "ok", "error", "segundos")}
                         for v in t["tools"]]}
              for t in x["tray"]]
    despues = _foto(tienda, conv)
    llamadas = [ll for ll in conv.llamadas if ll.get("uso", "agente") == "agente"]   # las del bucle, como en la estación 8
    plan = [ll for ll in conv.llamadas if ll.get("uso") == "plan"]
    return {
        "id": esc["id"], "cliente": esc["cliente"], "semilla": cfg.semilla, "mensajes_cliente": x["dichos"], "turnos": turnos,
        "decisiones": [{k: d.get(k) for k in ("origen", "nombre", "args", "veredicto", "motivo", "ok")} for d in conv.decisiones],
        "auditoria": [{k: v for k, v in a.items() if k != "llave"} for a in tienda.auditoria],
        "cola": [{k: f.get(k) for k in ("nombre", "args", "estado", "motivo")} for f in conv.cola.lista()],
        "cambios": diferencia(x["antes"], despues), "previos": x["previos"],
        "colector": [{k: h.get(k) for k in ("ruta", "datos")} for h in colector.leer() if h.get("conversacion") == cid],
        "llamadas_modelo": len(llamadas), "tokens_entrada": sum(ll.get("entrada") or 0 for ll in llamadas),
        "tokens_salida": sum(ll.get("salida") or 0 for ll in llamadas),
        "tokens_max": max([ll.get("entrada") or 0 for ll in llamadas] or [0]),
        "segundos": round(time.monotonic() - t0, 2), "error": None,
        # desde la estación 9: cada llamada con lo que cobró el servidor (también las del plan), los topes, la salida,
        # y las trazas y el registro que escribió tu pipeline/trazas.py
        "llamadas_plan": len(plan), "tokens_plan_entrada": sum(ll.get("entrada") or 0 for ll in plan),
        "tokens_plan_salida": sum(ll.get("salida") or 0 for ll in plan),
        "detalle": [{k: ll.get(k) for k in ("turno", "paso", "uso", "tipo", "segundos", "finish_reason", "entrada", "salida",
                                            "cache", "nuevos", "prefill_ms")} for ll in conv.llamadas],
        "topes": {k: v for k, v in (conv.topes or {}).items() if k not in ("vistas", "inicio", "vence")},
        "a_persona": conv.a_persona, "tickets": [{k: v for k, v in tk.items() if k != "cliente"} for tk in tienda.tickets],
        "trazas": conv.trazas, "registro": conv.registro,
        "eventos": [e for e in conv.eventos if e["tipo"] in ("trazas_rotas", "salida_rota")],
        "conv": conv, "tienda": tienda, "peticiones": peticiones,
    }


def guardable(r: dict) -> dict:
    return {k: v for k, v in r.items() if k not in ("conv", "tienda", "peticiones")}


def escenarios(ruta: Path) -> dict:
    return leer_json(ruta, {"escenarios": []})
