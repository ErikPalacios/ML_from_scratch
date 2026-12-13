#!/usr/bin/env python3
"""El vigía de la Jetson (estación 8 de «IA en el borde»): mide el equipo cada MUESTRA_S y guarda UN registro por VENTANA_S en la
tabla metricas del buffer de la estación 6. Python 3.6, biblioteca estándar. Un proceso aparte dentro del contenedor de la banda.

    python3 vigia.py                       # lo de siempre (lo lanza servicio_vigila.py banda; si muere, lo vuelve a lanzar)
    python3 vigia.py --una-vez             # una muestra y el registro que saldría, sin guardar nada (jetson/vigia-una-vez.sh)
    python3 vigia.py --una-vez --guardar   # … y lo guarda en el buffer

Qué lee en cada muestra (todo de archivos: ni un programa externo, ni sudo):
  /sys/devices/virtual/thermal/thermal_zone*/type y temp   todas las zonas, por nombre (temp en milésimas de °C)
  /proc/meminfo                                            MemTotal, MemAvailable, SwapTotal, SwapFree, NvMapMemUsed (si está)
  /sys/devices/gpu.0/load                                  la carga de la GPU en ‰
  …/devfreq/57000000.gpu/cur_freq y max_freq               la frecuencia y el tope de la GPU (las rutas de la estación 4)
  /sys/devices/system/cpu/online, cpu0/cpufreq/scaling_max_freq   cuántos núcleos y su tope
  (el modo de energía se deduce de cpu/online y del tope de la GPU; /var/lib/nvpmodel/status, si servicio.sh lo montó, se
   guarda tal cual como segundo testigo: su formato no tiene fuente)
  /dev/shm/dojo-banda.json (estación 6), /dev/shm/dojo-ota.json (estación 7)   las cuentas y los FPS de la banda
  /modelos/estado.json y /modelos/ranuras/<x>/ranura.json (estación 7)      la ranura activa, su versión y la fase
  /datos/buffer.db (solo contar) y /datos/enviador.json (estación 6)        el atraso y si el enviador falla
  statvfs(/datos)                                          el disco libre
  /dev/shm/dojo-vigia-imagen.json (gancho.py)              los histogramas de brillo y nitidez
  /proc/sys/kernel/random/boot_id                          cambia en cada arranque del kernel
Dentro del contenedor /sys se ve de solo lectura y /proc/meminfo es el del equipo (Docker no lo aísla sin lxcfs)
[por verificar en la Jetson: jetson/preparar.sh lo lee desde el equipo y desde el contenedor].
Con DOJO_VIGIA_RAIZ=<carpeta> lee un árbol falso (mundo/falsos/ en la Mac): <carpeta>/sys/…, <carpeta>/proc/…
Las cuentas de la banda y de las imágenes son ACUMULADAS: el registro guarda la diferencia de la ventana; si una cuenta bajó
(la banda se reinició), se toma desde cero (como rate() de Prometheus con un counter reset).
Latido: /dev/shm/dojo-vigia.vivo (el HEALTHCHECK mira que tenga menos de 3 × MUESTRA_S). Si su padre (servicio_vigila.py) ya no
está, sale.

Escrito para Python 3.6: sin dataclasses, sin «from __future__ import annotations», sin :=, sin fromisoformat.
"""
import argparse
import datetime
import glob
import json
import os
import signal
import sys
import time
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
OFFLINE = os.environ.get("DOJO_OFFLINE", "/opt/dojo/offline")
sys.path.insert(0, AQUI)
import gancho  # noqa: E402  (leer_caso, num y los bordes: lo mismo que el gancho)
import metricas  # noqa: E402

VIVO = os.environ.get("DOJO_VIGIA_VIVO", "/dev/shm/dojo-vigia.vivo")
BANDA_VIVO = os.environ.get("DOJO_BANDA_VIVO", "/dev/shm/dojo-banda.json")
OTA_VIVO = os.environ.get("DOJO_OTA_VIVO", "/dev/shm/dojo-ota.json")
GPU_LOAD = ("/sys/devices/gpu.0/load", "/sys/devices/57000000.gpu/load")
GPU_DEVFREQ = ("/sys/devices/gpu.0/devfreq/57000000.gpu", "/sys/class/devfreq/57000000.gpu",
               "/sys/devices/57000000.gpu/devfreq/57000000.gpu")
CUENTAS = ("productos", "ok", "no", "dudoso", "guardados", "perdidos_disco")


def leer(ruta, defecto=None):
    try:
        with open(ruta) as f:
            return f.read().strip()
    except (OSError, UnicodeDecodeError):
        return defecto


