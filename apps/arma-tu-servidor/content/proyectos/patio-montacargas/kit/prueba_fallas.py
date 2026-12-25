"""Lo que pasa cuando algo se rompe: una cámara que muere, que no marca nada o que se movió, y fotos que no llegan.

Lo corre `uv run prueba.py`, junto con las demás pruebas.
"""
import math

import numpy as np
import pytest

from captura import Tandas
from demo import DT
from fusion import Fusion
from geometria import Camara
from patio import Movil, PatioSimulado
from salida_plc import DEGRADADO, FUERA, PlcSimulado
from vigila import Vigia


def girada(cam, eje, grados):
    """La misma cámara, después de que alguien le pegó al poste."""
    c, s, a, b = math.cos(math.radians(grados)), math.sin(math.radians(grados)), (eje + 1) % 3, (eje + 2) % 3
    G = np.eye(3)
    G[a, a], G[a, b], G[b, a], G[b, b] = c, -s, s, c
    return Camara(cam.nombre, cam.K, G @ cam.R, -G @ cam.R @ cam.centro)


def pasadas(veces, moviles, estropea=lambda k, tanda: tanda, cams=None):
    """Varias pasadas por el programa completo. Regresa qué anotó."""
    patio, notas, plc = PatioSimulado([]), [], PlcSimulado()
    vigia, k = Vigia(patio, plc, lambda **d: notas.append(d)), 0
    if cams:
        patio.cams = cams(patio.cams)                            # el programa sigue usando la calibración vieja
    for n in range(veces):
        base, patio.moviles, patio.carga = patio.t, moviles(n), {}
        for _ in range(160):
            t = patio.t + DT
            patio.t, vistas = t, patio.leer(t - base)
            k += 1
            patio.tanda = lambda: estropea(k, (t, vistas))
            vigia.vuelta()
    return notas, vigia, plc


def trafico(n):
    lado = 1 if n % 2 else -1
    return [Movil("montacargas", -11 * lado, 0, 2.8 * lado, 0), Movil("persona", 2.6, -8 * lado, 0, 1.6 * lado), Movil("persona", -12 * lado, 3.5, 1.5 * lado, 0)]


@pytest.mark.parametrize("eje", range(3), ids=["asiente", "niega", "ladea"])
@pytest.mark.parametrize("i", range(4))
def test_dice_cual_poste_se_movio(i, eje):
    notas, *_ = pasadas(8, trafico, cams=lambda cs: [girada(c, eje, 1.0) if k == i else c for k, c in enumerate(cs)])
    quien = {d["camara"] for d in notas if d["suceso"] == "camara_girada"}
    assert quien == {f"cam{i + 1}"}


def test_si_nadie_se_movio_no_culpa_a_nadie():
    juntas = lambda n: trafico(n) + [Movil("persona", 1.2, -5.5, 0, 0), Movil("persona", 1.2, -3.2, 0, 0)]   # dos platicando
    for escena in (trafico, juntas):
        notas, *_ = pasadas(12, escena)
        assert not [d for d in notas if "camara" in d]


def test_una_camara_muerta_no_mueve_a_las_otras():
    corta = lambda k, tanda: (tanda[0], [None if i == 1 and k > 100 else v for i, v in enumerate(tanda[1])])
    notas, vigia, plc = pasadas(3, trafico, corta)
    assert [(d["camara"], d["suceso"]) for d in notas if "camara" in d] == [("cam2", "camara_perdida")]
    assert plc.estado == DEGRADADO and len(vigia.fusion.puntos) == 4


def test_una_camara_que_no_marca_nada_no_cuenta_como_buena():
    ciega = lambda k, tanda: (tanda[0], [[] if i == 2 else v for i, v in enumerate(tanda[1])])
    notas, _, plc = pasadas(4, trafico, ciega)
    assert ("cam3", "camara_ciega") in [(d["camara"], d["suceso"]) for d in notas if "camara" in d] and plc.estado == DEGRADADO


@pytest.mark.parametrize("hueco", [0.5, 0.8])
def test_un_hueco_sin_fotos_no_congela_al_montacargas(hueco):
    patio = PatioSimulado([Movil("montacargas", -9, 0, 2.8, 0)])
    fusion = Fusion(patio.cams)
    for k in range(60):
        fusion.paso(patio.leer(k * DT), DT)
    antes = fusion.pistas[0].id
    fusion.paso([None] * 4, hueco)                               # sin fotos, la pista sigue avanzando sola
    pistas = fusion.paso(patio.leer(59 * DT + hueco + DT), DT)
    assert [p.id for p in pistas] == [antes] and np.linalg.norm(pistas[0].x[:2] - patio.moviles[0].en(59 * DT + hueco + DT)) < 0.5


def test_las_tandas_no_se_revuelven_aunque_una_camara_se_atore():
    reloj = [0.0]
    tandas, llega = Tandas(4, 50_000_000, reloj=lambda: reloj[0]), []
    for k in range(40):
        reloj[0] = 0.05 * k
        for i in range(4):
            if i == 2 and 10 <= k < 20:
                continue                                         # la tercera se calla medio segundo
            tandas.entra(i, 50_000_000 * k + 1000 * i, (i, k))
        if k == 20:
            tandas.entra(2, 50_000_000 * 12, "vieja")            # y al volver suelta una foto atrasada
        reloj[0] += 0.045
        llega.append(tandas.siguiente()[1])
    assert llega[5] == [(i, 5) for i in range(4)] and llega[15] == [(0, 15), (1, 15), None, (3, 15)]
    assert llega[20:] == [[(i, k) for i in range(4)] for k in range(20, 40)]


def test_sin_ninguna_foto_el_programa_lo_dice_y_se_cierra():
    with pytest.raises(SystemExit):
        pasadas(3, trafico, lambda k, tanda: (tanda[0], [None] * 4) if k > 60 else tanda)
    patio, plc = PatioSimulado([]), PlcSimulado()
    patio.tanda = lambda: (0.0, [None] * 4)
    assert Vigia(patio, plc).vuelta() == FUERA == plc.estado
