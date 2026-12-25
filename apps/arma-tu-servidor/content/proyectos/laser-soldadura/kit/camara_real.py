# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "harvesters"]
# ///
"""La cámara de verdad, con la misma cara que CamaraSim: `pasar()` entrega cuadros y `perdidos` cuenta disparos sin foto.

NO lo corrimos en el hardware. Usa GenICam por medio de harvesters, así que sirve con cualquier cámara que traiga un
productor GenTL (.cti). Los nombres de los nodos son los de una Blackfly S; ábrelos en el visor del fabricante y
confírmalos antes de confiar en ellos.
"""
import numpy as np
from harvesters.core import Harvester

from geometria import Optica

MARGEN = 10             # pulsos: entre leer un contador y leer el otro, la banda alcanza a avanzar un poco


class CamaraReal:
    def __init__(self, cfg, cti):
        self.cfg, self.o, self.perdidos = cfg, Optica(cfg["optica"]), 0
        self.h = Harvester()
        self.h.add_file(cti)
        self.h.update()
        self.ia = self.h.create(0)
        self.n = self.ia.remote_device.node_map
        self._ajustar(self.n)

    # region nodos
    def _ajustar(self, n):
        o = self.cfg["optica"]
        n.TriggerMode.value = "Off"
        n.PixelFormat.value = "Mono8"
        n.AdcBitDepth.value = "Bit10"                                  # con 12 bits, la misma franja da menos cuadros
        n.AcquisitionFrameRateEnable.value = False
        n.DeviceLinkThroughputLimit.value = n.DeviceLinkThroughputLimit.max
        n.OffsetX.value = n.OffsetY.value = 0
        n.Width.value, n.Height.value = o["columnas"], o["filas"]
        n.OffsetY.value = (1080 - o["filas"]) // 2 // 4 * 4            # la franja, al centro del sensor
        n.ExposureAuto.value = "Off"                                   # nada automático: la medida no puede cambiar sola
        n.GainAuto.value = "Off"
        n.ExposureTime.value = float(o["exposicion"])
        n.Gain.value = 0.0
        # un contador cuenta los pulsos que entran y el otro, las fotos que empiezan: la resta son los disparos perdidos
        for contador, evento in (("Counter0", "Line0"), ("Counter1", "ExposureStart")):
            n.CounterSelector.value = contador
            n.CounterEventSource.value = n.CounterTriggerSource.value = evento
            n.CounterEventActivation.value = n.CounterTriggerActivation.value = "RisingEdge"
            n.CounterDelay.value, n.CounterDuration.value = 0, n.CounterDuration.max
        # el encoder entra por la línea 0 (optoacoplada): un pulso, una foto
        n.TriggerSelector.value = "FrameStart"
        n.TriggerSource.value = "Line0"
        n.TriggerActivation.value = "RisingEdge"
        n.TriggerOverlap.value = "ReadOut"                             # expone mientras lee el cuadro anterior
        n.TriggerMode.value = "On"
    # endregion

    # region cuadros
    def _debe(self):
        """Pulsos que entraron menos fotos que empezaron."""
        valores = []
        for contador in ("Counter0", "Counter1"):
            self.n.CounterSelector.value = contador
            valores.append(self.n.CounterValue.value)
        return valores[0] - valores[1]

    def pasar(self, perfiles, silencio=0.5):
        """Entrega los cuadros de una pieza. Si la banda se para, se corta: una pieza a medias sale como «sin medida»."""
        self.ia.start()
        try:
            ultimo, antes = None, self._debe()
            for _ in range(perfiles):
                with self.ia.fetch(timeout=silencio) as buf:           # sin foto en este tiempo: harvesters avisa con un error
                    if ultimo is not None:
                        self.perdidos += max(buf.module.frame_id - ultimo - 1, 0)      # la foto salió y se perdió en el cable
                    ultimo = buf.module.frame_id
                    c = buf.payload.components[0]
                    yield np.array(c.data.reshape(c.height, c.width))  # copia: la memoria regresa a la cámara
            sin_foto = self._debe() - antes                            # el pulso entró y la cámara lo ignoró: no deja otra huella
            self.perdidos += sin_foto if sin_foto > MARGEN else 0
        finally:
            self.ia.stop()
    # endregion

    def cerrar(self):
        self.ia.destroy()
        self.h.reset()
