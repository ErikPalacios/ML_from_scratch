"""Paso 2: la cuenta de servilleta antes de cargar nada. Cuántas conversaciones caben en el KV cache que deja cada motor, con
la misma cuenta de elegir.py de IA Privada (estaciones 7 y 8), y qué promete cada una de las 5 configuraciones.

    python3 pipeline/cupo.py                 # con tu ficha (entrada/equipo.json) → cupo.json y cupo.md
    python3 pipeline/cupo.py --vram 4096     # ¿y en una tarjeta de 4 GB? (solo imprime)

Contrato:
- kv_por_token(m) -> int: bytes de KV cache por token del modelo m (un renglón de catalogo["modelos"]): 2 (K y V) × capas ×
  cabezas_kv × dim_cabeza × 2 bytes (FP16). La misma de elegir.py.
- kv_vllm(vram_mib, m, util, c) -> int: los tokens de KV cache que le quedan a vLLM: (vram_mib ÷ 1024 × util −
  c["PROGRAMA_GIB"] − pesos en GiB) en bytes ÷ kv_por_token, hacia abajo; 0 si no queda nada. Es la cuenta de elegir.py.
- kv_llama(vram_mib, m, c) -> int: los tokens de KV que caben en llama.cpp, que no toma una fracción sino lo que pide:
  ((vram_mib − c["WINDOWS_MIB"]) ÷ 1024 − c["PROGRAMA_LLAMA_GIB"] − pesos en GiB) en bytes ÷ kv_por_token; 0 si nada.
- cupo(config, vram_mib, cat, c) -> dict, una configuración: {"config", "motor", "a_la_vez" (cuántas deja pasar el motor),
  "contexto" (tokens por conversación), "kv_tokens" (los que quedan, de kv_vllm o kv_llama; con util del catálogo si la
  configuración lo trae, si no c["UTIL"]), "pide" (lo que tiene que reservar para arrancar: vLLM, UNA conversación de
  contexto completo; llama.cpp, todos sus slots: a_la_vez × contexto), "arranca" (pide ≤ kv_tokens), "garantizadas"
  (cuántas conversaciones de contexto completo caben: kv_tokens ÷ contexto, sin pasar de a_la_vez), "apuesta" (vLLM con
  a_la_vez > garantizadas: deja pasar más de las que caben llenas)}. vllm-omision: a_la_vez None y contexto
  modelo["contexto_max"] (40,960): lo que toma vLLM si no se le escribe.
- todo(gpu, cat, c, modelos_ia) -> {"gpu", "vram_mib", "configs": [cupo de cada una de CONFIGS], "elegir": lo que da
  elegir.elegir(gpu, modelos_ia) de IA Privada, sin cambiarlo}. gpu = {"nombre", "vram_mib", "cc"}.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CONFIGS, CUPO, FICHA, GIB, IA_PRIVADA, caso, catalogo, escribir_json, escribir_texto, leer_json, sha256_de  # noqa: E402


def kv_por_token(m: dict) -> int:
    return 2 * m["capas"] * m["cabezas_kv"] * m["dim_cabeza"] * 2


def _tokens(gib: float, m: dict) -> int:
    return int(gib * GIB // kv_por_token(m)) if gib > 0 else 0


def kv_vllm(vram_mib: int, m: dict, util: float, c: dict) -> int:
    return _tokens(vram_mib / 1024 * util - c["PROGRAMA_GIB"] - m["bytes_pesos"] / GIB, m)


def kv_llama(vram_mib: int, m: dict, c: dict) -> int:
    return _tokens((vram_mib - c["WINDOWS_MIB"]) / 1024 - c["PROGRAMA_LLAMA_GIB"] - m["bytes_pesos"] / GIB, m)


def cupo(config: str, vram_mib: int, cat: dict, c: dict) -> dict:
    conf = cat["configs"][config]
    m = cat["modelos"][conf["modelo"]]
    a_la_vez = c[conf["a_la_vez"]] if isinstance(conf["a_la_vez"], str) else conf["a_la_vez"]
    contexto = c[conf["contexto"]] if conf["contexto"] else m["contexto_max"]
    if conf["motor"] == "vllm":
        kv = kv_vllm(vram_mib, m, conf.get("util", c["UTIL"]), c)
        pide = contexto
    else:
        kv = kv_llama(vram_mib, m, c)
        pide = a_la_vez * contexto
    garant = kv // contexto
    if a_la_vez:
        garant = min(garant, a_la_vez)
    return {"config": config, "motor": conf["motor"], "a_la_vez": a_la_vez, "contexto": contexto, "kv_tokens": kv, "pide": pide,
            "arranca": pide <= kv, "garantizadas": garant,
            "apuesta": conf["motor"] == "vllm" and pide <= kv and a_la_vez is not None and a_la_vez > garant}


def todo(gpu: dict, cat: dict, c: dict, modelos_ia: list[dict]) -> dict:
    return {"gpu": gpu["nombre"], "vram_mib": gpu["vram_mib"], "configs": [cupo(x, gpu["vram_mib"], cat, c) for x in CONFIGS],
            "elegir": cargar_elegir().elegir(gpu, modelos_ia)}


# ---------------------------------------------------------------- plomería (viene dada)
def cargar_elegir():
    """mundo/ia-privada/elegir.py, el de IA Privada tal cual (sin copiar su código aquí)."""
    spec = importlib.util.spec_from_file_location("elegir_ia_privada", IA_PRIVADA / "elegir.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def modelos_ia() -> list[dict]:
    return json.loads((IA_PRIVADA / "catalogo_gpu.json").read_text())["modelos"]


def markdown(t: dict, muestra: bool) -> str:
    out = ["# Cuántas caben: la cuenta (pipeline/cupo.py)\n",
           ("Con la ficha de MUESTRA del kit. " if muestra else "") + f"{t['gpu']} de {t['vram_mib']:,} MiB.\n",
           "| configuración | motor | a la vez | contexto | KV que queda | pide para arrancar | ¿arranca? | garantizadas |",
           "|---|---|---:|---:|---:|---:|---|---:|"]
    for x in t["configs"]:
        out.append(f"| {x['config']} | {x['motor']} | {x['a_la_vez'] or 'el de omisión'} | {x['contexto']:,} | {x['kv_tokens']:,} tokens "
                   f"| {x['pide']:,} tokens | {'sí' if x['arranca'] else '**no**'} | {x['garantizadas']}{' (apuesta)' if x['apuesta'] else ''} |")
    e = t["elegir"]
    out.append(f"\nelegir.py de IA Privada: {e.get('modelo') or 'ninguno'}"
               + (f", {e['kv_tokens']:,} tokens de KV, --max-num-seqs {e['max_num_seqs']}." if e.get("modelo") else f": {e.get('por_que')}."))
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vram", type=int, help="otra VRAM en MiB, solo para ver (no escribe nada)")
    a = ap.parse_args()
    ficha = leer_json(FICHA)
    if not ficha:
        sys.exit("✗ falta entrada/equipo.json: la ficha de la estación 1 (el kit trae una MUESTRA)")
    g = ficha["gpu"]
    gpu = {"nombre": g["nombre"], "vram_mib": a.vram or g["vram_mib"], "cc": g["cc"]}
    t = todo(gpu, catalogo(), caso(), modelos_ia())
    print(markdown(t, bool(ficha.get("muestra"))))
    if not a.vram:
        escribir_json(CUPO, {**t, "ficha_sha256": sha256_de(FICHA)})
        escribir_texto(CUPO.with_suffix(".md"), markdown(t, bool(ficha.get("muestra"))))
        print("→ cupo.json y cupo.md")


if __name__ == "__main__":
    main()
