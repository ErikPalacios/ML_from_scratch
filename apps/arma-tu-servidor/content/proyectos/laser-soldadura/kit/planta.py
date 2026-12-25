# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14", "pymodbus==3.17.0", "harvesters"]
# ///
"""Lo que arranca el servicio en la computadora de la línea. Corrió como servicio en un Linux de Docker, con el sensor
simulado y un PLC de software; con la cámara de verdad, no."""
import json
import logging
import os
import signal
import sys
import time
from pathlib import Path

import numpy as np

import arranque
import calibra
import pico
from enlace_plc import ESTADO, LISTA, Enlace
from geometria import leer_config
from inspecciona import Inspector
from mide import medir


# region ciclo
def ciclo(ins, plc, cuadros, perdidos, seguir=lambda: True, pendiente=lambda: None):
    """Espera una orden, mide, entrega y espera el enterado. Mientras no hay nada que hacer, sigue latiendo."""
    ultimo, falta = 0.0, None
    while seguir():
        if time.monotonic() - ultimo > 0.2:
            plc.latir()
            ultimo, antes, falta = time.monotonic(), falta, pendiente()
            if falta != antes:                                         # sin revisión vigente: ESTADO 0, y el PLC no mueve la banda
                plc.escribir(ESTADO, 0 if falta else LISTA)
                logging.warning("no lista: %s", falta) if falta else logging.info("lista")
        pieza = None if falta else plc.orden()
        if pieza is None:
            time.sleep(0.005)
            continue
        resultado, causas, _ = ins.una(pieza, cuadros(), perdidos)
        logging.info("pieza %s: %s %s", pieza, resultado, "; ".join(causas))
        while not plc.enterado() and plc.orden() in (None, pieza):     # otra orden también vale como enterado
            plc.latir()
            time.sleep(0.005)
# endregion


# region revision
def revision(cam, h, paso, datos):
    """La revisión diaria con la cámara de verdad:  uv run planta.py --revisar   (con el servicio detenido)"""
    def filas(perfiles):
        return np.array([pico.extraer(c)[0] for c in cam.pasar(perfiles, silencio=30)])
    input("Pon el bloque de 3 mm, con su base, bajo la línea. Oprime Entrar y avanza la banda con el botón de avance ")
    bloque = np.nanmedian(filas(60), axis=0)
    input("Ahora la pieza maestra: ponla antes de la línea, oprime Entrar y avanza la banda ")
    fallas = arranque.revisar(h, bloque, medir(filas(4000), h, paso)[0])
    arranque.guardar(datos, fallas)
    print("puede arrancar" if not fallas else "NO ARRANCA: " + "; ".join(fallas))


def calibracion(cam, datos):
    """El peine bajo la línea, tres veces:  uv run planta.py --calibrar   (con el servicio detenido)"""
    def toma(base):
        input(f"Peine {'directo en la banda' if base < -1 else f'sobre el bloque de {base + 2:.0f} mm'}, bajo la línea. Entrar, y avanza la banda ")
        return np.nanmean([pico.extraer(c)[0] for c in cam.pasar(60, silencio=30)], axis=0)
    h, n, ey, ez = calibra.calibrar(cam, toma)
    (datos / "calibracion.json").write_text(json.dumps({"h": h.tolist(), "error_z_um": round(ez * 1000, 2)}))
    print(f"{n} esquinas, error de {ey * 1000:.0f} µm a lo ancho y {ez * 1000:.0f} µm en altura")
# endregion


# region detener
def detener(*_):
    """systemd pide que el programa termine (SIGTERM). Salir así pasa por el `finally`, y el PLC se entera al momento."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)                      # el aviso llega dos veces: de systemd y de uv
    raise SystemExit(143)
# endregion


if __name__ == "__main__":
    from camara_real import CamaraReal
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    datos = Path(os.environ.get("DATOS", "/var/lib/vision-soldadura"))
    cfg = leer_config(datos / "config.toml")
    paso = cfg["banda"]["pulso"]
    cam = CamaraReal(cfg, cfg["camara"]["productor"])
    if "--calibrar" in sys.argv:
        raise SystemExit(calibracion(cam, datos))
    h = np.array(json.loads((datos / "calibracion.json").read_text())["h"])
    if "--revisar" in sys.argv:
        raise SystemExit(revision(cam, h, paso, datos))
    signal.signal(signal.SIGTERM, detener)
    plc = Enlace(cfg["plc"]["host"], cfg["plc"]["puerto"])
    perfiles = round((cfg["pieza"]["largo"] + 70) / paso)              # la pieza, más lo que hay de la fotocelda al láser
    try:
        ciclo(Inspector(cfg, h, plc, datos), plc, lambda: cam.pasar(perfiles), lambda: cam.perdidos,
              pendiente=lambda: arranque.pendiente(datos))
    finally:                                                           # se cae la red o la cámara: el servicio vuelve a empezar
        plc.cerrar()
        cam.cerrar()
