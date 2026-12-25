"""Las pruebas de la estación. Puedes leerlas: dicen exactamente qué se le pide a cada función."""
import copy
import time

import numpy as np

from taller.probar import CFG, RAIZ, algo, casi, cierto, igual, prueba, rms

NAN = float("nan")
FILA_UM = 82.33                                              # lo que vale una fila en altura, en µm


def _con(**cambios):
    """La configuración de fábrica, con otros números en [optica]."""
    c = copy.deepcopy(CFG)
    c["optica"].update(cambios)
    return c


def _lente(**cambios):
    """Una Optica con las cuentas del paso 1 puestas a mano: así las demás pruebas no esperan a la tuya."""
    from geometria import Optica
    o = Optica.__new__(Optica)
    o.c = _con(**cambios)["optica"]
    a = np.radians(o.c["angulo"])
    o.sen, o.cos, o.distancia, o.f_px = float(np.sin(a)), float(np.cos(a)), 367.19, 7775.789
    o.px = o.c["campo"] / o.c["columnas"]                    # también los que tu optica() guarda: así a_pixel puede usarlos
    o.fila_mm = o.px / o.sen
    return o


# ---------------------------------------------------------------- paso 1
@prueba("optica")
def _():
    from geometria import Optica
    o = Optica(CFG["optica"])
    casi(o.sen, 0.57358, 1e-4, "self.sen, con 35°", "", "el seno y el coseno se sacan en radianes: primero math.radians")
    casi(o.cos, 0.81915, 1e-4, "self.cos, con 35°")
    casi(o.aumento, 0.073059, 1e-5, "self.aumento, con un sensor de 1,440 × 0.00345 mm y 68 mm de campo", "", "es el tamaño del sensor entre lo que se ve de la pieza")
    casi(o.distancia, 367.19, 0.05, "self.distancia", "mm", "focal × (1 + 1 ÷ aumento)")
    casi(o.px * 1000, 47.222, 0.001, "self.px × 1000: lo que ve un píxel a lo ancho", "µm", "self.px va en mm: el campo entre las columnas")
    casi(o.fila_mm * 1000, 82.33, 0.01, "self.fila_mm × 1000: lo que ve una fila a lo alto", "µm", "es px entre el seno del ángulo")
    otra = Optica(_con(angulo=45.0, focal=16.0, campo=100.0, columnas=2000)["optica"])
    casi((otra.sen, otra.aumento, otra.distancia, otra.px, otra.fila_mm), (0.70711, 0.069, 247.884, 0.05, 0.070711), 0.001,
         "con otra cámara (45°, focal de 16, campo de 100 y 2,000 columnas), (sen, aumento, distancia, px, fila_mm)", "", "usa lo que viene en c, no los números de esta celda")


# ---------------------------------------------------------------- paso 2
@prueba("a_pixel")
def _():
    o = _lente()
    casi(algo(o.a_pixel(0.0, 0.0), "(columna, fila)"), (719.5, 79.5), 1e-6, "el punto (0, 0)", "", "va en el centro de la foto. Con 1,440 columnas, de la 0 a la 1,439, el centro es 719.5")
    fila = o.a_pixel(0.0, 3.0)[1]
    cierto(fila < 79.5, f"3 mm arriba de la placa: te dio la fila {fila:.1f} y debe quedar arriba de la 79.5. En una foto la fila 0 está arriba: si la pieza sube, el número baja")
    casi(79.5 - fila, 36.68, 0.02, "cuántas filas sube la línea con 3 mm", "filas", "lo que se ve de lado es z × seno, y está a distancia − z × coseno del lente. Si te dio 36.4, dividiste entre fila_mm: esa cuenta no ve que la pieza, al subir, se acerca a la cámara")
    casi(o.a_pixel(0.0, -6.0)[1], 151.42, 0.02, "la fila de un punto 6 mm abajo de la placa")
    casi(o.a_pixel(10.0, 0.0)[0] - 719.5, 211.76, 0.02, "cuántas columnas se corre un punto a 10 mm del centro", "columnas", "f_px × y ÷ lo que hay del lente al punto")
    casi(o.a_pixel(10.0, 6.0)[0] - 719.5, 214.64, 0.02, "el mismo punto, 6 mm más arriba", "columnas", "lo que está más cerca de la cámara se ve más grande: divide entre distancia − z × coseno, no entre la distancia sola")
    c, f = o.a_pixel(np.array([-10.0, 0.0, 10.0]), np.array([0.0, 1.0, 0.0]))
    casi(c, (507.74, 719.5, 931.26), 0.02, "las columnas de tres puntos a la vez", "", "si usas numpy o cuentas simples, las listas salen gratis")
    casi(f, (79.5, 67.327, 79.5), 0.02, "las filas de esos tres puntos")
    casi(_lente(filas=400).a_pixel(0.0, 0.0), (719.5, 199.5), 1e-6, "el punto (0, 0), con una franja de 400 filas", "", "el centro sale de self.c, no lo escribas a mano")


