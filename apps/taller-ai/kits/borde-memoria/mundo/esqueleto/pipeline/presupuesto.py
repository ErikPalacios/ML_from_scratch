"""El presupuesto de la memoria: tu predicción (entrada/prediccion.json) contra lo medido por escalones en la Jetson
(entrada/escalones.txt), lo que queda libre con la pipeline de la estación 3 corriendo y si cabe un segundo engine.

    python3 pipeline/presupuesto.py        → presupuesto.json y presupuesto.md

Corre en tu Mac, solo con la biblioteca estándar. El contrato (lo revisa python3 verificar.py presupuesto):
  leer_escalones(texto) -> dict      la captura → {"sistema": {clave: texto}, "escalones": {nombre: {...}}, "muestra", "falso"}
  partidas(esc) -> dict              lo que costó cada pieza en MiB, como la caída de MemAvailable de un escalón al siguiente
  comparar(pred, part) -> list       predicho contra medido, por partida, con el error en MiB y en %
  segundo_engine(part, c) -> dict    ¿cabe otro engine en otro proceso (contexto + bibliotecas + engine) con MARGEN_MB de sobra?
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import ENTRADA, PREDICCION, PRESUPUESTO, captura, caso, escribir_json, escribir_texto, leer_texto, sha256_de  # noqa: E402

ESCALONES = ("reposo", "gstreamer", "cuda", "engine", "pipeline")
# Las partidas que se predicen. «bibliotecas» y «engine» se miden juntas (el escalón engine): TensorRT carga cuBLAS y cuDNN
# al deserializar el engine si sus tácticas los usan, y eso cuesta mucho más que el archivo del engine.
PARTIDAS_PRED = ("sistema", "gstreamer", "cuda", "bibliotecas", "engine", "resto_pipeline")
COMPARA = (("sistema", ("sistema",)), ("gstreamer", ("gstreamer",)), ("cuda", ("cuda",)),
           ("engine_y_bibliotecas", ("bibliotecas", "engine")), ("resto_pipeline", ("resto_pipeline",)))
KB = 1024.0   # kB de /proc/meminfo (son KiB) → MiB


def leer_escalones(texto: str) -> dict:
    """escalones.txt → por escalón: la media de la medida (MiB), /proc/meminfo como {clave: kB}, el «RAM usado» de tegrastats
    (MiB), el RSS de cada proceso (kB), el total de nvmap (kB, solo con sudo) y el resumen de camara.py (en pipeline)."""
    raise NotImplementedError("paso 3: leer_escalones")


def partidas(esc: dict) -> dict:
    """MiB que costó cada pieza: lo que bajó la medida (MemAvailable) de un escalón al siguiente. La pipeline corre sola (se
    apagó lo de antes), así que su total es reposo − pipeline, y «resto_pipeline» es lo que cuesta además de sus piezas (Python,
    numpy, los cuadros en cola). «libre» es lo que queda con la pipeline corriendo; «sistema», lo que no está libre en reposo."""
    raise NotImplementedError("paso 3: partidas")


def comparar(pred: dict, part: dict) -> list:
    """Una fila por partida: lo predicho (la suma de sus partidas de la predicción), lo medido, el error (medido − predicho) en
    MiB y en % de lo medido. La última fila es «libre»: lo que tu predicción dejaba libre (MemTotal − todo lo predicho)."""
    raise NotImplementedError("paso 3: comparar")


def segundo_engine(part: dict, c: dict) -> dict:
    """La estación 7 quiere dos engines a la vez. El caso seguro es otro proceso: paga su propio contexto de CUDA y sus
    bibliotecas (no se comparten entre procesos) además del engine. Cabe si lo libre alcanza para eso más MARGEN_MB."""
    raise NotImplementedError("paso 3: segundo_engine")


# ---------------------------------------------------------------- plomería (dada)
def revisar(esc: dict, c: dict) -> list:
    """Lo que hace que la captura no sirva para el presupuesto de la banda (no son errores de tu código)."""
    s, out = esc["sistema"], []
    if s.get("medida") != "MemAvailable":
        out.append(f"se midió {s.get('medida')} y no MemAvailable: MemFree no cuenta la page cache que Linux devuelve cuando hace "
                   "falta, y el presupuesto sale con cientos de MiB «gastados» que sí están disponibles")
    if s.get("default_target") != "multi-user.target":
        out.append(f"la Jetson arrancó con {s.get('default_target')}: el escritorio se come ≈ 800 MB (Hello AI World de NVIDIA) que la "
                   "banda no tiene; sudo systemctl set-default multi-user.target, reinicia y mide otra vez")
    if esc["falso"]:
        out.append("es la captura del contenedor (--falso): no es una medición")
    if set(esc["escalones"]) != set(ESCALONES):
        out.append(f"faltan escalones: {sorted(set(ESCALONES) - set(esc['escalones']))}")
    return out


def testigos(esc: dict) -> list:
    """Por escalón, los otros dos testigos: el «RAM usado» de tegrastats y NvMapMemUsed (lo que el driver nvmap le dio a la GPU,
    de /proc/meminfo, sin sudo), contra MemTotal − MemAvailable. No tienen que coincidir: cada uno cuenta distinto."""
    out = []
    for k in ESCALONES:
        e = esc["escalones"][k]
        mi = e["meminfo"]
        out.append({"escalon": k, "usado_mb": round((mi["MemTotal"] - mi.get("MemAvailable", 0)) / KB, 1),
                    "ram_tegrastats_mb": e["ram_tegra_mb"],
                    "nvmap_mb": round(mi["NvMapMemUsed"] / KB, 1) if "NvMapMemUsed" in mi else None,
                    "rss_mb": round(sum(e["rss_kb"].values()) / KB, 1)})
    return out


def todo(c: dict, ruta_esc: Path | None = None, ruta_pred: Path | None = None) -> dict:
    ruta_esc, ruta_pred = ruta_esc or captura("escalones"), ruta_pred or PREDICCION
    esc = leer_escalones(leer_texto(ruta_esc))
    pred = json.loads(ruta_pred.read_text())
    part = partidas(esc)
    return {"esquema": "borde/memoria-presupuesto v1", "muestra": esc["muestra"] or bool(pred.get("muestra")),
            "huellas": {"escalones.txt": sha256_de(ruta_esc), "prediccion.json": sha256_de(ruta_pred)},
            "partidas": part, "comparacion": comparar(pred, part), "segundo_engine": segundo_engine(part, c),
            "testigos": testigos(esc), "problemas": revisar(esc, c)}


def markdown(r: dict) -> str:
    s = ["# Presupuesto de la memoria" + (" (MUESTRAS)" if r["muestra"] else ""), "",
         "| partida | predicho (MiB) | medido (MiB) | error (MiB) | error (%) |", "|---|---:|---:|---:|---:|"]
    s += [f"| {f['partida']} | {f['predicho_mb']:,.0f} | {f['medido_mb']:,.0f} | {f['error_mb']:+,.0f} | {f['error_pct']:+.0f} |"
          for f in r["comparacion"]]
    g = r["segundo_engine"]
    s += ["", f"MemTotal {r['partidas']['memtotal_mb']:,.0f} MiB · la pipeline entera cuesta {r['partidas']['pipeline_total']:,.0f} MiB · "
              f"quedan **{g['libre_mb']:,.0f} MiB** libres con ella corriendo.", "",
          f"¿Un segundo engine en otro proceso? {g['otro_proceso_mb']:,.0f} MiB + margen {g['margen_mb']} → "
          + ("**cabe**" if g["cabe"] else "**no cabe**") + f" (sobran {g['sobra_mb']:,.0f} MiB). {g['mismo_proceso']}.", "",
          "| escalón | MemTotal − MemAvailable | tegrastats RAM | NvMapMemUsed | RSS del Dojo |", "|---|---:|---:|---:|---:|"]
    s += [f"| {t['escalon']} | {t['usado_mb']:,.0f} | {t['ram_tegrastats_mb']} | {t['nvmap_mb']} | {t['rss_mb']:,.0f} |" for t in r["testigos"]]
    if r["problemas"]:
        s += ["", "Problemas de la captura:"] + [f"- {p}" for p in r["problemas"]]
    return "\n".join(s) + "\n"


def main() -> None:
    r = todo(caso())
    escribir_json(PRESUPUESTO, r)
    escribir_texto(PRESUPUESTO.with_suffix(".md"), markdown(r))
    g = r["segundo_engine"]
    print(f"✓ presupuesto.json: libre {g['libre_mb']:,.0f} MiB con la pipeline · segundo engine {'cabe' if g['cabe'] else 'NO cabe'} "
          f"(sobran {g['sobra_mb']:,.0f}) · {len(r['problemas'])} problema(s)" + (" (MUESTRAS)" if r["muestra"] else ""))
    for p in r["problemas"]:
        print(f"  ✗ {p}")


if __name__ == "__main__":
    main()
