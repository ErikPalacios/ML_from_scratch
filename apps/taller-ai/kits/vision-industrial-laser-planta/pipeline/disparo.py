# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14"]
# ///
"""Tres maneras de disparar la cámara, la misma pieza de 300 mm. Solo una mide lo que mide."""
import copy

from geometria import leer_config, perfiles_max
from sensor_sim import CamaraSim


def largo_medido(cfg, velocidad, reloj):
    """El programa supone que entre un perfil y otro hay un paso fijo. Si no es cierto, la pieza se estira o se encoge."""
    cam = CamaraSim(cfg)
    return len(cam.posiciones(cfg["pieza"]["largo"], velocidad, reloj)) * cfg["banda"]["pulso"], cam.perdidos


if __name__ == "__main__":
    cfg = leer_config()
    print(f"la cámara da hasta {perfiles_max(cfg):.0f} perfiles por segundo\n")
    print(f"{'banda':<26}{'disparo':<11}{'mide':>9}{'perdidos':>10}")
    frena = lambda s: 100.0 if s < 100 else 60.0            # la banda baja a 60 mm/s a media pieza
    casos = [("100 mm/s, pareja", None, True), ("120 mm/s", lambda s: 120.0, True), ("baja a 60 a media pieza", frena, True),
             ("100 mm/s, pareja", None, False), ("120 mm/s", lambda s: 120.0, False), ("baja a 60 a media pieza", frena, False),
             ("150 mm/s", lambda s: 150.0, False)]
    for nombre, v, reloj in casos:
        mm, perdidos = largo_medido(cfg, v, reloj)
        print(f"{nombre:<26}{'reloj' if reloj else 'encoder':<11}{mm:>6.1f} mm{perdidos:>10}")
    lento = copy.deepcopy(cfg)
    lento["banda"]["pulso"] = 0.15                          # el encoder, programado a 2000 pulsos por vuelta en vez de 3000
    mm, perdidos = largo_medido(lento, lambda s: 150.0, False)
    print(f"{'150 mm/s, cada 0.15 mm':<26}{'encoder':<11}{mm:>6.1f} mm{perdidos:>10}")
