# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14"]
# ///
"""La revisión diaria: el bloque de 3 mm y la pieza maestra. Si algo se movió, o si nadie la hizo, la línea no arranca."""
import copy
import json
import time

import numpy as np

import pico
from calibra import a_mm, calibrar, tomar
from geometria import leer_config
from mide import medir
from pieza import Pieza
from sensor_sim import CamaraSim

# region revisar
MAESTRA = {"alto": 1.80, "ancho": 10.00, "socavado": 0.40}          # los valores del certificado de la pieza maestra
DERIVA = {"alto": 0.05, "ancho": 0.15, "socavado": 0.05}            # mm que aceptamos que cambie


def revisar(h, bloque, m):
    """`bloque`: el perfil promedio del bloque de 3 mm sobre su base, en píxeles. `m`: la medida de la pieza maestra."""
    fallas = []
    y, z = a_mm(h, np.arange(len(bloque)), bloque)
    base = np.isfinite(z) & (np.abs(y) > 14) & (np.abs(y) < 30)       # la base rectificada, a los dos lados
    arriba = np.isfinite(z) & (np.abs(y) < 8)                         # el bloque mide 20 mm de ancho
    if base.sum() < 300 or arriba.sum() < 150:
        return ["no se ve completo el bloque de 3 mm"]
    sobre = z[arriba] - np.polyval(np.polyfit(y[base], z[base], 1), y[arriba])
    escalon, ladeo = float(sobre.mean()), float(16 * np.polyfit(y[arriba], sobre, 1)[0])
    if not (abs(escalon - 3.0) <= 0.03 and abs(ladeo) <= 0.03):
        fallas.append(f"el bloque de 3 mm mide {escalon:.3f} y está ladeado {abs(ladeo) * 1000:.0f} µm")
    for k, bien in MAESTRA.items():
        if not abs(getattr(m, k) - bien) <= DERIVA[k]:                # escrito así, un nan también es falla
            fallas.append(f"{k} de la maestra: {getattr(m, k):.2f}, debe ser {bien:.2f}")
    return fallas
# endregion


def guardar(datos, fallas):
    (datos / "arranque.json").write_text(json.dumps({"hora": time.time(), "fallas": fallas}, ensure_ascii=False))


def pendiente(datos, vale_horas=26):
    """Por qué no se puede medir todavía, o None. planta.py lo pregunta antes de cada pieza, no solo al arrancar."""
    try:
        r = json.loads((datos / "arranque.json").read_text())
    except (OSError, ValueError):
        return "falta la revisión de arranque"
    if r["fallas"]:
        return "la revisión de arranque salió mal: " + "; ".join(r["fallas"])
    return "la revisión de arranque ya caducó" if time.time() - r["hora"] > vale_horas * 3600 else None


def simulada(cam, h):
    p = Pieza("maestra", [("socavado", 5, 25, 0.40, 1)], alabeo=0.0, alto=1.74, largo=30.0)
    filas = np.array([pico.extraer(c)[0] for c in cam.pasar(p)])
    return revisar(h, tomar(cam, np.where(np.abs(cam.y) < 10, 3.0, 0.0)), medir(filas, h, 0.1)[0])


if __name__ == "__main__":
    cfg = leer_config()
    cam = CamaraSim(cfg, semilla=4)
    h = calibrar(cam)[0]
    movida, sucia = copy.deepcopy(cfg), copy.deepcopy(cfg)
    movida["optica"]["angulo"] += 0.5                                 # alguien se recargó en la cámara
    sucia["optica"]["senal_ref"] *= 0.10                              # la ventana del lente llena de humo de soldadura
    for nombre, c in (("ayer calibrada", cfg), ("cámara movida medio grado", movida), ("ventana sucia: llega 10 % de la luz", sucia)):
        fallas = simulada(CamaraSim(c, semilla=9), h)
        print(f"{nombre:<38}{'NO ARRANCA' if fallas else 'puede arrancar'}")
        for f in fallas:
            print(f"   {f}")
