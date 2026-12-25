"""Las pruebas de la estación. Puedes leerlas: dicen exactamente qué se le pide a cada función."""
import copy
import tomllib

import numpy as np
from scipy import ndimage  # noqa: F401 — tarda en cargar la primera vez: aquí no le cuenta a tu función

from taller.probar import CFG, RAIZ, algo, casi, cierto, igual, prueba

NAN = float("nan")


# ---------------------------------------------------------------- lo que comparten las pruebas
def _h():
    """La calibración perfecta: la cuenta de a_pixel() al revés, sacada con papel y lápiz. Así nadie espera a tu homografia()."""
    from geometria import Optica
    o, c = Optica(CFG["optica"]), CFG["optica"]
    cx, cy, f, d = (c["columnas"] - 1) / 2, (c["filas"] - 1) / 2, o.f_px, o.distancia
    m = np.linalg.inv(np.array([[f, -cx * o.cos, cx * d], [0, -cy * o.cos - f * o.sen, cy * d], [0, -o.cos, d]]))
    return m / m[2, 2]


def _filas(alturas):
    """En qué fila cae la línea, columna por columna, si la pieza tiene esas alturas. `alturas(y)` da z. Sin grano ni ruido."""
    from geometria import Optica
    o, col = Optica(CFG["optica"]), np.arange(1440)
    y = (col - 719.5) * o.px
    for _ in range(4):                                       # lo alto se ve más grande: cada columna mira otro y
        y = (col - 719.5) * (o.distancia - alturas(y) * o.cos) / o.f_px
    return o.a_pixel(y, alturas(y))[1]


def _cordon(y, alto=1.5, ancho=10.0, c=0.0):
    return alto * np.clip(1 - (2 * (y - c) / ancho) ** 2, 0, None)


# ---------------------------------------------------------------- paso 1
@prueba("a_mm")
def _():
    from calibra import a_mm
    r = algo(a_mm(np.eye(3), 5.0, 7.0), "dos números: (y, z)")
    cierto(isinstance(r, tuple) and len(r) == 2, "debe regresar dos cosas separadas por una coma: (y, z)")
    casi(r, (5.0, 7.0), 1e-9, "la matriz identidad, con columna 5 y fila 7", "", "la identidad no cambia nada: y sale del primer renglón y z del segundo")
    casi(a_mm(np.array([[2.0, 0, 1], [0, 3, -2], [0, 0, 1]]), 2.0, 4.0), (5.0, 10.0), 1e-9, "sin perspectiva: [2 0 1], [0 3 −2], [0 0 1], con columna 2 y fila 4", "", "y = 2 × 2 + 0 × 4 + 1")
    casi(a_mm(np.array([[2.0, 0, 1], [0, 3, -2], [0.5, 0, 1]]), 2.0, 4.0), (2.5, 5.0), 1e-9, "con perspectiva: el tercer renglón es [0.5 0 1]", "", "falta dividir los dos entre el tercero: 0.5 × 2 + 0 × 4 + 1 = 2")
    casi(a_mm(np.array([[2.0, 1, 1], [4, 3, -2], [0, 0.25, 1]]), 2.0, 4.0), (4.5, 9.0), 1e-9, "otra: [2 1 1], [4 3 −2], [0 0.25 1]", "", "los nueve números cuentan: cada renglón es a × columna + b × fila + c")
    casi(a_mm(2 * np.eye(3), 5.0, 7.0), (5.0, 7.0), 1e-9, "la identidad multiplicada por 2", "", "es la misma matriz: al dividir entre el tercer renglón, el 2 se va. No supongas que h[2, 2] vale 1")
    try:
        y, z = a_mm(np.array([[2.0, 0, 1], [0, 3, -2], [0.5, 0, 1]]), np.array([2.0, 0.0, 2.0]), np.array([4.0, 1.0, NAN]))
    except ValueError as e:
        cierto(False, f"con tres columnas de una vez truena: {str(e)[:60]}. Un [col, fila, 1] no se puede armar si col y fila son arreglos: escribe la cuenta de cada renglón, a × col + b × fila + c")
    casi(y[:2], (2.5, 1.0), 1e-9, "tres columnas de una vez: las dos primeras y", "", "usa cuentas de numpy, sin if")
    casi(z, (5.0, 1.0, NAN), 1e-9, "tres filas de una vez, la última nan: las z", "", "un nan entra y un nan sale: no lo cambies por 0")


# ---------------------------------------------------------------- paso 2
def _pasa(h, px):
    """Lo que hace una matriz con unos puntos. Está aquí para no depender de nadie."""
    r = np.c_[px, np.ones(len(px))] @ np.asarray(h, float).T
    return r[:, :2] / r[:, 2:]