def leer_json(ruta):
    try:
        with open(ruta) as f:
            d = json.load(f)
        d["_edad"] = time.time() - os.path.getmtime(ruta)
        return d
    except (OSError, ValueError):
        return {}


def numero(texto):
    try:
        return float(texto)
    except (TypeError, ValueError):
        return None


def resumen(valores):
    """[mín, media, máx] de lo que no es None (redondeado); [] si no hay nada."""
    v = [x for x in valores if x is not None]
    return [round(min(v), 3), round(sum(v) / len(v), 3), round(max(v), 3)] if v else []


def nucleos(texto):
    """«0-3» → 4, «0-1» → 2, «0,2-3» → 3."""
    n = 0
    for parte in (texto or "").split(","):
        if "-" in parte:
            a, b = parte.split("-", 1)
            n += int(b) - int(a) + 1
        elif parte.strip():
            n += 1
    return n


class Lector(object):
    """Lee el equipo. raiz = "" en la Jetson; una carpeta con sys/ y proc/ falsos en la Mac."""

    def __init__(self, raiz="", datos="/datos", modelos="/modelos"):
        self.raiz, self.datos, self.modelos = raiz, datos, modelos

    def r(self, ruta):
        return self.raiz + ruta if self.raiz else ruta

    def zonas(self):
        out = {}
        for d in sorted(glob.glob(self.r("/sys/devices/virtual/thermal/thermal_zone*"))):
            t = numero(leer(os.path.join(d, "temp")))
            nombre = leer(os.path.join(d, "type"), os.path.basename(d))
            if t is not None:
                out[nombre] = round(t / 1000.0, 2)
        return out

    def memoria(self):
        kb = {}
        for l in (leer(self.r("/proc/meminfo"), "") or "").splitlines():
            if ":" in l:
                k, v = l.split(":", 1)
                n = numero(v.strip().split(" ")[0])
                if n is not None:
                    kb[k.strip()] = n
        mb = lambda k: round(kb[k] / 1024.0, 1) if k in kb else None   # noqa: E731
        swap = (kb["SwapTotal"] - kb.get("SwapFree", 0)) / 1024.0 if "SwapTotal" in kb else None
        return {"total": mb("MemTotal"), "disponible": mb("MemAvailable"), "swap_usado": round(swap, 1) if swap is not None else None,
                "nvmap": mb("NvMapMemUsed")}

    def gpu(self):
        carga = None
        for p in GPU_LOAD:
            carga = numero(leer(self.r(p)))
            if carga is not None:
                break
        cur = tope = None
        for d in GPU_DEVFREQ:
            tope = numero(leer(self.r(d + "/max_freq")))
            if tope is not None:
                cur = numero(leer(self.r(d + "/cur_freq")))
                break
        return {"carga": round(carga / 1000.0, 3) if carga is not None else None,
                "cur_mhz": round(cur / 1e6, 1) if cur else None, "tope_mhz": round(tope / 1e6, 1) if tope else None}

    def cpu(self):
        tope = numero(leer(self.r("/sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq")))
        return {"en_linea": nucleos(leer(self.r("/sys/devices/system/cpu/online"), "")), "tope_mhz": round(tope / 1000.0, 1) if tope else None}

    def modo(self, cpu, gpu):
        """Primero sysfs (lo que de verdad limita): MAXN = 4 núcleos y la GPU hasta 921.6 MHz; 5W = 2 núcleos (guía de L4T
        32.7.1, «Supported Modes», y estación 4). /var/lib/nvpmodel/status es solo un segundo testigo: su formato no tiene
        fuente [por verificar en la Jetson]; si no se entiende, no se usa. Nunca se inventa: si no cuadra, «desconocido»."""
        testigo = leer(self.r("/var/lib/nvpmodel/status"))
        if cpu["en_linea"] == 4 and (gpu["tope_mhz"] or 0) >= 900:
            nombre = "MAXN"
        elif cpu["en_linea"] == 2:
            nombre = "5W"
        else:
            nombre = "desconocido"
        out = {"nombre": nombre, "fuente": "sysfs"}
        if testigo:
            out["nvpmodel"] = testigo[:40]
        return out

    def boot_id(self):
        return leer(self.r("/proc/sys/kernel/random/boot_id"), "00000000-0000-0000-0000-000000000000")

    def ota(self):
        e = leer_json(os.path.join(self.modelos, "estado.json"))
        if not e:
            return {"ranura": None, "version": None, "fase": None}
        r = leer_json(os.path.join(self.modelos, "ranuras", str(e.get("activa")), "ranura.json"))
        return {"ranura": e.get("activa"), "version": r.get("version"), "fase": e.get("fase")}

    def disco_libre_mb(self):
        try:
            s = os.statvfs(self.datos)
            return round(s.f_bavail * s.f_frsize / 1048576.0, 1)
        except OSError:
            return None

    def desfase_prueba(self):
        """SOLO las pruebas de la Mac: <raiz>/reloj_desfase_s finge un reloj mal puesto (una Jetson sin NTP ni pila)."""
        if not self.raiz:
            return 0.0
        return numero(leer(self.raiz + "/reloj_desfase_s")) or 0.0


