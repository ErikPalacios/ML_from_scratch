"""Del bloque crudo a dos imágenes parejas: separa los dos campos, halla la lámina y le quita a la imagen lo que es de la lámpara y del lente."""
import numpy as np

NEGRO = 2.0          # lo que marca la cámara a oscuras (se mide con la tapa puesta)
MARGEN = 2           # píxeles que se dejan fuera junto a la orilla: ahí se mezclan lámina y rodillo


# region separar
def separar(bloque, primer_pulso):
    """Pares = campo claro, nones = campo oscuro. Y se comprueba renglón por renglón: el claro siempre es el más claro de los dos.
    Devuelve (claro, oscuro, bien); «bien» dice en qué renglones la cuenta va derecha."""
    a, b = bloque[0::2], bloque[1::2]
    if primer_pulso % 2:
        a, b = b, a
    return a, b, a[:, ::8].mean(1) > b[:, ::8].mean(1)
# endregion


def leer_par(camara, lineas=512):
    """Para la puesta en marcha: el siguiente bloque completo, ya separado. Espera si la lámina está parada y tira los bloques revueltos."""
    while True:
        if (dato := camara.leer(lineas)) is None:
            continue
        claro, oscuro, bien = separar(*dato)
        if bien.all() or not bien.any():
            return (claro, oscuro) if bien.all() else (oscuro, claro)


# region orillas
def orillas(claro):
    """Dónde empieza y dónde acaba la lámina en este bloque. Afuera solo está el rodillo, que es oscuro. None: no hay lámina."""
    columnas = np.convolve(claro.mean(0) - NEGRO, np.ones(5) / 5, "same")
    hay = np.flatnonzero(columnas > np.percentile(columnas, 90) / 2)
    if len(hay) < 64 or columnas.max() < 20:
        return None
    izq, der = int(hay[0]), int(hay[-1]) + 1
    return (izq + MARGEN if izq > 3 else 0), (der - MARGEN if der < claro.shape[1] - 3 else claro.shape[1])
# endregion


# region plano
class Parejo:
    """Corrección de campo plano: cada píxel se compara contra lo que él mismo vio en una placa blanca pareja."""

    def __init__(self, camara_blanca, bloques=40, lineas=512):
        suma = np.zeros((2, camara_blanca.px))
        for _ in range(bloques):
            claro, oscuro = leer_par(camara_blanca, lineas)
            suma += claro.mean(0), oscuro.mean(0)
        self.ganancia = (1 / (suma / bloques - NEGRO)).astype(np.float32)        # una por píxel y por campo
        if not np.isfinite(self.ganancia).all():
            raise ValueError("hay píxeles sin luz en la placa blanca: revisa la lámpara antes de seguir")
        self.normal = self.brillo = None                                        # el brillo de la lámina buena, el primer día

    def __call__(self, claro, oscuro, izq=0, der=None):
        zona = slice(izq, der)
        par = np.stack([(z[:, zona] - np.float32(NEGRO)) * g[zona] for z, g in zip((claro, oscuro), self.ganancia)])
        if self.normal is None:
            return par
        # la lámpara envejece: se sigue su brillo DESPACIO (unos 20 bloques) y con tope, para no borrar una mancha ancha
        ahora = np.median(par[:, ::4, ::4], (1, 2)) / self.normal
        self.brillo = ahora if self.brillo is None else self.brillo + 0.05 * (ahora - self.brillo)
        return par / np.clip(self.brillo, 0.6, 1.2)[:, None, None].astype(np.float32)
# endregion


def desparejo(imagen):
    """Qué tanto cambia el brillo de un lado a otro: (máximo − mínimo) / promedio, por columnas suavizadas."""
    columnas = np.convolve(imagen.mean(0), np.ones(32) / 32, "valid")
    return float((columnas.max() - columnas.min()) / columnas.mean())
