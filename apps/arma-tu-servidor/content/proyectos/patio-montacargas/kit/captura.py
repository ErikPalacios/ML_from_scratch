"""Juntar las fotos que llegan sueltas, una por cámara, en tandas del mismo instante. No sabe nada de marcas ni de redes.

Cada cámara tiene su hilo, así que una que se atora no detiene a las demás: su lugar en la tanda llega como None.
"""
import threading
import time


class Tandas:
    def __init__(self, cuantas, cada_ns, margen_s=0.04, reloj=time.monotonic):
        self.n, self.cada, self.margen, self.reloj = cuantas, cada_ns, margen_s, reloj
        self.llego, self.abiertas = threading.Condition(), {}    # hora de la foto → [cuándo llegó la primera, las fotos]
        self.ultima, self.entregada, self.nacio = None, reloj(), reloj()

    # region tandas
    def entra(self, i, hora, foto):
        """La cámara i entregó una foto tomada a tal hora (en nanosegundos del reloj que comparten)."""
        with self.llego:
            if self.ultima is not None and hora <= self.ultima + self.cada // 2:
                return                                           # llegó tarde: esa tanda ya se decidió sin ella
            clave = next((h for h in self.abiertas if abs(h - hora) < self.cada // 2), hora)
            self.abiertas.setdefault(clave, [self.reloj(), [None] * self.n])[1][i] = (hora, foto)
            self.llego.notify()

    def siguiente(self, espera_s=0.15):
        """La tanda lista más nueva: (hora, fotos). Las viejas se tiran: para avisar, solo sirve el presente."""
        fin = self.reloj() + espera_s
        with self.llego:
            while not (listas := [h for h, (t, f) in self.abiertas.items() if None not in f or self.reloj() - t > self.margen]):
                falta = min([fin, *(t + self.margen for t, _ in self.abiertas.values())]) - self.reloj()
                if self.reloj() >= fin:
                    return self._nada()
                self.llego.wait(max(0.001, falta))
            hora = max(listas)
            fotos = self.abiertas[hora][1]
            self.abiertas = {h: v for h, v in self.abiertas.items() if h > hora + self.cada // 2}
        # la hora de la tanda es la de en medio; quien se aparte más de un milisegundo no tiene bien el reloj, y no cuenta
        horas = sorted(f[0] for f in fotos if f)
        self.ultima, self.entregada = horas[(len(horas) - 1) // 2], self.reloj()
        return self.ultima, [f[1] if f and abs(f[0] - self.ultima) < 1_000_000 else None for f in fotos]

    def _nada(self):
        """Nadie contestó. Aun así pasó el tiempo, y hay que decirlo: las pistas tienen que seguir avanzando."""
        ahora = self.reloj()
        if self.ultima is not None:
            self.ultima += int((ahora - self.entregada) * 1e9)
        self.entregada = ahora
        return self.ultima, [None] * self.n
    # endregion
