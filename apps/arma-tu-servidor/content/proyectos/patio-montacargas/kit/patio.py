"""El sensor simulado: cuatro cámaras que ven moverse un montacargas y personas, con los errores de las de verdad.

Entrega lo mismo que detector.py: la hora de la foto y, por cada cámara, una lista de (clase, u, v), o None si esa cámara
no contestó. Todo lo demás es el código de producción.
"""
import math

import numpy as np

from geometria import CFG, camara_ideal, ve


class Movil:
    """Algo que se mueve en línea recta. Si le das `frena_en`, desde ese segundo frena hasta pararse."""

    def __init__(self, clase, x, z, vx, vz):
        self.clase, self.p0, self.v = clase, np.array([x, z], float), np.array([vx, vz], float)
        self.frena_en = None

    def en(self, t):
        s = t
        if self.frena_en is not None and t > self.frena_en:
            a, rapidez = CFG["cadena"]["desacelera"], np.linalg.norm(self.v)
            u = min(t - self.frena_en, rapidez / a)
            s = self.frena_en + u - a * u * u / (2 * rapidez)    # los mismos metros, dichos en segundos a esa velocidad
        return self.p0 + self.v * s


class PatioSimulado:
    def __init__(self, moviles, camaras=4, altura=None, desfase=0.0, ruido_px=None, semilla=7):
        self.cams = [camara_ideal(i, altura) for i in range(camaras)]
        self.moviles, self.azar = moviles, np.random.default_rng(semilla)
        self.ruido = CFG["error"]["ruido_px"] if ruido_px is None else ruido_px
        # desfase: la diferencia entre el reloj más adelantado y el más atrasado, en segundos
        self.reloj = [(0.5 if i % 2 else -0.5) * desfase for i in range(camaras)]
        self.t = -1 / CFG["camaras"]["cuadros"]
        self.carga = {}                                          # el error que no se promedia: cambia despacio

    # region leer
    def leer(self, t):
        """Lo que cada cámara jura haber visto en el instante t."""
        dt, salida = 1 / CFG["camaras"]["cuadros"], []
        for i, cam in enumerate(self.cams):
            vistas = []
            for j, m in enumerate(self.moviles):
                x, z = m.en(t + self.reloj[i])                   # la foto real se tomó en otro momento
                # el sesgo de la red: 15 cm que tardan tres segundos en cambiar, así que filtrar no los quita
                k = math.exp(-dt / 3.0)
                b = self.carga.get((i, j), self.azar.normal(0, CFG["error"]["modelo_m"], 2))
                self.carga[i, j] = k * b + math.sqrt(1 - k * k) * self.azar.normal(0, CFG["error"]["modelo_m"], 2)
                if not (abs(x) < 12 and abs(z) < 8.01) or not ve(cam, x, z) or self.azar.random() < 0.03:
                    continue                                     # fuera del patio, tapado, o la red no lo encontró
                uv = cam.pixel((x + b[0], 0, z + b[1])) + self.azar.normal(0, self.ruido, 2)
                vistas.append((m.clase, *uv))
            if self.azar.random() < 0.002:                       # y a veces inventa una persona
                vistas.append(("persona", self.azar.uniform(0, 1920), self.azar.uniform(400, 1200)))
            salida.append(vistas)
        return salida
    # endregion

    def tanda(self):
        """La interfaz que usa vigila.py: (hora de la foto, puntos de cada cámara)."""
        self.t += 1 / CFG["camaras"]["cuadros"]
        return self.t, self.leer(self.t)


def cruce_peligroso(kmh, rezago=0.0):
    """El caso que importa: el montacargas y la persona llegan juntos al paso, y la pila de contenedores los separa."""
    v, x = kmh / 3.6, CFG["patio"]["cruce_x"]
    llegan = max((12 + x) / v, 8 / 1.6) + rezago                 # los dos entran por la orilla del patio, o esperan afuera
    return [Movil("montacargas", x - v * llegan, 0, v, 0), Movil("persona", x, -1.6 * llegan, 0, 1.6)], llegan


def paseo_tranquilo(kmh):
    """Nadie corre riesgo: la persona camina por su pasillo, paralelo al carril, y se cruzan de lejos."""
    return [Movil("montacargas", -12, 0, kmh / 3.6, 0), Movil("persona", 12, CFG["patio"]["pasillo"], -1.6, 0)], 24 / (kmh / 3.6 + 1.6)
