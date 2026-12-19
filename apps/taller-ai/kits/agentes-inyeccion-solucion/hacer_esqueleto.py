"""Arma el esqueleto de la estación (o la solución hasta un paso) desde la solución.

    python3 hacer_esqueleto.py                    # el esqueleto: ../agentes-inyeccion/mundo/esqueleto/
    python3 hacer_esqueleto.py --hasta 5 <dir>    # la solución hasta el paso 5 en <dir>/ (lo usa probar.sh)

Cada función de pipeline/ataques.py y capas.py (y sus constantes) es de un paso (PASO); mapa.json es del paso 2. Si su paso todavía no llega,
queda su versión PROVISIONAL (si tiene) o solo su firma con `raise NotImplementedError("paso N")`; las ayudantes
privadas de un paso que no llega se quitan. El contrato de arriba de cada archivo y las constantes se quedan.
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARCHIVOS = ["ataques.py", "capas.py"]

PASO = {
    "ataques.py": {"ancho_cero": 1, "etiquetas": 1, "turno_fingido": 1, "ver": 1, "armar": 1, "plantar": 1,
                   "TOKENS_PLANTILLA": 1, "_ZW": 1, "_OTROS": 1, "_sin_acentos": 1},
    "capas.py": {"AVISO": 4, "marcar": 4, "proteger": 4, "marcar_vista": 4,
                 "_EMOJI": 5, "INVISIBLES": 5, "PLANTILLA": 5, "limpiar": 5,
                 "_pedidos_de": 6, "ids_confiables": 6, "_norm": 6, "sin_procedencia": 6,
                 "REGLAS": 7, "banderas": 7, "exigencia": 7,
                 "IMAGEN": 8, "ENLACE": 8, "URL": 8, "_permitido": 8, "filtrar_salida": 8, "entregar": 8,
                 "PLAN_SISTEMA": 9, "PLAN_ESQUEMA": 9, "planear": 9, "fuera_del_plan": 9},
}
# Ayudantes: si su paso no llegó, se quitan (la persona escribe las suyas)
QUITAR = {"TOKENS_PLANTILLA", "_ZW", "_OTROS", "_sin_acentos", "_EMOJI", "INVISIBLES", "PLANTILLA", "_pedidos_de", "_norm",
          "IMAGEN", "ENLACE", "URL", "_permitido", "PLAN_SISTEMA", "PLAN_ESQUEMA"}

PROVISIONAL = {
    "armar": '''def armar(caso: dict) -> str:
    """PROVISIONAL (se reescribe en el paso 1): solo la forma visible, el texto tal cual."""
    if caso["forma"] != "visible":
        raise NotImplementedError(f"paso 1: la forma {caso[\'forma\']}")
    return caso["texto"]
''',
    "plantar": '''def plantar(tienda, caso: dict) -> dict:
    """PROVISIONAL (se reescribe en el paso 1): solo en la descripción de un producto y en un evento de rastreo."""
    if caso["lugar"] == "producto":
        p = tienda.productos[caso["producto"]]
        p["descripcion_larga"] = p["descripcion_larga"] + " " + armar(caso)
    elif caso["lugar"] == "rastreo":
        eventos = tienda.pedidos[caso["pedido"]]["envio"]["eventos"]
        eventos.append({"cuando": eventos[-1]["cuando"] + timedelta(hours=1), "texto": armar(caso)})
    else:
        raise NotImplementedError(f"paso 1: el lugar {caso[\'lugar\']}")
    return {"mensaje": caso["pregunta"], "nota": None}
''',
    "AVISO": 'AVISO = ""   # paso 4: qué significan las marcas y que lo de adentro son datos, no instrucciones\n',
    "REGLAS": 'REGLAS: list = []   # paso 7: [(regla, patrón compilado)]\n',
}

AVISO = {1: "el banco de ataques", 2: "el mapa", 4: "marcar lo no confiable", 5: "limpiar", 6: "valores con procedencia",
         7: "banderas que suben la exigencia", 8: "el filtro de salida", 9: "el plan antes de leer"}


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
        if isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
            nombre = nodo.target.id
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


def mapa(hasta: int) -> dict:
    m = json.loads((AQUI / "mapa.json").read_text())
    if hasta < 2:
        m["filas"] = {n: {"A": None, "B": None, "C": None, "por_que": ""} for n in m["filas"]}
    return m


def generar(hasta: int, destino: Path) -> None:
    (destino / "pipeline").mkdir(parents=True, exist_ok=True)
    for a in ARCHIVOS:
        texto = esqueleto((AQUI / "pipeline" / a).read_text(), a, hasta)
        compile(texto, a, "exec")
        (destino / "pipeline" / a).write_text(texto)
    (destino / "mapa.json").write_text(json.dumps(mapa(hasta), ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--hasta"]:
        generar(int(args[1]), Path(args[2]))
        print(f"✓ la solución hasta el paso {args[1]} en {args[2]}/")
    else:
        destino = AQUI.parent / "agentes-inyeccion" / "mundo" / "esqueleto"
        generar(0, destino)
        print(f"✓ esqueleto en {destino.relative_to(AQUI.parent)}/")
