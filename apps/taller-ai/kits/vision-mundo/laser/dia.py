"""Un rato de trabajo de lo que está instalado, con la celda como está hoy. Lo trae el kit.

    uv run correr.py dia

Hace de Linux y de máquina. Como Linux, arranca la versión a la que apunta instalacion/actual y obedece el Restart= de su archivo
de servicio. Como máquina, le pide dos piezas buenas. Luego mata el programa de golpe, como si a la computadora se le acabara la
memoria, espera a que vuelva y le pide otras dos. Deja lo que dejaría una línea de verdad, en instalacion/datos/:

    bitacora.txt      lo que escribieron el programa y Linux        soldadura.prom    las métricas, como quedaron al final
    piezas.jsonl      un renglón por pieza

Los renglones de Linux son como los de systemd, y por eso están en inglés. El tiempo no es el de la banda: aquí nadie espera a nadie.
"""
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

import instala
from instala import DATOS, cual, datos_de_prueba, directivas

RAIZ = Path(__file__).resolve().parent.parent
UNIDAD = "vision-soldadura.service"
DEJA = ("bitacora.txt", "piezas.jsonl", "soldadura.prom")
# corre planta.py tal como está instalado; lo único de mentiras es la cámara, que además es la de hoy
ARRANQUE = f"""import runpy, sys, traceback
def al_morir(tipo, error, paso):                      # el rastreo, desde planta.py: lo de aquí no existe en una línea
    while paso.tb_next and paso.tb_frame.f_code.co_filename != "planta.py":
        paso = paso.tb_next
    traceback.print_exception(tipo, error, paso)
sys.excepthook = al_morir
sys.path[:0] = ["", {str(RAIZ / "mundo")!r}]
import mundo
mundo.con_la_camara_de_hoy()
sys.argv = ["planta.py"]
runpy.run_path("planta.py", run_name="__main__")
"""


def segundos(texto):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(ms|s|sec|)", texto.strip())
    return (float(m[1]) / (1000 if m[2] == "ms" else 1)) if m else 0.1


