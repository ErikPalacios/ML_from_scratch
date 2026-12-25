"""La revisión de cada mañana, con la cámara de hoy: el bloque de 3 mm y la pieza maestra. Lo trae el kit; revisar() es tuya.

    uv run correr.py revision                # la hace y la guarda en instalacion/datos/arranque.json
    uv run correr.py revision --entrega      # el día de la entrega: además guarda el brillo de referencia, en entrega.json

En la línea, esto mismo lo hace `planta.py --revisar`, con un técnico que pone el bloque y la maestra bajo el láser.
"""
import json
import sys
from pathlib import Path

import numpy as np

import arranque
import pico
from instala import DATOS
from mundo import camara

CALIBRACION = Path(arranque.__file__).resolve().parent / "datos_generados" / "calibracion.json"


def calibracion():
    if not CALIBRACION.exists():
        raise SystemExit("Falta calibrar: uv run correr.py calibra")
    return np.array(json.loads(CALIBRACION.read_text())["h"])


def brillo_de_hoy(cam=None):
    """El brillo mediano de la línea sobre una placa pareja, de 0 a 255."""
    cam = cam or camara(semilla=9)
    n = len(cam.y)
    return float(np.median([pico.extraer(cam.cuadro(np.zeros(n), np.full(n, 0.3), np.zeros(n, bool)))[1] for _ in range(20)]))


def brillo_de_la_entrega():
    """El que se guardó el día de la entrega, o None."""
    try:
        return float(json.loads((DATOS / "entrega.json").read_text())["brillo"])
    except (OSError, ValueError, KeyError):
        return None


def hacer(entrega=False):
    """Regresa (fallas, brillo) y los deja guardados."""
    DATOS.mkdir(parents=True, exist_ok=True)
    cam = camara(semilla=9)
    fallas, brillo = arranque.simulada(cam, calibracion()), brillo_de_hoy(cam)
    arranque.guardar(DATOS, fallas)
    if entrega:
        antes = brillo_de_la_entrega()
        if antes and brillo < 0.9 * antes:                 # bajar la referencia para que cuadre es tapar la falla
            raise SystemExit(f"Ya hay una entrega, con {antes:.0f} de brillo, y hoy hay {brillo:.0f}. La referencia no se baja para que cuadre: busca qué se llevó la luz")
        (DATOS / "entrega.json").write_text(json.dumps({"brillo": brillo}))
    return fallas, brillo


if __name__ == "__main__":
    fallas, brillo = hacer("--entrega" in sys.argv)
    antes = brillo_de_la_entrega()
    print(f"brillo de la línea: {brillo:.0f} de 255" + (f". El día de la entrega: {antes:.0f}" if antes else ""))
    print("Puede arrancar" if not fallas else "NO ARRANCA:\n  " + "\n  ".join(fallas))
