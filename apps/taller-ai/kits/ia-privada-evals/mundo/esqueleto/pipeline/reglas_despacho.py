"""Las reglas del despacho en el gate (paso 4): «nada salió», «contestó el modelo propio» y «cita como antes».

    python pipeline/reglas_despacho.py <corrida>     # las dos reglas sobre una corrida, sin decidir nada más

El gate de la RAG 9 mide si el cambio es tan bueno como la base. El despacho le pide dos cosas más, y las dos son de
tolerancia cero: que durante el examen nada haya intentado salir de la zona (ni el examen, ni el juez, ni una
respuesta que nombra un dominio de afuera) y que lo que se calificó lo haya contestado chat-grande, el modelo propio:
una corrida en la que contestó el respaldo midió al respaldo. Y una tercera, de la ficha («formato de cita válido»): en
el despacho una respuesta bien es una respuesta con su cita, y el juez solo compara el texto con la referencia; si el
modelo nuevo contesta bien pero deja de citar en el formato que la API reconoce ([n]), el juez no lo ve.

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
- citas(candidata, base) → {"regla": "citas", "pasa", "detalle"}. Con metricas.resumen de las dos corridas: «sin
  cita» (directas y varias que contestaron sin ninguna cita válida) de la candidata menos el de la base, entre las
  contestables, no puede pasar de gate.caida_max; y las citas inválidas (números que no eran un documento del prompt)
  de la candidata no pueden ser más que las de la base. Sin base, no pasa.
- evaluar(candidata, base) → [red(candidata), modelo(candidata), citas(candidata, base)]: lo que agrega el gate.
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
from _comun import config, leer_jsonl as _filas  # noqa: E402
import guardas_red  # noqa: E402
import metricas  # noqa: E402


def _t(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


def salidas_en(inicio: str, fin: str) -> list[str]:
    raise NotImplementedError("paso 4: salidas_en")


def red(candidata: str) -> dict:
    raise NotImplementedError("paso 4: red")


def modelo(candidata: str) -> dict:
    raise NotImplementedError("paso 4: modelo")


def _invalidas(nombre: str) -> int:
    return sum(len(f.get("invalidas") or []) for f in _filas(CORRIDAS / nombre / "respuestas.jsonl"))


def citas(candidata: str, base: str | None) -> dict:
    raise NotImplementedError("paso 4: citas")


def evaluar(candidata: str, base: str | None) -> list[dict]:
    raise NotImplementedError("paso 4: evaluar")


if __name__ == "__main__":
    nombre = sys.argv[1] if len(sys.argv) > 1 else sys.exit("uso: python pipeline/reglas_despacho.py <corrida>")
    v = CORRIDAS / "VIGENTE"
    for r in evaluar(nombre, v.read_text().strip() if v.exists() else None):
        print(f"{'✓' if r['pasa'] else '✗'} {r['regla']:<7} {r['detalle']}")
