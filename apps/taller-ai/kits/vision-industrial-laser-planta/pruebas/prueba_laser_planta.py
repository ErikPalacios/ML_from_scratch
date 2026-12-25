"""Las pruebas de la estación. Puedes leerlas: dicen exactamente qué se le pide a cada función."""
import contextlib
import io
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
from scipy import ndimage  # noqa: F401 — tarda en cargar la primera vez: aquí no le cuenta a tu función

from taller.probar import CFG, RAIZ, Falta, SinEquipo, algo, casi, cierto, igual, prueba

HORA = 3600.0


# ---------------------------------------------------------------- paso 1
@prueba("rr")
def _():
    from grr import rr
    que = ("repetibilidad", "reproducibilidad", "pieza")

    def separa(x, debe, margen, caso, pista=""):
        r = algo(rr(x.copy()), "tres números: (repetibilidad, reproducibilidad, pieza)")
        cierto(isinstance(r, (tuple, list, np.ndarray)) and len(r) == 3, "debe regresar tres números separados por comas: (repetibilidad, reproducibilidad, pieza)")
        for nombre, a, b, e in zip(que, r, debe, margen):
            cierto(np.ndim(a) == 0, f"{caso}: la {nombre} salió como una tabla y debe ser un solo número")
            cierto(np.isfinite(a), f"{caso}: la {nombre} salió {a}. Una resta entre variaciones puede dar negativa, y de un negativo no hay raíz: ponle max(…, 0)")
            casi(float(a), b, e, f"{caso}: la {nombre}", "mm", pista)
        return r
    pieza, montaje, pasada = np.meshgrid([1.0, 2.0, 3.0], [-0.1, 0.1], [-0.01, 0.01], indexing="ij")
    separa(pieza + montaje + pasada, (0.0141, 0.1414, 1.0), (0.0002, 0.0005, 0.001), "la tabla de 3 piezas × 2 montajes × 2 pasadas del paso 1",
           "son desviaciones, en mm: la raíz va al final. Revisa entre cuánto divides cada variación")
    x = np.zeros((3, 2, 2))
    x[..., 0], x[..., 1] = -0.01, 0.01
    separa(x, (0.0141, 0.0, 0.0), (0.0002, 1e-9, 1e-9), "tres piezas idénticas, donde solo cambia la pasada", "si los promedios no cambian, ni la pieza ni el montaje aportan nada")
    x = np.array([[[1.0, 1.0], [2.0, 2.0]], [[2.0, 2.0], [1.0, 1.0]]])                    # una pieza sube con el montaje que a la otra la baja
    separa(x, (0.0, 1.0, 0.0), (1e-9, 0.0005, 1e-9), "dos piezas a las que el cambio de montaje les hace lo contrario",
           "eso es la interacción: no es de la pieza ni de la pasada. Va sumada a la reproducibilidad, porque la causa el montaje")
    rng = np.random.default_rng(3)
    p, o, n = 60, 40, 5                                   # muchas, para que el azar se note poco
    x = 5 + rng.normal(0, 0.3, (p, 1, 1)) + rng.normal(0, 0.05, (1, o, 1)) + rng.normal(0, 0.02, (p, o, n))
    separa(x, (0.02, 0.05, 0.3), (0.001, 0.012, 0.06), "60 piezas × 40 montajes × 5 pasadas inventadas, con 0.020 de pasada, 0.050 de montaje y 0.300 de pieza",
           "los tamaños salen de x.shape, no se escriben a mano")


# ---------------------------------------------------------------- paso 2
_HECHO = {}


def _calibrada():
    from calibra import calibrar
    from sensor_sim import CamaraSim
    if "h" not in _HECHO:
        _HECHO["cam"] = CamaraSim(CFG, semilla=4)
        _HECHO["h"] = calibrar(_HECHO["cam"])[0]
    return _HECHO["cam"], _HECHO["h"]


def _linea(z, giro=0.0):
    """La línea de luz sobre una superficie de altura z(y), en píxeles, sin ruido."""
    import copy
    from sensor_sim import CamaraSim
    cam, _ = _calibrada()
    if giro:
        c = copy.deepcopy(CFG)
        c["optica"]["angulo"] += giro
        cam = CamaraSim(c)
    col, fila = cam.o.a_pixel(cam.y, z(cam.y))
    orden = np.argsort(col)
    return np.interp(np.arange(len(cam.y)), col[orden], fila[orden])


