"""Pasos 2 y 3: la curva. Lee lo que dejó el registrador de la laptop (entrada/<corrida>/registro.txt: una línea por segundo
con el reloj de WSL, el contador de tokens del motor, el de pasos y lo que dijo nvidia-smi.exe) y la carga de tu Mac
(carga.json: cuántas preguntas fallaron), y saca la curva de tokens/s contra minutos y contra temperatura.

    python3 pipeline/curva.py                                  # las corridas de entrada/ → curva.json y curva.md
    python3 pipeline/curva.py --registro corridas/mac-ensayo   # una carpeta suelta (el ensayo de tu Mac): imprime y no escribe

Contrato:
- filas(lineas) -> list[dict]. Las líneas de la sección «registro»: la primera es la cabecera («t,tokens,pasos,timestamp,
  temperature.gpu, clocks.sm [MHz], …»). Cada fila, un dict con la llave limpia (mundo.comun.llave: sin la unidad y con el
  nombre nuevo de los frenos) y el valor convertido con mundo.comun.valor; «t» siempre float (segundos, reloj de WSL), «tokens»
  y «pasos» float o None si vienen vacíos. Una línea con más o menos columnas que la cabecera se ignora (un error de
  nvidia-smi a media línea, o la última línea cortada por un apagón).
- frenos(mascara) -> list[str]: la máscara de clocks_event_reasons.active → los nombres de mundo.comun.FRENOS_BITS que están
  prendidos, en orden de bit; un bit que no está en la tabla sale como «otro 0x…» (no se inventa su nombre); None o 0 → [].
- tasa(filas, a, b, columna, por=1) -> float | None: cuánto subió `columna` por segundo entre a y b (segundos del reloj de
  WSL): (último valor con t ≤ b − último valor con t ≤ a) ÷ (la diferencia de sus t), × por. Si no hay lectura con t ≤ a, se
  usa la primera dentro de [a, b]. Solo cuentan las filas con ese valor. None si quedan menos de dos lecturas o no avanzó el
  tiempo. Si el contador BAJA entre a y b, ValueError que diga «se reinició»: el motor se cayó y volvió a contar desde 0, y
  esa resta daría una velocidad negativa (o una falsa).
- ventanas(filas, inicio, fin, ancho, por_pasos=None) -> list[dict]: ventanas de `ancho` segundos desde inicio hasta fin (la
  última, aunque quede incompleta, si dura al menos la mitad): {"min" (el centro, en minutos desde inicio, 2 decimales),
  "tokens_s" (tasa de «tokens»; si viene por_pasos, tasa de «pasos» × por_pasos), "temp" (media de temperature.gpu, 1
  decimal, None sin datos), "reloj" (mediana de clocks.sm), "potencia" (mediana de power.draw), "frenos" (los nombres de
  frenos() que aparecieron en la ventana, ordenados)}. Redondeados a 1 decimal.
- resumen(texto, carga, caso) VIENE DADO (léelo: usa tus cuatro funciones). Un dict de UNA corrida, con texto = el
  registro y carga = su carga.json (o None): corrida, config, a_la_vez, sensores, nota, cortada, minutos,
  puntos {s10, min1, min10, ultimo} en tokens/s, ultimo_min, retencion_pct, sostenido (tokens/s de los últimos 5 min),
  temp {reposo, max, p95_ultimos5, enfriar}, reloj {min1, ultimo}, potencia_w, power_limit {inicio, fin}, frenos {nombre: %
  del tiempo de carga}, deriva_s, errores, peticiones, criterio_sha256, curva (ventanas de VENTANA_S).
"""
from __future__ import annotations

import argparse
import math
import statistics
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (CAB_REGISTRO, CURVA, ENTRADA, FRENOS_BITS, carpeta, caso as leer_caso, escribir_json,  # noqa: E402
                         escribir_texto, leer_json, leer_texto, llave, secciones, valor)

ESQUEMA = "gpu-casa/curva v1"


