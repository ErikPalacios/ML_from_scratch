"""¿Se van a encontrar? El tiempo que falta, qué tan cerca van a pasar y cuándo prender o apagar la luz."""
import math

import numpy as np

from geometria import CFG

A, S = CFG["aviso"], CFG["seguir"]


# region encuentro
def encuentro(m, p):
    """Un montacargas m y una persona p, si los dos siguen como van. Regresa (segundos que faltan, metros, burbuja)."""
    d, v = p.x[:2] - m.x[:2], p.x[2:] - m.x[2:]                  # la persona vista desde el montacargas
    rapidez = np.linalg.norm(v)
    if rapidez < 0.3 or np.linalg.norm(m.x[2:]) < 0.3:
        return math.inf, float(np.linalg.norm(d)), A["radio"]    # parados, o avanzando parejos: nadie se acerca
    t = -(d @ v) / rapidez**2                                    # cuándo van a estar más cerca que nunca
    if t <= 0:
        return math.inf, float(np.linalg.norm(d)), A["radio"]    # ya se están alejando
    cerca = np.linalg.norm(d + v * t)
    # qué tan seguros estamos de esa distancia: la duda de la velocidad, por el tiempo, y lo que pueda cambiar de aquí a allá
    lado = np.array([-v[1], v[0]]) / rapidez
    P, F = m.P + p.P, np.hstack([np.eye(2), t * np.eye(2)])
    duda = math.sqrt(lado @ (F @ P @ F.T) @ lado + 2 * S["q_lado"] * t**3 / 3)
    # el reloj se detiene cuando llega la punta de las horquillas, no el centro de la máquina
    falta = t - A["punta"] / np.linalg.norm(m.x[2:])
    return max(0.0, falta), float(cerca), A["radio"] + 2 * duda
# endregion


# region histeresis
class Aviso:
    """Prende rápido y apaga despacio. Una luz que parpadea se ignora."""

    def __init__(self, segundos=None):
        self.segundos = A["segundos"] if segundos is None else segundos
        self.prendido, self.votos, self.calma, self.peor = False, 0, 0.0, None

    def paso(self, pistas, dt):
        pares = [(*encuentro(m, p), m.id, p.id) for m in pistas if m.clase == "montacargas" for p in pistas if p.clase == "persona"]
        riesgo = [q for q in pares if q[0] < self.segundos and q[1] < q[2]]
        # para apagar se pide más que para prender: un segundo y medio metro de colchón
        sigue = [q for q in pares if q[0] < self.segundos + 1.0 and q[1] < q[2] + 0.5]
        self.peor = min(riesgo or sigue, default=None)
        self.votos = self.votos + 1 if riesgo else 0
        self.calma = 0.0 if sigue else self.calma + min(dt, 0.1)   # un hueco sin fotos no cuenta como calma
        if self.votos >= A["votos"]:
            self.prendido = True
        elif self.prendido and self.calma >= A["apaga_s"]:
            self.prendido = False
        return self.prendido
# endregion
