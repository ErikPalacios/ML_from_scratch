"""Lo que viene dado para escribir tus tools: la sesión, el validador de JSON Schema y la política base del dinero.

No es lo que se practica en esta estación, pero tus tools lo usan:

  Sesion          quién es el cliente (lo pone el sistema al iniciar sesión, nunca el modelo), su tienda y el id de
                  la conversación (de ahí sale la llave de idempotencia).
  validar()       los errores de un valor contra un esquema, en español y con la ruta del campo. Revisa lo que usan
                  estos esquemas: type, enum, pattern, minLength/maxLength, minimum/maximum, exclusiveMinimum/
                  exclusiveMaximum, minItems/maxItems, items, properties, required y additionalProperties. Lo que no
                  está en el esquema no se revisa: un esquema flojo deja pasar lo que sea.
  politica_base() un reembolso de más de US$50 (909.00 MXN al tipo de cambio fijo de 18.18) no lo emite el agente:
                  necesita a una persona. Es la regla mínima; la estación 4 hace la política completa.
"""
from __future__ import annotations

import itertools
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import MXN_POR_USD  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402

LIMITE_USD = 50
LIMITE_MXN = round(LIMITE_USD * MXN_POR_USD, 2)     # 909.00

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


def politica_base(nombre: str, args: dict) -> dict | None:
    """La regla mínima del dinero: un reembolso de más de US$50 no lo emite el agente. Devuelve el error legible para
    el modelo ({"error", "mensaje"}), o None si se puede seguir."""
    if nombre == "issue_refund" and isinstance(args.get("amount"), (int, float)) and args["amount"] > LIMITE_MXN:
        return {"error": "necesita_aprobacion",
                "mensaje": f"Un reembolso de {args['amount']:.2f} MXN es más de US${LIMITE_USD} ({LIMITE_MXN:.2f} MXN): "
                           "necesita la aprobación de una persona y NO se emitió. Dile al cliente que su caso pasa a "
                           "revisión de una persona (máximo 4 horas hábiles) y usa escalate_to_human."}
    return None