# ---------------------------------------------------------------- paso 3
def _rango(t):
    i = np.flatnonzero(t)
    return "ninguno" if not len(i) else f"{len(i)} perfiles, del {i[0]} al {i[-1]}"


@prueba("sombra")
def _():
    from pieza import sombra
    zanja = np.zeros((200, 3))
    zanja[50:120, 1] = -2.0                                  # una zanja de 2 mm de hondo, solo en la columna 1
    zanja[:, 2] = 3.0                                        # otra columna, plana y más alta: no le hace sombra a nadie
    t = np.asarray(algo(sombra(zanja.copy(), 0.1, 35.0), "una tabla de verdadero o falso"))
    cierto(t.shape == zanja.shape, f"la tabla debe ser del tamaño de z, {zanja.shape}, y la tuya es {t.shape}")
    cierto(t.dtype == bool, f"la tabla debe ser de verdadero o falso (bool) y la tuya es {t.dtype}")
    cierto(not t[:, [0, 2]].any(), "la zanja está en la columna 1 y tapaste puntos de otra columna: compara cada punto con los de su misma columna")
    dice = _rango(t[:, 1])
    cierto(not t[106:120, 1].any(), f"zanja del perfil 50 al 119: tapaste {dice}. Ésos están junto a la otra pared. La cámara está del lado de lo que ya pasó: estorba el perfil de índice menor")
    cierto(abs(int(t[:, 1].sum()) - 14) <= 1 and t[50, 1], f"zanja de 2 mm, del perfil 50 al 119: tapaste {dice.replace("ninguno", "0 perfiles")}, y son 14, del 50 al 63: 2 × tan 35° = 1.4 mm. {'Revisa tres cosas: la tangente espera radianes, la vista sube paso ÷ tangente en cada perfil, y se compara con todos los de atrás, no solo con el vecino' if t.sum() else 'La pared del perfil 49 es más alta que el fondo. Si cada vuelta del for borra lo que marcó la anterior, usa |= en vez de ='}")
    sola = zanja[:, [0, 1]]                                  # sin la columna alta: lo más alto es 0 y lo más hondo, −2
    cierto(abs(int(np.asarray(sombra(sola.copy(), 0.1, 35.0)).sum()) - 14) <= 1, "la misma zanja en una placa a la altura 0: tapaste " + _rango(np.asarray(sombra(sola.copy(), 0.1, 35.0))[:, 1]).replace("ninguno", "0 perfiles") + ", y son 14. ¿Hasta qué k llega tu for? Depende de cuánto hay entre lo más alto y lo más hondo de z, no solo de lo más alto")
    cierto(not sombra(np.full((60, 3), 1.7), 0.1, 35.0).any(), "una placa plana, a 1.7 mm de altura, no se tapa nada: compara alturas entre sí, no contra cero")
    hondo = [int(np.asarray(sombra(zanja.copy(), 0.1, g)).sum()) for g in (20.0, 55.0)]
    cierto(abs(hondo[0] - 7) <= 1 and abs(hondo[1] - 28) <= 1, f"la misma zanja con la cámara a 20° y a 55°: tapaste {hondo[0]} y {hondo[1]} perfiles, y son 7 y 28. Mientras más acostada la cámara, más sombra")
    casi(np.asarray(sombra(zanja.copy(), 0.2, 35.0)).sum(), 7, 1, "la misma zanja con un perfil cada 0.2 mm", "perfiles", "cuenta milímetros, no perfiles: usa `paso`")
    poste = np.zeros((100, 1))
    poste[40] = 2.0                                          # algo delgado: su sombra cae lejos, no solo en el vecino
    casi(np.asarray(sombra(poste, 0.1, 35.0)).sum(), 14, 1, "un alambre de 2 mm de alto y un perfil de grueso", "perfiles tapados", "no basta con mirar al vecino: revisa también los de más atrás")
    t0 = time.process_time()                                 # solo cuenta lo que trabajó tu programa, no lo que esperó a la compu
    sombra(np.random.default_rng(1).uniform(-1, 1, (300, 1440)), 0.1, 35.0)
    cierto(time.process_time() - t0 < 3, "con 300 perfiles de 1,440 columnas tardas más de 3 segundos. Recorre las distancias con un for, no los puntos: z[:-k] y z[k:] comparan toda la tabla de una vez")


