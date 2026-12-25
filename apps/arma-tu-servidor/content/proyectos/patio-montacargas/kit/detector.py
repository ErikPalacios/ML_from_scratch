"""Las cámaras y la red de verdad, con la misma interfaz que patio.py: tanda() → (hora, [(clase, u, v), …] por cámara).

Este archivo NO lo corrimos en el hardware. Sigue las notas de la marca sobre PTP y PTPSync, y la guía de Ultralytics para
correr un motor TensorRT; antes de confiar, revísalo nodo por nodo con tus cámaras.
"""
import json
import os
import threading
import time

import numpy as np

from captura import Tandas
from geometria import Camara

CLASES = {0: "montacargas", 1: "persona"}


def carga_calibracion(ruta):
    with open(ruta) as f:
        todo = json.load(f)
    if todo.get("simulada", True):                               # la de las fotos inventadas nunca llega al patio
        raise SystemExit(f"{ruta} salió de fotos simuladas: calibra con --fotos y --intrinsecos")
    return [Camara(n, np.array(c["K"]), np.array(c["R"]), np.array(c["t"]), dist=c["dist"]) for n, c in todo["camaras"].items()]


class PatioReal:
    def __init__(self, ruta_calib, series, motor, cuadros=20):
        from arena_api.system import system                      # el SDK de la marca de las cámaras
        from ultralytics import YOLO

        self.cams, self.cero = carga_calibracion(ruta_calib), None
        self.red, self.version = YOLO(motor, task="pose"), os.path.realpath(motor)   # la flecha «actual», ya resuelta
        self.tandas = Tandas(len(series), int(1e9 / cuadros))
        self._conecta(system, series, cuadros)

    # region camaras
    def _conecta(self, system, series, cuadros, paciencia_s=90):
        """Al volver la luz, el switch y las cámaras tardan en despertar: se les espera. Si una no llega, se sigue sin ella."""
        fin = time.monotonic() + paciencia_s
        while len(info := {d["serial"]: d for d in system.device_infos}) < len(series) and time.monotonic() < fin:
            time.sleep(3)
        disp = {i: system.create_device(info[s])[0] for i, s in enumerate(series) if s in info}
        for d in disp.values():
            d.nodemap["PtpEnable"].value = True                  # se ponen a la hora por la red (IEEE 1588)
        papel = lambda d: d.nodemap["PtpStatus"].value
        # hasta que una mande y las demás la sigan, sus relojes todavía pueden dar un brinco
        while sorted(map(papel, disp.values())) != ["Master"] + ["Slave"] * (len(disp) - 1):
            if time.monotonic() > fin + 60:
                raise SystemExit("las cámaras no se pusieron a la hora: revisa el switch")
            time.sleep(1)
        for i, d in disp.items():
            m = d.nodemap
            # de noche, hasta 5 ms (14 mm de barrido a 10 km/h); con sol la cámara baja sola, y si le falta luz sube la ganancia
            m["ExposureAuto"].value, m["ExposureAutoLimitAuto"].value = "Continuous", "Off"
            m["ExposureAutoUpperLimit"].value, m["GainAuto"].value = 5000.0, "Continuous"
            # cada cámara agenda sus propias fotos con el reloj que comparten: la computadora no da la orden, solo recibe
            m["AcquisitionStartMode"].value = "PTPSync"
            m["AcquisitionFrameRateEnable"].value = True
            m["AcquisitionFrameRate"].value = m["AcquisitionFrameRate"].max
            m["PTPSyncFrameRate"].value = float(cuadros)
            d.start_stream(4)
            threading.Thread(target=self._recibe, args=(i, d), daemon=True).start()
    # endregion

    def _recibe(self, i, d):
        """El hilo de una cámara: solo recibe y entrega. Si calla, sigue intentando sin estorbar a las otras."""
        while True:
            try:
                b = d.get_buffer(timeout=1000)
            except Exception:                                    # sin foto en un segundo: su lugar queda en None
                time.sleep(0.05)
                continue
            foto, hora = np.ctypeslib.as_array(b.pdata, (b.height, b.width)).copy(), b.timestamp_ns
            d.requeue_buffer(b)
            self.tandas.entra(i, hora, foto)

    # region leer
    def tanda(self):
        """Cuatro fotos del mismo instante, y de cada una solo salen puntos. La imagen se suelta aquí mismo."""
        hora, fotos = self.tandas.siguiente()
        if hora is None or not any(f is not None for f in fotos):
            return self._segundos(hora), [None] * len(fotos)
        # el motor se compiló para cuatro fotos: donde falta una va una negra, y su respuesta no se usa
        lote = [np.zeros((1200, 1920, 3), np.uint8) if f is None else np.repeat(f[:, :, None], 3, axis=2) for f in fotos]
        salida = []
        for cam, f, r in zip(self.cams, fotos, self.red.predict(lote, imgsz=(416, 640), conf=0.4, verbose=False)):
            if f is None:
                salida.append(None)
                continue
            # la red se entrenó para marcar un punto por objeto: el centro de su huella en el piso
            pie, clase = r.keypoints.xy[:, 0].cpu().numpy(), r.boxes.cls.int().tolist()
            hay = [(CLASES[c], p) for c, p in zip(clase, pie) if p[0] > 0]
            rectos = cam.endereza([p for _, p in hay]) if hay else []
            salida.append([(c, float(u), float(v)) for (c, _), (u, v) in zip(hay, rectos)])
        return self._segundos(hora), salida
    # endregion

    def _segundos(self, hora):
        """La hora de la foto en segundos desde la primera. Sin fotos todavía, corre el reloj de la computadora."""
        if hora is None:
            return time.monotonic() - self.tandas.nacio
        self.cero = hora if self.cero is None else self.cero
        return (hora - self.cero) / 1e9
