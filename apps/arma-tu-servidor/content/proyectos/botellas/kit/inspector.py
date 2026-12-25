# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2", "opencv-python-headless>=4.10", "pymodbus>=3.11,<4", "prometheus-client>=0.21"]
# ///
"""El programa de la planta: foto → medidas → modelo → dictamen → PLC, con cuatro trabajadores y a prueba de fallas.

    uv run inspector.py --ensayo 40                          # cámara y PLC simulados, 40 s, a la velocidad de la línea
    uv run inspector.py --camara simulada --calibrar         # una foto de la botella patrón → regla.json
    uv run inspector.py --sombra --guardar fotos/            # opina y guarda fotos, pero al PLC le dice «pasa»
    uv run --with pypylon inspector.py --modelo cuello.npz   # en la planta, con la cámara de verdad (no lo hemos corrido)
"""
import argparse
import shutil
import threading
import time
from collections import Counter as Conteo
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
from prometheus_client import Counter, Gauge, Histogram, start_http_server

from anomalia import CuelloBueno, recorte
from enlace import Enlace, plc_de_prueba
from medir import Regla, calibrar, juzgar, medir
from simulador import CFG

BOTELLAS = Counter("botellas_total", "Botellas por dictamen", ["dictamen", "razon"])
SIN_FOTO = Counter("fotos_perdidas_total", "La cuenta del PLC y la de las fotos dejaron de coincidir")
ERRORES = Counter("errores_total", "Botellas que se quedaron sin dictamen", ["tipo"])
LATENCIA = Histogram("dictamen_segundos", "De la foto recibida al dictamen entregado", buckets=[.002, .005, .01, .02, .04, .08, .16, .32, .64])
FONDO, NIVEL = Gauge("panel_brillo", "Brillo del panel, suavizado"), Gauge("nivel_mm", "Nivel de llenado, suavizado")


# region inspector
class Inspector:
    def __init__(self, enlace, modelo, regla=Regla(), sombra=False, carpeta=None):
        self.enlace, self.modelo, self.regla, self.sombra, self.carpeta = enlace, modelo, regla, sombra, carpeta
        self.manos = ThreadPoolExecutor(CFG["enlace"]["trabajadores"])      # OpenCV suelta el candado de Python: sí van en paralelo
        self.fotos, self.corrida, self.en_curso, self.razones, self.tiempos, self.lento = 0, None, {}, Conteo(), [], {}

    def llego(self, img):
        """Una foto nueva. Primero su número; luego, a la fila de los trabajadores."""
        t0, self.fotos = time.perf_counter(), self.fotos + 1
        try:
            numero = self.enlace.leer_id()
        except ConnectionError:                                             # no se sabe de quién es: esta foto no se usa
            ERRORES.labels("numero").inc()
            return
        antes, self.corrida = self.corrida, (numero - self.fotos) % 8000    # debe ser siempre la misma resta
        if antes is not None and self.corrida != antes:                     # se perdió una foto, o esta llegó tarde y ya va otra botella
            SIN_FOTO.inc()                                                  # en la duda, nadie opina: esas fichas se van al rechazo
            return
        self.en_curso[numero] = t0
        self.manos.submit(self.revisar, numero, img, t0)

    def revisar(self, numero, img, t0):
        try:
            m = medir(img, self.regla)
            malas = juzgar(m)
            if not malas and self.modelo and self.modelo.raro(recorte(img, m)):
                malas = ["modelo: cuello raro"]
            self.enlace.dictaminar(numero, pasa=self.sombra or not malas)   # en sombra opina para el registro, no para el empujador
        except Exception as e:                                              # sin dictamen, el PLC la rechaza: la falla cae del lado seguro
            ERRORES.labels(type(e).__name__).inc()
            return
        finally:
            self.en_curso.pop(numero, None)
        dt = time.perf_counter() - t0
        LATENCIA.observe(dt); self.tiempos.append(1000 * dt)
        razon = malas[0].split("=")[0].split(" (")[0] if malas else ""
        BOTELLAS.labels("rechaza" if malas else "pasa", razon).inc(); self.razones[razon or "pasa"] += 1
        for k, reloj in (("fondo", FONDO), ("nivel_mm", NIVEL)):            # promedios lentos: aquí se ve la deriva
            if k in m:
                self.lento[k] = 0.98 * self.lento.get(k, m[k]) + 0.02 * m[k]
                reloj.set(self.lento[k])
        if self.carpeta:
            self.guardar(numero, img, bool(malas))

    def guardar(self, numero, img, mala):
        """Todas las que rechazaría y una de cada 500 que pasan. Va después del dictamen, y si el disco se llena se deja de guardar, no de inspeccionar."""
        carpeta = self.carpeta / ("rechaza" if mala else "pasa")
        if (mala or numero % 500 == 0) and shutil.disk_usage(self.carpeta).free > 5e9:
            carpeta.mkdir(exist_ok=True)
            cv2.imwrite(str(carpeta / f"{time.strftime('%Y%m%d-%H%M%S')}-{numero:04d}.png"), img)

    def latir(self):
        """El latido dice «sigo decidiendo», no «sigo prendida»: si una botella se atora medio segundo, se calla."""
        while True:
            viejas = [t for t in list(self.en_curso.values()) if time.perf_counter() - t > 0.5]
            if not viejas:
                try:
                    self.enlace.latir()
                except ConnectionError:                                     # un tropiezo de la red no detiene el latido: se intenta otra vez
                    ERRORES.labels("latido").inc()
            time.sleep(0.1)
