"""Los motores del despacho, en tu Mac: chat-grande, chat-chico y el juez (llama-server, dentro de la zona) y la base
del gateway.

    python mundo/motores.py arrancar            # Postgres (Docker) y los tres motores; espera a que contesten
    python mundo/motores.py parar               # todo
    python mundo/motores.py parar grande        # solo uno (grande, chico o juez)
    python mundo/motores.py arrancar juez       # solo uno
    python mundo/motores.py estado
    python mundo/motores.py log grande          # las últimas 25 líneas de su log

Cada motor es llama-server con lo que dice motores.env (modelo, dónde escucha, contexto, razonamiento y su clave),
lanzado dentro de la zona (sandbox-exec): no puede salir a internet. En el despacho son vLLM con Qwen3 32B AWQ y un
modelo chico de respaldo, y el juez es el mismo 32B con una clave de servicio; aquí, Qwen3 1.7B (chat-grande), Qwen3
0.6B (chat-chico) y Qwen3 4B (el juez, el de la RAG 9), y la cuenta es la misma: el gateway habla con ellos por HTTP
en 127.0.0.1. Postgres corre en Docker (fuera de la zona: Docker es un servicio del
sistema) y solo escucha en 127.0.0.1:5434. No se toca: es el despacho.
"""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import MODELO_DE, MOTORES, PG, RAIZ, TALLER, en_zona, entorno_zona, escucha, motor_vivo, motores_env  # noqa: E402

ESPERA_S = 180   # cargar 1.3 a 2.5 GB de pesos y preparar Metal: unos segundos; la primera vez tras reiniciar la Mac, más


def pid_de(n: str) -> int | None:
    try:
        pid = int((TALLER / f"{n}.pid").read_text())
        os.kill(pid, 0)
        return pid
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None


def comando(n: str) -> list[str]:
    e, N = motores_env(), n.upper()
    exe = shutil.which("llama-server")
    if not exe:
        sys.exit("✗ no encuentro llama-server: brew install llama.cpp (1.1.0 o más nuevo)")
    return [exe, "-m", str(RAIZ / e[f"{N}_MODELO"]), "--alias", e[f"{N}_ALIAS"], "--host", e["HOST"], "--port", e[f"{N}_PUERTO"],
            "-c", e[f"{N}_CONTEXTO"], "-np", e.get("PARALELO", "1"), "--reasoning", e[f"{N}_RAZONAMIENTO"], "--api-key", e["VLLM_CLAVE"]]


def arrancar_motor(n: str) -> None:
    if pid_de(n) and motor_vivo(n):
        return
    TALLER.mkdir(exist_ok=True)
    log = open(TALLER / f"{n}.log", "w")
    # sandbox-exec reemplaza su proceso por llama-server: el pid que se guarda es el del motor, ya dentro de la zona
    p = subprocess.Popen(en_zona(comando(n)), cwd=RAIZ, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, env=entorno_zona())
    (TALLER / f"{n}.pid").write_text(str(p.pid))


def parar_motor(n: str) -> None:
    pid = pid_de(n)
    if pid:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        for _ in range(100):
            if not pid_de(n):
                break
            time.sleep(0.1)
        else:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    (TALLER / f"{n}.pid").unlink(missing_ok=True)


def docker(*args: str, timeout: float = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)


def pg_vivo() -> bool:
    """¿Postgres acepta conexiones en 127.0.0.1:5434? (por TCP: funciona igual dentro de la zona, donde no hay Docker)."""
    return escucha(PG["puerto"])


def arrancar_pg() -> None:
    try:
        r = docker("info", "--format", "{{.ServerVersion}}", timeout=20)
    except FileNotFoundError:
        sys.exit("✗ no encuentro docker: instala Docker Desktop (la base del gateway corre en un contenedor)")
    if r.returncode != 0:
        sys.exit("✗ Docker no contesta: abre Docker Desktop y vuelve a correr esto")
    if docker("start", PG["contenedor"]).returncode != 0:
        r = docker("run", "-d", "--name", PG["contenedor"], "-e", f"POSTGRES_USER={PG['usuario']}", "-e", f"POSTGRES_PASSWORD={PG['clave']}",
                   "-e", f"POSTGRES_DB={PG['base']}", "-p", f"127.0.0.1:{PG['puerto']}:5432", PG["imagen"], timeout=600)
        if r.returncode != 0:
            sys.exit(f"✗ no pude crear el contenedor de Postgres: {r.stderr.strip()[-300:]}")
    for _ in range(60):
        if docker("exec", PG["contenedor"], "pg_isready", "-U", PG["usuario"], timeout=10).returncode == 0:
            return
        time.sleep(1)
    sys.exit("✗ Postgres no contestó en 60 s: docker logs " + PG["contenedor"])


def estado() -> list[str]:
    e, out = motores_env(), []
    for n in MOTORES:
        N, vivo = n.upper(), motor_vivo(n)
        out.append(f"{'▶' if vivo else '■'} {n:<7} {MODELO_DE[n]:<12} {e['HOST']}:{e[f'{N}_PUERTO']}  {e[f'{N}_ALIAS']} · contexto {e[f'{N}_CONTEXTO']} · "
                   f"razonamiento {e[f'{N}_RAZONAMIENTO']} (llama-server, en la zona)" + ("" if vivo else "  · parado"))
    out.append(f"{'▶' if pg_vivo() else '■'} postgres 127.0.0.1:{PG['puerto']}  la base del gateway ({PG['imagen']}, contenedor {PG['contenedor']})")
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
        while time.monotonic() - t0 < ESPERA_S and not all(motor_vivo(n) for n in nombres):
            if any(not pid_de(n) for n in nombres):
                break
            time.sleep(0.5)
        print("\n".join(l for l in estado() if cual is None or l.split()[1] == cual))
        if not all(motor_vivo(n) for n in nombres):
            sys.exit("✗ algún motor no contestó /health: python mundo/motores.py log <grande|chico|juez>")
    elif cmd == "parar":
        for n in nombres:
            parar_motor(n)
        if not cual:
            docker("stop", PG["contenedor"])
        print(f"■ parado: {', '.join(nombres)}" + ("" if cual else " y postgres"))
    elif cmd == "log":
        p = TALLER / f"{cual or 'grande'}.log"
        print("\n".join(p.read_text().splitlines()[-25:]) if p.exists() else "(sin log todavía)")
    else:
        print("\n".join(estado()))