@prueba("homografia")
def _():
    from calibra import homografia
    real = _h()
    ocho = np.array([[60, 20], [700, 12], [1380, 25], [300, 80], [1100, 75], [80, 150], [760, 140], [1370, 148]], float)
    mm = _pasa(real, ocho)
    antes = ocho.copy(), mm.copy()
    h = np.asarray(algo(homografia(ocho, mm), "una matriz de 3 × 3"), float)
    cierto(h.shape == (3, 3), f"debe regresar una matriz de 3 × 3 y la tuya es de {h.shape}")
    cierto(np.isfinite(h).all(), "la matriz trae nan o infinito")
    igual(ocho, antes[0], "los puntos que recibes, después de usarlos", "los cambiaste: trabaja en una copia")
    lejos = float(np.abs(_pasa(h, ocho) - mm).max())
    cierto(lejos < 1e-6, f"con 8 puntos perfectos, tu matriz los deja hasta a {lejos:.3g} mm de su lugar y debe dejarlos encima. Revisa los signos de los renglones que armas con cada punto: lo que multiplica a y o a z va con menos. De svd se toma el último renglón de la tercera parte, no la última columna. Y si centraste los puntos, deshazlo al final: inv(tb) @ h @ ta")
    casi(h[2, 2], 1.0, 1e-9, "h[2, 2]", "", "divide toda la matriz entre ese número al final")
    casi(_pasa(homografia(ocho[[0, 2, 5, 7]], mm[[0, 2, 5, 7]]), ocho), mm, 1e-5, "con solo cuatro puntos, los ocho", "mm", "cuatro alcanzan: cada uno da dos renglones, y son ocho incógnitas")
    rng, peor = np.random.default_rng(5), []
    for _ in range(20):
        px = np.c_[rng.uniform(40, 1400, 20), rng.uniform(15, 145, 20)]
        h = homografia(px + rng.normal(0, 0.05, px.shape), _pasa(real, px))
        peor.append(np.abs(_pasa(h, ocho) - mm).max())
    cierto(np.median(peor) * 1000 < 8, f"con 20 puntos y 0.05 píxeles de ruido te equivocas {np.median(peor) * 1000:.1f} µm y debe ser menos de 8. Usa todos los puntos, no solo cuatro")


# ---------------------------------------------------------------- paso 3
def _peine_dibujado(base=0.0):
    """La línea sobre el peine, con las puntas redondeadas y una pizca de ruido, y dónde está de verdad cada esquina."""
    from calibra import ALTO, PASO, peine
    from geometria import Optica
    o = Optica(CFG["optica"])
    fila = _filas(lambda y: peine(y, base))
    fila = np.convolve(np.pad(fila, 5, "edge"), np.ones(11) / 11, "valid") + np.random.default_rng(3).normal(0, 0.02, 1440)
    cimas, valles = np.arange(-3, 4) * PASO, (np.arange(-3, 3) + 0.5) * PASO
    esq = [(*o.a_pixel(y, base + ALTO), True) for y in cimas] + [(*o.a_pixel(y, base), False) for y in valles]
    return fila, sorted((float(c), float(f), k) for c, f, k in esq)


@prueba("vertices")
def _():
    from calibra import vertices
    fila, esquinas = _peine_dibujado()
    r = algo(vertices(fila.copy()), "una lista de (columna, fila, ¿es cima?)")
    cierto(len(r) >= 11, f"el peine deja 11 esquinas completas y encontraste {len(r)}; pide al menos 11. " + ("¿Agregaste algo a `rectas` y a `salen`?" if not len(r) else "¿Alguna recta quedó en None?"))
    cierto(all(len(x) == 3 for x in r), "cada esquina lleva tres cosas: (columna, fila, ¿es cima?)")
    for c, f, cima in r:
        cierto(np.isfinite([c, f]).all(), "una esquina salió nan")
        c0, f0, cima0 = min(esquinas, key=lambda e: abs(e[0] - c))
        cierto(abs(c - c0) < 0.5, f"la esquina de la columna {c0:.1f} te dio {c:.1f}: a más de media columna. Las rectas se cruzan en (b2 − b1) ÷ (m1 − m2)")
        cierto(abs(f - f0) < 0.3, f"la esquina de la columna {c0:.0f} está en la fila {f0:.1f} y te dio {f:.1f}. Evalúa una de las dos rectas donde se cruzan; no uses la punta que se ve")
        cierto(bool(cima) == cima0, f"la esquina de la columna {c0:.0f} es {'una cima' if cima0 else 'un valle'} y dijiste lo contrario. La fila 0 está arriba: si la primera recta baja de número de fila, la altura va subiendo")
    con_hueco = fila.copy()
    a = int(esquinas[5][0])
    con_hueco[a + 10:a + 52] = NAN                            # casi todo un flanco sin línea, y lo poco que queda, mal visto
    con_hueco[a + 52:a + 75] += np.linspace(0, 8, 23)
    try:
        r = vertices(con_hueco)
    except NotImplementedError:
        raise
    except Exception as e:  # noqa: BLE001
        cierto(False, f"un flanco casi sin puntos hizo tronar la función ({type(e).__name__}). Con 30 puntos o menos no hay recta: agrega None")
    malas = [c for c, *_ in r if min(abs(c - e[0]) for e in esquinas) > 1.5]
    cierto(not malas and len(r) == 9, f"con un flanco casi sin puntos diste {len(r)} esquinas y deben quedar 9{f', con {len(malas)} en un lugar falso' if malas else ''}. Con 30 puntos o menos agrega None: esa recta no es de fiar, y sus dos esquinas se pierden")