@prueba("revisar")
def _():
    from arranque import revisar
    from mide import Medida
    _, h = _calibrada()
    buena = dict(largo=30.0, alto=1.81, ancho=10.03, socavado=0.39, poro=0.0, sin_soldar=0.0, invalidos=0.0, invalidos_pie=0.0)
    bloque = lambda y: np.where(np.abs(y) < 10, 3.0, 0.0)

    def revisa(linea, caso, *dice, medida=buena, no=()):
        r = algo(revisar(h, linea, Medida(**medida)), "una lista: vacía si todo está bien")
        cierto(isinstance(r, list) and all(isinstance(x, str) for x in r), f"{caso}: debe regresar una lista de textos, y regresaste {type(r).__name__}")
        texto = "; ".join(r)
        if not dice:
            cierto(not r, f"{caso}: no debe quejarse, y dijo «{texto}»")
        cierto(r or not dice, f"{caso}: regresaste una lista vacía, o sea «puede arrancar»")
        for x in dice:
            cierto(re.search(x, texto), f"{caso}: la lista debe decir {x.replace(chr(92), '')}, y dice «{texto}»")
        for x in no:
            cierto(x not in texto, f"{caso}: solo eso está mal, y también te quejaste de «{x}»: «{texto}»")
    revisa(_linea(bloque), "la cámara como se calibró y la maestra dentro de lo suyo")
    revisa(_linea(lambda y: bloque(y) + 0.5), "la banda 0.5 mm más arriba, con el bloque y su base encima")
    revisa(_linea(lambda y: bloque(y) + 0.02 * y), "la banda inclinada un grado y pico, con el bloque bien apoyado en su base")
    revisa(_linea(bloque, 0.5), "la cámara girada medio grado", r"bloque", r"3\.03[678]|3\.04", no=("alto", "ancho", "socavado"))
    revisa(_linea(bloque, -0.5), "la cámara girada medio grado para el otro lado", r"bloque", r"2\.96")
    revisa(_linea(lambda y: np.where(np.abs(y) < 10, 3.0 + 0.006 * y, 0.0)), "un bloque con una rebaba debajo: en promedio mide 3.000, y queda ladeado 0.1 mm", r"bloque")
    revisa(_linea(bloque), "la maestra con la ventana sucia: socavado de 0.27", r"socavado", r"0\.27", r"0\.40?", medida=buena | {"socavado": 0.27}, no=("bloque", "alto", "ancho"))
    revisa(_linea(bloque), "la maestra con el alto en 1.90 y el ancho en 10.30", r"alto", r"1\.90?", r"ancho", r"10\.30?", medida=buena | {"alto": 1.90, "ancho": 10.30}, no=("bloque", "socavado"))
    revisa(_linea(bloque), "la maestra con el alto en 1.70: de menos también es falla", r"alto", medida=buena | {"alto": 1.70})
    revisa(_linea(bloque), "una maestra que no se pudo medir: todo en nan", r"alto", r"ancho", r"socavado", medida={})
    y = _calibrada()[0].y

    def tapa(donde, caso):
        linea = _linea(bloque)
        linea[donde(y)] = np.nan
        try:
            revisa(linea, caso, r"bloque")
        except (ValueError, TypeError, np.linalg.LinAlgError) as e:
            raise Falta(f"{caso}: tronó con {type(e).__name__}: {e}. Antes de ajustar una recta, cuenta cuántos puntos quedaron; si son pocos, regresa ahí mismo una lista que lo diga") from e
    tapa(lambda y: np.ones_like(y, bool), "sin nada de luz sobre el bloque")
    tapa(lambda y: np.abs(y) > 12, "se ve el bloque pero no su base")
    tapa(lambda y: np.abs(y) < 11, "se ve la base pero no el bloque")
    linea = _linea(bloque)
    linea[100:140] = np.nan
    revisa(linea, "la línea con un hueco chico en la base")


