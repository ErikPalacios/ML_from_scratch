"""Las pruebas de la estación. Puedes leerlas: dicen exactamente qué se le pide a cada función."""
import tempfile
from pathlib import Path

import numpy as np

from taller.probar import CFG, algo, casi, cierto, igual, prueba, truena

NAN = float("nan")


def _pgm(texto):
    ruta = Path(tempfile.mkdtemp()) / "foto.pgm"
    ruta.write_bytes(texto)
    return ruta


@prueba("leer_pgm")
def _():
    from camara_base import guardar_pgm
    from imagen import leer_pgm
    foto = np.arange(15, dtype=np.uint8).reshape(3, 5)
    igual(leer_pgm(_pgm(b"P5\n# con comentario\n5 3\n255\n" + foto.tobytes())), foto, "un archivo de 3 filas y 5 columnas",
          "el archivo dice primero las columnas y luego las filas; y la foto empieza un byte después del 255: ni antes ni más adelante")
    foto[0, 0] = 32                                          # el primer píxel se confunde con un espacio
    ruta = _pgm(b"")
    guardar_pgm(ruta, foto)
    igual(leer_pgm(ruta), foto, "una foto cuyo primer píxel vale 32, igual que un espacio", "después del 255 hay un solo espacio; no brinques más")
    truena(ValueError, lambda: leer_pgm(_pgm(b"P2\n1 1\n255\n7\n")), "un archivo P2, que no es de este tipo")
    truena(ValueError, lambda: leer_pgm(_pgm(b"P5\n2 1\n65535\n" + bytes(4))), "un archivo de 16 bits por píxel (dice 65535)", "aquí solo se lee lo que llega hasta 255")


@prueba("recortar")
def _():
    from imagen import recortar
    foto = np.arange(20, dtype=np.uint8).reshape(4, 5)
    r = algo(recortar(foto, 1, 3, 2, 4), "una tabla")
    igual(r, np.array([[7, 8], [12, 13]], np.uint8), "filas 1 a 3 y columnas 2 a 4", "primero van las filas; la última no entra")
    r[0, 0] = 255
    cierto(foto[1, 2] == 7, "al cambiar el recorte cambió la foto original: regresa una copia, no una vista")
    truena(ValueError, lambda: recortar(foto, 0, 9, 0, 5), "un recorte de 9 filas en una foto de 4", "numpy no avisa: revísalo tú")
    truena(ValueError, lambda: recortar(foto, 3, 1, 0, 5), "un recorte de la fila 3 a la 1, al revés", "numpy regresa una tabla vacía sin avisar")
    truena(ValueError, lambda: recortar(foto, -2, 4, 0, 5), "un recorte que empieza en la fila −2", "numpy cuenta los negativos desde el final, y te da otra parte sin avisar")


@prueba("revisar_luz")
def _():
    from imagen import revisar_luz
    foto = np.full((10, 100), 20, np.uint8)
    foto[:, 50:] = 220
    quemados, contraste = algo(revisar_luz(foto), "dos números: (quemados, contraste)")
    casi(quemados, 0.0, 1e-6, "quemados, con una foto mitad en 20 y mitad en 220")
    casi(contraste, 200, 1e-6, "contraste, con esa misma foto", "niveles", "es el percentil 95 menos el percentil 5")
    foto[0, 0], foto[:, 90:] = 0, 255
    quemados, contraste = revisar_luz(foto)
    casi(quemados, 0.10, 1e-6, "quemados, con 10 % de píxeles llenos", "", "es una parte de 0 a 1: ni cuántos píxeles son, ni el porcentaje")
    casi(contraste, 235, 1e-6, "contraste, con un píxel muerto en 0", "niveles", "un solo píxel malo no debe moverlo: usa percentiles, no el mínimo y el máximo")
    foto[0, 0], foto[:, 80:90], foto[:, 90:] = 20, 249, 250
    casi(revisar_luz(foto)[0], 0.10, 1e-6, "con 10 % de píxeles en 250 y 10 % en 249", "", "lleno es LLENO o más")


@prueba("ruido")
def _():
    from imagen import ruido
    casi(ruido([[[10, 50]], [[10, 54]]]), 2.0, 1e-9, "dos fotos de dos píxeles, [10, 50] y [10, 54]", "niveles",
         "la varianza de cada píxel es 0 y 8 (con ddof=1); promedia las varianzas, 4, y hasta el final saca la raíz")
    escena = np.zeros((40, 50))
    escena[:, 25:] = 150
    fotos = escena + np.random.default_rng(1).normal(0, 3.0, (30, 40, 50))
    casi(ruido(fotos), 3.0, 0.1, "30 fotos con ruido de 3 niveles", "niveles", "compara cada píxel consigo mismo entre fotos, no contra sus vecinos")


