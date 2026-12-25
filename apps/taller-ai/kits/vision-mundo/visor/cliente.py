"""Lo que tu programa usa para mandar datos al visor.

    from visor import Visor

    v = Visor(paso=0.1)            # paso: los mm de banda que tú supones entre un perfil y el siguiente
    v.imagen(img)                  # la foto del sensor: filas × columnas, de 0 a 255
    v.linea(filas)                 # en qué fila está la línea, una por columna (NaN = no hay línea)
    v.perfil(y_mm, z_mm)           # el perfil en milímetros: a lo ancho y a lo alto
    v.veredicto("OK")              # o "NG", o "SIN MEDIDA"

Dos reglas:
1. Si el visor está cerrado, nada de esto hace nada y tu programa corre igual.
2. El visor nunca detiene tu programa. Si le mandas algo que no entiende, escribe un aviso y sigue.
"""
import atexit
import base64
import http.client
import json
import os
import sys
import threading
import time

import numpy as np

PUNTOS = 240                 # puntos de cada perfil que se dibujan en 3D (tu perfil completo no se toca)
CADA_MM = 0.4                # un perfil dibujado cada 0.4 mm
CADA_FOTO = 0.05             # segundos entre una foto mostrada y la siguiente: 20 por segundo
LOTE = 0.02                  # segundos entre un envío y el siguiente
MICRAS = 2                   # las alturas viajan en enteros de 2 µm
NADA = -32768                # así viaja un NaN
TOPE = 6000                  # si el servidor se traba, lo que pase de aquí se tira
ANCHO_LUPA = 44              # columnas que se ven en la lupa


def _enteros(x, por_unidad):
    x = np.asarray(x, np.float64) * por_unidad
    return np.where(np.isfinite(x), np.clip(np.rint(np.nan_to_num(x, nan=0, posinf=0, neginf=0)), -32767, 32767), NADA).astype("<i2")


def _b64(a):
    return base64.b64encode(a.tobytes()).decode()


def _sin_tronar(f):
    """Si algo sale mal al publicar, se avisa una sola vez por tipo de error. Tu programa sigue."""
    def g(self, *a, **k):
        if not self.abierto:
            return
        try:
            f(self, *a, **k)
        except Exception as e:
            aviso = f"{f.__name__}(): {e}"
            if aviso not in self._avisos:
                self._avisos.add(aviso)
                print(f"[visor] {aviso}. Eso no se dibujó; tu programa sigue.", file=sys.stderr)
                self._pon({"k": "aviso", "texto": aviso})
    g.__name__, g.__doc__ = f.__name__, f.__doc__
    return g


