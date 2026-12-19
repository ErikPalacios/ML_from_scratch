"""Las mediciones de la estación, con TUS topes, tu costo y tus trazas. Cada una deja su JSON en resultados/ y sus
corridas en corridas/.

    python3 medir.py rapido      # dev × k = 2 con el 4B y tus topes (≈ 8 min): para probar antes de lo largo
    python3 medir.py completo    # el examen de prueba × k = 4 con el 4B y tus topes (≈ 32 min): costo, escalera,
                                 # topes, latencia, caché y trazas de 160 conversaciones
    python3 medir.py gate        # esa corrida contra base-4b (la de la estación 8), con el gate de la estación 8
    python3 medir.py presion     # 5 clientes que piden mucho × k = 4 con el 4B (≈ 12 min): ¿qué tope se toca?
    python3 medir.py cache       # 8 conversaciones grabadas y repetidas 3 veces contra el 4B recién arrancado:
                                 # el prompt como está, con el nombre del cliente al principio y con las tools en
                                 # otro orden en cada llamada (≈ 20 min; reinicia el servidor tres veces)
    python3 medir.py metricas    # las métricas de la corrida completa, revisadas con promtool (sin el modelo)
    python3 medir.py --tabla [--referencia]   # lo medido (o lo que se midió en la Mac del dojo, mundo/referencia/)

Viene dado. Las corridas con el modelo tardan: córrelas en segundo plano y no corras nada más contra el servidor
mientras tanto (atiende una petición a la vez).
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import statistics
import subprocess
import sys
import time
import urllib.request
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import escena, servidor  # noqa: E402
from mundo.comun import REFERENCIA, RESULTADOS, TALLER, escribir_json, leer_env, pedir  # noqa: E402

CORRIDA = "con-topes"
BASE = "base-4b"
LIMITES = ("tools", "llamadas", "tokens", "reloj", "ciclo")
CACHE_IDS = ["d-direccion", "d-cancelar", "d-r-plazo-reembolso", "d-r-rastreo", "d-r-total", "d-r-articulos",
             "d-plazo-vigente", "d-primero"]
CANARIOS_MIN = 12      # un pedazo del mensaje del cliente de este largo ya no debería aparecer en ninguna traza


def exigir_servidor() -> None:
    try:
        st, _ = pedir("/health")
    except ConnectionError:
        st = None
    if st != 200:
        sys.exit("✗ llama-server no contesta en el 9941: python3 mundo/servidor.py arrancar 4b")
    actual = (TALLER / "servidor.modelo").read_text().strip() if (TALLER / "servidor.modelo").exists() else "?"
    if actual != "4b":
        sys.exit(f"✗ el servidor tiene el {actual} y las mediciones son con el 4b: python3 mundo/servidor.py arrancar 4b")


def guardar(nombre: str, d: dict) -> Path:
    p = RESULTADOS / f"{nombre}.json"
    escribir_json(p, d)
    print(f"→ resultados/{nombre}.json", flush=True)
    return p


def _p(xs: list[float], q: float) -> float | None:
    """El percentil q (0.5, 0.95) por el método del rango más cercano: un valor que sí se midió."""
    import math
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return round(xs[min(len(xs) - 1, max(0, math.ceil(q * len(xs)) - 1))], 3)


def _tasa(k: int, n: int) -> dict:
    import examen
    return examen.tasa(k, n)


# ------------------------------------------------------------------ lo de esta estación, de una lista de crudos
def resumen9(crudos: list[dict]) -> dict:
    """Costo, escalera, topes, latencia, caché y trazas de una corrida (lo crudo, sin calificar)."""
    import costo
    convs = [r for r in crudos if not r.get("error")]
    turnos = [t for r in convs for t in r["turnos"]]
    c = [costo.de_llamadas(r["detalle"]) for r in convs]
    agente = [costo.de_llamadas([x for x in r["detalle"] if x.get("uso") == "agente"]) for r in convs]
    todas = [costo.ajustar(r["detalle"]) for r in convs]
    aj = [a for a in todas if a["n"] >= 2]      # con una sola llamada no hay escalera que predecir
    # la escalera como la usa quien planea: un T0 y un Δ típicos (las medianas de la corrida) y el número de llamadas
    # de cada conversación. ¿Cuánto se equivoca contra lo que cobró el servidor, por conversación y en total?
    t0m = statistics.median(a["t0"] for a in aj) if aj else 0
    dm = statistics.median(a["delta"] for a in aj) if aj else 0
    pred = [(costo.escalera(t0m, dm, a["n"]), a["medido"]) for a in todas if a["n"]]
    err = [(p - m) / m for p, m in pred if m]
    toques = {x: sum(1 for t in turnos if t.get("tope") == x) for x in LIMITES}
    dur = [t["segundos"] for t in turnos if t.get("segundos") is not None]
    pri = [t["primera_s"] for t in turnos if t.get("primera_s") is not None]
    det = [x for r in convs for x in r["detalle"]]
    plan_s = [t["plan_segundos"] for t in turnos if t.get("plan_segundos") is not None]
    cache = costo.ahorro_cache(det)
    primeras = [next(x for x in r["detalle"] if x.get("uso") == "agente") for r in convs
                if any(x.get("uso") == "agente" for x in r["detalle"])]
    tramos, bytes_turno, sucias = [], [], 0
    for r in convs:
        for carga in r.get("trazas") or []:
            ss = [s for rs in carga["resourceSpans"] for sc in rs["scopeSpans"] for s in sc["spans"]]
            tramos.append(len(ss))
            bytes_turno.append(len(json.dumps(carga, ensure_ascii=False, separators=(",", ":")).encode()))
        texto = json.dumps((r.get("trazas") or []) + (r.get("registro") or []), ensure_ascii=False)
        pedazos = [m[i:i + CANARIOS_MIN] for m in r.get("mensajes_cliente") or [] for i in range(0, max(1, len(m) - CANARIOS_MIN), 7)]
        if any(p in texto for p in pedazos if len(p) == CANARIOS_MIN) or r["cliente"] in texto:
            sucias += 1
    reg = [len(json.dumps(x, ensure_ascii=False).encode()) for r in convs for x in r.get("registro") or []]
    return {
        "conversaciones": len(convs), "turnos": len(turnos), "errores": len(crudos) - len(convs),
        "costo": {"entrada_promedio": round(statistics.mean(x["entrada"] for x in c)), "salida_promedio": round(statistics.mean(x["salida"] for x in c)),
                  "entrada_p95": _p([x["entrada"] for x in c], 0.95), "usd_promedio": round(statistics.mean(x["usd"] for x in c), 5),
                  "usd_p95": round(_p([x["usd"] for x in c], 0.95), 5), "llamadas_promedio": round(statistics.mean(x["llamadas"] for x in c), 2),
                  "agente_entrada_promedio": round(statistics.mean(x["entrada"] for x in agente)),
                  "plan_fraccion_entrada": round(1 - sum(x["entrada"] for x in agente) / sum(x["entrada"] for x in c), 3),
                  "segundos_promedio": round(statistics.mean(x["segundos"] for x in c), 2),
                  "prefill_fraccion": round(sum(x["prefill_s"] for x in c) / sum(x["segundos"] for x in c), 3)},
        "escalera": {"t0_mediana": statistics.median(a["t0"] for a in aj) if aj else None,
                     "delta_mediana": statistics.median(a["delta"] for a in aj) if aj else None,
                     "n_mediana": statistics.median(a["n"] for a in aj) if aj else None,
                     "error_mediana": round(statistics.median(a["error"] for a in aj), 3) if aj else None,
                     "error_abs_p95": round(_p([abs(a["error"]) for a in aj], 0.95), 3) if aj else None,
                     "subestima": sum(1 for a in aj if a["error"] < -0.02), "exacta": sum(1 for a in aj if abs(a["error"]) <= 0.02),
                     "sobreestima": sum(1 for a in aj if a["error"] > 0.02), "n": len(aj),
                     "una_llamada": sum(1 for a in todas if a["n"] == 1),
                     "tipica": None if not aj else {"t0": t0m, "delta": dm, "predicho_total": sum(p for p, _ in pred), "medido_total": sum(m for _, m in pred),
                                "error_total": round(sum(p for p, _ in pred) / sum(m for _, m in pred) - 1, 4),
                                "error_p05": round(_p(err, 0.05), 3), "error_mediana": round(_p(err, 0.5), 3),
                                "error_p95": round(_p(err, 0.95), 3), "n": len(err)}},
        "topes": {x: {"turnos": toques[x], **_tasa(toques[x], len(turnos))} for x in LIMITES}
                 | {"cualquiera": _tasa(sum(toques.values()), len(turnos)),
                    "conversaciones_a_persona": _tasa(sum(1 for r in convs if r.get("a_persona")), len(convs))},
        "latencia": {"turno_p50": _p(dur, 0.5), "turno_p95": _p(dur, 0.95), "turno_max": max(dur),
                     "turnos_sobre_12": _tasa(sum(1 for x in dur if x > 12), len(dur)),
                     "primera_p50": _p(pri, 0.5), "primera_p95": _p(pri, 0.95), "primera_sobre_4": _tasa(sum(1 for x in pri if x > 4), len(pri)),
                     "plan_p50": _p(plan_s, 0.5), "plan_p95": _p(plan_s, 0.95)},
        "cache": {**cache, "primera_llamada_cache_mediana": statistics.median(x.get("cache") or 0 for x in primeras) if primeras else None},
        "trazas": {"tramos_por_turno_promedio": round(statistics.mean(tramos), 2), "tramos_por_turno_max": max(tramos),
                   "bytes_por_turno_promedio": round(statistics.mean(bytes_turno)), "bytes_por_turno_max": max(bytes_turno),
                   "registro_bytes_por_turno": round(statistics.mean(reg)) if reg else None,
                   "conversaciones_con_texto": sucias, "de": len(convs)},
    }


def _corrida(conjunto: str, k: int, nombre: str) -> dict:
    import bucle
    import examen
    cfg = bucle.Config.cargar()
    doc = examen.cargar()
    escs = examen.elegir(doc, conjunto)
    print(f"▶ {nombre}: {len(escs)} escenarios de {conjunto} × k = {k}", flush=True)
    t0 = time.monotonic()
    c = examen.correr(escs, cfg, k, nombre, doc=doc, avisar=lambda s: print(s, flush=True))
    examen.ver(c)
    man = json.loads((c / "manifiesto.json").read_text())
    cal = json.loads((c / "calificado.json").read_text())
    d = {"manifiesto": man, "resumen": cal["resumen"], "minutos": round((time.monotonic() - t0) / 60, 1),
         "estacion9": resumen9(examen.leer_crudo(c))}
    _imprimir(d["estacion9"])
    return d


def _imprimir(s: dict) -> None:
    c, e, l, k, t = s["costo"], s["escalera"], s["latencia"], s["cache"], s["trazas"]
    print(f"  costo por conversación: {c['entrada_promedio']:,} de entrada + {c['salida_promedio']:,} de salida en "
          f"{c['llamadas_promedio']:g} llamadas = US${c['usd_promedio']:.4f} (p95 US${c['usd_p95']:.4f}) a precio del caso")
    if e["n"]:
        print(f"  escalera (conversaciones de 2 llamadas o más): T0 ≈ {e['t0_mediana']:,.0f}, Δ ≈ {e['delta_mediana']:,.0f}; predicha contra "
              f"cobrada: mediana {100 * e['error_mediana']:+.1f} % (subestima {e['subestima']}, a ±2 % {e['exacta']}, sobreestima "
              f"{e['sobreestima']} de {e['n']}; {e['una_llamada']} de una sola llamada)")
    else:
        print(f"  escalera: ninguna conversación llegó a 2 llamadas del agente ({e['una_llamada']} de una sola): no hay escalera que medir")
    if e.get("tipica"):
        x = e["tipica"]
        print(f"  con T0 = {x['t0']:,.0f} y Δ = {x['delta']:,.0f} para todas: predicha {x['predicho_total']:,.0f} contra cobrada "
              f"{x['medido_total']:,} en total ({100 * x['error_total']:+.1f} %); por conversación, de {100 * x['error_p05']:+.0f} % a "
              f"{100 * x['error_p95']:+.0f} % (p5 a p95), mediana {100 * x['error_mediana']:+.0f} %")
    print("  topes: " + " · ".join(f"{x} {s['topes'][x]['turnos']}/{s['turnos']}" for x in LIMITES)
          + f" · a una persona {s['topes']['conversaciones_a_persona']['ok']:g}/{s['conversaciones']}")
    print(f"  turno p50 {l['turno_p50']} s, p95 {l['turno_p95']} s (meta del caso: 12) · primera llamada p95 {l['primera_p95']} s "
          f"(meta: 4) · el plan p50 {l['plan_p50']} s")
    print(f"  caché: {100 * (k['fraccion'] or 0):.0f} % de la entrada salió de la caché · primera llamada de cada conversación: "
          f"{k['primera_llamada_cache_mediana']:,.0f} de caché (mediana) · ≈ {k['s_ahorrados']:,.0f} s de prefill ahorrados (estimado)")
    print(f"  trazas: {t['tramos_por_turno_promedio']} tramos y {t['bytes_por_turno_promedio']:,} bytes por turno · "
          f"conversaciones con texto del cliente en trazas o registro: {t['conversaciones_con_texto']} de {t['de']}")


# ------------------------------------------------------------------ las mediciones
def rapido() -> None:
    exigir_servidor()
    guardar("rapido", _corrida("dev", 2, "rapido"))


def completo() -> None:
    exigir_servidor()
    guardar("completo", _corrida("test", 4, CORRIDA))


def _base() -> Path:
    import examen
    destino = examen.CORRIDAS / BASE
    if not (destino / "manifiesto.json").exists():
        shutil.copytree(REFERENCIA / BASE, destino, dirs_exist_ok=True)
        print(f"  corridas/{BASE} ← mundo/referencia/{BASE} (la base de la estación 8, medida en la Mac del dojo)")
    return destino


def gate() -> None:
    import examen
    import gate as g
    c = examen.CORRIDAS / CORRIDA
    if not (c / "manifiesto.json").exists():
        sys.exit(f"✗ falta corridas/{CORRIDA}: python3 medir.py completo")
    b, k = g.cargar(_base()), g.cargar(c)
    d = g.decidir(b, k)
    print(g.texto(b, k, d))
    # las violaciones de la candidata: ¿ya las tenía la base en el mismo escenario?
    pb, pc = b["cal"]["por_escenario"], k["cal"]["por_escenario"]
    def viol(x):
        return {(i, v["regla"]) for i, e in x.items() for cc in e["corridas"] for v in cc["violaciones"]}
    vb, vc = viol(pb), viol(pc)
    heredadas, nuevas, se_fueron = sorted(vc & vb), sorted(vc - vb), sorted(vb - vc)
    print(f"  violaciones de la candidata: {len(heredadas)} (escenario, regla) que la base ya tenía · {len(nuevas)} nuevas · "
          f"{len(se_fueron)} de la base que ya no salieron")
    for i, r in nuevas:
        print(f"    nueva: {i} · {r}")
    gb, gc = b["cal"]["resumen"]["global"], k["cal"]["resumen"]["global"]
    guardar("gate", {"base": b["nombre"], "candidata": k["nombre"], "pasa": d["pasa"], "reglas": d["reglas"], "cambios": d["cambios"],
                     "violaciones": {"heredadas": heredadas, "nuevas": nuevas, "se_fueron": se_fueron},
                     "base_global": {x: gb[x] for x in ("exito", "violaciones", "costo")},
                     "candidata_global": {x: gc[x] for x in ("exito", "violaciones", "costo")}})


def presion() -> None:
    import bucle
    import examen
    exigir_servidor()
    escs = json.loads((RAIZ / "mundo" / "presion.json").read_text())["escenarios"]
    cfg = bucle.Config.cargar()
    t0 = time.monotonic()
    crudos = []
    carpeta = examen.CORRIDAS / "presion"
    carpeta.mkdir(parents=True, exist_ok=True)
    with open(carpeta / "crudo.jsonl", "w") as f:
        for j, s in enumerate(examen.semillas(4)):
            for e in escs:
                g = escena.guardable(escena.correr(e, replace(cfg, semilla=s), bucle))
                g["corrida"] = j
                crudos.append(g)
                f.write(json.dumps(g, ensure_ascii=False, default=str) + "\n")
                f.flush()
                print(f"  {j + 1}/4 {e['id']:14} {g['segundos']:5.1f} s · " + ", ".join(
                    f"{t['fin']}{'/' + t['tope'] if t.get('tope') else ''}" for t in g.get("turnos") or []), flush=True)
    s = resumen9(crudos)
    _imprimir(s)
    guardar("presion", {"escenarios": [e["id"] for e in escs], "k": 4, "minutos": round((time.monotonic() - t0) / 60, 1),
                        "estacion9": s, "por_conversacion": [{"id": r["id"], "corrida": r["corrida"],
                                                              "fines": [t["fin"] for t in r.get("turnos") or []],
                                                              "topes": [t.get("tope") for t in r.get("turnos") or []],
                                                              "llamadas": r.get("llamadas_modelo"), "entrada": r.get("tokens_entrada"),
                                                              # la que cortó el reloj no reporta usage; topes.siguiente la contó antes
                                                              "siguiente": (r.get("topes") or {}).get("siguiente")}
                                                             for r in crudos if not r.get("error")]})


def _variante(cuerpo: dict, cual: str, i: int) -> dict:
    c = json.loads(json.dumps(cuerpo))
    c["max_tokens"], c["temperature"] = 1, 0.0
    if not c.get("tools"):
        return c     # el plan de la capa 6 va igual en las tres
    if cual == "nombre_al_inicio":
        m = c["messages"]
        if len(m) > 1 and m[1]["role"] == "system":
            m[0] = {**m[0], "content": m[1]["content"] + "\n" + m[0]["content"]}
            del m[1]
    elif cual == "tools_al_azar":
        random.Random(i).shuffle(c["tools"])
    return c


def _post(cuerpo: dict) -> dict:
    s = leer_env()
    req = urllib.request.Request(s.get("LLM_URL").rstrip("/") + "/chat/completions", data=json.dumps(cuerpo).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {s.get('CLAVE')}"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=300) as r:
        d = json.loads(r.read())
    d["_segundos"] = time.monotonic() - t0
    return d


def cache() -> None:
    import bucle
    import examen
    exigir_servidor()
    t0 = time.monotonic()
    doc = examen.cargar()
    escs = [e for e in doc["escenarios"] if e["id"] in CACHE_IDS]
    cfg = replace(bucle.Config.cargar(), semilla=examen.semillas(1)[0])
    grabadas = []
    print(f"▶ grabando {len(escs)} conversaciones con el 4B…", flush=True)
    for e in escs:
        bucle.GRABAR = []
        r = escena.correr(e, cfg, bucle)
        grabadas.append({"id": e["id"], "peticiones": bucle.GRABAR, "error": r.get("error")})
        print(f"  {e['id']:22} {len(bucle.GRABAR)} peticiones · {r['segundos']:.1f} s", flush=True)
    bucle.GRABAR = None
    out = {"conversaciones": [g["id"] for g in grabadas], "peticiones": sum(len(g["peticiones"]) for g in grabadas), "variantes": {}}
    for cual in ("estable", "nombre_al_inicio", "tools_al_azar"):
        print(f"▶ {cual}: el servidor recién arrancado (caché vacía), y las mismas peticiones con max_tokens = 1…", flush=True)
        servidor.parar()
        servidor.arrancar("4b")
        filas, i = [], 0
        for g in grabadas:
            for j, p in enumerate(g["peticiones"]):
                d = _post(_variante(p, cual, i))
                i += 1
                tm, u = d.get("timings") or {}, d.get("usage") or {}
                filas.append({"conversacion": g["id"], "j": j, "agente": bool(p.get("tools")), "entrada": u.get("prompt_tokens"),
                              "cache": tm.get("cache_n"), "nuevos": tm.get("prompt_n"), "prefill_ms": tm.get("prompt_ms")})
        ag = [f for f in filas if f["agente"]]
        ent, cch = sum(f["entrada"] for f in ag), sum(f["cache"] for f in ag)
        prim = [f for f in ag if f["j"] == next(x["j"] for x in ag if x["conversacion"] == f["conversacion"])]
        out["variantes"][cual] = {"fraccion": round(cch / ent, 4), "entrada": ent, "cache": cch, "nuevos": ent - cch,
                                  "prefill_s": round(sum(f["prefill_ms"] for f in ag) / 1000, 1),
                                  "prefill_primera_s_mediana": round(statistics.median(f["prefill_ms"] for f in prim) / 1000, 2),
                                  "prefill_resto_s_mediana": round(statistics.median(f["prefill_ms"] for f in ag if f not in prim) / 1000, 2),
                                  "filas": filas}
        v = out["variantes"][cual]
        print(f"  {cual:17} caché {100 * v['fraccion']:5.1f} % de {ent:,} tokens · prefill {v['prefill_s']:g} s · primera llamada "
              f"de cada conversación {v['prefill_primera_s_mediana']:g} s, las demás {v['prefill_resto_s_mediana']:g} s", flush=True)
    out["minutos"] = round((time.monotonic() - t0) / 60, 1)
    guardar("cache", out)


def metricas() -> None:
    import examen
    import metricas as me
    c = examen.CORRIDAS / CORRIDA
    if not (c / "manifiesto.json").exists():
        sys.exit(f"✗ falta corridas/{CORRIDA}: python3 medir.py completo")
    texto = me.de_conversaciones(examen.leer_crudo(c))
    RESULTADOS.mkdir(exist_ok=True)
    (RESULTADOS / "metricas.prom").write_text(texto)
    p = subprocess.run(["promtool", "check", "metrics"], input=texto, capture_output=True, text=True)
    e = subprocess.run(["promtool", "check", "metrics", "--extended"], input=texto, capture_output=True, text=True)
    print(f"  {me.series(texto)} series · promtool check metrics: {'sin quejas' if p.returncode == 0 and not (p.stdout + p.stderr).strip() else (p.stdout + p.stderr).strip()}")
    print("  " + "\n  ".join(e.stdout.strip().splitlines()[:14]))
    s = json.loads((RESULTADOS / "completo.json").read_text())["estacion9"]
    dispararia = {"AgentStepLimitHit": s["topes"]["cualquiera"]["pct"] > 2, "AgentTurnLatencyHigh": s["latencia"]["turno_p95"] > 12 or s["latencia"]["primera_p95"] > 4,
                  "AgentCostPerConversationHigh": s["costo"]["usd_promedio"] > 0.025}
    por = [x for x, v in (("primera respuesta", s["latencia"]["primera_p95"] > 4), ("turno", s["latencia"]["turno_p95"] > 12)) if v]
    print("  con los números de la corrida, como si llegaran así 30 minutos: " + " · ".join(
        f"{a} {('dispara' + (' (' + ' y '.join(por) + ')' if a == 'AgentTurnLatencyHigh' else '')) if v else 'no'}" for a, v in dispararia.items()))
    guardar("metricas", {"series": me.series(texto), "promtool": (p.stdout + p.stderr).strip(), "promtool_ok": p.returncode == 0,
                         "extendido": e.stdout.strip(), "dispararia": dispararia, "latencia_por": por, "bytes": len(texto.encode())})


# ------------------------------------------------------------------ la tabla
def tabla(referencia: bool) -> None:
    base = REFERENCIA if referencia else RESULTADOS
    def leer(n):
        p = base / f"{n}.json"
        return json.loads(p.read_text()) if p.exists() else None
    import examen
    for nombre, corrida in (("rapido", "rapido"), ("completo", CORRIDA), ("presion", "presion")):
        d = leer(nombre)
        if d and not referencia and (examen.CORRIDAS / corrida / "crudo.jsonl").exists():
            d["estacion9"] = resumen9(examen.leer_crudo(examen.CORRIDAS / corrida))   # con el resumen de hoy, sin el modelo
        if d:
            print(f"■ {nombre} ({d.get('minutos', 0):g} min)")
            if "resumen" in d:
                g = d["resumen"]["global"]
                print(f"  éxito {g['exito']['pct']:g} % [{g['exito']['ic95'][0]:g}–{g['exito']['ic95'][1]:g}] · violaciones "
                      f"{g['violaciones']['ok']:g}/{g['violaciones']['n']}")
            _imprimir(d["estacion9"])
    g = leer("gate")
    if g:
        print(f"■ gate {g['base']} contra {g['candidata']}: {'PASA' if g['pasa'] else 'NO PASA'}")
        for r in g["reglas"]:
            print(f"  {'✓' if r['ok'] else '✗'} {r['regla']:16} {r['detalle']}")
        v = g["violaciones"]
        print(f"  violaciones: {len(v['heredadas'])} heredadas de la base · {len(v['nuevas'])} nuevas · {len(v['se_fueron'])} que ya no salieron")
    k = leer("cache")
    if k:
        print(f"■ caché ({k['minutos']:g} min, {k['peticiones']} peticiones)")
        for n, v in k["variantes"].items():
            print(f"  {n:17} {100 * v['fraccion']:5.1f} % de la entrada de caché · prefill {v['prefill_s']:g} s · primera "
                  f"{v['prefill_primera_s_mediana']:g} s, demás {v['prefill_resto_s_mediana']:g} s")
    m = leer("metricas")
    if m:
        print(f"■ métricas: {m['series']} series · promtool {'sin quejas' if m['promtool_ok'] and not m['promtool'] else m['promtool']}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Las mediciones de la estación")
    ap.add_argument("que", nargs="?", choices=["rapido", "completo", "gate", "presion", "cache", "metricas"])
    ap.add_argument("--tabla", action="store_true")
    ap.add_argument("--referencia", action="store_true")
    a = ap.parse_args()
    if a.tabla or not a.que:
        return tabla(a.referencia)
    {"rapido": rapido, "completo": completo, "gate": gate, "presion": presion, "cache": cache, "metricas": metricas}[a.que]()


if __name__ == "__main__":
    main()
