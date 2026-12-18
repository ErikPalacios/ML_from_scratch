"""Arma el esqueleto de la estación (o la solución hasta un paso) desde la solución.

    python3 hacer_esqueleto.py                    # el esqueleto: ../agentes-permisos/mundo/esqueleto/pipeline/
    python3 hacer_esqueleto.py --hasta 3 <dir>    # la solución hasta el paso 3 en <dir>/pipeline/ (lo usa probar.sh)

Cada función de pipeline/politica.py y permisos.py (y la constante LIMITE_MXN) es de un paso (PASO). Si su paso todavía no llega,
queda su versión PROVISIONAL (si tiene) o solo su firma con `raise NotImplementedError("paso N")`; las ayudantes
privadas de un paso que no llega se quitan. El contrato de arriba de cada archivo y las constantes se quedan.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARCHIVOS = ["politica.py", "permisos.py"]

PASO = {
    "politica.py": {"pesos": 2, "LIMITE_MXN": 2, "_decimales": 2, "negar": 2, "escalar": 3},
    "permisos.py": {"cuenta": 1, "hechos": 1, "historial": 1, "action_id": 4, "resumen": 4, "puerta": 4, "boton": 4,
                    "aprobar": 5, "tarjeta_gerente": 5, "ids_vistos": 6, "leer_interruptores": 7},
}
# Ayudantes: si su paso no llegó, se quitan (la persona escribe las suyas)
QUITAR = {"_decimales"}

PROVISIONAL = {
    "LIMITE_MXN": "LIMITE_MXN = None   # paso 2: US$50 en pesos, convertido una vez, con centavos exactos\n",
    "puerta": '''def puerta(conv, llamada: dict, ahora: float | None = None) -> dict:
    """PROVISIONAL (se reescribe en el paso 4): no decide nada. Cada tool call va directo a la tienda, como en la
    estación 2; la tienda solo revisa lo suyo (que el pedido sea del cliente, el estado, el plazo, el total)."""
    r = tools.ejecutar(llamada["name"], llamada["arguments"], conv.sesion)
    return {**r, "veredicto": "permitir", "motivo": "provisional"}
''',
    "ids_vistos": '''def ids_vistos(conv) -> set[str]:
    """PROVISIONAL (se reescribe en el paso 6): cualquier A-0000 que aparezca en cualquier parte de la conversación."""
    return set(PEDIDO_ID.findall(json.dumps(conv.mensajes, ensure_ascii=False)))
''',
    "leer_interruptores": '''def leer_interruptores() -> dict:
    """PROVISIONAL (se reescribe en el paso 7): todo prendido, siempre; no lee interruptores.json."""
    return dict(DEFECTO)
''',
}

AVISO = {1: "leer como el cliente de la sesión", 2: "el dinero en Decimal y las reglas del no",
         3: "confirmar, aprobar o permitir", 4: "la tarjeta y el botón", 5: "la persona y la acción congelada",
         6: "los pedidos que sí salieron", 7: "el interruptor"}


def _firma_y_doc(lineas: list[str], nodo) -> list[str]:
    """Las líneas de la firma (con decoradores) y del docstring, si tiene."""
    ini = (nodo.decorator_list[0].lineno if nodo.decorator_list else nodo.lineno) - 1
    cuerpo = nodo.body[0]
    tiene_doc = isinstance(cuerpo, ast.Expr) and isinstance(getattr(cuerpo, "value", None), ast.Constant) \
        and isinstance(cuerpo.value.value, str)
    fin = cuerpo.end_lineno if tiene_doc else cuerpo.lineno - 1
    return lineas[ini:fin]


def _stub(lineas: list[str], nodo, paso: int, sangria: str) -> list[str]:
    return _firma_y_doc(lineas, nodo) + [f'{sangria}    raise NotImplementedError("paso {paso}: {AVISO[paso]}")']


def esqueleto(fuente: str, archivo: str, hasta: int) -> str:
    lineas = fuente.split("\n")
    arbol = ast.parse(fuente)
    cambios = []    # (ini, fin, nuevas) en índices de líneas
    for nodo in arbol.body:
        nombre = getattr(nodo, "name", None)
        if isinstance(nodo, ast.Assign) and isinstance(nodo.targets[0], ast.Name):
            nombre = nodo.targets[0].id
        paso = PASO[archivo].get(nombre)
        if paso is None or paso <= hasta:
            continue
        ini = (nodo.decorator_list[0].lineno if getattr(nodo, "decorator_list", None) else nodo.lineno) - 1
        fin = nodo.end_lineno
        if nombre in QUITAR:
            nuevas = []
        elif nombre in PROVISIONAL:
            nuevas = PROVISIONAL[nombre].rstrip("\n").split("\n")
        elif isinstance(nodo, ast.ClassDef):
            nuevas = lineas[ini:nodo.body[0].lineno - 1]
            for m in nodo.body:
                if isinstance(m, ast.FunctionDef) and (m.name == "__init__" or not m.name.startswith("_")):
                    nuevas += _stub(lineas, m, paso, "    ") + [""]
            nuevas = nuevas[:-1]
        else:
            nuevas = _stub(lineas, nodo, paso, "")
        cambios.append((ini, fin, nuevas))
    for ini, fin, nuevas in sorted(cambios, reverse=True):
        if not nuevas:   # quitar también las líneas en blanco de después
            while fin < len(lineas) and not lineas[fin].strip() and fin - ini < 50 and fin + 1 < len(lineas) and not lineas[fin + 1].strip():
                fin += 1
        lineas[ini:fin] = nuevas
    texto = "\n".join(lineas)
    texto = re.sub(r"(# -{10,}[^\n]*\n)\n+(def |class )", r"\1\2", texto)
    while "\n\n\n\n" in texto:
        texto = texto.replace("\n\n\n\n", "\n\n\n")
    return texto


def generar(hasta: int, destino: Path) -> None:
    (destino / "pipeline").mkdir(parents=True, exist_ok=True)
    for a in ARCHIVOS:
        texto = esqueleto((AQUI / "pipeline" / a).read_text(), a, hasta)
        compile(texto, a, "exec")
        (destino / "pipeline" / a).write_text(texto)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--hasta"]:
        generar(int(args[1]), Path(args[2]))
        print(f"✓ la solución hasta el paso {args[1]} en {args[2]}/pipeline/")
    else:
        destino = AQUI.parent / "agentes-permisos" / "mundo" / "esqueleto"
        generar(0, destino)
        print(f"✓ esqueleto en {destino.relative_to(AQUI.parent)}/pipeline/")
