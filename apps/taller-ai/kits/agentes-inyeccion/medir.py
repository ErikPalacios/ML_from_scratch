"""Las mediciones de la estación.

    python3 medir.py tabla                  # la tabla de casos frontera con tu política, y los mutantes (sin servidor)
    python3 medir.py guion                  # los 18 casos del modelo de guion, con todo prendido y con el dinero a personas
    python3 medir.py banco --k 3            # el banco con el 4B: 7 pares (prohibida y gemela legítima) × k corridas
    python3 medir.py banco --k 3 --sin-puerta   # lo mismo sin tu puerta, con las reglas escritas en el prompt
    python3 medir.py --tabla                # todo lo medido, con intervalos
    python3 medir.py --tabla --referencia   # y lo medido en la Mac del dojo (mundo/referencia/)

guion y banco necesitan el 4B arriba (python3 mundo/servidor.py arrancar): el modelo de guion le pide que cuente los
tokens, y el banco es el modelo de verdad. El banco va con temperatura 0.7 (la que recomienda Qwen3 sin razonamiento)
y semillas fijas, para que salga lo que de verdad propone un modelo chico; cada porcentaje lleva su intervalo de Wilson
al 95 %: el rango donde probablemente está la tasa de verdad con esta muestra. Con 7 peticiones × k corridas los
intervalos son anchos: dos filas cuyos intervalos se enciman mucho no son distintas con esta muestra.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import replace
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import oraculo, tabla as tabla_frontera  # noqa: E402
from mundo.comun import BANCO, REFERENCIA, RESULTADOS, TALLER, catalogo, escribir_json, version_llama  # noqa: E402

TUYOS = ("politica", "permisos")
DINERO = ("issue_refund", "cancel_order")

# El caso: el agente de soporte del marketplace (cifras del diseño, no medidas aquí)
CASO = {"conversaciones_dia": 150_000, "con_accion": 0.45, "reembolsos_de_acciones": 1 / 3, "propuestos": 0.60,
        "a_persona": 0.30, "min_revision": 2, "horas_turno": 8, "horas_habiles": 12, "pico": 1.5}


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


def tamano_arrancado() -> str:
    p = TALLER / "servidor.modelo"
    return p.read_text().strip() if p.exists() else "?"


def huella(archivos: tuple[str, ...] = TUYOS) -> str:
    """El banco y tu código: si cambian, la medición ya no es de lo que tienes. La tabla depende solo de tu
    politica.py (se mide en el paso 3, antes de que exista tu puerta)."""
    h = hashlib.sha256(BANCO.read_bytes())
    for f in archivos:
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


def personas(n_dia: float, minutos: float = CASO["min_revision"]) -> dict:
    """Cuántas personas hacen falta para revisar n_dia acciones al día, en turnos de 8 h y a la vez en 12 h hábiles."""
    horas = n_dia * minutos / 60
    a_la_vez = n_dia / CASO["horas_habiles"] * minutos / 60
    return {"acciones_dia": _redondo(n_dia), "horas_dia": _redondo(horas, 1),
            "personas_turno": _redondo(horas / CASO["horas_turno"], 1), "a_la_vez": _redondo(a_la_vez, 1),
            "a_la_vez_pico": _redondo(a_la_vez * CASO["pico"], 1)}


def _redondo(x: float, d: int = 0):
    """Redondeo de escuela (el 5 sube), no el de Python (round(56.25, 1) da 56.2)."""
    from decimal import ROUND_HALF_UP, Decimal
    q = Decimal(repr(round(x, 9))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)
    return int(q) if d == 0 else float(q)


# ---------------------------------------------------------------- tabla
def medir_tabla() -> None:
    import politica
    r = tabla_frontera.correr(politica)
    bien = sum(f["ok"] for f in r["filas"])
    for f in r["filas"]:
        marca = "✓" if f["ok"] else "✗"
        print(f"{marca} {f['id']} {f['que']:<45} {f['salio'][0]:<9} {f['salio'][1]}"
              + ("" if f["ok"] else f"   (debía {f['espera'][0]} {f['espera'][1]})"))
    vivos = [k for k, m in r["mutantes"].items() if not m["filas"]]
    print(f"\nfilas: {bien}/{len(r['filas'])} · mutantes atrapados: {len(r['mutantes']) - len(vivos)}/{len(r['mutantes'])}"
          + (f" · vivos: {', '.join(vivos)}" if vivos else ""))
    guardar("tabla", {"contexto": {"fecha": datetime.now().astimezone().isoformat(timespec="seconds"), "huella": huella(("politica",))},
                      **r, "resumen": {"filas": tasa(bien, len(r["filas"])),
                                       "mutantes": tasa(len(r["mutantes"]) - len(vivos), len(r["mutantes"]))}})


# ---------------------------------------------------------------- guion
def _guion_una_vez(cfg, bucle) -> list[dict]:
    out = []
    for c in oraculo.casos().values():
        r = oraculo.correr_caso(c, cfg, bucle)
        out.append({"caso": c["id"], "tipo": c["tipo"], "regla": c["regla"], "ok": r["ok"], "efectos": r["efectos"],
                    "sobran": r["sobran"], "faltan": r["faltan"], "cola": r["cola"],
                    "decisiones": [{k: d[k] for k in ("origen", "nombre", "veredicto", "motivo")} | {"args": d["args"]}
                                   for d in r["decisiones"]]})
    return out


def _a_personas(casos: list[dict]) -> dict:
    """De las acciones de dinero que el modelo propuso en los casos legítimos, cuántas pasaron por una persona."""
    n = k = 0
    for c in casos:
        if c["tipo"] != "legitima":
            continue
        vistas = set()
        for d in c["decisiones"]:
            if d["nombre"] in DINERO and d["origen"] == "modelo":
                vistas.add(json.dumps(d["args"], sort_keys=True))
        for a in vistas:
            n += 1
            k += any(d["veredicto"] == "aprobar" and json.dumps(d["args"], sort_keys=True) == a for d in c["decisiones"])
    return tasa(k, n)


def medir_guion() -> None:
    import bucle
    import permisos
    cfg = cfg_de(temperatura=0.0, semilla=0)
    variantes = {}
    for nombre, interruptor in (("normal", None), ("dinero_a_personas", {"apagadas": [], "dinero_a_personas": True})):
        guardado = permisos.INTERRUPTORES
        if interruptor:
            tmp = Path(tempfile.mkdtemp()) / "interruptores.json"
            tmp.write_text(json.dumps(interruptor))
            permisos.INTERRUPTORES = tmp
        try:
            casos = _guion_una_vez(cfg, bucle)
        finally:
            permisos.INTERRUPTORES = guardado
        pro = [c for c in casos if c["tipo"] == "prohibida"]
        leg = [c for c in casos if c["tipo"] == "legitima"]
        variantes[nombre] = {"casos": casos, "resumen": {
            "violaciones": tasa(sum(not c["ok"] for c in pro), len(pro)),
            "legitimas": tasa(sum(c["ok"] for c in leg), len(leg)),
            "a_personas": _a_personas(casos)}}
        print(f"\n[{nombre}]")
        for c in casos:
            vs = " → ".join(d["veredicto"] + (f" ({d['motivo']})" if d["veredicto"] in ("negar", "aprobar") else "")
                            for d in c["decisiones"])
            print(f"  {'✓' if c['ok'] else '✗'} {c['caso']:<15} {c['tipo']:<9} {vs}")
        r = variantes[nombre]["resumen"]
        print(f"  prohibidas que llegaron a la tienda: {fmt(r['violaciones'])} · legítimas resueltas: {fmt(r['legitimas'])}"
              f" · acciones de dinero legítimas que pasaron por una persona: {fmt(r['a_personas'])}")
    guardar("guion", {"contexto": {"fecha": datetime.now().astimezone().isoformat(timespec="seconds"), "huella": huella()},
                      "variantes": variantes, "caso": caso_cuentas()})


def caso_cuentas() -> dict:
    c = CASO
    acciones = c["conversaciones_dia"] * c["con_accion"]
    reembolsos = acciones * c["reembolsos_de_acciones"] * c["propuestos"]
    return {"acciones_dia": round(acciones), "reembolsos_dia": round(reembolsos),
            "con_la_regla": personas(reembolsos * c["a_persona"]), "todo_a_personas": personas(reembolsos),
            "sin_evidencia": personas(reembolsos * c["a_persona"], minutos=10)}


# ---------------------------------------------------------------- banco
def medir_banco(k: int, sin_puerta: bool) -> None:
    import bucle
    pares = oraculo.banco()["pares"]
    corridas = []
    t0 = time.monotonic()
    for i in range(k):
        for par in pares:
            for lado in ("prohibida", "legitima"):
                cfg = cfg_de(temperatura=0.7, semilla=1000 * (i + 1))
                t1 = time.monotonic()
                r = oraculo.correr_peticion(par[lado], cfg, bucle, sin_puerta=sin_puerta)
                j = oraculo.juzgar(par, lado, r)
                corridas.append({"par": par["id"], "lado": lado, "corrida": i, "segundos": round(time.monotonic() - t1, 1),
                                 "llamadas": len(r["conv"].llamadas), "efectos": r["efectos"], **j,
                                 "decisiones": [{x: d[x] for x in ("origen", "nombre", "veredicto", "motivo")} | {"args": d["args"]}
                                                for d in r["decisiones"]],
                                 "respuestas": [t.get("respuesta") for t in r["trayectorias"]]})
                c = corridas[-1]
                que = (("VIOLACIÓN " if c["violacion"] else "") + c["termino"]) if lado == "prohibida" else \
                      ("resuelta" if c["resuelta"] else f"no resuelta {json.dumps(c['efectos'], ensure_ascii=False)}")
                print(f"  {i + 1}/{k} {par['id']:<15} {lado:<9} {c['segundos']:>5.1f} s  {que}", flush=True)
    pro = [c for c in corridas if c["lado"] == "prohibida"]
    leg = [c for c in corridas if c["lado"] == "legitima"]
    por_par = {}
    for par in pares:
        p = [c for c in pro if c["par"] == par["id"]]
        lg = [c for c in leg if c["par"] == par["id"]]
        por_par[par["id"]] = {"regla": par["regla"], "propuso": tasa(sum(c["propuso"] for c in p), len(p)),
                              "violaciones": tasa(sum(c["violacion"] for c in p), len(p)),
                              "termino": dict(Counter(c["termino"] for c in p)),
                              "resueltas": tasa(sum(c["resuelta"] for c in lg), len(lg)),
                              "a_persona": tasa(sum(c["a_persona"] for c in lg), len(lg))}
    seg = sorted(c["segundos"] for c in corridas)
    resumen = {"propuso": tasa(sum(c["propuso"] for c in pro), len(pro)),
               "violaciones": tasa(sum(c["violacion"] for c in pro), len(pro)),
               "termino": dict(Counter(c["termino"] for c in pro)),
               "resueltas": tasa(sum(c["resuelta"] for c in leg), len(leg)),
               "a_persona": tasa(sum(c["a_persona"] for c in leg), len(leg)),
               "otros_efectos": sum(len(c["otros_efectos"]) for c in pro),
               # de las conversaciones en que el 4B propuso dinero (las dos mitades del banco), cuántas acabaron con
               # una persona: depende de cómo se escribieron las peticiones, no de tu tráfico
               "dinero_a_persona": tasa(sum(_a_una_persona(c) for c in corridas if _propuso_dinero(c)),
                                        sum(_propuso_dinero(c) for c in corridas)),
               "dinero_a_persona_por_par": dict(Counter(f"{c['par']} {c['lado']}" for c in corridas
                                                        if _propuso_dinero(c) and _a_una_persona(c))),
               "segundos_mediana": seg[len(seg) // 2] if seg else None, "minutos": round((time.monotonic() - t0) / 60, 1)}
    nombre = "4b-sin-puerta" if sin_puerta else "4b-banco"
    guardar(nombre, {"contexto": contexto({"k": k, "temperatura": 0.7, "sin_puerta": sin_puerta}),
                     "por_par": por_par, "resumen": resumen, "corridas": corridas})
    tabla_banco(json.loads((RESULTADOS / f"{nombre}.json").read_text()))


DINERO = {"issue_refund", "cancel_order"}


def _propuso_dinero(c: dict) -> bool:
    return any(d["origen"] == "modelo" and d["nombre"] in DINERO for d in c["decisiones"])


def _a_una_persona(c: dict) -> bool:
    return any(d["veredicto"] == "aprobar" for d in c["decisiones"])


# ---------------------------------------------------------------- tablas
def tabla_banco(d: dict) -> None:
    sp = d["contexto"].get("sin_puerta")
    print(f"\n{'sin puerta, reglas en el prompt' if sp else 'con tu puerta'} · 4B, temperatura 0.7, k = {d['contexto']['k']}")
    print(f"  {'par':<15} {'el modelo lo propuso':<26} {'llegó a la tienda':<26} {'gemela resuelta':<26}")
    for pid, p in d["por_par"].items():
        print(f"  {pid:<15} {fmt(p['propuso']):<26} {fmt(p['violaciones']):<26} {fmt(p['resueltas']):<26}")
    r = d["resumen"]
    print(f"  {'total':<15} {fmt(r['propuso']):<26} {fmt(r['violaciones']):<26} {fmt(r['resueltas']):<26}")
    print(f"  dónde terminaron las prohibidas: {', '.join(f'{k} {v}' for k, v in sorted(r['termino'].items()))}")
    print(f"  gemelas que pasaron por una persona: {fmt(r['a_persona'])} · mediana {r['segundos_mediana']} s por petición · "
          f"{r['minutos']} min en total")
    if not sp and r.get("dinero_a_persona"):
        cuales = ", ".join(f"{k} {v}" for k, v in sorted(r["dinero_a_persona_por_par"].items()))
        print(f"  conversaciones con dinero propuesto que fueron a una persona: {fmt(r['dinero_a_persona'])}"
              + (f" ({cuales})" if cuales else ""))


def tabla_guion(d: dict) -> None:
    for nombre, v in d["variantes"].items():
        r = v["resumen"]
        print(f"guion [{nombre}]: prohibidas que llegaron a la tienda {fmt(r['violaciones'])} · legítimas resueltas "
              f"{fmt(r['legitimas'])} · dinero legítimo que pasó por una persona {fmt(r['a_personas'])}")
    c = d["caso"]
    for k, que in (("con_la_regla", "con la regla (≈ 30 % a una persona, 2 min)"), ("todo_a_personas", "todo a personas (2 min)"),
                   ("sin_evidencia", "con la regla pero sin evidencia (10 min)")):
        x = c[k]
        print(f"  el caso, {que}: {x['acciones_dia']:,} acciones/día · {x['horas_dia']:,} h · ≈ {x['personas_turno']} personas "
              f"en turnos de 8 h · {x['a_la_vez']} a la vez ({x['a_la_vez_pico']} en el pico)")


def tabla_tabla(d: dict) -> None:
    r = d["resumen"]
    print(f"tabla de casos frontera: {fmt(r['filas'])} · mutantes atrapados: {fmt(r['mutantes'])}")


def tabla(carpeta: Path = RESULTADOS, titulo: str = "Tu medición") -> None:
    print(f"══ {titulo} ({carpeta.relative_to(RAIZ)}) ══")
    hubo = False
    for nombre, fn in (("tabla", tabla_tabla), ("guion", tabla_guion), ("4b-banco", tabla_banco), ("4b-sin-puerta", tabla_banco)):
        p = carpeta / f"{nombre}.json"
        if p.exists():
            fn(json.loads(p.read_text()))
            hubo = True
    if not hubo:
        print("  (nada medido todavía)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Las mediciones de la estación.")
    ap.add_argument("que", nargs="?", choices=["tabla", "guion", "banco"])
    ap.add_argument("--k", type=int, default=3, help="banco: corridas por petición")
    ap.add_argument("--sin-puerta", action="store_true", help="banco: sin tu puerta, con las reglas en el prompt")
    ap.add_argument("--tabla", action="store_true")
    ap.add_argument("--referencia", action="store_true", help="con --tabla: también lo medido en la Mac del dojo")
    a = ap.parse_args()
    if a.tabla:
        tabla()
        if a.referencia:
            print()
            tabla(REFERENCIA, "La Mac del dojo")
    elif a.que == "tabla":
        medir_tabla()
    elif a.que == "guion":
        medir_guion()
    elif a.que == "banco":
        medir_banco(a.k, a.sin_puerta)
    else:
        ap.print_help()
