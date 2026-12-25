"""Un programa que no se cae: espera una orden del PLC, mide, contesta y vuelve a esperar. Pase lo que pase, contesta algo.

Mide el ancho de una placa con lo de `imagen.py`. En los proyectos cambia lo que mide; el esqueleto es el mismo.
"""
import logging
import math
import time
from dataclasses import dataclass

import numpy as np

from enlace_plc import ESTADO, LISTA, MIDIENDO, Enlace
from imagen import medir_ancho


@dataclass
class Medida:
    """Lo que se le entrega al PLC, en milímetros. Hoy solo llenas `ancho`; el proyecto del láser usa las demás.
    Todo nace en nan: lo que nadie midió no vale 0, porque un 0 parece una medida."""
    largo: float = math.nan
    alto: float = math.nan
    ancho: float = math.nan
    socavado: float = math.nan
    poro: float = math.nan


# region fotos
def pasar(cam, perfiles, silencio=0.5):
    """Entrega `perfiles` fotos, una por una. Si pasan `silencio` segundos sin que llegue la siguiente, truena."""
    for i in range(perfiles):
        desde = time.monotonic()
        while (foto := cam.siguiente()) is None:
            if time.monotonic() - desde > silencio:
                raise TimeoutError(f"llegaron {i} de {perfiles} fotos y la cámara se quedó callada")
            time.sleep(0.002)
        yield foto
# endregion


# region decidir
def decidir_ancho(m, cfg, perdidos=0):
    """Regresa ("OK" | "NG" | "SIN MEDIDA", causas). Si el sistema duda de sí mismo, no aprueba nada."""
    p, guarda = cfg["pieza"], cfg["calidad"]["incertidumbre"]
    if not math.isfinite(m.ancho) or m.ancho <= 0:
        return "SIN MEDIDA", ["no se pudo medir el ancho"]
    if perdidos:
        return "SIN MEDIDA", [f"fotos perdidas: {perdidos}"]
    sobra, cabe = abs(m.ancho - p["ancho"]), p["tolerancia_ancho"] - guarda
    if sobra > cabe:
        return "NG", [f"ancho {m.ancho:.2f}: se aleja {sobra:.2f} de {p['ancho']:.2f} y solo se acepta {cabe:.2f}"]
    return "OK", []
# endregion


# region una
class Medidor:
    def __init__(self, cfg, mm_por_px, plc):
        self.cfg, self.mm_por_px, self.plc = cfg, mm_por_px, plc
        plc.escribir(ESTADO, LISTA)

    def una(self, pieza, cuadros, perdidos=lambda: 0):
        """Una pieza de principio a fin. Pase lo que pase regresa un resultado, y si algo truena no es un OK."""
        self.plc.escribir(ESTADO, MIDIENDO)
        m, resultado, causas, antes = Medida(), "SIN MEDIDA", [], perdidos()
        try:
            anchos = []
            for foto in cuadros:
                ancho, error = medir_ancho(foto, self.mm_por_px)
                if error <= self.cfg["calidad"]["error_max"]:       # con nan esto es falso: la foto dudosa no cuenta
                    anchos.append(ancho)
                self.plc.latir()
            m.ancho = float(np.median(anchos)) if anchos else math.nan
            resultado, causas = decidir_ancho(m, self.cfg, perdidos() - antes)
        except Exception as e:                                      # un error del programa también es «sin medida»
            causas = [f"error: {type(e).__name__}: {e}"]
        self.plc.entregar(pieza, resultado, m)
        return resultado, causas, m
# endregion


# region ciclo
def ciclo(ins, plc, cuadros, perdidos, seguir=lambda: True):
    """Espera una orden, mide, entrega y espera el enterado. Mientras no hay nada que hacer, sigue latiendo."""
    ultimo = 0.0
    while seguir():
        if time.monotonic() - ultimo > 0.2:
            plc.latir()
            ultimo = time.monotonic()
        pieza = plc.orden()
        if pieza is None:
            time.sleep(0.005)
            continue
        resultado, causas, _ = ins.una(pieza, cuadros(), perdidos)
        logging.info("pieza %s: %s %s", pieza, resultado, "; ".join(causas))
        while not plc.enterado() and plc.orden() in (None, pieza):     # otra orden también vale como enterado
            plc.latir()
            time.sleep(0.005)
# endregion


# region reintentos
def no_te_caigas(trabajo, seguir=lambda: True, espera=2.0):
    """Corre `trabajo()` una y otra vez. Si se cae la red o la cámara, lo anota, espera y vuelve a empezar."""
    while seguir():
        try:
            trabajo()
        except OSError as e:                                        # ConnectionError y TimeoutError son de esta familia
            logging.warning("se cortó: %s. Intento otra vez en %.1f s", e, espera)
            time.sleep(espera)
# endregion


if __name__ == "__main__":                                          # uv run correr.py servicio, con el PLC de mentiras en otra terminal
    from imagen import escala
    from mundo import camara_en_vivo, foto_del_bloque, leer_config
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    for ajeno in ("pymodbus", "asyncio"):                           # sus avisos repiten lo que ya decimos en español
        logging.getLogger(ajeno).setLevel(logging.CRITICAL + 1)
    cfg = leer_config()
    cam = camara_en_vivo(cfg)
    try:
        mm_por_px = escala(medir_ancho(foto_del_bloque(cam), 1.0)[0], 40.0)
    except ValueError as e:
        raise SystemExit(f"no arranca: {e}")
    placas = iter([50.0, 50.4, 49.95] * 1000)                       # buena, ancha, buena… hasta que la detengas

    def cuadros():
        cam.poner(next(placas))
        return pasar(cam, 5)

    def turno():
        plc = Enlace(cfg["plc"]["host"], cfg["plc"]["puerto"])
        logging.info("conectada")
        try:
            ciclo(Medidor(cfg, mm_por_px, plc), plc, cuadros, lambda: cam.perdidos)
        finally:
            plc.cerrar()

    try:
        no_te_caigas(turno)
    except KeyboardInterrupt:
        logging.info("detenida")
