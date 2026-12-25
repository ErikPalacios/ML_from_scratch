"""Las pruebas de la estación. Puedes leerlas: dicen exactamente qué se le pide a cada función."""
import contextlib
import copy
import io
import logging
import re
import socket
import threading
import time

import numpy as np

from taller.probar import CFG, Falta, algo, casi, cierto, igual, prueba, truena

NAN = float("nan")
PLC = "127.0.0.1"


def _nada_mas(e, regs, que):
    """Los registros en los que escribió, para avisar si tocó alguno que no era suyo."""
    otros = sorted({r + i for viaje, r, v in e.c.viajes if viaje == "escribe" for i in range(len(v))} - set(regs))
    cierto(not otros, f"{que} escribió también en el registro {', '.join(map(str, otros))}, y ése no le toca")


# ---------------------------------------------------------------- paso 1
@prueba("latir")
def _():
    from enlace_plc import LATIDO
    from espia import enlace_espia
    for empieza in (0, 65534):
        e, vistos = enlace_espia(), []
        e.vueltas = empieza
        for _ in range(4):
            e.latir()
            vistos.append(e.c.r[LATIDO])
        cierto(e.c.viajes, "no escribió nada en el PLC. Usa self.escribir(LATIDO, …)")
        cierto(len(set(vistos)) == 4, f"cuatro latidos seguidos dejaron {vistos} en el registro LATIDO y deben ser cuatro números distintos: si no cambia, el PLC no sabe si es nuevo o el de hace una hora")
        cierto(max(vistos) <= 65535, f"dejaste {max(vistos)} en el registro y lo más que cabe es 65535: después sigue el 0")
        _nada_mas(e, [LATIDO], "latir()")


@prueba("orden")
def _():
    from enlace_plc import PIEZA
    from espia import enlace_espia
    r = enlace_espia(PIDE=0, PIEZA=7).orden()
    cierto(r is None, f"con PIDE en 0 regresaste {r!r} y debe ser None: el 7 que sigue en PIEZA es de una orden vieja")
    r = enlace_espia(PIDE=1, PIEZA=7).orden()
    cierto(r is not None, "con PIDE en 1 y PIEZA en 7 dijiste que no hay orden. leer() siempre regresa una lista, y [1] no es igual a 1. Reparte los dos números: a, b = lista")
    igual(r, 7, "con PIDE en 1 y PIEZA en 7")
    r = enlace_espia(PIDE=1, PIEZA=0).orden()
    cierto(r is not None and r is not False, "con PIDE en 1 y la pieza número 0 dijiste que no hay orden. El 0 es un número de pieza como cualquiera: pregunta por PIDE, no por PIEZA")
    igual(r, 0, "con PIDE en 1 y PIEZA en 0")
    e = enlace_espia(PIDE=1, PIEZA=7)
    e.c.despues_de_leer = lambda reg: reg.__setitem__(PIEZA, 8)      # el PLC cambia de pieza justo después de tu lectura
    r = e.orden()
    viajes = [f"leer({reg}, {n})" for que, reg, n in e.c.viajes if que == "lee"]
    cierto(len(viajes) == 1, f"hiciste {len(viajes)} viajes al PLC: {' y '.join(viajes)}. Entre uno y otro cambió de pieza, y te quedaste con la {r} en vez de la 7. Lee los dos registros de una vez: están juntos")
    igual(r, 7, "con un PLC que cambia a la pieza 8 justo después de que lo lees")