# ---------------------------------------------------------------- paso 4
def _fotos(z=0.0, rho=0.3, exposicion=100, n=40, tapado=None, semilla=2):
    """n fotos de una placa plana a la altura z. Promediadas, el grano casi se borra."""
    from sensor_sim import CamaraSim
    cam, uno = CamaraSim(_con(exposicion=exposicion), semilla), np.ones(CFG["optica"]["columnas"])
    return cam, np.array([algo(cam.cuadro(z * uno, rho * uno, np.zeros(len(uno), bool) if tapado is None else tapado), "la foto") for _ in range(n)])


@prueba("cuadro")
def _():
    cam, f = _fotos(n=2)
    igual((f[0].shape, str(f[0].dtype)), ((160, 1440), "uint8"), "la foto")
    for z in (0.0, 1.3, -2.0):
        cam, f = _fotos(z)
        luz, filas = f.mean((0, 2)) - f[:, :45].mean(), np.arange(160)
        cierto(luz.sum() > 5, "la foto sale negra: no hay línea. senal_ref ya es la parte del pozo que se llena, de 0 a 1: hacen falta los 255 niveles")
        cerca = np.abs(filas - luz.argmax()) <= 5
        casi((luz * filas)[cerca].sum() / luz[cerca].sum(), cam.o.a_pixel(0.0, z)[1], 0.1, f"en qué fila está el centro de la línea con la placa en z = {z}", "", "es la fila de o.a_pixel(y, z), con decimales. Redondea `centro`, no `fila`")
    tenue = _fotos(rho=0.003, n=10)[1]
    cierto(abs(float(tenue[:, 74:86].mean()) - 3.0) < 1.0, f"donde casi no regresa luz debe quedar el fondo, unos 3 niveles, y quedó en {tenue[:, 74:86].mean():.1f}: suma lo que ya había en img, una sola vez")
    luz_por_fila = lambda f: (f.mean((0, 2)) - f[:, :60].mean())[70:90]     # lo que hay de más sobre el fondo, cerca de la línea
    cam, f = _fotos(exposicion=60)
    casi(np.sqrt(np.average((np.arange(70, 90) - 79.5) ** 2, weights=luz_por_fila(f).clip(0))), cam.o.sigma, 0.06, "qué tan ancha es la línea (su desviación típica)", "filas", "la campana es exp(−((r − fila) ÷ sigma)² ÷ 2)")
    suma = [float(luz_por_fila(_fotos(exposicion=e)[1]).sum()) for e in (40, 80)]
    casi(suma[0], 255 * 0.34 * 0.4 * cam.o.sigma * np.sqrt(2 * np.pi), 7.0, "la luz de una columna con 40 µs, sumando sus filas", "niveles", "con 100 µs y reflectancia 0.3 se llena senal_ref = 0.34 del pozo; con 40 µs, el 40 % de eso. El pozo lleno son 255 niveles")
    casi(suma[1] / suma[0], 2.0, 0.08, "con el doble de exposición, cuántas veces más luz", "veces")
    casi(float(luz_por_fila(_fotos(rho=0.15, exposicion=80)[1]).sum()) / suma[1], 0.5, 0.04, "con la mitad de reflectancia, cuánta luz", "veces", "la señal también es proporcional a rho")
    llena = _fotos(exposicion=1500, n=3)[1]
    cierto(np.median(llena.max(1)) == 255, f"con 1,500 µs la línea debe quedar llena, en 255, y lo más brillante quedó en {np.median(llena.max(1)):.0f}. Si pasaste a uint8 antes del clip, los niveles dieron la vuelta")
    t = np.zeros(1440, bool)
    t[300:400] = True
    f = _fotos(tapado=t, n=5)[1]
    cierto(f[:, :, 310:390].max() <= 12, f"las columnas tapadas deben quedar en el fondo, a 12 niveles o menos, y hay uno de {f[:, :, 310:390].max()}")
    try:
        _fotos(z=-6.5, n=1)
    except IndexError:
        cierto(False, "con la placa 6.5 mm abajo, la línea queda pegada a la orilla de la foto y r pide filas que no existen: lee img con r.clip(0, c[\"filas\"] - 1)")
    f = _fotos(z=0.0, exposicion=40, n=60)[1][:, 79].astype(float)
    varia = float(np.median(f.std(0) / (f.mean(0) - 3)))
    cierto(0.45 < varia < 0.7, f"el brillo de un píxel de la línea varía {varia:.0%} de una foto a otra y debe variar alrededor de 57 %: es el grano del láser, multiplica por `grano`")