# ---------------------------------------------------------------- paso 3
@prueba("pendiente")
def _():
    from arranque import pendiente
    with tempfile.TemporaryDirectory() as t:
        datos = Path(t)
        f = datos / "arranque.json"

        def dice(caso, contiene=None, **k):
            try:
                r = pendiente(datos, **k)
            except NotImplementedError:
                raise
            except Exception as e:  # noqa: BLE001
                raise Falta(f"{caso}: tronó con {type(e).__name__}: {e}. Eso no es una avería, es un motivo para no medir: atrápalo y dilo") from e
            if contiene is None:
                return cierto(r is None, f"{caso}: debe regresar None, o sea «nada pendiente», y regresó {r!r}")
            cierto(isinstance(r, str) and r.strip(), f"{caso}: regresaste {r!r}, y con eso el ciclo creería que ya puede medir. Regresa un texto con el motivo")
            cierto(contiene in r, f"{caso}: el motivo debe decir «{contiene}», y dice «{r}»")
        escribe = lambda hace_horas, fallas: f.write_text(json.dumps({"hora": time.time() - hace_horas * HORA, "fallas": fallas}))
        dice("el primer día, sin archivo", "")
        f.write_text('{"hora": 17667')
        dice("con el archivo a medias, porque se fue la luz al escribirlo", "")
        f.write_text("")
        dice("con el archivo vacío", "")
        escribe(0, [])
        dice("con una revisión recién hecha y sin fallas")
        escribe(0, ["el bloque de 3 mm mide 3.037"])
        dice("con una revisión que salió mal", "3.037")
        escribe(27, [])
        dice("con una revisión de hace 27 horas", "")
        motivos = []
        for horas in (27, 27.4):
            escribe(horas, [])
            motivos.append(pendiente(datos))
        cierto(motivos[0] == motivos[1], f"el motivo cambia mientras pasa el tiempo: «{motivos[0]}» y luego «{motivos[1]}». El ciclo escribe cada vez que el motivo cambia, y así llenaría la bitácora. Di que caducó, sin decir cuántas horas lleva")
        escribe(25.5, [])
        dice("con una revisión de hace 25 horas y media")
        dice("con una revisión de hace 25 horas y media, si solo vale 12", "", vale_horas=12)
        shutil.rmtree(datos / "nada", ignore_errors=True)
        cierto(sorted(x.name for x in datos.iterdir()) == ["arranque.json"], "pendiente() solo pregunta: no debe crear ni borrar archivos")
        cierto(json.loads(f.read_text())["fallas"] == [], "pendiente() cambió arranque.json, y solo debe leerlo")


# ---------------------------------------------------------------- paso 4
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
        from mide import Medida
        cierto(callable(perdidos), "a ins.una() le toca también perdidos, sin paréntesis: es la función que cuenta, no su respuesta")
        self.piezas.append(pieza)
        self.fotos.append(cuadros)
        self.plc.escribir(11, 2)
        self.plc.entregar(pieza, "OK", Medida())
        return "OK", [], Medida()


@contextlib.contextmanager
def _oye():
    """Lo que el programa anota, sin que salga en tu pantalla."""
    texto, raiz = io.StringIO(), logging.getLogger()
    nivel, otros = raiz.level, raiz.handlers[:]
    raiz.handlers[:] = [logging.StreamHandler(texto)]
    raiz.setLevel(logging.INFO)
    try:
        with contextlib.redirect_stdout(texto):
            yield texto
    finally:
        raiz.handlers[:] = otros
        raiz.setLevel(nivel)


@prueba("ciclo", tope=30)
def _():
    with _oye() as anotado:
        _ciclo(anotado)


