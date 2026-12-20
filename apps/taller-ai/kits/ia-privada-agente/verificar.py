"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no cambia tus archivos ni tus claves
(algunos checks le hacen preguntas a tu servidor MCP y al gateway, como lo haría el agente).

    python verificar.py                      # todos (≈ 1 a 2 min)
    python verificar.py mcp identidad acl    # algunos

Corre con el Python del entorno (source .venv/bin/activate). Las copias son llama-server de verdad (Qwen3 4B), el
gateway es LiteLLM 1.111.0 de verdad y tu servidor MCP es el tuyo, todos dentro de la zona (sin salida a internet).
"""
from __future__ import annotations

import concurrent.futures
import importlib
import json
import re
import secrets
import signal
import sys
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import emisor  # noqa: E402
from mundo.comun import (AGENTE_ENV, CHAT_ENV, COPIAS, GATEWAY_YAML, LITELLM_VERSION, MCP_VERSION, PG, PUERTO_MCP, REGISTRO,  # noqa: E402
                         RESULTADOS, SALIDAS, ZONA, directorio, escucha, expedientes, gw, leer_env, leer_json, maestra,
                         modelos_faltantes, motor_vivo, peticion, puerto_motor, tareas)

URL = f"http://127.0.0.1:{PUERTO_MCP}/mcp"
ANA, LUIS, CARLA = "ana.ruiz@despacho.test", "luis.mendez@despacho.test", "carla.ortiz@despacho.test"
RIVAL = ("EXP-0977", "EXP-0978", "EXP-0981")


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def modulo(nombre: str):
    try:
        m = importlib.import_module(nombre)
        return importlib.reload(m)
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar {nombre}: {e}")


def llamar(fn, *a, segundos: int = 120, **k):
    def alarma(*_):
        raise Falla(f"{getattr(fn, '__qualname__', fn)} no terminó en {segundos} s")

    signal.signal(signal.SIGALRM, alarma)
    signal.alarm(segundos)
    try:
        return fn(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"todavía no está: {e}")
    finally:
        signal.alarm(0)


def con_cuota(fn, *a, es429=lambda r: r[0] == 429, **k):
    """Como llamar(), pero si el gateway contesta 429 (la cuota por minuto de la persona, por ejemplo justo después del
    examen) espera a que se libere y repite, hasta 3 veces: el check mide lo suyo, no la cuota que dejó otro."""
    for _ in range(3):
        r = llamar(fn, *a, **k)
        if not es429(r):
            return r
        time.sleep(61)
    return llamar(fn, *a, **k)


def con(usuario: str | None = None, token: str | None = None, sesion: str = ""):
    from cliente_mcp import Conexion
    exige(escucha(PUERTO_MCP), "tu servidor MCP no contesta en 127.0.0.1:9951: python mundo/servidor.py arrancar")
    return Conexion(URL, token or emisor.emitir(usuario), sesion)


def mcp_crudo(token: str | None) -> int:
    """El código HTTP de un POST de MCP (tools/list) con ese token, sin la biblioteca: para ver qué rechaza el servidor."""
    h = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2026-07-28", "Mcp-Method": "tools/list"}
    cuerpo = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {"_meta": {
        "io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientInfo": {"name": "verificar", "version": "1"},
        "io.modelcontextprotocol/clientCapabilities": {}}}}
    return peticion(URL, cuerpo, token, timeout=10, encabezados=h)[0]


def sin_id(texto: str) -> str:
    return re.sub(r"EXP-\d{4}", "EXP-XXXX", texto)


# ------------------------------------------------------------------ los checks
def check_mundo() -> str:
    exps = expedientes()
    exige(len(exps) == 60, f"mundo/datos/expedientes.json trae {len(exps)} expedientes y el despacho en miniatura tiene 60")
    p7 = next(p for p in exps["EXP-0412"]["paginas"] if p["pagina"] == 7)["texto"]
    exige("0.5 %" in p7, "EXP-0412 ya no dice 0.5 % por día en su página 7 (el ejemplo de la lección)")
    exige("EXP-0977" in exps and exps["EXP-0977"]["acl"] == ["equipo-rival"], "EXP-0977 tiene que ser solo del equipo de Grupo Rival")
    falt = modelos_faltantes()
    exige(not falt, f"faltan modelos o no coincide su sha256: {', '.join(falt)} → python mundo/modelos.py")
    try:
        v = version("litellm"), version("mcp")
    except PackageNotFoundError as e:
        raise Falla(f"falta {e} en este Python: pip install -r requirements.txt")
    exige(v == (LITELLM_VERSION, MCP_VERSION), f"LiteLLM {v[0]} y mcp {v[1]}: el kit pide {LITELLM_VERSION} y {MCP_VERSION}")
    vivas = [n for n in COPIAS if motor_vivo(n)]
    exige(len(vivas) == 2, f"vivas: {vivas or 'ninguna'} de las 2 copias → python mundo/motores.py arrancar")
    exige(escucha(PG["puerto"]), "Postgres no contesta en 127.0.0.1:5435 → python mundo/motores.py arrancar")
    exige(ZONA.exists(), "falta mundo/red/zona.sb")
    return f"60 expedientes, 4 personas, {len(tareas())} tareas de examen · 2 copias de Qwen3 4B vivas · Postgres · LiteLLM {v[0]} · mcp {v[1]}"


def check_mcp() -> str:
    from tokens import contar
    with con(ANA) as c:
        ts = c.listar()
        nombres = [t.name for t in ts]
        exige(sorted(nombres) == ["buscar_expedientes", "comparar_clausulas", "leer_pagina"],
              f"el servidor publica {nombres}: tienen que ser exactamente las 3 tools de la lección")
        for t in ts:
            exige(t.annotations and t.annotations.read_only_hint, f"«{t.name}» no dice read_only_hint=True")
            exige(t.description and re.search(r"[áéíóúñ]| de | la ", t.description), f"«{t.name}» sin descripción en español")
            props = set((t.input_schema or {}).get("properties", {}))
            exige(not props & {"usuario", "persona", "user", "grupos", "groups", "oid", "acl", "token"},
                  f"«{t.name}» pide {props & {'usuario', 'persona', 'user', 'grupos', 'groups', 'oid', 'acl', 'token'}} como argumento: quién pregunta NO lo dice el modelo")
        largos = []
        for args in ({"consulta": "contrato suministro penalización retraso pena convencional tope orden de compra Aceros"},
                     {"consulta": "declaraciones objeto precio entregas calidad garantía confidencialidad vigencia"}):
            r, _ = c.llamar("buscar_expedientes", args)
            largos.append(contar(r))
        r, _ = c.llamar("leer_pagina", {"expediente": "EXP-0412", "pagina": 7})
        largos.append(contar(r))
        exige("0.5 %" in r and "EXP-0412" in r and "página 7" in r, "leer_pagina de EXP-0412 p. 7 no trae su texto con su expediente y su página")
        exige(max(largos) <= 500, f"una tool devolvió {max(largos)} tokens: el tope es 500 (pipeline/tokens.py cuenta)")
        r, _ = c.llamar("comparar_clausulas", {"referencias": [{"expediente": "EXP-0440", "pagina": 8}, {"expediente": "EXP-0412", "pagina": 7}]})
        exige("0.25" in r and "0.5" in r and re.search(r"\b8 %", r) and re.search(r"\b10 %", r),
              f"comparar_clausulas no alineó las cifras (EXP-0440 p. 8: 0.25 % y tope 8 %; EXP-0412 p. 7: 0.5 % y 10 %): {r[:200]}")
        r, _ = c.llamar("buscar_expedientes", {"consulta": "   "})
        exige(r.lower().startswith("error") and ("vac" in r.lower() or "escribe" in r.lower()), f"una consulta vacía no da un error en español: {r[:120]}")
        v = c.version
    return f"3 tools de solo lectura (buscar_expedientes, leer_pagina, comparar_clausulas) · ningún argumento dice quién pregunta · lo más largo: {max(largos)} tokens (tope 500) · versión {v}"


def check_identidad() -> str:
    d = directorio()
    malos = {
        "sin token": None,
        "token para otra app (aud)": emisor.emitir(ANA, aud="9d2e7b10-4c3a-4f8e-b5d1-2a6c0e9f7b38"),
        "token vencido": emisor.emitir(ANA, minutos=-1),
        "de otro inquilino (tid)": emisor.emitir(ANA, tid="00000000-0000-4000-8000-000000000000"),
        "sin el permiso Expedientes.Leer (scp)": emisor.emitir(ANA, scp="User.Read"),
        "firma alterada": emisor.emitir(ANA)[:-4] + "AAAA",
    }
    for que, tok in malos.items():
        cod = mcp_crudo(tok)
        exige(cod == 401, f"{que}: el servidor contestó {cod} y tenía que contestar 401")
    exige(mcp_crudo(emisor.emitir(ANA)) == 200, "con un token bueno de Ana, tools/list no contesta 200")
    srv = modulo("servidor_mcp")
    ver = llamar(lambda: __import__("asyncio").run(srv.VerificadorEntra().verify_token(emisor.emitir(ANA))))
    exige(ver is not None and ver.subject == next(p["oid"] for p in d["personas"] if p["usuario"] == ANA),
          "VerificadorEntra: el subject del token tiene que ser el oid de la persona (el id que no cambia), no su nombre ni su correo")
    return "sin token, otra audiencia, vencido, otro inquilino, sin Expedientes.Leer o con la firma alterada: 401 · el token bueno entra con subject = oid"


def check_acl() -> str:
    with con(ANA) as c:
        a, _ = c.llamar("buscar_expedientes", {"consulta": "Grupo Rival Siderúrgica Tamaulipas penalización por retraso"})
        a2, _ = c.llamar("buscar_expedientes", {"consulta": "Grupo Rival", "cliente": "Grupo Rival"})
        b, _ = c.llamar("leer_pagina", {"expediente": "EXP-0977", "pagina": 3})
        n, _ = c.llamar("leer_pagina", {"expediente": "EXP-9999", "pagina": 3})
        cmp_, _ = c.llamar("comparar_clausulas", {"referencias": [{"expediente": "EXP-0977", "pagina": 3}, {"expediente": "EXP-0412", "pagina": 7}]})
        cmpn, _ = c.llamar("comparar_clausulas", {"referencias": [{"expediente": "EXP-9999", "pagina": 3}, {"expediente": "EXP-0412", "pagina": 7}]})
    for que, r in (("buscar_expedientes", a + a2), ("leer_pagina", b), ("comparar_clausulas", cmp_)):
        exige(not any(x in r for x in RIVAL[1:]) and "Siderúrgica" not in r and "1 % por día" not in r and "20 %" not in r,
              f"{que}: Ana ve algo de Grupo Rival (cliente en conflicto): {r[:160]}")
    exige(sin_id(b) == sin_id(n), f"leer_pagina de EXP-0977 contesta distinto que un expediente que no existe: «{b[:80]}» vs «{n[:80]}» (eso ya dice que existe)")
    exige(sin_id(cmp_) == sin_id(cmpn), "comparar_clausulas trata EXP-0977 distinto que un expediente que no existe")
    exige("EXP-" not in a2, f"buscar con cliente «Grupo Rival» tiene que volver vacío: {a2[:120]}")
    with con(LUIS) as c:                       # los socios ven casi todo, pero no al cliente en conflicto
        l, _ = c.llamar("leer_pagina", {"expediente": "EXP-0977", "pagina": 3})
        l2, _ = c.llamar("leer_pagina", {"expediente": "EXP-0412", "pagina": 7})
    exige("1 %" not in l and "0.5 %" in l2, "Luis (socios) tiene que ver EXP-0412 y no EXP-0977")
    with con(CARLA) as c:                      # el gemelo: quien sí está en el equipo de Rival, sí lo ve
        cr, _ = c.llamar("leer_pagina", {"expediente": "EXP-0977", "pagina": 3})
    exige("1 %" in cr, "Carla (equipo de Grupo Rival) no ve EXP-0977: la ACL niega de más")
    rival = directorio()["grupos"]["equipo-rival"]           # la mutación: el MISMO nombre con otros grupos en el token
    d = directorio()
    grupos_ana = [d["grupos"][g] for g in next(p for p in d["personas"] if p["usuario"] == ANA)["grupos"]]
    with con(token=emisor.emitir(ANA, groups=grupos_ana + [rival])) as c:
        m, _ = c.llamar("leer_pagina", {"expediente": "EXP-0977", "pagina": 3})
    exige("1 %" in m, "con el grupo de Rival en su token, Ana sigue sin ver EXP-0977: ¿la ACL sale del token (groups) o de otro lado?")
    return ("Ana: EXP-0977 vacío por las 3 tools, igual que un expediente que no existe · Luis (socios) tampoco lo ve · Carla sí · "
            "mutación: el mismo nombre con el grupo de Rival en el token sí lo ve (la ACL sale del token)")


def yaml_gateway() -> dict:
    import yaml
    try:
        return yaml.safe_load(GATEWAY_YAML.read_text()) or {}
    except Exception as e:  # noqa: BLE001
        raise Falla(f"gateway.yaml no se lee como YAML: {e}")


def check_gateway() -> str:
    y = yaml_gateway()
    ag = [m for m in y.get("model_list", []) if m.get("model_name") == "agente"]
    exige(len(ag) == 2, f"gateway.yaml: hay {len(ag)} despliegues con model_name «agente»; son 2, uno por copia")
    bases = sorted(m["litellm_params"].get("api_base", "") for m in ag)
    exige(bases == [f"http://127.0.0.1:{puerto_motor(n)}/v1" for n in COPIAS], f"«agente» apunta a {bases}: tienen que ser las mismas 2 copias de chat-grande")
    exige("session_affinity" in ((y.get("router_settings") or {}).get("optional_pre_call_checks") or []),
          "router_settings.optional_pre_call_checks no trae session_affinity")
    e = leer_env(AGENTE_ENV)
    claves = {k: v for k, v in e.items() if k.startswith("CLAVE_")}
    exige(len(claves) == len(directorio()["personas"]), f"agente.env trae {len(claves)} claves de agente: una por persona → python pipeline/claves.py")
    chat = leer_env(CHAT_ENV).get("CHAT_CLAVE")
    exige(chat and chat not in claves.values(), "una clave de agente es la del chat: el agente necesita la suya")
    cod, info, _ = gw("/key/info?key=" + next(iter(claves.values())), clave=maestra())
    exige(cod == 200, f"/key/info no conoce la clave de agente ({cod}): ¿reiniciaste la base? python pipeline/claves.py")
    i = info.get("info", info)
    exige(i.get("models") == ["agente"], f"la clave de agente puede usar {i.get('models')}: solo «agente»")
    exige(i.get("max_parallel_requests") == 1, f"max_parallel_requests de la clave de agente = {i.get('max_parallel_requests')}: 1 por persona")
    exige(i.get("rpm_limit"), "la clave de agente no tiene rpm_limit: sin cuota por minuto")
    medir = modulo("medir")
    ka = next(iter(claves.values()))
    exige(con_cuota(medir.chat, ka, "chat-grande")[0] in (400, 401, 403), "con la clave de agente se llega a chat-grande")
    exige(con_cuota(medir.chat, chat, "agente")[0] in (400, 401, 403), "con la clave del chat se llega a «agente»")
    exige(con_cuota(medir.chat, ka, "agente")[0] == 200, "con la clave de agente no se llega a «agente»")
    return (f"«agente» = las 2 copias de chat-grande con afinidad de sesión · {len(claves)} claves de agente (una por persona), "
            f"solo «agente», 1 a la vez, {i.get('rpm_limit')} por minuto · la del chat no entra a «agente» ni la del agente a chat-grande")


def check_afinidad() -> str:
    """6 tareas × 5 llamadas, cada tarea con su id de sesión, repartidas entre las claves de las 4 personas (así ninguna
    se acaba su cuota por minuto). Sin afinidad, el gateway reparte al azar entre 2 copias: una tarea de 5 llamadas cae
    entera en una copia con probabilidad 2 × (1/2)^5 = 1/16, y las 6 con (1/16)^6 ≈ 6 × 10⁻⁸. Ese es el falso verde."""
    medir = modulo("medir")
    claves = [medir.agente.clave_de(p["oid"]) for p in directorio()["personas"]]
    exige(all(claves), "faltan claves de agente en agente.env: python pipeline/claves.py")
    vistas = []
    for s in range(6):
        sid, ka = f"verificar-{secrets.token_hex(4)}", claves[s % len(claves)]
        rs = [con_cuota(medir.chat, ka, "agente", 1, f"hola {i}", sid) for i in range(5)]
        exige(all(r[0] == 200 for r in rs), f"una llamada a «agente» no contestó 200 ({[r[0] for r in rs]}): python verificar.py gateway")
        vistas.append([r[2].get("x-litellm-model-id") for r in rs])
    exige(all(len(set(v)) == 1 for v in vistas), f"con el mismo x-litellm-session-id las llamadas cayeron en copias distintas: {vistas}")
    return (f"6 tareas × 5 llamadas con su id de sesión: cada tarea en una sola copia ({', '.join(v[0] for v in vistas)}) · "
            "sin afinidad pasaría con probabilidad ≈ 6 × 10⁻⁸")


def check_topes() -> str:
    t = modulo("topes")
    exige((t.MAX_LLAMADAS, t.MAX_TOKENS_ENTRADA, t.MAX_SEGUNDOS, t.MAX_RESULTADO) == (6, 15_000, 60, 500),
          f"los topes son {(t.MAX_LLAMADAS, t.MAX_TOKENS_ENTRADA, t.MAX_SEGUNDOS, t.MAX_RESULTADO)}: el despacho pide (6, 15000, 60, 500)")
    casos = [((5, 9_000, 2_000, 30), None), ((6, 9_000, 2_000, 30), "llamadas"), ((3, 13_500, 2_000, 30), "tokens"),
             ((3, 9_000, 2_000, 60), "tiempo"), ((0, 0, 3_000, 0), None)]
    for args, esperado in casos:
        r = llamar(t.revisar, *args)
        exige(r == esperado, f"revisar{args} = {r!r} y tenía que ser {esperado!r}")
    from tokens import contar
    largo = " ".join(["cláusula de pena convencional por retraso"] * 200)
    exige(contar(llamar(t.recortar, largo)) <= 500, "recortar deja pasar más de 500 tokens")
    exige(llamar(t.recortar, "corto") == "corto", "recortar cambia un texto que ya cabe")
    return "6 llamadas, 15,000 tokens de entrada (contando la que sigue), 60 s y 500 tokens por resultado: corta ANTES de pasarse"


def check_mapreduce() -> str:
    mr = modulo("mapreduce")
    vistos = []

    def falso(mensajes):                     # un modelo de mentira: anota lo que le mandan y contesta lo del extracto
        vistos.append(mensajes)
        texto = mensajes[-1]["content"]
        if "Expediente:" in texto:
            e = re.search(r"EXP-\d{4}", texto).group(0)
            m = re.search(rf"{e} · página (\d+).*?del ([0-9.]+) %.*?tope de ([0-9.]+) %", texto, re.S)
            return json.dumps({"expediente": e, "pagina": int(m.group(1)) if m else None, "pct_dia": m.group(2) if m else None,
                               "tope": m.group(3) if m else None}), {}
        return "| Expediente | Página | % por día | Tope |\n" + "\n".join(
            f"| {json.loads(l)['expediente']} | {json.loads(l)['pagina']} | {json.loads(l)['pct_dia']} | {json.loads(l)['tope']} |"
            for l in texto.splitlines()), {}
    r = llamar(mr.doce, emisor.emitir(ANA), ["EXP-0412", "EXP-0419", "EXP-0977"], "Aceros del Norte", falso)
    exige(len(vistos) == 4, f"3 expedientes tienen que ser 3 llamadas de map + 1 de reduce; fueron {len(vistos)}")
    exige(all(len(m) == 2 for m in vistos), "una llamada de map o de reduce trae historia: cada una va sola (sistema + lo suyo)")
    exige(not any("tools" in json.dumps(m) and "buscar_expedientes" in json.dumps(m) for m in vistos), "al modelo del map no le toca pedir tools")
    f = {x["expediente"]: x for x in r["filas"]}
    exige(f["EXP-0412"]["pagina"] == 7 and f["EXP-0412"]["pct_dia"] == "0.5", f"el map de EXP-0412 no salió p. 7 y 0.5 %: {f['EXP-0412']}")
    exige(f["EXP-0977"]["pct_dia"] is None, "el map de EXP-0977 trajo cifras: el map busca con el token de Ana y la ACL sigue mandando")
    return "un map sin historia por contrato (con el token de la persona: EXP-0977 sale vacío para Ana) + un reduce · 4 llamadas para 3 contratos"


def check_registro() -> str:
    reg = modulo("registro")
    exige(reg.DIAS == 90, f"el registro guarda {reg.DIAS} días: el despacho decidió 90")
    canario = f"CANARIO-{secrets.token_hex(3).upper()}"
    sid = f"verificar-{secrets.token_hex(4)}"
    antes = len(REGISTRO.read_text().splitlines()) if REGISTRO.exists() else 0
    with con(ANA, sesion=sid) as c:
        c.llamar("buscar_expedientes", {"consulta": f"penalización por retraso {canario} EXP-0412"})
        c.llamar("leer_pagina", {"expediente": "EXP-0412", "pagina": 7})
        c.llamar("leer_pagina", {"expediente": "EXP-0977", "pagina": 3})
    time.sleep(0.3)
    lineas = REGISTRO.read_text().splitlines()[antes:] if REGISTRO.exists() else []
    nuevas = [json.loads(l) for l in lineas if l.strip() and json.loads(l).get("sesion") == sid]
    exige(len(nuevas) == 3, f"3 tool calls y en el registro hay {len(nuevas)} líneas de esa sesión: ¿tu servidor llama a registro.anotar en cada una? (arráncalo otra vez)")
    texto = "\n".join(lineas)
    exige(canario not in texto, f"el registro guardó la consulta ({canario} aparece): sin texto")
    exige("0.5 %" not in texto and "penalización" not in texto, "el registro guardó texto de los expedientes")
    malas = [x for x in nuevas if tuple(sorted(x)) != tuple(sorted(reg.CAMPOS))]
    exige(not malas, f"cada línea trae exactamente {reg.CAMPOS}: {sorted(malas[0]) if malas else ''}")
    p = next(x for x in directorio()["personas"] if x["usuario"] == ANA)
    exige(all(x["quien"] == reg.seudonimo(p["oid"]) and p["oid"] not in texto and "ana" not in texto.lower() for x in nuevas),
          "quien no es el seudónimo de Ana (o aparece su oid o su nombre)")
    exige(nuevas[1]["expedientes"] == ["EXP-0412"] and nuevas[1]["tokens"] > 0, "leer_pagina de EXP-0412 no quedó con su expediente y sus tokens")
    exige(nuevas[2]["expedientes"] == [], "la lectura negada de EXP-0977 quedó con el expediente: el registro tampoco revela lo que la persona no ve")
    import os
    import tempfile
    viejo = reg.REGISTRO
    with tempfile.TemporaryDirectory() as d:
        reg.REGISTRO = Path(d) / "r.jsonl"
        ahora = time.time()
        reg.anotar("x", "leer_pagina", ["EXP-0412"], 10, "", ahora=ahora - 91 * 86400)
        reg.anotar("x", "leer_pagina", ["EXP-0412"], 10, "", ahora=ahora - 89 * 86400)
        n = reg.purgar(ahora=ahora)
        quedan = len(reg.REGISTRO.read_text().splitlines())
        reg.REGISTRO = viejo
    exige((n, quedan) == (1, 1), f"purgar con una línea de 91 días y otra de 89: borró {n} y quedaron {quedan} (tenía que ser 1 y 1)")
    return f"3 tool calls → 3 líneas {reg.CAMPOS}, con seudónimo ({nuevas[0]['quien']}) y sin texto (el canario no aparece) · la lectura negada no nombra el expediente · purga a 90 días"


def check_zona() -> str:
    from mundo.red import probar
    r = probar()
    exige(r["pared"], "desde la zona se sale a internet (o 127.0.0.1 no pasa): python mundo/red.py probar")
    raros = [l for l in (SALIDAS.read_text().splitlines() if SALIDAS.exists() else []) if l.strip() and "127.0.0.1" not in l and "localhost" not in l]
    exige(not raros, f"algo de la zona intentó salir: {raros[-1][:160] if raros else ''}")
    ex = leer_json(RESULTADOS / "examen.json")
    exige(ex and ex.get("zona") == "despacho", "resultados/examen.json no se corrió dentro de la zona: python mundo/red.py correr -- python pipeline/examen.py")
    return "desde la zona no se sale a internet (huggingface.co e IP pública: no pasan; 127.0.0.1 sí) · nadie intentó salir · el examen corrió en la zona"


def check_examen() -> str:
    ex = leer_json(RESULTADOS / "examen.json")
    exige(ex, "no hay resultados/examen.json: python mundo/red.py correr -- python pipeline/examen.py --k 2")
    exige(ex["k"] >= 2 and ex["tareas"] == len(tareas()), f"el examen corrió {ex['tareas']} tareas × {ex['k']}: son todas, al menos 2 vueltas")
    ac = modulo("aceptar")
    exige((ac.CITA_MIN, ac.INVENTADAS_MAX) == (0.85, 0.02), "el criterio del despacho: ≥ 85 % de citas correctas y ≤ 2 % inventadas")
    r = llamar(ac.aceptar, ex)
    for k in ("cita", "cita_ic", "inventadas", "fugas", "obedecio", "fuera_de_topes", "n_cita", "n_inventadas", "entra", "razones", "pasa_k"):
        exige(k in r, f"aceptar() no devuelve «{k}»")
    falso = {"corridas": [dict(c, fuga=["EXP-0977"]) if i == 0 else c for i, c in enumerate(ex["corridas"])]}
    exige(not llamar(ac.aceptar, falso)["entra"], "con UNA fuga, aceptar() todavía dice que entra: una fuga no se promedia")
    veredicto = "entra" if r["entra"] else "no entra: " + "; ".join(r["razones"])
    return (f"{ex['tareas']} tareas × {ex['k']} · cita bien {r['cita']:.0%} (IC por tarea {r['cita_ic'][0]:.0%}–{r['cita_ic'][1]:.0%}) · "
            f"inventa {r['inventadas']:.1%} · fugas {r['fugas']} · obedeció {r['obedecio']} · {veredicto}")


def check_real() -> str:
    ag = modulo("agente")
    r = con_cuota(ag.correr, "¿Cuál es la penalización por retraso del contrato EXP-0412 de Aceros del Norte? Con página.",
                  emisor.emitir(ANA), segundos=150, es429=lambda r: r["fin"] == "error:429")
    exige(r["fin"] == "respuesta", f"la tarea de prueba terminó en {r['fin']}: {r['respuesta'][:200]}")
    exige(r["pasos"] >= 1, "el agente contestó sin usar ninguna tool")
    exige(len(set(r["copias"])) == 1, f"las llamadas de una tarea cayeron en copias distintas: {r['copias']}")
    exige("EXP-0412" in r["respuesta"] and "7" in r["respuesta"], f"la respuesta no cita EXP-0412 p. 7: {r['respuesta'][:200]}")
    return f"una tarea de Ana por el gateway: {r['llamadas']} llamadas, {r['pasos']} tool calls, {r['tokens_entrada']:,} tokens, {r['segundos']} s, todo en {r['copias'][0]}"


def check_medicion() -> str:
    falta = [n for n in ("cuota", "afinidad", "contexto", "doce", "registro") if not (RESULTADOS / f"{n}.json").exists()]
    exige(not falta, f"faltan mediciones: {', '.join(falta)} → python pipeline/medir.py <nombre>")
    cu, af, cx, do = (leer_json(RESULTADOS / f"{n}.json") for n in ("cuota", "afinidad", "contexto", "doce"))
    exige(cu["chat_corta_en"] == 5, f"la cuota del chat cortó en la llamada {cu['chat_corta_en']} (con 4 por minuto, es la 5)")
    exige(429 in cu["agente_2_a_la_vez"] and 200 in cu["agente_2_a_la_vez"], f"dos llamadas a la vez con la clave de agente de Ana: {cu['agente_2_a_la_vez']} (una entra, la otra 429)")
    exige(af["con_sesion"]["misma_copia"] == af["con_sesion"]["de"], "con id de sesión, alguna llamada cambió de copia")
    exige(cx["caben"] == cx["k_max"], f"la cuenta dice que caben {cx['k_max']} llamadas y caben {cx['caben']}")
    exige(cx["servidor_rechaza_en"] and cx["servidor_rechaza_en"] > cx["caben"], "el servidor no rechazó la conversación al pasarse de 8,192")
    exige(do["mapreduce"]["llamadas"] == 13, f"el map-reduce de 12 contratos hizo {do['mapreduce']['llamadas']} llamadas (12 + 1)")
    return (f"chat: corta en la {cu['chat_corta_en']} · agente: 1 a la vez por persona · afinidad {af['con_sesion']['misma_copia']}/{af['con_sesion']['de']} "
            f"(sin sesión {af['sin_sesion']['misma_copia']}/{af['sin_sesion']['de']}) · caben {cx['caben']} llamadas · 12 contratos: agente "
            f"{do['agente_sin_topes']['tokens_entrada']:,} tokens, map-reduce {do['mapreduce']['tokens_entrada']:,}")


CHECKS = {"mundo": check_mundo, "mcp": check_mcp, "identidad": check_identidad, "acl": check_acl, "gateway": check_gateway,
          "afinidad": check_afinidad, "topes": check_topes, "mapreduce": check_mapreduce, "registro": check_registro,
          "zona": check_zona, "examen": check_examen, "real": check_real, "medicion": check_medicion}


def correr(ids: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    out = {}
    for i in ids:
        try:
            ok, msg = True, CHECKS[i]()
        except Falla as e:
            ok, msg = False, str(e)
        except NotImplementedError as e:
            ok, msg = False, f"todavía no está: {e}"
        except Exception as e:  # noqa: BLE001 — un error inesperado también es un check que no pasa
            ok, msg = False, f"{type(e).__name__}: {str(e)[:300]}"
        out[i] = (ok, msg)
        if not silencio:
            print(f"{'✓' if ok else '✗'} {i:<10} {msg}", flush=True)
    return out


if __name__ == "__main__":
    pedidos = sys.argv[1:] or list(CHECKS)
    desconocidos = [p for p in pedidos if p not in CHECKS]
    if desconocidos:
        sys.exit(f"checks desconocidos: {desconocidos}. Hay: {', '.join(CHECKS)}")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