def hora_iso(desfase=0.0):
    t = datetime.datetime.now() + datetime.timedelta(seconds=desfase)
    return t.astimezone().isoformat(timespec="milliseconds")


class Vigia(object):
    def __init__(self, lector, banda="b1", buf=None, caso=None, mono=None):
        self.l = lector
        self.banda = banda
        self.caso = caso if caso is not None else gancho.CASO
        self.mono = mono or time.monotonic
        self.muestra_s = gancho.num("MUESTRA_S", 10)
        self.ventana_s = gancho.num("VENTANA_S", 60)
        self.buf = buf
        self.tabla = metricas.Tabla(buf) if buf is not None else None
        self.arranque = uuid.uuid4().hex
        self.seq = 0
        self.muestras = []
        self.previo_banda = None                 # (arranque de la banda, cuentas) de la última muestra
        self.previo_imagen = None                # (id del gancho, datos) de la última muestra
        self.acum_banda = dict((k, 0) for k in CUENTAS)
        self.acum_imagen = None
        t = self.mono()
        self.proxima_muestra = t
        self.proxima_ventana = t + self.ventana_s
        self.ultimo = None
        self.guardados = 0

    # ------------------------------------------------------------ una muestra
    def muestra(self):
        g = self.l.gpu()
        c = self.l.cpu()
        b = leer_json(BANDA_VIVO)
        o = leer_json(OTA_VIVO)
        im = leer_json(gancho.IMAGEN_VIVO)
        frescos = 3 * self.muestra_s
        m = {"t": self.mono(), "temp": self.l.zonas(), "mem": self.l.memoria(), "gpu": g, "cpu": c, "modo": self.l.modo(c, g),
             "fps": o.get("fps") if o.get("_edad", 1e9) < max(frescos, 90) else None, "ota": self.l.ota(),
             "disco": self.l.disco_libre_mb()}
        self._sumar_banda(b)
        self._sumar_imagen(im)
        return m

    def _sumar_banda(self, b):
        if not b or "arranque" not in b:
            return
        actual = dict((k, int(b.get(k) or 0)) for k in CUENTAS)
        if self.previo_banda is None:
            pass                                  # la primera: solo marca de dónde se cuenta
        elif self.previo_banda[0] != b["arranque"] or any(actual[k] < self.previo_banda[1][k] for k in CUENTAS):
            for k in CUENTAS:                     # la banda se reinició: sus cuentas volvieron a 0
                self.acum_banda[k] += actual[k]
        else:
            for k in CUENTAS:
                self.acum_banda[k] += actual[k] - self.previo_banda[1][k]
        self.previo_banda = (b["arranque"], actual)

    def _sumar_imagen(self, im):
        if not im or "id" not in im:
            return
        if self.acum_imagen is None:
            self.acum_imagen = {"n": 0, "errores": 0, "ms": 0.0, "brillo": [0] * len(im["brillo"]), "nitidez": [0] * len(im["nitidez"])}
        p = self.previo_imagen
        if p is not None and p[0] == im["id"] and im["n"] >= p[1]["n"]:
            base = p[1]
        elif p is None:
            self.previo_imagen = (im["id"], im)
            return
        else:
            base = {"n": 0, "errores": 0, "ms": 0.0, "brillo": [0] * len(im["brillo"]), "nitidez": [0] * len(im["nitidez"])}
        a = self.acum_imagen
        for k in ("n", "errores"):
            a[k] += int(im[k]) - int(base[k])
        a["ms"] += float(im["ms"]) - float(base["ms"])
        for k in ("brillo", "nitidez"):
            a[k] = [x + int(y) - int(z) for x, y, z in zip(a[k], im[k], base[k])]
        self.previo_imagen = (im["id"], im)

    # ------------------------------------------------------------ el registro de la ventana
    def contar_buffer(self):
        out = {"atraso_eventos": None, "atraso_metricas": None}
        if self.buf is not None:
            try:
                out["atraso_eventos"] = self.buf.db.execute("SELECT COUNT(*) FROM eventos WHERE enviado IS NULL").fetchone()[0]
                out["atraso_metricas"] = self.buf.db.execute("SELECT COUNT(*) FROM metricas WHERE enviado IS NULL").fetchone()[0]
            except Exception:                    # noqa: BLE001 — contar nunca tumba al vigía
                pass
        env = leer_json(os.path.join(self.l.datos, "enviador.json"))
        out["enviador_fallas"] = int(env.get("fallas_seguidas") or 0) if env else None
        out["disco_libre_mb"] = self.l.disco_libre_mb()
        out["metricas_perdidas"] = self.tabla.perdidas if self.tabla else 0
        return out

    def registro(self):
        ms = self.muestras
        u = ms[-1]
        zonas = sorted(set(z for m in ms for z in m["temp"]))
        temp = dict((z, resumen([m["temp"].get(z) for m in ms])) for z in zonas)
        mem = {"disponible": resumen([m["mem"]["disponible"] for m in ms]), "total": u["mem"]["total"],
               "swap_usado": max([m["mem"]["swap_usado"] or 0 for m in ms]),
               "nvmap": max([m["mem"]["nvmap"] for m in ms if m["mem"]["nvmap"] is not None] or [0]) if any(m["mem"]["nvmap"] is not None for m in ms) else None}
        cur = [m["gpu"]["cur_mhz"] for m in ms if m["gpu"]["cur_mhz"] is not None]
        gpu = {"carga": resumen([m["gpu"]["carga"] for m in ms]), "cur_mhz": round(sum(cur) / len(cur), 1) if cur else None,
               "tope_mhz": min([m["gpu"]["tope_mhz"] for m in ms if m["gpu"]["tope_mhz"]] or [0]) or None}
        cuentas = dict(self.acum_banda)
        cuentas["fps"] = resumen([m["fps"] for m in ms])
        im = self.acum_imagen or {"n": 0, "errores": 0, "ms": 0.0, "brillo": [], "nitidez": []}
        im = dict(im, ms=round(im["ms"], 1))
        self.seq += 1
        r = {"version": metricas.VERSION, "banda": self.banda, "arranque": self.arranque, "seq": self.seq,
             "id": metricas.hacer_id(self.banda, self.arranque, self.seq), "boot_id": self.l.boot_id(),
             "hora": hora_iso(self.l.desfase_prueba()), "hora_mono": round(u["t"], 3), "ventana_s": round(self.ventana_s, 1),
             "muestras": len(ms), "temp": temp, "mem_mb": mem, "gpu": gpu,
             "cpu": {"en_linea": u["cpu"]["en_linea"], "tope_mhz": u["cpu"]["tope_mhz"]}, "modo": u["modo"],
             "banda_cuentas": cuentas, "ota": u["ota"], "buffer": self.contar_buffer(), "imagen": im}
        self.muestras = []
        self.acum_banda = dict((k, 0) for k in CUENTAS)
        if self.acum_imagen is not None:
            self.acum_imagen = {"n": 0, "errores": 0, "ms": 0.0, "brillo": [0] * len(im["brillo"]), "nitidez": [0] * len(im["nitidez"])}
        return r

    def paso(self, t=None):
        """Lo que toca a la hora t (monotónica): una muestra cada MUESTRA_S y un registro GUARDADO cada VENTANA_S.
        → el resultado de guardar si se cerró una ventana, o None."""
        t = self.mono() if t is None else t
        if t >= self.proxima_muestra:
            self.muestras.append(self.muestra())
            self.proxima_muestra += self.muestra_s
            if self.proxima_muestra <= t:
                self.proxima_muestra = t + self.muestra_s
        if t >= self.proxima_ventana and self.muestras:
            self.proxima_ventana += self.ventana_s
            if self.proxima_ventana <= t:
                self.proxima_ventana = t + self.ventana_s
            r = self.registro()
            res = self.tabla.guardar(r) if self.tabla is not None else {"guardado": False, "bytes": None}
            self.guardados += bool(res["guardado"])
            self.ultimo = {"id": r["id"], "guardado": res["guardado"], "bytes": res["bytes"], "hora": r["hora"]}
            return res
        return None

    def latido(self):
        try:
            tmp = VIVO + ".tmp"
            with open(tmp, "w") as f:
                json.dump({"t": round(time.time(), 1), "arranque": self.arranque[:8], "seq": self.seq, "guardados": self.guardados,
                           "ultimo": self.ultimo, "perdidas": self.tabla.perdidas if self.tabla else 0}, f, sort_keys=True)
            os.rename(tmp, VIVO)
        except OSError:
            pass