# ---------------------------------------------------------------- paso 5
@prueba("moteado")
def _():
    o = _lente()
    casi(algo(o.moteado(), "milímetros") * 1000, 21.5, 0.15, "el piso del moteado, × 1000", "µm", "la cuenta es λ (la longitud de onda) ÷ (2π · sen u · sen θ): u es el ángulo que abre el lente (medio diámetro entre la distancia) y θ, el de la cámara. Regresa mm")
    casi(_lente(numero_f=2.0).moteado() * 1000, 10.75, 0.1, "con el lente más abierto, f/2", "µm", "el diámetro del lente es focal ÷ número f")
    casi(_lente(angulo=60.0).moteado() * 1000, 14.24, 0.1, "con la cámara a 60°", "µm", "el otro seno es self.sen, el del ángulo de la cámara")


@prueba("perfiles_max")
def _():
    from geometria import perfiles_max
    casi(algo(perfiles_max(CFG), "perfiles por segundo"), 1227.2, 1, "160 filas y 100 µs de exposición", "por segundo", "leer tarda 187 + 3.924 × 160 = 815 µs, y mientras lee ya puede exponer la siguiente: manda lo más lento, no la suma")
    casi(perfiles_max(CFG, 400), 569.3, 1, "400 filas", "por segundo", "si te pasan `filas`, ésas mandan")
    casi(perfiles_max(CFG, filas=1080), 225.3, 1, "el sensor completo, 1,080 filas", "por segundo")
    casi(perfiles_max(_con(exposicion=2000)), 495.0, 1, "160 filas y 2,000 µs de exposición", "por segundo", "exponer tarda exposicion + muerto_us: ahora eso es lo más lento")
    casi(perfiles_max(_con(filas=80)), 1996.3, 2, "80 filas en la configuración", "por segundo", "sin `filas`, se usan las de cfg[\"optica\"]")