# ---------------------------------------------------------------- paso 4
@prueba("nube")
def _():
    from mide import Y, nube
    h = _h()
    placa = _filas(lambda y: 0.3 + 0.02 * y)
    filas = np.array([placa] * 7)
    filas[1, 700:720] = NAN                                   # un hueco de 20 columnas: 0.94 mm
    filas[2, 190:] = NAN                                      # solo 190 puntos
    filas[3] = NAN
    filas[4, :500] = NAN                                      # la mitad izquierda no se vio
    filas[6, 900:] = NAN                                      # de la columna 900 en adelante no se vio
    antes = filas.copy()
    z = np.asarray(algo(nube(filas, h), "una tabla de alturas"), float)
    cierto(z.shape == (7, len(Y)), f"con 7 perfiles la tabla debe ser de 7 × {len(Y)} (un renglón por perfil, una columna por cada valor de Y) y la tuya es de {z.shape}")
    igual(np.isnan(filas), np.isnan(antes), "la tabla que recibes, después de usarla", "la cambiaste: trabaja en una copia")
    en = lambda i, y: float(z[i, np.abs(Y - y).argmin()])
    casi([en(0, y) for y in (-30.0, 0.0, 30.0)], (-0.3, 0.3, 0.9), 0.005, "una placa inclinada, en y = −30, 0 y 30", "mm", "la altura de cada punto se busca en su y, no en su número de columna")
    y0, y1 = -0.9, -0.02                                      # lo que tapan las columnas 700 a 719
    dentro = (Y > y0 + 0.15) & (Y < y1 - 0.15)
    cierto(np.isnan(z[1, dentro]).all(), f"el perfil 1 no tiene línea entre y = {y0} y {y1}, y ahí pusiste alturas. np.interp une los dos lados con una recta: inventa placa sana. Donde el punto medido más cercano queda a más de 0.075 mm, va nan")
    cierto(np.isfinite(z[1, (Y < y0 - 0.15) | (Y > y1 + 0.15)]).all(), "en el perfil 1 solo falta un pedacito, y borraste de más: lo que sí se vio se queda")
    cierto(np.isnan(z[2]).all(), "el perfil 2 solo tiene 190 puntos: con menos de 200 no se usa, va todo en nan")
    cierto(np.isnan(z[3]).all(), "el perfil 3 no tiene un solo punto: va todo en nan, sin tronar")
    cierto(np.isnan(z[4, Y < -10.7]).all(), "en el perfil 4 no se vio la izquierda y pusiste alturas ahí. Fuera de los datos, np.interp repite la última: también va nan. Si ya tachas lo que queda lejos, revisa que ninguna distancia te salga negativa: el índice 0 menos 1 es el último punto")
    cierto(np.isfinite(z[4, Y > -10.2]).all(), "en el perfil 4 la derecha sí se vio y la borraste")
    cierto(np.isnan(z[6, Y > 8.9]).all(), "el perfil 6 no tiene línea del lado derecho, y ahí pusiste alturas. np.interp repite el último valor hasta la orilla. Mira al vecino de los dos lados, y quédate con el más cercano")
    cierto(np.isfinite(z[6, Y < 8.0]).all(), "en el perfil 6 la izquierda sí se vio y la borraste")
    casi(z[5], z[0], 1e-6, "dos perfiles iguales", "mm")
    escalon = _filas(lambda y: np.where(y > 10, 3.0, 0.0))
    z = np.asarray(nube(np.array([escalon]), h), float)
    casi((en(0, 5.0), en(0, 15.0)), (0.0, 3.0), 0.01, "un escalón de 3 mm: abajo y arriba", "mm", "pasa cada punto con tu a_mm, columna y fila")


# ---------------------------------------------------------------- paso 5
def _dos_placas(n=40, chueca=0.0):
    """Dos placas dobladas cada una por su lado, con un cordón de 1.5 mm. Cada perfil llega un poco más arriba que el anterior."""
    from mide import Y
    izq, der, sube = np.tan(np.radians(0.5)), np.tan(np.radians(0.2)), np.linspace(0, 0.4, n)[:, None]
    placa = np.where(Y < 0, izq * -Y, der * Y) + chueca * Y
    return Y, placa + sube + _cordon(Y)


