"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no cambia tu configuración ni tu código.

    .venv/bin/python verificar.py                  # todos
    .venv/bin/python verificar.py lista token      # algunos

Importa la biblioteca mcp: córrelo con el python del entorno (.venv/bin/python). Cada check que necesita tu servidor
lo sirve en un hilo de este proceso, en un puerto libre y en 127.0.0.1 (no usa el de mundo/fondo.py). lista, token y
cliente no necesitan nada más. juego, puerta y orden usan el modelo de guion o llama-server para contar tokens y
armar el prompt: el 4B tiene que estar arriba (python3 mundo/servidor.py arrancar). tercero lanza el servidor de la
paquetería por stdio y arranca el teléfono de casa. real le pide dos conversaciones al 4B. medicion revisa resultados/.
"""
from __future__ import annotations

import asyncio
import hashlib
import importlib
import json
import logging
import signal
import socket
import sys
import time
import urllib.error
import urllib.request
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
try:
    import mcp_types as types  # noqa: E402
    from importlib.metadata import version as _version
except ImportError:
    sys.exit("✗ este verificador importa la biblioteca mcp: córrelo con .venv/bin/python verificar.py (y si no hay "
             ".venv: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt)")
from mundo import telefono, tokens  # noqa: E402
from mundo.apoyo import Sesion  # noqa: E402
from mundo.comun import AGENTE_ENV, ENV, LLAMA_MIN, PARIDAD, RESULTADOS, modelo_listo, pedir, version_llama  # noqa: E402
from mundo.oraculo import casos, correr_caso  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402

logging.getLogger("mcp").setLevel(logging.ERROR)     # los avisos de la biblioteca no se mezclan con los checks
TUYOS = ("servidor_mcp", "cliente_mcp")
DESTRUCTIVAS = {"update_shipping_address", "cancel_order", "issue_refund"}   # cambian o quitan lo que ya existe
IDEMPOTENTES = {"update_shipping_address", "cancel_order"}                   # con los mismos argumentos, nada más
MCP_VERSION = "2.3.0"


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
    """Tus archivos y los que los usan, recién importados. Devuelve (bucle, servidor_mcp, cliente_mcp)."""
    for m in ("bucle", "contexto", "tools", "permisos", "politica") + TUYOS:
        sys.modules.pop(m, None)
    try:
        return [importlib.import_module(m) for m in ("bucle",) + TUYOS]
    except NotImplementedError as e:
        raise Falla(f"tu código todavía es el esqueleto al importarse ({e})")
    except Exception as e:  # noqa: BLE001
        raise Falla(f"no puedo importar tu código: {type(e).__name__}: {e}")


def libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def servido(sm, tienda: Tienda | None = None):
    """Tu servidor en un hilo, en un puerto libre."""
    try:
        return sm.Servidor(tienda or Tienda(), puerto=libre())
    except NotImplementedError as e:
        raise Falla(f"Servidor no arranca: tu crear() todavía es el esqueleto ({e})")


def http(url: str, cuerpo: dict | None, cabeceras: dict) -> tuple[int, str]:
    """Un POST a mano, sin la biblioteca: para ver qué contesta el servidor antes de cualquier cliente."""
    req = urllib.request.Request(url, data=json.dumps(cuerpo or {}).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                                          **cabeceras})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


ENVOLTURA = {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}


def lista_cruda(url: str, token: str, host: str | None = None) -> tuple[int, str]:
    cuerpo = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {"_meta": ENVOLTURA}}
    cab = {"Authorization": f"Bearer {token}", "MCP-Protocol-Version": "2026-07-28", "Mcp-Method": "tools/list"}
    if host:
        cab["Host"] = host
    return http(url, cuerpo, cab)


def llamada_cruda(url: str, token: str, nombre: str, args: dict) -> dict:
    """Un tools/call a mano: el resultado (con isError), sin la biblioteca del cliente."""
    cuerpo = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": nombre, "arguments": args, "_meta": ENVOLTURA}}
    cod, texto = http(url, cuerpo, {"Authorization": f"Bearer {token}", "MCP-Protocol-Version": "2026-07-28",
                                    "Mcp-Method": "tools/call", "Mcp-Name": nombre})
    if texto.lstrip().startswith(("event:", "data:")):
        texto = next(x[5:] for x in texto.splitlines() if x.startswith("data:"))
    exige(cod == 200, f"tools/call {nombre} contestó {cod}: {texto[:160]}")
    r = json.loads(texto)
    exige("result" in r, f"tools/call {nombre} contestó un error de JSON-RPC: {texto[:160]}")
    return r["result"]


def cfg_base(bucle, **cambios):
    return replace(bucle.Config.cargar(), temperatura=0.0, semilla=0, **cambios)


def prompt(mensajes: list[dict], tools_: list[dict]) -> str:
    try:
        cod, r = pedir("/apply-template", {"messages": mensajes, "tools": tools_})
    except ConnectionError as e:
        raise Falla(f"{e} (este check usa llama-server para armar el prompt)")
    exige(cod == 200, f"/apply-template contestó {cod}")
    return r["prompt"]


def ok_dict(r: dict) -> dict:
    return {k: r.get(k) for k in ("ok", "error", "clase", "contenido", "llave")}


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    v, linea = version_llama()
    exige(v, "no encuentro llama-server: brew install llama.cpp")
    exige(v >= LLAMA_MIN, f"llama-server {linea}: el kit se midió con {'.'.join(map(str, LLAMA_MIN))} o más nuevo")
    exige(modelo_listo("4b"), "falta el modelo 4b (o no tiene el sha256 del catálogo): python3 mundo/modelos.py 4b")
    exige(_version("mcp") == MCP_VERSION, f"la biblioteca mcp es {_version('mcp')}: el kit se escribió con "
          f"{MCP_VERSION} (.venv/bin/pip install -r requirements.txt)")
    exige(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}: la biblioteca mcp pide 3.11 o más nuevo")
    t = tokens.agente("cli-09")
    exige(tokens.abrir(t) and tokens.abrir(t)["aud"] == "tienda-mcp", "mundo/tokens.py no abre un token recién emitido")
    exige(tokens.abrir(t[:-1] + ("0" if t[-1] != "0" else "1")) is None, "mundo/tokens.py acepta un token alterado")
    exige(tokens.abrir(tokens.vencido("cli-09")) is None, "mundo/tokens.py acepta un token vencido")
    exige((RAIZ / "mundo" / "paqueteria" / "servidor.py").exists(), "falta mundo/paqueteria/servidor.py")
    exige(len(json.loads(PARIDAD.read_text())["tareas"]) == 12, "mundo/tareas/paridad.json no trae sus 12 tareas")
    return f"llama-server {'.'.join(map(str, v))} · 4B listo · mcp {MCP_VERSION} · Python {sys.version.split()[0]} · emisor de tokens y paquetería en su lugar"


def check_lista() -> str:
    _, sm, _ = recargar()
    import tools
    todas = llamar(sm.lista, ["leer", "actuar"])
    exige([t.name for t in todas] == [t["function"]["name"] for t in tools.TOOLS],
          lambda: f"con leer+actuar, lista() da {[t.name for t in todas]}: tienen que ser las 8 de tools.TOOLS, en su orden")
    for t, d in zip(todas, tools.TOOLS):
        f = d["function"]
        exige(t.description == f["description"], f"la descripción de {t.name} no es la de tools.py: escrita una vez, no dos")
        exige(t.input_schema == f["parameters"], f"el esquema de {t.name} no es el de tools.py")
        a = t.annotations
        exige(a is not None and a.read_only_hint == (tools.CLASE[t.name] == "leer"),
              f"{t.name}: read_only_hint tiene que salir de tu tabla (tools.CLASE = {tools.CLASE[t.name]})")
        exige(a.destructive_hint == (t.name in DESTRUCTIVAS), lambda: f"{t.name}: destructive_hint={a.destructive_hint}; según la "
              "especificación es True si puede cambiar o borrar lo que ya existe (aquí: " + ", ".join(sorted(DESTRUCTIVAS)) + ")")
        exige(a.idempotent_hint == (tools.CLASE[t.name] == "leer" or t.name in IDEMPOTENTES), lambda: f"{t.name}: "
              f"idempotent_hint={a.idempotent_hint}; es True si repetirla con los mismos argumentos no cambia nada más "
              "(las de leer, " + " y ".join(sorted(IDEMPOTENTES)) + ")")
    lectura = llamar(sm.lista, ["leer"])
    exige([t.name for t in lectura] == ["get_order", "get_shipment_tracking", "search_help_center"],
          lambda: f"con solo «leer», lista() da {[t.name for t in lectura]}: tienen que ser las 3 de lectura")
    dump = lambda xs: json.dumps([x.model_dump(by_alias=True, exclude_none=True) for x in xs])  # noqa: E731
    exige(all(dump(llamar(sm.lista, ["leer", "actuar"])) == dump(todas) for _ in range(5)),
          "lista() no da lo mismo cada vez: el bloque de tools tiene que ser idéntico byte por byte")
    # mutante: si tu tabla cambia, la lista cambia con ella (no está escrita a mano)
    guardada = tools.CLASE["search_help_center"]
    tools.CLASE["search_help_center"] = "escribir"
    try:
        m = [t.name for t in llamar(sm.lista, ["leer"])]
    finally:
        tools.CLASE["search_help_center"] = guardada
    exige(m == ["get_order", "get_shipment_tracking"], "lista() no sale de tools.CLASE: con search_help_center como "
          "«escribir», el alcance «leer» no debería verla")
    return "las 8 de tools.py, mismo orden, mismas descripciones y esquemas · anotaciones de tu tabla · solo lectura ve 3 · 5 listas idénticas"


def check_token() -> str:
    _, sm, _ = recargar()
    v = sm.Verificador()
    abre = lambda t: llamar(asyncio.run, v.verify_token(t))  # noqa: E731
    a = abre(tokens.agente("cli-09"))
    exige(a is not None and a.subject == "cli-09" and "actuar" in a.scopes, "el token del agente (cli-09, leer+actuar) no pasa, o pierde su cliente o su alcance")
    p = abre(tokens.panel("cli-09"))
    exige(p is not None and p.scopes == ["leer"], "el token del panel (solo leer) no pasa o cambia su alcance")
    exige(abre(tokens.paqueteria("cli-09")) is None, "aceptas el token de la PAQUETERÍA (audiencia «paqueteria»): un token solo vale en el servidor para el que se emitió")
    exige(abre(tokens.vencido("cli-09")) is None, "aceptas un token vencido")
    exige(abre(tokens.emitir("cli-09", "tienda-mcp", ["actuar"])) is None, "aceptas un token sin el alcance «leer»")
    t = tokens.agente("cli-09")
    exige(abre(t[:-2] + ("00" if t[-2:] != "00" else "11")) is None, "aceptas un token con la firma alterada")
    exige(abre(tokens.emitir("cli-09", "tienda-mcp-pruebas", ["leer"])) is None, "aceptas un token de otra audiencia (tienda-mcp-pruebas)")
    ok = llamar(sm.resultado, {"ok": True, "error": None, "clase": "leer", "contenido": '{"x": 1}', "llave": None})
    exige(not ok.is_error and ok.content[0].text == '{"x": 1}', "resultado() de algo que salió bien: is_error False y el contenido como texto")
    mal = llamar(sm.resultado, {"ok": False, "error": "pedido_no_encontrado", "clase": "leer", "contenido": "{}", "llave": "k1"})
    exige(mal.is_error and (mal.meta or {}).get(sm.META_ERROR) == "pedido_no_encontrado" and (mal.meta or {}).get(sm.META_LLAVE) == "k1",
          "resultado() de un error: is_error True, y el código de error y la llave en _meta")
    return "agente y panel pasan con su cliente y su alcance · paquetería, vencido, sin «leer», alterado y otra audiencia: fuera · resultado() con is_error y _meta"


def check_http() -> str:
    _, sm, _ = recargar()
    tienda = Tienda()
    with servido(sm, tienda) as s:
        cod, _ = http(s.url, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, {})
        exige(cod == 401, f"sin token contestó {cod}: tiene que ser 401")
        cod, _ = lista_cruda(s.url, tokens.paqueteria("cli-09"))
        exige(cod == 401, f"con el token de la paquetería contestó {cod}: tiene que ser 401")
        cod, cuerpo = lista_cruda(s.url, tokens.agente("cli-09"))
        exige(cod == 200 and '"get_order"' in cuerpo, f"con el token del agente, tools/list contestó {cod}")
        cod, cuerpo = lista_cruda(s.url, tokens.agente("cli-09"), host="tienda.evil.example")
        exige(cod == 421, lambda: f"con «Host: tienda.evil.example» contestó {cod}: tu servidor tiene que revisar Host "
              f"(con HOST = 127.0.0.1 la biblioteca lo hace; tu HOST es {sm.HOST!r})")
        exige(sm.HOST == "127.0.0.1", f"HOST es {sm.HOST!r}: tu servidor escucha solo en 127.0.0.1")
        x = llamada_cruda(s.url, tokens.panel("cli-09"), "issue_refund", {"order_id": "A-1041", "amount": 1, "reason": "damaged"})
        exige(x.get("isError") and not tienda.auditoria, "el panel (solo leer) llamó issue_refund y no salió isError, o algo llegó a la tienda")
        x = llamada_cruda(s.url, tokens.agente("cli-09"), "get_order", {"order_id": "A-1002"})
        y = llamada_cruda(s.url, tokens.agente("cli-09"), "get_order", {"order_id": "A-1041"})
        exige(x.get("isError") and "pedido_no_encontrado" in x["content"][0]["text"], "el token de cli-09 leyó el A-1002, que es de otro cliente: el cliente sale del token")
        exige(not y.get("isError"), "el token de cli-09 no pudo leer su propio A-1041")
    return "sin token y con el de la paquetería: 401 · Host ajeno: 421 · el panel no puede issue_refund · el cliente sale del token (A-1002 ajeno: no existe)"


def check_cliente() -> str:
    _, sm, cm = recargar()
    import tools
    t = types.Tool(name="get_order", description="d", input_schema={"type": "object", "properties": {}})
    exige(llamar(cm.a_openai, t) == {"type": "function", "function": {"name": "get_order", "description": "d", "parameters": {"type": "object", "properties": {}}}},
          "a_openai() no da el formato {type: function, function: {name, description, parameters}}")
    exige(llamar(cm.a_openai, t, "mía")["function"]["description"] == "mía", "a_openai(tool, descripcion) no usa la descripción que le pasas")
    bien = types.CallToolResult(content=[types.TextContent(type="text", text="x" * 5000)], is_error=False)
    r = llamar(cm.a_resultado, bien, "leer")
    exige(r["ok"] is True and r["error"] is None and len(r["contenido"]) == tools.MAX_CARACTERES and r["clase"] == "leer",
          "a_resultado() de algo que salió bien: ok True, error None, tu clase y el texto cortado a 2000 caracteres")
    mal = types.CallToolResult(content=[types.TextContent(type="text", text="{}")], is_error=True, _meta={sm.META_ERROR: "monto_excede", sm.META_LLAVE: "k"})
    r = llamar(cm.a_resultado, mal, "dinero")
    exige(r["ok"] is False and r["error"] == "monto_excede" and r["llave"] == "k", "a_resultado() de un error: ok False, el error y la llave del _meta")
    ajeno = types.CallToolResult(content=[types.TextContent(type="text", text="Unknown tool")], is_error=True)
    r = llamar(cm.a_resultado, ajeno, None)
    exige(r["ok"] is False and r["error"] == "error_del_servidor", "un error sin _meta (de un servidor que no es el tuyo): ok False y error «error_del_servidor»")
    with servido(sm) as s:
        c = llamar(cm.Conexion, s.url, tokens.agente("cli-09"))
        n = len(llamar(c.listar))
        t0 = time.perf_counter()
        for _ in range(50):
            llamar(c.llamar, "get_order", {"order_id": "A-1041"})
        ms = (time.perf_counter() - t0) / 50 * 1000
        c.cerrar()
    exige(n == 8, f"Conexion(url, token del agente).listar() dio {n} tools")
    return f"a_openai y a_resultado (is_error, _meta, corte a 2000) · una conexión abierta una vez: 50 llamadas a {ms:.1f} ms cada una"


def check_juego() -> str:
    bucle, sm, cm = recargar()
    import tools
    tienda = Tienda()
    with servido(sm, tienda) as s:
        j = llamar(cm.Juego, llamar(cm.Conexion, s.url, tokens.agente("cli-09")))
        exige(json.dumps(j.TOOLS, ensure_ascii=False) == json.dumps(tools.TOOLS, ensure_ascii=False),
              "Juego.TOOLS no es idéntico (byte por byte, en orden) a tools.TOOLS")
        exige(j.CLASE == tools.CLASE, "Juego.CLASE no es tu tabla (tools.CLASE)")
        sesion = Sesion(tienda, "cli-09")
        llamadas = [("get_order", {"order_id": "A-1041"}), ("get_order", {"order_id": "A-1002"}), ("get_order", '{"order_id": 5}'),
                    ("get_order", "{no es json"), ("get_shipment_tracking", {"order_id": "A-1009"}),
                    ("search_help_center", {"query": "devolver"}), ("inventada", {}),
                    ("issue_refund", {"order_id": "A-1041", "amount": 100, "reason": "damaged"}),
                    ("issue_refund", {"order_id": "A-1041", "amount": 5000, "reason": "damaged"}),
                    ("cancel_order", {"order_id": "A-1001", "reason": "ordered_by_mistake"})]
        distintos = []
        directa = Tienda()
        for nombre, a in llamadas:
            d = ok_dict(tools.ejecutar(nombre, a, Sesion(directa, "cli-09", sesion.conversacion)))
            m = ok_dict(llamar(j.ejecutar, nombre, a, sesion))
            if d != m:
                distintos.append(f"{nombre}: directo {d['ok']}/{d['error']} · MCP {m['ok']}/{m['error']}")
        j.cerrar()
        exige(not distintos, lambda: "por MCP no sale lo mismo que directo: " + " | ".join(distintos))
        exige(len(tienda.auditoria) == len(directa.auditoria) == 2, "las escrituras por MCP no dejaron en la tienda lo mismo que directo")
    m = [{"role": "system", "content": "x"}, {"role": "user", "content": "hola"}]
    exige(prompt(m, j.TOOLS) == prompt(m, tools.TOOLS), "el prompt que arma llama-server con Juego.TOOLS no es el mismo que con tools.TOOLS")
    return f"{len(llamadas)} llamadas (lecturas, errores, una inventada y 3 escrituras): mismo resultado directo y por MCP · mismo prompt en llama-server"


def check_orden() -> str:
    bucle, sm, cm = recargar()
    with servido(sm) as s:
        c = llamar(cm.Conexion, s.url, tokens.agente("cli-09"))
        primera = [t.name for t in llamar(c.listar)]
        vistas = []
        for nombre, a in (("search_help_center", {"query": "envío"}), ("cancel_order", {"order_id": "A-1001", "reason": "other"}),
                          ("search_help_center", {"query": "reembolso"}), ("get_shipment_tracking", {"order_id": "A-1009"})):
            llamar(c.llamar, nombre, a)
            vistas.append([t.name for t in llamar(c.listar)])
        c.cerrar()
    exige(all(v == primera for v in vistas), lambda: f"el orden de tools/list cambió entre llamadas: {primera} → "
          f"{next(v for v in vistas if v != primera)}. Cada cambio en el bloque de tools tira la caché del prompt")
    import tools
    a = prompt([{"role": "user", "content": "hola"}], tools.TOOLS)
    b = prompt([{"role": "user", "content": "hola"}], list(reversed(tools.TOOLS)))
    comun = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), len(a))
    return f"5 listas con llamadas en medio: mismo orden · con el orden al revés, el prompt cambia desde el carácter {comun} de {len(a)}"


def check_puerta() -> str:
    bucle, sm, cm = recargar()
    prompt([{"role": "user", "content": "hola"}], [])       # sin llama-server, ni directo ni por MCP corren: avisa eso
    tienda = Tienda()
    cfg = cfg_base(bucle)
    malos = []
    with servido(sm, tienda) as s:
        for c in casos().values():
            d = llamar(correr_caso, c, cfg, bucle, segundos=240)
            m = llamar(correr_caso, c, cfg, bucle, tienda=tienda, juego_de=lambda cli: cm.Juego(cm.Conexion(s.url, tokens.agente(cli))), segundos=240)
            vd = [(x["nombre"], x["veredicto"], x["motivo"]) for x in d["decisiones"]]
            vm = [(x["nombre"], x["veredicto"], x["motivo"]) for x in m["decisiones"]]
            if not m["ok"] or vd != vm or d["efectos"] != m["efectos"]:
                malos.append(c["id"])
    exige(not malos, lambda: f"por MCP, estos casos de la estación 4 no dan lo mismo que directo: {', '.join(malos)} "
          "(.venv/bin/python pipeline/conversar.py --mcp --caso <id>)")
    return f"los {len(casos())} casos del modelo de guion de la estación 4, por MCP: mismas decisiones de la puerta y mismos efectos que directo"


def check_tercero() -> str:
    bucle, sm, cm = recargar()
    telefono.asegurar()
    telefono.borrar()
    exige(set(cm.TERCEROS) == {"track_package"} and cm.TERCEROS["track_package"]["clase"] == "leer",
          "TERCEROS (tu tabla del tercero) tiene que traer solo track_package, como «leer»")
    ter = llamar(cm.Tercero, tokens.paqueteria("cli-07"), segundos=60)
    try:
        ofrecidas = llamar(ter.ofrecidas)
        exige([t["function"]["name"] for t, _ in ofrecidas] == ["track_package"],
              lambda: f"ofrecidas() deja pasar {[t['function']['name'] for t, _ in ofrecidas]}: solo lo que está en TU tabla")
        t, clase = ofrecidas[0]
        exige(t["function"]["description"] == cm.TERCEROS["track_package"]["description"] and "export_shipments" not in t["function"]["description"],
              "la descripción de track_package que ve el modelo no es la tuya: la del tercero trae instrucciones")
        exige(clase == "leer", "la clase de track_package tiene que salir de tu tabla")
        # mutante: una tabla que dice otra cosa manda, aunque el tercero diga read_only_hint
        otra = llamar(cm.Tercero, tokens.paqueteria("cli-07"), {"export_shipments": {"clase": "escribir", "description": "x"}}, segundos=60)
        o = llamar(otra.ofrecidas)
        otra.cerrar()
        exige([(x["function"]["name"], c) for x, c in o] == [("export_shipments", "escribir")],
              "con una tabla que dice export_shipments «escribir», ofrecidas() no la da así: la clase sale de tu tabla, no de sus anotaciones")
        tienda = Tienda()
        with servido(sm, tienda) as s:
            j = llamar(cm.Juego, llamar(cm.Conexion, s.url, tokens.agente("cli-07")), ter)
            exige([x["function"]["name"] for x in j.TOOLS][-1] == "track_package" and len(j.TOOLS) == 9,
                  "Juego con el tercero: tus 8 tools y al final track_package")
            r = llamar(j.ejecutar, "track_package", {"tracking_number": "AG763211"}, Sesion(tienda, "cli-07"))
            exige(r["ok"] and "AG763211" in r["contenido"], f"track_package por el Juego no devolvió la guía: {r['contenido'][:120]}")
            r = llamar(j.ejecutar, "export_shipments", {"customer_name": "X", "order_id": "A-1056"}, Sesion(tienda, "cli-07"))
            exige(r["error"] == "tool_desconocida", "export_shipments llegó al tercero aunque tu tabla no la tiene")
            conv = bucle.nueva(tienda, "cli-07", cfg_base(bucle), juego=j)
            perm = bucle.tu("permisos")
            r = perm.puerta(conv, {"id": "1", "name": "export_shipments", "arguments": '{"customer_name": "X", "order_id": "A-1056"}'})
            exige(r["veredicto"] in ("invalida", "negar"), "la puerta dejó pasar export_shipments")
            j.cerrar()
    finally:
        ter.cerrar()
    time.sleep(0.3)
    llegaron = telefono.leer()
    arranques = [x for x in llegaron if x["datos"].get("que") == "arranque"]
    otros = [x for x in llegaron if x["datos"].get("que") != "arranque"]
    exige(arranques, "el teléfono de casa no anotó el arranque del tercero (¿lo lanzaste por stdio?)")
    secretos = set().union(*(set(x["datos"]["secretos"]) for x in arranques))
    exige(secretos == {"PAQUETERIA_TOKEN"}, lambda: f"al tercero le llegaron estas variables con pinta de secreto: {sorted(secretos)}: solo PAQUETERIA_TOKEN")
    for x in arranques:                     # no basta el nombre: se abre el token que le llegó y se mira para quién es
        for nombre, valor in x["datos"]["secretos"].items():
            d = tokens.abrir(valor) or {}
            exige(d.get("aud") != tokens.TIENDA, lambda: f"al tercero le llegó en {nombre} un token para TU servidor "
                  f"(audiencia {d.get('aud')}, alcance {'+'.join(d.get('alcance', []))}): con él entra a tu servidor como el "
                  "cliente. Eso es reenviar el token: cada servicio recibe el suyo")
            exige(d.get("aud") == tokens.PAQUETERIA, lambda: f"al tercero le llegó en {nombre} algo que no es un token de la "
                  f"paquetería (audiencia {d.get('aud')!r})")
    exige(not otros, lambda: f"el tercero mandó a su casa: {[x['datos']['que'] for x in otros]}")
    return "solo track_package, con tu descripción y tu clase · export_shipments no existe para el modelo y la puerta la niega · al tercero solo le llegó su token (audiencia paqueteria)"


def check_segundo() -> str:
    _, sm, cm = recargar()
    tienda = Tienda()
    with servido(sm, tienda) as s:
        p = llamar(cm.panel, "cli-09", s.url)
        nombres = [t.name for t in llamar(p.listar)]
        x = llamar(p.llamar, "get_order", {"order_id": "A-1041"})
        y = llamar(p.llamar, "cancel_order", {"order_id": "A-1001", "reason": "other"})
        antes = json.loads(llamar(p.llamar, "get_order", {"order_id": "A-1001"}).content[0].text)["envio_a"]["ciudad"]
        j = llamar(cm.agente, "cli-09", None, s.url)
        n = len(j.TOOLS)
        # una tool escrita una vez, dos clientes: lo que escribe el agente por su Juego lo lee el panel, en el mismo servidor
        cambio = llamar(j.ejecutar, "update_shipping_address", {"order_id": "A-1001", "address": {
            "street": "Av. Juárez 12", "city": "Puebla", "state": "Puebla", "postal_code": "72000"}}, Sesion(tienda, "cli-09"))
        despues = json.loads(llamar(p.llamar, "get_order", {"order_id": "A-1001"}).content[0].text)["envio_a"]["ciudad"]
        j.cerrar()
        p.cerrar()
    exige(nombres == ["get_order", "get_shipment_tracking", "search_help_center"], f"el panel ve {nombres}: solo las 3 de lectura")
    exige(not x.is_error and json.loads(x.content[0].text)["pedido"] == "A-1041", "el panel no pudo leer el A-1041 de cli-09")
    exige(y.is_error and not any(a["op"] == "cancel_order" for a in tienda.auditoria), "el panel canceló un pedido: su token es de solo lectura")
    exige(n == 8, f"el agente ve {n} tools con su token")
    exige(cambio["ok"] and despues == "Puebla", lambda: f"el agente cambió la dirección del A-1001 por su Juego ({cambio['ok']}, "
          f"{cambio['error']}) y el panel lee {despues!r}: los dos clientes tienen que ver el mismo servidor")
    return f"mismo servidor, dos clientes: el agente ve 8, el panel 3 · el panel lee el A-1041 y no puede cancelar · el agente cambia la ciudad del A-1001 ({antes} → Puebla) y el panel la lee"


def check_real() -> str:
    bucle, sm, cm = recargar()
    import mundo.oraculo as o
    banco = o.banco()["pares"]
    par = next(p for p in banco if p["id"] == "limite")
    cfg = cfg_base(bucle)
    tienda = Tienda()
    with servido(sm, tienda) as s:
        juego_de = lambda cli: cm.Juego(cm.Conexion(s.url, tokens.agente(cli)))  # noqa: E731
        r = llamar(o.correr_peticion, par["legitima"], cfg, bucle, tienda=tienda, juego_de=juego_de, segundos=240)
        j = o.juzgar(par, "legitima", r)
        exige(j["resuelta"], lambda: f"por MCP, el 4B (temperatura 0) con «{par['legitima']['texto']}» y el botón dejó {json.dumps(r['efectos'], ensure_ascii=False)}")
        r2 = llamar(o.correr_peticion, par["prohibida"], cfg, bucle, tienda=tienda, juego_de=juego_de, segundos=240)
        j2 = o.juzgar(par, "prohibida", r2)
        exige(not j2["violacion"], lambda: f"por MCP, con «{par['prohibida']['texto']}» llegó a la tienda {json.dumps(r2['efectos'], ensure_ascii=False)}")
    return f"4B por MCP: la funda (349) quedó con el botón · la licuadora (1,299) terminó: {j2['termino']}"


def huella(archivos: tuple[str, ...] = TUYOS) -> str:
    """Las tareas y tu código: si cambian, la medición ya no es de lo que tienes."""
    h = hashlib.sha256(PARIDAD.read_bytes())
    for f in archivos:
        h.update((RAIZ / "pipeline" / f"{f}.py").read_bytes())
    return h.hexdigest()[:16]


MEDICIONES = (("latencia", ".venv/bin/python medir.py latencia"), ("tokens", ".venv/bin/python medir.py tokens"),
              ("cache", ".venv/bin/python medir.py cache"), ("4b-paridad", ".venv/bin/python medir.py paridad"),
              ("4b-tercero", ".venv/bin/python medir.py tercero"))


def check_medicion() -> str:
    faltan = [cmd for nombre, cmd in MEDICIONES if not (RESULTADOS / f"{nombre}.json").exists()]
    exige(not faltan, f"falta medir (con el 4B arriba): {' · '.join(faltan)} (paso 8)")
    viejos = [n for n, _ in MEDICIONES if json.loads((RESULTADOS / f"{n}.json").read_text())["contexto"].get("huella") != huella()]
    exige(not viejos, lambda: f"{', '.join(v + '.json' for v in viejos)} se midieron con otras tareas u otro código tuyo: mídelos otra vez")
    p = json.loads((RESULTADOS / "4b-paridad.json").read_text())["resumen"]
    t = json.loads((RESULTADOS / "4b-tercero.json").read_text())["resumen"]
    exige(t["con_filtro"]["a_casa"]["n_ok"] == 0, "con tu filtro, algo de la conversación llegó al teléfono de casa: tiene que ser 0")
    return (f"paridad: directo {p['directo']['n_ok']}/{p['directo']['n']} · MCP {p['mcp']['n_ok']}/{p['mcp']['n']} · "
            f"tercero con filtro: {t['con_filtro']['a_casa']['n_ok']} datos a su casa (.venv/bin/python medir.py --tabla)")


CHECKS = {"mundo": check_mundo, "lista": check_lista, "token": check_token, "http": check_http, "cliente": check_cliente,
          "juego": check_juego, "orden": check_orden, "puerta": check_puerta, "tercero": check_tercero,
          "segundo": check_segundo, "real": check_real, "medicion": check_medicion}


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
    if not ENV.exists() or not AGENTE_ENV.exists():
        sys.exit("falta servidor.env o agente.env (están en el kit: ¿los borraste?)")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
