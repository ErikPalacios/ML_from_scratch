"""La línea completa, en tiempo real: la banda, el PLC y tu programa de visión, cada quien por su lado. Lo trae el kit.

    uv run correr.py gemelo                    # terminal 1: el PLC. O el de Docker: bash planta/arranca.sh
    uv run correr.py linea                     # terminal 2: cuatro piezas de 300 mm
    uv run correr.py linea --piezas 0,3        # cuáles del LOTE de pieza.py
    uv run correr.py linea --tarda 1           # la cuenta de cada pieza tarda 1 s más
    uv run correr.py linea --tarda 1 --callada # y además no late mientras calcula

Tuyo es: el disparo, Inspector.una, latiendo, las métricas y, del otro lado del cable, el PLC. El ciclo y los reintentos son
los de la estación de base. La banda es planta/maquina.py. Si el visor está prendido, lo dibuja.
"""
import argparse
import json
import logging
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
from pymodbus import ModbusException
from pymodbus.client import ModbusTcpClient

import inspecciona
import pico
from calibra import calibrar
from enlace_plc import Enlace
from geometria import leer_config
from inspecciona import DATOS, Inspector
from lote import _nube_en_vivo
from mundo import camara
from patron import guardada
from pieza import LOTE, sombra
from servicio import ciclo, no_te_caigas
from visor import Visor
from visor.mundo_laser import pieza_real

PULSOS, CUAL, SALTO = 31, 36, 10                         # registros del encoder y de la pieza que viene; un dibujo cada 10 fotos
ANTES, DESPUES = 70.0, 2.0                               # mm de la fotocelda al láser; mm de banda vacía al final


class CamaraEnLaBanda:
    """Una foto por disparo, al paso de la banda: si la banda se para, las fotos se acaban. Los disparos los pone tu `posiciones`,
    con la celda como está hoy. Los dibujos se hacen antes: dibujar en vivo no alcanzaría."""

    def __init__(self, cfg, cuales, v):
        self.cfg, self.v, self.cam, self.dibujos, self.pieza = cfg, v, camara(cfg, semilla=11), {}, None
        self.red = ModbusTcpClient(cfg["plc"]["host"], port=cfg["plc"]["puerto"], timeout=0.5)
        y, paso = self.cam.y, 1.0
        for c in sorted(set(cuales)):
            s = np.arange(paso / 2, LOTE[c].largo, paso)
            z, rho = LOTE[c].superficie(s, y).astype(np.float32), LOTE[c].reflectancia(s, y).astype(np.float32)
            tapado = sombra(z, paso, cfg["optica"]["angulo"])
            self.dibujos[c] = [self.cam.cuadro(z[i], rho[i], tapado[i]) for i in range(len(s))]
        self.vacio = self.cam.cuadro(np.full(len(y), -cfg["pieza"]["espesor"], np.float32), np.full(len(y), 0.05, np.float32), np.zeros(len(y), bool))

    @property
    def perdidos(self):
        return self.cam.perdidos

    def _encoder(self):
        try:
            if not self.red.connected and not self.red.connect():
                raise ConnectionError("no contesta el PLC")
            r = self.red.read_holding_registers(PULSOS, count=CUAL - PULSOS + 1)
        except ModbusException as e:
            raise ConnectionError("no contesta el PLC") from e
        return r.registers[0] * 65536 + r.registers[1], r.registers[CUAL - PULSOS]

    def pasar(self, silencio=0.5):
        inicio, cual = self._encoder()
        self.pieza, dibujo, paso = LOTE[cual], self.dibujos[cual], self.cfg["banda"]["pulso"]
        pieza_real(self.v, self.pieza, -ANTES)
        donde = np.r_[np.arange(-ANTES, 0, paso), self.cam.posiciones(self.pieza.largo), self.pieza.largo + np.arange(0, DESPUES, paso)]
        va, movio, hoy = -ANTES, time.monotonic(), self.cam
        for s in donde:                                  # en qué mm de la pieza cae cada disparo
            while va < s:                                # la banda todavía no llega ahí
                nuevo = (self._encoder()[0] - inicio) % 2**32 / 10 - ANTES
                if nuevo > va:
                    va, movio = nuevo, time.monotonic()
                elif time.monotonic() - movio > silencio:
                    raise TimeoutError("la banda se paró a media pieza")
                else:
                    time.sleep(0.002)
            if hoy.e["se_pierden"] and hoy.azar.random() < hoy.e["se_pierden"]:
                hoy.perdidos += 1
                continue
            self.v.mundo_avance(s)
            yield (dibujo[min(int(s), len(dibujo) - 1)] if 0 <= s < self.pieza.largo else self.vacio).copy()


class ALaVista(Inspector):
    """Tu Inspector, con la escena prendida. No cambia nada de lo que decide."""
    dibuja, camara = None, None

    def una(self, pieza, cuadros, perdidos=lambda: 0):
        r, causas, m = super().una(pieza, self._mira(cuadros) if self.camara.v.abierto else cuadros, perdidos)
        self.camara.v.veredicto(r, causas, m)
        return r, causas, m

    def _mira(self, cuadros):
        for i, img in enumerate(cuadros):
            if i % SALTO == 0:
                fila = pico.extraer(img)[0]
                self.camara.v.imagen(img)
                self.camara.v.linea(fila)
                self.camara.v.perfil(*self.dibuja(fila), s_mm=(i - ANTES / self.paso) * self.paso)
            yield img


