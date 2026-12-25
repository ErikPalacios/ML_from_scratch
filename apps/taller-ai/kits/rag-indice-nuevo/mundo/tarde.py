"""Pasa la tarde del 24: corre tu pipeline/candidato.py y, mientras el índice nuevo se está construyendo, llegan dos
cambios de permisos a la cola (los avisos 4 y 5). Es lo normal: en C11 la construcción tarda horas y los permisos no paran.

    python mundo/tarde.py
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.avisos import mandar  # noqa: E402
from mundo.comun import INDICES, RAIZ, leer_json  # noqa: E402


def construyendo() -> str | None:
    return next((p.parent.name for p in INDICES.glob("*/manifiesto.json") if (leer_json(p) or {}).get("estado") == "construyendo"), None)


if __name__ == "__main__":
    print("$ python pipeline/candidato.py", flush=True)
    p = subprocess.Popen([sys.executable, "pipeline/candidato.py"], cwd=RAIZ, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    while p.poll() is None and not (n := construyendo()):
        time.sleep(0.02)
    if p.poll() is None:
        print(f"  {n} está «construyendo»: ya leyó el corpus", flush=True)
        mandar(5)
    print(p.communicate()[0].rstrip())
    sys.exit(p.returncode)
