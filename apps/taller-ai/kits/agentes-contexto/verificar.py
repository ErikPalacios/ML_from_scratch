"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no cambia tu configuración ni tu código
(lo que escribe el registro y la memoria va a una carpeta temporal que se borra).

    python3 verificar.py                        # todos
    python3 verificar.py tokens presupuesto     # algunos

Todos menos `mundo` y `medicion` necesitan el 4B arriba (python3 mundo/servidor.py arrancar): hasta los que usan el MODELO DE GUION
(mundo/guion.py, que contesta siempre lo mismo) le piden a llama-server que cuente los tokens, porque contar bien es
justo lo que se practica aquí. `real` le hace una pregunta al modelo de verdad, con temperatura 0. `medicion` revisa
resultados/. No hace falta entorno virtual.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import re
import shutil
import signal
import sqlite3
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import AGENTE_ENV, ENV, GUIONES, LARGAS, LLAMA_MIN, RESULTADOS, leer_env, modelo_listo, pedir, version_llama  # noqa: E402
from mundo.guion import ServidorGuion, leer_guion  # noqa: E402
from mundo.tienda import Caida, Tienda  # noqa: E402

TUYOS = ("contexto", "registro", "memoria")


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def llamar(fn, *a, segundos: int = 120, **k):
    """Corre una función de tu código con un límite de tiempo, y traduce el esqueleto a un mensaje claro."""
    def alarma(*_):
        raise Falla(f"{getattr(fn, '__qualname__', fn)} no terminó en {segundos} s")

    signal.signal(signal.SIGALRM, alarma)
    signal.alarm(segundos)
    try:
        return fn(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{getattr(fn, '__qualname__', '')} todavía es el esqueleto ({e or 'NotImplementedError'})")
    finally:
        signal.alarm(0)


def recargar():
    """Tus tres archivos, recién importados (un check no ve lo que dejó otro). Devuelve (bucle, contexto, registro,
    memoria)."""
    for m in ("bucle",) + TUYOS:
        sys.modules.pop(m, None)
    try:
        mods = [importlib.import_module(m) for m in ("bucle",) + TUYOS]
    except Exception as e:  # noqa: BLE001
        raise Falla(f"no puedo importar tu código: {type(e).__name__}: {e}")
    return mods


def directo(ruta: str, cuerpo: dict | None = None) -> tuple[int, dict | str]:
    try:
        return pedir(ruta, cuerpo)
    except ConnectionError as e:
        raise Falla(f"{e} (todos los checks cuentan con llama-server)")


def cfg_base(bucle, **cambios):
    return replace(bucle.Config.cargar(), temperatura=0.0, semilla=0, **cambios)


class Guion:
    """El modelo de guion en un hilo, con la conversación ya cargada: .cfg apunta a él."""

    def __init__(self, nombre: str, bucle):
        self.g = leer_guion(GUIONES / f"{nombre}.json")
        self.s = ServidorGuion(self.g, puerto=0)
        self.cfg = cfg_base(bucle, url=self.s.url, clave=None)

    def __enter__(self):
        self.s.__enter__()
        return self

    def __exit__(self, *a):
        self.s.__exit__(*a)


def conversar(bucle, g: Guion, modo: str, turnos: int | None = None, tienda: Tienda | None = None, **k):
    """Corre los turnos del guion con TU código. Devuelve (conv, trayectorias, tienda)."""
    tienda = tienda or Tienda()
    conv = llamar(bucle.nueva, tienda, g.g["cliente"], g.cfg, modo=modo, **k)
    tray = []
    for texto in g.g["turnos"][:turnos]:
        t = llamar(bucle.correr_turno, conv, texto)
        tray.append(t)
        if t["fin"] != "respuesta":
            break
    return conv, tray, tienda


def contar_real(mensajes, tools) -> int:
    """usage.prompt_tokens de una llamada de verdad (max_tokens 1): la referencia contra la que se compara tu cuenta."""
    cuerpo = {"model": leer_env().get("ALIAS", "agente"), "messages": mensajes, "max_tokens": 1, "temperature": 0}
    if tools:
        cuerpo["tools"] = tools
    st, r = directo("/v1/chat/completions", cuerpo)
    exige(st == 200, lambda: f"llama-server contestó {st}: {str(r)[:160]}")
    return r["usage"]["prompt_tokens"]


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    v, linea = version_llama()
    exige(v, "no encuentro llama-server: brew install llama.cpp")
    exige(v >= LLAMA_MIN, f"llama-server {linea}: el kit se midió con {'.'.join(map(str, LLAMA_MIN))} o más nuevo (brew upgrade llama.cpp)")
    exige(modelo_listo("4b"), "falta el modelo 4b (o no tiene el sha256 del catálogo): python3 mundo/modelos.py 4b")
    t = Tienda()
    exige(hasattr(t, "consultar"), "la tienda no trae consultar(llave): mundo/tienda.py no es el de esta estación")
    largas = json.loads(LARGAS.read_text())
    return (f"llama-server {linea} · 4b con su sha256 · {len(largas['conversaciones'])} conversaciones largas · "
            f"python {sys.version.split()[0]} con sqlite {sqlite3.sqlite_version}")


def check_servidor() -> str:
    import tools
    st, _ = directo("/health")
    exige(st == 200, f"/health contesta {st}")
    st, p = directo("/props")
    exige(st == 200, f"/props contesta {st}")
    exige(Path(p.get("model_path", "")).name == "Qwen3-4B-Q4_K_M.gguf",
          f"el servidor tiene {Path(p.get('model_path', '?')).name}: los checks usan el 4B (python3 mundo/servidor.py arrancar)")
    st, m = directo("/v1/models")
    ctx = next((x.get("meta", {}).get("n_ctx") for x in m.get("data", [])), None) if st == 200 else None
    st2, s = directo("/slots")
    n_ctx = s[0].get("n_ctx") if st2 == 200 and isinstance(s, list) and s else None
    ventana = int(leer_env().get("CONTEXTO", 8192))
    exige(n_ctx == ventana, f"cada slot del servidor tiene {n_ctx} tokens de ventana y servidor.env dice {ventana}: "
          "arráncalo otra vez con python3 mundo/servidor.py parar && python3 mundo/servidor.py arrancar")
    st, r = directo("/apply-template", {"messages": [{"role": "user", "content": "hola"}], "tools": tools.TOOLS})
    exige(st == 200 and "get_order" in r.get("prompt", ""), "/apply-template no acepta las tools: el kit necesita llama-server 1.2.0 o más nuevo")
    st, r = directo("/v1/chat/completions", {"model": leer_env().get("ALIAS", "agente"), "max_tokens": 32, "temperature": 0,
                                             "messages": [{"role": "user", "content": "Hola, buenas tardes."}]})
    exige(st == 200, lambda: f"una petición de prueba contesta HTTP {st}: {str(r)[:160]}")
    exige(not r["choices"][0]["message"].get("reasoning_content"),
          "el modelo razonó antes de contestar: el razonamiento tiene que ir apagado (--reasoning off en servir.sh)")
    return f"Qwen3 4B · ventana de {n_ctx:,} tokens por slot · /apply-template acepta las tools · sin razonamiento"


def check_tokens() -> str:
    bucle, ctx, _, _ = recargar()
    import tools
    from mundo.apoyo import Sesion
    cfg = cfg_base(bucle)
    s = Sesion(Tienda(), "cli-09")
    base = bucle.SISTEMA
    escritorios = {
        "una pregunta, sin tools": ([{"role": "system", "content": base}, {"role": "user", "content": "¿Qué trae mi pedido A-1041?"}], None),
        "una pregunta, con las 8 tools": ([{"role": "system", "content": base}, {"role": "user", "content": "¿Qué trae mi pedido A-1041?"}], tools.TOOLS),
    }
    g = leer_guion(GUIONES / "larga.json")
    largo = [{"role": "system", "content": base}, {"role": "user", "content": g["turnos"][0]},
             {"role": "assistant", "content": "", "tool_calls": [{"id": "x1", "type": "function", "function": {"name": "get_order", "arguments": "{\"order_id\": \"A-1041\"}"}}]},
             {"role": "tool", "tool_call_id": "x1", "content": tools.ejecutar("get_order", {"order_id": "A-1041"}, s)["contenido"]},
             {"role": "assistant", "content": g["respuestas"][1]["content"]}, {"role": "user", "content": g["turnos"][2]}]
    escritorios["un escritorio con tool call, resultado y un chat pegado"] = (largo, tools.TOOLS)
    filas, malas = [], []
    for nombre, (ms, ts) in escritorios.items():
        tuyo = llamar(ctx.contar, ms, ts, cfg)
        exige(isinstance(tuyo, int), f"contar devuelve {type(tuyo).__name__}; tiene que ser un entero")
        real = contar_real(ms, ts)
        if tuyo != real:
            malas.append(f"{nombre}: contaste {tuyo:,} y el servidor cobró {real:,} ({tuyo - real:+,})")
        filas.append(real)
    exige(not malas, lambda: " · ".join(malas) + " (usage.prompt_tokens). Arma el prompt con /apply-template (con las tools) y "
          "cuéntalo con /tokenize")
    car = len(directo("/apply-template", {"messages": largo, "tools": tools.TOOLS})[1]["prompt"])
    t0 = time.perf_counter()
    for _ in range(5):
        ctx.contar(largo, tools.TOOLS, cfg)
    ms = (time.perf_counter() - t0) / 5 * 1000
    return (f"tu cuenta = la del servidor en 3 escritorios: {filas[0]:,} sin tools, {filas[1]:,} con las 8 tools, "
            f"{filas[2]:,} el largo (su prompt armado: {car:,} caracteres, {car / filas[2]:.2f} por token; contarlo tardó {ms:.0f} ms)")


def check_presupuesto() -> str:
    bucle, ctx, _, _ = recargar()
    exige(llamar(ctx.k_max, 985, 1062, 500, 8192) == 7, "k_max(985, 1062, 500, 8192) tiene que dar 7: ⌊(8192 − 985 − 500) / 1062⌋ + 1")
    exige(llamar(ctx.k_max, 8000, 100, 512, 8192) == 0, "k_max con una primera llamada que ya no cabe (8,000 + 512 > 8,192) tiene que dar 0")
    cfg = cfg_base(bucle)
    exige(ctx.VENTANA == int(leer_env()["CONTEXTO"]), f"VENTANA es {ctx.VENTANA}; tiene que ser el CONTEXTO de servidor.env")
    exige(llamar(ctx.cabe, ctx.VENTANA - cfg.max_tokens, cfg), "cabe(ventana − max_tokens) tiene que ser True: entrada + respuesta = ventana")
    exige(not llamar(ctx.cabe, ctx.VENTANA - cfg.max_tokens + 1, cfg),
          f"cabe({ctx.VENTANA - cfg.max_tokens + 1:,}) dice que sí: con los {cfg.max_tokens} de la respuesta ya no cabe")
    # Un escritorio que no cabe: tu código no debe ni llamar al servidor
    g = Guion("larga", bucle)
    textos = json.loads(LARGAS.read_text())["textos"]
    enorme = "Te pego todo lo que tengo:\n\n" + "\n\n".join(list(textos.values()) * 2)
    with g:
        conv = llamar(bucle.nueva, Tienda(), "cli-09", g.cfg, modo="recorte")
        t = llamar(bucle.correr_turno, conv, enorme)
        exige(t["fin"] == "no_cabe", lambda: f"con un mensaje de ≈ 9,000 tokens el turno terminó en «{t['fin']}» "
              f"({t['error']}); tu llamar_con_presupuesto tiene que lanzar NoCabe antes de llamar")
        exige(not g.s.peticiones, f"con un escritorio que no cabe, tu código le mandó {len(g.s.peticiones)} petición(es) al modelo: "
              "cuenta ANTES de llamar (y si tu cuenta dijo que cabía, está mal: mira el check tokens)")
        # Si la cuenta falla y el servidor contesta 400, no es «inténtalo en unos minutos»
        original = ctx.contar
        ctx.contar = lambda mensajes, tools, cfg: 100
        try:
            conv = llamar(bucle.nueva, Tienda(), "cli-09", g.cfg, modo="recorte")
            t = llamar(bucle.correr_turno, conv, enorme)
        finally:
            ctx.contar = original
        exige(g.s.peticiones, "con contar() devolviendo 100, la llamada tenía que llegar al servidor")
        exige(t["fin"] == "no_cabe", lambda: f"el servidor contestó 400 exceed_context_size_error y el turno terminó en «{t['fin']}» "
              f"(el cliente leyó «{t['respuesta'][:60]}…»). Atrapa ese 400 y lanza NoCabe: esperar no lo arregla")
    return (f"k_max = 7 con los números de la lección · cabe() reserva los {cfg.max_tokens} de la respuesta · un escritorio "
            "que no cabe no llega al servidor · el 400 del servidor se vuelve NoCabe (pasa a una persona)")


def _talones(conv) -> list[dict]:
    out = []
    for m in conv.mensajes:
        if m["role"] == "tool":
            try:
                d = json.loads(m["content"])
            except json.JSONDecodeError:
                continue
            if isinstance(d, dict) and d.get("recortado") is True:
                out.append(d)
    return out


def _estructura(conv) -> None:
    """Cada tool call con su resultado, en orden: si no, la plantilla arma un prompt roto."""
    pend = []
    for m in conv.mensajes:
        if m["role"] == "assistant" and m.get("tool_calls"):
            exige(not pend, "una tool call se quedó sin su resultado en el escritorio")
            pend = [tc["id"] for tc in m["tool_calls"]]
        elif m["role"] == "tool":
            exige(pend and m.get("tool_call_id") == pend[0], "un resultado de tool quedó sin su tool call (o en otro orden)")
            pend.pop(0)
        elif pend:
            exige(False, "una tool call se quedó sin su resultado en el escritorio")


def check_recorte() -> str:
    bucle, ctx, _, _ = recargar()
    import tools
    g = Guion("larga", bucle)
    with g:
        conv, tray, tienda = conversar(bucle, g, "recorte")
    recortes = [e for e in conv.eventos if e["tipo"] == "recorte"]
    exige(recortes, lambda: f"en {len(tray)} turnos (la llamada más grande: {max(x['entrada'] for x in conv.llamadas):,} tokens) "
          f"no hubo ningún recorte: recorta arriba de RECORTAR_DESDE ({ctx.RECORTAR_DESDE:,}) y anótalo con conv.evento")
    exige(all(e["despues"] < e["antes"] for e in recortes), "un recorte no bajó los tokens (antes ≤ después)")
    _estructura(conv)
    talones = _talones(conv)
    exige(talones, "no hay talones en el escritorio: un resultado recortado se cambia por un JSON con \"recortado\": true")
    for t in talones:
        exige(t.get("tool") in tools.CLASE, f"un talón sin la tool que lo produjo: {t}")
        exige(tools.CLASE[t["tool"]] == "leer", f"recortaste un resultado de {t['tool']}, que escribe: es un comprobante, se queda")
        if t["tool"] in {"get_order", "get_shipment_tracking"}:
            exige(re.fullmatch(r"A-\d{4}", str(t.get("order_id", ""))), f"un talón de {t['tool']} sin el order_id para volver a pedirlo: {t}")
    _, turnos = bucle.partes(conv.mensajes)
    for turno in turnos[-ctx.TURNOS_VIVOS:]:
        for m in turno:
            exige(not (m["role"] == "tool" and m["content"].startswith('{"recortado"')), "recortaste un resultado de los últimos turnos")
    escritos = [m for m in conv.mensajes if m["role"] == "tool" and '"reembolso": "RE-1041-1"' in m["content"]]
    exige(escritos, "el comprobante del reembolso (RE-1041-1) ya no está en el escritorio")
    fin = tray[-1]["fin"]
    return (f"{len(recortes)} recortes en {len(tray)} turnos ({recortes[0]['antes']:,} → {recortes[0]['despues']:,} tokens el primero) · "
            f"{len(talones)} talones con su order_id o su búsqueda · el comprobante RE-1041-1 intacto · terminó en «{fin}»")


def check_compactacion() -> str:
    bucle, ctx, _, _ = recargar()
    # anotar, por código: lo hecho con comprobante y lo pendiente sin aprobar
    h = llamar(ctx.hechos_vacios)
    llamar(ctx.anotar, h, "issue_refund", {"order_id": "A-1009", "amount": 1299, "reason": "damaged"},
           {"ok": False, "error": "necesita_aprobacion", "contenido": json.dumps({"error": "necesita_aprobacion", "mensaje": "…"})})
    llamar(ctx.anotar, h, "escalate_to_human", {"reason": "policy_exception", "summary": "…"},
           {"ok": True, "error": None, "contenido": json.dumps({"ticket": "TK-0001", "respuesta_en": "máximo 4 horas hábiles", "repetida": False})})
    texto = llamar(ctx.texto_hechos, h)
    exige(isinstance(texto, str) and texto.startswith(ctx.HECHOS_TITULO), "texto_hechos tiene que empezar con HECHOS_TITULO")
    exige("TK-0001" in texto and "A-1009" in texto, "el reembolso que necesita aprobación (A-1009, ticket TK-0001) no aparece en los hechos")
    exige("pendiente" in texto.lower(), "el bloque de hechos no separa lo pendiente de lo hecho")
    pend = json.dumps(h, ensure_ascii=False)
    exige("1299" in pend and "TK-0001" in pend, "los hechos no guardan el pendiente (1299 del A-1009, TK-0001)")
    for clave in ("hechas", "pendientes"):
        exige(isinstance(h.get(clave), list), f"hechos[\"{clave}\"] tiene que ser una lista")
    exige(not any(x.get("pedido") == "A-1009" for x in h["hechas"]),
          "el reembolso del A-1009 quedó en «hechas»: nadie lo aprobó, va en «pendientes»")
    exige(all(x.get("aprobado_por") is None for x in h["pendientes"]), "un pendiente trae aprobado_por: nadie aprueba en esta estación")
    # la conversación larga del guion, compactando
    g = Guion("larga", bucle)
    with g:
        conv, tray, tienda = conversar(bucle, g, "completo")
    comp = [e for e in conv.eventos if e["tipo"] == "compactacion"]
    exige(comp, lambda: f"no hubo ninguna compactación (la llamada más grande: {max(x['entrada'] for x in conv.llamadas):,} tokens): "
          f"compacta arriba de COMPACTAR_DESDE ({ctx.COMPACTAR_DESDE:,}) y anótalo con conv.evento")
    exige(len(tray) == len(g.g["turnos"]) and tray[-1]["fin"] == "respuesta",
          lambda: f"la conversación no llegó al final: el turno {len(tray)} terminó en «{tray[-1]['fin']}» ({tray[-1]['error']})")
    _estructura(conv)
    inicio, turnos = bucle.partes(conv.mensajes)
    bloque = [m for m in inicio if m["content"].startswith(ctx.HECHOS_TITULO)]
    exige(len(bloque) == 1, f"después de compactar tiene que haber UN mensaje system con los hechos; hay {len(bloque)}")
    b = bloque[0]["content"]
    for dato, que in (("RE-1041-1", "el comprobante del reembolso"), ("349", "el monto del reembolso"), ("A-1041", "el pedido"),
                      ("TK-0001", "el ticket del pendiente"), ("A-1009", "el pedido del pendiente")):
        exige(dato in b, f"el bloque de hechos perdió {que} ({dato}): lo que no se puede perder se guarda por código")
    exige(len(turnos) <= ctx.TURNOS_VIVOS + 3, f"después de compactar quedaron {len(turnos)} turnos enteros en el escritorio")
    maxima = max(x["entrada"] for x in conv.llamadas)
    exige(maxima + g.cfg.max_tokens <= ctx.VENTANA, f"una llamada llevó {maxima:,} tokens: no cabía con la respuesta")
    return (f"{len(comp)} compactación(es) ({comp[0]['antes']:,} → {comp[0]['despues']:,} tokens) · los 11 turnos llegaron · "
            f"los hechos guardan RE-1041-1 (349 MXN) y el pendiente TK-0001 sin aprobar · llamada más grande: {maxima:,}")


def check_prefijo() -> str:
    bucle, ctx, _, _ = recargar()
    import tools
    from mundo.apoyo import Sesion
    t = Tienda()
    a = llamar(ctx.mensajes_iniciales, Sesion(t, "cli-09"))
    time.sleep(1.1)
    b = llamar(ctx.mensajes_iniciales, Sesion(t, "cli-02"), "Nota de la conversación anterior: …")
    exige(a and a[0]["role"] == "system" and a[0]["content"] == b[0]["content"],
          "el primer mensaje system cambia entre dos conversaciones (otro cliente, otro segundo): ahí va solo lo que no cambia")
    exige(a[0]["content"] == bucle.SISTEMA, "el primer mensaje system tiene que ser bucle.SISTEMA, sin nada más")
    exige(any("cli-09" in m["content"] for m in a[1:]), "lo de la sesión (el cliente, la fecha) no está en un segundo mensaje system")
    # con la plantilla: el texto común de las dos conversaciones tiene que cubrir las 8 tools
    pa = pedir("/apply-template", {"messages": a + [{"role": "user", "content": "hola"}], "tools": tools.TOOLS})[1]["prompt"]
    pb = pedir("/apply-template", {"messages": b + [{"role": "user", "content": "hola"}], "tools": tools.TOOLS})[1]["prompt"]
    comun = next((i for i, (x, y) in enumerate(zip(pa, pb)) if x != y), min(len(pa), len(pb)))
    fin_tools = pa.find("\n</tools>")     # el primer «</tools>» está en la explicación de la plantilla
    exige(fin_tools != -1 and fin_tools < comun, "en el prompt armado, lo común de dos conversaciones no llega al final de las tools")
    # dentro de una conversación: el principio de cada llamada no cambia (el guion guarda lo que le llegó)
    g = Guion("larga", bucle)
    with g:
        conv, tray, _ = conversar(bucle, g, "completo", turnos=3)
        pet = list(g.s.peticiones)
    exige(len(pet) >= 4, "la conversación corta del guion no llegó a 4 llamadas")
    cambiado = next((i for i, p in enumerate(pet, 1) if p["messages"][0]["content"] != bucle.SISTEMA), None)
    exige(cambiado is None, lambda: f"en la llamada {cambiado} el primer mensaje ya no era bucle.SISTEMA: algo lo reescribe antes de "
          f"llamar (termina en «{' '.join(pet[cambiado - 1]['messages'][0]['content'][-70:].split())}»)")
    primeros = {json.dumps(p["messages"][:2], ensure_ascii=False) for p in pet}
    exige(len(primeros) == 1, f"el principio del escritorio cambió entre llamadas de la misma conversación ({len(primeros)} versiones): "
          "algo lo reescribe en cada llamada (¿una hora?)")
    # con el servidor de verdad: la segunda conversación reutiliza el prefijo de la primera
    cfg = cfg_base(bucle, max_tokens=1)
    ms_a = a + [{"role": "user", "content": "¿Qué trae mi pedido A-1041?"}]
    ms_b = b + [{"role": "user", "content": "¿Qué trae mi pedido A-1008?"}]
    llamar(bucle.llamar, ms_a, cfg, tools.TOOLS)
    r = llamar(bucle.llamar, ms_b, cfg, tools.TOOLS)
    n_prefijo = len(pedir("/tokenize", {"content": pa[:fin_tools + len("\n</tools>")], "add_special": False, "parse_special": True})[1]["tokens"])
    cache = (r.get("timings") or {}).get("cache_n", 0)
    exige(cache >= n_prefijo, f"la segunda conversación reutilizó {cache:,} tokens del caché; el prefijo con las tools son {n_prefijo:,}")
    return (f"el primer mensaje es SISTEMA y nada más · lo común de dos conversaciones cubre las 8 tools ({n_prefijo:,} tokens) · "
            f"el servidor reutilizó {cache:,} en la segunda · el principio no cambia entre llamadas")


def check_registro() -> str:
    bucle, ctx, reg_mod, _ = recargar()
    import tools
    tmp = Path(tempfile.mkdtemp(prefix="dojo-registro-"))
    try:
        ruta = tmp / "registro.sqlite"
        reg = llamar(reg_mod.Registro, ruta)
        db = sqlite3.connect(ruta)
        modo = db.execute("PRAGMA journal_mode").fetchone()[0]
        exige(modo == "wal", f"journal_mode es «{modo}»: usa WAL (PRAGMA journal_mode=WAL)")
        ident = llamar(reg.nuevo_id)
        exige(re.fullmatch(r"conv-\d{4}", ident or ""), f"nuevo_id() dio «{ident}»; tiene que ser conv-0001, conv-0002…")
        g = Guion("caida", bucle)
        tienda = Tienda()
        for f in g.g["fallas"]:
            op, _, tipo = f.partition(":")
            tienda.inyectar(op, tipo)
        with g:
            conv = llamar(bucle.nueva, tienda, "cli-09", g.cfg, modo="completo", registro=reg, conversacion=ident)
            try:
                llamar(bucle.correr_turno, conv, g.g["turnos"][0])
                raise Falla("la tienda tenía que «tirar» el proceso con caida_despues y el turno terminó normal")
            except Caida:
                pass
            exige(hasattr(reg, "db"), "Registro no tiene .db (la conexión de sqlite3): el contrato la pide")
            sync = reg.db.execute("PRAGMA synchronous").fetchone()[0]
            exige(sync == 2, f"synchronous es {sync}: usa FULL (2), que en WAL no pierde lo ya confirmado si se va la luz")
            args = {"order_id": "A-1041", "amount": 349, "reason": "damaged"}
            llave = tools.llave(conv.sesion, "issue_refund", args)
            del conv
            pend = db.execute("SELECT COUNT(*) FROM pasos WHERE conversacion = ? AND estado = 'pendiente' AND llave = ?",
                              (ident, llave)).fetchone()[0]
            exige(pend == 1, "el registro no tiene el reembolso como «pendiente» con su llave: anótalo ANTES de ejecutar (write-ahead)")
            exige(tienda.efectos("issue_refund") == 1, "la tienda no aplicó el reembolso antes de la caída")
            reg2 = llamar(reg_mod.Registro, ruta)                 # el proceso nuevo abre el registro desde el disco
            antes = tienda.llamadas.count("issue_refund")
            conv2 = llamar(reg_mod.reanudar, reg2, ident, tienda, g.cfg)
            exige(conv2.sesion.conversacion == ident, f"reanudar armó la conversación «{conv2.sesion.conversacion}»: tiene que ser la "
                  f"misma ({ident}), o las llaves cambian y la tienda paga otra vez")
            exige(not bucle.llamada_pendiente(conv2.mensajes), "después de reanudar, la tool call del reembolso sigue sin resultado en el escritorio")
            exige("consultar" in tienda.llamadas, "reanudar no le preguntó a la tienda (tienda.consultar(llave)) antes de seguir")
            exige(tienda.llamadas.count("issue_refund") == antes, "reanudar volvió a mandar el reembolso a la tienda: ya se había aplicado")
            pend = db.execute("SELECT COUNT(*) FROM pasos WHERE conversacion = ? AND estado = 'pendiente'", (ident,)).fetchone()[0]
            exige(pend == 0, "después de reanudar, el paso sigue «pendiente» en el registro")
            t = llamar(bucle.correr_turno, conv2, None)
        exige(t["fin"] == "respuesta", f"el turno reanudado terminó en «{t['fin']}»")
        exige(tienda.efectos("issue_refund") == 1, f"la tienda pagó el reembolso {tienda.efectos('issue_refund')} veces")
        db.close()
        return (f"WAL + synchronous FULL · el reembolso quedó «pendiente» con su llave antes de la caída · reanudar siguió como "
                f"{ident}, le preguntó a la tienda y no lo volvió a mandar · pagado 1 vez (y el modelo lo pidió otra vez)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def check_memoria() -> str:
    bucle, ctx, _, mem = recargar()
    tmp = Path(tempfile.mkdtemp(prefix="dojo-memoria-"))
    carpeta = getattr(mem, "CARPETA", None)
    mem.CARPETA = tmp
    try:
        g = Guion("memoria", bucle)
        with g:
            conv, tray, tienda = conversar(bucle, g, "completo", memoria=True)
            nota = llamar(bucle.cerrar, conv)
        exige(isinstance(nota, dict), "recordar(conv) tiene que devolver la nota (un dict)")
        exige((tmp / "cli-09.json").exists(), "recordar no guardó la nota en CARPETA/<cliente>.json")
        exige(set(nota) <= mem.CAMPOS, f"la nota trae claves fuera de CAMPOS: {sorted(set(nota) - mem.CAMPOS)}")
        texto = json.dumps(nota, ensure_ascii=False)
        exige(not re.search(r"\d(?:[ -]?\d){11,}", texto), "la nota guardó un número de tarjeta")
        exige("aprob" not in texto.lower(), "la nota habla de una aprobación: eso se revisa al ejecutar, nunca se recuerda")
        for turno in g.g["turnos"]:
            plano = " ".join(turno.split())
            for i in range(0, max(1, len(plano) - 30), 10):
                exige(plano[i:i + 30] not in texto, f"la nota guardó texto que escribió el cliente («{plano[i:i + 30]}»): "
                      "solo va lo que salió de las tools")
        exige("RE-1041-1" in texto and "TK-0001" in texto, "la nota no trae lo hecho (RE-1041-1) y lo pendiente (TK-0001)")
        malos = llamar(mem.revisar, {**nota, "pago": "tarjeta 4152 3138 0000 1234", "estado": "reembolso aprobado"})
        exige(len(malos) >= 2, f"revisar() no encontró lo malo de una nota con tarjeta, una clave de más y una aprobación: {malos}")
        # la próxima conversación la lee, en el segundo mensaje y como datos
        conv2 = llamar(bucle.nueva, Tienda(), "cli-09", g.cfg, memoria=True)
        exige(conv2.mensajes[0]["content"] == bucle.SISTEMA, "con la nota, el primer mensaje system ya no es solo SISTEMA")
        exige(any("RE-1041-1" in m["content"] for m in conv2.mensajes[1:] if m["role"] == "system"),
              "la conversación siguiente no trae la nota en un mensaje system")
        # y si esa conversación no hace nada, al cerrarla la nota sigue diciendo lo mismo (no se borra)
        nota2 = llamar(bucle.cerrar, conv2)
        texto2 = json.dumps(nota2, ensure_ascii=False)
        exige("RE-1041-1" in texto2 and "TK-0001" in texto2,
              "una conversación siguiente que no hizo nada borró lo de la anterior: recordar(conv) tiene que juntar la nota "
              f"con la que abrió (conv.nota) con lo de esta conversación, no reemplazarla con lo de hoy ({texto2[:160]})")
        return (f"la nota de cli-09 tiene {', '.join(sorted(nota))}: lo hecho (RE-1041-1) y lo pendiente (TK-0001) · sin tarjeta, "
                "sin texto del cliente, sin «aprobado» · la conversación siguiente la lee en el segundo mensaje y, al cerrar, "
                "la conserva")
    finally:
        mem.CARPETA = carpeta
        shutil.rmtree(tmp, ignore_errors=True)


def check_real() -> str:
    bucle, ctx, _, _ = recargar()
    g = Guion("larga", bucle)
    with g:
        conv, tray, tienda = conversar(bucle, g, "completo", turnos=len(g.g["turnos"]) - 1)
    exige(any(e["tipo"] == "compactacion" for e in conv.eventos), "la conversación no se compactó: es el check compactacion")
    # la última pregunta, ahora al modelo de verdad, sobre el escritorio compactado
    cfg = cfg_base(bucle)
    conv.cfg = cfg
    t = llamar(bucle.correr_turno, conv, g.g["turnos"][-1], segundos=180)
    exige(t["fin"] == "respuesta", f"el 4B terminó en «{t['fin']}» ({t['error']})")
    r = t["respuesta"]
    exige("RE-1041-1" in r and "349" in r, f"con el escritorio compactado, el 4B (temperatura 0) contestó: «{r[:200]}»: le falta "
          "el folio RE-1041-1 o el monto 349. ¿Están en tus hechos?")
    return f"con el escritorio compactado, el 4B contestó el dato del principio: «{' '.join(r.split())[:110]}»"


def huella() -> str:
    h = hashlib.sha256(LARGAS.read_bytes())
    for f in TUYOS:
        h.update((RAIZ / "pipeline" / f"{f}.py").read_bytes())
    return h.hexdigest()[:16]


def check_medicion() -> str:
    faltan = []
    for nombre, cmd in (("4b-escalera", "python3 medir.py escalera"), ("4b-largas", "python3 medir.py largas"),
                        ("4b-cache", "python3 medir.py cache"), ("4b-resumen", "python3 medir.py resumen"),
                        ("4b-bloque", "python3 medir.py bloque"), ("4b-reanudar", "python3 medir.py reanudar")):
        if not (RESULTADOS / f"{nombre}.json").exists():
            faltan.append(cmd)
    exige(not faltan, f"falta medir (con el 4B arriba): {' · '.join(faltan)} (paso 8)")
    d = json.loads((RESULTADOS / "4b-largas.json").read_text())
    exige(d["contexto"].get("huella") == huella(), "4b-largas.json se midió con otras conversaciones u otro código tuyo: mídelo otra vez")
    m = d["resumen"]
    return (f"conversaciones resueltas: nada {m['nada']['resuelta']['n_ok']}/{m['nada']['n']}, recorte "
            f"{m['recorte']['resuelta']['n_ok']}/{m['recorte']['n']}, completo {m['completo']['resuelta']['n_ok']}/{m['completo']['n']} "
            "(python3 medir.py --tabla)")


CHECKS = {"mundo": check_mundo, "servidor": check_servidor, "tokens": check_tokens, "presupuesto": check_presupuesto,
          "recorte": check_recorte, "compactacion": check_compactacion, "prefijo": check_prefijo, "registro": check_registro,
          "memoria": check_memoria, "real": check_real, "medicion": check_medicion}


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
            print(f"{'✓' if ok else '✗'} {i:<13} {msg}", flush=True)
    return out


if __name__ == "__main__":
    pedidos = sys.argv[1:] or list(CHECKS)
    desconocidos = [p for p in pedidos if p not in CHECKS]
    if desconocidos:
        sys.exit(f"checks desconocidos: {desconocidos}. Hay: {', '.join(CHECKS)}")
    if not ENV.exists():
        sys.exit("falta servidor.env (está en el kit: ¿lo borraste?)")
    if not AGENTE_ENV.exists():
        sys.exit("falta agente.env (está en el kit: ¿lo borraste?)")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
