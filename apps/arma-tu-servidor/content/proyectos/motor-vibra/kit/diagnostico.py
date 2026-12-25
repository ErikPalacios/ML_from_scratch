# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2"]
# ///
"""De micras a una decisión: espectro de velocidad, zona de severidad y qué falla lo explica."""
import math
from dataclasses import dataclass, field, replace

import numpy as np


@dataclass
class Resultado:
    v_rms: float                   # mm/s eficaces en la banda: el número que se compara con la norma
    zona: str                      # A, B, C o D
    causa: str                     # sano, desbalance, desalineacion, resonancia, pista_exterior…; si hay dos, «a + b»
    ordenes: dict = field(default_factory=dict)
    calidad: str = "buena"         # buena | dudosa: con «dudosa» no se cambia ninguna alarma


# region espectro
def espectro(d_um, fs, banda):
    """Velocidad eficaz (mm/s) por cada rayita de frecuencia. La velocidad sale de multiplicar por 2πf."""
    n = len(d_um)
    t = np.arange(n)
    d = d_um - np.polyval(np.polyfit(t, d_um, 1), t)                  # el ruido se acumula en la suma: fuera la rampa
    w = np.hanning(n)
    amp = np.abs(np.fft.rfft(d * w)) * 2 / w.sum()                    # micras de pico
    f = np.fft.rfftfreq(n, 1 / fs)
    v = 2 * np.pi * f * amp * 1e-3 / math.sqrt(2)
    v[(f < banda[0]) | (f > banda[1])] = 0                            # la banda de la norma quita también la deriva
    return f, v


def global_rms(v):
    return math.sqrt((v**2).sum() / 1.5)                              # 1.5: la ventana de Hann reparte cada pico


def corregir(f, v, cal):
    """Cada vez que el movimiento cambia de sentido, los píxeles callan hasta juntar otro umbral: se pierden unas micras.
    calibrar.py mide esa pérdida; aquí se devuelve. Pesa mucho en vibraciones chicas y casi nada en las grandes."""
    um = np.divide(v * 1e3 * math.sqrt(2), 2 * np.pi * f, out=np.zeros_like(v), where=v > 0)
    amplitud = math.sqrt((um**2).sum() / 1.5)                         # micras de pico de todo el movimiento
    return v * (1 + cal["perdida_um"] / (amplitud + cal["codo_um"]))


def suma(v, m):
    return float(math.sqrt((v[m] ** 2).sum() / 1.5)) if m.any() else 0.0


def pico(f, v, centro, ancho=0.01):
    """Lo que hay a ±1 % de la frecuencia esperada (o ± 3 rayitas)."""
    return suma(v, np.abs(f - centro) <= max(ancho * centro, 3 * f[1]))


def pico_balero(f, v, centro, fr):
    """Lo mismo, sin contar lo que cae a menos de 2 rayitas de un múltiplo del giro. La pista exterior da 3.057 golpes
    por vuelta: a pocas rpm, un 3x normal queda pegado a ella. None = la ventana es muy corta para distinguirlos."""
    if abs(centro - round(centro / fr) * fr) < 3 * f[1]:
        return None
    lejos = np.abs(f - np.round(f / fr) * fr) >= 2 * f[1]
    return suma(v, lejos & (np.abs(f - centro) <= max(0.01 * centro, 3 * f[1])))
# endregion


# region diagnostico
def frecuencias(rpm, maq):
    fr, r = rpm / 60, maq["bola_mm"] / maq["paso_mm"]
    z = maq["bolas"] / 2
    return {"1x": fr, "2x": 2 * fr, "BPFO": z * fr * (1 - r), "BPFI": z * fr * (1 + r), "aspas": maq["alabes"] * fr}


def limites(rpm, lim):
    """El apoyo es rígido si su frecuencia natural le gana al giro por 25 % o más."""
    return lim["rigido"] if lim["natural_hz"] >= 1.25 * rpm / 60 else lim["flexible"]


def causa_del_giro(total, x1, x2, aspas, rpm, lim, natural):
    fr = rpm / 60
    if total <= lim[0]:
        return "sano"
    if x2 > 0.5 * x1:                                                 # una resonancia agranda lo normal: antes de culpar
        return "resonancia" if abs(2 * fr - natural) < 0.1 * natural else "desalineacion"      # a una pieza, muévete de velocidad
    if x1 > 0.6 * total:
        return "resonancia" if abs(fr - natural) < 0.1 * natural else "desbalance"
    return "aspas" if aspas > 0.5 * total else "sin_nombre"


