"""Las pruebas de la estación. Puedes leerlas: dicen exactamente qué se le pide a cada función."""
import contextlib
import copy
import json
import math
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
from scipy import ndimage  # noqa: F401 — tarda en cargar la primera vez: aquí no le cuenta a tu función

from taller.probar import CFG, RAIZ, Falta, SinEquipo, algo, casi, cierto, igual, prueba, truena


# ---------------------------------------------------------------- paso 1
def _camara(pulso=None, filas=None, velocidad=None):
    from sensor_sim import CamaraSim
    cfg = copy.deepcopy(CFG)
    if pulso:
        cfg["banda"]["pulso"] = pulso
    if filas:
        cfg["optica"]["filas"] = filas
    if velocidad:
        cfg["banda"]["velocidad"] = velocidad
    return CamaraSim(cfg)


@prueba("posiciones")
def _():
    frena = lambda s: 100.0 if s < 100 else 60.0

    def dispara(caso, cuantos, largo, velocidad=None, reloj=False, perdidos=0, pista=""):
        cam = _camara()
        r = algo(cam.posiciones(largo, velocidad, reloj), "un arreglo de numpy con los milímetros")
        cierto(isinstance(r, np.ndarray), f"{caso}: regresaste {type(r).__name__}. Al final conviértela: np.array(…), porque pasar() hace cuentas con ella")
        cierto(abs(len(r) - cuantos) <= 1, f"{caso}: te dieron {len(r)} fotos y deben ser {cuantos}. {pista}")
        cierto(abs(cam.perdidos - perdidos) <= 1, f"{caso}: self.perdidos quedó en {cam.perdidos} y debe quedar en {perdidos}. " + (
            "Un disparo que llega con la cámara ocupada no da foto, y se cuenta" if perdidos else "Aquí la cámara alcanza a leer todas"))
        return r
    r = dispara("medio milímetro de pieza por encoder, con la banda pareja", 5, 0.5, pista="Una en 0 y otra cada 0.1 mm, hasta antes de 0.5")
    casi(r[:5], [0.0, 0.1, 0.2, 0.3, 0.4], 1e-6, "medio milímetro de pieza por encoder", "mm", "la primera foto va en 0")
    r = dispara("300 mm por encoder a 120 mm/s", 3000, 300.0, lambda s: 120.0, pista="Con encoder hay una foto cada 0.1 mm de banda, vaya a la velocidad que vaya")
    casi(np.diff(r).max(), 0.1, 1e-6, "por encoder a 120 mm/s, lo que hay entre una foto y la siguiente", "mm")
    r = dispara("300 mm por encoder con una banda que baja a 60 mm/s", 3000, 300.0, frena, pista="Con encoder da igual que frene")
    r = dispara("300 mm por reloj a 120 mm/s", 2500, 300.0, lambda s: 120.0, True, pista="El reloj se programó para 100 mm/s: un disparo cada 0.1 ÷ 100 segundos, pase lo que pase con la banda")
    casi(np.diff(r).max(), 0.12, 1e-6, "por reloj a 120 mm/s, lo que hay entre una foto y la siguiente", "mm", "en ese rato la banda avanzó velocidad × tiempo")
    dispara("300 mm por reloj, con la banda que baja a 60 mm/s en el milímetro 100", 4333, 300.0, frena, True, pista="1,000 fotos en los primeros 100 mm y 3,333 en los otros 200. La velocidad se pregunta en cada disparo: v(s)")
    r = dispara("300 mm por encoder a 150 mm/s", 1500, 300.0, lambda s: 150.0, perdidos=1500, pista=(
        "A 150 mm/s llega un pulso cada 0.67 ms y la cámara tarda 0.82 en quedar libre: se pierde uno sí y uno no. El que llega antes de tiempo se ignora, no se guarda para después"))
    casi(np.diff(r).max(), 0.2, 1e-6, "por encoder a 150 mm/s, lo que hay entre una foto y la siguiente", "mm")
    cam = _camara()
    cam.posiciones(30.0, lambda s: 150.0)
    cam.posiciones(30.0, lambda s: 150.0)
    cierto(abs(cam.perdidos - 300) <= 2, f"dos piezas de 30 mm a 150 mm/s: self.perdidos quedó en {cam.perdidos} y debe quedar en 300. Se va sumando: no lo pongas en 0 en cada pieza")
    cam = _camara(pulso=0.15)
    casi(len(cam.posiciones(300.0, lambda s: 150.0)), 2000, 1, "con el encoder programado a un pulso cada 0.15 mm, a 150 mm/s", "fotos", "el paso sale de la configuración: banda.pulso")
    casi(len(_camara(filas=320).posiciones(300.0)), 1500, 1, "con la cámara leyendo 320 filas en vez de 160, a 100 mm/s", "fotos", "lo que tarda en quedar libre depende de la configuración: 1 / perfiles_max(self.cfg)")
    casi(len(_camara(velocidad=50.0).posiciones(300.0, lambda s: 100.0, True)), 1500, 1, "por reloj, con banda.velocidad en 50 y la banda a 100 mm/s", "fotos", "el reloj se programa con la velocidad de la configuración, no con un número fijo")


