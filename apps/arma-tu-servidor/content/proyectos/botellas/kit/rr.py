# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2", "opencv-python-headless>=4.10"]
# ///
"""¿La medida se repite? Estudio R&R: 10 botellas, 3 montajes, 3 fotos de cada una. Corre con `uv run rr.py`.

En un taller, la R del medio es la persona que mide. Aquí mide la cámara, así que «la persona» es el montaje: se quita
el soporte, se vuelve a poner y se ajusta otra vez. Eso mueve la imagen un poco y cambia la luz.
"""
import cv2
import numpy as np

from medir import Regla, calibrar, medir
from simulador import CFG, Botella, al_azar, fotografiar

MONTAJES = [dict(panel=1.00, baja=0.0, escala=1.0), dict(panel=0.95, baja=1.5, escala=1.0012), dict(panel=0.98, baja=-1.2, escala=0.9991)]


# region rr
def rr(x, tolerancia):
    """x[botella, montaje, repetición]. Análisis de varianza de dos factores; la medida usa 6 desviaciones."""
    b, m, r = x.shape
    total = x.mean()
    MSb = m * r * ((x.mean((1, 2)) - total) ** 2).sum() / (b - 1)
    MSm = b * r * ((x.mean((0, 2)) - total) ** 2).sum() / (m - 1)
    celdas = x.mean(2)
    MSbm = r * ((celdas - x.mean((1, 2))[:, None] - x.mean((0, 2))[None] + total) ** 2).sum() / ((b - 1) * (m - 1))
    MSe = ((x - celdas[..., None]) ** 2).sum() / (b * m * (r - 1))
    repite = MSe                                                     # la misma botella, el mismo montaje
    reproduce = max(0, (MSm - MSbm) / (b * r)) + max(0, (MSbm - MSe) / r)     # la misma botella, otro montaje
    piezas = max(0, (MSb - MSbm) / (m * r))
    s = np.sqrt([repite, reproduce, repite + reproduce, piezas])
    return dict(repite=s[0], reproduce=s[1], rr=s[2], piezas=s[3], por_tolerancia=100 * 6 * s[2] / tolerancia)
# endregion


def pasar(b, rng, mo):
    """Una foto de la botella b con la cámara puesta como en ese montaje."""
    img = fotografiar(b, rng, x_mm=rng.normal(0, 0.6), panel=mo["panel"])
    salta = rng.normal(0, 0.15)                                      # pixeles que brinca la botella sobre la banda, supuesto
    A = np.float32([[mo["escala"], 0, 0], [0, mo["escala"], mo["baja"] + salta]])
    return cv2.warpAffine(img, A, img.shape[::-1], flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def estudio(rng, patron):
    datos = {k: np.zeros((10, 3, 3)) for k in ("nivel_mm", "tapa_alto_mm", "tapa_giro_grados", "etiqueta_base_mm")}
    # la botella patrón se fotografía una vez por montaje, y de ahí sale la regla
    reglas = [calibrar(pasar(Botella(), rng, mo)) if patron else Regla() for mo in MONTAJES]
    for i, nivel in enumerate(np.linspace(153, 162, 10)):            # las piezas cubren toda la tolerancia, no solo lo normal
        b = al_azar(rng)
        b.nivel = nivel
        for j, mo in enumerate(MONTAJES):
            for k in range(3):
                b.oleaje = rng.normal(0, 1.0)                        # cada pasada, el líquido viene distinto
                m = medir(pasar(b, rng, mo), reglas[j])
                for c in datos:
                    datos[c][i, j, k] = m[c]
    return datos


if __name__ == "__main__":
    lim = CFG["limites"]
    tol = dict(nivel_mm=np.ptp(lim["nivel_mm"]), tapa_alto_mm=np.ptp(lim["tapa_alto_mm"]), tapa_giro_grados=2 * lim["tapa_giro_grados"], etiqueta_base_mm=np.ptp(lim["etiqueta_base_mm"]))
    for patron, titulo in ((False, "con la regla del primer día"), (True, "calibrando con la botella patrón después de cada montaje")):
        print(f"{titulo}\n  medida              repite   reproduce   R&R (σ)   tolerancia   R&R / tolerancia")
        for c, x in estudio(np.random.default_rng(7), patron).items():
            r = rr(x, tol[c])
            fallo = "bien" if r["por_tolerancia"] < 10 else "depende" if r["por_tolerancia"] <= 30 else "no sirve"
            print(f"  {c:18s} {r['repite']:7.3f} {r['reproduce']:11.3f} {r['rr']:9.3f} {tol[c]:12.1f} {r['por_tolerancia']:16.1f} %  {fallo}")
