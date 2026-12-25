# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2"]
# ///
"""De eventos a micras: cuánto se movió cada borde de la etiqueta, 4,000 veces por segundo.

La idea: si un borde avanza un píxel, los píxeles que toca cambian entre todos ln(blanco / negro) de luz por columna.
Cada evento vale un umbral de ese cambio. Entonces, sumar eventos con su signo es medir desplazamiento.
"""
import math

import numpy as np


def en_zona(ev, zona):
    x0, y0, x1, y1 = zona
    return (ev.x >= x0) & (ev.x < x1) & (ev.y >= y0) & (ev.y < y1)


# region mapa
def separar_bordes(pos, minimo=20):
    """Los eventos se amontonan en cada borde. Donde hay más de 6 filas sin eventos, empieza otro borde."""
    filas, cuenta = np.unique(pos, return_counts=True)
    filas = filas[cuenta >= minimo]
    return np.split(filas, np.flatnonzero(np.diff(filas) > 6) + 1) if len(filas) else []


def serie_con_signo(t_bin, p, pos, n):
    """Suma de eventos por borde. En un borde blanco-negro y uno negro-blanco el signo sale al revés: se aprende aquí."""
    grupos = separar_bordes(pos)
    if not grupos:
        return np.zeros(n), 0
    series = [np.bincount(t_bin[m], weights=p[m], minlength=n) for g in grupos if (m := (pos >= g[0]) & (pos <= g[-1])).any()]
    ref = series[0]
    return sum(s if np.dot(s, ref) >= 0 else -s for s in series), len(series)
# endregion


# region desplazamiento
def desplazamiento(ev, cfg, t0_us, dur_s):
    """{'y': micras, 'x': micras} de la máquina, ya sin el temblor de la cámara."""
    b = cfg["medicion"]["bin_us"]
    n = int(dur_s * 1e6 / b)
    t_bin = np.clip((ev.t - t0_us) // b, 0, n - 1)
    por_evento = math.log(1 + cfg["sensor"]["umbral"]) / math.log(cfg["etiqueta"]["contraste"])     # px de un solo evento
    movs = {}
    for zona, caja in cfg["zonas"].items():
        m, eje = en_zona(ev, caja), zona[0]
        serie, bordes = serie_con_signo(t_bin[m], ev.p[m].astype(float), (ev.y if eje == "y" else ev.x)[m], n)
        columnas = np.unique((ev.x if eje == "y" else ev.y)[m]).size           # cuántas columnas ven cada borde
        px = np.cumsum(serie) * por_evento / max(1, bordes * columnas)
        movs[zona] = px * cfg["optica"]["um_por_px"] * cfg["calibracion"]["ganancia"]
    # las cuatro zonas se imprimen empezando con raya negra: el primer borde tiene el mismo signo y se pueden restar
    return {eje: movs[f"{eje}_maquina"] - movs[f"{eje}_fija"] for eje in "yx"}
# endregion


# region superficie
def superficie_de_tiempo(ev, caja, ahora_us, tau_us=4000):
    """Una imagen hecha de «hace cuánto»: 1 si el píxel acaba de avisar, cerca de 0 si fue hace rato, con el signo."""
    m = en_zona(ev, caja) & (ev.t <= ahora_us)
    x0, y0, x1, y1 = caja
    img = np.zeros((y1 - y0, x1 - x0), np.float32)
    img[ev.y[m] - y0, ev.x[m] - x0] = ev.p[m] * np.exp((ev.t[m] - ahora_us) / tau_us)     # gana el evento más nuevo
    return img
# endregion


if __name__ == "__main__":
    import tomllib
    from pathlib import Path

    import maquina as mq
    from sensor_sim import CamaraSimulada

    cfg = tomllib.loads(Path(__file__).with_name("config.toml").read_text())
    est = mq.Estado(desbalance_g=80)
    ev = CamaraSimulada(cfg, est).capturar(1.0)
    d = desplazamiento(ev, cfg, 0, 1.0)
    t = (np.arange(4000) + 0.5) * 250e-6
    real = mq.movimiento(est, t)[0]
    for eje, r in zip("yx", mq.movimiento(est, t)):
        e = d[eje] - d[eje].mean()
        e = e if np.dot(e, r) > 0 else -e
        a = np.polyfit(t, e - r, 1)
        print(f"eje {eje}: movimiento real {np.ptp(r):5.1f} µm de punta a punta · medido {np.ptp(e - np.polyval(a, t)):5.1f} µm · error típico, sin corregir, {np.std(e - r - np.polyval(a, t)):.2f} µm")
    s = superficie_de_tiempo(ev, (20, 66, 431, 84), int(ev.t[-1]), tau_us=8000)
    s = s[:, np.unique(ev.x[en_zona(ev, (20, 66, 431, 84))]) - 20]      # solo las columnas de la muestra
    print("\nsuperficie de tiempo de un borde (+ más luz, - menos luz); baja porque la etiqueta va girada un grado:")
    for f in s:
        print("  " + " ".join("+" if v > 0.2 else "-" if v < -0.2 else "." for v in f))
