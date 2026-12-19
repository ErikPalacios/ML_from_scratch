"""El historial: todo en progreso.sqlite (en tu máquina) y un resumen en taller/progreso.json (para «Tu tablero»)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from .catalogo import KIT, TALLER

BASE = KIT / "progreso.sqlite"
RESUMEN = TALLER / "progreso.json"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS intentos (
    id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, ejercicio TEXT NOT NULL,
    accion TEXT NOT NULL,            -- revisar | inspeccionar
    semillas TEXT, ok INTEGER NOT NULL, detalle TEXT
);
CREATE TABLE IF NOT EXISTS respuestas (
    id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, ejercicio TEXT NOT NULL, semilla INTEGER,
    pregunta TEXT NOT NULL, respuesta TEXT, correcta TEXT, acierto INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS predicciones (
    id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, ejercicio TEXT NOT NULL, item INTEGER NOT NULL,
    prediccion TEXT, salida TEXT, acierto INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS bitacora (
    id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, ejercicio TEXT, texto TEXT NOT NULL
);
-- El lugar de la repetición espaciada por concepto (SM-2 simplificado). La llena una versión siguiente del kit:
-- los primeros repasos caen en la semana 1.
CREATE TABLE IF NOT EXISTS repasos (
    concepto TEXT PRIMARY KEY, facilidad REAL NOT NULL DEFAULT 2.5, intervalo_dias INTEGER NOT NULL DEFAULT 0,
    siguiente TEXT, aciertos_seguidos INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS estado (clave TEXT PRIMARY KEY, valor TEXT);
"""


# Ejercicios que cambiaron de carpeta o de número (el reorden del 2026-12-19: un tema a la vez). Su historial se
# pasa al id nuevo la primera vez que se abre la base, para que lo que ya hiciste siga contando.
MOVIDOS = {
    "00-arranque/01-uv-lock": "05-python/01-uv-lock",
    "00-arranque/02-pathlib-videos": "05-python/02-pathlib-videos",
    "00-arranque/03-csv-a-ojo": "00-terminal-1/03-csv-a-ojo",
    "00-arranque/04-find-pesados": "00-terminal-1/06-find-pesados",
    "00-arranque/05-grep-504": "01-terminal-2/02-grep-504",
    "00-arranque/06-predice-terminal": "01-terminal-2/05-predice-tuberias",
    "00-arranque/07-jq-baja-confianza": "01-terminal-2/07-jq-baja-confianza",
    "00-arranque/08-bug-por-publicacion": "05-python/04-bug-por-publicacion",
    "00-arranque/09-bug-xargs": "01-terminal-2/09-bug-xargs",
    "00-arranque/10-resumen-subidas": "05-python/06-resumen-subidas",
    "00-arranque/sab-ver": "05-python/sab-ver",
}
TABLAS_CON_EJERCICIO = ("intentos", "respuestas", "predicciones", "bitacora")


def migrar(conexion: sqlite3.Connection) -> int:
    """Pasa el historial de los ids viejos a los nuevos. Devuelve cuántas filas cambió (0 si ya estaba al día)."""
    cambiadas = 0
    for tabla in TABLAS_CON_EJERCICIO:
        for viejo, nuevo in MOVIDOS.items():
            cambiadas += conexion.execute(f"UPDATE {tabla} SET ejercicio=? WHERE ejercicio=?", (nuevo, viejo)).rowcount
    return cambiadas


