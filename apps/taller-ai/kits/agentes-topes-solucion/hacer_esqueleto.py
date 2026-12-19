"""Arma el esqueleto de la estación (o la solución hasta un paso) desde la solución.

    python3 hacer_esqueleto.py                    # el esqueleto: ../agentes-topes/mundo/esqueleto/ (y el kit, igual)
    python3 hacer_esqueleto.py --hasta 5 <dir>    # la solución hasta el paso 5 en <dir>/ (lo usa probar.sh)

Cada función y constante de pipeline/topes.py, costo.py, trazas.py y metricas.py es de un paso (PASO). Si su paso
todavía no llega, queda su versión PROVISIONAL (si tiene: el bucle las llama desde el paso 0, así que el agente corre
igual, con el tope de antes y sin trazas) o solo su firma con `raise NotImplementedError("paso N")`; las ayudantes
privadas de un paso que no llega se quitan. El contrato de arriba de cada archivo y lo que no está en PASO (imports,
rutas) se quedan. pipeline/alertas.yml y pruebas.yml son del paso 8: antes, un esqueleto sin reglas.
"""
from __future__ import annotations

import ast
import re
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
KIT = AQUI.parent / "agentes-topes"
ARCHIVOS = ["topes.py", "costo.py", "trazas.py", "metricas.py"]

PASO = {
    "topes.py": {"TOPES": 1, "_estado": 1, "empezar_turno": 1, "despues_de_llamar": 1, "antes_de_llamar": 1, "siguiente": 1,
                 "antes_de_tool": 1, "_toca": 1, "clave": 2, "es_ciclo": 2, "quedan": 3, "segundos_para_llamada": 3,
                 "segundos_para_tool": 3, "con_plazo": 3, "NOMBRES": 4, "RESPUESTA_PERSONA": 4, "resumen": 4, "salida": 4},
    "costo.py": {"PRECIO": 5, "escalera": 5, "de_llamadas": 5, "ajustar": 5, "tools_en_orden": 5, "ahorro_cache": 5},
    "trazas.py": {"CONVENCION": 6, "PROVEEDOR": 6, "AGENTE": 6, "INTERNAL": 6, "CLIENT": 6, "_hex": 6, "_valor": 6,
                  "_attrs": 6, "_ns": 6, "_tramo": 6, "de_turno": 6, "RETENCION_DIAS": 7, "LECTURA": 7,
                  "seudonimo": 7, "registro": 7, "purgar": 7, "jsonl": 6},
    "metricas.py": {"OUTCOMES": 8, "LIMITES": 8, "TOOLS": 8, "TOOL_OUTCOMES": 8, "CUBETAS_S": 8, "CUBETAS_USD": 8,
                    "TIPO_CONTENIDO": 8, "_tool_outcome": 8, "_histo": 8, "_contador": 8, "de_conversaciones": 8,
                    "series": 8, "servir": 8, "_leer": 8},
}
QUITAR = {"_estado", "_toca", "_hex", "_valor", "_attrs", "_ns", "_tramo", "_tool_outcome", "_histo", "_contador",
          "INTERNAL", "CLIENT", "LECTURA", "NOMBRES", "_leer", "siguiente"}

PROVISIONAL = {
    "TOPES": '''TOPES: dict = {}    # PROVISIONAL (se escribe en el paso 1)''',
    "empezar_turno": '''def empezar_turno(conv) -> None:
    """PROVISIONAL (se reescribe en el paso 1): el tope de las estaciones 1 a 8, 6 llamadas al modelo por turno."""
    conv.topes = {**(conv.topes or {}), "llamadas_turno": 0, "tope": None}
    conv.sesion.vence = None
''',
    "despues_de_llamar": '''def despues_de_llamar(conv, usage: dict | None) -> None:
    """PROVISIONAL (se reescribe en el paso 1): solo cuenta las llamadas del turno."""
    conv.topes["llamadas_turno"] = conv.topes.get("llamadas_turno", 0) + 1
''',
    "antes_de_llamar": '''def antes_de_llamar(conv) -> str | None:
    """PROVISIONAL (se reescribe en el paso 1): el tope de antes, 6 llamadas por turno, y nada más."""
    return "llamadas" if conv.topes.get("llamadas_turno", 0) >= 6 else None
''',
    "antes_de_tool": '''def antes_de_tool(conv, nombre: str, args: dict) -> str | None:
    """PROVISIONAL (se reescribe en el paso 1): ninguna tool call se corta."""
    return None
''',
    "clave": '''def clave(nombre: str, args) -> tuple:
    """PROVISIONAL (se reescribe en el paso 2): los argumentos tal como llegan, sin normalizar."""
    return (nombre, str(args))
''',
    "es_ciclo": '''def es_ciclo(vistas: list, nueva: tuple) -> bool:
    """PROVISIONAL (se reescribe en el paso 2): nada es ciclo."""
    return False
''',
    "quedan": '''def quedan(conv) -> float:
    """PROVISIONAL (se reescribe en el paso 3): sin reloj de turno."""
    return float("inf")
''',
    "segundos_para_llamada": '''def segundos_para_llamada(conv) -> float:
    """PROVISIONAL (se reescribe en el paso 3): cada llamada espera lo mismo, sin importar lo que lleva el turno."""
    return conv.cfg.timeout_s
''',
    "segundos_para_tool": '''def segundos_para_tool(sesion) -> float:
    """PROVISIONAL (se reescribe en el paso 3): los segundos por tool de TOPES (3 s, los de la estación 2, mientras no
    haya TOPES), sin mirar cuánto le queda al turno."""
    return TOPES.get("segundos_tool", 3.0)
''',
    "con_plazo": '''def con_plazo(fn, segundos: float, tienda):
    """PROVISIONAL (se reescribe en el paso 3): con_tiempo de la estación 2. Deja de esperar, pero la tool sigue."""
    import tools
    return tools.con_tiempo(fn, segundos)
''',
    "salida": '''def salida(conv, t: dict, tope: str) -> dict:
    """PROVISIONAL (se reescribe en el paso 4): el texto de siempre, sin ticket ni resumen."""
    return {"ticket": None, "resumen": None, "ok": False,
            "respuesta": "Perdón, no pude terminar de revisar tu caso. ¿Me lo repites con tu número de pedido?"}
''',
    "tools_en_orden": '''def tools_en_orden(tools: list[dict]) -> list[dict]:
    """PROVISIONAL (se reescribe en el paso 5): tal como llegan."""
    return tools
''',
    "de_turno": '''def de_turno(conv, t: dict) -> dict:
    """PROVISIONAL (se reescribe en el paso 6): sin tramos."""
    return {"resourceSpans": []}
''',
    "registro": '''def registro(conv, t: dict) -> dict:
    """PROVISIONAL (se reescribe en el paso 7): una línea vacía."""
    return {}
''',
}

