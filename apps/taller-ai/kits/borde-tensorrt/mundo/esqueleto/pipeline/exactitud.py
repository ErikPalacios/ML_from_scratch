"""Lee las capturas de evaluar.py (evaluar-fp32, evaluar-fp16) contra el contrato de la estación 4 y deja exactitud.json y
exactitud.md: qué tanto acierta cada engine, si da lo mismo que PyTorch, y cuánto tarda cada foto. En tu Mac, sin paquetes.

    python3 pipeline/exactitud.py

Contrato (lo que escribes: leer_evaluar, exactitud, paridad y acuerdo; lo demás viene hecho):
- leer_evaluar(sec) → {precision, limite, motor_sha256, versiones{…}, contrato{…}, paridad_engine{ruta: logits},
  paridad{ruta: logits}, preprocesado[{ruta, dmax, dmedia}], predicciones[{ruta, label, top1, logit, ms_pre, ms_inf}]}.
  sec es secciones() de pipeline/motores.py.
- exactitud(predicciones, labels) → {fotos, aciertos, exactitud, por_clase{clase: {fotos, aciertos, exactitud}},
  confusiones[[real, predicha, n], …]} (las confusiones de mayor a menor, sin las que van bien).
- paridad(logits, referencia) → {fotos, dmax, top1_iguales}: logits {ruta: [13]} contra paridad.json ({fotos: [{ruta, logits}]}).
  dmax es la diferencia más grande entre dos logits de la misma foto y la misma clase.
- acuerdo(a, b) → {fotos, iguales, acuerdo, distintas[ruta…]}: dos listas de predicciones (de las mismas fotos), ¿mismo top1?
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import CONTRATO, EXACTITUD, caso, captura, escribir_json, escribir_texto, leer_texto, lista, sha256_de  # noqa: E402
from motores import secciones  # noqa: E402


def leer_evaluar(sec: dict) -> dict:
    raise NotImplementedError("paso 6: leer_evaluar")


def exactitud(predicciones: list[dict], labels: list[str]) -> dict:
    raise NotImplementedError("paso 6: exactitud")


def paridad(logits: dict, referencia: dict) -> dict:
    raise NotImplementedError("paso 6: paridad")


def acuerdo(a: list[dict], b: list[dict]) -> dict:
    raise NotImplementedError("paso 6: acuerdo")


# ---------------------------------------------------------------- lo que viene hecho
def percentil(v: list[float], q: float) -> float | None:
    v = sorted(v)
    return round(v[min(len(v) - 1, int(q * len(v)))], 2) if v else None


def tiempos(preds: list[dict]) -> dict:
    out = {}
    for k in ("ms_pre", "ms_inf"):
        v = [p[k] for p in preds]
        out[k] = {"media": round(sum(v) / len(v), 2) if v else None, "p50": percentil(v, 0.5), "p99": percentil(v, 0.99)}
    tot = [p["ms_pre"] + p["ms_inf"] for p in preds]
    out["ms_total"] = {"media": round(sum(tot) / len(tot), 2) if tot else None, "p50": percentil(tot, 0.5), "p99": percentil(tot, 0.99)}
    return out


def todo(c: dict, archivos: dict | None = None, contrato: Path = CONTRATO) -> dict:
    """archivos: {nombre de captura: ruta} para cambiar alguna (verificar.py prueba así las variantes); si no, entrada/."""
    labels = json.loads((contrato / "labels.json").read_text())
    ref = json.loads((contrato / "paridad.json").read_text())
    imagenet = bool(json.loads((contrato / "export.json").read_text()).get("imagenet"))
    out = {"esquema": "borde/exactitud v1", "muestra": False, "imagenet": imagenet, "huellas": {}, "por_precision": {}}
    evals = {}
    for p in lista(c["PRECISIONES"]):
        cap = (archivos or {}).get(f"evaluar-{p}") or captura(f"evaluar-{p}")
        if not cap.exists():
            continue
        t = leer_texto(cap)
        out["muestra"] |= "MUESTRA" in t.splitlines()[0]
        out["huellas"][f"evaluar-{p}"] = sha256_de(cap)
        e = evals[p] = leer_evaluar(secciones(t))
        pe, pp = paridad(e["paridad_engine"], ref), paridad(e["paridad"], ref)
        dmax_ok = c["PARIDAD_FP32_DMAX"] if p == "fp32" else c["PARIDAD_FP16_DMAX"]
        out["por_precision"][p] = {
            "motor_sha256": e["motor_sha256"], "limite": e["limite"], "versiones": e["versiones"], "contrato": e["contrato"],
            # plan B (ResNet-50 de ImageNet): sus 1,000 clases no son las 13 del súper; no hay exactitud que medir
            **({"fotos": len(e["predicciones"]), "aciertos": None, "exactitud": None, "por_clase": {}, "confusiones": []} if imagenet
               else exactitud(e["predicciones"], labels)),
            "paridad_engine": {**pe, "umbral": dmax_ok, "ok": pe["dmax"] <= dmax_ok and pe["top1_iguales"] == pe["fotos"]},
            "paridad_punta": pp,
            "preprocesado": {"dmax": max((x["dmax"] for x in e["preprocesado"]), default=None),
                             "dmedia": round(sum(x["dmedia"] for x in e["preprocesado"]) / max(1, len(e["preprocesado"])), 6)},
            "tiempos": tiempos(e["predicciones"]),
        }
    if "fp32" in evals:
        for p in evals:
            if p != "fp32":
                a = acuerdo(evals["fp32"]["predicciones"], evals[p]["predicciones"])
                out["por_precision"][p]["acuerdo_con_fp32"] = a
                e32, ep = out["por_precision"]["fp32"]["exactitud"], out["por_precision"][p]["exactitud"]
                out["por_precision"][p]["caida_pts"] = None if imagenet else round(100 * (e32 - ep), 2)
    return out


def markdown(r: dict, c: dict) -> str:
    out = [f"# Exactitud y paridad en la Jetson{' (con MUESTRAS)' if r['muestra'] else ''}", "",
           "| Precisión | Fotos | Exactitud | Paridad del engine (dmax) | Top-1 = PyTorch | Punta a punta (dmax) | Preprocesado (ms, p50) | Inferencia (ms, p50) |",
           "|---|---|---|---|---|---|---|---|"]
    for p, e in r["por_precision"].items():
        ex = f"{e['exactitud']:.2%}" if e["exactitud"] is not None else "— (ImageNet)"
        out.append(f"| {p} | {e['fotos']} | {ex} | {e['paridad_engine']['dmax']} ({'ok' if e['paridad_engine']['ok'] else 'NO'}, ≤ "
                   f"{e['paridad_engine']['umbral']}) | {e['paridad_engine']['top1_iguales']}/{e['paridad_engine']['fotos']} | "
                   f"{e['paridad_punta']['dmax']} | {e['tiempos']['ms_pre']['p50']} | {e['tiempos']['ms_inf']['p50']} |")
    for p, e in r["por_precision"].items():
        if "acuerdo_con_fp32" in e:
            a = e["acuerdo_con_fp32"]
            out += ["", f"**{p} contra fp32:** {a['iguales']}/{a['fotos']} fotos con la misma respuesta ({a['acuerdo']:.2%})"
                        + (f"; exactitud: {e['caida_pts']:.2f} puntos menos." if e["caida_pts"] is not None else ".")]
            out += [f"- distinta: `{x}`" for x in a["distintas"][:10]]
    for p, e in r["por_precision"].items():
        out += ["", f"## {p}: lo que más confunde", ""] + [f"- {real} → {pred}: {n}" for real, pred, n in e["confusiones"][:6]]
    return "\n".join(out) + "\n"


def main() -> None:
    c = caso()
    if not (CONTRATO / "paridad.json").exists():
        sys.exit("✗ falta entrada/contrato/: bash mac/llevar.sh ~/dojo-a4 (o las MUESTRAS del kit)")
    r = todo(c)
    if not r["por_precision"]:
        sys.exit("✗ no hay capturas de evaluar.py en entrada/: bash mac/traer.sh")
    escribir_json(EXACTITUD, r)
    escribir_texto(EXACTITUD.with_suffix(".md"), markdown(r, c))
    for p, e in r["por_precision"].items():
        extra = f" · {e['acuerdo_con_fp32']['iguales']}/{e['fotos']} igual que fp32" if "acuerdo_con_fp32" in e else ""
        bien = f"{e['aciertos']}/{e['fotos']} bien ({e['exactitud']:.2%})" if e["exactitud"] is not None else f"{e['fotos']} fotos (ImageNet: sin exactitud)"
        print(f"[{p}] {bien} · paridad del engine dmax {e['paridad_engine']['dmax']} "
              f"({'ok' if e['paridad_engine']['ok'] else 'NO'}) · punta a punta dmax {e['paridad_punta']['dmax']}{extra}")
    print(f"✓ exactitud.json y exactitud.md{' (con MUESTRAS)' if r['muestra'] else ''}")


if __name__ == "__main__":
    main()
