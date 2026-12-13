"""Leer lo que dejó la laptop: cada captura de laptop/motor.sh (entrada/<config>/captura.txt) se vuelve datos: cuánta VRAM
vio Windows, si el motor arrancó, cuánto ocuparon los pesos y el KV cache según el propio motor, cuántas conversaciones deja
pasar a la vez y, si no arrancó, por qué. VIENE DADO: es el captura.py que escribiste en la estación 5, con dos datos más
(a_la_vez y kv_tokens de los dos motores). No se toca.

    python3 mundo/captura.py                       # todas las de entrada/: un resumen por captura
    python3 mundo/captura.py entrada/vllm-2/captura.txt

leer_captura(texto) -> {"config", "fecha", "imagen", "estado" (listo | no-arranco), "segundos", "antes", "arriba",
"despues", "motor_mib", "a_la_vez" y "contexto" (de la sección config que escribe motor.sh), "kv_tokens" (vLLM: «GPU KV
cache size»; llama.cpp: su n_ctx, el KV que reservó para todos sus slots), "log", "por_que" (solo si no arrancó)}.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CAB_CAPTURA, CONFIGS, FICHA, carpeta, leer_json, leer_texto, secciones  # noqa: E402


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def leer_windows(linea: str) -> dict | None:
    m = re.match(r"\s*(.+?),\s*(\d+)\s*MiB,\s*(\d+)\s*MiB,\s*([\d.]+)\s*$", linea)
    if not m:
        return None
    return {"nombre": m.group(1), "total_mib": int(m.group(2)), "usada_mib": int(m.group(3)), "driver": m.group(4)}


def leer_log(lineas: list[str]) -> dict:
    out: dict = {}
    gpu = cpu = calc = 0.0
    hay_pesos = hay_calc = False
    for l in lineas:
        if m := re.search(r"(?:server|█) +version (\d[\w.+-]*)", l):
            out["version"] = m.group(1)
        if m := re.search(r"Using (\w+) attention backend", l):
            out["backend"] = m.group(1)
        if m := re.search(r"Using (\w+) for AutoAWQMarlinLinearMethod", l):
            out["kernel_awq"] = m.group(1)
        if "unoptimized AWQ" in l:
            out["kernel_awq"] = "sin optimizar"
        if m := re.search(r"Model loading took ([\d.]+) GiB", l):
            out["pesos_gib"] = float(m.group(1))
        if m := re.search(r"Available KV cache memory: ([\d.]+) GiB", l):
            out["kv_gib"] = float(m.group(1))
        if m := re.search(r"KV cache size: ([\d,]+) tokens", l):
            out["kv_tokens"] = int(_num(m.group(1)))
        if m := re.search(r"Maximum concurrency for [\d,]+ tokens per request: ([\d.]+)x", l):
            out["concurrencia"] = float(m.group(1))
        if "Disabling the extensible KV cache" in l:
            out["extensible"] = False
        if m := re.search(r"build:? (\d+) \(([0-9a-f]+)\)", l):
            out["build"] = int(m.group(1))
        if m := re.search(r"(\S+) model buffer size =\s*([\d.]+) MiB", l):
            hay_pesos = True
            if m.group(1).upper().startswith("CPU"):
                cpu += float(m.group(2))
            else:
                gpu += float(m.group(2))
        if m := re.search(r"(\S+) KV buffer size =\s*([\d.]+) MiB", l):
            out["kv_mib"] = out.get("kv_mib", 0.0) + float(m.group(2))
        if (m := re.search(r"(\S+) compute buffer size =\s*([\d.]+) MiB", l)) and not m.group(1).upper().startswith("CPU"):
            hay_calc, calc = True, calc + float(m.group(2))
        if m := re.search(r"offloaded (\d+)/(\d+) layers", l):
            out["capas"] = f"{m.group(1)}/{m.group(2)}"
        if m := re.search(r"flash_attn\s*=\s*(\w+)", l):
            out["flash_attn"] = m.group(1)
        if m := re.search(r"llama_context: n_ctx\s*=\s*(\d+)", l):
            out["n_ctx"] = int(m.group(1))
        if m := re.search(r"n_slots = (\d+), n_ctx_slot = (\d+)", l):
            out["slots"], out["ctx_slot"] = int(m.group(1)), int(m.group(2))
        if m := re.search(r"kv_unified\s*=\s*'?(\w+)", l):
            out["kv_unified"] = m.group(1)
    if hay_pesos:
        out["pesos_gpu_mib"], out["pesos_cpu_mib"] = round(gpu, 2), round(cpu, 2)
    if hay_calc:
        out["calculo_mib"] = round(calc, 2)
    return out


def diagnostico(lineas: list[str]) -> tuple[str, str]:
    texto = "\n".join(lineas)
    if "Bfloat16 is only supported" in texto:
        return "bf16", "pidió BF16 y la tarjeta es compute capability 7.5: Turing no tiene BF16 (va --dtype half)"
    if "less than desired GPU memory utilization" in texto or "Free memory on device" in texto:
        return "util", "la memoria libre no alcanza a lo que pide --gpu-memory-utilization (Windows ya ocupa una parte)"
    if "KV cache is needed, which is larger than the available KV cache memory" in texto:
        m = re.search(r"estimated maximum model length is (\d+)", texto)
        cabe = f": con lo que queda cabe un contexto de {int(m.group(1)):,} tokens" if m else ""
        return "kv-corto", f"los pesos cupieron pero el KV cache no alcanza al contexto pedido{cabe}"
    if re.search(r"out of memory|OutOfMemory|cudaMalloc failed|failed to allocate", texto, re.I):
        return "oom", "se acabó la memoria de la GPU al cargar (los pesos no caben)"
    ultima = next((l for l in reversed(lineas) if l.strip()), "")
    return "otro", ultima[:200]


def leer_captura(texto: str) -> dict:
    s = secciones(texto)
    cab = s["cabecera"][0] if s["cabecera"] else ""
    if not cab.startswith(CAB_CAPTURA):
        raise ValueError("no es una captura de laptop/motor.sh (la primera línea debe ser «" + CAB_CAPTURA + " | …»)")
    partes = [p.strip() for p in cab.split("|")]
    conf = dict(kv.split("=", 1) for kv in " ".join(s.get("config", [])).split() if "=" in kv)
    arr = dict(kv.split("=", 1) for kv in " ".join(s.get("arranque", [])).split() if "=" in kv)
    win = {k: leer_windows(s[k][0]) if s.get(k) else None for k in ("windows-antes", "windows-arriba", "windows-despues")}
    antes, arriba = win["windows-antes"], win["windows-arriba"]
    estado = arr.get("estado", "no-arranco")
    out = {"config": partes[2] if len(partes) > 2 else conf.get("config"), "fecha": partes[3] if len(partes) > 3 else None,
           "imagen": conf.get("imagen"), "estado": estado, "segundos": int(arr["segundos"]) if arr.get("segundos", "").isdigit() else None,
           "antes": antes, "arriba": arriba, "despues": win["windows-despues"],
           "motor_mib": arriba["usada_mib"] - antes["usada_mib"] if antes and arriba else None,
           "log": leer_log(s.get("log", []))}
    out["a_la_vez"] = int(conf["a_la_vez"]) if conf.get("a_la_vez", "").isdigit() else None
    out["contexto"] = int(conf["contexto"]) if conf.get("contexto", "").isdigit() else None
    out["kv_tokens"] = out["log"].get("kv_tokens", out["log"].get("n_ctx"))
    if estado != "listo":
        out["por_que"] = list(diagnostico(s.get("error", []) + s.get("log", [])))
    return out


def revisar(cap: dict, carpeta_: str, ficha: dict | None) -> list[str]:
    malo = []
    if cap["config"] != carpeta_:
        malo.append(f"la captura dice «{cap['config']}» y está en entrada/{carpeta_}/: ¿la copiaste a la carpeta equivocada?")
    if ficha and cap["antes"]:
        g = ficha["gpu"]
        if cap["antes"]["nombre"] != g["nombre"] or cap["antes"]["total_mib"] != g["vram_mib"]:
            malo.append(f"la captura es de una {cap['antes']['nombre']} de {cap['antes']['total_mib']:,} MiB y tu ficha dice "
                        f"{g['nombre']} de {g['vram_mib']:,} MiB: es de otra laptop")
    return malo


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
