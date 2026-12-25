"""La cámara de mentiras de las estaciones de base: una placa de acero a contraluz. La trae el kit; tú no la escribes.

Contraluz quiere decir que la lámpara está detrás de la placa: el fondo sale claro y la placa, negra. Es la forma más limpia
de medir un contorno. La banda avanza a lo ancho de la foto, así que el movimiento emborrona las dos orillas.
"""
import time

import numpy as np

CLARO, OSCURO = 200.0, 12.0     # lo que marca el fondo con luz normal y 100 µs, y lo que se cuela en lo negro
ELECTRONES = 10662 / 255        # electrones por cada nivel: el píxel de esta cámara se llena con 10,662 (ficha EMVA 1288)
LECTURA = 1.0                   # ruido de leer el sensor, en niveles [supuesto]
LENTE = 1.0                     # píxeles que el lente ensancha una orilla [supuesto]


class CamaraBase:
    def __init__(self, cfg, semilla=0, campo=None):
        """`campo`: los mm que de verdad caben en la foto. Si alguien movió la cámara, ya no son los de config.toml."""
        self.cfg, self.o = cfg, cfg["optica"]
        self.px = (campo or self.o["campo"]) / self.o["columnas"]        # mm por píxel, los de verdad
        self.rng = np.random.default_rng(semilla)

    def foto(self, ancho=None, centro=0.0, giro=0.0, luz=1.0, exposicion=None, velocidad=0.0, mugre=()):
        """Una foto de filas × columnas, de 0 a 255.

        ancho: mm de la placa (None = no hay placa) · centro: mm a la derecha del centro · giro: grados
        luz: 1 es la lámpara nueva · exposicion: µs · velocidad: mm/s de la banda mientras el obturador está abierto
        mugre: manchas en la lámpara, como (columna, ancho en píxeles)
        """
        filas, cols, t = self.o["filas"], self.o["columnas"], exposicion or self.o["exposicion"]
        x = (np.arange(cols) - (cols - 1) / 2)[None, :] * self.px
        y = (np.arange(filas) - (filas - 1) / 2)[:, None] * self.px
        pasa = np.ones((filas, cols))                                     # cuánta luz llega a cada píxel, de 0 a 1
        if ancho is not None:
            a = np.radians(giro)
            corre = velocidad * t / 1e6                                   # mm que avanza la placa durante la foto
            pasos = np.linspace(-0.5, 0.5, 9) * corre
            pasa = np.mean([self._fuera(np.abs((x - centro - p) * np.cos(a) + y * np.sin(a)) - ancho / 2) for p in pasos], axis=0)
        for col, grueso in mugre:
            pasa = pasa * self._fuera((np.abs(np.arange(cols) - col) - grueso / 2)[None, :] * self.px)
        limpia = OSCURO + (CLARO - OSCURO) * pasa * luz * t / 100
        ruido = np.sqrt(LECTURA**2 + limpia / ELECTRONES)                 # la luz llega en granos: más luz, más ruido, pero crece menos
        return np.rint(limpia + ruido * self.rng.normal(size=limpia.shape)).clip(0, 255).astype(np.uint8)

    def _fuera(self, d):
        """Pasa de 0 a 1 al salir de la placa, sin escalón: `d` son mm desde la orilla."""
        return 0.5 * (1 + np.tanh(1.6 * d / (LENTE * self.px)))


class CamaraEnVivo(CamaraBase):
    """La misma cámara, pero las fotos llegan cuando llegan: `siguiente()` da la que sigue, o None si todavía no hay."""

    def __init__(self, cfg, semilla=0, cada=0.05, campo=None):
        super().__init__(cfg, semilla, campo)
        self.cada, self.perdidos, self.cola, self.lista = cada, 0, [], 0.0

    def poner(self, ancho, fotos=5, se_corta_en=None, **foto):
        """Una placa entra a la zona de la cámara. `se_corta_en`: en qué foto se suelta el cable."""
        self.cola = [self.foto(ancho, centro=c, **foto) for c in self.rng.uniform(-3, 3, fotos)][:se_corta_en]
        self.lista = time.monotonic() + self.cada

    def siguiente(self):
        if not self.cola or time.monotonic() < self.lista:
            return None
        self.lista = time.monotonic() + self.cada
        return self.cola.pop(0)


def guardar_pgm(ruta, foto):
    """El formato de imagen más simple que hay: un renglón de texto con el tamaño y luego un byte por píxel."""
    filas, cols = foto.shape
    ruta.write_bytes(f"P5\n# foto simulada\n{cols} {filas}\n255\n".encode() + foto.tobytes())
