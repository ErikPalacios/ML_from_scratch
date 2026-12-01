"""Arranca, para y revisa el gateway: LiteLLM proxy con tu gateway.yaml y gateway.env, en segundo plano.

    python mundo/gateway.py arrancar   # litellm --config gateway.yaml en 127.0.0.1:4000; espera /health/liveliness
    python mundo/gateway.py parar
    python mundo/gateway.py estado
    python mundo/gateway.py log        # las últimas 40 líneas de .taller/gateway.log

Es lo que en el despacho haría systemd (o el contenedor): tener vivo el proceso con sus variables y su log en un lugar.
La primera vez LiteLLM crea sus tablas en Postgres (la base de la máquina de gestión) (≈ 1 a 2 min); después, la marca .taller/migrado le dice que no
vuelva a revisar el esquema (DISABLE_SCHEMA_UPDATE) y arranca en segundos. Las variables salen de gateway.env:
este script no agrega ninguna tuya.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import GATEWAY, GATEWAY_ENV, GATEWAY_YAML as CONFIG, RAIZ, TALLER, leer_env  # noqa: E402


def gateway_url() -> str:
    return leer_env(GATEWAY_ENV).get("GATEWAY_URL") or f"http://127.0.0.1:{GATEWAY}"

LOG = TALLER / "gateway.log"
PID = TALLER / "gateway.pid"
MIGRADO = TALLER / "migrado"
ESPERA_S = 300


def vivo() -> int | None:
    try:
        pid = int(PID.read_text())
        os.kill(pid, 0)
        return pid
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None


def salud(timeout: float = 2) -> int | None:
    try:
        with urllib.request.urlopen(gateway_url() + "/health/liveliness", timeout=timeout) as r:
            return r.status
    except Exception:  # noqa: BLE001
        return None


def parar() -> None:
    pid = vivo()
    if pid:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        for _ in range(100):
            if not vivo():
                break
            time.sleep(0.2)
        else:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        print(f"■ gateway parado (pid {pid})")
    PID.unlink(missing_ok=True)


def litellm_exe() -> str:
    exe = Path(sys.executable).parent / "litellm"
    if not exe.exists():
        sys.exit("✗ no encuentro litellm junto a este Python: activa el entorno (source .venv/bin/activate) y corre pip install -r requirements.txt")
    return str(exe)


def arrancar() -> None:
    if vivo():
        parar()
    if not CONFIG.exists() or "model_list" not in CONFIG.read_text():
        sys.exit("✗ gateway.yaml no tiene model_list (viene en el kit: ¿lo borraste?)")
    e = leer_env(GATEWAY_ENV)
    if not e.get("LITELLM_MASTER_KEY") or not e.get("DATABASE_URL"):
        sys.exit("✗ gateway.env: faltan LITELLM_MASTER_KEY o DATABASE_URL (viene en el kit)")
    TALLER.mkdir(exist_ok=True)
    env = {**os.environ, **e}
    if MIGRADO.exists():
        env["DISABLE_SCHEMA_UPDATE"] = "true"
    url = gateway_url()
    host, puerto = url.split("//", 1)[1].split(":")[0], url.rsplit(":", 1)[1]
    log = open(LOG, "w")
    p = subprocess.Popen([litellm_exe(), "--config", str(CONFIG), "--host", host, "--port", puerto], cwd=RAIZ, stdout=log,
                         stderr=subprocess.STDOUT, start_new_session=True, env=env)
    PID.write_text(str(p.pid))
    t0 = time.monotonic()
    while time.monotonic() - t0 < ESPERA_S:
        if p.poll() is not None:
            cola = [l for l in LOG.read_text().strip().splitlines() if l.strip()][-8:]
            sys.exit("✗ LiteLLM terminó solo (código %s). Lo último del log:\n  %s" % (p.returncode, "\n  ".join(cola)))
        if salud() == 200:
            MIGRADO.touch()
            print(f"▶ gateway arriba (pid {p.pid}) en {url} en {time.monotonic() - t0:.0f} s · LiteLLM {version()} · log en .taller/gateway.log")
            return
        time.sleep(1)
    sys.exit(f"✗ el gateway no contestó /health/liveliness en {ESPERA_S} s: python mundo/gateway.py log")


def version() -> str:
    r = subprocess.run([sys.executable, "-c", "from importlib.metadata import version; print(version('litellm'))"], capture_output=True, text=True)
    return r.stdout.strip() or "?"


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
        print(f"{'▶ corriendo, pid ' + str(pid) if pid else '■ parado'} · {gateway_url()}/health/liveliness: {salud() or 'sin respuesta'} · LiteLLM {version()}")
