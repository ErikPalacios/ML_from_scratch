"""Paso 7: la tabla y la decisión. Junta lo que predijo cabe.py, lo que dejó la laptop (capturas), lo que midió tu Mac
(velocidad y examen de cada configuración), el ensayo en tu Mac y llama-bench contra la tabla pública.

    python pipeline/tabla.py        # → tabla.json y tabla.md

Regla de la decisión (la de IA Privada 2, con un paso más): de las configuraciones que arrancaron y no fallan más de UNA
pregunta del examen en ninguna vuelta, gana el modelo más grande (más parámetros: entiende más). Entre dos motores con el
mismo modelo, el que escribe más rápido para una persona, y es PROVISIONAL: cuál motor se queda lo decide la estación 6,
con varias personas a la vez.

Contrato:
- fila(config, pred, cap, vel, exa, cat) -> dict, una por configuración. pred: su renglón de prediccion.json (o None);
  cap: leer_captura (o None); vel, exa: velocidad.json y examen.json (o None); cat: el catálogo. Lleva:
  {"config", "titulo", "motor", "modelo", "prevista" (pred["cabe"]), "arranco" (cap["estado"] == "listo", None sin
  captura), "por_que" (cap["por_que"] si no arrancó), "motor_mib", "pesos_mib" (vLLM: pesos_gib × 1024 del log; llama:
  pesos_gpu_mib), "kv_tokens" (vLLM: kv_tokens del log; llama: kv_mib × 1024 ÷ KiB de KV por token), "escribe_tps"
  (mediana del prompt corto), "lee_tps" y "ttft_largo_ms" (del largo; None si el largo dio error), "largo_error",
  "tope_tps" (de pred), "pct_tope" (escribe ÷ tope × 100, entero), "examen" ("peor/total" de las vueltas, None sin
  examen), "aprueba" (peor ≥ total − TOPE_FALLAS y nadie «pensando»)}.
- decidir(filas, cat) -> dict: {"config" (la ganadora o None), "por_que", "descartadas": [{"config", "razon"}]}, con la
  regla de arriba (parametros_b del catálogo; solo las de la laptop, no la Mac).
- comparar_bench(b, pub) -> list[dict]: tu llama-bench junto a la tabla pública: [{"gpu", "pp512", "tg128", "pp512_fa",
  "tg128_fa", "tuya" (bool)}], tu fila primero y luego las publicadas, ordenadas por tg128 con flash attention, de más a
  menos rápida. b: leer_bench (o None: solo las publicadas).
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import BENCH, CONFIGS, CORRIDAS, FICHA, PREDICCION, TABLA, carpeta, catalogo, escribir_json, escribir_texto, leer_json, leer_texto  # noqa: E402
from pipeline.cabe import kv_por_token, tope_escribir  # noqa: E402
from pipeline.captura import leer_bench, leer_captura  # noqa: E402

TOPE_FALLAS = 1          # como en IA Privada 2: no más de una pregunta mal en ninguna vuelta


def fila(config: str, pred: dict | None, cap: dict | None, vel: dict | None, exa: dict | None, cat: dict) -> dict:
    raise NotImplementedError("paso 7: fila")


def decidir(filas: list[dict], cat: dict) -> dict:
    raise NotImplementedError("paso 7: decidir")


def comparar_bench(b: dict | None, pub: dict) -> list[dict]:
    raise NotImplementedError("paso 7: comparar_bench")


# ---------------------------------------------------------------- plomería (viene dada)
def _leer(config: str, base: Path, cat: dict, pred: dict):
    cap_p = base / "captura.txt"
    cap = leer_captura(leer_texto(cap_p)) if cap_p.exists() else None
    p = next((x for x in pred.get("configs", []) if x["config"] == config), None)     # la Mac no tiene predicción: sin tope
    return fila(config, p, cap, leer_json(base / "velocidad.json"), leer_json(base / "examen.json"), cat)


def _n(x, fmt="{:,.1f}", nada="—"):
    return nada if x is None else fmt.format(x)


def markdown(t: dict) -> str:
    out = ["# El LLM que sí cabe: la tabla (pipeline/tabla.py)\n",
           ("MUESTRA del kit: cifras de forma real, no medidas en tu laptop. " if t["muestra"] else "") + f"{t['gpu']}\n",
           "| configuración | ¿cabe? (cuenta) | ¿arrancó? | VRAM del motor | pesos | KV cache | escribe | % del tope | lee (largo) | TTFT largo | examen |",
           "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for f in t["filas"]:
        si = lambda b: "—" if b is None else ("sí" if b else "**no**")  # noqa: E731
        lee = "error" if f["largo_error"] else _n(f["lee_tps"], "{:,.0f}")
        out.append(f"| {f['config']} | {si(f['prevista'])} | {si(f['arranco'])} | {_n(f['motor_mib'], '{:,} MiB')} | {_n(f['pesos_mib'], '{:,} MiB')} "
                   f"| {_n(f['kv_tokens'], '{:,} tokens')} | {_n(f['escribe_tps'], '{:.1f} tokens/s')} | {_n(f['pct_tope'], '{} %')} "
                   f"| {lee} | {_n(f['ttft_largo_ms'], '{:,.0f} ms')} | {f['examen'] or '—'} |")
    for f in t["filas"]:
        if f["por_que"]:
            out.append(f"\n- **{f['config']}** no arrancó [{f['por_que'][0]}]: {f['por_que'][1]}")
        if f["largo_error"]:
            out.append(f"\n- **{f['config']}** rechazó el prompt largo: {f['largo_error'][:160]}")
    d = t["decision"]
    out.append(f"\n## La decisión\n\n**{d['config'] or 'ninguna'}**: {d['por_que']}.\n")
    for x in d["descartadas"]:
        out.append(f"- {x['config']}: {x['razon']}")
    out.append("\n## Tu GPU en la tabla pública de llama-bench (Llama 2 7B Q4_0, tokens/s)\n")
    out.append("| GPU | leer 512 | escribir 128 | leer 512 con FA | escribir 128 con FA |\n|---|---:|---:|---:|---:|")
    for f in t["bench"]:
        nombre = f"**{f['gpu']} (la tuya)**" if f["tuya"] else f["gpu"]
        out.append(f"| {nombre} | {_n(f['pp512'], '{:,.0f}')} | {_n(f['tg128'], '{:.1f}')} | {_n(f['pp512_fa'], '{:,.0f}')} | {_n(f['tg128_fa'], '{:.1f}')} |")
    if t.get("mac_bench"):
        out.append(f"| {t['mac_bench']['gpu']} (tu Mac, Metal) | {_n(t['mac_bench']['pp512'], '{:,.0f}')} | {_n(t['mac_bench']['tg128'], '{:.1f}')} "
                   f"| {_n(t['mac_bench']['pp512_fa'], '{:,.0f}')} | {_n(t['mac_bench']['tg128_fa'], '{:.1f}')} |")
    out.append(f"\nFuente de las publicadas: {t['fuente_bench']}\n")
    return "\n".join(out)


if __name__ == "__main__":
    cat = catalogo()
    pred = leer_json(PREDICCION)
    if not pred:
        sys.exit("✗ falta prediccion.json: corre primero python pipeline/cabe.py")
    filas = [_leer(c, carpeta(c), cat, pred) for c in CONFIGS]
    if (CORRIDAS / "mac-q4" / "velocidad.json").exists():
        filas.append(_leer("mac-q4", CORRIDAS / "mac-q4", cat, {}))
    b = leer_bench(leer_texto(BENCH)) if BENCH.exists() else None
    mb = leer_bench(leer_texto(CORRIDAS / "mac-bench.txt")) if (CORRIDAS / "mac-bench.txt").exists() else None
    ficha = leer_json(FICHA) or {}
    muestra = bool(ficha.get("muestra")) or any("MUESTRA" in (carpeta(c) / "captura.txt").read_text()[:300]
                                                for c in CONFIGS if (carpeta(c) / "captura.txt").exists())
    t = {"gpu": pred["gpu"], "muestra": muestra, "filas": filas, "decision": decidir(filas, cat),
         "bench": comparar_bench(b, cat["publicado"]), "fuente_bench": cat["publicado"]["fuente"],
         "mac_bench": comparar_bench(mb, {"filas": []})[0] if mb else None}
    escribir_json(TABLA, t)
    escribir_texto(TABLA.with_suffix(".md"), markdown(t))
    print(markdown(t))
    print("→ tabla.json y tabla.md")
