"""El presupuesto: cada corrida en tiempo real contra la meta del caso, y la decisión de cómo se queda la cámara (fuente y
preprocesado) para la estación 4 «4 GB para todo». Lee tiempos.json, veredictos.json y entrada/estacion2/decision.json;
deja presupuesto.json, presupuesto.md y decision.json. En tu Mac, sin paquetes.

    python3 pipeline/presupuesto.py

Contrato (lo que escribes: fila y decidir; lo demás viene hecho):
- fila(corrida, tiempos, veredictos, e2, c) → {corrida, fuente, pre, valida, motivos[…], fps_punta, ms_total_p50, ms_total_p99,
  latencia_ms, cuello, ram_pico_mb, gr3d_media, modo, falsos_ok, exactitud_productos, engine_sha256}, para una corrida en tiempo
  real (las --cada-cuadro no compiten: miden exactitud, no tiempo). falsos_ok y exactitud_productos son los del video con el
  MISMO preprocesado (video-cpu para camara-cpu, video-vic para camara-vic). valida es False (y motivos dice por qué) si: se
  detuvo; el engine no es el de la estación 2 (e2["engine_sha256"]); no se midió en el modo MODO_ENERGIA; hay cola; no llega a
  FPS_META; latencia_ms > LAT_META_MS; no hay video con ese preprocesado para saber sus falsos ok; o falsos_ok > FALSOS_OK_MAX.
- decidir(filas, c) → {elegida, por_que, descartadas{corrida: motivos unidos con «; »}}: entre las válidas, la de más FPS de punta
  a punta; con un empate, la de cámara antes que la de video. Sin válidas: elegida None.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import DECISION, ESTACION2, PRESUPUESTO, TIEMPOS, VEREDICTOS, caso, escribir_json, escribir_texto, sha256_de  # noqa: E402


def fila(corrida: str, tiempos: dict, veredictos: dict, e2: dict, c: dict) -> dict:
    t = tiempos["corridas"][corrida]
    v = veredictos["corridas"].get(f"video-{t['pre']}")
    motivos = []
    if t["estado"] != "ok":
        motivos.append(f"se detuvo: {t['cola']['por_que']}")
    else:
        if t["engine_sha256"] != e2.get("engine_sha256"):
            motivos.append("el engine no es el de la estación 2 (otra huella que la de decision.json): llévalo y corre otra vez")
        if t["modo_id"] != c["MODO_ENERGIA"]:
            motivos.append(f"se midió en el modo {t['modo']} ({t['modo_id']}), no en el {c['MODO_ENERGIA']} (MAXN)")
        if t["cola"]["hay"]:
            motivos.append(f"hay cola: {t['cola']['retraso_final_s']} s de retraso al final (la cadena no tira cuadros viejos)")
        if t["fps_punta"] < c["FPS_META"]:
            motivos.append(f"{t['fps_punta']} FPS de punta a punta, y la meta es ≥ {c['FPS_META']}")
        if t["latencia_ms"] > c["LAT_META_MS"]:
            motivos.append(f"latencia ≈ {t['latencia_ms']} ms (p99 de total + un periodo), y la meta es ≤ {c['LAT_META_MS']}")
    if v is None:
        motivos.append(f"sin video con --pre {t['pre']}: no se sabe cuántos productos equivocados deja pasar (correr-video-{t['pre']})")
    elif len(v["falsos_ok"]) > c["FALSOS_OK_MAX"]:
        motivos.append(f"deja pasar {len(v['falsos_ok'])} producto(s) equivocado(s) con el video (falsos ok {v['falsos_ok']})")
    ok = t["estado"] == "ok"
    return {"corrida": corrida, "fuente": t["fuente"], "pre": t["pre"], "valida": not motivos, "motivos": motivos,
            "fps_punta": t["fps_punta"], "ms_total_p50": t["partes"]["total"]["p50"] if ok else None,
            "ms_total_p99": t["partes"]["total"]["p99"] if ok else None, "latencia_ms": t["latencia_ms"], "cuello": t["cuello"],
            "ram_pico_mb": (t["tegra"] or {}).get("ram_pico_mb"), "gr3d_media": (t["tegra"] or {}).get("gr3d_media"), "modo": t["modo"],
            "falsos_ok": len(v["falsos_ok"]) if v else None, "exactitud_productos": v["exactitud_productos"] if v else None,
            "engine_sha256": t["engine_sha256"]}


def decidir(filas: list[dict], c: dict) -> dict:
    buenas = [f for f in filas if f["valida"]]
    descartadas = {f["corrida"]: "; ".join(f["motivos"]) for f in filas if not f["valida"]}
    if not buenas:
        return {"elegida": None, "por_que": "ninguna corrida cumple: arregla lo que dice «descartadas» y corre otra vez", "descartadas": descartadas}
    g = max(buenas, key=lambda f: (f["fps_punta"], f["fuente"] == "camara"))
    otras = [f for f in buenas if f is not g]
    por_que = f"{g['corrida']}: {g['fps_punta']} FPS de punta a punta, latencia ≈ {g['latencia_ms']} ms, {g['falsos_ok']} falsos ok"
    if otras:
        por_que += " (también cumple " + ", ".join(f"{f['corrida']} a {f['fps_punta']} FPS" for f in otras) + ")"
    return {"elegida": g["corrida"], "por_que": por_que, "descartadas": descartadas}


# ---------------------------------------------------------------- lo que viene hecho
def todo(c: dict, tiempos: dict, veredictos: dict, e2: dict) -> dict:
    filas = [fila(k, tiempos, veredictos, e2, c) for k, t in tiempos["corridas"].items() if not t["cada_cuadro"]]
    return {"filas": filas, "decision": decidir(filas, c)}


def markdown(p: dict) -> str:
    d = p["decision"]
    out = [f"# El presupuesto de la cámara{' (con MUESTRAS)' if p['muestra'] else ''}", "",
           "| Corrida | Válida | FPS de punta a punta | total (p50 / p99 ms) | Latencia estimada | Cuello | Falsos ok (video) | Productos bien | RAM pico (MB) |",
           "|---|---|---|---|---|---|---|---|---|"]
    for f in p["filas"]:
        ex = f"{f['exactitud_productos']:.1%}" if f["exactitud_productos"] is not None else "—"
        out.append(f"| {f['corrida']} | {'sí' if f['valida'] else 'no'} | {f['fps_punta'] or '—'} | {f['ms_total_p50'] or '—'} / {f['ms_total_p99'] or '—'} | "
                   f"{f['latencia_ms'] or '—'} ms | {f['cuello'] or '—'} | {f['falsos_ok'] if f['falsos_ok'] is not None else '—'} | {ex} | "
                   f"{f['ram_pico_mb'] or '—'} |")
    out += ["", f"**Elegida: {d['elegida'] or 'ninguna'}.** {d['por_que']}.",
            f"Meta del caso: ≥ {p['meta']['fps']} FPS, ≤ {p['meta']['lat_ms']} ms de la foto al veredicto, {p['meta']['falsos_ok_max']} falsos ok."]
    if d["descartadas"]:
        out += ["", "## Descartadas", ""] + [f"- **{k}**: {m}" for k, m in d["descartadas"].items()]
    return "\n".join(out) + "\n"


def main() -> None:
    c = caso()
    for p, como in ((TIEMPOS, "python3 pipeline/tiempos.py"), (VEREDICTOS, "python3 pipeline/veredictos.py"), (ESTACION2 / "decision.json", "cópiala de la estación 2")):
        if not p.exists():
            sys.exit(f"✗ falta {p.relative_to(RAIZ)}: {como}")
    t, v = json.loads(TIEMPOS.read_text()), json.loads(VEREDICTOS.read_text())
    e2 = json.loads((ESTACION2 / "decision.json").read_text())
    r = todo(c, t, v, e2)
    p = {"esquema": "borde/presupuesto v1", "muestra": t["muestra"] or v["muestra"] or bool(e2.get("muestra")),
         "huellas": {"tiempos.json": sha256_de(TIEMPOS), "veredictos.json": sha256_de(VEREDICTOS), "decision-estacion2.json": sha256_de(ESTACION2 / "decision.json")},
         "meta": {"fps": c["FPS_META"], "lat_ms": c["LAT_META_MS"], "falsos_ok_max": c["FALSOS_OK_MAX"]}, **r}
    escribir_json(PRESUPUESTO, p)
    escribir_texto(PRESUPUESTO.with_suffix(".md"), markdown(p))
    d = p["decision"]
    if d["elegida"]:
        f = next(x for x in p["filas"] if x["corrida"] == d["elegida"])
        tc = t["corridas"][d["elegida"]]
        escribir_json(DECISION, {"esquema": "borde/camara v1", "muestra": p["muestra"], "para": "estación 4: 4 GB para todo",
                                 "fuente": f["fuente"], "pre": f["pre"], "gst": tc["gst"],
                                 "captura": {"ancho": c["CAP_ANCHO"], "alto": c["CAP_ALTO"], "fps": c["CAP_FPS"], "flip": c["CAP_FLIP"]},
                                 "voto": {"umbral": c["UMBRAL_P"], "ventana": c["VOTO_VENTANA"]},
                                 "ms": {k: tc["partes"][k]["p50"] for k in ("espera", "pre", "inf", "pos", "total")}, "ms_total_p99": f["ms_total_p99"],
                                 "fps_punta": f["fps_punta"], "latencia_ms": f["latencia_ms"], "ram_pico_mb": f["ram_pico_mb"],
                                 "falsos_ok": f["falsos_ok"], "exactitud_productos": f["exactitud_productos"], "engine_sha256": f["engine_sha256"],
                                 "labels_sha256": tc["labels_sha256"], "preprocess_sha256": tc["preprocess_sha256"],
                                 "huella_presupuesto": sha256_de(PRESUPUESTO)})
    elif DECISION.exists():
        DECISION.unlink()
    for f in p["filas"]:
        print(f"[{f['corrida']}] " + (f"{f['fps_punta']} FPS · latencia ≈ {f['latencia_ms']} ms · falsos ok {f['falsos_ok']}" if f["valida"]
                                       else "no cumple: " + "; ".join(f["motivos"])))
    print(f"{'✓' if d['elegida'] else '✗'} presupuesto.json, presupuesto.md" + (" y decision.json" if d["elegida"] else "") +
          f" · elegida: {d['elegida'] or 'ninguna'}" + (" (con MUESTRAS)" if p["muestra"] else ""))


if __name__ == "__main__":
    main()
