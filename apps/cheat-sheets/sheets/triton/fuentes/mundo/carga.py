"""Manda 96 fotos de una en una, con 16 clientes a la vez, al servidor de prueba (HTTP 18100)."""
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import tritonclient.http as triton

x = np.load("lote.npz")["x"]


def cliente(_: int) -> None:
    conexion = triton.InferenceServerClient("localhost:18100")
    for i in range(6):
        entrada = triton.InferInput("imagen", [1, 3, 64, 64], "FP32")
        entrada.set_data_from_numpy(x[i:i + 1])
        conexion.infer("clasificador", [entrada])


with ThreadPoolExecutor(16) as hilos:
    list(hilos.map(cliente, range(16)))
