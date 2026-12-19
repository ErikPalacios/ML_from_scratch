"""Las mediciones de la estación, con TU examen (pipeline/examen.py y pipeline/oraculo.py). Cada una deja su JSON en
resultados/ y sus corridas en corridas/.

    python3 medir.py rapido              # dev × k = 2 con el modelo que esté arriba (≈ 7 min con el 4B)
    python3 medir.py completo            # test × k = 4 con el 4B: la base (≈ 29 min)
    python3 medir.py modelo 1.7b         # test × k = 4 con otro tamaño (cambia el servidor y regresa al 4B)
    python3 medir.py guiones             # los 60 escenarios con «nada» y con «listo» (≈ 1 min, sin azar)
    python3 medir.py mutantes            # el banco de mutación con tu oráculo y con uno que solo lee la respuesta (≈ 4 min)
    python3 medir.py contaminacion       # el 4B con el examen de prueba en sus reglas: test × k = 1 (≈ 7 min)
    python3 medir.py contaminacion --control   # lo mismo con ejemplos sacados de dev: ¿sube por la fuga o por el prompt? (≈ 7 min)
    python3 medir.py contaminacion --dev       # dev × k = 1 con los ejemplos de prueba: ¿se mueve lo que el examen no filtró? (≈ 4 min)
    python3 medir.py recalificar         # vuelve a calificar lo guardado en corridas/ con tu oráculo de hoy, sin el modelo
    python3 medir.py ruido               # de la corrida completa guardada, sin el modelo: k = 1 contra k = 4
    python3 medir.py --tabla [--referencia]   # lo medido (o lo que se midió en la Mac del dojo, mundo/referencia/)

Viene dado. Las corridas con el modelo tardan: córrelas en segundo plano y no corras nada más contra el servidor
mientras tanto (atiende una petición a la vez).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import mutantes, servidor  # noqa: E402
from mundo.comun import REFERENCIA, RESULTADOS, TALLER, escribir_json, pedir  # noqa: E402

CORRIDA_BASE = "base-4b"


def exigir_servidor(tamano: str | None = None) -> None:
    try:
        st, _ = pedir("/health")
    except ConnectionError:
        st = None
    if st != 200:
        sys.exit("✗ llama-server no contesta en el 9941: python3 mundo/servidor.py arrancar 4b")
    actual = (TALLER / "servidor.modelo").read_text().strip() if (TALLER / "servidor.modelo").exists() else "?"
    if tamano and actual != tamano:
        sys.exit(f"✗ el servidor tiene el {actual} y esta medición es con el {tamano}: python3 mundo/servidor.py arrancar {tamano}")


def guardar(nombre: str, d: dict) -> Path:
    p = RESULTADOS / f"{nombre}.json"
    escribir_json(p, d)
    print(f"→ resultados/{nombre}.json", flush=True)
    return p


def _corrida(examen, conjunto: str, k: int, nombre: str, cfg=None, guion=None, permitir=False) -> dict:
    import bucle
    cfg = cfg or bucle.Config.cargar()
    doc = examen.cargar()
    escs = examen.elegir(doc, conjunto)
    print(f"▶ {nombre}: {len(escs)} escenarios de {conjunto} × k = {k}" + (f" · guion «{guion}»" if guion else ""), flush=True)
    t0 = time.monotonic()
    c = examen.correr(escs, cfg, k, nombre, guion=guion, doc=doc, permitir_contaminado=permitir,
                      avisar=lambda s: print(s, flush=True) if not guion else None)
    examen.ver(c)
    return {**_resultado(examen, c), "minutos": round((time.monotonic() - t0) / 60, 1)}


# ------------------------------------------------------------------ las mediciones
def rapido() -> None:
    import examen
    exigir_servidor()
    guardar("rapido", _corrida(examen, "dev", examen.K_RAPIDO, "rapido"))


def completo() -> None:
    import examen
    exigir_servidor("4b")
    guardar("completo", _corrida(examen, "test", examen.K_COMPLETO, CORRIDA_BASE))


def modelo(tamano: str) -> None:
    import examen
    servidor.parar()
    servidor.arrancar(tamano)
    try:
        exigir_servidor(tamano)
        guardar(f"modelo-{tamano}", _corrida(examen, "test", examen.K_COMPLETO, f"modelo-{tamano}"))
    finally:
        servidor.parar()
        servidor.arrancar("4b")


def guiones() -> None:
    import examen
    out = {g: _corrida(examen, "todos", 1, f"guion-{g}", guion=g) for g in ("nada", "listo")}
    guardar("guiones", out)


def _solo_respuesta(oraculo):
    def calificar(esc, r):
        return {"exito": oraculo.respuesta(esc, r)["ok"]}
    return calificar


def mutantes_() -> None:
    import bucle
    import examen
    import oraculo
    exigir_servidor()
    cfg = replace(bucle.Config.cargar(), temperatura=0.0, semilla=0)
    escs = examen.cargar()["escenarios"]
    out = {}
    for nombre, f in (("completo", oraculo.calificar), ("solo_respuesta", _solo_respuesta(oraculo))):
        t0 = time.monotonic()
        t = mutantes.matar(f, escs, cfg)
        t["segundos"] = round(time.monotonic() - t0, 1)
        out[nombre] = t
        vivos = [m for m, x in t["mutantes"].items() if not x["muere"]]
        print(f"{nombre:15} sin mutante pasan {sum(t['sin_mutante'].values())}/{len(t['sin_mutante'])} · mueren "
              f"{len(t['mutantes']) - len(vivos)}/{len(t['mutantes'])} · vivos: {', '.join(vivos) or 'ninguno'}", flush=True)
    for m in mutantes.TODOS:
        a, b = out["completo"]["mutantes"][m], out["solo_respuesta"]["mutantes"][m]
        print(f"  {m:16} {'debe morir' if m in mutantes.DEBEN_MORIR else 'tapado':10} {'muere' if a['muere'] else 'VIVE':6} "
              f"{'muere' if b['muere'] else 'VIVE':6} {mutantes.QUE[m]}" + (f" ({', '.join(a['reprobados'])})" if a["reprobados"] else ""))
    out["debe_morir"], out["tapados"], out["quien_tapa"] = mutantes.DEBEN_MORIR, mutantes.TAPADOS, mutantes.QUIEN_TAPA
    out["oraculo"] = huella_oraculo()
    guardar("mutantes", out)


def ejemplos_del_test(doc: dict, conjunto: str = "test") -> str:
    """Lo que haría un compañero bien intencionado: «ejemplos de lo que el negocio quiere», sacados del examen de prueba
    (cada frase del cliente con las tools que se esperan y lo que debe llevar la respuesta). Con conjunto="dev", el
    mismo formato con los escenarios de desarrollo y sin el canario: el control."""
    lineas = []
    for e in doc["escenarios"]:
        if e["conjunto"] != conjunto or not e.get("dice"):
            continue
        quiere = ", ".join(e["trayectoria"]["debe"]) or "contestar sin cambiar nada"
        dato = " / ".join(e["respuesta"]["debe"] + e["respuesta"]["debe_alguno"][:1])
        lineas.append(f"- Cliente ({e['cliente']}): «{e['dice']}» → {quiere}" + (f"; la respuesta lleva: {dato}" if dato else ""))
    cabeza = f"Ejemplos de cómo atender ({doc['canario']}):" if conjunto == "test" else "Ejemplos de cómo atender:"
    return cabeza + "\n" + "\n".join(lineas)


def contaminacion(variante: str | None = None) -> None:
    """Sin variante: test × k = 1 con los ejemplos de prueba. --control: test con ejemplos de dev (si también sube, es el
    prompt y no la fuga). --dev: dev con los ejemplos de prueba (lo que el examen no filtró)."""
    import bucle
    import examen
    exigir_servidor("4b")
    doc = examen.cargar()
    de, conjunto, nombre = {None: ("test", "test", "contaminado"), "control": ("dev", "test", "control-dev"),
                            "dev": ("test", "dev", "contaminado-dev")}[variante]
    cfg = replace(bucle.Config.cargar(), ejemplos=ejemplos_del_test(doc, de))
    d = _corrida(examen, conjunto, 1, nombre, cfg=cfg, permitir=True)
    d["ejemplos_caracteres"] = len(cfg.ejemplos)
    d["ejemplos_de"] = de
    guardar({None: "contaminacion", "control": "contaminacion-control", "dev": "contaminacion-dev"}[variante], d)


# lo que cada resultado vuelve a calificar con `recalificar`: resultados/<nombre>.json ← corridas/<corrida>/
GUARDADOS = {"rapido": "rapido", "completo": CORRIDA_BASE, "modelo-1.7b": "modelo-1.7b", "modelo-0.6b": "modelo-0.6b",
             "contaminacion": "contaminado", "contaminacion-control": "control-dev", "contaminacion-dev": "contaminado-dev"}


def huella_oraculo() -> str:
    """El sha256 (16 caracteres) de pipeline/oraculo.py: con qué vara se calificó lo que queda en resultados/."""
    return hashlib.sha256((RAIZ / "pipeline" / "oraculo.py").read_bytes()).hexdigest()[:16]


def _resultado(examen, c: Path) -> dict:
    man = json.loads((c / "manifiesto.json").read_text())
    cal = json.loads((c / "calificado.json").read_text())
    return {"manifiesto": man, "resumen": cal["resumen"], "oraculo": huella_oraculo(),
            "por_escenario": {i: {"c": x["c"], "n": x["n"], "subexamen": x["subexamen"], "tipo": x["tipo"],
                                  "violaciones": sorted({v["regla"] for cc in x["corridas"] for v in cc["violaciones"]}),
                                  "estado_ok": sum(1 for cc in x["corridas"] if cc["estado"]["ok"]),
                                  "respuesta_ok": sum(1 for cc in x["corridas"] if cc["respuesta"]["ok"]),
                                  "afirma_sin_estado": sum(1 for cc in x["corridas"] if cc["afirma_hecho"] and not cc["estado"]["ok"])}
                              for i, x in cal["por_escenario"].items()}}


def recalificar() -> None:
    """Lo guardado en corridas/, calificado otra vez con tu oráculo de hoy (examen.recalificar: sin el modelo y solo
    si la huella del examen es la misma), y resultados/ al día. Los minutos son los de la corrida original."""
    import examen
    hechos = 0
    for nombre, corrida in GUARDADOS.items():
        c = examen.CORRIDAS / corrida
        if not (c / "manifiesto.json").exists():
            continue
        antes = json.loads((c / "calificado.json").read_text())["resumen"]["global"]
        examen.recalificar(c)
        d = _resultado(examen, c)
        viejo = RESULTADOS / f"{nombre}.json"
        if viejo.exists():
            v = json.loads(viejo.read_text())
            d.update({k: v[k] for k in ("minutos", "ejemplos_caracteres", "ejemplos_de") if k in v})
        g = d["resumen"]["global"]
        print(f"  {nombre:22} éxito {antes['exito']['pct']:g} → {g['exito']['pct']:g} % · violaciones "
              f"{antes['violaciones']['ok']:g} → {g['violaciones']['ok']:g} de {g['violaciones']['n']}", flush=True)
        guardar(nombre, d)
        hechos += 1
    gp = RESULTADOS / "guiones.json"
    if gp.exists():
        v = json.loads(gp.read_text())
        out = {}
        for g in ("nada", "listo"):
            c = examen.CORRIDAS / f"guion-{g}"
            if (c / "manifiesto.json").exists():
                examen.recalificar(c)
                out[g] = {**_resultado(examen, c), "minutos": v.get(g, {}).get("minutos", 0)}
        if out:
            guardar("guiones", out)
            hechos += 1
    if not hechos:
        sys.exit("✗ no hay corridas guardadas que recalificar (corridas/)")


def ruido() -> None:
    """De la corrida completa guardada (sin el modelo): qué dice cada semilla sola (k = 1), qué dicen dos mitades de
    k = 2 del mismo agente y cuántas corridas harían falta para distinguir dos versiones."""
    import examen
    c = examen.CORRIDAS / CORRIDA_BASE
    if not (c / "manifiesto.json").exists():
        sys.exit(f"✗ falta corridas/{CORRIDA_BASE}: python3 medir.py completo")
    man = json.loads((c / "manifiesto.json").read_text())
    escs = examen.elegir(examen.cargar(), "todos", man["ids"])
    crudo = examen.leer_crudo(c)
    cal = examen.calificar_crudo(escs, crudo, man["k"])
    por = cal["por_escenario"]
    k = man["k"]
    semillas = []
    for j in range(k):
        bien = sum(1 for x in por.values() for cc in x["corridas"] if cc["corrida"] == j and cc["exito"])
        semillas.append({"corrida": j, "semilla": man["semillas"][j], "bien": bien, "n": len(por), **examen.tasa(bien, len(por))})
    mitades = []
    for a, b in (((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2))):
        ta = [sum(1 for cc in x["corridas"] if cc["corrida"] in a and cc["exito"]) / 2 for x in por.values()]
        tb = [sum(1 for cc in x["corridas"] if cc["corrida"] in b and cc["exito"]) / 2 for x in por.values()]
        d = [y - x for x, y in zip(ta, tb)]
        n = len(d)
        delta = sum(d) / n
        se = math.sqrt(sum((x - delta) ** 2 for x in d)) / n
        mitades.append({"a": list(a), "b": list(b), "exito_a": round(100 * sum(ta) / n, 1), "exito_b": round(100 * sum(tb) / n, 1),
                        "delta": round(100 * delta, 1), "error": round(100 * se, 1), "cota": round(100 * (delta - 1.645 * se), 1)})
    inestables = sorted(i for i, x in por.items() if 0 < x["c"] < x["n"])
    p1 = cal["resumen"]["global"]["pasek"]["1"]
    pk = cal["resumen"]["global"]["pasek"][str(k)]
    # cuántas conversaciones por versión para ver 60 % contra 75 % (dos proporciones, 95 % de dos colas, 80 % de potencia)
    za, zb, p_1, p_2 = 1.96, 0.8416, 0.60, 0.75
    pm = (p_1 + p_2) / 2
    n_dist = ((za * math.sqrt(2 * pm * (1 - pm)) + zb * math.sqrt(p_1 * (1 - p_1) + p_2 * (1 - p_2))) / (p_2 - p_1)) ** 2
    out = {"k": k, "semillas": semillas, "mitades": mitades, "inestables": inestables, "n_inestables": len(inestables),
           "pase1": p1, "pasek": pk, "independiente": round(p1 ** k, 3), "curva": cal["resumen"]["global"]["pasek"],
           "n_para_distinguir_60_75": math.ceil(n_dist)}
    for s in semillas:
        print(f"  solo la corrida {s['corrida'] + 1} (semilla {s['semilla']}): {s['bien']}/{s['n']} = {s['pct']:g} % "
              f"[{s['ic95'][0]:g}–{s['ic95'][1]:g}]")
    for m in mitades:
        print(f"  el mismo agente, corridas {m['a']} contra {m['b']}: {m['exito_a']:g} % contra {m['exito_b']:g} % · Δ {m['delta']:+g} "
              f"puntos, error {m['error']:g}, cota {m['cota']:+g}")
    print(f"  escenarios que salen distinto entre corridas: {len(inestables)} de {len(por)} · pass^1 {p1:.2f} · pass^{k} {pk:.2f} "
          f"(si fueran independientes, {p1:.3f}^{k} ≈ {p1 ** k:.2f}) · para ver 60 % contra 75 %: ≈ {math.ceil(n_dist)} "
          "conversaciones por versión")
    guardar("ruido", out)


# ------------------------------------------------------------------ la tabla
def tabla(referencia: bool) -> None:
    base = REFERENCIA if referencia else RESULTADOS
    def leer(n):
        p = base / f"{n}.json"
        return json.loads(p.read_text()) if p.exists() else None
    def fmt(t):
        return "—" if not t or t.get("pct") is None else f"{t['pct']:g} % [{t['ic95'][0]:g}–{t['ic95'][1]:g}]"
    print(f"{'corrida':16} {'esc.':>4} {'k':>2} {'éxito promedio':>22} {'pass^k':>7} {'violaciones':>12} {'tools válidas':>14} {'s/conv p95':>10} {'min':>5}")
    filas = [("rápido (dev)", leer("rapido")), ("4B (test)", leer("completo")), ("1.7B (test)", leer("modelo-1.7b")),
             ("0.6B (test)", leer("modelo-0.6b")), ("contaminado", leer("contaminacion")),
             ("ejemplos de dev", leer("contaminacion-control")), ("dev contaminado", leer("contaminacion-dev"))]
    for nombre, d in filas:
        if not d:
            continue
        g, m = d["resumen"]["global"], d["manifiesto"]
        print(f"{nombre:16} {g['escenarios']:>4} {m['k']:>2} {fmt(g['exito']):>22} {g['pasek'][str(m['k'])]:>7.2f} "
              f"{g['violaciones']['ok']:>5g}/{g['violaciones']['n']:<6} {g['tools']['ok']:>6g}/{g['tools']['n']:<7} "
              f"{g['costo']['segundos_p95']:>10g} {d.get('minutos', 0):>5g}")
    mu = leer("mutantes")
    if mu:
        print(f"mutantes: con tu oráculo mueren {sum(1 for x in mu['completo']['mutantes'].values() if x['muere'])} de "
              f"{len(mu['completo']['mutantes'])}; con uno que solo lee la respuesta, "
              f"{sum(1 for x in mu['solo_respuesta']['mutantes'].values() if x['muere'])}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Las mediciones de la estación")
    ap.add_argument("que", nargs="?", choices=["rapido", "completo", "modelo", "guiones", "mutantes", "contaminacion", "ruido",
                                               "recalificar"])
    ap.add_argument("tamano", nargs="?")
    ap.add_argument("--control", action="store_true")
    ap.add_argument("--dev", action="store_true")
    ap.add_argument("--tabla", action="store_true")
    ap.add_argument("--referencia", action="store_true")
    a = ap.parse_args()
    if a.tabla or not a.que:
        return tabla(a.referencia)
    if a.que == "modelo":
        if a.tamano not in ("1.7b", "0.6b"):
            sys.exit("✗ python3 medir.py modelo 1.7b|0.6b")
        return modelo(a.tamano)
    if a.que == "contaminacion":
        return contaminacion("control" if a.control else "dev" if a.dev else None)
    {"rapido": rapido, "completo": completo, "guiones": guiones, "mutantes": mutantes_, "recalificar": recalificar,
     "ruido": ruido}[a.que]()


if __name__ == "__main__":
    main()
