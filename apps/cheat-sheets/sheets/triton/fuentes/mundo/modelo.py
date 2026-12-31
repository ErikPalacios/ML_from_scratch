"""El clasificador de fotos de Alba: chico, para que todo corra en segundos."""
import torch
from torch import nn


def bloque(entran, salen):
    return nn.Sequential(
        nn.Conv2d(entran, salen, 3, 2, 1),
        nn.BatchNorm2d(salen), nn.ReLU())


class Clasificador(nn.Module):
    def __init__(self):
        super().__init__()
        self.capas = nn.Sequential(
            bloque(3, 16), bloque(16, 32),
            bloque(32, 64),
            nn.AdaptiveAvgPool2d(1),
            nn.Flatten(), nn.Dropout(0.3),
            nn.Linear(64, 4))

    # de [n, 3, 64, 64] a [n, 4]
    def forward(self, x):
        return self.capas(x)


def cargar(clase=Clasificador):
    modelo = clase()
    pesos = torch.load("clasificador.pt")
    modelo.load_state_dict(pesos)
    return modelo.eval()
