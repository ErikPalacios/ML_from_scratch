"""La predicción: cuánta memoria de la GPU pide la ResNet-50 según el modo y el batch, bloque por bloque. Sin GPU y sin PyTorch.

    python pipeline/presupuesto.py                              # modelo.json + entrada/equipo.json + caso.env → prediccion.json y .md
    python pipeline/presupuesto.py --muestra victus15-rtx2050   # con otra ficha de muestra: solo imprime

Contrato:
- estaticos(parametros, buffers_bytes, modo, optimizador, bytes_valor) → dict en bytes con «pesos» (cada parámetro en
  bytes_valor bytes, más los buffers), «gradientes» (uno por parámetro, solo al entrenar) y «optimizador» (ESTADOS[optimizador]
  números por parámetro, solo al entrenar). modo es «inferencia» o «entrenamiento»; otro modo u optimizador → ValueError.
- bloques(modelo, modo, batch, caso) → dict en MiB (redondeados a 1 decimal; el total se suma sin redondear): windows
  (WINDOWS_MIB), contexto (CONTEXTO_MIB), pesos, gradientes, optimizador, activaciones (por imagen × batch: las guardadas para
  el backward al entrenar, el pico de inferencia al inferir), pytorch (pesos + gradientes + optimizador + activaciones),
  margen (MARGEN_PCT % de pytorch) y total.
- batch_maximo(modelo, modo, vram_mib, caso) → el batch más grande cuyo total cabe en vram_mib (0 si ni el 1 cabe).
- prediccion(modelo, ficha, caso, huellas) → el dict de prediccion.json: la GPU y su VRAM (de la ficha), para cada modo su
  batch máximo y una fila de bloques por cada batch de BATCHES_INFERENCIA o BATCHES_ENTRENAMIENTO, los supuestos usados y
  las huellas (sha256) de modelo.json y de la ficha.
- markdown(p) (ya hecha) → prediccion.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import FICHA, MIB, MODELO, MUESTRAS, PREDICCION, caso as leer_caso, escribir_json, escribir_texto, sha256_de  # noqa: E402

ESTADOS = {"sgd": 0, "sgd-momentum": 1, "adamw": 2}   # números que guarda el optimizador por cada parámetro
MODOS = ("inferencia", "entrenamiento")
SUPUESTOS = ("WINDOWS_MIB", "CONTEXTO_MIB", "MARGEN_PCT")


def estaticos(parametros: int, buffers_bytes: int, modo: str, optimizador: str, bytes_valor: int) -> dict:
    if modo not in MODOS:
        raise ValueError(f"modo «{modo}»: es inferencia o entrenamiento")
    if optimizador not in ESTADOS:
        raise ValueError(f"optimizador «{optimizador}»: conozco {', '.join(ESTADOS)}")
    entrena = modo == "entrenamiento"
    return {"pesos": parametros * bytes_valor + buffers_bytes,
            "gradientes": parametros * bytes_valor if entrena else 0,
            "optimizador": parametros * bytes_valor * ESTADOS[optimizador] if entrena else 0}


def bloques(modelo: dict, modo: str, batch: int, caso: dict) -> dict:
    e = estaticos(modelo["parametros"], modelo["buffers_bytes"], modo, caso["OPTIMIZADOR"], caso["BYTES_FP32"])
    por_imagen = modelo["activaciones_por_imagen"] if modo == "entrenamiento" else modelo["pico_inferencia_por_imagen"]
    b = {k: v / MIB for k, v in e.items()}
    b["activaciones"] = por_imagen * batch / MIB
    b["pytorch"] = b["pesos"] + b["gradientes"] + b["optimizador"] + b["activaciones"]
    b["margen"] = b["pytorch"] * caso["MARGEN_PCT"] / 100
    b["windows"], b["contexto"] = float(caso["WINDOWS_MIB"]), float(caso["CONTEXTO_MIB"])
    b["total"] = b["windows"] + b["contexto"] + b["pytorch"] + b["margen"]
    orden = ("windows", "contexto", "pesos", "gradientes", "optimizador", "activaciones", "pytorch", "margen", "total")
    return {"batch": batch, **{k: round(b[k], 1) for k in orden}, "_total": b["total"]}


def batch_maximo(modelo: dict, modo: str, vram_mib: float, caso: dict) -> int:
    fijo = bloques(modelo, modo, 0, caso)["_total"]
    por_foto = bloques(modelo, modo, 1, caso)["_total"] - fijo
    if fijo + por_foto > vram_mib:
        return 0
    b = int((vram_mib - fijo) // por_foto)
    while bloques(modelo, modo, b + 1, caso)["_total"] <= vram_mib:   # por si el redondeo de la división se quedó corto
        b += 1
    while b > 0 and bloques(modelo, modo, b, caso)["_total"] > vram_mib:
        b -= 1
    return b


def prediccion(modelo: dict, ficha: dict, caso: dict, huellas: dict) -> dict:
    vram = float(ficha["gpu"]["vram_mib"])
    modos = {}
    for modo, lista in (("inferencia", caso["BATCHES_INFERENCIA"]), ("entrenamiento", caso["BATCHES_ENTRENAMIENTO"])):
        filas = []
        for b in lista:
            f = bloques(modelo, modo, b, caso)
            f.pop("_total")
            filas.append({**f, "cabe": f["total"] <= vram})
        modos[modo] = {"batch_maximo": batch_maximo(modelo, modo, vram, caso), "filas": filas}
    return {"muestra": ficha.get("muestra", False), "gpu": ficha["gpu"]["nombre"], "vram_mib": vram, "optimizador": caso["OPTIMIZADOR"],
            "supuestos": {k: caso[k] for k in SUPUESTOS}, "modos": modos, "huellas": huellas}


def markdown(p: dict) -> str:
    de = "MUESTRA del kit (no es tu laptop)" if p["muestra"] else "tu laptop"
    s = [f"# La predicción · {p['gpu']} · {p['vram_mib']:.0f} MiB · {de}", "",
         f"Supuestos (caso.env, hasta medir): Windows {p['supuestos']['WINDOWS_MIB']} MiB, contexto de CUDA {p['supuestos']['CONTEXTO_MIB']} MiB, "
         f"margen {p['supuestos']['MARGEN_PCT']} %. Optimizador: {p['optimizador']}. Todo en MiB.", ""]
    for modo, m in p["modos"].items():
        s += [f"## {modo.capitalize()} · batch máximo: {m['batch_maximo']}", "",
              "| batch | Windows | contexto | pesos | gradientes | optimizador | activaciones | margen | total | ¿cabe? |",
              "|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|"]
        for f in m["filas"]:
            s.append(f"| {f['batch']} | {f['windows']} | {f['contexto']} | {f['pesos']} | {f['gradientes']} | {f['optimizador']} | "
                     f"{f['activaciones']} | {f['margen']} | {f['total']} | {'sí' if f['cabe'] else '**no**'} |")
        s.append("")
    return "\n".join(s)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--muestra", help="una ficha de mundo/muestras/fichas/ (sin .json): solo imprime")
    a = ap.parse_args()
    if not MODELO.exists():
        sys.exit("falta modelo.json: python pipeline/contar.py (paso 2)")
    c = leer_caso()
    modelo = json.loads(MODELO.read_text())
    pf = MUESTRAS / "fichas" / f"{a.muestra}.json" if a.muestra else FICHA
    p = prediccion(modelo, json.loads(pf.read_text()), c, {"modelo": sha256_de(MODELO), "equipo": sha256_de(pf)})
    md = markdown(p)
    print(md)
    if not a.muestra:
        escribir_json(PREDICCION, p)
        escribir_texto(PREDICCION.with_suffix(".md"), md + "\n")
        print(f"✓ {PREDICCION.name} y {PREDICCION.with_suffix('.md').name}")


if __name__ == "__main__":
    main()
