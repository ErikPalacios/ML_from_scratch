# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy"]
# ///
"""Cinemática de un brazo de 6 ejes tipo UR10e: de ángulos a pose, de pose a ángulos, y cuánto tarda cada movimiento.

El controlador del robot trae la suya y es la que mueve el brazo. Esta sirve para descartar antes, en la compu,
los agarres que el brazo no alcanza o donde el codo le pegaría a algo.
"""
import numpy as np

from pieza import CAJA, CAM, CFG, GARRA, pose

# Denavit–Hartenberg del fabricante, en milímetros
D1, A2, A3, D4, D5, D6 = 180.7, -612.7, -571.55, 174.15, 119.85, 116.55
ALFA = (np.pi / 2, 0, 0, np.pi / 2, -np.pi / 2, 0)
A = (0, A2, A3, 0, 0, 0)
D = (D1, 0, 0, D4, D5, D6)
T_BRIDA_TCP = pose(np.eye(3), [0, 0, GARRA["largo"]])
R_ = CFG["robot"]


def _eslabon(q, i):
    c, s, ca, sa = np.cos(q), np.sin(q), np.cos(ALFA[i]), np.sin(ALFA[i])
    return np.array([[c, -s * ca, s * sa, A[i] * c], [s, c * ca, -c * sa, A[i] * s], [0, sa, ca, D[i]], [0, 0, 0, 1]])


def directa(q, todos=False):
    """De los 6 ángulos a la pose de la brida (o a la de cada articulación)."""
    T, lista = np.eye(4), []
    for i in range(6):
        T = T @ _eslabon(q[i], i)
        lista.append(T)
    return lista if todos else T


# region inversa
def inversa_brida(T):
    """De la pose de la brida a los ángulos: hasta 8 soluciones (hombro, codo y muñeca, cada uno de dos maneras)."""
    salida, p = [], T @ [0, 0, -D6, 1]                      # p: el centro de la muñeca
    radio = np.hypot(p[0], p[1])
    if radio < D4:
        return salida                                       # pegado a la columna: no hay solución
    for hombro in (1, -1):
        q1 = np.arctan2(p[1], p[0]) + hombro * np.arccos(D4 / radio) + np.pi / 2
        s1, c1 = np.sin(q1), np.cos(q1)
        c5 = (T[0, 3] * s1 - T[1, 3] * c1 - D4) / D6
        if abs(c5) > 1:
            continue
        for muneca in (1, -1):
            q5 = muneca * np.arccos(c5)
            if abs(np.sin(q5)) < 1e-6:
                continue                                    # singularidad: dos ejes de la muñeca quedan en línea
            s5 = np.sign(np.sin(q5))
            q6 = np.arctan2(-(T[0, 1] * s1 - T[1, 1] * c1) * s5, (T[0, 0] * s1 - T[1, 0] * c1) * s5)
            T14 = np.linalg.inv(_eslabon(q1, 0)) @ T @ np.linalg.inv(_eslabon(q5, 4) @ _eslabon(q6, 5))
            v = T14 @ [0, -D4, 0, 1]                        # lo que falta es un brazo plano de dos huesos
            c3 = (v[0] ** 2 + v[1] ** 2 - A2**2 - A3**2) / (2 * A2 * A3)
            if abs(c3) > 1:
                continue                                    # no alcanza
            for codo in (1, -1):
                q3 = codo * np.arccos(c3)
                q2 = np.arctan2(v[1], v[0]) - np.arctan2(A3 * np.sin(q3), A2 + A3 * np.cos(q3))
                T34 = np.linalg.inv(_eslabon(q2, 1) @ _eslabon(q3, 2)) @ T14
                q4 = np.arctan2(T34[1, 0], T34[0, 0])
                salida.append((np.array([q1, q2, q3, q4, q5, q6]) + np.pi) % (2 * np.pi) - np.pi)
    return salida
# endregion


