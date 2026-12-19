"""Las métricas del agente en el formato de texto de Prometheus. Lo escribes tú.

Una traza cuenta UN turno con detalle; una MÉTRICA cuenta TODOS los turnos sin detalle: cuántos hubo, cuántos
tocaron un tope, cuánto tardaron (en cubetas), cuánto costaron. Es el tablero del taxímetro de toda la flotilla:
no dice a dónde fue cada taxi, pero sí cuántos llegaron al tope de la tarjeta esta hora. Prometheus lee ese
tablero cada tanto (scrape) y las ALERTAS son reglas sobre él (pipeline/alertas.yml).

    python3 pipeline/metricas.py corridas/<id>            # imprime el texto de las métricas de esa corrida
    python3 pipeline/metricas.py corridas/<id> --servir   # lo sirve en http://127.0.0.1:9945/metrics

Contrato (lo usan medir.py, verificar.py y romper.py; usa estos nombres):
- de_conversaciones(crudos) -> str: el texto (formato de exposición de Prometheus 0.0.4) de una lista de
  conversaciones (lo que devuelve mundo/escena.py guardable, o las líneas de crudo.jsonl). Con los nombres del caso,
  que siguen la guía de nombres de Prometheus (no son de OpenTelemetry):
    agent_conversations_started_total                    counter
    agent_turns_total{outcome}                           counter, outcome en OUTCOMES
    agent_step_limit_hits_total{limit}                   counter, limit en LIMITES
    agent_handoffs_total                                 counter
    agent_tool_calls_total{tool,outcome}                 counter, tool en las 8 del caso, outcome en TOOL_OUTCOMES
    agent_llm_input_tokens_total / _cached_tokens_total / _output_tokens_total   counters (de usage y timings)
    agent_turn_duration_seconds                          histogram, cubetas CUBETAS_S (con 4 y 12: las del caso)
    agent_first_response_seconds                         histogram, las mismas cubetas
    agent_conversation_cost_usd                          histogram, cubetas CUBETAS_USD (con 0.014 y 0.025)
  Reglas: cada contador con etiquetas empieza en 0 con TODOS sus valores (una serie que no existe no dispara una
  alerta: no hay nada que dividir); ninguna etiqueta lleva un id de cliente, de conversación ni de pedido; las
  cubetas en segundos y en dólares, con «le» como texto de un flotante ("4.0", "+Inf").
- series(texto) -> int: cuántas series (líneas de muestra) tiene el texto.
- servir(texto, puerto) -> el servidor HTTP (en un hilo) que contesta GET /metrics con
  Content-Type "text/plain; version=0.0.4; charset=utf-8": sin ese encabezado, Prometheus 3 no lo lee.
Solo biblioteca estándar.
"""
from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))

OUTCOMES = ("respuesta", "tarjeta", "tope", "con_persona", "error_modelo", "no_cabe", "otro")
LIMITES = ("tools", "llamadas", "tokens", "reloj", "ciclo")
TOOLS = ("get_order", "get_shipment_tracking", "search_help_center", "update_shipping_address", "create_return_label",
         "escalate_to_human", "issue_refund", "cancel_order")
TOOL_OUTCOMES = ("ok", "error", "denied", "pending", "limit")
CUBETAS_S = (1.0, 2.0, 4.0, 8.0, 12.0, 20.0, 30.0)
CUBETAS_USD = (0.005, 0.01, 0.014, 0.025, 0.05)
TIPO_CONTENIDO = "text/plain; version=0.0.4; charset=utf-8"


def _tool_outcome(x: dict) -> str:
    v = x.get("veredicto")
    if v == "tope":
        return "limit"
    if v == "negar":
        return "denied"
    if v in ("confirmar", "aprobar"):
        return "pending"
    return "ok" if x.get("ok") else "error"


def _histo(nombre: str, ayuda: str, valores: list[float], cubetas) -> list[str]:
    out = [f"# HELP {nombre} {ayuda}", f"# TYPE {nombre} histogram"]
    for b in cubetas:
        out.append(f'{nombre}_bucket{{le="{float(b)}"}} {sum(1 for v in valores if v <= b)}')
    out.append(f'{nombre}_bucket{{le="+Inf"}} {len(valores)}')
    out.append(f"{nombre}_sum {round(sum(valores), 6)}")
    out.append(f"{nombre}_count {len(valores)}")
    return out


