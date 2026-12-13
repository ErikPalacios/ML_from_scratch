"""Paso 2: reentrenar con lo del campo. En la laptop (CUDA, dentro del contenedor de la estación 4: laptop/reentrenar.sh) o, como
ensayo corto, en tu Mac (MPS). Usa el kit de la estación 4 de «Tu GPU en casa» TAL CUAL (su construir, escalador, epoca, evaluar,
su preprocess y su exportar): este archivo no entrena distinto, solo junta los datos y mide antes y después.
    python laptop/reentrenar.py --a4 ~/dojo/entrenar --campo ~/dojo/entrenar/campo --salida ~/dojo/entrenar/reentreno
    ~/dojo-a4/.venv/bin/python laptop/reentrenar.py --a4 ~/dojo-a4 --campo ~/dojo-b7/campo --salida ~/dojo-b7/reentreno \
        --dispositivo mps --subconjunto 8 --epocas 1          # el ensayo de la Mac: minutos, NO el modelo del caso
Qué hace:
- parte de los pesos de la estación 4 (corridas/laptop-fp16/pesos.pt; en la Mac, corridas/mac/pesos.pt), cargados con
  torch.load(weights_only=True): ajuste fino (fine-tuning), no desde cero; el optimizador empieza de cero (pesos.pt no lo guarda).
- entrena con las fotos de train de la estación 4 (las 1,710: sin ellas el modelo olvida lo viejo, el olvido catastrófico) MÁS
  las de campo-train (pipeline/lazo.py). NUNCA con campo-test: con esas se mide.
- EPOCAS_REENTRENO épocas con LR_REENTRENO (más chica que la de la estación 4: se ajusta, no se reaprende) [supuesto los dos].
- mide el modelo de ANTES y el de DESPUÉS en la prueba fija (el test de la estación 4) y en campo-test.
- exporta el de después a ONNX con el exportar de la estación 4 (opset ≤ OPSET_MAX) y su paridad; guarda pesos.pt con un meta
  de tipos simples (PyTorch ≥ 2.6 abre pesos.pt con weights_only=True: números, textos, listas y diccionarios, nada más).
Deja en --salida: model.onnx, labels.json, preprocesado.json, paridad.json, export.json (el contrato de la estación 4), pesos.pt,
reentreno.json y reentreno.txt (la captura: «# reentreno | reentrenar.py v1»).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import shutil
import socket
import sys
import time
from datetime import datetime
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent            # el kit de esta estación (su caso.env)
VERSION = "reentrenar.py v1"


def caso_b7() -> dict:
    out = {}
    for l in (KIT / "caso.env").read_text().splitlines():
        l = l.split("#", 1)[0].strip()
        if "=" in l:
            k, v = l.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def filas_campo(campo: Path) -> list[dict]:
    """Las fotos del campo para ENTRENAR: solo campo-train (las de campo-test se usan para medir, nunca para entrenar)."""
    filas = list(csv.DictReader(open(campo / "manifest-campo.csv", encoding="utf-8")))
    return [{**f, "archivo": str(campo / f["ruta"])} for f in filas if f["parte"] == "campo-train"]


def filas_campo_test(campo: Path) -> list[dict]:
    filas = list(csv.DictReader(open(campo / "manifest-campo.csv", encoding="utf-8")))
    return [{**f, "archivo": str(campo / f["ruta"])} for f in filas if f["parte"] == "campo-test"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--a4", required=True, help="el kit de la estación 4 (pipeline/, mundo/, datos/ y corridas/)")
    ap.add_argument("--campo", required=True, help="la carpeta del campo: manifest-campo.csv y fotos/")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--pesos", help="los pesos de partida (si no: corridas/laptop-fp16/pesos.pt, o corridas/mac/pesos.pt)")
    ap.add_argument("--dispositivo")
    ap.add_argument("--precision", choices=["fp32", "fp16"])
    ap.add_argument("--subconjunto", type=int, help="N fotos por clase de la estación 4 (el ensayo de la Mac)")
    ap.add_argument("--epocas", type=int)
    ap.add_argument("--batch", type=int)
    a = ap.parse_args()
    a4 = Path(a.a4).expanduser().resolve()
    sys.path.insert(0, str(a4))                          # el kit de la estación 4 primero: su pipeline/ y su mundo/
    import torch
    import torchvision
    import numpy as np
    from pipeline.entrenar import Fotos, Orden, construir, epoca, escalador, evaluar, partes
    from pipeline.exportar import exportar, paridad, revisar
    from mundo.comun import MANIFEST, caso, dataset_dir, sha256_de
    from mundo.preprocess import aumentar, preprocess
    import random

    c4, c7 = caso(), caso_b7()
    labels = c4["CLASES_GRUESAS"]
    if labels != [x.strip() for x in c7["CLASES_GRUESAS"].split(",")]:
        sys.exit("✗ las clases de la estación 4 no son CLASES_GRUESAS de esta estación: otro contrato")
    disp = a.dispositivo or ("cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu")
    tipo = torch.device(disp).type
    prec = a.precision or ("fp16" if tipo == "cuda" else "fp32")
    epocas = a.epocas or int(c7["EPOCAS_REENTRENO"])
    lr = float(c7["LR_REENTRENO"])
    batch = a.batch or (c4["BATCH_FP16"] if prec == "fp16" else c4["BATCH_FP32"])
    pesos = Path(a.pesos) if a.pesos else next((p for p in (a4 / "corridas" / "laptop-fp16" / "pesos.pt", a4 / "corridas" / "mac" / "pesos.pt") if p.exists()), None)
    if not pesos or not pesos.exists():
        sys.exit("✗ no encuentro los pesos de la estación 4 (corridas/laptop-fp16/pesos.pt): --pesos")
    campo = Path(a.campo).expanduser().resolve()
    sal = Path(a.salida).expanduser().resolve()
    sal.mkdir(parents=True, exist_ok=True)
    out = [f"# reentreno | {VERSION} | {datetime.now().astimezone().isoformat(timespec='seconds')} | host {socket.gethostname()}", ""]

    class Mezcla(Fotos):
        """Las fotos de la estación 4 (ruta dentro del dataset) y las del campo (archivo): las mismas transformaciones."""

        def __getitem__(self, k):
            i, vuelta = k
            f = self.filas[i]
            data = Path(f["archivo"]).read_bytes() if f.get("archivo") else (self.raiz / "dataset" / f["ruta"]).read_bytes()
            x = aumentar(data, random.Random(f"{self.semilla}-{vuelta}-{i}")) if self.entrenar else preprocess(data)
            return torch.from_numpy(x), int(f["label"])

    ps = partes(a.subconjunto)
    raiz = dataset_dir(c4)
    entrenar_filas = ps["train"] + filas_campo(campo)
    medir = {"prueba": ps["test"], "campo_test": filas_campo_test(campo)}
    workers = int(c4["WORKERS"]) if tipo == "cuda" else 0
    carga = lambda filas, ent: torch.utils.data.DataLoader(  # noqa: E731
        Mezcla(filas, raiz, ent, c4["SEMILLA"]), batch_size=batch, sampler=Orden(len(filas), ent, c4["SEMILLA"]), num_workers=workers,
        pin_memory=tipo == "cuda")
    dtype = torch.float16
    ck = torch.load(pesos, map_location="cpu", weights_only=True)
    modelo = construir(len(labels), None)
    modelo.load_state_dict(ck["state_dict"])
    modelo = modelo.to(disp)
    out += ["### config", f"dispositivo={disp} precision={prec} batch={batch} epocas={epocas} lr={lr} subconjunto={a.subconjunto or 'no'}",
            f"pesos={pesos} sha256={sha256_de(pesos)}", f"fotos a4_train={len(ps['train'])} campo_train={len(entrenar_filas) - len(ps['train'])} "
            f"prueba={len(medir['prueba'])} campo_test={len(medir['campo_test'])}",
            f"versiones python={platform.python_version()} torch={torch.__version__} torchvision={torchvision.__version__}"]
    print("\n".join(out[2:]), flush=True)

    def medir_todo():
        r = {}
        for k, filas in medir.items():
            e = evaluar(modelo, carga(filas, False), prec, disp, len(labels), dtype)
            r[k] = {"exactitud": round(float(e["exactitud"]), 4), "fotos": int(sum(t for _, t in e["por_clase"])),
                    "por_clase": {labels[i]: [int(x), int(t)] for i, (x, t) in enumerate(e["por_clase"])}}
        return r

    t0 = time.perf_counter()
    antes = medir_todo()
    out += ["### antes", f"prueba={antes['prueba']['exactitud']:.4f} campo_test={antes['campo_test']['exactitud']:.4f}"]
    print(out[-1], flush=True)
    opt = torch.optim.AdamW(modelo.parameters(), lr=lr)
    esc = escalador(prec, tipo)
    cargar_e = carga(entrenar_filas, True)
    out += ["### epocas", "epoca,perdida,fotos_s,segundos,pasos,saltados"]
    for n in range(1, epocas + 1):
        cargar_e.sampler.vuelta = n
        e = epoca(modelo, cargar_e, opt, esc, prec, 1, disp, dtype)
        out.append(f"{n},{e['perdida']:.4f},{e['fotos_s']:.1f},{e['segundos']:.1f},{e['pasos']},{e['saltados']}")
        print(out[-1], flush=True)
    despues = medir_todo()
    out += ["### despues", f"prueba={despues['prueba']['exactitud']:.4f} campo_test={despues['campo_test']['exactitud']:.4f}"]
    print(out[-1], flush=True)
    modelo = modelo.to("cpu").float().eval()
    meta = {"labels": list(labels), "modelo": str(c4["MODELO"]), "precision": prec, "batch": int(batch), "epocas": int(epocas), "lr": float(lr),
            "subconjunto": a.subconjunto, "dispositivo": disp, "padre_pesos_sha256": sha256_de(pesos), "torch": str(torch.__version__),
            "campo_train": len(entrenar_filas) - len(ps["train"]), "exactitud_prueba": float(despues["prueba"]["exactitud"]),
            "exactitud_campo_test": float(despues["campo_test"]["exactitud"])}
    torch.save({"state_dict": {k: v.detach().cpu() for k, v in modelo.state_dict().items()}, "meta": meta}, sal / "pesos.pt")
    onnx_ = sal / "model.onnx"
    exportar(modelo, onnx_, min(int(c4["OPSET"]), int(c7["OPSET_MAX"])), c4["EXPORTADOR"])
    rv = revisar(onnx_, int(c7["OPSET_MAX"]))
    fotos = [f for f in medir["prueba"]][:: max(1, len(medir["prueba"]) // 32)][:32]
    x = np.stack([preprocess((raiz / "dataset" / f["ruta"]).read_bytes()) for f in fotos])
    p = paridad(modelo, onnx_, x, c4["PARIDAD_DMAX"])
    (sal / "labels.json").write_text(json.dumps(labels, ensure_ascii=False) + "\n")
    shutil.copy(a4 / "modelo" / "preprocesado.json", sal / "preprocesado.json")
    (sal / "paridad.json").write_text(json.dumps({
        "nota": "PyTorch (FP32) contra ONNX Runtime con fotos de la prueba fija (el modelo reentrenado).",
        "fotos": [{"ruta": f["ruta"], "label": int(f["label"]), "top1": int(p["logits"][i].argmax()),
                   "logits": [round(float(v), 5) for v in p["logits"][i]]} for i, f in enumerate(fotos)]}, ensure_ascii=False) + "\n")
    padre_onnx = a4 / "modelo" / "model.onnx"
    exp = {"onnx_sha256": sha256_de(onnx_), "opset": rv["opset"], "exportador": c4["EXPORTADOR"], "entrada": rv["entrada"], "salida": rv["salida"],
           "labels_sha256": sha256_de(sal / "labels.json"), "pesos_sha256": sha256_de(sal / "pesos.pt"),
           "padre_onnx_sha256": sha256_de(padre_onnx) if padre_onnx.exists() else None, "paridad": {k: v for k, v in p.items() if k != "logits"},
           "reentreno": True}
    (sal / "export.json").write_text(json.dumps(exp, ensure_ascii=False, indent=2) + "\n")
    r = {"esquema": "borde/ota-reentreno v1", "antes": antes, "despues": despues, "dispositivo": disp, "precision": prec, "epocas": epocas, "lr": lr,
         "batch": int(batch), "subconjunto": a.subconjunto, "fotos": {"a4_train": len(ps["train"]), "campo_train": len(entrenar_filas) - len(ps["train"]),
         "prueba": len(medir["prueba"]), "campo_test": len(medir["campo_test"])}, "onnx_sha256": exp["onnx_sha256"],
         "padre_onnx_sha256": exp["padre_onnx_sha256"], "opset": rv["opset"], "paridad_ok": bool(p["ok"]),
         "minutos": round((time.perf_counter() - t0) / 60, 2), "host": socket.gethostname(), "versiones": {"torch": str(torch.__version__)}}
    (sal / "reentreno.json").write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n")
    out += ["### export", f"onnx_sha256={exp['onnx_sha256']} opset={rv['opset']} bytes={onnx_.stat().st_size} paridad_ok={p['ok']}",
            f"minutos={r['minutos']}", "### reentreno_json", json.dumps(r, ensure_ascii=False, sort_keys=True), "### fin"]
    (sal / "reentreno.txt").write_text("\n".join(out) + "\n")
    print("\n".join(out[-6:-2]))
    print(f"→ {sal}: model.onnx, labels.json, preprocesado.json, paridad.json, export.json, pesos.pt, reentreno.json y reentreno.txt")


if __name__ == "__main__":
    main()
