# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "mujoco"]
# ///
"""La celda completa en el simulador: foto, pose, agarre, movimiento y charola, una pieza tras otra.

    uv run ciclo.py --piezas 60 --sacar 12 --brillo 0.4 --cal-mm 0.5 --cal-grados 0.05
"""
import argparse

import numpy as np

import cinematica as cin
from agarre import juzgar, proponer
from escaner import Escaner
from pieza import CAJA, CAM, CFG, GARRA, camara_en_base, de_rotvec, pose
from pila import asentar, error_real, llenar
from pose import encontrar

BORDE = CAJA["piso_z"] + CAJA["interior"][2] + 40   # a esta altura la punta ya libró la caja
T_FOTO, T_CERRAR, T_ABRIR, T_REVOLVER = 0.50, 0.30, 0.20, 5.0   # s: supuestos; en la celda se miden
T_PENSAR = 1.25                                     # s: lo que tardó en nuestra compu con 60 piezas. Fijo, para que el ciclo salga igual en cualquiera


def nido(n):
    ch = CFG["charola"]
    i, j = n % ch["nidos"][0], n // ch["nidos"][0] % ch["nidos"][1]
    x, y, z = ch["origen"]
    return cin.apuntando(x + i * ch["paso"][0], y + j * ch["paso"][1], z + 10)


def error_calibracion(mm, grados, semilla=3):
    """Una calibración corrida: cuántos mm y cuántos grados se equivoca, en una dirección al azar."""
    azar = np.random.default_rng(semilla)
    a, b = azar.normal(size=3), azar.normal(size=3)
    # el giro se da alrededor de la cámara: por eso a más de un metro cada décima de grado pesa
    return pose(de_rotvec(np.radians(grados) * a / np.linalg.norm(a)), mm * b / np.linalg.norm(b))


# region tiempos
def tiempos(q_viene, a, n, t_vision):
    """El reloj de un ciclo. La foto se toma en cuanto el brazo sale de la vista: mientras él deja, la cámara piensa."""
    arriba, sobre = a.T.copy(), nido(n)
    arriba[:3, 3] = [a.T[0, 3], a.T[1, 3], BORDE]
    alto_nido = sobre[2, 3]
    sobre[2, 3] = BORDE
    q1, q2 = cin.resolver(arriba, q_viene), cin.resolver(sobre, a.q)
    bajar = cin.t_lineal(BORDE - a.T[2, 3])
    ir, llevar, dejar = cin.t_juntas(q_viene, q1), cin.t_juntas(q1, q2), cin.t_lineal(BORDE - alto_nido)
    fuera_de_vista = dejar + T_ABRIR + dejar                       # la foto se pide al llegar arriba de la charola
    partes = {"ir": ir, "bajar": bajar, "cerrar": T_CERRAR, "subir": bajar, "llevar": llevar, "dejar": dejar, "abrir": T_ABRIR,
              "salir": dejar, "esperar a la visión": max(0.0, t_vision - fuera_de_vista)}
    return partes, q2
# endregion


PARTES = []            # el desglose de cada ciclo, para saber en qué se va el tiempo


# region ciclo
def correr(n, sacar, brillo=0.4, holgura=None, cal=(0.0, 0.0), semilla=1, dice=print):
    holgura = GARRA["holgura"] if holgura is None else holgura
    piezas, q = llenar(n, semilla), cin.casa()
    T_real = camara_en_base()
    T_creida = T_real @ error_calibracion(*cal)                    # lo que el programa cree; el robot vive en la real
    bien, reloj, cuenta, vetados, revueltas = 0, [], {}, [], 0
    for k in range(3 * sacar):
        if bien == sacar:
            break
        e = Escaner(piezas, brillo, semilla=100 * semilla + k)
        nube_cam = e.captura()
        hs, nube = encontrar(nube_cam, T_creida)
        lista = (a for a in proponer(hs, nube, T_creida, holgura, q) if all(np.linalg.norm(a.T[:3, 3] - v) > 25 for v in vetados))
        a = next(lista, None)
        if a is None:
            cuenta["sin agarre"] = cuenta.get("sin agarre", 0) + 1
            if revueltas == 3 or not piezas:
                dice(f"{k+1:4d}  {len(hs):3d} poses   sin agarre después de revolver tres veces: se llama a una persona")
                break
            dice(f"{k+1:4d}  {len(hs):3d} poses   sin agarre: la garra cerrada revuelve la pila y se toma otra foto")
            revueltas, vetados = revueltas + 1, []
            piezas = asentar(piezas, 1.2, empujon=0.5, semilla=k)
            reloj.append(T_REVOLVER)
            continue
        cual = error_real(hs[a.pieza], piezas)[0]
        que, lado = juzgar(a, piezas, cual, holgura)
        partes, q = tiempos(q, a, bien, T_FOTO + T_PENSAR)
        t = sum(partes.values())
        reloj.append(t)
        PARTES.append(partes)
        cuenta[que] = cuenta.get(que, 0) + 1
        dice(f"{k+1:4d}  {len(hs):3d} poses   pieza {cual:2d}  puntaje {a.puntaje:.2f}  de lado {lado:+5.2f} mm  {t:5.2f} s  {que}")
        if que == "bien":
            bien, vetados, revueltas = bien + 1, [], 0
            piezas = asentar(piezas[:cual] + piezas[cual + 1:], 0.4)   # al sacar una, las demás se acomodan
        else:
            vetados.append(a.T[:3, 3])                             # esa no se vuelve a intentar hasta que algo cambie
    return bien, sum(v for c, v in cuenta.items() if c != "sin agarre"), reloj, cuenta, len(piezas)
# endregion


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for nombre, tipo, valor in (("piezas", int, 60), ("sacar", int, 12), ("brillo", float, 0.4), ("holgura", float, GARRA["holgura"]), ("cal-mm", float, 0.5), ("cal-grados", float, 0.05), ("semilla", int, 1)):
        ap.add_argument(f"--{nombre}", type=tipo, default=valor)
    o = ap.parse_args()
    print(f"{o.piezas} piezas, brillo {o.brillo}, holgura {o.holgura} mm por lado, calibración corrida {o.cal_mm} mm y {o.cal_grados}°")
    bien, intentos, reloj, cuenta, quedan = correr(o.piezas, o.sacar, o.brillo, o.holgura, (o.cal_mm, o.cal_grados), o.semilla)
    print(f"salieron bien {bien} de {intentos} intentos; {sum(reloj)/max(bien,1):.2f} s por pieza buena = {3600*bien/sum(reloj):.0f} por hora; quedan {quedan}")
    print("qué pasó:", ", ".join(f"{k}: {v}" for k, v in cuenta.items()))
    print("en qué se va:", " · ".join(f"{k} {np.mean([p[k] for p in PARTES]):.2f}" for k in PARTES[0]))
