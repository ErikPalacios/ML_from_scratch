"""Paso 5: leer lo que dejó la laptop. Cada captura de laptop/motor.sh (entrada/<config>/captura.txt) y la de
laptop/bench.sh (entrada/bench.txt) se vuelven datos: cuánta VRAM vio Windows, si el motor arrancó, cuánto ocuparon los pesos
y el KV cache según el propio motor, con qué backend corrió y, si no arrancó, por qué.

    python pipeline/captura.py                       # todas las de entrada/: un resumen por captura
    python pipeline/captura.py entrada/awq-vllm/captura.txt

Contrato:
- leer_windows(linea) -> dict | None: una línea de nvidia-smi.exe («NVIDIA GeForce RTX 2060, 6144 MiB, 812 MiB, 621.47») →
  {"nombre", "total_mib", "usada_mib", "driver"}; None si la línea no tiene esa forma.
- leer_log(lineas) -> dict con lo que encuentre (lo que no está, no va):
  · vLLM: "version", "backend" (de «Using X attention backend»), "kernel_awq" (de «Using X for AutoAWQMarlinLinearMethod»,
    o "sin optimizar" si dice «unoptimized AWQ»), "pesos_gib" («Model loading took X GiB»), "kv_gib" («Available KV cache
    memory: X GiB»), "kv_tokens" («GPU KV cache size: N tokens», N con comas), "concurrencia" («Maximum concurrency for N
    tokens per request: X x»), "extensible" (False si dice «Disabling the extensible KV cache»).
  · llama.cpp: "build" («build: N (hash)» o «build N (hash)», el número), "pesos_gpu_mib" y "pesos_cpu_mib" (la suma de
    «model buffer size» de los buffers CUDA/Metal y de los CPU), "kv_mib" («KV buffer size»), "calculo_mib» («compute buffer
    size», los que no son CPU), "capas" («offloaded N/M layers» → "N/M"), "flash_attn" (enabled/disabled/auto).
- diagnostico(lineas) -> tuple[str, str]: por qué no arrancó, de las líneas de error y de log: ("bf16", …) si pide BF16 en
  una tarjeta < 8.0; ("util", …) si la memoria libre no alcanza a UTIL; ("kv-corto", …) si el KV cache no alcanza al
  contexto (con el contexto que sí cabe, si lo dice); ("oom", …) si se acabó la memoria; ("otro", última línea) si no.
- leer_captura(texto) -> dict: {"config", "fecha", "imagen", "estado" (listo | no-arranco), "segundos", "antes", "arriba",
  "despues" (leer_windows de cada sección, o None), "motor_mib" (arriba − antes: lo que tomó el motor), "log" (leer_log),
  "por_que" (diagnostico, solo si no arrancó)}. ValueError si la primera línea no es la cabecera de motor.sh.
- leer_bench(texto) -> dict: {"dispositivo" (solo el nombre de la tarjeta), "build", "segundos", "filas": [{"fa", "prueba",
  "tps", "mas_menos"}]}.
  ValueError si no es de bench.sh o si no trae tabla.
- revisar(cap, carpeta, ficha) -> list[str]: lo que no cuadra: la cabecera dice otra configuración que su carpeta; la
  tarjeta o su VRAM no son las de la ficha (la captura es de otra laptop).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import BENCH, CAB_BENCH, CAB_CAPTURA, CONFIGS, FICHA, carpeta, leer_json, leer_texto, secciones  # noqa: E402


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def leer_windows(linea: str) -> dict | None:
    raise NotImplementedError("paso 5: leer_windows")


def leer_log(lineas: list[str]) -> dict:
    raise NotImplementedError("paso 5: leer_log")


def diagnostico(lineas: list[str]) -> tuple[str, str]:
    raise NotImplementedError("paso 5: diagnostico")


def leer_captura(texto: str) -> dict:
    raise NotImplementedError("paso 5: leer_captura")


def leer_bench(texto: str) -> dict:
    raise NotImplementedError("paso 5: leer_bench")


def revisar(cap: dict, carpeta_: str, ficha: dict | None) -> list[str]:
    raise NotImplementedError("paso 5: revisar")


# ---------------------------------------------------------------- plomería (viene dada)
def resumen(cap: dict) -> str:
    l = [f"{cap['config']}: {cap['estado']}" + (f" en {cap['segundos']} s" if cap["segundos"] is not None else "")]
    if cap["motor_mib"] is not None:
        l.append(f"  Windows: {cap['antes']['usada_mib']:,} MiB ocupados antes, {cap['arriba']['usada_mib']:,} con el motor → el motor tomó {cap['motor_mib']:,} MiB")
    for k, v in cap["log"].items():
        l.append(f"  {k}: {v}")
    if cap.get("por_que"):
        l.append(f"  por qué no arrancó [{cap['por_que'][0]}]: {cap['por_que'][1]}")
    return "\n".join(l)


if __name__ == "__main__":
    ficha = leer_json(FICHA)
    rutas = [Path(a) for a in sys.argv[1:]] or [carpeta(c) / "captura.txt" for c in CONFIGS]
    for r in rutas:
        if not r.exists():
            print(f"— falta {r.relative_to(RAIZ) if r.is_absolute() else r}")
            continue
        cap = leer_captura(leer_texto(r))
        print(resumen(cap))
        for m in revisar(cap, r.parent.name, ficha):
            print(f"  ✗ {m}")
    if not sys.argv[1:] and BENCH.exists():
        b = leer_bench(leer_texto(BENCH))
        print(f"bench ({b['dispositivo'] or 'sin dispositivo'}, build {b['build']}):")
        for f in b["filas"]:
            print(f"  {f['prueba']} {'con' if f['fa'] else 'sin'} flash attention: {f['tps']:,.2f} ± {f['mas_menos']:.2f} tokens/s")