# ---------------------------------------------------------------- paso 2
@prueba("entregar")
def _():
    from enlace_plc import ALTO, ANCHO, ESTADO, HAY_RESULTADO, LARGO, NO_HAY, PORO, RES_PIEZA, RESULTADO, SOCAVADO
    from espia import enlace_espia
    from servicio import Medida

    def manda(resultado="OK", **mm):
        e = enlace_espia()
        try:
            e.entregar(7, resultado, Medida(**mm))
        except (ValueError, OverflowError) as err:
            raise Falta(f"tronó al convertir un nan a entero ({err}). Lo que no se midió viaja como NO_HAY = {NO_HAY}") from err
        return e

    e = manda("NG", largo=149.96, alto=1.001, ancho=50.17, socavado=0.0, poro=0.25)
    cierto(e.c.viajes, "no escribió nada en el PLC. Usa self.escribir(registro, valor, valor, …)")
    igual(e.c.r[RES_PIEZA], 7, "el registro RES_PIEZA, al entregar la pieza 7")
    for palabra, codigo in (("OK", 1), ("NG", 2), ("SIN MEDIDA", 3)):
        igual(manda(palabra, ancho=50.0).c.r[RESULTADO], codigo, f"el registro RESULTADO, con «{palabra}»", "el código sale de CODIGO[resultado]")
    igual(e.c.r[ANCHO], 50170, "el registro ANCHO, con 50.17 mm", "viaja en micras: 1 mm son 1,000")
    igual(e.c.r[ALTO], 1001, "el registro ALTO, con 1.001 mm", "1.001 × 1000 da 1000.9999…: redondea con round(), no cortes con int()")
    igual(e.c.r[SOCAVADO], 0, "el registro SOCAVADO, con 0.0 mm", "0.0 sí es una medida; lo que no se midió es nan")
    igual(e.c.r[PORO], 250, "el registro PORO, con 0.25 mm")
    igual(e.c.r[LARGO], 1500, "el registro LARGO, con 149.96 mm", "el largo viaja en décimas de milímetro, no en micras")
    igual(manda("SIN MEDIDA").c.r[ALTO:LARGO + 1], [NO_HAY] * 5, "los cinco registros de medidas, sin nada medido", "lo que no se midió viaja como NO_HAY")
    r = manda("NG", ancho=70.0, socavado=-0.003).c.r
    igual(r[SOCAVADO], 0, "el registro SOCAVADO, con −0.003 mm", "en un registro no caben negativos: −3 se leería como 65,533")
    igual(r[ANCHO], NO_HAY - 1, "el registro ANCHO, con 70 mm", "70,000 no cabe en un registro y daría la vuelta: ponle tope en NO_HAY − 1")
    _orden_del_aviso(e, HAY_RESULTADO, "entregar()", "el PLC ve el aviso y lee el resultado de la pieza anterior")


def _orden_del_aviso(e, valor, quien, porque):
    from enlace_plc import ESTADO, RES_PIEZA
    escritos = [(reg, v) for que, reg, v in e.c.viajes if que == "escribe"]
    igual(e.c.r[ESTADO], valor, f"el registro ESTADO, después de {quien}")
    cierto(escritos[-1] == (ESTADO, [valor]), f"{quien} no dejó ESTADO para el final, en su propio viaje. El orden de tus escrituras fue: {', '.join(str(reg) for reg, _ in escritos)}, y ESTADO es el {ESTADO}. Así, {porque}")
    cierto(all(reg != ESTADO for reg, _ in escritos[:-1]), f"{quien} escribió ESTADO antes de tiempo: déjalo solo para el final")
    cierto(any(reg <= RES_PIEZA < reg + len(v) for reg, v in escritos), f"{quien} no tocó RES_PIEZA")


@prueba("enterado")
def _():
    from enlace_plc import ESTADO, HAY_RESULTADO, LISTA, RES_PIEZA, RESULTADO
    from espia import enlace_espia
    antes = dict(ESTADO=HAY_RESULTADO, RES_PIEZA=7, RESULTADO=1)
    e = enlace_espia(ENTERADO=0, **antes)
    igual(e.enterado(), False, "con ENTERADO en 0")
    cierto(all(que == "lee" for que, *_ in e.c.viajes), "el PLC todavía no confirma y ya tocaste los registros: se borra un resultado que nadie ha leído")
    e = enlace_espia(ENTERADO=1, **antes)
    igual(e.enterado(), True, "con ENTERADO en 1")
    igual([e.c.r[RES_PIEZA], e.c.r[RESULTADO]], [0, 0], "los registros RES_PIEZA y RESULTADO, ya confirmados")
    _orden_del_aviso(e, LISTA, "enterado()", "por un instante el PLC te ve lista con el resultado viejo todavía puesto")


# ---------------------------------------------------------------- paso 3
class _Camara:
    """Da fotos numeradas. `tardan[i]`: segundos que pasan entre que te llevas la anterior y la i queda lista."""

    def __init__(self, tardan):
        self.tardan, self.van, self.lista = tardan, 0, time.monotonic() + tardan[0]

    def siguiente(self):
        if self.van == len(self.tardan) or time.monotonic() < self.lista:
            return None
        self.van += 1
        if self.van < len(self.tardan):
            self.lista = time.monotonic() + self.tardan[self.van]
        return f"foto {self.van}"


