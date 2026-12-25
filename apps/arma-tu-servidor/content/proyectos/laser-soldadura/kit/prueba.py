# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14", "pymodbus==3.17.0"]
# ///
"""Las pruebas que deben pasar antes de cambiar algo en la línea:  uv run prueba.py

Aquí está la medida. Lo que pasa cuando algo falla alrededor de ella, en prueba_celda.py."""
import numpy as np

import pico
from calibra import calibrar
from disparo import largo_medido
from geometria import Optica, leer_config, perfiles_max
from mide import medir
from norma import decidir, limites
from pieza import Pieza, sombra
from sensor_sim import CamaraSim

CFG = leer_config()
CAM = CamaraSim(CFG, semilla=3)
H = calibrar(CAM)[0]


def pasar(pieza, largo=60.0, cam=None):
    pieza.largo = largo
    filas = np.array([pico.extraer(im)[0] for im in (cam or CAM).pasar(pieza)])
    m = medir(filas, H, 0.1)[0]
    m.largo += 300 - largo                                   # tramos cortos para que la prueba sea rápida
    return m, decidir(m, CFG)


def test_geometria():
    o = Optica(CFG["optica"])
    assert abs(o.fila_mm - o.px / np.sin(np.radians(35))) < 1e-9
    assert o.fila_mm * CFG["optica"]["filas"] > 12 and perfiles_max(CFG) > 1000


def test_pico_y_reflejo():
    z = np.full(1440, 1.0)
    im = CAM.cuadro(z, np.full(1440, 0.35), np.zeros(1440, bool))
    real = CAM.o.a_pixel(0.0, 1.0)[1]
    assert abs(np.nanmedian(pico.extraer(im)[0]) - real) < 0.03
    im[30:33, 600:700] = 220                                 # un reflejo más brillante que la línea, a 40 filas
    fila = pico.extraer(im)[0]
    assert np.isnan(fila[600:700]).mean() > 0.9 and np.isfinite(fila[:590]).all()


def test_calibracion():
    m = [np.nanmean(pasar(Pieza("x", alabeo=0, altura=a), 6)[0].alto) for a in (0.0, 1.0)]
    assert abs(m[0] - m[1]) < 0.02                           # subir la pieza 1 mm no cambia el alto del cordón


def test_sombra_crece_con_el_angulo():
    z = np.zeros((200, 1)); z[80:100] = -2.0                 # una zanja de 2 mm de hondo
    n = [int(sombra(z, 0.1, a)[80:100].sum()) for a in (15, 35, 60)]
    assert n[0] < n[1] < n[2] and abs(n[1] * 0.1 - 2 * np.tan(np.radians(35))) < 0.15


def test_encoder_contra_reloj():
    assert abs(largo_medido(CFG, lambda s: 120.0, False)[0] - 300) < 0.2
    assert abs(largo_medido(CFG, lambda s: 120.0, True)[0] - 250) < 0.2


def test_defectos():
    assert pasar(Pieza("buena"))[1][0] == "OK"
    for d in (0.30, 0.70, 0.90):
        m, (r, _) = pasar(Pieza("s", [("socavado", 20, 40, d, 1)]))
        assert abs(m.socavado - d) < 0.05 and r == ("OK" if d < 0.45 else "NG"), (d, m)
    for d in (1.25, 1.3, 1.5, 1.8, 2.5, 3.5):                         # del poro apenas malo al hoyo grande: ninguno se escapa
        m, (r, _) = pasar(Pieza("p", [("poro", 30, 0.5, d, 1.4)]))
        assert r == "NG", (d, m)
    m, (r, _) = pasar(Pieza("f", [("falta", 20, 35)]))
    assert r == "NG" and abs(m.sin_soldar - 15) < 1.0, m
    assert pasar(Pieza("sin cordón", [("falta", -5, 65)]))[1][0] == "NG"


def test_lo_que_no_se_ve_no_pasa():
    for lados in ((1,), (-1, 1)):                            # un socavado de 0.9 mm escondido bajo hollín, de un lado y de los dos
        sucio = [("hollín", 18, 42, *sorted((lado * 4.5, lado * 7.5))) for lado in lados]
        m, (r, _) = pasar(Pieza("s", [("socavado", 20, 40, 0.90, 1), *sucio]))
        assert r == "SIN MEDIDA" and m.invalidos < 0.12, m   # el total de puntos perdidos no alcanza para notarlo
    m = pasar(Pieza("buena"))[0]
    m.socavado = float("nan")
    assert decidir(m, CFG)[0] == "SIN MEDIDA"


def test_norma():
    assert limites("C", 6, 10) == {"alto": 2.5, "socavado": 0.5, "poro": 6 * 0.2}
    assert limites("B", 6, 10)["socavado"] < limites("D", 6, 10)["socavado"]


if __name__ == "__main__":
    pruebas = [f for n, f in list(globals().items()) if n.startswith("test_")]
    for f in pruebas:
        f()
        print("bien", f.__name__)
    print(f"{len(pruebas)} de {len(pruebas)} pruebas pasaron")