# region libre
def libra(q):
    """¿El brazo cabe? Se revisan esferas a lo largo de cada tubo contra la mesa, la caja y la cámara."""
    T = directa(q, True)
    base, hombro, codo, m1 = np.zeros(3), T[0][:3, 3], T[1][:3, 3], T[2][:3, 3]
    lado = T[0][:3, 2]                                      # los tubos van corridos hacia un lado del eje
    tubos = [(hombro + 176 * lado, codo + 176 * lado, 75), (codo + 40 * lado, m1 + 40 * lado, 60),
             (T[3][:3, 3], T[4][:3, 3], 55), (T[4][:3, 3], T[5][:3, 3], 50), (T[5][:3, 3], (T[5] @ T_BRIDA_TCP)[:3, 3] - T[5][:3, 2] * 130, 40)]
    (cx, cy), (lx, ly, lz), borde = CAJA["centro"], CAJA["interior"], CAJA["piso_z"] + CAJA["interior"][2]
    ojo = CAJA["piso_z"] + CAM["altura"]
    for a, b, r in tubos:
        p = a + np.linspace(0, 1, 12)[:, None] * (b - a)
        dx, dy = np.abs(p[:, 0] - cx) - lx / 2, np.abs(p[:, 1] - cy) - ly / 2
        fuera = np.maximum(dx, dy)                          # negativo: adentro de las paredes de la caja
        if (p[:, 2] < r).any() or ((p[:, 2] < borde + r) & (fuera > -r) & (fuera < 40 + r)).any():
            return False
        if ((p[:, 2] > ojo - 90 - r) & (np.hypot(p[:, 0] - cx, p[:, 1] - cy) < 150 + r)).any():
            return False
    return True


def resolver(T_base_tcp, cerca_de):
    """La mejor solución para poner la punta de los dedos ahí: que quepa y que mueva poco el brazo."""
    buenas = [q for q in inversa_brida(T_base_tcp @ np.linalg.inv(T_BRIDA_TCP)) if libra(q) and abs(np.sin(q[4])) > 0.15]
    if not buenas:
        return None
    giro = lambda q: q + 2 * np.pi * np.round((cerca_de - q) / (2 * np.pi))
    return min((giro(q) for q in buenas), key=lambda q: np.abs(q - cerca_de).max())
# endregion


def t_trapecio(dist, v, a):
    """Tiempo de un movimiento que acelera, va parejo y frena (si es corto, nunca llega a la velocidad pedida)."""
    dist = np.abs(dist)
    return np.where(dist > v * v / a, dist / v + v / a, 2 * np.sqrt(dist / a))


def t_juntas(q0, q1):
    return float(t_trapecio(np.degrees(q1 - q0), R_["v_junta"], R_["a_junta"]).max())


def t_lineal(mm):
    return float(t_trapecio(mm, R_["v_lineal"], R_["a_lineal"]))


def apuntando(x, y, z, giro=0.0):
    """Una pose con los dedos hacia abajo y el eje X de la garra girado sobre la vertical."""
    c, s = np.cos(giro), np.sin(giro)
    return pose(np.array([[c, s, 0], [s, -c, 0], [0, 0, -1]]), [x, y, z])


def casa():
    """La postura de espera, afuera de la vista de la cámara: a un lado, sobre la charola, con el codo arriba."""
    return resolver(apuntando(350, -585, 330), np.radians([130, -80, 110, -120, -90, 0]))


if __name__ == "__main__":
    azar, peor, n = np.random.default_rng(0), 0.0, 0
    for _ in range(2000):
        q = azar.uniform(-np.pi, np.pi, 6)
        T = directa(q)
        for s in inversa_brida(T):
            peor, n = max(peor, np.abs(directa(s) - T).max()), n + 1
    print(f"2000 poses al azar: {n} soluciones, el peor regreso se aparta {peor:.1e} mm")
    print("casa:", np.degrees(casa()).round(1))
    (cx, cy), (lx, ly, lz) = CAJA["centro"], CAJA["interior"]
    print("las cuatro esquinas del fondo y el centro, con los dedos hacia abajo:")
    for x, y in ((cx, cy), (cx - lx/2 + 60, cy - ly/2 + 90), (cx - lx/2 + 60, cy + ly/2 - 90), (cx + lx/2 - 60, cy - ly/2 + 90), (cx + lx/2 - 60, cy + ly/2 - 90)):
        q = resolver(apuntando(x, y, CAJA["piso_z"] + 5, 0), casa())
        print(f"  ({x:4.0f}, {y:5.0f}):", "no alcanza" if q is None else f"{np.degrees(q).round(0)}  codo a {directa(q, True)[1][2, 3]:.0f} mm, desde casa {t_juntas(casa(), q):.2f} s")