def abrir_buffer(datos, banda):
    sys.path.insert(0, OFFLINE)
    import buffer as buf_mod
    return buf_mod.abrir(datos, banda=banda)


def una_vez(a, lector):
    buf = abrir_buffer(a.datos, a.banda) if (a.guardar or os.path.exists(os.path.join(a.datos, "buffer.db"))) else None
    v = Vigia(lector, a.banda, buf=buf if a.guardar else None)
    v.buf = buf
    m = v.muestra()
    v.muestras = [m]
    r = v.registro()
    print("### raiz\n{}".format(lector.raiz or "/ (el equipo)"))
    print("### boot_id\n{}".format(r["boot_id"]))
    print("### zonas")
    for z, t in sorted(m["temp"].items()):
        print("{} {}".format(z, t))
    print("### memoria\n" + "\n".join("{}_mb {}".format(k, v_) for k, v_ in sorted(m["mem"].items())))
    print("### gpu\n" + "\n".join("{} {}".format(k, v_) for k, v_ in sorted(m["gpu"].items())))
    print("### cpu\n" + "\n".join("{} {}".format(k, v_) for k, v_ in sorted(m["cpu"].items())))
    print("### modo\n{} ({})".format(m["modo"]["nombre"], m["modo"]["fuente"]))
    print("### banda\nfps {}\nvivo {}".format(m["fps"], "sí" if os.path.exists(BANDA_VIVO) else "no (¿corre la banda en este contenedor?)"))
    print("### ota\n" + "\n".join("{} {}".format(k, v_) for k, v_ in sorted(m["ota"].items())))
    print("### buffer\n" + "\n".join("{} {}".format(k, v_) for k, v_ in sorted(r["buffer"].items())))
    im = leer_json(gancho.IMAGEN_VIVO)
    print("### imagen\n" + ("n {} errores {} ms {} edad_s {:.0f}".format(im.get("n"), im.get("errores"), im.get("ms"), im.get("_edad", 0))
                             if im else "sin {} (el gancho escribe cuando la banda corre)".format(gancho.IMAGEN_VIVO)))
    print("### registro")
    print(metricas.a_json(r))
    print("### bytes\n{}".format(len(metricas.a_json(r).encode("utf-8"))))
    errores = metricas.validar(r)
    print("### validar\n{}".format("ok" if not errores else "; ".join(errores)))
    if a.guardar:
        res = metricas.Tabla(buf).guardar(r)
        print("### guardar\n{}".format(json.dumps(res, sort_keys=True)))
    sys.stdout.flush()
    return 0 if not errores else 1