def filas(lineas: list[str]) -> list[dict]:
    if not lineas:
        return []
    llaves = [llave(c) for c in lineas[0].split(",")]
    out = []
    for l in lineas[1:]:
        cols = l.split(",")
        if len(cols) != len(llaves):
            continue
        f = {k: valor(v) for k, v in zip(llaves, cols)}
        try:
            f["t"] = float(cols[0])
        except ValueError:
            continue
        for k in ("tokens", "pasos"):
            f[k] = float(f[k]) if isinstance(f.get(k), (int, float)) and not isinstance(f.get(k), bool) else None
        out.append(f)
    return out


def frenos(mascara) -> list[str]:
    if not mascara or isinstance(mascara, bool):
        return []
    out, bit = [], 1
    while bit <= mascara:
        if mascara & bit:
            out.append(FRENOS_BITS.get(bit, f"otro {bit:#x}"))
        bit <<= 1
    return out


def tasa(fs: list[dict], a: float, b: float, columna: str, por: float = 1) -> float | None:
    con = [f for f in fs if f.get(columna) is not None and f["t"] <= b]
    if not con:
        return None
    antes = [f for f in con if f["t"] <= a]
    ini = antes[-1] if antes else next((f for f in con if f["t"] >= a), None)
    fin = con[-1]
    if ini is None or fin["t"] <= ini["t"]:
        return None
    previo = ini[columna]
    for f in con:
        if f["t"] < ini["t"]:
            continue
        if f[columna] < previo:
            raise ValueError(f"el contador {columna} bajó de {previo:,.0f} a {f[columna]:,.0f} (t = {f['t']:.0f}): se reinició el motor a "
                             "media corrida. Esa resta daría una velocidad falsa: la corrida se repite")
        previo = f[columna]
    return (fin[columna] - ini[columna]) / (fin["t"] - ini["t"]) * por


def _num(xs):
    return [x for x in xs if isinstance(x, (int, float)) and not isinstance(x, bool)]


def _r(x):
    return None if x is None else round(x, 1)


def ventanas(fs: list[dict], inicio: float, fin: float, ancho: float, por_pasos: float | None = None) -> list[dict]:
    out, a = [], inicio
    while a < fin and (min(a + ancho, fin) - a) >= ancho / 2:
        b = min(a + ancho, fin)
        dentro = [f for f in fs if a <= f["t"] < b]
        ts = tasa(fs, a, b, "pasos", por_pasos) if por_pasos else tasa(fs, a, b, "tokens")
        temps, relojes, pot = _num(f.get("temperature.gpu") for f in dentro), _num(f.get("clocks.sm") for f in dentro), _num(f.get("power.draw") for f in dentro)
        out.append({"min": round(((a + b) / 2 - inicio) / 60, 2), "tokens_s": _r(ts),
                    "temp": _r(statistics.mean(temps)) if temps else None, "reloj": _r(statistics.median(relojes)) if relojes else None,
                    "potencia": _r(statistics.median(pot)) if pot else None,
                    "frenos": sorted({n for f in dentro for n in frenos(f.get("clocks_event_reasons.active"))})})
        a = b
    return out


def p95(xs):
    xs = sorted(_num(xs))
    return xs[math.ceil(0.95 * len(xs)) - 1] if xs else None


