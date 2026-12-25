"""El sensor simulado: botellas de vidrio a contraluz, con el borrón, el estrobo y el ruido que tendría la foto de verdad.

Entrega lo mismo que camara_basler.py: una imagen de 8 bits de 1440 × 1080. Lo demás del kit no sabe cuál de los dos usa.
"""
import tomllib
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

CFG = tomllib.loads((Path(__file__).parent / "linea.toml").read_text())
F, L = CFG["foto"], CFG["linea"]
LLENO = 10_499                       # electrones que caben en un pixel del IMX273
IRR_ESTROBO, IRR_CONTINUA = 2060.0, 377.0   # W/m² del panel: sobrecargado 50 µs, o prendido siempre
LUZ_NAVE = 0.03 * IRR_CONTINUA       # la luz de la fábrica que se cuela, supuesta
E_POR_LUZ = 0.807 * LLENO / (IRR_ESTROBO * 50)   # electrones por W/m²·µs: sale de la óptica (ver hechos.json)


@dataclass
class Botella:
    nivel: float = 157.5             # mm de la base al líquido
    tapa: bool = True
    tapa_giro: float = 0.0           # grados
    tapa_sube: float = 0.0           # mm que queda levantada
    etiqueta: bool = True
    etiqueta_giro: float = 0.0
    etiqueta_base: float = 18.0
    cuerpo: tuple | None = None      # (x, y, radio) en mm: algo que no debería estar en el cuello
    despostillada: float = 0.0       # mm que le faltan al vidrio debajo de la tapa
    oleaje: float = 0.0              # grados que se inclina el líquido


def radio(y):
    """El perfil del vidrio: cuerpo de 60.63 mm, hombro y cuello de 27 mm. y en mm desde la base."""
    s = np.clip((y - 115) / 37, 0, 1)
    r = 30.3 + (13.5 - 30.3) * (s * s * (3 - 2 * s))
    return np.where(y < 5, 30.3 - 0.12 * (5 - y) ** 2, r)


# region fisica
def fotografiar(b: Botella, rng, vel=1.25, expo_us=F["exposicion_us"], estrobo_us=F["estrobo_us"], x_mm=0.0, panel=1.0):
    """Una foto. vel en m/s, que son mm por milisegundo. estrobo_us = 0 deja el panel prendido siempre."""
    paso = transmision(b, x_mm)                                   # cuánta luz deja pasar cada pixel, de 0 a 1
    util = min(estrobo_us, expo_us) if estrobo_us else expo_us    # µs de luz del panel
    luz = panel * (IRR_ESTROBO if estrobo_us else IRR_CONTINUA) * util
    foto = correr(paso, vel * util / 1000 / F["mm_px"]) * luz
    # la luz de la nave entra mientras el obturador esté abierto: es una segunda foto, más larga y más tenue
    foto += correr(paso, vel * expo_us / 1000 / F["mm_px"]) * LUZ_NAVE * expo_us
    e = foto * E_POR_LUZ
    e = e + rng.normal(0, 1, e.shape) * np.sqrt(np.maximum(e, 0) + 2.3**2)    # ruido de fotones y de lectura
    return np.clip(e / LLENO * 255, 0, 255).astype(np.uint8)


def correr(img, px):
    """El borrón: la imagen promediada sobre los pixeles que la botella avanzó con la luz prendida."""
    if px <= 1:                                                   # menos de un pixel: casi todo se queda en su lugar
        k = np.array([px**2 / 24, 1 - px**2 / 12, px**2 / 24])
    else:
        n = 2 * int(np.ceil((px - 1) / 2)) + 1                    # pixeles enteros en medio y un pedazo en cada punta
        k = np.ones(n)
        k[0] = k[-1] = (px - (n - 2)) / 2
        k /= px
    return cv2.filter2D(img, -1, k[None, :], borderType=cv2.BORDER_REPLICATE)
# endregion


