"""Qué modelo cabe en TU GPU y con qué opciones se sirve en vLLM, leído de nvidia-smi. Viene dado: es la solución del
paso 7 de la estación 7 (Observabilidad y fallas); tu variante_gpu.py (paso 6) lo usa. Ojo: comando() da el
`vllm serve` de la estación 7, que baja el modelo de Hugging Face al arrancar; en un servidor sin internet, no sirve.

    python pipeline/elegir.py                     # en la máquina con la GPU: lee nvidia-smi de verdad
    python pipeline/elegir.py --muestra rtx-2060  # en tu Mac: una muestra de mundo/nvidia/ (rtx-2060, t4, l40s…)

Contrato:
- leer_nvidia_smi(texto) → [{"nombre", "vram_mib", "cc"}]: la salida de
  `nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader,nounits`, una línea por GPU
  («NVIDIA GeForce RTX 2060, 6144, 7.5»); cc es un float (7.5).
- kv_por_token(m) → bytes de KV cache por token del modelo m: 2 (K y V) × capas × cabezas_kv × dim_cabeza × 2 bytes (FP16).
- elegir(gpu, modelos) → el PRIMER modelo de la lista (vienen del más grande al más chico) que vLLM puede servir en
  esa tarjeta (cc ≥ cc_min) y deja KV cache para A_LA_VEZ conversaciones de CONTEXTO tokens, con
  memoria útil = vram × UTIL − PROGRAMA_GIB − pesos. Devuelve un dict con: modelo, dtype («half» si cc < 8.0: sin
  BF16; si no, «auto»), max_model_len (CONTEXTO), max_num_seqs (las conversaciones de CONTEXTO que caben, entre
  A_LA_VEZ y 8), gpu_memory_utilization (UTIL), kv_tokens y notas (una lista de textos: por qué ese dtype, la
  atención sin FlashAttention 2 si cc < 8.0). Si ninguno cabe o cc < 7.5: {"modelo": None, "por_que": "…"}.
- comando(e) → la lista de argumentos de `vllm serve` para e (con --host 0.0.0.0, --port 8000, --served-model-name
  qwen3-gpu, la llave en VLLM_API_KEY y no en el comando, y el razonamiento apagado como en el despacho).
"""
from __future__ import annotations

import argparse
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
GIB = 2**30
UTIL = 0.90            # la parte de la VRAM que vLLM puede usar (el valor por omisión de --gpu-memory-utilization)
PROGRAMA_GIB = 1.5     # supuesto del kit: contexto de CUDA, activaciones y CUDA graphs; la GPU de verdad lo dice en su log
CONTEXTO = 4096        # tokens por conversación en tu GPU (el despacho: 8,192)
A_LA_VEZ = 2           # conversaciones a la vez, por lo menos (el despacho: 8)


def leer_nvidia_smi(texto: str) -> list[dict]:
    out = []
    for linea in texto.strip().splitlines():
        partes = [p.strip() for p in linea.split(",")]
        if len(partes) >= 3 and partes[1].isdigit():
            out.append({"nombre": partes[0], "vram_mib": int(partes[1]), "cc": float(partes[2])})
    return out


def kv_por_token(m: dict) -> int:
    return 2 * m["capas"] * m["cabezas_kv"] * m["dim_cabeza"] * 2


