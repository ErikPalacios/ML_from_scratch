# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14", "pymodbus==3.17.0"]
# ///
"""El programa que corre en planta. Aquí, con el sensor y el PLC simulados:

    uv run inspecciona.py
"""
import json
import math
import queue
import threading
import time
from pathlib import Path

import numpy as np

import pico
from calibra import SALIDA as CALIBRACION
from calibra import calibrar
from enlace_plc import LISTA, MIDIENDO, ESTADO, Enlace
from geometria import AQUI, leer_config
from metricas import Metricas
from mide import Medida, medir
from norma import decidir

DATOS = AQUI / "datos_generados"
QUEDAN = 180.0          # mm de banda entre la última foto (370) y el plazo del PLC (550)


# region latido
def latiendo(trabajo, latir, tope):
    """Hace `trabajo()` en otro hilo y late mientras espera: la cuenta puede tardar más de lo que el PLC aguanta sin latido.
    Si pasa de `tope` segundos ya no sirve la respuesta, y truena."""
    sale, inicio = queue.SimpleQueue(), time.monotonic()

    def corre():
        try:
            sale.put((trabajo(), None))
        except BaseException as e:
            sale.put((None, e))
    threading.Thread(target=corre, daemon=True).start()     # daemon: si se traba, no impide que el programa termine
    while sale.empty():
        if time.monotonic() - inicio > tope:
            raise TimeoutError(f"la cuenta pasó de {tope:.1f} s")
        latir()
        time.sleep(0.05)
    listo, error = sale.get()
    if error:
        raise error
    return listo
# endregion


# region inspeccionar
class Inspector:
    def __init__(self, cfg, h, plc, datos: Path = DATOS):
        self.cfg, self.h, self.plc, self.met = cfg, np.asarray(h), plc, Metricas(datos)
        self.paso, self.tope = cfg["banda"]["pulso"], QUEDAN / cfg["banda"]["velocidad"]
        plc.escribir(ESTADO, LISTA)

    def una(self, pieza, cuadros, perdidos=lambda: 0):
        """Una pieza de principio a fin. Pase lo que pase regresa un resultado, y si algo truena no es un OK."""
        self.plc.escribir(ESTADO, MIDIENDO)
        m, resultado, causas, brillos, antes = Medida(), "SIN MEDIDA", [], [], perdidos()
        try:
            filas, latido = [], 0.0
            for i, img in enumerate(cuadros):
                fila, brillo, _ = pico.extraer(img)
                filas.append(fila)
                if i % 200 == 0:
                    brillos.append(np.median(brillo))
                if time.monotonic() - latido > 0.2:     # el latido sale del mismo ciclo que mide: si éste se traba, se nota
                    self.plc.latir()
                    latido = time.monotonic()
            fin = time.perf_counter()
            m, _ = latiendo(lambda: medir(np.array(filas), self.h, self.paso), self.plc.latir, self.tope)
            resultado, causas = decidir(m, self.cfg, perdidos() - antes)
            self.demora = time.perf_counter() - fin
            self.met.pon("calculo_segundos", self.demora)
        except Exception as e:                          # un error del programa también es «sin medida», y queda escrito
            m, causas = Medida(), [f"error: {type(e).__name__}: {e}"]
        entregada = False
        try:
            self.plc.latir()
            self.plc.entregar(pieza, resultado, m)
            entregada = True
        finally:                                        # si la red se cayó aquí, la pieza queda escrita de todos modos
            self.anotar(pieza, resultado, causas, m, perdidos() - antes, brillos, entregada)
        return resultado, causas, m

    def anotar(self, pieza, resultado, causas, m, faltaron, brillos, entregada):
        self.met.suma("piezas_total", resultado=resultado)
        self.met.suma("disparos_perdidos_total", faltaron)
        self.met.pon("puntos_invalidos", m.invalidos)
        self.met.pon("largo_mm", m.largo)
        self.met.pon("brillo_mediano", float(np.median(brillos)) if brillos else 0)
        self.met.guardar({"pieza": pieza, "resultado": resultado, "causas": causas, "entregada": entregada,
                          **{k: round(v, 3) if math.isfinite(v) else None for k, v in vars(m).items()}})      # en JSON no existe nan
# endregion


def demo():
    from pieza import LOTE, Pieza
    from plc_sim import PlcSim
    from sensor_sim import CamaraSim
    cfg = leer_config()
    cam = CamaraSim(cfg, semilla=11)
    h = calibrar(cam)[0]
    DATOS.mkdir(exist_ok=True)
    for viejo in ("piezas.jsonl", "soldadura.prom"):        # solo lo suyo: en esa carpeta puede haber otras cosas
        (DATOS / viejo).unlink(missing_ok=True)
    CALIBRACION.write_text(json.dumps({"h": h.tolist()}))
    plc = PlcSim(espera_max=60)     # en la línea el plazo son 550 mm de banda; dibujar las fotos simuladas tarda más
    enlace = Enlace("127.0.0.1", plc.puerto)
    ins = Inspector(cfg, h, enlace)
    ins.tope = plc.espera_max       # aquí no hay banda que se acabe
    demora = []
    lote = [(p, None) for p in LOTE] + [(Pieza("buena, banda a 150 mm/s", semilla=6), lambda s: 150.0)]
    print(f"{'':3}{'pieza':<26}{'alto':>6}{'ancho':>7}{'socav.':>8}{'poro':>6}{'falta':>7}{'largo':>8}   resultado")
    for n, (p, v) in enumerate(lote, 1):
        plc.pedir(n)
        r, causas, m = ins.una(enlace.orden(), cam.pasar(p, v), lambda: cam.perdidos)
        pasa = plc.recoger(n)
        demora.append(ins.demora)
        while not enlace.enterado():
            time.sleep(0.005)
        print(f"{n:<3}{p.nombre:<26}{m.alto:>6.2f}{m.ancho:>7.2f}{m.socavado:>8.2f}{m.poro:>6.2f}{m.sin_soldar:>7.1f}{m.largo:>8.1f}   {r}")
        print(f"   PLC: {'la deja pasar' if pasa else 'la aparta'}{'. ' + '; '.join(causas) if causas else ''}")
    enlace.cerrar()
    plc.apagar()
    print(f"\nde la última foto al resultado: {max(demora):.2f} s la más lenta")
    print("\n" + "\n".join(x for x in ins.met.prom.read_text().splitlines() if x[0] != "#" and "calculo" not in x))


if __name__ == "__main__":
    demo()
