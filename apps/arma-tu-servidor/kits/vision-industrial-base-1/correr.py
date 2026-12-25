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


def del_mundo():
    """Lo que el mundo de esta estación dice de los programas: cuáles aquí no se corren, y que la cámara que usan es la de hoy."""
    try:
        import mundo
    except Exception:  # noqa: BLE001 — un archivo tuyo a medias: el programa que corras te dirá en qué renglón
        return {}
    getattr(mundo, "con_la_camara_de_hoy", lambda: None)()
    return getattr(mundo, "AQUI_NO", {})


if __name__ == "__main__":
    hay = {p.stem: p for c in CARPETAS[1::-1] for p in sorted(c.glob("*.py")) if '__name__ == "__main__"' in p.read_text()}
    aqui_no = del_mundo()
    if len(sys.argv) < 2 or sys.argv[1] not in hay:
        print("Puedes correr:", ", ".join(sorted(x for x in hay if x not in aqui_no)) or "todavía nada")
        raise SystemExit(len(sys.argv) > 1)
    cual = sys.argv[1]
    if cual in aqui_no:
        raise SystemExit(f"«{cual}» aquí no se corre: {aqui_no[cual]}")
    sys.argv = [str(hay[cual]), *sys.argv[2:]]
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    except NotImplementedError as e:
        raise SystemExit(f"Todavía no se puede: {e}. Mira qué falta: uv run verificar.py")
    except ModuleNotFoundError as e:
        raise SystemExit(f"A «{cual}» le falta la librería {e.name}. Prueba directo: uv run {hay[cual].relative_to(RAIZ)}")
