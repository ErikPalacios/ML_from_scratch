# /// script
# requires-python = ">=3.12"
# dependencies = ["pymodbus>=3.11,<4"]
# ///
"""La plática entre la computadora de visión y el PLC, por Modbus TCP. Corre con `uv run enlace.py`.

Registros del PLC (que es el servidor):
    0–31  el buzón: una palabra por botella, número * 4 + dictamen (1 pasa, 2 rechaza)
    32    IdActual: el número que el PLC le puso a la última botella
    33    el latido de la visión
Todo el dictamen cabe en UNA palabra a propósito: el PLC nunca puede leer un número nuevo con un dictamen viejo.
"""
import threading
import time

from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException

PASA, RECHAZA = 1, 2


# region enlace
class Enlace:
    def __init__(self, ip, puerto=502):
        self.plc = ModbusTcpClient(ip, port=puerto, timeout=0.05, retries=0)     # si no contesta en 50 ms, ya no sirve
        self.candado, self.cuenta = threading.Lock(), 0                          # un solo cable para todos los trabajadores

    def _pedir(self, que, *a, **k):
        with self.candado:
            if not self.plc.connected and not self.plc.connect():
                raise ConnectionError("el PLC no contesta")
            try:
                r = getattr(self.plc, que)(*a, **k)
            except ModbusException as e:                                         # se venció el plazo. Se cuelga y se vuelve a marcar:
                self.plc.close()                                                 # una respuesta atrasada no debe contestar otra pregunta
                raise ConnectionError(str(e)) from e
        if r.isError():
            raise ConnectionError(str(r))
        return r

    def leer_id(self) -> int:
        """Se llama en cuanto llega la foto, antes de que pase la siguiente botella."""
        return self._pedir("read_holding_registers", 32, count=1).registers[0]

    def dictaminar(self, numero: int, pasa: bool):
        self._pedir("write_register", numero % 32, numero * 4 + (PASA if pasa else RECHAZA))

    def latir(self):
        self.cuenta = (self.cuenta + 1) % 30_000
        self._pedir("write_register", 33, self.cuenta)
# endregion


def plc_de_prueba(puerto, palabras, tropiezos=None):
    """Un servidor Modbus local que hace de PLC. `palabras` es una lista de 64 que comparten los dos lados.
    `tropiezos`: segundos que se tarda en contestar; cada uno se usa una vez."""
    import asyncio
    import struct

    async def atender(leer, escribir):
        try:
            while True:
                tx, _, _, unidad, f, dir_, n = struct.unpack(">HHHBBHH", await leer.readexactly(12))
                if f == 3:                                                       # leer registros
                    datos = struct.pack(">BB", f, 2 * n) + struct.pack(f">{n}H", *(p & 0xFFFF for p in palabras[dir_:dir_ + n]))
                else:                                                            # f == 6: escribir una palabra
                    palabras[dir_] = n
                    datos = struct.pack(">BHH", f, dir_, n)
                if tropiezos:
                    await asyncio.sleep(tropiezos.pop())
                escribir.write(struct.pack(">HHHB", tx, 0, len(datos) + 1, unidad) + datos)
                await escribir.drain()
        except asyncio.IncompleteReadError:
            escribir.close()

    async def servir():
        async with await asyncio.start_server(atender, "127.0.0.1", puerto) as s:
            listo.set()
            await s.serve_forever()

    listo = threading.Event()
    threading.Thread(target=lambda: asyncio.run(servir()), daemon=True).start()
    listo.wait()


if __name__ == "__main__":
    palabras = [0xFFFF] * 32 + [0] * 32
    plc_de_prueba(5021, palabras)
    enlace, tiempos = Enlace("127.0.0.1", 5021), []
    for numero in range(1, 2001):
        palabras[32] = numero                                                    # el PLC numeró una botella
        t0 = time.perf_counter()
        n = enlace.leer_id()
        enlace.dictaminar(n, pasa=n % 10 != 0)
        tiempos.append(1000 * (time.perf_counter() - t0))
        assert palabras[n % 32] == n * 4 + (1 if n % 10 else 2)
    tiempos.sort()
    print(f"2000 botellas, leer el número y dejar el dictamen: mediana {tiempos[1000]:.2f} ms, el más lento de cada mil {tiempos[1998]:.2f} ms")
    print(f"última palabra: {palabras[2000 % 32]} = botella {palabras[2000 % 32] // 4}, dictamen {palabras[2000 % 32] % 4}")
    print("(todo en la misma compu: en la planta hay que sumar la red y el ciclo del PLC)")