def _ciclo(anotado):
    import enlace_plc as R
    from planta import ciclo
    from plc_sim import PlcSim
    plc = PlcSim()
    enlace = R.Enlace("127.0.0.1", plc.puerto)
    escritos, escribir = [], enlace.escribir

    def espia(reg, *v):
        escritos.append((reg, *v))
        escribir(reg, *v)
    enlace.escribir = espia
    enlace.escribir(R.ESTADO, R.LISTA)                       # así la deja Inspector al nacer
    ins, falta = _Instrumento(enlace), [None]
    h = _Hilo(lambda seguir: ciclo(ins, enlace, lambda: "las fotos", lambda: 0, seguir, lambda: falta[0]))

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
        # lo que ya hacía el ciclo de la base
        quieto = hueco(0.8)
        cierto(quieto < 0.5, f"sin órdenes, el latido estuvo quieto {quieto:.1f} s. Late mientras esperas: al menos cada 0.5 s")
        for n in (7, 8):
            pide(n)
            time.sleep(0.1)
            confirma()
        cierto(ins.piezas == [7, 8], f"el PLC pidió las piezas 7 y 8, una vez cada una, y mediste {ins.piezas}. Mientras no llegue el enterado, la misma orden sigue puesta: no es una nueva")
        cierto(all(f == "las fotos" for f in ins.fotos), "a ins.una() le tocan las fotos de esa pieza: llama a cuadros(), con paréntesis")
        cierto(any(re.search(r"\b7\b", x) and "OK" in x for x in anotado.getvalue().splitlines()), "mediste la pieza 7 y no quedó anotada. Después de cada una, logging.info con su número, el resultado y las causas")
        pide(9)
        quieto = hueco(0.7)
        cierto(quieto < 0.5, f"mientras esperabas el enterado, el latido estuvo quieto {quieto:.1f} s: ahí también se late")
        plc.poner(R.PIEZA, 10)                               # el PLC se siguió de largo: pide otra y nunca confirmó
        h.espera(lambda: ins.piezas[-1] == 10, 2, "el PLC pidió la pieza 10 sin confirmar la 9 y te quedaste esperando para siempre. Una orden con otro número también vale como enterado")
        confirma()
        # lo nuevo: la revisión caduca con el servicio prendido
        falta[0] = "la revisión de arranque ya caducó"
        h.espera(lambda: plc.leer(R.ESTADO) == 0, 1.2, "la revisión caducó con el servicio prendido y, un segundo después, ESTADO sigue en LISTA. Pregunta pendiente() en cada latido, no solo al arrancar, y si hay un motivo escribe un 0 en ESTADO")
        plc.poner(R.ENTERADO, 0)
        plc.poner(R.PIEZA, 11)
        plc.poner(R.PIDE, 1)
        escritos.clear()
        quieto = hueco(1.0)
        cierto(11 not in ins.piezas, "sin revisión vigente, el PLC pidió la pieza 11 y la mediste. Mientras falte la revisión no se atiende ninguna orden")
        cierto(plc.leer(R.ESTADO) == 0, f"sin revisión vigente, ESTADO quedó en {plc.leer(R.ESTADO)} y debe quedarse en 0")
        cierto(quieto < 0.5, f"sin revisión vigente, el latido estuvo quieto {quieto:.1f} s. No estar lista no es estar muerta: sigue latiendo, y así el PLC sabe cuál de las dos es")
        veces = sum(x[0] == R.ESTADO for x in escritos)
        cierto(veces == 0, f"en un segundo en que nada cambió, volviste a escribir ESTADO {veces} veces. Escríbelo solo cuando el motivo cambie: guarda el anterior y compáralo")
        cierto("caduc" in anotado.getvalue(), "te declaraste no lista y no anotaste por qué. Usa logging.warning con el motivo: es lo único que verá quien llegue a arreglarlo")
        n = anotado.getvalue().count("caduc")
        cierto(n < 4, f"anotaste el mismo motivo {n} veces en un segundo: la bitácora se llena y ya nadie la lee. Anótalo solo cuando cambie")
        falta[0] = None                                      # alguien hizo la revisión
        t = time.monotonic()
        h.espera(lambda: ins.piezas[-1] == 11, 1.5, lambda: "ya se hizo la revisión y, un segundo después, el programa sigue sin atender al PLC" + (
            ": ESTADO quedó en 0. Cuando el motivo se quita, escribe LISTA" if plc.leer(R.ESTADO) == 0 else ""))
        cierto(any(x[:2] == (R.ESTADO, R.LISTA) for x in escritos), "ya se hizo la revisión y mediste, pero nunca escribiste LISTA en ESTADO: el PLC de verdad no te habría pedido nada")
        cierto(time.monotonic() - t < 1.5, "tardaste más de un segundo en volver a estar lista")
        confirma()
        cierto(h.termina(), "seguir() ya dice que no, y el ciclo no termina. Va en la condición del while de afuera")
        h.revisa()
        # y si falta desde que arranca
        enlace.escribir(R.ESTADO, R.LISTA)
        h2 = _Hilo(lambda seguir: ciclo(ins, enlace, lambda: "las fotos", lambda: 0, seguir, lambda: "falta la revisión de arranque"))
        try:
            h2.espera(lambda: plc.leer(R.ESTADO) == 0, 1.2, "arrancaste sin revisión, y ESTADO sigue en LISTA, como lo dejó Inspector. La primera vuelta también debe preguntar")
        finally:
            h2.termina(1)
    finally:
        falta[0] = None
        with contextlib.suppress(Exception):
            confirma()
        h.termina(0.5)
        enlace.c.close()
        plc.apagar()


