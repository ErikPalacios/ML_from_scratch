"""Lee las capturas de la Jetson (capacidades, construir-*, medir-*) y deja motores.json y motores.md: qué sabe hacer la
GPU, cómo salió cada engine y qué tan rápido corre. Corre en tu Mac, solo con la biblioteca estándar.

    python3 pipeline/motores.py

Contrato (lo que escribes: secciones, linea, construccion, rendimiento y capacidades; lo demás viene hecho):
- secciones(texto) → {"cabecera": [la línea #], "nombre": [líneas], …}: cada «### nombre» abre una sección hasta la siguiente;
  las líneas vacías no cuentan; lo que viene después de «### fin» no cuenta.
- linea(l) → {"hora", "nivel", "trt", "msg"} para una línea del log de trtexec («[12/12/2026-11:16:06] [I] [TRT] …»):
  nivel es la letra (I, W, E, V, F), trt dice si el mensaje es de la biblioteca ([TRT]) o de trtexec; None si no es del log.
- construccion(sec, precision) → {precision, estado, tensorrt, gpu, cc, opset, workspace_mib, banderas, calibracion,
  segundos, engine_bytes, engine_sha256, engine_mib, avisos, int8_sin_hardware, ram_pico_mb, motivo}:
  estado «ok» (trtexec PASSED y hay engine), «fallo» (FAILED o código ≠ 0) o «detenido» (construir.sh se detuvo antes: «### alto»).
- rendimiento(sec, precision) → {precision, engine_sha256, modo, modo_id, qps, latencia, gpu, h2d_ms, consultas,
  segundos_medidos, gr3d_pct, temp_gpu_max, estado}: latencia y gpu son {min, max, mean, median, p99} en ms
  (las líneas «Latency:» y «GPU Compute Time:» del resumen de trtexec).
- capacidades(sec) → {tensorrt, fast_fp16, fast_int8, dla, cc, modelo, l4t, modo}.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ENTRADA, MOTORES, PRECISIONES, caso, captura, escribir_json, escribir_texto, leer_texto, sha256_de  # noqa: E402

LOG = re.compile(r"^\[(\d\d/\d\d/\d{4}-\d\d:\d\d:\d\d)\] \[([IWEVF])\] (.*)$")
STATS = re.compile(r"min = ([\d.e+-]+) ms, max = ([\d.e+-]+) ms, mean = ([\d.e+-]+) ms, median = ([\d.e+-]+) ms, percentile\(99%\) = ([\d.e+-]+) ms")


def secciones(texto: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    actual = None
    for l in texto.splitlines():
        if l.startswith("### "):
            actual = l[4:].strip()
            if actual == "fin":
                break
            out[actual] = []
        elif actual is None:
            if l.startswith("# "):
                out["cabecera"] = [l]
        elif l.strip():
            out[actual].append(l)
    return out


def linea(l: str) -> dict | None:
    m = LOG.match(l)
    if not m:
        return None
    msg = m.group(3)
    trt = msg.startswith("[TRT] ")
    return {"hora": m.group(1), "nivel": m.group(2), "trt": trt, "msg": msg[6:] if trt else msg}


def _valor(lineas: list[str], prefijo: str) -> str | None:
    for l in lineas:
        if l.startswith(prefijo):
            return l[len(prefijo):].strip()
    return None


def _mib(lineas: list[str], clave: str) -> int | None:
    v = _valor(lineas, clave)
    return int(v.split()[0]) // 1024 if v else None


def _ram_pico(tegra: list[str]) -> int | None:
    usados = [int(m.group(1)) for l in tegra if (m := re.match(r"RAM (\d+)/\d+MB", l))]
    return max(usados) if usados else None


def construccion(sec: dict, precision: str) -> dict:
    out = {"precision": precision, "estado": None, "tensorrt": None, "gpu": None, "cc": None, "opset": None, "workspace_mib": None,
           "banderas": None, "calibracion": None, "segundos": None, "engine_bytes": None, "engine_sha256": None, "engine_mib": None,
           "avisos": [], "int8_sin_hardware": False, "ram_pico_mb": None, "motivo": None}
    o = _valor(sec.get("onnx", []), "opset ")
    out["opset"] = int(o) if o else None
    if "alto" in sec:
        out["estado"], out["motivo"] = "detenido", " ".join(sec["alto"])
        return out
    log = [x for x in (linea(l) for l in sec.get("trtexec", [])) if x]
    msgs = [x["msg"] for x in log]
    out["tensorrt"] = _valor(msgs, "TensorRT version: ")
    out["gpu"] = _valor(msgs, "Selected Device: ")
    out["cc"] = _valor(msgs, "Compute Capability: ")
    w = _valor(msgs, "Workspace: ")
    out["workspace_mib"] = int(w.split()[0]) if w else None
    out["banderas"] = _valor(msgs, "Precision: ")
    out["calibracion"] = _valor(msgs, "Calibration: ") or None
    b = _valor(msgs, "Engine built in ")
    out["segundos"] = float(b.split()[0]) if b else None
    m = _valor(msgs, "Loaded engine size: ")
    out["engine_mib"] = int(m.split()[0]) if m else None
    out["avisos"] = [x["msg"] for x in log if x["nivel"] in ("W", "E")]
    out["int8_sin_hardware"] = any("without native Int8 support" in a for a in out["avisos"])
    eng = sec.get("engine", [])
    nb, sh = _valor(eng, "bytes "), _valor(eng, "sha256 ")
    out["engine_bytes"] = int(nb) if nb else None
    out["engine_sha256"] = sh
    out["ram_pico_mb"] = _ram_pico(sec.get("tegrastats", []))
    codigo = (sec.get("codigo") or ["?"])[0]
    paso = any(l.startswith("&&&& PASSED") for l in sec.get("trtexec", []))
    if paso and codigo == "0" and sh:
        out["estado"] = "ok"
    else:
        out["estado"] = "fallo"
        errores = [x["msg"] for x in log if x["nivel"] in ("E", "F")]
        out["motivo"] = errores[-1] if errores else f"trtexec salió con código {codigo}"
    return out


def _stats(msgs: list[str], prefijo: str) -> dict | None:
    v = _valor(msgs, prefijo)
    m = STATS.search(v or "")
    if not m:
        return None
    return dict(zip(("min", "max", "mean", "median", "p99"), (float(x) for x in m.groups())))


def rendimiento(sec: dict, precision: str) -> dict:
    log = [x for x in (linea(l) for l in sec.get("trtexec", [])) if x]
    msgs = [x["msg"] for x in log]
    nv = sec.get("nvpmodel", [])
    modo = next((l.split(":", 1)[1].strip() for l in nv if l.startswith("NV Power Mode:")), None)
    modo_id = next((int(l) for l in nv if l.strip().isdigit()), None)
    q = _valor(msgs, "Throughput: ")
    t = re.match(r"(\d+) queries over ([\d.]+) s", _valor(msgs, "Timing trace has ") or "")
    h2d = _stats(msgs, "H2D Latency: ")
    tegra = sec.get("tegrastats", [])
    gr3d = [int(m.group(1)) for l in tegra if (m := re.search(r"GR3D_FREQ (\d+)%", l))]
    temps = [float(m.group(1)) for l in tegra if (m := re.search(r"GPU@([\d.]+)C", l))]
    paso = any(l.startswith("&&&& PASSED") for l in sec.get("trtexec", []))
    return {"precision": precision, "engine_sha256": _valor(sec.get("engine", []), "sha256 "), "modo": modo, "modo_id": modo_id,
            "qps": float(q.split()[0]) if q else None, "latencia": _stats(msgs, "Latency: "), "gpu": _stats(msgs, "GPU Compute Time: "),
            "h2d_ms": h2d["mean"] if h2d else None, "consultas": int(t.group(1)) if t else None,
            "segundos_medidos": float(t.group(2)) if t else None, "gr3d_pct": round(sum(gr3d) / len(gr3d), 1) if gr3d else None,
            "temp_gpu_max": max(temps) if temps else None, "estado": "ok" if paso and (sec.get("codigo") or ["?"])[0] == "0" else "fallo"}


def capacidades(sec: dict) -> dict:
    b = sec.get("builder", [])
    si = lambda k: (_valor(b, k + " ") == "True") if _valor(b, k + " ") is not None else None  # noqa: E731
    dla = _valor(b, "num_DLA_cores ")
    nv = sec.get("nvpmodel", [])
    return {"tensorrt": _valor(sec.get("tensorrt", []), "version "), "fast_fp16": si("platform_has_fast_fp16"),
            "fast_int8": si("platform_has_fast_int8"), "dla": int(dla) if dla else None,
            "cc": _valor(sec.get("cuda", []), "compute_capability "), "modelo": (sec.get("modelo") or [None])[0],
            "l4t": (sec.get("l4t") or [None])[0], "modo": next((l.split(":", 1)[1].strip() for l in nv if l.startswith("NV Power Mode:")), None)}


# ---------------------------------------------------------------- lo que viene hecho
def todo(c: dict, archivos: dict | None = None) -> dict:
    """archivos: {nombre de captura: ruta} para cambiar alguna (verificar.py prueba así las variantes); si no, entrada/."""
    de = lambda n: (archivos or {}).get(n) or captura(n)  # noqa: E731
    out = {"esquema": "borde/motores v1", "muestra": False, "huellas": {}, "capacidades": None, "construcciones": {}, "mediciones": {}}
    p = de("capacidades")
    if p.exists():
        t = leer_texto(p)
        out["capacidades"] = capacidades(secciones(t))
        out["huellas"]["capacidades"] = sha256_de(p)
        out["muestra"] |= "MUESTRA" in t.splitlines()[0]
    for pr in PRECISIONES:
        for tipo, f, dest in (("construir", construccion, "construcciones"), ("medir", rendimiento, "mediciones")):
            p = de(f"{tipo}-{pr}")
            if p.exists():
                t = leer_texto(p)
                out[dest][pr] = f(secciones(t), pr)
                out["huellas"][f"{tipo}-{pr}"] = sha256_de(p)
                out["muestra"] |= "MUESTRA" in t.splitlines()[0]
    for pr, m in out["mediciones"].items():
        k = out["construcciones"].get(pr) or {}
        m["mismo_engine"] = bool(k.get("engine_sha256")) and k.get("engine_sha256") == m.get("engine_sha256")
    return out


def markdown(r: dict, c: dict) -> str:
    cap = r["capacidades"] or {}
    out = [f"# Los engines de TensorRT{' (con MUESTRAS)' if r['muestra'] else ''}", "",
           f"TensorRT {cap.get('tensorrt')} · {cap.get('modelo')} · compute capability {cap.get('cc')} · FP16 rápido: "
           f"{cap.get('fast_fp16')} · INT8 rápido: {cap.get('fast_int8')} · DLA: {cap.get('dla')}", "",
           "| Precisión | Estado | Construir (s) | Engine (MiB) | qps | Latencia media (ms) | p99 (ms) | Modo | GPU máx (°C) | Mismo engine |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for p in PRECISIONES:
        k, m = r["construcciones"].get(p), r["mediciones"].get(p)
        if not k and not m:
            continue
        k, m = k or {}, m or {}
        lat = m.get("latencia") or {}
        out.append(f"| {p} | {k.get('estado', '—')} | {k.get('segundos') or '—'} | {k.get('engine_mib') or '—'} | {m.get('qps') or '—'} | "
                   f"{lat.get('mean', '—')} | {lat.get('p99', '—')} | {m.get('modo') or '—'} | {m.get('temp_gpu_max') or '—'} | "
                   f"{'sí' if m.get('mismo_engine') else 'no'} |")
    avisos = [(p, a) for p, k in r["construcciones"].items() for a in k.get("avisos", [])]
    if avisos:
        out += ["", "## Lo que avisó TensorRT", ""] + [f"- **{p}**: {a}" for p, a in avisos]
    detenidos = [(p, k["motivo"]) for p, k in r["construcciones"].items() if k["estado"] != "ok"]
    if detenidos:
        out += ["", "## No se construyó", ""] + [f"- **{p}**: {m}" for p, m in detenidos]
    return "\n".join(out) + "\n"


def main() -> None:
    c = caso()
    if not any(ENTRADA.glob("construir-*.txt")):
        sys.exit("✗ no hay capturas en entrada/: bash mac/traer.sh (o las MUESTRAS del kit)")
    r = todo(c)
    escribir_json(MOTORES, r)
    escribir_texto(MOTORES.with_suffix(".md"), markdown(r, c))
    for p in PRECISIONES:
        k, m = r["construcciones"].get(p), r["mediciones"].get(p)
        if k:
            dice = f"{k['estado']}" + (f" en {k['segundos']:.0f} s · {k['engine_mib']} MiB" if k["estado"] == "ok" else f": {k['motivo']}")
            if m:
                dice += f" · {m['qps']} qps · {m['latencia']['mean']:.1f} ms de media · modo {m['modo']}" + ("" if m["mismo_engine"] else " · ¡OTRO engine!")
            print(f"[{p}] {dice}")
    print(f"✓ motores.json y motores.md{' (con MUESTRAS)' if r['muestra'] else ''}")


if __name__ == "__main__":
    main()