@prueba("pasar", tope=8)
def _():
    from servicio import pasar
    cam = _Camara([0.02] * 7)
    g = algo(pasar(cam, 5), "un generador de fotos")
    cierto(hasattr(g, "__next__"), f"regresaste {type(g).__name__} y debe ser un generador: entrega cada foto con yield, en cuanto llega")
    primera = next(g, None)
    cierto(primera is not None, "terminaste sin entregar ninguna foto. Un None de cam.siguiente() quiere decir «todavía no hay», no «ya no va a haber»: espera tantito y pide otra vez")
    igual(primera, "foto 1", "la primera foto")
    cierto(cam.van == 1, "juntaste todas las fotos antes de entregar la primera. Entrégalas una por una: entre foto y foto, quien las usa late")
    igual(["foto 1", *g], [f"foto {i}" for i in range(1, 6)], "cinco fotos de una cámara que tiene siete", "entrega `perfiles` fotos y termina")

    g, llegaron, t = pasar(_Camara([0.02, 0.02]), 5), [], time.monotonic()
    try:
        for foto in g:
            llegaron.append(foto)
            t = time.monotonic()
        raise Falta("con el cable suelto después de la segunda foto terminaste como si nada, con 2 de 5. Debe tronar con TimeoutError")
    except TimeoutError:
        tardo = time.monotonic() - t
    igual(len(llegaron), 2, "con el cable suelto después de la segunda foto, las fotos que sí entregaste")
    cierto(0.4 < tardo < 1.0, f"la cámara se quedó callada y avisaste a los {tardo:.2f} s; con silencio=0.5 debe ser a la media, y nunca después de 1 segundo")

    try:
        n = len(list(pasar(_Camara([0.2] * 4), 4, silencio=0.35)))
    except TimeoutError as err:
        raise Falta("cuatro fotos, una cada 0.2 s, con silencio=0.35: avisaste que la cámara se calló y no es cierto. El plazo vuelve a empezar con cada foto") from err
    igual(n, 4, "cuatro fotos, una cada 0.2 s, con silencio=0.35")

    g = pasar(_Camara([0.0, 0.7]), 2)
    next(g)
    time.sleep(0.6)                                          # tú, ocupada midiendo la primera
    try:
        next(g)
    except TimeoutError as err:
        raise Falta("tardaste 0.6 s en usar una foto y le echaste la culpa a la cámara. El reloj empieza cuando te pones a esperar la siguiente, no cuando entregaste la anterior") from err


# ---------------------------------------------------------------- paso 4
@prueba("decidir_ancho")
def _():
    from servicio import Medida, decidir_ancho

    def decide(ancho, cfg=CFG, **k):
        r = algo(decidir_ancho(Medida(ancho=ancho), cfg, **k), "dos cosas: (resultado, causas)")
        cierto(isinstance(r, tuple) and len(r) == 2 and isinstance(r[1], list), f"regresaste {r!r} y deben ser dos cosas: el resultado y una lista de causas")
        return r

    for ancho, debe, pista in ((50.0, "OK", ""), (50.17, "OK", "se acepta hasta 0.20 − 0.02 = 0.18"),
                               (50.19, "NG", "está dentro de la tolerancia, pero no de la guarda: 0.20 − 0.02 = 0.18"),
                               (49.81, "NG", "también puede quedar angosta: usa la distancia, sin signo"), (49.83, "OK", "")):
        igual(decide(ancho)[0], debe, f"una placa de {ancho:.2f} mm", pista)
    igual(decide(50.0)[1], [], "las causas de una placa que pasa", "si pasa, la lista va vacía")
    for malo, que in ((NAN, "nan"), (0.0, "0"), (-1.0, "−1")):
        r, causas = decide(malo)
        igual(r, "SIN MEDIDA", f"un ancho de {que}", "con nan toda comparación da falso, así que «no se pasó del límite» no quiere decir que esté bien. Pregunta primero con math.isfinite" if malo != malo else "una placa no mide eso: nadie la midió")
        cierto(causas, f"con un ancho de {que} la lista de causas va vacía: di por qué no hay medida")
    igual(decide(50.0, perdidos=1)[0], "SIN MEDIDA", "una placa de 50.00 mm con una foto perdida", "si el sistema duda de sí mismo, no aprueba nada")
    igual(decide(50.4, perdidos=1)[0], "SIN MEDIDA", "una placa de 50.40 mm con una foto perdida", "tampoco se rechaza con una medida en duda: primero revisa si hay medida y al final compara")
    texto = " ".join(decide(50.19)[1])
    cierto("50.19" in texto, f"la causa de una placa de 50.19 dice «{texto}» y le falta la medida: escribe 50.19, con dos decimales")
    cierto(len(re.findall(r"\d+(?:\.\d+)?", texto)) >= 2, f"la causa de una placa de 50.19 dice «{texto}» y le falta contra qué se comparó: quien la lea a las 3 de la mañana no tiene tu código")
    otra = copy.deepcopy(CFG)
    otra["pieza"].update(ancho=30.0, tolerancia_ancho=0.10)
    igual([decide(30.0, otra)[0], decide(30.09, otra)[0]], ["OK", "NG"], "otra pieza, de 30 ± 0.10 mm, con 30.00 y con 30.09", "los números salen de cfg, no de tu código")


