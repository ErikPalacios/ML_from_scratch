#!/usr/bin/env python3
"""Hace las MUESTRAS del kit de la estación 8 (vigila): la corrida de 4 horas y las capturas de la Jetson.

    python3 hacer_muestras.py ../borde-vigila            # corrida + capturas de la Jetson (en mundo/muestras/ y entrada/)
    python3 hacer_muestras.py ../borde-vigila --corrida  # solo la corrida

Todo lo que sale de aquí es MUESTRA: la forma EXACTA de lo que guarda el receptor (metricas v1, los eventos de la estación 6) y
de lo que imprimen los scripts de jetson/, con números INVENTADOS pero plausibles. Nada de esto se midió en una Jetson. Los
números que sí vienen de algo (los FPS de la estación 4, la tasa de dudosos de la estación 7, los topes de la GPU por modo) lo
dicen en el LEEME de la corrida. Determinista (semilla fija): correrlo dos veces da los mismos bytes.

La corrida (mundo/muestras/corrida/): una banda en 5 W, 4 horas desde las 08:00 del 2026-12-15 (hora de tu Mac, −06:00):
  08:00–10:00  normal (la referencia de campo: REF_CAMPO_H = 2 h)
  10:00–10:20  se cae la red: nada llega; a las 10:20 llega el atraso (con su hora de origen)
  10:30–11:00  baja la luz de la banda (las imágenes más oscuras; el modelo duda más)
  11:05–11:15  la banda parada (sin producto): solo llegan métricas, productos 0
  11:20–11:26  corte de luz: la Jetson se apaga; vuelve con otro boot_id y el reloj 7 min atrás (sin pila ni internet)
  11:35–11:39  se reinicia el contenedor (otro arranque del vigía y de la banda, el mismo boot_id)
  11:40–12:00  el modelo empeora con las imágenes iguales (más dudosos)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ZONA = timezone(timedelta(hours=-6))
T0 = datetime(2026, 12, 15, 8, 0, 0, tzinfo=ZONA).timestamp()
BANDA = "b1"
VERSION = "m2-c600309dae43"           # la del historial de MUESTRA de la estación 7
CLASES = ["Juice", "Yoghurt", "Milk", "Soy-Milk", "Soyghurt", "Apple", "Melon", "Pear", "Satsumas", "Orange", "Pepper", "Tomato", "Potato"]
BRILLO = [0, 16, 32, 48, 64, 80, 96, 112, 128, 144, 160, 176, 192, 208, 224, 240, 256]
NITIDEZ = [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3, 3.25, 3.5, 3.75, 4, 4.25, 4.5]
SEG_PRODUCTO = 1.5
CUADROS = 28                            # 1.5 s × 18.8 FPS (estación 4)
IMAGEN_CADA = 5


def minuto(m: float) -> float:
    return T0 + m * 60


def bin_de(b: list[float], v: float) -> int:
    i = 0
    while i + 1 < len(b) - 1 and v >= b[i + 1]:
        i += 1
    return i


def iso_jetson(t: float, zona=timezone.utc) -> str:
    """La Jetson escribe con su zona (UTC en el contenedor: así lo dejó la estación 6)."""
    return datetime.fromtimestamp(t, zona).isoformat(timespec="milliseconds")


class Boot:
    def __init__(self, nombre: str, arranco: float, reloj_s: float, rnd: random.Random):
        self.id = str(uuid.UUID(int=rnd.getrandbits(128), version=4))
        self.arranco, self.reloj_s, self.nombre = arranco, reloj_s, nombre

    def mono(self, t: float) -> float:
        return round(t - self.arranco, 3)

    def hora(self, t: float) -> str:
        return iso_jetson(t + self.reloj_s)


def escena(m: float) -> dict:
    """Lo que pasa en el minuto m (de 0 a 240)."""
    e = {"luz": "normal", "dudoso": 0.07, "no": 0.02, "producto": True, "red": True, "prendida": True}
    if 120 <= m < 140:
        e["red"] = False
    if 150 <= m < 180:
        e.update(luz="oscura", dudoso=0.15, no=0.03)
    if 185 <= m < 195:
        e["producto"] = False
    if 200 <= m < 206.5:
        e["prendida"] = False
    if 215 <= m < 219:
        e["prendida"] = False             # el contenedor (no el equipo): sin banda ni vigía
    if 220 <= m < 240:
        e.update(dudoso=0.17, no=0.04)
    return e


def corrida(destino: Path) -> dict:
    rnd = random.Random(20261215)
    destino.mkdir(parents=True, exist_ok=True)
    boots = [Boot("A", T0 - 600, 0.4, rnd), Boot("B", minuto(206.5), -420.0, rnd)]
    eventos, regs = [], []
    # arranques de la banda y del vigía: uno al empezar, otro tras el corte, otro tras el reinicio del contenedor
    tramos = [(0, 200, boots[0]), (207.2, 215, boots[1]), (219.3, 240, boots[1])]
    seq_ev = 0
    for (ini, fin, boot) in tramos:
        arr_banda, arr_vigia = uuid.UUID(int=rnd.getrandbits(128), version=4).hex, uuid.UUID(int=rnd.getrandbits(128), version=4).hex
        seq_ev, seq_m = 0, 0
        t = minuto(ini) + 3.0
        cuentas = {"productos": 0, "ok": 0, "no": 0, "dudoso": 0}
        hist_b, hist_n, n_im = [0] * 16, [0] * 16, 0
        temp = 44.0 + rnd.random()
        proxima_ventana = minuto(ini) + 60
        while t < minuto(fin):
            m = (t - T0) / 60
            e = escena(m)
            if e["producto"]:
                seq_ev += 1
                u = rnd.random()
                ver = "dudoso" if u < e["dudoso"] else ("no" if u < e["dudoso"] + e["no"] else "ok")
                conf = rnd.uniform(0.38, 0.819) if ver == "dudoso" else min(0.9999, 0.82 + abs(rnd.gauss(0, 0.07)) * 1.0 + rnd.uniform(0.0, 0.08))
                orden = rnd.choice(CLASES)
                top1 = orden if ver == "ok" else rnd.choice([c for c in CLASES if c != orden]) if ver == "no" else rnd.choice(CLASES)
                eventos.append({"banda": BANDA, "arranque": arr_banda[:8], "seq": seq_ev, "hora": boot.hora(t), "hora_mono": boot.mono(t),
                                "veredicto": ver, "top1": top1, "confianza": round(conf, 4), "modelo": VERSION, "origen": t})
                cuentas["productos"] += 1
                cuentas[ver] += 1
                # el gancho: ≈ CUADROS / IMAGEN_CADA medidas del mismo producto, casi iguales
                if e["luz"] == "oscura":
                    b0, n0 = rnd.gauss(128.0, 9.0) * 0.45, rnd.gauss(2.32, 0.14) - 0.35
                else:
                    b0, n0 = rnd.gauss(128.0, 9.0), rnd.gauss(2.32, 0.14)
                for _ in range(CUADROS // IMAGEN_CADA):
                    hist_b[bin_de(BRILLO, b0 + rnd.gauss(0, 1.5))] += 1
                    hist_n[bin_de(NITIDEZ, n0 + rnd.gauss(0, 0.03))] += 1
                    n_im += 1
            t += SEG_PRODUCTO
            if t >= proxima_ventana:
                seq_m += 1
                temp = max(41.0, min(56.0, temp + rnd.gauss(0.05, 0.25)))
                carga = 0.62 if e["producto"] else 0.04
                fps = 18.8 if e["producto"] else 0.0
                tv = proxima_ventana
                regs.append({"version": "metricas v1", "banda": BANDA, "arranque": arr_vigia, "seq": seq_m,
                             "id": f"{BANDA}-{arr_vigia[:8]}-m{seq_m}", "boot_id": boot.id, "hora": boot.hora(tv), "hora_mono": boot.mono(tv),
                             "ventana_s": 60.0, "muestras": 6,
                             "temp": {z: [round(temp + d - 0.4, 2), round(temp + d, 2), round(temp + d + 0.5, 2)] for z, d in
                                      (("AO-therm", -3.5), ("CPU-therm", 0.0), ("GPU-therm", -1.0), ("PLL-therm", -2.0), ("thermal-fan-est", -0.5))}
                                     | {"PMIC-Die": [100.0, 100.0, 100.0]},
                             "mem_mb": {"disponible": [round(1380 + rnd.uniform(-20, 0), 1), round(1395 + rnd.uniform(-10, 10), 1), round(1410 + rnd.uniform(0, 15), 1)],
                                        "total": 3964.1, "swap_usado": 81.2, "nvmap": 311.4},
                             "gpu": {"carga": [round(max(0, carga - 0.08), 3), round(carga, 3), round(min(1, carga + 0.09), 3)], "cur_mhz": 640.0, "tope_mhz": 640.0},
                             "cpu": {"en_linea": 2, "tope_mhz": 918.0}, "modo": {"nombre": "5W", "fuente": "sysfs"},
                             "banda_cuentas": dict(cuentas, guardados=cuentas["productos"], perdidos_disco=0,
                                                   fps=[round(fps - 0.4, 1), fps, round(fps + 0.2, 1)] if fps else [0.0, 0.0, 0.0]),
                             "ota": {"ranura": "b", "version": VERSION, "fase": "normal"},
                             "buffer": {"atraso_eventos": 0, "atraso_metricas": 0, "disco_libre_mb": 41210.4 - (tv - T0) / 3600 * 27,
                                        "enviador_fallas": 0, "metricas_perdidas": 0},
                             "imagen": {"n": n_im, "errores": 0, "ms": round(n_im * 4.1, 1), "brillo": hist_b, "nitidez": hist_n},
                             "origen": tv})
                cuentas = {"productos": 0, "ok": 0, "no": 0, "dudoso": 0}
                hist_b, hist_n, n_im = [0] * 16, [0] * 16, 0
                proxima_ventana += 60
    # la llegada: con red, cada evento ≈ 0.3–2.3 s después; sin red, todo junto cuando vuelve (lotes de 50 cada ≈ 0.4 s)
    vuelve = minuto(140) + 4.0
    atrasados = 0
    for e in sorted(eventos, key=lambda x: x["origen"]):
        if 120 <= (e["origen"] - T0) / 60 < 140:
            e["recibido"] = vuelve + (atrasados // 50) * 0.4 + rnd.uniform(0, 0.05)
            atrasados += 1
        else:
            e["recibido"] = e["origen"] + rnd.uniform(0.3, 2.3)
    fin_atraso = vuelve + (atrasados // 50 + 1) * 0.4
    for r in regs:
        m = (r["origen"] - T0) / 60
        if 120 <= m < 140:
            r["recibido"] = fin_atraso + 0.2 + rnd.uniform(0, 0.3)
            r["buffer"].update(atraso_eventos=int((m - 120) * 40), atraso_metricas=int(m - 120), enviador_fallas=int((m - 120) * 6))
        else:
            r["recibido"] = r["origen"] + rnd.uniform(0.5, 2.5)
        r["buffer"]["disco_libre_mb"] = round(r["buffer"]["disco_libre_mb"], 1)
    with open(destino / "metricas.jsonl", "w") as f:
        for r in sorted(regs, key=lambda x: x["recibido"]):
            rec = r.pop("recibido")
            r.pop("origen")
            f.write(json.dumps({"recibido": round(rec, 3), "registro": r}, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
    with open(destino / "eventos.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["recibido", "banda", "arranque", "seq", "hora", "hora_mono", "veredicto", "top1", "confianza", "modelo"])
        for e in sorted(eventos, key=lambda x: x["recibido"]):
            w.writerow([f"{e['recibido']:.3f}", e["banda"], e["arranque"], e["seq"], e["hora"], e["hora_mono"], e["veredicto"], e["top1"],
                        e["confianza"], e["modelo"]])
    return {"metricas": len(regs), "eventos": len(eventos), "boots": [b.id for b in boots]}


LEEME = """# La corrida de MUESTRA (estación 8, «Vigilar lo que no ves»)