def resumen(texto: str, carga: dict | None, caso: dict) -> dict:
    sec = secciones(texto)
    meta = {}
    for l in sec.get("corrida", []):
        for par in (l.split(" ") if not l.startswith("nota=") else [l]):
            if "=" in par:
                k, v = par.split("=", 1)
                meta[k] = v
    fases = {l.split()[0]: float(l.split()[1]) for l in sec.get("fases", []) if len(l.split()) == 2}
    fs = filas(sec.get("registro", []))
    if "carga" not in fases or not fs:
        raise ValueError("el registro no tiene la marca «carga» o no tiene lecturas: ¿se cortó antes de empezar?")
    inicio = fases["carga"]
    cortada = "fin-carga" not in fases
    fin = fases.get("fin-carga", fs[-1]["t"])
    a_la_vez = int(meta.get("a_la_vez", 1))
    con_pasos = any(f["pasos"] is not None for f in fs)
    por_pasos = a_la_vez if con_pasos else None
    minutos = (fin - inicio) / 60
    durac = int(minutos)                         # minutos completos de carga
    minuto = lambda m: tasa(fs, inicio + (m - 1) * 60, inicio + m * 60, "tokens") if m <= durac else None  # noqa: E731
    s10 = tasa(fs, inicio, inicio + 10, "pasos", por_pasos) if con_pasos else tasa(fs, inicio, inicio + 10, "tokens")
    puntos = {"s10": _r(s10), "min1": _r(minuto(1)), "min10": _r(minuto(10)), "ultimo": _r(minuto(durac)) if durac >= 1 else None}
    carga_fs = [f for f in fs if inicio <= f["t"] < fin]
    ult5 = [f for f in carga_fs if f["t"] >= fin - 300]
    temps = lambda xs: [f.get("temperature.gpu") for f in xs]  # noqa: E731
    sensores = any(f.get("temperature.gpu") is not None for f in fs)
    cuenta = {}
    for f in carga_fs:
        for n in frenos(f.get("clocks_event_reasons.active")):
            cuenta[n] = cuenta.get(n, 0) + 1
    limites = _num(f.get("power.limit") for f in fs)
    deriva = None
    con_ts = [f for f in fs if isinstance(f.get("timestamp"), datetime)]
    if len(con_ts) >= 2:
        off = lambda f: f["timestamp"].timestamp() - f["t"]  # noqa: E731
        deriva = round(off(con_ts[-1]) - off(con_ts[0]), 2)
    ret = round(puntos["ultimo"] / puntos["min1"] * 100, 1) if puntos["min1"] and puntos["ultimo"] is not None else None
    reloj = lambda xs: _r(statistics.median(_num(f.get("clocks.sm") for f in xs))) if _num(f.get("clocks.sm") for f in xs) else None  # noqa: E731
    enfriar = [f for f in fs if f["t"] >= fin]
    return {
        "corrida": meta.get("corrida"), "config": meta.get("config"), "a_la_vez": a_la_vez, "sensores": sensores, "nota": meta.get("nota", ""),
        "cortada": cortada, "minutos": round(minutos, 2), "lecturas": len(carga_fs),
        "puntos": puntos, "ultimo_min": durac, "retencion_pct": ret,
        "sostenido": _r(tasa(fs, fin - 300, fin, "tokens")) if minutos >= 5 else None,
        "temp": {"reposo": _r(statistics.median(_num(temps(f for f in fs if f["t"] < inicio)))) if _num(temps(f for f in fs if f["t"] < inicio)) else None,
                 "max": max(_num(temps(carga_fs)), default=None), "p95_ultimos5": p95(temps(ult5)),
                 "enfriar": _num(temps(enfriar))[-1] if _num(temps(enfriar)) else None},
        "reloj": {"min1": reloj([f for f in carga_fs if f["t"] < inicio + 60]), "ultimo": reloj([f for f in carga_fs if f["t"] >= fin - 60])},
        "potencia_w": _r(statistics.median(_num(f.get("power.draw") for f in carga_fs))) if _num(f.get("power.draw") for f in carga_fs) else None,
        "power_limit": {"inicio": limites[0] if limites else None, "fin": limites[-1] if limites else None},
        "frenos": {n: round(k / len(carga_fs) * 100, 1) for n, k in sorted(cuenta.items())} if carga_fs else {},
        "deriva_s": deriva,
        "errores": carga.get("errores") if carga else None, "peticiones": carga.get("peticiones") if carga else None,
        "criterio_sha256": carga.get("criterio_sha256") if carga else None,
        "curva": ventanas(fs, inicio, fin, caso["VENTANA_S"]),
    }


