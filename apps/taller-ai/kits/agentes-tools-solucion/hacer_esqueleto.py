"""Escribe el esqueleto de pipeline/tools.py (kits/agentes-tools/mundo/esqueleto/pipeline/tools.py) a partir de esta
solución: el contrato, los imports, MAX_CARACTERES, TIMEOUT_S, VISTAS y _llamar_tienda() (la plomería hacia la
tienda) vienen enteros; TOOLS, CLASE, PEDIDO, REINTENTOS y PISTAS quedan vacíos, y cada función que escribe la persona
queda con su firma, su docstring y `raise NotImplementedError("paso N: …")`. Cuatro traen una versión PROVISIONAL
que ya funciona (al_backend, llave, traducir y que_hacer), para que ejecutar() corra desde el paso 3. Así el contrato
del esqueleto y la solución no se desfasan.

    python3 hacer_esqueleto.py                      # el esqueleto del kit
    python3 hacer_esqueleto.py --hasta 4 destino.py # el archivo como queda al terminar el paso 4 (lo usa probar.sh)
"""
import argparse
import ast
from pathlib import Path

SOL = Path(__file__).resolve().parent / "pipeline" / "tools.py"
ESQ = Path(__file__).resolve().parent.parent / "agentes-tools" / "mundo" / "esqueleto" / "pipeline" / "tools.py"
PASO = {"_tool": 1, "vista_pedido": 3, "vista_rastreo": 3, "vista_ayuda": 3, "vista_direccion": 3, "vista_etiqueta": 3,
        "vista_ticket": 3, "vista_reembolso": 3, "vista_cancelacion": 3, "_contenido": 3, "ejecutar": 3, "con_tiempo": 4,
        "al_backend": 4, "_canonico": 5, "llave": 5, "traducir": 6, "que_hacer": 6}
VACIOS = {"PEDIDO": ('{"type": "string"}', 1), "TOOLS": ("[]", 1), "CLASE": ("{}", 1), "REINTENTOS": ("{}", 4), "PISTAS": ("[]", 6)}
PROVISIONAL = {  # el cuerpo que trae el esqueleto en vez de NotImplementedError: funciona, pero es lo que hay que cambiar
    "al_backend": ["    # PROVISIONAL (lo reescribes en el paso 4): llama a la tienda directo, sin reloj y sin reintentos.",
                   "    return _llamar_tienda(nombre, args, sesion, k)"],
    "llave": ["    # PROVISIONAL (lo reescribes en el paso 5): una llave al azar en cada llamada, como la versión 0.",
              "    import uuid",
              "    return uuid.uuid4().hex[:16]"],
    "traducir": ["    # PROVISIONAL (lo reescribes en el paso 6): el nombre y el texto crudo de la excepción.",
                 "    return {\"error\": type(e).__name__, \"mensaje\": str(e) or type(e).__name__}"],
    "que_hacer": ["    # PROVISIONAL (lo reescribes en el paso 6): sin pistas.",
                  "    return \"Corrige los argumentos y vuelve a llamar.\""],
}


def generar(hasta: int = 0) -> str:
    """El archivo con los pasos 1..hasta resueltos (los de la solución) y lo demás como en el esqueleto."""
    src = SOL.read_text()
    lin = src.splitlines()
    cortes = []
    for n in ast.parse(src).body:
        if isinstance(n, ast.FunctionDef) and n.name in PASO:
            if PASO[n.name] <= hasta:
                continue
            b = n.body
            ini = b[1].lineno - 1 if isinstance(b[0], ast.Expr) and isinstance(getattr(b[0], "value", None), ast.Constant) else b[0].lineno - 1
            cuerpo = PROVISIONAL.get(n.name, [f'    raise NotImplementedError("paso {PASO[n.name]}: {n.name}")'])
            cortes.append((ini, n.end_lineno, cuerpo))
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            nombre = (n.targets[0] if isinstance(n, ast.Assign) else n.target).id
            if nombre in VACIOS and VACIOS[nombre][1] > hasta:
                valor, paso = VACIOS[nombre]
                anot = ": list[dict]" if isinstance(n, ast.AnnAssign) else ""
                cortes.append((n.lineno - 1, n.end_lineno, [f"{nombre}{anot} = {valor}   # paso {paso}"]))
    if hasta == 0:
        assert len(cortes) == len(PASO) + len(VACIOS), cortes
    for ini, fin, nuevo in sorted(cortes, reverse=True):
        lin[ini:fin] = nuevo
    texto = "\n".join(lin).rstrip() + "\n"
    compile(texto, "tools.py", "exec")
    return texto


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--hasta", type=int, default=0)
    ap.add_argument("destino", nargs="?")
    a = ap.parse_args()
    texto = generar(a.hasta)
    destino = Path(a.destino) if a.destino else ESQ
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto)
    if not a.destino:
        print(f"esqueleto/pipeline/tools.py: {len(texto.splitlines())} líneas ({len(PASO)} funciones: "
              f"{len(PROVISIONAL)} provisionales y {len(PASO) - len(PROVISIONAL)} sin cuerpo; TOOLS, CLASE, PEDIDO, REINTENTOS y PISTAS vacíos)")