class Visor:
    def __init__(self, paso=0.1, nombre=None, url=None):
        self.paso = float(paso)
        self.nombre = nombre or os.path.basename(sys.argv[0] or "tu programa")
        host = (url or os.environ.get("VISOR", "http://127.0.0.1:8137")).split("//")[-1].strip("/")
        self._host, _, puerto = host.partition(":")
        self._puerto = int(puerto or 8137)
        self._con, self._cola, self._llave = None, [], threading.Lock()
        self._avisos, self._pieza, self._toma, self._t_toma = set(), None, None, 0.0
        self._s, self._ultima, self._real, self._cerrada, self.tirados = 0.0, -1e9, None, True, 0
        self._despierta, self._fin = threading.Event(), False
        self.abierto = self._conecta()
        self._hilo = threading.Thread(target=self._envia, daemon=True)
        self._hilo.start()
        atexit.register(self.cerrar)

    # ---------------------------------------------------------------- lo que usas tú
    @_sin_tronar
    def pieza(self, nombre=""):
        """Empieza una pieza. Si no la llamas, la pieza empieza sola con el primer perfil después de un veredicto."""
        self._empieza({"nombre": str(nombre)})

    @_sin_tronar
    def imagen(self, img):
        """La foto del sensor. Solo se manda una de cada tantas: las demás no cuestan nada."""
        self._suelta_toma()
        ahora = time.monotonic()
        if ahora - self._t_toma < CADA_FOTO:
            return
        img = np.asarray(img)
        if img.ndim != 2:
            raise ValueError(f"la imagen debe ser una tabla de filas × columnas y llegó con forma {img.shape}")
        self._t_toma = ahora
        n = img.shape[1]
        a = max(0, min(n - ANCHO_LUPA, int(n * 0.545)))                    # la lupa mira un costado del cordón
        self._toma = {"k": "toma", "t": time.time() * 1000, "columnas": n, "filas": img.shape[0], "img": np.array(img[:, ::2], np.uint8),
                      "lupa": {"col": a, "ancho": ANCHO_LUPA, "img": np.array(img[:, a:a + ANCHO_LUPA], np.uint8)}}

    @_sin_tronar
    def linea(self, filas):
        """En qué fila está la línea, columna por columna."""
        if self._toma is None:
            return
        filas = np.asarray(filas, np.float64)
        n = self._toma["columnas"]
        if filas.shape != (n,):
            raise ValueError(f"la foto tiene {n} columnas y llegaron {filas.size} filas de la línea")
        self._toma["linea"] = filas.copy()

    @_sin_tronar
    def perfil(self, y_mm, z_mm, s_mm=None):
        """Un perfil en milímetros. `s_mm`: a cuántos mm del inicio lo pones; si no lo dices, es el número de perfil × paso."""
        if self._cerrada:                              # la foto que ya traías es de la pieza que empieza
            toma, self._toma = self._toma, None
            self._empieza({"nombre": ""})
            self._toma = toma
        s = self._s if s_mm is None else float(s_mm)
        self._s = s + self.paso
        ahora = time.monotonic()
        if self._toma is None and ahora - self._t_toma >= CADA_FOTO:       # sin foto también se ve el perfil
            self._t_toma, self._toma = ahora, {"k": "toma", "t": time.time() * 1000}
        dibuja = abs(s - self._ultima) >= CADA_MM - 1e-6
        if not dibuja and self._toma is None:
            return
        y, z = np.asarray(y_mm), np.asarray(z_mm)
        if y.shape != z.shape or y.ndim != 1:
            raise ValueError(f"y_mm trae {y.size} puntos y z_mm trae {z.size}: deben ser dos listas del mismo largo")
        i = ((np.arange(PUNTOS) + 0.5) * y.size / PUNTOS).astype(int) if y.size else np.zeros(0, int)
        yz = np.concatenate([_enteros(y[i], 1000 / MICRAS), _enteros(z[i], 1000 / MICRAS)]) if y.size else np.full(2 * PUNTOS, NADA, "<i2")
        if dibuja:
            self._ultima = s
            self._pon({"k": "fila", "s": round(s, 3), "r": self._real, "d": yz})
        if self._toma is not None:
            self._toma.update(s=round(s, 3), perfil=yz)
            self._suelta_toma()

    @_sin_tronar
    def veredicto(self, resultado, causas=(), medidas=None):
        """Lo que decidiste. El PLC de la escena solo deja pasar "OK" (o "BUENA"). Lo demás se aparta."""
        self._suelta_toma()
        if medidas is not None and not isinstance(medidas, dict):
            medidas = vars(medidas)
        medidas = {str(k): (float(x) if np.isfinite(float(x)) else None) for k, x in (medidas or {}).items()}
        causas = [causas] if isinstance(causas, str) else [str(c) for c in causas]
        self._pon({"k": "veredicto", "r": self._real, "resultado": str(resultado).strip().upper(), "causas": causas, "medidas": medidas})
        self._cerrada = True
        self._despierta.set()

    def cerrar(self):
        """Manda lo que falte y se despide. Se llama sola cuando tu programa termina."""
        if self._fin:
            return
        self._fin = True
        if self.abierto:
            self._suelta_toma()
            self._pon({"k": "fin"})
        self._despierta.set()
        self._hilo.join(2.0)                          # nunca espera más que esto

    # ---------------------------------------------------------------- lo que usa el mundo simulado (mundo_laser.py)
    @_sin_tronar
    def mundo_pieza(self, datos):
        self._empieza(datos)

    def mundo_avance(self, s):
        """En qué milímetro real de la pieza cae la línea. Solo la simulación lo sabe: tu programa nunca lo recibe."""
        self._real = round(float(s), 3)

    # ---------------------------------------------------------------- por dentro
    def _empieza(self, datos):
        self._suelta_toma()
        self._s, self._ultima, self._cerrada = 0.0, -1e9, False
        self._real = datos.pop("desde", None)
        self._pieza = {"k": "pieza", "paso": self.paso, **datos}
        self._pon(self._pieza)

    def _suelta_toma(self):
        t, self._toma = self._toma, None
        if t is not None:
            t["r"] = self._real
            self._pon(t)

    def _pon(self, x):
        with self._llave:
            if len(self._cola) >= TOPE and x["k"] in ("fila", "toma"):
                self.tirados += 1
                return
            self._cola.append(x)

    def _conecta(self):
        try:
            self._con = http.client.HTTPConnection(self._host, self._puerto, timeout=0.25)
            self._con.connect()
            self._con.sock.settimeout(2.0)
            self._post([{"k": "programa", "nombre": self.nombre}])
            return True
        except (OSError, http.client.HTTPException):
            self._con = None
            return False

    def _post(self, lote):
        cuerpo = json.dumps(lote, ensure_ascii=False, separators=(",", ":")).encode()
        inicia = lote[0]["k"] if lote[0]["k"] in ("programa", "pieza") else ""
        self._con.request("POST", "/publica", cuerpo, {"Content-Type": "application/json", "X-Visor": inicia or "sigue"})
        r = self._con.getresponse()
        r.read()
        if r.status != 204:
            raise OSError(f"el servidor contestó {r.status}")

    def _envia(self):
        """El hilo que habla con el servidor. Tu programa solo deja cosas en una lista y sigue."""
        prueba = 0.0
        while True:
            self._despierta.wait(LOTE)
            self._despierta.clear()
            if not self.abierto:
                if self._fin:
                    return
                prueba += LOTE
                if prueba >= 2.0:                      # ¿ya lo abriste? Se pregunta cada 2 segundos
                    prueba = 0.0
                    if self._conecta():
                        if self._pieza and not self._cerrada:
                            self._pon(dict(self._pieza))
                        self.abierto = True
                continue
            with self._llave:
                cola, self._cola = self._cola, []
            try:
                for lote in _lotes(cola):
                    self._post([_empaca(x) for x in _junta(lote)])
            except (OSError, http.client.HTTPException):
                self.abierto, self._con = False, None
                with self._llave:
                    self._cola = []
            if self._fin and not self._cola:
                if self._con:
                    self._con.close()
                return