# ---------------------------------------------------------------- plomería (viene dada)
def leer_corrida(base: Path, c: dict) -> dict:
    texto = leer_texto(base / "registro.txt")
    if not texto.startswith(CAB_REGISTRO):
        raise ValueError(f"{base / 'registro.txt'} no empieza con «{CAB_REGISTRO}»: ¿es la salida del registrador de esta estación?")
    r = resumen(texto, leer_json(base / "carga.json"), c)
    r["muestra"] = "MUESTRA" in texto.splitlines()[0]
    return r


def markdown(rs: list[dict]) -> str:
    out = ["# Calor y throttling: la curva (pipeline/curva.py)\n"]
    if any(r["muestra"] for r in rs):
        out.append("MUESTRA del kit: registros con la forma de los reales, escritos por un modelo térmico; no son de ninguna laptop.\n")
    for r in rs:
        p, t = r["puntos"], r["temp"]
        out.append(f"## {r['corrida']} · {r['config']} con {r['a_la_vez']} a la vez · {r['minutos']:.1f} min" + (" · SE CORTÓ" if r["cortada"] else ""))
        out.append(f"Nota: {r['nota'] or '—'}\n")
        pasos = [f"a los 10 s {p['s10']}", f"minuto 1 {p['min1']}"] + [f"minuto {m} {v}" for m, v in ((10, p["min10"]), (r["ultimo_min"], p["ultimo"]))
                                                                        if v is not None and m > 1 and not (m == 10 and r["ultimo_min"] == 10)]
        out.append("- Tokens/s: " + " → ".join(pasos) + (f" · retiene {r['retencion_pct']} %" if r["ultimo_min"] > 1 else " · (menos de 2 minutos: sin retención)")
                   + (f" · los últimos 5 min, {r['sostenido']}" if r["sostenido"] is not None else ""))
        if r["sensores"]:
            out.append(f"- Temperatura: reposo {t['reposo']} °C → máxima {t['max']} °C · p95 de los últimos 5 min {t['p95_ultimos5']} °C → al enfriar {t['enfriar']} °C")
            out.append(f"- Reloj de la GPU: {r['reloj']['min1']} MHz el minuto 1 → {r['reloj']['ultimo']} MHz el último · potencia (mediana) {r['potencia_w']} W"
                       f" · power.limit {r['power_limit']['inicio']} → {r['power_limit']['fin']} W")
            fr = ", ".join(f"{n} {v} %" for n, v in r["frenos"].items()) or "ninguno"
            out.append(f"- Frenos (en qué % de la carga estuvieron prendidos): {fr}")
            if any(n in r["frenos"] for n in ("hw_slowdown", "hw_power_brake_slowdown")) and (t["max"] or 0) < 75:
                out.append("- OJO: freno de hardware con la temperatura baja: sospecha de la alimentación (sin batería, el cargador), no del calor")
            out.append(f"- Reloj de Windows contra el de WSL: se separaron {r['deriva_s']} s en la corrida")
        else:
            out.append("- Sin sensores (el ensayo de tu Mac): solo el contador de tokens")
        out.append(f"- Preguntas: {r['peticiones']} · con error: {r['errores']}\n")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--registro", help="una carpeta con registro.txt (y carga.json): imprime y no escribe")
    a = ap.parse_args()
    c = leer_caso()
    try:
        if a.registro:
            print(markdown([leer_corrida(Path(a.registro), c)]))
            return
        faltan = [x for x in c["CORRIDAS"] if not (carpeta(x) / "registro.txt").exists()]
        if faltan:
            sys.exit(f"✗ faltan registros en entrada/: {', '.join(faltan)} (mac/calor.sh <corrida>)")
        rs = [leer_corrida(carpeta(x), c) for x in c["CORRIDAS"]]
    except ValueError as e:
        sys.exit(f"✗ {e}")
    md = markdown(rs)
    print(md)
    escribir_json(CURVA, {"esquema": ESQUEMA, "muestra": any(r["muestra"] for r in rs), "ventana_s": c["VENTANA_S"], "corridas": rs})
    escribir_texto(CURVA.with_suffix(".md"), md)
    print(f"→ {CURVA.name} y curva.md ({len(rs)} corridas, de {ENTRADA.name}/)")


if __name__ == "__main__":
    main()
