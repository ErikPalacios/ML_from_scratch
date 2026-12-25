# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pyyaml"]
# ///
"""Las pruebas: si la física, el detector o la cuenta de los rodillos se rompen, esto truena antes de llegar a planta."""
import copy
import math
import time

import numpy as np

from correccion import leer_par
from fisica import CONFIG, electrones, geometria, largo_luz_clara, pulsos_por_vuelta, revisa_encoder
from grr import anova, estudio
from inspecciona import LINEAS, PASO, aprender, inspecciona
from rodillos import culpable
from simulador import CamaraSimulada, rollo_de_prueba

PAREJO, BANCO = aprender()


def corre(metros=4, defectos=(), lugares=64, esperar=True, camara=None, banco=BANCO, **como):
    return inspecciona(camara or CamaraSimulada(defectos, **{"semilla": 21, **como}), PAREJO, banco, metros, lugares, esperar)


# region pruebas
def prueba_fisica():
    g = geometria()
    assert math.isclose(g["pixel"], 0.16) and math.isclose(g["disparos"], 31250) and math.isclose(g["exposicion"], 28)
    assert electrones(0.8, 28) / electrones(0.1, 28) > 7.9                 # el campo oscuro pide ocho veces más luz
    assert largo_luz_clara()[0] < 1530


def prueba_rodillo_rectificado():
    """Capturas el diámetro nuevo y el encoder sigue con los pulsos viejos: no arranca, y dice cuántos programarle."""
    c = copy.deepcopy(CONFIG); c["encoder"]["rodillo_mm"] = 594
    try:
        revisa_encoder(c); raise AssertionError("debió negarse")
    except ValueError as e:
        assert f"{pulsos_por_vuelta(c):,}" in str(e) and pulsos_por_vuelta(c) == 23326


def prueba_encuentra_todo():
    """Trece defectos, con la lámina caminando 10 mm a cada lado: todos en su metro y a su distancia de la orilla."""
    reales = rollo_de_prueba(12); mapa, _ = corre(12, reales, orilla=12, camina=10)
    for d in reales:
        assert any(abs(e["y"] - d["y"]) < 12 and abs(e["x"] - d["x"]) < 3 for e in mapa.eventos), d
    assert len(mapa.eventos) == len(reales) and not mapa.ciegos
    assert culpable(mapa.eventos, CONFIG["rodillos"])[0]["rodillo"] == "trabajo del skin-pass"


def prueba_lampara_vieja():
    """Lámina buena con la lámpara cansada: ninguna falsa alarma hasta el 85 %, y los defectos se siguen viendo."""
    for luz in (1.0, 0.95, 0.90, 0.85):
        assert not corre(8, orilla=12, camina=4, luz_cansada=luz)[0].eventos, luz
    assert len(corre(4, rollo_de_prueba(4), luz_cansada=0.85)[0].eventos) == 5 and abs(PAREJO.brillo[0] - 0.85) < 0.02


def prueba_encoder_mal():
    """Con el encoder 10 % corrido la marca se mide a otra distancia y ningún rodillo cuadra: mejor «no sé» que culpar a otro."""
    r = culpable(corre(13.2, rollo_de_prueba(12), error_encoder=0.10)[0].eventos, CONFIG["rodillos"])[0]
    assert r["rodillo"] is None and abs(r["separacion"] / (math.pi * 450) - 1.10) < 0.01


def prueba_raya_a_lo_largo():
    """La misma raya, atravesada y paralela al avance: en campo oscuro la paralela casi desaparece."""
    brillo = []
    for angulo in (60, 2):
        oscuro = PAREJO(*leer_par(CamaraSimulada([dict(tipo="raya", y=20, x=80, largo=22, ancho=0.35, angulo=angulo)], semilla=3)))[1]
        brillo.append(np.percentile(oscuro, 99.95) / np.median(oscuro))
    assert brillo[0] > 2 * brillo[1]


def prueba_raya_larga():
    """Una raya de 300 mm cruza ocho bloques, y otra corta cae justo entre dos: cada una es UN defecto."""
    for y, largo in ((700, 300), (LINEAS * PASO * 20, 30)):
        eventos = corre(2, [dict(tipo="raya", y=y, x=80, largo=largo, ancho=0.35, angulo=20)])[0].eventos
        assert len(eventos) == 1 and eventos[0]["hasta"] - eventos[0]["desde"] > 0.85 * largo


def prueba_disparo_perdido():
    """Un disparo sin atender a mitad de un bloque: ese bloque queda sin inspección y los demás siguen bien."""
    mapa, cuenta = corre(4, pierde_en=LINEAS * 30 + 201)
    assert cuenta["disparos_perdidos"] == 1 and len(mapa.ciegos) == 1 and mapa.metros_ciegos < 0.05 and not mapa.eventos


def prueba_detector_atorado():
    """La cámara no espera a nadie. Lo que se tira aparece en el mapa, metro por metro."""
    class Lento:
        umbral, vez = BANCO.umbral, 0
        def distancia(self, r):
            self.vez += 1; time.sleep(1.5 if self.vez == 5 else 0)
            return BANCO.distancia(r)
    mapa, cuenta = corre(6, lugares=8, esperar=False, banco=Lento())
    assert cuenta["perdidos"] > 10 and math.isclose(mapa.metros_ciegos, cuenta["perdidos"] * LINEAS * PASO / 1000, rel_tol=1e-6)


def prueba_camara_caida():
    """Con la línea parada se espera; si la cámara falla, el programa cae y systemd lo levanta. Nunca se queda colgado."""
    class Falla(CamaraSimulada):
        vez = 0
        def leer(self, n=512):
            self.vez += 1
            if self.vez == 9:
                raise TimeoutError("sin líneas")
            return None if self.vez in (4, 5) else super().leer(n)
    try:
        corre(camara=Falla()); raise AssertionError("debió tronar")
    except TimeoutError:
        pass


def prueba_rodillos():
    marcas = lambda vuelta, n: [dict(y=300 + i * vuelta, x=50.0) for i in range(n)]
    quien = lambda ev: [r["rodillo"] for r in culpable(ev, CONFIG["rodillos"])]
    assert quien(marcas(math.pi * 300, 9)) == ["prensor"]
    assert quien(marcas(math.pi * 600, 5)) == ["rodillo de inspección"]      # el doble del prensor
    assert quien(marcas(1100.0, 8)) == [None]
    azar = np.random.default_rng(1)                                         # defectos sueltos: casi nunca se culpa a nadie
    culpas = sum(quien([dict(y=y, x=50.0) for y in azar.uniform(0, 5000, 4 + i % 5)]) != [None] for i in range(500))
    assert culpas <= 5, culpas


def prueba_grr():
    con = anova(estudio())
    assert np.hypot(*con[:2]) / np.sqrt((con ** 2).sum()) < 0.10
# endregion


if __name__ == "__main__":
    for nombre, f in list(globals().items()):
        if nombre.startswith("prueba_"):
            t = time.perf_counter(); f(); print(f"bien  {nombre[7:].replace('_', ' '):<36} {time.perf_counter() - t:4.1f} s")
    print("todo bien")