# ---------------------------------------------------------------- paso 5
@prueba("una")
def _():
    from camara_base import CamaraBase
    from enlace_plc import ANCHO, ESTADO, HAY_RESULTADO, LATIDO, LISTA, MIDIENDO, NO_HAY, RES_PIEZA, RESULTADO
    from espia import enlace_espia
    from servicio import Medidor
    cam = CamaraBase(CFG, semilla=3)
    fotos = lambda *anchos: [cam.foto(a) for a in anchos]
    dudosa = np.vstack([cam.foto(50.0)[:80], cam.foto(53.0)[80:]])        # media placa y media: los renglones no se ponen de acuerdo

    def mide(cuadros, caso, debe, perdidos=lambda: 0, pista=""):
        caso = f"con {caso}"
        e = enlace_espia(ESTADO=LISTA)
        ins = Medidor(CFG, cam.px, e)
        e.c.viajes.clear()
        try:
            r = ins.una(7, cuadros, perdidos)
        except NotImplementedError:
            raise
        except Exception as err:  # noqa: BLE001
            raise Falta(f"{caso}: una() tronó con {type(err).__name__} ({err}) y el PLC se quedó sin respuesta. Atrapa el error adentro y entrega SIN MEDIDA") from err
        cierto(isinstance(r, tuple) and len(r) == 3, f"{caso}: regresaste {type(r).__name__} y deben ser tres cosas: (resultado, causas, medida)")
        cierto(e.c.r[ESTADO] == HAY_RESULTADO and e.c.r[RES_PIEZA] == 7, f"{caso}: regresaste {r[0]} pero no se lo entregaste al PLC. Llama a self.plc.entregar, pase lo que pase")
        igual(r[0], debe, caso, pista)
        igual(e.c.r[RESULTADO], {"OK": 1, "NG": 2, "SIN MEDIDA": 3}[debe], f"{caso}: el código que le llegó al PLC", "entrega lo mismo que regresas")
        return r, e

    (_, _, m), e = mide(fotos(*[50.0] * 5), "cinco fotos de una placa de 50.00 mm", "OK")
    casi(m.ancho, 50.0, 0.02, "el ancho de esa placa", "mm")
    casi(e.c.r[ANCHO], 50000, 20, "el registro ANCHO de esa placa", "µm")
    primero = next(v for que, reg, v in e.c.viajes if que == "escribe" and reg == ESTADO)
    cierto(primero == [MIDIENDO], "antes de medir, avisa que estás midiendo: ESTADO en MIDIENDO")
    latidos = sum(que == "escribe" and reg == LATIDO for que, reg, _ in e.c.viajes)
    cierto(latidos >= 5, f"con cinco fotos latiste {latidos} {'vez' if latidos == 1 else 'veces'}: late con cada una, o una pieza larga parecerá un programa muerto")
    mide(fotos(*[50.4] * 5), "una placa de 50.40 mm", "NG")
    (_, causas, m), e = mide(fotos(*[None] * 5), "cinco fotos sin placa", "SIN MEDIDA")
    igual(e.c.r[ANCHO], NO_HAY, "el registro ANCHO sin placa")
    mide([], "cero fotos", "SIN MEDIDA")

    def se_suelta():
        yield from fotos(50.0, 50.0)
        raise TimeoutError("llegaron 2 de 5 fotos")
    (_, causas, _), _ = mide(se_suelta(), "una cámara que truena después de dos fotos buenas", "SIN MEDIDA", pista="empieza por «SIN MEDIDA» y cámbialo solo si todo salió bien")
    cierto("2 de 5" in " ".join(map(str, causas)), f"la cámara tronó con «llegaron 2 de 5 fotos» y tus causas dicen {causas}. Guarda ahí el texto del error: es lo único que queda para saber qué pasó")
    mide(["esto no es una foto"], "algo que no es una foto", "SIN MEDIDA")

    mide([*fotos(50.0, 50.0), dudosa, dudosa, dudosa], "dos fotos buenas y tres dudosas (error de unos 0.1 mm)", "OK", pista="la foto cuyo error pasa de error_max no cuenta")
    mide([*fotos(None), *fotos(*[50.0] * 4)], "una foto vacía y cuatro buenas", "OK", pista="un nan en la lista vuelve nan a la mediana. Pregunta si el error es aceptable (<=), no si es malo (>): con nan las dos dan falso")
    mide(fotos(50.0, 50.0, 52.0, 50.0, 50.0), "cuatro fotos de 50 mm y una de 52", "OK", pista="usa la mediana: a un promedio lo mueve una sola foto mala")
    mide(fotos(*[50.0] * 5), "una placa buena, con 3 fotos que se perdieron en piezas anteriores", "OK", lambda: 3, "la cuenta de perdidos() es de todo el día: resta la que había al empezar")
    cuenta = iter([3, 4, 4, 4])
    mide(fotos(*[50.0] * 5), "una placa buena, pero se perdió una foto mientras la medías", "SIN MEDIDA", lambda: next(cuenta, 4), "pide perdidos() antes y después de las fotos")

    def ctrl_c():
        yield cam.foto(50.0)
        raise KeyboardInterrupt
    ins = Medidor(CFG, cam.px, enlace_espia())
    truena(KeyboardInterrupt, lambda: ins.una(7, ctrl_c()), "Ctrl+C a media pieza", "atrapa Exception, no todo: con un except a secas ya nadie puede detener tu programa")


