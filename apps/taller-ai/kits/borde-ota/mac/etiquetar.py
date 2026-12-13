"""Prepara la hoja para que una PERSONA etiquete las fotos del campo, y la revisa. En tu Mac.
    python3 mac/etiquetar.py                  # campo/eventos.csv → campo/etiquetas.csv (agrega las nuevas; no pisa lo que ya llenaste)
    python3 mac/etiquetar.py --abrir 20       # abre las siguientes 20 fotos sin etiqueta en Vista Previa (open), en orden
    python3 mac/etiquetar.py --revisar        # cuántas faltan y qué etiquetas no son una de las 13 clases
    python3 mac/etiquetar.py --desde-verdad campo/verdad.csv   # SOLO el ensayo de la Mac (mac/simular_campo.py): la verdad simulada
etiquetas.csv: id, foto, orden, top1, confianza, sugerida, etiqueta, quien, fuente. La columna etiqueta la llenas tú (en Numbers,
Excel o un editor), mirando la foto: una de las 13 clases de CLASES_GRUESAS, o «descartar» (borrosa, vacía, dos productos).
La columna sugerida es la ORDEN de la banda (lo que debía venir), NO lo que dijo el modelo: si prellenas con el top-1 y le das
«sí» a todo, le enseñas al modelo sus propios errores (sesgo de confirmación). La orden casi siempre es la verdad, pero no
siempre (el empacador se equivoca): se confirma mirando la foto. quien: tus iniciales.
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CAMPO, clases  # noqa: E402

COLUMNAS = ["id", "foto", "orden", "top1", "confianza", "sugerida", "etiqueta", "quien", "fuente"]


def leer(p: Path) -> list[dict]:
    return list(csv.DictReader(open(p, encoding="utf-8"))) if p.exists() else []


def escribir(p: Path, filas: list[dict]) -> None:
    tmp = p.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in COLUMNAS} for r in filas)
    tmp.replace(p)


def fila_nueva(ev: dict) -> dict:
    """Una fila de la hoja: la etiqueta VACÍA (la pone una persona) y la sugerida = la orden de la banda."""
    return {"id": ev["id"], "foto": ev["foto"], "orden": ev["orden"], "top1": ev["top1"], "confianza": ev["confianza"],
            "sugerida": ev["orden"], "etiqueta": "", "quien": "", "fuente": ev.get("fuente", "banda")}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--campo", default=str(CAMPO))
    ap.add_argument("--abrir", type=int, metavar="N")
    ap.add_argument("--revisar", action="store_true")
    ap.add_argument("--desde-verdad", metavar="CSV")
    a = ap.parse_args()
    campo = Path(a.campo)
    hoja = campo / "etiquetas.csv"
    eventos = leer(campo / "eventos.csv")
    if not eventos:
        sys.exit(f"✗ no hay {campo / 'eventos.csv'}: python3 mac/juntar.py (o, para el ensayo, mac/simular_campo.py)")
    filas = leer(hoja)
    ya = {r["id"] for r in filas}
    nuevas = [fila_nueva(ev) for ev in eventos if ev["id"] not in ya]
    filas += nuevas
    if a.desde_verdad:
        verdad = {r["id"]: r["clase"] for r in csv.DictReader(open(a.desde_verdad, encoding="utf-8"))}
        for r in filas:
            if not r.get("etiqueta") and r["id"] in verdad:
                r["etiqueta"], r["quien"] = verdad[r["id"]], "simulada"
    escribir(hoja, filas)
    cl = set(clases()) | {"descartar"}
    faltan = [r for r in filas if not (r.get("etiqueta") or "").strip()]
    malas = [r for r in filas if (r.get("etiqueta") or "").strip() and r["etiqueta"].strip() not in cl]
    print(f"→ {hoja}: {len(filas)} fotos ({len(nuevas)} nuevas) · {len(filas) - len(faltan)} etiquetadas · faltan {len(faltan)}"
          + (f" · {len(malas)} con una etiqueta que no es clase: {', '.join(sorted({r['etiqueta'] for r in malas}))}" if malas else ""))
    if a.abrir:
        rutas = [str(campo / r["foto"]) for r in faltan[: a.abrir]]
        if rutas:
            subprocess.run(["open", *rutas], check=False)
            print(f"  abrí {len(rutas)}: {', '.join(Path(p).stem for p in rutas[:5])}{'…' if len(rutas) > 5 else ''}")
    if malas and a.revisar:
        sys.exit(1)


if __name__ == "__main__":
    main()
