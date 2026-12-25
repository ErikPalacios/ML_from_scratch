# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2"]
# ///
"""Cámara de eventos simulada. Cada píxel guarda la última luz que reportó y avisa cuando cambia lo suficiente.

Entrega lo mismo que la cámara de verdad: t (µs), x, y, p (+1 más luz, -1 menos luz). Para no simular 0.9 millones
de píxeles, solo corre unas columnas de cada borde (`muestra`); la tasa que informa es la de la etiqueta completa.
"""
import math
from dataclasses import dataclass, field

import numpy as np

import maquina as mq

DT = 100e-6                    # paso de la simulación: un borde a 6 mm/s avanza 0.026 px en ese tiempo
BORROSO = 0.8                  # px: el lente y el píxel nunca dan un borde perfecto
RUIDO = 0.012                  # ruido del logaritmo de la luz
DISPAREJO = 0.03               # los umbrales de los píxeles no son idénticos


@dataclass
class Eventos:
    t: np.ndarray; x: np.ndarray; y: np.ndarray; p: np.ndarray
    tasa_mev_s: float = 0.0    # lo que genera la escena completa
    perdidos: float = 0.0      # fracción que el control de tasa tiró
    info: dict = field(default_factory=dict)


def _phi(u):                   # borde suavizado (sigmoide que imita a la gaussiana)
    return 1 / (1 + np.exp(-1.702 * u))


