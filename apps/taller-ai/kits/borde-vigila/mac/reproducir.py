#!/usr/bin/env python3
"""Reproduce la corrida de MUESTRA (mundo/muestras/corrida/) en un recibido.db, movida para que termine hace poco. En tu Mac.

    python3 mac/reproducir.py --datos ~/dojo-b8/repeticion/recibido            # termina hace 2 min
    python3 mac/reproducir.py --datos DIR --termina-hace 600 --hasta 0.5        # solo la primera mitad (para ver llegar la otra)

Para qué: ver el tablero, las alertas y el drift con una historia completa (la red que se cae, la luz que baja, el modelo que
empeora) sin esperar 4 horas ni tener la Jetson. Es la MUESTRA (inventada con la forma real), no tu banda: Grafana lo dice
en la serie dojo_fase_info. Mueve TODO el mismo número de segundos: «recibido» (el reloj de tu Mac) y «hora» (el reloj de la
Jetson), así que el reloj malo del segundo arranque sigue malo por lo mismo (≈ 420 s). hora_mono no cambia (es «desde que
prendió»). Con --hasta F solo escribe lo que llegó en la primera fracción F del tiempo; correrlo otra vez con --hasta 1
agrega el resto (INSERT OR IGNORE: lo que ya estaba no se duplica), como si la Jetson lo hubiera mandado al volver la red.
La base tiene el esquema del receptor (estación 6 + la tabla metricas): el puente la lee igual que la de verdad.
"""
import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(AQUI)
sys.path.insert(0, AQUI)
import receptor_vigila as rv  # noqa: E402

MUESTRA = os.path.join(KIT, "mundo", "muestras", "corrida")


def mover_hora(texto, d):
    """«2026-12-15T14:00:03.400+00:00» + d segundos, con el mismo formato (sin fromisoformat: corre en Python 3.6)."""
    base, zona = texto[:-6], texto[-6:]
    t = datetime.strptime(base, "%Y-%m-%dT%H:%M:%S.%f") + timedelta(seconds=d)
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + "{:03d}".format(t.microsecond // 1000) + zona


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datos", required=True, help="la carpeta donde queda recibido.db")
    ap.add_argument("--termina-hace", type=float, default=120, help="segundos entre lo último que llegó y ahora")
    ap.add_argument("--hasta", type=float, default=1.0, help="fracción de la corrida (por hora de llegada) que se escribe")
    ap.add_argument("--muestra", default=MUESTRA)
    a = ap.parse_args()
    mets = [json.loads(l) for l in open(os.path.join(a.muestra, "metricas.jsonl")) if l.strip()]
    evs = list(csv.DictReader(open(os.path.join(a.muestra, "eventos.csv"), newline="")))
    t0 = min(min(m["recibido"] for m in mets), min(float(e["recibido"]) for e in evs))
    t1 = max(max(m["recibido"] for m in mets), max(float(e["recibido"]) for e in evs))
    datos = os.path.expanduser(a.datos)
    if not os.path.isdir(datos):
        os.makedirs(datos)
    # el corrimiento se guarda: la segunda pasada (--hasta 1) usa el mismo, o la hora de lo que «llega tarde» no cuadraría
    guardado = os.path.join(datos, "reproducir.json")
    if os.path.exists(guardado):
        d = json.load(open(guardado))["corrimiento_s"]
    else:
        d = time.time() - a.termina_hace - t1
        json.dump({"corrimiento_s": d, "muestra": "mundo/muestras/corrida"}, open(guardado, "w"))
    corte = t0 + a.hasta * (t1 - t0)
    al = rv.AlmacenVigila(datos)
    nm = ne = 0
    with al.candado:
        al.db.execute("BEGIN IMMEDIATE")
        for m in mets:
            if m["recibido"] > corte:
                continue
            r = dict(m["registro"], hora=mover_hora(m["registro"]["hora"], d))
            c = al.db.execute("INSERT OR IGNORE INTO metricas (id, banda, arranque, seq, boot_id, hora, hora_mono, json, recibido) "
                              "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                              (r["id"], r["banda"], r["arranque"], r["seq"], r["boot_id"], r["hora"], r["hora_mono"],
                               json.dumps(r, sort_keys=True, separators=(",", ":")), m["recibido"] + d))
            nm += c.rowcount
        for e in evs:
            if float(e["recibido"]) > corte:
                continue
            ev = {"version": "evento v1", "id": "{}-{}-{}".format(e["banda"], e["arranque"], e["seq"]), "banda": e["banda"],
                  "arranque": e["arranque"], "seq": int(e["seq"]), "hora": mover_hora(e["hora"], d), "hora_mono": float(e["hora_mono"]),
                  "veredicto": e["veredicto"], "top1": e["top1"], "confianza": float(e["confianza"]), "modelo": e["modelo"],
                  "foto": None}
            c = al.db.execute("INSERT OR IGNORE INTO eventos (id, banda, arranque, seq, hora, veredicto, foto, json, recibido) "
                              "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                              (ev["id"], ev["banda"], ev["arranque"], ev["seq"], ev["hora"], ev["veredicto"], None,
                               json.dumps(ev, sort_keys=True, separators=(",", ":")), float(e["recibido"]) + d))
            ne += c.rowcount
        al.db.execute("COMMIT")
    fin = datetime.fromtimestamp(min(corte, t1) + d, timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    print("### reproducir (MUESTRA movida {:+.0f} s)\nbase {}/recibido.db · nuevas: {} métricas, {} eventos · lo último llegó {}".format(
        d, a.datos, nm, ne, fin))


if __name__ == "__main__":
    main()
