# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pyyaml", "asyncua==3.0.1"]
# ///
"""El programa de planta: el ciclo de inspecciona.py sin fin, rollo por rollo, con latido y avisos al PLC. Lo arranca lamina.service.
--aprende hace la puesta en marcha y guarda la receta. --prueba corre dos rollos con cámara simulada y un PLC de mentiras."""
import argparse
import asyncio
import logging
import os
import signal
import sys
import tempfile
import time
import threading
from pathlib import Path

import numpy as np

from correccion import Parejo
from detector import Banco
from fisica import CONFIG
from hilo_plc import HiloPLC, linea_de_mentiras
from inspecciona import PASO, PIXEL, aprender, ciclo, cuenta_nueva
from mapa import Mapa, gravedad
from simulador import CamaraSimulada, rollo_de_prueba

aviso = logging.getLogger("lamina")


# region servicio
def servicio(camara, parejo, banco, plc, carpeta, bloques=None, esperar=False):
    cuenta, mapa, rollo, cero = cuenta_nueva(), None, None, None      # cero: el metro de la línea en nuestra línea número 0
    try:
        for b in ciclo(camara, parejo, banco, cuenta, bloques, esperar=esperar):
            if not rollo or plc.parada is not None:                   # al arrancar y después de cada paro, se iguala con el PLC
                cero, plc.parada = (plc.metro if plc.parada is None else plc.parada) - b["desde"] * PASO / 1000, None
            if plc.rollo != rollo or mapa is None:
                guarda(mapa, rollo, carpeta); rollo = plc.rollo
                mapa = Mapa(PASO, PIXEL, origen=(plc.inicio - cero) * 1000 / PASO)
            mapa.bloque(b); plc.bloques += 1
            for e in mapa.por_avisar():
                plc.cola.append((rollo, e["y"] / 1000, e["x"], gravedad(e, CONFIG["gravedad"])))
            if cuenta["bloques"] % 100 == 0:
                metricas(cuenta, mapa, parejo, carpeta)
    finally:
        guarda(mapa, rollo, carpeta); metricas(cuenta, mapa, parejo, carpeta)
    return cuenta
# endregion


def escribe(ruta, texto):
    nuevo = Path(f"{ruta}.nuevo"); nuevo.write_text(texto); nuevo.replace(ruta)      # de un golpe: nadie lee un archivo a medias


def guarda(mapa, rollo, carpeta):
    if mapa is not None:
        ruta = Path(carpeta) / f"rollo-{rollo:06d}"
        mapa.csv(f"{ruta}.csv"); mapa.json(f"{ruta}.json", rollo=rollo, receta=CONFIG["receta"])
        aviso.info("rollo %d: %d defectos, %.2f m sin ver", rollo, len(mapa.eventos), mapa.metros_ciegos)


def metricas(cuenta, mapa, parejo, carpeta):
    """Un archivo de texto que el recolector de Prometheus levanta solo."""
    brillo = [1.0, 1.0] if parejo.brillo is None else parejo.brillo
    datos = dict(bloques_total=cuenta["bloques"], bloques_perdidos_total=cuenta["perdidos"], disparos_perdidos_total=cuenta["disparos_perdidos"],
                 eventos_rollo=len(mapa.eventos) if mapa else 0, metros_ciegos_rollo=round(mapa.metros_ciegos, 3) if mapa else 0,
                 brillo_claro=round(float(brillo[0]), 3), brillo_oscuro=round(float(brillo[1]), 3))
    escribe(Path(carpeta) / "lamina.prom", "".join(f"lamina_{k} {v}\n" for k, v in datos.items()))


# region receta
def aprende_en_planta(camara, ruta):
    """La puesta en marcha, con la cámara de verdad. Lo aprendido se guarda con el número de receta."""
    input("Línea bloqueada, placa blanca sobre el rodillo y la caja de disparo en modo reloj. Enter: ")
    def buenas():
        for luz in CONFIG["detector"]["luces"]:
            input(f"Lámina que calidad ya aprobó, corriendo, y las dos lámparas al {luz:.0%} de su nivel. Enter: ")
            yield camara
    parejo, banco = aprender(camara, buenas(), px=camara.px)
    guarda_receta(parejo, banco, ruta)


