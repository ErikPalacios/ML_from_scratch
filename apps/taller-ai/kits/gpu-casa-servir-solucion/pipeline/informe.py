"""Pasos 6 y 7: el informe y la decisión. Junta lo que dejó la laptop (las capturas: si arrancó, cuánto KV cache reservó),
lo que midió tu Mac (carga.json de cada configuración) y la cuenta de cupo.py, y decide con el CRITERIO que se escribió
ANTES de medir (caso.env y CRITERIO.md) cuál motor usa la estación 8.

    python3 pipeline/informe.py        # → informe.json e informe.md

Contrato:
- percentil(xs, p) -> float | None: el percentil p (0–100) de xs por rango más cercano (nearest-rank): ordena xs y toma el
  de la posición ⌈p ÷ 100 × n⌉ (contando desde 1). None si xs está vacía. Ejemplo: el p95 de 20 valores es el 19.º.
- resumir(nivel) -> dict, un nivel de la escalera: {"personas", "peticiones", "errores" (las que no ok), "ttft_p50_ms",
  "ttft_p95_ms", "tpot_p50_ms", "tpot_p95_ms" (de las ok; tpot sin los None), "tokens_s" (la suma de tokens_salida de las
  ok ÷ duracion_s: lo que escribe la laptop para todos juntos), "por_persona_tps" (1000 ÷ tpot_p50_ms: lo que ve cada
  quien), "pico_en_fila", "preemptions" (de metricas; None si el motor no lo dice)}. Redondeados a 1 decimal.
- cumple(r, crit) -> list[str]: por qué el nivel r NO cumple el criterio (vacía si cumple): más errores que ERRORES_MAX,
  TTFT p95 > TTFT_P95_MS, TPOT p95 > TPOT_P95_MS (o sin medidas buenas).
- atiende(resumenes, crit) -> int: cuántas personas atiende: el nivel más alto de la escalera tal que ÉL y TODOS LOS DE
  ABAJO cumplen. 0 si ni una persona cumple. (Si 4 falla y 8 «pasa», atiende a 2: lo de 8 fue suerte.)
- decidir(filas, crit) -> {"config", "motor", "atiende", "por_que", "descartadas": [{"config", "razon"}]}. filas: una por
  configuración medida, {"config", "motor", "arranco", "atiende", "ttft_p95_en_atiende", "criterio_ok"}. Fuera: las que no
  arrancaron, las medidas con otro criterio (criterio_ok False) y las que atienden a 0. Gana la que atiende a más; empate →
  la de menor TTFT p95 en ese nivel; si la diferencia es menor que DESEMPATE_MS, llama.cpp. Sin ninguna: config None.
"""
from __future__ import annotations

import math
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.captura import leer_captura  # noqa: E402
from mundo.comun import (CONFIGS, CORRIDAS, CUPO, FICHA, INFORME, MEDIDAS, carpeta, caso, catalogo, criterio, escribir_json,  # noqa: E402
                         escribir_texto, huella_criterio, leer_json, leer_texto)


