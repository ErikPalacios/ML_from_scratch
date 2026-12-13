#!/usr/bin/env python3
"""Las pruebas del código de la Jetson de la estación 8 (medidas, gancho, tabla metricas, vigía) con el Python, el numpy y el
SQLite de la Jetson (3.6.9, 1.13.3 y 3.22.0), dentro de un contenedor dojo-camara-py36:jp46 en tu Mac. Las corre
mac/probar-py36.sh; no se corren a mano. No se toca.

    docker run --rm -v <kit>:/kit:ro -v dojo-prueba-b8:/datos --tmpfs /chico:size=32m \\
        -e DOJO_OFFLINE=/kit/mundo/de-otras/b6/offline dojo-camara-py36:jp46 python3 /kit/mac/pruebas_py36.py

Cada prueba imprime «### <nombre>» y sus líneas; al final «### resultado» con «ok N/M». Lo que mide (ms por medida, bytes
escritos por registro de /proc/self/io) es de la VM de Docker Desktop en tu Mac, no de la Jetson: en la Jetson lo mide
jetson/vigia-una-vez.sh.
"""
import json
import os
import shutil
import sqlite3
import sys
import time

KIT = os.environ.get("DOJO_KIT", "/kit")
OFFLINE = os.environ.get("DOJO_OFFLINE", os.path.join(KIT, "mundo/de-otras/b6/offline"))
os.environ["DOJO_OFFLINE"] = OFFLINE
for d in (OFFLINE, os.path.join(KIT, "imagen/vigila"), os.path.join(KIT, "mac")):
    sys.path.insert(0, d)
os.environ.setdefault("DOJO_VIGIA_IMAGEN", "/tmp/dojo-vigia-imagen.json")
os.environ.setdefault("DOJO_BANDA_VIVO", "/tmp/dojo-banda.json")
os.environ.setdefault("DOJO_OTA_VIVO", "/tmp/dojo-ota.json")
os.environ.setdefault("DOJO_VIGIA_VIVO", "/tmp/dojo-vigia.vivo")

import numpy as np  # noqa: E402
import buffer as buf_mod  # noqa: E402  (estación 6, copia en mundo/de-otras/)
import evento as ev_mod  # noqa: E402
import falso_imagen  # noqa: E402
import gancho  # noqa: E402
import medidas  # noqa: E402
import metricas  # noqa: E402
import raiz_falsa  # noqa: E402
import vigia  # noqa: E402

RESULTADOS = []


def seccion(nombre):
    print("### " + nombre)
    sys.stdout.flush()


def check(nombre, ok, detalle=""):
    RESULTADOS.append((nombre, bool(ok)))
    print("{} {}{}".format("ok" if ok else "FALLA", nombre, " · " + detalle if detalle else ""))
    sys.stdout.flush()


def limpiar(d):
    if os.path.isdir(d):
        for n in os.listdir(d):
            p = os.path.join(d, n)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    else:
        os.makedirs(d)


def escritos():
    with open("/proc/self/io") as f:
        return int(dict(l.split(": ") for l in f.read().split("\n") if l)["write_bytes"])


def caso(**cambios):
    c = buf_mod.leer_caso()
    for k, v in cambios.items():
        c[k] = str(v)
    return c


def ev_base(i=1):
    return {"hora": ev_mod.hora_iso(), "hora_mono": round(time.monotonic(), 3), "producto": i, "orden": "Milk", "veredicto": "ok",
            "top1": "Milk", "confianza": 0.91, "p_min": 0.2, "cuadros": 28, "modelo": "prueba", "engine": "prueba",
            "fuente": "sintetica"}


class Reloj(object):
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


def prueba_versiones():
    seccion("versiones")
    print("python {} · numpy {} · sqlite {}".format(sys.version.split()[0], np.__version__, sqlite3.sqlite_version))
    check("python 3.6", sys.version_info[:2] == (3, 6))