# ---------------------------------------------------------------- paso 2
@prueba("largo_medido")
def _():
    from disparo import largo_medido
    frena = lambda s: 100.0 if s < 100 else 60.0

    def mide(caso, mm, perdidos, *a, cfg=CFG, pista=""):
        r = algo(largo_medido(cfg, *a), "dos números: (mm, disparos perdidos)")
        cierto(isinstance(r, tuple) and len(r) == 2, "debe regresar dos cosas separadas por una coma: (mm, disparos perdidos)")
        cierto(np.ndim(r[0]) == 0, f"lo primero que regresas es {type(r[0]).__name__} y debe ser un solo número: cuántas fotos hubo, por los mm que vale cada una")
        casi(r[0], mm, 0.15, caso, "mm", pista)
        cierto(abs(r[1] - perdidos) <= 1, f"{caso}: dijiste {r[1]} disparos perdidos y son {perdidos}. La cámara los cuenta en su variable perdidos")
    mide("por reloj a 120 mm/s", 250.0, 0, lambda s: 120.0, True, pista="tu programa supone que cada foto vale banda.pulso")
    mide("por reloj con la banda que frena", 433.3, 0, frena, True)
    mide("por encoder con la banda pareja", 300.0, 0, None, False)
    mide("por encoder con la banda que frena", 300.0, 0, frena, False)
    mide("por encoder a 150 mm/s", 150.0, 1500, lambda s: 150.0, False, pista="cuenta las fotos que hubo. De las que faltaron, tu programa no sabe nada")
    otra = copy.deepcopy(CFG)
    otra["pieza"]["largo"], otra["banda"]["pulso"] = 60.0, 0.15
    mide("con una pieza de 60 mm y un pulso cada 0.15 mm", 60.0, 0, None, False, cfg=otra, pista="el largo y el paso salen de cfg, no se escriben a mano")