@prueba("promediar")
def _():
    from imagen import promediar
    dos = np.stack([np.full((2, 3), 200, np.uint8), np.full((2, 3), 100, np.uint8)])
    r = np.asarray(algo(promediar(dos), "una tabla"))
    cierto(r.shape == (2, 3), f"con dos fotos de 2 × 3 regresaste {'un solo número' if r.ndim == 0 else 'una tabla de ' + ' × '.join(map(str, r.shape))} y debe ser otra foto de 2 × 3: promedia sobre el eje de las fotos, axis=0")
    igual(r, np.full((2, 3), 150.0), "una foto de 200 y otra de 100", "en uint8, 200 + 100 da 44: pasa a decimales antes de sumar")
    dos[0] += 1
    igual(promediar(dos), np.full((2, 3), 150.5), "una foto de 201 y otra de 100", "el promedio lleva decimales: no lo regreses a uint8")
    fotos = 100 + np.random.default_rng(2).normal(0, 4, (16, 60, 60))
    casi(np.std(promediar(fotos)), 1.0, 0.1, "16 fotos con ruido de 4 niveles", "niveles", "la raíz de 16 es 4: el ruido baja a la cuarta parte")


@prueba("borron")
def _():
    from imagen import borron
    casi(borron(100, 100, 68 / 1440), 0.2118, 0.001, "banda a 100 mm/s y 100 µs", "píxeles",
         "son dos conversiones: la exposición viene en microsegundos, y al final divides los mm entre lo que mide un píxel")
    casi(borron(100, 2000, 68 / 1440), 4.235, 0.01, "la misma banda con 2,000 µs", "píxeles")


@prueba("cruces")
def _():
    from imagen import cruces
    casi(cruces([0, 0, 100, 100], 50), [1.5], 1e-9, "[0, 0, 100, 100] cruza 50", "", "el cruce está a la mitad entre la columna 1 y la 2")
    casi(cruces([0, 0, 100, 100, 0], 25), [1.25, 3.75], 1e-9, "[0, 0, 100, 100, 0] cruza 25 al subir y al bajar")
    casi(cruces([100, 0, 0, 100], 50), [0.5, 2.5], 1e-9, "[100, 0, 0, 100] cruza 50 al bajar y al subir", "", "van de izquierda a derecha, sin importar si sube o baja")
    casi(cruces([0, 50, 100], 50), [1.0], 1e-9, "[0, 50, 100] cruza 50", "", "un píxel que vale justo el nivel cuenta una sola vez: decide si está «arriba» y no lo cuentes de los dos lados")
    casi(cruces(np.array([200, 12], np.uint8), 106), [0.5], 1e-9, "una línea uint8 que baja de 200 a 12", "", "en uint8 los números negativos dan la vuelta: pasa a decimales")
    igual(len(cruces([7, 7, 7], 50)), 0, "una línea pareja no cruza nada")


def _placa(izq, der, n=400, claro=200.0, oscuro=12.0):
    x = np.arange(n)
    return oscuro + (claro - oscuro) * (1 - 0.5 * (np.tanh((x - izq) * 1.6) - np.tanh((x - der) * 1.6)))


@prueba("bordes")
def _():
    from imagen import bordes
    casi(bordes(_placa(120.3, 279.8)), (120.3, 279.8), 0.1, "una placa entre las columnas 120.3 y 279.8", "", "usa la mitad entre lo claro y lo oscuro")
    con_malos = _placa(120.3, 279.8)
    con_malos[[50, 200]] = 255, 0                            # un píxel caliente en el fondo y uno muerto en la placa
    casi(bordes(con_malos), bordes(_placa(120.3, 279.8)), 0.02, "la misma placa, con un píxel caliente en 255 y uno muerto en 0", "", "que un píxel malo no decida qué es claro y qué es oscuro: usa los percentiles 5 y 95")
    casi(bordes(np.full(400, 200.0)), (NAN, NAN), 0, "sin placa")
    casi(bordes(np.minimum(_placa(120, 280), _placa(30, 50))), (NAN, NAN), 0, "con una mancha junto a la placa", "", "si no hay exactamente dos orillas, no sabes cuál es cuál")
    casi(bordes(_placa(120, 280, claro=40, oscuro=12)), (NAN, NAN), 0, "con 28 niveles de contraste", "", "con menos de 30 no hay medida")
    casi(bordes(212 - _placa(120, 280)), (NAN, NAN), 0, "una franja clara entre dos oscuras", "", "también tiene dos orillas, pero la línea empieza oscura: no es una placa")


