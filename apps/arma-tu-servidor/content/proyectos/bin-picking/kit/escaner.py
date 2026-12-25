# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "mujoco"]
# ///
"""El escáner simulado: traza los rayos de la cámara y del proyector sobre la pila, con brillo y rebotes de metal.

Tiene la misma interfaz que escaner_real.py: `captura()` devuelve la nube organizada (alto, ancho, 3) en milímetros,
en el marco de la cámara, con NaN donde no hubo dato. Lo demás del programa no sabe cuál de los dos está usando.
"""
import sys
import time

import numpy as np

import luz
from pieza import CAJA, CAM, TRAMOS, camara_en_base, dentro_de_caja, inversa

EXPOSICIONES = (1.0, 5.0, 25.0)  # HDR: tres tomas, para no quemar lo brillante ni perder lo oscuro
RUIDO = 0.0047                   # de cada foto, con 1.0 = pixel lleno


def _cilindro(o, d, r, a, b):
    """Rayo contra cilindro sobre Z, de a hasta b: distancia y normal (inf si no toca)."""
    A, B, C = (d[:, :2] ** 2).sum(1) + 1e-12, (o[:, :2] * d[:, :2]).sum(1), (o[:, :2] ** 2).sum(1) - r * r
    raiz = np.sqrt(np.maximum(B * B - A * C, 0))
    t = np.where(B * B > A * C, (-B - raiz) / A, np.inf)
    z = o[:, 2] + np.where(np.isfinite(t), t, 0) * d[:, 2]
    t = np.where((z > a) & (z < b) & (t > 1e-3), t, np.inf)
    n = np.zeros_like(d)
    q = o + np.where(np.isfinite(t), t, 0)[:, None] * d
    n[:, :2] = q[:, :2] / r
    for cara, s in ((a, -1.0), (b, 1.0)):
        with np.errstate(divide="ignore", invalid="ignore"):
            tc = (cara - o[:, 2]) / d[:, 2]
        q = o[:, :2] + np.nan_to_num(tc, posinf=0, neginf=0)[:, None] * d[:, :2]
        toca = (tc > 1e-3) & (tc < t) & ((q**2).sum(1) < r * r) & (d[:, 2] * s < 0)
        t[toca], n[toca] = tc[toca], [0, 0, s]
    return t, n


def trazar(o, d, piezas):
    """El primer choque de cada rayo con las piezas o la caja (marco de la base): distancia, normal y qué tocó."""
    t, n, quien = np.full(len(o), np.inf), np.zeros_like(d), np.full(len(o), -1)
    (cx, cy), (lx, ly, lz), z0 = CAJA["centro"], CAJA["interior"], CAJA["piso_z"]
    for eje, plano, s in ((2, z0, 1.0), (0, cx - lx / 2, 1.0), (0, cx + lx / 2, -1.0), (1, cy - ly / 2, 1.0), (1, cy + ly / 2, -1.0)):
        with np.errstate(divide="ignore", invalid="ignore"):
            tp = (plano - o[:, eje]) / d[:, eje]
        q = o + np.where(np.isfinite(tp), tp, 0)[:, None] * d
        ok = (tp > 1e-3) & (tp < t) & (d[:, eje] * s < 0) & dentro_de_caja(q, -0.01) & (q[:, 2] > z0 - 0.01) & (q[:, 2] < z0 + lz)
        t[ok], n[ok] = tp[ok], np.eye(3)[eje] * s
    for i, T in enumerate(piezas):
        w = T[:3, 3] + 8 * T[:3, 2] - o                       # solo se revisan los rayos que pasan cerca de la pieza
        av = np.einsum("ij,ij->i", w, d)
        cerca = np.flatnonzero((np.einsum("ij,ij->i", w, w) - av**2 < 59**2) & (av > -59))
        if not len(cerca):
            continue
        ol, dl = (o[cerca] - T[:3, 3]) @ T[:3, :3], d[cerca] @ T[:3, :3]
        for r, a, b in TRAMOS:
            tp, np_ = _cilindro(ol, dl, r, a, b)
            m = tp < t[cerca]
            j = cerca[m]
            t[j], n[j], quien[j] = tp[m], np_[m] @ T[:3, :3].T, i
    return t, n, quien


