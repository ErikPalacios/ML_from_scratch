#!/usr/bin/env python3
"""El gancho en el motor (estación 8 de «IA en el borde»): mide lo que ve el modelo sin tocar banda.py ni sombra.py. Python 3.6.

banda.py (estación 6) hace «import motor» y «motor.Motor(engine)» dentro de camara(); sombra.py (estación 7) ya cambia
motor.Motor por MotorDoble (los dos engines). Este gancho se instala DESPUÉS, justo antes de que corra banda.main(): envuelve el
motor.Motor que haya (el de la estación 5 o el MotorDoble) en MotorVigia, que:
  - llama SIEMPRE al de abajo con el mismo tensor y devuelve lo mismo (no cambia ninguna decisión);
  - en 1 de cada IMAGEN_CADA llamadas mide el tensor (medidas.py: brillo y nitidez) y lo suma a dos histogramas fijos;
  - cada IMAGEN_FLUSH_S escribe /dev/shm/dojo-vigia-imagen.json (las cuentas ACUMULADAS, de un jalón: .tmp + rename), en
    memoria: ni una escritura a la microSD. El vigía (vigia.py) lo lee cada MUESTRA_S y guarda la diferencia por ventana;
  - si medir truena, cuenta el error y sigue: el gancho NUNCA tumba la banda.
Con DOJO_OTA_FALSO=1 (la Mac) no hay motor ni tensores: la banda reproduce la captura sintética de la estación 6. Entonces el
gancho envuelve Banda.producto y mide, por cada producto, un tensor falso (falso_imagen.py) con la escena que se pida: el MISMO
código de medir, histograma y archivo corre en las pruebas de la Mac.

Escrito para Python 3.6.
"""
import json
import os
import sys
import time
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import medidas  # noqa: E402

IMAGEN_VIVO = os.environ.get("DOJO_VIGIA_IMAGEN", "/dev/shm/dojo-vigia-imagen.json")


def leer_caso():
    """caso.env de la estación 8: junto a este archivo (en la imagen, /opt/dojo/vigila/caso.env) o dos carpetas arriba (el kit)."""
    for d in (AQUI, os.path.dirname(os.path.dirname(AQUI))):
        ruta = os.path.join(d, "caso.env")
        if os.path.exists(ruta):
            out = {}
            with open(ruta, encoding="utf-8") as f:
                for linea in f:
                    linea = linea.split("#", 1)[0].strip()
                    if "=" in linea:
                        k, v = linea.split("=", 1)
                        out[k.strip()] = v.strip()
            return out
    return {}


CASO = leer_caso()


def num(clave, defecto):
    """Un número de caso.env; DOJO_VIGIA_<CLAVE> lo cambia (las pruebas de la Mac aceleran los relojes así)."""
    v = os.environ.get("DOJO_VIGIA_" + clave) or CASO.get(clave, defecto)
    try:
        return float(v)
    except ValueError:
        return float(defecto)


class Acumulador(object):
    """Los dos histogramas, cuántas medidas, cuántos errores y cuánto tiempo costó medir; y el archivo en /dev/shm."""

    def __init__(self, ruta=IMAGEN_VIVO, caso=None):
        caso = caso if caso is not None else CASO
        self.ruta = ruta
        self.brillo = medidas.Histograma(medidas.leer_bordes(caso.get("BRILLO_BORDES", "0,16,32,48,64,80,96,112,128,144,160,176,192,208,224,240,256")))
        self.nitidez = medidas.Histograma(medidas.leer_bordes(caso.get("NITIDEZ_BORDES", "0.5,0.75,1,1.25,1.5,1.75,2,2.25,2.5,2.75,3,3.25,3.5,3.75,4,4.25,4.5")))
        self.n = 0
        self.errores = 0
        self.ms = 0.0
        self.llamadas = 0
        self.id = uuid.uuid4().hex[:8]          # cambia si la banda se reinicia: el vigía sabe que las cuentas volvieron a 0
        self.flush_s = num("IMAGEN_FLUSH_S", 10)
        self.proximo = time.monotonic() + self.flush_s
        self.ultimo_error = None

    def medir(self, x):
        t0 = time.monotonic()
        try:
            b, n = medidas.medir(x)
            self.brillo.sumar(b)
            self.nitidez.sumar(n)
            self.n += 1
        except Exception as e:                  # noqa: BLE001 — medir nunca tumba la banda
            self.errores += 1
            self.ultimo_error = "{}: {}".format(type(e).__name__, str(e)[:120])
        self.ms += (time.monotonic() - t0) * 1000.0
        if time.monotonic() >= self.proximo:
            self.escribir()

    def datos(self):
        return {"id": self.id, "n": self.n, "errores": self.errores, "ms": round(self.ms, 1), "llamadas": self.llamadas,
                "brillo": self.brillo.cuentas, "nitidez": self.nitidez.cuentas, "ultimo_error": self.ultimo_error, "t": round(time.time(), 1)}

    def escribir(self):
        self.proximo = time.monotonic() + self.flush_s
        try:
            tmp = self.ruta + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.datos(), f, sort_keys=True)
            os.rename(tmp, self.ruta)
        except OSError:
            pass


def envolver_motor(motor_mod, acc, cada):
    """motor.Motor → MotorVigia(motor.Motor de antes). Devuelve la clase nueva."""
    Base = motor_mod.Motor

    class MotorVigia(object):
        def __init__(self, *a, **k):
            self._m = Base(*a, **k)

        def __call__(self, x):
            y = self._m(x)                      # primero el modelo: la banda decide igual con o sin gancho
            acc.llamadas += 1
            if acc.llamadas % cada == 0:
                acc.medir(x)
            return y

        def cerrar(self):
            acc.escribir()
            return self._m.cerrar()

        def __getattr__(self, nombre):          # describir(), cuda, lo que tenga el de abajo
            return getattr(self._m, nombre)

    motor_mod.Motor = MotorVigia
    return MotorVigia


def envolver_producto(banda_mod, acc, cada, fuente):
    """Modo falso (la Mac): por cada producto, un tensor falso de la escena; se mide 1 de cada `cada`."""
    original = banda_mod.Banda.producto

    def producto(self, prod, base, hacer_foto):
        acc.llamadas += 1
        if acc.llamadas % cada == 0:
            acc.medir(fuente.tensor(acc.llamadas // cada))
        return original(self, prod, base, hacer_foto)

    banda_mod.Banda.producto = producto


def instalar(banda_mod, camara_dir, falso=False):
    """Envuelve banda_mod.main: el gancho se pone cuando la banda ya está por arrancar (después de lo que haga sombra.py)."""
    acc = Acumulador()
    cada = max(1, int(num("IMAGEN_CADA", 5)))
    main_original = banda_mod.main

    def main():
        if falso:
            import falso_imagen
            envolver_producto(banda_mod, acc, cada, falso_imagen.Fuente())
            print("### gancho\nfalso: un tensor falso por producto, se mide 1 de cada {} (escena {})".format(cada, falso_imagen.Fuente().actual()))
        else:
            if camara_dir not in sys.path:
                sys.path.insert(0, camara_dir)
            import motor
            envolver_motor(motor, acc, cada)
            print("### gancho\nmotor {} → MotorVigia: se mide 1 de cada {} cuadros".format(motor.Motor.__name__, cada))
        print("imagen_vivo {} cada {:.0f} s".format(acc.ruta, acc.flush_s))
        sys.stdout.flush()
        acc.escribir()
        try:
            return main_original()
        finally:
            acc.escribir()

    banda_mod.main = main
    return acc
