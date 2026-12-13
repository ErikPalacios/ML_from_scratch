"""La carga de 5 minutos: de lo que dejó carga.py (tegrastats y el voltaje de entrada) a carga.json y carga.md.

    python3 pipeline/tegra.py                     # entrada/carga-crudo.txt → carga.json y carga.md
    python3 pipeline/tegra.py --muestra micro-usb   # una captura de mundo/muestras/carga/, solo en pantalla

Contrato (lo que escribes tú, paso 7):
- linea(s) → un renglón de tegrastats en un dict:
    {"ram_mb": 1544, "ram_total_mb": 3956, "swap_mb": 0, "cpu_pct": [3, 2, 1, 0], "cpu_mhz": [102, 102, 102, 102],
     "gpu_pct": 0, "gpu_mhz": 76, "temps": {"PLL": 25.0, "CPU": 27.5, …}, "rieles": {"POM_5V_IN": [1199, 1199], …}}
  Un núcleo apagado («off», en el modo de 5 W) es None en cpu_pct y en cpu_mhz. Los rieles son [ahora, promedio] en mW.
- filas(sec) → [(t, dict de linea())] de la sección «tegrastats» («t=12.0 RAM …»), en orden.
- resumen(sec, c) → el dict de carga.json (abajo). Toma de la sección «fases» los segundos de cada fase, y:
    · si la carga duró menos de CARGA_MIN minutos → ValueError que diga «CARGA_MIN»;
    · si las filas no traen el riel RIEL_ENTRADA de caso.env → ValueError que diga ese nombre y los rieles que sí hay;
    · cpu_pct: el promedio de los núcleos prendidos durante la carga; temp_max: la más alta de CPU y GPU en toda la corrida;
      entrada_mw: promedio y máximo del riel de entrada en la carga; voltaje_min_mv: el mínimo de «voltaje» en la carga;
      avisos_kernel: el número de «nuevas» en «dmesg»;
    · veredicto: «la fuente se queda corta» si voltaje_min_mv < VOLTAJE_MIN_MV o hubo avisos del kernel; si no,
      «caliente» si temp_max ≥ TEMP_OJO; si no, «estable».
Ya hechas: markdown() y main().
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CARGA, CARGA_CRUDO, MUESTRAS, caso, escribir_json, escribir_texto, leer_texto, sha256_de  # noqa: E402
from pipeline.ficha import secciones  # noqa: E402


# ---------------------------------------------------------------- lo tuyo
def linea(s: str) -> dict:
    ram = re.search(r"RAM (\d+)/(\d+)MB", s)
    swap = re.search(r"SWAP (\d+)/(\d+)MB", s)
    cpu = re.search(r"CPU \[([^\]]*)\]", s)
    gpu = re.search(r"GR3D_FREQ (\d+)%(?:@(\d+))?", s)
    pct, mhz = [], []
    for nucleo in cpu.group(1).split(","):
        if nucleo.strip() == "off":
            pct.append(None)
            mhz.append(None)
        else:
            p, _, f = nucleo.partition("%@")
            pct.append(int(p))
            mhz.append(int(f))
    return {
        "ram_mb": int(ram.group(1)), "ram_total_mb": int(ram.group(2)),
        "swap_mb": int(swap.group(1)) if swap else 0,
        "cpu_pct": pct, "cpu_mhz": mhz,
        "gpu_pct": int(gpu.group(1)), "gpu_mhz": int(gpu.group(2)) if gpu and gpu.group(2) else None,
        "temps": {k: float(v) for k, v in re.findall(r"\b([A-Za-z]+)@(-?[\d.]+)C\b", s)},
        "rieles": {k: [int(a), int(b)] for k, a, b in re.findall(r"\b([A-Z][A-Z0-9_]+) (\d+)/(\d+)\b", s)
                   if k not in ("RAM", "SWAP", "IRAM")},
    }


def filas(sec: dict) -> list[tuple[float, dict]]:
    out = []
    for l in sec.get("tegrastats", []):
        t, _, resto = l.partition(" ")
        out.append((float(t[2:]), linea(resto)))
    return out


def resumen(sec: dict, c: dict) -> dict:
    fases = {p[0]: (float(p[1]), float(p[2])) for p in (l.split() for l in sec["fases"])}
    ini, fin = fases["carga"]
    if (fin - ini) / 60 < c["CARGA_MIN"]:
        raise ValueError(f"la carga duró {(fin - ini) / 60:.1f} min y caso.env pide CARGA_MIN={c['CARGA_MIN']}: el calor y la "
                         "fuente se ven después de minutos. Corre carga.py otra vez, con sus minutos.")
    fs = filas(sec)
    riel = c["RIEL_ENTRADA"]
    if not any(riel in f["rieles"] for _, f in fs):
        hay = sorted({k for _, f in fs for k in f["rieles"]})
        raise ValueError(f"tegrastats no trae el riel {riel} (RIEL_ENTRADA de caso.env); trae {hay}")
    carga = [f for t, f in fs if ini <= t <= fin]
    nucleos = [p for f in carga for p in f["cpu_pct"] if p is not None]
    temps = [v for _, f in fs for k, v in f["temps"].items() if k in ("CPU", "GPU")]
    ent = [f["rieles"][riel][0] for f in carga if riel in f["rieles"]]
    volts = []
    for l in sec.get("voltaje", []):
        m = re.match(r"t=([\d.]+) mV=(\d+)", l)
        if m and ini <= float(m.group(1)) <= fin:
            volts.append(int(m.group(2)))
    avisos = int(next((l.split()[1] for l in sec.get("dmesg", []) if l.startswith("nuevas ")), "0"))
    r = {
        "minutos": round((fin - ini) / 60, 1),
        "filas": len(fs),
        "cpu_pct": round(sum(nucleos) / len(nucleos), 1),
        "nucleos": max(sum(p is not None for p in f["cpu_pct"]) for f in carga),
        "ram_reposo_mb": fs[0][1]["ram_mb"],
        "ram_total_mb": fs[0][1]["ram_total_mb"],
        "temp_max": max(temps),
        "entrada_mw": {"promedio": round(sum(ent) / len(ent)), "max": max(ent)},
        "voltaje_min_mv": min(volts) if volts else None,
        "avisos_kernel": avisos,
    }
    if (r["voltaje_min_mv"] is not None and r["voltaje_min_mv"] < c["VOLTAJE_MIN_MV"]) or avisos:
        r["veredicto"] = "la fuente se queda corta"
    elif r["temp_max"] >= c["TEMP_OJO"]:
        r["veredicto"] = "caliente"
    else:
        r["veredicto"] = "estable"
    return r


# ---------------------------------------------------------------- ya hechas
def markdown(r: dict, muestra: bool) -> str:
    return "\n".join([
        f"# 5 minutos de carga{' · MUESTRA del kit' if muestra else ''}",
        "",
        f"- **Veredicto:** {r['veredicto']}",
        f"- **CPU:** {r['nucleos']} núcleos al {r['cpu_pct']} % durante {r['minutos']} min ({r['filas']} lecturas de tegrastats)",
        f"- **Memoria en reposo:** {r['ram_reposo_mb']:,} de {r['ram_total_mb']:,} MB",
        f"- **Temperatura máxima (CPU o GPU):** {r['temp_max']} °C",
        f"- **Entrada de 5 V:** {r['entrada_mw']['promedio']:,} mW en promedio, {r['entrada_mw']['max']:,} mW de máximo; "
        f"el voltaje más bajo, {r['voltaje_min_mv']} mV",
        f"- **Avisos del kernel (sobrecorriente o bajo voltaje):** {r['avisos_kernel']}",
        "",
    ])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--muestra", help="una captura de mundo/muestras/carga/")
    a = ap.parse_args()
    c = caso()
    p = MUESTRAS / "carga" / f"{a.muestra}.txt" if a.muestra else CARGA_CRUDO
    texto = leer_texto(p)
    muestra = "MUESTRA" in texto.split("\n", 1)[0]
    r = resumen(secciones(texto), c)
    print(markdown(r, muestra))
    if not a.muestra:
        escribir_json(CARGA, {"huella": sha256_de(CARGA_CRUDO), "muestra": muestra, **r})
        escribir_texto(CARGA.with_suffix(".md"), markdown(r, muestra))
        print(f"✓ carga.json y carga.md{' (MUESTRA del kit)' if muestra else ''}")


if __name__ == "__main__":
    main()