# ---------------------------------------------------------------- pasos 6 y 7
def _linea(real, alto=150.0, sigma=1.18, semilla=None, filas=160):
    """Una foto hecha a mano: una línea en la fila `real` de cada columna. Con `semilla` lleva el grano del láser."""
    real = np.asarray(real, float)
    img = alto * np.exp(-(((np.arange(filas)[:, None] - real) / sigma) ** 2) / 2)
    if semilla is None:
        return img.astype(np.uint8)
    rng = np.random.default_rng(semilla)
    return (img * rng.gamma(1 / 0.36, 0.36, img.shape) + rng.normal(3, 1, img.shape)).clip(0, 255).astype(np.uint8)


RAMPA = 79.5 + np.linspace(6, -6, 1440)


@prueba("parabola")
def _():
    from pico import parabola
    chica = np.zeros((9, 2), np.uint8)
    chica[3:6, 0], chica[3:6, 1] = (100, 200, 100), (100, 200, 180)
    f = np.asarray(algo(parabola(chica), "una fila por columna"), float)
    cierto(f.shape == (2,), f"con una foto de 9 filas y 2 columnas regresaste {f.shape} y debe ser una fila por columna: busca el máximo a lo largo de las filas, argmax(0)")
    casi(f[0], 4.0, 1e-6, "una columna con 100, 200, 100 en las filas 3, 4 y 5", "", "es pareja: el pico está justo en medio")
    casi(f[1], 4.3333, 1e-3, "una columna con 100, 200, 180 en las filas 3, 4 y 5", "", "se corre hacia el vecino que brilla más: (a − c) ÷ (2 × (a − 2b + c)), en decimales, no en uint8")
    error = rms(parabola(_linea(RAMPA)) - RAMPA) * FILA_UM
    cierto(error < 4, f"con una línea limpia el error típico te dio {error:.0f} µm y debe andar en 2. Con el píxel más brillante, sin fracciones, son 24. Revisa las cuentas con uint8")
    grano = np.mean([rms(parabola(_linea(RAMPA, 100, semilla=i)) - RAMPA) for i in range(8)]) * FILA_UM
    cierto(grano < 58, f"con grano el error típico te dio {grano:.0f} µm y debe andar cerca de 52")
    pareja = np.asarray(parabola(np.full((9, 1), 7, np.uint8)), float)
    cierto(np.isfinite(pareja).all() and 0 <= pareja[0] <= 2, f"una columna pareja, toda en 7: te dio {pareja[0]:.3g} y debe quedar entre 0 y 2. Aquí a − 2b + c da cero: no dividas entre cero")
    for donde, cual in ((0, "primera"), (8, "última")):
        orilla = np.zeros((9, 1), np.uint8)
        orilla[donde] = 200
        try:
            r = float(np.asarray(parabola(orilla), float)[0])
        except IndexError:
            r = NAN
        cierto(abs(r - donde) <= 2, f"con el píxel más brillante en la {cual} fila falta un vecino, y {'eso truena o da nan' if np.isnan(r) else f'te dio {r:.3g}'}. Usa clip para que k quede entre la fila 1 y la penúltima")


