"""La cámara pinhole y el piso: de un punto del patio a un pixel, y de un pixel a un punto del patio.

Ejes: x a lo largo del patio, y hacia arriba, z a lo ancho. Es la misma cuenta que motor/proyectos/patio-montacargas.mjs.
"""
import math
import tomllib
from pathlib import Path

import numpy as np

CFG = tomllib.loads((Path(__file__).parent / "config.toml").read_text())


class Camara:
    """K guarda la óptica (intrínsecos); R y t, dónde está parada y hacia dónde mira (extrínsecos)."""

    def __init__(self, nombre, K, R, t, tam=(1920, 1200), dist=None):
        self.nombre, self.K, self.R, self.t, self.tam = nombre, K, R, np.asarray(t, float).reshape(3), tam
        self.dist = np.zeros(5) if dist is None else np.asarray(dist, float)   # cuánto dobla el lente las líneas rectas
        self.centro = -R.T @ self.t                              # la punta del poste, en metros
        # region homografia
        # En el piso y = 0, así que de la matriz de proyección sobra una columna: queda una H de 3 × 3 que va del
        # piso (x, z) al pixel (u, v). Su inversa hace el camino de regreso, y por eso basta UNA cámara para ubicar un pie.
        P = K @ np.column_stack([R, self.t])
        self.H = P[:, [0, 2, 3]]
        self.Hinv = np.linalg.inv(self.H)
        # endregion

    def pixel(self, P):
        q = self.K @ (self.R @ np.asarray(P, float) + self.t)
        return None if q[2] < 0.1 else q[:2] / q[2]

    def dentro(self, uv):
        return uv is not None and 0 < uv[0] < self.tam[0] and 0 < uv[1] < self.tam[1]

    # region endereza
    def endereza(self, uv):
        """Del pixel que salió en la foto al que habría salido con un lente perfecto. Sin esto, la homografía miente."""
        import cv2
        # el lente abierto dobla mucho: con las 5 vueltas de costumbre la orilla todavía queda corrida
        fin = (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 60, 1e-7)
        puntos = np.asarray(uv, float).reshape(-1, 1, 2)
        return cv2.undistortPoints(puntos, self.K, self.dist, P=self.K, criteria=fin).reshape(-1, 2)
    # endregion

    # region al_piso
    def al_piso(self, uv, ruido_px, modelo_m):
        """El punto del piso que se ve en el pixel uv, y su covarianza (qué tan seguros estamos, y en qué dirección)."""
        a, b, w = self.Hinv @ (uv[0], uv[1], 1.0)
        p = np.array([a / w, b / w])
        # J: cuántos metros se mueve el punto si el pixel se mueve uno. Lejos de la cámara el piso se ve casi de canto,
        # y un solo pixel vale muchos centímetros a lo largo de la mirada.
        J = np.column_stack([(self.Hinv[:2, i] - p * self.Hinv[2, i]) / w for i in (0, 1)])
        return p, ruido_px**2 * J @ J.T + modelo_m**2 * np.eye(2)
    # endregion


def camara_ideal(i, altura=None, cfg=CFG):
    """La cámara del poste i como sale en el plano: mirando al centro, con la esquina más lejana 6° adentro de la foto."""
    c = cfg["camaras"]
    h, (x, z) = altura or c["altura"], c["postes"][i]
    f = c["focal_mm"] * 1000 / c["pixel_um"]                     # la focal, en pixeles
    K = np.array([[f, 0, c["ancho_px"] / 2], [0, f, c["alto_px"] / 2], [0, 0, 1]])
    lado = math.hypot(x, z)
    dx, dz = -x / lado, -z / lado
    a = math.atan(h / math.hypot(24.6, 16.6)) + math.atan(c["alto_px"] / 2 / f) - math.radians(6)
    R = np.array([[-dz, 0, dx], [-dx * math.sin(a), -math.cos(a), -dz * math.sin(a)], [dx * math.cos(a), -math.sin(a), dz * math.cos(a)]])
    return Camara(f"cam{i + 1}", K, R, -R @ np.array([x, h, z]), (c["ancho_px"], c["alto_px"]))


def tapado(cam, P, cajas=CFG["patio"]["cajas"]):
    """¿El rayo de la cámara al punto P choca antes con un contenedor? (rayo contra caja, eje por eje)"""
    o, d = cam.centro, np.asarray(P, float) - cam.centro
    for x0, x1, z0, z1, alto in cajas:
        a, e = 0.0, 1.0
        for k, lo, hi in ((0, x0, x1), (1, 0.0, alto), (2, z0, z1)):
            if abs(d[k]) < 1e-9:
                if not lo <= o[k] <= hi:
                    a, e = 1.0, 0.0
                continue
            u, v = sorted(((lo - o[k]) / d[k], (hi - o[k]) / d[k]))
            a, e = max(a, u), min(e, v)
        if a <= e and a < 0.9999:
            return True
    return False


def ve(cam, x, z):
    return cam.dentro(cam.pixel((x, 0, z))) and not tapado(cam, (x, 0.05, z))
