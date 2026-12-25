# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2", "opencv-python-headless>=4.10", "pytest>=8", "blark>=0.8", "pymodbus>=3.11,<4", "prometheus-client>=0.21"]
# ///
"""Lo que no se puede romper. Corre con `uv run probar.py`; en el servidor de integración, en cada cambio."""
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from anomalia import entrenar, recorte
from banda import PERFILES, correr
from corre_st import PorPLC
from enlace import Enlace, plc_de_prueba
from inspector import Inspector
from medir import juzgar, medir
from registro import PorEncoder, PorTiempo
from simulador import FALLAS, Botella, al_azar, fotografiar


def foto(b=None, **kw):
    return medir(fotografiar(b or Botella(), np.random.default_rng(0), **kw))


# region pruebas
@pytest.mark.parametrize("nivel", [140, 153, 157.5, 162])
def test_mide_el_nivel_a_dos_decimas(nivel):
    assert abs(foto(Botella(nivel=nivel))["nivel_mm"] - nivel) < 0.2


def test_el_estrobo_congela_y_el_panel_continuo_no():
    assert not juzgar(foto(vel=1.667))                                         # 60 000 por hora, con estrobo
    assert "movida" in juzgar(foto(vel=1.667, expo_us=275, estrobo_us=0))[0]    # la misma luz, sin estrobo


def test_un_panel_cansado_no_deja_pasar_nada():
    assert "panel" in juzgar(foto(panel=0.75))[0]


@pytest.mark.parametrize("nombre", PERFILES)
def test_el_plc_no_falla_aunque_cambie_la_velocidad(nombre):
    r = correr(PorPLC(), PERFILES[nombre], segundos=12)
    assert (r["malas_que_pasan"], r["buenas_tiradas"], r["alarma"]) == (0, 0, 0) and r["malas"] > 5
    assert r["desvio_max"] < 15                                                # la placa pega a menos de 15 mm del centro


def test_con_cronometro_si_falla():
    r = correr(PorTiempo(), PERFILES["sube a 60 000 por hora"], segundos=12)
    assert r["malas_que_pasan"] > 0 and r["buenas_tiradas"] > 0


def test_python_y_el_plc_deciden_igual():
    a, b = (correr(R(), PERFILES["paro y arranque"], segundos=12, sin_dictamen=0.05) for R in (PorEncoder, PorPLC))
    assert all(a[k] == b[k] for k in ("malas_que_pasan", "buenas_tiradas"))


def test_sin_dictamen_se_rechaza():
    r = correr(PorPLC(), PERFILES["velocidad fija"], segundos=12, sin_dictamen=0.1)
    assert r["malas_que_pasan"] == 0 and r["buenas_tiradas"] > 0


def test_cinco_seguidas_sin_dictamen_paran_la_linea():
    assert correr(PorPLC(), PERFILES["velocidad fija"], segundos=5, sin_dictamen=1.0)["alarma"] == 1


def test_si_la_botella_resbala_el_plc_se_entera():
    assert correr(PorPLC(), PERFILES["velocidad fija"], segundos=5, resbala=0.05)["alarma"] == 3


def test_sin_aire_se_da_cuenta_con_la_primera_mala():
    assert correr(PorPLC(), PERFILES["velocidad fija"], segundos=8, aire=False)["alarma"] == 2


def test_si_alguien_se_lleva_una_botella_tambien():
    assert correr(PorPLC(), PERFILES["velocidad fija"], segundos=8, quita_en=4)["alarma"] == 3


@pytest.mark.parametrize("rompe", ["fotocelda", "encoder", "invertido", "reinicio"])
def test_si_el_plc_deja_de_contar_la_linea_se_para(rompe):
    r = correr(PorPLC(rompe=rompe), PERFILES["velocidad fija"], segundos=8)
    assert r["alarma"] == 4 and r["malas_que_pasan"] == 0


def test_un_boton_trabado_no_apaga_la_alarma():
    assert correr(PorPLC(boton_trabado=True), PERFILES["velocidad fija"], segundos=8, aire=False)["alarma"] == 2


def test_la_cuenta_del_encoder_puede_dar_la_vuelta():
    r = correr(PorPLC(cuenta0=2**31 - 100_000), PERFILES["velocidad fija"], segundos=8)
    assert (r["malas_que_pasan"], r["buenas_tiradas"], r["alarma"]) == (0, 0, 0)


def linea_de_mentiras(puerto):
    palabras, tropiezos = [0xFFFF] * 32 + [0] * 32, []
    plc_de_prueba(puerto, palabras, tropiezos)
    return palabras, tropiezos, Inspector(Enlace("127.0.0.1", puerto), None)


def test_una_foto_tardia_no_le_pone_su_dictamen_a_la_que_sigue():
    palabras, _, ins = linea_de_mentiras(5031)
    buena, mala = fotografiar(Botella(), np.random.default_rng(0)), fotografiar(Botella(nivel=140), np.random.default_rng(0))
    for numero, img in [(1, buena), (2, buena), (3, buena), (5, buena), (5, mala), (6, buena), (7, mala)]:      # la foto de la 4 llega cuando ya va la 5
        palabras[32] = numero
        ins.llego(img)
    ins.manos.shutdown()
    dictamen = [palabras[n] % 4 if palabras[n] != 0xFFFF else None for n in range(1, 8)]
    assert dictamen == [1, 1, 1, None, None, 1, 2]                              # las dos dudosas se quedan sin dictamen: se rechazan


def test_en_sombra_opina_pero_no_rechaza():
    palabras, _, ins = linea_de_mentiras(5033)
    ins.sombra, palabras[32] = True, 1
    ins.llego(fotografiar(Botella(nivel=140), np.random.default_rng(0))); ins.manos.shutdown()
    assert palabras[1] % 4 == 1 and ins.razones["nivel_mm"] == 1


def test_un_tropiezo_de_la_red_no_mata_el_latido():
    palabras, tropiezos, ins = linea_de_mentiras(5032)
    threading.Thread(target=ins.latir, daemon=True).start()
    time.sleep(0.25); tropiezos.append(0.08); time.sleep(0.25)                  # el PLC se tarda 80 ms, una sola vez
    antes = palabras[33]; time.sleep(0.35)
    assert not tropiezos and palabras[33] > antes
    tropiezos.append(0.08); ins.llego(None)                                     # el mismo tropiezo al pedir el número: una botella sin dictamen
    palabras[32] = 2; ins.llego(fotografiar(Botella(), np.random.default_rng(0))); ins.manos.shutdown()
    assert palabras[2] == 2 * 4 + 1


def test_cada_falla_la_ve_alguien():
    rng = np.random.default_rng(2)
    modelo = entrenar(rng, 120)
    for falla in FALLAS:
        for _ in range(8):
            img = fotografiar(al_azar(rng, falla), rng)
            assert juzgar(m := medir(img)) or modelo.raro(recorte(img, m)), falla
# endregion


def test_el_st_es_texto_estructurado_de_verdad():
    from blark.parse import parse_source_code
    r = parse_source_code((Path(__file__).parent / "plc" / "rechazo.st").read_text())
    assert r.exception is None and type(r.transform().items[0]).__name__ == "FunctionBlock"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider", "--no-header", "-rA", "--tb=short", "-W", "ignore"]))
