"""¿Se pierde algo si se va la red? Lee la captura de sin-red.sh de la Jetson (sin-red.txt) y la de tu Mac (mac-red.txt, la
misma prueba con Python 3.6 en Docker y docker network disconnect) y escribe entrega.json y entrega.md.

    python3 pipeline/entrega.py
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (ENTRADA, ENTREGA, captura, caso, csv_lineas, es_muestra, escribir_json, escribir_texto,  # noqa: E402
                         json_de, kv, leer_texto, secciones)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def entrega(texto: str, c: dict) -> dict:
    """Una captura de sin-red.sh → {sin_red_s, guardados_al_cortar, atraso_max, vaciar_s, eventos_banda, recibidos, huecos,
    duplicados_ignorados, integrity, red_volvio, perdidos, problemas: […], muestra}.

    Las secciones: «### config» (sin_red_s), «### linea» (el CSV t,fase,red,guardados,pendientes,…: fase antes, sin_red,
    vaciando, despues), «### tiempos» (corte_s, vaciar_s), «### despues» (el JSON de servicio.py revisar: contar y revisar) y
    «### receptor» (el JSON del /resumen de la Mac: arranques con recibidos, seq_min, seq_max y n_huecos).
    El arranque que cuenta es el último del buffer (contar.ultimos_arranques[-1]); en el receptor, el que empieza igual.

    Criterios:
    - perdidos = los huecos de ese arranque en el receptor (seq que la Mac nunca recibió) ≤ PERDIDOS_MAX (0)
    - lo que el buffer guardó de ese arranque = lo que la Mac recibió (eventos del arranque en el buffer contra recibidos)
    - el atraso se vació (vaciar_s no vacío) en ≤ VACIAR_MAX_S
    - durante el corte la red se vio caída (alguna fila sin_red con red=no) y el atraso creció
    - integrity_check ok"""
    raise NotImplementedError("paso 4: entrega")


# ---------------------------------------------------------------- plomería (dada)
def markdown(rs: dict) -> str:
    out = ["# Sin red: ¿se perdió algo?", ""]
    for nombre, r in rs.items():
        if r is None:
            out += [f"## {nombre}: falta la captura", ""]
            continue
        de = "MUESTRA del kit" if r["muestra"] else "REAL"
        out += [f"## {nombre} ({de})", "",
                f"- Corte de {r['corte_s']} s; atraso máximo {r['atraso_max']} eventos; se vació en {r['vaciar_s']} s.",
                f"- La banda guardó {r['eventos_banda']} eventos en este arranque (seq hasta {r['seq_max']}); la Mac recibió "
                f"{r['recibidos']}; huecos {r['huecos']}; duplicados ignorados {r['duplicados_ignorados']}.",
                f"- integrity_check: {r['integrity']}.", ""]
        out += [f"- ✗ {x}" for x in r["problemas"]] or ["- ✓ ningún evento perdido"]
        out.append("")
    return "\n".join(out)


def main() -> None:
    c = caso()
    rs = {}
    for nombre in ("sin-red", "mac-red"):
        p = captura(nombre, ENTRADA)
        rs[nombre] = entrega(leer_texto(p), c) if p.exists() else None
    if rs["sin-red"] is None:
        raise SystemExit("✗ falta entrada/sin-red.txt (la Jetson: bash ~/dojo/offline/sin-red.sh; o la MUESTRA del kit)")
    escribir_json(ENTREGA, rs)
    escribir_texto(ENTREGA.with_suffix(".md"), markdown(rs))
    for nombre, r in rs.items():
        if r:
            print(f"{nombre}: perdidos {r['perdidos']} · vaciar {r['vaciar_s']} s · {'✓' if not r['problemas'] else '✗ ' + r['problemas'][0]}")
    print(f"→ {ENTREGA.name} y {ENTREGA.with_suffix('.md').name}")


if __name__ == "__main__":
    main()