# ---------------------------------------------------------------- paso 3
@prueba("guardar")
def _():
    from metricas import Metricas
    movidas, de_verdad = [], (os.replace, os.rename)

    def espia(f):
        def g(a, b, **k):
            movidas.append((Path(a).name, Path(b).name))
            return f(a, b, **k)
        return g
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / "datos"
        met = Metricas(d)
        met.suma("piezas_total", resultado="OK")
        met.pon("largo_mm", 300.1)
        antes = time.time()
        met.guardar({"pieza": 1, "resultado": "OK", "causas": []})
        cierto((d / "piezas.jsonl").exists(), "no quedó el archivo piezas.jsonl. Su ruta está en self.jsonl")
        cierto((d / "soldadura.prom").exists(), "no quedó el archivo soldadura.prom. Su ruta está en self.prom")
        viejo = (d / "soldadura.prom").open()                # alguien lo está leyendo justo ahora
        entero = (d / "soldadura.prom").read_text()
        met.suma("piezas_total", resultado="NG")
        met.suma("piezas_total", resultado="NG")
        met.pon("largo_mm", 150.1)
        os.replace, os.rename = espia(os.replace), espia(os.rename)
        try:
            met.guardar({"pieza": 2, "resultado": "NG", "causas": ["socavado 0.74 > 0.45 (límite)"]})
        finally:
            os.replace, os.rename = de_verdad
        leido = viejo.read()
        viejo.close()
        lineas = (d / "piezas.jsonl").read_text().split("\n")
        cierto(lineas[-1] == "" and len(lineas) == 3, f"después de dos piezas, piezas.jsonl tiene {len([x for x in lineas if x])} renglones y deben ser 2. Se abre para agregar, modo \"a\", y cada renglón acaba en \\n")
        try:
            r = [json.loads(x) for x in lineas[:2]]
        except json.JSONDecodeError:
            raise Falta(f"este renglón de piezas.jsonl no es JSON: {lineas[0][:70]}. Usa json.dumps(…), no str(…)") from None
        cierto(all("hora" in x for x in r), "a los renglones les falta «hora»: sin ella no se puede buscar una pieza meses después. Es time.time()")
        cierto(all(isinstance(x["hora"], (int, float)) and antes - 1 <= x["hora"] <= time.time() + 1 for x in r), f"«hora» quedó en {r[0]['hora']!r} y debe ser el número que da time.time()")
        igual({k: x for k, x in r[1].items() if k != "hora"}, {"pieza": 2, "resultado": "NG", "causas": ["socavado 0.74 > 0.45 (límite)"]}, "el segundo renglón, sin la hora")
        texto = (d / "soldadura.prom").read_text()
        cierto(texto.endswith("\n"), "soldadura.prom debe acabar en un salto de renglón: el formato de Prometheus lo exige")
        nombres, vistos, valores = [], {}, {}
        for x in texto.splitlines():
            if x.startswith("#"):
                partes = x.split(" ", 3)
                cierto(len(partes) == 4 and partes[1] in ("HELP", "TYPE"), f"este renglón no se entiende: «{x}». Son «# HELP nombre qué es» y «# TYPE nombre counter» o gauge")
                vistos[(partes[1], partes[2])] = vistos.get((partes[1], partes[2]), 0) + 1
                nombre = partes[2]
            elif x.strip():
                llave, _, valor = x.rpartition(" ")
                nombre = llave.split("{")[0]
                try:
                    valores[llave] = float(valor)
                except ValueError:
                    raise Falta(f"este renglón no se entiende: «{x}». Va el nombre, sus etiquetas entre llaves si tiene, un espacio y el valor") from None
            else:
                continue
            if not nombres or nombres[-1] != nombre:
                nombres.append(nombre)
        bien = {'soldadura_piezas_total{resultado="OK"}': 1, 'soldadura_piezas_total{resultado="NG"}': 2, "soldadura_largo_mm": 150.1}
        for k, x in bien.items():
            cierto(k in valores, f"en soldadura.prom falta «{k} {x:g}». Los que hay: {', '.join(valores) or 'ninguno'}")
            casi(valores[k], x, 1e-3, f"en soldadura.prom, {k}")
        for que in ("HELP", "TYPE"):
            for n in ("soldadura_piezas_total", "soldadura_largo_mm"):
                cierto(vistos.get((que, n), 0) == 1, f"«# {que} {n}» sale {vistos.get((que, n), 0)} veces y debe salir una, antes de sus valores")
        cierto("TYPE soldadura_piezas_total counter" in texto and "TYPE soldadura_largo_mm gauge" in texto, "el tipo de cada métrica (counter o gauge) está en AYUDA, al principio del archivo")
        cierto(len(nombres) == len(set(nombres)), "los renglones de una misma métrica deben ir juntos. Ordénalos: sorted(self.v.items())")
        cierto(leido == entero, "mientras guardabas, alguien leía soldadura.prom y lo encontró a medias. Escribe en otro archivo de la misma carpeta y, ya completo, ponle el nombre bueno con replace()")
        origen = next((a for a, b in movidas if b == "soldadura.prom"), None)
        cierto(origen is not None, "soldadura.prom quedó bien, pero lo borraste o lo volviste a escribir en su lugar: hay un momento en que no está, o está a medias. Escribe en otro archivo y ponle el nombre bueno con replace()")
        cierto(not origen.endswith(".prom"), f"tu archivo temporal se llama {origen}. El que recoge las métricas lee todo lo que acabe en .prom, también ése a medias: ponle otra terminación")
        sobran = sorted(x.name for x in d.iterdir() if x.name not in ("piezas.jsonl", "soldadura.prom"))
        cierto(not sobran, f"en la carpeta quedó de más: {', '.join(sobran)}")


