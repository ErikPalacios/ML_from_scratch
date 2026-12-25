# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pyyaml", "torch", "torchvision"]
# ///
"""El mismo banco de memoria, ahora con los rasgos de una red ya entrenada (ResNet-50, hasta su segundo bloque) y en la GPU.
Sirve para dos cosas: comparar contra los rasgos sencillos y MEDIR cuántos cuadros por segundo da tu tarjeta de verdad."""
import argparse
import time

import numpy as np
import torch
from torchvision.models import ResNet50_Weights, resnet50

from correccion import leer_par
from fisica import cuadros_por_segundo
from inspecciona import LINEAS, aprender
from simulador import CamaraSimulada, rollo_de_prueba

APARATO = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"


def espera():                                                    # la GPU trabaja aparte: hay que esperarla para medir el tiempo
    if APARATO != "cpu":
        getattr(torch, APARATO).synchronize()


# region red
class Red(torch.nn.Module):
    """Cuadro de 256 × 256 con sus dos campos → 32 × 32 vectores que describen lo que hay en cada zona de 8 píxeles."""

    def __init__(self, pesos=True):
        super().__init__()
        r = resnet50(weights=ResNet50_Weights.IMAGENET1K_V1 if pesos else None)
        self.tronco = torch.nn.Sequential(r.conv1, r.bn1, r.relu, r.maxpool, r.layer1, r.layer2).eval()
        self.junta = torch.nn.AvgPool2d(3, 1, 1)                 # cada zona mira también a sus vecinas

    def forward(self, x):                                        # x: (lote, 2, 256, 256), ya pareja
        x = torch.stack([x[:, 0], x[:, 1] * 4, x[:, 0]], 1) - 1  # tres canales, como los que la red conoce
        return self.junta(self.tronco(x)).flatten(2).transpose(1, 2)            # (lote, 1024, 512)
# endregion


# region puntos
def puntos(red, banco, x):
    """La nota de cada cuadro: su zona más rara contra lo más parecido del banco."""
    v = torch.nn.functional.normalize(red(x), dim=2)
    return (1 - (v @ banco.T).amax(2)).amax(1)
# endregion


def cuadros(parejo, camara, bloques):
    lote = []
    for _ in range(bloques):
        par = parejo(*leer_par(camara, LINEAS))
        lote += [par[:, :, c:c + 256] for c in range(0, camara.px, 256)]
    return torch.from_numpy(np.stack(lote).astype(np.float32)).to(APARATO)


@torch.inference_mode()
def main(pesos, tamano=1000):
    red, (parejo, _) = Red(pesos).to(APARATO), aprender()
    buenos = torch.nn.functional.normalize(torch.cat([red(x) for x in cuadros(parejo, CamaraSimulada(semilla=2), 24).split(16)]).flatten(0, 1), dim=1)
    banco = buenos[torch.randperm(len(buenos), generator=torch.Generator().manual_seed(0))[:tamano].to(APARATO)]
    umbral = max(float(puntos(red, banco, x).max()) for x in cuadros(parejo, CamaraSimulada(semilla=4), 24).split(16)) * 1.1
    rollo, encontrados = [d for d in rollo_de_prueba(4) if d["y"] < 3900], 0
    for i, d in enumerate(rollo):                                # un cuadro alrededor de cada defecto
        cam = CamaraSimulada([dict(d, y=20)], semilla=20 + i)
        encontrados += bool((puntos(red, banco, cuadros(parejo, cam, 1)) > umbral).any())
    print(f"aparato: {APARATO}; banco de {tamano} vectores de {banco.shape[1]}; cuadros con defecto encontrados: {encontrados} de {len(rollo)}")
    lote = cuadros(parejo, CamaraSimulada(semilla=8), 8)[:16]
    for _ in range(5):
        puntos(red, banco, lote)                                 # las primeras vueltas son lentas: no cuentan
    espera(); t = time.perf_counter()
    for _ in range(40):
        puntos(red, banco, lote)
    espera(); ritmo = 40 * len(lote) / (time.perf_counter() - t)
    print(f"{ritmo:,.0f} cuadros por segundo en lotes de 16; la línea pide {cuadros_por_segundo():,.0f} → {cuadros_por_segundo() / ritmo:.1f} aparatos como este")


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--sin-pesos", action="store_true", help="no baja la red entrenada: solo mide la velocidad")
    main(not a.parse_args().sin_pesos)
