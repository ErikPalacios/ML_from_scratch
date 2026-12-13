#!/usr/bin/env python3
"""Paso 6 · Los silencios: ¿por qué dejó de llegar algo de la Jetson?

    python3 pipeline/huecos.py               # → huecos.json y huecos.md (con la corrida de MUESTRA, o DOJO_RECIBIDO=…)

Un SILENCIO es un rato de más de SILENCIO_S en que no LLEGÓ nada a tu Mac (por la hora de llegada, «recibido»): eso es lo
único que tu Mac ve en vivo (la alerta Silencio). La CAUSA se sabe después, mirando las horas de ORIGEN (hora.py) de lo que
llegó antes y después:
  red      hay registros con hora de origen DENTRO del silencio: la Jetson siguió midiendo, lo guardó en su buffer y lo mandó
           al volver la red. Nada se perdió.
  luz      no hay nada con hora de origen dentro, y el boot_id de antes y el de después son distintos: el equipo se apagó
           (corte de luz, alguien lo desconectó, un reinicio). Lo de ese rato no existe.
  proceso  no hay nada dentro, el mismo boot_id, pero otro arranque del vigía: se cayó o se reinició el contenedor (OOM, un
           docker restart, un error), el equipo siguió prendido.
  ventana  solo callaron los EVENTOS: las métricas siguieron llegando a tiempo con productos 0. La banda estaba parada (sin
           producto, o la ventana de mantenimiento de la estación 7): no es una falla.
Se revisan dos flujos: los registros de métricas (uno por minuto, pase lo que pase) y los eventos (uno por producto).
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import HUECOS, caso, cargar, datos_por_omision, escribir_json, escribir_texto, huella_datos, iso  # noqa: E402
import hora  # noqa: E402

VERSION = "huecos v1"
CAUSAS = ("red", "luz", "proceso", "ventana")
MARGEN_S = 30.0


# ---------------------------------------------------------------- lo tuyo
def silencios(filas: list[dict], silencio_s: float) -> list[tuple[dict, dict]]:
    """filas ordenadas por «recibido». → [(la última que llegó antes, la primera que llegó después)] para cada par de llegadas
    seguidas separadas por más de silencio_s."""
    return [(a, b) for a, b in zip(filas, filas[1:]) if b["recibido"] - a["recibido"] > silencio_s]


def causa(antes: dict, despues: dict, metricas: list[dict], flujo: str) -> str:
    """antes/despues: las dos llegadas que rodean el silencio; metricas: TODAS (con hora_real). El silencio es el rato
    (t0, t1) = (antes.recibido, despues.recibido), en el reloj de tu Mac, el mismo de hora_real.
    1. flujo "eventos": si durante el silencio sí llegaron métricas A TIEMPO (recibido dentro de (t0, t1), hora_real a más
       de 60 s de las orillas) y todas dicen productos 0 → "ventana" (la banda parada). Si no llegó ninguna, no es ventana.
    2. alguna métrica con hora_real dentro de (t0, t1 − MARGEN_S) que llegó después (recibido ≥ t1) → "red" (se midió
       durante el silencio y llegó tarde). El margen: la primera que llega al volver tiene hora_real ≈ t1 (llegó a tiempo).
    3. si no: la métrica con hora_real más cercana ANTES de t0 y la más cercana DESPUÉS de t1: boot_id distinto → "luz";
       el mismo → "proceso"."""
    t0, t1 = antes["recibido"], despues["recibido"]
    if flujo == "eventos":
        medio = [m for m in metricas if t0 < m["recibido"] < t1 and t0 + 60 < m["hora_real"] < t1 - 60]
        if medio and all(m["banda_cuentas"]["productos"] == 0 for m in medio):
            return "ventana"
    if any(t0 < m["hora_real"] < t1 - MARGEN_S and m["recibido"] >= t1 - 1 for m in metricas):
        return "red"
    previas = [m for m in metricas if m["hora_real"] <= t0]
    siguientes = [m for m in metricas if m["hora_real"] >= t1 - 1]
    if previas and siguientes:
        a = max(previas, key=lambda m: m["hora_real"])
        b = min(siguientes, key=lambda m: m["hora_real"])
        if a["boot_id"] != b["boot_id"]:
            return "luz"
    return "proceso"


# ---------------------------------------------------------------- plomería (dada)
def analizar(metricas: list[dict], eventos: list[dict], c: dict) -> list[dict]:
    out = []
    for flujo, filas in (("metricas", metricas), ("eventos", eventos)):
        for a, b in silencios(filas, float(c["SILENCIO_S"])):
            dentro = [m for m in metricas if a["recibido"] < m["hora_real"] < b["recibido"] - MARGEN_S]
            out.append({"flujo": flujo, "desde": iso(a["recibido"]), "hasta": iso(b["recibido"]),
                        "segundos": round(b["recibido"] - a["recibido"], 1), "causa": causa(a, b, metricas, flujo),
                        "origen_dentro": len(dentro), "boot_antes": a.get("boot_id", "")[:8] or None,
                        "boot_despues": b.get("boot_id", "")[:8] or None})
    return sorted(out, key=lambda h: (h["desde"], h["flujo"]))


def main() -> int:
    c = caso()
    datos = datos_por_omision()
    met, evs = hora.con_hora(*cargar(datos))
    hs = analizar(met, evs, c)
    escribir_json(HUECOS, {"version": VERSION, "huella": huella_datos(datos), "silencio_s": c["SILENCIO_S"], "huecos": hs})
    print("### huecos")
    print(f"{'flujo':<9} {'desde (llegada)':<26} {'segundos':>8} {'origen_dentro':>13} causa")
    for h in hs:
        print(f"{h['flujo']:<9} {h['desde']:<26} {h['segundos']:>8.0f} {h['origen_dentro']:>13} {h['causa']}")
    md = ["# Silencios (por hora de llegada) y su causa (por hora de origen)", "", f"Silencio: más de {c['SILENCIO_S']} s sin llegar nada.", "",
          "| flujo | desde | segundos | registros con hora de origen dentro | causa |", "|---|---|---|---|---|"]
    md += [f"| {h['flujo']} | {h['desde']} | {h['segundos']:.0f} | {h['origen_dentro']} | {h['causa']} |" for h in hs]
    escribir_texto(HUECOS.with_suffix(".md"), "\n".join(md) + "\n")
    print(f"→ {HUECOS.name}, {HUECOS.with_suffix('.md').name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
