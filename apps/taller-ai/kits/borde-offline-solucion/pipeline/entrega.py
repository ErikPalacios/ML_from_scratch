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
    s = secciones(texto)
    cfg, t = kv(s.get("config", [])), kv(s.get("tiempos", []))
    filas = csv_lineas(s.get("linea", []))
    despues, rec = json_de(s.get("despues", [])), json_de(s.get("receptor", []))
    contar, revisar = despues.get("contar", {}), despues.get("revisar", {})
    arr = (contar.get("ultimos_arranques") or [{}])[-1]
    ra = next((a for a in rec.get("arranques", []) if a["arranque"].startswith(arr.get("arranque") or "-")), {})
    corte = [f for f in filas if f.get("fase") == "sin_red"]
    antes = [f for f in filas if f.get("fase") == "antes"]
    atraso_max = max((int(f["pendientes"]) for f in filas if f.get("pendientes", "").isdigit()), default=None)
    r = {"sin_red_s": num(cfg.get("sin_red_s")), "corte_s": num(t.get("corte_s")), "vaciar_s": num(t.get("vaciar_s")),
         "guardados_al_cortar": int(antes[-1]["guardados"]) if antes else None, "atraso_max": atraso_max,
         "eventos_banda": arr.get("eventos"), "seq_max": arr.get("seq_max"), "recibidos": ra.get("recibidos"),
         "huecos": ra.get("n_huecos"), "duplicados_ignorados": rec.get("duplicados_ignorados"),
         "integrity": revisar.get("integrity_check"), "red_cayo": any(f.get("red") == "no" for f in corte),
         "muestra": es_muestra(texto)}
    r["perdidos"] = r["huecos"]
    p = []
    if not ra:
        p.append("el receptor no tiene el arranque de la banda: ¿la Mac recibió algo? (### receptor)")
    if r["perdidos"] is None or r["perdidos"] > c["PERDIDOS_MAX"]:
        p.append(f"se perdieron {r['perdidos']} eventos (huecos de seq en la Mac): PERDIDOS_MAX es {c['PERDIDOS_MAX']}")
    if r["recibidos"] is not None and r["eventos_banda"] is not None and r["recibidos"] < r["eventos_banda"] - (contar.get("pendientes") or 0):
        p.append(f"la Mac tiene {r['recibidos']} de {r['eventos_banda']} eventos del arranque (y {contar.get('pendientes')} pendientes)")
    if r["vaciar_s"] is None:
        p.append("el atraso no se vació después de reconectar (### tiempos vaciar_s vacío)")
    elif r["vaciar_s"] > c["VACIAR_MAX_S"]:
        p.append(f"vaciar el atraso tardó {r['vaciar_s']} s: más de VACIAR_MAX_S ({c['VACIAR_MAX_S']})")
    if not r["red_cayo"]:
        p.append("durante el corte el enviador nunca vio la red caída (red=no): ¿se cortó de verdad?")
    if r["integrity"] != "ok":
        p.append(f"integrity_check dice «{r['integrity']}»")
    r["problemas"] = p
    return r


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
