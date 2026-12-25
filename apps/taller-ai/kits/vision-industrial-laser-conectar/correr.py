# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.0", "scipy>=1.14", "pymodbus==3.17.0"]
# ///
"""Corre un programa del kit, tuyo o del mundo, sin que tengas que pensar en carpetas:

    uv run correr.py                  # qué hay para correr
    uv run correr.py medidor          # pipeline/medidor.py
"""
import runpy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
CARPETAS = [RAIZ / "pipeline", RAIZ / "mundo", RAIZ]
sys.dont_write_bytecode = True
sys.path[:0] = [str(c) for c in CARPETAS]

if __name__ == "__main__":
    hay = {p.stem: p for c in CARPETAS[1::-1] for p in sorted(c.glob("*.py")) if '__name__ == "__main__"' in p.read_text()}
    if len(sys.argv) < 2 or sys.argv[1] not in hay:
        print("Puedes correr:", ", ".join(sorted(hay)) or "todavía nada")
        raise SystemExit(len(sys.argv) > 1)
    sys.argv = [str(hay[sys.argv[1]]), *sys.argv[2:]]
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    except NotImplementedError as e:
        raise SystemExit(f"Todavía no se puede: {e}")