AVISO = {1: "los topes contados", 2: "los ciclos", 3: "el reloj", 4: "la salida diseñada", 5: "el costo y la caché",
         6: "las trazas", 7: "el registro de auditoría", 8: "las métricas"}

ALERTAS_ESQ = """# Las alertas del agente: reglas sobre las métricas de pipeline/metricas.py. Las escribes tú (paso 8).
# Primero las reglas de grabación (recording rules), con «:» en el nombre; después las tres alertas del caso:
# AgentStepLimitHit, AgentTurnLatencyHigh y AgentCostPerConversationHigh.
# Se revisan con:  promtool check rules pipeline/alertas.yml   y   promtool test rules pipeline/pruebas.yml
groups: []
"""
PRUEBAS_ESQ = """# Las pruebas de tus alertas (paso 8): cada alerta con una prueba de que SÍ dispara y otra de que NO dispara
# (exp_alerts vacío). Se corren con:  promtool test rules pipeline/pruebas.yml
rule_files:
  - alertas.yml
evaluation_interval: 1m
tests: []
"""


def _firma_y_doc(lineas: list[str], nodo) -> list[str]:
    ini = (nodo.decorator_list[0].lineno if nodo.decorator_list else nodo.lineno) - 1
    cuerpo = nodo.body[0]
    tiene_doc = isinstance(cuerpo, ast.Expr) and isinstance(getattr(cuerpo, "value", None), ast.Constant) \
        and isinstance(cuerpo.value.value, str)
    fin = cuerpo.end_lineno if tiene_doc else cuerpo.lineno - 1
    return lineas[ini:fin]


def esqueleto(fuente: str, archivo: str, hasta: int) -> str:
    lineas = fuente.split("\n")
    arbol = ast.parse(fuente)
    cambios = []
    for nodo in arbol.body:
        nombre = getattr(nodo, "name", None)
        if isinstance(nodo, ast.Assign) and isinstance(nodo.targets[0], ast.Name):
            nombre = nodo.targets[0].id
        if isinstance(nodo, ast.Assign) and isinstance(nodo.targets[0], ast.Tuple):
            nombre = nodo.targets[0].elts[0].id
        if isinstance(nodo, ast.AnnAssign) and isinstance(nodo.target, ast.Name):
            nombre = nodo.target.id
        if isinstance(nodo, ast.If) and archivo == "metricas.py":   # el `if __name__` de metricas.py: del paso 8
            nombre = "_leer"
        paso = PASO[archivo].get(nombre)
        if paso is None or paso <= hasta:
            continue
        ini = (nodo.decorator_list[0].lineno if getattr(nodo, "decorator_list", None) else nodo.lineno) - 1
        fin = nodo.end_lineno
        if nombre in PROVISIONAL:
            nuevas = PROVISIONAL[nombre].rstrip("\n").split("\n")
        elif nombre in QUITAR or isinstance(nodo, (ast.Assign, ast.AnnAssign, ast.If)):
            nuevas = []
        else:
            nuevas = _firma_y_doc(lineas, nodo) + [f'    raise NotImplementedError("paso {paso}: {AVISO[paso]}")']
        cambios.append((ini, fin, nuevas))
    for ini, fin, nuevas in sorted(cambios, reverse=True):
        lineas[ini:fin] = nuevas
    texto = "\n".join(lineas)
    texto = re.sub(r"(# -{10,}[^\n]*\n)\n+(def |class )", r"\1\2", texto)
    while "\n\n\n\n" in texto:
        texto = texto.replace("\n\n\n\n", "\n\n\n")
    return texto.rstrip("\n") + "\n"


def generar(hasta: int, destino: Path) -> None:
    (destino / "pipeline").mkdir(parents=True, exist_ok=True)
    for a in ARCHIVOS:
        texto = esqueleto((AQUI / "pipeline" / a).read_text(), a, hasta)
        compile(texto, a, "exec")
        (destino / "pipeline" / a).write_text(texto)
    for a, esq in (("alertas.yml", ALERTAS_ESQ), ("pruebas.yml", PRUEBAS_ESQ)):
        (destino / "pipeline" / a).write_text((AQUI / "pipeline" / a).read_text() if hasta >= 8 else esq)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--hasta"]:
        generar(int(args[1]), Path(args[2]))
        print(f"✓ la solución hasta el paso {args[1]} en {args[2]}/")
    else:
        destino = KIT / "mundo" / "esqueleto"
        shutil.rmtree(destino, ignore_errors=True)
        generar(0, destino)
        generar(0, KIT)   # el kit en git abre igual que el zip: con el esqueleto
        print(f"✓ esqueleto en {destino.relative_to(AQUI.parent)}/ y en el kit")
