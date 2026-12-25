# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "mujoco"]
# ///
"""De la nube de puntos a las piezas: separar las de arriba y encontrar la pose de cada una."""
import sys
from dataclasses import dataclass

import numpy as np

from pieza import CAM, CFG, P, TRAMOS, a_pixel, aplicar, distancia, inversa, marco_de_eje, pose
from separar import separar

D = CFG["decision"]


def pose_de(centro, eje):
    return pose(marco_de_eje(eje), centro)


@dataclass(eq=False)
class Hallazgo:
    centro: np.ndarray   # centro del cuerpo delgado, en la base del robot
    eje: np.ndarray      # de la punta hacia la cabeza
    residuo: float       # mm, mediana de lo que se aparta la nube del modelo
    parecido: float      # −1 a 1: qué tanto coincide la foto con el modelo puesto ahí
    visto: float         # 0 a 1: qué parte de la cara de arriba no está tapada
    ventaja: float       # cuánto mejor queda así que volteada: dice si la cabeza está del lado correcto
    puntos: int


# region icp
def ajustar(q, centro, eje, vueltas=12):
    """Mueve el modelo hasta que su superficie pase por los puntos (ICP contra la forma exacta, no contra otra nube).

    Son 5 incógnitas y no 6: la pieza se ve igual al girarla sobre su propio eje. Los puntos lejanos casi no pesan.
    """
    x, amortigua = np.zeros(5), 1e-2
    base = marco_de_eje(eje)
    def error(x):
        e = base[:, 2] + x[3] * base[:, 0] + x[4] * base[:, 1]
        return distancia(q, centro + x[:3], e)
    r = error(x)
    for _ in range(vueltas):
        w = 1 / (1 + (r / 1.0) ** 2)                        # peso de Cauchy: un rebote a 10 mm no jala el modelo
        J = np.empty((len(q), 5))
        for k, h in enumerate((0.05, 0.05, 0.05, 1e-3, 1e-3)):
            dx = np.zeros(5)
            dx[k] = h
            J[:, k] = (error(x + dx) - r) / h
        H = (J * w[:, None]).T @ J
        paso = np.linalg.solve(H + amortigua * np.diag(np.diag(H) + 1e-9), -(J * w[:, None]).T @ r)
        nuevo = error(x + paso)
        if (np.log1p(nuevo**2)).sum() < (np.log1p(r**2)).sum():
            x, r, amortigua = x + paso, nuevo, amortigua * 0.3
            if np.abs(paso[:3]).max() < 0.005:
                break
        else:
            amortigua *= 10
    e = base[:, 2] + x[3] * base[:, 0] + x[4] * base[:, 1]
    return centro + x[:3], e / np.linalg.norm(e), r
# endregion


# region verificar
def _muestra():
    """Puntos repartidos sobre la superficie de la pieza, con su normal: el modelo que se compara contra la foto."""
    p, n = [], []
    for r, a, b in TRAMOS:
        for s in np.arange(a + 2, b, 4.0):
            for g in np.arange(0, 2 * np.pi, 4.0 / r):
                p.append([r * np.cos(g), r * np.sin(g), s])
                n.append([np.cos(g), np.sin(g), 0])
    return np.array(p), np.array(n)


MP, MN = _muestra()


def verificar(z_cam, T_cam):
    """¿Qué tanto se parece la foto a lo que se vería si la pieza estuviera ahí? De −1 a 1, y cuánto se alcanza a ver.

    Coincide: la nube está donde el modelo dice. Contradice: la nube está más lejos, o sea, se ve a través de la
    pieza, y eso es imposible. Más cerca no cuenta: ahí hay otra pieza encima que la tapa.
    """
    p, n = aplicar(T_cam, MP), MN @ T_cam[:3, :3].T
    p = p[np.einsum("ij,ij->i", n, p) < -0.35 * np.linalg.norm(p, axis=1)]
    (an, al), (i, j) = CAM["px"], a_pixel(p)
    i, j = np.clip(i.astype(int), 0, an - 1), np.clip(j.astype(int), 0, al - 1)
    dz = z_cam[j, i] - p[:, 2]
    si, no = (np.abs(dz) < 2.0).sum(), (dz > 4.0).sum()
    return (si - no) / max(si + no, 1), si / max(len(p), 1)
# endregion


