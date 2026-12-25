# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pyyaml"]
# ///
"""Gauge R&R de la estación: ¿lo que mide cambia por el defecto o cambia por el que mide?
Diez picaduras patrón, tres montajes (alguien quita la placa, limpia y la vuelve a poner) y tres pasadas en cada uno."""
import numpy as np

from correccion import Parejo, leer_par
from fisica import geometria
from simulador import CamaraSimulada

PIXEL, DIAMETROS = geometria()["pixel"], np.linspace(0.8, 2.6, 10)          # mm


# region medir
def diametro(par, x_mm):
    """El diámetro que tendría un círculo con la misma «sombra» que la picadura en campo claro."""
    c = int(x_mm / PIXEL); zona = par[0][:, max(c - 24, 0):c + 24]
    sombra = np.clip(1 - zona / np.median(zona), 0, None)
    sombra[sombra < 0.12] = 0                                              # lo que es puro grano no cuenta
    return 2 * np.sqrt(sombra.sum() / 0.75 * PIXEL**2 / np.pi)
# endregion


# region varianzas
def anova(m):
    """m[pieza, montaje, pasada] → desviaciones de repetición, de montaje y de pieza, con el ANOVA cruzado de siempre."""
    p, o, r = m.shape; g = m.mean()
    ms_p = o * r * ((m.mean((1, 2)) - g) ** 2).sum() / (p - 1)
    ms_o = p * r * ((m.mean((0, 2)) - g) ** 2).sum() / (o - 1)
    celda = m.mean(2)
    ms_po = r * ((celda - m.mean((1, 2))[:, None] - m.mean((0, 2))[None] + g) ** 2).sum() / ((p - 1) * (o - 1))
    ms_e = ((m - celda[:, :, None]) ** 2).sum() / (p * o * (r - 1))
    cruce = max(0, (ms_po - ms_e) / r)
    montaje = max(0, (ms_o - ms_po) / (p * r)) + cruce
    return np.sqrt([ms_e, montaje, max(0, (ms_p - ms_po) / (o * r))])
# endregion


def estudio(calibra=True):
    medidas = np.zeros((10, 3, 3))
    for montaje in range(3):
        rng = np.random.default_rng(50 + montaje)
        luz, corrida = 1 + 0.04 * rng.standard_normal(), rng.uniform(-0.6, 0.6)       # la lámpara cambió y la placa quedó corrida
        parejo = Parejo(CamaraSimulada(semilla=montaje, blanco=True, luz_cansada=luz if calibra else 1.0), bloques=10)
        for pasada in range(3):
            placa = [dict(tipo="picadura", y=20, x=8 + 16 * i + corrida, largo=d, ancho=d, angulo=0) for i, d in enumerate(DIAMETROS)]
            par = parejo(*leer_par(CamaraSimulada(placa, semilla=100 + montaje * 10 + pasada, luz_cansada=luz)))
            medidas[:, montaje, pasada] = [diametro(par, 8 + 16 * i + corrida) for i in range(10)]
    return medidas


if __name__ == "__main__":
    m = estudio(); repite, monta, pieza = anova(m)
    print("  real   medido (promedio de 9)")
    for d, v in zip(DIAMETROS, m.mean((1, 2))):
        print(f"  {d:.1f}    {v:.2f} mm")
    rr, total = np.hypot(repite, monta), np.sqrt(repite**2 + monta**2 + pieza**2)
    print(f"\nrepetición  {repite:.4f} mm\nmontaje     {monta:.4f} mm\nR&R         {rr:.4f} mm = {rr / total:.1%} de la variación total (menos de 10 % es bueno)")