**MUESTRA**: la forma exacta de lo que guarda el receptor de tu Mac (la tabla `metricas`, registros `metricas v1`, y los
eventos de la estación 6), con números **inventados** por `hacer_muestras.py` (semilla fija). Nada de esto se midió en una
Jetson. Sirve para escribir y probar tu `pipeline/` antes de tener datos de verdad; con los tuyos:
`DOJO_RECIBIDO=~/dojo-b6/recibido/recibido.db python3 pipeline/…`.

- `metricas.jsonl`: una línea por registro, `{"recibido": <hora de tu Mac al llegar>, "registro": {…}}`, en orden de llegada.
- `eventos.csv`: un renglón por producto (solo las columnas que usa la vigilancia; `arranque` con sus primeros 8 caracteres),
  en orden de llegada.

Lo que pasa (hora de tu Mac, −06:00, 2026-12-15): 08:00–10:00 normal (la referencia de campo) · 10:00–10:20 sin red (llega
todo junto a las 10:20) · 10:30–11:00 baja la luz · 11:05–11:15 la banda parada · 11:20–11:26 corte de luz (otro `boot_id`;
el reloj de la Jetson vuelve 7 min atrás, sin pila ni internet) · 11:35–11:39 se reinicia el contenedor · 11:40–12:00 el
modelo duda más con las imágenes iguales.

