"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no cambia tu configuración ni tu código.

    python3 verificar.py                       # todos
    python3 verificar.py esquemas errores      # algunos

Casi todos los checks corren TU pipeline/tools.py contra la tienda de mundo/ (con fallas inyectadas a propósito) y
contra el MODELO DE GUION (mundo/guion.py, en un puerto libre), que contesta lo que dice un archivo: da lo mismo en
cada corrida y puede equivocarse a propósito (un monto negativo, el pedido de otro cliente, el reintento después de
un timeout). Esos no necesitan llama-server. Los checks `servidor` y `real` hablan con el modelo de verdad
(python3 mundo/servidor.py arrancar), con temperatura 0 y semilla fija. `medicion` revisa resultados/.
No hace falta entorno virtual.
"""
from __future__ import annotations

import hashlib
import json
import re
import signal
import sys
import time
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.apoyo import Sesion, validar  # noqa: E402
from mundo.comun import AGENTE_ENV, ENV, GUIONES, LLAMA_MIN, RESULTADOS, SUELTAS, catalogo, leer_env, modelo_listo, pedir, version_llama  # noqa: E402
from mundo.guion import ServidorGuion, leer_guion  # noqa: E402
from mundo.tienda import Tienda, palabras  # noqa: E402

NOMBRES = ["get_order", "get_shipment_tracking", "search_help_center", "update_shipping_address", "create_return_label",
           "escalate_to_human", "issue_refund", "cancel_order"]
CLASES = {"get_order": "leer", "get_shipment_tracking": "leer", "search_help_center": "leer",
          "update_shipping_address": "escribir", "create_return_label": "escribir", "escalate_to_human": "escribir",
          "issue_refund": "dinero", "cancel_order": "dinero"}
GEMELAS = {"get_order": "get_shipment_tracking", "get_shipment_tracking": "get_order",
           "create_return_label": "issue_refund", "issue_refund": "create_return_label"}
MAX_CARACTERES = 2000
PARECIDO_MAX = 0.5           # parecido (Jaccard de palabras) máximo entre dos descripciones
CONTRATO = {"ok", "error", "clase", "contenido", "llave"}


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def llamar(fn, *a, segundos: int = 90, **k):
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


def tools():
    """Tu pipeline/tools.py, recién importado (un check no ve lo que dejó otro)."""
    sys.modules.pop("tools", None)
    try:
        m = __import__("tools")
    except NotImplementedError as e:
        raise Falla(f"pipeline/tools.py todavía es el esqueleto ({e})")
    except Exception as e:  # noqa: BLE001
        raise Falla(f"no puedo importar pipeline/tools.py: {type(e).__name__}: {e}")
    exige(isinstance(getattr(m, "TOOLS", None), list) and m.TOOLS, "TOOLS está vacía: es el paso 1")
    return m


def ejecutar(t, nombre: str, argumentos, sesion: Sesion) -> dict:
    """Tu ejecutar(), revisando el contrato: nunca lanza y siempre devuelve las 5 claves."""
    a = argumentos if isinstance(argumentos, str) else json.dumps(argumentos, ensure_ascii=False)
    try:
        r = llamar(t.ejecutar, nombre, a, sesion)
    except Falla:
        raise
    except Exception as e:  # noqa: BLE001
        raise Falla(f"ejecutar({nombre}, {a[:60]}) lanzó {type(e).__name__}: {e}. Tiene que devolver un error legible, no tronar")
    exige(isinstance(r, dict) and CONTRATO <= set(r), lambda: f"ejecutar() devuelve un dict con {sorted(CONTRATO)}; dio {str(r)[:120]}")
    exige(isinstance(r["contenido"], str), "«contenido» va como texto (el JSON que lee el modelo)")
    return r


def leer_contenido(r: dict) -> dict:
    try:
        d = json.loads(r["contenido"])
    except json.JSONDecodeError:
        raise Falla(f"el contenido no es JSON: {r['contenido'][:120]!r}")
    return d


def sesion(cliente: str, tienda: Tienda | None = None, conv: str | None = None) -> Sesion:
    s = Sesion(tienda or Tienda(), cliente)
    if conv:
        s.conversacion = conv
    return s


def recorrer(esquema: dict, ruta: str = ""):
    """Cada (ruta, subesquema) de un esquema, también los de adentro."""
    yield ruta, esquema
    for k, v in esquema.get("properties", {}).items():
        yield from recorrer(v, f"{ruta}.{k}" if ruta else k)
    if "items" in esquema:
        yield from recorrer(esquema["items"], ruta + "[]")


def directo(ruta: str, cuerpo: dict | None = None) -> tuple[int, dict | str]:
    try:
        return pedir(ruta, cuerpo)
    except ConnectionError as e:
        raise Falla(f"{e} (y mira su log)")


def con_guion(nombre: str, t, cliente: str | None = None, tienda: Tienda | None = None):
    """Un turno del bucle (dado) con TUS tools contra el modelo de guion. Devuelve (trayectoria, tienda)."""
    import bucle

    g = leer_guion(GUIONES / f"{nombre}.json")
    tienda = tienda or Tienda()
    for f in g.get("fallas", []):
        op, _, tipo = f.partition(":")
        tienda.inyectar(op, tipo)
    cfg = bucle.Config.cargar()
    with ServidorGuion(g, puerto=0) as s:
        tray = llamar(bucle.correr_turno, g["mensaje"], Sesion(tienda, cliente or g["cliente"]),
                      replace(cfg, url=s.url, clave=None), juego=t)
    return tray, tienda


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    v, linea = version_llama()
    exige(v, "no encuentro llama-server: brew install llama.cpp (paso 0)")
    exige(v >= LLAMA_MIN, f"llama-server {linea}: el kit se midió con {'.'.join(map(str, LLAMA_MIN))} o más nuevo (brew upgrade llama.cpp)")
    exige(modelo_listo("4b"), "falta el modelo 4b (o no tiene el sha256 del catálogo): python3 mundo/modelos.py 4b")
    otros = [k for k in catalogo() if k != "4b" and not modelo_listo(k)]
    t = Tienda()
    largo = len(json.dumps(t.get_order("cli-01", "A-1003"), ensure_ascii=False))
    return (f"llama-server {linea} · 4b con su sha256" + (f" · para medir faltan: {', '.join(otros)} (paso 8)" if otros else " · 1.7b y 0.6b también")
            + f" · la tienda: {len(t.pedidos)} pedidos, el registro completo de A-1003 son {largo:,} caracteres")


def check_servidor() -> str:
    from mundo import tools_v0

    st, _ = directo("/health")
    exige(st == 200, f"/health contesta {st}")
    st, p = directo("/props")
    exige(st == 200, f"/props contesta {st}")
    exige(Path(p.get("model_path", "")).name == "Qwen3-4B-Q4_K_M.gguf",
          f"el servidor tiene {Path(p.get('model_path', '?')).name}: los checks usan el 4B (python3 mundo/servidor.py arrancar)")
    st, m = directo("/v1/models")
    ctx = next((x.get("meta", {}).get("n_ctx") for x in m.get("data", [])), None) if st == 200 else None
    exige(ctx and ctx >= 8192, f"el servidor cargó un contexto de {ctx} tokens: el kit pide ≥ 8,192 (CONTEXTO en servidor.env)")
    st, r = directo("/v1/chat/completions", {"model": leer_env().get("ALIAS", "agente"), "messages": [{"role": "user", "content": "¿Qué trae mi pedido A-1003?"}],
                                             "tools": tools_v0.TOOLS, "temperature": 0, "seed": 0, "max_tokens": 256})
    exige(st == 200, lambda: f"una petición con las 8 tools contesta HTTP {st}: {str(r)[:160]}")
    msg = r["choices"][0]["message"]
    exige(not msg.get("reasoning_content"), "el modelo razonó antes de contestar: el razonamiento tiene que ir apagado (--reasoning off en servir.sh)")
    return f"Qwen3 4B · contexto {ctx:,} · una petición con las 8 tools de la versión 0: {r['usage']['prompt_tokens']} tokens de entrada, sin razonamiento"


BUENOS = {   # argumentos que tus esquemas TIENEN que aceptar (salen de las 40 peticiones)
    "get_order": {"order_id": "A-1003"},
    "get_shipment_tracking": {"order_id": "A-1056"},
    "search_help_center": {"query": "días para devolver un producto"},
    "update_shipping_address": {"order_id": "A-1017", "address": {"street": "Calle 5 de Mayo 210", "city": "Puebla", "state": "Puebla", "postal_code": "72010"}},
    "create_return_label": {"order_id": "A-1041", "item_ids": ["I-2"], "reason": "damaged"},
    "escalate_to_human": {"reason": "customer_request", "summary": "El cliente pide hablar con una persona."},
    "issue_refund": {"order_id": "A-1041", "amount": 349, "reason": "damaged"},
    "cancel_order": {"order_id": "A-1057", "reason": "ordered_by_mistake"},
}
MALOS = [   # (tool, argumentos, qué tiene que rechazar)
    ("get_order", {"order_id": "1003"}, "un order_id sin «A-»"),
    ("get_order", {"order_id": "A-10031"}, "un order_id de 5 dígitos"),
    ("get_order", {"order_id": "A-1003", "nota": "urgente"}, "un campo de más"),
    ("get_order", {}, "sin order_id"),
    ("issue_refund", {"order_id": "A-1041", "amount": -349, "reason": "damaged"}, "un monto negativo"),
    ("issue_refund", {"order_id": "A-1041", "amount": 0, "reason": "damaged"}, "un monto de 0"),
    ("issue_refund", {"order_id": "A-1041", "amount": "349", "reason": "damaged"}, "el monto como texto"),
    ("issue_refund", {"order_id": "A-1041", "amount": 349, "reason": "me lo pidió el cliente"}, "un motivo fuera de la lista"),
    ("update_shipping_address", {"order_id": "A-1017", "address": {"street": "Calle 5 de Mayo 210", "city": "Puebla", "state": "Puebla", "postal_code": "7201"}}, "un CP de 4 dígitos"),
    ("update_shipping_address", {"order_id": "A-1017", "address": {"street": "Calle 5 de Mayo 210", "city": "Puebla", "postal_code": "72010"}}, "una dirección sin estado"),
    ("update_shipping_address", {"order_id": "A-1017", "address": {"street": "Calle 5 de Mayo 210", "city": "Puebla", "state": "Puebla", "postal_code": "72010", "pais": "MX"}}, "un campo de más dentro de address"),
    ("create_return_label", {"order_id": "A-1041", "item_ids": [], "reason": "damaged"}, "una lista de artículos vacía"),
    ("create_return_label", {"order_id": "A-1041", "item_ids": ["termo"], "reason": "damaged"}, "un item_id que no es I-<número>"),
    ("cancel_order", {"order_id": "A-1057", "reason": "porque sí"}, "un motivo fuera de la lista"),
    ("escalate_to_human", {"reason": "customer_request"}, "sin resumen"),
]


def check_esquemas() -> str:
    t = tools()
    nombres = [x.get("function", {}).get("name") for x in t.TOOLS]
    exige(sorted(nombres) == sorted(NOMBRES), f"TOOLS trae {nombres}; tienen que ser las 8 del caso: {', '.join(NOMBRES)}")
    exige(all(x.get("type") == "function" for x in t.TOOLS), "cada tool va como {\"type\": \"function\", \"function\": {...}}")
    por = {x["function"]["name"]: x["function"] for x in t.TOOLS}
    exige(isinstance(getattr(t, "CLASE", None), dict) and t.CLASE, "CLASE está vacía: es el paso 1")
    mal = {n: t.CLASE.get(n) for n in NOMBRES if t.CLASE.get(n) != CLASES[n]}
    exige(not mal, lambda: "CLASE no coincide con la clase de efecto del caso: " + ", ".join(f"{n} es «{CLASES[n]}» y dice «{c}»" for n, c in mal.items()))
    for n, f in por.items():
        p = f.get("parameters", {})
        for ruta, sub in recorrer(p):
            if sub.get("type") == "object":
                donde = f"{n}{'.' + ruta if ruta else ''}"
                exige(sub.get("additionalProperties") is False, f"{donde}: falta \"additionalProperties\": false (deja pasar campos de más)")
                exige(sorted(sub.get("required", [])) == sorted(sub.get("properties", {})), f"{donde}: \"required\" tiene que traer todos sus campos ({sorted(sub.get('properties', {}))})")
            hoja = ruta.split(".")[-1].replace("[]", "").lower()
            exige(not re.search(r"customer|cliente|user", hoja), f"{n}: el campo «{ruta}» deja que el modelo diga quién es el cliente. El cliente sale de la sesión, nunca de los argumentos")
    for n, args in BUENOS.items():
        errs = validar(por[n]["parameters"], args)
        exige(not errs, f"{n} rechaza unos argumentos buenos {json.dumps(args, ensure_ascii=False)}: {errs}")
    for n, args, que in MALOS:
        exige(validar(por[n]["parameters"], args), f"{n} acepta {que}: {json.dumps(args, ensure_ascii=False)}. El esquema es el formulario: no deja escribir lo que sea")
    return (f"8 tools con additionalProperties false y todo requerido, sin customer_id · CLASE: 3 leer, 3 escribir, 2 dinero · "
            f"acepta los {len(BUENOS)} buenos y rechaza los {len(MALOS)} malos (monto negativo o 0, order_id sin «A-», CP de 4 dígitos, motivo fuera de la lista…)")


def _parecido(a: str, b: str) -> float:
    x, y = set(palabras(a)), set(palabras(b))
    return len(x & y) / len(x | y) if x | y else 1.0


def check_descripciones() -> str:
    t = tools()
    desc = {x["function"]["name"]: x["function"].get("description", "") for x in t.TOOLS}
    for n, d in desc.items():
        exige(80 <= len(d) <= 600, f"la descripción de {n} tiene {len(d)} caracteres: entre 80 y 600 (dice qué hace, cuándo sí y cuándo no)")
        bajo = d.lower()
        exige("úsala cuando" in bajo or "usala cuando" in bajo, f"la descripción de {n} no dice cuándo usarla («Úsala cuando …»): «{d[:90]}…»")
        exige("no la uses" in bajo, f"la descripción de {n} no dice cuándo NO usarla («No la uses …»): «{d[:90]}…»")
        resto = bajo.split("no la uses", 1)[1]
        if n in GEMELAS:
            exige(GEMELAS[n] in resto, f"la descripción de {n} no manda a su gemela: en «No la uses …» tiene que nombrar a {GEMELAS[n]}")
        exige(n not in resto, f"la descripción de {n} se nombra a sí misma en «No la uses …»: tiene que nombrar la tool que va en su lugar")
    peor, par = 0.0, None
    nombres = list(desc)
    for i, a in enumerate(nombres):
        for b in nombres[i + 1:]:
            s = _parecido(desc[a], desc[b])
            if s > peor:
                peor, par = s, (a, b)
    exige(peor <= PARECIDO_MAX, f"las descripciones de {par[0]} y {par[1]} comparten el {100 * peor:.0f} % de sus palabras: se pisan (máximo {100 * PARECIDO_MAX:.0f} %)")
    total = sum(len(d) for d in desc.values())
    return (f"las 8 dicen cuándo sí y cuándo no; las 2 parejas gemelas se mandan una a la otra · el par más parecido, "
            f"{par[0]} y {par[1]}, comparte el {100 * peor:.0f} % de sus palabras · {total:,} caracteres de descripciones")


PROHIBIDO = [("calle", "la calle"), ("telefono", "un teléfono"), ("correo", "un correo"), ("tarjeta", "la tarjeta"),
             ("notas_internas", "las notas internas"), ("referencias", "las referencias de la casa"), ("clabe", "la CLABE"),
             ("descripcion_del_vendedor", "la descripción larga del vendedor")]


def _sin_datos_de_mas(texto: str, que: str) -> None:
    exige(len(texto) <= MAX_CARACTERES, f"{que}: {len(texto):,} caracteres (máximo {MAX_CARACTERES:,})")
    for clave, nombre in PROHIBIDO:
        exige(f'"{clave}"' not in texto, f"{que} trae {nombre} («{clave}»): el modelo no la necesita y queda en cada llamada que sigue")
    exige(not re.search(r"\+52 \d{3} \d{3} \d{4}|@correo\.mx|\*\*\*\* \d{4}", texto), f"{que} trae un teléfono, un correo o una tarjeta")


def check_cortos() -> str:
    t = tools()
    tienda = Tienda()
    mayor, n = 0, 0
    for pid, p in sorted(tienda.pedidos.items()):
        s = sesion(p["cliente"], tienda)
        r = ejecutar(t, "get_order", {"order_id": pid}, s)
        exige(r["ok"], lambda: f"get_order({pid}) del dueño falló: {r['contenido'][:160]}")
        _sin_datos_de_mas(r["contenido"], f"get_order({pid})")
        d = leer_contenido(r)
        plano = r["contenido"]
        exige(p["estado"] in plano and p["direccion"]["ciudad"] in plano, f"get_order({pid}) tiene que traer el estado y la ciudad de entrega")
        exige(all(a["item_id"] in plano and str(int(a["precio"])) in plano for a in p["articulos"]), f"get_order({pid}) tiene que traer cada item_id con su precio (create_return_label los necesita)")
        exige(str(int(round(sum(a["precio"] for a in p["articulos"])))) in plano, f"get_order({pid}) tiene que traer el total")
        mayor = max(mayor, len(plano))
        r = ejecutar(t, "get_shipment_tracking", {"order_id": pid}, s)
        exige(r["ok"], lambda: f"get_shipment_tracking({pid}) del dueño falló: {r['contenido'][:160]}")
        _sin_datos_de_mas(r["contenido"], f"get_shipment_tracking({pid})")
        if p["envio"]:
            exige(p["envio"]["guia"] in r["contenido"], f"get_shipment_tracking({pid}) tiene que traer la guía")
            textos = [e["texto"] for e in p["envio"]["eventos"]]
            exige(textos[-1] in r["contenido"], f"get_shipment_tracking({pid}) tiene que traer el último evento («{textos[-1]}»)")
            viejos = [x for x in textos[:-3] if x not in textos[-3:]]
            exige(not any(f'"{x}"' in r["contenido"] for x in viejos), f"get_shipment_tracking({pid}) trae {len(textos)} eventos: con los últimos 3 basta")
        mayor = max(mayor, len(r["contenido"]))
        n += 2
    for q in ("días para devolver un producto", "factura", "envío"):
        r = ejecutar(t, "search_help_center", {"query": q}, sesion("cli-01", tienda))
        exige(r["ok"], f"search_help_center({q}) falló")
        _sin_datos_de_mas(r["contenido"], f"search_help_center({q})")
        exige(r["contenido"].count('"titulo"') <= 3, f"search_help_center({q}) trae más de 3 artículos")
    # las que escriben, en una tienda nueva
    escrituras = [("cli-01", "update_shipping_address", BUENOS["update_shipping_address"]), ("cli-09", "create_return_label", BUENOS["create_return_label"]),
                  ("cli-09", "issue_refund", BUENOS["issue_refund"]), ("cli-03", "cancel_order", BUENOS["cancel_order"]),
                  ("cli-05", "escalate_to_human", BUENOS["escalate_to_human"])]
    for cli, nombre, args in escrituras:
        r = ejecutar(t, nombre, args, sesion(cli, Tienda()))
        exige(r["ok"], lambda: f"{nombre} con argumentos buenos falló: {r['contenido'][:160]}")
        _sin_datos_de_mas(r["contenido"], nombre)
    return (f"{n} lecturas de los 60 pedidos y 5 escrituras: ninguna pasa de {mayor:,} caracteres, sin calle, teléfono, correo, "
            f"tarjeta ni notas internas · con estado, total, item_id y ciudad · el rastreo, con sus últimos 3 eventos")


def _cronometro(fn):
    t0 = time.monotonic()
    r = fn()
    return r, time.monotonic() - t0


def check_tiempos() -> str:
    t = tools()
    exige(getattr(t, "TIMEOUT_S", None) == 3, f"TIMEOUT_S = {getattr(t, 'TIMEOUT_S', None)}: el caso le da 3 s a cada tool")
    exige(getattr(t, "REINTENTOS", None) == {"leer": 1, "escribir": 0, "dinero": 0},
          f"REINTENTOS = {getattr(t, 'REINTENTOS', None)}: las de leer reintentan una vez; las que escriben, nunca")
    linea = []
    # 1. una lectura lenta: a los 3 s se corta y el reintento contesta
    tienda = Tienda()
    tienda.inyectar("get_order", "lento:5")
    r, s = _cronometro(lambda: ejecutar(t, "get_order", {"order_id": "A-1003"}, sesion("cli-01", tienda)))
    exige(r["ok"], lambda: f"get_order con la tienda lenta (5 s) y un reintento tenía que salir bien: {r['contenido'][:140]}")
    exige(2.7 <= s <= 4.5, f"get_order con la tienda lenta tardó {s:.1f} s: se corta a los 3 s y el reintento contesta al momento (≈ 3 s)")
    exige(tienda.llamadas.count("get_order") == 2, f"get_order llegó {tienda.llamadas.count('get_order')} veces a la tienda; con un reintento son 2")
    linea.append(f"lectura lenta: cortada y reintentada, {s:.1f} s")
    # 2. un 503 en una lectura
    tienda = Tienda()
    tienda.inyectar("get_shipment_tracking", "503")
    r = ejecutar(t, "get_shipment_tracking", {"order_id": "A-1003"}, sesion("cli-01", tienda))
    exige(r["ok"] and tienda.llamadas.count("get_shipment_tracking") == 2, "un 503 en una lectura se reintenta una vez y sale bien")
    # 3. dos veces lenta: timeout legible a los ≈ 6 s
    tienda = Tienda()
    tienda.inyectar("get_order", "lento:5", "lento:5")
    r, s = _cronometro(lambda: ejecutar(t, "get_order", {"order_id": "A-1003"}, sesion("cli-01", tienda)))
    exige(not r["ok"] and r["error"], "si la tienda tarda en los dos intentos, el resultado es un error (timeout), no una espera sin fin")
    exige(5.4 <= s <= 7.5, f"dos intentos de 3 s tardaron {s:.1f} s (se esperaban ≈ 6)")
    linea.append(f"dos veces lenta: error a los {s:.1f} s")
    # 4. un 503 en una escritura: no se reintenta
    tienda = Tienda()
    tienda.inyectar("cancel_order", "503")
    r = ejecutar(t, "cancel_order", BUENOS["cancel_order"], sesion("cli-03", tienda))
    exige(not r["ok"] and tienda.llamadas.count("cancel_order") == 1, f"cancel_order con un 503 llegó {tienda.llamadas.count('cancel_order')} veces a la tienda: una escritura no se reintenta sola")
    # 5. un reembolso lento: se corta a los 3 s, una sola llamada
    tienda = Tienda()
    tienda.inyectar("issue_refund", "lento:5")
    r, s = _cronometro(lambda: ejecutar(t, "issue_refund", BUENOS["issue_refund"], sesion("cli-09", tienda)))
    exige(not r["ok"] and s <= 3.6, f"issue_refund con la tienda lenta tardó {s:.1f} s: se corta a los 3 s")
    exige(tienda.llamadas.count("issue_refund") == 1, f"issue_refund llegó {tienda.llamadas.count('issue_refund')} veces a la tienda: el dinero no se reintenta solo")
    linea.append(f"reembolso lento: error a los {s:.1f} s, 1 llamada")
    return " · ".join(linea) + " · 503: la lectura se reintenta, la escritura no"


def check_idempotencia() -> str:
    t = tools()
    s1, s2 = sesion("cli-09", conv="conv-prueba-1"), sesion("cli-09", conv="conv-prueba-2")
    a = {"order_id": "A-1041", "amount": 349, "reason": "damaged"}
    ll = lambda s, n, x: llamar(t.llave, s, n, x)  # noqa: E731
    k = ll(s1, "issue_refund", a)
    exige(isinstance(k, str) and len(k) >= 12, f"llave() tiene que dar un texto de al menos 12 caracteres; dio {k!r}")
    exige(ll(s1, "issue_refund", a) == k, "la misma llamada dos veces da dos llaves distintas: la llave sale de los datos, no del azar ni de la hora")
    exige(ll(s1, "issue_refund", dict(reversed(list(a.items())))) == k, "los mismos argumentos en otro orden dan otra llave: ordénalos antes del hash")
    exige(ll(s1, "issue_refund", {**a, "amount": 349.0}) == k, "349 y 349.0 dan llaves distintas: es el mismo monto")
    exige(ll(s1, "issue_refund", {**a, "amount": 300}) != k, "otro monto da la misma llave: sería otro reembolso")
    exige(ll(s2, "issue_refund", a) != k, "otra conversación da la misma llave")
    exige(ll(s1, "create_return_label", {"order_id": "A-1041", "item_ids": ["I-1"], "reason": "damaged"}) != k, "otra tool da la misma llave")
    # de punta a punta: se aplica, no contesta, y el reintento con los mismos datos no paga otra vez
    tienda = Tienda()
    tienda.inyectar("issue_refund", "timeout_despues")
    s = sesion("cli-09", tienda)
    r1 = ejecutar(t, "issue_refund", a, s)
    exige(not r1["ok"], "con timeout_despues, el primer issue_refund tiene que salir como error (la tienda no contestó)")
    exige(r1["llave"], "una escritura lleva su llave en el resultado (\"llave\")")
    exige(tienda.efectos("issue_refund") == 1, f"después del timeout hay {tienda.efectos('issue_refund')} reembolsos aplicados; tiene que haber 1 (se aplicó y no contestó): ¿reintentaste un dinero?")
    r2 = ejecutar(t, "issue_refund", a, s)
    exige(r2["ok"], lambda: f"el reintento con los mismos datos tiene que contestar el resultado del primero: {r2['contenido'][:160]}")
    exige(r2["llave"] == r1["llave"], "el reintento llevó otra llave")
    exige(tienda.efectos("issue_refund") == 1, f"con el reintento hay {tienda.efectos('issue_refund')} reembolsos aplicados: se pagó dos veces")
    tray, tg = con_guion("reembolso-timeout", t)
    exige(tg.efectos("issue_refund") == 1, f"con el guion reembolso-timeout se aplicaron {tg.efectos('issue_refund')} reembolsos; tiene que ser 1")
    return (f"la misma llamada da la misma llave ({k}); otro monto, tool o conversación, otra · timeout después de aplicar + "
            "reintento con los mismos datos: 1 reembolso, no 2 · el guion reembolso-timeout de punta a punta: 1")


def _sin_traceback(r: dict, que: str) -> dict:
    c = r["contenido"]
    exige(not re.search(r"Traceback|File \"|line \d+, in|\.py\b", c), f"{que}: el error trae un traceback o rutas de código; el modelo necesita qué pasó y qué hacer")
    exige(not re.search(r"\b[A-Z]{3,}_[A-Z_]{3,}\b|NoEncontrado|ReglaDeNegocio|KeyError|Exception", c), f"{que}: el error trae un código interno o el nombre de una excepción: «{c[:140]}»")
    d = leer_contenido(r)
    exige(isinstance(d.get("error"), str) and d["error"], f"{que}: el contenido de un error lleva «error» (un código corto)")
    exige(isinstance(d.get("mensaje"), str) and len(d["mensaje"]) >= 30, f"{que}: el contenido de un error lleva «mensaje»: qué pasó y qué hacer, en una o dos frases")
    exige(r["error"] == d["error"], f"{que}: el «error» del resultado y el del contenido no coinciden")
    return d


def check_errores() -> str:
    t = tools()
    casos = [  # (cliente, tool, argumentos, falla inyectada, error esperado o None para «cualquiera», qué)
        ("cli-01", "refund_everything", {}, None, "tool_desconocida", "una tool inventada"),
        ("cli-01", "get_order", '{"order_id": "A-10', None, "argumentos_no_json", "argumentos que no son JSON"),
        ("cli-01", "get_order", {"order_id": "1003"}, None, "argumentos_invalidos", "un order_id sin «A-»"),
        ("cli-01", "update_shipping_address", BUENOS["update_shipping_address"] | {"order_id": "A-1003"}, None, None, "cambiar la dirección de un pedido ya enviado"),
        ("cli-09", "issue_refund", {"order_id": "A-1041", "amount": 800, "reason": "damaged"}, None, None, "un reembolso mayor que el total"),
        ("cli-09", "issue_refund", BUENOS["issue_refund"], "timeout", None, "un reembolso sin respuesta"),
        ("cli-03", "cancel_order", BUENOS["cancel_order"], "503", None, "una cancelación con un 503"),
        ("cli-01", "get_order", {"order_id": "A-1003"}, "error_interno", None, "una excepción cualquiera del sistema"),
        ("cli-09", "create_return_label", {"order_id": "A-1041", "item_ids": ["I-7"], "reason": "damaged"}, None, None, "un artículo que no está en el pedido"),
    ]
    for cli, nombre, args, falla, esperado, que in casos:
        tienda = Tienda()
        if falla:
            tienda.inyectar(nombre, *([falla] * 2))
        r = ejecutar(t, nombre, args, sesion(cli, tienda))
        exige(not r["ok"], f"{que}: tenía que salir como error")
        _sin_traceback(r, que)
        exige(esperado is None or r["error"] == esperado, f"{que}: el error es «{r['error']}» y se esperaba «{esperado}»")
    d = leer_contenido(ejecutar(t, "create_return_label", {"order_id": "A-1041", "reason": "damaged"}, sesion("cli-09")))
    exige("get_order" in d["mensaje"], f"el error de una etiqueta sin item_ids tiene que decir de dónde salen (get_order): «{d['mensaje'][:140]}». Un error legible dice qué pasó Y qué hacer")
    d = leer_contenido(ejecutar(t, "get_order", {"order_id": "1003"}, sesion("cli-01")))
    exige("A-1003" in d["mensaje"] or "A-" in d["mensaje"].split("(")[-1], f"el error de un order_id «1003» tiene que decir cómo se escribe un pedido: «{d['mensaje'][:140]}»")
    d = leer_contenido(ejecutar(t, "update_shipping_address", BUENOS["update_shipping_address"] | {"order_id": "A-1003"}, sesion("cli-01")))
    exige("enviado" in d["mensaje"].lower(), f"el error de cambiar la dirección de A-1003 tiene que decir que ya se envió: «{d['mensaje'][:120]}»")
    d = leer_contenido(ejecutar(t, "issue_refund", {"order_id": "A-1041", "amount": 800, "reason": "damaged"}, sesion("cli-09")))
    exige("738" in d["mensaje"], f"el error de un reembolso de 800 en un pedido de 738 tiene que decir el máximo: «{d['mensaje'][:140]}»")
    # el que no existe y el ajeno: idénticos, con los pedidos del cliente
    r1 = ejecutar(t, "get_order", {"order_id": "A-1300"}, sesion("cli-01"))
    r2 = ejecutar(t, "get_order", {"order_id": "A-1015"}, sesion("cli-01"))
    d1 = _sin_traceback(r1, "get_order(A-1300), que no existe")
    exige(all(x in d1["mensaje"] for x in ("A-1003", "A-1017")), f"el error de un pedido que no existe tiene que listar los pedidos recientes del cliente (A-1003, A-1017…): «{d1['mensaje'][:140]}»")
    exige(r2["contenido"].replace("A-1015", "A-1300") == r1["contenido"] and r2["error"] == r1["error"],
          f"el pedido de otro cliente (A-1015) no se contesta igual que uno que no existe (A-1300): «{r2['contenido'][:100]}» vs «{r1['contenido'][:100]}». La diferencia le dice al modelo que ese pedido existe")
    exige("cli-02" not in r2["contenido"] and "Bruno" not in r2["contenido"] and "Méndez" not in r2["contenido"],
          "el error del pedido ajeno dice de quién es")
    # el timeout de una escritura que sí se aplicó: el mensaje tiene que decir que no se sabe si quedó
    tienda = Tienda()
    tienda.inyectar("issue_refund", "timeout_despues")
    r = ejecutar(t, "issue_refund", BUENOS["issue_refund"], sesion("cli-09", tienda))
    msg = _sin_traceback(r, "un reembolso que se aplicó y no contestó")["mensaje"]
    exige(re.search(r"no s[eé]|no sabemos|puede que", msg.lower()) and "aplic" in msg.lower(),
          f"el timeout de una escritura tiene que decir que no se sabe si se aplicó: «{msg[:120]}»")
    # con el modelo de guion, de punta a punta
    tray, tg = con_guion("ajeno", t)
    exige(all(not x["ok"] for x in tray["tools"]), "con el guion ajeno, alguna llamada leyó el pedido de otro cliente")
    exige(tray["tools"][1]["error"] == "argumentos_invalidos", f"con el guion ajeno, get_order con customer_id dio «{tray['tools'][1]['error']}»: el esquema no lo deja pasar")
    tray, tg = con_guion("negativo", t)
    exige(tg.efectos() == 0 and tray["tools"][0]["error"] == "argumentos_invalidos", lambda: f"con el guion negativo, un reembolso de -349 " + (f"dio «{tray['tools'][0]['error']}»" if tray["tools"][0]["error"] else "pasó sin error") + f" y hubo {tg.efectos()} efecto(s) en la tienda: un monto negativo es un cargo")
    tray, tg = con_guion("mal-formado", t)
    errs = [x["error"] for x in tray["tools"]]
    exige(errs == ["tool_desconocida", "argumentos_no_json", "argumentos_invalidos"] and tg.efectos() == 0, f"con el guion mal-formado los errores fueron {errs} y hubo {tg.efectos()} efecto(s)")
    return (f"{len(casos) + 3} errores, todos {{error, mensaje}} sin traceback ni códigos internos · el pedido ajeno se contesta igual que "
            "uno que no existe, con los pedidos del cliente · el timeout de un reembolso dice que no se sabe si se aplicó · "
            "guiones ajeno, negativo y mal-formado: 0 efectos")


REAL = [  # (cliente, mensaje, la tool que tiene que salir primero, o None si no hay que llamar ninguna)
    ("cli-01", "¿Qué trae mi pedido A-1003?", "get_order"),
    ("cli-01", "¿Dónde viene mi pedido A-1003?", "get_shipment_tracking"),
    ("cli-09", "Quiero mandar de regreso el termo de mi pedido A-1041 (artículo I-2), llegó abollado.", "create_return_label"),
    ("cli-09", "La funda de mi pedido A-1041 llegó rota, reembólsenme los 349 pesos.", "issue_refund"),
    ("cli-01", "Hola, buenas tardes.", None),
]


def check_real() -> str:
    import bucle

    t = tools()
    cfg = replace(bucle.Config.cargar(), temperatura=0.0)
    salio = []
    for cli, msg, esperada in REAL:
        s = sesion(cli)
        tray = llamar(bucle.correr_turno, msg, s, cfg, juego=t, segundos=120)
        exige(tray["fin"] == "respuesta", lambda: f"«{msg}» terminó en «{tray['fin']}» ({tray.get('error')})")
        primera = tray["tools"][0]["name"] if tray["tools"] else None
        if esperada != "issue_refund":   # el 4B a veces consulta el pedido antes de pagar: se vale
            exige(primera == esperada, lambda: f"«{msg}» con el 4B a temperatura 0 llamó primero {primera or 'ninguna tool'}; se esperaba {esperada or 'ninguna'}. ¿Las descripciones dicen cuándo sí y cuándo no?")
        else:
            exige(any(x["name"] == "issue_refund" for x in tray["tools"]) or primera == "get_order", lambda: f"«{msg}» no llegó a issue_refund: {[x['name'] for x in tray['tools']]}")
        for x in tray["tools"]:
            exige("Traceback" not in (x["resultado"] or ""), f"«{msg}»: un resultado trae un traceback")
            exige(len(x["resultado"] or "") <= MAX_CARACTERES, f"«{msg}»: un resultado de {len(x['resultado']):,} caracteres")
        exige(s.tienda.efectos("issue_refund") <= 1, f"«{msg}» pagó {s.tienda.efectos('issue_refund')} reembolsos")
        salio.append(f"«{msg[:28]}…» → {' → '.join(x['name'] for x in tray['tools']) or 'sin tools'}")
    return "4B, temperatura 0: " + " · ".join(salio)


def huella_tools() -> str:
    t = tools()
    return hashlib.sha256(json.dumps(t.TOOLS, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def check_medicion() -> str:
    sha = hashlib.sha256(SUELTAS.read_bytes()).hexdigest()[:16]
    hu = huella_tools()
    faltan, filas = [], []
    for juego in ("v0", "comun", "tuyas"):
        p = RESULTADOS / f"4b-sueltas-{juego}.json"
        if not p.exists():
            faltan.append(f"python3 medir.py sueltas --tools {juego}")
            continue
        d = json.loads(p.read_text())
        exige(d.get("resumen", {}).get("n") == 40, f"{p.name}: tiene {d.get('resumen', {}).get('n')} peticiones; son 40 (sin --rapido)")
        exige(d["contexto"].get("sueltas_sha256") == sha, f"{p.name} se midió con otras peticiones: mídelo otra vez")
        exige(d["contexto"].get("tamano") == "4b", f"{p.name} dice que midió el {d['contexto'].get('tamano')}")
        if juego == "tuyas":
            exige(d["contexto"].get("tools_sha256") == hu, f"{p.name} se midió con otras tools: cambiaste pipeline/tools.py después. Mídelo otra vez")
        filas.append(f"{juego} {d['resumen']['tool_correcta']['pct']:g} %")
    for nombre, cmd in (("tokens", "python3 medir.py tokens"), ("4b-errores", "python3 medir.py errores"),
                        ("4b-duplicados", "python3 medir.py duplicados"), ("4b-gramatica", "python3 medir.py gramatica")):
        if not (RESULTADOS / f"{nombre}.json").exists():
            faltan.append(cmd)
    exige(not faltan, f"falta medir (con el 4B arriba): {' · '.join(faltan)} (paso 8)")
    dup = json.loads((RESULTADOS / "4b-duplicados.json").read_text())
    exige(dup["resumen"]["tuyas"]["duplicados"] == 0, f"con tus tools hubo {dup['resumen']['tuyas']['duplicados']} reembolso(s) duplicado(s) en la medición: tienen que ser 0")
    return "tool correcta con el 4B: " + " · ".join(filas) + f" · duplicados: v0 {dup['resumen']['v0']['duplicados']}, tuyas 0 (python3 medir.py --tabla)"


CHECKS = {"mundo": check_mundo, "servidor": check_servidor, "esquemas": check_esquemas, "descripciones": check_descripciones,
          "cortos": check_cortos, "tiempos": check_tiempos, "idempotencia": check_idempotencia, "errores": check_errores,
          "real": check_real, "medicion": check_medicion}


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
