"""Paso 2: el medidor (exporter). La API cuenta preguntas, pero nadie le pregunta a la API si la wiki lleva 40 minutos sin
entrar al índice. Tu medidor mira los archivos que dejan la ingesta, el carril, tu sonda y tu fidelidad, y los publica como
números en /metrics.

    python pipeline/medidor.py             # lo que publicaría ahora
    python pipeline/medidor.py --servir    # en config medidor.puerto (así lo corre mundo/procesos.py)

Contrato:
- edad(cola, cursor, ahora) → los segundos que lleva esperando el cambio más viejo con n > cursor ("ocurrio" es ISO, ahora
  es un datetime con zona), o 0.0 si no falta ninguno. Es el atraso (lag): cuánto está tarde, no cuántos faltan.
- Cada función publica un grupo y devuelve una lista de métricas (gauge(nombre, ayuda, {etiqueta: valor} o un número)):
  - de_ingesta(ahora): rag_ingesta_atraso_segundos{fuente} con la bitácora de cada fuente (CAMBIOS/<fuente>.jsonl) y el cursor
    de indices/ingesta.json (sin archivo o sin esa fuente, cursor 0: no ha entrado nada). Las cuatro fuentes, siempre; si
    falta una bitácora, no se sabe qué hay pendiente y el grupo falla.
  - de_permisos(ahora): rag_permisos_atraso_segundos{indice="vigente" | "anterior"} con la cola (COLA) y el cursor del
    acl_viva.json de cada índice del alias. El nombre del índice no va en la etiqueta: cambia con cada documento nuevo y
    dejaría una serie muerta por cada uno. Un índice que falta no se publica.
  - de_indice(): rag_indice_desfasado = 1 si /listo de la API dice que "alias_dice" no es "sirviendo"; si no, 0.
  - de_sonda(): de vigilancia/sonda.json: rag_sonda_fugas (cuántos documentos), rag_sonda_ciegos (cuántos canarios no vio
    sonda.con, más 1 si sonda.sin no recibe lo público), rag_sonda_revocacion_segundos (si "segundos" no es None) y
    rag_sonda_hora_segundos (la "hora" en segundos Unix).
  - de_fidelidad(): de vigilancia/fidelidad.json: rag_fidelidad_proporcion, rag_fidelidad_alta (el extremo alto del
    intervalo), rag_fidelidad_control (qué parte de los casos de control acertó el juez) y rag_fidelidad_hora_segundos.
    Si se juzgaron menos de la mitad de las preguntas de config fidelidad.preguntas, no hay medida: ValueError.
- Lo que no se sabe NO se publica. Si falta un archivo, ese grupo falla (FileNotFoundError) y no sale; nunca se inventa un
  0: «0 fugas» y «nadie ha buscado fugas» no son lo mismo.
- medir(ahora=None) → todas las métricas. Un grupo que falla no se lleva a los demás: sale
  rag_medidor_error{grupo="ingesta" | "permisos" | "indice" | "sonda" | "fidelidad"} = 1, y 0 en los que salieron bien.
"""

from __future__ import annotations
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from prometheus_client import CollectorRegistry, generate_latest, start_http_server
from prometheus_client.core import GaugeMetricFamily

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import alias as alias_  # noqa: E402
from _comun import COLA, INDICES, config, leer_json, leer_jsonl  # noqa: E402
from mundo.comun import CAMBIOS, FUENTES, VIGILANCIA  # noqa: E402


def gauge(nombre: str, ayuda: str, valor) -> GaugeMetricFamily:
    """Una métrica lista para publicar. valor es un número, o {"wiki": 3.0, ...} con la etiqueta en el nombre: «x{fuente}»."""
    nombre, _, etiqueta = nombre.rstrip("}").partition("{")
    if not etiqueta:
        return GaugeMetricFamily(nombre, ayuda, value=valor)
    m = GaugeMetricFamily(nombre, ayuda, labels=[etiqueta])
    for k, v in valor.items():
        m.add_metric([k], v)
    return m


def edad(cola: list[dict], cursor: int, ahora: datetime) -> float:
    raise NotImplementedError("paso 2: edad")


def de_ingesta(ahora: datetime) -> list:
    raise NotImplementedError("paso 2: de_ingesta")


def de_permisos(ahora: datetime) -> list:
    raise NotImplementedError("paso 2: de_permisos")


def de_indice() -> list:
    raise NotImplementedError("paso 2: de_indice")


def de_sonda() -> list:
    raise NotImplementedError("paso 2: de_sonda")


def de_fidelidad() -> list:
    raise NotImplementedError("paso 2: de_fidelidad")


def medir(ahora: datetime | None = None) -> list:
    raise NotImplementedError("paso 2: medir")


class _Colector:
    """Lo que prometheus_client llama en cada lectura de /metrics: los valores se calculan en ese momento."""

    def collect(self):
        yield from medir()


if __name__ == "__main__":
    registro = CollectorRegistry()
    registro.register(_Colector())
    if "--servir" not in sys.argv:
        print("\n".join(l for l in generate_latest(registro).decode().splitlines() if not l.startswith("#")))
        sys.exit(0)
    start_http_server(config()["medidor"]["puerto"], addr="127.0.0.1", registry=registro)
    print(f"medidor en http://127.0.0.1:{config()['medidor']['puerto']}/metrics", flush=True)
    while True:
        time.sleep(3600)
