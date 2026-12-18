"""Paso 6: el registro de pasos (step log) en SQLite, para reanudar una conversación sin repetir efectos.

Contrato (lo usan pipeline/bucle.py, pipeline/conversar.py, medir.py, verificar.py y romper.py; usa estos nombres):
- Registro(ruta=ESTADO / "registro.sqlite"): .db es la conexión (sqlite3), con journal_mode=WAL,
  synchronous=FULL y fullfsync=ON (solo cambia algo en macOS: ahí FULL no basta para que el disco lo escriba). Dos
  tablas: conversaciones (id, cliente, modo, turno, mensajes y hechos en JSON, actualizada) y pasos (id, conversacion,
  turno, tool, argumentos, llave, llamada_id, estado "pendiente" | "hecho", resultado, empezo, termino). Las crea
  si no existen.
  .nuevo_id() -> str: el id de la próxima conversación («conv-0001», «conv-0002»…), contado en la base: dos procesos
  no repiten id.
  .guardar(conv): escribe el escritorio, los hechos y el turno de la conversación (reemplaza lo anterior).
  .antes(conv, llamada, llave) -> int: en UNA transacción, guarda el escritorio y anota el paso como «pendiente» con
  su llave de idempotencia, ANTES de ejecutar (write-ahead). Devuelve el id del paso.
  .despues(paso_id, resultado): lo marca «hecho» con el resultado (lo que devolvió tools.ejecutar).
  .pendientes(conversacion) -> list[dict] y .cargar(conversacion) -> dict | None: lo que quedó a medias y la
  conversación guardada.
- ejecutar_registrado(conv, llamada) -> dict: como bucle.ejecutar, pero una tool que escribe (CLASE "escribir" o
  "dinero") pasa por antes → ejecutar → despues, con la llave que calcula tools.llave para esta sesión. Las de
  lectura se ejecutan directo.
- reanudar(reg, conversacion, tienda, cfg) -> Conversacion: reconstruye la conversación desde el registro con la
  MISMA sesión (el mismo id de conversación, y por eso las mismas llaves), el escritorio y los hechos guardados. Para
  cada tool call que quedó sin resultado: si tiene un paso pendiente, primero pregunta a la tienda
  (tienda.consultar(llave)); si ya se aplicó, usa ese resultado sin volver a ejecutar; si no, la ejecuta con la misma
  llave. Agrega cada resultado al escritorio, lo anota en los hechos y marca el paso. Después, bucle.correr_turno(
  conv, None) sigue el turno.
Solo biblioteca estándar.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from bucle import Conversacion, argumentos_de, ejecutar, llamada_pendiente, tu  # noqa: E402
from mundo.apoyo import Sesion  # noqa: E402
from mundo.comun import ESTADO  # noqa: E402

ESQUEMA = """
CREATE TABLE IF NOT EXISTS conversaciones (
  id TEXT PRIMARY KEY, cliente TEXT NOT NULL, modo TEXT NOT NULL, turno INTEGER NOT NULL,
  mensajes TEXT NOT NULL, hechos TEXT NOT NULL, actualizada TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pasos (
  id INTEGER PRIMARY KEY AUTOINCREMENT, conversacion TEXT NOT NULL, turno INTEGER NOT NULL, tool TEXT NOT NULL,
  argumentos TEXT NOT NULL, llave TEXT, llamada_id TEXT,
  estado TEXT NOT NULL CHECK (estado IN ('pendiente', 'hecho')),
  resultado TEXT, empezo TEXT NOT NULL, termino TEXT);
CREATE INDEX IF NOT EXISTS pasos_por_conversacion ON pasos (conversacion, estado);
"""


def ahora() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Registro:
    def __init__(self, ruta: Path = ESTADO / "registro.sqlite"):
        self.ruta = Path(ruta)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.ruta, isolation_level=None)   # sin transacciones implícitas: las abro yo
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA fullfsync=ON")   # en macOS, FULL hace fsync, que no vacía la caché del disco
        self.db.executescript(ESQUEMA)

    def nuevo_id(self) -> str:
        n = self.db.execute("SELECT COUNT(*) FROM conversaciones").fetchone()[0]
        return f"conv-{n + 1:04d}"

    def _guardar(self, conv: Conversacion) -> None:
        self.db.execute(
            "INSERT INTO conversaciones (id, cliente, modo, turno, mensajes, hechos, actualizada) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (id) DO UPDATE SET turno = excluded.turno, mensajes = excluded.mensajes, "
            "hechos = excluded.hechos, actualizada = excluded.actualizada",
            (conv.sesion.conversacion, conv.sesion.cliente, conv.modo, conv.turno,
             json.dumps(conv.mensajes, ensure_ascii=False), json.dumps(conv.hechos, ensure_ascii=False), ahora()))

    def guardar(self, conv: Conversacion) -> None:
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self._guardar(conv)
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def antes(self, conv: Conversacion, llamada: dict, llave: str | None) -> int:
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self._guardar(conv)
            cur = self.db.execute(
                "INSERT INTO pasos (conversacion, turno, tool, argumentos, llave, llamada_id, estado, empezo) "
                "VALUES (?, ?, ?, ?, ?, ?, 'pendiente', ?)",
                (conv.sesion.conversacion, conv.turno, llamada["name"], json.dumps(argumentos_de(llamada), ensure_ascii=False),
                 llave, llamada.get("id"), ahora()))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return cur.lastrowid

    def despues(self, paso_id: int, resultado: dict) -> None:
        self.db.execute("UPDATE pasos SET estado = 'hecho', resultado = ?, termino = ? WHERE id = ?",
                        (json.dumps(resultado, ensure_ascii=False), ahora(), paso_id))

    def pendientes(self, conversacion: str) -> list[dict]:
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM pasos WHERE conversacion = ? AND estado = 'pendiente' ORDER BY id", (conversacion,))]

    def cargar(self, conversacion: str) -> dict | None:
        r = self.db.execute("SELECT * FROM conversaciones WHERE id = ?", (conversacion,)).fetchone()
        return dict(r) if r else None

    def cerrar(self) -> None:
        self.db.close()


def ejecutar_registrado(conv: Conversacion, llamada: dict) -> dict:
    nombre = llamada["name"]
    if conv.juego.CLASE.get(nombre) in (None, "leer"):
        return ejecutar(llamada, conv.sesion, conv.juego)      # leer no cambia nada: si se repite, no pasa nada
    llave = conv.juego.llave(conv.sesion, nombre, argumentos_de(llamada))
    paso = conv.registro.antes(conv, llamada, llave)           # 1. anotar que lo voy a hacer
    r = ejecutar(llamada, conv.sesion, conv.juego)             # 2. hacerlo (la tool calcula la misma llave)
    conv.registro.despues(paso, r)                             # 3. anotar que quedó
    return r


def reanudar(reg: Registro, conversacion: str, tienda, cfg) -> Conversacion:
    fila = reg.cargar(conversacion)
    if fila is None:
        raise KeyError(f"no hay una conversación «{conversacion}» en {reg.ruta}")
    import tools
    sesion = Sesion(tienda, fila["cliente"], conversacion)    # la MISMA conversación: las mismas llaves
    conv = Conversacion(sesion=sesion, cfg=cfg, modo=fila["modo"], juego=tools, registro=reg,
                        mensajes=json.loads(fila["mensajes"]), hechos=json.loads(fila["hechos"]), turno=fila["turno"])
    ctx = tu("contexto")
    pasos = {p["llamada_id"]: p for p in reg.pendientes(conversacion)}
    for x in llamada_pendiente(conv.mensajes):
        p = pasos.get(x["id"])
        previa = tienda.consultar(p["llave"]) if p and p["llave"] else None
        if previa and previa["estado"] == "aplicada":            # ya se hizo: se usa lo que contestó la tienda
            vista = tools.VISTAS[x["name"]]({**previa["resultado"], "repetida": True})
            r = {"ok": True, "error": None, "clase": tools.CLASE[x["name"]], "contenido": tools._contenido(vista),
                 "llave": p["llave"]}
            reg.despues(p["id"], r)
        elif p:                                                   # nunca llegó (o se negó): se hace con la misma llave
            r = ejecutar(x, sesion, tools)
            reg.despues(p["id"], r)
        else:
            r = ejecutar_registrado(conv, x)
        ctx.anotar(conv.hechos, x["name"], argumentos_de(x), r)
        conv.mensajes.append({"role": "tool", "tool_call_id": x["id"], "content": r.get("contenido") or ""})
    reg.guardar(conv)
    return conv
