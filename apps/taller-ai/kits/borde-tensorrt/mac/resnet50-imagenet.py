"""Plan B: si todavía no tienes el modelo de la estación 4, una ResNet-50 con los pesos públicos de ImageNet, con el mismo
contrato (model.onnx en opset 13, labels, preprocesado, paridad y export), para que la Jetson tenga algo que construir y medir.

    ~/dojo-a4/.venv/bin/python mac/resnet50-imagenet.py ~/dojo-a4 ~/dojo-b2-imagenet     # ≈ 1 min (baja ≈ 100 MB de pesos una vez)
    bash mac/llevar.sh ~/dojo-b2-imagenet                                                  # y sigue igual

Corre con el venv de la estación 4 (PyTorch 2.15.0, torchvision 0.29.2, onnx y onnxruntime): NO es parte de tu pipeline.
Usa las fotos y el preprocess.py de la estación 4 (carpeta <A4>: datos/ con el dataset y mundo/preprocess.py).
Deja en <salida>/: modelo/ (los 5 archivos del contrato), mundo/preprocess.py (el mismo de la estación 4), datos/manifest.csv
y un enlace al dataset, para que llevar.sh lo trate como una carpeta de la estación 4.

Lo que cambia: los pesos son IMAGENET1K_V2 de torchvision (1,000 clases de ImageNet, no las 13 del súper). La salida «logits»
es [batch, 1000] y export.json dice "imagenet": true: la Mac mide velocidad y paridad, pero no la exactitud (las fotos del
súper no tienen label de ImageNet).
"""
import hashlib
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if len(sys.argv) != 3:
        sys.exit("uso: <venv de la estación 4>/bin/python mac/resnet50-imagenet.py <carpeta de la estación 4> <carpeta de salida>")
    a4, sal = Path(sys.argv[1]).expanduser().resolve(), Path(sys.argv[2]).expanduser().resolve()
    import onnx
    import onnxruntime as ort
    import torch
    import torchvision
    from torchvision.models import ResNet50_Weights, resnet50

    spec = importlib.util.spec_from_file_location("preprocess_a4", a4 / "mundo" / "preprocess.py")
    pre = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pre)
    gsd = next((d for d in sorted((a4 / "datos").glob("GroceryStoreDataset-*")) if (d / "dataset").is_dir()), None)
    if gsd is None or not (a4 / "datos" / "manifest.csv").exists():
        sys.exit(f"✗ faltan las fotos o datos/manifest.csv en {a4}: en la estación 4, bash datos/bajar.sh y python pipeline/datos.py")
    m = sal / "modelo"
    m.mkdir(parents=True, exist_ok=True)
    (sal / "mundo").mkdir(exist_ok=True)
    (sal / "datos").mkdir(exist_ok=True)
    shutil.copy(a4 / "mundo" / "preprocess.py", sal / "mundo" / "preprocess.py")
    shutil.copy(a4 / "datos" / "manifest.csv", sal / "datos" / "manifest.csv")
    enlace = sal / "datos" / gsd.name
    if not enlace.exists():
        os.symlink(gsd, enlace)
    if not (sal / ".venv").exists():                 # llevar.sh busca el venv en <carpeta>/.venv: el mismo de la estación 4
        os.symlink(Path(sys.prefix), sal / ".venv")

    w = ResNet50_Weights.IMAGENET1K_V2
    red = resnet50(weights=w).eval()
    onnx_ = m / "model.onnx"
    x = torch.zeros(1, 3, 224, 224)
    torch.onnx.export(red, x, str(onnx_), opset_version=13, input_names=["input"], output_names=["logits"],
                      dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}}, dynamo=False)
    opset = next(o.version for o in onnx.load(str(onnx_), load_external_data=False).opset_import if o.domain in ("", "ai.onnx"))

    import csv
    with open(a4 / "datos" / "manifest.csv") as f:
        por = {}
        for r in csv.DictReader(f):
            if r["parte"] == "test":
                por.setdefault(int(r["label"]), []).append(r)
    filas, k = [], 0
    while len(filas) < 32:
        for lab in sorted(por):
            if k < len(por[lab]) and len(filas) < 32:
                filas.append(por[lab][k])
        k += 1
    xs = np.stack([pre.preprocess((gsd / "dataset" / f["ruta"]).read_bytes()) for f in filas]).astype(np.float32)
    with torch.no_grad():
        z = red(torch.from_numpy(xs)).numpy()
    s = ort.InferenceSession(str(onnx_), providers=["CPUExecutionProvider"])
    zo = np.concatenate([s.run(None, {"input": xs[i:i + 1]})[0] for i in range(len(xs))])
    dmax = float(np.abs(z - zo).max())

    (m / "labels.json").write_text(json.dumps(list(w.meta["categories"]), ensure_ascii=False) + "\n")
    (m / "preprocesado.json").write_text(json.dumps(pre.receta(), ensure_ascii=False, indent=2) + "\n")
    (m / "paridad.json").write_text(json.dumps({
        "nota": "Plan B (ResNet-50 de ImageNet, pesos públicos): lo que dio PyTorch (FP32) con estas fotos de test del súper, "
                "preprocesadas con mundo/preprocess.py de la estación 4. Sus labels son del súper; el top1, de ImageNet.",
        "dataset_commit": gsd.name.split("-", 1)[1],
        "fotos": [{"ruta": f["ruta"], "label": int(f["label"]), "top1": int(z[i].argmax()), "logits": [round(float(v), 5) for v in z[i]]}
                  for i, f in enumerate(filas)]}, ensure_ascii=False, indent=2) + "\n")
    exp = {"imagenet": True, "pesos": "torchvision ResNet50_Weights.IMAGENET1K_V2", "pesos_sha256": None, "entrenado": None,
           "onnx_sha256": sha(onnx_), "labels_sha256": sha(m / "labels.json"), "preprocesado_sha256": sha(m / "preprocesado.json"),
           "paridad_sha256": sha(m / "paridad.json"), "opset": opset, "exportador": "clasico", "entrada": "input['batch', 3, 224, 224]",
           "salida": "logits['batch', 1000]", "torch": torch.__version__, "torchvision": torchvision.__version__, "onnx": onnx.__version__,
           "onnxruntime": ort.__version__, "paridad": {"fotos": len(filas), "batch1": {"top1_iguales": int((z.argmax(1) == zo.argmax(1)).sum()),
                                                                                       "dmax": dmax}, "ok": dmax <= 1e-3},
           "aciertos_paridad": None}
    (m / "export.json").write_text(json.dumps(exp, ensure_ascii=False, indent=2) + "\n")
    print(f"✓ {m}: model.onnx ({onnx_.stat().st_size / 1e6:.1f} MB, opset {opset}), 1,000 clases de ImageNet · PyTorch contra ONNX Runtime: "
          f"dmax {dmax:.2e} · sigue con: bash mac/llevar.sh {sal}")
    sys.exit(0 if dmax <= 1e-3 and opset <= 13 else 1)


if __name__ == "__main__":
    main()
