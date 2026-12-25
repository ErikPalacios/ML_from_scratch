"""Cómo está hoy la celda de base. Lo trae el kit.

`estado.json` es el mundo físico: qué tan lejos quedó la cámara, cuánta luz da la lámpara. En una planta no hay un archivo
que te lo diga: lo descubres midiendo. Si lo abres para encontrar una falla, te saltas el ejercicio.
"""
import json
import tomllib
from pathlib import Path

from camara_base import CamaraBase, CamaraEnVivo

AQUI = Path(__file__).resolve().parent
CONFIG = AQUI.parent / "pipeline" / "config.toml"
SANO = {"campo_real": 68.0, "luz": 1.0, "mugre": [], "bloque_real": 40.0, "se_corta_en": None, "plazo": 2.0,
        "puerto_plc": 5020}


# campo_real: mm que caben en la foto · luz: 1 es la lámpara nueva · mugre: manchas [columna, ancho] · bloque_real: mm del bloque
# que está bajo la cámara · se_corta_en: en qué foto se suelta el cable · plazo: segundos que el PLC espera una respuesta ·
# puerto_plc: en cuál contesta


def leer_config(ruta=CONFIG):
    return tomllib.loads(Path(ruta).read_text())


def estado():
    ruta = AQUI / "estado.json"
    return SANO | (json.loads(ruta.read_text()) if ruta.exists() else {})


def _ambiente(clase, cfg, semilla):
    e = estado()
    cam = clase(cfg, semilla, campo=e["campo_real"])
    foto = cam.foto

    def con_ambiente(ancho=None, **k):
        k.setdefault("velocidad", cfg["banda"]["velocidad"])
        return foto(ancho, luz=e["luz"] * k.pop("luz", 1.0), mugre=[*e["mugre"], *k.pop("mugre", ())], **k)

    cam.foto = con_ambiente
    return cam


def camara(cfg, semilla=0):
    """La cámara tal como está hoy."""
    return _ambiente(CamaraBase, cfg, semilla)


def camara_en_vivo(cfg, semilla=0):
    e, cam = estado(), _ambiente(CamaraEnVivo, cfg, semilla)
    if e["se_corta_en"] is not None:
        poner = cam.poner
        cam.poner = lambda ancho, fotos=5, **k: poner(ancho, fotos, se_corta_en=e["se_corta_en"], **k)
    return cam


def foto_del_bloque(cam):
    """Alguien pone el bloque patrón de 40.000 mm bajo la cámara. Bueno, el que encontró en el cajón."""
    return cam.foto(estado()["bloque_real"])
