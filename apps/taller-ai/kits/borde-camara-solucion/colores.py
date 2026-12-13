"""Los colores medios de cada clase para la Jetson falsa (jetson_falsa.py): con las fotos de ENTRENAMIENTO de la estación 4,
el promedio por canal del centro de 112 × 112 del tensor ya preprocesado (mundo/preprocess.py). Deja colores.json.

    ~/dojo-a4/.venv/bin/python colores.py ~/dojo-a4          # ≈ 20 s

No es un modelo: es una regla de «el color más parecido» que da logits creíbles para probar camara.py de punta a punta en
el contenedor. Su exactitud es FALSA y nunca va a una muestra.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

A4 = Path(sys.argv[1]).expanduser().resolve()
sys.path.insert(0, str(A4 / "mundo"))
from preprocess import preprocess  # noqa: E402

labels = json.loads((A4 / "modelo" / "labels.json").read_text())
dataset = next(d for d in sorted((A4 / "datos").glob("GroceryStoreDataset-*/dataset")) if d.is_dir())
suma = {c: [] for c in labels}
with open(A4 / "datos" / "manifest.csv") as f:
    for r in csv.DictReader(f):
        if r["parte"] == "train":
            x = preprocess((dataset / r["ruta"]).read_bytes())
            suma[r["clase"]].append(x[:, 56:168, 56:168].mean(axis=(1, 2)))
medias = [np.mean(suma[c], axis=0).round(5).tolist() for c in labels]
out = Path(__file__).resolve().parent / "colores.json"
out.write_text(json.dumps({"nota": "colores medios por clase para jetson_falsa.py (NO es un modelo; exactitud falsa)", "labels": labels,
                           "medias": medias, "fotos": {c: len(v) for c, v in suma.items()}}, ensure_ascii=False, indent=1) + "\n")
print(f"✓ {out.name}: {sum(len(v) for v in suma.values())} fotos de entrenamiento, 13 clases")