@prueba("extraer")
def _():
    from pico import extraer
    limpia = _linea(RAMPA)
    antes = limpia.copy()
    r = algo(extraer(limpia), "tres listas: (fila, brillo, dudoso)")
    cierto(isinstance(r, tuple) and len(r) == 3, "debe regresar tres cosas: (fila, brillo, dudoso)")
    fila, brillo, dudoso = (np.asarray(x) for x in r)
    cierto(all(x.shape == (1440,) for x in (fila, brillo, dudoso)), f"cada una lleva un valor por columna, 1,440, y las tuyas miden {fila.shape}, {brillo.shape} y {dudoso.shape}")
    igual(limpia, antes, "la foto que recibes, después de usarla", "la cambiaste: trabaja en una copia")
    cierto(not np.isnan(fila).any(), f"con una línea limpia dejaste {np.isnan(fila).sum()} columnas sin medir. ¿Tomaste la orilla de la misma línea como si fuera otra?")
    error = rms(fila - RAMPA) * FILA_UM
    cierto(error < 3, f"con una línea limpia el error típico te dio {error:.1f} µm y debe ser menos de 3. " + ("Si restaste 5 en uint8, los niveles chicos dieron la vuelta y valen 251: pásalos antes a decimales" if error > 50 else "Es el promedio de las filas, y cada una pesa según su luz"))
    igual(brillo.astype(int), limpia.max(0).astype(int), "el brillo", "es el valor del píxel más brillante de cada columna")

    errores = [rms(np.asarray(extraer(_linea(RAMPA, 100, semilla=i))[0]) - RAMPA) * FILA_UM for i in range(6)]
    cierto(np.mean(errores) < 25, f"con grano el error típico te dio {np.mean(errores):.0f} µm y debe ser 25 o menos. Usa los 7 píxeles alrededor del pico, y quítales antes 5 niveles de fondo (sin dejar negativos)")

    fila = extraer(_linea(np.full(40, 80.4), 40) + np.uint8(5))[0]
    casi(fila[0], 80.4, 0.03, "una línea en la fila 80.4 sobre un fondo de 5 niveles", "", "el fondo también pesa y jala el promedio hacia el centro de la ventana: quítale 5 niveles antes")
    fila = extraer(_linea(np.full(40, 80.4), 30))[0]
    casi(fila[0], 80.4, 0.03, "la misma línea, débil y sobre un fondo de 0", "", "al quitar los 5 niveles quedaron pesos negativos: déjalos en 0")

    rng = np.random.default_rng(3)
    fila, brillo, dudoso = extraer(rng.normal(3, 1, (160, 1440)).clip(0, 12).astype(np.uint8))
    cierto(np.isnan(fila).all(), f"una foto sin línea, puro fondo: diste una fila en {np.isfinite(fila).sum()} columnas. Si el pico no llega a UMBRAL, es nan")
    cierto(not np.asarray(dudoso).any(), "una foto sin línea no es dudosa: no hay dos líneas, no hay ninguna")
    fila = extraer(_linea(np.full(1440, 80.0), 13))[0]
    cierto(np.isnan(fila).all(), "una línea de 13 niveles no llega a UMBRAL = 14: debe ser nan")
    fila = extraer(_linea(np.full(1440, 80.0), 20))[0]
    cierto(np.isfinite(fila).all(), "una línea de 20 niveles sí pasa de UMBRAL = 14: debe medirse")

    for donde in (0.0, 2.0, 157.0, 159.0):
        cierto(np.isnan(extraer(_linea(np.full(40, donde)))[0]).all(), f"una línea en la fila {donde:.0f}, pegada a la orilla de la foto: no caben 3 filas de cada lado, así que es nan")
    for donde in (3.0, 156.0):
        cierto(np.isfinite(extraer(_linea(np.full(40, donde)))[0]).all(), f"una línea en la fila {donde:.0f}: ahí sí caben 3 filas de cada lado, así que se mide. Si borras con [k − 7 : …], cerca de la orilla sale un índice negativo: usa max(0, k − 7)")

    def dos(alto, otra, fila2=30.0):
        return extraer(np.maximum(_linea(np.full(40, 80.0), alto), _linea(np.full(40, fila2), otra)))
    fila, _, dudoso = dos(100, 220)
    cierto(np.isnan(fila).all() and np.all(dudoso), "la línea en la fila 80 con 100 niveles y un reflejo en la 30 con 220: el más brillante es el reflejo. Hay dos: es dudoso y nan")
    fila, _, dudoso = dos(200, 60)
    cierto(np.isnan(fila).all() and np.all(dudoso), "una línea de 200 niveles y otra de 60 a 50 filas: la segunda pasa de PARTE = 0.25 del brillo. No sabes cuál es la buena: dudoso y nan")
    fila, _, dudoso = dos(200, 60, 71.0)
    cierto(np.all(dudoso), "la segunda línea a 9 filas de la primera: está a más de LEJOS = 7, también es otra")
    fila, _, dudoso = dos(200, 40)
    cierto(np.isfinite(fila).all() and not np.any(dudoso), "una línea de 200 niveles y un brillo de 40: no llega a la cuarta parte, no estorba. Se mide y no es dudoso")
    fila, _, dudoso = dos(40, 13)
    cierto(np.isfinite(fila).all() and not np.any(dudoso), "una línea de 40 niveles y un brillo de 13: pasa de la cuarta parte pero no de UMBRAL. Es ruido: se mide y no es dudoso")
    pegada = np.zeros((160, 40), np.uint8)
    pegada[80], pegada[87] = 200, 120
    cierto(not np.any(extraer(pegada)[2]), "una luz a 7 filas justas del pico todavía cuenta como la misma línea: es otra a MÁS de LEJOS = 7")


