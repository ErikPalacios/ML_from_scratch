#!/usr/bin/env python3
"""La banda de la estación 6 con un segundo engine en la sombra (estación 7 de «IA en el borde»). Python 3.6. No se toca.

servicio_ota.py lo corre como hijo, con las opciones de banda.py (estación 6) más las suyas:

    sombra.py [opciones de banda.py] --engine <campeón> [--candidato <engine> --sombra-csv <ruta> --sombra-ms-csv <ruta>]

- Sin --candidato es la banda de siempre (banda.py, sin tocarlo) y además escribe /dev/shm/dojo-ota.json (los FPS de la banda),
  que lee la vigilancia.
- Con --candidato carga el segundo engine EN EL MISMO PROCESO (comparte el contexto de CUDA y cuDNN/cuBLAS con el campeón:
  en otro proceso los pagaría otra vez, y la Nano no tiene MPS). El candidato corre en 1 de cada SOMBRA_CADA cuadros, en
  serie después del campeón (TensorRT: un contexto por hilo), y NUNCA decide: el evento, la foto y el veredicto de la banda
  son del campeón. Por producto escribe una fila (lo que dijeron los dos) en sombra-<version>.csv y por cuadro con sombra los
  ms crudos de los dos en sombra-<version>-ms.csv (el p99 se saca de ahí), con flush cada SOMBRA_FLUSH filas. Si el
  candidato truena CAIDAS_APAGAR veces, se apaga (la banda sigue) y las caídas quedan en el CSV.
- Antes de cargar el segundo engine revisa la memoria libre (MemAvailable ≥ SOMBRA_FACTOR × el engine + MARGEN_MB); si no
  alcanza, la sombra no arranca y lo dice (la banda sigue).
- Con DOJO_OTA_FALSO=1 (la Mac): engines falsos (falso.py) sobre la captura sintética de la estación 6 (--fuente sintetica).

Cómo se mete en banda.py sin tocarlo: banda.py hace «import motor» y «motor.Motor(engine)» dentro de camara(); aquí se importa
motor antes y se cambia motor.Motor por MotorDoble (los dos engines). Y se envuelve Banda.producto para escribir la fila.
"""
import argparse
import csv
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
OFFLINE = os.environ.get("DOJO_OFFLINE", "/opt/dojo/offline")
CAMARA = os.environ.get("DOJO_CAMARA", "/opt/dojo/camara")
OTA_VIVO = os.environ.get("DOJO_OTA_VIVO", "/dev/shm/dojo-ota.json")
COLUMNAS = ["n", "orden", "top1_campeon", "p_campeon", "veredicto_campeon", "top1_candidato", "p_candidato", "veredicto_candidato",
            "cuadros_sombra", "caidas", "fps"]
COLUMNAS_MS = ["t", "ms_campeon", "ms_candidato"]
sys.path.insert(0, AQUI)
import ranuras  # noqa: E402


def num(clave, defecto):
    return ranuras.num(clave, defecto)


class Escritor(object):
    """Las filas de la sombra a un CSV (se agrega: la sombra sigue después de un reinicio), con flush cada `cada` filas."""

    def __init__(self, ruta, columnas, cada):
        self.ruta, self.columnas, self.cada = ruta, columnas, max(1, int(cada))
        self.pendientes = []
        self.escritas = 0
        if ruta:
            d = os.path.dirname(ruta)
            if d:
                os.makedirs(d, exist_ok=True)
            if not os.path.exists(ruta) or os.path.getsize(ruta) == 0:
                with open(ruta, "w", newline="") as f:
                    csv.writer(f).writerow(columnas)

    def fila(self, valores):
        if not self.ruta:
            return
        self.pendientes.append([valores.get(c, "") for c in self.columnas])
        if len(self.pendientes) >= self.cada:
            self.flush()

    def flush(self):
        if not self.ruta or not self.pendientes:
            return
        with open(self.ruta, "a", newline="") as f:
            csv.writer(f).writerows(self.pendientes)
            f.flush()
        self.escritas += len(self.pendientes)
        self.pendientes = []


def vivo(datos):
    """/dev/shm/dojo-ota.json: lo que la vigilancia y estado.sh leen (memoria, no microSD)."""
    try:
        tmp = OTA_VIVO + ".tmp"
        with open(tmp, "w") as f:
            json.dump(datos, f, sort_keys=True)
        os.rename(tmp, OTA_VIVO)
    except OSError:
        pass


def voto(ultimos, ventana):
    """El voto de la estación 3 (captura.Voto): gana el más repetido de la ventana llena; empate o sin llenar → dudoso."""
    if len(ultimos) < ventana:
        return "dudoso"
    import collections
    c = collections.Counter(ultimos[-ventana:]).most_common()
    if len(c) > 1 and c[0][1] == c[1][1]:
        return "dudoso"
    return c[0][0]