# ---------------------------------------------------------------- paso 4
class _Pulso:
    """Anota cuándo late alguien, para saber cuánto fue lo más que se calló."""

    def __init__(self):
        self.t, self.hilos = [time.monotonic()], set()

    def __call__(self):
        self.t.append(time.monotonic())
        self.hilos.add(threading.get_ident())

    def callado(self):
        return max(np.diff([*self.t, time.monotonic()]))


@prueba("latiendo")
def _():
    from inspecciona import latiendo
    p = _Pulso()
    r = latiendo(lambda: (time.sleep(0.8), "listo")[1], p, 5.0)
    cierto(len(p.t) > 1, "durante una cuenta de 0.8 s no latiste ni una vez: el PLC solo espera 1 s. Falta llamar a latir() mientras la otra cuenta sigue")
    cierto(p.callado() <= 0.3, f"en una cuenta de 0.8 s te callaste {p.callado():.2f} s seguidos y lo más que se acepta es 0.3. Late cada 0.05 s mientras esperas")
    igual(r, "listo", "lo que regresa latiendo(), con una cuenta que da «listo»", "regresa lo mismo que dio trabajo()")
    cierto(p.hilos <= {threading.get_ident()}, "los latidos salieron de otro hilo. Es la cuenta la que se va a otro hilo; el que late y revisa el tope eres tú. Un hilo que solo late sigue diciendo «aquí estoy» aunque el programa esté trabado")
    cierto(len(p.t) < 200, f"latiste {len(p.t) - 1} veces en 0.8 s: eso ocupa la red y le quita tiempo a la cuenta. Entre latidos, un time.sleep(0.05)")
    hecho = []
    threading.Thread(target=lambda: hecho.append(latiendo(lambda: None, _Pulso(), 0.5)), daemon=True).start()
    time.sleep(0.3)
    cierto(hecho == [None], "si la cuenta termina bien y regresa None, latiendo() se queda esperando o avisa otra cosa. «Ya terminó» no es lo mismo que «dio algo distinto de None»")

    def truena_adentro():
        raise ZeroDivisionError("la pieza 7")
    try:
        r = latiendo(truena_adentro, _Pulso(), 1.0)
    except ZeroDivisionError as e:
        cierto(str(e) == "la pieza 7", f"el error de la cuenta debe llegar completo: decía «la pieza 7» y llegó «{e}»")
    except TimeoutError:
        raise Falta("la cuenta tronó con ZeroDivisionError y tú avisaste TimeoutError. El error pasó en el otro hilo y ahí se quedó: hay que atraparlo allá y volver a lanzarlo acá") from None
    else:
        raise Falta(f"la cuenta tronó con ZeroDivisionError y latiendo() regresó {r!r} como si nada")
    suelta, t = threading.Event(), time.monotonic()
    antes = set(threading.enumerate())
    try:
        truena(TimeoutError, lambda: latiendo(lambda: suelta.wait(4), _Pulso(), 0.3), "una cuenta trabada, con un tope de 0.3 s", "mide el tiempo desde el principio y avisa si pasa de tope")
        tardo = time.monotonic() - t
        cierto(tardo < 1.0, f"con un tope de 0.3 s avisaste a los {tardo:.1f} s. ¿Usaste «with ThreadPoolExecutor()»? Al salir del with, espera a que la cuenta acabe")
        necios = [h for h in threading.enumerate() if h not in antes and h.is_alive() and not h.daemon]
        cierto(not necios, "avisaste a tiempo, pero la cuenta trabada no dejaría cerrar el programa. El hilo debe nacer con daemon=True, y eso ThreadPoolExecutor no lo hace")
    finally:
        suelta.set()

    t = time.monotonic()
    truena(TimeoutError, lambda: latiendo(lambda: time.sleep(3), lambda: time.sleep(0.2), 0.5), "una cuenta de 3 s con tope de 0.5, y una red lenta en la que cada latido tarda 0.2 s", "mide el tiempo desde el principio y avisa si pasa de tope")
    cierto(time.monotonic() - t < 1.2, f"con una red lenta, un tope de 0.5 s se volvió de {time.monotonic() - t:.1f}. Mide el tiempo con time.monotonic(); no cuentes vueltas")

    def red_caida():
        raise ConnectionError("no contesta el PLC")
    truena(ConnectionError, lambda: latiendo(lambda: time.sleep(0.3), red_caida, 1.0), "si latir() no puede porque se cayó la red", "ese error no se atrapa aquí: quien te llamó sabe qué hacer")