def percentil(xs: list[float], p: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return s[max(1, math.ceil(p / 100 * len(s))) - 1]


def resumir(nivel: dict) -> dict:
    ok = [m for m in nivel["medidas"] if m["ok"]]
    ttft = [m["ttft_ms"] for m in ok]
    tpot = [m["tpot_ms"] for m in ok if m["tpot_ms"] is not None]
    r1 = lambda x: None if x is None else round(x, 1)  # noqa: E731
    tpot50 = percentil(tpot, 50)
    met = nivel.get("metricas") or {}
    return {"personas": nivel["personas"], "peticiones": len(nivel["medidas"]), "errores": len(nivel["medidas"]) - len(ok),
            "ttft_p50_ms": r1(percentil(ttft, 50)), "ttft_p95_ms": r1(percentil(ttft, 95)),
            "tpot_p50_ms": r1(tpot50), "tpot_p95_ms": r1(percentil(tpot, 95)),
            "tokens_s": r1(sum(m["tokens_salida"] for m in ok) / nivel["duracion_s"]) if nivel["duracion_s"] else None,
            "por_persona_tps": r1(1000 / tpot50) if tpot50 else None,
            "pico_en_fila": met.get("pico_en_fila"), "preemptions": met.get("preemptions")}


def cumple(r: dict, crit: dict) -> list[str]:
    malo = []
    if r["errores"] > crit["ERRORES_MAX"]:
        malo.append(f"{r['errores']} de {r['peticiones']} preguntas fallaron (se permiten {crit['ERRORES_MAX']})")
    if r["ttft_p95_ms"] is None:
        malo.append("ninguna pregunta salió bien")
        return malo
    if r["ttft_p95_ms"] > crit["TTFT_P95_MS"]:
        malo.append(f"TTFT p95 {r['ttft_p95_ms']:,.0f} ms > {crit['TTFT_P95_MS']:,} ms")
    if r["tpot_p95_ms"] is not None and r["tpot_p95_ms"] > crit["TPOT_P95_MS"]:
        malo.append(f"TPOT p95 {r['tpot_p95_ms']:,.0f} ms > {crit['TPOT_P95_MS']:,} ms")
    return malo


def atiende(resumenes: list[dict], crit: dict) -> int:
    n = 0
    for r in sorted(resumenes, key=lambda r: r["personas"]):
        if cumple(r, crit):
            break
        n = r["personas"]
    return n


def decidir(filas: list[dict], crit: dict) -> dict:
    descartadas, buenas = [], []
    for f in filas:
        if not f["arranco"]:
            descartadas.append({"config": f["config"], "razon": "no arrancó"})
        elif not f["criterio_ok"]:
            descartadas.append({"config": f["config"], "razon": "se midió con otro criterio: vuelve a medirla (el criterio va antes)"})
        elif not f["atiende"]:
            descartadas.append({"config": f["config"], "razon": "no atiende ni a una persona con el criterio"})
        else:
            buenas.append(f)
    if not buenas:
        return {"config": None, "motor": None, "atiende": 0, "por_que": "ninguna configuración arrancó y atendió a alguien con el criterio",
                "descartadas": descartadas}
    buenas.sort(key=lambda f: (-f["atiende"], f["ttft_p95_en_atiende"]))
    g = buenas[0]
    por_que = f"atiende a {g['atiende']} a la vez con el criterio (TTFT p95 {g['ttft_p95_en_atiende']:,.0f} ms en ese nivel)"
    empatadas = [f for f in buenas[1:] if f["atiende"] == g["atiende"] and f["ttft_p95_en_atiende"] - g["ttft_p95_en_atiende"] < crit["DESEMPATE_MS"]]
    if empatadas and g["motor"] != "llama" and any(f["motor"] == "llama" for f in empatadas):
        llama = next(f for f in empatadas if f["motor"] == "llama")
        por_que = (f"empata con {g['config']} (atienden a {g['atiende']}, TTFT p95 a menos de {crit['DESEMPATE_MS']} ms): "
                   "gana llama.cpp, la imagen más chica")
        g = llama
    for f in buenas:
        if f is not g:
            descartadas.append({"config": f["config"], "razon": f"atiende a {f['atiende']}, TTFT p95 {f['ttft_p95_en_atiende']:,.0f} ms: pierde con la ganadora"})
    return {"config": g["config"], "motor": g["motor"], "atiende": g["atiende"], "por_que": por_que, "descartadas": descartadas}


# ---------------------------------------------------------------- plomería (viene dada)
def fila(config: str, base: Path, cat: dict, c: dict) -> dict:
    """Una configuración: su captura (si arrancó, el KV que reservó) y su carga (la escalera resumida)."""
    cap_p, carga = base / "captura.txt", leer_json(base / "carga.json")
    cap = leer_captura(leer_texto(cap_p)) if cap_p.exists() else None
    res = [resumir(n) for n in carga["niveles"]] if carga else []
    crit = criterio(c)
    n = atiende(res, crit) if res else 0
    en = next((r for r in res if r["personas"] == n), None)
    return {"config": config, "motor": cat["configs"][config]["motor"], "titulo": cat["configs"][config]["titulo"],
            "arranco": (cap["estado"] == "listo") if cap else bool(carga), "por_que": (cap or {}).get("por_que"),
            "kv_tokens": (cap or {}).get("kv_tokens"), "a_la_vez_motor": (cap or {}).get("a_la_vez"),
            "medida": bool(carga), "criterio_ok": bool(carga) and carga.get("criterio_sha256") == huella_criterio(c),
            "niveles": res, "atiende": n, "ttft_p95_en_atiende": en["ttft_p95_ms"] if en else None,
            "fallas": {r["personas"]: cumple(r, crit) for r in res}}


def _n(x, fmt="{:,.0f}", nada="—"):
    return nada if x is None else fmt.format(x)


def markdown(t: dict) -> str:
    cr = t["criterio"]
    out = ["# Servirlo bajo carga: el informe (pipeline/informe.py)\n",
           ("MUESTRA del kit: cifras de forma real, no medidas en tu laptop. " if t["muestra"] else "") + f"{t['gpu']}.\n",
           f"**El criterio** (escrito antes de medir): atiende a N si con N a la vez no falla ninguna pregunta, TTFT p95 ≤ {cr['TTFT_P95_MS']:,} ms "
           f"y TPOT p95 ≤ {cr['TPOT_P95_MS']:,} ms.\n",
           "| configuración | ¿arrancó? | KV cache (motor) | personas | TTFT p50 | TTFT p95 | TPOT p95 | por persona | la laptop escribe | en fila (pico) | ¿cumple? |",
           "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for f in t["filas"]:
        if not f["niveles"]:
            out.append(f"| {f['config']} | {'sí' if f['arranco'] else '**no**'} | {_n(f['kv_tokens'], '{:,} tokens')} | — | — | — | — | — | — | — | — |")
        for r in f["niveles"]:
            ok = not f["fallas"][r["personas"]]
            out.append(f"| {f['config']} | sí | {_n(f['kv_tokens'], '{:,} tokens')} | {r['personas']} | {_n(r['ttft_p50_ms'], '{:,.0f} ms')} "
                       f"| {_n(r['ttft_p95_ms'], '{:,.0f} ms')} | {_n(r['tpot_p95_ms'], '{:,.0f} ms')} | {_n(r['por_persona_tps'], '{:.1f} tokens/s')} "
                       f"| {_n(r['tokens_s'], '{:,.1f} tokens/s')} | {_n(r['pico_en_fila'])} | {'sí' if ok else 'no'} |")
    out.append("\n## Cuántos atiende\n")
    for f in t["filas"]:
        if f["por_que"]:
            out.append(f"- **{f['config']}**: no arrancó [{f['por_que'][0]}]: {f['por_que'][1]}")
        elif f["medida"]:
            primero = next((r for r in f["niveles"] if f["fallas"][r["personas"]]), None)
            tope = " (el tope de la escalera: puede que aguante más)" if not primero and f["atiende"] else ""
            out.append(f"- **{f['config']}**: atiende a **{f['atiende']}**{tope}" + (f"; con {primero['personas']}: {'; '.join(f['fallas'][primero['personas']])}" if primero else "")
                       + ("" if f["criterio_ok"] else " · ⚠ medida con otro criterio"))
    d = t["decision"]
    out.append(f"\n## La decisión: el motor de la estación 8\n\n**{d['config'] or 'ninguna'}** ({d['motor'] or '—'}): {d['por_que']}.\n")
    for x in d["descartadas"]:
        out.append(f"- {x['config']}: {x['razon']}")
    if t.get("mac"):
        m = t["mac"]
        out.append(f"\n## El ensayo en tu Mac ({m['titulo']})\n")
        for r in m["niveles"]:
            out.append(f"- {r['personas']} a la vez: TTFT p95 {_n(r['ttft_p95_ms'], '{:,.0f} ms')}, TPOT p95 {_n(r['tpot_p95_ms'], '{:,.0f} ms')}, "
                       f"{_n(r['tokens_s'], '{:,.1f}')} tokens/s entre todos")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    c, cat = caso(), catalogo()
    cupo = leer_json(CUPO)
    if not cupo:
        sys.exit("✗ falta cupo.json: corre primero python3 pipeline/cupo.py")
    filas = [fila(x, carpeta(x), cat, c) for x in CONFIGS]
    crit = criterio(c)
    d = decidir([f for f in filas if f["config"] in MEDIDAS or not f["arranco"]], crit)
    ficha = leer_json(FICHA) or {}
    muestra = bool(ficha.get("muestra")) or any("MUESTRA" in (carpeta(x) / "captura.txt").read_text()[:300]
                                                for x in CONFIGS if (carpeta(x) / "captura.txt").exists())
    mac = fila("mac-llama-4", CORRIDAS / "mac-llama-4", cat, c) if (CORRIDAS / "mac-llama-4" / "carga.json").exists() else None
    t = {"gpu": f"{cupo['gpu']} de {cupo['vram_mib']:,} MiB", "muestra": muestra, "criterio": crit, "criterio_sha256": huella_criterio(c),
         "filas": filas, "decision": d, "mac": mac}
    escribir_json(INFORME, t)
    escribir_texto(INFORME.with_suffix(".md"), markdown(t))
    print(markdown(t))
    print("→ informe.json e informe.md")