@prueba("enderezar")
def _():
    from mide import enderezar
    Y, z = _dos_placas()
    antes = z.copy()
    r = np.asarray(algo(enderezar(z), "una tabla de alturas sobre la placa"), float)
    cierto(r.shape == z.shape, f"debe ser del mismo tamaño que z, {z.shape}, y la tuya es de {r.shape}")
    igual(z, antes, "la tabla que recibes, después de usarla", "la cambiaste: trabaja en una copia")
    placa = (np.abs(Y) > 8) & (np.abs(Y) < 31)
    for lado, que in ((-1, "izquierda, doblada 0.5°"), (1, "derecha, doblada 0.2°")):
        lejos = float(np.nanmax(np.abs(r[:, placa & (Y * lado > 0)])))
        cierto(lejos < 0.01, f"la placa {que}, debe quedar en 0 y se queda hasta a {lejos:.3f} mm (se acepta 0.01). " + (
            "Cada placa se dobló por su lado y cada perfil llega a otra altura: va una recta por lado y por perfil"))
    casi(np.nanmax(r, 1)[[0, -1]], (1.5, 1.5), 0.01, "lo más alto del cordón, en el primer perfil y en el último", "mm", "la recta se saca lejos del cordón, y se le resta también al cordón")
    Y, chueca = _dos_placas(chueca=2 / 56)
    casi(np.nanmax(np.abs(enderezar(chueca)[:, placa])), 0.0, 0.01, "con todo el conjunto inclinado 2 mm de lado a lado, lo que le queda a la placa", "mm")
    Y, sucia = _dos_placas()
    for a in (14.0, 25.0, -17.0, -27.5):
        sucia[:, (Y > a) & (Y < a + 1.5)] += 2.0              # salpicaduras de 1.5 mm de ancho y 2 de alto
    sucia[:, (Y > 27.0) & (Y < 28.0)] = NAN
    r = np.asarray(enderezar(sucia), float)
    cierto(np.array_equal(np.isnan(r), np.isnan(sucia)), "con un hueco de 1 mm en la placa, se te borró lo demás: un nan se contagió. Usa np.nanmedian, y no toques lo que sí se vio")
    limpio = placa & (np.abs(Y) > 10) & (np.abs(Y) < 13)
    lejos = float(np.nanmax(np.abs(r[:, limpio]))) if np.isfinite(r[:, limpio]).any() else NAN
    cierto(lejos < 0.02, f"con cuatro salpicaduras de 2 mm pegadas y un hueco, la placa se movió {lejos:.3f} mm y se acepta 0.02. " + (
        "Un nan se contagió: usa las funciones nan… de numpy" if np.isnan(lejos) else "El promedio se deja jalar por un punto muy alto; la mediana, no"))


@prueba("orillas")
def _():
    from mide import Y, orillas
    h = np.array([_cordon(Y, ancho=a) for a in (9.0, 10.0, 11.0)])
    r = algo(orillas(h, 0.0), "dos listas: [izquierda, derecha]")
    cierto(len(r) == 2 and all(np.shape(x) == (3,) for x in r), "con 3 perfiles debe regresar dos listas de 3 números: [izquierda, derecha]")
    casi(r[0], (-4.5, -5.0, -5.5), 0.1, "la orilla izquierda de cordones de 9, 10 y 11 mm de ancho", "mm", "va del centro hacia afuera: del lado izquierdo, y es negativa. Regresa milímetros (Y), no índices. Si te quedas en donde pasa por 0.15, sigue la recta hasta 0: 2 × y15 − y30")
    casi(r[1], (4.5, 5.0, 5.5), 0.1, "la orilla derecha de los mismos", "mm", "donde pasa por 0.15 todavía hay cordón: sigue la recta que traía desde 0.30 hasta llegar a 0. Es 2 × y15 − y30")
    r = orillas(np.array([_cordon(Y, c=7.0)]), 7.0)
    casi((r[0][0], r[1][0]), (2.0, 12.0), 0.1, "un cordón de 10 mm con su centro en y = 7", "mm", "busca del centro hacia afuera, y el centro es c, no 0")
    ruido = np.random.default_rng(4).normal(0, 0.01, (30, len(Y)))
    r = orillas(_cordon(Y) + 0.05 + ruido, 0.0)
    casi((np.median(r[0]), np.median(r[1])), (-5.1, 5.1), 0.2, "con la placa 0.05 mm arriba y un poco de ruido", "mm", "ahí la altura nunca llega a 0. Busca dónde baja de 0.30 y de 0.15")
    sucio = _cordon(Y)[None].copy()
    sucio[0, (Y > 15) & (Y < 17)] = 1.0
    r = orillas(sucio, 0.0)
    casi((r[0][0], r[1][0]), (-5.0, 5.0), 0.1, "con una salpicadura en la placa, a 15 mm del centro", "mm", "la orilla es el primer lugar donde baja, saliendo del centro")