# ---------------------------------------------------------------- paso 6
class _Hilo:
    """Corre algo en otro hilo, como lo haría el servicio, y si truena trae el error de regreso."""

    def __init__(self, f):
        self.error, self.alto = None, threading.Event()

        def corre():
            try:
                f(lambda: not self.alto.is_set())
            except BaseException as e:  # noqa: BLE001
                self.error = e
        self.hilo = threading.Thread(target=corre, daemon=True)
        self.hilo.start()

    def revisa(self):
        if self.error:
            raise self.error

    def espera(self, listo, segundos, mensaje):
        fin = time.monotonic() + segundos
        while not listo():
            self.revisa()
            cierto(time.monotonic() < fin, mensaje() if callable(mensaje) else mensaje)
            time.sleep(0.003)

    def termina(self, segundos=3.0):
        self.alto.set()
        self.hilo.join(segundos)
        return not self.hilo.is_alive()


class _Instrumento:
    """En lugar de medir, anota qué pieza le pidieron y entrega OK."""

    def __init__(self, plc):
        self.plc, self.piezas, self.fotos = plc, [], []

    def una(self, pieza, cuadros, perdidos=None):
        from servicio import Medida
        cierto(callable(perdidos), "a ins.una() le toca también perdidos, sin paréntesis: es la función que cuenta, no su respuesta")
        self.piezas.append(pieza)
        self.fotos.append(cuadros)
        self.plc.entregar(pieza, "OK", Medida(ancho=50.0))
        return "OK", [], Medida(ancho=50.0)


@prueba("ciclo", tope=25)
def _():
    with _oye() as anotado:
        _ciclo(anotado)


