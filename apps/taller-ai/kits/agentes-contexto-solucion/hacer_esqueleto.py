"""Arma el esqueleto de la estación (o la solución hasta un paso) desde la solución.

    python3 hacer_esqueleto.py                    # el esqueleto: ../agentes-contexto/mundo/esqueleto/pipeline/
    python3 hacer_esqueleto.py --hasta 3 <dir>    # la solución hasta el paso 3 en <dir>/pipeline/ (lo usa probar.sh)

Cada función de pipeline/contexto.py, registro.py y memoria.py es de un paso (PASO). Si su paso todavía no llega,
queda su versión PROVISIONAL (si tiene) o solo su firma con `raise NotImplementedError("paso N")`; las ayudantes
privadas de un paso que no llega se quitan. El contrato de arriba de cada archivo y las constantes se quedan.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ARCHIVOS = ["contexto.py", "registro.py", "memoria.py"]

PASO = {
    "contexto.py": {"contar": 1, "cabe": 2, "k_max": 2, "llamar_con_presupuesto": 2, "_llamadas_por_id": 3, "talon": 3,
                    "recortar": 3, "hechos_vacios": 4, "_leer_contenido": 4, "anotar": 4, "_mxn": 4, "texto_hechos": 4,
                    "_completar": 4, "compactar": 4, "mensajes_iniciales": 5},
    "registro.py": {"ESQUEMA": 6, "Registro": 6, "ejecutar_registrado": 6, "reanudar": 6},
    "memoria.py": {"_que_trae": 7, "_sin_repetir": 7, "nota_de": 7, "_textos": 7, "revisar": 7, "recordar": 7, "leer": 7, "como_texto": 7},
}
# Ayudantes: si su paso no llegó, se quitan (la persona escribe las suyas)
QUITAR = {"_llamadas_por_id", "talon", "_leer_contenido", "_mxn", "_completar", "_que_trae", "_sin_repetir", "_textos", "ESQUEMA"}

PROVISIONAL = {
    "recortar": '''def recortar(conv) -> int:
    """PROVISIONAL (se reescribe en el paso 3): no recorta nada."""
    return 0
''',
    "hechos_vacios": '''def hechos_vacios() -> dict:
    """PROVISIONAL (se reescribe en el paso 4): unos hechos vacíos que nadie llena."""
    return {"pedidos": {}, "hechas": [], "pendientes": []}
''',
    "anotar": '''def anotar(hechos: dict, nombre: str, args: dict, resultado: dict) -> None:
    """PROVISIONAL (se reescribe en el paso 4): no anota nada."""
    return None
''',
    "compactar": '''def compactar(conv, vivos: int = TURNOS_VIVOS) -> bool:
    """PROVISIONAL (se reescribe en el paso 4): no compacta nada."""
    return False
''',
    "mensajes_iniciales": '''def mensajes_iniciales(sesion, nota: str | None = None) -> list[dict]:
    """PROVISIONAL (se reescribe en el paso 5): lo que haría cualquiera, todo en un solo mensaje system."""
    texto = SISTEMA + "\\n" + SESION.format(fecha=fecha_larga(sesion.tienda.reloj), nombre=sesion.nombre,
                                           cliente=sesion.cliente)
    if nota:
        texto += "\\n" + nota
    return [{"role": "system", "content": texto}]
''',
}

AVISO = {1: "contar con /apply-template y /tokenize", 2: "el presupuesto", 3: "el recorte con talón",
         4: "los hechos y la compactación", 5: "el prefijo que no cambia", 6: "el registro de pasos",
         7: "la memoria entre conversaciones"}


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
        destino = AQUI.parent / "agentes-contexto" / "mundo" / "esqueleto"
        generar(0, destino)
        print(f"✓ esqueleto en {destino.relative_to(AQUI.parent)}/pipeline/")