# ---------------------------------------------------------------- paso 6
def _con_poro(diam, largo=None, hondo=1.4, vacio=False, s0=10.0, y0=0.5, paso=0.1, n=200):
    """La parte del cordón (a menos de 4 mm del centro) con un hoyo de paredes rectas."""
    from mide import Y
    y, s = Y[np.abs(Y) < 4], np.arange(n)[:, None] * paso
    h = np.tile(_cordon(y), (n, 1)) + np.random.default_rng(8).normal(0, 0.01, (n, len(y)))
    dentro = ((s - s0) / ((largo or diam) / 2)) ** 2 + ((y - y0) / (diam / 2)) ** 2 < 1
    h[dentro] = NAN if vacio else h[dentro] - hondo
    return h


@prueba("poros")
def _():
    from mide import buscar_poros
    todos = np.ones(200, bool)
    casi(algo(buscar_poros(_con_poro(0.0001), todos, 0.1), "milímetros"), 0.0, 1e-9, "un cordón sin poros", "mm", "si no hay ninguno es 0. Y el cordón baja suave hacia las orillas: compara contra sus vecinos, no contra una altura fija. Si ya lo haces, borra los puntos sueltos con ndi.binary_opening")
    for d in (1.3, 1.8, 2.5):
        casi(buscar_poros(_con_poro(d), todos, 0.1), d, 0.25, f"un poro de {d} mm", "mm", "es lo que mide el hueco en mm: a lo largo, perfiles × paso; a lo ancho, columnas × DY. La mayor de las dos")
    casi(buscar_poros(_con_poro(1.8, hondo=0.7), todos, 0.1), 1.8, 0.25, "un poro de 1.8 mm, de solo 0.7 de hondo y en lo alto del cordón", "mm", "su fondo queda más alto que la orilla del cordón, y aun así es un hoyo: compara contra sus vecinos, no contra una altura fija")
    casi(buscar_poros(_con_poro(1.8, vacio=True), todos, 0.1), 1.8, 0.25, "un hueco de 1.8 mm donde la cámara no vio nada", "mm", "un nan también es hueco: el borde del poro tapa su fondo")
    casi(buscar_poros(_con_poro(1.2, largo=3.0), todos, 0.1), 3.0, 0.25, "un poro alargado: 3 mm a lo largo y 1.2 a lo ancho", "mm", "se regresa la dimensión mayor. A lo largo, cada perfil vale `paso`")
    casi(buscar_poros(_con_poro(1.8, largo=4.0, paso=0.2), todos, 0.2), 4.0, 0.4, "otro, con un perfil cada 0.2 mm", "mm", "usa el `paso` que te dan")
    dos = _con_poro(1.3, s0=5.0)
    dos[100:] = _con_poro(2.5, s0=5.0)[:100]
    casi(buscar_poros(dos, todos, 0.1), 2.5, 0.25, "dos poros separados, de 1.3 y de 2.5 mm", "mm", "cada hueco se mide por su cuenta y gana el más grande: ndi.label los separa")
    punto = _con_poro(0.0001)
    punto[50, 60], punto[90, 100:102], punto[120:122, 30] = NAN, -1.0, NAN
    casi(buscar_poros(punto, todos, 0.1), 0.0, 1e-9, "puntos sueltos sin medida o mal medidos", "mm", "un hueco de verdad llena al menos un cuadro de 3 × 3 puntos: ndi.binary_opening borra lo más chico")
    lejos = todos.copy()
    lejos[60:140] = False
    casi(buscar_poros(np.where(lejos[:, None], _con_poro(2.5), NAN), lejos, 0.1), 0.0, 1e-9, "un hueco que cae en los perfiles que no cuentan (lejos = falso)", "mm", "esos perfiles se quitan: ya se reportaron como soldadura que falta")


# ---------------------------------------------------------------- paso 7
def _pieza(alturas, n):
    """n perfiles perfectos de una pieza pareja, sin grano. Con 15 de banda vacía antes y 15 después."""
    banda = _filas(lambda y: np.full(len(y), -6.0))
    return np.array([banda] * 15 + [_filas(alturas)] * n + [banda] * 15)