def banda(cuales, velocidad, dice):
    """La máquina, en su propio programa: banda, fotocelda, encoder, empujador y operador."""
    p = subprocess.Popen([sys.executable, "-u", str(Path(__file__).resolve().parent.parent / "planta" / "maquina.py"), "--piezas", ",".join(map(str, cuales)),
                          "--velocidad", str(velocidad), "--segundos", str(12 + 10 * len(cuales))], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for x in p.stdout:
        if x.strip():
            dice("máquina", x.strip() if "Traceback" not in x else "se quedó sin PLC")
        if "Traceback" in x:
            p.kill()
            break
    return p.wait()


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="uv run correr.py linea", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--piezas", default="0,1,2,0", help="del 0 al 5, separadas por comas")
    a.add_argument("--tarda", type=float, default=0.0, help="segundos de más en cada cuenta")
    a.add_argument("--callada", action="store_true", help="no late mientras calcula")
    a = a.parse_args()
    cuales = [int(x) for x in a.piezas.split(",") if x.strip().isdigit() and int(x) < len(LOTE)]
    if not cuales:
        raise SystemExit("--piezas lleva números del 0 al 5 separados por comas. Son las del LOTE de pieza.py")
    for ajeno in ("pymodbus", "asyncio"):
        logging.getLogger(ajeno).setLevel(logging.CRITICAL + 1)
    cfg, t0 = leer_config(), None
    dice = lambda quien, x: print(f"{'' if t0 is None else f'{time.monotonic() - t0:6.1f} s':>8}  {quien:<8} {x}", flush=True)

    class AQuien(logging.Handler):
        def emit(self, r):
            dice("visión", r.getMessage())
    logging.basicConfig(level=logging.INFO, handlers=[AQuien()])

    v = Visor(paso=cfg["banda"]["pulso"], nombre="linea")
    if (h := guardada()) is None:
        h = calibrar(camara(cfg, semilla=4))[0]
    camara(cfg).posiciones(1.0)                          # si falta, que se sepa antes de dibujar
    cam = CamaraEnLaBanda(cfg, cuales, v)
    ALaVista.camara, ALaVista.dibuja = cam, staticmethod(_nube_en_vivo(cfg, h)[1])
    if a.tarda:
        medir = inspecciona.medir
        inspecciona.medir = lambda *x: (time.sleep(a.tarda), medir(*x))[1]
    if a.callada:
        inspecciona.latiendo = lambda trabajo, latir, tope: trabajo()
    DATOS.mkdir(exist_ok=True)
    for viejo in ("piezas.jsonl", "soldadura.prom"):
        (DATOS / viejo).unlink(missing_ok=True)
    acabo, arranca = threading.Event(), threading.Event()

    def turno():
        try:
            plc = Enlace(cfg["plc"]["host"], cfg["plc"]["puerto"])
        except ConnectionError as e:
            raise ConnectionError(f"{e}. ¿Ya lo prendiste en otra terminal?") from e
        logging.info("conectada al PLC en %s:%s", cfg["plc"]["host"], cfg["plc"]["puerto"])
        try:
            ins = ALaVista(cfg, h, plc)
            plc.latir()
            arranca.set()
            ciclo(ins, plc, cam.pasar, lambda: cam.perdidos, seguir=lambda: not acabo.is_set())
        finally:
            plc.cerrar()

    def vision():
        try:
            no_te_caigas(turno, seguir=lambda: not acabo.is_set())
        except Exception as e:  # noqa: BLE001 — un error que nadie esperaba: se cuenta y se acaba, no se queda colgada
            dice("visión", f"SE CAYÓ: {type(e).__name__}: {e}")
            arranca.set()
    hilo = threading.Thread(target=vision, daemon=True)
    hilo.start()
    try:
        if not arranca.wait(12):
            raise SystemExit("no hay PLC. Préndelo en otra terminal con uv run correr.py gemelo, y vuelve a correr esto")
        t0 = time.monotonic()
        if hilo.is_alive():
            banda(cuales, cam.cam.e["velocidad"] or cfg["banda"]["velocidad"], dice)
        time.sleep(0.3)                                  # que la última alcance a cerrar su trato
    except KeyboardInterrupt:
        pass
    acabo.set()
    hilo.join(6)
    if (DATOS / "piezas.jsonl").exists():
        print("\nlo que quedó escrito en pipeline/datos_generados/piezas.jsonl:")
        for x in (DATOS / "piezas.jsonl").read_text().splitlines():
            r = json.loads(x)
            print(f"  pieza {r['pieza']}: {r['resultado']}{': ' + '; '.join(r['causas']) if r['causas'] else ''}{'' if r['entregada'] else ' (no se pudo entregar)'}")
