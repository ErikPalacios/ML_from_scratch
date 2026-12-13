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
    raise NotImplementedError("paso 3: secciones")


def linea(l: str) -> dict | None:
    raise NotImplementedError("paso 4: linea")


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
    raise NotImplementedError("paso 4: construccion")


def _stats(msgs: list[str], prefijo: str) -> dict | None:
    v = _valor(msgs, prefijo)
    m = STATS.search(v or "")
    if not m:
        return None
    return dict(zip(("min", "max", "mean", "median", "p99"), (float(x) for x in m.groups())))


def rendimiento(sec: dict, precision: str) -> dict:
    raise NotImplementedError("paso 5: rendimiento")


def capacidades(sec: dict) -> dict:
    raise NotImplementedError("paso 3: capacidades")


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
