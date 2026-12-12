"""La primera lectura de calor: lo que dejó wsl/carga.sh (nvidia-smi de los dos lados cada MUESTREO_S segundos, y los GFLOP/s de
cada corrida de nbody) → cuánto se calentó la GPU y si frenó. Paso 8 del Guiado.

    python3 pipeline/calor.py                              # entrada/calor-crudo.txt → calor.json y calor.md
    python3 pipeline/calor.py --muestra frena              # una de mundo/muestras/calor/: imprime y no escribe

Contrato (lo que revisa verificar.py):
- tabla(lineas) -> list[dict]. Las líneas de una sección windows o wsl: la primera es la cabecera de nvidia-smi --format=csv
  («temperature.gpu, power.draw [W], …»). Cada fila, un dict con la llave sin la unidad («power.draw») y el valor convertido:
  timestamp → datetime; números (con o sin su unidad: «80.12 W», «1680 MHz», «98 %») → float; «[N/A]», «[Not Supported]» o vacío →
  None; «Active» → True, «Not Active» → False; lo demás (pstate «P0»), texto. Una línea que no tiene tantas columnas como la
  cabecera se ignora (por ejemplo, un error de nvidia-smi).
- corridas(lineas, inicio) -> list[dict]: de la sección nbody, una por «=== corrida N · <fecha ISO>»: {"n", "s" (segundos desde
  inicio, la fase «carga»), "gflops" (de «= X single-precision GFLOP/s»)}. Una corrida sin GFLOP/s (falló) va con gflops None.
- resumen(sec, caso) -> dict, con sec = secciones del archivo (las mismas de revisar.secciones). Usa la tabla de FUENTE_CALOR
  ("windows" o "wsl"); si esa tabla no trae utilization.gpu en ninguna fila de la carga, ValueError que diga «utilization» (sin ese
  dato no se sabe si la GPU trabajó: dentro de WSL nvidia-smi no lo da). Si la carga duró menos de CARGA_MIN minutos (menos un
  muestreo), ValueError con «CARGA_MIN». Devuelve: fuente, minutos, temp {reposo, max, final_carga, enfriar}, potencia_w
  (mediana de la carga, None si no la hay), reloj {primer_min, ultimo_min} (medianas de clocks.sm), gflops {primer_min, ultimo_min}
  (medias de las corridas que empezaron en el primer y en el último minuto de la carga), caida_pct (de gflops, 1 decimal),
  frenos (los motivos de freno que estuvieron activos alguna vez en la carga: «hw_thermal_slowdown», …), sin_dato_wsl (los
  campos que la tabla de WSL dejó siempre en None) y veredicto: "frena" si caida_pct > CAIDA_MAX_PCT o hubo un freno térmico
  (hw_ o sw_thermal_slowdown); si no, "estable". Y temp_ojo: True si temp max >= TEMP_OJO.
- markdown(r) -> str: calor.md.
"""
from __future__ import annotations

import argparse
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import CALOR, CALOR_CRUDO, MUESTRAS, caso as leer_caso, escribir_json, escribir_texto, leer_texto, sha256_de  # noqa: E402
from revisar import secciones  # noqa: E402

ESQUEMA = "gpu-casa/calor v1"
FRENO = re.compile(r"clocks_(?:event|throttle)_reasons\.(\w+)")


def valor(v: str):
    v = v.strip()
    if v in ("", "[N/A]", "[Not Supported]", "N/A"):
        return None
    if v in ("Active", "Not Active"):
        return v == "Active"
    if re.fullmatch(r"\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}(\.\d+)?", v):
        return datetime.strptime(v.split(".")[0], "%Y/%m/%d %H:%M:%S")
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*(?:W|MHz|%|C)?", v)
    return float(m.group(1)) if m else v


def tabla(lineas: list[str]) -> list[dict]:
    if not lineas:
        return []
    llaves = [re.sub(r"\s*\[.*?\]$", "", c.strip()) for c in lineas[0].split(",")]
    out = []
    for l in lineas[1:]:
        cols = l.split(",")
        if len(cols) != len(llaves):
            continue
        out.append({k: valor(v) for k, v in zip(llaves, cols)})
    return out


def corridas(lineas: list[str], inicio: datetime) -> list[dict]:
    out = []
    for l in lineas:
        m = re.match(r"=== corrida (\d+) · (\S+)", l)
        if m:
            t = datetime.fromisoformat(m.group(2)).replace(tzinfo=None)
            out.append({"n": int(m.group(1)), "s": round((t - inicio).total_seconds(), 1), "gflops": None})
            continue
        g = re.search(r"= ([\d.]+) single-precision GFLOP/s", l)
        if g and out:
            out[-1]["gflops"] = float(g.group(1))
    return out


def fases(sec: dict) -> dict[str, datetime]:
    return {l.split()[0]: datetime.fromisoformat(l.split()[1]).replace(tzinfo=None) for l in sec.get("fases", []) if len(l.split()) == 2}


def mediana(xs):
    xs = [x for x in xs if isinstance(x, (int, float)) and not isinstance(x, bool)]
    return round(statistics.median(xs), 1) if xs else None


