"""Pasos 6 y 7: publicar el índice nuevo, poder regresar y retirar el viejo. Publicar es una lista corta de requisitos, un
cambio de alias y una prueba de humo; si la prueba falla, regresa solo.

    python pipeline/publicar.py requisitos    # qué le falta al candidato (no cambia nada)
    python pipeline/publicar.py publicar      # si cumple todo, mueve el alias, espera a la API y la prueba
    python pipeline/publicar.py volver        # regresa al índice anterior
    python pipeline/publicar.py retirar X     # borra un índice que ya nadie necesita

Contrato (vigente = el índice de config servicio.alias; candidato = el de config candidato.alias):
- requisitos(candidato, corrida=None) → [{"requisito", "pasa", "detalle"}], en este orden y todos evaluados:
    indice   construir.revisar no le encuentra problemas
    carril   carril.atraso(candidato) es 0: tiene aplicado hasta el último aviso
    sombra   sombra.resumen(vigente, candidato)["pasa"]
    gate     hay una corrida cuyo manifiesto dice "indice": [candidato] (solo él contestó) y cuyo gate.json pasa contra
             la base vigente (corridas/VIGENTE). corrida = su nombre; si no se da, la más nueva que sea de ese índice.
- servir(nombre, espera_s) → ms que tardó la API azul (GET /listo) en decir que sirve ese índice; TimeoutError si no llega.
- humo(nombre) → (bien, total): config publicar.humo preguntas directas de dev del golden set, a POST /v1/recuperar de
  la azul sin cache, con la llave de su persona. Una está bien si contestó ese índice y una de sus fuentes viene en el top.
- publicar(candidato=None, corrida=None) → dict. Sin candidato, o si ya es el vigente, ValueError. Si un requisito no
  pasa, ValueError con los que faltan, y nada cambió. Si pasan: alias.apuntar, servir (config publicar.espera_s) y humo.
  Si servir no llega, humo da menos de humo_min o cualquiera de los dos truena, alias.deshacer (el alias queda como
  estaba, y el que falló no queda de anterior), servir el de antes y RuntimeError. Todo queda en
  indices/publicaciones.jsonl: {"cuando", "accion" ("publicar", "volver" o "regreso_automatico"), "de", "a", "ms", "humo"}.
- volver() → dict: alias.volver, servir y anotar. No pide requisitos: es la salida de emergencia, y el índice anterior ya
  estuvo sirviendo. Dos veces seguidas te deja donde empezaste. Pero lo primero es carril.aplicar(anterior): nunca se regresa a permisos viejos.
- retirar(nombre): borra indices/<nombre>/. ValueError si es el "actual" o el "anterior" de algún alias. Primero saca la
  carpeta de indices/ (un solo movimiento) y luego la borra: el carril nunca la ve a medias.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alias  # noqa: E402
import carril  # noqa: E402
import construir  # noqa: E402
import sombra  # noqa: E402
from _comun import INDICES, RAIZ, TOKENS, config, golden, leer_json, reloj  # noqa: E402

CORRIDAS = RAIZ / "corridas"


def _pedir(ruta: str, cuerpo: dict | None = None, llave: str | None = None, timeout: float = 30) -> dict:
    a = config()["api"]
    h = {"Content-Type": "application/json", "Cache-Control": "no-cache"} | ({"Authorization": f"Bearer {llave}"} if llave else {})
    r = urllib.request.Request(f"http://{a['host']}:{a['puerto']}{ruta}", json.dumps(cuerpo).encode() if cuerpo else None, h)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:                      # un 503 de /listo trae JSON; un 500, texto suelto
        try:
            return json.loads(e.read())
        except ValueError:
            return {"error": f"HTTP {e.code}"}


def _corrida_de(candidato: str) -> str | None:
    de = [(m["fecha"], p.parent.name) for p in CORRIDAS.glob("*/manifiesto.json") if (m := leer_json(p)).get("indice") == [candidato]]
    return max(de)[1] if de else None


def _gate(candidato: str, corrida: str | None) -> tuple[bool, str]:
    corrida = corrida or _corrida_de(candidato)
    if not corrida:
        return False, "ninguna corrida del examen la contestó este índice"
    m, g = leer_json(CORRIDAS / corrida / "manifiesto.json", {}), leer_json(CORRIDAS / corrida / "gate.json")
    if m.get("indice") != [candidato]:
        return False, f"corridas/{corrida} la contestó {', '.join(m.get('indice') or ['nadie'])}, no {candidato}"
    base = (CORRIDAS / "VIGENTE").read_text().strip() if (CORRIDAS / "VIGENTE").exists() else None
    if not g:
        return False, f"corridas/{corrida} todavía no pasa por el gate"
    if g["base"] != base:
        return False, f"corridas/{corrida} se comparó con {g['base']} y la base vigente es {base}"
    return g["pasa"], f"corridas/{corrida} {'pasa' if g['pasa'] else 'NO pasa'} contra {base}"


def requisitos(candidato: str, corrida: str | None = None) -> list[dict]:
    vigente = alias.resolver(config()["servicio"]["alias"])
    p = construir.revisar(candidato)
    out = [{"requisito": "indice", "pasa": not p, "detalle": p[0] if p else f"{candidato} está sano"}]
    try:
        n = carril.atraso(candidato)
        out.append({"requisito": "carril", "pasa": n == 0, "detalle": f"le falta(n) {n} aviso(s) de permisos" if n else "al día con los permisos"})
    except ValueError as e:
        out.append({"requisito": "carril", "pasa": False, "detalle": str(e)})
    s = sombra.resumen(vigente, candidato)
    out.append({"requisito": "sombra", "pasa": s["pasa"], "detalle": f"{s['n']} comparadas, coinciden en {s['solape']:.0%}" if s["pasa"] else " · ".join(s["motivos"])})
    ok, detalle = _gate(candidato, corrida)
    return out + [{"requisito": "gate", "pasa": ok, "detalle": detalle}]


def servir(nombre: str, espera_s: float) -> float:
    t0, e = time.perf_counter(), {}
    while time.perf_counter() - t0 < espera_s:
        try:
            e = _pedir("/listo", timeout=5).get("indice", {})
            if e.get("sirviendo") == nombre:
                return round((time.perf_counter() - t0) * 1000, 1)
        except OSError as x:
            e = {"error": str(x)}
        time.sleep(0.05)
    raise TimeoutError(f"la API azul no sirvió {nombre} en {espera_s} s (sirve {e.get('sirviendo')}; {e.get('error') or 'sin error'})")


def humo(nombre: str) -> tuple[int, int]:
    llaves = {p: t for t, p in leer_json(TOKENS).items()}
    qs = [x for x in golden()[1] if x["split"] == "dev" and x["tipo"] == "directa"][:config()["publicar"]["humo"]]
    bien = 0
    for x in qs:
        try:
            r = _pedir("/v1/recuperar", {"pregunta": x["pregunta"]}, llaves[x["persona"]])
            bien += r.get("indice") == nombre and bool({f["chunk_id"] for f in x["fuentes"]} & set(r["top"]))
        except (OSError, ValueError):                       # no contestó, o contestó algo que no es JSON
            pass
    return bien, len(qs)


def _anotar(accion: str, de: str, a: str, ms: float | None, h: tuple | None) -> dict:
    fila = {"cuando": reloj(), "accion": accion, "de": de, "a": a, "ms": ms, "humo": list(h) if h else None}
    with open(INDICES / "publicaciones.jsonl", "a") as f:
        f.write(json.dumps(fila, ensure_ascii=False) + "\n")
    return fila


def publicar(candidato: str | None = None, corrida: str | None = None) -> dict:
    c = config()
    al, p = c["servicio"]["alias"], c["publicar"]
    candidato = candidato or alias.resolver(c["candidato"]["alias"])
    if not candidato or candidato == alias.resolver(al):
        raise ValueError(f"no hay nada que publicar: {candidato or 'no hay candidato'}" + (" ya es el vigente" if candidato else ""))
    faltan = [x for x in requisitos(candidato, corrida) if not x["pasa"]]
    if faltan:
        raise ValueError("no publico " + candidato + ": " + "; ".join(f"{x['requisito']}: {x['detalle']}" for x in faltan))
    previo = alias.leer()[al]
    antes = previo["actual"]
    alias.apuntar(al, candidato)
    h, motivo = None, None
    try:
        ms = servir(candidato, p["espera_s"])
        h = humo(candidato)
        if h[0] >= p["humo_min"]:
            return _anotar("publicar", antes, candidato, ms, h)
        motivo = f"la prueba de humo dio {h[0]} de {h[1]} (mínimo {p['humo_min']})"
    except Exception as e:  # noqa: BLE001 — el alias ya se movió: lo que sea que salga mal, se regresa
        motivo = f"{type(e).__name__}: {e}"
    alias.deshacer(al, previo)
    try:
        ms = servir(antes, p["espera_s"])
    except TimeoutError as e:
        ms, motivo = None, f"{motivo}; además, {e}"
    _anotar("regreso_automatico", candidato, antes, ms, h)
    raise RuntimeError(f"{motivo}: regresé a {antes}")


def volver() -> dict:
    c = config()
    al = c["servicio"]["alias"]
    x = alias.leer().get(al, {})
    if x.get("anterior") and not construir.revisar(x["anterior"]):
        carril.aplicar(x["anterior"])
    destino = alias.volver(al)
    return _anotar("volver", x["actual"], destino, servir(destino, c["publicar"]["espera_s"]), None)


def retirar(nombre: str) -> None:
    for al, x in alias.leer().items():
        for papel in ("actual", "anterior"):
            if x.get(papel) == nombre:
                raise ValueError(f"{nombre} es el {papel} de {al}: no se borra")
    if not (INDICES / nombre / "manifiesto.json").exists():
        raise ValueError(f"no hay indices/{nombre}/")
    fuera = INDICES.parent / f".retirado-{nombre}"
    os.replace(INDICES / nombre, fuera)
    shutil.rmtree(fuera)


if __name__ == "__main__":
    accion = sys.argv[1] if len(sys.argv) > 1 else "requisitos"
    try:
        if accion == "requisitos":
            nombre = alias.resolver(config()["candidato"]["alias"])
            if not nombre:
                sys.exit("✗ no hay candidato: python pipeline/candidato.py")
            r = requisitos(nombre)
            print(nombre + "\n" + "\n".join(f"{'✓' if x['pasa'] else '✗'} {x['requisito']:<7} {x['detalle']}" for x in r))
            sys.exit(0 if all(x["pasa"] for x in r) else 1)
        if accion == "publicar":
            f = publicar()
            print(f"✓ {f['de']} → {f['a']}\n  la API azul contestó con él {f['ms'] / 1000:.1f} s después de mover el alias · humo {f['humo'][0]} de {f['humo'][1]}")
        elif accion == "volver":
            f = volver()
            print(f"✓ de vuelta: {f['de']} → {f['a']}\n  la API azul contestó con él {f['ms'] / 1000:.2f} s después de mover el alias")
        elif accion == "retirar":
            retirar(sys.argv[2])
            print(f"✓ indices/{sys.argv[2]}/ borrado")
        else:
            sys.exit("uso: python pipeline/publicar.py requisitos | publicar | volver | retirar <índice>")
    except (ValueError, RuntimeError, TimeoutError) as e:
        sys.exit(f"✗ {e}")