def _ciclo(anotado):
    import enlace_plc as R
    from plc_sim import PlcSim
    from servicio import ciclo
    plc = PlcSim()
    enlace = R.Enlace(PLC, plc.puerto)
    enlace.escribir(R.ESTADO, R.LISTA)
    ins = _Instrumento(enlace)
    h = _Hilo(lambda seguir: ciclo(ins, enlace, lambda: "las fotos", lambda: 0, seguir))

    def hueco(segundos):
        """El rato más largo que el latido estuvo quieto."""
        ultimo, cambio, peor, fin = plc.leer(R.LATIDO), time.monotonic(), 0.0, time.monotonic() + segundos
        while time.monotonic() < fin:
            h.revisa()
            ahora = plc.leer(R.LATIDO)
            if ahora != ultimo:
                ultimo, cambio = ahora, time.monotonic()
            peor = max(peor, time.monotonic() - cambio)
            time.sleep(0.01)
        return peor

    def pide(n):
        plc.pedir(n)
        h.espera(lambda: plc.leer(R.ESTADO) == R.HAY_RESULTADO and plc.leer(R.RES_PIEZA) == n, 3,
                 lambda: f"el PLC pidió la pieza {n} y en 3 segundos no llegó su resultado. Hasta ahora mediste: {ins.piezas or 'ninguna'}")

    def confirma():
        plc.poner(R.PIDE, 0)
        time.sleep(0.05)                                     # entre quitar la orden y confirmar pasa un instante: aquí se alarga
        plc.poner(R.ENTERADO, 1)
        h.espera(lambda: plc.leer(R.ESTADO) == R.LISTA, 2, "el PLC quitó la orden, 0.05 s después puso el enterado, y el resultado viejo sigue ahí. Llama a plc.enterado() hasta que diga True, y no te salgas porque orden() dé None: ese None solo dice que ya quitó la orden")

    try:
        veces, orden = [0], enlace.orden
        enlace.orden = lambda: (veces.__setitem__(0, veces[0] + 1), orden())[1]
        quieto = hueco(1.2)
        cierto(quieto < 0.5, f"sin órdenes, el latido estuvo quieto {quieto:.1f} s. Late mientras esperas: al menos cada 0.5 s, porque al segundo el PLC detiene la banda")
        cierto(veces[0] < 500, f"sin órdenes, le preguntaste al PLC {veces[0]} veces en 1.2 segundos: así ocupas un núcleo de la compu para no hacer nada. Si no hay orden, time.sleep(0.005) antes de volver a preguntar")
        for n in (7, 8, 9):
            pide(n)
            time.sleep(0.15)                                 # el PLC se tarda tantito en leer
            confirma()
        cierto(ins.piezas == [7, 8, 9], f"el PLC pidió las piezas 7, 8 y 9, una vez cada una, y mediste {ins.piezas}. Mientras no llegue el enterado, la misma orden sigue puesta: no es una nueva")
        renglones = anotado.getvalue().splitlines()
        for n in (7, 8):                                     # la 9 quizá todavía se está anotando
            cierto(any(re.search(rf"\b{n}\b", x) and "OK" in x for x in renglones), f"mediste la pieza {n} y no quedó anotada. Después de cada una, logging.info con su número, el resultado y las causas: es tu bitácora, y la vas a necesitar en Romper")
        cierto(all(f == "las fotos" for f in ins.fotos), "a ins.una() le tocan las fotos de esa pieza: llama a cuadros(), con paréntesis")
        pide(10)
        quieto = hueco(0.8)
        cierto(quieto < 0.5, f"mientras esperabas el enterado, el latido estuvo quieto {quieto:.1f} s: ahí también se late")
        cierto(ins.piezas == [7, 8, 9, 10], f"el PLC tardó en confirmar la pieza 10 y mediste {ins.piezas}: no midas dos veces la misma")
        plc.poner(R.PIEZA, 11)                               # el PLC se siguió de largo: pide otra y nunca confirmó
        h.espera(lambda: ins.piezas[-1] == 11, 2, "el PLC pidió la pieza 11 sin confirmar la 10 y te quedaste esperando para siempre. Una orden con otro número también vale como enterado")
        confirma()
        plc.pedir(0)
        h.espera(lambda: ins.piezas[-1] == 0, 2, "el PLC pidió la pieza 0 y no la mediste. El 0 es un número de pieza: pregunta «is None», no «not pieza»")
        confirma()
        cierto(h.termina(), "seguir() ya dice que no, y el ciclo no termina. Va en la condición del while de afuera")
        h.revisa()
    finally:
        with contextlib.suppress(Exception):
            confirma()
        h.termina(0.5)
        enlace.c.close()
        plc.apagar()


