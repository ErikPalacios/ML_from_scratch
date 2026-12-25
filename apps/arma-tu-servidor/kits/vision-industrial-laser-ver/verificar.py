# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14", "pymodbus==3.17.0"]
# ///
"""Revisa lo que llevas. Cada función tiene su prueba, y cada prueba te dice qué falta.

    uv run verificar.py               # todo
    uv run verificar.py cruces        # una función o una revisión
    uv run verificar.py --paso 4      # las de un paso del guiado
"""
import sys

sys.dont_write_bytecode = True
from taller.probar import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
