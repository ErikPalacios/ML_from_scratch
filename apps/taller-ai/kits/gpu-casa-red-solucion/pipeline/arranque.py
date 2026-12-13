"""Paso 6: el corte de luz. Junta lo que vio tu Mac durante el simulacro (cuándo cayó la laptop, cuándo volvió la luz, cuándo
prendió, cuándo contestó la primera pregunta) con lo que anotó la laptop al arrancar (cuándo arrancó Windows, cuándo corrió
la tarea, cuándo estuvieron Docker, el motor y el gateway), arma la línea de tiempo y la juzga con el criterio.

    python3 pipeline/arranque.py    # entrada/apagon/mac.txt + entrada/apagon/laptop.txt → arranque.json y arranque.md

Contrato:
- eventos(texto) -> list[{"t", "evento", "detalle"}], de la sección «eventos» de mac.txt o de laptop.txt. Cada línea es
  «<hora ISO 8601 con zona> <evento> <detalle opcional>»; t es un datetime con zona (datetime.fromisoformat), detalle el
  resto de la línea sin espacios a los lados («» si no hay). Una hora que no se lee: ValueError que diga la línea. En el
  orden del archivo.
- linea(mac, lap, desfase_s) -> dict. mac y lap son listas de eventos(); desfase_s = reloj de la laptop − reloj de tu Mac (lo
  mide mac/apagon.sh al final, sección «desfase»). Dos relojes nunca se restan sin ese ajuste: los eventos de la Mac se pasan
  al reloj de la laptop sumando desfase_s. Devuelve:
    · "total_s": de «prende» a «primera-respuesta», los dos de la Mac (un solo reloj: no hace falta el desfase). None si falta uno.
    · "sin_luz_s": de «cae» a «vuelve-luz» (Mac). None si falta uno.
    · "tramos": [{"de", "a", "s"}] entre eventos seguidos de esta cadena, los que existan y en este orden: prende (Mac) →
      windows-arranco → tarea → docker → motor-listo → gateway-listo (laptop) → primera-respuesta (Mac). s con 1 decimal.
      La suma de los tramos es total_s.
    · "nivel": «a-mano» si en la Mac «a-mano» dice «si» o si en la laptop «quien» no dice «tarea» (el detalle del evento
      «tarea»: «quien=tarea»); si no, «sola» si el detalle de «prende» es «sola»; si no, «con-boton».
    · "falta": los nombres de esa cadena (y «cae») que no aparecen, en ese orden.
- cumple(l, crit, huella) -> list[str]: por qué el arranque NO cumple (vacía si cumple), cada razón con su número: total_s es
  None (nunca contestó o falta «prende»); total_s > ARRANQUE_MAX_MIN × 60; nivel peor que ARRANQUE_MINIMO (el orden es
  NIVELES_ARRANQUE: sola, con-boton, a-mano); falta «cae» (tu Mac no vio caer la laptop: ¿se cortó de verdad?); l["prometheus"]
  no vio la caída; l["criterio_sha256"] distinto de huella (se midió con otro criterio).
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (APAGON, ARRANQUE, CAB_LAPTOP, CAB_MAC, NIVELES_ARRANQUE, caso, criterio, escribir_json, escribir_texto, es_muestra,  # noqa: E402
                         huella_criterio, leer_texto, secciones)

ESQUEMA = "gpu-casa/arranque v1"
CADENA = [("prende", "mac"), ("windows-arranco", "lap"), ("tarea", "lap"), ("docker", "lap"), ("motor-listo", "lap"),
          ("gateway-listo", "lap"), ("primera-respuesta", "mac")]


def eventos(texto: str) -> list[dict]:
    out = []
    for linea in secciones(texto).get("eventos", []):
        partes = linea.split(None, 2)
        try:
            t = datetime.fromisoformat(partes[0])
        except (ValueError, IndexError):
            raise ValueError(f"no puedo leer la hora de «{linea}»")
        if t.tzinfo is None:
            raise ValueError(f"la hora de «{linea}» no trae zona: con dos relojes, sin zona no se puede comparar")
        out.append({"t": t, "evento": partes[1] if len(partes) > 1 else "", "detalle": partes[2].strip() if len(partes) > 2 else ""})
    return out


def linea(mac: list[dict], lap: list[dict], desfase_s: float) -> dict:
    def primero(evs, nombre):
        return next((e for e in evs if e["evento"] == nombre), None)

    ajuste = timedelta(seconds=desfase_s)
    puntos = []
    for nombre, de in CADENA:
        e = primero(mac if de == "mac" else lap, nombre)
        if e:
            puntos.append((nombre, e["t"] + ajuste if de == "mac" else e["t"]))
    tramos = [{"de": a[0], "a": b[0], "s": round((b[1] - a[1]).total_seconds(), 1)} for a, b in zip(puntos, puntos[1:])]
    pr, pri, cae, luz = (primero(mac, n) for n in ("prende", "primera-respuesta", "cae", "vuelve-luz"))
    total = round((pri["t"] - pr["t"]).total_seconds(), 1) if pr and pri else None
    sin_luz = round((luz["t"] - cae["t"]).total_seconds(), 1) if cae and luz else None
    am, ta = primero(mac, "a-mano"), primero(lap, "tarea")
    if (am and am["detalle"].startswith("si")) or not ta or "quien=tarea" not in ta["detalle"]:
        nivel = "a-mano"
    elif pr and pr["detalle"] == "sola":
        nivel = "sola"
    else:
        nivel = "con-boton"
    hay = {e["evento"] for e in mac} | {e["evento"] for e in lap}
    falta = [n for n, _ in CADENA if n not in hay] + ([] if "cae" in hay else ["cae"])
    return {"total_s": total, "sin_luz_s": sin_luz, "tramos": tramos, "nivel": nivel, "falta": falta}


def cumple(l: dict, crit: dict, huella: str) -> list[str]:
    malo = []
    if l["total_s"] is None:
        malo.append("no hay total: falta «prende» o «primera-respuesta» (la laptop nunca contestó por el gateway)")
    elif l["total_s"] > crit["ARRANQUE_MAX_MIN"] * 60:
        malo.append(f"tardó {l['total_s'] / 60:.1f} min de que prendió a la primera respuesta (la raya: {crit['ARRANQUE_MAX_MIN']} min)")
    if NIVELES_ARRANQUE.index(l["nivel"]) > NIVELES_ARRANQUE.index(crit["ARRANQUE_MINIMO"]):
        malo.append(f"el arranque fue «{l['nivel']}» y el mínimo es «{crit['ARRANQUE_MINIMO']}»: alguien tuvo que tocar algo")
    if "cae" in l["falta"]:
        malo.append("tu Mac no vio caer la laptop (no hay «cae»): ¿se cortó la luz de verdad?")
    if not (l.get("prometheus") or {}).get("vio_caida"):
        malo.append("Prometheus, en tu Mac, no vio la caída (up = 0): la vigilancia no está mirando")
    if l.get("criterio_sha256") != huella:
        malo.append("el simulacro se midió con otro criterio (su huella no es la de hoy): no cuenta")
    return malo


# ---------------------------------------------------------------- plomería (viene dada)
def desfase(texto: str) -> float:
    d = dict(x.split("=", 1) for x in " ".join(secciones(texto).get("desfase", [])).split() if "=" in x)
    if "desfase_s" not in d:
        raise ValueError("entrada/apagon/mac.txt no trae la sección desfase: el simulacro no terminó (bash mac/apagon.sh)")
    return float(d["desfase_s"])


def meta(texto: str, seccion: str) -> dict:
    return dict(x.split("=", 1) for x in " ".join(secciones(texto).get(seccion, [])).split() if "=" in x)


def revisar(c: dict) -> dict:
    tm, tl = leer_texto(APAGON / "mac.txt"), leer_texto(APAGON / "laptop.txt")
    if not tm.startswith(CAB_MAC) or not tl.startswith(CAB_LAPTOP):
        raise ValueError(f"entrada/apagon/mac.txt debe empezar con «{CAB_MAC}» y laptop.txt con «{CAB_LAPTOP}»")
    l = linea(eventos(tm), eventos(tl), desfase(tm))
    pro = meta(tm, "prometheus")
    l["prometheus"] = {"vio_caida": pro.get("vio_caida") == "si", "muestras_en_cero": int(pro.get("muestras_en_cero", 0) or 0)}
    l["criterio_sha256"] = meta(tm, "simulacro").get("criterio_sha256")
    l["desfase_s"] = desfase(tm)
    malo = cumple(l, criterio(c), huella_criterio(c))
    return {"esquema": ESQUEMA, "fecha": datetime.now().astimezone().isoformat(timespec="seconds"),
            "muestra": es_muestra(APAGON / "mac.txt") or es_muestra(APAGON / "laptop.txt"), "linea": l, "no_cumple": malo, "ok": not malo}


def markdown(t: dict) -> str:
    l = t["linea"]
    out = ["# Después del corte de luz (pipeline/arranque.py)\n"]
    if t["muestra"]:
        out.append("MUESTRA del kit: el simulacro tiene la forma de uno real; no es de ninguna laptop.\n")
    tot = f"{l['total_s'] / 60:.1f} min ({l['total_s']:.0f} s)" if l["total_s"] is not None else "nunca contestó"
    out += [f"**De que prendió a la primera respuesta en tu Mac: {tot}** · nivel de arranque: **{l['nivel']}** · sin luz: "
            f"{l['sin_luz_s'] if l['sin_luz_s'] is not None else '?'} s · desfase de relojes: {l['desfase_s']:+.1f} s\n",
            "| De | A | Segundos |", "|---|---|---|"]
    out += [f"| {x['de']} | {x['a']} | {x['s']} |" for x in l["tramos"]]
    p = l["prometheus"]
    out += ["", f"Prometheus en tu Mac: {'vio la caída' if p['vio_caida'] else 'NO vio la caída'} ({p['muestras_en_cero']} lecturas con up = 0).", ""]
    if l["falta"]:
        out.append(f"Faltan eventos: {', '.join(l['falta'])}.\n")
    out.append("**Cumple el criterio.**" if t["ok"] else "**No cumple:**\n\n" + "\n".join(f"- {m}" for m in t["no_cumple"]))
    return "\n".join(out) + "\n"


def main() -> None:
    t = revisar(caso())
    escribir_json(ARRANQUE, t)
    escribir_texto(ARRANQUE.with_suffix(".md"), markdown(t))
    l = t["linea"]
    print(" → ".join(f"{x['a']} +{x['s']:.0f}s" for x in l["tramos"]) or "(sin tramos)")
    print(f"{'✓' if t['ok'] else '✗'} total {l['total_s']} s · {l['nivel']} · " + ("; ".join(t["no_cumple"]) or "cumple")
          + " → arranque.json, arranque.md" + (" (MUESTRA)" if t["muestra"] else ""))


if __name__ == "__main__":
    main()
