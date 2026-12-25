"""Juntar lo que ven cuatro cámaras en una sola lista de cosas que se mueven: compuerta, húngaro y Kalman."""
import itertools

import numpy as np
from scipy.optimize import linear_sum_assignment

from geometria import CFG

S = CFG["seguir"]


class Pista:
    """Una cosa que se mueve: dónde está, a qué velocidad va y qué tan seguros estamos de las dos."""

    ids = itertools.count(1)

    def __init__(self, clase, p, R):
        self.id, self.clase = next(Pista.ids), clase
        self.x = np.array([*p, 0, 0], float)                     # [x, z, velocidad en x, velocidad en z]
        self.P = np.zeros((4, 4))
        self.P[:2, :2], self.P[2:, 2:] = R, 4.0 * np.eye(2)      # la velocidad aún no se sabe: ±2 m/s
        self.golpes, self.sin_ver, self.sorpresa = 0, 0.0, 2.0

    # region predecir
    def predecir(self, dt):
        """¿Dónde debería estar ahora? Y como nadie va a velocidad perfecta, la duda crece."""
        v = self.x[2:]
        rapidez = np.linalg.norm(v)
        # la duda es una elipse alargada hacia donde avanza: puede frenar, no puede caminar de costado
        if rapidez > 0.6:
            u = v / rapidez
            q = S["q_lado"] * np.eye(2) + (S["q_largo"] - S["q_lado"]) * np.outer(u, u)
        else:
            q = 5 * S["q_lado"] * np.eye(2)
        if self.sorpresa > 5.0:                                  # los datos llevan rato cayendo lejos: gira o frena
            q = q + 1.0 * np.eye(2)
        F = np.eye(4)
        F[0, 2] = F[1, 3] = dt
        Q = np.block([[q * dt**3 / 3, q * dt**2 / 2], [q * dt**2 / 2, q * dt]])
        self.x, self.P = F @ self.x, F @ self.P @ F.T + Q
        self.sin_ver += dt
    # endregion

    def distancia(self, p, R):
        """Qué tan lejos cayó el dato, medido en «dudas» y no en metros (Mahalanobis al cuadrado)."""
        d = p - self.x[:2]
        return d @ np.linalg.solve(self.P[:2, :2] + R, d)

    # region corregir
    def corregir(self, p, R):
        """Un dato nuevo jala la pista hacia él; jala más mientras más seguro es (R chica) y más duda hay (P grande)."""
        self.sorpresa += 0.1 * (self.distancia(p, R) - self.sorpresa)   # si todo va bien, promedia cerca de 2
        G = self.P[:, :2] @ np.linalg.inv(self.P[:2, :2] + R)    # la ganancia de Kalman
        self.x = self.x + G @ (p - self.x[:2])
        self.P = self.P - G @ self.P[:2, :]
        self.sin_ver = 0.0
    # endregion


class Fusion:
    def __init__(self, cams, ruido_px=None):
        self.cams, self.pistas, self.puntos = cams, [], [None] * len(cams)
        self.ruido = CFG["error"]["ruido_px"] if ruido_px is None else ruido_px

    # region paso
    def paso(self, detecciones, dt):
        """dt: lo que de verdad pasó desde la tanda anterior. Una cámara que no contestó llega como None y se salta."""
        for p in self.pistas:
            p.predecir(dt)
        self.puntos = [None if vistas is None else [(c, *cam.al_piso((u, v), self.ruido, CFG["error"]["modelo_m"])) for c, u, v in vistas]
                       for cam, vistas in zip(self.cams, detecciones)]
        for puntos in self.puntos:
            if not puntos:
                continue
            # la tabla de costos: cada pista contra cada punto. Otra clase, o fuera de la compuerta, cuesta carísimo
            costo = np.full((len(self.pistas), len(puntos)), 1e6)
            for i, p in enumerate(self.pistas):
                for j, (clase, xz, R) in enumerate(puntos):
                    d = p.distancia(xz, R)
                    if clase == p.clase and d < S["compuerta"]:
                        costo[i, j] = d
            usados = set()
            for i, j in zip(*linear_sum_assignment(costo)):      # el húngaro: la repartición más barata de todas
                if costo[i, j] < 1e6:
                    self.pistas[i].corregir(*puntos[j][1:])
                    usados.add(j)
            # lo que nadie reclamó y cae lejos de todo empieza una pista nueva; la cámara que sigue ya puede sumarse a ella
            solos = [q for j, q in enumerate(puntos) if j not in usados]
            self.pistas += [Pista(*q) for q in solos if all(p.clase != q[0] or p.distancia(*q[1:]) > S["nace"] for p in self.pistas)]
        for p in self.pistas:
            p.golpes = p.golpes + 1 if p.sin_ver == 0 else (p.golpes if p.golpes >= S["confirma"] else 0)
        self.pistas = [p for p in self.pistas if p.sin_ver < S["olvida_s"] and p.golpes > 0]
        return [p for p in self.pistas if p.golpes >= S["confirma"]]
    # endregion
