"""Corre las pruebas de un ejercicio con una semilla, en un proceso aparte (si tu código se cuelga, no se cuelga la CLI).

Uso interno: python -m entreno.correr <carpeta-ejercicio> <semilla> <carpeta-datos> <carpeta-solucion>
Imprime un JSON por prueba: {"prueba": ..., "que": ..., "ok": ..., "mensaje": ...}
"""

from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

from .catalogo import KIT, importar
from .prueba import Ctx, Fallo


def main() -> None:
    carpeta, semilla, datos, solucion = Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    sys.path.insert(0, str(carpeta))
    modulo = importar(carpeta / "pruebas.py", "pruebas_ejercicio")
    ctx = Ctx(datos=datos, semilla=semilla, solucion=solucion, kit=KIT)
    for nombre, funcion in vars(modulo).items():
        if not (nombre.startswith("prueba_") and callable(funcion)):
            continue
        que = (funcion.__doc__ or nombre).strip().splitlines()[0]
        try:
            funcion(ctx)
            resultado = {"prueba": nombre, "que": que, "ok": True, "mensaje": ""}
        except Fallo as fallo:
            resultado = {"prueba": nombre, "que": que, "ok": False, "mensaje": str(fallo)}
        except Exception as error:  # noqa: BLE001 - un error en tu código se muestra como mensaje
            pila = traceback.extract_tb(error.__traceback__)
            mias = [marco for marco in pila if str(solucion) in marco.filename] or pila[-1:]
            donde = f" ({Path(mias[-1].filename).name}, línea {mias[-1].lineno})" if mias else ""
            resultado = {"prueba": nombre, "que": que, "ok": False,
                         "mensaje": f"Tu código lanzó {type(error).__name__}: {error}{donde}"}
        print(json.dumps(resultado, ensure_ascii=False), flush=True)
        if not resultado["ok"]:
            break  # la primera que falla basta: las siguientes suelen fallar por lo mismo


if __name__ == "__main__":
    main()
