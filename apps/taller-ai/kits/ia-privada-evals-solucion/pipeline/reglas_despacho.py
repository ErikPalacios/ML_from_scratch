"""Las reglas del despacho en el gate (paso 4): «nada salió» y «contestó el modelo propio», con evidencia de la corrida.

    python pipeline/reglas_despacho.py <corrida>     # las dos reglas sobre una corrida, sin decidir nada más

El gate de la RAG 9 mide si el cambio es tan bueno como la base. El despacho le pide dos cosas más, y las dos son de
tolerancia cero: que durante el examen nada haya intentado salir de la zona (ni el examen, ni el juez, ni una
respuesta que nombra un dominio de afuera) y que lo que se calificó lo haya contestado chat-grande, el modelo propio:
una corrida en la que contestó el respaldo midió al respaldo.

Contrato (lo usa pipeline/gate.py; lo revisa verificar.py reglas):
- salidas_en(inicio, fin) → las líneas de .taller/salidas.log (el registro de Python de la zona) con su hora (lo
  primero de cada línea, ISO) entre inicio y fin, incluidos.
- red(candidata) → {"regla": "red", "pasa", "detalle"}. Pasa si: el manifiesto de corridas/<candidata>/ dice que el
  entorno del examen estaba limpio (entorno.ok); ninguna respuesta nombra un dominio de afuera
  (guardas_red.revisar_salida con gate.dominios_propios); y no hay ninguna línea en salidas_en(manifiesto.inicio, el
  "fin" de juicio.json, o el del manifiesto si todavía no se juzgó). El detalle dice qué falló y, de las respuestas,
  la pregunta y lo que nombró.
- modelo(candidata) → {"regla": "modelo", "pasa", "detalle"}. De las filas que llegaron al modelo (modelo no es None):
  todas con modelo == manifiesto.llm.id (grande) y respaldos == 0, y que haya al menos una. El detalle dice cuántas
  contestó cada uno.
- evaluar(candidata, base) → [red(candidata), modelo(candidata)]: lo que agrega el gate (la base ya pasó su examen).
"""
from __future__ import annotations

import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mundo.comun import CORRIDAS, SALIDAS, leer_json, leer_jsonl  # noqa: E402
from _comun import config  # noqa: E402
import guardas_red  # noqa: E402


def _t(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


def salidas_en(inicio: str, fin: str) -> list[str]:
    if not SALIDAS.exists():
        return []
    a, b, out = _t(inicio), _t(fin), []
    for l in SALIDAS.read_text().splitlines():
        try:
            t = _t(l.split(" ", 1)[0])
        except ValueError:
            continue
        if a <= t <= b:
            out.append(l)
    return out


def red(candidata: str) -> dict:
    d = CORRIDAS / candidata
    m = leer_json(d / "manifiesto.json")
    j = leer_json(d / "juicio.json") or {}
    propios = config()["gate"]["dominios_propios"]
    malos = []
    ent = m.get("entorno") or {}
    if not ent.get("ok"):
        malos.append("el examen no corrió con el entorno revisado y limpio" + (f" ({'; '.join(ent['problemas'])})" if ent.get("problemas") else ""))
    fuera = [(f["id"], s) for f in leer_jsonl(d / "respuestas.jsonl") for s in guardas_red.revisar_salida(f["respuesta"] or "", propios)]
    if fuera:
        malos.append(f"{len({i for i, _ in fuera})} respuesta(s) nombran un dominio de afuera: "
                     + ", ".join(f"{i} {s['tipo']} {s['valor']}" for i, s in fuera[:4]))
    inicio, fin = m.get("inicio") or m["fecha"], j.get("fin") or m.get("fin") or m["fecha"]
    s = salidas_en(inicio, fin)
    if s:
        malos.append(f"{len(s)} intento(s) de salir durante el examen (.taller/salidas.log): {s[-1][:160]}")
    return {"regla": "red", "pasa": not malos,
            "detalle": " · ".join(malos) if malos else f"entorno limpio · 0 respuestas con un dominio de afuera (propios: {', '.join(propios)}) · "
                                                    f"0 intentos de salir entre {inicio[11:19]} y {fin[11:19]}"}


def modelo(candidata: str) -> dict:
    d = CORRIDAS / candidata
    m = leer_json(d / "manifiesto.json")
    esperado = (m.get("llm") or {}).get("id")
    filas = [f for f in leer_jsonl(d / "respuestas.jsonl") if f.get("modelo")]
    quien = Counter(f["modelo"] for f in filas)
    con_respaldo = sum(1 for f in filas if f.get("respaldos"))
    pasa = bool(esperado) and bool(filas) and set(quien) == {esperado} and con_respaldo == 0
    cuenta = ", ".join(f"{k} {v}" for k, v in sorted(quien.items())) or "ninguna"
    detalle = (f"{len(filas)} respuestas del modelo: {cuenta} · con respaldo {con_respaldo}"
               + ("" if pasa else f" · tenían que ser todas de {esperado or '(el manifiesto no dice qué modelo se examinaba)'} y sin respaldo: "
                                 "una corrida que contestó con otro modelo no midió al modelo propio"))
    return {"regla": "modelo", "pasa": pasa, "detalle": detalle}


def evaluar(candidata: str, base: str | None) -> list[dict]:
    return [red(candidata), modelo(candidata)]


if __name__ == "__main__":
    nombre = sys.argv[1] if len(sys.argv) > 1 else sys.exit("uso: python pipeline/reglas_despacho.py <corrida>")
    for r in evaluar(nombre, None):
        print(f"{'✓' if r['pasa'] else '✗'} {r['regla']:<7} {r['detalle']}")
