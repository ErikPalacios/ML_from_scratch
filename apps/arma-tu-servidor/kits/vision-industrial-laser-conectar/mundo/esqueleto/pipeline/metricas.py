"""Lo que hay que vigilar, en el formato de texto de Prometheus (lo recoge node_exporter con su textfile collector)."""
import json
import time
from pathlib import Path

# region metricas
AYUDA = {
    "piezas_total": ("counter", "piezas por resultado"),
    "disparos_perdidos_total": ("counter", "disparos del encoder que se quedaron sin foto, mas fotos perdidas en el cable"),
    "puntos_invalidos": ("gauge", "parte de los puntos sin medida en la ultima pieza"),
    "brillo_mediano": ("gauge", "brillo mediano de la linea, de 0 a 255: si baja, ventana sucia o laser viejo"),
    "calculo_segundos": ("gauge", "de la ultima foto al resultado"),
    "largo_mm": ("gauge", "largo medido: vigila al encoder"),
}


class Metricas:
    def __init__(self, carpeta: Path):
        carpeta.mkdir(parents=True, exist_ok=True)
        self.prom, self.jsonl, self.v = carpeta / "soldadura.prom", carpeta / "piezas.jsonl", {}

    def suma(self, nombre, n=1, **etiquetas):
        k = (nombre, tuple(etiquetas.items()))
        self.v[k] = self.v.get(k, 0) + n

    def pon(self, nombre, valor):
        self.v[(nombre, ())] = valor

    def guardar(self, renglon):
        """Un renglón por pieza (para rastrear un reclamo meses después) y las métricas de golpe, nunca a medias."""
        raise NotImplementedError("Metricas.guardar() todavía está vacía")
# endregion
