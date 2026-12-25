# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy", "mujoco"]
# ///
"""El perno maestro: un perno igual a los demás, atornillado a la mesa, que sale en todas las fotos.

Como nunca se mueve, si aparece corrido la que se movió fue la cámara. Se mide aparte, en su propia ventana,
porque `separar()` tira todo lo que está afuera de la caja.
"""
import numpy as np

from pieza import CFG, aplicar, camara_en_base, de_rotvec, distancia, marco_de_eje, pose
from pose import ajustar

M = CFG["maestro"]
CENTRO, EJE = np.array(M["centro"]), np.array(M["eje"])
FIJO = pose(marco_de_eje(EJE), CENTRO)       # así lo pone el simulador sobre la mesa


# region medir
def medir(nube):
    """El centro del perno maestro en la base del robot, o None si no se ve completo."""
    q = nube[np.isfinite(nube[..., 2])]
    q = q[np.linalg.norm(q - CENTRO, axis=1) < 95]
    q = q[np.abs(distancia(q, CENTRO, EJE)) < 20]              # aguanta que se haya corrido hasta 2 cm
    if len(q) < CFG["decision"]["min_puntos"]:
        return None
    centro, _, r = ajustar(q[np.linspace(0, len(q) - 1, min(len(q), 400)).astype(int)], CENTRO, EJE, 20)
    return centro if np.median(np.abs(r)) < CFG["decision"]["max_residuo"] else None


def corrido(nube, referencia):
    """Cuántos milímetros se movió desde que se calibró. Si no se ve, cuenta como corrido: algo lo tapa."""
    aqui = medir(nube)
    return float("inf") if aqui is None else float(np.linalg.norm(aqui - referencia))


def donde(escaner, T_base_cam):
    """La referencia: se anota una sola vez, recién calibrada la cámara y ya pasada la prueba del toque."""
    fotos = [medir(aplicar(T_base_cam, escaner.captura())) for _ in range(5)]
    if any(f is None for f in fotos):
        raise SystemExit("no se ve el perno maestro: revisa su lugar en celda.toml y que nada lo tape")
    return np.mean(fotos, axis=0)
# endregion


if __name__ == "__main__":
    from escaner import Escaner

    cree = camara_en_base()                                     # lo que dice la calibración
    referencia = medir(aplicar(cree, Escaner([], fijas=[FIJO]).captura()))
    print("lo que se movió la cámara   dónde cae la punta   el perno maestro dice")
    eje = np.array([0.6, 0.8, 0.0])                             # el golpe la gira de lado, no alrededor de su lente
    for mm, grados in ((0.0, 0.0), (0.5, 0.0), (1.0, 0.0), (0.0, 0.02), (0.0, 0.05), (0.0, 0.3)):
        golpe = pose(de_rotvec(np.radians(grados) * eje), mm * eje)
        e = Escaner([], T_base_cam=cree @ golpe, semilla=7, fijas=[FIJO])
        d = corrido(aplicar(cree, e.captura()), referencia)
        punta = np.array([CFG["caja"]["centro"][0], 0.0, CFG["caja"]["piso_z"] + 40])
        falla = np.linalg.norm(aplicar(cree @ np.linalg.inv(cree @ golpe), punta[None])[0] - punta)
        print(f"{mm:8.1f} mm {grados:5.2f}°{falla:20.2f} mm{d:18.2f} mm   {'se avisa y se para' if d > M['corrido_max'] else 'sigue'}")
