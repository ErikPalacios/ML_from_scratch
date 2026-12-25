# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2", "opencv-python-headless>=4.10"]
# ///
"""El registro de corrimiento: una ficha por botella que viaja con ella, en Python para entenderlo.

El que corre en la planta es plc/rechazo.st, con la misma lógica. Corre con `uv run registro.py`.
"""
from dataclasses import dataclass

from banda import ACTUA_MS, CICLO_MS, CUENTA, DIST, PASA, PERFILES, correr


@dataclass
class Ficha:
    id: int
    meta: float                    # la cuenta del encoder (o la hora) en que la botella estará frente al empujador
    dictamen: int = 0              # 0 = nadie ha dicho nada


# region registro
class PorEncoder:
    """La ficha guarda a qué cuenta del encoder hay que disparar. Si la banda frena, la cuenta también."""

    def __init__(self):
        self.buzon, self.fichas, self.id = [-1] * 32, [], 0
        self.antes = self.abierta = 0
        self.cuenta, self.vel, self.alarma = None, 0.0, 0

    def ciclo(self, cuenta, sensor, salida, t):
        self.medir_velocidad(cuenta)
        ahora = self.reloj(cuenta, t)
        if sensor and not self.antes:                            # llegó una botella: nace su ficha, sin dictamen
            self.id += 1
            self.buzon[self.id % 32] = -1
            self.fichas.append(Ficha(self.id, ahora + self.lejos()))
        self.antes = sensor
        for f in self.fichas:                                    # el dictamen se busca por número de botella, no por orden
            carta = self.buzon[f.id % 32]
            if f.dictamen == 0 and carta >= 0 and carta // 4 == f.id % 8000:
                f.dictamen = carta % 4
        # se dispara antes, lo que la botella avanzará mientras la válvula y el vástago se mueven
        while self.fichas and ahora >= self.fichas[0].meta - self.adelanto():
            if self.fichas.pop(0).dictamen != PASA:              # sin dictamen también se rechaza
                self.abierta = 14
        self.abierta = max(0, self.abierta - CICLO_MS)
        return self.abierta > 0

    def medir_velocidad(self, cuenta):
        if self.cuenta is not None:
            self.vel += 0.2 * ((cuenta - self.cuenta) / CICLO_MS - self.vel)      # cuentas por ms, suavizada
        self.cuenta = cuenta

    def reloj(self, cuenta, t): return cuenta
    def lejos(self): return DIST / CUENTA
    def adelanto(self): return self.vel * ACTUA_MS


class PorTiempo(PorEncoder):
    """La versión que engaña: mide una vez cuánto tarda el viaje y dispara con un cronómetro."""

    def reloj(self, cuenta, t): return t
    def lejos(self): return DIST / 1.25
    def adelanto(self): return ACTUA_MS
# endregion


if __name__ == "__main__":
    print("20 s de línea                          botellas  malas   malas que pasan   buenas tiradas   golpe más chueco")
    for nombre, perfil in PERFILES.items():
        for clase in (PorTiempo, PorEncoder):
            r = correr(clase(), perfil)
            print(f"{nombre:24s} {clase.__name__[3:].lower():12s} {r['botellas']:8d} {r['malas']:6d} {r['malas_que_pasan']:17d} {r['buenas_tiradas']:16d} {r['desvio_max']:13.1f} mm")
    r = correr(PorEncoder(), PERFILES["velocidad fija"], sin_dictamen=0.05)
    print(f"\nsi la visión no contesta en 5 de cada 100: pasan {r['malas_que_pasan']} malas y se tiran {r['buenas_tiradas']} buenas de {r['botellas']}")
