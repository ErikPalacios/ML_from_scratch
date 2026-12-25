# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.1", "scipy>=1.14", "opencv-python-headless>=5.1", "pytest>=8", "prometheus-client>=0.21"]
# ///
"""Lo que no se puede romper. `uv run prueba.py`: si algo de aquí falla, no se instala."""
import math
import sys

import numpy as np
import pytest

from aviso import Aviso
from calibra import LENTE, calibrar, chueca, error_en_piso, foto, guarda, proyecta
from demo import DT, corrida
from detector import carga_calibracion
from fusion import Fusion
from geometria import CFG, camara_ideal, ve
from patio import Movil, PatioSimulado, cruce_peligroso, paseo_tranquilo
from salida_plc import BIEN, DEGRADADO, PlcSimulado

CRUCE = (CFG["patio"]["cruce_x"], 0)


def test_del_piso_al_pixel_y_de_regreso():
    for i in range(4):
        cam = camara_ideal(i)
        for x, z in [(-9, 3), CRUCE, (8, -5)]:
            assert np.allclose(cam.al_piso(cam.pixel((x, 0, z)), 0, 0)[0], (x, z), atol=1e-6)


def test_el_error_crece_con_la_distancia_y_con_el_poste_bajo():
    largo = lambda cam, x, z: math.sqrt(np.linalg.eigvalsh(cam.al_piso(cam.pixel((x, 0, z)), 4, 0)[1])[-1])
    alta, baja = camara_ideal(0, 6.0), camara_ideal(0, 3.0)
    assert largo(alta, 10, 6) > 4 * largo(alta, -6, -3)          # con el cuadrado, no en línea recta
    assert largo(baja, 10, 6) > 1.7 * largo(alta, 10, 6)


def test_la_pila_tapa_el_cruce_a_la_primera_camara_y_no_a_las_demas():
    assert [ve(camara_ideal(i), *CRUCE) for i in range(4)] == [False, True, True, True]


def test_la_calibracion_corrige_una_camara_chueca():
    azar, plano = np.random.default_rng(3), camara_ideal(1)
    real = chueca(plano, azar)
    plano.dist = LENTE
    cam, rms, _ = calibrar(foto(real, azar), plano.K, LENTE, "cam2")
    assert rms < 1.5 and error_en_piso(plano, real)[0] > 0.5 and error_en_piso(cam, real)[0] < 0.10


def test_si_no_se_endereza_el_lente_el_piso_sale_corrido():
    cam = camara_ideal(1)
    cam.dist = LENTE
    uv = proyecta(cam, [(-9, 0, 5)])                             # donde sale en la foto, con la curva del lente
    falla = lambda q: np.linalg.norm(cam.al_piso(q, 0, 0)[0] - (-9, 5))
    assert falla(uv[0]) > 0.8 and falla(cam.endereza(uv)[0]) < 0.001


def test_una_calibracion_simulada_no_entra_al_patio(tmp_path):
    guarda(tmp_path / "c.json", [(camara_ideal(0), 0.5)], simulada=True)
    with pytest.raises(SystemExit):
        carga_calibracion(tmp_path / "c.json")
    guarda(tmp_path / "c.json", [(camara_ideal(0), 0.5)], simulada=False)
    assert np.allclose(carga_calibracion(tmp_path / "c.json")[0].R, camara_ideal(0).R)


@pytest.mark.parametrize("semilla", range(8))
def test_en_el_cruce_avisa_a_tiempo_y_una_sola_vez(semilla):
    r = corrida(10, semilla=semilla)
    assert r["avisos"] == 1 and r["anticipo"] > 3.0 and r["alto"] > 1.0 and r["error"] < 0.4 and r["pistas"] == 1


def test_casi_no_avisa_cuando_nadie_corre_riesgo():
    assert sum(corrida(8, escena=paseo_tranquilo, frena=False, semilla=s)["avisos"] > 0 for s in range(20)) <= 4


def test_a_18_no_alcanza_y_con_relojes_sueltos_salen_dos():
    assert corrida(18)["alto"] < 0
    assert max(corrida(12, desfase=0.3, semilla=s)["pistas"] for s in range(4)) >= 2


def test_no_pierde_al_montacargas_que_da_vuelta():
    class Vuelta(Movil):
        def en(self, t):                                         # recto, y luego una curva de 3 m de radio a 7 km/h
            v, r = 2.0, 3.0
            g = max(0.0, (t - 3) * v / r)
            return np.array([-9 + v * min(t, 3) + r * math.sin(min(g, 1.57)), 2 + r * (1 - math.cos(min(g, 1.57)))])
    patio = PatioSimulado([Vuelta("montacargas", -9, 2, 2, 0)])
    fusion, ids = Fusion(patio.cams), set()
    for k in range(int(5.2 / DT)):
        pistas = [p for p in fusion.paso(patio.leer(k * DT), DT) if p.clase == "montacargas"]
        ids |= {p.id for p in pistas}
        assert k < 10 or np.linalg.norm(pistas[0].x[:2] - patio.moviles[0].en(k * DT)) < 0.8
    assert len(ids) == 1


def test_sin_latido_se_prende_la_ambar():
    plc = PlcSimulado()
    plc.manda(BIEN, False, None)
    assert not plc.ciclo(0.05)["ambar"]
    for _ in range(12):
        luces = plc.ciclo(0.05)
    assert luces["ambar"] and not luces["roja"]
    plc.manda(DEGRADADO, True, (2.0, 0.3))
    assert plc.ciclo(0.05) == dict(proyector=True, roja=True, ambar=True)


def test_la_luz_no_parpadea():
    moviles, _ = cruce_peligroso(10)
    patio, aviso = PatioSimulado(moviles), Aviso()
    fusion = Fusion(patio.cams)
    luz = [aviso.paso(fusion.paso(patio.leer(k * DT), DT), DT) for k in range(int(9 / DT))]
    assert sum(a != b for a, b in zip(luz, luz[1:])) == 2        # se prende una vez, se apaga una vez


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, __file__.replace(".py", "_fallas.py"), "-v", "-p", "no:cacheprovider", "--no-header", "--color=no"]))
