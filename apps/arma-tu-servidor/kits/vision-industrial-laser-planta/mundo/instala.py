"""La computadora de la línea, en chiquito: una carpeta por versión y un enlace que dice cuál corre. Lo trae el kit.

    uv run correr.py instala                 # instala lo que hoy tienes en pipeline/ y lo pone a correr
    uv run correr.py instala --usa v1        # regresa a la versión anterior: solo mueve el enlace
    uv run correr.py instala --cual          # qué versiones hay y cuál corre

    instalacion/v1/      la versión anterior        instalacion/actual   el enlace: apunta a la que corre
    instalacion/v2/      la de hoy                  instalacion/datos/   lo que no cambia con la versión

En Linux esto vive en /opt/vision-soldadura y en /var/lib/vision-soldadura. Aquí es una copia: romperla no toca tu código. Solo
se cambia un archivo, camara_real.py, porque aquí no hay cámara.
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
AQUI = RAIZ / "instalacion"
DATOS = AQUI / "datos"
CAMARA = '''"""La cámara de mentiras de esta instalación: misma cara que la de verdad. Dibuja uno de cada diez perfiles y lo repite."""
import numpy as np

import sensor_sim
from pieza import Pieza, sombra


class CamaraReal:
    def __init__(self, cfg, cti):
        self.cam, self.paso = sensor_sim.CamaraSim(cfg, semilla=11), cfg["banda"]["pulso"]
        self.hoy, paso = getattr(self.cam, "e", {}), self.paso          # hoy: lo que le pasó a la celda; solo lo trae «dia»
        p, y = Pieza("buena", largo=cfg["pieza"]["largo"]), self.cam.y
        s = np.arange(0, p.largo, paso)
        z, rho = p.superficie(s, y).astype(np.float32), p.reflectancia(s, y).astype(np.float32)
        tapado, n = sombra(z, paso, cfg["optica"]["angulo"]), len(y)
        self.dibujos = [self.cam.cuadro(z[i], rho[i], tapado[i]) for i in range(5, len(s), 10)]
        self.vacio = self.cam.cuadro(np.full(n, -cfg["pieza"]["espesor"], np.float32), np.full(n, 0.05, np.float32), np.zeros(n, bool))
        self.largo = p.largo

    @property
    def perdidos(self):
        return self.cam.perdidos

    def pasar(self, perfiles, silencio=0.5):
        """La fotocelda está 70 mm antes de la línea: primero pasa banda vacía, luego la pieza y otra vez banda."""
        van, azar = 0, np.random.default_rng(self.cam.perdidos)
        for s in [*np.arange(-70, 0, self.paso), *self.cam.posiciones(self.largo), *([self.largo] * perfiles)]:
            if van == perfiles:
                return
            if azar.random() < self.hoy.get("se_pierden", 0):
                self.cam.perdidos += 1
                continue
            van += 1
            yield (self.dibujos[min(int(s / self.paso / 10), len(self.dibujos) - 1)] if 0 <= s < self.largo else self.vacio).copy()

    def cerrar(self):
        pass
'''


def usa(version):
    if not (AQUI / version).is_dir():
        raise SystemExit(f"No hay versión {version}. Hay: {', '.join(versiones()) or 'ninguna'}")
    enlace = AQUI / "actual"
    if enlace.is_dir() and not enlace.is_symlink():              # alguien copió la carpeta y el enlace se volvió una copia
        shutil.rmtree(enlace)
    enlace.unlink(missing_ok=True)
    enlace.symlink_to(version)


def versiones():
    return sorted(p.name for p in AQUI.glob("v*") if p.is_dir())


def cual():
    """El nombre de la versión que corre, o None si todavía no instalas."""
    enlace = AQUI / "actual"
    return os.readlink(enlace) if enlace.is_symlink() else None


def instalar():
    DATOS.mkdir(parents=True, exist_ok=True)
    if (AQUI / "v2").exists():
        shutil.rmtree(AQUI / "v1", ignore_errors=True)
        (AQUI / "v2").rename(AQUI / "v1")
    for v in ("v1", "v2"):
        if not (AQUI / v).exists():
            shutil.copytree(RAIZ / "pipeline", AQUI / v, ignore=shutil.ignore_patterns("datos_generados", "__pycache__"))
            (AQUI / v / "camara_real.py").write_text(CAMARA)
    usa("v2")


def directivas(texto):
    """Lo que dice un archivo de systemd: [(sección, nombre, valor), …], sin comentarios. Se permiten espacios junto al «=»."""
    salen, seccion = [], ""
    for x in map(str.strip, texto.splitlines()):
        if x[:1] == "[" and x[-1:] == "]":
            seccion = x[1:-1]
        elif "=" in x and x[0] not in "#;":
            nombre, _, valor = x.partition("=")
            salen.append((seccion, nombre.strip(), valor.strip()))
    return salen


def datos_de_prueba(t, puerto, carpeta):
    """Una carpeta de datos aparte: la configuración de esa versión con el PLC de mentiras, y la calibración de hoy."""
    lineas = [f"puerto = {puerto}" if x.startswith("puerto") else 'host = "127.0.0.1"' if x.startswith("host") else x for x in (carpeta / "config.toml").read_text().splitlines()]
    (t / "config.toml").write_text("\n".join(lineas) + "\n")
    calibrada = RAIZ / "pipeline" / "datos_generados" / "calibracion.json"
    if not calibrada.exists():
        raise SystemExit("Falta calibrar: uv run correr.py calibra")
    shutil.copy2(calibrada, t)


def prueba_version(espera=30.0):
    """Arranca la versión instalada contra un PLC de mentiras, como lo haría Linux. Regresa lo que esté mal, con palabras."""
    from plc_sim import PlcSim
    import enlace_plc as R
    v, mal = cual(), []
    if v is None:
        return ["no hay nada instalado: uv run correr.py instala"]
    carpeta = AQUI / v
    revive = [v for s, n, v in directivas((carpeta / "despliegue" / "vision-soldadura.service").read_text()) if (s, n) == ("Service", "Restart")]
    if revive != ["always"]:
        mal.append(f"en {v}, el archivo del servicio dice Restart={revive[-1] if revive else '(nada)'}: si el programa muere, nadie lo levanta")
    plc = PlcSim(espera_max=espera)
    with tempfile.TemporaryDirectory() as t:                      # config, calibración y revisión de esta prueba: la de hoy no se toca
        t = Path(t)
        datos_de_prueba(t, plc.puerto, carpeta)
        (t / "arranque.json").write_text(json.dumps({"hora": time.time(), "fallas": []}))
        bitacora = (t / "bitacora.txt").open("w+")
        p = subprocess.Popen([sys.executable, "-B", "planta.py"], cwd=carpeta, env=os.environ | {"DATOS": str(t)}, stdout=bitacora, stderr=bitacora)
        try:
            fin = time.monotonic() + espera
            while time.monotonic() < fin and p.poll() is None and not (plc.leer(R.LATIDO) and plc.leer(R.ESTADO) == R.LISTA):
                time.sleep(0.05)
            if p.poll() is not None or time.monotonic() >= fin:
                bitacora.seek(0)
                ultimo = (bitacora.read().strip().splitlines() or ["no escribió nada"])[-1]
                return [*mal, f"{v} no arranca: {ultimo}" if p.poll() is not None else f"{v} arrancó y en {espera:.0f} s no quedó lista: {ultimo}"]
            plc.pedir(1)
            if not plc.recoger(1):
                mal.append(f"{v} arranca y late, pero la pieza buena salió así: {plc.bitacora[-1][1]}")
            time.sleep(0.2)
            p.send_signal(signal.SIGTERM)
            p.wait(10)
            if p.returncode != 143 or plc.leer(R.ESTADO) != 0:
                mal.append(f"al detener {v}, salió con {p.returncode} y ESTADO quedó en {plc.leer(R.ESTADO)}: debe ser 143 y 0")
        except subprocess.TimeoutExpired:
            mal.append(f"{v} no se detuvo en 10 s al pedírselo")
        finally:
            p.kill()
            p.wait()
            plc.apagar()
            bitacora.close()
    return mal


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--usa"] and len(a) == 2:
        usa(a[1])
    elif not a:
        instalar()
    elif a != ["--cual"]:
        raise SystemExit(__doc__)
    print(f"Corre {cual() or 'ninguna'}. Hay: {', '.join(versiones()) or 'ninguna'}")
