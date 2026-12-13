#!/usr/bin/env python3
"""Engines FALSOS para probar el orquestador de ranuras en la Mac (sin GPU, sin TensorRT). Python 3.6. No se toca.

Lo que se prueba con ellos es el ORQUESTADOR (copiar, verificar hashes, construir antes de cambiar, la sombra, promover, el
contador de arranques, regresar), nunca la exactitud ni la velocidad de un modelo: eso solo lo dice la Jetson.

    python3 falso.py paquete <carpeta> --comportamiento bueno --n 2 --padre m1-… --criterio criterio.json

- Un paquete falso tiene la forma de uno de verdad (model.onnx, labels.json, preprocesado.json, export.json, criterio.json,
  verificacion/, manifiesto.json con el sha256 de cada archivo) y además falso.json con su comportamiento. model.onnx NO es un
  ONNX: son unos bytes que dicen FALSO y su comportamiento (su sha256 sí es de verdad: el orquestador lo revisa igual).
- Un engine falso es un archivo «ENGINE-FALSO» + JSON (se puede verificar con sha256 y se puede corromper). construir() tarda
  DOJO_OTA_S_CONSTRUIR segundos (0.3 por omisión) y lo escribe de forma atómica, como la estación 5.
- MotorFalso(ruta, como): carga el engine; «cae-en-la-banda» truena al cargarse EN LA BANDA (no en la verificación): pasa en el
  contenedor de la OTA, sin cámara, y no carga en la banda (la historia: con la cámara y el límite de memoria, no cabe).
- En la banda (sombra.py con --falso) se reproduce la captura sintética de la estación 3 (la de la estación 6), y cada versión
  decide sobre ella según su comportamiento: qué fracción de productos le salen dudosos (dudosos; dudosos_activo ya promovida),
  en cuántos da otra clase que el campeón (desacuerdo) y cuánto tarda cada cuadro (ms_factor sobre los ms de la captura). Un
  mismo número al azar por producto para las dos versiones: los productos difíciles son difíciles para las dos (pares
  correlacionados, como dos modelos parecidos que ven el mismo cuadro).
"""
import argparse
import hashlib
import json
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
ENCABEZADO = b"ENGINE-FALSO\n"
COMPORTAMIENTOS = {
    "igual": {"dudosos": 0.08, "fps": 18.8, "ms_factor": 1.0},
    "bueno": {"dudosos": 0.05, "fps": 18.7, "ms_factor": 1.02},
    "lento": {"dudosos": 0.05, "fps": 12.4, "ms_factor": 1.9},
    "peor": {"dudosos": 0.14, "fps": 18.7, "ms_factor": 1.0},
    "distinto": {"dudosos": 0.05, "desacuerdo": 0.10, "fps": 18.7, "ms_factor": 1.0},
    "peor-en-campo": {"dudosos": 0.05, "dudosos_activo": 0.20, "fps": 18.7, "ms_factor": 1.02},
    "cae-en-la-banda": {"dudosos": 0.05, "fps": 18.7, "ms_factor": 1.0, "cae_en_la_banda": True},
    "verificacion-mala": {"dudosos": 0.05, "fps": 18.7, "ms_factor": 1.0, "logits_mal": 0.5},
}


def sintetica_base():
    """La captura de la estación 3 que reproduce la banda de la estación 6 (en la imagen, /opt/dojo/offline/sintetica/)."""
    for d in (os.environ.get("DOJO_OFFLINE", ""), "/opt/dojo/offline",
              os.path.join(AQUI, "..", "..", "mundo", "de-otras", "b6", "offline")):
        p = os.path.join(d, "sintetica", "correr-video-vic.txt")
        if d and os.path.exists(p):
            return p
    raise SystemExit("✗ no encuentro la captura sintética de la estación 6 (sintetica/correr-video-vic.txt)")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def leer_json(ruta, defecto=None):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def escribir(ruta, datos):
    d = os.path.dirname(ruta)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with open(ruta, "wb") as f:
        f.write(datos if isinstance(datos, bytes) else datos.encode("utf-8"))


def azar(n, sal="u"):
    """Un número en [0, 1) fijo para el producto n (el mismo para todas las versiones)."""
    return int(hashlib.sha256("{}|{}".format(sal, n).encode()).hexdigest()[:8], 16) / 2.0 ** 32


def logits_falsos(onnx_sha, i, n_clases=13, desvio=0.0):
    """Unos logits deterministas para el recorte i de la verificación: salen del sha256 del ONNX (el paquete los trae
    calculados; el engine falso los vuelve a calcular). desvio > 0 = un engine que no da lo mismo que el ONNX."""
    h = hashlib.sha256("{}|{}".format(onnx_sha, i).encode()).digest()
    return [round((h[k] - 128) / 16.0 + (desvio * 8 if k == i % n_clases else 0.0), 4) for k in range(n_clases)]


