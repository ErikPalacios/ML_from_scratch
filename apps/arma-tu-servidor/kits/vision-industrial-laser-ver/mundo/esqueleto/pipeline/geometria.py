# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0"]
# ///
"""La triangulación en un archivo: de milímetros a píxeles, y qué tan fino mide un diseño."""
import math
import tomllib
from pathlib import Path

import numpy as np

AQUI = Path(__file__).parent


def leer_config(ruta=AQUI / "config.toml"):
    return tomllib.loads(Path(ruta).read_text())


# region optica
class Optica:
    """Cámara de agujero (pinhole) inclinada; el láser cae a plomo sobre z = 0, la cara de la placa."""

    def __init__(self, c):
        self.c = c                                                          # la sección [optica] de config.toml: c["angulo"], c["focal"]…
        # HUECO 1: `a`, el ángulo en radianes; self.sen y self.cos, su seno y su coseno
        # HUECO 2: self.aumento, tamaño del sensor (columnas × lo que mide un píxel) entre lo que se ve de la pieza (campo)
        # HUECO 3: self.distancia, del lente a la línea láser, en mm: focal × (1 + 1/aumento)
        raise NotImplementedError("faltan los huecos 1, 2 y 3 de Optica: ángulo, aumento y distancia")
        self.f_px = c["focal"] * (1 + self.aumento) / c["pixel"]            # la focal, medida en píxeles y con el lente ya enfocado
        # HUECO 4: self.px, mm de pieza que ve un píxel a lo ancho; y self.fila_mm, mm de altura que ve una fila: px entre el seno
        raise NotImplementedError("falta el hueco 4 de Optica: cuánto ve un píxel a lo ancho y cuánto una fila a lo alto")
        self.cuna = math.degrees(math.atan(self.aumento / math.tan(a)))     # grados que se inclina el sensor para enfocar toda la línea
        blanco = c["grueso_linea"] * self.cos / self.px                     # la línea, vista de lado, en filas
        self.sigma = math.hypot(blanco, 1.0) / 2.355                        # qué tan ancha se dibuja, en filas: más 1 píxel de borrón del lente

    def a_pixel(self, y, z):
        """Un punto (y, z) del plano del láser → (columna, fila)."""
        raise NotImplementedError("Optica.a_pixel() todavía está vacía")

    def moteado(self):
        """El piso que pone la luz láser (Dorsch, 1994): λ / (2π · sen u · sen θ), con contraste 1."""
        raise NotImplementedError("Optica.moteado() todavía está vacía")
# endregion


def perfiles_max(cfg, filas=None):
    """Perfiles por segundo: manda lo más lento entre leer las filas y exponer."""
    raise NotImplementedError("perfiles_max() todavía está vacía")


def ficha(cfg):
    o = Optica(cfg["optica"])
    zs = np.array([-6.0, 0.0, 6.0])
    filas = o.a_pixel(0.0, zs)[1]
    paso = cfg["banda"]["pulso"]
    print(f"aumento                    {o.aumento:.4f}")
    print(f"distancia lente-línea      {o.distancia:.0f} mm")
    print(f"un píxel a lo ancho        {o.px * 1000:.1f} µm")
    print(f"una fila, en altura        {o.fila_mm * 1000:.1f} µm")
    print(f"rango de altura            {o.fila_mm * cfg['optica']['filas']:.1f} mm")
    print(f"moteado, por punto         {o.moteado() * 1000:.1f} µm")
    print(f"cuña Scheimpflug           {o.cuna:.2f} grados")
    print(f"z = -6, 0, +6 mm caen en   filas {filas.round(1).tolist()}")
    print(f"perfiles pedidos           {cfg['banda']['velocidad'] / paso:.0f} por segundo")
    print(f"perfiles que da la cámara  {perfiles_max(cfg):.0f} por segundo con {cfg['optica']['filas']} filas")


if __name__ == "__main__":
    ficha(leer_config())
