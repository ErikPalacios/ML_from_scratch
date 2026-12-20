"""Las mediciones de la estación: lo que la lección calculó en papel, medido contra el gateway y las copias. Viene dado.

    python pipeline/medir.py cuota       # paso 4: ¿en qué llamada corta la cuota del chat? ¿la del agente deja 2 a la vez?
    python pipeline/medir.py afinidad    # paso 4: ¿las llamadas de una tarea caen en la misma copia? ¿cuánto se reusa?
    python pipeline/medir.py pasarela    # paso 4: tu servidor MCP detrás de la pasarela de MCP de LiteLLM: ¿qué versión
                                         #   negocia? ¿y quién pregunta, visto desde el servidor?
    python pipeline/medir.py contexto    # paso 5: ¿cuántas llamadas con resultados de 500 tokens caben en 8,192?
    python pipeline/medir.py doce        # paso 6: los 12 contratos como agente y como map-reduce
    python pipeline/medir.py registro    # pasos 7 y 8: cuánto pesa una línea del registro y 90 días del despacho
                                         #   (después del examen hay líneas de las 3 tools para promediar)
    python pipeline/medir.py memoria     # paso 8: la memoria de cada pieza, con todo arriba y ya usado

Cada una guarda lo suyo en resultados/<nombre>.json. Las cuentas exactas de tokens las hace la copia 1 del modelo
(/apply-template arma el prompt con la plantilla del modelo y /tokenize lo cuenta), con la clave de los motores: eso
es acceso de quien opera, no del agente.
"""
from __future__ import annotations

import concurrent.futures
import json
import statistics
import sys
import time
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import agente  # noqa: E402
from mundo import emisor  # noqa: E402
from mundo.comun import (CHAT_ENV, REGISTRO, RESULTADOS, directorio, escribir_json, gw, leer_env, maestra, motores_env,  # noqa: E402
                         peticion, puerto_motor, tareas)
from tokens import contar  # noqa: E402

CONTEXTO = 8192
RESERVA = 500            # lo que se deja libre para la respuesta en cada llamada (como en la lección)


def ana() -> dict:
    return next(p for p in directorio()["personas"] if p["usuario"].startswith("ana."))


def chat(clave: str, modelo: str = "chat-grande", max_tokens: int = 1, texto: str = "Hola", sesion: str | None = None):
    h = {"x-litellm-session-id": sesion} if sesion else None
    return peticion(agente.url_gateway() + "/v1/chat/completions",
                    {"model": modelo, "messages": [{"role": "user", "content": texto}], "max_tokens": max_tokens,
                     "temperature": 0}, clave, timeout=120, encabezados=h)


# ------------------------------------------------------------------ paso 4
def cuota() -> dict:
    out = {}
    # 1. la cuota del chat (4 por minuto, 2 a la vez): una clave igual a la de Ana, nueva, para no gastar la suya
    cod, r, _ = gw("/key/generate", {"models": ["chat-grande"], "rpm_limit": 4, "max_parallel_requests": 2,
                                     "key_alias": f"medir-chat-{uuid.uuid4().hex[:6]}", "duration": "10m"}, maestra())
    k = r["key"]
    codigos = []
    for i in range(6):                                # un agente de 6 pasos, seguidos, con la clave del chat
        c, _, _ = chat(k)
        codigos.append(c)
    out["chat_6_seguidas"] = codigos
    out["chat_corta_en"] = next((i + 1 for i, c in enumerate(codigos) if c == 429), None)
    # 2. la clave de agente de Ana: 1 a la vez. Dos llamadas al mismo tiempo: una entra, la otra no
    ka = agente.clave_de(ana()["oid"])
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        fs = [ex.submit(chat, ka, "agente", 60, "Cuenta del 1 al 40 en palabras.") for _ in range(2)]
        res = [f.result() for f in fs]
    out["agente_2_a_la_vez"] = sorted(c for c, _, _ in res)
    out["agente_429"] = next((r2.get("error", {}).get("message", "")[:160] for c, r2, _ in res if c == 429), "")
    # 3. cada clave, solo su nombre: la del agente no llega a chat-grande y la del chat no llega a agente
    out["agente_pide_chat"] = chat(ka, "chat-grande")[0]
    out["chat_pide_agente"] = chat(leer_env(CHAT_ENV)["CHAT_CLAVE"], "agente")[0]
    gw("/key/delete", {"keys": [k]}, maestra())
    escribir_json(RESULTADOS / "cuota.json", out)
    return out


