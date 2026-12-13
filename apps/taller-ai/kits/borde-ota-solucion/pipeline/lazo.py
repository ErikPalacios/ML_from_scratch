"""Paso 1: el lazo de datos (data flywheel). Las fotos dudosas que la banda mandó a tu Mac (estación 6), ya etiquetadas por una
PERSONA (mac/etiquetar.py), se separan en campo-train (para reentrenar) y campo-test (para medir; nunca se entrena con ellas).
    python3 pipeline/lazo.py                       # ~/dojo-b7/campo/etiquetas.csv → campo/manifest-campo.csv, lazo.json y lazo.md
    python3 pipeline/lazo.py --campo DIR

Contrato (lo que escribes: separar y contar; lo demás viene hecho):
- separar(filas, pct_test, semilla) → la misma lista, cada fila con "parte": "campo-test" o "campo-train". Se decide por el
  sha256 de f"{semilla}|{id}" (sus primeros 8 hex como número, módulo 100, < pct_test → campo-test): la misma foto cae siempre
  del mismo lado, la corras cuando la corras y en el orden que sea, y una foto nueva no mueve a las viejas. Nada de random.
- contar(filas, clases, minimo) → {"por_clase": {clase: {"campo-train": n, "campo-test": n}}, "pocas": [clases con menos de
  `minimo` en total], "descartadas": n}. Las filas con etiqueta «descartar» no cuentan en ninguna clase (solo en descartadas).
Reglas que revisa verificar.py: la etiqueta la pone una persona (la columna etiqueta, nunca el top-1 del modelo: eso enseñaría
al modelo sus propios errores, el sesgo de confirmación); y campo-test nunca entra al reentreno.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CAMPO, LAZO, caso, clases, escribir_json, escribir_texto  # noqa: E402

PARTES = ("campo-train", "campo-test")


# ---------------------------------------------------------------- lo que escribes
def separar(filas: list[dict], pct_test: int, semilla: int) -> list[dict]:
    out = []
    for f in filas:
        h = int(hashlib.sha256(f"{semilla}|{f['id']}".encode()).hexdigest()[:8], 16)
        out.append({**f, "parte": "campo-test" if h % 100 < pct_test else "campo-train"})
    return out


def contar(filas: list[dict], clases_: list[str], minimo: int) -> dict:
    por = {c: {p: 0 for p in PARTES} for c in clases_}
    descartadas = 0
    for f in filas:
        if f["etiqueta"] == "descartar":
            descartadas += 1
            continue
        por[f["etiqueta"]][f["parte"]] += 1
    return {"por_clase": por, "pocas": [c for c in clases_ if sum(por[c].values()) < minimo], "descartadas": descartadas}


# ---------------------------------------------------------------- plomería (dada)
def leer_etiquetas(ruta: Path, clases_: list[str]) -> tuple[list[dict], list[str]]:
    """Las filas etiquetadas (etiqueta no vacía) y los problemas: etiquetas que no son una clase ni «descartar»."""
    filas, problemas = [], []
    with open(ruta, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            e = (r.get("etiqueta") or "").strip()
            if not e:
                continue
            if e != "descartar" and e not in clases_:
                problemas.append(f"{r['id']}: etiqueta «{e}» no es una de las 13 clases ni «descartar»")
                continue
            filas.append({**r, "etiqueta": e})
    return filas, problemas


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--campo", default=str(CAMPO))
    a = ap.parse_args()
    c, cl = caso(), clases()
    campo = Path(a.campo)
    ruta = campo / "etiquetas.csv"
    if not ruta.exists():
        sys.exit(f"✗ no está {ruta}: python3 mac/etiquetar.py (y llena la columna etiqueta mirando cada foto)")
    filas, problemas = leer_etiquetas(ruta, cl)
    for p in problemas:
        print("✗", p)
    if problemas:
        sys.exit(1)
    filas = separar(filas, int(c["CAMPO_TEST_PCT"]), int(c.get("SEMILLA_LAZO", 0)))
    cuenta = contar(filas, cl, int(c["ETIQUETADAS_MIN_CLASE"]))
    man = campo / "manifest-campo.csv"
    with open(man, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["parte", "ruta", "clase", "label", "id"])
        for r in filas:
            if r["etiqueta"] != "descartar":
                w.writerow([r["parte"], f"fotos/{r['id']}.jpg", r["etiqueta"], cl.index(r["etiqueta"]), r["id"]])
    n = {p: sum(1 for r in filas if r["parte"] == p and r["etiqueta"] != "descartar") for p in PARTES}
    quien = {}
    for r in filas:
        quien[r.get("quien") or "?"] = quien.get(r.get("quien") or "?", 0) + 1
    corregidas = sum(1 for r in filas if r["etiqueta"] not in ("descartar", r.get("sugerida") or r["etiqueta"]))
    datos = {"esquema": "borde/ota-lazo v1", "etiquetadas": len(filas), "campo_train": n["campo-train"], "campo_test": n["campo-test"],
             "descartadas": cuenta["descartadas"], "pocas": cuenta["pocas"], "por_clase": cuenta["por_clase"], "quien": quien,
             "corregidas_vs_orden": corregidas, "pct_test": int(c["CAMPO_TEST_PCT"]), "manifest": str(man),
             "sin_etiquetar": sum(1 for _ in csv.DictReader(open(ruta, encoding="utf-8"))) - len(filas)}
    escribir_json(LAZO, datos)
    lineas = ["# El lazo: las dudosas de la banda, etiquetadas", "",
              f"{len(filas)} fotos etiquetadas ({datos['sin_etiquetar']} sin etiquetar todavía): **{n['campo-train']} a campo-train**, "
              f"**{n['campo-test']} a campo-test** (el {c['CAMPO_TEST_PCT']} %, por el hash del id), {cuenta['descartadas']} descartadas.",
              f"Quién etiquetó: {', '.join(f'{k} {v}' for k, v in sorted(quien.items()))}. En {corregidas} la etiqueta no es la orden de la banda "
              "(la orden es una sugerencia: se confirma mirando la foto).", "",
              "| clase | campo-train | campo-test |", "|---|---|---|"]
    lineas += [f"| {k} | {v['campo-train']} | {v['campo-test']} |" for k, v in cuenta["por_clase"].items()]
    if cuenta["pocas"]:
        lineas += ["", f"Con menos de {c['ETIQUETADAS_MIN_CLASE']} fotos: {', '.join(cuenta['pocas'])}. Reentrenar con eso apenas mueve esas clases."]
    escribir_texto(LAZO.with_suffix(".md"), "\n".join(lineas) + "\n")
    print(f"→ {man.name}, lazo.json y lazo.md: {n['campo-train']} campo-train · {n['campo-test']} campo-test · {cuenta['descartadas']} descartadas"
          + (f" · pocas: {', '.join(cuenta['pocas'])}" if cuenta["pocas"] else ""))


if __name__ == "__main__":
    main()