# ---------------------------------------------------------------- paso 5
class _Plc:
    """Lo mínimo de Enlace: anota lo que recibe y cuándo. Aquí no hay red."""

    def __init__(self, se_cae=False):
        self.pulso, self.entregas, self.escritos, self.se_cae = _Pulso(), [], [], se_cae

    def escribir(self, reg, *v):
        self.escritos.append((reg, *v))

    def latir(self):
        self.pulso()

    def entregar(self, pieza, resultado, m):
        if self.se_cae:
            raise ConnectionError("no contesta el PLC")
        self.entregas.append((pieza, resultado, m))


_HECHO = {}


def _fotos(cual):
    """Una pieza de 60 mm, dibujada una sola vez. Con el simulador de fábrica y sin fallas."""
    from geometria import Optica  # noqa: F401
    from pieza import Pieza
    from sensor_sim import CamaraSim
    if cual not in _HECHO:
        cam = CamaraSim(CFG, semilla=21)
        _HECHO[cual] = list(cam.pasar(Pieza(cual, [("socavado", 20, 40, 0.75, 1)] if cual == "mordida" else [], largo=60.0)))
    return _HECHO[cual]


def _h():
    from calibra import calibrar
    from sensor_sim import CamaraSim
    if "h" not in _HECHO:
        _HECHO["h"] = calibrar(CamaraSim(CFG, semilla=4))[0]
    return _HECHO["h"]


