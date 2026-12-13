"""Junta en ~/dojo-b7/campo/ las fotos dudosas que la banda mandó a tu Mac en la estación 6 (~/dojo-b6/recibido/). En tu Mac.
    python3 mac/juntar.py                                   # ~/dojo-b6/recibido → ~/dojo-b7/campo
    python3 mac/juntar.py --recibido DIR --campo DIR
Lee recibido.db en modo SOLO LECTURA (el receptor de la estación 6 puede seguir corriendo: SQLite en WAL deja leer mientras
escribe) y copia cada foto que llegó con su evento a campo/fotos/<id>.jpg, revisando su sha256 contra el que guardó el
receptor. Escribe campo/eventos.csv: id, hora, banda, orden, top1, confianza, veredicto, foto, fuente=banda. Las que ya
estaban no se copian otra vez (se puede correr cada día). Nada de esto entra al repo: campo/ vive fuera del kit.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sqlite3
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CAMPO  # noqa: E402

COLUMNAS = ["id", "hora", "banda", "orden", "top1", "confianza", "veredicto", "foto", "fuente"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--recibido", default=str(Path.home() / "dojo-b6" / "recibido"))
    ap.add_argument("--campo", default=str(CAMPO))
    a = ap.parse_args()
    rec, campo = Path(a.recibido), Path(a.campo)
    db = rec / "recibido.db"
    if not db.exists():
        sys.exit(f"✗ no está {db}: es el receptor de la estación 6 (mac/receptor.py)")
    (campo / "fotos").mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    filas = con.execute("SELECT e.id, e.json, f.sha256 FROM eventos e JOIN fotos f ON f.id = e.id ORDER BY e.recibido").fetchall()
    con.close()
    ya = set()
    ruta_csv = campo / "eventos.csv"
    if ruta_csv.exists():
        ya = {r["id"] for r in csv.DictReader(open(ruta_csv, encoding="utf-8"))}
    nuevas, malas = [], 0
    for id_, js, sha in filas:
        if id_ in ya:
            continue
        src = rec / "fotos" / f"{id_}.jpg"
        if not src.exists() or hashlib.sha256(src.read_bytes()).hexdigest() != sha:
            malas += 1
            continue
        shutil.copy2(src, campo / "fotos" / f"{id_}.jpg")
        ev = json.loads(js)
        nuevas.append({"id": id_, "hora": ev.get("hora"), "banda": ev.get("banda"), "orden": ev.get("orden"), "top1": ev.get("top1"),
                       "confianza": ev.get("confianza"), "veredicto": ev.get("veredicto"), "foto": f"fotos/{id_}.jpg", "fuente": "banda"})
    nuevo = not ruta_csv.exists()
    with open(ruta_csv, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        if nuevo:
            w.writeheader()
        w.writerows(nuevas)
    print(f"→ {ruta_csv}: {len(nuevas)} fotos nuevas ({len(ya)} ya estaban; {malas} sin foto o con el sha256 mal)")


if __name__ == "__main__":
    main()