@prueba("medir", tope=40)
def _():
    import pico
    from mide import medir
    from pieza import Pieza
    from sensor_sim import CamaraSim
    h, banda = _h(), _filas(lambda y: np.full(len(y), -6.0))
    foto = lambda p: np.array([pico.extraer(x)[0] for x in CamaraSim(CFG, semilla=3).pasar(p)])

    r = algo(medir(np.array([banda] * 80), h, 0.1), "dos cosas: (Medida, sobre)")
    casi(r[0].largo, 0.0, 1e-9, "la banda vacía: el largo", "mm", "`hay` dice qué perfiles tocaron pieza: ninguno")
    casi(medir(_pieza(_cordon, 180), h, 0.1)[0].largo, 18.0, 0.05, "180 perfiles con pieza, uno cada 0.1 mm: el largo", "mm", "cuántos perfiles tocaron pieza × paso")
    casi(medir(_pieza(_cordon, 180), h, 0.2)[0].largo, 36.0, 0.05, "los mismos 180, con un perfil cada 0.2 mm: el largo", "mm", "el paso no siempre es 0.1")

    buena = foto(Pieza("buena", largo=30))
    m, sobre = medir(buena, h, 0.1)
    casi(m.largo, 30.0, 0.11, "una pieza de 30 mm, con su grano: el largo", "mm")
    casi(m.alto, 1.56, 0.03, "la misma: el alto", "mm", "el cordón mide 1.5 y sus escamas suben 0.06. En cada perfil toma el punto más alto entre las columnas `cordon`, y de todos, el percentil 99")
    casi(m.ancho, 10.05, 0.1, "la misma: el ancho", "mm", "orilla derecha menos izquierda")
    casi(m.socavado, 0.02, 0.03, "la misma, que no tiene mordida: el socavado", "mm", "se busca solo en las columnas `pie`, y hacia abajo de la placa")
    casi(m.poro, 0.0, 1e-9, "la misma: el poro", "mm")
    casi(medir(foto(Pieza("mordida", [("socavado", 8, 22, 0.75, 1)], largo=30)), h, 0.1)[0].socavado, 0.74, 0.03, "una pieza con una mordida de 0.75: el socavado", "mm", "lo más hondo de cada perfil, con el signo cambiado; un filtro de mediana de 11; y el mayor")

    larga = np.array(list(buena[:320]) + list(buena[20:320]) + list(buena[320:]))       # 60 mm: la misma, dos veces
    picuda, rayada = larga.copy(), larga.copy()
    picuda[200, 715:724] -= 36.0                              # un solo perfil con un punto 3 mm arriba
    m = medir(picuda, h, 0.1)[0]
    casi(m.alto, 1.56, 0.04, "una pieza de 60 mm con un solo punto falso, 3 mm arriba: el alto", "mm", "el máximo le cree a ese punto. El percentil 99 deja fuera al 1 % más alto")
    rayada[200, 827:833] += 15.0                              # un solo perfil con una zanja falsa junto al cordón
    m = medir(rayada, h, 0.1)[0]
    casi(m.socavado, 0.02, 0.04, "la misma, con una zanja falsa en un solo perfil: el socavado", "mm", "antes de tomar el mayor, pasa la lista por ndi.median_filter(…, 11): una zanja de un perfil no cuenta")

    corta = np.array(list(buena[:320]) + list(buena[20:320]) * 4 + list(buena[320:]))   # 150 mm
    corta[700:712, 827:833] += 15.0                           # una mordida de verdad, pero de 12 perfiles: 0.8 % de la pieza
    m = medir(corta, h, 0.1)[0]
    cierto(m.socavado > 0.5, f"una pieza de 150 mm con una mordida honda de 1.2 mm de largo: el socavado te dio {m.socavado:.2f} y debe pasar de 0.5. El percentil 99 tira justo lo que buscas: usa la mediana móvil y luego el mayor")

    zanja = larga.copy()
    zanja[100:300, 1170:1180] += 15.0                         # una raya en la placa, a 21 mm del cordón
    m = medir(zanja, h, 0.1)[0]
    casi(m.socavado, 0.02, 0.04, "la misma, con una raya en la placa a 21 mm del cordón: el socavado", "mm", "el socavado es la mordida junto al cordón: mira solo las columnas `pie`")

    ancho = medir(_pieza(lambda y: _cordon(y, 1.5, 16.0), 200), h, 0.1)[0]
    casi(ancho.socavado, 0.0, 1e-9, "un cordón de 16 mm, tan ancho que cubre la orilla: el socavado", "mm", "salió negativo: ahí no hay mordida, hay cordón. Nunca baja de 0")
    casi(ancho.ancho, 16.0, 0.15, "el mismo: el ancho", "mm")
    falta = np.array([banda] * 15 + [_filas(_cordon)] * 110 + [_filas(lambda y: -4.0 * np.clip(1 - np.abs(y) / 4, 0, None))] * 300 + [_filas(_cordon)] * 110 + [banda] * 15)
    m = medir(falta, h, 0.1)[0]
    casi((m.alto, m.ancho), (1.5, 10.0), 0.1, "una pieza a la que le faltan 30 mm de soldadura a la mitad: alto y ancho de lo que sí hay", "mm", "se miden solo los perfiles de `lejos`: donde no hay cordón no hay nada que medir")