@prueba("una", tope=40)
def _():
    import inspecciona
    from mide import Medida
    from inspecciona import Inspector
    cfg = copy.deepcopy(CFG)
    cfg["pieza"]["largo"] = 60.0
    with tempfile.TemporaryDirectory() as t:
        def corre(n, cuadros, perdidos=lambda: 0, se_cae=False, tope=5.0, medir=None):
            plc = _Plc(se_cae)
            ins = Inspector(cfg, _h(), plc, Path(t) / str(n))
            ins.tope, sana = tope, inspecciona.medir
            inspecciona.medir = medir or sana
            try:
                r = ins.una(n, cuadros, perdidos)
            except ConnectionError:
                r = None
            finally:
                inspecciona.medir = sana
            jsonl = Path(t) / str(n) / "piezas.jsonl"
            return r, plc, json.loads(jsonl.read_text().splitlines()[-1]) if jsonl.exists() else None, ins

        def revisa(caso, r, plc, n, toca, pista=""):
            cierto(isinstance(r, tuple) and len(r) == 3, f"{caso}: una() debe regresar (resultado, causas, Medida)")
            if r[1] and toca != "SIN MEDIDA":
                pista = f"Causas: {'; '.join(r[1])}. {pista if 'disparo' in ' '.join(r[1]) else ''}"
            igual(r[0], toca, caso, pista)
            cierto([x[:2] for x in plc.entregas] == [(n, toca)], f"{caso}: al PLC le debe llegar una sola respuesta, la {n} con {toca}, y le llegó {[x[:2] for x in plc.entregas] or 'nada'}")

        # una pieza buena, y la cámara trae 1500 perdidos de ayer
        r, plc, renglon, ins = corre(1, iter(_fotos("buena")), lambda: 1500)
        revisa("una pieza buena, cuando la cámara ya traía 1,500 disparos perdidos de ayer", r, plc, 1, "OK", "solo cuentan los de esta pieza: perdidos() - antes")
        casi((r[2].largo, r[2].alto), (60.0, 1.56), 0.2, "largo y alto de la pieza buena", "mm", "¿guardaste la fila de todas las fotos? extraer() regresa (fila, brillo, …)")
        cierto(len(plc.pulso.t) < 60, f"latiste {len(plc.pulso.t) - 1} veces en una pieza de 640 fotos. Cada latido es un viaje por la red: late solo si ya pasaron 0.2 s desde el último")
        prom = (Path(t) / "1" / "soldadura.prom").read_text()
        brillo = next((float(x.split()[1]) for x in prom.splitlines() if x.startswith("soldadura_brillo_mediano")), 0)
        cierto(60 < brillo < 160, f"el brillo mediano quedó en {brillo:.0f} y debe andar cerca de 100. En `brillos` va la mediana de lo segundo que regresa extraer(), cada 200 fotos")
        cierto(getattr(ins, "demora", 0) > 0, "no quedó escrito cuánto tardó la cuenta. No quites los dos renglones de self.demora")
        # con la banda lenta, las fotos de una pieza se tardan más que la paciencia del PLC
        def despacio():
            for i, img in enumerate(_fotos("buena")):
                if i % 64 == 0:
                    time.sleep(0.2)
                yield img
        _, plc, *_ = corre(9, despacio())
        cierto(plc.pulso.callado() <= 0.5, f"las fotos de una pieza tardaron 2 s en llegar y te callaste {plc.pulso.callado():.2f} s seguidos. El PLC solo espera 1: late dentro del for si ya pasaron 0.2 s, medidos con el reloj y no contando fotos")
        # lo que falla en la pieza
        r, plc, renglon, _ = corre(2, iter(_fotos("mordida")))
        revisa("una pieza con un socavado de 0.75", r, plc, 2, "NG")
        cierto(renglon["causas"] and "socavado" in renglon["causas"][0], "la causa no quedó en piezas.jsonl. decidir() regresa (resultado, causas): guarda las dos")
        cuenta = {"n": 1500}

        def con_perdidos():
            for i, img in enumerate(_fotos("buena")):
                cuenta["n"] += i in (100, 200, 300)
                yield img
        r, plc, renglon, _ = corre(3, con_perdidos(), lambda: cuenta["n"])
        revisa("una pieza en la que se perdieron 3 disparos", r, plc, 3, "SIN MEDIDA", "a decidir() se le dice cuántos se perdieron en esta pieza")

        # lo que falla en el sistema
        def se_suelta():
            yield from _fotos("buena")[:300]
            raise TimeoutError("la cámara se quedó callada")
        r, plc, renglon, _ = corre(4, se_suelta())
        revisa("la cámara se suelta a media pieza", r, plc, 4, "SIN MEDIDA")
        cierto(math.isnan(r[2].largo) and math.isnan(r[2].alto), "la cámara se soltó a media pieza y entregaste una medida: debe ir la Medida() vacía")

        def cuenta_mala(*_):
            raise ValueError("la nube llegó vacía")
        r, plc, renglon, _ = corre(5, iter(_fotos("buena")), medir=cuenta_mala)
        revisa("la cuenta truena", r, plc, 5, "SIN MEDIDA")
        cierto("la nube llegó vacía" in " ".join(r[1]), "la causa no dice qué tronó. Deja que el error llegue al except que ya está escrito")

        def cuenta_lenta(*a):
            time.sleep(0.8)
            return Medida(largo=60.0, alto=1.5, ancho=10.0, socavado=0.0, poro=0.0, sin_soldar=0.0, invalidos=0.0, invalidos_pie=0.0), None
        r, plc, renglon, _ = corre(6, iter(_fotos("buena")[:250]), medir=cuenta_lenta)
        cierto(plc.pulso.callado() <= 0.5, f"la cuenta tardó 0.8 s y te callaste {plc.pulso.callado():.2f} s seguidos. medir() va adentro de latiendo()")
        revisa("la cuenta tarda 0.8 s", r, plc, 6, "OK")
        r, plc, renglon, _ = corre(7, iter(_fotos("buena")[:250]), medir=cuenta_lenta, tope=0.3)
        revisa("la cuenta pasa del tope", r, plc, 7, "SIN MEDIDA", "el tope de latiendo() es self.tope")
        r, plc, renglon, _ = corre(8, iter(_fotos("buena")), se_cae=True)
        cierto(r is None, "se cayó la red al entregar y una() no avisó. Ese error debe salir: el ciclo sabe volver a conectarse")
        cierto(renglon is not None and renglon.get("entregada") is False, "se cayó la red al entregar y la pieza no quedó escrita con \"entregada\": false. No quites el finally")


