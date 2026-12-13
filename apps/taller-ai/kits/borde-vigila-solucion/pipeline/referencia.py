#!/usr/bin/env python3
"""Paso 4 · La referencia: ¿contra QUÉ se compara lo que ve la banda?

    python3 pipeline/referencia.py                                   # entrenamiento = mundo/referencia-a4.json; campo = los datos
    ~/dojo-a4/.venv/bin/python pipeline/referencia.py --a4 ~/dojo-a4 # el entrenamiento medido de nuevo con TU estación 4
    → referencia.json

Dos referencias, porque no son la misma pregunta:
  entrenamiento  las fotos con las que se entrenó el modelo (estación 4 de «Tu GPU en casa»: Grocery Store Dataset, fotos de
                 celular en tiendas). Brillo y nitidez de las de entrenamiento, y la confianza, las clases y la tasa de dudosos
                 del modelo en las de prueba. Solo INFORMA («distancia al entrenamiento»): la cámara de la banda no es un
                 celular, así que contra esto casi seguro sale «cambió» desde el primer minuto.
  campo          lo que vio la banda las primeras REF_CAMPO_H horas después de instalar (o de cambiar de ranura), con al menos
                 REF_CAMPO_MIN_N productos. Contra ESTA comparan las alertas: «hoy contra los primeros días», no «la banda
                 contra internet».
Las medidas de las fotos se sacan con imagen/vigila/medidas.py, EL MISMO archivo que corre en la Jetson, sobre el tensor que
da mundo/de-otras/camara/preprocess.py (el mismo preprocesado): si un lado mide distinto, el PSI compara peras con manzanas.
referencia.json guarda el sha256 de medidas.py y de preprocess.py.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
sys.path.insert(0, str(RAIZ / "imagen" / "vigila"))
sys.path.insert(0, str(RAIZ / "mundo" / "de-otras" / "camara"))
from mundo.comun import REF_A4, REFERENCIA, VIGILA, DE_OTRAS, bordes, caso, cargar, clases, datos_por_omision, escribir_json, huella_datos, iso, leer_json, sha256_de  # noqa: E402
import hora  # noqa: E402
import medidas  # noqa: E402

VERSION = "referencia v1"


# ---------------------------------------------------------------- lo tuyo
def medir_foto(datos: bytes) -> tuple[float, float]:
    """Los bytes de una foto (JPEG) → (brillo, nitidez), EXACTAMENTE como en la Jetson: el preprocesado de la cámara
    (preprocess.preprocess: RGB, 256, centro de 224, normalización de ImageNet) y luego medidas.medir sobre ese tensor."""
    import preprocess
    return medidas.medir(preprocess.preprocess(datos))


def referencia_campo(metricas: list[dict], eventos: list[dict], c: dict) -> dict | None:
    """metricas y eventos YA con hora_real (hora.con_hora). → la referencia de campo o None si no alcanza.
    Desde: la primera hora_real de la ranura que está activa al final (ota.version del último registro; si nunca cambió, la
    primera de todas). Hasta: desde + REF_CAMPO_H horas. En ese rango, sumar:
      de los registros: imagen.brillo e imagen.nitidez (cuentas, bin por bin);
      de los eventos: productos, dudosos (drift.es_dudoso), confianza (10 bins de CONF_BORDES) y clases (top1).
    Con menos de REF_CAMPO_MIN_N productos → None (todavía no hay referencia de campo: no se alerta).
    → {"desde", "hasta" (ISO), "n_productos", "dudosos", "tasa_dudosos", "brillo", "nitidez", "confianza", "clases", "version"}"""
    import drift
    if not metricas:
        return None
    version = metricas[-1]["ota"].get("version")
    t0 = min(m["hora_real"] for m in metricas if m["ota"].get("version") == version)
    t1 = t0 + float(c["REF_CAMPO_H"]) * 3600
    v = drift.juntar(metricas, eventos, c, t0, t1)
    if v["productos"] < int(c["REF_CAMPO_MIN_N"]):
        return None
    cls = {k: 0 for k in clases()}
    for e in eventos:
        if t0 <= e["hora_real"] < t1:
            cls[e["top1"]] = cls.get(e["top1"], 0) + 1
    return {"desde": iso(t0), "hasta": iso(t1), "n_productos": v["productos"], "dudosos": v["dudosos"],
            "tasa_dudosos": v["dudosos"] / v["productos"], "brillo": v["brillo"], "nitidez": v["nitidez"],
            "confianza": v["confianza"], "clases": cls, "version": version}


# ---------------------------------------------------------------- plomería (dada)
def entrenamiento_a4(a4: Path, c: dict) -> dict:
    """Mide la estación 4: brillo y nitidez de TODAS las fotos de entrenamiento; confianza, clases y dudosos del modelo
    (modelo/model.onnx, con onnxruntime en la CPU) en las de prueba. Pide numpy, Pillow y onnxruntime (el .venv de la
    estación 4)."""
    import numpy as np
    import onnxruntime as ort
    manifest = a4 / "datos" / "manifest.csv"
    base = next((a4 / "datos").glob("GroceryStoreDataset-*")) / "dataset"
    filas = list(csv.DictReader(open(manifest, newline="")))
    hb, hn = medidas.Histograma(bordes("BRILLO_BORDES")), medidas.Histograma(bordes("NITIDEZ_BORDES"))
    for f in filas:
        if f["parte"] == "train":
            b, n = medir_foto((base / f["ruta"]).read_bytes())
            hb.sumar(b)
            hn.sumar(n)
    import preprocess
    labels = json.loads((a4 / "modelo" / "labels.json").read_text())
    sesion = ort.InferenceSession(str(a4 / "modelo" / "model.onnx"), providers=["CPUExecutionProvider"])
    entrada = sesion.get_inputs()[0].name
    bc = bordes("CONF_BORDES")
    conf, cls, dud, n_prueba, aciertos = [0] * (len(bc) - 1), {k: 0 for k in labels}, 0, 0, 0
    prueba = [f for f in filas if f["parte"] == "test"]
    for i in range(0, len(prueba), 32):
        lote = prueba[i:i + 32]
        x = np.stack([preprocess.preprocess((base / f["ruta"]).read_bytes()) for f in lote])
        logits = sesion.run(None, {entrada: x})[0]
        p = np.exp(logits - logits.max(axis=1, keepdims=True))
        p /= p.sum(axis=1, keepdims=True)
        for f, fila in zip(lote, p):
            k = int(fila.argmax())
            c1 = float(fila[k])
            conf[medidas.bin_de(bc, c1)] += 1
            cls[labels[k]] += 1
            dud += c1 < float(c["UMBRAL_DUDA"])
            aciertos += labels[k] == f["clase"]
            n_prueba += 1
    return {"fuente": "estación 4 (las fotos de entrenamiento y prueba del Grocery Store Dataset)",
            "n_fotos": hb.n(), "brillo": hb.cuentas, "nitidez": hn.cuentas, "n_prueba": n_prueba, "confianza": conf,
            "clases": cls, "dudosos": dud, "tasa_dudosos": dud / n_prueba, "exactitud_prueba": aciertos / n_prueba,
            "manifest_sha256": sha256_de(manifest), "onnx_sha256": sha256_de(a4 / "modelo" / "model.onnx")}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a4", type=Path, help="la carpeta de la estación 4 (corre con su .venv: numpy, Pillow, onnxruntime)")
    a = ap.parse_args()
    c = caso()
    if a.a4:
        ent = entrenamiento_a4(a.a4.expanduser(), c)
        ent["donde"] = "medido ahora en tu Mac con --a4"
    else:
        ent = leer_json(REF_A4)
        if not ent:
            print(f"✗ falta {REF_A4.relative_to(RAIZ)} (viene con el kit) y no pasaste --a4")
            return 1
    datos = datos_por_omision()
    met, evs = hora.con_hora(*cargar(datos))
    campo = referencia_campo(met, evs, c)
    salida = {"version": VERSION, "medidas_sha256": sha256_de(VIGILA / "medidas.py"),
              "preprocess_sha256": sha256_de(DE_OTRAS / "camara" / "preprocess.py"), "huella_datos": huella_datos(datos),
              "brillo_bordes": bordes("BRILLO_BORDES"), "nitidez_bordes": bordes("NITIDEZ_BORDES"), "conf_bordes": bordes("CONF_BORDES"),
              "entrenamiento": ent, "campo": campo}
    import hashlib
    salida["sha256"] = hashlib.sha256(json.dumps({"e": ent, "c": campo}, sort_keys=True).encode()).hexdigest()
    escribir_json(REFERENCIA, salida)
    print("### referencia")
    print(f"entrenamiento {ent['n_fotos']} fotos · brillo n {sum(ent['brillo'])} · prueba {ent['n_prueba']} · tasa_dudosos "
          f"{ent['tasa_dudosos']:.3f} · {ent.get('donde', 'mundo/referencia-a4.json')}")
    if campo:
        print(f"campo {campo['desde']} → {campo['hasta']} · {campo['n_productos']} productos · tasa_dudosos {campo['tasa_dudosos']:.3f} "
              f"· cuadros medidos {sum(campo['brillo'])}")
        import drift
        for m in ("brillo", "nitidez", "confianza"):
            try:
                print(f"distancia_al_entrenamiento {m} PSI {drift.psi(ent[m], campo[m], float(c['PSI_EPS'])):.3f}")
            except NotImplementedError:      # drift.psi es del paso 5: hasta entonces, solo la referencia
                print(f"distancia_al_entrenamiento {m}: después del paso 5 (drift.psi)")
    else:
        print(f"campo: todavía no (menos de {c['REF_CAMPO_MIN_N']} productos en las primeras {c['REF_CAMPO_H']} h)")
    print(f"medidas.py {salida['medidas_sha256'][:12]} · preprocess.py {salida['preprocess_sha256'][:12]}")
    print(f"→ {REFERENCIA.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