class Linux:
    """Lo mínimo de systemd: arranca el programa, anota cómo murió y decide si lo vuelve a levantar."""

    def __init__(self, carpeta, datos):
        self.carpeta, self.datos, self.p, self.reinicios, self.parar, self.muerto = carpeta, datos, None, 0, False, False
        d = {n: v for _, n, v in directivas((carpeta / "despliegue" / UNIDAD).read_text())}
        self.restart, self.espera, self.que = d.get("Restart", "no"), segundos(d.get("RestartSec", "100ms")), d.get("Description", UNIDAD)
        self.limpias = {0, -signal.SIGTERM, *(int(x) for x in d.get("SuccessExitStatus", "").split() if x.isdigit())}
        self.bitacora = (datos / "bitacora.txt").open("a", buffering=1)
        self.hilo = threading.Thread(target=self._vigila, daemon=True)
        self.hilo.start()

    def dice(self, texto):
        self.bitacora.write(f"{time.strftime('%H:%M:%S')} systemd[1]: {texto}\n")

    def _vigila(self):
        while not self.parar:
            self.p = subprocess.Popen([sys.executable, "-B", "-c", ARRANQUE], cwd=self.carpeta, env=os.environ | {"DATOS": str(self.datos)},
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
            self.dice(f"Started {UNIDAD} - {self.que}.")
            for x in self.p.stdout:                           # journald pone la hora; aquí se quita la que ya trae logging
                x = re.sub(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d+ ", "", x.rstrip())
                self.bitacora.write(f"{time.strftime('%H:%M:%S')} uv[{self.p.pid}]: {x}\n")
            c = self.p.wait()
            bien = c in self.limpias
            if self.parar and bien:
                self.dice(f"{UNIDAD}: Deactivated successfully.")
                break
            self.dice(f"{UNIDAD}: Main process exited, code={'killed' if c < 0 else 'exited'}, status={'9/KILL' if c == -9 else -c if c < 0 else f'{c}/FAILURE'}")
            if not bien:
                self.dice(f"{UNIDAD}: Failed with result '{'signal' if c < 0 else 'exit-code'}'.")
            if self.parar or not (self.restart == "always" or self.restart == "on-failure" and not bien):
                break
            time.sleep(self.espera)
            if not self.parar:
                self.reinicios += 1
                self.dice(f"{UNIDAD}: Scheduled restart job, restart counter is at {self.reinicios}.")
        self.muerto = True

    def matar(self):
        self.p.send_signal(signal.SIGKILL)

    def detener(self):
        self.parar = True
        if not self.muerto:
            self.dice(f"Stopping {UNIDAD} - {self.que}...")
            self.p.send_signal(signal.SIGTERM)
        self.hilo.join(12)
        if self.hilo.is_alive():
            self.p.kill()
            self.hilo.join(5)
        self.bitacora.close()


def pasa_el_dia(avisa=lambda x: None):
    """Corre el rato y deja sus archivos en instalacion/datos. Regresa lo que vio la máquina: [(pieza, qué le pasó), …]."""
    import enlace_plc as R
    from plc_sim import PlcSim
    if cual() is None:
        raise SystemExit("No hay nada instalado: uv run correr.py instala")
    carpeta, plc, vio = (instala.AQUI / "actual").resolve(), PlcSim(espera_max=20), []
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        datos_de_prueba(t, plc.puerto, carpeta)
        if (DATOS / "arranque.json").exists():
            shutil.copy2(DATOS / "arranque.json", t)
        linux = Linux(carpeta, t)

        def lista(tope):
            """¿Late y dice que está lista? Deja de esperar cuando ya se ve que no va a pasar."""
            fin, antes, callada = time.monotonic() + tope, plc.leer(R.LATIDO), None
            while time.monotonic() < fin and not linux.muerto and linux.reinicios < 3:
                late = plc.leer(R.LATIDO) != antes
                if late and plc.leer(R.ESTADO) == R.LISTA:
                    return True
                if late and plc.leer(R.ESTADO) == 0:                      # viva, pero no lista: se le da un rato
                    callada = callada or time.monotonic()
                    if time.monotonic() - callada > 3:
                        return False
                time.sleep(0.05)
            return False

        def piezas(cuales):
            if not lista(25):
                for n in cuales:
                    vio.append((n, "no entró: la banda está detenida, la visión no late o no está lista"))
                    avisa(f"pieza {n}: {vio[-1][1]}")
                return False
            for n in cuales:
                plc.pedir(n)
                plc.recoger(n)
                vio.append((n, plc.bitacora[-1][1]))
                avisa(f"pieza {n}: {vio[-1][1]}")
                fin = time.monotonic() + 3
                while plc.leer(R.ESTADO) != R.LISTA and time.monotonic() < fin:
                    time.sleep(0.01)
            return True
        try:
            if piezas((1, 2)):
                avisa("el programa muere de golpe")
                linux.matar()
                piezas((3, 4))
        finally:
            linux.detener()
            plc.apagar()
        DATOS.mkdir(parents=True, exist_ok=True)
        for x in DEJA:
            (DATOS / x).unlink(missing_ok=True)
            if (t / x).exists():
                shutil.copy2(t / x, DATOS / x)
    return vio


def metricas(ruta=DATOS / "soldadura.prom"):
    """{nombre con sus etiquetas: valor} de un archivo .prom, o {} si no hay."""
    if not ruta.exists():
        return {}
    return {a: float(b) for a, _, b in (x.rpartition(" ") for x in ruta.read_text().splitlines() if x and x[0] != "#")}


if __name__ == "__main__":
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL + 1)
    print(f"corre {cual() or 'ninguna'}. Lo que ve la máquina:", flush=True)
    pasa_el_dia(lambda x: print("  " + x, flush=True))
    print("\nQuedó en instalacion/datos: " + ", ".join(x for x in DEJA if (DATOS / x).exists()))
