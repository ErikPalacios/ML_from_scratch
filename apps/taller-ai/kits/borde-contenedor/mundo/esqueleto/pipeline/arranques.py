"""¿Cuánto cuesta el primer arranque contra los demás? Lee las capturas de correr.sh de la Jetson (arranque-1: el volumen vacío,
construye el engine; arranque-2: lo reusa; arranque-sin-runtime: sin --runtime nvidia) y la de tu Mac (mac-arranque: sin GPU de
NVIDIA), y escribe arranques.json y arranques.md.

    python3 pipeline/arranques.py
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (ARRANQUES, ARRANQUES_N, ENTRADA, captura, caso, es_muestra, escribir_json, escribir_texto, kv,  # noqa: E402
                         leer_texto, secciones, sha256_de)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def leer(texto: str) -> dict:
    """Una captura de correr.sh (o de inspeccionar.sh) → {gpu_ok, tensorrt, cc, tarjeta, estado, llave, s_construir, s_arranque,
    engine_sha256, alto (su código o None), codigo (el de docker), oom, segundos (los de todo el docker run), volumen, muestra}.

    Las secciones que deja arranque.py: «### gpu», «### engine», «### arranque» (o «### alto» si paró); las de correr.sh:
    «### docker» (codigo, oom, segundos, volumen). El engine «construido» o «reusado» sale de «### arranque»."""
    raise NotImplementedError("paso 6: leer")


def comparar(a1: dict, a2: dict, sin: dict, mac: dict, c: dict) -> dict:
    """Los criterios. Devuelve {problemas: […], ahorro_s, veces_mas_rapido}.

    - arranque-1 construyó el engine y arranque-2 lo reusó, con la MISMA llave (mismo ONNX, TensorRT, GPU, precisión…)
    - arranque-2 tardó ≤ ARRANQUE_REUSO_MAX_S (s_arranque)
    - sin --runtime nvidia y en la Mac: «### alto» con el código 3 y docker terminó con ese mismo código
    - ninguno murió por memoria (OOMKilled)"""
    raise NotImplementedError("paso 6: comparar")


def todo(c: dict, carpeta: Path = ENTRADA) -> dict:
    rutas = {n: captura(n, carpeta) for n in (*ARRANQUES_N, "mac-arranque")}
    faltan = [n for n, p in rutas.items() if not p.exists()]
    if faltan:
        raise SystemExit(f"✗ faltan en {carpeta.name}/: {', '.join(f + '.txt' for f in faltan)}")
    a1, a2, sin, mac = (leer(leer_texto(rutas[n])) for n in (*ARRANQUES_N, "mac-arranque"))
    r = comparar(a1, a2, sin, mac, c)
    return {"esquema": "borde/arranques v1", "muestra": any(x["muestra"] for x in (a1, a2, sin)),
            "primero": a1, "segundo": a2, "sin_runtime": sin, "mac": mac, **r, "ok": not r["problemas"],
            "huellas": {f"{n}.txt": sha256_de(p) for n, p in rutas.items()}}


def markdown(r: dict) -> str:
    a1, a2 = r["primero"], r["segundo"]
    probs = "\n".join(f"- ✗ {p}" for p in r["problemas"]) or "- ✓ construye una vez, reusa siempre; sin GPU se detiene con su código"
    return f"""# Los arranques {'(MUESTRAS del kit)' if r['muestra'] else '(tu Jetson)'}

| Arranque | engine | s_construir | s_arranque | docker run (s) | código |
|---|---|---:|---:|---:|---:|
| 1: volumen vacío | {a1['estado']} | {a1['s_construir']} | {a1['s_arranque']} | {a1['segundos']} | {a1['codigo']} |
| 2: el mismo | {a2['estado']} | {a2['s_construir']} | {a2['s_arranque']} | {a2['segundos']} | {a2['codigo']} |
| sin --runtime nvidia | alto {r['sin_runtime']['alto']} | | | {r['sin_runtime']['segundos']} | {r['sin_runtime']['codigo']} |
| en la Mac (REAL) | alto {r['mac']['alto']} | | | {r['mac']['segundos']} | {r['mac']['codigo']} |

TensorRT {a1['tensorrt']} · compute capability {a1['cc']} · {a1['tarjeta']} · llave {a1['llave']}.
El segundo arranque ahorra {r['ahorro_s']} s ({r['veces_mas_rapido']}× más rápido).

{probs}
"""


def main() -> None:
    c = caso()
    r = todo(c)
    escribir_json(ARRANQUES, r)
    escribir_texto(ARRANQUES.with_suffix(".md"), markdown(r))
    print(f"{'✓' if r['ok'] else '✗'} primero {r['primero']['estado']} en {r['primero']['s_arranque']} s, segundo {r['segundo']['estado']} en "
          f"{r['segundo']['s_arranque']} s, sin runtime alto {r['sin_runtime']['alto']}{' (MUESTRAS)' if r['muestra'] else ''} → arranques.json, arranques.md")
    for p in r["problemas"]:
        print(f"  ✗ {p}")


if __name__ == "__main__":
    main()