# region encontrar
def encontrar(nube_cam, T_base_cam):
    """Todas las piezas que se ven bien, ya en el marco de la base del robot."""
    nube, z_cam, a_cam = aplicar(T_base_cam, nube_cam), nube_cam[..., 2], inversa(T_base_cam)
    ojo, todos = T_base_cam[:3, 3], nube.reshape(-1, 3)
    todos = todos[np.isfinite(todos[:, 2])]
    etiquetas, grupos = separar(nube)
    salida = []
    for g in grupos:
        q = nube[etiquetas == g]
        cuantos = len(q)
        q = q[np.linspace(0, cuantos - 1, min(cuantos, 250)).astype(int)]
        medio = q.mean(0)
        _, _, V = np.linalg.svd(q - medio, full_matrices=False)      # PCA: hacia dónde se estira más el grupo
        hacia = (medio - ojo) / np.linalg.norm(medio - ojo)
        c, e, _ = ajustar(q, medio + hacia * P["r_cuerpo"] * 0.8, V[0])
        if np.dot(c - medio, hacia) < 0:                              # el centro no puede quedar del lado de la cámara
            continue
        # PCA no sabe de qué lado está la cabeza ni si se ve la pieza completa: se prueba todo y la foto decide
        pruebas = []
        for s in (1, -1):
            for corre in range(-45, 46, 5):
                T = pose_de(c + corre * e, s * e)
                pruebas.append((verificar(z_cam, a_cam @ T)[0], T))
        _, T = max(pruebas, key=lambda k: k[0])
        cerca = todos[np.linalg.norm(todos - T[:3, 3] - 8 * T[:3, 2], axis=1) < 65]
        suyos = cerca[np.abs(distancia(cerca, T[:3, 3], T[:3, 2])) < 5]
        if len(suyos) < D["min_puntos"]:
            continue
        c, e, r = ajustar(suyos[np.linspace(0, len(suyos) - 1, min(len(suyos), 400)).astype(int)], T[:3, 3], T[:3, 2])
        parecido, visto = verificar(z_cam, a_cam @ pose_de(c, e))
        volteada = max(verificar(z_cam, a_cam @ pose_de(c + k * e, -e))[0] for k in range(-20, 21, 5))
        h = Hallazgo(c, e, float(np.median(np.abs(r))), parecido, visto, parecido - volteada, len(suyos))
        if h.residuo < D["max_residuo"] and parecido > D["min_parecido"] and visto > D["min_visto"] and h.ventaja > D["min_ventaja"]:
            repetida = [k for k in salida if np.linalg.norm(k.centro - c) < 15]
            if not repetida:
                salida.append(h)
            elif repetida[0].parecido < parecido:
                salida[salida.index(repetida[0])] = h
    return salida, nube
# endregion


if __name__ == "__main__":
    import time

    from escaner import Escaner
    from pila import error_real, llenar

    n, brillo = int(sys.argv[1]) if len(sys.argv) > 1 else 60, float(sys.argv[2]) if len(sys.argv) > 2 else 0.4
    piezas = llenar(n)
    e = Escaner(piezas, brillo)
    nube = e.captura()
    t0 = time.time()
    hs, _ = encontrar(nube, e.T)
    dt = time.time() - t0
    print(f"{n} piezas en la caja, brillo {brillo}: {len(hs)} con pose confiable en {dt:.2f} s")
    print(" pieza  puntos  residuo  de lado  a lo largo  giro   cabeza")
    todo = [error_real(h, piezas) for h in hs]
    for h, (i, lado, largo, giro, cab) in sorted(zip(hs, todo), key=lambda k: -k[0].puntos)[:10]:
        print(f"{i:6d} {h.puntos:7d} {h.residuo:6.2f} mm {lado:5.2f} mm {largo:8.2f} mm {giro:5.2f}°  {'bien' if cab else 'AL REVÉS'}")
    L = np.array([[a[1], abs(a[2]), a[3], a[4]] for a in todo])
    print(f"todas: de lado {np.median(L[:,0]):.2f} mm (95 %: {np.percentile(L[:,0],95):.2f}), a lo largo {np.median(L[:,1]):.2f} mm (95 %: {np.percentile(L[:,1],95):.2f}), giro {np.median(L[:,2]):.2f}°, cabeza bien en {100*L[:,3].mean():.0f} %")
