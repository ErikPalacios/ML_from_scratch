# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pyyaml"]
# ///
"""Una cámara de línea de mentiras con la física de verdad: la lámina avanza, el encoder dispara y dos luces se turnan.
Tiene la misma interfaz que camara_real.py: leer() → (bloque de líneas, número de la primera), y None si la lámina está parada."""
import numpy as np

from fisica import CONFIG, geometria, paso_encoder

# Lo que cada defecto le hace a la luz: (cuánto quita en campo claro, cuánto suma en campo oscuro)
OPTICA = {"raya": (0.18, 0.85), "picadura": (0.75, 0.30), "cascarilla": (0.45, 0.06), "marca": (0.10, 0.06)}


def rollo_de_prueba(metros=12.0):
    """Cinco defectos sueltos y una marca que se repite con el rodillo de trabajo (450 mm). x: distancia a la orilla de la lámina."""
    d = [dict(tipo="raya", y=1900, x=40, largo=30, ancho=0.35, angulo=35), dict(tipo="picadura", y=3150, x=121, largo=1.4, ancho=1.4, angulo=0),
         dict(tipo="cascarilla", y=5480, x=84, largo=11, ancho=3.2, angulo=0), dict(tipo="raya", y=7720, x=112, largo=22, ancho=0.35, angulo=60),
         dict(tipo="picadura", y=9400, x=22, largo=1.0, ancho=1.0, angulo=0)]
    vuelta, y = np.pi * CONFIG["rodillos"]["trabajo del skin-pass"], 700.0
    while y < metros * 1000 - 50:
        d.append(dict(tipo="marca", y=y, x=62.0, largo=5.0, ancho=3.0, angulo=0)); y += vuelta
    return d


class CamaraSimulada:
    def __init__(self, defectos=(), pixeles=1024, semilla=7, blanco=False, orilla=0.0, camina=0.0, error_encoder=0.0, luz_cansada=1.0, pierde_en=None):
        """orilla: mm de rodillo que se ven antes de la lámina; camina: cuánto se mueve la lámina de lado; pierde_en: disparo que la cámara no atiende."""
        self.px, self.defectos, self.blanco, self.pierde_en, self.orilla, self.camina = pixeles, defectos, blanco, pierde_en, orilla, camina
        self.rng, fija = np.random.default_rng(semilla), np.random.default_rng(99)       # «fija» = esta cámara, siempre igual
        self.paso = paso_encoder() / (1 + error_encoder)                                 # mm reales entre pulsos
        self.x = (np.arange(pixeles) + 0.5) * geometria()["pixel"]
        # la luz nunca es pareja: la caída del lente, los módulos de LED cada 170 mm y píxeles más o menos sensibles
        campo = np.linspace(-1, 1, pixeles)
        self.perfil = luz_cansada * (1 - 0.16 * campo**2) * (1 + 0.05 * np.cos(2 * np.pi * self.x / 170)) * (1 + 0.015 * fija.standard_normal(pixeles))
        nucleo = np.hanning(9); nucleo /= nucleo.sum()                                    # las rayitas del laminado, a lo largo
        self.grano = np.convolve(fija.standard_normal(pixeles + 8), nucleo, "valid") * 0.045
        self.pulso = self.contadas = 0                                                    # disparos de la caja y líneas que contó la cámara
        self.pozo, self.ruido = CONFIG["camara"]["pozo_e"], CONFIG["camara"]["ruido_e"]

    # region optica
    def _superficie(self, y):
        """Qué tanta luz manda cada punto a la cámara, en campo claro y en campo oscuro (1 = un blanco mate)."""
        if self.blanco:
            return np.full((len(y), self.px), 0.60, np.float32), np.full((len(y), self.px), 0.40, np.float32)
        x = self.x[None] - self.orilla - self.camina * np.sin(y / 1400)[:, None]           # distancia a la orilla de la lámina, que camina
        vaiven = 1 + 0.5 * np.sin(y / 310)[:, None]
        textura = self.grano[None] * vaiven + 0.02 * self.rng.standard_normal((len(y), self.px), np.float32)
        claro, oscuro = 0.60 * (1 + textura), 0.045 * (1 + 1.5 * np.abs(textura))
        for d in self.defectos:
            lejos = d["largo"] / 2 + 40
            if y[-1] < d["y"] - lejos or y[0] > d["y"] + lejos:
                continue
            a = np.radians(d["angulo"]); dy, dx = y[:, None] - d["y"], x - d["x"]
            u, w = dy * np.cos(a) + dx * np.sin(a), -dy * np.sin(a) + dx * np.cos(a)      # a lo largo y a lo ancho del defecto
            forma = np.exp(-((2 * u / d["largo"]) ** 4) - (2 * w / d["ancho"]) ** 4)
            quita, suma = OPTICA[d["tipo"]]
            if d["tipo"] == "raya":
                suma *= np.sin(a)                                                          # paralela al avance casi no brilla
            claro *= 1 - quita * forma; oscuro += 0.40 * suma * forma
        return np.where(x > 0, claro, 0.04), np.where(x > 0, oscuro, 0.01)                 # afuera se ve el rodillo, mate y oscuro
    # endregion

    # region leer
    def leer(self, n=512):
        """n disparos seguidos: los pares van con campo claro y los nones con campo oscuro. La cámara cuenta SUS líneas, no los disparos."""
        pulsos = self.pulso + np.arange(n)
        if self.pierde_en is not None and pulsos[-1] >= self.pierde_en:
            pulsos[pulsos >= self.pierde_en] += 1; self.pierde_en = None                  # un disparo sin atender: lo demás se recorre
        claro, oscuro = self._superficie(pulsos * self.paso)
        señal = np.where((pulsos % 2 == 0)[:, None], claro, oscuro) * self.perfil * self.pozo         # electrones
        señal += np.sqrt(np.maximum(señal, 0) + self.ruido**2) * self.rng.standard_normal(señal.shape, np.float32)
        primera, self.contadas, self.pulso = self.contadas, self.contadas + n, int(pulsos[-1]) + 1
        return np.clip(señal / self.pozo * 255 + 2, 0, 255).astype(np.uint8), primera                 # +2: el nivel de negro
    # endregion


if __name__ == "__main__":
    cam = CamaraSimulada(rollo_de_prueba())
    bloque, primera = cam.leer(512)
    print(f"bloque {bloque.shape}, primera línea {primera}; campo claro {bloque[0::2].mean():.0f}, campo oscuro {bloque[1::2].mean():.0f} (de 255)")
