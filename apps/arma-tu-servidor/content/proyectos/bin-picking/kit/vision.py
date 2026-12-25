"""Tomar, pensar y decidir: lo que pasa entre que el robot avisa que ya salió y que pide el siguiente agarre."""
import json
import logging
import os
import threading
import time

import numpy as np

import cinematica as cin
import maestro
from agarre import proponer
from pieza import a_rotvec
from pose import encontrar
from separar import por_donde_revolver

log = logging.getLogger("vision")
MAX_EDAD = 20.0      # s: una foto más vieja que esto ya no dice dónde están las piezas


# region vision
class Vision:
    """Toma y piensa en su propio hilo. Al robot siempre se le contesta algo, aunque sea «no»."""

    def __init__(self, escaner, T_base_cam, referencia=None, malas=None):
        self.escaner, self.T, self.candado = escaner, T_base_cam, threading.Lock()
        self.referencia, self.malas = referencia, malas          # dónde quedó el perno maestro; dónde se guardan los intentos fallidos
        self.lista_, self.foto, self.cuando, self.listo = [], 0, 0.0, threading.Event()
        self.vetados, self.ultimo, self.trabajando, self.otra, self.seguidas, self.pendiente = [], None, False, False, 0, False
        self.m = {"fotos": 0, "poses": 0, "agarres": 0, "sin_agarre": 0, "fallas": 0, "bien": 0, "mal": 0, "segundos": 0.0, "maestro_mm": 0.0}

    def tomar(self):
        with self.candado:
            self.listo.clear()
            if self.trabajando:
                self.otra = True                           # la que va a medias se tomó antes: al terminar se repite
                return
            self.trabajando, self.cuando = True, time.time()
        threading.Thread(target=self._pensar, daemon=True).start()

    def _pensar(self):
        while True:
            t0, lista, self.cuando = time.time(), None, time.time()
            try:
                self.nube = self.escaner.captura()
                self.seguidas = 0
                hs, nube = encontrar(self.nube, self.T)
                if self.referencia is not None:
                    self.m["maestro_mm"] = d = min(maestro.corrido(nube, self.referencia), 99.0)
                    if d > maestro.M["corrido_max"]:
                        raise RuntimeError(f"el perno maestro aparece corrido {d:.1f} mm: se movió la cámara o algo lo tapa")
                buenos = (a for a in proponer(hs, nube, self.T, q0=cin.casa()) if all(np.linalg.norm(a.T[:3, 3] - v) > 25 for v in self.vetados))
                lista = [a for a, _ in zip(buenos, range(3))]
                self.revolver = por_donde_revolver(nube)
                self.m["poses"], self.m["agarres"], self.m["sin_agarre"] = len(hs), self.m["agarres"] + bool(lista), self.m["sin_agarre"] + (not lista)
            except Exception:                              # la cámara se cayó o la nube llegó mal: el robot debe enterarse
                log.exception("falla al tomar o al calcular")
                self.m["fallas"] += 1
                self.seguidas += 1
            with self.candado:
                self.m["fotos"], self.m["segundos"] = self.m["fotos"] + 1, time.time() - t0
                if self.otra:
                    self.otra = False
                    continue
                self.lista_, self.foto, self.trabajando = lista, self.foto + 1, False
                self.listo.set()
                return

    def pedir(self):
        """La respuesta para el robot. Cada foto sirve para un solo agarre: después de sacar una, la pila cambió."""
        limite = time.time() + 8.0
        if self.listo.is_set() and time.time() - self.cuando > MAX_EDAD:
            self.listo.clear()                             # foto vieja: quien pide ya está afuera de la vista, se toma otra
        if not self.listo.is_set() and not self.trabajando:
            self.tomar()
        a_tiempo = self.listo.wait(limite - time.time())
        self.listo.clear()
        if not a_tiempo or self.lista_ is None:
            return (-1, *[0.0] * 6, self.foto)
        if not self.lista_:
            self.vetados = []
            return (0, *(np.array(self.revolver) / 1000), 0.0, 0.0, 0.0, self.foto)
        self.ultimo, self.pendiente = self.lista_[0], True
        T = self.ultimo.T
        return (1, *(T[:3, 3] / 1000), *a_rotvec(T[:3, :3]), self.foto)

    def reconectado(self):
        """Llegó una conexión nueva y el último agarre se quedó sin respuesta: el robot se detuvo a la mitad. Cuenta como fallido."""
        if self.pendiente:
            self.anotar(False)

    def anotar(self, bien):
        self.pendiente = False
        self.m["bien" if bien else "mal"] += 1
        self.vetados = [] if bien or self.ultimo is None else self.vetados + [self.ultimo.T[:3, 3]]
        log.info(json.dumps({"foto": self.foto, "bien": bien, "puntaje": round(self.ultimo.puntaje, 3) if self.ultimo else None, "segundos": round(self.m["segundos"], 2)}))
        if self.malas and not bien and self.ultimo:        # la nube del intento que falló: es lo primero que se va a buscar
            np.savez_compressed(self.malas / f"{int(time.time() * 1000)}.npz", nube=self.nube.astype(np.float32), agarre=self.ultimo.T)
            for vieja in sorted(self.malas.glob("*.npz"))[:-200]:
                vieja.unlink()
# endregion


# region guardia
def guardia(v, tope=15.0):
    """Una cámara trabada no se arregla con esperar: el proceso se sale y systemd lo levanta con una conexión nueva."""
    while not (v.seguidas >= 3 or (v.trabajando and time.time() - v.cuando > tope)):
        time.sleep(0.5)
    log.critical("tres fallas seguidas o una foto que no termina: reinicio")
    os._exit(1)
# endregion
