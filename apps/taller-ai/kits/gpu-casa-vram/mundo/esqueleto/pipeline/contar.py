"""Cuenta, en tu Mac y sin GPU, lo que la ResNet-50 va a pedir de memoria: parámetros, buffers y activaciones por foto.

    python pipeline/contar.py              # → modelo.json (≈ 5 s en CPU)
    python pipeline/contar.py --imprime    # solo imprime, no escribe

Contrato:
- parametros(modelo) → dict: parametros (todos los números entrenables y no entrenables de model.parameters()), entrenables
  (los que tienen requires_grad), buffers (los números de model.buffers(): las estadísticas de BatchNorm) y buffers_bytes.
- guardadas(modelo, batch, lado, clases) → (bytes, por_tipo): con el modelo en modo entrenamiento, un forward y la pérdida
  sobre un batch de fotos al azar, dentro de torch.autograd.graph.saved_tensors_hooks. Cuenta los bytes de los tensores que
  autograd guarda para el backward: cada almacenamiento (storage) una sola vez, y sin los parámetros (esos ya se cuentan como
  pesos). por_tipo reparte esos bytes por la clase de la capa que los guardó (Conv2d, BatchNorm2d, ReLU, MaxPool2d, Linear…)
  y «pérdida» para la cross entropy.
- por_imagen(modelo, lado, clases) → (bytes, por_tipo): guardadas con batch 2 menos guardadas con batch 1. Lo que depende del
  batch, sin lo fijo.
- pico_inferencia(modelo, lado) → (bytes, capa): con torch.inference_mode() y batch 1, el máximo, entre las capas hoja, de su
  entrada + su salida + la entrada del bloque residual (Bottleneck) que la contiene, que sigue viva hasta la suma del final.
- contar(caso) → el dict de modelo.json: lo de arriba, con el modelo, el lado, las clases y la versión de PyTorch.
Todo en bytes, enteros. MiB = bytes / 2**20.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch
import torchvision
from torch import nn
from torchvision.models.resnet import Bottleneck

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import MODELO, caso as leer_caso, escribir_json, mib  # noqa: E402


def construir(c: dict) -> nn.Module:
    """La ResNet-50 del caso, con su capa final de CLASES salidas. Sin pesos preentrenados: ocupan lo mismo."""
    torch.manual_seed(0)
    return torchvision.models.resnet50(weights=None, num_classes=c["CLASES"])


def parametros(modelo: nn.Module) -> dict:
    raise NotImplementedError("paso 2: parametros")


def guardadas(modelo: nn.Module, batch: int, lado: int, clases: int) -> tuple[int, dict]:
    raise NotImplementedError("paso 2: guardadas")


def por_imagen(modelo: nn.Module, lado: int, clases: int) -> tuple[int, dict]:
    raise NotImplementedError("paso 2: por_imagen")


def pico_inferencia(modelo: nn.Module, lado: int) -> tuple[int, str]:
    raise NotImplementedError("paso 2: pico_inferencia")


def contar(c: dict) -> dict:
    raise NotImplementedError("paso 2: contar")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--imprime", action="store_true")
    a = ap.parse_args()
    c = leer_caso()
    if c["MODELO"] != "resnet50":
        sys.exit(f"caso.env: MODELO={c['MODELO']}; este kit cuenta la resnet50")
    d = contar(c)
    print(f"{d['modelo']} a {d['lado']} × {d['lado']}, {d['clases']} clases · PyTorch {d['torch']} en CPU")
    print(f"parámetros: {d['parametros']:,} ({d['entrenables']:,} entrenables) · buffers: {d['buffers']:,} números, {d['buffers_bytes']:,} bytes")
    print(f"activaciones guardadas para el backward: {d['activaciones_por_imagen']:,} bytes por foto = {mib(d['activaciones_por_imagen'])} MiB")
    for t, n in d["activaciones_por_tipo"].items():
        print(f"  {t:<18} {mib(n):>6} MiB  ({n / d['activaciones_por_imagen'] * 100:.0f} %)")
    print(f"pico de inferencia: {d['pico_inferencia_por_imagen']:,} bytes por foto = {mib(d['pico_inferencia_por_imagen'])} MiB (en {d['pico_inferencia_capa']})")
    if not a.imprime:
        escribir_json(MODELO, d)
        print(f"✓ {MODELO.name}")


if __name__ == "__main__":
    main()