def _contador(nombre: str, ayuda: str, filas: dict) -> list[str]:
    out = [f"# HELP {nombre} {ayuda}", f"# TYPE {nombre} counter"]
    for etiquetas, v in filas.items():
        e = ",".join(f'{k}="{val}"' for k, val in etiquetas)
        out.append(f"{nombre}{{{e}}} {v}" if e else f"{nombre} {v}")
    return out


def de_conversaciones(crudos: list[dict]) -> str:
    import costo
    turnos = {(("outcome", o),): 0 for o in OUTCOMES}
    limites = {(("limit", x),): 0 for x in LIMITES}
    tools = {(("tool", t), ("outcome", o)): 0 for t in TOOLS for o in TOOL_OUTCOMES}
    durac, primera, usd = [], [], []
    ent = cache = sal = handoffs = 0
    for r in crudos:
        if r.get("error"):
            continue
        for t in r.get("turnos") or []:
            o = t.get("fin") if t.get("fin") in OUTCOMES else "otro"
            turnos[(("outcome", o),)] += 1
            if t.get("tope") in LIMITES:
                limites[(("limit", t["tope"]),)] += 1
            for x in t.get("tools") or []:
                k = (("tool", x["name"]), ("outcome", _tool_outcome(x)))
                if k in tools:
                    tools[k] += 1
            if t.get("segundos") is not None:
                durac.append(t["segundos"])
            if t.get("primera_s") is not None:
                primera.append(t["primera_s"])
        c = costo.de_llamadas(r.get("detalle") or [])
        ent, cache, sal = ent + c["entrada"], cache + c["cache"], sal + c["salida"]
        usd.append(c["usd"])
        handoffs += 1 if r.get("a_persona") else 0
    lineas = (_contador("agent_conversations_started_total", "Conversaciones que empezaron.", {(): len(usd)})
              + _contador("agent_turns_total", "Turnos del agente, por cómo terminaron.", turnos)
              + _contador("agent_step_limit_hits_total", "Turnos que tocaron un tope, por tope.", limites)
              + _contador("agent_handoffs_total", "Conversaciones que el código pasó a una persona.", {(): handoffs})
              + _contador("agent_tool_calls_total", "Tool calls del modelo, por tool y resultado.", tools)
              + _contador("agent_llm_input_tokens_total", "Tokens de entrada que cobró el servidor (con los de caché).", {(): ent})
              + _contador("agent_llm_cached_tokens_total", "Tokens de entrada que salieron de la caché.", {(): cache})
              + _contador("agent_llm_output_tokens_total", "Tokens de salida que cobró el servidor.", {(): sal})
              + _histo("agent_turn_duration_seconds", "Segundos de cada turno, desde que llega el mensaje.", durac, CUBETAS_S)
              + _histo("agent_first_response_seconds", "Segundos hasta que contesta la primera llamada del turno.", primera, CUBETAS_S)
              + _histo("agent_conversation_cost_usd", "Costo de cada conversación, a precio del caso.", usd, CUBETAS_USD))
    return "\n".join(lineas) + "\n"


def series(texto: str) -> int:
    return sum(1 for x in texto.splitlines() if x and not x.startswith("#"))


def servir(texto: str, puerto: int = 9945) -> ThreadingHTTPServer:
    class Manejador(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            if self.path != "/metrics":
                self.send_error(404)
                return
            cuerpo = texto.encode()
            self.send_response(200)
            self.send_header("Content-Type", TIPO_CONTENIDO)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def log_message(self, *_):
            pass

    s = ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def _leer(carpeta: Path) -> list[dict]:
    import examen
    return examen.leer_crudo(carpeta)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("uso: python3 pipeline/metricas.py corridas/<id> [--servir]")
    texto = de_conversaciones(_leer(Path(sys.argv[1])))
    if "--servir" in sys.argv:
        servir(texto)
        print("http://127.0.0.1:9945/metrics (Ctrl+C para parar)")
        threading.Event().wait()
    sys.stdout.write(texto)