# ---------------------------------------------------------------- paso 6
@prueba("celda")
def _():
    from casos import DEBE
    from celda_sim import CASOS, Celda, correr
    from traza import contra_celda
    for i, ((nombre, caso), debe) in enumerate(zip(CASOS, DEBE), 1):
        fin = tuple(f or "no se movió" for f in correr(**caso)[0])
        cierto(fin == debe, f"caso {i}, «{nombre}»: a las piezas les pasó ({', '.join(fin)}) y debe ser ({', '.join(debe)}). Míralo paso a paso: uv run correr.py casos --cuenta {i}")
    mal = contra_celda(Celda)
    cierto(mal is None, f"los ocho casos salen bien, pero en la grabación algo es distinto. {mal}")


# ---------------------------------------------------------------- paso 7
def _region(cual):
    from leest import Error
    from traza import contra_region
    try:
        mal = contra_region((RAIZ / "pipeline" / "plc" / "celda.st").read_text(), cual)
    except Error as e:
        raise Falta(str(e)) from None
    cierto(mal is None, mal)


@prueba("st-latido")
def _():
    _region("latido")


@prueba("st-decidir")
def _():
    _region("decidir")


# ================================================================ el programa completo, con tu config.toml y la celda de hoy
@prueba("mundo")
def _():
    import inspecciona, disparo, celda_sim, metricas  # noqa: E401, F401 — que tus archivos se dejen leer
    from calibra import calibrar
    from mide import medir
    from norma import decidir
    from sensor_sim import CamaraSim
    faltan = [x for x in ("visor/servidor.py", "visor/pagina/index.html", "visor/demos/disparo.jsonl.gz", "visor/demos/silencio.jsonl.gz", "planta/arranca.sh", "planta/maquina.py",
                          "planta/prueba_st.sh", "mundo/traza_celda.json", "mundo/gemelo.py", "mundo/linea.py", "mundo/servicio.py", "pipeline/plc/celda.st") if not (RAIZ / x).exists()]
    cierto(not faltan, f"al kit le faltan archivos: {', '.join(faltan)}. Vuelve a descomprimirlo")
    cam = CamaraSim(CFG, semilla=4)
    h = calibrar(cam)[0]
    from calibra import a_mm
    casi(a_mm(h, *cam.o.a_pixel(0.0, 1.5)), (0.0, 1.5), 0.01, "lo de la estación anterior: un punto a 1.5 mm de altura, de ida y vuelta", "mm", "calibra.py ya viene resuelto: si lo cambiaste, uv run mundo/reiniciar.py lo regresa")
    cierto(callable(medir) and callable(decidir), "mide.py y norma.py ya vienen resueltos")


@prueba("disparo")
def _():
    from banda import contar
    from geometria import leer_config
    from mundo import camara
    cfg = leer_config()
    cam, largo = camara(cfg), cfg["pieza"]["largo"]
    fotos, _ = contar(cam, largo)
    mm = fotos * cfg["banda"]["pulso"]
    cierto(abs(mm - largo) <= cfg["pieza"]["tolerancia_largo"] and not cam.perdidos,
           f"la pieza patrón mide {largo:.0f} mm y tu programa cree que mide {mm:.1f}. Disparos sin foto: {cam.perdidos}. Míralo con calma: uv run correr.py banda")