def guarda_receta(parejo, banco, ruta):
    np.savez(ruta, ganancia=parejo.ganancia, normal=parejo.normal, media=banco.media, escala=banco.escala, banco=banco.banco, norma=banco.norma, umbral=banco.umbral)


def carga(ruta):
    d, parejo, banco = np.load(ruta), object.__new__(Parejo), object.__new__(Banco)
    parejo.ganancia, parejo.normal, parejo.brillo = d["ganancia"], d["normal"], None
    for k in ("media", "escala", "banco", "norma"):
        setattr(banco, k, d[k])
    banco.umbral = float(d["umbral"])
    return parejo, banco
# endregion


def camara_de(tipo, plc):
    if tipo == "simulada":
        return CamaraSimulada(rollo_de_prueba(5000), orilla=12, camina=4)
    from camara_real import CamaraReal                                # solo se carga en planta: pide el controlador del fabricante
    return CamaraReal(avanza=lambda: plc.avanza)


def prueba(url="opc.tcp://127.0.0.1:48481/lamina/"):
    carpeta, avisos, camara = tempfile.mkdtemp(), [], CamaraSimulada(rollo_de_prueba(12), orilla=12, camina=4)
    parejo, banco = aprender(); guarda_receta(parejo, banco, f"{carpeta}/receta.npz")
    threading.Thread(target=lambda: asyncio.run(linea_de_mentiras(url, camara, avisos)), daemon=True).start()
    time.sleep(1); plc = HiloPLC(url); plc.start(); plc.espera()
    cuenta = servicio(camara, *carga(f"{carpeta}/receta.npz"), plc, carpeta, bloques=292, esperar=True)
    time.sleep(1)
    for a in avisos:
        print(a.strip())
    for f in sorted(Path(carpeta).glob("rollo-*.csv")):
        print(f"{f.name}: {len(f.read_text().splitlines()) - 1} defectos")
    print(f"latidos {plc.enlace.latido}; bloques {cuenta['bloques']}, perdidos {cuenta['perdidos']}")
    print(Path(carpeta, "lamina.prom").read_text().strip())
    ceros = [float(a.split("metro ")[1].split(",")[0]) for a in avisos if "rollo 2" in a]
    # el rollo 2 empieza de cero, y la raya que está en 7.720 m de la línea queda en su metro 1.720
    assert len(avisos) == 13 and any(abs(m - 1.720) < 0.06 for m in ceros) and max(ceros) < 6 and plc.enlace.latido > 3


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--camara", default=CONFIG["camara"]["tipo"], choices=["real", "simulada"]); a.add_argument("--salida", default="/datos")
    a.add_argument("--aprende", action="store_true"); a.add_argument("--prueba", action="store_true"); a = a.parse_args()
    logging.basicConfig(level=logging.WARNING if a.prueba else logging.INFO, format="%(levelname)s %(message)s", stream=sys.stdout)
    logging.getLogger("asyncua").setLevel(logging.CRITICAL)
    if a.prueba:
        prueba(); sys.exit()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))             # «podman stop»: se guarda el mapa antes de salir
    receta = Path(a.salida) / f"receta-{CONFIG['receta']}.npz"
    plc = HiloPLC(CONFIG["plc"]["url"]); plc.start(); plc.espera(); camara = camara_de(a.camara, plc)
    aviso.info("versión %s, receta %s, cámara %s", os.environ.get("IMAGEN", "sin contenedor"), CONFIG["receta"], a.camara)
    if a.aprende:
        aprende_en_planta(camara, receta); sys.exit()
    if not receta.exists() and a.camara == "simulada":
        guarda_receta(*aprender(), receta)
    servicio(camara, *carga(receta), plc, a.salida, esperar=a.camara == "simulada")