class Escaner:
    def __init__(self, piezas, brillo=0.4, T_base_cam=None, semilla=0, fijas=()):
        self.fijas = list(fijas)                                 # lo que siempre está en la mesa, como el perno maestro
        self.piezas, self.brillo, self.azar = piezas, brillo, np.random.default_rng(semilla)
        self.T = camara_en_base() if T_base_cam is None else T_base_cam
        an, al = CAM["px"]
        x = (np.arange(an) + 0.5 - an / 2) / (an / 2) * np.tan(np.radians(CAM["fov"][0] / 2))
        y = (np.arange(al) + 0.5 - al / 2) / (al / 2) * np.tan(np.radians(CAM["fov"][1] / 2))
        self.rayos = np.dstack([*np.meshgrid(x, y), np.ones((al, an))])
        self.proy = luz.proyector()

    # region rebote
    def _iluminar(self, p, n, hacia, quien):
        """Qué columna del proyector le da a cada punto y con qué fuerza lo ve quien mira en la dirección `hacia`."""
        foco = self.T[:3, :3] @ self.proy[0] + self.T[:3, 3]
        w = foco - p
        dist = np.linalg.norm(w, axis=1)
        w /= dist[:, None]
        t, _, _ = trazar(p + n * 0.05, w, [*self.piezas, *self.fijas])           # ¿algo le tapa el proyector? entonces está en sombra
        metal = np.where(quien >= 0, self.brillo, 0.0)           # el plástico de la caja es mate
        medio = w + hacia
        medio /= np.linalg.norm(medio, axis=1)[:, None]
        m = 10 + 400 * metal**2                                  # más pulido: el destello es más angosto y más fuerte
        destello = metal * (m + 2) / 25 * np.clip(np.einsum("ij,ij->i", n, medio), 0, 1) ** m
        mate = np.where(quien >= 0, 0.5 * (1 - 0.85 * metal), 0.10)
        fuerza = (mate * np.clip(np.einsum("ij,ij->i", n, w), 0, 1) + destello) * (CAM["altura"] / dist) ** 2 * (t > dist)
        return luz.columna(aplicar_inv(self.T, p), self.proy), fuerza

    def captura(self):
        """Todas las fotos de una captura, con HDR, y la nube que sale de ellas."""
        al, an, _ = self.rayos.shape
        d = (self.rayos / np.linalg.norm(self.rayos, axis=2)[..., None]).reshape(-1, 3) @ self.T[:3, :3].T
        o = np.broadcast_to(self.T[:3, 3], d.shape)
        t, n, quien = trazar(o, d, [*self.piezas, *self.fijas])
        ve = np.isfinite(t)
        p = o + np.where(ve, t, 0)[:, None] * d
        u1, f1 = self._iluminar(p, n, -d, quien)
        # el rebote: en el metal, la cámara también ve reflejado el punto vecino, con las franjas de ese otro lugar
        r = d - 2 * np.einsum("ij,ij->i", d, n)[:, None] * n
        t2, n2, q2 = trazar(p + n * 0.05, r, [*self.piezas, *self.fijas])
        hay = ve & np.isfinite(t2) & (quien >= 0)
        p2 = p + np.where(hay, t2, 0)[:, None] * r
        u2, f2 = self._iluminar(p2, n2, -r, q2)
        f2 = f2 * hay * 0.55 * self.brillo
        borra = (0.02 + 0.25 * (1 - self.brillo)) * np.where(hay, t2, 0) / 0.9   # el metal mate revuelve lo que refleja
        self.verdad, self.quien = np.where(ve[:, None], p, np.nan), np.where(ve, quien, -2)
        fotos = []
        for _, patron, periodo in luz.patrones():
            contraste = np.exp(-2 * (np.pi * borra / periodo) ** 2)              # y las franjas finas se borran primero
            fotos.append(ve * (f1 * patron(u1) + f2 * (0.5 + contraste * (patron(u2) - 0.5)) + 0.004))
        I = np.stack(fotos)
        salida, listo = np.zeros_like(I), np.zeros(an * al, bool)
        for e in sorted(EXPOSICIONES, reverse=True):             # se queda la toma más larga que no se quemó
            foto = np.clip(I * e + self.azar.normal(0, RUIDO, I.shape), 0, 1)
            usa = ~listo & (foto.max(0) < 0.98)
            salida[:, usa] = foto[:, usa]
            listo |= usa
        self.quemado = float((~listo & ve).sum() / ve.sum())
        u, _ = luz.decodificar(salida.reshape(len(I), al, an))
        nube = luz.triangular(u, self.rayos, self.proy)
        fuera = (nube[..., 2] < 700) | (nube[..., 2] > CAM["altura"] + 40)       # más cerca o más lejos no puede haber nada
        nube[fuera] = np.nan
        return nube
    # endregion


def aplicar_inv(T, p):
    return (p - T[:3, 3]) @ T[:3, :3]


def medir(brillo, piezas):
    e = Escaner(piezas, brillo)
    t0 = time.time()
    nube = e.captura()
    err = nube[..., 2].ravel() - aplicar_inv(e.T, e.verdad)[:, 2]
    en = e.quien >= 0
    con = en & np.isfinite(err)
    b = np.abs(err[con])
    return f"{brillo:6.2f} {100*con.sum()/en.sum():9.1f} % {np.median(b):9.2f} mm {100*(b>1).mean():9.1f} % {100*(b>5).mean():8.1f} % {100*e.quemado:8.2f} %  {time.time()-t0:5.1f} s"


if __name__ == "__main__":
    from pila import llenar

    pila = llenar(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
    print("brillo  con dato     error típico   más de 1 mm  más de 5 mm  quemado   cuenta")
    for b in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        print(medir(b, pila))