def prueba_medidas():
    seccion("medidas")
    g = medidas.gris(falso_imagen.tensor(100.0, 0.0, 1))
    check("gris de un tensor liso", abs(medidas.brillo(g) - 100.0) < 0.6 and medidas.nitidez(g) < 0.05,
          "brillo {:.2f} nitidez {:.3f}".format(medidas.brillo(g), medidas.nitidez(g)))
    peor = 0.0
    for k, (b, n) in enumerate([(60, 1.8), (110, 2.55), (150, 3.0), (40, 1.2), (200, 2.2)]):
        mb, mn = medidas.medir(falso_imagen.tensor(b, n, k))
        peor = max(peor, abs(mb - b) / 255.0, abs(mn - n))
        print("pedido brillo {:>5.1f} nitidez {:.2f} → medido {:>6.2f} {:.3f}".format(b, n, mb, mn))
    check("las imágenes falsas dan lo que se pidió", peor < 0.1, "error máximo {:.3f}".format(peor))
    bordes = medidas.leer_bordes(gancho.CASO["NITIDEZ_BORDES"])
    check("bins de nitidez: 16, fijos", len(bordes) == 17 and medidas.bin_de(bordes, -5) == 0 and medidas.bin_de(bordes, 99) == 15
          and medidas.bin_de(bordes, 2.55) == 8)
    x = falso_imagen.tensor(110.0, 2.55, 3)
    for _ in range(20):
        medidas.medir(x)
    ts = []
    for _ in range(300):
        t0 = time.monotonic()
        medidas.medir(x)
        ts.append((time.monotonic() - t0) * 1000.0)
    ts.sort()
    med, p95 = ts[len(ts) // 2], ts[int(len(ts) * 0.95)]
    print("ms_por_medida mediana {:.3f} p95 {:.3f} (n 300, 3×224×224, en la VM de Docker de tu Mac)".format(med, p95))
    cada, fps = gancho.num("IMAGEN_CADA", 5), gancho.num("FPS_B4", 18.8)
    print("a {} FPS midiendo 1 de cada {:.0f}: {:.1f} medidas/s = {:.2f} % de un núcleo de la Mac".format(fps, cada, fps / cada, fps / cada * med / 10.0))
    check("medir cuesta poco", med < 20.0, "{:.3f} ms".format(med))


def prueba_gancho():
    seccion("gancho")

    class Motor(object):
        def __init__(self, engine):
            self.engine = engine

        def __call__(self, x):
            return np.asarray(x).reshape(-1)[:13] * 2.0

        def cerrar(self):
            return "cerrado"

    class ModMotor(object):
        pass
    mod = ModMotor()
    mod.Motor = Motor
    acc = gancho.Acumulador(ruta="/tmp/imagen-prueba.json")
    gancho.envolver_motor(mod, acc, 5)
    m = mod.Motor("e.engine")
    iguales = True
    for k in range(50):
        x = falso_imagen.tensor(110.0, 2.5, k)[None]
        y = m(x)
        iguales = iguales and np.array_equal(y, Motor("e")(x))
    check("el motor envuelto devuelve lo mismo", iguales)
    check("mide 1 de cada 5 cuadros", acc.n == 10 and acc.llamadas == 50, "n {} llamadas {}".format(acc.n, acc.llamadas))
    m(np.zeros((2, 2), dtype=np.float32))
    for _ in range(4):
        m(np.zeros((2, 2), dtype=np.float32))
    check("una medida mala no tumba al motor", acc.errores == 1 and acc.n == 10, acc.ultimo_error or "")
    acc.escribir()
    with open("/tmp/imagen-prueba.json") as f:
        d = json.load(f)
    check("vacía las cuentas a /dev/shm", d["n"] == 10 and sum(d["brillo"]) == 10 and len(d["nitidez"]) == 16)
    check("engine y cerrar pasan al de abajo", m.engine == "e.engine" and m.cerrar() == "cerrado")


def registro_ejemplo(datos, raiz):
    raiz_falsa.crear(raiz, "5W", 47.0)
    with open(os.environ["DOJO_BANDA_VIVO"], "w") as f:
        json.dump({"arranque": "a" * 32, "productos": 40, "ok": 36, "no": 2, "dudoso": 2, "guardados": 40, "perdidos_disco": 0}, f)
    with open(os.environ["DOJO_OTA_VIVO"], "w") as f:
        json.dump({"fps": 18.7}, f)
    acc = gancho.Acumulador(ruta=os.environ["DOJO_VIGIA_IMAGEN"])
    for k in range(30):
        acc.medir(falso_imagen.tensor(110.0, 2.55, k))
    acc.escribir()


def prueba_vigia():
    seccion("vigia")
    datos, raiz = "/datos/vigia", "/tmp/raiz"
    limpiar(datos)
    limpiar(raiz)
    registro_ejemplo(datos, raiz)
    buf = buf_mod.abrir(datos, banda="b1")
    reloj = Reloj()
    v = vigia.Vigia(vigia.Lector(raiz, datos, "/no-hay-modelos"), "b1", buf=buf, mono=reloj)
    guardados = []
    for i in range(61):                         # 61 s de reloj falso, un paso por segundo
        if i == 30:                             # la banda avanza y el gancho mide más
            with open(os.environ["DOJO_BANDA_VIVO"], "w") as f:
                json.dump({"arranque": "a" * 32, "productos": 60, "ok": 54, "no": 3, "dudoso": 3, "guardados": 60, "perdidos_disco": 0}, f)
            acc = gancho.Acumulador(ruta="/tmp/otro.json")
            with open(os.environ["DOJO_VIGIA_IMAGEN"]) as f:
                d = json.load(f)
            d["n"] += 8
            d["brillo"][6] += 8
            d["nitidez"][8] += 8
            with open(os.environ["DOJO_VIGIA_IMAGEN"], "w") as f:
                json.dump(d, f)
        res = v.paso(reloj.t)
        if res:
            guardados.append(res)
        reloj.t += 1.0
    check("un registro por ventana (60 s), 6 muestras", len(guardados) == 1 and v.seq == 1, json.dumps(guardados))
    fila = buf.db.execute("SELECT json FROM metricas").fetchone()
    r = json.loads(fila[0])
    print("registro " + fila[0][:400] + " …")
    print("bytes_por_registro {}".format(len(fila[0])))
    check("el registro es válido", not metricas.validar(r), "; ".join(metricas.validar(r)))
    check("cuentas de la ventana (diferencias)", r["banda_cuentas"]["productos"] == 20 and r["imagen"]["n"] == 8,
          "productos {} imagen.n {}".format(r["banda_cuentas"]["productos"], r["imagen"]["n"]))
    check("modo deducido de sysfs", r["modo"]["nombre"] == "5W" and r["modo"]["fuente"] == "sysfs", json.dumps(r["modo"]))
    check("lee las 6 zonas por nombre", "CPU-therm" in r["temp"] and r["temp"]["CPU-therm"][2] == 47.0 and len(r["temp"]) == 6)
    check("gpu en ratio y MHz", r["gpu"]["carga"][1] == 0.62 and r["gpu"]["tope_mhz"] == 640.0)
    check("boot_id del árbol", r["boot_id"] == open(raiz + "/proc/sys/kernel/random/boot_id").read().strip())
    # la banda se reinicia: sus cuentas bajan; el vigía cuenta desde 0, no negativo
    with open(os.environ["DOJO_BANDA_VIVO"], "w") as f:
        json.dump({"arranque": "b" * 32, "productos": 5, "ok": 5, "no": 0, "dudoso": 0, "guardados": 5, "perdidos_disco": 0}, f)
    for i in range(60):
        v.paso(reloj.t)
        reloj.t += 1.0
    r2 = json.loads(buf.db.execute("SELECT json FROM metricas ORDER BY n DESC LIMIT 1").fetchone()[0])
    check("reinicio de la banda = counter reset", r2["banda_cuentas"]["productos"] == 5, str(r2["banda_cuentas"]))
    check("user_version sigue en 1", buf.db.execute("PRAGMA user_version").fetchone()[0] == 1)
    buf.cerrar()
    b2 = buf_mod.abrir(datos, banda="b1")
    rv = b2.revisar()
    check("la estación 6 reabre su base con la tabla nueva (revisar)", rv["integrity_check"] == "ok" and rv["user_version"] == 1,
          "integrity_check {} · max_page_count {}".format(rv["integrity_check"], rv["max_page_count"]))
    b2.cerrar()


def prueba_escritura():
    seccion("escritura")
    datos, raiz = "/datos/escritura", "/tmp/raiz"
    limpiar(datos)
    buf = buf_mod.abrir(datos, banda="b1")
    t = metricas.Tabla(buf)
    v = vigia.Vigia(vigia.Lector(raiz, datos, "/no-hay-modelos"), "b1", buf=buf)
    regs = []
    for _ in range(50):
        v.muestras = [v.muestra() for _ in range(6)]
        regs.append(v.registro())
    for r in regs[:5]:
        t.guardar(r)
    w0, b0 = escritos(), 0
    for r in regs[5:]:
        b0 += t.guardar(r)["bytes"]
    w = escritos() - w0
    n = len(regs) - 5
    print("registros {} · json {:.0f} B/registro · escritos {:.0f} B/registro (/proc/self/io, WAL + synchronous=FULL)".format(n, b0 / n, w / n))
    print("al día (1,440 registros): {:.1f} MB escritos · eventos de la estación 6: {} MB".format(w / n * 1440 / 1e6, gancho.CASO.get("EVENTOS_MB_DIA_B6")))
    print("si se guardara cada muestra (8,640 al día): {:.1f} MB".format(w / n * 8640 / 1e6))
    check("un commit por registro, no por muestra", w / n < 3 * float(gancho.CASO.get("BYTES_COMMIT_B6", 18844)), "{:.0f} B".format(w / n))
    otra = sqlite3.connect(os.path.join(datos, "buffer.db"), isolation_level=None)

    class SinTope(object):
        db = otra
    try:
        metricas.Tabla(SinTope())
        check("se niega a escribir sin max_page_count", False)
    except RuntimeError as e:
        check("se niega a escribir sin max_page_count", True, str(e)[:80])
    otra.close()
    buf.cerrar()


def prueba_tope_propio():
    seccion("tope-propio")
    datos = "/datos/tope"
    limpiar(datos)
    os.environ["DOJO_VIGIA_METRICAS_MAX_MB"] = "0.05"
    buf = buf_mod.abrir(datos, banda="b1")
    t = metricas.Tabla(buf)
    v = vigia.Vigia(vigia.Lector("/tmp/raiz", datos, "/no-hay-modelos"), "b1", buf=buf)
    for _ in range(200):
        v.muestras = [v.muestra()]
        t.guardar(v.registro())
    c = t.contar()
    print(json.dumps(c, sort_keys=True))
    check("las métricas no pasan su tope", c["bytes"] <= c["tope_bytes"] and c["perdidas"] == 0)
    check("adelgaza sin enviar: 1 de cada 2 de las viejas", c["sacrificadas"]["sin_enviar"] > 0)
    del os.environ["DOJO_VIGIA_METRICAS_MAX_MB"]
    buf.cerrar()


def prueba_disco_lleno():
    seccion("disco-lleno")
    datos = "/chico/datos"
    if not os.path.isdir("/chico"):
        print("sin /chico (docker run --tmpfs /chico:size=32m): no se prueba")
        return
    limpiar(datos)
    c = caso(BUFFER_MAX_MB=6, DISCO_RESERVA_MB=1, RESERVA_ARCHIVO_MB=0.5, FOTOS_MAX_MB=1)   # el tope de buffer.db (6 MB) llega antes que el del tmpfs
    metricas.instalar_prioridad(buf_mod)
    buf = buf_mod.Buffer(datos, banda="b1", caso=c)
    buf.nuevo_arranque()
    os.environ["DOJO_VIGIA_METRICAS_MAX_MB"] = "100"   # sin tope propio: que el disco se llene de verdad
    t = metricas.Tabla(buf)
    v = vigia.Vigia(vigia.Lector("/tmp/raiz", datos, "/no-hay-modelos"), "b1", buf=buf)
    m = 0
    while m < 20000:                            # métricas hasta llenar buffer.db: al llenarse, se adelgazan solas (no se pierden)
        v.muestras = [v.muestra()]
        res = t.guardar(v.registro())
        m += 1
        if res["sacrificadas"] and res["sacrificadas"]["sin_enviar"]:
            break
    print("métricas guardadas hasta el lleno: {} · al llenarse adelgazó {} sin enviar · perdidas {}".format(
        m, res["sacrificadas"]["sin_enviar"], t.perdidas))
    check("con el disco lleno las métricas se adelgazan, no se pierden", res["guardado"] and t.perdidas == 0)
    antes = t.contar()["metricas"]
    guardados, perdidos, i = 0, 0, 0
    while perdidos == 0 and i < 15000:
        i += 1
        r = buf.guardar(ev_base(i), i)
        guardados += bool(r["guardado"])
        perdidos += not r["guardado"]
    pend = buf.db.execute("SELECT COUNT(*) FROM eventos WHERE enviado IS NULL").fetchone()[0]
    despues = t.contar()["metricas"]
    print("eventos guardados {} · sin enviar en la base {} · métricas {} → {} · perdido_disco {}".format(guardados, pend, antes, despues, perdidos))
    check("con el disco lleno caben eventos (se sacrificaron métricas)", guardados > 1000 and despues < antes)
    check("ningún evento sin enviar se borró", pend == guardados)
    del os.environ["DOJO_VIGIA_METRICAS_MAX_MB"]
    buf.cerrar()


def main():
    for p in (prueba_versiones, prueba_medidas, prueba_gancho, prueba_vigia, prueba_escritura, prueba_tope_propio, prueba_disco_lleno):
        try:
            p()
        except Exception as e:              # noqa: BLE001 — una prueba que truena cuenta como falla y siguen las demás
            import traceback
            traceback.print_exc(file=sys.stdout)
            check(p.__name__ + " sin excepción", False, "{}: {}".format(type(e).__name__, e))
    seccion("resultado")
    ok = sum(1 for _, b in RESULTADOS if b)
    print("ok {}/{}".format(ok, len(RESULTADOS)))
    sys.exit(0 if ok == len(RESULTADOS) else 1)


if __name__ == "__main__":
    main()
