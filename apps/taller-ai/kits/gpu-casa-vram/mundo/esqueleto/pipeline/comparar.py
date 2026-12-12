"""Tu predicción contra lo medido en la laptop: bloque por bloque, batch por batch. Sin GPU y sin PyTorch.

    python pipeline/comparar.py                              # entrada/medicion-cruda.txt + modelo.json + caso.env → comparacion.json y .md
    python pipeline/comparar.py --muestra victus15-rtx2050   # una medición de mundo/muestras/medicion/: solo imprime

Contrato:
- smi(linea) → {nombre, total_mib, usado_mib, driver}: una línea de nvidia-smi --query-gpu=name,memory.total,memory.used,
  driver_version --format=csv,noheader («NVIDIA GeForce RTX 2060, 6144 MiB, 312 MiB, 621.47»). Otra cosa → ValueError.
- tabla(lineas) → una lista de dicts: la primera línea es el encabezado; «batch» es entero, «etapa» texto, lo demás float.
- medicion(sec) → dict con versiones (las líneas clave=valor), windows y wsl (smi de su primera línea), windows_despues,
  etapas, inferencia y entrenamiento (tablas) y oom (batch: entero o None; mensaje: texto o None). Si es un ensayo en CPU, o le
  falta «etapas» o «entrenamiento» (medir.py no terminó), ValueError.
- comparar(med, modelo, caso) → dict:
  · windows_mib: lo que Windows ya ocupaba antes del contenedor (la tabla de Windows).
  · contexto_mib: en la etapa «contexto», usado − windows_mib − reserved: lo que apartó CUDA fuera de PyTorch.
  · inferencia y entrenamiento: una fila por batch medido con predicho (la parte de PyTorch de presupuesto.bloques, sin
    margen), medido (max_allocated), error_pct ((predicho − medido) / medido × 100, 1 decimal), reservado (max_reserved) y
    fuera (usado − windows_mib − reserved: lo que no es de PyTorch en ese momento).
  · batch_maximo: predicho (con caso.env), recalculado (con windows_mib y contexto_mib medidos en vez de los supuestos),
    medido (el batch de entrenamiento más grande que cupo) y oom (el que no cupo, o None).
  · recomendado: el batch de entrenamiento medido más grande que deja libres al menos LIBRE_MIN_MIB en su pico
    (total − windows_mib − contexto_mib − max_reserved).
  · dentro: si todas las filas tienen |error_pct| ≤ TOLERANCIA_PCT.
- markdown(c) (ya hecha) → comparacion.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (COMPARACION, MEDICION_CRUDA, MODELO, MUESTRAS, PREDICCION, caso as leer_caso, escribir_json,  # noqa: E402
                         escribir_texto, leer_texto, secciones, sha256_de)
import presupuesto  # noqa: E402

SMI = re.compile(r"^(?P<nombre>[^,]+), (?P<total>\d+) MiB, (?P<usado>\d+) MiB, (?P<driver>[\d.]+)$")


def smi(linea: str) -> dict:
    raise NotImplementedError("paso 5: smi")


def tabla(lineas: list[str]) -> list[dict]:
    raise NotImplementedError("paso 5: tabla")


def medicion(sec: dict) -> dict:
    raise NotImplementedError("paso 5: medicion")


def comparar(med: dict, modelo: dict, caso: dict) -> dict:
    raise NotImplementedError("paso 5: comparar")


def markdown(c: dict, muestra: bool, gpu: str) -> str:
    de = "MUESTRA del kit (no es tu laptop)" if muestra else "tu laptop"
    b = c["batch_maximo"]
    s = [f"# Predicción contra medición · {gpu} · {de}", "",
         f"- Windows ya ocupaba **{c['windows_mib']:.0f} MiB** antes de correr nada; el contexto de CUDA apartó **{c['contexto_mib']:.0f} MiB**.",
         f"- Batch máximo al entrenar: predicho **{b['predicho']}** (con los supuestos), recalculado **{b['recalculado']}** (con lo medido), "
         f"medido **{b['medido']}**" + (f", y el **{b['oom']}** ya no cupo (OOM)." if b["oom"] else ", sin OOM en la escalera."),
         f"- Para la estación 4: batch **{c['recomendado']}** (deja libres al menos lo de LIBRE_MIN_MIB en su pico).",
         f"- La cuenta {'cae dentro de la tolerancia' if c['dentro'] else '**se sale de la tolerancia**'} en todas las filas.", ""]
    for modo in ("inferencia", "entrenamiento"):
        s += [f"## {modo.capitalize()}", "", "| batch | predicho (PyTorch) | medido (max allocated) | error | max reserved | fuera de PyTorch |",
              "|---:|---:|---:|---:|---:|---:|"]
        s += [f"| {f['batch']} | {f['predicho']} | {f['medido']} | {f['error_pct']:+.1f} % | {f['reservado']} | {f['fuera']} |" for f in c[modo]]
        s.append("")
    return "\n".join(s)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--muestra", help="una medición de mundo/muestras/medicion/ (sin .txt): solo imprime")
    a = ap.parse_args()
    if not MODELO.exists():
        sys.exit("falta modelo.json: python pipeline/contar.py (paso 2)")
    c = leer_caso()
    modelo = json.loads(MODELO.read_text())
    p = MUESTRAS / "medicion" / f"{a.muestra}.txt" if a.muestra else MEDICION_CRUDA
    texto = leer_texto(p)
    med = medicion(secciones(texto))
    r = comparar(med, modelo, c)
    muestra = "MUESTRA" in texto.splitlines()[0]
    md = markdown(r, muestra, med["versiones"].get("gpu", med["windows"]["nombre"]))
    print(md)
    if not a.muestra:
        huellas = {"medicion": sha256_de(MEDICION_CRUDA), "modelo": sha256_de(MODELO),
                   "prediccion": sha256_de(PREDICCION) if PREDICCION.exists() else None}
        escribir_json(COMPARACION, {"muestra": muestra, **r, "huellas": huellas})
        escribir_texto(COMPARACION.with_suffix(".md"), md + "\n")
        print(f"✓ {COMPARACION.name} y {COMPARACION.with_suffix('.md').name}")


if __name__ == "__main__":
    main()
