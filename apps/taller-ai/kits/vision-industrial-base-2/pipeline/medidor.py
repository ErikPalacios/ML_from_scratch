"""El medidor de anchos completo: saca la escala con el bloque, mide placas conocidas y dice cuánto se equivoca.

    uv run correr.py medidor
"""
import numpy as np

from imagen import borron, escala, juzgar, medir_ancho, revisar_luz

BLOQUE = 40.0          # mm, el del certificado
PLACAS = (49.70, 50.00, 50.30)
VECES = 20


def probar(cam, bloque):
    """Regresa (mm por píxel, {placa: (sesgo, dispersión)}) con `VECES` fotos de cada placa."""
    mm_por_px = escala(medir_ancho(bloque, 1.0)[0], BLOQUE)      # con 1 mm por píxel, el ancho sale en píxeles
    rng = np.random.default_rng(1)
    return mm_por_px, {p: juzgar([medir_ancho(cam.foto(p, centro=rng.uniform(-3, 3)), mm_por_px)[0] for _ in range(VECES)], p) for p in PLACAS}


if __name__ == "__main__":
    from mundo import camara, foto_del_bloque, leer_config
    cfg = leer_config()
    cam = camara(cfg, semilla=1)
    bloque = foto_del_bloque(cam)
    quemados, contraste = revisar_luz(bloque)
    mm_por_px, juicio = probar(cam, bloque)
    print(f"luz                 {quemados:.1%} de píxeles llenos, contraste de {contraste:.0f} niveles")
    print(f"borrón              {borron(cfg['banda']['velocidad'], cfg['optica']['exposicion'], mm_por_px):.2f} píxeles")
    print(f"escala              {mm_por_px * 1000:.3f} µm por píxel")
    for placa, (sesgo, dispersion) in juicio.items():
        print(f"placa de {placa:.2f} mm   se corre {sesgo * 1000:+6.1f} µm y brinca {dispersion * 1000:5.1f} µm")