# ---------------------------------------------------------------- paso 5
ESPERA = """
import signal, sys, time
import planta
def aviso(*a):
    planta.detener(*a)
    print("regresó", flush=True)
signal.signal(signal.SIGTERM, aviso)
try:
    print("listo", flush=True)
    time.sleep(20)
finally:
    print("cerrando", flush=True)
    time.sleep(0.5)
    print("cerrado", flush=True)
"""


@prueba("detener", tope=25)
def _():
    p = subprocess.Popen([sys.executable, "-B", "-c", ESPERA], cwd=RAIZ / "pipeline", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        primera = p.stdout.readline().strip()
        cierto(primera == "listo", f"el programa de prueba no arrancó: {primera}")
        p.send_signal(signal.SIGTERM)
        salio = p.stdout.readline().strip()
        cierto(salio != "regresó", "detener() regresó, y el programa siguió trabajando como si nadie le hubiera pedido parar. Tiene que lanzar SystemExit con el código 143")
        cierto(salio == "cerrando", f"le pedí que parara y no pasó por el finally: así nadie le avisa al PLC. Dijo «{salio or 'nada'}»")
        with contextlib.suppress(ProcessLookupError):
            p.send_signal(signal.SIGTERM)                    # el segundo aviso, a la mitad del cierre
        resto, _ = p.communicate(timeout=10)
    finally:
        p.kill()
        p.wait()
    if "NotImplementedError" in resto:
        raise NotImplementedError("todavía está vacía")
    cierto("cerrado" in resto, "llegó un segundo SIGTERM a la mitad del cierre y lo cortó. El aviso llega dos veces, de systemd y de uv: al recibir el primero, di que los demás se ignoren (signal.SIG_IGN)")
    cierto(p.returncode == 143, f"tu programa sale con el código {p.returncode} y debe salir con 143, que es 128 + 15: así se escribe «me lo pidió SIGTERM»")


# ---------------------------------------------------------------- paso 6
@prueba("servicio")
def _():
    from instala import directivas
    ruta = RAIZ / "pipeline" / "despliegue" / "vision-soldadura.service"
    pares = directivas(ruta.read_text())
    hay = lambda n: [v for s, x, v in pares if (s, x) == ("Service", n)]
    huecos = [(1, "el usuario", ("User",)), (2, "el programa que arranca", ("ExecStart",)), (3, "que vuelva siempre", ("Restart",)),
              (4, "la salida limpia y la espera", ("SuccessExitStatus", "RestartSec")), (5, "el disco de solo lectura y la carpeta de los datos", ("ProtectSystem", "ReadWritePaths"))]
    for n, que, nombres in huecos:
        for x in nombres:
            otra = [s for s, y, _ in pares if y == x and s != "Service"]
            cierto(not otra, f"{x}= quedó en la sección [{otra[0] if otra else ''}], y ahí systemd lo ignora. Va en [Service]")
        if not any(hay(x) for x in nombres):
            raise NotImplementedError(f"falta el hueco {n} del servicio: {que}")
    for _, _, nombres in huecos:
        for x in nombres:
            cierto(hay(x), f"falta {x}=")
            cierto(len(hay(x)) == 1, f"{x}= aparece {len(hay(x))} veces: deja una sola")
            cierto("#" not in hay(x)[0], f"en {x}={hay(x)[0]}, lo que va después del # no es un comentario: systemd lo toma como parte del valor. Los comentarios van en su propio renglón")
    v = {x: hay(x)[0] for _, _, nombres in huecos for x in nombres}
    cierto(v["User"] not in ("root", "0"), "con User=root, un error de tu programa puede cambiar cualquier cosa de la computadora. Usa el usuario vision")
    igual(v["User"], "vision", "User=")
    arranca = v["ExecStart"].split()
    cierto(arranca[0].startswith("/"), f"ExecStart= empieza con «{arranca[0]}». Escribe la ruta completa, /usr/local/bin/uv: así no depende de en qué carpetas busque Linux")
    igual(arranca[0], "/usr/local/bin/uv", "el programa de ExecStart=")
    cierto("run" in arranca[1:2], f"ExecStart= dice «{v['ExecStart']}». Después de uv va run")
    cierto("--offline" in arranca, "a ExecStart= le falta --offline: sin eso, uv puede salir a internet al arrancar, y el día que no haya red el servicio no levanta")
    cierto("--frozen" in arranca, "a ExecStart= le falta --frozen: que use las versiones del archivo .lock tal cual, sin buscar otras. (--locked no es lo mismo: primero comprueba que el .lock esté al día, y si no lo está, no arranca)")
    cierto("planta.py" in arranca, f"ExecStart= no corre planta.py: dice «{v['ExecStart']}»")
    cierto("&&" not in arranca and ";" not in arranca and "|" not in arranca, "ExecStart= no es una terminal: no entiende &&, ; ni |. Un solo programa con sus opciones")
    cierto(v["Restart"] == "always", f"Restart={v['Restart']}" + (": si el programa sale «bien», con 0 o con 143, nadie lo levanta. En una línea debe volver siempre" if v["Restart"] == "on-failure" else ": si el programa muere, no vuelve en todos los casos. Debe volver siempre"))
    cierto("143" in v["SuccessExitStatus"].split(), f"SuccessExitStatus={v['SuccessExitStatus']}: debe incluir 143, el código con el que sale tu detener()")
    cierto(re.fullmatch(r"2(\.0+)?\s*(s|sec|second|seconds)?|2000\s*ms", v["RestartSec"]), f"RestartSec={v['RestartSec']}: que espere 2 segundos")
    cierto(v["ProtectSystem"] == "strict", f"ProtectSystem={v['ProtectSystem']}: con strict, todo el disco queda de solo lectura. Las otras opciones dejan partes abiertas")
    rutas = v["ReadWritePaths"].split()
    cierto(rutas == ["/var/lib/vision-soldadura"], f"ReadWritePaths={v['ReadWritePaths']}: solo la carpeta de los datos, /var/lib/vision-soldadura" + (". Con la del programa abierta, un error podría cambiar tu versión" if any("opt" in x or x == "/" for x in rutas) else ""))
    for s, n, debe in (("Unit", "StartLimitIntervalSec", "0"), ("Service", "WorkingDirectory", "/opt/vision-soldadura/actual"), ("Service", "NoNewPrivileges", "true"), ("Install", "WantedBy", "multi-user.target")):
        cierto((s, n, debe) in pares, f"faltó {n}={debe} en [{s}]. Ya venía escrito: regrésalo")


# ================================================================ el programa completo, con lo instalado y la celda de hoy
@prueba("mundo")
def _():
    import arranque, grr, planta  # noqa: E401, F401 — que tus archivos se dejen leer
    faltan = [x for x in ("visor/servidor.py", "visor/pagina/index.html", "planta/arranca.sh", "planta/version.sh", "planta/prueba_linux.sh", "mundo/instala.py", "mundo/revision.py", "mundo/dia.py",
                          "mundo/examen.py", "mundo/linea.py", "pipeline/planta.py.lock", "pipeline/plc/celda.st", "pipeline/despliegue/vision-soldadura.service") if not (RAIZ / x).exists()]
    cierto(not faltan, f"al kit le faltan archivos: {', '.join(faltan)}. Vuelve a descomprimirlo")
    from calibra import a_mm
    from inspecciona import Inspector
    from norma import limites
    cam, h = _calibrada()
    casi(a_mm(h, *cam.o.a_pixel(0.0, 1.5)), (0.0, 1.5), 0.01, "lo de las estaciones anteriores: un punto a 1.5 mm de altura, de ida y vuelta", "mm", "ya viene resuelto: si lo cambiaste, uv run mundo/reiniciar.py lo regresa")
    igual(limites("C", 6.0, 10.0), {"alto": 2.5, "socavado": 0.5, "poro": 6.0 * 0.2}, "los límites de la norma")
    cierto(callable(Inspector.una), "inspecciona.py ya viene resuelto")


def _lista_la_calibracion():
    cierto((RAIZ / "pipeline" / "datos_generados" / "calibracion.json").exists(), "falta calibrar: uv run correr.py calibra")


@prueba("revision", tope=30)
def _():
    from arranque import simulada
    from mundo import camara
    from revision import calibracion
    _lista_la_calibracion()
    fallas = simulada(camara(semilla=9), calibracion())      # no la guarda: guardarla es cosa tuya, con correr.py revision
    cierto(not fallas, f"hoy no se puede medir: {'; '.join(fallas)}. Míralo con calma: uv run correr.py revision")


@prueba("lista")
def _():
    import enlace_plc as R
    from arranque import pendiente
    from instala import DATOS
    from planta import ciclo
    from plc_sim import PlcSim
    motivo = pendiente(DATOS)
    cierto(motivo is None, f"el servicio no se declara listo: {motivo}. Se hace con uv run correr.py revision")
    plc = PlcSim()
    enlace = R.Enlace("127.0.0.1", plc.puerto)
    enlace.escribir(R.ESTADO, R.LISTA)
    with _oye():
        h = _Hilo(lambda seguir: ciclo(_Instrumento(enlace), enlace, lambda: iter(()), lambda: 0, seguir, lambda: pendiente(DATOS)))
        try:
            h.espera(lambda: plc.leer(R.LATIDO) > 1 and plc.leer(R.ESTADO) == R.LISTA, 2, "la revisión está vigente y el servicio no quedó listo en 2 segundos")
        finally:
            h.termina(1)
            enlace.c.close()
            plc.apagar()


@prueba("deriva")
def _():
    from revision import brillo_de_hoy, brillo_de_la_entrega
    antes = brillo_de_la_entrega()
    cierto(antes, "falta el brillo del día de la entrega: uv run correr.py revision --entrega")
    hoy = brillo_de_hoy()
    cierto(hoy >= 0.8 * antes, f"el brillo de la línea bajó de {antes:.0f} a {hoy:.0f}, un {100 * (1 - hoy / antes):.0f} %. Lo que se acepta es una quinta parte")


@prueba("version", tope=60)
def _():
    from instala import cual, prueba_version
    cierto(cual(), "no hay nada instalado: uv run correr.py instala")
    _lista_la_calibracion()
    mal = prueba_version()
    cierto(not mal, "; ".join(mal))


@prueba("linux", tope=240)
def _():
    if "linux" not in sys.argv:
        raise SinEquipo("es opcional, pide Docker y tarda un minuto. Con la planta prendida: uv run verificar.py linux")
    if not shutil.which("docker"):
        raise SinEquipo("no encuentro Docker. Es opcional: con instalacion/ ya probaste lo demás")
    try:
        hay = subprocess.run(["docker", "ps", "--quiet", "--filter", "name=^dojo-planta$"], capture_output=True, text=True, timeout=15)
    except subprocess.TimeoutExpired:
        raise SinEquipo("Docker no contesta. Es opcional") from None
    if hay.returncode or not hay.stdout.strip():
        raise SinEquipo("la planta de Docker no está prendida. Se prende con bash planta/arranca.sh")
    r = subprocess.run(["bash", "planta/prueba_linux.sh", "../pipeline"], cwd=RAIZ, capture_output=True, text=True, timeout=230, env=os.environ)
    fin = (r.stdout + r.stderr).strip().splitlines()[-4:]
    cierto(r.returncode == 0 and "las cinco pasaron" in r.stdout, f"en Linux no pasó: {' / '.join(fin)}. Completo: bash planta/prueba_linux.sh ../pipeline")
