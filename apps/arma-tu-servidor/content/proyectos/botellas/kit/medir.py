# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2", "opencv-python-headless>=4.10"]
# ///
"""Medir la botella: reglas en milímetros sobre la foto a contraluz. Corre con `uv run medir.py`."""
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import cv2
import numpy as np

from simulador import CFG, FALLAS, al_azar, fotografiar

F, LIM = CFG["foto"], CFG["limites"]
MM = F["mm_px"]


@dataclass(frozen=True)
class Regla:
    """Cómo se pasa de pixeles a milímetros. Cambia cada vez que alguien mueve la cámara."""
    base: float = F["base_px"]                           # el renglón donde está la superficie de la banda
    mm: float = MM

    def guardar(self, ruta): Path(ruta).write_text(json.dumps(asdict(self)))

    @classmethod
    def cargar(cls, ruta): return cls(**json.loads(Path(ruta).read_text()))


def renglon(y_mm):
    return int(round(F["base_px"] - y_mm / MM))


# region bordes
def borde(perfil, signo):
    """Dónde cambia más el brillo a lo largo de un perfil, con fracción de pixel. signo: +1 oscuro→claro, -1 claro→oscuro."""
    d = signo * np.gradient(cv2.GaussianBlur(perfil.astype(np.float32).reshape(-1, 1), (1, 5), 0).ravel())
    i = int(np.argmax(d))
    if d[i] < 4 or i in (0, len(d) - 1):                 # no hay borde: que lo decida quien llama
        return None
    a, b, c = d[i - 1], d[i], d[i + 1]                   # una parábola por los tres puntos más altos
    return i + 0.5 * (a - c) / (a - 2 * b + c)


def altura(img, x_px, ancho, desde_mm, hasta_mm, signo, regla):
    """La altura en mm de un borde horizontal, mirando de arriba hacia abajo en una franja angosta."""
    y0, y1 = renglon(desde_mm), renglon(hasta_mm)
    x0 = max(0, int(x_px - ancho / 2))
    p = borde(img[y0:y1, x0:int(x_px + ancho / 2)].mean(axis=1), signo)
    return None if p is None else (regla.base - y0 - p) * regla.mm
# endregion


# region calibrar
def calibrar(img, alto_real=229.0) -> Regla:
    """Con la botella patrón enfrente: la orilla de la banda da el cero y su tapa, que ya se midió con calibrador, la escala."""
    y0 = F["base_px"] - 30
    base = y0 + borde(img[y0:F["base_px"] + 30, 730:900].mean(axis=1), -1)      # el hueco entre dos botellas
    arriba = renglon(240)
    tapa = arriba + borde(img[arriba:renglon(222), 470:610].mean(axis=1), -1)
    regla = Regla(float(base), float(alto_real / (base - tapa)))
    assert abs(regla.mm / MM - 1) < 0.02 and abs(base - F["base_px"]) < 12, "la cámara quedó muy fuera de lugar: acomódala antes de calibrar"
    return regla
# endregion


# region medir
def medir(img, regla=Regla()) -> dict:
    m = {"fondo": float(np.median(img[renglon(224):renglon(190), 190:330]))}       # el panel, entre dos botellas
    cuello = img[renglon(200):renglon(180)].mean(axis=0)[330:750]                  # aquí solo hay cuello y panel
    lados = np.flatnonzero(cuello < 0.5 * m["fondo"])
    if not len(lados):
        return m | {"error": "no hay botella"}
    m["cx"] = cx = 330 + (lados[0] + lados[-1]) / 2
    # ¿hay tapa? El metal no deja pasar nada; sin ella, la boca de vidrio se ve clara
    m["tapa_luz"] = float(img[renglon(227):renglon(224), int(cx) - 30:int(cx) + 30].mean()) / m["fondo"]
    # dónde está: el primer borde claro→oscuro, visto a 11 mm a cada lado del centro
    izq, der = (altura(img, cx + s * 11 / MM, 14, 240, 220, -1, regla) for s in (-1, 1))
    if izq and der:
        m |= {"tapa_alto_mm": (izq + der) / 2, "tapa_giro_grados": float(np.degrees(np.arctan((der - izq) / 22)))}
    # el nivel: en el cuello, el aire deja pasar la luz azul y el té la absorbe. Dos lados, para promediar el oleaje
    ni, nd = (altura(img, cx + s * 4 / MM, 24, 212, 128, -1, regla) for s in (-1, 1))
    if ni and nd:
        m["nivel_mm"] = (ni + nd) / 2
    # la etiqueta: su orilla de abajo, en dos franjas separadas 40 mm
    ei, ed = (altura(img, cx + s * 20 / MM, 40, 40, 8, +1, regla) for s in (-1, 1))
    if ei and ed:
        m |= {"etiqueta_base_mm": (ei + ed) / 2, "etiqueta_giro_grados": float(np.degrees(np.arctan((ed - ei) / 40)))}
    m["borde_px"] = ancho_borde(img, cx)
    return m


