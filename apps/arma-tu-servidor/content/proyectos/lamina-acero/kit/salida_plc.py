# /// script
# requires-python = ">=3.12"
# dependencies = ["asyncua==3.0.1"]
# ///
"""El saludo con el PLC, por OPC UA. La visión avisa; el que decide y mueve la máquina es el PLC.
Con --prueba levanta un PLC de mentiras en esta misma compu y platica con él por la red de verdad."""
import argparse
import asyncio
import logging

from asyncua import Client, Server, ua

U32, REAL, BOOL, LARGO = ua.VariantType.UInt32, ua.VariantType.Float, ua.VariantType.Boolean, ua.VariantType.Double
CAMPOS = {"Latido": (0, U32), "Lista": (False, BOOL), "Receta": ("", ua.VariantType.String),                          # los escribe la visión
          "Folio": (0, U32), "RolloDef": (0, U32), "Metro": (0.0, REAL), "Orilla": (0.0, REAL), "Gravedad": (0, ua.VariantType.UInt16),
          "Recibido": (0, U32), "Rollo": (1, U32), "InicioRollo": (0.0, LARGO), "MetroLinea": (0.0, LARGO), "Avanza": (True, BOOL)}   # los del PLC


# region enlace
class Enlace:
    def __init__(self, cliente, nodos, folio=0):
        self.cliente, self.nodos, self.folio, self.latido = cliente, nodos, folio, 0

    async def pon(self, **valores):
        for k, v in valores.items():
            await self.nodos[k].write_value(v, CAMPOS[k][1])

    async def lee(self, *campos):
        return [await self.nodos[k].read_value() for k in campos]

    async def late(self, lista, receta):
        """Dos veces por segundo. Si este número deja de cambiar, el PLC marca el rollo como «sin inspeccionar»."""
        self.latido = (self.latido + 1) % 2**32
        await self.pon(Latido=self.latido, Lista=lista, Receta=receta)

    async def defecto(self, rollo, metro, orilla, gravedad, espera=1.0, intentos=3):
        """Primero los datos y al final el folio: el PLC lee cuando el folio cambia, y contesta con el mismo número.
        Se reintenta con el MISMO folio: si el PLC ya lo había visto, no lo cuenta dos veces."""
        self.folio = self.folio % (2**32 - 1) + 1                     # nunca vale 0, que significa «nada todavía»
        for _ in range(intentos):
            await self.pon(RolloDef=rollo, Metro=metro, Orilla=orilla, Gravedad=gravedad)
            await self.pon(Folio=self.folio)
            for _ in range(int(espera / 0.02)):
                if (await self.lee("Recibido"))[0] == self.folio:
                    return True
                await asyncio.sleep(0.02)
        return False                                                  # sin acuse: servicio.py suelta «Lista» y el PLC marca el rollo


async def conectar(url):
    """Si la visión se reinició, sigue con la cuenta de folios que tiene el PLC. Empezar de cero repetiría un folio ya contestado."""
    cliente = Client(url); await cliente.connect()
    indice = await cliente.get_namespace_index("lamina")
    e = Enlace(cliente, {k: await cliente.nodes.objects.get_child_from_string(f"/{indice}:Vision/{indice}:{k}") for k in CAMPOS})
    e.folio = max(await e.lee("Folio", "Recibido"))
    return e
# endregion


async def plc_de_mentiras(url, avisos=None):
    """Una versión corta de plc/inspeccion.st: contesta folios y vigila el latido."""
    s = Server(); await s.init(); s.set_endpoint(url); s.set_security_policy([ua.SecurityPolicyType.NoSecurity])
    i = await s.register_namespace("lamina"); obj = await s.nodes.objects.add_object(i, "Vision"); n = {}
    for k, (v, t) in CAMPOS.items():
        n[k] = await obj.add_variable(i, k, v, t); await n[k].set_writable()
    async def ciclo():
        recibido = await n["Recibido"].read_value()                   # en el PLC de verdad es RETAIN: sobrevive a un apagón
        while True:
            if (folio := await n["Folio"].read_value()) != recibido:
                rollo, metro, orilla, grave = [await n[k].read_value() for k in ("RolloDef", "Metro", "Orilla", "Gravedad")]
                (print if avisos is None else avisos.append)(f"  PLC: folio {folio}, rollo {rollo}, metro {metro:.3f}, orilla {orilla:.0f} mm, gravedad {grave}")
                recibido = folio; await n["Recibido"].write_value(folio, U32)
            await asyncio.sleep(0.01)
    return s, n, ciclo


async def prueba(url="opc.tcp://127.0.0.1:48480/lamina/"):
    servidor, _, ciclo = await plc_de_mentiras(url)
    async with servidor:
        tarea = asyncio.create_task(ciclo()); enlace = await conectar(url)
        await enlace.late(True, "lamina-1200-v7")
        for metro, orilla, gravedad in [(1.900, 40, 2), (3.150, 121, 3)]:
            print(f"visión: defecto en {metro:.3f} m → acuse: {await enlace.defecto(1, metro, orilla, gravedad)}")
        await enlace.cliente.disconnect(); enlace = await conectar(url)
        print("la visión se reinició")
        assert await enlace.defecto(1, 5.480, 84, 3) and enlace.folio == 3        # con el folio 1 otra vez, el PLC no lo habría leído
        print("visión: defecto en 5.480 m → acuse: True")
        tarea.cancel(); await asyncio.gather(tarea, return_exceptions=True)
        assert not await enlace.defecto(1, 9.400, 22, 3, espera=0.1)
        print(f"PLC dormido: tres intentos con el folio {enlace.folio} y sin acuse → la visión suelta «Lista»")
        tarea = asyncio.create_task(ciclo()); await asyncio.sleep(0.1)            # despierta y lee el que quedó pendiente
        tarea.cancel(); await asyncio.gather(tarea, return_exceptions=True)
        await enlace.cliente.disconnect()


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    a = argparse.ArgumentParser(); a.add_argument("--prueba", action="store_true")
    if a.parse_args().prueba:
        asyncio.run(prueba())