def ahora() -> str:
    """ISO 8601 con la zona de tu máquina, a segundos."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def conectar() -> sqlite3.Connection:
    conexion = sqlite3.connect(BASE)
    conexion.executescript(ESQUEMA)
    if conexion.execute("SELECT 1 FROM estado WHERE clave='orden' AND valor='3'").fetchone() is None:
        with conexion:
            migrar(conexion)
            conexion.execute("INSERT OR REPLACE INTO estado (clave, valor) VALUES ('orden', '3')")
    return conexion


def anotar_intento(ejercicio: str, accion: str, semillas: list[int], ok: bool, detalle: str = "") -> None:
    with conectar() as conexion:
        conexion.execute("INSERT INTO intentos (fecha, ejercicio, accion, semillas, ok, detalle) VALUES (?,?,?,?,?,?)",
                         (ahora(), ejercicio, accion, ",".join(map(str, semillas)), int(ok), detalle[:4000]))


def anotar_respuesta(ejercicio: str, semilla: int, pregunta: str, respuesta: str, correcta: str, acierto: bool) -> None:
    with conectar() as conexion:
        conexion.execute("INSERT INTO respuestas (fecha, ejercicio, semilla, pregunta, respuesta, correcta, acierto) VALUES (?,?,?,?,?,?,?)",
                         (ahora(), ejercicio, semilla, pregunta, respuesta, correcta, int(acierto)))


def anotar_prediccion(ejercicio: str, item: int, prediccion: str, salida: str, acierto: bool) -> None:
    with conectar() as conexion:
        conexion.execute("INSERT INTO predicciones (fecha, ejercicio, item, prediccion, salida, acierto) VALUES (?,?,?,?,?,?)",
                         (ahora(), ejercicio, item, prediccion, salida, int(acierto)))


def anotar_bitacora(ejercicio: str | None, texto: str) -> str:
    fecha = ahora()
    with conectar() as conexion:
        conexion.execute("INSERT INTO bitacora (fecha, ejercicio, texto) VALUES (?,?,?)", (fecha, ejercicio, texto))
    return fecha


def pasados() -> set[str]:
    """Los ejercicios que ya pasaste alguna vez (revisar en verde)."""
    with conectar() as conexion:
        return {fila[0] for fila in conexion.execute("SELECT DISTINCT ejercicio FROM intentos WHERE accion='revisar' AND ok=1")}


def ultimo_revisar() -> dict[str, bool]:
    """Para cada ejercicio, si su último `revisar` pasó."""
    with conectar() as conexion:
        filas = conexion.execute("SELECT ejercicio, ok FROM intentos WHERE accion='revisar' ORDER BY id").fetchall()
    return {ejercicio: bool(ok) for ejercicio, ok in filas}


def inspeccion_completa(ejercicio: str) -> bool:
    with conectar() as conexion:
        return conexion.execute("SELECT 1 FROM intentos WHERE ejercicio=? AND accion='inspeccionar' AND ok=1 LIMIT 1",
                                (ejercicio,)).fetchone() is not None


def items_predichos(ejercicio: str) -> set[int]:
    with conectar() as conexion:
        return {fila[0] for fila in conexion.execute("SELECT DISTINCT item FROM predicciones WHERE ejercicio=?", (ejercicio,))}


def ultimo_ejercicio() -> str | None:
    """El último ejercicio que tocaste con revisar, inspeccionar o predecir."""
    with conectar() as conexion:
        fila = conexion.execute(
            "SELECT ejercicio FROM (SELECT fecha, id, ejercicio FROM intentos UNION ALL SELECT fecha, id, ejercicio FROM respuestas "
            "UNION ALL SELECT fecha, id, ejercicio FROM predicciones) ORDER BY fecha DESC, id DESC LIMIT 1").fetchone()
    return fila[0] if fila else None


def racha_predicciones() -> tuple[int, int, int, int]:
    """(aciertos, total, racha actual, mejor racha)."""
    with conectar() as conexion:
        aciertos = [fila[0] for fila in conexion.execute("SELECT acierto FROM predicciones ORDER BY id")]
    racha = mejor = 0
    for acierto in aciertos:
        racha = racha + 1 if acierto else 0
        mejor = max(mejor, racha)
    return sum(aciertos), len(aciertos), racha, mejor


def escribir_resumen(ejercicios) -> None:
    """taller/progreso.json: la semana, cada ejercicio, las predicciones, los conceptos y la bitácora."""
    with conectar() as conexion:
        intentos = conexion.execute("SELECT fecha, ejercicio, accion, ok FROM intentos ORDER BY id").fetchall()
        bitacora = conexion.execute("SELECT fecha, ejercicio, texto FROM bitacora ORDER BY id").fetchall()
        respuestas = conexion.execute("SELECT ejercicio, acierto FROM respuestas").fetchall()
        predicciones = conexion.execute("SELECT ejercicio, acierto FROM predicciones").fetchall()
    por_id = {ej.id: ej for ej in ejercicios}
    estado_ej: dict[str, dict] = {}
    for ej in ejercicios:
        mios = [i for i in intentos if i[1] == ej.id and i[2] == "revisar"]
        verdes = [i for i in mios if i[3]]
        estado_ej[ej.id] = {
            "titulo": ej.titulo, "tipo": ej.tipo, "semana": ej.semana,
            "estado": "pasado" if verdes else ("en_curso" if any(i[1] == ej.id for i in intentos) else "pendiente"),
            "revisiones": len(mios), "primera_vez_en_verde": verdes[0][0] if verdes else None,
            "ultima": mios[-1][0] if mios else None,
        }
    conceptos: dict[str, dict] = {}

    def sumar(ejercicio: str, acierto: bool) -> None:
        ej = por_id.get(ejercicio)
        for concepto in (ej.conceptos if ej else []):
            cuenta = conceptos.setdefault(concepto, {"aciertos": 0, "fallos": 0})
            cuenta["aciertos" if acierto else "fallos"] += 1

    for fecha, ejercicio, accion, ok in intentos:
        if accion == "revisar":
            sumar(ejercicio, bool(ok))
    for ejercicio, acierto in [*respuestas, *predicciones]:
        sumar(ejercicio, bool(acierto))
    aciertos, total, racha, mejor = racha_predicciones()
    semana_actual = min((ej.semana for ej in ejercicios if estado_ej[ej.id]["estado"] != "pasado"), default=max((ej.semana for ej in ejercicios), default=0))
    resumen = {
        "kit": "entreno",
        "formato": 1,
        "actualizado": ahora(),
        "semana_actual": semana_actual,
        "ejercicios": estado_ej,
        "predicciones": {"aciertos": aciertos, "total": total, "racha": racha, "mejor_racha": mejor},
        "conceptos": dict(sorted(conceptos.items())),
        "bitacora": [{"fecha": f, "ejercicio": e, "texto": t} for f, e, t in bitacora],
    }
    RESUMEN.parent.mkdir(parents=True, exist_ok=True)
    RESUMEN.write_text(json.dumps(resumen, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
