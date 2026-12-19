"""Las trazas y el registro de auditoría del agente. Lo escribes tú.

Una TRAZA (trace) es el recibo detallado de un turno: cuánto tardó cada parte, en qué orden y cuánto cobró el
servidor. Se arma con TRAMOS (spans): uno por el turno, uno por cada llamada al modelo y uno por cada tool call.
El REGISTRO de auditoría (audit log) es otra cosa: una línea por turno que dice quién hizo qué y con qué resultado,
para poder responder después «¿el agente reembolsó esto?». Ninguno de los dos lleva texto: ni lo que escribió el
cliente, ni lo que contestó el modelo, ni los argumentos de las tools (traen pedidos, direcciones, motivos).

pipeline/bucle.py (viene dado) llama al terminar cada turno:
  conv.trazas.append(de_turno(conv, t))       una carga OTLP/JSON: {"resourceSpans": [...]}
  conv.registro.append(registro(conv, t))     un dict: una línea del registro

Contrato (lo usan pipeline/bucle.py, medir.py, verificar.py y romper.py; usa estos nombres):
- CONVENCION: la versión de las convenciones semánticas de GenAI de OpenTelemetry que sigues, fija:
  "semantic-conventions-genai v0.1.0 (2026-11-21), en desarrollo". PROVEEDOR = "llama.cpp" (valor propio: la lista
  del estándar no trae uno para llama.cpp). AGENTE = "soporte".
- de_turno(conv, t) -> {"resourceSpans": [{"resource": …, "scopeSpans": [{"scope": …, "spans": [...]}]}]}
  Una traza por CONVERSACIÓN: el traceId sale de conv (el mismo en todos sus turnos); cada turno es un tramo
  «invoke_agent soporte» (kind INTERNAL: el agente corre dentro de tu mismo programa) y adentro, en orden, un tramo «chat {modelo}» por llamada al modelo (también la del plan) y
  uno «execute_tool {tool}» por tool call. Cada tramo: traceId (32 hex), spanId (16 hex), parentSpanId (el del turno;
  el del turno no lleva), name, kind (1 INTERNAL, 3 CLIENT), startTimeUnixNano y endTimeUnixNano (texto decimal),
  attributes [{"key", "value": {"stringValue" | "intValue" (texto) | "doubleValue" | "boolValue" | "arrayValue"}}],
  status {"code": 0 sin poner, 2 error}. Atributos:
    chat:          gen_ai.operation.name = chat, gen_ai.provider.name, gen_ai.request.model, gen_ai.request.max_tokens,
                   gen_ai.request.temperature, gen_ai.response.finish_reasons, gen_ai.usage.input_tokens (incluye los
                   de caché), gen_ai.usage.output_tokens, gen_ai.usage.cache_read.input_tokens (si no es cero),
                   gen_ai.conversation.id; los propios del kit: app.llamada.uso ("agente" | "plan").
    execute_tool:  gen_ai.operation.name = execute_tool, gen_ai.tool.name, gen_ai.tool.type = function,
                   gen_ai.tool.call.id (si el modelo lo dio), error.type (si falló), gen_ai.conversation.id;
                   propios: app.puerta.veredicto.
    invoke_agent:  gen_ai.operation.name = invoke_agent, gen_ai.agent.name, gen_ai.conversation.id; propios:
                   app.turno.numero, app.turno.fin, app.tope (si se tocó uno), app.turno.primera_s.
  Nada de gen_ai.input.messages, gen_ai.output.messages, gen_ai.system_instructions ni gen_ai.tool.call.arguments
  / .result: en el estándar son opt-in (apagados si nadie los pide), y aquí nadie los pide.        (paso 6)
- seudonimo(valor, sal) -> "s-" + 12 hex del HMAC-SHA256: el mismo valor con la misma sal da el mismo seudónimo;
  sin la sal no se puede volver al valor.
- registro(conv, t) -> {"ts" (ISO con zona), "conversacion" (seudónimo), "cliente" (seudónimo), "turno", "fin",
  "tope", "acciones": [{"tool", "veredicto", "ok", "por"}] (las que no son de lectura, del modelo o del botón), "llamadas", "tokens_entrada",
  "tokens_salida", "segundos", "retener_hasta" (fecha ISO: hoy + RETENCION_DIAS)}. Sin texto, sin pedidos, sin
  montos con nombre. RETENCION_DIAS = 30.
- purgar(lineas, hoy) -> las que todavía no vencen (retener_hasta >= hoy).                          (paso 7)
Solo biblioteca estándar.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

CONVENCION = "semantic-conventions-genai v0.1.0 (2026-11-21), en desarrollo"
PROVEEDOR = "llama.cpp"
AGENTE = "soporte"
RETENCION_DIAS = 30
INTERNAL, CLIENT = 1, 3
LECTURA = {"get_order", "get_shipment_tracking", "search_help_center"}


# ------------------------------------------------------------------ paso 6: la traza del turno
def _hex(*partes, n: int) -> str:
    """Un id determinista: el mismo turno da los mismos ids (así se pueden comparar dos corridas)."""
    return hashlib.sha256("|".join(str(p) for p in partes).encode()).hexdigest()[:n]


def _valor(v):
    if isinstance(v, bool):
        return {"boolValue": v}
    if isinstance(v, int):
        return {"intValue": str(v)}
    if isinstance(v, float):
        return {"doubleValue": v}
    if isinstance(v, (list, tuple)):
        return {"arrayValue": {"values": [_valor(x) for x in v]}}
    return {"stringValue": str(v)}


def _attrs(d: dict) -> list[dict]:
    return [{"key": k, "value": _valor(v)} for k, v in d.items() if v is not None]


def _ns(t: float | None) -> str:
    return str(int((t or 0) * 1e9))


def _tramo(traza, sid, padre, nombre, kind, ini, fin, attrs, error=None) -> dict:
    s = {"traceId": traza, "spanId": sid, "name": nombre, "kind": kind, "startTimeUnixNano": _ns(ini),
         "endTimeUnixNano": _ns(fin), "attributes": _attrs(attrs), "status": {"code": 2 if error else 0}}
    if padre:
        s["parentSpanId"] = padre
    return s


def de_turno(conv, t: dict) -> dict:
    cid = conv.sesion.conversacion
    traza = _hex("traza", cid, n=32)
    turno = _hex("turno", cid, t["turno"], n=16)
    ini = t.get("inicio") or 0.0
    fin = ini + (t.get("segundos") or 0.0)
    tramos = [_tramo(traza, turno, None, f"invoke_agent {AGENTE}", INTERNAL, ini, fin, {
        "gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": AGENTE, "gen_ai.conversation.id": cid,
        "app.turno.numero": t["turno"], "app.turno.fin": t.get("fin"), "app.tope": t.get("tope"),
        "app.turno.primera_s": t.get("primera_s")}, error=t.get("fin") == "error_modelo")]
    for i, ll in enumerate((t.get("plan") or []) + (t.get("llamadas") or [])):
        a = {"gen_ai.operation.name": "chat", "gen_ai.provider.name": PROVEEDOR,
             "gen_ai.request.model": conv.cfg.modelo,
             "gen_ai.request.max_tokens": 80 if ll.get("uso") == "plan" else conv.cfg.max_tokens,
             "gen_ai.request.temperature": 0.0 if ll.get("uso") == "plan" else float(conv.cfg.temperatura),
             "gen_ai.response.finish_reasons": [ll["finish_reason"]] if ll.get("finish_reason") else None,
             "gen_ai.usage.input_tokens": ll.get("entrada"), "gen_ai.usage.output_tokens": ll.get("salida"),
             "gen_ai.usage.cache_read.input_tokens": ll.get("cache") or None, "gen_ai.conversation.id": cid,
             "app.llamada.uso": ll.get("uso")}
        tramos.append(_tramo(traza, _hex("chat", cid, t["turno"], i, n=16), turno, f"chat {conv.cfg.modelo}", CLIENT,
                             ll.get("inicio"), (ll.get("inicio") or 0) + (ll.get("segundos") or 0), a))
    for i, x in enumerate(t.get("tools") or []):
        a = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": x["name"], "gen_ai.tool.type": "function",
             "gen_ai.tool.call.id": x.get("id"), "error.type": x.get("error") if not x.get("ok") else None,
             "gen_ai.conversation.id": cid, "app.puerta.veredicto": x.get("veredicto")}
        tramos.append(_tramo(traza, _hex("tool", cid, t["turno"], i, n=16), turno, f"execute_tool {x['name']}", INTERNAL,
                             x.get("inicio"), (x.get("inicio") or 0) + (x.get("segundos") or 0), a,
                             error=not x.get("ok")))
    return {"resourceSpans": [{
        "resource": {"attributes": _attrs({"service.name": "agente-soporte"})},
        "scopeSpans": [{"scope": {"name": "dojo.agentes.trazas", "version": "0.9"}, "spans": tramos}]}]}


# ------------------------------------------------------------------ paso 7: el registro de auditoría
def seudonimo(valor: str, sal: str) -> str:
    return "s-" + hmac.new(sal.encode(), str(valor).encode(), hashlib.sha256).hexdigest()[:12]


def registro(conv, t: dict) -> dict:
    sal = conv.cfg.sal or "sin-sal"
    hoy = datetime.now().astimezone()
    ll = (t.get("plan") or []) + (t.get("llamadas") or [])
    return {"ts": hoy.isoformat(timespec="seconds"), "conversacion": seudonimo(conv.sesion.conversacion, sal),
            "cliente": seudonimo(conv.sesion.cliente, sal), "turno": t["turno"], "fin": t.get("fin"), "tope": t.get("tope"),
            "acciones": ([{"tool": b["nombre"], "veredicto": b.get("veredicto"), "ok": bool(b.get("ok")), "por": "boton"}
                          for b in [t.get("boton")] if b]
                         + [{"tool": x["name"], "veredicto": x.get("veredicto"), "ok": bool(x.get("ok")), "por": "modelo"}
                            for x in t.get("tools") or [] if x["name"] not in LECTURA]),
            "llamadas": len(ll), "tokens_entrada": sum(x.get("entrada") or 0 for x in ll),
            "tokens_salida": sum(x.get("salida") or 0 for x in ll), "segundos": t.get("segundos"),
            "retener_hasta": (hoy.date() + timedelta(days=RETENCION_DIAS)).isoformat()}


def purgar(lineas: list[dict], hoy: date) -> list[dict]:
    """Lo que ya pasó su retención se borra. Lo que no tiene fecha de retención, también: no se guarda «por si acaso»."""
    return [x for x in lineas if x.get("retener_hasta") and date.fromisoformat(x["retener_hasta"]) >= hoy]


def jsonl(cargas: list[dict]) -> str:
    return "".join(json.dumps(c, ensure_ascii=False, separators=(",", ":")) + "\n" for c in cargas)