def elegir(gpu: dict, modelos: list[dict]) -> dict:
    if gpu["cc"] < 7.5:
        return {"modelo": None, "por_que": f"{gpu['nombre']} tiene compute capability {gpu['cc']}: vLLM pide 7.5 o más (Turing en adelante). Usa la ruta Mac o una GPU rentada."}
    util_gib = gpu["vram_mib"] / 1024 * UTIL - PROGRAMA_GIB
    descartes = []
    for m in modelos:
        if gpu["cc"] < m["cc_min"]:
            descartes.append(f"{m['repo']}: pide compute capability {m['cc_min']}")
            continue
        kv_gib = util_gib - m["bytes_pesos"] / GIB
        kv_tokens = int(kv_gib * GIB // kv_por_token(m)) if kv_gib > 0 else 0
        if kv_tokens < A_LA_VEZ * CONTEXTO:
            descartes.append(f"{m['repo']}: pesos {m['bytes_pesos'] / GIB:.2f} GiB, quedan {max(kv_tokens, 0):,} tokens de KV (pide {A_LA_VEZ * CONTEXTO:,})")
            continue
        notas = []
        dtype = "auto"
        if gpu["cc"] < 8.0:
            dtype = "half"
            notas.append(f"compute capability {gpu['cc']}: sin BF16 (pide 8.0), así que --dtype half (FP16), escrito: no depende de lo que elija auto")
            notas.append("sin FlashAttention 2 (también pide 8.0): vLLM elige otro backend de atención solo; no lo fuerces")
        if m["cuantizacion"] == "awq":
            notas.append("AWQ en INT4: los pesos ocupan ≈ 1/4 de FP16; la cuantización la lee vLLM de su config.json")
        return {"gpu": gpu["nombre"], "vram_mib": gpu["vram_mib"], "cc": gpu["cc"], "modelo": m["repo"], "revision": m["revision"],
                "dtype": dtype, "max_model_len": CONTEXTO, "max_num_seqs": max(A_LA_VEZ, min(8, kv_tokens // CONTEXTO)),
                "gpu_memory_utilization": UTIL, "pesos_gib": round(m["bytes_pesos"] / GIB, 2), "kv_gib": round(kv_gib, 2),
                "kv_tokens": kv_tokens, "notas": notas, "descartes": descartes}
    return {"modelo": None, "por_que": f"ningún modelo deja KV cache para {A_LA_VEZ} × {CONTEXTO:,} tokens en {gpu['vram_mib']:,} MiB", "descartes": descartes}


def comando(e: dict) -> list[str]:
    a = ["serve", e["modelo"], "--revision", e["revision"], "--host", "0.0.0.0", "--port", "8000", "--served-model-name", "qwen3-gpu",
         "--max-model-len", str(e["max_model_len"]), "--max-num-seqs", str(e["max_num_seqs"]),
         "--gpu-memory-utilization", str(e["gpu_memory_utilization"])]
    if e["dtype"] != "auto":
        a += ["--dtype", e["dtype"]]
    return a + ["--reasoning-parser", "qwen3", "--default-chat-template-kwargs", '{"enable_thinking": false}']


def correr_nvidia_smi() -> str:
    """La salida de nvidia-smi de esta máquina (una línea por GPU), o SystemExit si no hay."""
    if not shutil.which("nvidia-smi"):
        sys.exit("✗ no hay nvidia-smi aquí: en tu Mac usa --muestra (rtx-2060, rtx-3060, t4, rtx-4090, l40s, gtx-1080)")
    return subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,compute_cap", "--format=csv,noheader,nounits"],
                          capture_output=True, text=True, timeout=30).stdout


def catalogo() -> list[dict]:
    """Los modelos de mundo/catalogo_gpu.json, del más grande al más chico."""
    return json.loads((RAIZ / "mundo" / "catalogo_gpu.json").read_text())["modelos"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--muestra", help="una de mundo/nvidia/*.csv, para probar sin GPU")
    a = ap.parse_args()
    if a.muestra:
        texto, de_donde = (RAIZ / "mundo" / "nvidia" / f"{a.muestra}.csv").read_text(), f"muestra mundo/nvidia/{a.muestra}.csv"
    elif shutil.which("nvidia-smi"):
        texto = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,compute_cap", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=30).stdout
        de_donde = "nvidia-smi de esta máquina"
    else:
        sys.exit("✗ no hay nvidia-smi aquí: en tu Mac usa --muestra (rtx-2060, rtx-3060, t4, rtx-4090, l40s, gtx-1080)")
    gpus = leer_nvidia_smi(texto)
    if not gpus:
        sys.exit(f"✗ no entendí la salida de nvidia-smi: {texto.strip()[:200]}")
    modelos = json.loads((RAIZ / "mundo" / "catalogo_gpu.json").read_text())["modelos"]
    e = elegir(gpus[0], modelos)
    print(f"{gpus[0]['nombre']} · {gpus[0]['vram_mib']:,} MiB · compute capability {gpus[0]['cc']} ({de_donde})")
    for d in e.get("descartes", []):
        print(f"  ✗ {d}")
    if not e["modelo"]:
        sys.exit(f"✗ {e['por_que']}")
    print(f"  ✓ {e['modelo']}: pesos {e['pesos_gib']} GiB · KV {e['kv_gib']} GiB = {e['kv_tokens']:,} tokens · "
          f"{e['max_num_seqs']} conversaciones de {e['max_model_len']:,}")
    for n in e["notas"]:
        print(f"    · {n}")
    print("VLLM_API_KEY=<la de motores.env> vllm " + shlex.join(comando(e)))
    if not a.muestra:
        (RAIZ / "resultados").mkdir(exist_ok=True)
        (RAIZ / "resultados" / "gpu.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
