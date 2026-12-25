# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14", "pymodbus==3.17.0"]
# ///
"""Provoca las fallas en la simulación: en ninguna debe pasar una pieza sin medir.  uv run prueba_celda.py"""
import copy
import json
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

import arranque
import inspecciona
from celda_sim import CASOS, correr
from inspecciona import Inspector
from pieza import Pieza
from planta import ciclo
from prueba import CAM, CFG, H, pasar
from sensor_sim import CamaraSim


class PlcMudo:
    """Guarda lo que le entregan, sin red."""
    def __init__(self): self.entregado = None
    def escribir(self, *a): pass
    def latir(self): pass
    def entregar(self, pieza, resultado, m): self.entregado = (pieza, resultado)


def test_celda():
    esperado = [["pasó", "apartada", "pasó"], ["pasó", "apartada"], ["pasó", "apartada"], ["apartada", "pasó"],
                ["pasó", "apartada"], ["a mano", "a mano", "pasó"], [None], ["a mano", "pasó"]]
    for (nombre, caso), fin in zip(CASOS, esperado, strict=True):
        assert correr(**caso)[0] == fin, nombre
    fin, _, celda = correr([(100, 1), (400, 1)], repone=(0.1, 6))    # pegadas, y nadie quitó la que tapa la fotocelda
    assert celda.Muerta and fin == [None, None]


def test_sin_revision_no_mide():
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        assert arranque.pendiente(t)
        for hora, fallas, sirve in ((0, [], True), (27, [], False), (0, ["se movió"], False)):
            (t / "arranque.json").write_text(json.dumps({"hora": time.time() - hora * 3600, "fallas": fallas}))
            assert (arranque.pendiente(t) is None) == sirve


def test_ciclo_con_plc():
    from enlace_plc import Enlace
    from plc_sim import PlcSim
    cfg = copy.deepcopy(CFG); cfg["pieza"]["largo"] = 30.0
    plc = PlcSim(espera_max=60)
    e = Enlace("127.0.0.1", plc.puerto)
    piezas = [Pieza("a", largo=30), Pieza("b", [("poro", 15, 0, 2.0, 1.4)], largo=30)]
    pasa = []
    def operador():
        for n in (1, 2):
            plc.pedir(n); pasa.append(plc.recoger(n)); time.sleep(0.05)
    hilo = threading.Thread(target=operador); hilo.start()
    with tempfile.TemporaryDirectory() as t:
        ciclo(Inspector(cfg, H, e, Path(t)), e, lambda: CAM.pasar(piezas.pop(0)), lambda: CAM.perdidos, hilo.is_alive)
    e.cerrar(); plc.apagar()
    assert pasa == [True, False], plc.bitacora


def test_plc_sin_respuesta():
    from plc_sim import PlcSim
    plc = PlcSim(espera_max=0.2)
    plc.pedir(1)
    assert plc.recoger(1) is False                           # nadie contestó: la pieza se aparta…
    assert plc.leer(2) == 1                                  # …y la visión no se queda esperando un enterado
    plc.apagar()


def test_una_medida_que_no_es_numero_tambien_se_entrega():
    from enlace_plc import ALTO, ANCHO, LARGO, NO_HAY, PORO, SOCAVADO, Enlace
    from mide import Medida
    from plc_sim import PlcSim
    plc = PlcSim()
    e = Enlace("127.0.0.1", plc.puerto)
    e.entregar(5, "SIN MEDIDA", Medida(alto=1.5, ancho=-0.03, poro=90.0))      # lo demás nadie lo midió: nace en nan
    assert [plc.leer(r) for r in (13, ALTO, ANCHO, SOCAVADO, PORO, LARGO)] == [3, 1500, 0, NO_HAY, NO_HAY - 1, NO_HAY]
    e.cerrar(); plc.apagar()


def test_si_se_cae_la_red_se_entera_y_cierra():
    from enlace_plc import Enlace
    from plc_sim import PlcSim
    plc = PlcSim()
    e = Enlace("127.0.0.1", plc.puerto)
    e.latir()
    plc.apagar()
    try:
        e.latir()
        raise AssertionError("siguió como si nada")
    except ConnectionError:
        pass
    e.cerrar()                                               # y al cerrar no truena: lo que sigue, soltar la cámara, sí se hace


def test_si_la_red_se_cae_al_entregar_la_pieza_queda_escrita():
    plc = PlcMudo()
    def sin_red(*a): raise ConnectionError("el PLC no contesta")
    plc.entregar = sin_red
    with tempfile.TemporaryDirectory() as t:
        try:
            Inspector(CFG, H, plc, Path(t)).una(3, iter([]))
            raise AssertionError("nadie se enteró de que no se entregó")
        except ConnectionError:
            pass
        r = json.loads((Path(t) / "piezas.jsonl").read_text())
        assert r["pieza"] == 3 and r["entregada"] is False and r["alto"] is None, r


def test_una_cuenta_trabada_no_detiene_la_salida():
    """Si la cuenta se traba, el tope avisa y el programa puede terminar: el hilo no lo retiene."""
    inicio = time.monotonic()
    codigo = "import time; from inspecciona import latiendo; latiendo(lambda: time.sleep(20), lambda: None, 0.2)"
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, cwd=Path(__file__).parent)
    assert "TimeoutError" in r.stderr and time.monotonic() - inicio < 10, r.stderr


def test_late_mientras_calcula():
    """La cuenta puede tardar más que el segundo que el PLC espera un latido: no por eso debe parar la banda."""
    plc, golpes, de_verdad = PlcMudo(), [], inspecciona.medir
    plc.latir = lambda: golpes.append(time.monotonic())
    def lenta(*a):
        time.sleep(1.3)
        return de_verdad(*a)
    inspecciona.medir = lenta
    try:
        with tempfile.TemporaryDirectory() as t:
            ins = Inspector(CFG, H, plc, Path(t))
            fotos = list(CAM.pasar(Pieza("corta", largo=30)))
            ins.una(1, fotos)
            assert max(np.diff(golpes)) < 0.6, f"{max(np.diff(golpes)):.2f} s sin latir"
            ins.tope = 0.5                                   # y si se pasa del plazo del PLC, no se queda esperando: sin medida
            assert ins.una(2, fotos)[0] == "SIN MEDIDA"
    finally:
        inspecciona.medir = de_verdad


def test_si_algo_truena_no_es_ok():
    with tempfile.TemporaryDirectory() as t:
        plc = PlcMudo()
        ins = Inspector(CFG, H, plc, Path(t))
        def cable_suelto():
            yield CAM.cuadro(np.zeros(1440), np.full(1440, 0.3), np.zeros(1440, bool))
            raise TimeoutError("la cámara dejó de mandar")
        assert ins.una(9, cable_suelto())[0] == "SIN MEDIDA" and plc.entregado == (9, "SIN MEDIDA")
        assert ins.una(10, iter([]))[0] == "SIN MEDIDA"
        oscuro = copy.deepcopy(CFG); oscuro["optica"]["exposicion"] = 5
        m, (r, _) = pasar(Pieza("sin luz"), cam=CamaraSim(oscuro))
        assert r == "SIN MEDIDA", m


if __name__ == "__main__":
    pruebas = [f for n, f in list(globals().items()) if n.startswith("test_")]
    for f in pruebas:
        f()
        print("bien", f.__name__)
    print(f"{len(pruebas)} de {len(pruebas)} pruebas pasaron")
