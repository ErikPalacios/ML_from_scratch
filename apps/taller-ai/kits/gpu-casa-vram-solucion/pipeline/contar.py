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
    ps = list(modelo.parameters())
    bs = list(modelo.buffers())
    return {"parametros": sum(p.numel() for p in ps), "entrenables": sum(p.numel() for p in ps if p.requires_grad),
            "buffers": sum(b.numel() for b in bs), "buffers_bytes": sum(b.numel() * b.element_size() for b in bs)}


def guardadas(modelo: nn.Module, batch: int, lado: int, clases: int) -> tuple[int, dict]:
    de_parametros = {p.untyped_storage().data_ptr() for p in modelo.parameters()}
    vistos: dict[int, tuple[int, str]] = {}
    tipo = {"actual": "otra"}

    def antes(mod, _entrada):
        tipo["actual"] = type(mod).__name__

    def empacar(t: torch.Tensor):
        s = t.untyped_storage()
        if s.data_ptr() not in de_parametros and s.data_ptr() not in vistos:
            vistos[s.data_ptr()] = (s.nbytes(), tipo["actual"])
        return t

    ganchos = [m.register_forward_pre_hook(antes) for m in modelo.modules() if not list(m.children())]
    try:
        modelo.train()
        x = torch.randn(batch, 3, lado, lado)
        y = torch.randint(0, clases, (batch,))
        with torch.autograd.graph.saved_tensors_hooks(empacar, lambda t: t):
            salida = modelo(x)
            tipo["actual"] = "pérdida"
            nn.functional.cross_entropy(salida, y)
    finally:
        for g in ganchos:
            g.remove()
    por_tipo: dict[str, int] = {}
    for n, t in vistos.values():
        por_tipo[t] = por_tipo.get(t, 0) + n
    return sum(por_tipo.values()), por_tipo


def por_imagen(modelo: nn.Module, lado: int, clases: int) -> tuple[int, dict]:
    b1, t1 = guardadas(modelo, 1, lado, clases)
    b2, t2 = guardadas(modelo, 2, lado, clases)
    tipos = {k: t2.get(k, 0) - t1.get(k, 0) for k in t2}
    return b2 - b1, dict(sorted(tipos.items(), key=lambda kv: -kv[1]))


def pico_inferencia(modelo: nn.Module, lado: int) -> tuple[int, str]:
    estado = {"identidad": 0, "pico": 0, "capa": ""}

    def nbytes(t) -> int:
        return t.numel() * t.element_size() if torch.is_tensor(t) else 0

    def entra_bloque(_m, entrada):
        estado["identidad"] = nbytes(entrada[0])

    def sale_bloque(_m, _e, _s):
        estado["identidad"] = 0

    def hoja(nombre):
        def gancho(_m, entrada, salida):
            vivos = nbytes(entrada[0]) + nbytes(salida) + estado["identidad"]
            if vivos > estado["pico"]:
                estado["pico"], estado["capa"] = vivos, nombre
        return gancho

    ganchos = []
    for nombre, m in modelo.named_modules():
        if isinstance(m, Bottleneck):
            ganchos += [m.register_forward_pre_hook(entra_bloque), m.register_forward_hook(sale_bloque)]
        elif not list(m.children()):
            ganchos.append(m.register_forward_hook(hoja(nombre)))
    try:
        modelo.eval()
        with torch.inference_mode():
            modelo(torch.randn(1, 3, lado, lado))
    finally:
        for g in ganchos:
            g.remove()
    return estado["pico"], estado["capa"]


def contar(c: dict) -> dict:
    m = construir(c)
    act, tipos = por_imagen(m, c["LADO"], c["CLASES"])
    pico, capa = pico_inferencia(m, c["LADO"])
    return {"modelo": c["MODELO"], "lado": c["LADO"], "clases": c["CLASES"], "torch": torch.__version__.split("+")[0],
            **parametros(m), "activaciones_por_imagen": act, "activaciones_por_tipo": tipos,
            "pico_inferencia_por_imagen": pico, "pico_inferencia_capa": capa}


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
