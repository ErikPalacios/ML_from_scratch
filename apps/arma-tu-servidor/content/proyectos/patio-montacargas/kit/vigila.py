# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.1", "scipy>=1.14", "prometheus-client>=0.21", "pymodbus>=3.8"]
# ///
"""El programa que corre en el patio, 20 veces por segundo: leer, fusionar, decidir, avisar y dejar registro.

    uv run vigila.py --simulado --vueltas 150      # sin cámaras ni PLC
    python vigila.py --calib calib.json --motor modelos/actual/patio-pose.engine --series S1 S2 S3 S4      # en el gabinete
"""
import argparse
import json
import time
from datetime import datetime

import numpy as np
from prometheus_client import Counter, Gauge, Histogram, start_http_server

from aviso import Aviso
from fusion import Fusion
from geometria import CFG
from salida_plc import PlcSimulado, SalidaModbus
from salud import Salud

CICLO = Histogram("patio_ciclo_segundos", "De tener los puntos a mandar el recado", buckets=[0.001, 0.002, 0.005, 0.01, 0.025, 0.05])
AVISOS, FALLOS = Counter("patio_avisos", "Veces que se prendió la luz"), Counter("patio_fallos", "Vueltas sin una sola foto")
ESTADO, PISTAS = Gauge("patio_estado", "0 fuera, 1 degradado, 2 bien"), Gauge("patio_pistas", "Cosas que se siguen", ["clase"])
GIRO = Gauge("patio_giro_grados", "Cuánto parece haber girado cada cámara desde que se calibró", ["camara"])
APORTA = Gauge("patio_aporta", "De lo que cada cámara debería ver, qué parte marcó", ["camara"])


def registro(**dato):
    """Una línea por suceso, solo números. Nunca una imagen, nunca quién era."""
    print(json.dumps(dict(hora=datetime.now().astimezone().isoformat(timespec="milliseconds"), **dato), ensure_ascii=False), flush=True)


class Vigia:
    def __init__(self, fuente, plc, anota=registro):
        self.fuente, self.plc, self.anota = fuente, plc, anota
        self.fusion, self.aviso, self.salud = Fusion(fuente.cams), Aviso(), Salud(fuente.cams)
        self.t, self.ultima_foto, self.quejas = None, None, {}

    # region vuelta
    def vuelta(self):
        """Una vuelta completa. Haya fotos o no, el PLC recibe un recado que dice si puede confiar."""
        t, puntos = self.fuente.tanda()                          # con cámaras, aquí se espera la foto: ella marca el paso
        t0, antes = time.perf_counter(), self.aviso.prendido
        # el tiempo lo pone la hora de la foto, no el número de vuelta: si se perdieron fotos, las pistas avanzan ese hueco
        dt = 0.0 if self.t is None else max(0.0, t - self.t)
        self.t = t
        pistas = self.fusion.paso(puntos, dt)
        ahora = self.aviso.paso(pistas, dt)
        estado, mal = self.salud.paso(self.fusion.puntos, pistas, dt)
        self.plc.manda(estado, ahora, self.aviso.peor)
        CICLO.observe(time.perf_counter() - t0)
        self._cuenta(t, estado, mal, pistas)
        if ahora != antes:
            AVISOS.inc(ahora)
            falta, cerca, *_ = self.aviso.peor or (None, None)
            self.anota(t=round(t, 2), suceso="prende" if ahora else "apaga", falta_s=falta and round(falta, 1), pasarian_a_m=cerca and round(cerca, 1))
        # un segundo sin fotos se aguanta; diez, no: el programa se cierra y systemd lo vuelve a levantar desde cero
        if self.ultima_foto is None or any(p is not None for p in puntos):
            self.ultima_foto = t
        if t - self.ultima_foto > CFG["salud"]["muere_s"]:
            raise SystemExit("ninguna cámara contesta: se reinicia")
        return estado
    # endregion

    def _cuenta(self, t, estado, mal, pistas):
        ESTADO.set(estado)
        FALLOS.inc(all(p is None for p in self.fusion.puntos))
        for clase in ("montacargas", "persona"):
            PISTAS.labels(clase).set(sum(p.clase == clase for p in pistas))
        for i, cam in enumerate(self.fuente.cams):
            GIRO.labels(cam.nombre).set(float(np.degrees(np.linalg.norm(self.salud.giro[i]))))
            APORTA.labels(cam.nombre).set(self.salud.aporta[i])
            nueva, vieja = mal.get(cam.nombre), self.quejas.get(cam.nombre)
            if (nueva or {}).get("suceso") != (vieja or {}).get("suceso"):   # se anota cuando cambia, no 20 veces por segundo
                self.anota(t=round(t, 2), camara=cam.nombre, **(nueva or dict(suceso="camara_bien")))
        self.quejas = mal


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--simulado", action="store_true")
    a.add_argument("--vueltas", type=int, default=0)
    a.add_argument("--calib"), a.add_argument("--motor"), a.add_argument("--series", nargs=4)
    a.add_argument("--metricas", type=int, default=9108)
    a = a.parse_args()
    if a.simulado:
        from patio import PatioSimulado, cruce_peligroso
        fuente, plc = PatioSimulado(cruce_peligroso(10)[0]), PlcSimulado()
    else:
        from detector import PatioReal
        start_http_server(a.metricas)
        fuente = PatioReal(a.calib, a.series, a.motor, CFG["camaras"]["cuadros"])
        plc = SalidaModbus(CFG["plc"]["ip"], CFG["plc"]["puerto"])
        registro(suceso="arranca", modelo=fuente.version, calibracion=a.calib)
    vigia, k = Vigia(fuente, plc), 0
    while not a.vueltas or k < a.vueltas:
        vigia.vuelta()
        k += 1
    t = {m.name.split("_")[-1]: m.value for m in list(CICLO.collect())[0].samples if m.name.endswith(("_sum", "_count"))}
    print(f"{k} vueltas · {1000 * t['sum'] / t['count']:.2f} ms por vuelta para fusionar, decidir y mandar")


if __name__ == "__main__":
    main()