class Sombra(object):
    """Lo común a la sombra de verdad y a la falsa: las cuentas, los CSV y la fila por producto."""

    def __init__(self, a, banda_mod):
        self.a, self.banda = a, banda_mod
        self.cada = max(1, int(num("SOMBRA_CADA", 3)))
        self.apagar = int(num("CAIDAS_APAGAR", 3))
        flush = num("SOMBRA_FLUSH", 50)
        self.filas = Escritor(a.sombra_csv if a.candidato else None, COLUMNAS, flush)
        self.ms = Escritor(a.sombra_ms_csv if a.candidato else None, COLUMNAS_MS, flush * 5)
        self.caidas = 0
        self.candidato_vivo = bool(a.candidato)
        self.t0 = time.monotonic()
        self.cuadros = 0
        self.pares = 0
        self.motivo_apagado = None

    def fps(self):
        return round(self.cuadros / max(time.monotonic() - self.t0, 1e-9), 2)

    def caida(self, ex):
        self.caidas += 1
        print("! el candidato tronó ({} de {}): {}".format(self.caidas, self.apagar, ex))
        sys.stdout.flush()
        if self.caidas >= self.apagar and self.candidato_vivo:
            self.candidato_vivo = False
            self.motivo_apagado = "{} caídas".format(self.caidas)
            print("! sombra apagada: el candidato se cayó {} veces; la banda sigue con el campeón".format(self.caidas))

    def escribir(self, n, orden, ev_c, ev_k, cuadros_sombra, fps):
        if not self.a.candidato:
            return
        self.pares += 1 if ev_k else 0
        self.filas.fila({"n": n, "orden": orden, "top1_campeon": ev_c["top1"], "p_campeon": ev_c["confianza"], "veredicto_campeon": ev_c["veredicto"],
                         "top1_candidato": ev_k["top1"] if ev_k else "-", "p_candidato": ev_k["confianza"] if ev_k else "-",
                         "veredicto_candidato": ev_k["veredicto"] if ev_k else "-", "cuadros_sombra": cuadros_sombra, "caidas": self.caidas,
                         "fps": fps})

    def latido(self, fps, extra=None):
        d = {"fps": fps, "sombra": bool(self.a.candidato), "candidato_vivo": self.candidato_vivo, "caidas": self.caidas,
             "pares": self.pares, "apagada": self.motivo_apagado, "t": round(time.time(), 1)}
        d.update(extra or {})
        vivo(d)

    def cerrar(self):
        self.filas.flush()
        self.ms.flush()


# ---------------------------------------------------------------- la de verdad: dos engines de TensorRT en el mismo proceso
def instalar_real(s, labels_ruta):
    sys.path.insert(0, CAMARA)
    import numpy as np
    import captura
    import gst
    import motor
    cfg = gst.leer_caso()
    umbral, ventana = float(cfg["UMBRAL_P"]), int(cfg["VOTO_VENTANA"])
    labels = motor.leer_json(labels_ruta)
    MotorOriginal = motor.Motor
    estado = {"cuadros": [], "ms": []}

    def softmax(z):
        e = np.exp(z - z.max())
        return e / e.sum()

    class MotorDoble(object):
        def __init__(self, ruta, lado=224, cuda=None):
            self.c = MotorOriginal(ruta, lado, cuda)
            self.k = None
            if s.a.candidato:
                libre = ranuras.memoria()[0]
                pide = int(num("SOMBRA_FACTOR", 2) * os.path.getsize(s.a.candidato) / 2 ** 20 + num("MARGEN_MB", 300))
                print("### sombra\ncandidato {}\nmemavailable_mb {}\npide_mb {}".format(s.a.candidato, libre, pide))
                if libre is not None and libre < pide:
                    s.candidato_vivo = False
                    s.motivo_apagado = "sin memoria: {} MiB libres, pide {}".format(libre, pide)
                    print("! sombra apagada: " + s.motivo_apagado)
                else:
                    try:
                        self.k = MotorOriginal(s.a.candidato, lado, self.c.cuda)     # el mismo contexto de CUDA
                    except Exception as ex:                                          # noqa: BLE001 (cualquier falla del candidato)
                        s.caida(ex)
                        s.caida("no carga")
                        s.caida("no carga")
                sys.stdout.flush()
            self.i = 0

        def __call__(self, x):
            t0 = time.monotonic()
            y = self.c(x)
            ms_c = (time.monotonic() - t0) * 1000
            s.cuadros += 1
            self.i += 1
            if self.k is not None and s.candidato_vivo and self.i % s.cada == 0:
                try:
                    t1 = time.monotonic()
                    yk = self.k(x)
                    ms_k = (time.monotonic() - t1) * 1000
                    pr = softmax(yk[0].astype(np.float64))
                    j = int(pr.argmax())
                    estado["cuadros"].append((labels[j], float(pr[j])))
                    s.ms.fila({"t": round(time.time(), 3), "ms_campeon": round(ms_c, 3), "ms_candidato": round(ms_k, 3)})
                except Exception as ex:                                              # noqa: BLE001
                    s.caida(ex)
            return y

        def describir(self):
            return self.c.describir()

        def cerrar(self):
            if self.k is not None:
                self.k.cerrar()
            self.c.cerrar()

    motor.Motor = MotorDoble

    def candidato_de(prod, base):
        cuadros, estado["cuadros"] = estado["cuadros"], []
        if not cuadros:
            return None, 0
        pk = s.banda.Producto(prod.n, prod.orden)
        ultimos = []
        for top1, p in cuadros:
            ultimos.append(captura.veredicto_cuadro(top1, p, prod.orden, umbral))
            pk.agregar(top1, p, voto(ultimos, ventana))
        return pk.evento(base), len(cuadros)

    return candidato_de


