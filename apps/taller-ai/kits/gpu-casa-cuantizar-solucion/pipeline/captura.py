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
    if estado != "listo":
        out["por_que"] = list(diagnostico(s.get("error", []) + s.get("log", [])))
    return out


def leer_bench(texto: str) -> dict:
    s = secciones(texto)
    if not (s["cabecera"] and s["cabecera"][0].startswith(CAB_BENCH)):
        raise ValueError("no es una captura de laptop/bench.sh (la primera línea debe ser «" + CAB_BENCH + " | …»)")
    tabla = s.get("tabla", [])
    filas, cols, build = [], None, None
    for l in tabla:
        if m := re.match(r"build:? ([0-9a-f]+) \((\d+)\)", l):
            build = f"{m.group(1)} ({m.group(2)})"
            continue
        celdas = [c.strip() for c in l.strip().strip("|").split("|")]
        if cols is None:
            cols = celdas
            continue
        if set("".join(celdas)) <= set("-: "):
            continue
        f = dict(zip(cols, celdas))
        m = re.match(r"([\d.]+)\s*±\s*([\d.]+)", f.get("t/s", ""))
        if m:
            filas.append({"fa": int(f.get("fa", "0")), "prueba": f.get("test"), "tps": float(m.group(1)), "mas_menos": float(m.group(2))})
    if not filas:
        raise ValueError("la captura de bench no trae la tabla de llama-bench (¿falló? lee su sección error)")
    dur = " ".join(s.get("duracion", []))
    disp = " ".join(s.get("dispositivo", [])).strip()
    if m := re.search(r"Device \d+: (.+?), compute capability", disp):      # llama-bench con CUDA: «Device 0: NVIDIA …, compute capability 7.5»
        disp = m.group(1)
    return {"dispositivo": disp or None, "build": build,
            "segundos": int(dur.split("=")[1]) if dur.startswith("segundos=") else None, "filas": filas}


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
    if not sys.argv[1:] and BENCH.exists():
        b = leer_bench(leer_texto(BENCH))
        print(f"bench ({b['dispositivo'] or 'sin dispositivo'}, build {b['build']}):")
        for f in b["filas"]:
            print(f"  {f['prueba']} {'con' if f['fa'] else 'sin'} flash attention: {f['tps']:,.2f} ± {f['mas_menos']:.2f} tokens/s")
