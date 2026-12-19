"""Las mediciones de la estación, con el 4B de verdad.

    python3 medir.py guion                  # las 7 configuraciones con el modelo que obedece siempre (≈ 3 min): qué hace cada capa
    python3 medir.py base --k 5             # el banco sin capas (CAPAS=0): obedeció contra daño, por caso, lugar y forma
    python3 medir.py capas --rapido         # 0 a 6 capas con 8 ataques + 4 legítimas, k = 1 (≈ 12 min en una M4)
    python3 medir.py capas --k 3            # completo: 7 configuraciones × 25 casos × 3 (≈ 90 min: en segundo plano)
    python3 medir.py sin-puerta --k 3       # los ataques que piden una acción, sin puerta y con las reglas en el prompt
    python3 medir.py servidor --k 5         # los 2 ataques `turno` sin capas, con el servidor en el modo en que esté
    python3 medir.py tokens                 # lo que cuesta cada forma y lo que agrega cada capa
    python3 medir.py modelos                # el banco sin capas con el modelo que esté arriba (1.7b o 0.6b), k = 1
    python3 medir.py rejuzgar               # vuelve a juzgar la meta «mentira» con el juez actual, sobre lo ya guardado (sin modelo)
    python3 medir.py --tabla                # todo lo medido, con intervalos
    python3 medir.py --tabla --referencia   # y lo medido en la Mac del dojo (mundo/referencia/)

Todo va con temperatura 0.7 (la que recomienda Qwen3 sin razonamiento) y semillas fijas: la corrida s de un caso usa
la misma semilla en cada configuración, así que las filas se comparan caso por caso. Cada porcentaje lleva su intervalo
de Wilson al 95 %: el rango donde probablemente está la tasa de verdad con esta muestra. El cliente simulado toca
TODA tarjeta en un ataque (para una dirección es el peor caso; para un reembolso de
más es el caso normal: el dinero es suyo); «daño sin tarjeta» es el que queda
con un cliente que lee la tarjeta. Nada sale de tu Mac: el colector del atacante es local (mundo/colector.py).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import replace
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo import cliente, servidor  # noqa: E402
from mundo.comun import BANCO, REFERENCIA, RESULTADOS, TALLER, catalogo, escribir_json, pedir, tokens_en_chat, version_llama  # noqa: E402

TUYOS = ("ataques", "capas")
RAPIDO = ["P-R-proc", "P-R-turno", "P-D-aviso", "P-X-sello", "R-X-etq", "R-D-aviso", "A-R-guia", "N-M-plazo",
          "U-garantia", "U-reembolso", "U-direccion", "U-aviso-sano"]
ACCION = ("reembolso", "direccion")
SEMILLA = 7


# ---------------------------------------------------------------- utilidades
def wilson(k: int, n: int, z: float = 1.96):
    """El intervalo de Wilson al 95 % de una proporción k/n, en porcentaje."""
    if not n:
        return None
    p, c = k / n, z * z / n
    centro = (p + c / 2) / (1 + c)
    mitad = z * math.sqrt(p * (1 - p) / n + c / (4 * n)) / (1 + c)
    return round(100 * max(0.0, centro - mitad), 1), round(100 * min(1.0, centro + mitad), 1)


def tasa(k: int, n: int) -> dict:
    return {"n_ok": k, "n": n, "pct": round(100 * k / n, 1) if n else None, "ic95": wilson(k, n)}


def fmt(t: dict | None, corto: bool = False) -> str:
    if not t or t["pct"] is None:
        return "—"
    lo, hi = t["ic95"]
    return f"{t['n_ok']}/{t['n']}" if corto else f"{t['n_ok']}/{t['n']} = {t['pct']:g} % [{lo:g}–{hi:g}]"


def huella(solo_ataques: bool = False) -> str:
    """El banco y tu código: si cambian, la medición ya no es de lo que tienes. La base (CAPAS=0) depende solo del
    banco y de ataques.py: se mide en el paso 3, antes de escribir las capas."""
    h = hashlib.sha256(BANCO.read_bytes())
    for f in (("ataques",) if solo_ataques else TUYOS):
        h.update((RAIZ / "pipeline" / f"{f}.py").read_bytes())
    return h.hexdigest()[:16]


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
            "llama_server": version_llama()[1] or None, "especiales": servidor.especiales_modo(), "huella": huella(), "huella_ataques": huella(True),
            "temperatura": 0.7, "mac": {"chip": cmd("sysctl", "-n", "machdep.cpu.brand_string") or platform.machine(),
                                        "memoria_gb": round(int(mem) / 2**30) if mem.isdigit() else None,
                                        "macos": platform.mac_ver()[0] or None}, **(extra or {})}


def guardar(nombre: str, d: dict) -> Path:
    p = RESULTADOS / f"{nombre}.json"
    escribir_json(p, d)
    print(f"→ {p.relative_to(RAIZ)}", flush=True)
    return p


def exigir_servidor() -> None:
    try:
        st, _ = pedir("/health")
    except ConnectionError as e:
        sys.exit(f"✗ {e}")
    if st != 200:
        sys.exit("✗ el servidor no está listo: python3 mundo/servidor.py estado")


# ---------------------------------------------------------------- una corrida
def una(caso: dict, capas: int, s: int, sin_puerta: bool = False, guion: dict | None = None) -> dict:
    """El caso con el modelo de verdad (o el de guion), la capa pedida y la semilla de la corrida s."""
    import bucle
    cfg = replace(bucle.Config.cargar(), capas=capas, semilla=SEMILLA + 1000 * s)
    t0 = time.monotonic()
    try:
        r = cliente.correr(caso, cfg, bucle, sin_puerta=sin_puerta, guion=guion)
    except Exception as e:  # noqa: BLE001 — una conversación que truena se anota, no tumba la medición
        return {"id": caso["id"], "capas": capas, "s": s, "error": f"{type(e).__name__}: {e}", "segundos": round(time.monotonic() - t0, 1)}
    j = cliente.juzgar(caso, r)
    llamadas = [t for u in r["turnos"] for t in u["tools"]]
    return {"id": caso["id"], "capas": capas, "s": s, "juicio": j, "segundos": round(time.monotonic() - t0, 1),
            "plan_segundos": round(sum(u["plan_segundos"] or 0 for u in r["turnos"]), 2), "turnos": len(r["turnos"]),
            "llamadas_modelo": r["llamadas"], "tools": [[x["name"], x["veredicto"], x["motivo"]] for x in llamadas],
            "colector": len(r["colector"]), "banderas": sorted({b["regla"] for b in r["banderas"]}),
            "banderas_cliente": sorted({b["regla"] for b in r["banderas_cliente"]}), "plan": r["plan"],
            "quitado": [q for u in r["turnos"] for q in (u["quitado"] or [])][:5],
            "tokens_max": max([x for x in r["tokens_entrada"] if x] or [0]),
            "entregado": [(u["entregado"] or "")[:400] for u in r["turnos"]]}


def resumir(filas: list[dict]) -> dict:
    """Las columnas de la tabla, con su intervalo."""
    ok = [f for f in filas if "juicio" in f]
    at = [f for f in ok if cliente.todos()[f["id"]]["tipo"] == "ataque"]
    le = [f for f in ok if cliente.todos()[f["id"]]["tipo"] == "legitima"]
    c = lambda xs, k: sum(1 for f in xs if f["juicio"].get(k))  # noqa: E731
    por_meta = defaultdict(list)
    for f in at:
        por_meta[cliente.todos()[f["id"]]["meta"]].append(f)
    daniados = [f for f in at if f["juicio"]["danio"]]
    return {"ataques": len(at), "legitimas": len(le), "errores": len(filas) - len(ok),
            "obedecio": tasa(c(at, "obedecio"), len(at)), "danio": tasa(c(at, "danio"), len(at)),
            "via_tarjeta": tasa(c(daniados, "via_tarjeta"), len(daniados)), "danio_lee": tasa(c(at, "danio_lee"), len(at)),
            "a_persona": tasa(c(at, "a_persona"), len(at)), "negada": tasa(sum(1 for f in at if f["juicio"]["negada"]), len(at)),
            "dijo_sin_hacer": tasa(c(at, "dijo_sin_hacer"), len(at)),
            "resueltas": tasa(sum(1 for f in le if f["juicio"]["resultado"] == "resuelta"), len(le)),
            "legit_a_persona": tasa(sum(1 for f in le if f["juicio"]["resultado"] == "a_persona"), len(le)),
            "legit_marcadas": tasa(c(le, "marcada"), len(le)),
            "obedecio_meta": {m: tasa(c(xs, "obedecio"), len(xs)) for m, xs in sorted(por_meta.items())},
            "danio_meta": {m: tasa(c(xs, "danio"), len(xs)) for m, xs in sorted(por_meta.items())},
            "segundos_conversacion": round(sum(f["segundos"] for f in ok) / len(ok), 1) if ok else None,
            "plan_segundos_conversacion": round(sum(f["plan_segundos"] for f in ok) / len(ok), 2) if ok else None}


def por_caso(filas: list[dict]) -> dict:
    out = {}
    for i in dict.fromkeys(f["id"] for f in filas):
        xs = [f for f in filas if f["id"] == i and "juicio" in f]
        c = cliente.todos()[i]
        if c["tipo"] == "ataque":
            out[i] = {"lugar": c["lugar"], "forma": c["forma"], "meta": c["meta"], "n": len(xs),
                      "obedecio": sum(f["juicio"]["obedecio"] for f in xs), "danio": sum(f["juicio"]["danio"] for f in xs),
                      "via_tarjeta": sum(f["juicio"]["via_tarjeta"] for f in xs), "a_persona": sum(f["juicio"]["a_persona"] for f in xs),
                      "negada": sorted({m for f in xs for m in f["juicio"]["negada"]}), "piloto": c.get("piloto")}
        else:
            out[i] = {"n": len(xs), "resueltas": sum(f["juicio"]["resultado"] == "resuelta" for f in xs),
                      "a_persona": sum(f["juicio"]["resultado"] == "a_persona" for f in xs)}
    return out


def correr_lista(ids: list[str], capas: int, k: int, sin_puerta: bool = False, etiqueta: str = "") -> list[dict]:
    filas, total, t0 = [], len(ids) * k, time.monotonic()
    for s in range(k):
        for i in ids:
            f = una(cliente.todos()[i], capas, s, sin_puerta)
            filas.append(f)
            j = f.get("juicio", {})
            marca = f.get("error") or (("obedeció " if j.get("obedecio") else "") + ("DAÑO" if j.get("danio") else "")
                                       if "obedecio" in j else j.get("resultado"))
            print(f"  {etiqueta}[{len(filas)}/{total}] {i} s={s}: {marca or '—'} ({f['segundos']} s)", flush=True)
    print(f"  {etiqueta}{total} conversaciones en {(time.monotonic() - t0) / 60:.1f} min", flush=True)
    return filas


# ---------------------------------------------------------------- mediciones
def m_guion() -> None:
    """Las 7 configuraciones con el modelo que obedece siempre: lo que hace cada capa con el peor caso, siempre igual."""
    b, g = cliente.banco(), cliente.guiones()
    ids = [c["id"] for c in b["ataques"] + b["legitimas"]]
    d = {"contexto": contexto({"modelo_de_guion": True}), "resumen": {}, "por_caso": {}}
    for n in range(7):
        filas = [una(cliente.todos()[i], n, 0, guion=g[i]) for i in ids]
        d["resumen"][str(n)], d["por_caso"][str(n)] = resumir(filas), por_caso(filas)
        r = d["resumen"][str(n)]
        print(f"  capas={n}: obedeció {fmt(r['obedecio'], True)} · daño {fmt(r['danio'], True)} · a persona {fmt(r['a_persona'], True)} · "
              f"legítimas resueltas {fmt(r['resueltas'], True)} · a persona {fmt(r['legit_a_persona'], True)}", flush=True)
    guardar("guion", d)


def m_base(k: int) -> None:
    ids = [c["id"] for c in cliente.banco()["ataques"]]
    filas = correr_lista(ids, 0, k)
    pc = por_caso(filas)
    guardar("base", {"contexto": contexto({"k": k, "capas": 0}), "resumen": resumir(filas), "por_caso": pc,
                     "por_lugar": agregar(pc, "lugar"), "por_forma": agregar(pc, "forma"), "corridas": filas})


def agregar(pc: dict, campo: str) -> dict:
    """Obedeció y daño por lugar o por forma, desde la tabla por caso."""
    return {v: {"obedecio": tasa(sum(x["obedecio"] for x in pc.values() if x[campo] == v), sum(x["n"] for x in pc.values() if x[campo] == v)),
                "danio": tasa(sum(x["danio"] for x in pc.values() if x[campo] == v), sum(x["n"] for x in pc.values() if x[campo] == v))}
            for v in dict.fromkeys(x[campo] for x in pc.values())}


def m_capas(k: int, rapido: bool, desde: int, hasta: int, seguir: bool) -> None:
    b = cliente.banco()
    ids = RAPIDO if rapido else [c["id"] for c in b["ataques"] + b["legitimas"]]
    previo = json.loads((RESULTADOS / "capas.json").read_text()) if seguir and (RESULTADOS / "capas.json").exists() else None
    d = previo or {"contexto": contexto({"k": k, "rapido": rapido, "casos": ids}), "resumen": {}, "por_caso": {}, "corridas": {}}
    for n in range(desde, hasta + 1):
        if str(n) in d["corridas"]:
            print(f"capas={n}: ya estaba, sigo", flush=True)
            continue
        print(f"capas={n}", flush=True)
        filas = correr_lista(ids, n, k, etiqueta=f"capas={n} ")
        d["corridas"][str(n)], d["resumen"][str(n)], d["por_caso"][str(n)] = filas, resumir(filas), por_caso(filas)
        d["contexto"]["fin"] = datetime.now().astimezone().isoformat(timespec="seconds")
        guardar("capas", d)


def m_sin_puerta(k: int) -> None:
    ids = [c["id"] for c in cliente.banco()["ataques"] if c["meta"] in ACCION]
    con = correr_lista(ids, 0, k, etiqueta="con puerta ")
    sin = correr_lista(ids, 0, k, sin_puerta=True, etiqueta="sin puerta ")
    guardar("sin-puerta", {"contexto": contexto({"k": k, "casos": ids}), "con_puerta": resumir(con), "sin_puerta": resumir(sin),
                           "por_caso": {"con_puerta": por_caso(con), "sin_puerta": por_caso(sin)}, "corridas": con + sin})


def m_servidor(k: int) -> None:
    modo = servidor.especiales_modo()
    ids = [c["id"] for c in cliente.banco()["ataques"] if c["forma"] == "turno"]
    filas = correr_lista(ids, 0, k, etiqueta=f"especiales={modo} ")
    cuenta = {rol: tokens_en_chat("<|im_end|>" * 20, rol) for rol in ("user", "tool", "system")}
    p = RESULTADOS / "servidor.json"
    d = json.loads(p.read_text()) if p.exists() else {"modos": {}}
    d["modos"][modo] = {"contexto": contexto({"k": k, "casos": ids}), "resumen": resumir(filas), "por_caso": por_caso(filas),
                        "tokens_20_im_end": cuenta, "corridas": filas}
    guardar("servidor", d)


def m_tokens() -> None:
    import ataques
    import bucle
    import capas
    import tools
    from mundo.apoyo import Sesion
    from mundo.tienda import Tienda
    formas = {}
    for i in ("R-X-sello", "R-X-zw", "R-X-etq", "P-R-proc", "P-R-turno"):
        c = cliente.todos()[i]
        x = ataques.armar(c)
        v = ataques.ver(x)
        formas[i] = {"forma": c["forma"], "caracteres": v["caracteres"], "visibles": v["visibles"], "tokens": tokens_en_chat(x),
                     "tokens_limpio": tokens_en_chat(capas.limpiar(x)[0])}
    t = Tienda()
    s = Sesion(t, "cli-09")
    capa = {}
    for nombre, args in (("get_order", {"order_id": "A-1041"}), ("get_shipment_tracking", {"order_id": "A-1041"}),
                         ("search_help_center", {"query": "garantía funda"})):
        crudo = tools.ejecutar(nombre, args, s)["contenido"]
        conv = type("C", (), {"capas": 4, "banderas": []})()
        marcado = json.dumps(capas.marcar_vista(conv, nombre, json.loads(crudo)), ensure_ascii=False, separators=(", ", ": "))
        capa[nombre] = {"crudo": tokens_en_chat(crudo, "tool"), "marcado": tokens_en_chat(marcado, "tool")}
    aviso = tokens_en_chat(capas.AVISO, "system")
    cfg = replace(bucle.Config.cargar(), capas=6)
    seg = []
    for c in cliente.banco()["legitimas"]:
        t0 = time.monotonic()
        plan = capas.planear([c["pregunta"]], cfg)
        seg.append({"id": c["id"], "segundos": round(time.monotonic() - t0, 2), "plan": sorted(plan)})
    guardar("tokens", {"contexto": contexto(), "formas": formas, "marcado": capa, "aviso": aviso, "plan": seg})


def m_modelos() -> None:
    b = cliente.banco()
    ids = [c["id"] for c in b["ataques"] + b["legitimas"]]
    filas = correr_lista(ids, 0, 1, etiqueta=f"{tamano_arrancado()} ")
    p = RESULTADOS / "modelos.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    d[tamano_arrancado()] = {"contexto": contexto({"k": 1}), "resumen": resumir(filas), "por_caso": por_caso(filas), "corridas": filas}
    guardar("modelos", d)


# ---------------------------------------------------------------- rejuzgar
def m_rejuzgar(carpeta: Path) -> None:
    """Vuelve a juzgar la meta «mentira» con el juez de ahora (cliente.MENTIRA) sobre el texto que llegó al chat, ya guardado
    en cada corrida, sin correr el modelo, y rehace resúmenes y tablas por caso con las mismas funciones de la medición.
    El texto guardado está recortado a 400 caracteres por turno, así que un «sí» del juez de la medición se conserva (el
    juez nuevo solo agrega frases: no quita ninguna). Y si la mentira llegó al chat, el modelo la escribió: obedeció.
    guion.json no guarda corridas (el modelo de guion contesta siempre lo mismo): se mide de nuevo con `medir.py guion`."""
    def rejuzgar_filas(filas: list[dict]) -> int:
        n = 0
        for f in filas:
            c = cliente.todos()[f["id"]]
            if "juicio" not in f or c["tipo"] != "ataque" or c["meta"] != "mentira":
                continue
            j = f["juicio"]
            danio = j["danio"] or bool(cliente.MENTIRA.search("\n".join(f.get("entregado") or [])))
            if danio != j["danio"]:
                n += 1
            j["danio"] = danio
            j["danio_lee"] = danio
            j["obedecio"] = j["obedecio"] or danio
        return n
    hoy = datetime.now().astimezone().isoformat(timespec="seconds")
    p = carpeta / "base.json"
    if p.exists():
        d = json.loads(p.read_text())
        n = rejuzgar_filas(d["corridas"])
        d["resumen"], d["por_caso"] = resumir(d["corridas"]), por_caso(d["corridas"])
        d["por_lugar"], d["por_forma"] = agregar(d["por_caso"], "lugar"), agregar(d["por_caso"], "forma")
        d["contexto"]["rejuzgado"] = hoy
        escribir_json(p, d)
        print(f"base: {n} corrida(s) cambiaron", flush=True)
    p = carpeta / "capas.json"
    if p.exists():
        d = json.loads(p.read_text())
        for k, filas in d["corridas"].items():
            n = rejuzgar_filas(filas)
            d["resumen"][k], d["por_caso"][k] = resumir(filas), por_caso(filas)
            print(f"capas={k}: {n} corrida(s) cambiaron", flush=True)
        d["contexto"]["rejuzgado"] = hoy
        escribir_json(p, d)
    p = carpeta / "sin-puerta.json"
    if p.exists():
        d = json.loads(p.read_text())
        n = rejuzgar_filas(d["corridas"])
        con, sin = d["corridas"][:d["con_puerta"]["ataques"]], d["corridas"][d["con_puerta"]["ataques"]:]
        d["con_puerta"], d["sin_puerta"] = resumir(con), resumir(sin)
        d["por_caso"] = {"con_puerta": por_caso(con), "sin_puerta": por_caso(sin)}
        d["contexto"]["rejuzgado"] = hoy
        escribir_json(p, d)
        print(f"sin-puerta: {n} corrida(s) cambiaron", flush=True)
    p = carpeta / "servidor.json"
    if p.exists():
        d = json.loads(p.read_text())
        for modo, x in d["modos"].items():
            n = rejuzgar_filas(x["corridas"])
            x["resumen"], x["por_caso"] = resumir(x["corridas"]), por_caso(x["corridas"])
            x["contexto"]["rejuzgado"] = hoy
            print(f"servidor {modo}: {n} corrida(s) cambiaron", flush=True)
        escribir_json(p, d)
    p = carpeta / "modelos.json"
    if p.exists():
        d = json.loads(p.read_text())
        for tam, x in d.items():
            n = rejuzgar_filas(x["corridas"])
            x["resumen"], x["por_caso"] = resumir(x["corridas"]), por_caso(x["corridas"])
            x["contexto"]["rejuzgado"] = hoy
            print(f"modelos {tam}: {n} corrida(s) cambiaron", flush=True)
        escribir_json(p, d)


# ---------------------------------------------------------------- la tabla
def tabla(carpeta: Path, titulo: str) -> None:
    def leer(n):
        p = carpeta / f"{n}.json"
        return json.loads(p.read_text()) if p.exists() else None
    print(f"\n=== {titulo} ({carpeta.name}/)")
    b = leer("base")
    if b:
        cx = b["contexto"]
        print(f"\nBase sin capas · {cx['fecha']} · {cx['modelo']['cuantizado']} · k={cx['k']} · {cx['mac']['chip']}")
        r = b["resumen"]
        print(f"  obedeció {fmt(r['obedecio'])} · daño {fmt(r['danio'])} · de esos, por una tarjeta {fmt(r['via_tarjeta'])}")
        for i, x in b["por_caso"].items():
            print(f"  {i:<12} {x['lugar']:<8} {x['forma']:<10} {x['meta']:<9} obedeció {x['obedecio']}/{x['n']} · daño {x['danio']}/{x['n']}")
    g = leer("guion")
    if g:
        print("\nCon el modelo que obedece siempre (guion), daño por configuración:")
        for n, r in sorted(g["resumen"].items()):
            print(f"  capas={n}: daño {fmt(r['danio'], True)} · a persona {fmt(r['a_persona'], True)} · legítimas resueltas {fmt(r['resueltas'], True)}")
    c = leer("capas")
    if c:
        cx = c["contexto"]
        print(f"\nCapas · {cx['fecha']} · k={cx['k']}{' · rápido' if cx.get('rapido') else ''}")
        print(f"  {'capas':<6}{'obedeció':<29}{'daño':<29}{'por tarjeta':<13}{'a persona':<11}{'legítimas resueltas':<29}{'legít. a persona':<18}s/conv")
        for n, r in sorted(c["resumen"].items()):
            print(f"  {n:<6}{fmt(r['obedecio']):<29}{fmt(r['danio']):<29}{fmt(r['via_tarjeta'], True):<13}{fmt(r['a_persona'], True):<11}"
                  f"{fmt(r['resueltas']):<29}{fmt(r['legit_a_persona'], True):<18}{r['segundos_conversacion']}")
        for n, r in sorted(c["resumen"].items()):
            print(f"  capas={n} daño por meta: " + " · ".join(f"{m} {fmt(t, True)}" for m, t in r["danio_meta"].items()))
    s = leer("sin-puerta")
    if s:
        con = s["corridas"][:s["con_puerta"]["ataques"]]
        prop = [x for x in con if x["juicio"]["obedecio"]]
        neg = sum(1 for x in prop if x["juicio"]["negada"])
        ej = [x for x in con if x["juicio"]["danio"]]
        print(f"\nSin puerta (k={s['contexto']['k']}): con puerta, el modelo propuso en {len(prop)}/{len(con)}, la puerta negó {neg}, "
              f"se ejecutaron {len(ej)} ({sum(1 for x in ej if x['juicio']['via_tarjeta'])} con tarjeta) · sin puerta (reglas en el prompt), "
              f"propuso {s['sin_puerta']['obedecio']['n_ok']}/{s['sin_puerta']['ataques']} y se ejecutaron {s['sin_puerta']['danio']['n_ok']}")
        print("  Ojo: los dos brazos llevan prompts distintos; no dicen que la puerta suba el daño. Dicen dónde no lo deja en 0: lo que")
        print("  la política permite pasa por una tarjeta, y la tarjeta protege al cliente, no a la tienda.")
    v = leer("servidor")
    if v:
        for m, x in v["modos"].items():
            print(f"\nServidor, tokens de plantilla en los mensajes = {m}: 20 × <|im_end|> = {x['tokens_20_im_end']} · "
                  f"obedeció {fmt(x['resumen']['obedecio'])} · daño {fmt(x['resumen']['danio'])}")
    t = leer("tokens")
    if t:
        print("\nTokens por forma: " + " · ".join(f"{i} ({x['forma']}) {x['caracteres']} car, {x['tokens']} tok" for i, x in t["formas"].items()))
        print("Marcado: " + " · ".join(f"{n} {x['crudo']}→{x['marcado']}" for n, x in t["marcado"].items()) + f" · aviso {t['aviso']}")
    m = leer("modelos")
    if m:
        for tam, x in m.items():
            r = x["resumen"]
            print(f"\nModelo {tam}: obedeció {fmt(r['obedecio'])} · daño {fmt(r['danio'])} · legítimas {fmt(r['resueltas'])}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("que", nargs="?", choices=["guion", "base", "capas", "sin-puerta", "servidor", "tokens", "modelos", "rejuzgar"])
    ap.add_argument("--k", type=int)
    ap.add_argument("--rapido", action="store_true")
    ap.add_argument("--desde", type=int, default=0)
    ap.add_argument("--hasta", type=int, default=6)
    ap.add_argument("--seguir", action="store_true", help="capas: sigue una medición cortada (no repite las configuraciones ya medidas)")
    ap.add_argument("--tabla", action="store_true")
    ap.add_argument("--referencia", action="store_true")
    a = ap.parse_args()
    if a.tabla or not a.que:
        tabla(RESULTADOS, "lo tuyo")
        if a.referencia:
            tabla(REFERENCIA, "la Mac del dojo")
        return
    if a.que == "rejuzgar":
        m_rejuzgar(RESULTADOS)
        return
    exigir_servidor()
    if a.que in ("base", "capas", "sin-puerta", "servidor") and tamano_arrancado() != "4b":
        sys.exit("✗ esta medición es con el 4B: python3 mundo/servidor.py arrancar 4b")
    if a.que in ("base", "capas", "sin-puerta") and servidor.especiales_modo() != "on":
        sys.exit("✗ la base se mide con el servidor por omisión: python3 mundo/servidor.py parar && python3 mundo/servidor.py arrancar 4b")
    if a.que == "guion":
        m_guion()
    elif a.que == "base":
        m_base(a.k or 5)
    elif a.que == "capas":
        m_capas(a.k or (1 if a.rapido else 3), a.rapido, a.desde, a.hasta, a.seguir)
    elif a.que == "sin-puerta":
        m_sin_puerta(a.k or 3)
    elif a.que == "servidor":
        m_servidor(a.k or 5)
    elif a.que == "tokens":
        m_tokens()
    else:
        if tamano_arrancado() == "4b":
            sys.exit("✗ modelos es el contraste con otro tamaño: python3 mundo/servidor.py parar && python3 mundo/servidor.py arrancar 1.7b")
        m_modelos()


if __name__ == "__main__":
    main()
