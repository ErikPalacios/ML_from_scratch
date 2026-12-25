# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14", "pymodbus==3.17.0"]
# ///
"""El PLC de mentiras, en su propia terminal y con puerto fijo. Pide piezas, vigila el latido y cuenta qué pasó con cada una.

    uv run correr.py plc_base                    # pide una pieza cada 2 segundos, hasta que oprimas Ctrl+C
    uv run correr.py plc_base --piezas 3
    uv run correr.py plc_base --segundos 5       # se apaga solo
"""
import argparse
import asyncio
import logging
import math
import sys
import threading
import time
from pathlib import Path

sys.path[:0] = [str(p) for p in (Path(__file__).resolve().parent.parent / "pipeline", Path(__file__).resolve().parent) if p.exists()]
import enlace_plc as R  # noqa: E402
from mundo import estado  # noqa: E402
from plc_sim import PlcSim  # noqa: E402


class PlcBase(PlcSim):
    def __init__(self, puerto=5020, espera_max=2.0):
        """Como PlcSim, pero en el puerto que le digas."""
        self.puerto, self.espera_max, self.bitacora = puerto, espera_max, []
        self.lazo = asyncio.new_event_loop()
        threading.Thread(target=self.lazo.run_forever, daemon=True).start()
        self._en_lazo(self._abrir())


def operar(plc, piezas=None, cada=2.0, avisa=print, segundos=None):
    """La rutina de la máquina: mientras haya latido y la visión diga «lista», pide; si no, detiene la banda."""
    fin = math.inf if segundos is None else time.monotonic() + segundos
    n, latido, cambio, banda, proxima = 0, plc.leer(R.LATIDO), None, None, 0.0      # cambio: cuándo se movió el latido; None = nunca
    while (piezas is None or n < piezas) and time.monotonic() < fin:
        ahora, nuevo = time.monotonic(), plc.leer(R.LATIDO)
        if nuevo != latido:
            latido, cambio = nuevo, ahora
        viva = cambio is not None and ahora - cambio < 1.0 and plc.leer(R.ESTADO) != 0
        if viva != banda:
            banda = viva
            avisa("banda andando" if viva else "banda DETENIDA: la visión no late o no está lista")
        if viva and ahora >= proxima:
            n += 1
            avisa(f"pide la pieza {n}")
            plc.pedir(n)
            plc.recoger(n)
            avisa(f"pieza {n}: {plc.bitacora[-1][1]}")
            proxima = time.monotonic() + cada
        time.sleep(0.02)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--piezas", type=int)
    a.add_argument("--puerto", type=int, default=estado()["puerto_plc"])
    a.add_argument("--cada", type=float, default=2.0)
    a.add_argument("--segundos", type=float)
    a = a.parse_args()
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL + 1)     # sus avisos salen en inglés y repiten lo de aquí
    try:
        plc = PlcBase(a.puerto, estado()["plazo"])
    except (RuntimeError, OSError):
        raise SystemExit(f"El puerto {a.puerto} ya está ocupado. ¿Dejaste otro PLC prendido en otra terminal? Ahí, Ctrl+C. Para ver quién es: lsof -i :{a.puerto}")
    print(f"el PLC contesta en 127.0.0.1, puerto {a.puerto}", flush=True)
    try:
        operar(plc, a.piezas, a.cada, lambda x: print(f"{time.strftime('%H:%M:%S')}  {x}", flush=True), a.segundos)
    except KeyboardInterrupt:
        pass
    plc.apagar()
