"""El hilo que platica con el PLC mientras el otro inspecciona: latido, avisos de defecto, y en qué rollo y metro va la línea."""
import asyncio
import collections
import logging
import threading

from fisica import CONFIG
from inspecciona import PASO
from salida_plc import CAMPOS, conectar, plc_de_mentiras

aviso = logging.getLogger("lamina")


# region plc
class HiloPLC(threading.Thread):
    """Platica con el PLC aparte, para que una red lenta no detenga la inspección. Si se corta, vuelve a conectar."""

    def __init__(self, url):
        super().__init__(daemon=True)
        self.url, self.cola, self.bloques, self.sin_acuse = url, collections.deque(), 0, False
        self.rollo, self.inicio, self.metro, self.avanza, self.parada = 0, 0.0, 0.0, False, None

    def run(self):
        while True:
            try:
                asyncio.run(self.platica())
            except Exception as e:                                    # sin red no hay latido: el PLC marca el rollo solo
                aviso.warning("sin PLC (%s); se reintenta", e or type(e).__name__)
                threading.Event().wait(1)

    def espera(self, segundos=10):
        """Antes de empezar conviene saber en qué rollo vamos. Si el PLC no contesta, se inspecciona igual y se guarda como rollo 0."""
        for _ in range(segundos * 20):
            if self.rollo:
                return
            threading.Event().wait(0.05)

    async def platica(self):
        self.enlace = await conectar(self.url)
        async with asyncio.TaskGroup() as g:
            g.create_task(self.escucha()); g.create_task(self.late()); g.create_task(self.manda())

    async def escucha(self):
        while True:
            rollo, inicio, self.metro, self.avanza = await self.enlace.lee("Rollo", "InicioRollo", "MetroLinea", "Avanza")
            self.inicio, self.rollo = inicio, rollo
            if not self.avanza:
                self.parada = self.metro                              # parada, la cuenta del PLC y la nuestra se pueden igualar
            await asyncio.sleep(0.05)

    async def late(self):
        """El latido sale solo si se están revisando bloques. Un programa atorado que sigue latiendo sería peor que uno caído."""
        antes = -1
        while True:
            if self.bloques != antes:
                antes = self.bloques
                await self.enlace.late(not self.sin_acuse, CONFIG["receta"])
            await asyncio.sleep(0.5)

    async def manda(self):
        while True:
            while self.cola:
                self.sin_acuse = not await self.enlace.defecto(*self.cola.popleft())
            await asyncio.sleep(0.02)
# endregion


async def linea_de_mentiras(url, camara, avisos, cambio=6.0):
    """El PLC de la prueba: cuenta los metros con el mismo encoder, y a los 6 m empieza el rollo 2."""
    s, n, contesta = await plc_de_mentiras(url, avisos)
    async def avanza():
        while True:
            metro = camara.pulso * PASO / 1000
            valores = dict(MetroLinea=metro, **(dict(InicioRollo=cambio, Rollo=2) if metro >= cambio else {}))
            for k, v in valores.items():
                await n[k].write_value(v, CAMPOS[k][1])
            await asyncio.sleep(0.02)
    async with s:
        await asyncio.gather(contesta(), avanza())
