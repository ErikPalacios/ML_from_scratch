# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2", "opencv-python-headless>=4.10"]
# ///
"""Lo que ninguna regla nombró: un modelo chico que solo conoce cuellos buenos y marca lo que no se les parece.

Es un PCA: aprende las pocas maneras en que cambia un cuello bueno (nivel, oleaje, giro de la tapa) y trata de
reconstruir cada foto con ellas. Lo que no puede reconstruir es lo raro. Corre con `uv run anomalia.py`.
"""
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from medir import Regla, juzgar, medir, renglon
from simulador import FALLAS, al_azar, fotografiar

ANCHO, ALTO = 48, 144                                    # el recorte del cuello, reducido: 30 mm × 78 mm


# region modelo
def recorte(img, m):
    """El cuello, centrado en la botella y sin el brillo del panel: así solo queda la forma."""
    x = int(round(m["cx"])) - 84
    zona = img[renglon(230):renglon(152), x:x + 168].astype(np.float32) / m["fondo"]
    return cv2.resize(zona, (ANCHO, ALTO), interpolation=cv2.INTER_AREA)


class CuelloBueno:
    def entrenar(self, buenos, componentes=10):
        n = len(buenos) * 2 // 3                         # con dos tercios aprende; con el resto pone el límite
        X = np.stack([b.ravel() for b in buenos])
        self.media = X[:n].mean(0)
        self.ejes = np.linalg.svd(X[:n] - self.media, full_matrices=False)[2][:componentes]
        sobra = np.stack([self.sobrante(b) for b in buenos[n:]])
        # cada punto se compara con lo que ese punto falla en los buenos: la orilla del vidrio siempre falla más
        self.ruido = cv2.GaussianBlur(sobra.max(0), (0, 0), 2) + 0.01
        self.limite = 1.25 * max(self.puntos(b) for b in buenos[n:])
        return self

    def guardar(self, ruta):
        np.savez_compressed(ruta, media=self.media, ejes=self.ejes, ruido=self.ruido, limite=self.limite)

    @classmethod
    def cargar(cls, ruta):
        m = cls()
        m.__dict__ |= {k: v for k, v in np.load(ruta).items()}
        return m

    def sobrante(self, zona):
        d = zona.ravel() - self.media
        r = d - (d @ self.ejes.T) @ self.ejes            # lo que las formas conocidas no explican
        return cv2.GaussianBlur(np.abs(r).reshape(ALTO, ANCHO), (0, 0), 1)

    def puntos(self, zona):
        return float((self.sobrante(zona) / self.ruido).max())

    def raro(self, zona):
        return self.puntos(zona) > self.limite
# endregion


def entrenar(rng, n=240):
    """Con botellas que ya pasaron las reglas. En la planta son las fotos de un turno bueno, revisadas por calidad."""
    buenos = []
    while len(buenos) < n:
        img = fotografiar(al_azar(rng), rng)
        if not juzgar(m := medir(img)):
            buenos.append(recorte(img, m))
    return CuelloBueno().entrenar(buenos)


def de_carpeta(carpeta, salida, regla):
    """En la planta: `uv run anomalia.py fotos/pasa cuello.npz regla.json`"""
    fotos = [cv2.imread(str(p), cv2.IMREAD_GRAYSCALE) for p in sorted(Path(carpeta).glob("*.png"))]
    medidas = [medir(f, regla) for f in fotos]
    buenos = [recorte(f, m) for f, m in zip(fotos, medidas) if not juzgar(m)]
    CuelloBueno().entrenar(buenos).guardar(salida)
    print(f"{len(buenos)} de {len(fotos)} fotos pasaron las reglas y sirvieron para entrenar")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        carpeta, salida, *regla = sys.argv[1:]
        sys.exit(de_carpeta(carpeta, salida, Regla.cargar(regla[0]) if regla else Regla()))
    rng = np.random.default_rng(11)
    modelo = entrenar(rng)
    print(f"aprendió de 160 cuellos buenos y puso el límite con otros 80: {modelo.limite:.2f}\n")
    print("40 botellas de cada una      reglas   modelo   alguna de las dos")
    t = []
    for falla in [None, *FALLAS]:
        r = p = a = 0
        for _ in range(40):
            img = fotografiar(al_azar(rng, falla), rng)
            m = medir(img)
            t0 = time.perf_counter(); q = modelo.raro(recorte(img, m)); t.append(time.perf_counter() - t0)
            j = bool(juzgar(m))
            r, p, a = r + j, p + q, a + (j or q)
        print(f"{falla or 'buena (rechazos de más)':26s} {r:5d}/40 {p:5d}/40 {a:8d}/40")
    print("\n¿qué tan chico lo ve? un punto negro en el cuello, 30 botellas de cada tamaño")
    for radio in (0.1, 0.15, 0.2, 0.3, 0.5):
        n = 0
        for _ in range(30):
            b = al_azar(rng); b.cuerpo = (rng.uniform(-8, 8), rng.uniform(165, 215), radio)
            img = fotografiar(b, rng); n += modelo.raro(recorte(img, medir(img)))
        print(f"  {2 * radio:.1f} mm de ancho: {n:2d}/30")
    print(f"\nel modelo tarda {1000 * np.median(t):.2f} ms por foto")
