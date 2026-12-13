"""SOLO el ensayo de tu Mac: un «campo» simulado para practicar el lazo antes de tener fotos de la banda. En tu Mac, con el
Python del kit de la estación 4 de «Tu GPU en casa» (numpy, Pillow y onnxruntime):
    ~/dojo-a4/.venv/bin/python mac/simular_campo.py --a4 ~/dojo-a4
Toma las fotos de la parte val del Grocery Store Dataset (las 175 con las que la estación 4 NO entrenó ni midió su prueba fija:
así nada del campo simulado se cuela en la prueba), les pone «la luz de la banda» (más cálida, más oscura, un poco borrosa y
recomprimida a JPEG 70: el recorte de 224 de una cámara barata) y las deja como si la banda las hubiera mandado: campo/fotos/,
campo/eventos.csv (con el top-1 y la confianza del modelo de la estación 4, por ONNX Runtime) y campo/verdad.csv (la clase de
verdad: en el ensayo hace de la persona que etiqueta; con la banda real, la verdad la pone una persona mirando la foto).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

import os

RAIZ = Path(__file__).resolve().parent.parent
CAMPO = Path(os.environ.get("DOJO_CAMPO", str(Path(os.environ.get("DOJO_B7", str(Path.home() / "dojo-b7"))) / "campo")))


def clases() -> list[str]:
    """CLASES_GRUESAS del caso.env de esta estación (sin importar mundo/: el kit de la estación 4 también tiene un mundo/)."""
    for l in (RAIZ / "caso.env").read_text().splitlines():
        if l.startswith("CLASES_GRUESAS="):
            return [c.strip() for c in l.split("=", 1)[1].split("#")[0].split(",") if c.strip()]
    return []


def luz_de_banda(im):
    """La luz de la banda: cálida, más oscura, un poco borrosa; el recorte de 224 del centro, recomprimido a JPEG 70."""
    from PIL import Image, ImageEnhance, ImageFilter
    import numpy as np
    w, h = im.size
    k = 256 / min(w, h)
    im = im.resize((round(w * k), round(h * k)), Image.BILINEAR)
    w, h = im.size
    im = im.crop(((w - 224) // 2, (h - 224) // 2, (w - 224) // 2 + 224, (h - 224) // 2 + 224))
    a = np.asarray(im, dtype=np.float32)
    a = a * np.array([1.10, 1.0, 0.80], dtype=np.float32)
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    im = ImageEnhance.Brightness(im).enhance(0.72)
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=70)
    return b.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a4", required=True, help="el kit de la estación 4 (datos/manifest.csv, el dataset y modelo/model.onnx)")
    ap.add_argument("--campo", default=str(CAMPO))
    a = ap.parse_args()
    import numpy as np
    import onnxruntime as ort
    from PIL import Image
    a4 = Path(a.a4).expanduser()
    sys.path.insert(0, str(a4))                    # el kit de la estación 4 primero: su mundo/ es el que se importa
    from mundo.comun import caso as caso_a4, dataset_dir
    from mundo.preprocess import preprocess
    cl = clases()
    if json.loads((a4 / "datos" / "labels.json").read_text()) != cl:
        sys.exit("✗ las labels de la estación 4 no son CLASES_GRUESAS de este caso.env")
    filas = [r for r in csv.DictReader(open(a4 / "datos" / "manifest.csv")) if r["parte"] == "val"]
    raiz = dataset_dir(caso_a4()) / "dataset"
    onnx = a4 / "modelo" / "model.onnx"
    s = ort.InferenceSession(str(onnx), providers=["CPUExecutionProvider"])
    campo = Path(a.campo)
    (campo / "fotos").mkdir(parents=True, exist_ok=True)
    pref = hashlib.sha256(onnx.read_bytes()).hexdigest()[:8]
    eventos, verdad = [], []
    for n, r in enumerate(filas, 1):
        jpg = luz_de_banda(Image.open(raiz / r["ruta"]).convert("RGB"))
        id_ = f"sim-{pref}-{n}"
        (campo / "fotos" / f"{id_}.jpg").write_bytes(jpg)
        z = s.run(None, {"input": preprocess(jpg)[None].astype(np.float32)})[0][0].astype(np.float64)
        p = np.exp(z - z.max()); p /= p.sum()
        k = int(p.argmax())
        eventos.append({"id": id_, "hora": "", "banda": "sim", "orden": r["clase"], "top1": cl[k], "confianza": round(float(p[k]), 4),
                        "veredicto": "ok" if cl[k] == r["clase"] and p[k] >= 0.6 else ("dudoso" if p[k] < 0.6 else "no"),
                        "foto": f"fotos/{id_}.jpg", "fuente": "simulada"})
        verdad.append({"id": id_, "clase": r["clase"], "ruta_original": r["ruta"]})
    for nombre, filas_, cols in (("eventos.csv", eventos, list(eventos[0])), ("verdad.csv", verdad, list(verdad[0]))):
        with open(campo / nombre, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(filas_)
    bien = sum(1 for e in eventos if e["top1"] == e["orden"])
    dudosas = sum(1 for e in eventos if e["confianza"] < 0.82 or e["veredicto"] != "ok")
    print(f"→ {campo}: {len(eventos)} fotos con la luz de la banda · el modelo de la estación 4 acierta {bien}/{len(eventos)} "
          f"({bien / len(eventos):.1%}) · {dudosas} serían dudosas o mal (las que la banda mandaría)")


if __name__ == "__main__":
    main()
