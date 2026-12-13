"""Pasos 6 y 7: lo que no se puede cambiar y lo que sí. Lee el intento de cambiar el límite de potencia (entrada/pl.txt) y las
corridas de curva.json, las juzga con el CRITERIO escrito antes de medir (caso.env y CRITERIO.md) y elige la configuración
estable: la que usa la estación 8.

    python3 pipeline/estable.py        # curva.json + entrada/pl.txt → estable.json y estable.md

Contrato:
- leer_pl(texto) -> dict, de entrada/pl.txt (lo que dejó windows/pl.ps1): {"admin" (True/False, de «admin=…»), "antes_w",
  "pedido_w" (de «antes=N pedido=M»), "despues_w" (la columna power.limit de «limites-despues», sin « W»), "cambio" (despues
  distinto de antes), "windows" y "wsl" (lo que dijo cada intento, sus líneas unidas con « / »), "se_pudo" (cambio es True:
  solo el número lo prueba, no el «All done.»), "termico" (de la sección temperatura: {"slowdown", "shutdown",
  "max_operating", "target"} en °C, de las líneas «GPU Slowdown Temp», «GPU Shutdown Temp», «GPU Max Operating Temp» y
  «GPU Target Temperature»; None las que digan N/A o no estén)}.
- cumple(r, crit, c) -> list[str]: por qué la corrida r (un resumen de curva.json) NO es estable (vacía si lo es): se cortó o
  duró menos que DURACION_MIN; retencion_pct < RETENCION_MIN_PCT (o sin dato); sin temperatura, o p95 de los últimos 5 min >
  TEMP_MAX_C; errores > ERRORES_MAX (o sin carga.json). Cada razón con su número.
- elegir(rs, crit, huella) -> {"corrida", "config", "a_la_vez", "sostenido", "temp_p95", "por_que", "descartadas": [{"corrida",
  "razon"}], "cerca"}. Fuera las que no cumplen y las medidas con otro criterio (criterio_sha256 distinto de huella). Gana la
  de mayor «sostenido»; si la segunda queda a menos de EMPATE_PCT % de la primera, la de menor temp p95. Sin ninguna:
  corrida None, y «cerca» = la corrida con mayor retencion_pct (la que más se acercó), para decir qué palanca sigue.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CAB_PL, CURVA, ESTABLE, INFORME_A6, PL, caso, criterio, escribir_json, escribir_texto, huella_criterio, leer_json, leer_texto, secciones  # noqa: E402

ESQUEMA = "gpu-casa/estable v1"


def _w(s: str):
    m = re.search(r"(-?\d+(?:\.\d+)?)", s or "")
    return float(m.group(1)) if m else None


def leer_pl(texto: str) -> dict:
    sec = secciones(texto)
    admin = any(l.strip().lower() == "admin=true" for l in sec.get("quien", []))
    pedido = " ".join(sec.get("pl-pedido", []))
    antes, pide = re.search(r"antes=(\S+)", pedido), re.search(r"pedido=(\S+)", pedido)
    desp = sec.get("limites-despues", [])
    despues = None
    if len(desp) >= 2:
        cab = [c.strip() for c in desp[0].split(",")]
        fila = [c.strip() for c in desp[1].split(",")]
        if "power.limit [W]" in cab and len(fila) == len(cab):
            despues = _w(fila[cab.index("power.limit [W]")])
    antes_w = _w(antes.group(1)) if antes else None
    termico = {}
    for k, patron in (("slowdown", r"GPU Slowdown Temp"), ("shutdown", r"GPU Shutdown Temp"), ("max_operating", r"GPU Max Operating Temp"),
                      ("target", r"GPU Target Temperature")):
        l = next((x for x in sec.get("temperatura", []) if re.search(patron, x)), None)
        termico[k] = _w(l.split(":", 1)[1]) if l and ":" in l else None
    cambio = antes_w is not None and despues is not None and round(despues) != round(antes_w)
    return {"admin": admin, "antes_w": antes_w, "pedido_w": _w(pide.group(1)) if pide else None, "despues_w": despues, "cambio": cambio,
            "windows": " / ".join(sec.get("pl-windows", [])), "wsl": " / ".join(sec.get("pl-wsl", [])), "se_pudo": cambio, "termico": termico}


def cumple(r: dict, crit: dict, c: dict) -> list[str]:
    out = []
    if r["cortada"] or r["minutos"] < c["DURACION_MIN"] - 0.1:
        out.append(f"duró {r['minutos']:.1f} min y el criterio pide {c['DURACION_MIN']}" + (" (se cortó)" if r["cortada"] else ""))
    if r["retencion_pct"] is None:
        out.append("sin tokens/s del minuto 1 o del último")
    elif r["retencion_pct"] < crit["RETENCION_MIN_PCT"]:
        out.append(f"retiene {r['retencion_pct']} % de lo del minuto 1 (< {crit['RETENCION_MIN_PCT']} %)")
    t = r["temp"]["p95_ultimos5"]
    if t is None:
        out.append("sin temperatura (¿registro sin sensores?)")
    elif t > crit["TEMP_MAX_C"]:
        out.append(f"p95 de la temperatura en los últimos 5 min: {t:.0f} °C (> {crit['TEMP_MAX_C']} °C)")
    if r["errores"] is None:
        out.append("sin carga.json: no se sabe si fallaron preguntas")
    elif r["errores"] > crit["ERRORES_MAX"]:
        out.append(f"{r['errores']} preguntas con error (> {crit['ERRORES_MAX']})")
    return out


def elegir(rs: list[dict], crit: dict, huella: str) -> dict:
    c = caso()
    desc, buenas = [], []
    for r in rs:
        if r.get("criterio_sha256") != huella:
            desc.append({"corrida": r["corrida"], "razon": "se midió con otro criterio (su huella no es la de hoy)"})
            continue
        malas = cumple(r, crit, c)
        if malas:
            desc.append({"corrida": r["corrida"], "razon": "; ".join(malas)})
        else:
            buenas.append(r)
    if not buenas:
        cerca = max((r for r in rs if r["retencion_pct"] is not None), key=lambda r: r["retencion_pct"], default=None)
        return {"corrida": None, "config": None, "a_la_vez": None, "sostenido": None, "temp_p95": None,
                "por_que": "ninguna corrida pasa el criterio", "descartadas": desc, "cerca": cerca["corrida"] if cerca else None}
    buenas.sort(key=lambda r: -r["sostenido"])
    g = buenas[0]
    por = f"pasa el criterio y sostiene {g['sostenido']} tokens/s en los últimos 5 min"
    if len(buenas) > 1 and buenas[1]["sostenido"] >= g["sostenido"] * (1 - crit["EMPATE_PCT"] / 100) \
            and buenas[1]["temp"]["p95_ultimos5"] < g["temp"]["p95_ultimos5"]:
        g, otra = buenas[1], g
        por = f"empata con {otra['corrida']} (a menos de {crit['EMPATE_PCT']} %) y va más fría ({g['temp']['p95_ultimos5']:.0f} contra {otra['temp']['p95_ultimos5']:.0f} °C)"
    for r in buenas:
        if r is not g:
            desc.append({"corrida": r["corrida"], "razon": f"pasa, pero sostiene {r['sostenido']} tokens/s contra {g['sostenido']}"})
    return {"corrida": g["corrida"], "config": g["config"], "a_la_vez": g["a_la_vez"], "sostenido": g["sostenido"],
            "temp_p95": g["temp"]["p95_ultimos5"], "por_que": por, "descartadas": desc, "cerca": None}


# ---------------------------------------------------------------- plomería (viene dada)
def markdown(t: dict) -> str:
    p, d = t["pl"], t["decision"]
    out = ["# Calor y throttling: la configuración estable (pipeline/estable.py)\n"]
    if t["muestra"]:
        out.append("MUESTRA del kit: corridas y límite de potencia con la forma de los reales; no son de ninguna laptop.\n")
    out.append("## Lo que no se puede cambiar: el límite de potencia\n")
    if p:
        out.append(f"- power.limit antes: {p['antes_w']} W · se pidió {p['pedido_w']} W · después: {p['despues_w']} W → "
                   + ("**cambió** (pl.ps1 lo regresó al de antes)" if p["cambio"] else "**no cambió**"))
        out.append(f"- Como administrador: {'sí' if p['admin'] else 'NO (así -pl siempre dice que no: vuelve a correrlo como administrador)'}")
        out.append(f"- Windows dijo: «{p['windows'][:220]}»")
        out.append(f"- WSL dijo: «{p['wsl'][:220]}»")
        tm = p["termico"]
        nombres = (("max_operating", "freno de software"), ("slowdown", "freno de hardware"), ("shutdown", "apagado"), ("target", "objetivo"))
        temps = [f"{n} {tm.get(k)} °C" if tm.get(k) is not None else f"{n} N/A" for k, n in nombres]
        out.append("- Temperaturas de la tarjeta (nvidia-smi -q -d TEMPERATURE): " + " · ".join(temps) + "\n")
    else:
        out.append("- Falta entrada/pl.txt: windows/pl.ps1 en PowerShell como administrador.\n")
    out.append("## Las corridas, con el criterio (CRITERIO.md)\n")
    for r in t["corridas"]:
        malas = r["no_cumple"]
        out.append(f"- **{r['corrida']}** ({r['config']}, {r['a_la_vez']} a la vez): retiene {r['retencion_pct']} %, sostiene {r['sostenido']} tokens/s, "
                   f"p95 de temperatura {r['temp']['p95_ultimos5']} °C, {r['errores']} errores → " + ("**estable**" if not malas else "no: " + "; ".join(malas)))
    out.append("\n## La configuración estable\n")
    if d["corrida"]:
        out.append(f"**{d['corrida']}**: {d['config']} con {d['a_la_vez']} a la vez. {d['por_que']}.")
        if t["a6"] and d["a_la_vez"] < t["a6"]["atiende"]:
            out.append(f"\nLa estación 6 dijo que atiende a {t['a6']['atiende']} en frío; sostenida, a {d['a_la_vez']}. Los demás esperan en la fila de la estación 8.")
    else:
        out.append(f"**Ninguna.** La que más se acercó: {d['cerca']}. Siguiente palanca: menos personas a la vez (AJUSTADA_A_LA_VEZ), el modo de energía de "
                   "Windows o una base con ventilador, y medir otra vez. La raya no se baja.")
    for x in d["descartadas"]:
        out.append(f"- {x['corrida']}: {x['razon']}")
    return "\n".join(out) + "\n"


def main() -> None:
    cur = leer_json(CURVA)
    if not cur:
        sys.exit("✗ falta curva.json: python3 pipeline/curva.py")
    c = caso()
    crit, huella = criterio(c), huella_criterio(c)
    pl = None
    if PL.exists():
        texto = leer_texto(PL)
        if not texto.startswith(CAB_PL):
            sys.exit(f"✗ entrada/pl.txt no empieza con «{CAB_PL}»: ¿es la salida de windows/pl.ps1?")
        pl = leer_pl(texto)
    rs = [{**{k: v for k, v in r.items() if k != "curva"}, "no_cumple": cumple(r, crit, c)} for r in cur["corridas"]]
    d = elegir(cur["corridas"], crit, huella)
    a6 = leer_json(INFORME_A6, {}).get("decision")
    muestra = cur["muestra"] or ("MUESTRA" in leer_texto(PL).splitlines()[0] if PL.exists() else False)
    t = {"esquema": ESQUEMA, "muestra": muestra, "criterio": crit, "criterio_sha256": huella, "pl": pl, "corridas": rs, "decision": d, "a6": a6}
    md = markdown(t)
    print(md)
    escribir_json(ESTABLE, t)
    escribir_texto(ESTABLE.with_suffix(".md"), md)
    print("→ estable.json y estable.md")


if __name__ == "__main__":
    main()
