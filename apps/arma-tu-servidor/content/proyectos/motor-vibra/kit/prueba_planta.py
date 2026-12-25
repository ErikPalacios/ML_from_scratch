"""Pruebas de lo que va a planta: el driver con una cámara de mentiras y la alarma que sobrevive a un reinicio."""
import tempfile
import tomllib
from pathlib import Path

import numpy as np

import maquina as mq
from borde import desplazamiento
from diagnostico import diagnosticar
from driver_evs import CamaraEVS
from sensor_sim import CamaraSimulada
from servicio import Alarma

CFG = tomllib.loads(Path(__file__).with_name("config.toml").read_text())


def prueba_una_columna_de_cada_ocho():
    """El driver tira 7 de cada 8 columnas para no ahogar a la computadora: la lectura no debe cambiar."""
    cam = object.__new__(CamaraEVS); cam.cfg = CFG                    # sin abrir ninguna cámara
    ev = CamaraSimulada(CFG, mq.Estado(desbalance_g=80), muestra=120).capturar(1.0)
    todo = diagnosticar(desplazamiento(ev, CFG, 0, 1.0)["y"], 1775, CFG)
    m = cam._una_de_cada(ev.x, ev.y)
    ev.t, ev.x, ev.y, ev.p = ev.t[m], ev.x[m], ev.y[m], ev.p[m]
    menos = diagnosticar(desplazamiento(ev, CFG, 0, 1.0)["y"], 1775, CFG)
    assert m.mean() < 0.2 and abs(menos.v_rms / todo.v_rms - 1) < 0.03, (m.mean(), todo.v_rms, menos.v_rms)


def prueba_driver_con_camara_de_mentiras():
    """Una cámara falsa con los mismos métodos que EventsIterator: dos ventanas, y la segunda no arrastra vueltas de la primera."""
    pulsos = []

    class Lector:
        def clear_ext_trigger_events(self): pulsos.clear()

    class Eventos:                                                    # sin clear_ext_trigger_events, igual que el de OpenEB
        reader = Lector()
        def get_ext_trigger_events(self): return np.array(pulsos, [("p", "i2"), ("t", "i8"), ("id", "i2")])

    def rebanadas():
        for k in range(200):                                          # 20 ms cada una; a la mitad el motor pasa de 1,800 a 1,200 rpm
            t = k * 20_000 + np.arange(0, 20_000, 10)
            paso = 33_333 if k < 100 else 50_000
            pulsos.extend((1, j * paso, 0) for j in range(t[0] // paso, t[-1] // paso + 1) if t[0] <= j * paso <= t[-1])
            e = np.zeros(t.size, [("x", "u2"), ("y", "u2"), ("p", "i2"), ("t", "i8")])
            e["t"], e["x"], e["y"], e["p"] = t, 24, 100, np.arange(t.size) % 2
            yield e

    cam = object.__new__(CamaraEVS)
    cam.cfg, cam.eventos, cam._it, cam._t0 = CFG, Eventos(), rebanadas(), None
    a, rpm_a = cam.capturar(1.9), cam.rpm()
    b, rpm_b = cam.capturar(1.9), cam.rpm()
    assert abs(rpm_a - 1800) < 1 and abs(rpm_b - 1200) < 1, (rpm_a, rpm_b)
    assert a.perdidos == b.perdidos == 0 and set(b.p) == {-1, 1} and b.t[0] == 0
    assert cam.capturar(1.9).perdidos == 1.0                          # se acabó a la mitad: ventana incompleta


def prueba_alarma():
    a, lim = Alarma(0.8), [1.4, 2.8, 4.5]
    assert [a.paso(v, lim, "buena") for v in (5, 0.8, 5, 5)] == [0, 0, 0, 0]          # un golpe suelto no la dispara
    assert a.paso(5, lim, "buena") == 2
    assert a.paso(0.8, lim, "dudosa") == 2                            # una lectura dudosa no la apaga
    assert [a.paso(0.8, lim, "buena") for _ in range(12)][-1] == 0


def prueba_reinicio_en_alarma():
    """La computadora se reinicia con la máquina en alarma: despierta en alarma. Y sin memoria, no promete que todo va bien."""
    lim, archivo = [1.4, 2.8, 4.5], Path(tempfile.mkdtemp()) / "alarma.json"
    a = Alarma(0.8, archivo)
    assert not a.lista
    for _ in range(3):
        a.paso(5, lim, "buena")
    otra = Alarma(0.8, archivo)
    assert otra.nivel == 2 and otra.lista and otra.paso(5, lim, "buena") == 2
    archivo.write_text("[2, [")                                       # archivo roto: arranca de cero, pero callada
    assert Alarma(0.8, archivo).nivel == 0 and not Alarma(0.8, archivo).lista
