"""Paso 8: los pesos entrenados → modelo/model.onnx con opset ≤ 13 (lo que entiende TensorRT 8.2 en la Jetson Nano), su
paridad contra PyTorch, y todo lo que viaja con él a la rama «IA en el borde». Corre en tu Mac, en la CPU.

    python pipeline/exportar.py                                  # los pesos de la laptop (FP16) si ya los trajiste; si no, los de la Mac
    python pipeline/exportar.py --pesos corridas/laptop-fp32/pesos.pt

Contrato (lo que escribes: cargar, exportar, opset_escrito, revisar y paridad; lo demás viene hecho):
- cargar(ruta, labels) → (modelo, meta): la ResNet-50 sin pesos de ImageNet (construir(clases, None) de entrenar.py) con el
  state_dict de pesos.pt, en eval(). ValueError si meta["labels"] no es `labels` (CLASES_GRUESAS en su orden): la salida 3
  dejaría de ser Soy-Milk, y la Jetson diría otra clase sin que nada truene.
- exportar(modelo, ruta, opset, exportador): torch.onnx.export con una foto de [1, 3, 224, 224], entrada «input», salida
  «logits», el eje 0 (batch) dinámico («batch») y opset_version=opset. exportador «clasico» = dynamo=False (el TorchScript, el
  único que escribe opset 13 en PyTorch 2.15); «dynamo» = dynamo=True (el de omisión desde la 2.9). Otro: ValueError.
- opset_escrito(ruta) → int: el opset del dominio ONNX ('' o 'ai.onnx') que dice EL ARCHIVO. Lo que pediste no cuenta: cuenta
  lo que quedó escrito.
- revisar(ruta, opset_max) → {opset, entrada, salida, nodos}: onnx.checker con full_check; ValueError si el opset escrito pasa
  de opset_max, si la entrada no es «input» [batch, 3, 224, 224] o la salida no es «logits» [batch, clases].
- paridad(modelo, ruta, x, dmax) → {fotos, batch1: {top1_iguales, dmax}, batchN: {…}, ok}: los logits de PyTorch (FP32, con
  torch.inference_mode) contra los de ONNX Runtime en la CPU (FP32), con las fotos `x` (float32 [n, 3, 224, 224]) de una en una
  (batch 1) y todas juntas (batch n). ok = el mismo top-1 en todas y la diferencia máxima ≤ dmax en los dos.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
import warnings
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from entrenar import construir  # noqa: E402

from mundo.comun import CORRIDAS, LABELS, MANIFEST, MODELO, caso, dataset_dir, escribir_json, sha256_de  # noqa: E402
from mundo.preprocess import preprocess, receta  # noqa: E402


# ---------------------------------------------------------------- lo que escribes
def cargar(ruta: Path, labels: list[str]):
    d = torch.load(ruta, map_location="cpu", weights_only=True)
    meta = d["meta"]
    if meta["labels"] != labels:
        raise ValueError(f"{ruta} se entrenó con las clases en otro orden: {meta['labels'][:4]}… y caso.env dice {labels[:4]}…; "
                         "la salida k del modelo dejaría de ser labels[k]")
    modelo = construir(len(labels), None)
    modelo.load_state_dict(d["state_dict"])
    return modelo.eval(), meta


def exportar(modelo, ruta: Path, opset: int, exportador: str) -> None:
    if exportador not in ("clasico", "dynamo"):
        raise ValueError(f"exportador «{exportador}»: es «clasico» o «dynamo»")
    for nombre in ("onnxscript", "torch.onnx._internal.exporter._registration"):   # el ruido del exportador nuevo
        logging.getLogger(nombre).setLevel(logging.CRITICAL)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        torch.onnx.export(modelo.eval(), (torch.zeros(1, 3, 224, 224),), str(ruta), dynamo=exportador == "dynamo", opset_version=opset,
                          input_names=["input"], output_names=["logits"], verbose=False, dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}})


def opset_escrito(ruta: Path) -> int:
    return next(o.version for o in onnx.load(str(ruta), load_external_data=False).opset_import if o.domain in ("", "ai.onnx"))


def revisar(ruta: Path, opset_max: int) -> dict:
    m = onnx.load(str(ruta))
    onnx.checker.check_model(m, full_check=True)
    op = opset_escrito(ruta)
    if op > opset_max:
        raise ValueError(f"el archivo dice opset {op} y la Jetson (TensorRT 8.2) entiende hasta el {opset_max}: su parser lo rechazaría")
    forma = lambda v: [d.dim_param or d.dim_value for d in v.type.tensor_type.shape.dim]   # noqa: E731
    ent, sal = m.graph.input[0], m.graph.output[0]
    if ent.name != "input" or forma(ent)[1:] != [3, 224, 224] or not isinstance(forma(ent)[0], str):
        raise ValueError(f"la entrada es {ent.name}{forma(ent)}; el contrato es input[batch, 3, 224, 224] con el batch dinámico")
    if sal.name != "logits" or len(forma(sal)) != 2 or not isinstance(forma(sal)[0], str):
        raise ValueError(f"la salida es {sal.name}{forma(sal)}; el contrato es logits[batch, clases]")
    return {"opset": op, "entrada": f"{ent.name}{forma(ent)}", "salida": f"{sal.name}{forma(sal)}", "nodos": len(m.graph.node)}


def paridad(modelo, ruta: Path, x: np.ndarray, dmax: float) -> dict:
    s = ort.InferenceSession(str(ruta), providers=["CPUExecutionProvider"])
    with torch.inference_mode():
        ref = modelo.eval()(torch.from_numpy(x)).numpy()
    uno = np.concatenate([s.run(None, {"input": x[i:i + 1]})[0] for i in range(len(x))])
    todos = s.run(None, {"input": x})[0]
    r = {"fotos": len(x)}
    for nombre, y in (("batch1", uno), (f"batch{len(x)}", todos)):
        r[nombre] = {"top1_iguales": int((y.argmax(1) == ref.argmax(1)).sum()), "dmax": float(np.abs(y - ref).max())}
    r["ok"] = all(v["top1_iguales"] == len(x) and v["dmax"] <= dmax for k, v in r.items() if k.startswith("batch"))
    r["logits"] = ref
    return r


# ---------------------------------------------------------------- lo que viene hecho
def pesos_de_omision() -> Path:
    """Los de la laptop en FP16 (el modelo del caso) si ya los trajiste; si no, los del ensayo de la Mac."""
    for n in ("laptop-fp16", "laptop-fp32", "mac"):
        if (CORRIDAS / n / "pesos.pt").exists():
            return CORRIDAS / n / "pesos.pt"
    sys.exit("no hay pesos: entrena primero (paso 6 en la Mac: corridas/mac/pesos.pt; o trae los de la laptop a corridas/laptop-fp16/)")


def fotos_paridad(n: int) -> list[dict]:
    """n fotos de test, repartidas entre las clases (una de cada una, en orden de label, y otra vuelta…), siempre las mismas."""
    with open(MANIFEST) as f:
        por = {}
        for r in csv.DictReader(f):
            if r["parte"] == "test":
                por.setdefault(int(r["label"]), []).append(r)
    out, k = [], 0
    while len(out) < n:
        for lab in sorted(por):
            if k < len(por[lab]) and len(out) < n:
                out.append(por[lab][k])
        k += 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pesos", type=Path)
    a = ap.parse_args()
    c = caso()
    labels = c["CLASES_GRUESAS"]
    if json.loads(LABELS.read_text()) != labels:
        sys.exit("datos/labels.json no es CLASES_GRUESAS en su orden: python pipeline/datos.py")
    pesos = (a.pesos or pesos_de_omision()).resolve()
    modelo, meta = cargar(pesos, labels)
    MODELO.mkdir(exist_ok=True)
    onnx_ = MODELO / "model.onnx"
    exportar(modelo, onnx_, c["OPSET"], c["EXPORTADOR"])
    print(f"[export] {pesos.relative_to(RAIZ)} → modelo/model.onnx ({onnx_.stat().st_size / 1e6:.1f} MB) · exportador {c['EXPORTADOR']} · pedido opset {c['OPSET']}")
    try:
        rv = revisar(onnx_, c["OPSET"])
    except ValueError as e:
        sys.exit(f"✗ {e}")
    print(f"[revisar] onnx.checker ok · opset escrito {rv['opset']} · {rv['entrada']} → {rv['salida']} · {rv['nodos']} nodos")
    filas = fotos_paridad(c["PARIDAD_FOTOS"])
    x = np.stack([preprocess((dataset_dir(c) / "dataset" / f["ruta"]).read_bytes()) for f in filas])
    p = paridad(modelo, onnx_, x, c["PARIDAD_DMAX"])
    for k in (k for k in p if k.startswith("batch")):
        print(f"[paridad] {k}: top-1 igual en {p[k]['top1_iguales']}/{p['fotos']} · diferencia máxima {p[k]['dmax']:.2e} (≤ {c['PARIDAD_DMAX']})")
    aciertos = sum(int(p["logits"][i].argmax()) == int(f["label"]) for i, f in enumerate(filas))
    (MODELO / "labels.json").write_text(json.dumps(labels, ensure_ascii=False) + "\n")
    escribir_json(MODELO / "preprocesado.json", receta())
    escribir_json(MODELO / "paridad.json", {
        "nota": "Lo que dio PyTorch (FP32) con estas fotos de test, preprocesadas con mundo/preprocess.py. La Jetson compara su engine contra esto.",
        "dataset_commit": c["DATASET_COMMIT"],
        "fotos": [{"ruta": f["ruta"], "label": int(f["label"]), "top1": int(p["logits"][i].argmax()),
                   "logits": [round(float(v), 5) for v in p["logits"][i]]} for i, f in enumerate(filas)]})
    exp = {"pesos": str(pesos.relative_to(RAIZ)), "pesos_sha256": sha256_de(pesos), "entrenado": {k: meta[k] for k in ("precision", "batch", "acumular", "epocas", "subconjunto", "dispositivo", "exactitud_prueba")},
           "onnx_sha256": sha256_de(onnx_), "labels_sha256": sha256_de(MODELO / "labels.json"), "preprocesado_sha256": sha256_de(MODELO / "preprocesado.json"),
           "paridad_sha256": sha256_de(MODELO / "paridad.json"), "opset": rv["opset"], "exportador": c["EXPORTADOR"], "entrada": rv["entrada"], "salida": rv["salida"],
           "torch": torch.__version__, "onnx": onnx.__version__, "onnxruntime": ort.__version__,
           "paridad": {k: v for k, v in p.items() if k != "logits"}, "aciertos_paridad": aciertos}
    escribir_json(MODELO / "export.json", exp)
    de = "del ensayo de la Mac (pocas fotos): NO es el modelo del caso" if meta.get("subconjunto") else f"de la corrida completa en {meta['dispositivo']} ({meta['precision']})"
    print(f"{'✓' if p['ok'] else '✗'} modelo/: model.onnx, labels.json, preprocesado.json, paridad.json y export.json · pesos {de} · "
          f"{aciertos}/{len(filas)} fotos de la paridad bien clasificadas")
    sys.exit(0 if p["ok"] else 1)


if __name__ == "__main__":
    main()
