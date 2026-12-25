# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2", "asyncua==1.1.8"]
# ///
"""Pruebas que fallan si se rompe la física o la decisión. Corre en un minuto: uv run prueba.py

Las del driver y la alarma están en prueba_planta.py; este archivo las corre también."""
import math
import tomllib
from pathlib import Path

import numpy as np

import maquina as mq
from borde import desplazamiento
from comparar import alias
from diagnostico import diagnosticar, frecuencias, juzgar, limites
from sensor_sim import CamaraSimulada

CFG = tomllib.loads(Path(__file__).with_name("config.toml").read_text())


def medir(e, seg=4.0, **k):
    ev = CamaraSimulada(CFG, e, **k).capturar(seg)
    return juzgar(desplazamiento(ev, CFG, 0, seg), e.rpm, CFG, ev.perdidos)[0], ev


def ondas(*picos, seg=4.0):
    """Un movimiento puro, sin cámara: [(frecuencia, micras de pico)], para probar solo la decisión."""
    t = np.arange(int(seg * 4000)) / 4000
    return sum(a * np.sin(2 * np.pi * f * t + 0.7 * i) for i, (f, a) in enumerate(picos))


def prueba_balero():
    """La geometría del 6311 da los mismos factores que publica el fabricante: 3.057 y 4.943 por vuelta."""
    f = frecuencias(60, CFG["maquina"])
    assert abs(f["BPFO"] - 3.057) < 0.001 and abs(f["BPFI"] - 4.943) < 0.001


def prueba_alias():
    fr = 1775 / 60
    assert abs(alias(fr, 30) - 0.417) < 0.01 and abs(alias(3.057 * fr, 60) - fr) < 0.1


def prueba_quieta_no_habla():
    """Sin movimiento casi no hay eventos: el dato es el cambio."""
    _, ev = medir(mq.Estado(desbalance_g=0, desalineacion_mm=0), 0.5, temblor=False)
    assert ev.tasa_mev_s < 0.1, ev.tasa_mev_s


def prueba_mide_velocidad():
    """Entre 1 y 7 mm/s el error no pasa de 8 %."""
    for g in (20, 60, 120):
        e = mq.Estado(desbalance_g=g)
        r, _ = medir(e, 2.0)
        assert abs(r.v_rms / mq.velocidad_real(e) - 1) < 0.08, (g, r.v_rms, mq.velocidad_real(e))


def prueba_causas():
    for e, causa in ((mq.Estado(), "sano"), (mq.Estado(desbalance_g=80), "desbalance"), (mq.Estado(desalineacion_mm=0.4), "desalineacion"),
                     (mq.Estado(balero="exterior"), "pista_exterior"), (mq.Estado(balero="interior"), "pista_interior"),
                     (mq.Estado(rpm=2400), "resonancia"), (mq.Estado(desbalance_g=80, balero="interior"), "pista_interior + desbalance")):
        r, _ = medir(e)
        assert r.causa == causa and r.calidad == "buena", (causa, r)


def prueba_balero_sano_a_pocas_vueltas():
    """Un 3x o un 5x normal queda casi pegado a la frecuencia de una pista. No puede salir como daño, y el daño sí debe salir."""
    for rpm in (900, 1300, 1775):
        fr = rpm / 60
        base = [(fr, 12), (3 * fr, 6), (5 * fr, 6)]
        assert "pista" not in diagnosticar(ondas(*base), rpm, CFG).causa, rpm
        ext, inte = 3.057 * fr, 4.943 * fr
        assert "pista_exterior" in diagnosticar(ondas(*base, (ext, 5), (2 * ext, 1.5)), rpm, CFG).causa, rpm
        assert "pista_interior" in diagnosticar(ondas(*base, (inte, 4), (inte - fr, 1.5), (inte + fr, 1.5)), rpm, CFG).causa, rpm
    assert diagnosticar(ondas((15, 12), seg=1.0), 900, CFG).calidad == "dudosa"      # 1 s no separa nada: que lo diga


def prueba_a_lo_largo_del_eje():
    """Si la máquina empuja a lo largo del eje y casi no sube ni baja, la zona sale de esa dirección."""
    r, y, _ = juzgar({"y": ondas((29.58, 5)), "x": ondas((29.58, 30))}, 1775, CFG)
    assert y.zona == "A" and r.zona in "CD" and r.v_rms > 3, (y, r)


def prueba_parpadeo_es_dudoso():
    """La luz que parpadea llena la salida y la lectura baja: tiene que salir marcada como dudosa."""
    e = mq.Estado(desbalance_g=80, parpadeo=0.2)
    r, ev = medir(e, 2.0)
    assert ev.perdidos > 0.5 and r.calidad == "dudosa" and r.v_rms < 0.6 * mq.velocidad_real(e), r


def prueba_rafagas():
    """El promedio cabe en la salida, pero los picos no: se pierden eventos y la medición no se usa."""
    r, ev = medir(mq.Estado(desbalance_g=200), 1.0)
    assert ev.tasa_mev_s < CFG["sensor"]["erc_mev_s"] and ev.perdidos > 0.02 and r.calidad == "dudosa", (ev.tasa_mev_s, ev.perdidos)


def prueba_ciega_no_es_sana():
    """Con el lente tapado no hay contraste ni eventos. Eso no puede salir como «máquina sana»."""
    tapada = {**CFG, "etiqueta": {**CFG["etiqueta"], "contraste": 1.01}}
    ev = CamaraSimulada(tapada, mq.Estado(desbalance_g=80)).capturar(2.0)
    r = diagnosticar(desplazamiento(ev, CFG, 0, 2.0)["y"], 1775, CFG, ev.perdidos)
    assert r.calidad == "dudosa", r


def prueba_apoyo():
    lim = CFG["limites"]
    assert limites(1775, lim) == lim["rigido"] and limites(2400, lim) == lim["flexible"]
    assert math.isclose(1.25 * 1920 / 60, lim["natural_hz"])          # la frontera cae en 1,920 rpm


if __name__ == "__main__":
    import prueba_planta
    pruebas = [(k, v) for k, v in [*globals().items(), *vars(prueba_planta).items()] if k.startswith("prueba_") and callable(v)]
    for nombre, f in pruebas:
        f()
        print(f"bien  {nombre}")
    print(f"{len(pruebas)} pruebas pasaron")
