# /// script
# requires-python = ">=3.12"
# dependencies = ["pymodbus==3.17.0"]
# ///
"""La máquina de mentiras: banda, fotocelda, encoder, empujador y operador, conectados al PLC por la red.

    uv run maquina.py                    # cuatro piezas a 100 mm/s: buena, con socavado, con un poro y buena
    uv run maquina.py --piezas 0,1 --velocidad 60

Corre en tiempo real. En la planta estas señales llegarían por cables a las tarjetas del PLC."""
import argparse
import time

from pymodbus.client import ModbusTcpClient

LARGO, EMPUJADOR, PULSOS_MM = 300, 510, 10               # mm; el empujador, medido desde la fotocelda
SENALES, BOBINAS, PASO = 30, 5, 0.01                     # primer registro de los sensores; salidas del PLC; segundos


class Cables:
    def __init__(self, puerto=5502, host="127.0.0.1"):
        self.c = ModbusTcpClient(host, port=puerto, timeout=1)
        if not self.c.connect():
            raise SystemExit(f"no contesta el PLC en {host}:{puerto}. ¿Corriste arranca.sh?")

    def pon(self, foto, pulsos, seguridad, repone, avance, cual):
        r = self.c.write_registers(SENALES, [int(foto), pulsos >> 16, pulsos & 0xFFFF, int(seguridad), int(repone), int(avance), cual])
        if r.isError():
            raise SystemExit(f"el PLC no aceptó las señales: {r}")

    def lee(self):
        """(banda en marcha, empujador, verde, ámbar, roja)"""
        return self.c.read_coils(0, count=BOBINAS).bits[:BOBINAS]

    def registros(self, desde, n):
        return self.c.read_holding_registers(desde, count=n).registers


def correr(cables, piezas, v=100.0, repone=(0.5,), puerta=None, vacia=None, segundos=60, pulso0=2**32 - 3000, cada_vuelta=None, avisa=print):
    """`piezas`: (mm que le faltan para la fotocelda, qué pieza es). Regresa qué fue de cada una y los segundos con la banda parada."""
    x, fin, movida, estirado, parada, luces = [-float(p) for p, _ in piezas], [None] * len(piezas), 0.0, 0.0, 0.0, None
    t0 = antes = time.monotonic()
    while (t := time.monotonic() - t0) < segundos:
        if vacia is not None and t >= vacia:                                 # el operador quita lo que hay en la celda
            fin, vacia = ["a mano" if f is None and x[k] > 0 else f for k, f in enumerate(fin)], None
        dentro = [k for k, f in enumerate(fin) if f is None]
        tapan = [k for k in dentro if 0 <= x[k] <= LARGO]
        cual = piezas[max(tapan, default=dentro[0] if dentro else 0)][1]
        cables.pon(bool(tapan), int(pulso0 + movida * PULSOS_MM) % 2**32, not (puerta and puerta[0] <= t < puerta[1]),
                   any(r <= t < r + 0.3 for r in repone), False, cual)
        if cada_vuelta:
            cada_vuelta(t, movida, x, fin)
        time.sleep(max(0.0, PASO - (time.monotonic() - t0 - t)))
        ahora = time.monotonic()
        dt, antes = ahora - antes, ahora
        banda, empuja, *color = cables.lee()
        if color != luces:
            luces = color
            avisa(f"{t:6.2f} s   luz {'verde' if color[0] else 'ámbar' if color[1] else 'roja' if color[2] else 'apagada'}, banda {'andando' if banda else 'parada'}")
        estirado = estirado + dt if empuja else 0.0
        for k in dentro:
            if estirado >= 0.3 and x[k] - LARGO < EMPUJADOR < x[k]:
                fin[k] = "apartada"
            elif x[k] - LARGO > EMPUJADOR + 60:
                fin[k] = "pasó"
            if fin[k]:
                avisa(f"{t:6.2f} s   pieza {k + 1}: {fin[k]}")
        if banda:
            movida += v * dt
            x = [a + v * dt for a in x]
        else:
            parada += dt
        if all(fin) and not empuja:
            break
    return fin, parada


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--piezas", default="0,1,2,0", help="cuáles del LOTE de pieza.py, separadas por comas")
    a.add_argument("--velocidad", type=float, default=100.0, help="mm/s")
    a.add_argument("--separacion", type=float, default=600.0, help="mm entre el inicio de una pieza y el de la siguiente")
    a.add_argument("--repone", default="0.5", help="en qué segundos el operador oprime «reponer», separados por comas")
    a.add_argument("--segundos", type=float, default=60.0)
    a = a.parse_args()
    lote = [(100 + i * a.separacion, int(p)) for i, p in enumerate(a.piezas.split(","))]
    fin, parada = correr(Cables(), lote, a.velocidad, [float(r) for r in a.repone.split(",")], segundos=a.segundos)
    print("\n" + ", ".join(f or "sigue en la celda" for f in fin) + f". Banda parada: {parada:.1f} s")
