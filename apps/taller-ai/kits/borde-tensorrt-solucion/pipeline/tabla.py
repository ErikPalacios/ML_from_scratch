"""La tabla exactitud contra latencia, y la decisión: qué engine se lleva la estación 3 («La cámara en tiempo real»).
Lee motores.json y exactitud.json; deja tabla.json, tabla.md y decision.json. En tu Mac, sin paquetes.

    python3 pipeline/tabla.py

Contrato (lo que escribes: fila y decidir; lo demás viene hecho):
- fila(p, motores, exactitud, c) → {precision, valida, motivos[…], qps, gpu_ms, lat_p99_ms, ms_pre, ms_inf, ms_total, ms_total_p99,
  fps_punta, exactitud, caida_pts, acuerdo, paridad_dmax, engine_mib, construir_s, modo, temp_gpu_max, engine_sha256}.
  valida es False (y motivos dice por qué) si: no se construyó o no se midió; la medición es de otro engine o no fue en el modo
  MODO_ENERGIA; la evaluación es de otro engine, es corta (limite) o su paridad no pasa; o es INT8 (sin calibración, sus rangos
  son inventados: la exactitud no dice nada; y si la GPU no tiene INT8 rápido, tampoco gana tiempo).
  ms_pre, ms_inf y ms_total son las medianas (p50) de evaluar.py; fps_punta = 1000 / ms_total; ms_total_p99 de exactitud.json.
- decidir(filas, c) → {elegida, por_que, descartadas{p: motivo}, cumple{fps, latencia}, contra_nvidia}:
  entre las válidas, la de menor ms_total cuya caida_pts ≤ CAIDA_MAX_PTS y acuerdo ≥ ACUERDO_MIN (fp32 es la referencia);
  cumple dice si esa llega a FPS_META y a LAT_META_MS (con el p99); contra_nvidia compara su qps con FPS_NVIDIA.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import DECISION, EXACTITUD, MOTORES, PRECISIONES, TABLA, caso, escribir_json, escribir_texto, lista, sha256_de  # noqa: E402


def fila(p: str, motores: dict, exactitud: dict, c: dict) -> dict:
    k = motores["construcciones"].get(p) or {}
    m = motores["mediciones"].get(p) or {}
    e = exactitud["por_precision"].get(p) or {}
    cap = motores.get("capacidades") or {}
    motivos = []
    if k.get("estado") != "ok":
        motivos.append(f"no se construyó ({k.get('motivo') or 'falta construir-' + p + '.txt'})")
    if not m:
        motivos.append("no se midió (falta medir-" + p + ".txt)")
    else:
        if m.get("estado") != "ok":
            motivos.append("trtexec no terminó de medir")
        if not m.get("mismo_engine"):
            motivos.append("la medición es de otro engine (otra huella que la de construir): mide otra vez")
        if m.get("modo_id") != c["MODO_ENERGIA"]:
            motivos.append(f"se midió en el modo {m.get('modo')} ({m.get('modo_id')}), no en el {c['MODO_ENERGIA']} (MAXN): no se compara")
    if p == "int8":
        motivos.append("INT8 sin calibración: trtexec pone rangos inventados (±2, ±4), así que su exactitud no dice nada")
        if cap.get("fast_int8") is False:
            motivos.append("y esta GPU no tiene INT8 rápido (platform_has_fast_int8 False): no gana tiempo")
    elif not e:
        motivos.append("no se evaluó la exactitud (falta evaluar-" + p + ".txt)")
    else:
        if e.get("motor_sha256") != k.get("engine_sha256"):
            motivos.append("la evaluación es de otro engine (otra huella que la de construir)")
        if e.get("limite"):
            motivos.append(f"la evaluación fue corta (--limite {e['limite']}): faltan fotos")
        if not e.get("paridad_engine", {}).get("ok"):
            pe = e.get("paridad_engine", {})
            motivos.append(f"la paridad del engine no pasa (dmax {pe.get('dmax')} > {pe.get('umbral')}, top-1 igual {pe.get('top1_iguales')}/{pe.get('fotos')})")
    t = e.get("tiempos") or {}
    ms_total = t.get("ms_total", {}).get("p50")
    return {"precision": p, "valida": not motivos, "motivos": motivos, "qps": m.get("qps"), "gpu_ms": (m.get("gpu") or {}).get("mean"),
            "lat_p99_ms": (m.get("latencia") or {}).get("p99"), "ms_pre": t.get("ms_pre", {}).get("p50"), "ms_inf": t.get("ms_inf", {}).get("p50"),
            "ms_total": ms_total, "ms_total_p99": t.get("ms_total", {}).get("p99"),
            "fps_punta": round(1000 / ms_total, 1) if ms_total else None, "exactitud": e.get("exactitud"), "caida_pts": e.get("caida_pts"),
            "acuerdo": (e.get("acuerdo_con_fp32") or {}).get("acuerdo"), "paridad_dmax": (e.get("paridad_engine") or {}).get("dmax"),
            "engine_mib": k.get("engine_mib"), "construir_s": k.get("segundos"), "modo": m.get("modo"), "temp_gpu_max": m.get("temp_gpu_max"),
            "engine_sha256": k.get("engine_sha256")}


def decidir(filas: list[dict], c: dict) -> dict:
    descartadas, buenas = {}, []
    ref_ok = any(f["precision"] == "fp32" and f["valida"] for f in filas)
    for f in filas:
        if not f["valida"]:
            descartadas[f["precision"]] = "; ".join(f["motivos"])
        elif f["precision"] != "fp32" and not ref_ok:
            descartadas[f["precision"]] = "sin una fp32 válida no hay contra qué comparar su exactitud"
        elif f["precision"] != "fp32" and f["caida_pts"] is not None and f["caida_pts"] > c["CAIDA_MAX_PTS"]:
            descartadas[f["precision"]] = f"pierde {f['caida_pts']} puntos de exactitud contra fp32 (se acepta hasta {c['CAIDA_MAX_PTS']})"
        elif f["precision"] != "fp32" and (f["acuerdo"] is None or f["acuerdo"] < c["ACUERDO_MIN"]):
            descartadas[f["precision"]] = f"responde igual que fp32 en {f['acuerdo']} de las fotos (se pide {c['ACUERDO_MIN']})"
        else:
            buenas.append(f)
    if not buenas:
        return {"elegida": None, "por_que": "ninguna precisión pasa: arregla lo que dice «descartadas» y corre otra vez", "descartadas": descartadas,
                "cumple": None, "contra_nvidia": None}
    g = min(buenas, key=lambda f: f["ms_total"])
    otras = [f for f in buenas if f is not g]
    por_que = f"{g['precision']}: {g['ms_total']} ms por foto de punta a punta (p50)"
    if otras:
        por_que += " contra " + ", ".join(f"{f['precision']} {f['ms_total']} ms" for f in otras)
    if g["precision"] != "fp32":
        if g["caida_pts"] is not None:
            cambio = f"pierde {g['caida_pts']:.2f} puntos" if g["caida_pts"] >= 0 else f"gana {-g['caida_pts']:.2f} puntos"
            por_que += f"; {cambio} de exactitud"
        por_que += f"; da la misma respuesta que fp32 en {g['acuerdo']:.2%} de las fotos"
    return {"elegida": g["precision"], "por_que": por_que, "descartadas": descartadas,
            "cumple": {"fps": g["fps_punta"] >= c["FPS_META"], "latencia": g["ms_total_p99"] <= c["LAT_META_MS"],
                       "fps_punta": g["fps_punta"], "ms_total_p99": g["ms_total_p99"], "fps_meta": c["FPS_META"], "lat_meta_ms": c["LAT_META_MS"]},
            "contra_nvidia": {"qps": g["qps"], "fps_nvidia": c["FPS_NVIDIA"], "proporcion": round(g["qps"] / c["FPS_NVIDIA"], 2) if g["qps"] else None}}


# ---------------------------------------------------------------- lo que viene hecho
def markdown(t: dict) -> str:
    d = t["decision"]
    out = [f"# Exactitud contra latencia en la Jetson{' (con MUESTRAS)' if t['muestra'] else ''}", "",
           "| Precisión | Válida | Exactitud | Paridad (dmax) | Preprocesado (ms) | Inferencia (ms) | Total (ms, p50 / p99) | FPS de punta a punta | trtexec (qps) | Engine (MiB) | Construir (s) |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for f in t["filas"]:
        ex = f"{f['exactitud']:.2%}" if f["exactitud"] is not None else "—"
        out.append(f"| {f['precision']} | {'sí' if f['valida'] else 'no'} | {ex} | {f['paridad_dmax'] if f['paridad_dmax'] is not None else '—'} | "
                   f"{f['ms_pre'] or '—'} | {f['ms_inf'] or '—'} | {f['ms_total'] or '—'} / {f['ms_total_p99'] or '—'} | {f['fps_punta'] or '—'} | "
                   f"{f['qps'] or '—'} | {f['engine_mib'] or '—'} | {f['construir_s'] or '—'} |")
    out += ["", f"**Elegida: {d['elegida'] or 'ninguna'}.** {d['por_que']}."]
    if d["cumple"]:
        cu = d["cumple"]
        out.append(f"Meta del caso: ≥ {cu['fps_meta']} FPS → {cu['fps_punta']} ({'sí' if cu['fps'] else 'NO'}); ≤ {cu['lat_meta_ms']} ms → "
                   f"p99 {cu['ms_total_p99']} ms ({'sí' if cu['latencia'] else 'NO'}). Sin la cámara: eso lo mide la estación 3.")
        cn = d["contra_nvidia"]
        out.append(f"trtexec: {cn['qps']} qps contra los {cn['fps_nvidia']} FPS que publica NVIDIA (JetPack 4.2, FP16): {cn['proporcion']}×.")
    if d["descartadas"]:
        out += ["", "## Descartadas", ""] + [f"- **{p}**: {m}" for p, m in d["descartadas"].items()]
    return "\n".join(out) + "\n"


def main() -> None:
    c = caso()
    if not MOTORES.exists() or not EXACTITUD.exists():
        sys.exit("✗ faltan motores.json o exactitud.json: python3 pipeline/motores.py y python3 pipeline/exactitud.py")
    mo, ex = json.loads(MOTORES.read_text()), json.loads(EXACTITUD.read_text())
    filas = [fila(p, mo, ex, c) for p in PRECISIONES if p in mo["construcciones"] or p in mo["mediciones"]]
    d = decidir(filas, c)
    t = {"esquema": "borde/tabla v1", "muestra": mo["muestra"] or ex["muestra"],
         "huellas": {"motores.json": sha256_de(MOTORES), "exactitud.json": sha256_de(EXACTITUD)}, "filas": filas, "decision": d}
    escribir_json(TABLA, t)
    escribir_texto(TABLA.with_suffix(".md"), markdown(t))
    if d["elegida"]:
        f = next(x for x in filas if x["precision"] == d["elegida"])
        e = ex["por_precision"][d["elegida"]]
        escribir_json(DECISION, {"esquema": "borde/decision v1", "muestra": t["muestra"], "para": "estación 3: La cámara en tiempo real",
                                 "precision": d["elegida"], "engine": f"~/dojo/motores/resnet50-{d['elegida']}.engine", "engine_sha256": f["engine_sha256"],
                                 "onnx_sha256": e["contrato"].get("onnx_sha256"), "labels_sha256": e["contrato"].get("labels_sha256"),
                                 "preprocess_sha256": e["versiones"].get("preprocess_sha256"), "ms_pre": f["ms_pre"], "ms_inf": f["ms_inf"],
                                 "ms_total": f["ms_total"], "ms_total_p99": f["ms_total_p99"], "fps_punta": f["fps_punta"],
                                 "exactitud": f["exactitud"], "cumple": d["cumple"], "huella_tabla": sha256_de(TABLA)})
    elif DECISION.exists():
        DECISION.unlink()
    for f in filas:
        print(f"[{f['precision']}] " + (f"{f['ms_total']} ms por foto · {f['fps_punta']} FPS · {f['exactitud']:.2%}" if f["valida"] else "no compite: " + "; ".join(f["motivos"])))
    print(f"{'✓' if d['elegida'] else '✗'} tabla.json, tabla.md" + (" y decision.json" if d["elegida"] else "") + f" · elegida: {d['elegida'] or 'ninguna'}"
          + (" (con MUESTRAS)" if t["muestra"] else ""))


if __name__ == "__main__":
    main()
