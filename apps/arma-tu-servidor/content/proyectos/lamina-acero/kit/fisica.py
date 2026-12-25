# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml"]
# ///
"""Las cuentas de la estación: píxel, líneas por segundo, microsegundos de luz, electrones, datos y GPU."""
import math
from pathlib import Path

import yaml

CONFIG = yaml.safe_load((Path(__file__).parent / "config.yaml").read_text())
ENERGIA_FOTON = 6.626e-34 * 2.998e8 / 550e-9   # joules de un fotón verde (550 nm)
LUMEN_POR_WATT = 300                            # luz blanca de LED: lúmenes por vatio de luz
QE = 0.65                                       # de cada 100 fotones, cuántos dejan un electrón (promedio en el blanco)


# region lineas
def geometria(c=CONFIG):
    pixel = c["camara"]["campo_mm"] / c["camara"]["pixeles"]                  # mm de lámina que ve cada píxel
    v = c["linea"]["velocidad_m_min"] * 1000 / 60                            # mm por segundo
    lineas = v / pixel                                                        # para que el píxel salga cuadrado
    disparos = lineas * 2                                                     # campo claro y campo oscuro se turnan
    exposicion = 1e6 / disparos - c["luz"]["tiempo_muerto_us"]                # microsegundos de luz por disparo
    return dict(pixel=pixel, v=v, lineas=lineas, disparos=disparos, exposicion=exposicion)
# endregion


# region electrones
def electrones(q, exposicion_us, c=CONFIG, lux=None):
    """Lux en la lámina → lux en el sensor → vatios por m² → fotones → electrones en un píxel."""
    lente, cam = c["lente"], c["camara"]
    aumento = cam["pixeles"] * cam["pixel_um"] / 1000 / cam["campo_mm"]
    en_lamina = lux or c["luz"]["lux"]
    en_sensor = en_lamina * q * lente["transmision"] / (4 * lente["f"] ** 2 * (1 + aumento) ** 2)
    vatios = en_sensor / LUMEN_POR_WATT * (cam["pixel_um"] * 1e-6) ** 2
    return vatios * exposicion_us * 1e-6 / ENERGIA_FOTON * QE
# endregion


def cuadros_por_segundo(c=CONFIG, lado=256):
    g = geometria(c)
    return math.ceil(c["linea"]["ancho_mm"] / (lado * g["pixel"])) * g["lineas"] / lado


def pulsos_por_vuelta(c=CONFIG):
    paso = geometria(c)["pixel"] / 2                                          # un pulso = un disparo = medio píxel
    return round(math.pi * c["encoder"]["rodillo_mm"] / paso)


# region encoder
def paso_encoder(c=CONFIG):
    """Milímetros de lámina por pulso. Salen del rodillo MEDIDO y de lo que el encoder tiene programado, nunca del plano."""
    return math.pi * c["encoder"]["rodillo_mm"] / c["encoder"]["pulsos_por_vuelta"]


def revisa_encoder(c=CONFIG, tolerancia=0.002):
    """Un pulso debe ser medio píxel. Si rectificaron el rodillo, la foto se estira aunque el metro del mapa ya esté bien."""
    error = paso_encoder(c) / (geometria(c)["pixel"] / 2) - 1
    if abs(error) > tolerancia:
        raise ValueError(f"la foto saldría estirada {-error:+.1%}: reprograma el encoder a {pulsos_por_vuelta(c):,} pulsos por vuelta")
    return paso_encoder(c)
# endregion


def largo_luz_clara(c=CONFIG, a_mm=200, bamboleo=25):
    """La lámpara de campo claro se ve reflejada, como en un espejo: tiene que ser más larga que la lámina."""
    cam = c["camara"]
    distancia = c["lente"]["focal_mm"] * (1 + cam["campo_mm"] / (cam["pixeles"] * cam["pixel_um"] / 1000))
    return (c["linea"]["ancho_mm"] + 2 * bamboleo) * (1 + a_mm / distancia), distancia


if __name__ == "__main__":
    g, cam = geometria(), CONFIG["camara"]
    print(f"píxel en la lámina          {g['pixel']:.3f} mm")
    print(f"líneas por campo            {g['lineas']:,.0f} por segundo")
    print(f"disparos (los dos campos)   {g['disparos']:,.0f} por segundo ({g['disparos'] / cam['lineas_max_hz']:.0%} del tope de la cámara)")
    print(f"luz por disparo             {g['exposicion']:.1f} µs; la lámina avanza {g['v'] * g['exposicion'] / 1e6:.3f} mm mientras tanto")
    for nombre in ("claro", "oscuro"):
        e = electrones(CONFIG["luz"][f"q_{nombre}"], g["exposicion"])
        print(f"campo {nombre:<7} al 100 %      {e:>7,.0f} electrones = {e / cam['pozo_e']:.0%} del pozo")
    minimo = electrones(CONFIG["luz"]["q_oscuro"], g["exposicion"], lux=CONFIG["luz"]["lux_min"])
    print(f"campo oscuro, luz mínima    {minimo:>7,.0f} electrones = {minimo / cam['pozo_e']:.0%} del pozo (lo que garantiza la ficha)")
    mbps = cam["pixeles"] * g["disparos"]
    print(f"datos                       {mbps / 1e6:.0f} MB/s = {mbps * 8 / 1e9:.2f} Gb/s; un rollo de 2,000 m son {2e6 / g['pixel'] * 2 * cam['pixeles'] / 1e9:.0f} GB")
    print(f"cuadros de 256 × 256        {cuadros_por_segundo():,.0f} por segundo")
    print(f"encoder                     {pulsos_por_vuelta():,} pulsos por vuelta; cada pulso, {revisa_encoder():.4f} mm de lámina")
    largo, distancia = largo_luz_clara()
    print(f"cámara a la lámina          {distancia:,.0f} mm; lámpara de campo claro de {largo:,.0f} mm o más")
