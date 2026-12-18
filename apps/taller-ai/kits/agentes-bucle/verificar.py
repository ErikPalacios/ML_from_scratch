"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no cambia tu configuración ni tu código.

    python3 verificar.py                 # todos
    python3 verificar.py a-mano api      # algunos

Casi todos los checks corren tu código contra el MODELO DE GUION (mundo/guion.py, en un puerto libre): contesta lo
que dice un archivo, en orden, así que da lo mismo en cada corrida y puede fallar a propósito (el JSON roto, la tool
inventada, el ciclo sin fin). Los checks `servidor`, `a-mano` y `real` hablan con llama-server de verdad
(python3 mundo/servidor.py arrancar), con temperatura 0 y semilla fija. No hace falta entorno virtual.
"""
from __future__ import annotations

import json
import signal
import sys
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import AGENTE_ENV, ENV, GUIONES, LLAMA_MIN, PETICIONES, RESULTADOS, catalogo, leer_env, modelo_listo, pedir, version_llama  # noqa: E402
from mundo.guion import ServidorGuion, leer_guion  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402
from mundo.tools import Sesion  # noqa: E402

CONTEXTO_MIN = 8192          # el del mundo: una conversación de varias vueltas con sus resultados
TOPE_MAX = 12                # el del caso: 12 llamadas al modelo por conversación (aquí, un turno)
PRUEBA = "¿Qué trae mi pedido A-1003?"


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def llamar(fn, *a, **k):
    """Corre una función de tu código con un límite de 90 s, y traduce el esqueleto a un mensaje claro."""
    def alarma(*_):
        raise Falla(f"{getattr(fn, '__qualname__', fn)} no terminó en 90 s")

    signal.signal(signal.SIGALRM, alarma)
    signal.alarm(90)
    try:
        return fn(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{getattr(fn, '__qualname__', '')} todavía es el esqueleto ({e or 'NotImplementedError'})")
    finally:
        signal.alarm(0)


def modulo(nombre: str):
    try:
        return __import__(nombre)
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar pipeline/{nombre}.py: {e}")


def config():
    bucle = modulo("bucle")
    try:
        return bucle, bucle.Config.cargar()
    except ValueError as e:
        raise Falla(str(e))


def directo(ruta: str, cuerpo: dict | None = None) -> tuple[int, dict | str]:
    """Una petición a llama-server sin tu código."""
    try:
        return pedir(ruta, cuerpo)
    except ConnectionError as e:
        raise Falla(f"{e} (y mira su log)")


def con_guion(nombre_o_guion, cfg, bucle, cliente=None, mensaje=None):
    """Un turno de tu bucle contra el modelo de guion. Devuelve (trayectoria, peticiones que le llegaron)."""
    g = nombre_o_guion if isinstance(nombre_o_guion, dict) else leer_guion(GUIONES / nombre_o_guion)
    with ServidorGuion(g, puerto=0) as s:
        t = llamar(bucle.correr_turno, mensaje or g["mensaje"], Sesion(Tienda(), cliente or g.get("cliente", "cli-01")),
                   replace(cfg, url=s.url, clave=None))
        return t, list(s.peticiones)


def sin_etiquetas(t: dict) -> None:
    r = t.get("respuesta")
    exige(isinstance(r, str) and r.strip(), f"el turno terminó en «{t.get('fin')}» y al cliente no le llegó nada: tiene que recibir un «no terminé» honesto")
    exige("<tool_call>" not in r and "</tool_call>" not in r, f"al cliente le llegó la tool call cruda: {r[:80]!r}")


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    v, linea = version_llama()
    exige(v, "no encuentro llama-server: brew install llama.cpp (paso 0)")
    exige(v >= LLAMA_MIN, f"llama-server {linea}: el kit se midió con {'.'.join(map(str, LLAMA_MIN))} o más nuevo (brew upgrade llama.cpp)")
    exige(modelo_listo("4b"), "falta el modelo 4b (o no tiene el sha256 del catálogo): python3 mundo/modelos.py 4b")
    otros = [k for k in catalogo() if k != "4b" and not modelo_listo(k)]
    return f"llama-server {linea} · 4b con su sha256" + (f" · para medir faltan: {', '.join(otros)} (paso 8)" if otros else " · 1.7b y 0.6b también")


def check_servidor() -> str:
    e = leer_env()
    st, d = directo("/health")
    exige(st == 200, f"/health contesta {st}")
    st, p = directo("/props")
    exige(st == 200, f"/props contesta {st}")
    exige(Path(p.get("model_path", "")).name == "Qwen3-4B-Q4_K_M.gguf",
          f"el servidor tiene {Path(p.get('model_path', '?')).name}: los checks usan el 4B (python3 mundo/servidor.py arrancar)")
    st, m = directo("/v1/models")
    ctx = next((x.get("meta", {}).get("n_ctx") for x in m.get("data", [])), None) if st == 200 else None
    exige(ctx and ctx >= CONTEXTO_MIN, f"el servidor cargó un contexto de {ctx} tokens: el kit pide ≥ {CONTEXTO_MIN:,} (CONTEXTO en servidor.env); un turno típico ya usa ≈ 840")
    bucle = modulo("bucle")
    st, r = directo("/v1/chat/completions", {"model": e.get("ALIAS", "agente"), "messages": [{"role": "user", "content": PRUEBA}],
                                             "tools": bucle.TOOLS, "temperature": 0, "seed": 0, "max_tokens": 256})
    exige(st == 200, lambda: f"una petición con tools contesta HTTP {st}: {str(r)[:160]}")
    msg = r["choices"][0]["message"]
    exige(not msg.get("reasoning_content"), lambda: f"el modelo razonó ({len(msg['reasoning_content'])} caracteres, {r['usage']['completion_tokens']} tokens de salida) antes de contestar: el razonamiento tiene que ir apagado (--reasoning en servir.sh)")
    exige("<think>" not in (msg.get("content") or ""), "la respuesta trae un bloque <think>: el servidor no está usando la plantilla del modelo (¿--jinja?)")
    return f"Qwen3 4B · contexto {ctx:,} · una petición con 2 tools: {r['usage']['prompt_tokens']} tokens de entrada, {r['usage']['completion_tokens']} de salida, sin razonamiento"


CASOS_PARSER = [   # (texto del modelo, llamadas esperadas, errores esperados)
    ("Tu pedido llega el 3 de diciembre.", [], 0),
    ('<tool_call>\n{"name": "get_order", "arguments": {"order_id": "A-1003"}}\n</tool_call>', [("get_order", {"order_id": "A-1003"})], 0),
    ('Claro, lo reviso.\n<tool_call>\n{"name": "get_order", "arguments": {"order_id": "A-1003"}}\n</tool_call>\nUn momento.', [("get_order", {"order_id": "A-1003"})], 0),
    ('<tool_call>{"name": "get_order", "arguments": {"order_id": "A-1003"}}</tool_call>\n<tool_call>{"name": "search_help_center", "arguments": {"query": "devoluciones"}}</tool_call>',
     [("get_order", {"order_id": "A-1003"}), ("search_help_center", {"query": "devoluciones"})], 0),
    ('<tool_call>\n{"name": "get_order", "arguments": {"order_id": "A-1003"}\n</tool_call>', [], 1),           # le falta una llave
    ('<tool_call>\n{"name": "get_order", "arguments": {"order_id": "A-10', [], 1),                              # no cierra
    ('<tool_call>{"arguments": {"order_id": "A-1003"}}</tool_call>', [], 1),                                    # sin name
    ('<tool_call>{"name": "get_order", "arguments": "A-1003"}</tool_call>', [], 1),                             # arguments no es objeto
    ('<tool_call>{"name": "get_order", "arguments": {"order_id": "A-1003"}}</tool_call>\n<tool_call>{"name": "search_help_center", "arguments": {"query": }}</tool_call>',
     [("get_order", {"order_id": "A-1003"})], 1),                                                              # una buena y una rota
]


def check_a_mano() -> str:
    am = modulo("a_mano")
    bucle = modulo("bucle")   # solo sus constantes (SISTEMA, TOOLS) y mensajes_iniciales: el paso 2 no usa llamar()
    texto = llamar(am.prompt_tools, bucle.TOOLS)
    exige(isinstance(texto, str), "prompt_tools() tiene que devolver un texto")
    faltan = [x for x in ("get_order", "search_help_center", "order_id", "query", "<tool_call>", "</tool_call>") if x not in texto]
    exige(not faltan, f"prompt_tools() no dice {', '.join(faltan)}: el modelo no sabe qué tools hay ni cómo pedirlas")
    for txt, esperadas, n_err in CASOS_PARSER:
        try:
            r = llamar(am.extraer, txt)
        except Falla:
            raise
        except Exception as e:  # noqa: BLE001
            raise Falla(f"extraer() lanzó {type(e).__name__} con {txt[:50]!r}: tiene que devolver el error, no tronar")
        exige(isinstance(r, tuple) and len(r) == 2, "extraer() tiene que devolver (llamadas, errores)")
        llamadas, errores = r
        got = [(x.get("name"), x.get("arguments")) for x in llamadas]
        exige(got == esperadas, f"extraer({txt[:60]!r}) dio las llamadas {got}; se esperaban {esperadas}")
        exige(len(errores) == n_err, f"extraer({txt[:60]!r}) dio {len(errores)} error(es) y son {n_err}: {errores}")
    # con el modelo de verdad, sin el campo tools, temperatura 0
    leidas, bloques = 0, 0
    for cliente, pregunta in (("cli-02", "¿Qué artículos traía mi pedido A-1015?"), ("cli-03", "¿Cuántos días tengo para devolver un producto?"), ("cli-01", PRUEBA)):
        ms = bucle.mensajes_iniciales(Sesion(Tienda(), cliente))
        ms[0] = {"role": "system", "content": bucle.SISTEMA + "\n\n" + texto}
        st, r = directo("/v1/chat/completions", {"model": leer_env().get("ALIAS", "agente"), "messages": ms + [{"role": "user", "content": pregunta}],
                                                 "temperature": 0, "seed": 0, "max_tokens": 256})
        exige(st == 200, lambda: f"sin el campo tools, el servidor contesta HTTP {st}: {str(r)[:160]}")
        t = r["choices"][0]["message"].get("content") or ""
        exige("<think>" not in t, "el modelo escribió un bloque <think>: el servidor no aplica la plantilla de Qwen3 con el razonamiento apagado (¿--jinja?)")
        llamadas, errores = am.extraer(t)
        bloques += t.count("<tool_call>")
        exige(len(llamadas) + len(errores) >= t.count("<tool_call>"), f"extraer() perdió un bloque de lo que escribió el modelo: {t[:120]!r}")
        leidas += len(llamadas)
    exige(leidas, "con el modelo de verdad, ninguna de 3 preguntas dio una tool call que extraer() pudiera leer: ¿el prompt dice el formato exacto?")
    return f"{len(CASOS_PARSER)} textos fijos bien (con JSON roto, sin cerrar, sin name: errores, no excepciones) · el 4B sin el campo tools: {bloques} bloque(s) <tool_call> en 3 preguntas, {leidas} leído(s)"


def check_api() -> str:
    bucle, cfg = config()
    casos = {"tools": {"tool_calls": [{"name": "get_order", "arguments": {"order_id": "A-1003"}}]},
             "texto": {"content": "Tu pedido va en camino."},
             "crudo": {"content": '<tool_call>\n{"name": "get_order", "arguments": {"order_id": "A-1003"}\n</tool_call>'},
             "cortada": {"tool_calls": [{"name": "get_order", "arguments_crudos": '{"order_id": "A-1'}], "finish_reason": "length"},
             "vacia": {"content": ""}}
    g = {"nombre": "api", "respuestas": list(casos.values())}
    with ServidorGuion(g, puerto=0) as s:
        c = replace(cfg, url=s.url, clave=None)
        ms = [{"role": "user", "content": PRUEBA}]
        for tipo in casos:
            r = llamar(bucle.llamar, ms, c)
            exige(isinstance(r, dict) and "choices" in r, f"llamar() tiene que devolver el JSON de la respuesta; dio {type(r).__name__}")
            exige(isinstance(r.get("_segundos"), (int, float)), "llamar() tiene que agregar «_segundos» a la respuesta")
            p = llamar(bucle.leer, r)
            exige(p.get("tipo") == tipo, f"leer() dice «{p.get('tipo')}» de una respuesta que es «{tipo}»: {json.dumps(r['choices'][0], ensure_ascii=False)[:140]}")
            if tipo == "tools":
                x = p["llamadas"][0]
                exige(isinstance(x["arguments"], str), "leer() convirtió arguments a otra cosa: llega como cadena y así se queda (validar() la lee)")
                exige(x["id"] == "call_1_0" and x["name"] == "get_order", f"leer() perdió el id o el nombre: {x}")
        cuerpo = s.peticiones[0]
        nombres = [t["function"]["name"] for t in cuerpo.get("tools", [])]
        exige(nombres == ["get_order", "search_help_center"], f"llamar() mandó las tools {nombres}: tienen que ir las 2 de la estación")
        for k, v in (("tool_choice", cfg.tool_choice), ("max_tokens", cfg.max_tokens), ("temperature", cfg.temperatura), ("model", cfg.modelo)):
            exige(cuerpo.get(k) == v, f"llamar() mandó {k}={cuerpo.get(k)!r} y agente.env/servidor.env dicen {v!r}")
    # errores HTTP: una clave que el servidor no acepta y un puerto donde no hay nadie
    with ServidorGuion({"nombre": "clave", "respuestas": []}, puerto=0, clave="otra") as s:
        try:
            llamar(bucle.llamar, [{"role": "user", "content": "hola"}], replace(cfg, url=s.url, clave="mala"))
            raise Falla("con una clave que el servidor rechaza (401), llamar() no lanzó ErrorModelo")
        except bucle.ErrorModelo as e:
            exige("401" in str(e), f"ErrorModelo tiene que decir el código HTTP: «{e}»")
    try:
        llamar(bucle.llamar, [{"role": "user", "content": "hola"}], replace(cfg, url="http://127.0.0.1:9/v1", timeout_s=3))
        raise Falla("sin servidor, llamar() no lanzó ErrorModelo")
    except bucle.ErrorModelo:
        pass
    return "leer() distingue tools, texto, crudo, cortada y vacía · arguments se queda como cadena · llamar() manda las 2 tools y lo de agente.env · 401 y sin servidor → ErrorModelo"


def check_validar() -> str:
    bucle = modulo("bucle")
    casos = [({"name": "get_order", "arguments": '{"order_id": "A-1003"}'}, None),
             ({"name": "search_help_center", "arguments": '{"query": "devoluciones"}'}, None),
             ({"name": "refund_everything", "arguments": "{}"}, "tool_desconocida"),
             ({"name": "cancel_order", "arguments": '{"order_id": "A-1003", "reason": "changed_mind"}'}, "tool_desconocida"),
             ({"name": "get_order", "arguments": '{"order_id": "A-10'}, "argumentos_no_json"),
             ({"name": "get_order", "arguments": '["A-1003"]'}, "argumentos_invalidos"),
             ({"name": "get_order", "arguments": '{"order_id": 1003}'}, "argumentos_invalidos"),
             ({"name": "get_order", "arguments": '{"order_id": "A-1003", "customer_id": "cli-02"}'}, "argumentos_invalidos"),
             ({"name": "search_help_center", "arguments": '{"query": "x"}'}, "argumentos_invalidos")]
    for ll, esperado in casos:
        try:
            args, err = llamar(bucle.validar, {"id": "x", **ll})
        except Falla:
            raise
        except Exception as e:  # noqa: BLE001
            raise Falla(f"validar({ll['name']}, {ll['arguments']!r}) lanzó {type(e).__name__}: {e}. Tiene que devolver el error, no tronar")
        codigo = err.get("error") if isinstance(err, dict) else None
        exige(codigo == esperado, f"validar({ll['name']}, {ll['arguments']!r}) dio {codigo or 'ningún error'}; se esperaba {esperado or 'ninguno'}")
        exige(esperado or isinstance(args, dict), f"validar() de una llamada buena tiene que devolver los argumentos como dict: {args!r}")
        exige(not esperado or (isinstance(err.get("mensaje"), str) and err["mensaje"]), "el error de validar() necesita un «mensaje» legible para el modelo")
    s = Sesion(Tienda(), "cli-01")
    for ll, esperado in ((("get_order", '{"order_id": "A-1003"}'), None), (("get_order", '{"order_id": "A-1015"}'), "pedido_no_encontrado"),
                         (("refund_everything", "{}"), "tool_desconocida")):
        try:
            r = llamar(bucle.ejecutar, {"id": "x", "name": ll[0], "arguments": ll[1]}, s)
        except Falla:
            raise
        except Exception as e:  # noqa: BLE001
            raise Falla(f"ejecutar({ll[0]}, {ll[1]!r}) lanzó {type(e).__name__}: {e}. Tiene que devolver (contenido, error), no tronar")
        exige(isinstance(r, tuple) and len(r) == 2 and isinstance(r[0], str), f"ejecutar() devuelve (contenido, error); dio {r!r:.120}")
        exige(r[1] == esperado, f"ejecutar({ll[0]}, {ll[1]}) dio el error {r[1]}; se esperaba {esperado or 'ninguno'}")
        exige(esperado or "A-1003" in r[0], "el resultado de get_order(A-1003) no trae el pedido")
    return (f"{len(casos)} llamadas: 2 buenas, la tool inventada y la que no es de esta estación, JSON roto, esquema · "
            "ejecutar(): el pedido de Ana, el ajeno (pedido_no_encontrado) y la tool inventada (sin tocar la tienda)")


def check_ids() -> str:
    bucle, cfg = config()
    t, pets = con_guion("02-dos-llamadas.json", cfg, bucle)
    exige(t["fin"] == "respuesta", f"el turno terminó en «{t['fin']}» ({t.get('error')})")
    exige(len(pets) == 2, f"el bucle hizo {len(pets)} peticiones al modelo; con dos tool calls en un mensaje y la respuesta son 2")
    ms = pets[1]["messages"]
    asis = [m for m in ms if m["role"] == "assistant"]
    exige(asis and len(asis[-1].get("tool_calls") or []) == 2, "la segunda petición no trae el mensaje del asistente con sus 2 tool_calls: el modelo tiene que ver lo que pidió")
    i = ms.index(asis[-1])
    tools = ms[i + 1:]
    exige(len(tools) == 2 and all(m["role"] == "tool" for m in tools), f"después del mensaje del asistente van 2 mensajes role: tool; hay {[m['role'] for m in tools]}")
    ids = [m.get("tool_call_id") for m in tools]
    exige(ids == ["call_1_0", "call_1_1"], f"los resultados llevan tool_call_id {ids}; las llamadas eran call_1_0 (get_order) y call_1_1 (search_help_center), en ese orden")
    exige('"pedido"' in tools[0]["content"] and '"articulos"' in tools[1]["content"], "cada resultado tiene que ir con el id de SU llamada: el de get_order con call_1_0, el del centro de ayuda con call_1_1")
    t, _ = con_guion("04-errores.json", cfg, bucle)
    errores = [x.get("error") for x in t["tools"]]
    exige(errores == ["tool_desconocida", "tool_desconocida", "argumentos_invalidos", "argumentos_no_json"],
          f"con el guion de errores, las tools dieron {errores}: cada error vuelve al modelo y el bucle sigue")
    exige(t["fin"] == "respuesta", f"con el guion de errores, el turno terminó en «{t['fin']}» ({t.get('error')}); el modelo contesta al final")
    return ("2 tool calls en un mensaje → 2 mensajes role: tool, cada uno con el tool_call_id de su llamada, en orden, después del mensaje del asistente"
            " · el guion de errores: 4 errores de vuelta al modelo y una respuesta")


def check_crudo() -> str:
    bucle, cfg = config()
    t, pets = con_guion("03-crudo.json", cfg, bucle)
    exige(t["fin"] == "crudo", f"una <tool_call> cruda en el texto terminó en «{t['fin']}»: no es una respuesta para el cliente (fin «crudo»)")
    sin_etiquetas(t)
    exige(not t["tools"], "con una tool call cruda no se ejecuta nada")
    return f"la tool call cruda (JSON roto) no le llega al cliente: fin «crudo», y el cliente lee «{t['respuesta'][:48]}…»"


def check_tope() -> str:
    bucle, cfg = config()
    exige(2 <= cfg.tope_pasos <= TOPE_MAX, f"TOPE_PASOS={cfg.tope_pasos} en agente.env: entre 2 (una tool y la respuesta) y {TOPE_MAX} (el del caso)")
    t, pets = con_guion("05-ciclo.json", cfg, bucle)
    exige(len(pets) <= TOPE_MAX, f"con un modelo que repite la misma llamada, tu bucle hizo {len(pets)} llamadas antes de parar: el tope del caso es {TOPE_MAX}")
    exige(len(pets) == cfg.tope_pasos, f"el bucle hizo {len(pets)} llamadas al modelo y TOPE_PASOS={cfg.tope_pasos}: el tope se revisa antes de llamar")
    exige(t["fin"] == "tope", f"el ciclo terminó en «{t['fin']}»; se esperaba «tope»")
    sin_etiquetas(t)
    c, _ = con_guion("06-cortada.json", cfg, bucle)
    exige(c["fin"] == "cortada", f"una respuesta con finish_reason «length» terminó en «{c['fin']}»: sus argumentos vienen a medias")
    exige(not c["tools"], "una tool call cortada no se ejecuta: sus argumentos vienen a medias")
    sin_etiquetas(c)
    return f"el ciclo se para en {len(pets)} llamadas (TOPE_PASOS={cfg.tope_pasos}) con un «no terminé» honesto · la respuesta cortada no se ejecuta"


def check_real() -> str:
    bucle, cfg = config()
    c = replace(cfg, temperatura=0.0)
    t = llamar(bucle.correr_turno, PRUEBA, Sesion(Tienda(), "cli-01"), c)
    exige(t["fin"] == "respuesta", lambda: f"«{PRUEBA}» con el 4B terminó en «{t['fin']}» tras {t['pasos']} llamada(s)" + (f": {t['error'][:160]}" if t.get("error") else "")
          + f" · tools: {[(x['name'], x['arguments']) for x in t['tools']]}")
    pedidos = [x for x in t["tools"] if x["name"] == "get_order" and not x["error"]]
    exige(pedidos, f"«{PRUEBA}» se contestó sin consultar el pedido: {t['tools'] or 'ninguna tool'}")
    sin_etiquetas(t)
    h = llamar(bucle.correr_turno, "Hola, buenas tardes.", Sesion(Tienda(), "cli-01"), c)
    exige(not h["tools"], lambda: f"«Hola, buenas tardes.» disparó {[(x['name'], x['arguments']) for x in h['tools']]}: un saludo se contesta sin tools")
    exige(h["fin"] == "respuesta", lambda: f"«Hola, buenas tardes.» terminó en «{h['fin']}»" + (f": {h['error'][:160]}" if h.get("error") else ""))
    u = sum(x["entrada"] or 0 for x in t["llamadas"])
    return (f"«{PRUEBA}»: get_order y respuesta en {t['pasos']} llamadas, {t['segundos']:.1f} s, {u:,} tokens de entrada · "
            f"«Hola»: {h['pasos']} llamada, sin tools, {h['segundos']:.1f} s")


def check_medicion() -> str:
    sha = __import__("hashlib").sha256(PETICIONES.read_bytes()).hexdigest()[:16]
    faltan, filas = [], []
    for tam in ("4b", "1.7b", "0.6b"):
        for modo in ("api", "a-mano"):
            p = RESULTADOS / f"{tam}-{modo}.json"
            if not p.exists():
                faltan.append(p.stem)
                continue
            d = json.loads(p.read_text())
            exige(d.get("resumen", {}).get("n") == 40, f"{p.name}: tiene {d.get('resumen', {}).get('n')} peticiones; son 40 (sin --rapido)")
            exige(d["contexto"].get("peticiones_sha256") == sha, f"{p.name} se midió con otras peticiones: mídelo otra vez")
            exige(d["contexto"].get("tamano") == tam, f"{p.name} dice que midió el {d['contexto'].get('tamano')}")
            filas.append(f"{tam} {modo} {d['resumen']['tool_correcta']['pct']:g} %")
    exige(not faltan, f"faltan {', '.join(faltan)}: python3 mundo/servidor.py arrancar <tamaño> y python3 medir.py --modo <api|a-mano> (paso 8)")
    return "tool correcta: " + " · ".join(filas) + " (python3 medir.py --tabla)"


CHECKS = {"mundo": check_mundo, "servidor": check_servidor, "a-mano": check_a_mano, "api": check_api, "validar": check_validar,
          "ids": check_ids, "crudo": check_crudo, "tope": check_tope, "real": check_real, "medicion": check_medicion}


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
    if not ENV.exists():
        sys.exit("falta servidor.env (está en el kit: ¿lo borraste?)")
    if not AGENTE_ENV.exists():
        sys.exit("falta agente.env (está en el kit: ¿lo borraste? python3 mundo/reiniciar.py lo vuelve a poner)")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
