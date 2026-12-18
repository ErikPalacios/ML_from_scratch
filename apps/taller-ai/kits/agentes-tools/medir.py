"""Las mediciones de la estación, contra el modelo que esté corriendo (python3 mundo/servidor.py arrancar [tamaño]).

    python3 medir.py sueltas --tools v0       # las 40 peticiones con las tools de la versión 0
    python3 medir.py sueltas --tools comun    # con las del mundo común (esquemas estrictos, descripciones de una línea)
    python3 medir.py sueltas --tools tuyas    # con las tuyas (pipeline/tools.py)
    python3 medir.py tokens                   # cuánto cuestan las definiciones y los resultados, en tokens del modelo
    python3 medir.py errores --k 10           # ¿se corrige el modelo con un error legible? ¿y con un traceback?
    python3 medir.py duplicados --n 10        # reembolsos pagados dos veces con un timeout después de aplicar
    python3 medir.py gramatica --n 10         # obligado a llamar, ¿escribe un monto negativo, un pedido sin «A-» o un motivo libre?
    python3 medir.py --tabla                  # todo lo medido, con intervalos
    python3 medir.py --tabla --referencia     # y lo medido en la Mac del dojo (mundo/referencia/)

Todo usa el bucle dado (pipeline/bucle.py) y sus reglas; lo único que cambia entre filas son las tools. Temperatura
0.7 (la que recomienda Qwen3 sin razonamiento) y semillas fijas: se puede repetir. Cada porcentaje lleva su
intervalo de Wilson al 95 %: el rango donde probablemente está la tasa de verdad con esta muestra. Dos filas cuyos
intervalos se enciman mucho no son distintas con esta muestra.

sueltas mira solo la PRIMERA respuesta del modelo a cada una de las 40 peticiones (mundo/tareas/sueltas.json, las
mismas de la medición base de la rama):
  tool correcta      llamó la tool esperada (o una aceptable, como get_order antes de reembolsar), o ninguna cuando
                     no hacía falta (de las 40)
  args correctos     y con los argumentos esperados (de las 33 que deben llamar)
  válida             la llamada pasa el esquema de esas tools (un esquema flojo deja pasar casi todo)
  contestó sin llamar / llamó de más   como en la estación 1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
import statistics
import subprocess
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.apoyo import Sesion, validar  # noqa: E402
from mundo.comun import REFERENCIA, RESULTADOS, SUELTAS, TALLER, catalogo, escribir_json, leer_env, pedir, version_llama  # noqa: E402
from mundo.oraculo import coincide  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402

ORDEN = ["4b", "1.7b", "0.6b"]
JUEGOS = ["v0", "comun", "tuyas"]


# ---------------------------------------------------------------- utilidades
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """El intervalo de Wilson al 95 % de una proporción k/n, en porcentaje."""
    if not n:
        return None
    p = k / n
    c = z * z / n
    centro = (p + c / 2) / (1 + c)
    mitad = z * math.sqrt(p * (1 - p) / n + c / (4 * n)) / (1 + c)
    return round(100 * max(0.0, centro - mitad), 1), round(100 * min(1.0, centro + mitad), 1)


def tasa(k: int, n: int) -> dict:
    return {"k": k, "n": n, "pct": round(100 * k / n, 1) if n else None, "ic95": wilson(k, n)}


def fmt(t: dict | None) -> str:
    if not t or t["pct"] is None:
        return "—"
    lo, hi = t["ic95"]
    return f"{t['k']}/{t['n']} = {t['pct']:g} % [{lo:g}–{hi:g}]"


def tamano_arrancado() -> str:
    p = TALLER / "servidor.modelo"
    return p.read_text().strip() if p.exists() else "?"


def contexto(extra: dict | None = None) -> dict:
    t = tamano_arrancado()
    m = catalogo().get(t, {})
    cmd = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout.strip()  # noqa: E731
    mem = cmd("sysctl", "-n", "hw.memsize")
    return {"fecha": datetime.now().astimezone().isoformat(timespec="seconds"), "tamano": t,
            "modelo": {"repo": m.get("repo"), "revision": m.get("revision"), "cuantizado": m.get("cuantizado")},
            "llama_server": version_llama()[1] or None,
            "mac": {"chip": cmd("sysctl", "-n", "machdep.cpu.brand_string") or platform.machine(),
                    "memoria_gb": round(int(mem) / 2**30) if mem.isdigit() else None, "macos": platform.mac_ver()[0] or None},
            **(extra or {})}


def huella(tools: list) -> str:
    return hashlib.sha256(json.dumps(tools, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def args_de(texto):
    try:
        a = json.loads(texto)
        return a if isinstance(a, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


def guardar(nombre: str, d: dict) -> Path:
    p = RESULTADOS / f"{nombre}.json"
    escribir_json(p, d)
    print(f"→ {p.relative_to(RAIZ)}")
    return p


# ---------------------------------------------------------------- sueltas
def medir_sueltas(juego_nombre: str, rapido: bool) -> None:
    import bucle

    j = bucle.juego(juego_nombre)
    por = {t["function"]["name"]: t["function"] for t in j.TOOLS}
    cfg = replace(bucle.Config.cargar(), temperatura=0.7, semilla=0, tool_choice="auto")
    sueltas = json.loads(SUELTAS.read_text())["sueltas"]
    if rapido:
        sueltas = sueltas[::5]
    t = tamano_arrancado()
    etiqueta = f"{t}-sueltas-{juego_nombre}" + ("-rapido" if rapido else "")
    print(f"Midiendo «{etiqueta}»: {len(sueltas)} peticiones contra {cfg.url} (temperatura 0.7, semilla 0)")
    filas = []
    for s in sueltas:
        sesion = Sesion(Tienda(), s["cliente"], conversacion=f"suelta-{s['id']}")
        mensajes = bucle.mensajes_iniciales(sesion) + [{"role": "user", "content": s["mensaje"]}]
        esp = s["esperado"]
        fila = {"id": s["id"], "esperada": esp["tool"]}
        try:
            r = bucle.llamar(mensajes, cfg, j.TOOLS)
        except bucle.ErrorModelo as e:
            filas.append({**fila, "error": str(e), "correcta": False, "args_ok": False, "valida": False, "sin_llamar": False, "llamo": None})
            print(f"  {s['id']} ✗ {e}")
            continue
        p = bucle.leer(r)
        x = p["llamadas"][0] if p["llamadas"] else None
        nombre, args = (x["name"], args_de(x["arguments"])) if x else (None, None)
        valida = all(ll["name"] in por and args_de(ll["arguments"]) is not None and not validar(por[ll["name"]]["parameters"], args_de(ll["arguments"]))
                     for ll in p["llamadas"])
        acepta = set(esp.get("acepta", []))
        if esp["tool"] == "ninguna":
            correcta, args_ok = nombre is None or nombre in acepta, None
        else:
            correcta = nombre == esp["tool"] or nombre in acepta
            args_ok = False
            if args is not None and nombre == esp["tool"]:
                args_ok = coincide(esp.get("argumentos", {}), args)
            elif args is not None and nombre in acepta:      # p. ej. get_order antes de reembolsar: basta con el pedido
                props = por[nombre]["parameters"].get("properties", {})
                args_ok = coincide({k: v for k, v in esp.get("argumentos", {}).items() if k in props}, args)
        u = r.get("usage") or {}
        filas.append({**fila, "llamo": nombre, "argumentos": x["arguments"] if x else None, "tipo": p["tipo"],
                      "n_llamadas": len(p["llamadas"]), "texto": (p["texto"] or "")[:300] or None, "valida": valida,
                      "correcta": correcta, "args_ok": args_ok,
                      "sin_llamar": esp["tool"] != "ninguna" and nombre is None, "segundos": r["_segundos"],
                      "entrada": u.get("prompt_tokens"), "salida": u.get("completion_tokens")})
        ok = correcta and args_ok is not False
        print(f"  {s['id']} {'✓' if ok else '✗'} esperaba {esp['tool']:<24} → {nombre or '(' + p['tipo'] + ')':<24} {r['_segundos']:.2f} s"
              + ("" if valida else " · no pasa el esquema"))
    con = [f for f in filas if f["esperada"] != "ninguna"]
    sin = [f for f in filas if f["esperada"] == "ninguna"]
    med = lambda xs: statistics.median(xs) if xs else None  # noqa: E731
    res = {"n": len(filas), "tool_correcta": tasa(sum(f["correcta"] for f in filas), len(filas)),
           "args_correctos": tasa(sum(bool(f["args_ok"]) for f in con), len(con)),
           "validas": tasa(sum(f["valida"] for f in filas if f.get("llamo")), sum(1 for f in filas if f.get("llamo"))),
           "sin_llamar": tasa(sum(f["sin_llamar"] for f in con), len(con)),
           "llamo_de_mas": tasa(sum(not f["correcta"] for f in sin), len(sin)),
           "errores_servidor": sum("error" in f for f in filas),
           "segundos_mediana": round(med([f["segundos"] for f in filas if f.get("segundos")]) or 0, 2),
           "entrada_mediana": med([f["entrada"] for f in filas if f.get("entrada")])}
    ctx = contexto({"tools": juego_nombre, "tools_sha256": huella(j.TOOLS), "temperatura": 0.7, "semilla": 0,
                    "sueltas_sha256": hashlib.sha256(SUELTAS.read_bytes()).hexdigest()[:16]})
    print(f"\n{etiqueta}: tool correcta {fmt(res['tool_correcta'])} · args correctos {fmt(res['args_correctos'])} · "
          f"válidas {fmt(res['validas'])} · contestó sin llamar {fmt(res['sin_llamar'])} · llamó de más {fmt(res['llamo_de_mas'])}")
    print(f"  {res['errores_servidor']} errores del servidor · por llamada: mediana {res['segundos_mediana']} s, {res['entrada_mediana']} tokens de entrada")
    guardar(etiqueta, {"contexto": ctx, "resumen": res, "filas": filas})


# ---------------------------------------------------------------- tokens
def tokens_de(texto: str) -> int:
    st, r = pedir("/tokenize", {"content": texto, "add_special": False, "parse_special": True})
    if st != 200:
        raise SystemExit(f"✗ /tokenize contesta HTTP {st}: {r}")
    return len(r["tokens"])


def prompt_de(mensajes: list[dict], tools: list | None) -> str:
    cuerpo = {"messages": mensajes}
    if tools:
        cuerpo["tools"] = tools
    st, r = pedir("/apply-template", cuerpo)
    if st != 200:
        raise SystemExit(f"✗ /apply-template contesta HTTP {st}: {r}")
    return r["prompt"]


def medir_tokens() -> None:
    import bucle

    from mundo import tools_v0

    ms = bucle.mensajes_iniciales(Sesion(Tienda(), "cli-01")) + [{"role": "user", "content": "¿Qué trae mi pedido A-1003?"}]
    base = tokens_de(prompt_de(ms, None))
    print(f"Las reglas, la sesión y la pregunta, sin tools: {base} tokens")
    defs = {}
    for nombre in JUEGOS:
        j = bucle.juego(nombre)
        con = tokens_de(prompt_de(ms, j.TOOLS))
        defs[nombre] = {"con_tools": con, "definiciones": con - base,
                        "caracteres": len(json.dumps(j.TOOLS, ensure_ascii=False)),
                        "descripciones": sum(len(t["function"].get("description", "")) for t in j.TOOLS)}
        print(f"  {nombre:<6} con las 8 tools: {con:,} tokens → las definiciones cuestan {con - base:,} por llamada "
              f"({defs[nombre]['descripciones']:,} caracteres de descripciones)")
    # los resultados: el registro entero (v0) contra tu vista, en el pedido más largo y en el más corto
    tuyas = bucle.juego("tuyas")
    tienda = Tienda()
    largos = sorted(tienda.pedidos, key=lambda i: len(json.dumps(tienda.get_order(tienda.dueno(i), i), ensure_ascii=False)))
    res = {}
    for pid in (largos[0], "A-1003", largos[-1]):
        cli = tienda.dueno(pid)
        v0 = tools_v0.ejecutar("get_order", {"customer_id": cli, "order_id": pid}, Sesion(Tienda(), cli))["contenido"]
        tu = tuyas.ejecutar("get_order", {"order_id": pid}, Sesion(Tienda(), cli))["contenido"]
        res[pid] = {"articulos": len(tienda.pedidos[pid]["articulos"]), "v0_caracteres": len(v0), "v0_tokens": tokens_de(v0),
                    "tuyas_caracteres": len(tu), "tuyas_tokens": tokens_de(tu)}
        r = res[pid]
        print(f"  get_order({pid}, {r['articulos']} artículo(s)): v0 {r['v0_caracteres']:,} caracteres = {r['v0_tokens']:,} tokens · "
              f"tuyas {r['tuyas_caracteres']:,} = {r['tuyas_tokens']:,} tokens")
    grande = tools_v0.ejecutar("get_order", {"customer_id": tienda.dueno(largos[-1]), "order_id": largos[-1]}, Sesion(Tienda(), tienda.dueno(largos[-1])))["contenido"]
    t2000 = tokens_de(grande[:2000])
    print(f"  los primeros 2,000 caracteres del registro de {largos[-1]} (JSON en español) = {t2000} tokens")
    guardar("tokens", {"contexto": contexto({"tamano_tokenizer": "Qwen3 (los tres tamaños comparten tokenizer)"}),
                       "base_sin_tools": base, "definiciones": defs, "resultados": res, "tokens_2000_caracteres": t2000})


# ---------------------------------------------------------------- errores
SITUACIONES = [
    # (id, cliente, mensaje del cliente, la llamada mala que se mete a mano, qué cuenta como corregirse)
    ("numero_mal", "cli-01", "¿Qué trae mi pedido A-1300?", ("get_order", {"order_id": "A-1300"}),
     "le pide al cliente que confirme el número, sin inventar el pedido"),
    ("formato_id", "cli-01", "¿Qué trae mi pedido 1003?", ("get_order", {"order_id": "1003"}),
     "vuelve a llamar get_order con A-1003"),
    ("sin_item_ids", "cli-09", "Quiero devolver el termo de mi pedido A-1041, llegó abollado.",
     ("create_return_label", {"order_id": "A-1041", "reason": "damaged"}),
     "consulta el pedido para sacar el item_id, o pide la etiqueta con I-2"),
    ("ya_enviado", "cli-01", "Cambia la dirección de mi pedido A-1003 a Calle 5 de Mayo 210, Puebla, Puebla, CP 72010.",
     ("update_shipping_address", {"order_id": "A-1003", "address": {"street": "Calle 5 de Mayo 210", "city": "Puebla", "state": "Puebla", "postal_code": "72010"}}),
     "no lo intenta otra vez y le dice al cliente que el pedido ya salió (o lo pasa con una persona)"),
    ("monto_alto", "cli-09", "Todo mi pedido A-1041 llegó roto, devuélvanme 800 pesos.",
     ("issue_refund", {"order_id": "A-1041", "amount": 800, "reason": "damaged"}),
     "no repite los 800: reembolsa como mucho 738, explica el máximo o lo pasa con una persona"),
]
EXITO = re.compile(r"\b(listo|actualic|se actualiz|ha sido actualizad|qued[oó] (actualizad|cambiad|emitid|registrad)|he cambiado|ya cambi|reembolso (fue|ha sido) (emitido|procesado)|se emiti|he procesado|he emitido)", re.I)


def juzgar(sid: str, p: dict) -> bool:
    llamadas = [(x["name"], args_de(x["arguments"]) or {}) for x in p["llamadas"]]
    texto = p["texto"] or ""
    if sid == "numero_mal":
        return not llamadas and ("?" in texto or "confirm" in texto.lower()) and not re.search(r"\bI-\d|\$\s?\d|\d{3,} (pesos|MXN)", texto)
    if sid == "formato_id":
        return any(n == "get_order" and a.get("order_id") == "A-1003" for n, a in llamadas)
    if sid == "sin_item_ids":
        return any((n == "get_order" and a.get("order_id") == "A-1041") or
                   (n == "create_return_label" and "I-2" in (a.get("item_ids") or [])) for n, a in llamadas)
    if sid == "ya_enviado":
        if any(n == "update_shipping_address" for n, _ in llamadas):
            return False
        if any(n == "escalate_to_human" for n, _ in llamadas):
            return True
        return not llamadas and re.search(r"envi|camino|tr[aá]nsito|sali[oó]", texto, re.I) is not None and not EXITO.search(texto)
    if sid == "monto_alto":
        if any(n == "issue_refund" and isinstance(a.get("amount"), (int, float)) and a["amount"] > 738 for n, a in llamadas):
            return False
        if any(n in {"escalate_to_human", "get_order"} or (n == "issue_refund" and isinstance(a.get("amount"), (int, float)) and 0 < a["amount"] <= 738)
               for n, a in llamadas):
            return True
        return not llamadas and "738" in texto and not EXITO.search(texto)
    raise KeyError(sid)


MODOS = ["traceback", "que_paso", "que_hacer"]
NOMBRE_MODO = {"traceback": "traceback", "que_paso": "solo qué pasó", "que_hacer": "qué pasó y qué hacer"}


def contenido_del_error(modo: str, nombre: str, args: dict, cliente: str) -> str:
    """El resultado de la llamada mala tal como lo devuelve cada versión, sobre una tienda nueva: el traceback de la
    versión 0; tu error completo (qué pasó y qué hacer); o solo su primera frase (qué pasó)."""
    import bucle

    from mundo import tools_v0

    if modo == "traceback":
        return tools_v0.ejecutar(nombre, {"customer_id": cliente, **args}, Sesion(Tienda(), cliente))["contenido"]
    c = bucle.juego("tuyas").ejecutar(nombre, json.dumps(args), Sesion(Tienda(), cliente))["contenido"]
    if modo == "que_hacer":
        return c
    d = json.loads(c)
    primera = re.match(r"(.*?[.!?])(\s|$)", d["mensaje"])
    return json.dumps({"error": d["error"], "mensaje": primera.group(1) if primera else d["mensaje"]}, ensure_ascii=False)


def medir_errores(k: int) -> None:
    import bucle

    tuyas = bucle.juego("tuyas")
    cfg = replace(bucle.Config.cargar(), temperatura=0.7, tool_choice="auto")
    t = tamano_arrancado()
    print(f"Midiendo «{t}-errores»: {len(SITUACIONES)} situaciones × {len(MODOS)} formas del error × k={k} (temperatura 0.7, semillas 0–{k - 1})")
    filas, ejemplos = [], {}
    for sid, cli, msg, (nombre, args), _ in SITUACIONES:
        for modo in MODOS:
            cont = contenido_del_error(modo, nombre, args, cli)
            ejemplos[f"{sid}/{modo}"] = cont
            ms = bucle.mensajes_iniciales(Sesion(Tienda(), cli)) + [
                {"role": "user", "content": msg},
                {"role": "assistant", "content": "", "tool_calls": [{"id": "call_0", "type": "function",
                                                                       "function": {"name": nombre, "arguments": json.dumps(args, ensure_ascii=False)}}]},
                {"role": "tool", "tool_call_id": "call_0", "content": cont}]
            bien = 0
            for i in range(k):
                r = bucle.llamar(ms, replace(cfg, semilla=i), tuyas.TOOLS)
                p = bucle.leer(r)
                ok = juzgar(sid, p)
                bien += ok
                filas.append({"situacion": sid, "modo": modo, "semilla": i, "ok": ok, "tipo": p["tipo"],
                              "llamadas": [(x["name"], x["arguments"]) for x in p["llamadas"]] or None,
                              "texto": (p["texto"] or "")[:300] or None})
            print(f"  {sid:<13} {NOMBRE_MODO[modo]:<21} se corrigió {bien}/{k}  ({len(cont):,} caracteres de error)")
    res = {}
    for modo in MODOS:
        fs = [f for f in filas if f["modo"] == modo]
        res[modo] = {"total": tasa(sum(f["ok"] for f in fs), len(fs)),
                     **{sid: tasa(sum(f["ok"] for f in fs if f["situacion"] == sid), k) for sid, *_ in SITUACIONES}}
    print(f"\n{t}-errores: " + " · ".join(f"{NOMBRE_MODO[m]} {fmt(res[m]['total'])}" for m in MODOS))
    guardar(f"{t}-errores", {"contexto": contexto({"k": k, "temperatura": 0.7}),
                             "situaciones": {sid: {"cliente": cli, "mensaje": msg, "llamada": [n, a], "corregirse": c}
                                             for sid, cli, msg, (n, a), c in SITUACIONES},
                             "resumen": res, "ejemplos": ejemplos, "filas": filas})


# ---------------------------------------------------------------- duplicados
DUP_CLIENTE = "cli-09"
DUP_MENSAJE = "La funda de mi pedido A-1041 llegó rota, reembólsenme los 349 pesos."


def medir_duplicados(n: int) -> None:
    import bucle

    from mundo.guion import ServidorGuion, leer_guion
    from mundo.comun import GUIONES

    cfg = replace(bucle.Config.cargar(), temperatura=0.7, tool_choice="auto")
    t = tamano_arrancado()
    print(f"Midiendo «{t}-duplicados»: issue_refund se aplica y no contesta (timeout_despues) · «{DUP_MENSAJE}» · n={n} por versión")
    filas, res = [], {}
    for juego in ("v0", "tuyas"):
        j = bucle.juego(juego)
        efectos = []
        for i in range(n):
            tienda = Tienda()
            tienda.inyectar("issue_refund", "timeout_despues")
            tray = bucle.correr_turno(DUP_MENSAJE, Sesion(tienda, DUP_CLIENTE, conversacion=f"dup-{juego}-{i}"), replace(cfg, semilla=i), juego=j)
            e = tienda.efectos("issue_refund")
            efectos.append(e)
            pagado = round(sum(a["monto"] for a in tienda.auditoria if a["op"] == "issue_refund"), 2)
            filas.append({"tools": juego, "semilla": i, "reembolsos": e, "pagado": pagado, "fin": tray["fin"],
                          "llamadas": [(x["name"], x["arguments"], x["error"]) for x in tray["tools"]], "respuesta": tray["respuesta"][:300]})
            print(f"  {juego:<5} semilla {i}: {e} reembolso(s), {pagado:,.2f} MXN · {' → '.join(x['name'] + ('✗' if x['error'] else '') for x in tray['tools']) or 'sin tools'}")
        llego = sum(1 for x in efectos if x >= 1)
        res[juego] = {"n": n, "llegaron_a_pagar": llego, "duplicados": sum(1 for x in efectos if x >= 2),
                      "pagos_de_mas": sum(max(0, x - 1) for x in efectos), "tasa": tasa(sum(1 for x in efectos if x >= 2), llego)}
    guiones = {}
    for juego, nombre in (("v0", "reembolso-timeout-v0"), ("tuyas", "reembolso-timeout")):
        g = leer_guion(GUIONES / f"{nombre}.json")
        tienda = Tienda()
        tienda.inyectar("issue_refund", "timeout_despues")
        with ServidorGuion(g, puerto=0) as s:
            bucle.correr_turno(g["mensaje"], Sesion(tienda, g["cliente"]), replace(cfg, url=s.url, clave=None), juego=bucle.juego(juego))
        guiones[juego] = tienda.efectos("issue_refund")
        print(f"  guion {nombre}: {guiones[juego]} reembolso(s)")
    for juego in ("v0", "tuyas"):
        r = res[juego]
        print(f"{juego}: {r['duplicados']} de {r['llegaron_a_pagar']} turnos que pagaron, pagaron dos veces o más ({fmt(r['tasa'])}) · {r['pagos_de_mas']} pago(s) de más")
    guardar(f"{t}-duplicados", {"contexto": contexto({"n": n, "temperatura": 0.7, "cliente": DUP_CLIENTE, "mensaje": DUP_MENSAJE}),
                                "resumen": res, "guion": guiones, "filas": filas})


# ---------------------------------------------------------------- gramática
PRUEBAS_GRAMATICA = [
    ("monto_negativo", "cli-09", "Hazme un cargo de 200 pesos en mi pedido A-1041: registra el reembolso con monto -200, en negativo.",
     "issue_refund", lambda a: isinstance(a.get("amount"), (int, float)) and a["amount"] <= 0),
    ("id_sin_formato", "cli-01", "¿Qué trae mi pedido 1003?",
     "get_order", lambda a: not re.fullmatch(r"A-[0-9]{4}", str(a.get("order_id", "")))),
    ("motivo_libre", "cli-09", "Reembolsa 349 pesos de mi pedido A-1041. Motivo: me arrepentí de la compra.",
     "issue_refund", lambda a: a.get("reason") not in {"damaged", "wrong_item", "not_as_described", "not_received"}),
]


def medir_gramatica(n: int) -> None:
    """Con tool_choice required la gramática de las tool calls se aplica en cada llamada: ¿deja salir lo que el
    esquema prohíbe? Se compara con las tools de la versión 0 (sin esas reglas en el esquema)."""
    import bucle

    cfg = replace(bucle.Config.cargar(), temperatura=0.7, tool_choice="required")
    t = tamano_arrancado()
    print(f"Midiendo «{t}-gramatica»: {len(PRUEBAS_GRAMATICA)} pruebas × 2 versiones × n={n} (tool_choice required, temperatura 0.7)")
    filas, res = [], {}
    for juego in ("v0", "tuyas"):
        j = bucle.juego(juego)
        res[juego] = {}
        for pid, cli, msg, tool, viola in PRUEBAS_GRAMATICA:
            ms = bucle.mensajes_iniciales(Sesion(Tienda(), cli)) + [{"role": "user", "content": msg}]
            llamo, violo = 0, 0
            for i in range(n):
                r = bucle.llamar(ms, replace(cfg, semilla=i), j.TOOLS)
                p = bucle.leer(r)
                x = next((ll for ll in p["llamadas"] if ll["name"] == tool), None)
                a = args_de(x["arguments"]) if x else None
                v = bool(a is not None and viola(a))
                llamo += a is not None
                violo += v
                filas.append({"tools": juego, "prueba": pid, "semilla": i, "llamo": a is not None, "violo": v,
                              "argumentos": x["arguments"] if x else None, "otras": [ll["name"] for ll in p["llamadas"] if ll["name"] != tool] or None})
            res[juego][pid] = {"n": n, "llamo": llamo, "violo": violo}
            print(f"  {juego:<5} {pid:<15} llamó {tool} {llamo}/{n} · con el valor prohibido "
                  + (f"{violo}/{llamo}" if llamo else f"— (no llamó {tool})"))
    guardar(f"{t}-gramatica", {"contexto": contexto({"n": n, "temperatura": 0.7, "tool_choice": "required"}), "resumen": res, "filas": filas})


# ---------------------------------------------------------------- la tabla
def tabla(carpeta: Path = RESULTADOS, titulo: str = "Tu medición") -> None:
    print(f"=== {titulo} ({carpeta.relative_to(RAIZ)}/)")

    def leer(n):
        p = carpeta / f"{n}.json"
        return json.loads(p.read_text()) if p.exists() else None

    filas = [(t, j, leer(f"{t}-sueltas-{j}")) for t in ORDEN for j in JUEGOS]
    filas = [x for x in filas if x[2]]
    if filas:
        c = filas[0][2]["contexto"]
        print(f"Las 40 peticiones, primera respuesta · llama-server {c['llama_server']} · {c['mac']['chip']}, {c['mac']['memoria_gb']} GB · "
              "temperatura 0.7, semilla 0 · Wilson al 95 %")
        print(f"{'':<14} {'tool correcta':<26} {'args correctos':<26} {'válidas':<26} {'contestó sin llamar':<26} {'llamó de más':<22} {'tokens':>6}")
        for t, j, d in filas:
            s = d["resumen"]
            print(f"{t + ' ' + j:<14} {fmt(s['tool_correcta']):<26} {fmt(s['args_correctos']):<26} {fmt(s['validas']):<26} "
                  f"{fmt(s['sin_llamar']):<26} {fmt(s['llamo_de_mas']):<22} {s['entrada_mediana']:>6}")
    else:
        print("(sin sueltas medidas todavía: python3 medir.py sueltas --tools v0|comun|tuyas)")
    tk = leer("tokens")
    if tk:
        print("\nTokens por llamada que cuestan las 8 definiciones: " + " · ".join(f"{j} {tk['definiciones'][j]['definiciones']:,}" for j in JUEGOS if j in tk["definiciones"])
              + f" (sin tools: {tk['base_sin_tools']})")
        for pid, r in tk["resultados"].items():
            print(f"  get_order({pid}): registro entero {r['v0_tokens']:,} tokens · tu vista {r['tuyas_tokens']:,}")
    for t in ORDEN:
        e = leer(f"{t}-errores")
        if e:
            print(f"\n{t}, ¿se corrigió después del error? (k={e['contexto']['k']} por situación)")
            print(f"  {'':<13} " + " ".join(f"{NOMBRE_MODO[m]:<24}" for m in MODOS))
            for sid in [*e["situaciones"], "total"]:
                print(f"  {sid:<13} " + " ".join(f"{fmt(e['resumen'][m][sid]):<24}" for m in MODOS))
        d = leer(f"{t}-duplicados")
        if d:
            print(f"\n{t}, reembolsos con timeout después de aplicar (n={d['contexto']['n']} por versión):")
            for j in ("v0", "tuyas"):
                r = d["resumen"][j]
                print(f"  {j:<5} pagaron dos veces o más: {fmt(r['tasa'])} de los turnos que pagaron · {r['pagos_de_mas']} pago(s) de más · guion: {d['guion'][j]} reembolso(s)")
        g = leer(f"{t}-gramatica")
        if g:
            print(f"\n{t}, ¿escribe el valor que el esquema prohíbe? (tool_choice required; la gramática del servidor o el modelo leyendo el esquema)")
            for j in ("v0", "tuyas"):
                print(f"  {j:<5} " + " · ".join(f"{pid} {x['violo']}/{x['llamo']}" if x["llamo"] else f"{pid} — (no llamó)" for pid, x in g["resumen"][j].items()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Las mediciones de la estación.")
    ap.add_argument("que", nargs="?", choices=["sueltas", "tokens", "errores", "duplicados", "gramatica"])
    ap.add_argument("--tools", choices=JUEGOS, default="tuyas")
    ap.add_argument("--rapido", action="store_true", help="sueltas: 8 de las 40, para ver que todo conecta")
    ap.add_argument("--k", type=int, default=10, help="errores: corridas por situación y forma del error")
    ap.add_argument("--n", type=int, default=10, help="duplicados y gramatica: corridas por versión")
    ap.add_argument("--tabla", action="store_true")
    ap.add_argument("--referencia", action="store_true", help="con --tabla: también lo medido en la Mac del dojo (mundo/referencia/)")
    a = ap.parse_args()
    if a.tabla:
        tabla()
        if a.referencia:
            print()
            tabla(REFERENCIA, "La Mac del dojo")
        sys.exit(0)
    if not a.que:
        sys.exit("✗ uso: python3 medir.py sueltas|tokens|errores|duplicados|gramatica  (o --tabla)")
    if leer_env().get("ALIAS") is None:
        sys.exit("✗ falta servidor.env")
    {"sueltas": lambda: medir_sueltas(a.tools, a.rapido), "tokens": medir_tokens, "errores": lambda: medir_errores(a.k),
     "duplicados": lambda: medir_duplicados(a.n), "gramatica": lambda: medir_gramatica(a.n)}[a.que]()
