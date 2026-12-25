"""El controlador de la cámara de verdad (Basler acA1440-73gm, GigE). La misma forma que el simulador: entrega imágenes.

NO lo hemos corrido en el hardware: está escrito con la documentación del fabricante. Necesita `uv run --with pypylon`.
"""
import cv2
from pypylon import pylon

from simulador import CFG

F = CFG["foto"]


# region camara
class Camara:
    def __init__(self):
        self.cam = pylon.InstantCamera(pylon.TlFactory.GetInstance().CreateFirstDevice())
        self.cam.Open()
        poner = lambda nombre, valor: self.cam.GetNodeMap().GetNode(nombre).SetValue(valor)
        # la fotocelda dispara la foto directo, por la línea 1: ni el PLC ni la computadora se meten en ese camino
        poner("TriggerSelector", "FrameStart"); poner("TriggerMode", "On")
        # la fotocelda es NPN y va en modo oscuro: cuando LLEGA la botella cierra a tierra. la línea 1 está aislada por dentro y va
        # entre +24 V y esa señal, sin resistencia: al cerrar pasa corriente y la línea SUBE, por eso se dispara al subir
        poner("TriggerSource", "Line1"); poner("TriggerActivation", "RisingEdge")
        poner("ExposureTimeAbs", F["exposicion_us"])
        # el temporizador de la cámara dibuja el pulso del panel y sale por la línea 3 (GPIO), que es la rápida:
        # la línea 2 pasa por un optoacoplador y sus orillas lentas alargarían un pulso tan corto
        poner("TimerTriggerSource", "ExposureStart"); poner("TimerDelayAbs", 0.0); poner("TimerDurationAbs", F["estrobo_us"])
        poner("LineSelector", "Line3"); poner("LineMode", "Output"); poner("LineSource", "TimerActive")
        # esta salida trabaja al revés: con el temporizador activo BAJA a tierra (colector abierto). Es lo que pide la entrada NPN del
        # panel, así que va sin invertir. En la entrada PNP, o invertida, el panel quedaría prendido casi siempre
        poner("LineInverter", False)
        # ganancia y exposición fijas: si la cámara se acomoda sola, un panel que se apaga no se nota hasta que es tarde
        poner("GainAuto", "Off"); poner("ExposureAuto", "Off")
        # con los paquetes de fábrica da 68 fotos por segundo; así, 73. La tarjeta de red debe aceptar paquetes grandes (jumbo frames)
        poner("GevSCPSPacketSize", 4000); poner("GevSCBWR", 5)

    def __iter__(self):
        self.cam.StartGrabbing(pylon.GrabStrategy_OneByOne)      # todas, en orden: aquí no se vale saltarse una
        while self.cam.IsGrabbing():
            r = self.cam.RetrieveResult(5000, pylon.TimeoutHandling_Return)
            if r is None or not r.IsValid():
                continue                                         # cinco segundos sin botellas: la línea está parada
            if r.GrabSucceeded():
                yield cv2.rotate(r.Array, cv2.ROTATE_90_COUNTERCLOCKWISE)       # la cámara va parada de lado
            r.Release()
# endregion
