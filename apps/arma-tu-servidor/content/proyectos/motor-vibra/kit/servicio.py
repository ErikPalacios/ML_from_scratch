# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2", "asyncua==1.1.8"]
# ///
"""El servicio que corre día y noche: mide, decide con calma y publica por OPC UA para el PLC.

    uv run servicio.py --ciclos 8              # simulado: el desbalance crece ventana por ventana
    uv run servicio.py --camara evs            # con la cámara de verdad (no lo corrimos en hardware)
"""
import argparse
import asyncio
import json
import logging
import os
import time
import tomllib
from pathlib import Path

from asyncua import Client, Server, ua

import maquina as mq
from borde import desplazamiento
from diagnostico import juzgar, limites
from sensor_sim import CamaraSimulada

AQUI = Path(__file__).parent


# region alarma
class Alarma:
    """Nivel 0 normal, 1 aviso, 2 alarma. Sube con 3 ventanas seguidas y baja con 6: un golpe suelto no despierta a nadie.

    El nivel se guarda en disco. Si la computadora se reinicia con la máquina en alarma, despierta en alarma."""

    def __init__(self, base: float, archivo: Path | None = None):
        self.base, self.archivo = base, archivo
        self.nivel, self.sobre, self.debajo, self.buenas = 0, [0, 0, 0], [0, 0, 0], 0
        try:
            self.nivel, self.sobre, self.debajo, self.buenas = json.loads(archivo.read_text())
        except (AttributeError, OSError, ValueError, TypeError):      # sin memoria: arranca de cero y sin prometer nada
            pass

    @property
    def lista(self) -> bool:
        """Sin 3 mediciones buenas el nivel 0 no significa «normal», significa «todavía no sé»."""
        return self.buenas >= 3

    def paso(self, v: float, lim: list[float], calidad: str) -> int:
        if calidad != "buena":
            return self.nivel                                         # sin medición confiable no se cambia nada
        self.buenas = min(3, self.buenas + 1)
        aviso = min(self.base + 0.25 * lim[1], 1.25 * lim[1])         # lo normal de ESTA máquina + 25 % del límite B/C
        for n, tope in ((1, aviso), (2, 1.25 * lim[1])):
            self.sobre[n] = self.sobre[n] + 1 if v > tope else 0
            self.debajo[n] = self.debajo[n] + 1 if v <= tope else 0
            if self.sobre[n] >= 3:
                self.nivel = max(self.nivel, n)
            elif self.nivel >= n and self.debajo[n] >= 6:
                self.nivel = n - 1
                break
        if self.archivo:                                              # escribir aparte y renombrar: nunca queda a medias
            nuevo = self.archivo.with_suffix(".nuevo")
            nuevo.write_text(json.dumps([self.nivel, self.sobre, self.debajo, self.buenas]))
            os.replace(nuevo, self.archivo)
        return self.nivel
# endregion


# region opcua
# «Velocidad» es la peor de las dos direcciones; «Vertical» es la que se compara con el transmisor, que mide para arriba.
NODOS = {"Latido": 0, "Velocidad": 0.0, "Vertical": 0.0, "Zona": "", "Causa": "", "Nivel": 0, "Calidad": False, "Rpm": 0.0, "Version": ""}


async def abrir_servidor(cfg):
    s = Server()
    await s.init()
    s.set_endpoint(cfg["opcua"]["url"])
    await s.set_application_uri("urn:trueml:motor-vibra")             # el mismo nombre va escrito en el certificado
    if cfg["opcua"]["certificado"]:                                   # en planta: firmado y cifrado
        await s.load_certificate(cfg["opcua"]["certificado"])
        await s.load_private_key(cfg["opcua"]["llave"])
        s.set_security_policy([ua.SecurityPolicyType.Basic256Sha256_SignAndEncrypt])
    else:                                                             # solo para probar en la misma computadora
        s.set_security_policy([ua.SecurityPolicyType.NoSecurity])
    ns = await s.register_namespace("urn:trueml:motor-vibra")
    obj = await s.nodes.objects.add_object(ns, cfg["maquina"]["nombre"])
    return s, ns, {k: await obj.add_variable(ns, k, v) for k, v in NODOS.items()}
# endregion