def transmision(b: Botella, x_mm=0.0):
    H, W, mm = F["alto_px"], F["ancho_px"], F["mm_px"]
    y = ((F["base_px"] - np.arange(H)) * mm)[:, None].astype(np.float32)
    X = ((np.arange(W) - W / 2) * mm - x_mm)[None, :].astype(np.float32)
    t = np.ones((H, W), np.float32)
    r = radio(y).astype(np.float32)
    vecinas = (X, X - L["paso_mm"], X + L["paso_mm"])
    for i, x in enumerate(vecinas):
        u = np.abs(x) / r
        dentro = (u < 1) & (y > 0) & (y < 228.6)
        ri = np.maximum(r - 3.5, 1)
        hondo = 2 * np.sqrt(np.maximum(ri**2 - x**2, 0))          # cuánto líquido atraviesa el rayo
        mojado = y < b.nivel + x * np.tan(np.radians(b.oleaje)) if i == 0 else y < 157.5
        vidrio = 0.9 * np.clip((1 - u) * 6, 0.04, 1)              # la orilla del vidrio desvía la luz: sale oscura
        t = np.where(dentro, vidrio * np.where(mojado, np.exp(-0.055 * hondo), 1), t)
        if i == 0 and b.despostillada:                            # la mella dispersa la luz
            t[(np.hypot(x - 11.5, y - 218) < b.despostillada)] *= 0.35
        if i == 0 and b.cuerpo:
            t[np.hypot(x - b.cuerpo[0], y - b.cuerpo[1]) < b.cuerpo[2]] = 0.05
        if i or b.etiqueta:
            g = np.tan(np.radians(b.etiqueta_giro if i == 0 else 0))
            base = (b.etiqueta_base if i == 0 else 18) + x * g
            t[(u < 0.995) & (y > base) & (y < base + 90)] = 0.03
        if i or b.tapa:
            g, sube = (np.tan(np.radians(b.tapa_giro)), b.tapa_sube) if i == 0 else (0, 0)
            alto = 229 + sube + x * g
            t[(np.abs(x) < 16.03) & (y < alto) & (y > alto - 6)] = 0.0
    t[np.broadcast_to(y <= 0, t.shape)] = 0.0                     # la banda
    return cv2.GaussianBlur(t, (0, 0), 0.7)                       # la lente tampoco es perfecta


def al_azar(rng, falla=None) -> Botella:
    """Una botella buena con la variación normal de la llenadora; o con la falla que se pida."""
    b = Botella(nivel=rng.normal(157.5, 1.1), tapa_giro=rng.normal(0, 0.25), tapa_sube=rng.normal(0, 0.08),
                etiqueta_giro=rng.normal(0, 0.25), etiqueta_base=rng.normal(18, 0.4), oleaje=rng.normal(0, 1.0))
    match falla:
        case "sin tapa": b.tapa = False
        case "tapa chueca": b.tapa_giro, b.tapa_sube = rng.choice([-1, 1]) * rng.uniform(4, 8), 1.2
        case "nivel bajo": b.nivel = rng.uniform(135, 150)
        case "sin etiqueta": b.etiqueta = False
        case "etiqueta chueca": b.etiqueta_giro = rng.choice([-1, 1]) * rng.uniform(2.5, 5)
        case "cuerpo extraño": b.cuerpo = (rng.uniform(-6, 6), rng.uniform(168, 205), rng.uniform(1.0, 1.8))
        case "despostillada": b.despostillada = rng.uniform(2.0, 3.5)
    return b


class Camara:
    """Con la misma forma que camara_basler.Camara: se recorre y entrega fotos. Para ensayar los comandos de la planta sin planta."""

    def __init__(self, cuantas=60, cada_cual_mala=12, semilla=5):
        rng = np.random.default_rng(semilla)                     # la primera es la patrón: una botella con las medidas exactas
        self.fotos = [fotografiar(Botella(), rng)]
        self.fotos += [fotografiar(al_azar(rng, rng.choice(FALLAS) if k % cada_cual_mala == 0 else None), rng) for k in range(1, cuantas)]

    def __iter__(self):
        while True:
            yield from self.fotos


FALLAS = ["sin tapa", "tapa chueca", "nivel bajo", "sin etiqueta", "etiqueta chueca", "cuerpo extraño", "despostillada"]
