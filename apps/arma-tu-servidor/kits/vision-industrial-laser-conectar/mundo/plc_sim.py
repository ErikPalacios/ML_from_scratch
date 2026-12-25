"""El otro lado del cable: un servidor Modbus TCP de verdad que pide medidas y las recibe como lo haría el PLC.

Solo prueba el saludo. El programa del PLC, con su cola, su empujador y sus paros, se prueba en celda_sim.py."""
import asyncio
import socket
import threading
import time

from pymodbus.server import ModbusTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice

import enlace_plc as R


class PlcSim:
    def __init__(self, espera_max=5.5):
        with socket.socket() as s:                       # un puerto libre, el que sea
            s.bind(("127.0.0.1", 0))
            self.puerto = s.getsockname()[1]
        self.espera_max = espera_max
        self.bitacora = []
        self.lazo = asyncio.new_event_loop()
        threading.Thread(target=self.lazo.run_forever, daemon=True).start()
        self._en_lazo(self._abrir())

    async def _abrir(self):
        registros = SimData(0, count=40, values=0, datatype=DataType.REGISTERS)
        self.srv = ModbusTcpServer(SimDevice(1, registros), address=("127.0.0.1", self.puerto))
        await self.srv.serve_forever(background=True)

    def _en_lazo(self, tarea):
        return asyncio.run_coroutine_threadsafe(tarea, self.lazo).result(3)

    def leer(self, reg):
        return self._en_lazo(self.srv.async_getValues(1, 3, reg, 1))[0]

    def poner(self, reg, valor):
        self._en_lazo(self.srv.async_setValues(1, 16, reg, [valor]))

    # region secuencia
    def pedir(self, pieza):
        """Llegó una pieza a la fotocelda: se anota y se pide la medida."""
        self.poner(R.ENTERADO, 0)
        self.poner(R.PIEZA, pieza)
        self.poner(R.PIDE, 1)
        self.t = time.monotonic()

    def recoger(self, pieza):
        """Espera la respuesta que trae ese número. Lo que no sea un 1, o no llegue a tiempo, se aparta."""
        while time.monotonic() - self.t < self.espera_max:
            if self.leer(R.ESTADO) == R.HAY_RESULTADO and self.leer(R.RES_PIEZA) == pieza:
                bueno = self.leer(R.RESULTADO) == 1
                self.poner(R.PIDE, 0)
                self.poner(R.ENTERADO, 1)
                self.bitacora.append((pieza, "pasa" if bueno else "se aparta"))
                return bueno
            time.sleep(0.005)
        self.poner(R.PIDE, 0)
        self.poner(R.ENTERADO, 1)                        # también aquí: si contesta tarde, que no se quede esperando
        self.bitacora.append((pieza, "se aparta: no hubo respuesta"))
        return False
    # endregion

    def apagar(self):
        self._en_lazo(self.srv.shutdown())
