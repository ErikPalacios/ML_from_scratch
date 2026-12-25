# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.1", "scipy>=1.14"]
# ///
"""La prueba de repetibilidad (gauge R&R): los mismos diez puntos pintados en el piso, medidos una y otra vez.

Una persona se para tres veces en cada punto, en tres jornadas distintas (de día, de noche, y después de volver a calibrar).
¿Cuánto cambia la medida si nada cambió?
"""
import numpy as np

from fusion import Fusion
from geometria import CFG, Camara, camara_ideal
from patio import Movil, PatioSimulado

PUNTOS = [(-9, 0), (-6, 1.5), (-3, 0), (0, 0.5), (2.6, -6), (2.6, -3), (2.6, 0), (2.6, 3.5), (6, 0), (9.5, -4)]
JORNADAS, VECES, SEGUNDOS, TOLERANCIA = 3, 3, 2.0, 2.0           # la tolerancia: ± un metro, lo que aguanta el aviso


def recalibrada(cam, azar):
    """Cada calibración deja su propio errorcito: unas centésimas de grado."""
    g = np.radians(azar.normal(0, 0.03, 3))
    giro = np.array([[1, -g[2], g[1]], [g[2], 1, -g[0]], [-g[1], g[0], 1]])
    R = np.linalg.qr((giro @ cam.R).T)[0].T
    R *= np.sign(np.sum(R * cam.R, axis=1))[:, None]             # QR puede voltear un eje: se regresa
    return Camara(cam.nombre, cam.K, R, -R @ cam.centro)


def mide(punto, cams, semilla):
    patio, dt = PatioSimulado([Movil("persona", *punto, 0, 0)], semilla=semilla), 1 / CFG["camaras"]["cuadros"]
    fusion, donde = Fusion(cams), []
    for k in range(int(SEGUNDOS / dt)):
        pistas = fusion.paso(patio.leer(k * dt), dt)
        donde += [p.x[:2].copy() for p in pistas[:1]]
    return np.mean(donde[len(donde) // 2:], axis=0)


# region analisis
def analiza(m):
    """m[punto, jornada, vez] → cuánto del cambio es del instrumento (análisis de varianza de dos factores)."""
    P, J, V = m.shape
    de_vez = m.var(axis=2, ddof=1).mean()                        # repetibilidad: mismo punto, misma jornada
    celdas = m.mean(axis=2)
    resto = celdas - celdas.mean(1, keepdims=True) - celdas.mean(0, keepdims=True) + celdas.mean()
    cruzado = max(0, (resto**2).sum() / ((P - 1) * (J - 1)) - de_vez / V)
    de_jornada = max(0, celdas.mean(0).var(ddof=1) - (cruzado + de_vez / V) / P)
    return np.sqrt(de_vez), np.sqrt(de_jornada + cruzado)        # y reproducibilidad: lo que cambia entre jornadas
# endregion


def main():
    azar, m = np.random.default_rng(5), np.zeros((len(PUNTOS), JORNADAS, VECES, 2))
    for j in range(JORNADAS):
        cams = [recalibrada(camara_ideal(i), azar) for i in range(4)]
        for i, p in enumerate(PUNTOS):
            for v in range(VECES):
                m[i, j, v] = mide(p, cams, 1000 * j + 10 * i + v)
    fuera = np.linalg.norm(m - np.array(PUNTOS)[:, None, None, :], axis=-1)
    print(f"{len(PUNTOS)} puntos × {JORNADAS} jornadas × {VECES} veces = {fuera.size} medidas de {SEGUNDOS:.0f} s\n")
    print(f"{'punto':>14}{'se equivoca en promedio':>27}{'lo peor':>12}")
    for p, f in zip(PUNTOS, fuera):
        print(f"{str(p):>14}{f.mean() * 100:>24.0f} cm{f.max() * 100:>9.0f} cm")
    print()
    for eje, k in (("a lo largo", 0), ("a lo ancho", 1)):
        vez, jornada = analiza(m[..., k])
        total = np.hypot(vez, jornada)
        print(f"{eje}: repetibilidad {vez * 100:.1f} cm, reproducibilidad {jornada * 100:.1f} cm → 6σ = {600 * total:.0f} cm, {6 * total / TOLERANCIA:.0%} de la tolerancia")


if __name__ == "__main__":
    main()
