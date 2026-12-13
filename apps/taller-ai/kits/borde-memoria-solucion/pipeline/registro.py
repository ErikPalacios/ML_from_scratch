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
    d = dict.fromkeys(TEGRA)
    if m := re.search(r"RAM (\d+)/(\d+)MB", linea):
        d["ram_mb"], d["ram_total_mb"] = int(m[1]), int(m[2])
    if m := re.search(r"SWAP (\d+)/(\d+)MB(?: \(cached (\d+)MB\))?", linea):
        d["swap_mb"], d["swap_total_mb"] = int(m[1]), int(m[2])
        d["swap_cache_mb"] = int(m[3]) if m[3] is not None else None
    if m := re.search(r"CPU \[([^\]]*)\]", linea):
        for i, nucleo in enumerate(m[1].split(",")[:4], start=1):
            if mm := re.match(r"\s*(\d+)%@(\d+)", nucleo):           # «off»: el núcleo está apagado (modo 5W) → vacío
                d[f"cpu{i}_pct"], d[f"cpu{i}_mhz"] = int(mm[1]), int(mm[2])
    if m := re.search(r"EMC_FREQ (\d+)%", linea):
        d["emc_pct"] = int(m[1])
    if m := re.search(r"GR3D_FREQ (\d+)%(?:@(\d+))?", linea):
        d["gr3d_pct"] = int(m[1])
        d["gr3d_mhz"] = int(m[2]) if m[2] else None             # sin sudo, tegrastats no da la frecuencia
    for nombre, valor in re.findall(r"\b([A-Za-z]+)@(-?\d+(?:\.\d+)?)C\b", linea):
        if nombre in TEMPS:
            d[TEMPS[nombre]] = float(valor)
    for nombre, ahora, prom in re.findall(r"\b([A-Z][A-Z0-9_]+) (\d+)/(\d+)\b", linea):
        if (r := RIELES.get(nombre)) == "pin":
            d["pin_mw"], d["pin_avg_mw"] = int(ahora), int(prom)
        elif r:
            d[f"{r}_mw"] = int(ahora)
    return d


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
    meta, columnas, filas, fin = {}, None, [], None
    lineas = texto.splitlines()
    for i, l in enumerate(lineas):
        if l.startswith("# fin"):
            fin = l[2:].strip()
        elif l.startswith("# ") and i > 0:
            k, _, v = l[2:].partition(" ")
            meta[k] = v.strip()
        elif l.startswith("t_s,"):
            columnas = l.split(",")
        elif columnas and l and l[0].isdigit():
            valores = l.split(",")
            if len(valores) == len(columnas):           # una fila cortada a la mitad (sin flush, un corte de luz) no cuenta
                filas.append({c: numero(v) for c, v in zip(columnas, valores)})
    return {"meta": meta, "columnas": columnas or [], "filas": filas, "fin": fin, "muestra": "MUESTRA" in (lineas[0] if lineas else "")}


def _tramo(filas: list, desde=None, hasta=None) -> list:
    return [f for f in filas if (desde is None or f["t_s"] >= desde) and (hasta is None or f["t_s"] < hasta)]


def por_minuto(filas: list, columna: str, desde: float = 0.0, hasta=None) -> list:
    """Agrupa una columna por minuto, contando desde «desde»: media, mínimo y máximo de lo que no es None."""
    grupos: dict[int, list] = {}
    for f in _tramo(filas, desde, hasta):
        if f.get(columna) is not None:
            grupos.setdefault(int((f["t_s"] - desde) // 60), []).append(f[columna])
    return [{"minuto": k, "n": len(v), "media": round(sum(v) / len(v), 2), "min": min(v), "max": max(v)} for k, v in sorted(grupos.items())]


def resumen(filas: list, desde=None, hasta=None) -> dict:
    """Lo que importa de un tramo del registro: picos de memoria, temperaturas máximas por zona (sin PMIC: en la Nano es un
    valor fijo), la de CPU/GPU (las que frenan), la potencia media de entrada, la carga media de la GPU y los topes de
    frecuencia (el del principio y el más bajo que se vio)."""
    t = _tramo(filas, desde, hasta)

    def col(c):
        return [f[c] for f in t if f.get(c) is not None]

    def maxi(c):
        v = col(c)
        return max(v) if v else None

    def media(c):
        v = col(c)
        return round(sum(v) / len(v), 1) if v else None

    def tope(c):
        v = col(c)
        return {"inicio": v[0], "min": min(v)} if v else {"inicio": None, "min": None}

    zonas = {z: maxi(f"temp_{z}") for z in ("cpu", "gpu", "pll", "ao", "thermal")}
    cg = [x for x in (zonas["cpu"], zonas["gpu"]) if x is not None]
    return {"filas": len(t), "segundos": round(t[-1]["t_s"] - t[0]["t_s"], 1) if t else 0.0,
            "ram_pico_mb": maxi("ram_mb"), "swap_pico_mb": maxi("swap_mb"), "temp_max": zonas,
            "temp_cpu_gpu_max": max(cg) if cg else None, "pin_media_mw": media("pin_mw"), "gr3d_media_pct": media("gr3d_pct"),
            "cpu_max_mhz": tope("cpu_max_mhz"), "gpu_max_mhz": tope("gpu_max_mhz")}


def main() -> None:
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else ENTRADA / "registrar-prueba.csv"
    r = leer_csv(leer_texto(p))
    print(f"{p.name}: {len(r['filas'])} filas · fin: {r['fin'] or 'SIN «# fin»: se cortó'}" + (" (MUESTRA)" if r["muestra"] else ""))
    for k in ("nvpmodel", "fan_target_pwm", "cpu_max_khz", "gpu_max_hz", "intervalo_ms"):
        print(f"  {k}: {r['meta'].get(k)}")
    print(" ", resumen(r["filas"]))


if __name__ == "__main__":
    main()
