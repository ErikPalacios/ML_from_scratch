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
    raise NotImplementedError("paso 8: tabla")


def corridas(lineas: list[str], inicio: datetime) -> list[dict]:
    raise NotImplementedError("paso 8: corridas")


def fases(sec: dict) -> dict[str, datetime]:
    return {l.split()[0]: datetime.fromisoformat(l.split()[1]).replace(tzinfo=None) for l in sec.get("fases", []) if len(l.split()) == 2}


def mediana(xs):
    xs = [x for x in xs if isinstance(x, (int, float)) and not isinstance(x, bool)]
    return round(statistics.median(xs), 1) if xs else None


def resumen(sec: dict, caso: dict) -> dict:
    raise NotImplementedError("paso 8: resumen")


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
