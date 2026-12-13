"""Lee lo que deja el registrador de la Jetson (jetson/registrar.py): una línea cruda de tegrastats, el CSV entero, y lo resume
por minuto. Lo usan presupuesto.py, swap.py y energia.py. Corre en tu Mac, solo con la biblioteca estándar.

    python3 pipeline/registro.py                       # resume entrada/registrar-prueba.csv
    python3 pipeline/registro.py entrada/sostenido-m0-ven.csv

El contrato (lo revisa python3 verificar.py registro):
  parsear(linea) -> dict          una línea de tegrastats → {columna de TEGRA: número o None}; acepta lo que venga antes de «RAM»
                                  (el «t=12.0 » del registrador o una fecha), núcleos «off», GR3D_FREQ/EMC_FREQ sin «@MHz»
                                  (tegrastats sin sudo) y los rieles en cualquier orden. Nunca truena.
  leer_csv(texto) -> dict         {"meta": {clave: texto}, "columnas": [...], "filas": [{columna: float o None}], "fin": texto o None,
                                  "muestra": bool}
  por_minuto(filas, columna, desde=0.0, hasta=None) -> list   [{"minuto", "n", "media", "min", "max"}] con las filas de
                                  desde ≤ t_s < hasta, el minuto 0 empieza en «desde»; sin filas → lista vacía; None no cuenta
  resumen(filas, desde=None, hasta=None) -> dict                lo que importa de un tramo (ver la función)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ENTRADA, leer_texto  # noqa: E402

TEGRA = ["ram_mb", "ram_total_mb", "swap_mb", "swap_total_mb", "swap_cache_mb",
         "cpu1_pct", "cpu2_pct", "cpu3_pct", "cpu4_pct", "cpu1_mhz", "cpu2_mhz", "cpu3_mhz", "cpu4_mhz",
         "emc_pct", "gr3d_pct", "gr3d_mhz", "temp_cpu", "temp_gpu", "temp_pll", "temp_ao", "temp_thermal", "temp_pmic",
         "pin_mw", "pin_avg_mw", "pgpu_mw", "pcpu_mw"]
TOPES = ["cpu_max_mhz", "gpu_max_mhz"]            # de /sys, no de tegrastats: los pone registrar.py al final de cada fila
COLUMNAS = ["t_s"] + TEGRA + TOPES
TEMPS = {"CPU": "temp_cpu", "GPU": "temp_gpu", "PLL": "temp_pll", "AO": "temp_ao", "thermal": "temp_thermal", "PMIC": "temp_pmic"}
RIELES = {"POM_5V_IN": "pin", "VDD_IN": "pin", "POM_5V_GPU": "pgpu", "VDD_GPU": "pgpu", "POM_5V_CPU": "pcpu", "VDD_CPU": "pcpu"}


def parsear(linea: str) -> dict:
    """Una línea de tegrastats → {columna: número o None}. Lo que no viene queda en None (no 0: un 0 sería una medición)."""
    raise NotImplementedError("paso 2: parsear")


def numero(s: str):
    s = s.strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def leer_csv(texto: str) -> dict:
    """El CSV de registrar.py: las líneas «# clave valor» de arriba (meta), la cabecera, las filas y el «# fin …» de abajo."""
    raise NotImplementedError("paso 2: leer_csv")


def _tramo(filas: list, desde=None, hasta=None) -> list:
    return [f for f in filas if (desde is None or f["t_s"] >= desde) and (hasta is None or f["t_s"] < hasta)]


def por_minuto(filas: list, columna: str, desde: float = 0.0, hasta=None) -> list:
    """Agrupa una columna por minuto, contando desde «desde»: media, mínimo y máximo de lo que no es None."""
    raise NotImplementedError("paso 5: por_minuto")


def resumen(filas: list, desde=None, hasta=None) -> dict:
    """Lo que importa de un tramo del registro: picos de memoria, temperaturas máximas por zona (sin PMIC: en la Nano es un
    valor fijo), la de CPU/GPU (las que frenan), la potencia media de entrada, la carga media de la GPU y los topes de
    frecuencia (el del principio y el más bajo que se vio)."""
    raise NotImplementedError("paso 5: resumen")


def main() -> None:
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else ENTRADA / "registrar-prueba.csv"
    r = leer_csv(leer_texto(p))
    print(f"{p.name}: {len(r['filas'])} filas · fin: {r['fin'] or 'SIN «# fin»: se cortó'}" + (" (MUESTRA)" if r["muestra"] else ""))
    for k in ("nvpmodel", "fan_target_pwm", "cpu_max_khz", "gpu_max_hz", "intervalo_ms"):
        print(f"  {k}: {r['meta'].get(k)}")
    print(" ", resumen(r["filas"]))


if __name__ == "__main__":
    main()
