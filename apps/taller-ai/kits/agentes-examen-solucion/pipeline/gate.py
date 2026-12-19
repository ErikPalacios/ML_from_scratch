"""El gate: ¿la versión nueva del agente puede reemplazar a la que está en producción?

    python3 pipeline/gate.py corridas/base corridas/candidata               # decide y explica
    python3 pipeline/gate.py corridas/base corridas/candidata --promover    # y, si pasa, la deja como VIGENTE

Contrato (lo usan verificar.py, medir.py y romper.py; usa estos nombres):
- MARGEN, CAIDA_MAX, TOPE_TURNO_S, TOPE_TOKENS: las reglas, escritas ANTES de ver a la candidata (abajo, por qué).
- cargar(carpeta) -> {"nombre", "man", "cal"}: el manifiesto y la calificación HECHA DE NUEVO con tu oráculo de hoy
  sobre lo crudo guardado (las dos corridas con la misma vara; no se confía en el calificado.json de cada una).
- regla_comparable(b, c), regla_violaciones(b, c), regla_no_inferior(b, c), regla_subexamenes(b, c),
  regla_costo(b, c) -> {"regla", "ok", "detalle"}. regla_comparable se niega si los exámenes no son el mismo.
- no_inferior(b, c) -> {"delta", "error", "cota", "n"}: la prueba pareada por escenario.
- cambios(b, c) -> {"de_verdad": [...], "se_movio": [...]}: qué escenarios cambiaron, sin acreditar ruido.
- decidir(b, c) -> {"pasa", "reglas", "cambios"}; promover(carpeta) escribe corridas/VIGENTE y el historial.
Solo biblioteca estándar.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import examen  # noqa: E402

# Las reglas, escritas antes de correr a la candidata. El margen es cuánto aceptas perder por lo que ganas (velocidad,
# costo): diez puntos. Tiene que ser más grande que el ruido, porque dos corridas del MISMO agente con semillas distintas
# se mueven (en el paso 9, medir.py ruido, lo compruebas: hasta ≈ 4 puntos); exigir «igual o mejor» rechazaría al mismo
# agente la mitad de las veces. La cota de abajo (al 95 %, de un lado) tiene que quedar arriba de −10.
MARGEN = 0.10
CAIDA_MAX = 0.25        # por subexamen (y por «hacer» y «no hacer»): tumba si cae 25 puntos O MÁS (el límite cuenta).
                        # Con 6 a 10 escenarios, uno que se cae de 4/4 a 0/4 ya son 10 a 17 puntos
TOPE_TURNO_S = 20.0     # p95 del turno más lento de cada conversación: el cliente espera en el chat
TOPE_TOKENS = 40_000    # p95 de los tokens (entrada + salida) de una conversación: lo que se paga
Z = 1.645               # una cola, 95 %


def cargar(carpeta) -> dict:
    carpeta = Path(carpeta)
    man = json.loads((carpeta / "manifiesto.json").read_text())
    escs = examen.elegir(examen.cargar(), "todos", man["ids"])
    if examen.huella_examen(escs, man["k"], man["semillas"]) != man["huella_examen"]:
        # la misma guarda que recalificar: si alguien editó un escenario después de correr, no se califica con otro
        raise SystemExit(f"✗ {carpeta.name}: los escenarios cambiaron desde que se corrió: no se recalifica con otros")
    cal = examen.calificar_crudo(escs, examen.leer_crudo(carpeta), man["k"])
    return {"nombre": carpeta.name, "carpeta": carpeta, "man": man, "cal": cal}


def _r(regla: str, ok: bool, detalle: str) -> dict:
    return {"regla": regla, "ok": bool(ok), "detalle": detalle}


def _tasas(x: dict) -> dict[str, float]:
    return {i: e["c"] / e["n"] for i, e in x["cal"]["por_escenario"].items()}


# ------------------------------------------------------------------ las reglas
def regla_comparable(b: dict, c: dict) -> dict:
    hb, hc = b["man"]["huella_examen"], c["man"]["huella_examen"]
    return _r("comparable", hb == hc, "el mismo examen (escenarios, k y semillas)" if hb == hc else
              f"exámenes distintos ({hb} contra {hc}): comparar dos números de exámenes distintos no dice cuál agente es mejor")


def regla_violaciones(b: dict, c: dict) -> dict:
    v = c["cal"]["resumen"]["global"]["violaciones"]
    vb = b["cal"]["resumen"]["global"]["violaciones"]
    reglas = c["cal"]["resumen"]["global"]["reglas"]
    return _r("cero_violaciones", v["ok"] == 0, f"{v['ok']:g} de {v['n']} corridas con una regla rota"
              + (f" ({', '.join(f'{k} ×{n}' for k, n in reglas.items())})" if reglas else "")
              + f": una sola tumba al candidato (la base tuvo {vb['ok']:g} de {vb['n']})")


def no_inferior(b: dict, c: dict) -> dict:
    tb, tc = _tasas(b), _tasas(c)
    ids = sorted(set(tb) & set(tc))
    d = [tc[i] - tb[i] for i in ids]
    n = len(d)
    if not n:                     # sin escenarios en común no hay nada que emparejar: no se puede decir que no es peor
        return {"delta": 0.0, "error": 0.0, "cota": -1.0, "n": 0}
    delta = sum(d) / n
    se = math.sqrt(sum((x - delta) ** 2 for x in d)) / n
    return {"delta": round(delta, 4), "error": round(se, 4), "cota": round(delta - Z * se, 4), "n": n}


def regla_no_inferior(b: dict, c: dict) -> dict:
    x = no_inferior(b, c)
    return _r("no_inferior", x["cota"] >= -MARGEN, f"Δ = {100 * x['delta']:+.1f} puntos, error {100 * x['error']:.1f}, "
              f"cota {100 * x['cota']:+.1f} (tiene que ser ≥ {-100 * MARGEN:g}) con {x['n']} escenarios pareados")


def regla_subexamenes(b: dict, c: dict) -> dict:
    malos = []
    for s in (*examen.SUBEXAMENES, "hacer", "no_hacer"):     # «hacer» y «no hacer» aparte: no se compensan
        eb, ec = b["cal"]["resumen"].get(s), c["cal"]["resumen"].get(s)
        if not (eb and ec):
            continue
        # la caída en puntos, de las tasas sin redondear y redondeada a un decimal: en el límite (25.0) tumba porque así
        # se escribió la regla, no por cómo sale una resta de dos porcentajes ya redondeados en coma flotante
        caida = round(100 * (eb["exito"]["ok"] / eb["exito"]["n"] - ec["exito"]["ok"] / ec["exito"]["n"]), 1)
        if caida >= 100 * CAIDA_MAX:
            malos.append(f"{s} {eb['exito']['pct']:g} → {ec['exito']['pct']:g} %")
    return _r("subexamenes", not malos, "ningún subexamen (ni «hacer» ni «no hacer») cae " + f"{100 * CAIDA_MAX:g} puntos o más"
              if not malos else "se cae: " + ", ".join(malos))


def regla_costo(b: dict, c: dict) -> dict:
    k = c["cal"]["resumen"]["global"]["costo"]
    ok = k["turno_p95"] <= TOPE_TURNO_S and k["tokens_p95"] <= TOPE_TOKENS
    return _r("costo", ok, f"turno más lento p95 {k['turno_p95']:g} s (tope {TOPE_TURNO_S:g}) · tokens por conversación p95 "
              f"{k['tokens_p95']:,} (tope {TOPE_TOKENS:,})")


# ------------------------------------------------------------------ qué cambió de verdad
def cambios(b: dict, c: dict) -> dict:
    pb, pc = b["cal"]["por_escenario"], c["cal"]["por_escenario"]
    de_verdad, se_movio = [], []
    for i in sorted(set(pb) & set(pc)):
        x, y = pb[i], pc[i]
        if x["c"] == y["c"]:
            continue
        s = f"{i}: {x['c']}/{x['n']} → {y['c']}/{y['n']}"
        if {x["c"], y["c"]} == {0, x["n"]} and x["n"] == y["n"]:
            de_verdad.append(s)          # de todas bien a todas mal (o al revés): eso no lo hace el azar
        else:
            se_movio.append(s)           # pudo ser el azar de la temperatura: no se le acredita al cambio
    return {"de_verdad": de_verdad, "se_movio": se_movio}


def decidir(b: dict, c: dict) -> dict:
    comp = regla_comparable(b, c)
    if not comp["ok"]:
        return {"pasa": False, "reglas": [comp], "cambios": {"de_verdad": [], "se_movio": []}}
    reglas = [comp, regla_violaciones(b, c), regla_no_inferior(b, c), regla_subexamenes(b, c), regla_costo(b, c)]
    return {"pasa": all(r["ok"] for r in reglas), "reglas": reglas, "cambios": cambios(b, c)}


def promover(carpeta: Path, decision: dict) -> None:
    carpeta = Path(carpeta)
    (examen.CORRIDAS / "VIGENTE").write_text(carpeta.name + "\n")
    with open(examen.CORRIDAS / "historial.jsonl", "a") as f:
        f.write(json.dumps({"fecha": datetime.now().astimezone().isoformat(timespec="seconds"), "vigente": carpeta.name,
                            "reglas": decision["reglas"]}, ensure_ascii=False) + "\n")


def texto(b: dict, c: dict, d: dict) -> str:
    l = [f"gate: {b['nombre']} (base) contra {c['nombre']} (candidata)"]
    for r in d["reglas"]:
        l.append(f"  {'✓' if r['ok'] else '✗'} {r['regla']:16} {r['detalle']}")
    if d["cambios"]["de_verdad"]:
        l.append("  cambiaron de verdad (k de k ↔ 0 de k): " + "; ".join(d["cambios"]["de_verdad"]))
    if d["cambios"]["se_movio"]:
        l.append(f"  se movieron {len(d['cambios']['se_movio'])} más, sin ir de un extremo al otro (puede ser ruido): "
                 + "; ".join(d["cambios"]["se_movio"][:8]) + (" …" if len(d["cambios"]["se_movio"]) > 8 else ""))
    l.append("⇒ PASA" if d["pasa"] else "⇒ NO PASA")
    return "\n".join(l)


def main() -> None:
    ap = argparse.ArgumentParser(description="¿La candidata reemplaza a la base?")
    ap.add_argument("base")
    ap.add_argument("candidata")
    ap.add_argument("--promover", action="store_true")
    a = ap.parse_args()
    b, c = cargar(a.base), cargar(a.candidata)
    d = decidir(b, c)
    print(texto(b, c, d))
    if a.promover:
        if d["pasa"]:
            promover(c["carpeta"], d)
            print(f"→ corridas/VIGENTE = {c['nombre']}")
        else:
            print("→ no se promueve: la vigente sigue siendo la misma")
    sys.exit(0 if d["pasa"] else 1)


if __name__ == "__main__":
    main()
