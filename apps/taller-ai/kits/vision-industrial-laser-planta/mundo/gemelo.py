"""El PLC gemelo: tu `Celda` de Python, corriendo como PLC y contestando por Modbus TCP. Lo trae el kit, para quien no tiene Docker.

    uv run correr.py gemelo                  # hasta que oprimas Ctrl+C
    uv run correr.py gemelo --segundos 5     # se apaga solo

Usa el mismo puerto y los mismos registros que el PLC de Docker, así que tu programa no nota la diferencia. En lo que sí son
distintos: aquel corre tu celda.st, y éste, tu celda_sim.py.
"""
import argparse
import asyncio
import logging
import sys
import time

from pymodbus.server import ModbusTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice

import celda_sim
from mundo import estado

VUELTA = 0.02                                            # s: lo mismo que el de Docker
SALEN, ENTRAN, CABLES, BOBINAS = 0, 10, 30, 5            # Pide, Pieza, Enterado · Latido… · lo que en la planta serían cables


async def turno(puerto, segundos=None, avisa=print):
    """Cada vuelta: lee todas las entradas, corre el programa completo y escribe todas las salidas. Eso es un ciclo de scan."""
    nada, bits = SimData(0, count=1, values=0, datatype=DataType.REGISTERS), SimData(0, count=16, values=False, datatype=DataType.BITS)
    srv = ModbusTcpServer(SimDevice(1, ([bits], [bits], [SimData(0, count=41, values=0, datatype=DataType.REGISTERS)], [nada])), address=("127.0.0.1", puerto))
    await srv.serve_forever(background=True)
    avisa(f"el PLC gemelo contesta en 127.0.0.1, puerto {puerto}. Corre tu Celda cada {VUELTA * 1000:.0f} ms")
    c, inicio, antes, luz, larga, vueltas = celda_sim.Celda(), time.monotonic(), time.monotonic(), None, 0.0, 0
    try:
        while segundos is None or time.monotonic() - inicio < segundos:
            latido, est, res_pieza, resultado = await srv.async_getValues(1, 3, ENTRAN, 4)
            foto, alto, bajo, seguridad, repone, avance = await srv.async_getValues(1, 3, CABLES, 6)
            ahora = time.monotonic()
            celda_sim.DT, antes = ahora - antes, ahora                      # sus tiempos cuentan lo que de verdad duró la vuelta
            if vueltas > 5:
                larga = max(larga, celda_sim.DT)
            c.ciclo(foto != 0, alto * 65536 + bajo, latido, est, res_pieza, resultado, repone != 0, seguridad != 0, avance != 0)
            color = "roja" if c.Muerta else "ámbar" if c.Ng else "verde"
            await srv.async_setValues(1, 16, SALEN, [c.Pide, c.Pieza % 65536, c.Enterado])
            await srv.async_setValues(1, 15, 0, [bool(c.MarchaBanda), bool(c.Empuja), color == "verde", color == "ámbar", color == "roja"])
            if color != luz:
                luz = color
                avisa(f"{time.strftime('%H:%M:%S')}  luz {luz}, banda {'andando' if c.MarchaBanda else 'parada'}")
            vueltas += 1
            await asyncio.sleep(max(0.0, VUELTA - (time.monotonic() - ahora)))
    finally:
        avisa(f"apagado. Fueron {vueltas} vueltas; la más larga duró {larga * 1000:.0f} ms")
        await srv.shutdown()


if __name__ == "__main__":
    a = argparse.ArgumentParser(prog="uv run correr.py gemelo")
    a.add_argument("--segundos", type=float, help="se apaga solo")
    a = a.parse_args()
    puerto = estado()["puerto_plc"]
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL + 1)
    celda_sim.correr(**celda_sim.CASOS[0][1])                               # si a tu Celda le falta algo, que se sepa antes de abrir
    try:
        asyncio.run(turno(puerto, a.segundos, lambda x: print(x, flush=True)))
    except KeyboardInterrupt:
        pass
    except (RuntimeError, OSError):
        sys.exit(f"El puerto {puerto} ya está ocupado. ¿Hay otro PLC prendido? El de Docker se apaga con bash planta/limpia.sh; el gemelo, con Ctrl+C en su terminal")