class PlcDePrueba:
    """Un cliente que lee por la red, como lo hará el PLC. Solo en modo simulado: en planta lee el PLC de verdad."""

    def __init__(self, cfg, ns):
        self.c, self.ruta = Client(cfg["opcua"]["url"]), (f"{ns}:{cfg['maquina']['nombre']}", ns)

    async def leer(self):
        async with self.c:
            v = {k: await (await self.c.nodes.objects.get_child([self.ruta[0], f"{self.ruta[1]}:{k}"])).read_value() for k in NODOS}
        print(f"ventana {v['Latido']}: {v['Velocidad']:5.2f} mm/s  zona {v['Zona']}  causa {v['Causa']:12} calidad {'buena ' if v['Calidad'] else 'DUDOSA'}  nivel {v['Nivel']}", end="")


async def correr(cfg, ciclos, camara, estado):
    log = logging.getLogger("vibra")
    s, ns, nodos = await abrir_servidor(cfg)
    if real := camara == "evs":
        from driver_evs import CamaraEVS
        fuente = CamaraEVS(cfg)
        if "127.0.0.1" in cfg["opcua"]["url"]:
            log.warning("la url de [opcua] solo existe dentro de esta computadora: ningún PLC va a poder conectarse")
    alarma, seg = Alarma(cfg["limites"]["base"], estado), cfg["medicion"]["ventana_s"]
    async with s:
        plc = None if real else PlcDePrueba(cfg, ns)
        i = 0
        while ciclos == 0 or i < ciclos:
            t0 = time.time()
            if real:
                ev = await asyncio.to_thread(fuente.capturar, seg)
                rpm = fuente.rpm()
            else:
                est = mq.Estado(desbalance_g=10 + 9 * i, parpadeo=0.2 if i == 6 else 0.0)
                ev, rpm = await asyncio.to_thread(CamaraSimulada(cfg, est, semilla=i).capturar, seg), est.rpm
            r, vertical, _ = juzgar(desplazamiento(ev, cfg, 0, seg), rpm or cfg["maquina"]["rpm_placa"], cfg, ev.perdidos)
            if rpm is None:                                           # sin pulsos de vueltas: motor parado o sensor roto
                r.calidad, rpm = "dudosa", 0.0
            nivel = alarma.paso(r.v_rms, limites(rpm, cfg["limites"]), r.calidad)
            i += 1; buena = r.calidad == "buena" and alarma.lista
            datos = {"Latido": i, "Velocidad": round(r.v_rms, 3), "Vertical": round(vertical.v_rms, 3), "Zona": r.zona, "Causa": r.causa, "Nivel": nivel, "Calidad": buena, "Rpm": rpm, "Version": cfg["version"]}
            for k, v in datos.items():
                await nodos[k].write_value(v, nodos_tipo(v))
            log.info(json.dumps({**datos, "eventos_mev_s": round(ev.tasa_mev_s, 1), "perdidos": round(ev.perdidos, 2)}, ensure_ascii=False))
            if plc:
                await plc.leer(); print(f"  ({ev.tasa_mev_s:5.1f} Mev/s)")
            (AQUI / "metricas.prom").write_text(f'vibra_velocidad_mm_s {r.v_rms:.3f}\nvibra_nivel {nivel}\nvibra_calidad {int(buena)}\nvibra_eventos_mev_s {ev.tasa_mev_s:.1f}\nvibra_perdidos {ev.perdidos:.3f}\nvibra_ultimo_ciclo {t0:.0f}\n')


def nodos_tipo(v):
    return {bool: ua.VariantType.Boolean, int: ua.VariantType.Int64, float: ua.VariantType.Double, str: ua.VariantType.String}[type(v)]


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--ciclos", type=int, default=0, help="0 = sin fin")
    a.add_argument("--camara", choices=("sim", "evs"), default="sim")
    a.add_argument("--estado", type=Path, help="dónde recordar la alarma entre reinicios")
    o = a.parse_args()
    logging.basicConfig(filename=AQUI / "servicio.log", level=logging.WARNING, format="%(asctime)s %(message)s")
    logging.getLogger("vibra").setLevel(logging.INFO)
    asyncio.run(correr(tomllib.loads((AQUI / "config.toml").read_text()), o.ciclos, o.camara, o.estado))