# ---------------------------------------------------------------- la falsa: la captura sintética, con engines falsos
def instalar_falso(s, a):
    import falso
    campeon = falso.MotorFalso(a.engine, "banda")            # «cae-en-la-banda» truena aquí: el proceso sale con error
    print("### motor\nfalso {} ({})".format(campeon.comportamiento, a.engine))
    cand = None
    if a.candidato:
        try:
            cand = falso.MotorFalso(a.candidato, "banda")
            print("### sombra\ncandidato falso {} ({})".format(cand.comportamiento, a.candidato))
        except RuntimeError as ex:
            for _ in range(s.apagar):
                s.caida(ex)
    sys.stdout.flush()
    filas = s.banda.leer_cuadros(a.desde)
    por_columna = any(f["producto"] not in ("0", "") for f in filas)
    grupos = []
    llaves = {}
    for f in filas:
        k = f["producto"] if por_columna else str(int(float(f["t"]) // float(ranuras.CASO.get("SEG_PRODUCTO", 1.5))))
        if por_columna and k == "0":
            continue
        if k not in llaves:
            llaves[k] = len(grupos)
            grupos.append([])
        grupos[llaves[k]].append(float(f.get("inf_ms") or 28.0))
    labels = ranuras.clases()
    arranque = {"id": None}

    def candidato_de(prod, base):
        llave = "{}-{}".format(arranque["id"], prod.n)
        ms = grupos[(prod.n - 1) % len(grupos)]
        s.cuadros += len(ms)
        original = [(t, p) for t, p in zip(prod.top1, prod.p)]
        if campeon.dudoso(llave, True):                       # el campeón también duda en algunos (su comportamiento)
            prod.firme, prod.p = None, [min(p, 0.55) for p in prod.p]
        if cand is None or not s.candidato_vivo:
            return None, 0
        pk = s.banda.Producto(prod.n, prod.orden)
        cuadros = original[::s.cada]
        for j, (t, p) in enumerate(cuadros):
            if cand.desacuerda(llave):
                t = labels[(labels.index(t) + 1) % len(labels)] if t in labels else t
            if cand.dudoso(llave, False):
                p = min(p, 0.55)
            pk.agregar(t, p, ("dudoso" if p < 0.6 else ("ok" if t == prod.orden else "no")) if j >= 4 else "dudoso")
        for m in ms[::s.cada]:
            s.ms.fila({"t": round(time.time(), 3), "ms_campeon": round(m * campeon.ms_factor, 3), "ms_candidato": round(m * cand.ms_factor, 3)})
        return pk.evento(base), len(cuadros)

    s.fps_falso = campeon.fps
    return candidato_de, arranque


def main():
    ranuras.salida_utf8()
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--candidato")
    ap.add_argument("--sombra-csv")
    ap.add_argument("--sombra-ms-csv")
    ap.add_argument("--engine")
    ap.add_argument("--labels", default="/opt/dojo/modelo/labels.json")
    ap.add_argument("--desde")
    a, resto = ap.parse_known_args()
    sys.path.insert(0, OFFLINE)
    import banda as banda_mod
    a.desde = a.desde or banda_mod.SINTETICA
    if a.candidato and not a.sombra_ms_csv and a.sombra_csv:
        a.sombra_ms_csv = a.sombra_csv[:-4] + "-ms.csv"
    s = Sombra(a, banda_mod)
    s.fps_falso = None
    arranque = {"id": None}
    if ranuras.falso():
        candidato_de, arranque = instalar_falso(s, a)
    else:
        candidato_de = instalar_real(s, a.labels)
    original = banda_mod.Banda.producto

    def producto(self, prod, base, hacer_foto):
        arranque["id"] = self.arranque
        ev_k, n_k = candidato_de(prod, base)
        ev_c = prod.evento(base)
        fps = s.fps_falso if s.fps_falso is not None else s.fps()
        s.escribir(prod.n, prod.orden, ev_c, ev_k, n_k, fps)
        r = original(self, prod, base, hacer_foto)
        s.latido(fps, {"productos": self.cuentas["productos"], "arranque": self.arranque})
        return r

    banda_mod.Banda.producto = producto
    sys.argv = [os.path.join(OFFLINE, "banda.py")] + resto + ["--engine", a.engine or "", "--labels", a.labels, "--desde", a.desde]
    try:
        banda_mod.main()
    finally:
        s.cerrar()
        if a.candidato:
            print("sombra filas={} cuadros_ms={} caidas={}".format(s.filas.escritas, s.ms.escritas, s.caidas))
            sys.stdout.flush()


if __name__ == "__main__":
    main()
