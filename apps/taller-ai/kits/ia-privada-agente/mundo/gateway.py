"""Arranca, para y revisa tu gateway: LiteLLM proxy con tu gateway.yaml y tu gateway.env, dentro de la zona.

    python mundo/gateway.py arrancar   # litellm --config gateway.yaml en 127.0.0.1:4000; espera /health/liveliness
    python mundo/gateway.py parar
    python mundo/gateway.py estado
    python mundo/gateway.py log        # las últimas 40 líneas de .taller/gateway.log
    python mundo/gateway.py chat       # la clave del chat de Ana (la de Open WebUI): .taller/chat.env

Es lo que en el despacho haría systemd (o el contenedor): tener vivo el proceso con sus variables y su log en un lugar,
en la zona de servicio. Aquí corre con sandbox-exec (mundo/red/zona.sb): LiteLLM no puede salir a internet aunque lo
intente, y si lo intenta, queda en su log. La primera vez crea sus tablas en Postgres (≈ 1 a 2 min); después, la
marca .taller/migrado le dice que no vuelva a revisar el esquema (DISABLE_SCHEMA_UPDATE) y arranca más rápido. Las
variables salen de gateway.env: este script no agrega ninguna tuya.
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
from mundo.comun import CHAT_ENV, GATEWAY_ENV, directorio, gw, maestra, mensaje, GATEWAY_LOG, GATEWAY_YAML, RAIZ, TALLER, en_zona, entorno_zona, gateway_url, leer_env  # noqa: E402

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


def version() -> str:
    r = subprocess.run([sys.executable, "-c", "from importlib.metadata import version; print(version('litellm'))"], capture_output=True, text=True)
    return r.stdout.strip() or "?"


def arrancar() -> None:
    if vivo():
        parar()
    if not GATEWAY_YAML.exists() or "model_list" not in GATEWAY_YAML.read_text():
        sys.exit("✗ no encuentro gateway.yaml con su model_list")
    e = leer_env(GATEWAY_ENV)
    if not e.get("LITELLM_MASTER_KEY") or not e.get("DATABASE_URL"):
        sys.exit("✗ gateway.env: faltan LITELLM_MASTER_KEY o DATABASE_URL")
    TALLER.mkdir(exist_ok=True)
    env = entorno_zona({**os.environ, **e})
    if MIGRADO.exists():
        env["DISABLE_SCHEMA_UPDATE"] = "true"
    url = gateway_url()
    host, puerto = url.split("//", 1)[1].split(":")[0], url.rsplit(":", 1)[1]
    log = open(GATEWAY_LOG, "w")
    p = subprocess.Popen(en_zona([litellm_exe(), "--config", str(GATEWAY_YAML), "--host", host, "--port", puerto]), cwd=RAIZ, stdout=log,
                         stderr=subprocess.STDOUT, start_new_session=True, env=env)
    PID.write_text(str(p.pid))
    t0 = time.monotonic()
    while time.monotonic() - t0 < ESPERA_S:
        if p.poll() is not None:
            cola = [l for l in GATEWAY_LOG.read_text().strip().splitlines() if l.strip()][-8:]
            sys.exit("✗ LiteLLM terminó solo (código %s). Lo último del log:\n  %s" % (p.returncode, "\n  ".join(cola)))
        if salud() == 200:
            MIGRADO.touch()
            print(f"▶ gateway arriba (pid {p.pid}) en {url} en {time.monotonic() - t0:.0f} s, en la zona · LiteLLM {version()} · log en .taller/gateway.log")
            return
        time.sleep(1)
    sys.exit(f"✗ el gateway no contestó /health/liveliness en {ESPERA_S} s: python mundo/gateway.py log")


CHAT = {"models": ["chat-grande"], "rpm_limit": 4, "max_parallel_requests": 2}   # la cuota del chat de una persona


def chat() -> None:
    """La clave con la que el chat (Open WebUI) le pide al gateway en nombre de Ana: la del despacho, ya existía antes
    del agente. 4 peticiones por minuto y 2 a la vez: lo de una persona que escribe."""
    ana = next(p for p in directorio()["personas"] if p["usuario"].startswith("ana."))
    gw("/key/delete", {"key_aliases": ["chat-ana"]}, maestra())
    cod, r, _ = gw("/key/generate", {**CHAT, "user_id": ana["oid"], "key_alias": "chat-ana", "metadata": {"uso": "chat"}}, maestra())
    if cod != 200:
        sys.exit(f"✗ /key/generate contestó {cod}: {mensaje(r)}")
    CHAT_ENV.write_text(f"CHAT_CLAVE={r['key']}\n")
    CHAT_ENV.chmod(0o600)
    print(f"✓ clave del chat de Ana: solo chat-grande, {CHAT['rpm_limit']} por minuto, {CHAT['max_parallel_requests']} a la vez (.taller/chat.env)")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "estado"
    if cmd == "arrancar":
        arrancar()
    elif cmd == "parar":
        parar()
    elif cmd == "chat":
        chat()
    elif cmd == "log":
        print("\n".join(GATEWAY_LOG.read_text().splitlines()[-40:]) if GATEWAY_LOG.exists() else "(sin log todavía)")
    else:
        pid = vivo()
        print(f"{'▶ corriendo, pid ' + str(pid) if pid else '■ parado'} · {gateway_url()}/health/liveliness: {salud() or 'sin respuesta'} · LiteLLM {version()}")
