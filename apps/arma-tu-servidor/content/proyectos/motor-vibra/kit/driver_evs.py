# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2"]
# ///
"""La cámara de verdad, con la misma interfaz que CamaraSimulada: capturar(segundos) → Eventos.

NO LO CORRIMOS EN HARDWARE. Está escrito contra la documentación de Metavision HAL (OpenEB / Metavision SDK 5) y pide
el complemento del fabricante de la cámara en MV_HAL_PLUGIN_PATH. Esos paquetes no se instalan con pip: ver el paso.
"""
import time

import numpy as np

from sensor_sim import Eventos


class CamaraEVS:
    def __init__(self, cfg: dict, serie: str = ""):
        import metavision_hal as hal                                  # aquí adentro: sin cámara, el resto del kit corre
        from metavision_core.event_io import EventsIterator
        from metavision_core.event_io.raw_reader import initiate_device

        self.cfg = cfg
        d = self.dispositivo = initiate_device(serie)

        # region ajustes
        # 1. Umbral y tiempo muerto: se dejan de fábrica (0) y se anotan. Si alguien los mueve, hay que recalibrar.
        sesgos = d.get_i_ll_biases()
        for nombre in ("bias_diff_on", "bias_diff_off", "bias_fo", "bias_hpf", "bias_refr"):
            sesgos.set(nombre, cfg.get("sesgos", {}).get(nombre, 0))
        # 2. Filtro contra parpadeo APAGADO: borra lo periódico entre 50 y 500 Hz, y ahí viven 2x y los baleros.
        if (af := d.get_i_antiflicker_module()):
            af.enable(False)
        # 3. Tope de eventos: protege la red. Si se alcanza, la medición se marca como dudosa.
        if (erc := d.get_i_erc_module()):
            erc.set_cd_event_rate(int(cfg["sensor"]["erc_mev_s"] * 1e6))
            erc.enable(True)
        # 4. Los pulsos del tacómetro entran por la cámara: quedan con el mismo reloj que los eventos.
        if (gatillo := d.get_i_trigger_in()):
            gatillo.enable(hal.I_TriggerIn.Channel.MAIN)
        # endregion
        self.eventos = EventsIterator.from_device(device=d, delta_t=20_000)
        self._it = iter(self.eventos)
        self._t0 = None

    def _una_de_cada(self, x, y, n=8):
        """Se queda con una de cada 8 columnas de cada borde: sobran para promediar y la computadora no se ahoga."""
        ejes = np.zeros(x.size, bool)
        for zona, (x0, y0, x1, y1) in self.cfg["zonas"].items():
            ejes |= (x >= x0) & (x < x1) & (y >= y0) & (y < y1) & ((x if zona[0] == "y" else y) % n == 0)
        return ejes

    def capturar(self, dur_s: float) -> Eventos:
        partes, limite = [], time.monotonic() + dur_s + 3
        por_ms = np.zeros(int(dur_s * 1000) + 1)                      # cuántos eventos salieron en cada milisegundo
        for ev in self._it:                                           # arreglo con campos x, y, p, t
            if time.monotonic() > limite:
                break                                                 # a oscuras casi no llega nada: no esperar por siempre
            if ev.size == 0:
                continue
            if self._t0 is None:
                self._t0 = int(ev["t"][0])
            por_ms += np.bincount(np.clip((ev["t"] - self._t0) // 1000, 0, por_ms.size - 1), minlength=por_ms.size)
            partes.append(ev[self._una_de_cada(ev["x"], ev["y"])])
            if ev["t"][-1] - self._t0 >= dur_s * 1e6:
                break
        if not partes:
            raise TimeoutError("la cámara no entregó eventos: luz apagada, tapa puesta o cable suelto")
        e = np.concatenate(partes)
        t = e["t"].astype(np.int64) - self._t0
        self._t0 = None                                               # la siguiente ventana empieza de cero
        # Este código no lee cuántos eventos tiró la cámara. Lo sospecha: los eventos llegan en ráfagas, así que cuenta qué
        # parte del tiempo estuvo pegada al tope, milisegundo por milisegundo. El promedio de la ventana lo escondería.
        tope_ms = self.cfg["sensor"]["erc_mev_s"] * 1e3
        perdidos = float((por_ms > 0.95 * tope_ms).mean())
        if t[-1] < 0.95 * dur_s * 1e6:                                # ventana incompleta: tampoco se usa
            perdidos = 1.0
        p = np.where(e["p"] > 0, 1, -1).astype(np.int8)               # el SDK entrega 0 y 1; el kit usa -1 y +1
        return Eventos(t, e["x"].astype(int), e["y"].astype(int), p, por_ms.sum() / dur_s / 1e6, perdidos)

    def rpm(self, pulsos_por_vuelta: int = 1) -> float | None:
        """rpm con los flancos del tacómetro que la cámara fechó."""
        g = self.eventos.get_ext_trigger_events()
        sube = g["t"][g["p"] == 1]
        self.eventos.reader.clear_ext_trigger_events()                # si no, la mediana arrastra las vueltas de hace horas
        return None if len(sube) < 3 else 60e6 / float(np.median(np.diff(sube))) / pulsos_por_vuelta