@prueba("escala")
def _():
    from imagen import escala
    casi(escala(800, 40.0), 0.05, 1e-9, "un bloque de 40 mm que ocupa 800 píxeles", "mm por píxel", "divide mm entre píxeles")
    for malo in (0, -5, NAN):
        truena(ValueError, lambda: escala(malo, 40.0), f"un bloque de {malo} píxeles", "un nan no es ni mayor ni menor que nada")


@prueba("medir_ancho")
def _():
    from camara_base import CamaraBase
    from imagen import medir_ancho
    cam = CamaraBase(CFG, semilla=5)
    for mm in (49.7, 50.0, 50.3):
        ancho, error = algo(medir_ancho(cam.foto(mm), cam.px), "(ancho, error)")
        casi(ancho, mm, 0.02, f"una placa de {mm} mm", "mm")
    cierto(0 < error < 0.0006, f"el error te dio {error:.5f} mm y debe andar abajo de 0.0006: es la duda del promedio, divide entre la raíz del número de renglones")
    sucia = cam.foto(50.0)
    sucia[:20] = 200                                         # 20 de 160 renglones sin placa: el resto alcanza de sobra
    casi(algo(medir_ancho(sucia, cam.px), "(ancho, error)")[0], 50.0, 0.02, "una placa de 50 mm que falta en 20 de 160 renglones", "mm", "quita los renglones con nan antes de promediar")
    media = cam.foto(50.0)
    media[:100] = 200                                        # la placa solo se ve en 60 de los 160 renglones
    casi(medir_ancho(media, cam.px), (NAN, NAN), 0, "una placa que se ve en 60 de 160 renglones", "", "son menos de la mitad: no alcanza para confiar en el promedio")


@prueba("juzgar")
def _():
    from imagen import juzgar
    sesgo, dispersion = algo(juzgar([10.1, 10.2, 10.3], 10.0), "dos números: (sesgo, dispersión)")
    casi(sesgo, 0.2, 1e-9, "sesgo de 10.1, 10.2 y 10.3 contra 10", "mm", "es el promedio de las medidas menos lo verdadero")
    casi(dispersion, 0.1, 1e-9, "dispersión de 10.1, 10.2 y 10.3", "mm", "el promedio salió de las mismas medidas: divide entre n − 1, con ddof=1")
    casi(juzgar([9.8, 9.8], 10.0)[0], -0.2, 1e-9, "sesgo de dos veces 9.8 contra 10", "mm", "lleva signo: aquí el medidor mide de menos")


# ---------------------------------------------------------------- el programa completo, con la celda como está hoy
@prueba("mundo")
def _():
    from mundo import camara, leer_config
    igual(camara(leer_config()).foto(50.0).shape, (160, 1440), "la foto de la cámara simulada")


@prueba("luz")
def _():
    from imagen import revisar_luz
    from mundo import camara, foto_del_bloque, leer_config
    quemados, contraste = revisar_luz(foto_del_bloque(camara(leer_config())))
    cierto(quemados < 0.01, f"{quemados:.0%} de los píxeles están llenos. Entra demasiada luz")
    cierto(contraste > 100, f"entre lo claro y lo oscuro solo hay {contraste:.0f} niveles. Falta luz")


@prueba("nitidez")
def _():
    from imagen import borron
    from mundo import leer_config
    c = leer_config()
    b = borron(c["banda"]["velocidad"], c["optica"]["exposicion"], c["optica"]["campo"] / c["optica"]["columnas"])
    cierto(b <= 0.5, f"la placa se corre {b:.1f} píxeles durante la foto y solo se acepta 0.5")


def _escala_de_hoy(cam):
    from medidor import orillas_que_hay, sacar_escala
    from mundo import foto_del_bloque
    foto = foto_del_bloque(cam)
    try:
        return sacar_escala(foto)
    except ValueError:
        cierto(False, f"la foto del bloque no se dejó medir: {orillas_que_hay(foto)}. Mírala: uv run correr.py foto --bloque")


@prueba("camara")
def _():
    from mundo import camara, leer_config
    c = leer_config()
    mm_por_px, diseno = _escala_de_hoy(camara(c)), c["optica"]["campo"] / c["optica"]["columnas"]
    dif = mm_por_px / diseno - 1
    cierto(abs(dif) < 0.005, f"con el bloque de 40 mm, un píxel vale {mm_por_px * 1000:.2f} µm y de diseño son {diseno * 1000:.2f}: {dif:+.1%}")


@prueba("placas")
def _():
    from medidor import probar
    from mundo import camara, leer_config
    cam = camara(leer_config(), semilla=2)
    for placa, (sesgo, dispersion) in probar(cam, _escala_de_hoy(cam)).items():
        cierto(abs(sesgo) <= 0.02 and dispersion <= 0.01, f"la placa certificada de {placa:.2f} mm se corre {sesgo:+.3f} mm y brinca {dispersion:.3f} mm. Se acepta 0.020 y 0.010")