# ---------------------------------------------------------------- paso 8
@prueba("limites")
def _():
    from norma import limites
    r = algo(limites("C", 6.0, 10.0), "un diccionario")
    cierto(isinstance(r, dict) and set(r) == {"alto", "socavado", "poro"}, f"debe regresar un diccionario con alto, socavado y poro, y el tuyo trae {', '.join(map(str, r)) if isinstance(r, dict) else type(r).__name__}")

    def revisa(nivel, t, b, alto, socavado, poro, pista=""):
        x = limites(nivel, t, b)
        for k, v in (("alto", alto), ("socavado", socavado), ("poro", poro)):
            casi(x[k], v, 1e-9, f"nivel {nivel}, placa de {t:g} mm y cordón de {b:g}: el límite de {k}", "mm", pista)
    revisa("C", 6.0, 10.0, 2.5, 0.5, 1.2, "alto: 1 + k × ancho. Socavado y poro: k × espesor. Cada uno con su tope")
    revisa("C", 4.0, 8.0, 2.2, 0.4, 0.8, "el socavado y el poro dependen del espesor; el alto, del ancho del cordón")
    revisa("C", 20.0, 60.0, 7.0, 0.5, 2.0, "la norma dice «tanto, pero nunca más de»: se queda el menor entre la cuenta y el tope")
    revisa("B", 6.0, 10.0, 2.0, 0.3, 0.0, "el nivel B no acepta ningún poro: su límite es 0")
    revisa("D", 6.0, 10.0, 3.5, 1.0, 1.8, "cada nivel tiene su renglón en FACTORES")


@prueba("decidir")
def _():
    from mide import Medida
    from norma import decidir
    sana = dict(largo=300.0, alto=1.56, ancho=10.05, socavado=0.02, poro=0.0, sin_soldar=0.0, invalidos=0.01, invalidos_pie=0.0)

    def sale(caso, debe, dice=(), perdidos=0, cfg=CFG, pista="", **cambios):
        r = algo(decidir(Medida(**(sana | cambios)), cfg, perdidos), "dos cosas: (resultado, lista de causas)")
        cierto(isinstance(r, tuple) and len(r) == 2, "debe regresar dos cosas: (resultado, lista de causas)")
        cierto(r[0] == debe, f"{caso}: te dio {r[0]} y debe dar {debe}" + (f". {pista}" if pista else ""))
        cierto(isinstance(r[1], list) and bool(r[1]) == (debe != "OK"), f"{caso}: las causas deben ser una lista, {'vacía' if debe == 'OK' else 'con al menos un texto que diga por qué'}")
        for d in dice:
            cierto(any(d in str(c) for c in r[1]), f"{caso}: ninguna causa dice «{d}», y quien la lea tiene que saber qué fue y cuánto. Tus causas: {r[1]}")
        return r[1]
    sale("una pieza sana", "OK")
    sale("socavado de 0.47, con límite 0.50 y guarda 0.05", "NG", ("socavado", "0.47"), socavado=0.47, pista="Se acepta hasta 0.45: al límite se le resta la guarda")
    sale("socavado de 0.44", "OK", socavado=0.44)
    sale("un poro de 1.70, con límite 1.20", "NG", ("poro", "1.70"), poro=1.70)
    sale("un cordón de 2.60 de alto, con límite 2.51", "NG", ("alto", "2.60"), alto=2.60)
    sale("faltan 7.6 mm de soldadura", "NG", ("7.6",), sin_soldar=7.6, pista="Mira m.sin_soldar: más de 0.5 mm no pasa")
    c = sale("dos defectos a la vez, socavado de 0.74 y poro de 1.70", "NG", ("socavado", "0.74", "poro", "1.70"), socavado=0.74, poro=1.70)
    cierto(len(c) == 2, f"dos defectos a la vez: debe haber dos causas y hay {len(c)}. No te salgas en la primera")

    duda = "Primero se duda del sistema: si no se midió bien, no se aprueba ni se rechaza"
    sale("una pieza de 300 que midió 304", "SIN MEDIDA", largo=304.0, pista=duda)
    sale("una pieza de 300 que midió 296", "SIN MEDIDA", largo=296.0, pista="También cuando sale corta")
    sale("una que midió 301.5, con tolerancia de 2", "OK", largo=301.5)
    sale("13 % de los puntos perdidos", "SIN MEDIDA", invalidos=0.13, pista=duda)
    sale("la orilla del cordón sin ver en 16 % de un tramo", "SIN MEDIDA", invalidos_pie=0.16, pista="El límite es calidad.pie_max")
    sale("un disparo sin foto", "SIN MEDIDA", perdidos=1, pista="Mira `perdidos`")
    sale("la pieza mide 304 y además trae una mordida de 0.80", "SIN MEDIDA", largo=304.0, socavado=0.80, pista="Primero se duda del sistema: pasa esas preguntas arriba de los defectos")
    for k in sana:
        sale(f"{k} en nan", "SIN MEDIDA", pista="nan > límite es falso: si no lo preguntas aparte, pasa. math.isfinite", **{k: NAN})
    sale("una Medida recién creada, sin medir nada", "SIN MEDIDA", **{k: NAN for k in sana})
    sale("una pieza a medio ver (296 mm) y además con un poro de 1.70", "SIN MEDIDA", largo=296.0, poro=1.70, pista="El largo se revisa antes que los defectos: lo que mediste de una pieza a medias no vale")
    sale("la orilla sin ver y un poro de 1.70", "SIN MEDIDA", invalidos_pie=0.5, poro=1.70, pista="Las dudas van antes que los defectos")

    otra = copy.deepcopy(CFG)
    otra["calidad"].update(nivel="B", incertidumbre=0.02)
    otra["pieza"]["largo"] = 60.0
    sale("con nivel B y un poro de 0: el límite es 0", "OK", cfg=otra, largo=60.0, pista="0 menos la guarda da negativo, y nada pasaría nunca: el límite con guarda no baja de 0")
    sale("con nivel B, socavado de 0.29", "NG", ("socavado",), cfg=otra, largo=60.0, socavado=0.29, pista="El nivel, el espesor, el largo y la guarda salen de cfg")


