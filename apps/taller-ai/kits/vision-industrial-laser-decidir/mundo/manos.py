# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14"]
# ///
"""Lo que haría el técnico con las manos: limpiar, atornillar, cambiar. Tú decides qué, después de medir.

    uv run correr.py manos                 # qué se puede hacer
    uv run correr.py manos lampara         # hazlo

Cada arreglo a ciegas cuesta tiempo de línea. Por eso te dice si hacía falta.
"""
import json
import sys

from acciones import ACCIONES                       # de cada estación: {nombre: (qué se hace, [claves de estado.json])}
from mundo import AQUI, SANO, estado


def main(args):
    if len(args) != 1 or args[0] not in ACCIONES:
        for k, (que, _) in ACCIONES.items():
            print(f"  {k:<12}{que}")
        return len(args) > 0
    que, claves = ACCIONES[args[0]]
    hoy = estado()
    mal = [c for c in claves if hoy[c] != SANO[c]]
    ruta = AQUI / "estado.json"
    if ruta.exists():
        ruta.write_text(json.dumps({k: v for k, v in json.loads(ruta.read_text()).items() if k not in claves}) + "\n")
    print(f"Listo: {que}.", "Sí hacía falta." if mal else "Pero estaba bien: paraste la línea para nada.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