def diagnosticar(d_um, rpm, cfg, perdidos=0.0):
    f, v = espectro(d_um, 1e6 / cfg["medicion"]["bin_us"], cfg["medicion"]["banda_hz"])
    v = corregir(f, v, cfg["calibracion"])
    total, fr, fallas = global_rms(v), rpm / 60, frecuencias(rpm, cfg["maquina"])
    ordenes = {k: pico_balero(f, v, fk, fr) if k.startswith("BP") else pico(f, v, fk) for k, fk in fallas.items()}
    lim = limites(rpm, cfg["limites"])
    piso = max(0.25, 0.10 * total)                                    # más chico que esto no se nombra
    # Un rodamiento se nombra con dos pruebas: su frecuencia y su eco. Pista exterior: el doble. Interior: sumar y restar el giro.
    ext, inte = ordenes["BPFO"], ordenes["BPFI"]
    eco_ext = pico_balero(f, v, 2 * fallas["BPFO"], fr) or 0
    eco_int = math.hypot(*(pico_balero(f, v, fallas["BPFI"] + s * fr, fr) or 0 for s in (-1, 1)))
    causas, balero = [], 0.0
    if ext and ext > piso and eco_ext > 0.15 * ext:
        causas.append("pista_exterior"); balero = math.hypot(ext, eco_ext)
    if inte and inte > piso and eco_int > 0.15 * inte:
        causas.append("pista_interior"); balero = math.hypot(balero, inte, eco_int)
    # Lo que queda sin el rodamiento se juzga aparte: puede haber dos fallas a la vez.
    resto = math.sqrt(max(0.0, total**2 - balero**2))
    giro = causa_del_giro(resto, ordenes["1x"], ordenes["2x"], ordenes["aspas"], rpm, lim, cfg["limites"]["natural_hz"])
    if giro != "sano" or not causas:
        causas.append(giro)
    # Tres maneras de mentir: que se tiren eventos, que una máquina que gira salga quieta (lente tapado, luz apagada)
    # y una ventana tan corta que no separa el rodamiento del giro.
    ciega = total < 0.25 * cfg["limites"]["base"]
    return Resultado(total, "ABCD"[sum(total > x for x in lim)], " + ".join(causas), ordenes,
                     "dudosa" if perdidos > 0.02 or ciega or ext is None or inte is None else "buena")


def juzgar(d, rpm, cfg, perdidos=0.0):
    """Las dos direcciones que ve la cámara: arriba y abajo (y), y a lo largo del eje (x). Manda la que más vibra."""
    y, x = (diagnosticar(d[eje], rpm, cfg, perdidos) for eje in "yx")
    peor, otra = (y, x) if y.v_rms >= x.v_rms else (x, y)
    extra = [c for c in otra.causa.split(" + ") if c.startswith("pista") and c not in peor.causa]
    causas = extra + [c for c in peor.causa.split(" + ") if c != "sano" or not extra]
    return replace(peor, causa=" + ".join(causas)), y, x
# endregion


if __name__ == "__main__":
    import tomllib
    from pathlib import Path

    import maquina as mq
    from borde import desplazamiento
    from sensor_sim import CamaraSimulada

    cfg = tomllib.loads(Path(__file__).with_name("config.toml").read_text())
    print(f"{'caso':24}{'real':>7}{'medido':>8}  zona  {'1x':>5}{'2x':>6}{'BPFO':>6}{'BPFI':>6}  {'causa':27} calidad")
    casos = {"sana": mq.Estado(), "desbalance 80 g": mq.Estado(desbalance_g=80), "desalineada 0.4 mm": mq.Estado(desalineacion_mm=0.4),
             "pista exterior": mq.Estado(balero="exterior"), "pista interior": mq.Estado(balero="interior"),
             "80 g + pista interior": mq.Estado(desbalance_g=80, balero="interior"), "80 g + luz que parpadea": mq.Estado(desbalance_g=80, parpadeo=0.2)}
    for nombre, e in casos.items():
        ev = CamaraSimulada(cfg, e).capturar(4.0)
        r, _, _ = juzgar(desplazamiento(ev, cfg, 0, 4.0), e.rpm, cfg, ev.perdidos)
        o = r.ordenes
        print(f"{nombre:24}{mq.velocidad_real(e):7.2f}{r.v_rms:8.2f}    {r.zona}   {o['1x']:5.2f}{o['2x']:6.2f}{o['BPFO']:6.2f}{o['BPFI']:6.2f}  {r.causa:27} {r.calidad}")
