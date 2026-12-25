# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2"]
# ///
"""La misma máquina vista por cámaras de cuadros y por la de eventos: quién ve qué frecuencia.

La cámara de cuadros se simula a su favor: mide el borde con 0.02 px de ruido y expone solo 1 ms.
"""
import tomllib
from pathlib import Path

import numpy as np

import maquina as mq
from borde import desplazamiento
from diagnostico import corregir, espectro, global_rms
from sensor_sim import CamaraSimulada


# region cuadros
def alias(f, fps):
    """Dónde aparece una frecuencia f cuando se toman fps fotos por segundo: doblada hacia adentro de 0 a fps/2."""
    r = f % fps
    return min(r, fps - r)


def camara_de_cuadros(estado, fps, seg, um_por_px, rng):
    t = np.arange(int(seg * fps)) / fps
    sub = np.linspace(0, 1e-3, 5)                                     # 1 ms de exposición: se promedia lo que se movió
    y = np.mean([mq.movimiento(estado, t + s)[0] for s in sub], axis=0)
    return y + rng.normal(0, 0.02 * um_por_px, len(t))
# endregion


def picos(f, v, cuantos=3):
    """Los picos más altos, sin repetir los vecinos que reparte la ventana."""
    v, sale = v.copy(), []
    for _ in range(cuantos):
        k = int(np.argmax(v))
        if v[k] < 0.15:
            break
        sale.append(f"{f[k]:.1f} Hz ({np.sqrt((v[max(0, k - 2):k + 3] ** 2).sum() / 1.5):.2f})")
        v[max(0, k - 4):k + 5] = 0
    return ", ".join(sale) or "nada"


if __name__ == "__main__":
    cfg = tomllib.loads(Path(__file__).with_name("config.toml").read_text())
    um, seg, rng = cfg["optica"]["um_por_px"], 4.0, np.random.default_rng(3)
    e = mq.Estado(desbalance_g=80, desalineacion_mm=0.1, balero="exterior")
    fr = e.rpm / 60
    print(f"la máquina de verdad: 1x = {fr:.1f} Hz, 2x = {2 * fr:.1f} Hz, pista exterior = {3.057 * fr:.1f} Hz · {mq.velocidad_real(e):.2f} mm/s\n")
    print(f"{'cámara':16}{'datos':>12}  {'mm/s':>5}  picos que reporta (mm/s eficaces)")
    for fps in (30, 60, 240, 1000):
        f, v = espectro(camara_de_cuadros(e, fps, seg, um, rng), fps, [0.2, fps / 2])
        print(f"{fps:5} cuadros/s{1280 * 720 * fps / 1e6:9.0f} MB/s{global_rms(v):7.2f}  {picos(f, v)}")
    ev = CamaraSimulada(cfg, e).capturar(seg)
    f, v = espectro(desplazamiento(ev, cfg, 0, seg)["y"], 4000, cfg["medicion"]["banda_hz"])
    v = corregir(f, v, cfg["calibracion"])
    print(f"{'eventos':16}{ev.tasa_mev_s:7.0f} Mev/s{global_rms(v):7.2f}  {picos(f, v)}")
    print("\ndónde se esconde cada frecuencia:", *[f"\n  {fps:4} cuadros/s: 1x → {alias(fr, fps):5.1f} Hz   2x → {alias(2 * fr, fps):5.1f} Hz   pista → {alias(3.057 * fr, fps):5.1f} Hz" for fps in (30, 60, 240, 1000)])
