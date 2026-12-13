"""Paso 3: el gate del reentreno y el paquete que viaja a la Jetson. En tu Mac, con el Python de la estación 4 (numpy, Pillow y
onnxruntime: ~/dojo-a4/.venv/bin/python):
    ~/dojo-a4/.venv/bin/python pipeline/paquete.py --reentreno ~/dojo-b7/reentreno          # gate → ~/dojo-b7/paquete/<version>/
    ~/dojo-a4/.venv/bin/python pipeline/paquete.py --reentreno DIR --n 3 --padre m2-…        # el siguiente modelo de la cadena

Contrato (lo que escribes: gate y manifiesto; lo demás viene hecho):
- gate(r, caso) → {"pasa": bool, "razones": [textos], "caida_prueba_pt": x, "mejora_campo_pt": y, "ee_campo_pt": z}. r es
  reentreno.json (antes y después, en la prueba fija y en campo-test, como fracciones 0–1). Pasa si el modelo nuevo NO cae en
  la prueba fija más de CAIDA_PRUEBA_MAX puntos (lo viejo no se olvida) Y mejora en campo-test al menos MEJORA_CAMPO_MIN puntos
  (lo nuevo sí se aprendió). ee_campo_pt: el error estándar de la exactitud de campo-test, 100·√(p(1−p)/n), solo para decirlo.
- manifiesto(carpeta, n, padre) → el dict de manifiesto.json (y lo escribe): esquema «borde/ota-paquete v1», el sha256 de CADA
  archivo de la carpeta (rutas relativas, con «/»; menos el propio manifiesto.json), version = f"m{n}-{sha256 del ONNX[:12]}",
  n, padre, onnx_sha256, labels_sha256, criterio_sha256, opset (de export.json) y creado. La Jetson revisa cada sha256 al
  instalar y otra vez después de copiar: un archivo que no cuadra no se instala (eso es lo que hace al paquete confiable;
  firmarlo, para saber QUIÉN lo hizo, es lo que cambia en una flota: README).
Lo que viaja: model.onnx, labels.json, preprocesado.json, paridad.json, export.json (el contrato de la estación 4),
criterio.json (fijado ANTES de la sombra), reentreno.json y verificacion/ (32 recortes de 224 en uint8, ≈ 4.8 MB, y los logits
que dio ONNX Runtime con ellos: la Jetson compara su engine contra eso). NO viajan pesos.pt ni las fotos del campo.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CAMPO, CRITERIO, DE_OTRAS, PAQUETE, PAQUETES, caso, clases, escribir_json, sha256_de  # noqa: E402

ESQUEMA = "borde/ota-paquete v1"
DEL_A4 = ("model.onnx", "labels.json", "preprocesado.json", "paridad.json", "export.json")


# ---------------------------------------------------------------- lo que escribes
def gate(r: dict, c: dict) -> dict:
    antes, despues = r["antes"], r["despues"]
    caida = round(100 * (antes["prueba"]["exactitud"] - despues["prueba"]["exactitud"]), 2)
    mejora = round(100 * (despues["campo_test"]["exactitud"] - antes["campo_test"]["exactitud"]), 2)
    p, n = despues["campo_test"]["exactitud"], max(1, despues["campo_test"]["fotos"])
    ee = round(100 * math.sqrt(p * (1 - p) / n), 2)
    razones = []
    if caida > float(c["CAIDA_PRUEBA_MAX"]):
        razones.append(f"en la prueba fija cae {caida} pt (máximo {c['CAIDA_PRUEBA_MAX']}): olvidó lo viejo")
    if mejora < float(c["MEJORA_CAMPO_MIN"]):
        razones.append(f"en campo-test mejora {mejora} pt (mínimo {c['MEJORA_CAMPO_MIN']}): no aprendió lo nuevo")
    return {"pasa": not razones, "razones": razones, "caida_prueba_pt": caida, "mejora_campo_pt": mejora, "ee_campo_pt": ee}


def manifiesto(carpeta: Path, n: int, padre: str) -> dict:
    archivos = {}
    for p in sorted(carpeta.rglob("*")):
        rel = p.relative_to(carpeta).as_posix()
        if p.is_file() and rel != "manifiesto.json":
            archivos[rel] = sha256_de(p)
    onnx = archivos["model.onnx"]
    exp = json.loads((carpeta / "export.json").read_text())
    m = {"esquema": ESQUEMA, "version": f"m{n}-{onnx[:12]}", "n": n, "padre": padre, "onnx_sha256": onnx,
         "labels_sha256": archivos.get("labels.json"), "criterio_sha256": archivos.get("criterio.json"), "opset": exp.get("opset"),
         "archivos": archivos, "creado": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    (carpeta / "manifiesto.json").write_text(json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return m


# ---------------------------------------------------------------- plomería (dada)
def receta():
    """El preprocesado de la Jetson (copia byte a byte de la estación 5: mundo/de-otras/camara/preprocess.py)."""
    spec = importlib.util.spec_from_file_location("preprocess_camara", DE_OTRAS / "camara" / "preprocess.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def fotos_verificacion(campo: Path, n: int) -> list[Path]:
    """n fotos del campo (primero las de campo-test, por id): las que la banda de verdad ve. Siempre las mismas."""
    import csv
    filas = list(csv.DictReader(open(campo / "manifest-campo.csv", encoding="utf-8")))
    filas.sort(key=lambda f: (f["parte"] != "campo-test", f["id"]))
    return [campo / f["ruta"] for f in filas[:n]]


def verificacion(dst: Path, onnx: Path, fotos: list[Path]) -> dict:
    import numpy as np
    import onnxruntime as ort
    pre = receta()
    recortes = np.stack([np.asarray(pre.resize_center_crop(pre.decode(p.read_bytes())), dtype=np.uint8) for p in fotos])
    x = np.stack([pre.to_chw_normalized(r) for r in recortes]).astype(np.float32)
    s = ort.InferenceSession(str(onnx), providers=["CPUExecutionProvider"])
    nombre = s.get_inputs()[0].name
    logits = np.concatenate([s.run(None, {nombre: x[i:i + 1]})[0] for i in range(len(x))])
    (dst / "verificacion").mkdir(parents=True, exist_ok=True)
    np.save(dst / "verificacion" / "recortes.npy", recortes)
    esp = {"nota": "Los logits que dio ONNX Runtime (FP32) con estos recortes (uint8 [N, 224, 224, 3], RGB), normalizados con la receta "
                   "de la Jetson. La Jetson corre su engine FP16 con los mismos recortes y compara (TOL_FP16, TOP1_VERIF_MIN).",
           "fotos": [{"foto": p.name, "top1": int(l.argmax()), "logits": [round(float(v), 5) for v in l]} for p, l in zip(fotos, logits)]}
    (dst / "verificacion" / "esperado.json").write_text(json.dumps(esp, ensure_ascii=False) + "\n")
    return {"fotos": len(fotos), "bytes": (dst / "verificacion" / "recortes.npy").stat().st_size}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reentreno", required=True, help="la carpeta que dejó laptop/reentrenar.py (traída a la Mac)")
    ap.add_argument("--campo", default=str(CAMPO))
    ap.add_argument("--n", type=int, default=2, help="el número del modelo en la cadena (m1 = el de la estación 4)")
    ap.add_argument("--padre", help="la versión del modelo que corre hoy (si no: m1-<sha12 del ONNX de la estación 4>)")
    ap.add_argument("--salida", default=str(PAQUETES))
    a = ap.parse_args()
    c = caso()
    src = Path(a.reentreno).expanduser()
    r = json.loads((src / "reentreno.json").read_text())
    g = gate(r, c)
    padre = a.padre or (f"m1-{r['padre_onnx_sha256'][:12]}" if r.get("padre_onnx_sha256") else "m1")
    datos = {"esquema": "borde/ota-paquete-gate v1", "reentreno": str(src), "gate": g, "padre": padre, "n": a.n,
             "subconjunto": r.get("subconjunto"), "dispositivo": r.get("dispositivo")}
    print(f"[gate] prueba fija {100 * r['antes']['prueba']['exactitud']:.1f} → {100 * r['despues']['prueba']['exactitud']:.1f} % "
          f"(cae {g['caida_prueba_pt']} pt, máx {c['CAIDA_PRUEBA_MAX']}) · campo-test {100 * r['antes']['campo_test']['exactitud']:.1f} → "
          f"{100 * r['despues']['campo_test']['exactitud']:.1f} % (mejora {g['mejora_campo_pt']} pt ± {g['ee_campo_pt']}, mín {c['MEJORA_CAMPO_MIN']})")
    if not g["pasa"]:
        escribir_json(PAQUETE, datos)
        for x in g["razones"]:
            print("✗", x)
        sys.exit(1)
    if json.loads((src / "labels.json").read_text()) != clases():
        sys.exit("✗ labels.json del reentreno no son CLASES_GRUESAS en su orden: otro contrato")
    tmp = Path(a.salida).expanduser() / f".armando-{os.getpid()}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for f in DEL_A4:
        shutil.copy2(src / f, tmp / f)
    shutil.copy2(CRITERIO, tmp / "criterio.json")
    shutil.copy2(src / "reentreno.json", tmp / "reentreno.json")
    v = verificacion(tmp, tmp / "model.onnx", fotos_verificacion(Path(a.campo).expanduser(), int(c["VERIF_N"])))
    m = manifiesto(tmp, a.n, padre)
    dst = Path(a.salida).expanduser() / m["version"]
    if dst.exists():
        shutil.rmtree(dst)
    tmp.rename(dst)
    total = sum(p.stat().st_size for p in dst.rglob("*") if p.is_file())
    datos.update({"version": m["version"], "carpeta": str(dst), "bytes": total, "archivos": len(m["archivos"]) + 1, "verificacion": v,
                  "onnx_sha256": m["onnx_sha256"], "criterio_sha256": m["criterio_sha256"]})
    escribir_json(PAQUETE, datos)
    print(f"✓ pasa el gate · paquete {m['version']} (padre {padre}) en {dst}: {len(m['archivos']) + 1} archivos, {total / 1e6:.1f} MB "
          f"(verificacion/: {v['fotos']} recortes, {v['bytes'] / 1e6:.1f} MB)")
    print(f"  siguiente: bash mac/llevar.sh --paquete {dst}")


if __name__ == "__main__":
    main()
