# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "mujoco"]
# ///
"""Mover una perilla a la vez y ver qué se rompe primero. De aquí salen las curvas de «Juega con los números».

    uv run barrido.py brillo | holgura | altura | calibracion
"""
import sys

import numpy as np

from agarre import proponer
from ciclo import correr
from escaner import Escaner
from pieza import CAM, camara_en_base
from pila import error_real, llenar
from pose import encontrar

SEMILLAS = (1, 2, 3, 4)
MUCHAS = tuple(range(1, 17))                    # contar agarres varía mucho de una pila a otra: aquí hacen falta más


def una_foto(n, brillo, semilla, altura=None):
    piezas = llenar(n, semilla)
    e = Escaner(piezas, brillo, camara_en_base(altura), semilla)
    hs, nube = encontrar(e.captura(), e.T)
    return piezas, e, hs, nube


def fila_pose(datos):
    """Cuántas poses y qué tan buenas, juntando varias pilas."""
    lado = np.array([error_real(h, piezas)[1] for piezas, _, hs, _ in datos for h in hs])
    cabeza = np.array([error_real(h, piezas)[4] for piezas, _, hs, _ in datos for h in hs])
    return f"{np.mean([len(d[2]) for d in datos]):7.1f} {np.median(lado):9.2f} mm {np.percentile(lado, 95):8.2f} mm {100*np.mean((lado > 3) | ~cabeza):8.1f} %"


def brillo():
    print("60 piezas, promedio de 4 pilas\nbrillo    poses    de lado   95 % bajo   pose mala")
    for b in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        print(f"{b:6.1f} {fila_pose([una_foto(60, b, s) for s in SEMILLAS])}")


def altura():
    print("60 piezas, brillo 0.4, promedio de 4 pilas\naltura    poses    de lado   95 % bajo   pose mala")
    for h in (900, 1100, 1300, 1500, 1700):
        CAM["altura"] = float(h)                                   # la cámara, el proyector y el choque la leen de aquí
        print(f"{h:6d} {fila_pose([una_foto(60, 0.4, s) for s in SEMILLAS])}")


def holgura():
    print("piezas que se pueden agarrar en una foto, promedio de 16 pilas")
    hol = (1, 3, 6, 9, 13)
    print("en la caja    poses  " + "".join(f"{h:>7d} mm" for h in hol))
    for n in (5, 15, 30, 60, 90):
        fotos = [una_foto(n, 0.4, s) for s in MUCHAS]
        cuenta = [np.mean([len({a.pieza for a in proponer(hs, nube, e.T, h)}) for _, e, hs, nube in fotos]) for h in hol]
        print(f"{n:10d} {np.mean([len(f[2]) for f in fotos]):8.1f}  " + "".join(f"{c:10.1f}" for c in cuenta))


def calibracion():
    print("20 piezas por sacar de 45, holgura 6 mm\n   error        bien  intentos  acierto   por pieza")
    for mm, gr in ((0.0, 0.0), (0.5, 0.05), (1.0, 0.15), (1.0, 0.30), (2.0, 0.50)):
        bien, intentos, reloj, _, _ = correr(45, 20, cal=(mm, gr), dice=lambda *_: None)
        print(f"{mm:.1f} mm {gr:.2f}° {bien:7d} {intentos:9d} {100*bien/max(intentos,1):7.0f} % {sum(reloj)/max(bien,1):8.1f} s")


if __name__ == "__main__":
    {"brillo": brillo, "holgura": holgura, "altura": altura, "calibracion": calibracion}[sys.argv[1]]()
