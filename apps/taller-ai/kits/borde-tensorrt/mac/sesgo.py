#!/usr/bin/env python3
"""El mismo preprocess.py, con la Pillow de la Jetson: ¿da el mismo tensor que en la Mac? Corre en el contenedor de
mac/contenedor.sh (ubuntu:18.04 de ARM: Python 3.6.9, numpy 1.13.3 de apt y Pillow 8.4.0, lo que instala preparar.sh) contra la
carpeta ~/dojo que arma mac/llevar.sh --local. Compara con tensores-paridad.npy, los que hizo la Mac (mac/tensores.py).
    bash mac/llevar.sh ~/dojo-a4 --local /tmp/dojo-prueba
    bash mac/contenedor.sh --dojo /tmp/dojo-prueba python3 /mac/sesgo.py /root/dojo     # segundos
"""
import json
import os
import sys

import numpy as np
import PIL
from PIL import features

D = sys.argv[1]
sys.path.insert(0, os.path.join(D, "tensorrt"))
import preprocess  # noqa: E402

fotos = [f["ruta"] for f in json.load(open(os.path.join(D, "modelo", "paridad.json")))["fotos"]]
mac = np.load(os.path.join(D, "modelo", "tensores-paridad.npy"))
aqui = np.stack([preprocess.preprocess(open(os.path.join(D, "fotos", r), "rb").read()) for r in fotos])
dif = np.abs(aqui - mac)
print("Pillow {} con libjpeg {} (turbo: {}) · numpy {}".format(PIL.__version__, features.version("jpg"), features.check_feature("libjpeg_turbo"), np.__version__))
print("{} fotos · tensor {} {}".format(len(fotos), "x".join(str(x) for x in aqui.shape[1:]), aqui.dtype))
print("contra la Mac: dmax {:.4f} · diferencia media {:.4f} · valores distintos {:.1f} %".format(dif.max(), dif.mean(), 100.0 * (dif > 1e-6).mean()))
print("una unidad de color (1/255) en el tensor normalizado vale ≈ {:.4f}".format(1 / 255 / 0.229))
i = next(k for k, r in enumerate(fotos) if "Golden-Delicious_001" in r)
print("{}: media {:.4f} min {:.4f} max {:.4f} (en la Mac: media {:.4f})".format(os.path.basename(fotos[i]), aqui[i].mean(), aqui[i].min(), aqui[i].max(), mac[i].mean()))
