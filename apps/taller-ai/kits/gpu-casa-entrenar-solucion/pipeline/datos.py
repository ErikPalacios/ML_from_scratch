"""Pasos 1 y 2: del Grocery Store Dataset a las 13 clases del caso → datos/manifest.csv, datos/labels.json y datos/datos.json.

    python pipeline/datos.py              # con los índices de mundo/grocery/ y, si ya corriste datos/bajar.sh, las fotos
    python pipeline/datos.py --imprime    # lo mismo, sin escribir nada

Contrato (lo que escribes: leer_clases, leer_parte, elegir, contar y tamanos; lo demás viene hecho):
- leer_clases(csv) → {id grueso: nombre grueso}. classes.csv trae una fila por clase fina (81) con su clase gruesa; varias
  finas comparten gruesa. Si la cabecera no es la del dataset, ValueError.
- leer_parte(txt) → [(ruta, id fino, id grueso)], una por línea no vacía de train.txt, val.txt o test.txt («ruta, fino, grueso»).
- elegir(filas, gruesas, quiero) → [{ruta, clase, label}]: solo las fotos cuya clase gruesa está en `quiero` (CLASES_GRUESAS de
  caso.env), con label = su posición en `quiero` (Juice → 0, Yoghurt → 1…). ValueError si una clase de `quiero` no existe en
  `gruesas`, o si una ruta es de las iconic images (contiene «iconic»): esas fotos no son de los autores y no se usan.
- contar(manifest, quiero) → {parte: {clase: n}} con todas las clases de `quiero` en cada parte, aunque sean 0.
- tamanos(raiz, rutas) → {tamanos: {«348x348»: n, …}, lado_corto_min, faltan: [rutas que no están en el disco]}: abre cada foto
  con Pillow (solo la cabecera: Image.open no decodifica) y anota su tamaño. Una foto con el lado corto menor a LADO (224) se
  tendría que agrandar para el recorte, y el modelo vería pixeles inventados.
- El manifest (parte, ruta, clase, label) lo escribe main(), con las huellas de los índices; labels.json es `quiero`, en orden.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import DATOS_JSON, GROCERY, LABELS, MANIFEST, caso, dataset_dir, escribir_json, escribir_texto, sha256_de  # noqa: E402

CABECERA = ["Class Name (str)", "Class ID (int)", "Coarse Class Name (str)", "Coarse Class ID (int)", "Iconic Image Path (str)",
            "Product Description Path (str)"]
PARTES = ("train", "val", "test")


# ---------------------------------------------------------------- lo que escribes
def leer_clases(ruta: Path) -> dict[int, str]:
    with open(ruta, newline="") as f:
        filas = list(csv.reader(f))
    if [x.strip() for x in filas[0]] != CABECERA:
        raise ValueError(f"{ruta.name}: la cabecera no es la de classes.csv del Grocery Store Dataset: {filas[0]}")
    return {int(r[3]): r[2].strip() for r in filas[1:] if r}


def leer_parte(ruta: Path) -> list[tuple[str, int, int]]:
    out = []
    for linea in ruta.read_text().splitlines():
        if linea.strip():
            r, fino, grueso = (x.strip() for x in linea.split(","))
            out.append((r, int(fino), int(grueso)))
    return out


def elegir(filas: list[tuple[str, int, int]], gruesas: dict[int, str], quiero: list[str]) -> list[dict]:
    faltan = [q for q in quiero if q not in gruesas.values()]
    if faltan:
        raise ValueError(f"las clases {faltan} no existen en classes.csv (¿un typo en CLASES_GRUESAS?)")
    out = []
    for r, _, g in filas:
        if "iconic" in r.lower():
            raise ValueError(f"{r} es de las iconic images: los autores las bajaron de terceros y no se usan")
        if gruesas[g] in quiero:
            out.append({"ruta": r, "clase": gruesas[g], "label": quiero.index(gruesas[g])})
    return out


def contar(manifest: dict[str, list[dict]], quiero: list[str]) -> dict[str, dict[str, int]]:
    out = {p: {q: 0 for q in quiero} for p in manifest}
    for p, filas in manifest.items():
        for f in filas:
            out[p][f["clase"]] += 1
    return out


def tamanos(raiz: Path, rutas: list[str]) -> dict:
    cuenta: dict[str, int] = {}
    corto, faltan = None, []
    for r in rutas:
        p = raiz / "dataset" / r
        if not p.exists():
            faltan.append(r)
            continue
        with Image.open(p) as im:
            w, h = im.size
        cuenta[f"{w}x{h}"] = cuenta.get(f"{w}x{h}", 0) + 1
        corto = min(w, h) if corto is None else min(corto, w, h)
    return {"tamanos": dict(sorted(cuenta.items(), key=lambda kv: -kv[1])), "lado_corto_min": corto, "faltan": faltan}


# ---------------------------------------------------------------- lo que viene hecho
def todo(c: dict) -> dict:
    """Los índices de mundo/grocery/ → el manifest por parte, sus cuentas, y las fotos si ya están en datos/."""
    quiero = c["CLASES_GRUESAS"]
    gruesas = leer_clases(GROCERY / "classes.csv")
    manifest = {p: elegir(leer_parte(GROCERY / f"{p}.txt"), gruesas, quiero) for p in PARTES}
    raiz = dataset_dir(c)
    fotos = None
    if raiz.exists():
        for p in PARTES:   # los índices del kit tienen que ser los del dataset bajado (el mismo commit)
            if sha256_de(GROCERY / f"{p}.txt") != sha256_de(raiz / "dataset" / f"{p}.txt"):
                raise ValueError(f"mundo/grocery/{p}.txt no es el {p}.txt del dataset bajado: ¿otro commit?")
        fotos = tamanos(raiz, [f["ruta"] for p in PARTES for f in manifest[p]])
    return {"quiero": quiero, "gruesas": len(set(gruesas)), "manifest": manifest, "cuentas": contar(manifest, quiero), "fotos": fotos,
            "huellas": {f"{n}": sha256_de(GROCERY / n) for n in ("classes.csv", "train.txt", "val.txt", "test.txt")}}


def markdown(t: dict, c: dict) -> str:
    q, k = t["quiero"], t["cuentas"]
    out = [f"# Los datos del caso: {len(q)} clases gruesas del Grocery Store Dataset", "",
           f"classes.csv trae {t['gruesas']} clases gruesas; el caso usa {len(q)}. label = la posición en CLASES_GRUESAS.", "",
           "| label | clase | train | val | test | total |", "|---|---|---|---|---|---|"]
    for i, n in enumerate(q):
        out.append(f"| {i} | {n} | {k['train'][n]} | {k['val'][n]} | {k['test'][n]} | {sum(k[p][n] for p in PARTES)} |")
    tot = {p: sum(k[p].values()) for p in PARTES}
    out += [f"| | **total** | {tot['train']} | {tot['val']} | {tot['test']} | {sum(tot.values())} |", ""]
    vacias = [n for n in q if k["val"][n] == 0]
    if vacias:
        out.append(f"⚠ sin fotos en val: {', '.join(vacias)}. Su exactitud por época no se ve; se mide en test.")
    if t["fotos"] is None:
        out.append(f"Fotos: todavía no están en {dataset_dir(c).relative_to(RAIZ)}/ (bash datos/bajar.sh). Los tamaños, pendientes.")
    else:
        f = t["fotos"]
        out.append(f"Fotos en el disco: {sum(f['tamanos'].values())} de {sum(tot.values())}; faltan {len(f['faltan'])}. "
                   f"Tamaños: {', '.join(f'{n} × {d}' for d, n in f['tamanos'].items())}. El lado corto más chico: {f['lado_corto_min']} px "
                   f"({'≥' if (f['lado_corto_min'] or 0) >= c['LADO'] else '<'} {c['LADO']}).")
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--imprime", action="store_true", help="solo imprime: no escribe datos/")
    a = ap.parse_args()
    c = caso()
    t = todo(c)
    md = markdown(t, c)
    print(md, end="")
    if a.imprime:
        return
    filas = [{"parte": p, **f} for p in PARTES for f in t["manifest"][p]]
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST.with_suffix(".tmp"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["parte", "ruta", "clase", "label"], lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    MANIFEST.with_suffix(".tmp").replace(MANIFEST)
    escribir_texto(LABELS, json.dumps(t["quiero"], ensure_ascii=False) + "\n")
    escribir_json(DATOS_JSON, {"clases": t["quiero"], "cuentas": t["cuentas"], "fotos": t["fotos"], "huellas": t["huellas"],
                               "dataset_commit": c["DATASET_COMMIT"], "manifest_sha256": sha256_de(MANIFEST)})
    escribir_texto(DATOS_JSON.with_suffix(".md"), md)
    print(f"✓ {MANIFEST.relative_to(RAIZ)} ({len(filas)} fotos), {LABELS.relative_to(RAIZ)} y {DATOS_JSON.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
