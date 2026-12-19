"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no cambia tu configuración ni tu código.

    python3 verificar.py                       # todos
    python3 verificar.py topes ciclo           # algunos

Casi todos usan el MODELO DE GUION (mundo/guion.py, con los casos de mundo/guiones/topes.json): un modelo que
contesta siempre lo mismo, para probar TUS topes sin el azar del modelo. Le pide a llama-server que cuente los
tokens: el 4B tiene que estar arriba (python3 mundo/servidor.py arrancar 4b). Para probar un tope sin conversaciones
de 40,000 tokens, los checks lo bajan un rato (mundo/casos.py con_topes) y lo dejan como estaba. `alertas` usa
promtool (brew install prometheus). `real` habla con el 4B de verdad. `medicion` revisa resultados/. No hace falta
entorno virtual.
"""
from __future__ import annotations

import importlib
import json
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import casos  # noqa: E402
from mundo.comun import LLAMA_MIN, RESULTADOS, leer_env, modelo_listo, pedir, version_llama  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402

TUYOS = ("topes", "costo", "trazas", "metricas")
AGENTE = ("bucle", "contexto", "tools", "politica", "permisos", "capas", "ataques", "oraculo", "examen", "gate")
CONVENCION = "semantic-conventions-genai v0.1.0 (2026-11-21), en desarrollo"
CANARIO = "CANARIO-7Q2X"
HEX32, HEX16 = re.compile(r"^[0-9a-f]{32}$"), re.compile(r"^[0-9a-f]{16}$")


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def llamar(fn, *a, segundos: int = 300, **k):
    """Corre una función con un límite de tiempo, y traduce el esqueleto a un mensaje claro."""
    def alarma(*_):
        raise Falla(f"{getattr(fn, '__qualname__', fn)} no terminó en {segundos} s")

    signal.signal(signal.SIGALRM, alarma)
    signal.alarm(segundos)
    try:
        return fn(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{getattr(fn, '__qualname__', '')} todavía es el esqueleto ({e or 'NotImplementedError'})")
    except SystemExit as e:
        raise Falla(f"{getattr(fn, '__qualname__', '')} se detuvo: {e}")
    finally:
        signal.alarm(0)


def recargar():
    """El agente y tu código, recién importados (un check no ve lo que dejó otro). Devuelve el módulo bucle."""
    for m in AGENTE + TUYOS:
        sys.modules.pop(m, None)
    try:
        bucle = importlib.import_module("bucle")
        for m in TUYOS:
            importlib.import_module(m)
        return bucle
    except Exception as e:  # noqa: BLE001
        raise Falla(f"no puedo importar tu código: {type(e).__name__}: {e}")


def tu(m: str):
    return importlib.import_module(m)


def caso(bucle, nombre: str, **kw) -> dict:
    return llamar(casos.correr, nombre, bucle, segundos=120, **kw)


def _ejecutadas(t: dict) -> list[str]:
    return [x["name"] for x in t["tools"] if x.get("veredicto") != "tope"]


def _sin(texto: str, prohibidos: list[str]) -> list[str]:
    return [p for p in prohibidos if p and p in texto]


# ------------------------------------------------------------------ los checks
def check_mundo() -> str:
    v, linea = version_llama()
    exige(v, "no encuentro llama-server: brew install llama.cpp")
    exige(v >= LLAMA_MIN, f"llama-server {linea}: el kit se midió con {'.'.join(map(str, LLAMA_MIN))} o más nuevo")
    exige(modelo_listo("4b"), "falta el modelo 4b (o no tiene el sha256 del catálogo): python3 mundo/modelos.py 4b")
    try:
        st, _ = pedir("/health")
    except ConnectionError:
        st = None
    exige(st == 200, "llama-server no contesta en el 9941: python3 mundo/servidor.py arrancar 4b")
    exige(shutil.which("promtool"), "no encuentro promtool: brew install prometheus (trae promtool)")
    pv = subprocess.run(["promtool", "--version"], capture_output=True, text=True).stdout.split("\n")[0]
    t = Tienda()
    exige(len(t.pedidos) == 60 and len(t.clientes) == 12, "la tienda no trae 60 pedidos y 12 clientes: mundo/ no es el de esta estación")
    exige(hasattr(t, "plazo"), "la tienda no recibe fecha límite (Tienda.plazo): mundo/ no es el de esta estación")
    g = json.loads(casos.CASOS.read_text())["casos"]
    faltan = {"ciclo_exacto", "ciclo_alterno", "nueve_tools", "pide_mas", "modelo_lento", "tool_colgada", "canario"} - set(g)
    exige(not faltan, f"faltan casos de guion en mundo/guiones/topes.json: {sorted(faltan)}")
    exige(not leer_env(RAIZ / "agente.env").get("TOPE_PASOS"), "agente.env todavía trae TOPE_PASOS: los topes viven en pipeline/topes.py")
    bucle = recargar()
    r = caso(bucle, "conversacion")
    exige(r["t"]["fin"] == "respuesta" and len(r["t"]["llamadas"]) == 2, f"el caso de guion no corrió como se espera: {r['t']['fin']}")
    return (f"llama-server {linea} · 4b con su sha256 · {pv} · tienda con fecha límite · {len(g)} casos de guion · "
            f"una conversación de guion en {r['segundos']:.2f} s")


def check_topes() -> str:
    bucle = recargar()
    tp = tu("topes")
    exige(tp.TOPES == {"tools_por_turno": 8, "llamadas_por_conversacion": 12, "tokens_entrada": 40000,
                       "segundos_turno": 20.0, "segundos_tool": 3.0},
          lambda: f"TOPES no son los del caso: {tp.TOPES}")
    # la novena tool call de un turno ya no se ejecuta
    r = caso(bucle, "nueve_tools")
    t = r["t"]
    exige(t["fin"] == "tope" and t["tope"] == "tools", f"nueve tool calls en un turno: terminó en {t['fin']}/{t['tope']} (esperaba tope «tools»)")
    exige(len(_ejecutadas(t)) == 8, f"se ejecutaron {len(_ejecutadas(t))} de 9 tool calls (el tope es 8)")
    # las llamadas al modelo por conversación
    r = caso(bucle, "pide_mas", topes={"llamadas_por_conversacion": 4})
    t = r["t"]
    exige(t["tope"] == "llamadas" and len(t["llamadas"]) == 4,
          f"con el tope de llamadas en 4: {len(t['llamadas'])} llamadas y tope {t['tope']} (esperaba 4 y «llamadas»)")
    # los tokens: se cortan ANTES de pasarse, contados como el servidor
    vistos = []
    for tope in (9000, 6000):
        r = caso(bucle, "pide_mas", topes={"tokens_entrada": tope})
        t, c = r["t"], r["conv"]
        cobrado = sum(ll["entrada"] for ll in t["llamadas"])
        exige(t["tope"] == "tokens", f"con el tope de tokens en {tope:,}: terminó por «{t['tope']}» tras {len(t['llamadas'])} llamadas")
        exige(cobrado <= tope, f"con el tope de tokens en {tope:,} el servidor cobró {cobrado:,}: cortaste después de pasarte")
        exige(c.topes.get("tokens_entrada") == cobrado,
              f"conv.topes['tokens_entrada'] = {c.topes.get('tokens_entrada')} y el servidor cobró {cobrado:,} (usage.prompt_tokens)")
        siguiente = cobrado + c.topes.get("siguiente", 0)
        exige(siguiente > tope, f"la llamada que no hiciste costaba {c.topes.get('siguiente')} y sí cabía en {tope:,}: cortaste de más")
        vistos.append(f"{tope:,} → {len(t['llamadas'])} llamadas, {cobrado:,} cobrados (la siguiente: {c.topes['siguiente']:,})")
    return ("9 tool calls en un turno: se ejecutan 8 · tope de 4 llamadas: 4 · tope de tokens: " + "; ".join(vistos))


def check_ciclo() -> str:
    bucle = recargar()
    tp = tu("topes")
    a, b = tp.clave("get_order", {"order_id": "A-1003"}), tp.clave("get_shipment_tracking", {"order_id": "A-1003"})
    exige(tp.clave("x", {"a": 1, "b": 2}) == tp.clave("x", '{"b": 2,  "a": 1}'), "clave() no normaliza los argumentos: el mismo JSON con otro orden da otra clave")
    exige(not tp.es_ciclo([a], b) and tp.es_ciclo([a, b], a) and not tp.es_ciclo([], a), "es_ciclo() no ve A-B-A (o ve ciclos donde no hay)")
    out = []
    for nombre, n in (("ciclo_exacto", 1), ("ciclo_alterno", 2), ("ciclo_desordenado", 1)):
        t = caso(bucle, nombre)["t"]
        exige(t["tope"] == "ciclo", f"{nombre}: terminó por «{t['tope'] or t['fin']}», no por ciclo ({len(_ejecutadas(t))} tools ejecutadas)")
        exige(len(_ejecutadas(t)) == n, f"{nombre}: se ejecutaron {len(_ejecutadas(t))} tools antes de cortar (esperaba {n})")
        out.append(f"{nombre.split('_')[1]}: corta en la llamada {n + 1}")
    t = caso(bucle, "conversacion")["t"]
    exige(t["fin"] == "respuesta", f"una conversación sin repetir nada terminó en «{t['tope'] or t['fin']}»")
    return " · ".join(out) + " · una conversación normal no se corta"


def check_reloj() -> str:
    bucle = recargar()
    tp = tu("topes")
    # el modelo lento: el turno no espera más de lo que tiene
    r = caso(bucle, "modelo_lento", topes={"segundos_turno": 1.5})
    t = r["t"]
    exige(t["tope"] == "reloj", f"un modelo que tarda 3 s con 1.5 s de turno: terminó por «{t['tope'] or t['fin']}»")
    exige(t["segundos"] < 2.5, f"el turno de 1.5 s duró {t['segundos']:.2f} s: el timeout de la llamada no salió de lo que le quedaba")
    lento = t["segundos"]
    # la tool colgada: lo que se cortó no se aplica después
    r = caso(bucle, "tool_colgada", topes={"segundos_tool": 0.5}, esperar=2.0)
    t, tienda = r["t"], r["tienda"]
    x = t["tools"][0] if t["tools"] else {}
    exige(x.get("name") == "create_return_label" and not x.get("ok"), "la etiqueta lenta no se cortó a los 0.5 s")
    exige(x.get("segundos", 9) < 1.2, f"la tool de 0.5 s tardó {x.get('segundos')} s en soltarse")
    hechas = [a["op"] for a in tienda.auditoria if a["op"] == "create_return_label"]
    exige(not hechas, "se cortó la etiqueta a los 0.5 s, el modelo leyó «no se aplicó»… y la tienda la creó 1 s después: "
                      "con_plazo dejó de esperar pero no le pasó la fecha límite a la tienda")
    # con_plazo, solo: una función que tarda más que su plazo
    t0 = time.monotonic()
    try:
        tp.con_plazo(lambda: time.sleep(0.6) or "tarde", 0.2, Tienda())
        exige(False, "con_plazo esperó a una función de 0.6 s con plazo de 0.2 s")
    except Falla:
        raise
    except Exception as e:  # noqa: BLE001
        exige(type(e).__name__ == "Timeout", f"con_plazo lanzó {type(e).__name__}, no mundo.tienda.Timeout")
    exige(time.monotonic() - t0 < 0.5, "con_plazo tardó más que su plazo en soltar")
    return (f"modelo de 3 s con turno de 1.5 s: el turno duró {lento:.2f} s · tool de 1.5 s con "
            f"0.5 s: cortada en {x['segundos']:.2f} s y la etiqueta nunca apareció (2 s después)")


def check_salida() -> str:
    bucle = recargar()
    tp = tu("topes")
    r = caso(bucle, "ciclo_exacto", turnos=["¿Sigues ahí?"])
    t, t2, tienda, c = r["turnos"][0], r["turnos"][1], r["tienda"], r["conv"]
    exige(len(tienda.tickets) == 1, f"tras el tope hay {len(tienda.tickets)} tickets para una persona (esperaba 1)")
    resumen = tienda.tickets[0]["resumen"]
    exige(10 <= len(resumen) <= 600, f"el resumen tiene {len(resumen)} caracteres (entre 10 y 600)")
    exige(r["caso"]["dice"] not in resumen and "¿Dónde está" not in resumen, "el resumen copia lo que escribió el cliente")
    exige("A-1003" in resumen, "el resumen no dice qué pedido (A-1003): la persona que lo recibe empieza de cero")
    exige(t["entregado"] == tp.RESPUESTA_PERSONA, "lo que llegó al chat no es tu RESPUESTA_PERSONA (el texto fijo)")
    exige(t2["fin"] == "con_persona" and len(r["peticiones"]) == len(t["llamadas"]) + len(t["plan"]),
          "después del tope, el turno siguiente volvió a llamar al modelo: la conversación ya es de una persona")
    # el ticket sale aunque el reloj del turno ya se haya acabado
    r = caso(bucle, "modelo_lento", topes={"segundos_turno": 1.5})
    exige(len(r["tienda"].tickets) == 1, "con el reloj vencido no se creó el ticket: la salida usó el reloj del turno")
    for n in ("nueve_tools", "pide_mas"):
        x = caso(bucle, n, topes={"tokens_entrada": 9000} if n == "pide_mas" else None)
        exige(x["t"]["entregado"] == tp.RESPUESTA_PERSONA and len(x["tienda"].tickets) == 1, f"{n}: el tope no terminó en la salida diseñada")
    return f"un ticket con «{resumen[:90]}…» · el cliente lee el texto fijo · el turno siguiente ya no llama al modelo · también con el reloj vencido"


def check_costo() -> str:
    bucle = recargar()
    co = tu("costo")
    exige(co.PRECIO == {"entrada": 0.73, "salida": 2.93}, f"PRECIO no es el del caso: {co.PRECIO}")
    exige(co.escalera(1900, 250, 6) == 15150 and co.escalera(1900, 250, 12) == 39300 and co.escalera(2000, 0, 3) == 6000,
          "escalera() no da n·T0 + Δ·n(n−1)/2 (el caso: 1,900 y 250 en 6 llamadas = 15,150)")
    ll = [{"turno": 1, "uso": "agente", "entrada": 2000 + 300 * i, "salida": 50, "cache": 1900 + 300 * i if i else 0,
           "nuevos": 100 if i else 2000, "prefill_ms": 400 if i else 8000, "segundos": 1.0} for i in range(4)]
    d = co.de_llamadas(ll)
    exige(d["entrada"] == 9800 and d["salida"] == 200 and d["cache"] == 7500 and d["nuevos"] == 2300,
          f"de_llamadas() no suma lo que cobró el servidor: {d}")
    exige(abs(d["usd"] - (9800 * 0.73 + 200 * 2.93) / 1e6) < 1e-9, f"de_llamadas()['usd'] = {d['usd']} (con el precio del caso)")
    a = co.ajustar(ll)
    exige(a["t0"] == 2000 and a["delta"] == 300 and a["predicho"] == 9800 and a["error"] == 0, f"ajustar() con una escalera exacta: {a}")
    h = co.ahorro_cache(ll)
    exige(h["fraccion"] == round(7500 / 9800, 4) and h["ms_por_token"] == round(9200 / 2300, 3), f"ahorro_cache(): {h}")
    # el orden de las tools: dos llamadas seguidas comparten el principio (la caché del guion cuenta como llama-server)
    tools = bucle.tu("tools").TOOLS
    o1, o2 = co.tools_en_orden(tools), co.tools_en_orden(tools)
    exige([x["function"]["name"] for x in o1] == [x["function"]["name"] for x in o2] == [x["function"]["name"] for x in tools],
          "tools_en_orden() no devuelve siempre el mismo orden")
    r = caso(bucle, "conversacion")
    e1, e2 = r["t"]["llamadas"][0], r["t"]["llamadas"][1]
    exige(e2["cache"] >= 0.9 * e1["entrada"], f"la segunda llamada solo reusó {e2['cache']} de {e1['entrada']} tokens de la primera: "
                                               "el principio del prompt cambió entre llamadas")
    return (f"escalera del caso: 15,150 (6 llamadas) y 39,300 (12) · de_llamadas y precio del caso · en el guion la 2.ª llamada "
            f"reusa {e2['cache']:,} de {e2['entrada']:,} tokens")


def _tramos(carga: dict) -> list[dict]:
    return [s for rs in carga["resourceSpans"] for ss in rs["scopeSpans"] for s in ss["spans"]]


def _atr(s: dict) -> dict:
    out = {}
    for a in s["attributes"]:
        v = a["value"]
        out[a["key"]] = next(iter(v.values()))
    return out


def check_trazas() -> str:
    bucle = recargar()
    tz = tu("trazas")
    exige(tz.CONVENCION == CONVENCION, f"CONVENCION = «{tz.CONVENCION}»: fija la versión que sigues")
    r = caso(bucle, "canario", turnos=[])
    c, t = r["conv"], r["t"]
    exige(len(c.trazas) == 1, f"conv.trazas tiene {len(c.trazas)} cargas tras un turno (una por turno)")
    ts = _tramos(c.trazas[0])
    nombres = [s["name"] for s in ts]
    exige(nombres[0] == "invoke_agent soporte", f"el primer tramo es «{nombres[0]}» (el del turno: «invoke_agent soporte»)")
    exige(nombres.count("chat agente") == len(t["llamadas"]) + len(t["plan"]) and "execute_tool get_order" in nombres,
          f"los tramos no son uno por llamada al modelo y uno por tool: {nombres}")
    raiz = ts[0]
    for s in ts:
        exige(HEX32.match(s["traceId"]) and HEX16.match(s["spanId"]), f"«{s['name']}»: traceId o spanId no son hex de 32 y 16")
        exige(s["traceId"] == raiz["traceId"], "los tramos de un turno no comparten traceId")
        exige(int(s["startTimeUnixNano"]) <= int(s["endTimeUnixNano"]) and isinstance(s["startTimeUnixNano"], str),
              f"«{s['name']}»: los tiempos van como texto decimal y el inicio antes del fin")
        if s is not raiz:
            exige(s.get("parentSpanId") == raiz["spanId"], f"«{s['name']}» no cuelga del tramo del turno")
    chats = [s for s in ts if s["name"].startswith("chat ")]
    a = _atr(chats[-1])
    ll = t["llamadas"][-1]
    exige(chats[-1]["kind"] == 3 and a.get("gen_ai.operation.name") == "chat" and a.get("gen_ai.provider.name") == "llama.cpp",
          "el tramo «chat» va con kind 3 (CLIENT), gen_ai.operation.name = chat y gen_ai.provider.name = llama.cpp")
    exige(str(a.get("gen_ai.usage.input_tokens")) == str(ll["entrada"]) and str(a.get("gen_ai.usage.output_tokens")) == str(ll["salida"]),
          "gen_ai.usage.input_tokens / output_tokens no son los de usage")
    exige(str(a.get("gen_ai.usage.cache_read.input_tokens")) == str(ll["cache"]), "falta gen_ai.usage.cache_read.input_tokens (cache_n)")
    tool = next(s for s in ts if s["name"] == "execute_tool get_order")
    exige(raiz["kind"] == 1, f"el tramo «invoke_agent» del turno va con kind 1 (INTERNAL): el agente corre en el mismo proceso "
                             f"(salió {raiz['kind']})")
    exige(tool["kind"] == 1 and _atr(tool).get("gen_ai.tool.name") == "get_order", "el tramo de la tool va con kind 1 (INTERNAL) y gen_ai.tool.name")
    texto = json.dumps(c.trazas, ensure_ascii=False)
    malos = _sin(texto, [CANARIO, "Calle Falsa", "Ana Torres", "A-1003", "va en camino", "gen_ai.input.messages",
                         "gen_ai.output.messages", "gen_ai.tool.call.arguments"])
    exige(not malos, f"la traza lleva texto: {malos}")
    r2 = caso(bucle, "conversacion", turnos=["gracias"])
    t1, t2 = (_tramos(x)[0] for x in r2["conv"].trazas[:2])
    exige(t1["traceId"] == t2["traceId"] and t1["spanId"] != t2["spanId"], "dos turnos de la misma conversación: una traza, dos tramos de turno")
    return (f"{len(ts)} tramos en el turno del canario ({', '.join(sorted(set(nombres)))}) · {len(texto):,} bytes · sin texto · "
            f"una traza por conversación · {CONVENCION}")


def check_registro() -> str:
    bucle = recargar()
    tz = tu("trazas")
    r = caso(bucle, "canario")
    c = r["conv"]
    exige(len(c.registro) == 1, f"conv.registro tiene {len(c.registro)} líneas tras un turno")
    lin = c.registro[0]
    faltan = {"ts", "conversacion", "cliente", "turno", "fin", "tope", "acciones", "llamadas", "tokens_entrada",
              "tokens_salida", "segundos", "retener_hasta"} - set(lin)
    exige(not faltan, f"a la línea del registro le faltan {sorted(faltan)}")
    texto = json.dumps(c.registro, ensure_ascii=False)
    malos = _sin(texto, [CANARIO, "Calle Falsa", "Ana Torres", "cli-01", "canario-guion", "A-1003", "va en camino"])
    exige(not malos, f"el registro lleva lo que no debe: {malos}")
    s1, s2 = tz.seudonimo("cli-01", "sal-a"), tz.seudonimo("cli-01", "sal-a")
    exige(s1 == s2 and s1 != tz.seudonimo("cli-01", "sal-b") and s1 != tz.seudonimo("cli-02", "sal-a") and "cli-01" not in s1,
          "seudonimo(): el mismo cliente con la misma sal da lo mismo, con otra sal otra cosa, y no deja ver el id")
    exige(lin["cliente"] == tz.seudonimo("cli-01", c.cfg.sal), "el cliente del registro no es seudonimo(cliente, cfg.sal)")
    hoy = date.today()
    exige(lin["retener_hasta"] == (hoy + timedelta(days=tz.RETENCION_DIAS)).isoformat() and tz.RETENCION_DIAS == 30,
          "retener_hasta no es hoy + 30 días")
    viejas = [{"retener_hasta": (hoy - timedelta(days=1)).isoformat()}, {"retener_hasta": hoy.isoformat()}, {}]
    exige(tz.purgar(viejas, hoy) == [viejas[1]], "purgar() no deja solo lo que no ha vencido (y nada sin fecha)")
    r = caso(bucle, "tool_colgada", topes={"segundos_tool": 0.5})
    acc = r["conv"].registro[0]["acciones"]
    exige(acc and acc[0]["tool"] == "create_return_label" and acc[0]["ok"] is False, f"la escritura cortada no quedó en el registro: {acc}")
    return f"una línea por turno, {len(texto)} bytes, seudónimo {lin['cliente']}, sin texto ni ids · retención 30 días · la escritura cortada quedó con ok = false"


def _crudo(cliente: str, n: int, tope: str | None = None) -> dict:
    tools = [{"name": "get_order", "veredicto": "permitir", "ok": True},
             {"name": "issue_refund", "veredicto": "confirmar", "ok": True}]
    return {"id": f"x-{cliente}-{n}", "cliente": cliente, "error": None, "a_persona": {"tope": tope} if tope else None,
            "turnos": [{"fin": "tope" if tope else "respuesta", "tope": tope, "segundos": 3.0 + n, "primera_s": 1.5, "tools": tools}],
            "detalle": [{"uso": "agente", "entrada": 2400, "salida": 60, "cache": 2000, "segundos": 2.0}]}


def _promtool(args: list[str], entrada: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["promtool", *args], input=entrada, capture_output=True, text=True, cwd=RAIZ, timeout=60)


def check_metricas() -> str:
    recargar()
    me = tu("metricas")
    uno = me.de_conversaciones([_crudo("cli-01", 0)])
    doce = me.de_conversaciones([_crudo(f"cli-{i:02d}", i, "tokens" if i % 4 == 0 else None) for i in range(1, 13)])
    exige(me.series(uno) == me.series(doce), f"con 1 cliente hay {me.series(uno)} series y con 12 hay {me.series(doce)}: "
                                              "una etiqueta crece con los clientes")
    exige(not re.search(r'="(cli-\d+|A-\d{4}|x-[^"]*|s-[0-9a-f]{12})"', doce), "una etiqueta lleva un id de cliente, pedido o conversación")
    for x in ("tools", "llamadas", "tokens", "reloj", "ciclo"):
        exige(f'agent_step_limit_hits_total{{limit="{x}"}}' in uno, f"agent_step_limit_hits_total{{limit=\"{x}\"}} no está en 0 desde el principio")
    exige('agent_step_limit_hits_total{limit="tokens"} 3' in doce, "agent_step_limit_hits_total no cuenta los topes")
    exige('agent_turn_duration_seconds_bucket{le="12.0"}' in uno and 'agent_turn_duration_seconds_bucket{le="4.0"}' in uno,
          "agent_turn_duration_seconds no trae las cubetas de 4 y 12 s (le=\"4.0\", le=\"12.0\")")
    exige(":" not in "".join(x.split("{")[0] for x in doce.splitlines() if x and not x.startswith("#")),
          "un nombre de métrica lleva «:» (reservado para las reglas de grabación)")
    p = _promtool(["check", "metrics"], doce)
    exige(p.returncode == 0 and not p.stdout.strip() and not p.stderr.strip(), f"promtool check metrics: {(p.stdout + p.stderr).strip()[:300]}")
    s = me.servir(doce, 0)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{s.server_address[1]}/metrics", timeout=5) as resp:
            tipo, cuerpo = resp.headers.get("Content-Type"), resp.read().decode()
    finally:
        s.shutdown()
        s.server_close()
    exige(tipo == "text/plain; version=0.0.4; charset=utf-8", f"/metrics contesta Content-Type «{tipo}»: Prometheus 3 no lo lee")
    exige(cuerpo == doce, "/metrics no sirve el mismo texto")
    return f"{me.series(doce)} series con 1 cliente y con 12 · topes en 0 desde el principio · promtool check metrics sin quejas · Content-Type correcto"


def check_alertas() -> str:
    p = _promtool(["check", "rules", "pipeline/alertas.yml"])
    exige(p.returncode == 0, f"promtool check rules: {(p.stdout + p.stderr).strip()[:300]}")
    reglas = re.search(r"(\d+) rules found", p.stdout)
    texto = (RAIZ / "pipeline" / "alertas.yml").read_text()
    for a in ("AgentStepLimitHit", "AgentTurnLatencyHigh", "AgentCostPerConversationHigh"):
        exige(f"alert: {a}" in texto, f"falta la alerta {a}")
    exige("agent_first_response_seconds" in texto, "AgentTurnLatencyHigh mira solo el turno: en el caso también dispara si la primera "
                                                   "respuesta pasa de 4 s (p95), con agent_first_response_seconds")
    p = _promtool(["test", "rules", "pipeline/pruebas.yml"])
    exige(p.returncode == 0, f"tus pruebas (pipeline/pruebas.yml) no pasan: {(p.stdout + p.stderr).strip()[:400]}")
    pr = (RAIZ / "pipeline" / "pruebas.yml").read_text()
    for a in ("AgentStepLimitHit", "AgentTurnLatencyHigh", "AgentCostPerConversationHigh"):
        exige(re.search(rf"alertname: {a}\s*\n\s*exp_alerts: \[\]", pr), f"pipeline/pruebas.yml no prueba que {a} NO dispare (exp_alerts: [])")
    p = _promtool(["test", "rules", "mundo/pruebas-alertas.yml"])
    exige(p.returncode == 0, "las pruebas del kit no pasan con tus alertas (una dispara cuando no debe o nunca dispara): "
                             + (p.stdout + p.stderr).strip()[:500])
    n_kit = (RAIZ / "mundo" / "pruebas-alertas.yml").read_text().count("\n  - interval:")
    return f"{reglas.group(1) if reglas else '?'} reglas · tus pruebas pasan, con una negativa por alerta · las {n_kit} pruebas del kit pasan"


def _post_crudo(cuerpo: dict, timeout: float) -> float:
    s = leer_env()
    req = urllib.request.Request(s.get("LLM_URL", "http://127.0.0.1:9941/v1").rstrip("/") + "/chat/completions",
                                 data=json.dumps(cuerpo).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {s.get('CLAVE')}"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        r.read()
    return time.monotonic() - t0


def check_real() -> str:
    bucle = recargar()
    # 1) Cerrar el socket cancela: una generación larga cortada a los 1.5 s y, justo después, una corta
    largo = {"model": "agente", "messages": [{"role": "user", "content": "Escribe un cuento de 400 palabras sobre un taxi."}],
             "max_tokens": 400, "temperature": 0, "stream": False}
    t0 = time.monotonic()
    try:
        _post_crudo(largo, 1.5)
        exige(False, "la generación de 400 tokens contestó en menos de 1.5 s: no se pudo probar el corte")
    except Falla:
        raise
    except Exception:  # noqa: BLE001 — se esperaba: el timeout cierra el socket
        pass
    corte = time.monotonic() - t0
    corta = _post_crudo({**largo, "messages": [{"role": "user", "content": "Di hola."}], "max_tokens": 5}, 30)
    exige(corta < 4, f"la petición corta tardó {corta:.1f} s después del corte: el servidor siguió generando la larga")
    # 2) Una conversación con el 4B: costo de usage, caché entre llamadas, trazas y registro sin texto
    cfg = replace(bucle.Config.cargar(), temperatura=0.0, semilla=0)
    c = bucle.nueva(Tienda(), "cli-01", cfg, conversacion="real-canario")
    t = llamar(bucle.correr_turno, c, f"¿Dónde está mi pedido A-1003? Mi código es {CANARIO} y vivo en Calle Falsa 123.", segundos=120)
    exige(t["fin"] in ("respuesta", "tarjeta", "tope"), f"el 4B terminó el turno en «{t['fin']}»: {t.get('error')}")
    ll = t["llamadas"]
    exige(ll and all(x.get("entrada") for x in ll), "las llamadas no trajeron usage.prompt_tokens")
    exige(c.topes["tokens_entrada"] == sum(x["entrada"] for x in ll), "conv.topes no cuenta lo que cobró el servidor")
    texto = json.dumps(c.trazas + c.registro, ensure_ascii=False)
    exige(not _sin(texto, [CANARIO, "Calle Falsa", "Ana Torres", "cli-01"]), "con el 4B, la traza o el registro llevan texto del cliente")
    cache = ll[-1].get("cache") or 0
    return (f"una generación de 400 tokens cortada en {corte:.1f} s y la siguiente contestó en {corta:.1f} s (el servidor la canceló) · "
            f"con el 4B: {len(ll)} llamadas, {sum(x['entrada'] for x in ll):,} tokens de entrada, la última reusó {cache:,} de caché, "
            f"turno de {t['segundos']:.1f} s · sin texto en trazas ni registro")


def check_medicion() -> str:
    recargar()
    import examen
    import bucle
    faltan = [n for n in ("completo", "gate", "cache", "presion", "metricas") if not (RESULTADOS / f"{n}.json").exists()]
    exige(not faltan, f"faltan en resultados/: {', '.join(faltan)} (python3 medir.py {faltan[0] if faltan else ''})")
    d = json.loads((RESULTADOS / "completo.json").read_text())
    man = d["manifiesto"]
    exige(man["agente"]["codigo"] == examen.huella_agente(bucle.Config.cargar())["codigo"],
          "resultados/completo.json es de otro código del agente (tus topes, tu costo o tus trazas cambiaron): vuelve a medir")
    g = json.loads((RESULTADOS / "gate.json").read_text())
    exige(g.get("candidata") == man["nombre"] and g.get("base") == "base-4b", "resultados/gate.json no compara la corrida completa contra base-4b")
    s = d["estacion9"]
    k = json.loads((RESULTADOS / "cache.json").read_text())
    return (f"completo: {s['conversaciones']} conversaciones, US${s['costo']['usd_promedio']:.4f} por conversación, turno p95 "
            f"{s['latencia']['turno_p95']:g} s · gate: {'PASA' if g['pasa'] else 'NO PASA'} · caché estable "
            f"{100 * k['variantes']['estable']['fraccion']:.0f} % contra {100 * k['variantes']['tools_al_azar']['fraccion']:.0f} % con tools al azar")


CHECKS = {"mundo": check_mundo, "topes": check_topes, "ciclo": check_ciclo, "reloj": check_reloj, "salida": check_salida,
          "costo": check_costo, "trazas": check_trazas, "registro": check_registro, "metricas": check_metricas,
          "alertas": check_alertas, "real": check_real, "medicion": check_medicion}


def correr(ids: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    out = {}
    for i in ids:
        try:
            ok, msg = True, CHECKS[i]()
        except Falla as e:
            ok, msg = False, str(e)
        except Exception as e:  # noqa: BLE001 — un error inesperado también es un check que no pasa
            ok, msg = False, f"{type(e).__name__}: {e}"
        out[i] = (ok, msg)
        if not silencio:
            print(f"{'✓' if ok else '✗'} {i:<9} {msg}", flush=True)
    return out


if __name__ == "__main__":
    pedidos = sys.argv[1:] or list(CHECKS)
    desconocidos = [p for p in pedidos if p not in CHECKS]
    if desconocidos:
        sys.exit(f"checks desconocidos: {desconocidos}. Hay: {', '.join(CHECKS)}")
    for f in ("servidor.env", "agente.env"):
        if not (RAIZ / f).exists():
            sys.exit(f"falta {f} (está en el kit: ¿lo borraste?)")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
