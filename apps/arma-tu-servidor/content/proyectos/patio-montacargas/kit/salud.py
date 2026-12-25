"""¿Se puede confiar en cada cámara? Que mande fotos, que marque lo que debería ver y que siga apuntando a donde quedó.

De aquí sale el estado que recibe el PLC: solo con las cuatro en orden se apaga la ámbar.
"""
import numpy as np

from geometria import CFG, ve
from salida_plc import BIEN, DEGRADADO, FUERA

S = CFG["salud"]
EJES = ("cabeceo", "guiñada", "alabeo")                          # asentir, negar, y ladear la cabeza


class Salud:
    def __init__(self, cams):
        self.cams, n = cams, len(cams)
        self.sin_foto, self.aporta = [0.0] * n, [1.0] * n
        self.A, self.b, self.giro = np.zeros((3 * n, 3 * n)), np.zeros(3 * n), np.zeros((n, 3))
        self.muestras, self.reposo = 0, 0.0

    # region estado
    def paso(self, puntos, pistas, dt):
        """Regresa el estado para el PLC y, por cada cámara con problemas, cuál es el problema."""
        for i, lista in enumerate(puntos):
            self.sin_foto[i] = self.sin_foto[i] + dt if lista is None else 0.0
            for p in pistas:
                # ¿esta cámara debería ver a este objeto, y marcó algo por ahí? Una lista vacía también es una respuesta
                if lista is not None and p.sin_ver == 0 and ve(self.cams[i], *p.x[:2]):
                    self.aporta[i] += 0.02 * (bool(cerca(p, lista)) - self.aporta[i])
        self.reposo += dt
        if self.reposo > 0.25:                                   # más seguido no enseña nada: el objeto casi no se movió
            self.reposo = 0.0
            self._gira(puntos, pistas)
        grados, mal = np.degrees(np.linalg.norm(self.giro, axis=1)), {}
        for i, cam in enumerate(self.cams):
            if self.sin_foto[i] > S["pierde_s"]:
                mal[cam.nombre] = dict(suceso="camara_perdida")
            elif grados[i] > S["giro_grados"] and i == grados.argmax():
                mal[cam.nombre] = dict(suceso="camara_girada", grados=round(float(grados[i]), 1), eje=EJES[np.abs(self.giro[i]).argmax()])
            elif self.aporta[i] < S["aporta"]:
                mal[cam.nombre] = dict(suceso="camara_ciega", marca=round(self.aporta[i], 2))
        if all(lista is None for lista in puntos):
            return FUERA, mal
        return (DEGRADADO if mal else BIEN), mal
    # endregion

    # region giro
    def _gira(self, puntos, pistas):
        """Si un poste se movió, sus puntos salen corridos. ¿Qué giro chiquito de cada cámara los vuelve a juntar todos?"""
        n = len(self.cams)
        for p in pistas:
            if np.linalg.norm(p.x[2:]) < 0.5:
                continue                                         # lo que está quieto repite siempre el mismo error
            vistos = [cerca(p, lista or []) for lista in puntos]
            quien = [i for i, v in enumerate(vistos) if v]
            if len(quien) < 2 or any(len(v) > 1 for v in vistos):
                continue                                         # dos iguales a menos de 3 m: no se adivina cuál es cuál
            J, W, z = np.zeros((2 * len(quien), 3 * n)), np.zeros((2 * len(quien),) * 2), []
            for k, i in enumerate(quien):
                xz, R = vistos[i][0]
                J[2 * k:2 * k + 2, 3 * i:3 * i + 3] = giro_a_piso(self.cams[i], xz)
                W[2 * k:2 * k + 2, 2 * k:2 * k + 2] = np.linalg.inv(R)
                z.append(xz)
            # dónde está el objeto no se sabe, así que esa incógnita se quita de la cuenta: solo importan las diferencias
            U = np.tile(np.eye(2), (len(quien), 1))
            M = W - W @ U @ np.linalg.solve(U.T @ W @ U, U.T @ W)
            # mínimos cuadrados que olvidan: cada dato viejo pesa un poco menos que el nuevo
            self.A, self.b = 0.9995 * self.A + J.T @ M @ J, 0.9995 * self.b + J.T @ M @ np.concatenate(z)
            self.muestras += 1
        if self.muestras > 200:                                  # el 2e5 dice «lo normal es que nadie se haya movido»
            self.giro = np.linalg.solve(self.A + 2e5 * np.eye(3 * n), self.b).reshape(n, 3)
    # endregion


def cerca(pista, lista):
    """Lo que una cámara marcó de la misma clase a menos de 3 m de la pista."""
    return [(xz, R) for clase, xz, R in lista if clase == pista.clase and np.linalg.norm(xz - pista.x[:2]) < 3]


def giro_a_piso(cam, xz):
    """Cuántos metros se corre el punto xz del piso por cada radián que gire la cámara en cada eje."""
    d = cam.R @ (np.array([xz[0], 0.0, xz[1]]) - cam.centro)     # hacia el punto, visto desde la cámara
    w, J = cam.R.T @ d, np.zeros((2, 3))
    for k in range(3):
        g = cam.R.T @ np.cross(np.eye(3)[k], d)                  # hacia dónde se va el rayo si gira en ese eje
        J[:, k] = (g - w * g[1] / w[1])[[0, 2]]                  # y dónde vuelve a tocar el piso
    return J