def main():
    gancho_caso = gancho.CASO
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banda", default=os.environ.get("DOJO_BANDA", "b1"))
    ap.add_argument("--datos", default=os.environ.get("DOJO_DATOS", "/datos"))
    ap.add_argument("--modelos", default=os.environ.get("DOJO_MODELOS", "/modelos"))
    ap.add_argument("--raiz", default=os.environ.get("DOJO_VIGIA_RAIZ", ""), help="un árbol falso con sys/ y proc/ (la Mac)")
    ap.add_argument("--una-vez", action="store_true")
    ap.add_argument("--guardar", action="store_true")
    a = ap.parse_args()
    lector = Lector(a.raiz.rstrip("/"), a.datos, a.modelos)
    if a.una_vez:
        sys.exit(una_vez(a, lector))
    v = Vigia(lector, a.banda, buf=abrir_buffer(a.datos, a.banda), caso=gancho_caso)
    padre = os.getppid()
    parar = {"si": False}
    signal.signal(signal.SIGTERM, lambda *_: parar.update(si=True))
    signal.signal(signal.SIGINT, lambda *_: parar.update(si=True))
    print("### vigia\narranque {} · banda {} · muestra cada {:.0f} s · registro cada {:.0f} s · raiz {}".format(
        v.arranque[:8], a.banda, v.muestra_s, v.ventana_s, a.raiz or "/"))
    sys.stdout.flush()
    while not parar["si"] and os.getppid() == padre:
        try:
            res = v.paso()
            if res is not None and not res["guardado"]:
                print("! registro perdido por disco lleno ({} en total)".format(v.tabla.perdidas))
                sys.stdout.flush()
        except Exception as e:                   # noqa: BLE001 — una muestra mala no tumba al vigía; la siguiente lo intenta
            print("! vigía: {}: {}".format(type(e).__name__, str(e)[:200]))
            sys.stdout.flush()
            time.sleep(1)
        v.latido()
        espera = min(v.proxima_muestra, v.proxima_ventana) - v.mono()
        time.sleep(min(max(espera, 0.05), 1.0))
    v.buf.cerrar()


if __name__ == "__main__":
    main()
