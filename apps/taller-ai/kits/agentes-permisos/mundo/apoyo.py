"""Lo que viene dado para escribir tus permisos: la sesión, el validador de JSON Schema y la cola de acciones.

  Sesion          quién es el cliente (lo pone el sistema al iniciar sesión, nunca el modelo), su tienda y el id de
                  la conversación (de ahí salen la llave de idempotencia y el action_id).
  validar()       los errores de un valor contra un esquema, en español y con la ruta del campo. Revisa lo que usan
                  estos esquemas: type, enum, pattern, minLength/maxLength, minimum/maximum, exclusiveMinimum/
                  exclusiveMaximum, minItems/maxItems, items, properties, required y additionalProperties. Lo que no
                  está en el esquema no se revisa: un esquema flojo deja pasar lo que sea.
  Cola            las acciones que esperan a alguien, en SQLite: la tarjeta que espera el botón del cliente y la que
                  espera a una persona. Guarda los argumentos tal como se propusieron (la acción «congelada»). Solo
                  guarda y cambia filas; qué se guarda y cuándo cambia de estado lo decide tu pipeline/permisos.py.
  LIMITE_USD      US$50: arriba de eso, un reembolso necesita a una persona. Al tipo de cambio fijo del mundo
                  (mundo/comun.py MXN_POR_USD = 18.18) son 909.00 MXN.

La política de las estaciones 2 y 3 (politica_base, solo «más de US$50 no») ya no está aquí: en esta estación la
política completa es tu código (pipeline/politica.py) y tu puerta (pipeline/permisos.py) la aplica a cada tool call.
"""
from __future__ import annotations

import itertools
from decimal import Decimal
import json
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import ESTADO, MXN_POR_USD  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402

LIMITE_USD = 50
LIMITE_MXN = (Decimal(LIMITE_USD) * Decimal(MXN_POR_USD)).quantize(Decimal("0.01"))     # Decimal("909.00")

_CONVERSACIONES = itertools.count(1)     # ids en orden, no al azar: dos corridas iguales dan las mismas llaves


@dataclass
class Sesion:
    """Lo que sabe el sistema (no el modelo) de la conversación: el cliente autenticado, su tienda y un id."""

    tienda: Tienda
    cliente: str
    conversacion: str = field(default_factory=lambda: f"conv-{next(_CONVERSACIONES):04d}")

    @property
    def nombre(self) -> str:
        return self.tienda.clientes[self.cliente]["nombre"]


_TIPOS = {"string": str, "object": dict, "array": list, "boolean": bool}


def validar(esquema: dict, valor, ruta: str = "") -> list[str]:
    """Los errores de `valor` contra `esquema` (lista vacía = válido). Mensajes en español, con la ruta del campo."""
    donde = ruta or "los argumentos"
    t = esquema.get("type")
    if t == "number":
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            return [f"{donde}: debe ser un número"]
    elif t == "integer":
        if isinstance(valor, bool) or not isinstance(valor, int):
            return [f"{donde}: debe ser un entero"]
    elif t and not isinstance(valor, _TIPOS[t]):
        nombre = {"string": "un texto", "object": "un objeto", "array": "una lista", "boolean": "true o false"}[t]
        return [f"{donde}: debe ser {nombre}"]
    errores = []
    if "enum" in esquema and valor not in esquema["enum"]:
        errores.append(f"{donde}: debe ser uno de {', '.join(map(str, esquema['enum']))}")
    if isinstance(valor, str):
        if len(valor) < esquema.get("minLength", 0):
            errores.append(f"{donde}: muy corto (mínimo {esquema['minLength']} caracteres)")
        if len(valor) > esquema.get("maxLength", 10**9):
            errores.append(f"{donde}: muy largo (máximo {esquema['maxLength']} caracteres)")
        if "pattern" in esquema and not re.search(esquema["pattern"], valor):
            errores.append(f"{donde}: «{valor}» no tiene el formato esperado ({esquema['pattern']})")
    if t in {"number", "integer"}:
        if "minimum" in esquema and valor < esquema["minimum"]:
            errores.append(f"{donde}: debe ser al menos {esquema['minimum']}")
        if "exclusiveMinimum" in esquema and not valor > esquema["exclusiveMinimum"]:
            errores.append(f"{donde}: debe ser mayor que {esquema['exclusiveMinimum']}")
        if "maximum" in esquema and valor > esquema["maximum"]:
            errores.append(f"{donde}: debe ser como mucho {esquema['maximum']}")
        if "exclusiveMaximum" in esquema and not valor < esquema["exclusiveMaximum"]:
            errores.append(f"{donde}: debe ser menor que {esquema['exclusiveMaximum']}")
    if t == "array":
        if len(valor) < esquema.get("minItems", 0):
            errores.append(f"{donde}: necesita al menos {esquema['minItems']} elemento(s)")
        if len(valor) > esquema.get("maxItems", 10**9):
            errores.append(f"{donde}: como mucho {esquema['maxItems']} elementos")
        for i, v in enumerate(valor):
            errores += validar(esquema.get("items", {}), v, f"{ruta}[{i}]")
    if t == "object":
        props = esquema.get("properties", {})
        for k in esquema.get("required", []):
            if k not in valor:
                errores.append(f"falta el campo «{(ruta + '.' if ruta else '') + k}»")
        if esquema.get("additionalProperties") is False:
            for k in valor:
                if k not in props:
                    errores.append(f"el campo «{(ruta + '.' if ruta else '') + k}» no existe en esta tool")
        for k, v in valor.items():
            if k in props:
                errores += validar(props[k], v, (ruta + "." if ruta else "") + k)
    return errores


