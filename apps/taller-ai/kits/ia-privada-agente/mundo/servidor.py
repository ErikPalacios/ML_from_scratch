"""Arranca, para y revisa tu servidor MCP de expedientes (pipeline/servidor_mcp.py), dentro de la zona.

    python mundo/servidor.py arrancar   # en 127.0.0.1:9951/mcp; espera a que el puerto conteste
    python mundo/servidor.py parar
    python mundo/servidor.py estado
    python mundo/servidor.py log        # las últimas 40 líneas de .taller/servidor.log

Es lo que en el despacho haría systemd: tener vivo el proceso en la zona de servicio, con su log en un lugar. Corre con
sandbox-exec (mundo/red/zona.sb): el servidor que lee los expedientes no tiene ninguna ruta a internet. Cada vez que
cambias pipeline/servidor_mcp.py (o busqueda.py, o registro.py), arráncalo otra vez: un proceso vivo no ve tu cambio.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import PUERTO_MCP, RAIZ, TALLER, en_zona, entorno_zona, escucha  # noqa: E402

PID = TALLER / "servidor.pid"
LOG = TALLER / "servidor.log"
ESPERA_S = 30


def vivo() -> int | None:
    try:
        pid = int(PID.read_text())
        os.kill(pid, 0)
        return pid
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None


def parar(callado: bool = False) -> None:
    pid = vivo()
    if pid:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        for _ in range(100):
            if not vivo() and not escucha(PUERTO_MCP):
                break
            time.sleep(0.1)
        else:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if not callado:
            print(f"■ servidor MCP parado (pid {pid})")
    PID.unlink(missing_ok=True)


def arrancar() -> None:
    parar(callado=True)
    if escucha(PUERTO_MCP):
        sys.exit(f"✗ el puerto {PUERTO_MCP} ya está ocupado por otro proceso: lsof -i :{PUERTO_MCP}")
    TALLER.mkdir(exist_ok=True)
    log = open(LOG, "w")
    p = subprocess.Popen(en_zona([sys.executable, str(RAIZ / "pipeline" / "servidor_mcp.py")]), cwd=RAIZ, stdout=log,
                         stderr=subprocess.STDOUT, start_new_session=True, env=entorno_zona())
    PID.write_text(str(p.pid))
    t0 = time.monotonic()
    while time.monotonic() - t0 < ESPERA_S:
        if p.poll() is not None:
            cola = [l for l in LOG.read_text().strip().splitlines() if l.strip()][-8:]
            sys.exit("✗ el servidor terminó solo (código %s). Lo último del log:\n  %s" % (p.returncode, "\n  ".join(cola)))
        if escucha(PUERTO_MCP):
            print(f"▶ servidor MCP arriba (pid {p.pid}) en http://127.0.0.1:{PUERTO_MCP}/mcp, en la zona · log en .taller/servidor.log")
            return
        time.sleep(0.2)
    sys.exit(f"✗ el servidor no abrió el puerto {PUERTO_MCP} en {ESPERA_S} s: python mundo/servidor.py log")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "estado"
    if cmd == "arrancar":
        arrancar()
    elif cmd == "parar":
        parar()
    elif cmd == "log":
        print("\n".join(LOG.read_text().splitlines()[-40:]) if LOG.exists() else "(sin log todavía)")
    else:
        pid = vivo()
        print(f"{'▶ corriendo, pid ' + str(pid) if pid else '■ parado'} · 127.0.0.1:{PUERTO_MCP}/mcp " +
              ("contesta" if escucha(PUERTO_MCP) else "no contesta"))