def resumen(sec: dict, caso: dict) -> dict:
    f = fases(sec)
    ini, fin = f["carga"], f["fin-carga"]
    filas = tabla(sec.get(caso["FUENTE_CALOR"], []))
    en = lambda a, b: [r for r in filas if isinstance(r.get("timestamp"), datetime) and a <= r["timestamp"] < b]  # noqa: E731
    carga = en(ini, fin)
    if not any(r.get("utilization.gpu") is not None for r in carga):
        raise ValueError(f"la tabla de «{caso['FUENTE_CALOR']}» no trae utilization.gpu durante la carga: sin ese dato no se sabe si la GPU "
                         "trabajó (dentro de WSL, nvidia-smi no lo da). FUENTE_CALOR=windows")
    minutos = (fin - ini).total_seconds() / 60
    if minutos < caso["CARGA_MIN"] - caso["MUESTREO_S"] / 60:
        raise ValueError(f"la carga duró {minutos:.1f} min y CARGA_MIN pide {caso['CARGA_MIN']}: el calor de una laptop se ve después de minutos")
    seg = lambda r: (r["timestamp"] - ini).total_seconds()  # noqa: E731
    ultimo = minutos * 60 - 60
    cs = corridas(sec.get("nbody", []), ini)
    g1 = [c["gflops"] for c in cs if c["gflops"] is not None and c["s"] < 60]
    g2 = [c["gflops"] for c in cs if c["gflops"] is not None and c["s"] >= ultimo]
    gf = {"primer_min": round(statistics.mean(g1), 1) if g1 else None, "ultimo_min": round(statistics.mean(g2), 1) if g2 else None}
    caida = round((gf["primer_min"] - gf["ultimo_min"]) / gf["primer_min"] * 100, 1) if g1 and g2 else None
    frenos = sorted({FRENO.match(k).group(1) for r in carga for k, v in r.items() if FRENO.match(k) and v is True})
    wsl = tabla(sec.get("wsl", []))
    sin_wsl = sorted(k for k in (wsl[0] if wsl else {}) if all(r.get(k) is None for r in wsl)) if wsl else ["(sin tabla de WSL)"]
    temps = lambda rs: [r.get("temperature.gpu") for r in rs]  # noqa: E731
    tmax = max((t for t in temps(carga) if t is not None), default=None)
    termico = any(x.endswith("thermal_slowdown") for x in frenos)
    return {
        "fuente": caso["FUENTE_CALOR"], "minutos": round(minutos, 1), "muestras": len(carga),
        "temp": {"reposo": mediana(temps(en(f["reposo"], ini))), "max": tmax,
                 "final_carga": mediana(temps([r for r in carga if seg(r) >= ultimo])), "enfriar": mediana(temps(en(fin, f["fin"])))},
        "potencia_w": mediana(r.get("power.draw") for r in carga),
        "reloj": {"primer_min": mediana(r.get("clocks.sm") for r in carga if seg(r) < 60),
                  "ultimo_min": mediana(r.get("clocks.sm") for r in carga if seg(r) >= ultimo)},
        "corridas": len(cs), "gflops": gf, "caida_pct": caida, "frenos": frenos, "sin_dato_wsl": sin_wsl,
        "veredicto": "frena" if termico or (caida is not None and caida > caso["CAIDA_MAX_PCT"]) else "estable",
        "temp_ojo": tmax is not None and tmax >= caso["TEMP_OJO"],
    }


def markdown(r: dict, muestra: bool) -> str:
    de = "una MUESTRA del kit (no es tu laptop)" if muestra else "tu laptop"
    t, g = r["temp"], r["gflops"]
    return "\n".join([
        f"# Calor · {r['veredicto']}" + (" · ojo con la temperatura" if r["temp_ojo"] else ""), "",
        f"De {de}, leído del nvidia-smi de {r['fuente']}: {r['minutos']} min de carga, {r['muestras']} lecturas, {r['corridas']} corridas de nbody.", "",
        f"- Temperatura: reposo {t['reposo']} °C → máximo {t['max']} °C (último minuto {t['final_carga']} °C) → enfriando {t['enfriar']} °C",
        f"- Potencia de la GPU (mediana): {r['potencia_w']} W",
        f"- Reloj de la GPU: {r['reloj']['primer_min']} MHz el primer minuto → {r['reloj']['ultimo_min']} MHz el último",
        f"- nbody: {g['primer_min']} GFLOP/s el primer minuto → {g['ultimo_min']} el último: cae {r['caida_pct']} %",
        f"- Frenos activos en algún momento: {', '.join(r['frenos']) or 'ninguno'}",
        f"- Lo que nvidia-smi dentro de WSL no dio: {', '.join(r['sin_dato_wsl']) or 'nada'}", ""])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--muestra", help="una de mundo/muestras/calor/ (sin .txt): imprime y no escribe nada")
    a = ap.parse_args()
    p = MUESTRAS / "calor" / f"{a.muestra}.txt" if a.muestra else CALOR_CRUDO
    if not p.exists():
        sys.exit(f"✗ no está {p.relative_to(RAIZ)}")
    try:
        texto = leer_texto(p)
        sec = secciones(texto)
        r = resumen(sec, leer_caso())
    except ValueError as e:
        sys.exit(f"✗ {e}")
    r = {"esquema": ESQUEMA, "muestra": "MUESTRA" in sec["cabecera"][0], "huella": sha256_de(p), **r}
    md = markdown(r, r["muestra"])
    print(md)
    if not a.muestra:
        escribir_json(CALOR, r)
        escribir_texto(CALOR.with_suffix(".md"), md)
        print("✓ calor.json y calor.md")


if __name__ == "__main__":
    main()
