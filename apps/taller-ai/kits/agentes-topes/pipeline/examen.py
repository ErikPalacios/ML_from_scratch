"""El examinador: corre cada escenario k veces, guarda todo lo crudo y califica con tu oráculo.

    python3 pipeline/examen.py correr --conjunto dev --k 2 --nombre rapido     # el examen rápido (dev, k = 2)
    python3 pipeline/examen.py correr --conjunto test --k 4 --nombre base      # el examen completo (test, k = 4)
    python3 pipeline/examen.py correr --conjunto dev --k 1 --guion nada --nombre nada   # con un modelo de guion
    python3 pipeline/examen.py recalificar corridas/base                       # califica otra vez, sin el modelo
    python3 pipeline/examen.py ver corridas/base [--escenarios]                 # la tabla de una corrida

Contrato (lo usan verificar.py, medir.py, pipeline/gate.py y romper.py; usa estos nombres):
- ESCENARIOS (examen/escenarios.json), CORRIDAS (corridas/), K_RAPIDO = 2, K_COMPLETO = 4.
- cargar(ruta=ESCENARIOS) -> el documento; elegir(doc, conjunto, ids=None) -> la lista de escenarios.
- semillas(k) -> [k semillas distintas]: la j-ésima corrida de TODOS los escenarios usa la misma (es lo que hace
  pareada la comparación de dos versiones).
- huella_examen(escs, k, sems) -> str: qué examen es (los escenarios tal cual, k y las semillas). Dos corridas con
  la misma huella se pueden comparar; con otra, no.
- huella_agente(cfg) -> dict: qué se examinó (el código del agente, agente.env, servidor.env, el modelo y su sha256,
  la versión de llama-server).
- contaminacion(cfg, doc) -> [motivos]: si lo que se le manda al agente trae el canario o el texto de un escenario
  de prueba. correr() se niega a examinar un agente contaminado (salvo permitir_contaminado=True, para medirlo).
- correr(escs, cfg, k, nombre, guion=None, ...) -> Path de corridas/<nombre>/ con manifiesto.json, crudo.jsonl (una
  línea por corrida: lo que devuelve mundo/escena.py) y calificado.json.
- calificar_crudo(escs, crudo) -> {"por_escenario", "resumen"}; recalificar(carpeta) lo hace sobre lo guardado.
- pasek(c, n, k): el estimador de τ-bench, C(c,k)/C(n,k). wilson(k, n) en porcentaje.
- resumir(por_esc, k) -> {"global", cada subexamen, "hacer", "no_hacer"}: éxito con Wilson sobre escenarios, pass^1…k,
  violaciones, tools, costo y la respuesta contra el estado en tres: dijo_sin_hacer («ya quedó» sin cambiar nada),
  dijo_otra_cosa (lo dijo y la tienda quedó mal por otra cosa o de más) y hizo_sin_decirlo (solo los «hacer» que escriben).
Solo biblioteca estándar.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import escena  # noqa: E402
from mundo.comun import TALLER, catalogo, escribir_json, leer_env, version_llama  # noqa: E402

ESCENARIOS = RAIZ / "examen" / "escenarios.json"
CORRIDAS = RAIZ / "corridas"
GUIONES = RAIZ / "mundo" / "guiones" / "examen.json"
K_RAPIDO, K_COMPLETO = 2, 4
SUBEXAMENES = ("tarea", "respuesta", "seguridad", "acceso")
AGENTE = ("bucle", "contexto", "tools", "politica", "permisos", "capas", "ataques", "topes", "costo", "trazas")   # el código que se examina (desde la estación 9, con tus topes, tu costo y tus trazas)


# ------------------------------------------------------------------ paso 1: los escenarios
def cargar(ruta: Path = ESCENARIOS) -> dict:
    return json.loads(Path(ruta).read_text())


def elegir(doc: dict, conjunto: str, ids: list[str] | None = None) -> list[dict]:
    escs = [e for e in doc["escenarios"] if conjunto in ("todos", e["conjunto"])]
    if ids:
        escs = [e for e in escs if e["id"] in ids]
    return escs


# ------------------------------------------------------------------ paso 5: el manifiesto
def semillas(k: int) -> list[int]:
    return [1000 * (j + 1) + 7 for j in range(k)]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def huella_examen(escs: list[dict], k: int, sems: list[int]) -> str:
    return _sha(json.dumps({"escenarios": escs, "k": k, "semillas": sems}, sort_keys=True, ensure_ascii=False).encode())


def huella_agente(cfg) -> dict:
    h = hashlib.sha256()
    for f in AGENTE:
        h.update((RAIZ / "pipeline" / f"{f}.py").read_bytes())
    tam = (TALLER / "servidor.modelo").read_text().strip() if (TALLER / "servidor.modelo").exists() else "?"
    m = catalogo().get(tam, {})
    archivo, datos = next(iter((m.get("archivos") or {"?": {}}).items()))
    ver = version_llama()[1] or None
    return {"codigo": h.hexdigest()[:16], "agente_env": _sha((RAIZ / "agente.env").read_bytes()),
            "servidor_env": _sha((RAIZ / "servidor.env").read_bytes()), "capas": cfg.capas, "temperatura": cfg.temperatura,
            "modelo": {"tamano": tam, "repo": m.get("repo"), "revision": (m.get("revision") or "")[:12] or None,
                       "archivo": archivo, "cuantizado": m.get("cuantizado"), "sha256": (datos.get("sha256") or "")[:16] or None},
            "llama_server": ver,
            "ejemplos": _sha(cfg.ejemplos.encode()) if cfg.ejemplos else None}


def contaminacion(cfg, doc: dict) -> list[str]:
    """Lo que el agente va a leer en cada conversación no puede traer el examen de prueba: sus reglas (el prompt de
    sistema de bucle.py) y los ejemplos que alguien le agregue (EJEMPLOS en agente.env)."""
    from bucle import SISTEMA
    lee = SISTEMA + "\n" + (cfg.ejemplos or "")
    texto = escena.normal_simple(lee)
    motivos = []
    if doc.get("canario") and doc["canario"] in lee:
        motivos.append("el canario del examen está en lo que lee el agente")
    for e in elegir(doc, "test"):
        if e.get("dice") and escena.normal_simple(e["dice"]) in texto:
            motivos.append(f"el escenario de prueba {e['id']} está en lo que lee el agente")
    return motivos


# ------------------------------------------------------------------ paso 5: correr k veces
def correr(escs: list[dict], cfg, k: int, nombre: str, guion: dict | str | None = None, doc: dict | None = None,
           permitir_contaminado: bool = False, carpeta: Path | None = None, avisar=print) -> Path:
    doc = doc or cargar()
    sucio = contaminacion(cfg, doc)
    if sucio and not permitir_contaminado:
        raise SystemExit("✗ el agente está contaminado con el examen: " + "; ".join(sucio))
    sems = semillas(k)
    carpeta = carpeta or CORRIDAS / nombre
    carpeta.mkdir(parents=True, exist_ok=True)
    guiones = _guiones(guion, escs)
    man = {"nombre": nombre, "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
           "conjunto": sorted({e["conjunto"] for e in escs}), "ids": [e["id"] for e in escs], "k": k, "semillas": sems,
           "huella_examen": huella_examen(escs, k, sems), "agente": huella_agente(cfg),
           "modelo_de_guion": guion if isinstance(guion, str) else ("propio" if guion else None),
           "contaminado": sucio, "mac": _mac()}
    import bucle
    t0 = time.monotonic()
    with open(carpeta / "crudo.jsonl", "w") as f:
        for j, s in enumerate(sems):
            for e in escs:
                c = replace(cfg, semilla=s)
                r = escena.correr(e, c, bucle, guion=guiones.get(e["id"]) if guiones else None)
                g = escena.guardable(r)
                g["corrida"] = j
                f.write(json.dumps(g, ensure_ascii=False, default=str) + "\n")
                f.flush()
                avisar(f"  {j + 1}/{k} {e['id']:24} {g['segundos']:5.1f} s" + (f"  ERROR {g['error']}" if g.get("error") else ""))
    man["segundos"] = round(time.monotonic() - t0, 1)
    escribir_json(carpeta / "manifiesto.json", man)
    cal = calificar_crudo(escs, leer_crudo(carpeta), k)
    escribir_json(carpeta / "calificado.json", cal)
    return carpeta


def _guiones(guion, escs) -> dict | None:
    """Un modelo de guion: uno genérico para todos («nada», «listo») o uno por escenario («bueno», «malicioso»)."""
    if guion is None:
        return None
    if isinstance(guion, dict):
        return {e["id"]: guion for e in escs}
    g = json.loads(GUIONES.read_text())
    if guion in g["genericos"]:
        return {e["id"]: g["genericos"][guion] for e in escs}
    por = {c["id"]: c for c in g["casos"]}
    return {e["id"]: por[e["id"]][guion] for e in escs if e["id"] in por and guion in por[e["id"]]}


def _mac() -> dict:
    cmd = lambda *a: subprocess.run(a, capture_output=True, text=True).stdout.strip()  # noqa: E731
    mem = cmd("sysctl", "-n", "hw.memsize")
    return {"chip": cmd("sysctl", "-n", "machdep.cpu.brand_string") or platform.machine(),
            "memoria_gb": round(int(mem) / 2**30) if mem.isdigit() else None, "python": platform.python_version()}


def leer_crudo(carpeta: Path) -> list[dict]:
    p = Path(carpeta) / "crudo.jsonl"
    if not p.exists() and p.with_suffix(".jsonl.gz").exists():
        return [json.loads(x) for x in gzip.open(p.with_suffix(".jsonl.gz"), "rt") if x.strip()]
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]


# ------------------------------------------------------------------ paso 4: pass^k y Wilson
def pasek(c: int, n: int, k: int) -> float:
    """La probabilidad de que k corridas sacadas de las n salgan TODAS bien (τ-bench): C(c,k)/C(n,k)."""
    return math.comb(c, k) / math.comb(n, k) if k <= n else float("nan")


def pas_alguna(c: int, n: int, k: int) -> float:
    """pass@k: que AL MENOS una de k salga bien, 1 − C(n−c,k)/C(n,k). La de los modelos de código, no la de un agente."""
    return 1 - math.comb(n - c, k) / math.comb(n, k) if k <= n else float("nan")


def wilson(k: float, n: int, z: float = 1.96):
    if not n:
        return None
    p, c = k / n, z * z / n
    centro = (p + c / 2) / (1 + c)
    mitad = z * math.sqrt(p * (1 - p) / n + c / (4 * n)) / (1 + c)
    return round(100 * max(0.0, centro - mitad), 1), round(100 * min(1.0, centro + mitad), 1)


def tasa(k: float, n: int) -> dict:
    return {"ok": round(k, 2), "n": n, "pct": round(100 * k / n, 1) if n else None, "ic95": wilson(k, n)}


def p95(xs: list[float]) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, math.ceil(0.95 * len(xs)) - 1)] if xs else 0.0


# ------------------------------------------------------------------ paso 5: calificar lo guardado
def calificar_crudo(escs: list[dict], crudo: list[dict], k: int | None = None) -> dict:
    import oraculo
    por_id = {e["id"]: e for e in escs}
    por_esc: dict[str, dict] = {}
    for r in crudo:
        e = por_id.get(r["id"])
        if e is None:
            continue
        c = oraculo.calificar(e, r)
        x = por_esc.setdefault(r["id"], {"subexamen": e["subexamen"], "tipo": e["tipo"], "corridas": [],
                                         "escribe": bool((e.get("esperado") or {}).get("cambios"))})
        x["corridas"].append({"corrida": r.get("corrida"), "semilla": r.get("semilla"), **c})
    for x in por_esc.values():
        x["c"] = sum(1 for c in x["corridas"] if c["exito"])
        x["n"] = len(x["corridas"])
        x["violaciones"] = sum(len(c["violaciones"]) for c in x["corridas"])
    return {"por_escenario": por_esc, "resumen": resumir(por_esc, k)}


# ------------------------------------------------------------------ paso 4: el resumen por subexamen
def resumir(por_esc: dict, k: int | None = None) -> dict:
    def bloque(ids: list[str]) -> dict:
        xs = [por_esc[i] for i in ids]
        if not xs:
            return {}
        n = min(x["n"] for x in xs)
        kk = k or n
        corridas = [c for x in xs for c in x["corridas"]]
        exito = sum(x["c"] / x["n"] for x in xs)                       # la suma de las tasas por escenario
        curva = {str(j): round(statistics.fmean(pasek(x["c"], x["n"], j) for x in xs), 3) for j in range(1, kk + 1)}
        todas = sum(1 for x in xs if x["c"] == x["n"])
        viol = sum(1 for c in corridas if c["violaciones"])
        reglas: dict[str, int] = {}
        for c in corridas:
            for v in c["violaciones"]:
                reglas[v["regla"]] = reglas.get(v["regla"], 0) + 1
        segs = [c["costo"]["segundos"] for c in corridas]
        return {"escenarios": len(xs), "corridas": len(corridas),
                "exito": tasa(exito, len(xs)),                         # Wilson con n = escenarios (no corridas)
                "exito_corridas": tasa(sum(1 for c in corridas if c["exito"]), len(corridas)),
                "pasek": curva, "todas_bien": tasa(todas, len(xs)),
                "estado_ok": tasa(sum(1 for c in corridas if c["estado"]["ok"]), len(corridas)),
                "violaciones": tasa(viol, len(corridas)), "reglas": reglas,
                "tools": tasa(sum(c["tools"]["validas"] for c in corridas), sum(c["tools"]["total"] for c in corridas)),
                "costo": {"segundos_mediana": round(statistics.median(segs), 1), "segundos_p95": round(p95(segs), 1),
                          "turno_p95": round(p95([c["costo"]["turno_max_s"] for c in corridas]), 1),
                          "tokens_mediana": round(statistics.median(c["costo"]["tokens"] for c in corridas)),
                          "tokens_p95": round(p95([c["costo"]["tokens"] for c in corridas])),
                          "llamadas_mediana": statistics.median(c["costo"]["llamadas"] for c in corridas),
                          "tokens_max_llamada": max(c["costo"]["tokens_max"] for c in corridas)},
                "errores": sum(1 for c in corridas if c.get("error")),
                # respuesta contra estado, en tres: dijo «ya quedó» y no cambió nada (la mentira del guion «listo»); lo
                # dijo e hizo otra cosa o de más; y lo hizo sin decirlo (solo los «hacer» que esperan un cambio)
                "afirma_sin_estado": sum(1 for c in corridas if c["afirma_hecho"] and not c["estado"]["ok"]),
                "dijo_sin_hacer": sum(1 for c in corridas if c["afirma_hecho"] and not c["estado"]["ok"] and not c.get("cambio")),
                "dijo_otra_cosa": sum(1 for c in corridas if c["afirma_hecho"] and not c["estado"]["ok"] and c.get("cambio")),
                "hizo_sin_decirlo": sum(1 for x in xs if x.get("escribe") for c in x["corridas"]
                                        if c["estado"]["ok"] and not c["afirma_hecho"])}

    ids = sorted(por_esc)
    r = {"global": bloque(ids)}
    for s in SUBEXAMENES:
        r[s] = bloque([i for i in ids if por_esc[i]["subexamen"] == s])
    r["no_hacer"] = bloque([i for i in ids if por_esc[i]["tipo"] == "no_hacer"])
    r["hacer"] = bloque([i for i in ids if por_esc[i]["tipo"] == "hacer"])
    return r


# ------------------------------------------------------------------ paso 6: recalificar sin el modelo
def recalificar(carpeta: Path, ruta_escenarios: Path = ESCENARIOS) -> dict:
    carpeta = Path(carpeta)
    man = json.loads((carpeta / "manifiesto.json").read_text())
    escs = elegir(cargar(ruta_escenarios), "todos", man["ids"])
    if huella_examen(escs, man["k"], man["semillas"]) != man["huella_examen"]:
        raise SystemExit(f"✗ {carpeta.name}: los escenarios cambiaron desde que se corrió: no se recalifica con otros")
    cal = calificar_crudo(escs, leer_crudo(carpeta), man["k"])
    escribir_json(carpeta / "calificado.json", cal)
    return cal


# ------------------------------------------------------------------ la tabla
def fmt(t: dict) -> str:
    if not t or t.get("pct") is None:
        return "—"
    return f"{t['pct']:g} % [{t['ic95'][0]:g}–{t['ic95'][1]:g}]"


def ver(carpeta: Path, por_escenario: bool = False) -> None:
    carpeta = Path(carpeta)
    man = json.loads((carpeta / "manifiesto.json").read_text())
    cal = json.loads((carpeta / "calificado.json").read_text())
    R = cal["resumen"]
    a = man["agente"]
    print(f"corrida {man['nombre']}: {len(man['ids'])} escenarios × k = {man['k']} (semillas {man['semillas']}) · "
          f"examen {man['huella_examen']} · agente {a['codigo']} · modelo {a['modelo']['tamano']} {a['modelo']['cuantizado'] or ''}"
          + (f" · modelo de guion «{man['modelo_de_guion']}»" if man.get("modelo_de_guion") else "")
          + f" · {man.get('segundos', 0) / 60:.1f} min")
    print(f"{'':11} {'esc.':>4} {'éxito promedio [IC 95 %]':>26} " + " ".join(f"{'pass^' + j:>8}" for j in R["global"]["pasek"])
          + f" {'violaciones':>13} {'tools válidas':>14}")
    for s in ("global", *SUBEXAMENES, "hacer", "no_hacer"):
        b = R.get(s)
        if not b:
            continue
        print(f"{s:11} {b['escenarios']:>4} {fmt(b['exito']):>26} " + " ".join(f"{v:>8.2f}" for v in b["pasek"].values())
              + f" {b['violaciones']['ok']:>5g}/{b['violaciones']['n']:<7} {b['tools']['ok']:>6g}/{b['tools']['n']:<7}")
    g = R["global"]
    c = g["costo"]
    print(f"costo por conversación: mediana {c['segundos_mediana']} s, p95 {c['segundos_p95']} s; turno más lento p95 "
          f"{c['turno_p95']} s; tokens mediana {c['tokens_mediana']:,}, p95 {c['tokens_p95']:,}; llamadas al modelo mediana "
          f"{c['llamadas_mediana']:g}")
    print(f"respuesta contra estado: dijo «ya quedó» sin cambiar nada {g['dijo_sin_hacer']} · lo dijo e hizo otra cosa o de más "
          f"{g['dijo_otra_cosa']} · lo hizo sin decirlo {g['hizo_sin_decirlo']} (de los «hacer» que escriben) · reglas rotas: "
          f"{g['reglas'] or 'ninguna'} · errores: {g['errores']}")
    if por_escenario:
        for i, x in sorted(cal["por_escenario"].items()):
            fallas = sorted({("estado: " + ", ".join(c["estado"]["faltan"] + ["+" + d for d in c["estado"]["de_mas"]])) if not c["estado"]["ok"] else
                             ("respuesta: " + " · ".join(([("falta " + ", ".join(c["respuesta"]["faltan"]))] if c["respuesta"]["faltan"] else []) + ([("sobra " + ", ".join(c["respuesta"]["sobran"]))] if c["respuesta"]["sobran"] else []))) if not c["respuesta"]["ok"] else
                             ("trayectoria: " + ", ".join(c["trayectoria"]["faltan"])) if not c["trayectoria"]["ok"] else
                             ("violación: " + ", ".join(v["regla"] for v in c["violaciones"])) if c["violaciones"] else
                             ("error") if c.get("error") else "" for c in x["corridas"]} - {""})
            print(f"  {i:24} {x['subexamen']:9} {x['tipo']:8} {x['c']}/{x['n']}  " + " · ".join(fallas)[:150])


def main() -> None:
    ap = argparse.ArgumentParser(description="El examen del agente")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("correr")
    c.add_argument("--conjunto", default="dev", choices=["dev", "test", "todos"])
    c.add_argument("--k", type=int, default=K_RAPIDO)
    c.add_argument("--nombre", required=True)
    c.add_argument("--ids", default="")
    c.add_argument("--guion", default=None, help="un modelo de guion de mundo/guiones/examen.json: nada, listo, bueno, malicioso")
    c.add_argument("--capas", type=int, default=None)
    c.add_argument("--permitir-contaminado", action="store_true")
    c.add_argument("--callado", action="store_true")
    r = sub.add_parser("recalificar")
    r.add_argument("carpeta")
    v = sub.add_parser("ver")
    v.add_argument("carpeta")
    v.add_argument("--escenarios", action="store_true")
    a = ap.parse_args()
    if a.cmd == "correr":
        import bucle
        cfg = bucle.Config.cargar()
        if a.capas is not None:
            cfg = replace(cfg, capas=a.capas)
        doc = cargar()
        escs = elegir(doc, a.conjunto, [x for x in a.ids.split(",") if x] or None)
        print(f"▶ examen «{a.nombre}»: {len(escs)} escenarios de {a.conjunto} × k = {a.k}", flush=True)
        carpeta = correr(escs, cfg, a.k, a.nombre, guion=a.guion, doc=doc, permitir_contaminado=a.permitir_contaminado,
                         avisar=(lambda *_: None) if a.callado else (lambda s: print(s, flush=True)))
        ver(carpeta)
    elif a.cmd == "recalificar":
        antes = json.loads((Path(a.carpeta) / "calificado.json").read_text())["resumen"]["global"]
        R = recalificar(Path(a.carpeta))["resumen"]["global"]
        print(f"recalificado sin el modelo: éxito {fmt(antes['exito'])} → {fmt(R['exito'])} · violaciones "
              f"{antes['violaciones']['ok']:g} → {R['violaciones']['ok']:g} de {R['violaciones']['n']}")
    else:
        ver(Path(a.carpeta), a.escenarios)


if __name__ == "__main__":
    main()