De dónde salen los números que no son inventados: 18.8 FPS y el modo 5 W (estación 4), 1.5 s por producto (estación 3), 7 %
de dudosos (la vigilancia de MUESTRA de la estación 7 confirmó 7.4 %), los topes de 5 W (640 MHz de GPU, 2 núcleos a
918 MHz: guía de L4T 32.7.1), PMIC-Die fija en 100 °C (NVIDIA). Inventados: temperaturas, memoria, brillo (≈ 128) y nitidez
(≈ 2.3) de la cámara de la banda, los tiempos de llegada.
"""


def datos_capturas(kit: Path, d: Path) -> dict:
    """Lo que las capturas de MUESTRA toman de la corrida (los mismos boot_id, arranques y versión) y de la estación 7."""
    regs = [json.loads(l) for l in (d / "metricas.jsonl").read_text().splitlines()]
    ult = max(regs, key=lambda x: x["recibido"])
    prim = min(regs, key=lambda x: x["recibido"])
    img7 = json.loads((kit / "entrada/estacion7/decision.json").read_text())["imagen"]
    def f(m: float) -> str:
        return datetime.fromtimestamp(minuto(m), ZONA).strftime("%Y-%m-%d %H:%M:%S")
    linea = json.dumps(ult["registro"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {"imagen": "dojo/banda-vigila:e6a03c17778a", "imagen_b7": img7, "version": ult["registro"]["ota"]["version"],
            "boot_a": prim["registro"]["boot_id"], "arranque_b": ult["registro"]["banda_cuentas"].get("arranque", "4c1d" * 8),
            "arranque_vigia": ult["registro"]["arranque"], "fecha_preparar": f(-40), "utc_preparar": iso_jetson(minuto(-40)),
            "fecha_jalar": f(-30), "fecha_servicio": f(-20), "t_servicio": minuto(-20), "fecha_una_vez": f(-15),
            "fecha_estado": f(238), "desde_estado": iso_jetson(minuto(-20)), "t_estado": minuto(238),
            "hora_estado": ult["registro"]["hora"], "ultimo_registro": linea,
            "fecha_sin_red": f(120), "epoch_sin_red": int(minuto(120)), "fecha_fin_red": f(140),
            "fecha_luz": f(150), "epoch_luz": int(minuto(150)), "fecha_luz_fin": f(180)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("kit", type=Path)
    ap.add_argument("--corrida", action="store_true", help="solo la corrida")
    a = ap.parse_args()
    d = a.kit / "mundo" / "muestras" / "corrida"
    r = corrida(d)
    (d / "LEEME.md").write_text(LEEME)
    print(f"corrida: {r['metricas']} registros, {r['eventos']} eventos → {d}")
    if not a.corrida:
        import capturas_muestra
        capturas_muestra.todas(a.kit, datos_capturas(a.kit, d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
