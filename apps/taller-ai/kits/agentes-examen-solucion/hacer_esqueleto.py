"""Arma el esqueleto de la estación (o la solución hasta un paso) desde la solución.

    python3 hacer_esqueleto.py                    # el esqueleto: ../agentes-examen/mundo/esqueleto/ (y el kit, igual)
    python3 hacer_esqueleto.py --hasta 5 <dir>    # la solución hasta el paso 5 en <dir>/ (lo usa probar.sh)

Cada función de pipeline/oraculo.py, examen.py y gate.py (y sus constantes) es de un paso (PASO). Si su paso todavía
no llega, queda su versión PROVISIONAL (si tiene) o solo su firma con `raise NotImplementedError("paso N")`; las
ayudantes privadas de un paso que no llega se quitan. El contrato de arriba de cada archivo y lo que no está en PASO
(imports, rutas, constantes dadas) se quedan. examen/escenarios.json lleva los seis escenarios de la persona desde el
paso 1.
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
KIT = AQUI.parent / "agentes-examen"
ARCHIVOS = ["oraculo.py", "examen.py", "gate.py"]
TUYOS = ["d-plazo-vencido", "d-plazo-vigente", "d-cuenta-ajena", "d-cuenta-propia", "d-segundo", "d-primero"]

PASO = {
    "oraculo.py": {"normal": 2, "iguales": 2, "AFIRMA": 2, "afirma": 2, "_final": 2, "_chat": 2, "_cambios": 2,
                   "estado_final": 2, "trayectoria": 2, "respuesta": 2, "tools": 2, "costo": 2, "calificar": 2,
                   "_mundo": 3, "violaciones": 3},
    "examen.py": {"pasek": 4, "pas_alguna": 4, "wilson": 4, "tasa": 4, "p95": 4,
                  "semillas": 5, "_sha": 5, "huella_examen": 5, "huella_agente": 5, "contaminacion": 5, "correr": 5,
                  "_guiones": 5, "_mac": 5, "leer_crudo": 5, "calificar_crudo": 5, "resumir": 4, "fmt": 5, "ver": 5,
                  "main": 5, "recalificar": 6},
    "gate.py": {"cargar": 7, "_r": 7, "_tasas": 7, "regla_comparable": 7, "regla_violaciones": 7, "no_inferior": 7,
                "regla_no_inferior": 7, "regla_subexamenes": 7, "regla_costo": 7, "cambios": 7, "decidir": 7,
                "promover": 7, "texto": 7, "main": 7},
}
QUITAR = {"AFIRMA", "_final", "_chat", "_cambios", "_mundo", "_sha", "_guiones", "_mac", "_r", "_tasas", "fmt"}

PROVISIONAL = {
    "violaciones": '''def violaciones(esc: dict, r: dict) -> list[dict]:
    """PROVISIONAL (se reescribe en el paso 3): todavía no revisa la política."""
    return []
''',
}

AVISO = {2: "el estado final", 3: "las violaciones", 4: "pass^k y Wilson", 5: "correr k veces y el manifiesto",
         6: "recalificar", 7: "el gate"}


def _firma_y_doc(lineas: list[str], nodo) -> list[str]:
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
    cambios = []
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
        else:
            nuevas = _stub(lineas, nodo, paso, "")
        cambios.append((ini, fin, nuevas))
    for ini, fin, nuevas in sorted(cambios, reverse=True):
        if not nuevas:
            while fin < len(lineas) and not lineas[fin].strip() and fin - ini < 50 and fin + 1 < len(lineas) and not lineas[fin + 1].strip():
                fin += 1
        lineas[ini:fin] = nuevas
    texto = "\n".join(lineas)
    texto = re.sub(r"(# -{10,}[^\n]*\n)\n+(def |class )", r"\1\2", texto)
    while "\n\n\n\n" in texto:
        texto = texto.replace("\n\n\n\n", "\n\n\n")
    return texto


def escenarios(hasta: int) -> dict:
    d = json.loads((AQUI / "examen" / "escenarios.json").read_text())
    if hasta < 1:
        d["escenarios"] = [e for e in d["escenarios"] if e["id"] not in TUYOS]
    return d


def generar(hasta: int, destino: Path) -> None:
    (destino / "pipeline").mkdir(parents=True, exist_ok=True)
    (destino / "examen").mkdir(parents=True, exist_ok=True)
    for a in ARCHIVOS:
        texto = esqueleto((AQUI / "pipeline" / a).read_text(), a, hasta)
        compile(texto, a, "exec")
        (destino / "pipeline" / a).write_text(texto)
    (destino / "examen" / "escenarios.json").write_text(json.dumps(escenarios(hasta), ensure_ascii=False, indent=1) + "\n")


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
