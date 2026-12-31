"""Dibuja las fotos de Alba, entrena el clasificador chico y deja lo que usan las tarjetas. Todo con semilla fija.

    python entrenar.py    escribe fotos/, fotos.csv, etiquetas.json, clasificador.pt, clasificador.onnx y lote.npz
"""
import io
import json
import random
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw

from modelo import Clasificador, cargar
from preproceso import preparar

ETIQUETAS = ["Bicicletas", "Celulares", "Guitarras", "Joyería"]


def dibujar(clase: int, azar: random.Random) -> Image.Image:
    def tono(base, cuanto=45):
        return tuple(max(0, min(255, b + azar.randint(-cuanto, cuanto))) for b in base)

    foto = Image.new("RGB", (160, 120), tuple(azar.randint(120, 235) for _ in range(3)))
    d = ImageDraw.Draw(foto)
    x, y = azar.randint(-14, 14), azar.randint(-10, 10)
    if clase == 0:      # bicicleta: dos ruedas y un cuadro
        for centro in (50, 110):
            d.ellipse([centro - 24 + x, 46 + y, centro + 24 + x, 94 + y], outline=tono((40, 40, 45), 20), width=4)
        puntos = [(50, 70), (72, 38), (100, 38), (110, 70), (76, 70), (50, 70)]
        d.line([(a + x, b + y) for a, b in puntos], fill=tono((40, 60, 170)), width=4)
    elif clase == 1:    # celular: un rectángulo con pantalla
        medio = azar.randint(20, 28)
        d.rounded_rectangle([80 - medio + x, 14 + y, 80 + medio + x, 106 + y], 8, fill=tono((35, 35, 45), 20))
        d.rectangle([84 - medio + x, 22 + y, 76 + medio + x, 96 + y], fill=tono((70, 110, 190)))
    elif clase == 2:    # guitarra: caja, boca y brazo
        madera = tono((185, 100, 40))
        d.ellipse([54 + x, 58 + y, 106 + x, 110 + y], fill=madera)
        d.ellipse([60 + x, 38 + y, 100 + x, 74 + y], fill=madera)
        d.rectangle([76 + x, 2 + y, 84 + x, 50 + y], fill=tono((70, 40, 20), 20))
        d.ellipse([72 + x, 66 + y, 88 + x, 82 + y], fill=(30, 20, 15))
    else:               # joyería: un anillo con piedra
        d.ellipse([52 + x, 40 + y, 108 + x, 96 + y], outline=tono((215, 175, 60)), width=6)
        d.polygon([(80 + x, 18 + y), (92 + x, 30 + y), (80 + x, 44 + y), (68 + x, 30 + y)], fill=tono((170, 220, 235), 25))
    ruido = np.random.default_rng(azar.randint(0, 10**9)).normal(0, 14, (120, 160, 3))
    return Image.fromarray((np.asarray(foto) + ruido).clip(0, 255).astype(np.uint8))


def main() -> None:
    azar = random.Random(7)
    Path("fotos").mkdir()
    xs, ys = [], []
    for i in range(480):
        memoria = io.BytesIO()
        dibujar(i % 4, azar).save(memoria, "JPEG", quality=88)
        memoria.seek(0)
        xs.append(preparar(memoria))
        ys.append(i % 4)
    filas = []
    for i in range(40):
        clase = azar.randrange(4)
        ruta = f"fotos/P-{1001 + i}.jpg"
        dibujar(clase, azar).save(ruta, quality=88)
        filas.append((ruta, clase))
    Path("fotos.csv").write_text("foto,categoria\n" + "".join(f"{r},{ETIQUETAS[c]}\n" for r, c in filas), encoding="utf-8")
    Path("etiquetas.json").write_text(json.dumps(ETIQUETAS, ensure_ascii=False) + "\n", encoding="utf-8")

    torch.manual_seed(0)
    torch.set_num_threads(4)
    x, y = torch.tensor(np.stack(xs)), torch.tensor(ys)
    modelo = Clasificador()
    optimizador = torch.optim.AdamW(modelo.parameters(), 3e-3)
    for _ in range(5):
        for indices in torch.randperm(len(x)).split(32):
            optimizador.zero_grad()
            torch.nn.functional.cross_entropy(modelo(x[indices]), y[indices]).backward()
            optimizador.step()
    torch.save(modelo.state_dict(), "clasificador.pt")
    np.savez("lote.npz", x=np.stack([preparar(r) for r, _ in filas]), y=np.array([c for _, c in filas]))

    torch.onnx.export(cargar(), (torch.randn(2, 3, 64, 64),), "clasificador.onnx", input_names=["imagen"],
                      output_names=["logits"], dynamic_shapes={"x": {0: "batch"}}, external_data=False, verbose=False)


if __name__ == "__main__":
    main()
