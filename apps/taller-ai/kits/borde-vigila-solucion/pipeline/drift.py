#!/usr/bin/env python3
"""Paso 5 · El drift: ¿cambió lo que ve la banda (las imágenes) o cambió lo bien que decide el modelo?

    python3 pipeline/drift.py                # → drift.json y drift.md (con la corrida de MUESTRA, o DOJO_RECIBIDO=…)

Por ventana de DRIFT_VENTANA_MIN minutos de hora de ORIGEN (la de hora.py, no la de llegada: lo que llegó tarde cae en su
ventana), contra la referencia de CAMPO de referencia.json (las alertas) y, solo para informar, contra la del ENTRENAMIENTO:
  PSI de brillo y de nitidez   (los histogramas de 16 bins que mide el gancho en la Jetson)  → ¿cambiaron las imágenes?
  PSI de la confianza          (10 bins, de los eventos)                                     → lo que el modelo siente
  z de los dudosos             (la tasa de la ventana contra la de la referencia, en errores estándar)  → ¿decide peor?
Con menos de DRIFT_MIN_N PRODUCTOS en la ventana: «sin datos», nunca «igual» (cuadros seguidos del mismo producto son casi la
misma foto: el n que cuenta son productos; las proporciones salen de los cuadros medidos).
El PSI nunca da 0 con datos reales: aunque nada cambie vale en promedio (B − 1)(1/n + 1/m) (el «piso»): drift.md lo imprime al
lado de cada PSI. Los cortes 0.1 y 0.25 son costumbre de crédito (Lewis 1994, Siddiqi 2006), no una prueba.
Lo usa también mac/puente.py: cada PUENTE_CADA_S evalúa la última ventana (hasta la hora_real más nueva) y escribe
dojo_drift_psi{medida}, dojo_drift_productos y dojo_dudosos_z en Prometheus, con la hora de origen.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import DRIFT, REFERENCIA, caso, cargar, datos_por_omision, escribir_json, escribir_texto, huella_datos, iso, leer_json  # noqa: E402
import hora  # noqa: E402

VERSION = "drift v1"
MEDIDAS = ("brillo", "nitidez", "confianza")


# ---------------------------------------------------------------- lo tuyo
def psi(ref: list[float], act: list[float], eps: float) -> float:
    """PSI = Σ (p − q) · ln(p / q), con p y q las PROPORCIONES (cuentas / total) de cada bin de act y ref. Un bin con proporción 0
    cuenta como eps (si no, ln(0) truena). Simétrico: psi(a, b) = psi(b, a). Si alguno no tiene nada: nan."""
    n, m = float(sum(act)), float(sum(ref))
    if n <= 0 or m <= 0:
        return float("nan")
    total = 0.0
    for a, r in zip(act, ref):
        p, q = max(a / n, eps), max(r / m, eps)
        total += (p - q) * math.log(p / q)
    return total


def z_dudosos(dudosos: int, n: int, p0: float) -> float:
    """z = (dudosos/n − p0) / √(p0 (1 − p0) / n): cuántos errores estándar está la tasa de la ventana arriba de la referencia."""
    if n <= 0 or not 0 < p0 < 1:
        return float("nan")
    return (dudosos / n - p0) / math.sqrt(p0 * (1 - p0) / n)


def evaluar(ventana: dict, ref: dict, c: dict) -> dict:
    """ventana: {"productos", "dudosos", "brillo", "nitidez", "confianza"} (cuentas) · ref: la referencia de campo (las mismas
    claves + "tasa_dudosos"). → {"estado", "causa", "psi": {medida: valor}, "z_dudosos"}.
    estado: "sin datos" si productos < DRIFT_MIN_N; si no, "alerta" si algún PSI de IMAGEN ≥ PSI_ALERTA o z ≥ Z_ALERTA,
            "aviso" si algún PSI ≥ PSI_AVISO, y si no "igual".
    causa (solo con alerta): "imagenes" si cambió el PSI de brillo o de nitidez (≥ PSI_ALERTA) — la luz, la cámara: aunque
            el modelo también decida peor, primero se arregla lo que ve; "modelo" si las imágenes siguen igual y la z de los
            dudosos pasó Z_ALERTA. None si no hay alerta."""
    eps = float(c["PSI_EPS"])
    valores = {m: psi(ref[m], ventana[m], eps) for m in medidas_disponibles(ventana, ref)}
    z = z_dudosos(ventana["dudosos"], ventana["productos"], ref["tasa_dudosos"])
    if ventana["productos"] < int(c["DRIFT_MIN_N"]):
        return {"estado": "sin datos", "causa": None, "psi": valores, "z_dudosos": z}
    imagen = max(valores.get("brillo", 0.0), valores.get("nitidez", 0.0))
    if imagen >= float(c["PSI_ALERTA"]):
        return {"estado": "alerta", "causa": "imagenes", "psi": valores, "z_dudosos": z}
    if z >= float(c["Z_ALERTA"]):
        return {"estado": "alerta", "causa": "modelo", "psi": valores, "z_dudosos": z}
    if valores and max(valores.values()) >= float(c["PSI_AVISO"]):
        return {"estado": "aviso", "causa": None, "psi": valores, "z_dudosos": z}
    return {"estado": "igual", "causa": None, "psi": valores, "z_dudosos": z}


# ---------------------------------------------------------------- plomería (dada)
def medidas_disponibles(ventana: dict, ref: dict) -> list[str]:
    return [m for m in MEDIDAS if sum(ventana.get(m) or []) > 0 and sum(ref.get(m) or []) > 0]


def piso(bins: int, n: float, m: float) -> float:
    """Lo que vale el PSI en promedio SIN ningún cambio, con n y m muestras y B bins: (B − 1)(1/n + 1/m)."""
    return (bins - 1) * (1.0 / max(n, 1) + 1.0 / max(m, 1))


def bin_conf(conf: float, bordes: list[float]) -> int:
    i = 0
    while i + 1 < len(bordes) - 1 and conf >= bordes[i + 1]:
        i += 1
    return i


def es_dudoso(e: dict, umbral: float) -> bool:
    return e["veredicto"] == "dudoso" or float(e["confianza"]) < umbral


def juntar(metricas: list[dict], eventos: list[dict], c: dict, desde: float, hasta: float) -> dict:
    """Las cuentas de [desde, hasta) por hora de ORIGEN: imágenes de los registros, productos/dudosos/confianza de los eventos."""
    nb = len(str(c["BRILLO_BORDES"]).split(",")) - 1
    nn = len(str(c["NITIDEZ_BORDES"]).split(",")) - 1
    bc = [float(x) for x in str(c["CONF_BORDES"]).split(",")]
    v = {"productos": 0, "dudosos": 0, "brillo": [0] * nb, "nitidez": [0] * nn, "confianza": [0] * (len(bc) - 1),
         "cuadros_medidos": 0, "registros": 0}
    for m in metricas:
        medio = m["hora_real"] - float(m.get("ventana_s") or 0) / 2    # un registro cubre [hora − ventana_s, hora): cuenta su mitad
        if desde <= medio < hasta:
            im = m["imagen"]
            if len(im.get("brillo") or []) == nb:
                v["brillo"] = [a + b for a, b in zip(v["brillo"], im["brillo"])]
                v["nitidez"] = [a + b for a, b in zip(v["nitidez"], im["nitidez"])]
                v["cuadros_medidos"] += int(im.get("n") or 0)
            v["registros"] += 1
    u = float(c["UMBRAL_DUDA"])
    for e in eventos:
        if desde <= e["hora_real"] < hasta:
            v["productos"] += 1
            v["dudosos"] += es_dudoso(e, u)
            v["confianza"][bin_conf(float(e["confianza"]), bc)] += 1
    return v


def ventanas(metricas: list[dict], eventos: list[dict], c: dict) -> list[tuple[float, float]]:
    """Ventanas fijas de DRIFT_VENTANA_MIN alineadas al reloj (09:00, 10:00…) que cubren todas las horas de origen."""
    paso = float(c["DRIFT_VENTANA_MIN"]) * 60
    horas = [m["hora_real"] for m in metricas] + [e["hora_real"] for e in eventos]
    if not horas:
        return []
    t, fin, out = math.floor(min(horas) / paso) * paso, max(horas), []
    while t <= fin:
        out.append((t, t + paso))
        t += paso
    return out


def numero(x) -> float | None:
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(x, 4)


def analizar(metricas: list[dict], eventos: list[dict], ref: dict, c: dict) -> list[dict]:
    campo, ent = ref["campo"], ref["entrenamiento"]
    out = []
    for desde, hasta in ventanas(metricas, eventos, c):
        v = juntar(metricas, eventos, c, desde, hasta)
        r = evaluar(v, campo, c)
        info = {m: numero(psi(ent[m], v[m], float(c["PSI_EPS"]))) for m in ("brillo", "nitidez", "confianza")
                if sum(v[m]) and sum(ent.get(m) or [])}
        out.append({"desde": iso(desde), "hasta": iso(hasta), "productos": v["productos"], "dudosos": v["dudosos"],
                    "cuadros_medidos": v["cuadros_medidos"], "registros": v["registros"], "estado": r["estado"], "causa": r["causa"],
                    "psi": {k: numero(x) for k, x in r["psi"].items()}, "z_dudosos": numero(r["z_dudosos"]),
                    "piso": {m: round(piso(len(v[m]), v["productos"] if m != "confianza" else v["productos"], campo["n_productos"]), 4)
                             for m in ("brillo", "nitidez", "confianza")},
                    "contra_entrenamiento": info})
    return out


def main() -> int:
    c = caso()
    ref = leer_json(REFERENCIA)
    if not ref or not ref.get("campo"):
        print("✗ falta referencia.json con su referencia de campo: python3 pipeline/referencia.py (paso 4)")
        return 1
    datos = datos_por_omision()
    met, evs = hora.con_hora(*cargar(datos))
    filas = analizar(met, evs, ref, c)
    escribir_json(DRIFT, {"version": VERSION, "huella": huella_datos(datos), "referencia_sha256": ref.get("sha256"),
                          "ventana_min": c["DRIFT_VENTANA_MIN"], "min_n": c["DRIFT_MIN_N"], "ventanas": filas})
    lineas = ["# Drift por ventana de hora de origen", "",
              f"Contra la referencia de campo ({ref['campo']['desde']} → {ref['campo']['hasta']}, {ref['campo']['n_productos']} productos). "
              f"Mínimo {c['DRIFT_MIN_N']} productos; PSI aviso {c['PSI_AVISO']}, alerta {c['PSI_ALERTA']}; z alerta {c['Z_ALERTA']}.", "",
              "| desde | productos | PSI brillo (piso) | PSI nitidez (piso) | PSI confianza | z dudosos | estado | causa | brillo vs entrenamiento |",
              "|---|---|---|---|---|---|---|---|---|"]
    print("### drift")
    print(f"{'desde':<26} {'prod':>5} {'psi_brillo':>10} {'psi_nitidez':>11} {'psi_conf':>8} {'z':>6} {'estado':<10} causa")
    for f in filas:
        p = f["psi"]
        fmt = lambda x: "—" if x is None else f"{x:.3f}"   # noqa: E731
        print(f"{f['desde']:<26} {f['productos']:>5} {fmt(p.get('brillo')):>10} {fmt(p.get('nitidez')):>11} {fmt(p.get('confianza')):>8} "
              f"{fmt(f['z_dudosos']):>6} {f['estado']:<10} {f['causa'] or ''}")
        lineas.append(f"| {f['desde']} | {f['productos']} | {fmt(p.get('brillo'))} ({f['piso']['brillo']:.3f}) | {fmt(p.get('nitidez'))} "
                      f"({f['piso']['nitidez']:.3f}) | {fmt(p.get('confianza'))} | {fmt(f['z_dudosos'])} | {f['estado']} | {f['causa'] or ''} | "
                      f"{fmt(f['contra_entrenamiento'].get('brillo'))} |")
    escribir_texto(DRIFT.with_suffix(".md"), "\n".join(lineas) + "\n")
    print(f"→ {DRIFT.name}, {DRIFT.with_suffix('.md').name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