# endregion


def ensayo(segundos, sombra, carpeta):
    """Una línea de mentiras a la velocidad de verdad: 12.5 fotos por segundo, ya dibujadas para no estorbar."""
    import numpy as np
    from anomalia import entrenar
    from simulador import Camara
    modelo, fotos = entrenar(np.random.default_rng(5), 120), Camara().fotos
    palabras = [0xFFFF] * 32 + [0] * 32
    plc_de_prueba(CFG["enlace"]["puerto"], palabras)
    ins = Inspector(Enlace(CFG["enlace"]["plc"], CFG["enlace"]["puerto"]), modelo, sombra=sombra, carpeta=carpeta)
    threading.Thread(target=ins.latir, daemon=True).start()
    periodo, t0, n = 3600 / CFG["linea"]["botellas_hora"], time.perf_counter(), 0
    while time.perf_counter() - t0 < segundos:
        n += 1
        palabras[32] = n % 8000                                             # el PLC numera
        if n != 100:                                                        # en la botella 100 «se pierde» la foto
            ins.llego(fotos[n % 60])
        time.sleep(max(0, t0 + n * periodo - time.perf_counter()))
    ins.manos.shutdown()
    t = sorted(ins.tiempos)
    print(f"{n} botellas en {segundos} s; dictámenes entregados: {len(t)}; veces que la cuenta no coincidió: {int(SIN_FOTO._value.get())}")
    print(f"de la foto al dictamen: mediana {t[len(t) // 2]:.1f} ms, 99 de cada 100 en menos de {t[int(len(t) * .99)]:.1f} ms, la peor {t[-1]:.1f} ms")
    for razon, k in ins.razones.most_common():
        print(f"  {k:5d}  {razon}")
    if sombra:
        print(f"en sombra: al PLC le llegaron {sum(p != 0xFFFF and p % 4 == 2 for p in palabras[:32])} rechazos en las últimas 32 botellas")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--ensayo", type=int); a.add_argument("--camara", default="basler"); a.add_argument("--modelo", type=Path)
    a.add_argument("--regla", type=Path, default=Path("regla.json")); a.add_argument("--calibrar", action="store_true")
    a.add_argument("--sombra", action="store_true"); a.add_argument("--guardar", type=Path)
    a = a.parse_args()
    if a.guardar:
        a.guardar.mkdir(parents=True, exist_ok=True)
    if a.ensayo:
        ensayo(a.ensayo, a.sombra, a.guardar)
        raise SystemExit
    if a.camara == "basler":
        from camara_basler import Camara
    else:
        from simulador import Camara
    if a.calibrar:
        img = next(iter(Camara()))                                          # la botella patrón, sola frente a la cámara
        regla = calibrar(img); regla.guardar(a.regla); cv2.imwrite(str(a.regla.with_suffix(".png")), img); m = medir(img, regla)
        print(f"{a.regla}: cada pixel son {regla.mm:.4f} mm. La patrón mide {m['tapa_alto_mm']:.2f} mm; fondo {m['fondo']:.0f}, borde {m['borde_px']:.1f} px")
        raise SystemExit
    if not (a.modelo or a.sombra):
        raise SystemExit("sin --modelo solo se puede correr en --sombra")
    start_http_server(9108)                                                 # Prometheus pasa a leer aquí
    regla = Regla.cargar(a.regla) if a.regla.exists() else Regla()
    ins = Inspector(Enlace(CFG["enlace"]["plc"], CFG["enlace"]["puerto"]), CuelloBueno.cargar(a.modelo) if a.modelo else None, regla, a.sombra, a.guardar)
    threading.Thread(target=ins.latir, daemon=True).start()
    for img in Camara():
        ins.llego(img)