def juzgar(m) -> list[str]:
    """Las razones para rechazar. Lista vacía: pasa. Lo que no se pudo medir también es una razón."""
    if not LIM["fondo"][0] <= m["fondo"] <= LIM["fondo"][1]:
        return ["foto: el panel no da la luz de siempre"]
    if "error" in m:
        return ["foto: " + m["error"]]
    malas = [] if m["tapa_luz"] < LIM["tapa_luz"] else [f"pasa luz donde va la tapa ({100 * m['tapa_luz']:.0f} %)"]
    for k in ("tapa_alto_mm", "nivel_mm", "etiqueta_base_mm"):
        if k not in m or not LIM[k][0] <= m[k] <= LIM[k][1]:
            malas.append(f"{k}={m[k]:.1f}" if k in m else f"{k}: sin medida")
    for k in ("tapa_giro_grados", "etiqueta_giro_grados"):
        if abs(m.get(k, 99)) > LIM[k]:
            malas.append(f"{k}={m[k]:.1f}" if k in m else f"{k}: sin medida")
    # una foto movida no prueba que la botella esté bien; tampoco puede pasar
    return malas or (["foto: salió movida"] if m["borde_px"] > LIM["borde_px"] else [])
# endregion


def ancho_borde(img, cx):
    """Cuántos pixeles tarda el costado de la tapa en pasar de oscuro a claro (10–90 %). El borrón lo ensancha."""
    x0 = int(cx + 10 / MM)
    p = img[renglon(227.5):renglon(224.5), x0:x0 + 90].mean(axis=0)
    lo, hi = p[:10].mean(), p[-10:].mean()
    if hi - lo < 20:
        return 0.0                                       # sin tapa: ya lo dirá la altura
    q = (p - lo) / (hi - lo)
    return float(np.interp(0.9, np.maximum.accumulate(q), np.arange(len(q))) - np.interp(0.1, np.maximum.accumulate(q), np.arange(len(q))))


if __name__ == "__main__":
    rng, t = np.random.default_rng(3), []
    print("botella           tapa mm  giro°  nivel mm  etiqueta mm  giro°   dictamen")
    for falla in [None, None, *FALLAS]:
        img = fotografiar(al_azar(rng, falla), rng)
        t0 = time.perf_counter(); m = medir(img); malas = juzgar(m); t.append(time.perf_counter() - t0)
        c = [m.get(k, float("nan")) for k in ("tapa_alto_mm", "tapa_giro_grados", "nivel_mm", "etiqueta_base_mm", "etiqueta_giro_grados")]
        print(f"{falla or 'buena':16s} {c[0]:8.2f} {c[1]:6.1f} {c[2]:9.2f} {c[3]:12.2f} {c[4]:6.1f}   {'; '.join(malas) or 'pasa'}")
    print(f"\nmedir y juzgar: {1000 * np.median(t):.1f} ms por foto")
    print("\nla misma botella buena, con distinta luz:")
    for nombre, kw in {"estrobo de 50 µs": {}, "panel continuo, 275 µs": dict(expo_us=275, estrobo_us=0),
                       "panel continuo, 50 µs": dict(expo_us=50, estrobo_us=0), "estrobo, obturador de 2 ms": dict(expo_us=2000)}.items():
        m = medir(fotografiar(al_azar(np.random.default_rng(1)), rng, **kw))
        print(f"  {nombre:28s} fondo {m['fondo']:5.0f}   borde {m['borde_px']:4.1f} px   {'; '.join(juzgar(m)) or 'pasa'}")