class CamaraSimulada:
    def __init__(self, cfg: dict, estado: mq.Estado, muestra: int = 14, semilla: int = 7, temblor: bool = True):
        self.cfg, self.estado, self.muestra, self.temblor = cfg, estado, muestra, temblor
        self.rng = np.random.default_rng(semilla)
        self._pixeles()

    def _pixeles(self):
        """Los píxeles alrededor de tres bordes de cada zona de config.toml; el resto de la etiqueta hace lo mismo."""
        raya = self.cfg["etiqueta"]["raya_mm"] * 1000 / self.cfg["optica"]["um_por_px"]
        giro = math.tan(math.radians(self.cfg["etiqueta"]["giro_grados"]))
        filas = []
        for nombre, (x0, y0, x1, y1) in self.cfg["zonas"].items():
            eje, quien = nombre.split("_")
            largo = (x1 - x0) if eje == "y" else (y1 - y0)
            for b in range(1, 4):
                for c in np.linspace(5, largo - 5, self.muestra).astype(int):    # columnas repartidas en todo el borde
                    borde = (y0 if eje == "y" else x0) + b * raya + c * giro     # la etiqueta va girada a propósito
                    for r in range(int(borde) - 11, int(borde) + 13):
                        px, py = (x0 + c, r) if eje == "y" else (r, y0 + c)
                        filas.append((eje == "x", quien == "fija", r - borde, 1 if b % 2 else -1, px, py))
        a = np.array(filas, float)
        self.es_x, self.fija = a[:, 0] > 0, a[:, 1] > 0
        self.rel, self.signo, self.px, self.py = a[:, 2], a[:, 3], a[:, 4].astype(int), a[:, 5].astype(int)

    # region pixel
    def capturar(self, dur_s: float, t0_s: float = 0.0) -> Eventos:
        c, n = self.cfg, len(self.rel)
        um = c["optica"]["um_por_px"]
        k = 1 / c["etiqueta"]["contraste"]                           # negro, si el blanco es 1
        umbral = math.log(1 + c["sensor"]["umbral"]) * (1 + DISPAREJO * self.rng.standard_normal(n))
        t = t0_s + np.arange(int(dur_s / DT)) * DT
        y, x = mq.movimiento(self.estado, t)
        cy, cx = mq.temblor_camara(t) if self.temblor else (0 * t, 0 * t)
        luz = np.log(1 + self.estado.parpadeo * np.sin(2 * np.pi * 120 * t))

        def brillo(i):                                               # logaritmo de la luz en cada píxel
            d = np.where(self.es_x, (x[i] * ~self.fija + cx[i]), (y[i] * ~self.fija + cy[i])) / um
            return np.log(k + (1 - k) * _phi(self.signo * (self.rel - d) / BORROSO)) + luz[i]

        antes0 = brillo(0)                                           # cada píxel arranca con otra luz guardada
        guardado, libre = antes0 + umbral * self.rng.uniform(-0.5, 0.5, n), np.full(n, -1.0)
        antes, T, I, P = antes0, [], [], []
        for i in range(1, len(t)):
            ahora = brillo(i) + RUIDO * self.rng.standard_normal(n)
            dif = ahora - guardado
            quien = np.flatnonzero((np.abs(dif) >= umbral) & (t[i] >= libre))
            if quien.size:
                s = np.sign(dif[quien])
                paso = ahora[quien] - antes[quien]                   # en qué parte del paso cruzó el umbral
                frac = np.clip((guardado[quien] + s * umbral[quien] - antes[quien]) / np.where(paso == 0, 1, paso), 0, 1)
                T.append(t[i - 1] + frac * DT); I.append(quien); P.append(s)
                guardado[quien] += s * umbral[quien]                 # el píxel recuerda el nivel que acaba de avisar
                libre[quien] = t[i] + c["sensor"]["refractario_us"] * 1e-6
            antes = ahora
        # endregion
        T, I, P = (np.concatenate(v) if v else np.empty(0) for v in (T, I, P))
        return self._salida(T, I.astype(int), P, dur_s)

    def _salida(self, T, I, P, dur_s) -> Eventos:
        """La salida de la cámara tiene un tope. Los eventos llegan en ráfagas (cada vez que el borde corre más rápido),
        así que el tope se aplica milisegundo por milisegundo: un promedio tranquilo puede esconder pérdidas."""
        e, sen = self.cfg["etiqueta"], self.cfg["sensor"]
        real_y, real_x = e["bordes_y"] * e["columnas_y"], e["bordes_x"] * e["columnas_x"]
        sim = 3 * self.muestra
        maq = ~self.fija[I]
        tasa = ((maq & ~self.es_x[I]).sum() / sim * real_y + (maq & self.es_x[I]).sum() / sim * real_x) / dur_s
        tasa += (~maq).sum() / (2 * sim) * 0.4 * (real_y + real_x) / dur_s      # la etiqueta fija mide 40 %
        if self.estado.parpadeo:                                     # el parpadeo prende los 921,600 píxeles
            tasa = 1280 * 720 * len(T) / len(self.rel) / dur_s
        ms = ((T - T.min()) * 1e3).astype(int) if len(T) else np.empty(0, int)
        rafaga = np.bincount(ms) / max(1, len(T)) * tasa * dur_s * 1e3            # eventos por segundo en cada milisegundo
        queda = np.minimum(1.0, sen["erc_mev_s"] * 1e6 / np.maximum(rafaga, 1))
        ok = self.rng.random(len(T)) < queda[ms]
        orden = np.argsort(T[ok], kind="stable")
        T, I, P = T[ok][orden], I[ok][orden], P[ok][orden]
        return Eventos((T * 1e6).astype(np.int64), self.px[I], self.py[I], P.astype(np.int8), tasa / 1e6, 1 - ok.mean() if len(ok) else 0.0)


if __name__ == "__main__":
    import time
    import tomllib
    from pathlib import Path

    cfg = tomllib.loads(Path(__file__).with_name("config.toml").read_text())
    for nombre, e in (("sana", mq.Estado()), ("desbalance 80 g", mq.Estado(desbalance_g=80)), ("luz que parpadea", mq.Estado(parpadeo=0.2))):
        a = time.time(); ev = CamaraSimulada(cfg, e).capturar(1.0)
        print(f"{nombre:18} {len(ev.t):7,} eventos de la muestra · etiqueta completa {ev.tasa_mev_s:6.1f} Mev/s · tirados {ev.perdidos:4.0%} · {time.time() - a:.1f} s de cálculo")
    print("los primeros (t µs, x, y, p):", *[(int(a), int(b), int(c), int(d)) for a, b, c, d in zip(ev.t[:4], ev.x, ev.y, ev.p)])
