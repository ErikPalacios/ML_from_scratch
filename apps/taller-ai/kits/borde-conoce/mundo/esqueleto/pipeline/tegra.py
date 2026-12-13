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
    raise NotImplementedError("paso 7: linea")


def filas(sec: dict) -> list[tuple[float, dict]]:
    raise NotImplementedError("paso 7: filas")


def resumen(sec: dict, c: dict) -> dict:
    raise NotImplementedError("paso 7: resumen")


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
