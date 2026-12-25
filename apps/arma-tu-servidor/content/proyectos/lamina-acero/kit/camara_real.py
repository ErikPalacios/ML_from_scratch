# /// script
# requires-python = ">=3.12"
# dependencies = ["harvesters==1.4.3", "numpy", "pyyaml"]
# ///
"""La cámara de verdad, por GigE Vision (GenICam). Misma interfaz que el simulador: leer() → (bloque, primera línea), o None.
NO la corrimos en el hardware. Los nombres de los nodos son los del estándar SFNC; confirma los de tu cámara en su manual."""
import numpy as np
from harvesters.core import Harvester

from fisica import CONFIG, geometria


# region real
class CamaraReal:
    def __init__(self, cti=CONFIG["camara"]["cti"], avanza=lambda: False, lineas=512):
        """cti: el controlador GenTL que instala el fabricante. avanza: le pregunta al PLC si la lámina se mueve."""
        self.h = Harvester(); self.h.add_file(cti); self.h.update()
        self.ia, self.px, self.lineas, self.avanza = self.h.create(0), CONFIG["camara"]["pixeles"], lineas, avanza
        n = self.ia.remote_device.node_map
        n.PixelFormat.value, n.Width.value, n.Height.value = "Mono8", self.px, lineas      # un «cuadro» son 512 líneas seguidas
        n.TriggerSelector.value, n.TriggerMode.value = "LineStart", "On"                   # cada disparo de la caja = una línea
        n.TriggerSource.value, n.TriggerActivation.value = "Line1", "RisingEdge"
        n.ExposureMode.value, n.ExposureTime.value = "Timed", geometria()["exposicion"]    # fija: que no cambie con la velocidad
        n.GainAuto.value = "Off"
        self.antes, self.bloque = None, 0
        self.ia.start()

    def leer(self, n=None):
        b = self.ia.try_fetch(timeout=3)
        if b is None:                                                                      # tres segundos sin un bloque completo
            if self.avanza():
                raise TimeoutError("la lámina avanza y la cámara no manda líneas: revisa disparo, fibra y corriente")
            return None                                                                    # la línea está parada: es normal
        with b:
            c, numero = b.payload.components[0], b.module.frame_id
            if self.antes is not None:                                                     # si falta un cuadro, el salto se nota aquí
                self.bloque += (numero - self.antes) if numero > self.antes else numero - self.antes + 65535   # la cuenta de 16 bits da la vuelta
            self.antes = numero
            return c.data.reshape(c.height, c.width).copy(), self.bloque * self.lineas     # la memoria es de la cámara: se copia y se suelta
# endregion

    def cerrar(self):
        self.ia.stop(); self.ia.destroy(); self.h.reset()


if __name__ == "__main__":                       # el visor de la puesta en marcha: enfoque, ángulo y brillo, a lo ancho
    cam = CamaraReal()
    while True:
        if (dato := cam.leer()) is None:
            continue
        claro, oscuro = dato[0][0::2].mean(0), dato[0][1::2].mean(0)
        detalle = np.abs(np.diff(claro))
        for nombre, v, f in (("claro %", claro / 2.55, np.mean), ("oscuro %", oscuro / 2.55, np.mean), ("enfoque", detalle, lambda z: np.percentile(z, 99))):
            print(f"{nombre:<9}", *(f"{f(z):6.1f}" for z in np.array_split(v, 8)))
