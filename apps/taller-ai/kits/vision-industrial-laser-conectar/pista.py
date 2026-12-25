# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Pistas, de menos a más. Pide una, inténtalo, y solo entonces pide la que sigue.

    uv run pista.py                   # qué funciones hay y cuántas pistas llevas
    uv run pista.py cruces            # la que sigue: 1 la idea, 2 los pasos, 3 casi el código
    uv run pista.py cruces 1          # repetir una que ya viste

Ninguna pista trae la función completa. La de referencia está en la página, para compararla cuando tu prueba ya pase.
"""
import json
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
FUNCIONES = json.loads((RAIZ / "taller" / "funciones.json").read_text())["funciones"]
VISTAS = RAIZ / ".taller" / "pistas.json"
NOMBRE = ("la idea", "los pasos", "casi el código")


def main(args):
    vistas = json.loads(VISTAS.read_text()) if VISTAS.exists() else {}
    por_id = {f["id"]: f for f in FUNCIONES}
    if not args:
        for f in FUNCIONES:
            print(f"  paso {f['paso']}  {f['id']:<20}{'●' * vistas.get(f['id'], 0)}{'○' * (3 - vistas.get(f['id'], 0))}  {f['hace']}")
        print(f"\nLlevas {sum(vistas.values())} pistas. Pedir pistas no es trampa: así se aprende. Se cuentan para que veas tu avance.")
        return 0
    otros = {f.get("donde", f["id"]).split(".")[-1]: f["id"] for f in FUNCIONES}       # buscar_poros también vale por poros
    args[0] = args[0] if args[0] in por_id else otros.get(args[0], args[0])
    if args[0] not in por_id:
        print(f"No conozco «{args[0]}». Hay: {', '.join(por_id)}")
        return 1
    f, van = por_id[args[0]], vistas.get(args[0], 0)
    if len(args) > 1:
        if args[1] not in ("1", "2", "3"):
            print("Las pistas son 1, 2 y 3.")
            return 1
        n = int(args[1])
        if n > van + 1:
            print(f"Primero la {van + 1}: uv run pista.py {f['id']}")
            return 1
    else:
        n = min(van + 1, 3)
    print(f"{f['firma']}   ·   pipeline/{f['archivo']}\n\nPista {n} de 3, {NOMBRE[n - 1]}\n\n{f['pistas'][n - 1]}\n")
    if n > van:
        vistas[f["id"]] = n
        VISTAS.parent.mkdir(exist_ok=True)
        tmp = VISTAS.with_suffix(".tmp")
        tmp.write_text(json.dumps(vistas))
        os.replace(tmp, VISTAS)
    print(f"Prueba: uv run verificar.py {f['id']}")
    if n == 3:
        print("Es la última. Si sigues atorado, enséñale tu código a Claude Code y pídele que te haga preguntas.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
