#!/usr/bin/env python3
"""Paso 2 · La hora: ¿a qué hora de VERDAD pasó cada cosa en la Jetson?

    python3 pipeline/hora.py                 # con la corrida de MUESTRA del kit
    DOJO_RECIBIDO=~/dojo-b6/recibido/recibido.db python3 pipeline/hora.py      # con lo que recibió tu Mac
    → hora.json

Cada registro y cada evento traen tres horas:
  hora       el reloj de la Jetson (sin NTP ni pila puede estar días adelante o en el 2000): solo se COMPARA, nunca se grafica;
  hora_mono  los segundos desde que arrancó su kernel (reloj monotónico): no salta, pero vuelve a 0 en cada arranque;
  recibido   la hora de tu Mac cuando llegó (con NTP: buena), pero TARDE si la red se cayó: el atraso llega todo junto.
La hora de origen se reconstruye con las dos buenas: dentro de un mismo arranque, recibido − hora_mono = (lo que tardó en
llegar) + (la hora de la Mac cuando el kernel arrancó). Lo que tardó nunca es negativo; la LLEGADA MÁS RÁPIDA es la que menos
tardó (segundos, con la red buena). Así:
    desfase = min(recibido − hora_mono) de ese arranque        hora_real = hora_mono + desfase
El error es lo que tardó la llegada más rápida (≈ 1–2 s: el enviador manda cada 2 s) más lo que se desvíe el cristal del
monotónico en ese arranque (segundos en días; sin fuente para la Nano).
Los registros de métricas traen boot_id (el kernel) y se agrupan por él; los eventos de la estación 6 no lo traen: se agrupan
por su «arranque» (uno por cada arranque de la banda, siempre dentro de un mismo boot).
Lo usan: mac/puente.py (la hora con la que todo entra a Prometheus), drift.py, huecos.py y vigila.py.
"""
from __future__ import annotations

import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import HORA, caso, cargar, datos_por_omision, epoch, escribir_json, huella_datos, iso  # noqa: E402

VERSION = "hora v1"


# ---------------------------------------------------------------- lo tuyo
def desfase_por_arranque(filas: list[dict], clave: str) -> dict[str, float]:
    """filas: dicts con `clave` (el grupo: "boot_id" o "arranque"), "hora_mono" y "recibido". → {grupo: desfase en s}.
    desfase = el MÍNIMO de (recibido − hora_mono) del grupo: la llegada más rápida."""
    out: dict[str, float] = {}
    for f in filas:
        d = float(f["recibido"]) - float(f["hora_mono"])
        g = f[clave]
        if g not in out or d < out[g]:
            out[g] = d
    return out


def hora_real(fila: dict, desfases: dict[str, float], clave: str) -> float:
    """La hora de origen (segundos desde 1970, reloj de tu Mac) de una fila: hora_mono + el desfase de su grupo."""
    return float(fila["hora_mono"]) + desfases[fila[clave]]


def desfase_reloj(fila: dict, real: float) -> float:
    """Cuánto se equivoca el reloj de la Jetson en esa fila: su «hora» (ISO, con zona) − la hora real. + = adelantado."""
    return epoch(fila["hora"]) - real


# ---------------------------------------------------------------- plomería (dada)
def con_hora(metricas: list[dict], eventos: list[dict]) -> tuple[list[dict], list[dict]]:
    """Las dos listas con «hora_real» puesta (copias). Lo llaman los demás pasos."""
    dm = desfase_por_arranque(metricas, "boot_id")
    de = desfase_por_arranque(eventos, "arranque")
    return ([dict(m, hora_real=hora_real(m, dm, "boot_id")) for m in metricas],
            [dict(e, hora_real=hora_real(e, de, "arranque")) for e in eventos])


def resumen(filas: list[dict], clave: str) -> list[dict]:
    des = desfase_por_arranque(filas, clave)
    out = []
    for g, d in des.items():
        fs = [f for f in filas if f[clave] == g]
        reales = [hora_real(f, des, clave) for f in fs]
        atraso = [f["recibido"] - r for f, r in zip(fs, reales)]
        reloj = [desfase_reloj(f, r) for f, r in zip(fs, reales)]
        out.append({clave: g, "n": len(fs), "desfase_s": round(d, 3), "desde": iso(min(reales)), "hasta": iso(max(reales)),
                    "atraso_max_s": round(max(atraso), 1), "atraso_mediana_s": round(statistics.median(atraso), 1),
                    "reloj_jetson_s": round(statistics.median(reloj), 1)})
    return sorted(out, key=lambda x: x["desde"])


def main() -> int:
    c = caso()
    datos = datos_por_omision()
    met, evs = cargar(datos)
    if not met:
        print(f"✗ {datos} no tiene métricas (¿el receptor de esta estación? mac/receptor.sh arrancar)")
        return 1
    rm, re_ = resumen(met, "boot_id"), resumen(evs, "arranque")
    malos = [r for r in rm if abs(r["reloj_jetson_s"]) > float(c["RELOJ_MAX_S"])]
    salida = {"version": VERSION, "datos": str(datos.name if datos.is_dir() else datos), "huella": huella_datos(datos),
              "metricas": rm, "eventos": re_, "reloj_max_s": c["RELOJ_MAX_S"], "relojes_malos": [r["boot_id"][:8] for r in malos]}
    escribir_json(HORA, salida)
    print("### hora")
    print("(desfase = la hora de tu Mac cuando arrancó ese kernel; b: métricas por boot_id, a: eventos por arranque de la banda)")
    print(f"{'grupo':<10} {'n':>5} {'kernel_arranco (desfase)':<26} {'desde':<26} {'atraso_max_s':>12} {'reloj_jetson_s':>14}")
    for pre, clave, filas in (("b:", "boot_id", rm), ("a:", "arranque", re_)):
        for r in filas:
            print(f"{pre + r[clave][:8]:<10} {r['n']:>5} {iso(r['desfase_s']):<26} {r['desde']:<26} {r['atraso_max_s']:>12.1f} {r['reloj_jetson_s']:>14.1f}")
    print(f"relojes de la Jetson a más de {c['RELOJ_MAX_S']} s: {', '.join(salida['relojes_malos']) or 'ninguno'}")
    print(f"→ {HORA.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
