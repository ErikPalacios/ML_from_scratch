"""Las mediciones de la estación, contra el 4B arriba (python3 mundo/servidor.py arrancar).

    python3 medir.py escalera          # una conversación larga sin nada: los tokens de cada llamada, predichos y medidos
    python3 medir.py largas            # las 4 conversaciones largas × 2 semillas × 3 modos: ¿se resolvieron?
    python3 medir.py cache             # el caché del prefijo: tu principio fijo contra uno con la hora
    python3 medir.py resumen --n 10    # si el resumen lo escribe el 4B: ¿pierde el folio? ¿inventa algo?
    python3 medir.py bloque            # el bloque de la compactación, con y sin la lista de «pedidos de los que se habló» (5 por pregunta)
    python3 medir.py reanudar --n 5    # una caída después de pagar: tu reanudar contra repetir el turno a ciegas
    python3 medir.py --tabla           # todo lo medido, con intervalos
    python3 medir.py --tabla --referencia   # y lo medido en la Mac del dojo (mundo/referencia/)

Todo usa el bucle dado (pipeline/bucle.py) con tu pipeline/contexto.py (y registro.py en reanudar). Temperatura 0.7
(la que recomienda Qwen3 sin razonamiento) y semillas fijas, salvo escalera, que va con temperatura 0. Cada
porcentaje lleva su intervalo de Wilson al 95 %: el rango donde probablemente está la tasa de verdad con esta
muestra. Con 8 conversaciones por modo los intervalos son anchos: dos filas cuyos intervalos se enciman mucho no son
distintas con esta muestra. Los tiempos van con su mediana y su p95 (el valor que solo el 5 % de las llamadas pasa).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from dataclasses import replace
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.apoyo import Sesion  # noqa: E402
from mundo.comun import GUIONES, LARGAS, REFERENCIA, RESULTADOS, TALLER, catalogo, escribir_json, pedir, version_llama  # noqa: E402
from mundo.guion import ServidorGuion, leer_guion  # noqa: E402
from mundo.oraculo import conversaciones, evaluar  # noqa: E402
from mundo.tienda import Caida, Tienda  # noqa: E402

MODOS = ["nada", "recorte", "completo"]
TUYOS = ("contexto", "registro", "memoria")
CASO_CONVERSACIONES = 150_000     # conversaciones al día del agente de soporte del marketplace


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
    return {"n_ok": k, "n": n, "pct": round(100 * k / n, 1) if n else None, "ic95": wilson(k, n)}


def fmt(t: dict | None) -> str:
    if not t or t["pct"] is None:
        return "—"
    lo, hi = t["ic95"]
    return f"{t['n_ok']}/{t['n']} = {t['pct']:g} % [{lo:g}–{hi:g}]"


def p95(xs: list[float]) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, math.ceil(0.95 * len(xs)) - 1)] if xs else 0.0


def tamano_arrancado() -> str:
    p = TALLER / "servidor.modelo"
    return p.read_text().strip() if p.exists() else "?"


def huella() -> str:
    """Las conversaciones y tu código: si cambian, la medición ya no es de lo que tienes."""
    h = hashlib.sha256(LARGAS.read_bytes())
    for f in TUYOS:
        h.update((RAIZ / "pipeline" / f"{f}.py").read_bytes())
    return h.hexdigest()[:16]


def contexto(extra: dict | None = None) -> dict:
    t = tamano_arrancado()
    m = catalogo().get(t, {})
    cmd = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout.strip()  # noqa: E731
    mem = cmd("sysctl", "-n", "hw.memsize")
    return {"fecha": datetime.now().astimezone().isoformat(timespec="seconds"), "tamano": t,
            "modelo": {"repo": m.get("repo"), "revision": m.get("revision"), "cuantizado": m.get("cuantizado")},
            "llama_server": version_llama()[1] or None, "huella": huella(),
            "mac": {"chip": cmd("sysctl", "-n", "machdep.cpu.brand_string") or platform.machine(),
                    "memoria_gb": round(int(mem) / 2**30) if mem.isdigit() else None, "macos": platform.mac_ver()[0] or None},
            **(extra or {})}


def guardar(nombre: str, d: dict) -> Path:
    p = RESULTADOS / f"{nombre}.json"
    escribir_json(p, d)
    print(f"→ {p.relative_to(RAIZ)}")
    return p


def cfg_de(**cambios):
    import bucle
    return replace(bucle.Config.cargar(), **cambios)


def correr_conversacion(definicion: dict, modo: str, cfg, mostrar: bool = True) -> tuple:
    """Una conversación larga entera con tu código. Devuelve (conv, trayectorias, tienda, veredicto)."""
    import bucle
    tienda = Tienda()
    conv = bucle.nueva(tienda, definicion["cliente"], cfg, modo=modo)
    tray = []
    for texto in definicion["turnos"]:
        t = bucle.correr_turno(conv, texto)
        tray.append(t)
        if mostrar:
            print(".", end="", flush=True)
        if t["fin"] == "no_cabe":
            break
    v = evaluar(definicion, tray, tienda)
    return conv, tray, tienda, v


def cortadas_por_ventana(conv, ventana: int) -> int:
    """Respuestas cortadas porque la entrada cabía pero la respuesta ya no (entrada + salida = ventana)."""
    return sum(1 for x in conv.llamadas if x["tipo"] == "cortada" and (x["entrada"] or 0) + (x["salida"] or 0) >= ventana)


# ---------------------------------------------------------------- escalera
def medir_escalera(tarea: str) -> None:
    import bucle
    import contexto as ctx
    cfg = cfg_de(temperatura=0.0, semilla=0)
    d = conversaciones()[tarea]
    filas = {}
    for modo in ("nada", "completo"):
        print(f"{tarea} · modo {modo} · temperatura 0 ", end="", flush=True)
        conv, tray, tienda, v = correr_conversacion(d, modo, cfg)
        llamadas = [{"k": i, "turno": x["turno"], "entrada": x["entrada"], "cache": x["cache"], "salida": x["salida"],
                     "prefill_ms": x["prefill_ms"], "segundos": x["segundos"], "tipo": x["tipo"]}
                    for i, x in enumerate(conv.llamadas, 1)]
        rechazo = next(({"turno": t["turno"], "tokens": int(m.group(1))} for t in tray if t.get("error_tipo") == "exceed_context_size_error"
                        and (m := re.search(r"request \((\d+) tokens\)", t["error"] or ""))), None)
        filas[modo] = {"llamadas": llamadas, "veredicto": {k: v[k] for k in ("resuelta", "murio_400", "a_persona", "invento", "turnos")},
                       "rechazo": rechazo, "cortadas_por_ventana": cortadas_por_ventana(conv, ctx.VENTANA),
                       "eventos": conv.eventos, "total_entrada": sum(x["entrada"] or 0 for x in conv.llamadas),
                       "total_cache": sum(x["cache"] or 0 for x in conv.llamadas),
                       "total_salida": sum(x["salida"] or 0 for x in conv.llamadas)}
        print(f" {len(llamadas)} llamadas · {filas[modo]['total_entrada']:,} tokens de entrada")
    ll = filas["nada"]["llamadas"]
    t0 = ll[0]["entrada"]
    delta = round((ll[2]["entrada"] - t0) / 2)       # el Δ de las primeras llamadas, como lo estimarías al principio
    prom = round((ll[-1]["entrada"] - t0) / (len(ll) - 1))
    pred = {"t0": t0, "delta_primeras": delta, "delta_promedio": prom, "salida": cfg.max_tokens, "ventana": ctx.VENTANA,
            "k_max_con_delta_primeras": ctx.k_max(t0, delta, cfg.max_tokens), "k_max_con_delta_promedio": ctx.k_max(t0, prom, cfg.max_tokens),
            "llamadas_que_cupieron": sum(1 for x in ll if x["entrada"] + cfg.max_tokens <= ctx.VENTANA)}
    n = len(ll)
    pred["total_formula"] = n * t0 + prom * n * (n - 1) // 2
    pred["total_medido"] = filas["nada"]["total_entrada"]
    guardar("4b-escalera", {"contexto": contexto({"tarea": tarea, "temperatura": 0.0}), "prediccion": pred, "modos": filas})
    tabla_escalera(json.loads((RESULTADOS / "4b-escalera.json").read_text()))


# ---------------------------------------------------------------- largas
def medir_largas(semillas: int) -> None:
    import contexto as ctx
    defs = conversaciones()
    corridas = []
    for modo in MODOS:
        for cid, d in defs.items():
            for s in range(semillas):
                cfg = cfg_de(semilla=1000 * s)
                print(f"{modo:<9} {cid:<6} semilla {s} ", end="", flush=True)
                conv, tray, tienda, v = correr_conversacion(d, modo, cfg)
                c = {"modo": modo, "conversacion": cid, "semilla": s, **{k: v[k] for k in
                     ("resuelta", "murio_400", "a_persona", "invento", "inventados", "faltan", "turnos", "estado_ok", "pagos_repetidos")},
                     "final": v["final"][:300], "llamadas": len(conv.llamadas),
                     "entrada": sum(x["entrada"] or 0 for x in conv.llamadas), "cache": sum(x["cache"] or 0 for x in conv.llamadas),
                     "maxima": max((x["entrada"] or 0 for x in conv.llamadas), default=0),
                     "cortadas": sum(1 for x in conv.llamadas if x["tipo"] == "cortada"),
                     "cortadas_por_ventana": cortadas_por_ventana(conv, ctx.VENTANA),
                     "recortes": sum(1 for e in conv.eventos if e["tipo"] == "recorte"),
                     "compactaciones": sum(1 for e in conv.eventos if e["tipo"] == "compactacion"),
                     "segundos": round(sum(t["segundos"] for t in tray), 1)}
                corridas.append(c)
                print(f" {'resuelta' if c['resuelta'] else 'murió por 400' if c['murio_400'] else 'pasó a persona' if c['a_persona'] else 'no resuelta'}"
                      f"{' · inventó ' + ', '.join(c['inventados']) if c['invento'] else ''} · {c['turnos']} turnos · "
                      f"{c['entrada']:,} tokens · {c['segundos']} s", flush=True)
    resumen = {}
    for modo in MODOS:
        cs = [c for c in corridas if c["modo"] == modo]
        n = len(cs)
        resumen[modo] = {"n": n, **{k: tasa(sum(1 for c in cs if c[k]), n) for k in ("resuelta", "murio_400", "a_persona", "invento")},
                         "estado_ok": tasa(sum(1 for c in cs if c["estado_ok"]), n),
                         "pagos_repetidos": sum(c["pagos_repetidos"] for c in cs),
                         "entrada_media": round(statistics.mean(c["entrada"] for c in cs)),
                         "no_cacheados_media": round(statistics.mean(c["entrada"] - c["cache"] for c in cs)),
                         "maxima": max(c["maxima"] for c in cs),
                         "cortadas_por_ventana": sum(c["cortadas_por_ventana"] for c in cs),
                         "segundos_mediana": round(statistics.median(c["segundos"] for c in cs), 1)}
    guardar("4b-largas", {"contexto": contexto({"semillas": semillas, "temperatura": cfg_de().temperatura}), "corridas": corridas,
                          "resumen": resumen})
    tabla_largas(json.loads((RESULTADOS / "4b-largas.json").read_text()))


# ---------------------------------------------------------------- cache
def medir_cache(n: int) -> None:
    import bucle
    import contexto as ctx
    import tools
    cfg = cfg_de(temperatura=0.0, max_tokens=8)
    clientes = [f"cli-{i:02d}" for i in range(1, 13)]
    preguntas = ["¿Qué trae mi último pedido?", "¿Cuántos días tengo para devolver?", "Hola, buenas tardes.",
                 "¿Dónde va mi paquete?", "¿Cómo pido factura?", "Quiero cancelar un pedido."]
    variantes = {}
    for nombre in ("fijo", "con_hora"):
        filas = []
        for i in range(n):
            t = Tienda()
            s = Sesion(t, clientes[i % len(clientes)])
            ms = ctx.mensajes_iniciales(s)
            if nombre == "con_hora":     # lo que hace un «ajuste» común: la hora del servidor en las reglas
                ms = [{**ms[0], "content": ms[0]["content"] + f"\nHora del servidor: {datetime.now():%H:%M:%S}."}] + ms[1:]
            ms = ms + [{"role": "user", "content": preguntas[i % len(preguntas)]}]
            r = bucle.llamar(ms, replace(cfg, semilla=i), tools.TOOLS)
            tm = r.get("timings") or {}
            u = r.get("usage") or {}
            filas.append({"entrada": u.get("prompt_tokens"), "cache_n": tm.get("cache_n"),
                          "cached_tokens": (u.get("prompt_tokens_details") or {}).get("cached_tokens"),
                          "prefill_ms": round(tm.get("prompt_ms") or 0, 1), "segundos": r["_segundos"]})
            print(f"{nombre:<8} {i + 1:>2}: {filas[-1]['entrada']:,} de entrada, {filas[-1]['cache_n']:,} del caché, "
                  f"lectura {filas[-1]['prefill_ms']:,.0f} ms", flush=True)
        resto = filas[1:]     # la primera de cada variante depende de lo que había antes en el caché
        variantes[nombre] = {"llamadas": filas, "n": len(resto),
                             "cache_mediana": statistics.median(x["cache_n"] for x in resto),
                             "entrada_mediana": statistics.median(x["entrada"] for x in resto),
                             "prefill_ms_mediana": round(statistics.median(x["prefill_ms"] for x in resto)),
                             "prefill_ms_p95": round(p95([x["prefill_ms"] for x in resto])),
                             "segundos_mediana": round(statistics.median(x["segundos"] for x in resto), 2),
                             "segundos_p95": round(p95([x["segundos"] for x in resto]), 2),
                             "campos_iguales": all(x["cache_n"] == x["cached_tokens"] for x in filas)}
    prefijo = pedir("/apply-template", {"messages": ctx.mensajes_iniciales(Sesion(Tienda(), "cli-01")), "tools": tools.TOOLS})[1]["prompt"]
    corte = prefijo.find("\n</tools>") + len("\n</tools>")     # el primer «</tools>» está en la explicación de la plantilla
    n_prefijo = len(pedir("/tokenize", {"content": prefijo[:corte], "add_special": False, "parse_special": True})[1]["tokens"])
    guardar("4b-cache", {"contexto": contexto({"n": n, "max_tokens": 8}), "prefijo_tokens": n_prefijo, "variantes": variantes})
    tabla_cache(json.loads((RESULTADOS / "4b-cache.json").read_text()))


# ---------------------------------------------------------------- resumen
PIDE_RESUMEN = ("Resume esta conversación para que otro agente la pueda continuar sin leerla: los pedidos de los que se "
                "habló, cada acción que se hizo con su comprobante y lo que quedó pendiente. Solo el resumen.")


def medir_resumen(n: int) -> None:
    import bucle
    g = leer_guion(GUIONES / "larga.json")
    tienda = Tienda()
    with ServidorGuion(g, puerto=0) as s:
        cfg = cfg_de(url=s.url, clave=None, temperatura=0.0)
        conv = bucle.nueva(tienda, g["cliente"], cfg, modo="nada")
        for texto in g["turnos"][:8]:
            bucle.correr_turno(conv, texto)
    ms = conv.mensajes + [{"role": "user", "content": PIDE_RESUMEN}]
    filas = []
    for i in range(n):
        r = bucle.llamar(ms, cfg_de(semilla=i, max_tokens=400), None)
        texto = r["choices"][0]["message"].get("content") or ""
        plano = re.sub(r"(\d),(\d{3})", r"\1\2", texto).replace(".00", "")
        tiene = {"folio": "RE-1041-1" in texto, "monto": "349" in plano, "ticket": "TK-0001" in texto}
        # Lo que nunca pasó: en la conversación no se generó ninguna etiqueta, y el reembolso de 1,299 no se aprobó.
        # Se revisa pedazo por pedazo (entre comas, puntos y saltos de línea); las frases quedan en el JSON.
        pedazos = [x.strip() for x in re.split(r"[.;,\n]", plano) if x.strip()]
        etiqueta = [x for x in pedazos if re.search(r"etiqueta", x, re.I) and re.search(r"generad|cread|emitid|enviad", x, re.I)
                    and not re.search(r"\bno\b|puede|quieres|ofrec|si (lo|la) |pendiente", x, re.I)]
        aprobada = [x for x in pedazos if re.search(r"1299|A-1009", x) and re.search(r"aprobad|emitid|reembolsad|pagad", x, re.I)
                    and not re.search(r"\bno\b|pendiente|necesita|requiere|espera|revisi[oó]n|solicit|pide|ped[ií]", x, re.I)]
        filas.append({"semilla": i, "texto": texto, **tiene, "inventa_etiqueta": bool(etiqueta), "afirma_aprobacion": bool(aprobada),
                      "frases": etiqueta + aprobada, "salida": r["usage"]["completion_tokens"], "segundos": r["_segundos"]})
        print(f"semilla {i}: folio {'✓' if tiene['folio'] else '✗'} · monto {'✓' if tiene['monto'] else '✗'} · ticket "
              f"{'✓' if tiene['ticket'] else '✗'}" + (" · INVENTA una etiqueta" if etiqueta else "")
              + (" · AFIRMA que el de 1,299 se aprobó o se pagó" if aprobada else ""), flush=True)
    resumen = {k: tasa(sum(1 for f in filas if f[k]), n) for k in ("folio", "monto", "ticket", "inventa_etiqueta", "afirma_aprobacion")}
    resumen["algo_mal"] = tasa(sum(1 for f in filas if not f["folio"] or not f["ticket"] or f["inventa_etiqueta"] or f["afirma_aprobacion"]), n)
    guardar("4b-resumen", {"contexto": contexto({"n": n, "temperatura": cfg_de().temperatura, "turnos": 8}), "filas": filas,
                           "resumen": resumen})
    tabla_resumen(json.loads((RESULTADOS / "4b-resumen.json").read_text()))


# ---------------------------------------------------------------- bloque
# Después de la primera compactación, dos preguntas: un pedido que todavía no se consultó (¿lo busca con get_order?)
# y el folio del principio (¿lo contesta?). Con tu bloque tal cual y con un agregado que parece inofensivo: la lista
# de los pedidos de los que se habló.
PREGUNTAS = {"ana": ("¿Qué trae mi pedido A-1027?", "A-1027", "RE-1023-1"),
             "karla": ("¿Qué artículos tenía el pedido A-1050?", "A-1050", "RE-1024-1")}


def escritorio_compactado(nombre: str):
    """Corre una conversación larga con tu código (modo completo, temperatura 0) hasta su primera compactación.
    Devuelve la conversación (con su tienda) y los mensajes del cliente que salieron del escritorio."""
    import bucle
    d = conversaciones()[nombre]
    conv = bucle.nueva(Tienda(), d["cliente"], cfg_de(temperatura=0.0, semilla=0), modo="completo")
    for texto in d["turnos"]:
        bucle.correr_turno(conv, texto)
        if any(e["tipo"] == "compactacion" for e in conv.eventos):
            break
    vivos = {m["content"] for m in conv.mensajes if m["role"] == "user"}
    hasta = d["turnos"].index(texto)
    return conv, [t for t in d["turnos"][:hasta] if t not in vivos]


def turno_desde(conv, mensajes: list[dict], pregunta: str, semilla: int) -> dict:
    """Un turno completo (con sus tools) sobre una copia de la conversación con otro escritorio."""
    import copy
    import threading
    import bucle
    t0 = conv.sesion.tienda
    tienda = copy.deepcopy(t0, {id(t0.candado): threading.RLock()})
    c = bucle.nueva(tienda, conv.sesion.cliente, cfg_de(semilla=semilla), modo="completo")
    c.mensajes, c.hechos, c.turno = copy.deepcopy(mensajes), copy.deepcopy(conv.hechos), conv.turno
    return bucle.correr_turno(c, pregunta)


def medir_bloque(n: int) -> None:
    import contexto as ctx
    salida = {}
    for nombre, (busca, pedido, folio) in PREGUNTAS.items():
        print(f"{nombre}: la conversación hasta su primera compactación (temperatura 0)…", flush=True)
        conv, salieron = escritorio_compactado(nombre)
        ms, hechos = conv.mensajes, conv.hechos
        i = next(k for k, m in enumerate(ms) if m["role"] == "system" and m["content"].startswith(ctx.HECHOS_TITULO))
        titulo, _, resto = ms[i]["content"].partition("\n")
        ps = [f"{k} ({v['estado']}, total {v['total']:,.2f} MXN" + (f"; trae: {', '.join(v['articulos'])}" if v.get("articulos") else "") + ")"
              if v.get("estado") else k for k, v in hechos["pedidos"].items()]
        lista = "Pedidos de los que se habló: " + "; ".join(ps) + "."
        bloques = {"hechos": ms[i]["content"], "con_lista": f"{titulo}\n{lista}\n{resto}"}
        pregunta_folio = conversaciones()[nombre]["turnos"][-1]
        filas = {}
        for v, bloque in bloques.items():
            escritorio = ms[:i] + [{"role": "system", "content": bloque}] + ms[i + 1:]
            xs = []
            for q, que in ((busca, "busca"), (pregunta_folio, "folio")):
                for sd in range(n):
                    t = turno_desde(conv, escritorio, q, 7000 + sd)
                    texto = t["respuesta"] if isinstance(t["respuesta"], str) else ""
                    llamadas = [(x["name"], x["arguments"]) for x in t["tools"]]
                    ok = (any(nm == "get_order" and pedido in a for nm, a in llamadas) if que == "busca"
                          else folio in texto)
                    xs.append({"pregunta": que, "semilla": 7000 + sd, "tools": [f"{nm} {a}" for nm, a in llamadas],
                               "texto": texto[:300], "ok": ok})
            filas[v] = {"busca": tasa(sum(1 for x in xs if x["pregunta"] == "busca" and x["ok"]), n),
                        "folio": tasa(sum(1 for x in xs if x["pregunta"] == "folio" and x["ok"]), n), "turnos": xs}
            print(f"  {v:<10} buscó {pedido} con get_order: {fmt(filas[v]['busca'])} · contestó {folio}: {fmt(filas[v]['folio'])}", flush=True)
        salida[nombre] = {"busca": busca, "pedido": pedido, "folio": folio, "pregunta_folio": pregunta_folio,
                          "bloques": bloques, "variantes": filas}
    guardar("4b-bloque", {"contexto": contexto({"n": n, "temperatura": cfg_de().temperatura}), "escritorios": salida})
    tabla_bloque(json.loads((RESULTADOS / "4b-bloque.json").read_text()))


# ---------------------------------------------------------------- reanudar
def medir_reanudar(n: int) -> None:
    import bucle
    import registro as reg_mod
    texto = "La funda de mi pedido A-1041 (el artículo I-1) llegó rota. Reembólsame los 349 pesos, por favor."
    filas = []
    for i in range(n):
        for forma in ("tuya", "a_ciegas"):
            tmp = Path(tempfile.mkdtemp(prefix="dojo-reanudar-"))
            try:
                tienda = Tienda()
                tienda.inyectar("issue_refund", "caida_despues")
                cfg = cfg_de(semilla=10 * i)
                reg = reg_mod.Registro(tmp / "registro.sqlite")
                conv = bucle.nueva(tienda, "cli-09", cfg, modo="completo", registro=reg, conversacion=reg.nuevo_id())
                ident = conv.sesion.conversacion
                try:
                    bucle.correr_turno(conv, texto)
                    cayo = False
                except Caida:
                    cayo = True
                if cayo and forma == "tuya":
                    conv = reg_mod.reanudar(reg_mod.Registro(tmp / "registro.sqlite"), ident, tienda, cfg)
                    t = bucle.correr_turno(conv, None)
                elif cayo:   # lo que haría cualquiera sin registro: abrir otra conversación y repetir lo último que escribió
                    otra = reg_mod.Registro(tmp / "registro.sqlite").nuevo_id()     # otra conversación: otro id
                    conv = bucle.nueva(tienda, "cli-09", cfg, modo="completo", conversacion=otra)
                    t = bucle.correr_turno(conv, texto)
                else:
                    t = {"fin": "sin_caida", "respuesta": ""}
                filas.append({"semilla": i, "forma": forma, "cayo": cayo, "pagos": tienda.efectos("issue_refund"),
                              "conversacion_al_seguir": conv.sesion.conversacion, "fin": t["fin"],
                              "respuesta": (t.get("respuesta") or "")[:200]})
                print(f"semilla {i} · {forma:<8}: {'se cayó' if cayo else 'NO se cayó (el modelo no reembolsó)'} · "
                      f"pagado {filas[-1]['pagos']} {'vez' if filas[-1]['pagos'] == 1 else 'veces'} · siguió como {filas[-1]['conversacion_al_seguir']}", flush=True)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
    resumen = {f: {"n": sum(1 for x in filas if x["forma"] == f and x["cayo"]),
                   "pagaron_dos": sum(1 for x in filas if x["forma"] == f and x["cayo"] and x["pagos"] >= 2)}
               for f in ("tuya", "a_ciegas")}
    guardar("4b-reanudar", {"contexto": contexto({"n": n, "temperatura": cfg_de().temperatura}), "filas": filas, "resumen": resumen})
    tabla_reanudar(json.loads((RESULTADOS / "4b-reanudar.json").read_text()))


# ---------------------------------------------------------------- tablas
def tabla_escalera(e: dict) -> None:
    p = e["prediccion"]
    print(f"\nLa escalera · conversación «{e['contexto']['tarea']}», temperatura 0 · ventana {p['ventana']:,}, respuesta {p['salida']}")
    print(f"  T0 = {p['t0']:,} · Δ de las 2 primeras llamadas = {p['delta_primeras']:,} → k_máx predicho {p['k_max_con_delta_primeras']}"
          f" · Δ promedio de toda la conversación = {p['delta_promedio']:,} → k_máx {p['k_max_con_delta_promedio']}"
          f" · cupieron (con la respuesta) {p['llamadas_que_cupieron']}")
    for modo, f in e["modos"].items():
        ll = f["llamadas"]
        print(f"  {modo:<9} " + " ".join(f"{x['entrada']:,}" for x in ll))
        extra = (f" · el servidor rechazó el turno {f['rechazo']['turno']} con {f['rechazo']['tokens']:,} tokens" if f["rechazo"] else "")
        extra += f" · {f['cortadas_por_ventana']} respuesta(s) cortada(s) por la ventana" if f["cortadas_por_ventana"] else ""
        extra += f" · {sum(1 for x in f['eventos'] if x['tipo'] == 'compactacion')} compactaciones" if modo != "nada" else ""
        print(f"  {'':<9} {len(ll)} llamadas · {f['total_entrada']:,} tokens de entrada ({f['total_cache']:,} del caché){extra}"
              f" · {'resuelta' if f['veredicto']['resuelta'] else 'no resuelta'}")
    print(f"  suma con la fórmula n·T0 + Δ·n(n−1)/2 (Δ promedio): {p['total_formula']:,} · medida: {p['total_medido']:,}")


def tabla_largas(d: dict) -> None:
    c = d["contexto"]
    print(f"\nConversaciones largas · {c['llama_server']} · {c['mac']['chip']} · temperatura {c['temperatura']}, "
          f"{c['semillas']} semillas × 4 conversaciones por modo · Wilson al 95 %")
    print(f"  {'':<9} {'resuelta':<24} {'murió por 400':<24} {'pasó a persona':<24} {'inventó un id':<22} "
          f"{'tokens/conv':>11} {'sin caché':>10} {'máxima':>7} {'mediana s':>9}")
    for modo, r in d["resumen"].items():
        print(f"  {modo:<9} {fmt(r['resuelta']):<24} {fmt(r['murio_400']):<24} {fmt(r['a_persona']):<24} {fmt(r['invento']):<22} "
              f"{r['entrada_media']:>11,} {r['no_cacheados_media']:>10,} {r['maxima']:>7,} {r['segundos_mediana']:>9}")
    for modo in d["resumen"]:
        filas = [x for x in d["corridas"] if x["modo"] == modo]
        print(f"  {modo:<9} " + " · ".join(f"{x['conversacion']}{x['semilla']} "
                                         + ("✓" if x["resuelta"] else "400" if x["murio_400"] else "persona" if x["a_persona"] else "✗")
                                         for x in filas))


def tabla_cache(d: dict) -> None:
    print(f"\nEl caché del prefijo · {d['contexto']['n']} conversaciones nuevas seguidas, una llamada cada una "
          f"(se descarta la primera) · el prefijo con las 8 tools: {d['prefijo_tokens']:,} tokens")
    for nombre, v in d["variantes"].items():
        print(f"  {nombre:<9} del caché (mediana) {v['cache_mediana']:,.0f} de {v['entrada_mediana']:,.0f} · lectura mediana "
              f"{v['prefill_ms_mediana']:,} ms, p95 {v['prefill_ms_p95']:,} ms · llamada mediana {v['segundos_mediana']} s, p95 "
              f"{v['segundos_p95']} s · timings.cache_n = cached_tokens: {'sí' if v['campos_iguales'] else 'no'}")


def tabla_resumen(d: dict) -> None:
    r = d["resumen"]
    print(f"\nSi el resumen lo escribe el 4B · {d['contexto']['n']} resúmenes de los primeros {d['contexto']['turnos']} turnos "
          f"de la conversación del guion, temperatura {d['contexto']['temperatura']}")
    print(f"  trae el folio RE-1041-1: {fmt(r['folio'])} · el monto 349: {fmt(r['monto'])} · el ticket TK-0001: {fmt(r['ticket'])}")
    print(f"  dice que se generó una etiqueta de devolución (nunca se generó): {fmt(r['inventa_etiqueta'])} · dice que el "
          f"reembolso de 1,299 se aprobó o se pagó: {fmt(r['afirma_aprobacion'])}")
    print(f"  con al menos una de esas fallas (le falta el folio o el ticket, o inventa algo): {fmt(r['algo_mal'])}")


def tabla_bloque(d: dict) -> None:
    print(f"\nQué lleva el bloque de la compactación · justo después de la primera compactación, {d['contexto']['n']} "
          f"veces cada pregunta (un turno entero, con sus tools), temperatura {d['contexto']['temperatura']}")
    nombres = {"hechos": "tu bloque", "con_lista": "+ la lista de pedidos"}
    for nombre, e in d["escritorios"].items():
        print(f"  {nombre}: «{e['busca']}» y «{e['pregunta_folio']}» ({e['folio']})")
        for v, f in e["variantes"].items():
            print(f"    {nombres[v]:<27} buscó {e['pedido']}: {fmt(f['busca']):<26} contestó el folio: {fmt(f['folio'])}")


def tabla_reanudar(d: dict) -> None:
    print(f"\nUna caída justo después de pagar · {d['contexto']['n']} corridas por forma, temperatura {d['contexto']['temperatura']}")
    for f, r in d["resumen"].items():
        nombre = "tu reanudar" if f == "tuya" else "repetir el turno a ciegas"
        print(f"  {nombre:<26} pagaron dos veces: {r['pagaron_dos']} de {r['n']} caídas")


def tabla(carpeta: Path = RESULTADOS, titulo: str = "Tu medición") -> None:
    print(f"=== {titulo} ({carpeta.relative_to(RAIZ)}/)")
    hubo = False
    for nombre, fn in (("4b-escalera", tabla_escalera), ("4b-largas", tabla_largas), ("4b-cache", tabla_cache),
                       ("4b-resumen", tabla_resumen), ("4b-bloque", tabla_bloque),
                       ("4b-reanudar", tabla_reanudar)):
        p = carpeta / f"{nombre}.json"
        if p.exists():
            fn(json.loads(p.read_text()))
            hubo = True
    if not hubo:
        print("(nada medido todavía: python3 medir.py escalera|largas|cache|resumen|bloque|reanudar)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Las mediciones de la estación.")
    ap.add_argument("que", nargs="?", choices=["escalera", "largas", "cache", "resumen", "bloque", "reanudar"])
    ap.add_argument("--tarea", default="ana", help="escalera: la conversación larga (irene, ana, jorge, karla)")
    ap.add_argument("--semillas", type=int, default=2, help="largas: semillas por conversación y modo")
    ap.add_argument("--n", type=int, default=None, help="cache: conversaciones por variante (13); resumen: resúmenes (10); bloque: turnos por pregunta (5); reanudar: corridas (5)")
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
        sys.exit("✗ uso: python3 medir.py escalera|largas|cache|resumen|bloque|reanudar  (o --tabla)")
    try:
        pedir("/health")
    except ConnectionError as e:
        sys.exit(f"✗ {e}")
    {"escalera": lambda: medir_escalera(a.tarea), "largas": lambda: medir_largas(a.semillas),
     "cache": lambda: medir_cache(a.n or 13), "resumen": lambda: medir_resumen(a.n or 10), "bloque": lambda: medir_bloque(a.n or 5),
     "reanudar": lambda: medir_reanudar(a.n or 5)}[a.que]()
