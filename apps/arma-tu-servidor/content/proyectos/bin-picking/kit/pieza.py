"""La pieza, la caja y las cuentas de poses que comparten todos los demás archivos (milímetros)."""
import tomllib
from pathlib import Path

import numpy as np

CFG = tomllib.loads((Path(__file__).parent / "celda.toml").read_text())
P, CAJA, CAM, GARRA = CFG["pieza"], CFG["caja"], CFG["camara"], CFG["garra"]
# La pieza como dos cilindros sobre su eje Z: (radio, desde, hasta). El origen es el centro del cuerpo delgado.
TRAMOS = [(P["r_cuerpo"], -P["l_cuerpo"] / 2, P["l_cuerpo"] / 2),
          (P["r_cabeza"], P["l_cuerpo"] / 2, P["l_cuerpo"] / 2 + P["l_cabeza"])]
MASA = sum(np.pi * r * r * (b - a) for r, a, b in TRAMOS) / 1000 * P["densidad"]  # gramos
CENTRO_MASA = sum(r * r * (b - a) * (a + b) / 2 for r, a, b in TRAMOS) / sum(r * r * (b - a) for r, a, b in TRAMOS)


# region poses
def pose(R, t):
    """Una matriz de 4 × 4: gira con R y luego mueve con t. T_a_b lleva puntos del marco b al marco a."""
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R, t
    return T


def inversa(T):
    return pose(T[:3, :3].T, -T[:3, :3].T @ T[:3, 3])


def aplicar(T, puntos):
    return puntos @ T[:3, :3].T + T[:3, 3]


def de_rotvec(r):
    """Vector de rotación → matriz: la dirección es el eje y el largo es el ángulo en radianes (así habla el robot)."""
    r = np.asarray(r, float)
    a = np.linalg.norm(r)
    if a < 1e-12:
        return np.eye(3)
    x, y, z = r / a
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def a_rotvec(R):
    a = np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))
    if a < 1e-9:
        return np.zeros(3)
    if np.pi - a < 1e-5:  # media vuelta: el eje sale de la parte simétrica
        B = (R + np.eye(3)) / 2
        eje = B[:, np.argmax(np.diag(B))]
        return np.pi * eje / np.linalg.norm(eje)
    return a / (2 * np.sin(a)) * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
# endregion


def marco_de_eje(eje, guia=(0, 0, 1)):
    """Un marco cuyo Z es el eje de la pieza y cuyo X apunta lo más posible hacia la guía (arriba)."""
    z = np.asarray(eje, float) / np.linalg.norm(eje)
    x = np.asarray(guia, float) - np.dot(guia, z) * z
    if np.linalg.norm(x) < 1e-6:
        x = np.array([1.0, 0, 0]) - z[0] * z
    x /= np.linalg.norm(x)
    return np.column_stack([x, np.cross(z, x), z])


# region distancia
def distancia(puntos, centro, eje):
    """Distancia con signo de cada punto a la superficie de la pieza (negativa adentro).

    La pieza es un sólido de revolución: basta saber s (avance sobre el eje) y r (distancia al eje) y mirar
    el perfil, que son dos rectángulos. Es lo que hace rápido el ajuste: no hace falta una malla.
    """
    eje = eje / np.linalg.norm(eje)
    q = puntos - centro
    s = q @ eje
    r = np.linalg.norm(q - s[:, None] * eje, axis=1)
    mejor = np.full(len(q), np.inf)
    for radio, a, b in TRAMOS:
        dr, ds = r - radio, np.abs(s - (a + b) / 2) - (b - a) / 2
        fuera = np.hypot(np.maximum(dr, 0), np.maximum(ds, 0))
        mejor = np.minimum(mejor, fuera + np.minimum(np.maximum(dr, ds), 0))
    return mejor
# endregion


def camara_en_base(altura=None):
    """Dónde está la cámara de verdad: mirando a plomo al centro de la caja. X de la imagen = Y del robot."""
    h = CAM["altura"] if altura is None else altura
    R = np.column_stack([[0, 1, 0], [1, 0, 0], [0, 0, -1]]).astype(float)
    return pose(R, [CAJA["centro"][0], CAJA["centro"][1], CAJA["piso_z"] + h])


# region lente
def lente_ideal():
    """Dónde cae cada punto en la foto (fx, cx, fy, cy en pixeles) si el lente fuera perfecto y estuviera centrado."""
    (an, al), t = CAM["px"], np.tan(np.radians(np.array(CAM["fov"]) / 2))
    return an / 2 / t[0], an / 2, al / 2 / t[1], al / 2


def medir_lente(nube):
    """El lente de verdad, sacado de la propia nube: cada pixel con dato dice hacia dónde miraba su rayo."""
    j, i = np.nonzero(np.isfinite(nube[..., 2]))
    p, salida = nube[j, i], []
    for pixel, rayo in ((i + 0.5, p[:, 0] / p[:, 2]), (j + 0.5, p[:, 1] / p[:, 2])):
        f, c = np.polyfit(rayo, pixel, 1)
        if np.percentile(np.abs(f * rayo + c - pixel), 95) > 1.5:
            raise ValueError("los rayos de la nube no forman una cámara: revisa que venga organizada y sin girar")
        salida += [float(f), float(c)]
    return tuple(salida)


def a_pixel(p):
    """De un punto en el marco de la cámara a su columna y su renglón, con decimales."""
    fx, cx, fy, cy = CAM.get("lente") or lente_ideal()
    return p[:, 0] / p[:, 2] * fx + cx, p[:, 1] / p[:, 2] * fy + cy
# endregion


def dentro_de_caja(puntos, margen=0.0):
    (cx, cy), (lx, ly, _) = CAJA["centro"], CAJA["interior"]
    return (np.abs(puntos[..., 0] - cx) < lx / 2 - margen) & (np.abs(puntos[..., 1] - cy) < ly / 2 - margen)
