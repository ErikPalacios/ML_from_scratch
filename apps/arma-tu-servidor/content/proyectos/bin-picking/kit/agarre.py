# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "mujoco"]
# ///
"""Qué pieza se agarra y por dónde: se proponen agarres, se tiran los que chocan y se ordena lo que queda."""
import sys
from dataclasses import dataclass

import numpy as np

import cinematica as cin
from pieza import CAJA, CAM, GARRA, P, a_pixel, aplicar, dentro_de_caja, distancia, inversa, pose

G = GARRA


@dataclass(eq=False)
class Agarre:
    pieza: int           # cuál de los hallazgos
    T: np.ndarray        # la punta de los dedos en la base del robot: Z entra, Y es el cierre, X va hacia la cabeza
    s: float             # en qué punto del cuerpo se agarra, medido desde su centro hacia la cabeza
    puntaje: float
    q: np.ndarray
    inclina: float


# region dedos
def volumen(holgura):
    """Puntos que llenan los dos dedos y la palma, en el marco de la garra abierta (la punta es z = 0)."""
    an, gr, lar = G["dedo"]
    adentro = P["r_cuerpo"] + holgura
    X, Y, Z = np.meshgrid([-an / 2, 0, an / 2], [adentro, adentro + gr / 2, adentro + gr], [0, -8, -16, -28, -45, -lar])
    dedo = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])
    (pa, pl), k = G["palma"], np.linspace(-0.5, 0.5, 5)
    X, Y, Z = np.meshgrid(k * pa, k * pl, [-lar, -lar - 60])
    return np.vstack([dedo, dedo * [1, -1, 1], np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])])


def choca_caja(T, holgura):
    """La caja no se mide: se sabe dónde está. Se deja un margen porque el plástico se pandea."""
    p = aplicar(T, volumen(holgura))
    bajo = p[:, 2] < CAJA["piso_z"] + CAJA["interior"][2]
    return bool((p[:, 2] < CAJA["piso_z"] + 1.5).any() or (bajo & ~dentro_de_caja(p, 3)).any())
# endregion


# region libre
def libre(T, holgura, h, nube, T_cam_base):
    """¿El hueco donde entran los dedos se ve vacío? Lo que la cámara no vio se cuenta como ocupado.

    Cada punto del dedo se busca en la foto: si la superficie medida está más cerca de la cámara que ese punto,
    ahí hay algo. Los pixeles de la propia pieza no cuentan. Devuelve el aire que sobra (mm) o None si choca.
    """
    p = aplicar(T, volumen(holgura))
    c = aplicar(T_cam_base, p)
    (an, al), (i, j) = CAM["px"], a_pixel(c)
    i, j = i.astype(int), j.astype(int)
    if i.min() < 0 or j.min() < 0 or i.max() >= an or j.max() >= al:
        return None
    m = nube[j, i]
    propia = np.abs(distancia(np.nan_to_num(m, nan=1e6), h.centro, h.eje)) < 3
    ciego = np.isnan(m[:, 2]) & ~propia
    detras = np.linalg.norm(m - T_cam_base_ojo(T_cam_base), axis=1) - np.linalg.norm(c, axis=1)
    if ciego.mean() > 0.12 or (detras[~ciego & ~propia] < 1.0).any():
        return None
    return float(np.percentile(detras[~ciego & ~propia], 5)) if (~ciego & ~propia).any() else 0.0
# endregion


def T_cam_base_ojo(T_cam_base):
    return inversa(T_cam_base)[:3, 3]