def paquete(salida, comportamiento, n, padre, criterio, clases):
    """Un paquete falso con la forma de uno de verdad, y su manifiesto (el de ranuras.py)."""
    if comportamiento not in COMPORTAMIENTOS:
        raise SystemExit("✗ comportamiento «{}»: hay {}".format(comportamiento, ", ".join(COMPORTAMIENTOS)))
    sys.path.insert(0, AQUI)
    import ranuras
    onnx = b"ONNX-FALSO\n" + json.dumps({"falso": True, "comportamiento": comportamiento, "n": n, "padre": padre},
                                        sort_keys=True).encode()
    onnx_sha = sha256_bytes(onnx)
    escribir(os.path.join(salida, "model.onnx"), onnx)
    escribir(os.path.join(salida, "labels.json"), json.dumps(clases, ensure_ascii=False) + "\n")
    escribir(os.path.join(salida, "preprocesado.json"), json.dumps({"falso": True, "lado": 224}) + "\n")
    escribir(os.path.join(salida, "export.json"), json.dumps({"falso": True, "opset": 13, "onnx_sha256": onnx_sha}) + "\n")
    escribir(os.path.join(salida, "falso.json"), json.dumps(dict(COMPORTAMIENTOS[comportamiento], comportamiento=comportamiento),
                                                            sort_keys=True) + "\n")
    with open(criterio, "rb") as f:
        escribir(os.path.join(salida, "criterio.json"), f.read())
    esperado = {"falso": True, "onnx_sha256": onnx_sha, "fotos": []}
    for i in range(int(ranuras.num("VERIF_N", 32))):
        l = logits_falsos(onnx_sha, i, len(clases))
        esperado["fotos"].append({"i": i, "logits": l, "top1": max(range(len(l)), key=lambda k: l[k])})
    escribir(os.path.join(salida, "verificacion", "esperado.json"), json.dumps(esperado) + "\n")
    return ranuras.hacer_manifiesto(salida, n, padre, {"falso": True, "gate": {"falso": True, "pasa": True}})


def construir(onnx, ruta, escribir_atomico):
    """El «engine» de un ONNX falso: tarda DOJO_OTA_S_CONSTRUIR s y se escribe de forma atómica (temporal, fsync, rename)."""
    with open(onnx, "rb") as f:
        datos = f.read()
    meta = leer_json(os.path.join(os.path.dirname(onnx), "falso.json"), {}) or dict(COMPORTAMIENTOS["igual"], comportamiento="igual")
    time.sleep(float(os.environ.get("DOJO_OTA_S_CONSTRUIR", "0.3")))
    escribir_atomico(ruta, ENCABEZADO + json.dumps(dict(meta, onnx_sha256=sha256_bytes(datos)), sort_keys=True).encode())


class MotorFalso(object):
    """Un engine falso cargado. como: «banda» (en el proceso de la banda) o «verificacion» (en el contenedor de la OTA)."""

    def __init__(self, ruta, como="banda"):
        with open(ruta, "rb") as f:
            datos = f.read()
        if not datos.startswith(ENCABEZADO):
            raise RuntimeError("TensorRT no pudo deserializar {} (falso: no empieza con ENGINE-FALSO)".format(ruta))
        try:
            self.meta = json.loads(datos[len(ENCABEZADO):].decode("utf-8"))
        except ValueError:
            raise RuntimeError("TensorRT no pudo deserializar {} (falso: JSON roto)".format(ruta))
        if self.meta.get("cae_en_la_banda") and como == "banda":
            raise RuntimeError("no se pudo cargar {} en la banda: out of memory (falso: «cae-en-la-banda»)".format(ruta))
        self.ruta, self.como = ruta, como
        self.comportamiento = self.meta.get("comportamiento", "igual")
        self.fps = float(self.meta.get("fps", 18.8))
        self.ms_factor = float(self.meta.get("ms_factor", 1.0))

    def logits(self, i, n_clases=13):
        return logits_falsos(self.meta.get("onnx_sha256"), i, n_clases, float(self.meta.get("logits_mal", 0.0)))

    def dudoso(self, n, activo):
        """¿Al producto n esta versión lo deja dudoso? activo: ya promovida (dudosos_activo, si lo tiene)."""
        tasa = self.meta.get("dudosos_activo", self.meta.get("dudosos", 0.0)) if activo else self.meta.get("dudosos", 0.0)
        return azar(n) < float(tasa)

    def desacuerda(self, n):
        return azar(n, "d") < float(self.meta.get("desacuerdo", 0.0))


def verificar(ruta, verif_dir, tol, top1_min):
    """La prueba de humo con un engine falso: sus logits contra los que trae el paquete."""
    m = MotorFalso(ruta, "verificacion")
    esp = leer_json(os.path.join(verif_dir, "esperado.json"), {}) or {}
    fotos = esp.get("fotos", [])
    dmax, iguales = 0.0, 0
    for j, f in enumerate(fotos):
        if "i" in f:
            l = m.logits(f["i"], len(f["logits"]))
        else:
            # un paquete DE VERDAD (pipeline/paquete.py: sin falso.json) con un engine falso: se finge un engine FP16 que da
            # los logits del ONNX con un error chico y determinista (± 0.01), como uno sano. Solo las pruebas de la Mac.
            l = [v + 0.01 * ((j + k) % 3 - 1) for k, v in enumerate(f["logits"])]
        dmax = max(dmax, max(abs(a - b) for a, b in zip(l, f["logits"])))
        iguales += max(range(len(l)), key=lambda k: l[k]) == f["top1"]
    return {"n": len(fotos), "top1_iguales": iguales, "dmax": round(dmax, 4),
            "ok": bool(fotos) and dmax <= tol and iguales >= min(top1_min, len(fotos)), "falso": True}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("paquete")
    p.add_argument("salida")
    p.add_argument("--comportamiento", default="bueno")
    p.add_argument("--n", type=int, default=2)
    p.add_argument("--padre", default=None)
    p.add_argument("--criterio", required=True)
    a = ap.parse_args()
    if a.cmd != "paquete":
        ap.print_help()
        sys.exit(2)
    sys.path.insert(0, AQUI)
    import ranuras
    m = paquete(a.salida, a.comportamiento, a.n, a.padre, a.criterio, ranuras.clases())
    print("paquete falso {} · {} · {} archivos".format(m["version"], a.comportamiento, len(m["archivos"])))


if __name__ == "__main__":
    main()