# ---------------------------------------------------------------- paso 7
@contextlib.contextmanager
def _oye():
    """Lo que el programa anota, sin que salga en tu pantalla."""
    texto, raiz = io.StringIO(), logging.getLogger()
    escucha, nivel, otros = logging.StreamHandler(texto), raiz.level, raiz.handlers[:]
    raiz.handlers[:] = [escucha]
    raiz.setLevel(logging.INFO)
    try:
        with contextlib.redirect_stdout(texto):
            yield texto
    finally:
        raiz.handlers[:] = otros
        raiz.setLevel(nivel)


@prueba("no_te_caigas", tope=8)
def _():
    from servicio import no_te_caigas
    pasa, horas = [ConnectionError("se cortó la red"), TimeoutError("nadie contesta"), None, None], []

    def trabajo():
        horas.append(time.monotonic())
        e = pasa[len(horas) - 1]
        if e:
            raise e

    with _oye() as anotado:
        try:
            no_te_caigas(trabajo, lambda: len(horas) < 4, espera=0.15)
        except OSError as e:
            raise Falta(f"tronó con {type(e).__name__}: {e}. Los errores de la red y de la cámara se atrapan, se anotan y se vuelve a intentar") from e
    igual(len(horas), 4, "un trabajo que truena dos veces y luego sale bien dos: cuántas veces lo corriste", "se repite mientras seguir() diga que sí")
    cierto(min(horas[1] - horas[0], horas[2] - horas[1]) > 0.1, "volviste a intentar sin esperar. Espera los segundos que dice `espera`: si no, son miles de intentos por minuto")
    cierto("se cortó la red" in anotado.getvalue(), "no anotaste qué se cortó. Usa logging.warning, con el texto del error")

    veces = []

    def con_error_tuyo():
        veces.append(1)
        return "2" + 2
    with _oye():
        truena(TypeError, lambda: no_te_caigas(con_error_tuyo, lambda: len(veces) < 5, espera=0.01), "un TypeError, que es un error de programación", "reintentar no lo arregla: atrapa solo los de la red y la cámara, que son de la familia OSError")


# ---------------------------------------------------------------- el programa completo, con la celda como está hoy
@prueba("mundo")
def _():
    from enlace_plc import PIEZA, Enlace
    from plc_sim import PlcSim
    plc = PlcSim()
    try:
        plc.poner(PIEZA, 7)
        e = Enlace(PLC, plc.puerto)
        igual(e.leer(PIEZA), [7], "el registro PIEZA, leído por la red")
        e.c.close()
    finally:
        plc.apagar()


@prueba("conexion")
def _():
    from enlace_plc import PIDE, Enlace
    from mundo import estado, leer_config
    from plc_base import PlcBase
    donde, plc = leer_config()["plc"], None
    with contextlib.suppress(RuntimeError, OSError):         # ya hay uno prendido en otra terminal: sirve igual
        plc = PlcBase(estado()["puerto_plc"])
    try:
        e = Enlace(donde["host"], donde["puerto"])
        e.leer(PIDE)
        e.c.close()
    except ConnectionError as err:
        raise Falta(f"{err}. El PLC está prendido, pero ahí no") from err
    finally:
        if plc:
            plc.apagar()


