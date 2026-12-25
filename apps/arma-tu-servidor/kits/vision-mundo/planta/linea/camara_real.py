"""La cámara de mentiras, con la misma cara que camara_real.py: `pasar()`, `perdidos` y `cerrar()`.

instala.sh la pone en lugar de la de verdad, porque aquí no hay cámara. Todo lo demás del servicio es tu código, sin tocar.
Da una foto por cada pulso del encoder que ve el PLC, así que si la banda se para, las fotos se acaban, como en la línea.
Para ir a la velocidad de la banda dibuja un perfil de cada diez y lo repite."""
import time

import numpy as np
from pymodbus.client import ModbusTcpClient

from pieza import LOTE, sombra
from sensor_sim import CamaraSim

PULSOS, CUAL, SALTO = 31, 36, 10                         # registros del encoder y de la pieza que viene; un dibujo cada 10 perfiles


class CamaraReal:
    def __init__(self, cfg, cti):
        self.cfg, self.perdidos = cfg, 0
        self.cam = CamaraSim(cfg, semilla=11)
        self.red = ModbusTcpClient(cfg["plc"]["host"], port=cfg["plc"]["puerto"], timeout=0.5)
        if not self.red.connect():
            raise ConnectionError("la cámara de mentiras no encontró el encoder")
        self.dibujos = [self._dibuja(p) for p in LOTE]
        y = self.cam.y
        self.vacio = self.cam.cuadro(np.full(len(y), -cfg["pieza"]["espesor"], np.float32),
                                     np.full(len(y), 0.05, np.float32), np.zeros(len(y), bool))

    def _dibuja(self, p):
        paso, y = self.cfg["banda"]["pulso"], self.cam.y
        s = np.arange(0, p.largo, paso)
        z, rho = p.superficie(s, y).astype(np.float32), p.reflectancia(s, y).astype(np.float32)
        tapado = sombra(z, paso, self.cfg["optica"]["angulo"])
        return [self.cam.cuadro(z[i], rho[i], tapado[i]) for i in range(SALTO // 2, len(s), SALTO)]

    def _lee(self):
        r = self.red.read_holding_registers(PULSOS, count=CUAL - PULSOS + 1)
        if r.isError():
            raise ConnectionError("la cámara de mentiras perdió el encoder")
        return r.registers[0] * 65536 + r.registers[1], r.registers[CUAL - PULSOS]

    def pasar(self, perfiles, silencio=0.5):
        """La orden llega cuando la pieza tapa la fotocelda, que está 70 mm antes de la línea."""
        inicio, cual = self._lee()
        dibujo, antes = self.dibujos[cual % len(LOTE)], round(70 / self.cfg["banda"]["pulso"])
        hay, movio = 0, time.monotonic()
        for k in range(perfiles):
            while k >= hay:                              # todavía no llega ese pulso
                nuevo = (self._lee()[0] - inicio) % 2**32
                if nuevo > hay:
                    hay, movio = nuevo, time.monotonic()
                elif time.monotonic() - movio > silencio:
                    raise TimeoutError("la banda se paró a media pieza")
                else:
                    time.sleep(0.002)
            i = (k - antes) // SALTO
            yield (dibujo[i] if 0 <= i < len(dibujo) else self.vacio).copy()

    def cerrar(self):
        self.red.close()
