# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14", "pymodbus==3.17.0"]
# ///
"""El programa que corre en planta. Aquí, con el sensor y el PLC simulados:

    uv run inspecciona.py
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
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
    hilo = ThreadPoolExecutor(1)
    cuenta, inicio = hilo.submit(trabajo), time.monotonic()
    hilo.shutdown(wait=False)
    while not cuenta.done():
        if time.monotonic() - inicio > tope:
            raise TimeoutError(f"la cuenta pasó de {tope:.1f} s")
        latir()
        time.sleep(0.05)
    return cuenta.result()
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
            causas = [f"error: {type(e).__name__}: {e}"]
        self.plc.latir()
        self.plc.entregar(pieza, resultado, m)
        self.met.suma("piezas_total", resultado=resultado)
        self.met.suma("disparos_perdidos_total", perdidos() - antes)
        self.met.pon("puntos_invalidos", m.invalidos)
        self.met.pon("largo_mm", m.largo)
        self.met.pon("brillo_mediano", float(np.median(brillos)) if brillos else 0)
        self.met.guardar({"pieza": pieza, "resultado": resultado, "causas": causas, **{k: round(v, 3) for k, v in vars(m).items()}})
        return resultado, causas, m
# endregion


def demo():
    import shutil

    from pieza import LOTE, Pieza
    from plc_sim import PlcSim
    from sensor_sim import CamaraSim
    shutil.rmtree(DATOS, ignore_errors=True)
    cfg = leer_config()
    cam = CamaraSim(cfg, semilla=11)
    h = calibrar(cam)[0]
    DATOS.mkdir()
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