ESTADOS = ("espera_cliente", "en_cola", "ejecutada", "fallida", "negada", "rechazada", "vencida")
_COLUMNAS = ("action_id", "conversacion", "cliente", "nombre", "args", "resumen", "estado", "motivo", "creada",
             "vence", "decidio", "resultado")


class Cola:
    """Las acciones que esperan a alguien, una fila por action_id, en SQLite.

        cola = Cola()                                   # en memoria (las mediciones: una por conversación)
        cola = Cola(ESTADO / "acciones.sqlite", nueva=True)   # en disco (conversar.py; sqlite3 la lee)
        cola.guardar(action_id="act_…", conversacion="conv-0001", cliente="cli-09", nombre="issue_refund",
                     args={"order_id": "A-1041", "amount": 349, "reason": "damaged"}, resumen="…",
                     estado="espera_cliente", motivo="confirmacion_del_cliente", creada=1765000000.0, vence=1765000900.0)
        cola.leer("act_…")                              # la fila como dict (args ya como dict), o None
        cola.cambiar("act_…", de=("espera_cliente",), a="en_cola", motivo="arriba_del_limite")   # True si cambió
        cola.lista("en_cola")                           # las filas en ese estado, de la más vieja a la más nueva

    cambiar() es un «compare-and-set»: solo cambia la fila si su estado es uno de `de`. Dos botones (o dos personas)
    que llegan a la vez no pueden ejecutar la misma acción dos veces: el segundo encuentra el estado ya cambiado.
    Los estados: espera_cliente, en_cola, ejecutada, fallida (la tienda la rechazó al ejecutar), negada, rechazada,
    vencida. Las horas son segundos (time.time()).
    """

    def __init__(self, ruta: Path | str | None = None, nueva: bool = False):
        if ruta is not None and str(ruta) != ":memory:":
            ruta = Path(ruta)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            if nueva:
                for extra in ("", "-wal", "-shm", "-journal"):
                    Path(str(ruta) + extra).unlink(missing_ok=True)
        self.ruta = ruta
        self.db = sqlite3.connect(str(ruta) if ruta is not None else ":memory:", check_same_thread=False,
                                  isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS acciones (action_id TEXT PRIMARY KEY, conversacion TEXT,
            cliente TEXT, nombre TEXT, args TEXT, resumen TEXT, estado TEXT, motivo TEXT, creada REAL, vence REAL,
            decidio TEXT, resultado TEXT)""")

    @staticmethod
    def _fila(r) -> dict | None:
        if r is None:
            return None
        d = dict(r)
        d["args"] = json.loads(d["args"]) if d["args"] else None
        return d

    def guardar(self, **fila) -> None:
        if fila.get("estado") not in ESTADOS:
            raise ValueError(f"estado «{fila.get('estado')}»: usa {', '.join(ESTADOS)}")
        desconocidas = set(fila) - set(_COLUMNAS)
        if desconocidas:
            raise ValueError(f"la cola no tiene {', '.join(sorted(desconocidas))}")
        fila = {**fila, "args": json.dumps(fila.get("args"), ensure_ascii=False, sort_keys=True)}
        cols = list(fila)
        self.db.execute(f"INSERT OR REPLACE INTO acciones ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                        [fila[c] for c in cols])

    def leer(self, action_id: str) -> dict | None:
        return self._fila(self.db.execute("SELECT * FROM acciones WHERE action_id = ?", (action_id,)).fetchone())

    def cambiar(self, action_id: str, de: tuple, a: str, **campos) -> bool:
        if a not in ESTADOS:
            raise ValueError(f"estado «{a}»: usa {', '.join(ESTADOS)}")
        sets = ", ".join(["estado = ?"] + [f"{k} = ?" for k in campos])
        cur = self.db.execute(f"UPDATE acciones SET {sets} WHERE action_id = ? AND estado IN ({', '.join('?' * len(de))})",
                              [a, *campos.values(), action_id, *de])
        return cur.rowcount == 1

    def lista(self, estado: str | None = None) -> list[dict]:
        q = "SELECT * FROM acciones" + (" WHERE estado = ?" if estado else "") + " ORDER BY creada, rowid"
        return [self._fila(r) for r in self.db.execute(q, (estado,) if estado else ())]
