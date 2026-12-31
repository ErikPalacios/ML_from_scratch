"""Atajos de las tarjetas: correr el modelo en PyTorch o en ONNX Runtime."""
import csv
import json

import numpy as np
import onnxruntime as ort
import torch

from modelo import cargar


def con_torch(x):
    with torch.inference_mode():
        return cargar()(torch.from_numpy(x)).numpy()


def con_onnx(x, archivo="clasificador.onnx"):
    return ort.InferenceSession(archivo).run(None, {"imagen": x})[0]


def acierto(preparar):
    """En qué parte de las fotos de fotos.csv acierta el ONNX si se preparan con esa función."""
    filas = list(csv.DictReader(open("fotos.csv", encoding="utf-8")))
    etiquetas = json.load(open("etiquetas.json", encoding="utf-8"))
    y = con_onnx(np.stack([preparar(f["foto"]) for f in filas])).argmax(1)
    return np.mean([etiquetas[i] == f["categoria"] for i, f in zip(y, filas)])