# ---------------------------------------------------------------- el programa completo, con la celda como está hoy
@prueba("mundo")
def _():
    import sensor_sim  # noqa: F401 — que tu archivo se deje leer
    faltan = [x for x in ("visor/servidor.py", "visor/pagina/index.html", "visor/pagina/escena.js", "visor/pagina/escena/vendor/three/three-0.170.0-proy1.min.js",
                          "visor/demos/demo.jsonl.gz", "visor/demos/escalera.jsonl.gz", "mundo/placa.py", "pipeline/config.toml") if not (RAIZ / x).exists()]
    cierto(not faltan, f"al kit le faltan archivos: {', '.join(faltan)}. Vuelve a descomprimirlo")


@prueba("rapido")
def _():
    from pico import extraer
    foto, mejor, fin = _linea(RAMPA, 100, semilla=1), 9.0, time.perf_counter() + 2.0
    for _ in range(200):                                     # la mejor de muchas: si tu compu está ocupada, las demás no cuentan
        t = time.perf_counter()
        extraer(foto)
        mejor = min(mejor, time.perf_counter() - t)
        if mejor < 0.001 or time.perf_counter() > fin:
            break
    cierto(mejor < 0.0015, f"{mejor * 1000:.1f} ms por foto y aquí se acepta menos de 1.5 (en la línea hay 1): quita el for sobre las columnas")


_HOY = []


def _hoy():
    from placa import revisar
    if not _HOY:
        _HOY.append(revisar())
    return _HOY[0]


@prueba("luz")
def _():
    r = _hoy()
    cierto(r.fondo < 8, f"donde no hay línea debería estar casi negro y hay {r.fondo:.0f} niveles")
    cierto(r.brillo >= 40, f"la línea brilla {r.brillo:.0f} niveles y pide al menos 40")
    cierto(r.llenas < 0.05 and r.brillo <= 250, f"{r.llenas:.0%} de las columnas están llenas y se acepta menos de 5 %: ya no sabes cuánta luz hay")


@prueba("huecos")
def _():
    from placa import en_palabras
    r = _hoy()
    cierto(r.huecos < 0.02, f"se pierde {r.huecos:.1%} de las columnas y se acepta menos de 2 %. " + (en_palabras(r.donde).capitalize() if r.donde else "Están regados, sin un lugar fijo"))


@prueba("altura")
def _():
    r = _hoy()
    cierto(np.isfinite(r.escalon), "el bloque de 3 mm no se dejó medir")
    casi(r.escalon, 3.0, 0.1, "el bloque de 3 mm", "mm")


@prueba("ritmo")
def _():
    from geometria import leer_config, perfiles_max
    c = leer_config()
    da, pide = perfiles_max(c), c["banda"]["velocidad"] / c["banda"]["pulso"]
    cierto(da >= pide, f"la cámara da {da:,.0f} perfiles por segundo y la banda pide {pide:,.0f}: se van a perder fotos")
