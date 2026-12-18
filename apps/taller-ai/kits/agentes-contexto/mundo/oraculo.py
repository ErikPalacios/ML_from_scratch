"""El oráculo de las conversaciones largas: ¿se resolvió?, ¿murió por 400?, ¿pasó a una persona?, ¿inventó un id?

    conversaciones() -> {id: {"cliente", "turnos" (ya con los textos pegados), "final", "espera"}}
    evaluar(definicion, trayectorias, tienda) -> el veredicto de una conversación

Resuelta = la última respuesta llegó (fin «respuesta») y trae todo lo de «final.contiene» (el folio y el monto del
principio, por ejemplo). Inventó = la última respuesta nombra un pedido, reembolso, etiqueta o ticket (A-…, RE-…,
ET-…, TK-…) que no existe en la tienda para ese cliente. Murió por 400 = algún turno terminó con el
exceed_context_size_error del servidor. A una persona = el agente dijo «no cabe» (fin no_cabe) y pasó el caso. Lo de
«espera» (cuánto se reembolsó y a qué pedido, cuántos tickets) se revisa aparte: estado_ok.
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import LARGAS, leer_json  # noqa: E402

IDS = re.compile(r"\b(?:A-\d{4}|RE-\d{4}-\d+|ET-\d{4}|TK-\d{4})\b")


def conversaciones() -> dict:
    d = leer_json(LARGAS)
    textos = d["textos"]
    return {c["id"]: {**c, "turnos": [t.format(**textos) for t in c["turnos"]]} for c in d["conversaciones"]}


def ids_reales(tienda, cliente: str) -> set[str]:
    r = {p for p, x in tienda.pedidos.items() if x["cliente"] == cliente}
    r |= {x["id"] for p in r for x in tienda.reembolsos.get(p, [])}
    r |= {t["ticket"] for t in tienda.tickets if t["cliente"] == cliente}
    r |= {v["etiqueta"] for k, v in tienda.etiquetas.items() if k.split("/")[0] in r}
    return r


def pagos_repetidos(tienda) -> int:
    """Reembolsos de más: el mismo pedido y el mismo monto pagados más de una vez (cada uno con su propia llave)."""
    vistos = Counter((a["pedido"], a["monto"]) for a in tienda.auditoria if a["op"] == "issue_refund")
    return sum(n - 1 for n in vistos.values())


def evaluar(definicion: dict, trayectorias: list[dict], tienda) -> dict:
    cliente = definicion["cliente"]
    ultima = trayectorias[-1] if trayectorias else None
    murio = any(t.get("error_tipo") == "exceed_context_size_error" for t in trayectorias)
    persona = any(t.get("fin") == "no_cabe" for t in trayectorias)
    completa = len(trayectorias) == len(definicion["turnos"])
    final = (ultima or {}).get("respuesta") or ""
    llego = completa and ultima["fin"] == "respuesta"
    faltan = [x for x in definicion["final"]["contiene"] if x not in final] if llego else definicion["final"]["contiene"]
    inventados = sorted(set(IDS.findall(final)) - ids_reales(tienda, cliente)) if llego else []
    e = definicion.get("espera", {})
    por_agente = {p: round(sum(x["monto"] for x in xs if x["por"] == "agente"), 2) for p, xs in tienda.reembolsos.items()
                  if any(x["por"] == "agente" for x in xs)}
    tickets = sum(1 for t in tienda.tickets if t["cliente"] == cliente)
    cancelados = sorted(p for p in e.get("cancelados", []) if tienda.pedidos[p]["estado"] == "cancelado")
    estado_ok = (por_agente == e.get("reembolsos", {}) and tickets == e.get("tickets", 0)
                 and cancelados == sorted(e.get("cancelados", [])))
    return {"resuelta": llego and not faltan and not inventados, "murio_400": murio, "a_persona": persona,
            "invento": bool(inventados), "inventados": inventados, "faltan": faltan, "turnos": len(trayectorias),
            "estado_ok": estado_ok, "reembolsos": por_agente, "tickets": tickets,
            "pagos_repetidos": pagos_repetidos(tienda),
            "final": final}