# ---------------------------------------------------------------- el programa completo, con la celda como está hoy
@prueba("mundo")
def _():
    import calibra, mide, norma  # noqa: E401, F401 — que tus archivos se dejen leer
    import pico
    from sensor_sim import CamaraSim
    faltan = [x for x in ("visor/servidor.py", "visor/pagina/index.html", "visor/demos/demo.jsonl.gz", "visor/demos/calibracion.jsonl.gz", "mundo/patron.py", "mundo/lote.py",
                          "mundo/plano.toml", "pipeline/config.toml", "pipeline/pico.py") if not (RAIZ / x).exists()]
    cierto(not faltan, f"al kit le faltan archivos: {', '.join(faltan)}. Vuelve a descomprimirlo")
    cam = CamaraSim(CFG, semilla=2)
    nada = np.zeros(len(cam.y), bool)
    fila = np.nanmean([pico.extraer(cam.cuadro(np.full(len(nada), 1.5), np.full(len(nada), 0.3), nada))[0] for _ in range(10)])
    casi(fila, cam.o.a_pixel(0.0, 1.5)[1], 0.05, "lo de la estación anterior: en qué fila sale una placa a 1.5 mm", "", "geometria.py, sensor_sim.py y pico.py ya vienen resueltos: si los cambiaste, uv run mundo/reiniciar.py los regresa")


@prueba("bloque")
def _():
    from patron import con_calibracion, fotos, guardada, medir_patron
    h = guardada()
    cierto(h is not None, "no hay una calibración guardada. Hazla: uv run correr.py calibra")
    cam, tomas = fotos()
    r = medir_patron(cam, tomas, con_calibracion(h))
    casi(r.bloque, 3.0, 0.03, "con la calibración guardada, el bloque de 3 mm", "mm")


@prueba("lote", tope=90)
def _():
    from lote import LOTE, filas_de, tu_config
    from mide import medir
    from mundo import camara
    from norma import decidir
    from patron import guardada
    h, cfg, mal = guardada(), tu_config(), []
    cierto(h is not None, "no hay una calibración guardada. Hazla: uv run correr.py calibra")
    for i, (pieza, toca) in enumerate(LOTE, 1):
        r, causas = decidir(medir(filas_de(camara(cfg, semilla=20 + i), pieza), h, cfg["banda"]["pulso"])[0], cfg, 0)
        if r != toca:
            mal.append(f"la {i}, «{pieza.nombre}», salió {r}{f' ({causas[0]})' if causas else ''} y le toca {toca}")
    cierto(not mal, "; ".join(mal))


@prueba("plano")
def _():
    from geometria import leer_config
    plano, c = tomllib.loads((RAIZ / "mundo" / "plano.toml").read_text()), leer_config()
    distintos = sum(c[s][k] != plano[s][k] for s, k in (("calidad", "nivel"), ("pieza", "espesor"), ("pieza", "largo"), ("calidad", "incertidumbre"), ("optica", "angulo")))
    cierto(not distintos, f"pipeline/config.toml y el plano de la pieza no dicen lo mismo: {'hay un dato distinto' if distintos == 1 else f'hay {distintos} datos distintos'}. Ábrelos juntos y compáralos. El plano está en mundo/plano.toml, y es el que manda")