# region proponer
def proponer(hallazgos, nube, T_base_cam, holgura=None, q0=None):
    """Todos los agarres que se pueden, del mejor al peor."""
    holgura = G["holgura"] if holgura is None else holgura
    T_cam_base, q0, salida = inversa(T_base_cam), cin.casa() if q0 is None else q0, []
    if 2 * (P["r_cuerpo"] + holgura) > G["apertura_max"]:
        return []                                                  # la garra no abre tanto
    for k, h in enumerate(hallazgos):
        abajo = np.array([0, 0, -1.0]) + h.eje[2] * h.eje          # lo más vertical que se puede sin torcer la pieza
        abajo /= np.linalg.norm(abajo)
        lado = np.cross(abajo, h.eje)
        for g in np.radians([0, -12, 12, -24, 24]):                # y si no cabe derecho, se entra un poco de lado
            entra = np.cos(g) * abajo + np.sin(g) * lado
            inclina = np.degrees(np.arccos(-entra[2]))
            if inclina > G["inclina_max"]:
                continue
            R = np.column_stack([h.eje, np.cross(entra, h.eje), entra])
            for s, hondo in ((15, 8), (0, 8), (-15, 8), (15, 4), (0, 4)):   # el centro de masa queda en +12
                T = pose(R, h.centro + s * h.eje + hondo * entra)
                if choca_caja(T, holgura):
                    continue
                aire = libre(T, holgura, h, nube, T_cam_base)
                if aire is None:
                    continue
                alto = (h.centro[2] - CAJA["piso_z"]) / 100
                puntaje = 0.30 * h.visto + 0.25 * (1 - inclina / G["inclina_max"]) + 0.25 * min(alto, 1) + 0.10 * min(aire / 20, 1) + 0.10 * (1 - abs(s - 12) / 27) - 0.05 * (hondo < 8)
                salida.append(Agarre(k, T, s, puntaje, None, inclina))
    salida.sort(key=lambda a: -a.puntaje)
    for a in salida:                                               # la cinemática es lo caro: se revisa al final y en orden
        antes = a.T.copy()
        antes[:3, 3] = [a.T[0, 3], a.T[1, 3], CAJA["piso_z"] + CAJA["interior"][2] + 40]
        a.q, alto = cin.resolver(a.T, q0), cin.resolver(antes, q0)
        if a.q is not None and alto is not None:
            yield a
# endregion


def juzgar(a, piezas, cual, holgura):
    """La verdad (solo en el simulador): ¿los dedos bajan sin pegarle a nada y la pieza queda entre ellos?"""
    T = piezas[cual]
    q = (T[:3, 3] - a.T[:3, 3]) @ a.T[:3, :3]                      # la pieza de verdad vista desde la garra
    e = T[:3, 2] @ a.T[:3, :3]
    corte = q + e * (0 - q[0]) / e[0] if abs(e[0]) > 0.5 else q * np.nan
    de_lado, hondo = corte[1], -corte[2]                           # cuánto baja el dedo más allá del eje de la pieza
    if not abs(de_lado) < holgura:
        return "el dedo le cae encima", de_lado
    if not 1 < hondo < 12:
        return "agarra muy arriba o muy abajo", de_lado
    p = aplicar(a.T, volumen(holgura)[:-50])
    for i, V in enumerate(piezas):
        if i != cual and (distancia(p, V[:3, 3], V[:3, 2]) < 0).any():
            return "le pega a una vecina", de_lado
    return "bien", de_lado


if __name__ == "__main__":
    from escaner import Escaner
    from pila import error_real, llenar
    from pose import encontrar

    piezas = llenar(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
    e = Escaner(piezas)
    hs, nube = encontrar(e.captura(), e.T)
    lista = list(proponer(hs, nube, e.T))
    print(f"{len(piezas)} piezas, {len(hs)} con pose, {len({a.pieza for a in lista})} se pueden agarrar de {len(lista)} maneras")
    print("lugar  pieza  puntaje  inclina  agarra en  se ve   qué pasaría")
    for n, a in enumerate(lista[:8]):
        cual = error_real(hs[a.pieza], piezas)[0]
        dicho, lado = juzgar(a, piezas, cual, GARRA["holgura"])
        print(f"{n+1:5d} {cual:6d} {a.puntaje:8.2f} {a.inclina:6.0f}° {a.s:7.0f} mm {100*hs[a.pieza].visto:6.0f} %  {dicho} (de lado {lado:+.2f} mm)")
    malos = sum(juzgar(a, piezas, error_real(hs[a.pieza], piezas)[0], GARRA["holgura"])[0] != "bien" for a in lista)
    print(f"de los {len(lista)}, saldrían mal {malos}")
