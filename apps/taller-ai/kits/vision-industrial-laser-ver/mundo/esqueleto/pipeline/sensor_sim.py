"""El sensor de mentiras: una versión simplificada de la física, y la misma interfaz que camara_real.py."""
import numpy as np

from geometria import Optica, perfiles_max
from pieza import sombra


class CamaraSim:
    """Entrega cuadros de filas × columnas, uno por disparo, mientras una pieza pasa bajo la línea."""

    def __init__(self, cfg, semilla=0):
        self.cfg, self.c, self.o = cfg, cfg["optica"], Optica(cfg["optica"])
        self.rng = np.random.default_rng(semilla)
        filas, cols = self.c["filas"], self.c["columnas"]
        self.fondo = self.rng.normal(3.0, 1.0, (16, filas, cols)).clip(0, 12).astype(np.uint8)   # ruido de lectura y luz que se cuela
        self.y = (np.arange(cols) - (cols - 1) / 2) * self.o.px
        self.perdidos = 0

    # region cuadro
    def cuadro(self, z, rho, tapado):
        """Dibuja la línea láser como la ve el sensor: una campana por columna, con moteado, tope y sombra."""
        c, o, cols, y = self.c, self.o, np.arange(self.c["columnas"]), self.y
        for _ in range(2):                                                  # lo alto se ve más grande: cada columna mira otro y
            y = self.y * (1 - np.interp(y, self.y, z) * o.cos / o.distancia)
        j = np.rint(y / o.px + (len(cols) - 1) / 2).astype(int).clip(0, len(cols) - 1)
        z, rho, tapado = np.interp(y, self.y, z), rho[j], tapado[j]
        # HUECO 1: `fila`, dónde cae la línea en cada columna, con decimales, y `centro`, la fila entera más cercana (int)
        raise NotImplementedError("falta el hueco 1 de cuadro(): fila y centro")
        img = self.fondo[self.rng.integers(16)].copy()
        r = centro[None, :] + np.arange(-6, 7)[:, None]                     # 13 filas alrededor de la línea
        # HUECO 2: `campana`, el brillo de esas 13 filas: 1 justo en `fila`, y cae como una gaussiana de ancho o.sigma
        raise NotImplementedError("falta el hueco 2 de cuadro(): la campana")
        # HUECO 3: `senal`, qué parte del pozo se llena: senal_ref con 100 µs y reflectancia 0.3; el doble de luz, el doble
        raise NotImplementedError("falta el hueco 3 de cuadro(): la señal")
        grano = self.rng.gamma(1 / 0.36, 0.36, r.shape)                     # moteado: contraste 0.6 en cada píxel
        # HUECO 4: `dn`, los niveles: 255 por la señal, la campana y el grano, más lo que ya había en img
        raise NotImplementedError("falta el hueco 4 de cuadro(): los niveles, dn")
        ok = (r >= 0) & (r < c["filas"]) & ~tapado
        img[r[ok], np.broadcast_to(cols, r.shape)[ok]] = dn[ok].clip(0, 255)
        return img
    # endregion

    # region disparo
    def posiciones(self, largo, velocidad=None, reloj=False):
        """En qué milímetro de la pieza cae cada disparo. `velocidad(s)` es la de la banda; con encoder no importa."""
        b = self.cfg["banda"]
        v0, paso = b["velocidad"], b["pulso"]
        v = velocidad or (lambda s: v0)
        espera, s, t, listo, salen = 1 / perfiles_max(self.cfg), 0.0, 0.0, 0.0, []
        while s < largo:
            if t >= listo:                                                  # la cámara ya terminó de leer el anterior
                salen.append(s)
                listo = t + espera - 1e-9
            else:
                self.perdidos += 1                                          # llegó un disparo y no hubo foto
            dt = paso / v0 if reloj else paso / v(s)                        # reloj: tiempo fijo; encoder: distancia fija
            s, t = s + v(s) * dt, t + dt
        return np.array(salen)
    # endregion

    def pasar(self, pieza, velocidad=None, reloj=False, margen=2.0):
        """Genera los cuadros de una pieza completa, con un poco de banda vacía antes y después."""
        s = self.posiciones(pieza.largo, velocidad, reloj)
        paso = self.cfg["banda"]["pulso"]
        z, rho = pieza.superficie(s, self.y).astype(np.float32), pieza.reflectancia(s, self.y).astype(np.float32)
        tapado = sombra(z, paso, self.c["angulo"])
        vacios = int(margen / paso)
        banda, negro = np.full(len(self.y), -self.cfg["pieza"]["espesor"], np.float32), np.full(len(self.y), 0.05, np.float32)
        for i in range(-vacios, len(s) + vacios):
            if 0 <= i < len(s):
                yield self.cuadro(z[i], rho[i], tapado[i])
            else:
                yield self.cuadro(banda, negro, np.zeros(len(self.y), bool))
