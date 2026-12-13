"""Paso 2: antes de bajar nada, la cuenta de servilleta de qué cabe en TU GPU: los pesos de cada configuración, el KV cache
que pide su contexto y lo que deja libre cada motor. Y qué tan rápido podría escribir, como mucho.

    python pipeline/cabe.py                  # con tu ficha (entrada/equipo.json) → prediccion.json y prediccion.md
    python pipeline/cabe.py --vram 4096      # ¿y con una tarjeta de 4 GB? (solo imprime)

Contrato (GIB = 2**30, MIB = 2**20; todo en GiB salvo donde dice MiB):
- kv_por_token(m) -> int: bytes de KV cache por token de un modelo m del catálogo: 2 (K y V) × capas × cabezas_kv ×
  dim_cabeza × 2 bytes (FP16, el KV cache de los dos motores).
- presupuesto(vram_mib, c) -> dict: {"vram_gib", "windows_gib" (c["WINDOWS_MIB"]), "libre_gib" (vram − Windows),
  "vllm_gib" (vram × c["UTIL"]: lo que vLLM se presupuesta), "util_cabe" (vllm_gib ≤ libre_gib)}. Si util_cabe es falso,
  vLLM 0.35 hace una de dos: con su KV cache extensible (la de fábrica en CUDA) arranca y se come el margen de Windows;
  sin ella, se niega a arrancar ("Free memory on device ... is less than desired GPU memory utilization"). Las dos son un no.
- prever(nombre, conf, m, vram_mib, cc, c) -> dict para UNA configuración del catálogo: {"config", "motor", "pesos_gib",
  "kv_kib_por_token", "contexto" (el número de c[conf["contexto"]]), "kv_necesario_gib" (el KV de una conversación de ese
  contexto), "kv_disponible_gib", "kv_tokens" (lo que cabe en kv_disponible), "cabe" (bool), "por_que" (una línea)}.
  · vLLM: kv_disponible = vllm_gib − c["PROGRAMA_GIB"] − pesos. No cabe si util_cabe es falso, si c["VLLM_DTYPE"] es
    bfloat16 (o bf16) con cc < 8.0, si los pesos no caben en vllm_gib, o si kv_disponible < kv_necesario.
  · llama: reserva lo que pide, no una fracción: kv_disponible = libre_gib − c["PROGRAMA_LLAMA_GIB"] − pesos; no cabe si
    kv_disponible < kv_necesario.
- tope_escribir(m, ancho_gbs) -> float: tokens/s como mucho al escribir = ancho de banda (GB/s × 1e9) ÷ bytes de pesos:
  para cada token nuevo se leen TODOS los pesos de la memoria una vez.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import FICHA, GIB, MIB, PREDICCION, caso, catalogo, escribir_json, escribir_texto, leer_json, sha256_de  # noqa: E402


def kv_por_token(m: dict) -> int:
    return 2 * m["capas"] * m["cabezas_kv"] * m["dim_cabeza"] * 2


def presupuesto(vram_mib: int, c: dict) -> dict:
    vram = vram_mib * MIB / GIB
    win = c["WINDOWS_MIB"] * MIB / GIB
    vllm = vram * c["UTIL"]
    return {"vram_gib": round(vram, 3), "windows_gib": round(win, 3), "libre_gib": round(vram - win, 3), "vllm_gib": round(vllm, 3),
            "util_cabe": vllm <= vram - win}


def prever(nombre: str, conf: dict, m: dict, vram_mib: int, cc: float, c: dict) -> dict:
    p = presupuesto(vram_mib, c)
    pesos = m["bytes_pesos"] / GIB
    kvt = kv_por_token(m)
    ctx = c[conf["contexto"]]
    necesario = ctx * kvt / GIB
    if conf["motor"] == "vllm":
        disponible = p["vllm_gib"] - c["PROGRAMA_GIB"] - pesos
        if not p["util_cabe"]:
            por_que = (f"UTIL {c['UTIL']} pide {p['vllm_gib']:.2f} GiB y solo hay {p['libre_gib']:.2f} libres (Windows ocupa {p['windows_gib']:.2f}): "
                       "vLLM se niega a arrancar o, con la KV cache extensible, deja a Windows sin margen")
        elif str(c["VLLM_DTYPE"]).lower() in ("bfloat16", "bf16") and cc < 8.0:
            por_que = f"VLLM_DTYPE={c['VLLM_DTYPE']} en una tarjeta de compute capability {cc}: BF16 pide 8.0; vLLM se detiene"
        elif pesos > p["vllm_gib"] - c["PROGRAMA_GIB"]:
            por_que = f"los pesos ({pesos:.2f} GiB) no caben ni solos en los {p['vllm_gib'] - c['PROGRAMA_GIB']:.2f} GiB que deja vLLM"
        elif disponible < necesario:
            por_que = f"quedan {disponible * 1024:.0f} MiB de KV cache y una conversación de {ctx:,} tokens pide {necesario * 1024:.0f}"
        else:
            por_que = ""
    else:
        disponible = p["libre_gib"] - c["PROGRAMA_LLAMA_GIB"] - pesos
        por_que = "" if disponible >= necesario else f"quedan {disponible * 1024:.0f} MiB y el KV de {ctx:,} tokens pide {necesario * 1024:.0f}"
    return {"config": nombre, "motor": conf["motor"], "pesos_gib": round(pesos, 3), "kv_kib_por_token": kvt / 1024, "contexto": ctx,
            "kv_necesario_gib": round(necesario, 4), "kv_disponible_gib": round(disponible, 4),
            "kv_tokens": max(0, int(disponible * GIB // kvt)), "cabe": not por_que,
            "por_que": por_que or f"cabe: {max(0, int(disponible * GIB // kvt)):,} tokens de KV para un contexto de {ctx:,}"}


def tope_escribir(m: dict, ancho_gbs: float) -> float:
    return ancho_gbs * 1e9 / m["bytes_pesos"]


# ---------------------------------------------------------------- plomería (viene dada)
def todo(vram_mib: int, cc: float, nombre_gpu: str) -> dict:
    c, cat = caso(), catalogo()
    gpu = cat["gpus"].get(nombre_gpu, {})
    filas = []
    for n, conf in cat["configs"].items():
        if conf.get("donde") == "mac":
            continue
        m = cat["modelos"][conf["modelo"]]
        f = prever(n, conf, m, vram_mib, cc, c)
        f["tope_escribir_tps"] = round(tope_escribir(m, gpu["ancho_gbs"]), 1) if gpu.get("ancho_gbs") else None
        filas.append(f)
    return {"gpu": nombre_gpu, "vram_mib": vram_mib, "cc": cc, "ancho_gbs": gpu.get("ancho_gbs"), "presupuesto": presupuesto(vram_mib, c), "configs": filas}


def markdown(r: dict, muestra: bool) -> str:
    p = r["presupuesto"]
    out = [f"# Qué cabe en tu GPU: la cuenta (pipeline/cabe.py)\n",
           f"{'MUESTRA del kit: ' if muestra else ''}{r['gpu']} · {r['vram_mib']:,} MiB ({p['vram_gib']:.2f} GiB) · compute capability {r['cc']}"
           + (f" · {r['ancho_gbs']} GB/s de memoria" if r["ancho_gbs"] else "") + "\n",
           f"Windows ocupa {p['windows_gib'] * 1024:.0f} MiB (supuesto) → libres {p['libre_gib']:.2f} GiB. vLLM toma UTIL × VRAM = {p['vllm_gib']:.2f} GiB"
           + ("" if p["util_cabe"] else " **(más de lo libre: sin margen para Windows, o vLLM no arranca)**") + ".\n",
           "| configuración | pesos | KV por token | contexto | KV que pide | KV que queda | ¿cabe? | escribir, como mucho |",
           "|---|---|---|---|---|---|---|---|"]
    for f in r["configs"]:
        out.append(f"| {f['config']} | {f['pesos_gib']:.2f} GiB | {f['kv_kib_por_token']:.0f} KiB | {f['contexto']:,} | {f['kv_necesario_gib'] * 1024:.0f} MiB | "
                   f"{f['kv_disponible_gib'] * 1024:,.0f} MiB ({f['kv_tokens']:,} tokens) | {'sí' if f['cabe'] else '**no**'} | "
                   + (f"{f['tope_escribir_tps']:.0f} tokens/s" if f["tope_escribir_tps"] else "—") + " |")
    out.append("")
    out += [f"- **{f['config']}**: {f['por_que']}" for f in r["configs"]]
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vram", type=int, help="otra VRAM en MiB, para preguntar «¿y si…?» (no escribe nada)")
    a = ap.parse_args()
    ficha = leer_json(FICHA)
    if not ficha:
        sys.exit("✗ falta entrada/equipo.json (la ficha de la estación 1)")
    g = ficha["gpu"]
    r = todo(a.vram or g["vram_mib"], g["cc"], g["nombre"])
    if a.vram:
        r["gpu"] = f"¿Y si tu {g['nombre']} tuviera {a.vram:,} MiB? (la misma compute capability y el mismo ancho de banda)"
    texto = markdown(r, ficha.get("muestra", False) and not a.vram)
    print(texto)
    if a.vram:
        return
    escribir_json(PREDICCION, {**r, "muestra": ficha.get("muestra", False), "ficha_sha256": sha256_de(FICHA)})
    escribir_texto(PREDICCION.with_suffix(".md"), texto)
    print(f"→ {PREDICCION.name} y {PREDICCION.with_suffix('.md').name}")


if __name__ == "__main__":
    main()
