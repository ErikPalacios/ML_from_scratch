"""El medidor de anchos completo: revisa la luz y el ruido, saca la escala con el bloque, mide placas conocidas y dice cuánto
se equivoca.

    uv run correr.py medidor
"""
import numpy as np

from imagen import borron, bordes, cruces, escala, juzgar, leer_pgm, medir_ancho, promediar, recortar, revisar_luz, ruido

BLOQUE = 40.0          # mm, el del certificado
PLACAS = (49.70, 50.00, 50.30)
VECES = 8              # fotos de cada placa


def sacar_escala(bloque):
    """mm por píxel, con una foto del bloque. Con 1 mm por píxel, el ancho sale en píxeles."""
    return escala(medir_ancho(bloque, 1.0)[0], BLOQUE)


def orillas_que_hay(foto):
    """Para diagnosticar: cuántos renglones se dejan medir, y dónde cruza el de en medio."""
    bien = sum(np.isfinite(bordes(renglon)[0]) for renglon in foto)
    medio = foto[len(foto) // 2]
    c = cruces(medio, (medio.min() / 2 + medio.max() / 2))
    lista = ", ".join(f"{x:.0f}" for x in c[:6]) + ("…" if len(c) > 6 else "")
    brinco = int(medio.max()) - int(medio.min())
    poca = f"; de lo oscuro a lo claro hay {brinco} niveles, y bordes pide 30" if brinco < 30 else ""
    return f"{bien} de {len(foto)} renglones con dos orillas; el de en medio cruza {len(c)} veces" + (f" (columnas {lista})" if len(c) else "") + poca


def probar(cam, mm_por_px):
    """Regresa {placa: (sesgo, dispersión)} con `VECES` fotos de cada placa."""
    rng = np.random.default_rng(1)
    return {p: juzgar([medir_ancho(cam.foto(p, centro=rng.uniform(-3, 3)), mm_por_px)[0] for _ in range(VECES)], p) for p in PLACAS}


if __name__ == "__main__":
    from foto import guardar_fotos
    from mundo import camara, foto_del_bloque, leer_config
    cfg = leer_config()
    cam, o = camara(cfg, semilla=1), cfg["optica"]
    fotos = [leer_pgm(ruta) for ruta in guardar_fotos([foto_del_bloque(cam) for _ in range(16)], "bloque")]
    bloque = fotos[0]
    quemados, contraste = revisar_luz(bloque)
    fondo = [recortar(f, 0, o["filas"], 1200, 1400) for f in fotos]          # a la derecha del bloque solo hay lámpara
    print(f"luz                 {quemados:.1%} de píxeles llenos, contraste de {contraste:.0f} niveles")
    print(f"ruido               {ruido(fondo):.1f} niveles en una foto; con 16 promediadas, {np.std(promediar(fondo)):.1f}")
    print(f"borrón              {borron(cfg['banda']['velocidad'], o['exposicion'], o['campo'] / o['columnas']):.2f} píxeles")
    print(f"orillas del bloque  {orillas_que_hay(bloque)}")
    try:
        mm_por_px = sacar_escala(bloque)
    except ValueError:
        raise SystemExit("\nHasta aquí se pudo: el bloque no se dejó medir, así que no hay escala. Mira la foto: mis_fotos/bloque-01.png")
    print(f"escala              {mm_por_px * 1000:.3f} µm por píxel")
    for placa, (sesgo, dispersion) in probar(cam, mm_por_px).items():
        print(f"placa de {placa:.2f} mm   se corre {sesgo * 1000:+6.1f} µm y brinca {dispersion * 1000:5.1f} µm")
