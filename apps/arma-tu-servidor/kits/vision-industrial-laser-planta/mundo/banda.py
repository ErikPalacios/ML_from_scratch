"""Pasa una pieza de medida conocida y cuenta las fotos. Lo trae el kit; usa tu `posiciones` y la celda tal como está hoy.

    uv run correr.py banda                             # la pieza patrón de 300 mm: cuántas fotos, y cuántas faltaron
    uv run correr.py banda --velocidad 150             # con la banda a esa velocidad, en mm/s
    uv run correr.py banda --reloj --velocidad 120     # disparando por tiempo y no por avance
    uv run correr.py banda --velocidad 150 --ver       # una placa de 60 mm, dibujada en el visor
"""
import argparse
import time

import numpy as np

from geometria import leer_config
from mundo import camara, estado


def contar(cam, largo, velocidad=None, reloj=False):
    """Las fotos que llegan a la computadora, sin dibujarlas. Regresa (cuántas llegan, cuántas se perdieron en el cable)."""
    from pieza import Pieza
    cam.cuadro = lambda *_: None
    antes = len(cam.posiciones(largo, velocidad, reloj))
    cam.perdidos = 0
    llegan = sum(1 for _ in cam.pasar(Pieza("patrón", largo=largo), velocidad, reloj, margen=0.0))
    return llegan, antes - llegan


def ver(cfg, velocidad, reloj):
    """La misma placa del lote, disparada así. La nube sale del largo que tu programa cree."""
    import pico
    from lote import LOTE, _nube_en_vivo
    from patron import guardada
    from visor import Visor
    from visor.mundo_laser import mirar
    v = Visor(paso=cfg["banda"]["pulso"], nombre="banda")
    if not v.abierto:
        raise SystemExit("El visor no está prendido. En otra terminal: python3 visor/servidor.py --abrir")
    cam, dibuja, n, reloj_s = mirar(camara(cfg, semilla=21), v), _nube_en_vivo(cfg, guardada())[1], 0, time.monotonic()
    for n, img in enumerate(cam.pasar(LOTE[2][0], (lambda s: velocidad) if velocidad else None, reloj, margen=0.0), 1):
        reloj_s = max(time.monotonic(), reloj_s + 0.01)
        time.sleep(max(0, reloj_s - time.monotonic()))
        v.imagen(img)
        fila = pico.extraer(img)[0]
        v.linea(fila)
        v.perfil(*dibuja(fila))
    mm = n * cfg["banda"]["pulso"]
    v.veredicto("SIN MEDIDA" if abs(mm - 60) > 2 else "OK", [f"la pieza mide {mm:.1f} mm y debe medir 60"] if abs(mm - 60) > 2 else [])
    return n, mm


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="uv run correr.py banda")
    a.add_argument("--velocidad", type=float, help="mm/s de la banda; si no dices, la de hoy")
    a.add_argument("--reloj", action="store_true", help="dispara por tiempo")
    a.add_argument("--ver", action="store_true", help="dibuja una placa de 60 mm en el visor")
    a = a.parse_args()
    if a.velocidad is not None and not 1 <= a.velocidad <= 1000:
        raise SystemExit("la velocidad va en mm/s: entre 1 y 1000")
    cfg = leer_config()
    if a.ver:
        n, mm = ver(cfg, a.velocidad, a.reloj)
        print(f"una placa de 60 mm: {n} fotos, y tu programa cree que mide {mm:.1f} mm")
        raise SystemExit
    v = a.velocidad or estado()["velocidad"] or cfg["banda"]["velocidad"]
    largo, cam = cfg["pieza"]["largo"], camara(cfg)
    n, cable = contar(cam, largo, (lambda s: a.velocidad) if a.velocidad else None, a.reloj)
    t = largo / v
    print(f"la pieza patrón, con cinta métrica      {largo:.1f} mm")
    print(f"la banda, con tacómetro                 {v:.0f} mm/s: tarda {t:.2f} s en pasar")
    print(f"fotos que llegaron                      {n}, o sea {n / t:.0f} por segundo")
    print(f"disparos sin foto                       {cam.perdidos}" + (": salteados, sin patrón" if cable and cam.perdidos == cable else ": parejos, uno de cada dos" if cam.perdidos and abs(cam.perdidos - n) <= 1 else ""))
    print(f"lo que tu programa cree que mide        {n} × {cfg['banda']['pulso']} = {n * cfg['banda']['pulso']:.1f} mm")
