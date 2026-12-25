"""El anillo: memoria apartada una sola vez, donde la cámara escribe y el detector lee sin estorbarse.
La cámara jamás espera. Si no hay lugar, el bloque se pierde, se cuenta y el mapa dice «sin inspección» en esos metros."""
import threading

import numpy as np


# region anillo
class Anillo:
    def __init__(self, lugares, lineas, pixeles):
        self.datos = np.zeros((lugares, lineas, pixeles), np.uint8)      # nada se aparta mientras la línea corre
        self.pulso = np.zeros(lugares, np.int64)
        self.escrito = self.leido = self.perdidos = self.fin = 0         # fin: hasta qué pulso llegó la cámara, se haya guardado o no
        self.cerrado, self.error, self.hay = False, None, threading.Condition()

    def poner(self, bloque, pulso):
        with self.hay:
            self.fin = pulso + len(bloque)
            if self.escrito - self.leido == len(self.datos):             # el detector va atrasado una vuelta completa
                self.perdidos += 1
                return False
            lugar = self.escrito % len(self.datos)
        self.datos[lugar] = bloque                                       # la copia va fuera del candado: es lo lento
        with self.hay:
            self.pulso[lugar] = pulso
            self.escrito += 1
            self.hay.notify_all()
        return True

    def tomar(self):
        """Devuelve una VISTA del bloque más viejo; hay que llamar a soltar() cuando ya no se use. None: la cámara terminó."""
        with self.hay:
            self.hay.wait_for(lambda: self.leido < self.escrito or self.cerrado)
            if self.leido == self.escrito:
                return None
            lugar = self.leido % len(self.datos)
            return self.datos[lugar], int(self.pulso[lugar])

    def soltar(self):
        with self.hay:
            self.leido += 1
            self.hay.notify_all()
# endregion

    def cerrar(self, error=None):
        with self.hay:
            self.cerrado, self.error = True, error or self.error
            self.hay.notify_all()

    @property
    def ocupado(self):
        return (self.escrito - self.leido) / len(self.datos)


# region hilo
def hilo_camara(camara, anillo, bloques=None, esperar=False):
    """El hilo que solo lee la cámara. Pase lo que pase cierra el anillo: si no, el detector esperaría para siempre.
    esperar=True es nada más para el simulador, que corre a otro ritmo que la línea."""
    def corre():
        error, faltan = None, float("inf") if bloques is None else bloques
        try:
            while faltan > 0 and not anillo.cerrado:
                dato = camara.leer(anillo.datos.shape[1])
                if dato is None:                                         # la lámina está parada: no hay nada que ver
                    continue
                if esperar:
                    with anillo.hay:
                        anillo.hay.wait_for(lambda: anillo.escrito - anillo.leido < len(anillo.datos) or anillo.cerrado)
                anillo.poner(*dato)
                faltan -= 1
        except Exception as e:                                           # se guarda y truena en el hilo principal
            error = e
        finally:
            anillo.cerrar(error)
    h = threading.Thread(target=corre, daemon=True)
    h.start()
    return h
# endregion