class _Linea:
    """El servicio completo contra un PLC de mentiras, con la cámara, la lámpara y el bloque como están hoy."""

    def __init__(self, reintenta=False):
        from enlace_plc import Enlace
        from imagen import escala, medir_ancho
        from mundo import camara_en_vivo, estado, foto_del_bloque, leer_config
        from plc_base import PlcBase
        from servicio import Medidor, ciclo, no_te_caigas, pasar
        self.cfg, self.plazo, self.dijo, self.fotos = leer_config(), estado()["plazo"], [], None
        self.cam = camara_en_vivo(self.cfg, semilla=4)
        try:
            mm_por_px = escala(medir_ancho(foto_del_bloque(self.cam), 1.0)[0], 40.0)
        except ValueError as e:
            raise Falta(f"el servicio ni siquiera arranca: {e}. Corre uv run correr.py servicio y uv run correr.py foto --bloque") from e
        with socket.socket() as s:
            s.bind((PLC, 0))
            self.puerto = s.getsockname()[1]
        self.enciende = lambda: PlcBase(self.puerto, self.plazo)
        self.plc = self.enciende()
        linea = self

        class Oido(Medidor):                                 # tu medidor, y además se guarda lo que contestó
            def una(self, *a, **k):
                r = super().una(*a, **k)
                linea.dijo.append(r)
                return r

        def turno(seguir):
            plc = Enlace(PLC, self.puerto)
            try:
                ciclo(Oido(self.cfg, mm_por_px, plc), plc, lambda: pasar(self.cam, 5), lambda: self.cam.perdidos, seguir)
            finally:
                plc.cerrar()
        self.h = _Hilo((lambda seguir: no_te_caigas(lambda: turno(seguir), seguir, espera=0.3)) if reintenta else turno)
        self.lista()

    def lista(self, segundos=5):
        from enlace_plc import ESTADO, LISTA
        self.h.espera(lambda: self.plc.leer(ESTADO) == LISTA, segundos, f"pasaron {segundos} segundos y el servicio no le ha dicho al PLC que está listo")

    def placa(self, n, ancho, **foto):
        """Pasa una placa y regresa lo que hizo el PLC con ella."""
        from enlace_plc import ENTERADO, ESTADO, LISTA
        self.cam.poner(ancho, **foto)
        self.plc.pedir(n)
        self.plc.recoger(n)
        with contextlib.suppress(Falta):                     # si contestó tarde, que alcance a quedar lista antes de la que sigue
            self.h.espera(lambda: len(self.dijo) >= n and self.plc.leer(ESTADO) == LISTA, 3, "")
        self.h.revisa()
        return self.plc.bitacora[-1][1]

    def cuenta(self, n):
        if len(self.dijo) < n:
            return "tu programa no contestó"
        r, causas, m = self.dijo[n - 1]
        return f"tu programa dijo {r}" + (f" ({'; '.join(map(str, causas))})" if causas else f", {m.ancho:.2f} mm")

    def cierra(self):
        self.h.termina(2)
        with contextlib.suppress(Exception):
            self.plc.apagar()


@contextlib.contextmanager
def _linea(**k):
    with _oye():
        li = _Linea(**k)
        try:
            yield li
        finally:
            li.cierra()


@prueba("turno", tope=25)
def _():
    with _linea() as li:
        mal = []
        for n, (ancho, debe) in enumerate(((50.0, "pasa"), (50.4, "se aparta"), (49.95, "pasa")), 1):
            hizo = li.placa(n, ancho)
            if hizo != debe:
                mal.append(f"la placa {n}, de {ancho:.2f} mm: debía ser «{debe}» y el PLC anotó «{hizo}»; {li.cuenta(n)}")
        cierto(not mal, f"{len(mal)} de 3 placas mal. " + (mal[0] if mal else ""))


@prueba("sin-camara", tope=25)
def _():
    from mundo import estado
    with _linea() as li:
        suelto = {} if estado()["se_corta_en"] is not None else {"se_corta_en": 2}
        hizo = li.placa(1, 50.0, **suelto)
        cierto(hizo == "se aparta" and li.dijo[0][0] == "SIN MEDIDA", f"el cable se soltó en la tercera foto: debía salir SIN MEDIDA y apartarse. El PLC anotó «{hizo}»; {li.cuenta(1)}")
        hizo = li.placa(2, 50.0)
        cierto(hizo == "pasa", f"el cable ya está bien y la placa siguiente mide 50.00: debía pasar. El PLC anotó «{hizo}»; {li.cuenta(2)}")


@prueba("sin-red", tope=30)
def _():
    with _linea(reintenta=True) as li:
        li.placa(1, 50.0)
        li.plc.apagar()
        time.sleep(0.6)
        li.h.revisa()
        li.plc = li.enciende()
        li.lista(8)
        hizo = li.placa(2, 50.0)
        cierto(hizo == "pasa", f"el PLC se apagó y volvió, y la placa siguiente mide 50.00: debía pasar. El PLC anotó «{hizo}»; {li.cuenta(2)}")
