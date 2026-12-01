"""Deja listo LiteLLM después de pip install: genera el cliente de su base (Prisma) con el esquema de la 1.111.0.

    python mundo/preparar.py

LiteLLM guarda claves, presupuestos y el registro en Postgres por medio de Prisma. Instalado con pip, el cliente de
Prisma hay que generarlo una vez con el esquema que trae LiteLLM (la imagen de Docker de LiteLLM ya lo trae hecho).
La primera vez Prisma baja sus binarios (≈ 30 s, con internet); después ya no hace falta red. Solo se corre una vez.
"""
from __future__ import annotations

import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import LITELLM_VERSION, TALLER  # noqa: E402

if __name__ == "__main__":
    try:
        v = version("litellm")
    except PackageNotFoundError:
        sys.exit("✗ LiteLLM no está instalado en este Python: source .venv/bin/activate && pip install -r requirements.txt")
    if v != LITELLM_VERSION:
        sys.exit(f"✗ LiteLLM {v} y el kit pide {LITELLM_VERSION}: pip install -r requirements.txt (la versión va fija)")
    import litellm

    esquema = Path(litellm.__file__).parent / "proxy" / "schema.prisma"
    prisma = Path(sys.executable).parent / "prisma"
    r = subprocess.run([str(prisma), "generate", "--schema", str(esquema)], capture_output=True, text=True, timeout=900)
    if r.returncode != 0:
        sys.exit("✗ prisma generate falló:\n" + (r.stdout + r.stderr).strip()[-800:])
    linea = next((l for l in r.stdout.splitlines() if "Generated" in l), r.stdout.strip().splitlines()[-1])
    TALLER.mkdir(exist_ok=True)
    (TALLER / "prisma").write_text(v + "\n")
    print(f"✓ LiteLLM {v} listo: {linea.strip().lstrip('✔ ')}")