@prueba("conexion")
def _():
    from enlace_plc import PIDE, Enlace
    from geometria import leer_config
    from mundo import estado
    from plc_base import PlcBase
    donde, plc = leer_config()["plc"], None
    with contextlib.suppress(RuntimeError, OSError):         # ya hay uno prendido, el gemelo o el de Docker: sirve igual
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


@prueba("turno", tope=60)
def _():
    from enlace_plc import Enlace
    from inspecciona import Inspector
    from lote import LOTE, tu_config
    from mundo import camara, estado
    from plc_sim import PlcSim
    from servicio import ciclo
    cfg, plc, mal, sigue = tu_config(), PlcSim(espera_max=estado()["plazo"]), [], [True]
    piezas = [LOTE[i] for i in (0, 2, 3, 0)]
    cam = camara(cfg, semilla=21)
    lote = []
    for p, _ in piezas:                                      # se dibujan antes: dibujar tarda más que medir
        antes = cam.perdidos
        lote.append((list(cam.pasar(p)), cam.perdidos - antes))
    faltaron, van = [0], iter(lote)

    def cuadros():
        """Las fotos llegan al paso de la banda, no de golpe: 60 mm a 100 mm/s son 0.6 s."""
        fotos, perdidos = next(van)
        faltaron[0] += perdidos
        t = time.monotonic()
        for i, img in enumerate(fotos):
            if i % 20 == 0:
                time.sleep(max(0.0, t + i / 1000 - time.monotonic()))
            yield img
    error = []

    def servicio():
        try:
            e = Enlace("127.0.0.1", plc.puerto)
            ciclo(Inspector(cfg, _h(), e, Path(t)), e, cuadros, lambda: faltaron[0], lambda: sigue[0])
            e.cerrar()
        except Exception as x:  # noqa: BLE001
            error.append(x)
    with tempfile.TemporaryDirectory() as t:
        hilo = threading.Thread(target=servicio, daemon=True)
        hilo.start()
        try:
            for n, (p, toca) in enumerate(piezas, 1):
                plc.pedir(n)
                plc.recoger(n)
                fin, debe = plc.bitacora[-1][1], "pasa" if toca == "OK" else "se aparta"
                if error:
                    raise error[0]
                if fin != debe:
                    escrito = Path(t) / "piezas.jsonl"
                    mal.append((n, p.nombre, fin, debe))
                limite = time.monotonic() + 3
                while plc.leer(11) != 1 and time.monotonic() < limite:      # la visión cierra el trato y queda lista
                    time.sleep(0.01)
            sigue[0] = False
            hilo.join(5)
            escrito = Path(t) / "piezas.jsonl"
            dijo = {r["pieza"]: r["resultado"] for r in map(json.loads, escrito.read_text().splitlines())} if escrito.exists() else {}
        finally:
            sigue[0] = False
            hilo.join(5)
            plc.apagar()
    cierto(not mal, "; ".join(f"la {n}, «{nombre}», {fin} y debía ser: {debe}. Tu programa dijo {dijo.get(n, 'nada')}" for n, nombre, fin, debe in mal))
    cierto(len(dijo) == 4, f"en piezas.jsonl quedaron {len(dijo)} piezas y fueron 4")


@prueba("plc", tope=90)
def _():
    if not shutil.which("docker"):
        raise SinEquipo("es opcional y pide Docker. Con el gemelo ya probaste lo demás")
    try:
        hay = subprocess.run(["docker", "ps", "--quiet", "--filter", "name=^dojo-planta$"], capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        raise SinEquipo("Docker no contesta. Es opcional") from None
    if hay.returncode or not hay.stdout.strip():
        raise SinEquipo("es opcional: el PLC de Docker no está prendido. Se prende con bash planta/arranca.sh")
    r = subprocess.run(["bash", "planta/prueba_st.sh"], cwd=RAIZ, capture_output=True, text=True, timeout=80)
    fallan = [x.strip() for x in (r.stdout + r.stderr).splitlines() if "FAIL" in x or "error" in x.lower()]
    cierto(r.returncode == 0, f"tu celda.st no pasa en el PLC de software: {'; '.join(fallan[:2]) or (r.stdout + r.stderr)[-200:]}. Completo: bash planta/prueba_st.sh")
