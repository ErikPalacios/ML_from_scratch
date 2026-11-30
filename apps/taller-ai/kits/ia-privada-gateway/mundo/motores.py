"""Los motores del despacho, en tu Mac: 3 copias de chat-grande, el modelo chico y la base de LiteLLM.

    python mundo/motores.py arrancar            # los 4 motores (vLLM del dojo) y Postgres; espera a que contesten
    python mundo/motores.py parar               # todo
    python mundo/motores.py parar copia-2       # solo una (para practicar una copia caída)
    python mundo/motores.py arrancar copia-2    # solo una
    python mundo/motores.py estado
    python mundo/motores.py log copia-1         # las últimas 25 líneas de su log

Cada motor es el vLLM del dojo (mundo/vllm_dojo.py, el de la estación 3): habla la API de vLLM 0.34.0 y tarda lo
que diría la cuenta de servilleta de su GPU. No es vLLM y no mide nada. Las 3 copias son Qwen3 32B en AWQ en una
L40S cada una, como el despacho; el chico es Qwen3 8B en AWQ en una L4 (un ejemplo del dojo). Postgres corre en
Docker: es la base donde LiteLLM guarda claves, presupuestos y el registro. No se toca: es el despacho.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import MOTORES, MUNDO, PG, TALLER, VLLM_CLAVE, motor_vivo  # noqa: E402


def pid_de(nombre: str) -> int | None:
    try:
        pid = int((TALLER / f"{nombre}.pid").read_text())
        os.kill(pid, 0)
        return pid
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None


def arrancar_motor(nombre: str) -> None:
    m = MOTORES[nombre]
    if pid_de(nombre) and motor_vivo(nombre):
        return
    TALLER.mkdir(exist_ok=True)
    cmd = [sys.executable, str(MUNDO / "vllm_dojo.py"), "serve", m["modelo"], "--host", "127.0.0.1", "--port", str(m["puerto"]),
           "--served-model-name", m["nombre"], "--max-model-len", "8192", "--max-num-seqs", "8", "--api-key", VLLM_CLAVE,
           "--reasoning-parser", "qwen3", "--default-chat-template-kwargs", '{"enable_thinking": false}']
    env = dict(os.environ, DOJO_GPU=m["gpu"])
    log = open(TALLER / f"{nombre}.log", "w")
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, env=env)
    (TALLER / f"{nombre}.pid").write_text(str(p.pid))


def parar_motor(nombre: str) -> None:
    pid = pid_de(nombre)
    if pid:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        for _ in range(50):
            if not pid_de(nombre):
                break
            time.sleep(0.1)
    (TALLER / f"{nombre}.pid").unlink(missing_ok=True)


def docker(*args: str, timeout: float = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)


def pg_vivo() -> bool:
    try:
        r = docker("exec", PG["contenedor"], "pg_isready", "-U", PG["usuario"], timeout=10)
        return r.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def arrancar_pg() -> None:
    try:
        r = docker("info", "--format", "{{.ServerVersion}}", timeout=20)
    except FileNotFoundError:
        sys.exit("✗ no encuentro docker: instala Docker Desktop (la base de LiteLLM corre en un contenedor)")
    if r.returncode != 0:
        sys.exit("✗ Docker no contesta: abre Docker Desktop y vuelve a correr esto")
    if docker("start", PG["contenedor"]).returncode != 0:
        r = docker("run", "-d", "--name", PG["contenedor"], "-e", f"POSTGRES_USER={PG['usuario']}", "-e", f"POSTGRES_PASSWORD={PG['clave']}",
                   "-e", f"POSTGRES_DB={PG['base']}", "-p", f"127.0.0.1:{PG['puerto']}:5432", PG["imagen"], timeout=600)
        if r.returncode != 0:
            sys.exit(f"✗ no pude crear el contenedor de Postgres: {r.stderr.strip()[-300:]}")
    for _ in range(60):
        if pg_vivo():
            return
        time.sleep(1)
    sys.exit("✗ Postgres no contestó en 60 s: docker logs " + PG["contenedor"])


def estado() -> list[str]:
    out = []
    for n, m in MOTORES.items():
        vivo = motor_vivo(n)
        out.append(f"{'▶' if vivo else '■'} {n:<8} {m['nombre']:<10} 127.0.0.1:{m['puerto']}  {m['modelo']} en una {m['gpu'].upper()} (simulado)" + ("" if vivo else "  · parado"))
    out.append(f"{'▶' if pg_vivo() else '■'} postgres 127.0.0.1:{PG['puerto']}  la base de LiteLLM ({PG['imagen']}, contenedor {PG['contenedor']})")
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "estado"
    cual = sys.argv[2] if len(sys.argv) > 2 else None
    if cual and cual not in MOTORES:
        sys.exit(f"✗ no existe «{cual}». Hay: {', '.join(MOTORES)}")
    nombres = [cual] if cual else list(MOTORES)
    if cmd == "arrancar":
        if not cual:
            arrancar_pg()
        for n in nombres:
            arrancar_motor(n)
        t0 = time.monotonic()
        while time.monotonic() - t0 < 30 and not all(motor_vivo(n) for n in nombres):
            time.sleep(0.3)
        print("\n".join(l for l in estado() if cual is None or l.split()[1] == cual))
        if not all(motor_vivo(n) for n in nombres):
            sys.exit("✗ algún motor no contestó /health: python mundo/motores.py log <nombre>")
    elif cmd == "parar":
        for n in nombres:
            parar_motor(n)
        if not cual:
            docker("stop", PG["contenedor"])
        print(f"■ parado: {', '.join(nombres)}" + ("" if cual else " y postgres"))
    elif cmd == "log":
        p = TALLER / f"{cual or 'copia-1'}.log"
        print("\n".join(p.read_text().splitlines()[-25:]) if p.exists() else "(sin log todavía)")
    else:
        print("\n".join(estado()))