def _lotes(cola):
    """Un lote nuevo cada vez que empieza una pieza: así el servidor sabe desde dónde repetir."""
    a = 0
    for i in range(1, len(cola)):
        if cola[i]["k"] == "pieza":
            yield cola[a:i]
            a = i
    if cola:
        yield cola[a:]


def _junta(lote):
    """Los perfiles seguidos viajan juntos, en un solo bloque."""
    filas = []
    for x in lote + [{"k": None}]:
        if x["k"] == "fila":
            filas.append(x)
            continue
        if filas:
            yield {"k": "filas", "s": [f["s"] for f in filas], "r": [f["r"] for f in filas], "d": np.concatenate([f["d"] for f in filas])}
            filas = []
        if x["k"]:
            yield x


def _empaca(x):
    x = dict(x)
    if x["k"] == "toma" and "img" in x:
        linea, lupa = x.get("linea"), dict(x["lupa"])
        lupa["img"], x["img"], x["lupa"] = _b64(lupa["img"]), _b64(x["img"]), lupa
        if linea is not None:
            lupa["linea"] = _b64(_enteros(linea[lupa["col"]:lupa["col"] + ANCHO_LUPA], 100))
            x["linea"] = _b64(_enteros(linea[::2], 100))
    if "perfil" in x:
        x["perfil"] = _b64(x["perfil"])
    if x["k"] == "filas":
        x["d"] = _b64(x["d"])
    return x
