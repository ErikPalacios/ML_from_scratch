"""Tu servidor MCP en segundo plano, como proceso aparte: para que lo usen clientes de fuera (panel.py, Claude Code,
curl). No es parte de tu código.

    python3 mundo/fondo.py arrancar     # .venv/bin/python pipeline/servidor_mcp.py, con su log en .taller/mcp.log
    python3 mundo/fondo.py estado
    python3 mundo/fondo.py parar

Ojo: ese proceso tiene SU PROPIA tienda en memoria (empieza como mundo/datos/). Lo que haga un cliente ahí no lo ve
otro proceso. verificar.py, medir.py y conversar.py --mcp no lo usan: sirven tu servidor en un hilo de su proceso,
con la misma tienda que el agente.
"""
from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import PUERTO_MCP, RAIZ, TALLER, VENV  # noqa: E402

PID = TALLER / "mcp.pid"
LOG = TALLER / "mcp.log"


def escucha() -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", PUERTO_MCP)) == 0


def pid() -> int | None:
    try:
        p = int(PID.read_text())
        os.kill(p, 0)
        return p
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None


def arrancar() -> None:
    py = VENV / "bin" / "python"
    if not py.exists():
        sys.exit("✗ falta el entorno: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt")
    if pid() or escucha():
        sys.exit(f"✗ ya hay algo en el puerto {PUERTO_MCP} (python3 mundo/fondo.py estado)")
    TALLER.mkdir(exist_ok=True)
    with LOG.open("w") as log:
        p = subprocess.Popen([str(py), str(RAIZ / "pipeline" / "servidor_mcp.py")], cwd=RAIZ, stdout=log,
                             stderr=subprocess.STDOUT, start_new_session=True)
    PID.write_text(str(p.pid))
    for _ in range(100):
        if escucha():
            print(f"▶ servidor MCP arriba (pid {p.pid}) en http://127.0.0.1:{PUERTO_MCP}/mcp · log en .taller/mcp.log")
            return
        if p.poll() is not None:
            break
        time.sleep(0.1)
    sys.exit("✗ no arrancó; mira .taller/mcp.log:\n" + LOG.read_text()[-1500:])


def parar() -> None:
    p = pid()
    if not p:
        print("■ no había servidor MCP corriendo")
        PID.unlink(missing_ok=True)
        return
    os.kill(p, signal.SIGTERM)
    for _ in range(50):
        if pid() is None or not escucha():
            break
        time.sleep(0.1)
    PID.unlink(missing_ok=True)
    print(f"■ servidor MCP parado (pid {p})")


if __name__ == "__main__":
    que = sys.argv[1] if len(sys.argv) > 1 else "estado"
    if que == "arrancar":
        arrancar()
    elif que == "parar":
        parar()
    else:
        p = pid()
        print(f"servidor MCP: {'arriba, pid ' + str(p) if p else 'abajo'} · puerto {PUERTO_MCP} "
              f"{'ocupado' if escucha() else 'libre'}")