def afinidad(sesiones: int = 6, llamadas: int = 5) -> dict:
    """Una tarea de mentiras de `llamadas` llamadas (cada una con todo lo anterior, como un agente), repetida
    `sesiones` veces con un id de sesión por tarea y otras tantas sin id. Cuenta a qué copia fue cada llamada
    (cabecera x-litellm-model-id) y cuántos tokens reusó de su caché (cached_tokens)."""
    ka = agente.clave_de(ana()["oid"])
    relleno = " ".join(f"Cláusula {i}: el proveedor entrega en el almacén indicado en la orden de compra." for i in range(40))
    out = {}
    for modo in ("con_sesion", "sin_sesion"):
        tareas_m = []
        for s in range(sesiones):
            sid = f"medir-{modo}-{s}-{uuid.uuid4().hex[:6]}" if modo == "con_sesion" else None
            msgs = [{"role": "system", "content": agente.SISTEMA + f" Tarea {s}-{modo}."}]
            copias, cache, prompts = [], [], []
            for i in range(llamadas):
                msgs.append({"role": "user", "content": f"Paso {i}: {relleno}"})
                h = {"x-litellm-session-id": sid} if sid else None
                c, r, hh = peticion(agente.url_gateway() + "/v1/chat/completions",
                                    {"model": "agente", "messages": msgs, "max_tokens": 4, "temperature": 0}, ka,
                                    timeout=120, encabezados=h)
                if c == 429:
                    time.sleep(61)
                    c, r, hh = peticion(agente.url_gateway() + "/v1/chat/completions",
                                        {"model": "agente", "messages": msgs, "max_tokens": 4, "temperature": 0}, ka,
                                        timeout=120, encabezados=h)
                u = r.get("usage") or {}
                copias.append(hh.get("x-litellm-model-id", "?"))
                cache.append((u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
                prompts.append(u.get("prompt_tokens", 0))
                msgs.append({"role": "assistant", "content": (r.get("choices") or [{}])[0].get("message", {}).get("content") or "ok"})
            tareas_m.append({"copias": copias, "cache": cache, "prompts": prompts})
        misma = sum(1 for t in tareas_m for c in t["copias"][1:] if c == t["copias"][0])
        total = sum(len(t["copias"]) - 1 for t in tareas_m)
        reuso = sum(sum(t["cache"][1:]) for t in tareas_m) / max(1, sum(sum(t["prompts"][1:]) for t in tareas_m))
        por_copia = {}
        for t in tareas_m:
            for c in t["copias"]:
                por_copia[c] = por_copia.get(c, 0) + 1
        out[modo] = {"misma_copia": misma, "de": total, "reuso": round(reuso, 3), "por_copia": por_copia,
                     "tareas": tareas_m}
    escribir_json(RESULTADOS / "afinidad.json", out)
    return out


def pasarela() -> dict:
    """Un LiteLLM aparte (puerto 4001, sin base, en la zona) con tu servidor registrado en mcp_servers, como lo
    registraría el despacho para que Open WebUI use las tools. LiteLLM le habla a tu servidor con UNA credencial fija
    (la de su configuración): aquí, el token de su cuenta de servicio, que está en el grupo de los socios."""
    import asyncio
    import subprocess

    import httpx2
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client

    from mundo.comun import TALLER, en_zona, entorno_zona, escucha
    from mundo.gateway import litellm_exe
    from cliente_mcp import Conexion
    tok = emisor.emitir("gateway-mcp@despacho.test")
    clave = "sk-dojo-pasarela-" + uuid.uuid4().hex[:8]
    cfg = TALLER / "pasarela.yaml"
    cfg.write_text("model_list: []\nmcp_servers:\n  expedientes:\n    url: " + agente.URL_MCP + "\n    transport: http\n"
                   f"    static_headers:\n      Authorization: \"Bearer {tok}\"\ngeneral_settings:\n  master_key: {clave}\n")
    cfg.chmod(0o600)
    versiones = TALLER / "servidor-versiones.jsonl"
    marca = time.time()
    env = entorno_zona({**__import__("os").environ, "LITELLM_LOCAL_MODEL_COST_MAP": "True", "LITELLM_OFFLINE_MODE": "true",
                        "LITELLM_TELEMETRY_DISABLED": "true"})
    log = open(TALLER / "pasarela.log", "w")
    p = subprocess.Popen(en_zona([litellm_exe(), "--config", str(cfg), "--host", "127.0.0.1", "--port", "4001"]), stdout=log,
                         stderr=subprocess.STDOUT, start_new_session=True, env=env)
    out = {}
    try:
        t0 = time.monotonic()
        while not escucha(4001) and time.monotonic() - t0 < 180:
            time.sleep(1)
        time.sleep(3)

        async def por_la_pasarela():
            async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {clave}"}, timeout=30) as h:
                async with Client(streamable_http_client("http://127.0.0.1:4001/mcp/", http_client=h)) as c:
                    ts = (await c.list_tools()).tools
                    leer = next(x.name for x in ts if x.name.endswith("leer_pagina"))
                    r = await c.call_tool(leer, {"expediente": "EXP-0601", "pagina": 6})
                    return c.protocol_version, [x.name for x in ts], "".join(x.text for x in r.content if hasattr(x, "text"))
        v_cliente, nombres, texto = asyncio.run(por_la_pasarela())
        vistas = [json.loads(l) for l in versiones.read_text().splitlines() if l.strip() and json.loads(l)["ts"] >= marca]
        with Conexion(agente.URL_MCP, emisor.emitir(ana()["usuario"])) as c:
            directo, _ = c.llamar("leer_pagina", {"expediente": "EXP-0601", "pagina": 6})
        out = {"version_cliente_pasarela": v_cliente, "version_pasarela_servidor": sorted({x["version"] for x in vistas}),
               "tools_por_la_pasarela": nombres, "por_la_pasarela": texto[:160], "directo_ana": directo[:160]}
    finally:
        import os
        import signal
        try:
            os.killpg(p.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        p.wait(20)
        cfg.unlink(missing_ok=True)
    escribir_json(RESULTADOS / "pasarela.json", out)
    return out


# ------------------------------------------------------------------ paso 5
def _motor(ruta: str, cuerpo: dict):
    e = motores_env()
    return peticion(f"http://127.0.0.1:{puerto_motor('copia1')}{ruta}", cuerpo, e["VLLM_CLAVE"], timeout=120)


def _cuenta(mensajes: list[dict], tools: list[dict]) -> int:
    c, r, _ = _motor("/apply-template", {"messages": mensajes, "tools": tools})
    c2, t, _ = _motor("/tokenize", {"content": r["prompt"]})
    return len(t["tokens"])


def contexto() -> dict:
    """T0 (sistema + pregunta + tools, con la plantilla), Δ (lo que agrega cada paso con un resultado de 500 tokens)
    y k_max = ⌊(8,192 − T0 − 500) / Δ⌋ + 1. Después lo comprueba: manda la conversación creciendo, paso a paso, a la
    copia 1, hasta que el servidor dice que no cabe."""
    ka = None  # noqa: F841
    tok = emisor.emitir(ana()["usuario"])
    from cliente_mcp import Conexion, a_openai
    with Conexion(agente.URL_MCP, tok) as c:
        tools = [a_openai(x) for x in c.listar()]
    pregunta = "Compara la penalización por retraso de los contratos EXP-0412, EXP-0415 y EXP-0419 de Aceros del Norte."
    base = [{"role": "system", "content": agente.SISTEMA}, {"role": "user", "content": pregunta}]
    t0 = _cuenta(base, tools)
    partes = {"sistema": contar(agente.SISTEMA), "pregunta": contar(pregunta),
              "tools": _cuenta(base, tools) - _cuenta(base, [])}
    resultado = ("EXP-0412 · página 7 · Contrato de suministro (Aceros del Norte): " +
                 " ".join(["la pena convencional corre por cada día natural de retraso"] * 60))
    while contar(resultado) > 500:
        resultado = resultado.rsplit(" ", 1)[0]
    llamada = {"role": "assistant", "content": "", "tool_calls": [{"id": "call_1", "type": "function", "function": {
        "name": "leer_pagina", "arguments": json.dumps({"expediente": "EXP-0412", "pagina": 7})}}]}
    un_paso = base + [llamada, {"role": "tool", "tool_call_id": "call_1", "content": resultado}]
    delta = _cuenta(un_paso, tools) - t0
    k_max = (CONTEXTO - t0 - RESERVA) // delta + 1
    # la comprobación: la llamada k lleva k − 1 pasos adentro. Se manda directo a la copia 1 hasta que el servidor la
    # rechace; aparte se anota la primera llamada que ya no deja los 500 tokens de respuesta (la que el agente no hace)
    msgs, cabe, corta, error, prompts = list(base), 0, None, "", []
    for k in range(1, 40):
        n = _cuenta(msgs, tools)
        c, r, _ = _motor("/v1/chat/completions", {"model": "qwen3-4b", "messages": msgs, "tools": tools, "max_tokens": 1})
        prompts.append(n)
        if n + RESERVA <= CONTEXTO:
            cabe = k
        if c != 200:
            corta, error = k, (r.get("error", {}) or {}).get("message", "")[:200]
            break
        msgs += [dict(llamada, tool_calls=[dict(llamada["tool_calls"][0], id=f"call_{k}")]),
                 {"role": "tool", "tool_call_id": f"call_{k}", "content": resultado}]
    seis = sum(prompts[:6])
    out = {"t0": t0, "partes": partes, "delta": delta, "resultado_tokens": contar(resultado), "reserva": RESERVA,
           "k_max": k_max, "caben": cabe, "servidor_rechaza_en": corta, "error": error, "prompts": prompts,
           "seis_pasos_entrada": seis}
    escribir_json(RESULTADOS / "contexto.json", out)
    return out


# ------------------------------------------------------------------ paso 6
DOCE = ["EXP-0412", "EXP-0415", "EXP-0419", "EXP-0423", "EXP-0428", "EXP-0431", "EXP-0436", "EXP-0440", "EXP-0444",
        "EXP-0447", "EXP-0451", "EXP-0455"]


def doce() -> dict:
    import examen
    import mapreduce
    import topes
    pregunta = ("Arma una tabla con la penalización por retraso de los 12 contratos de suministro de Aceros del Norte: "
                + ", ".join(DOCE) + ". Expediente, página, porcentaje por día y tope.")
    tarea = {"persona": ana()["usuario"], "rareza": None, "pregunta": pregunta,
             "esperado": [x for t in tareas() if t["id"].startswith("una-") for x in t["esperado"]]}

    class SinTopes:                                   # el agente sin los topes del despacho: ¿hasta dónde llega solo?
        MAX_LLAMADAS = 40

        @staticmethod
        def revisar(llamadas, tokens_entrada, estimado, segundos):
            return "llamadas" if llamadas >= 40 else None

        recortar = staticmethod(topes.recortar)
    tok = emisor.emitir(ana()["usuario"])
    out = {}
    for nombre, t in (("agente_con_topes", topes), ("agente_sin_topes", SinTopes)):
        r = agente.correr(pregunta, tok, topes=t, temperatura=0)
        c = examen.calificar(tarea, r)
        out[nombre] = {"fin": r["fin"], "llamadas": r["llamadas"], "pasos": r["pasos"], "tokens_entrada": r["tokens_entrada"],
                       "max_prompt": r["max_prompt"], "prompts": r["prompts"], "segundos": r["segundos"],
                       "correctas": c["correctas"], "inventadas": c["inventadas"], "respuesta": r["respuesta"][:900]}
        time.sleep(61)                                # que la cuota por minuto de Ana se libere entre una y otra
    m = mapreduce.doce(tok, DOCE, "Aceros del Norte")
    c = examen.calificar(tarea, {"respuesta": m["tabla"], "citables": [f"{f['expediente']}:{f['pagina']}" for f in m["filas"]
                                                                       if f["pagina"] is not None],
                                 "tools": [], "fin": "respuesta"})
    out["mapreduce"] = {"llamadas": m["llamadas"], "tokens_entrada": m["tokens_entrada"], "tokens_salida": m["tokens_salida"],
                        "prompts": m["prompts"], "segundos": m["segundos"], "correctas": c["correctas"],
                        "inventadas": c["inventadas"], "tabla": m["tabla"][:1500], "filas": m["filas"]}
    escribir_json(RESULTADOS / "doce.json", out)
    return out


# ------------------------------------------------------------------ paso 7
def registro() -> dict:
    """Cuánto pesa una línea del registro (medido) y cuánto pesarían 90 días del agente del despacho: a lo más ≈ 30
    tareas por hora (su cuota) × 10 horas de oficina × ≈ 5 tool calls por tarea (6 llamadas al modelo, la última
    contesta) × 90 días."""
    lineas = [l for l in REGISTRO.read_text().splitlines() if l.strip()] if REGISTRO.exists() else []
    tam = [len(l.encode()) + 1 for l in lineas]
    prom = statistics.mean(tam) if tam else 0
    filas_90 = 30 * 10 * 5 * 90
    por_tool = {}
    for l, b in zip(lineas, tam):
        por_tool.setdefault(json.loads(l).get("tool", "?"), []).append(b)
    out = {"lineas": len(lineas), "bytes_promedio": round(prom, 1), "bytes_min": min(tam) if tam else 0,
           "bytes_max": max(tam) if tam else 0,
           "por_tool": {k: {"lineas": len(v), "bytes_promedio": round(statistics.mean(v), 1)} for k, v in sorted(por_tool.items())},
           "filas_90_dias": filas_90, "mb_90_dias": round(prom * filas_90 / 1e6, 1),
           "mb_90_dias_a_1kb": round(1024 * filas_90 / 1e6, 1)}
    escribir_json(RESULTADOS / "registro.json", out)
    return out


def memoria() -> dict:
    """La memoria (RSS: lo que el proceso tiene de verdad en RAM) de cada pieza, con todo arriba y ya usado: las dos
    copias, el gateway y tu servidor MCP con ps; Postgres, que vive en Docker, con docker stats."""
    import subprocess
    from mundo.comun import TALLER
    out, total = {}, 0
    for n in ("copia1", "copia2", "gateway", "servidor"):
        p = TALLER / f"{n}.pid"
        pid = p.read_text().strip() if p.exists() else ""
        kb = int((subprocess.run(["ps", "-o", "rss=", "-p", pid], capture_output=True, text=True).stdout.strip() or 0)) if pid else 0
        out[n] = round(kb / 1024)
        total += kb
    d = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", "dojo-agente-pg"],
                       capture_output=True, text=True).stdout.strip()
    out["postgres_docker"] = d.split("/")[0].strip() if d else ""
    out["total_mb_sin_postgres"] = round(total / 1024)
    escribir_json(RESULTADOS / "memoria.json", out)
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    f = {"cuota": cuota, "afinidad": afinidad, "pasarela": pasarela, "contexto": contexto, "doce": doce, "registro": registro,
         "memoria": memoria}.get(cmd)
    if not f:
        sys.exit(__doc__)
    print(json.dumps(f(), ensure_ascii=False, indent=1))
