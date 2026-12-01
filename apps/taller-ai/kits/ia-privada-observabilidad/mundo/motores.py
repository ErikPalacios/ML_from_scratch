"""El servidor de modelos del despacho, en tu Mac: 3 réplicas de chat-grande y chat-chico.

    python mundo/motores.py arrancar          # las 4; espera a que contesten /health
    python mundo/motores.py parar             # todas
    python mundo/motores.py parar r2          # solo una (una réplica caída)
    python mundo/motores.py arrancar r2       # solo una, con lo que diga motores.env ahora
    python mundo/motores.py estado
    python mundo/motores.py log r2            # las últimas 25 líneas de su log

- r1, r2, r3: el vLLM del dojo (mundo/vllm_dojo.py, el de la estación 3). SIMULADO: habla la API de vLLM 0.34.0 y
  publica sus métricas con los nombres reales (vllm:num_requests_waiting, vllm:kv_cache_usage_perc,
  vllm:num_preemptions_total, vllm:time_to_first_token_seconds…), pero sus tiempos son la cuenta de servilleta de
  Qwen3 32B AWQ en una L40S. No es vLLM y no mide nada.
- chico: llama-server de verdad con Qwen3 0.6B (modelo/chico/), con --metrics: sus números sí son de tu Mac.
No se toca: es el despacho. Los procesos quedan en segundo plano; su pid y su log, en .taller/.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import CHICO, MOTORES_ENV, MUNDO, RAIZ, REPLICAS, TALLER, leer_env, vivo  # noqa: E402

TODOS = [*REPLICAS, "chico"]
ESPERA_S = 90


def puerto(n: str) -> int:
    return CHICO if n == "chico" else REPLICAS[n]


def pid_de(n: str) -> int | None:
    try:
        pid = int((TALLER / f"{n}.pid").read_text())
        os.kill(pid, 0)
        return pid
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None


def comando(n: str) -> tuple[list[str], dict]:
    e = leer_env(MOTORES_ENV)
    if n == "chico":
        exe = shutil.which("llama-server")
        if not exe:
            sys.exit("✗ no encuentro llama-server: brew install llama.cpp (1.1.0 o más nuevo)")
        modelo = RAIZ / e["CHICO_MODELO"]
        if not modelo.exists():
            sys.exit(f"✗ falta {e['CHICO_MODELO']}: python mundo/modelos.py")
        return [exe, "-m", str(modelo), "--alias", e["CHICO_ALIAS"], "--host", "127.0.0.1", "--port", str(CHICO),
                "-c", e["CHICO_CONTEXTO"], "-np", e.get("CHICO_PARALELO", "1"), "--reasoning", "off", "--metrics",
                "--api-key", e["VLLM_CLAVE"]], dict(os.environ)
    cmd = [sys.executable, str(MUNDO / "vllm_dojo.py"), "serve", e["MODELO"], "--host", "127.0.0.1", "--port", str(REPLICAS[n]),
           "--served-model-name", e["NOMBRE"], "--max-model-len", e["MAX_MODEL_LEN"], "--max-num-seqs", e["MAX_NUM_SEQS"],
           "--api-key", e["VLLM_CLAVE"], "--reasoning-parser", "qwen3", "--default-chat-template-kwargs", '{"enable_thinking": false}']
    if e.get("TTFT_BUCKETS"):
        cmd += ["--custom-histogram-buckets", json.dumps({"time_to_first_token": [float(x) for x in e["TTFT_BUCKETS"].split(",")]})]
    if e.get(f"MEMORIA_{n.upper()}"):
        cmd += ["--gpu-memory-utilization", e[f"MEMORIA_{n.upper()}"]]
    return cmd, dict(os.environ, DOJO_GPU="l40s")


def arrancar_uno(n: str) -> None:
    if pid_de(n) and vivo(puerto(n)):
        return
    parar_uno(n)
    TALLER.mkdir(exist_ok=True)
    cmd, env = comando(n)
    log = open(TALLER / f"{n}.log", "w")
    p = subprocess.Popen(cmd, cwd=RAIZ, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, env=env)
    (TALLER / f"{n}.pid").write_text(str(p.pid))


def parar_uno(n: str) -> None:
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


def linea(n: str) -> str:
    e = leer_env(MOTORES_ENV)
    ok = vivo(puerto(n))
    if n == "chico":
        que = f"chat-chico  llama-server con Qwen3 0.6B Q8_0 (de verdad)"
    else:
        mem = e.get(f"MEMORIA_{n.upper()}")
        que = f"chat-grande {e['NOMBRE']} en el vLLM del dojo (SIMULADO: L40S)" + (f" · --gpu-memory-utilization {mem}" if mem else "")
    return f"{'▶' if ok else '■'} {n:<5} 127.0.0.1:{puerto(n)}  {que}" + ("" if ok else "  · parado")


def arrancar(nombres: list[str]) -> None:
    for n in nombres:
        arrancar_uno(n)
    t0 = time.monotonic()
    while time.monotonic() - t0 < ESPERA_S and not all(vivo(puerto(n)) for n in nombres):
        for n in nombres:
            pid = pid_de(n)
            if not pid and not vivo(puerto(n)):
                cola = (TALLER / f"{n}.log").read_text().strip().splitlines()[-4:]
                sys.exit(f"✗ {n} terminó solo. Lo último de su log:\n  " + "\n  ".join(cola))
        time.sleep(0.3)
    print("\n".join(linea(n) for n in nombres))
    if not all(vivo(puerto(n)) for n in nombres):
        sys.exit("✗ alguno no contestó /health: python mundo/motores.py log <nombre>")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "estado"
    cual = sys.argv[2] if len(sys.argv) > 2 else None
    if cual and cual not in TODOS:
        sys.exit(f"✗ no existe «{cual}». Hay: {', '.join(TODOS)}")
    nombres = [cual] if cual else TODOS
    if cmd == "arrancar":
        arrancar(nombres)
    elif cmd == "parar":
        for n in nombres:
            parar_uno(n)
        print(f"■ parado: {', '.join(nombres)}")
    elif cmd == "log":
        p = TALLER / f"{cual or 'r1'}.log"
        print("\n".join(p.read_text().splitlines()[-25:]) if p.exists() else "(sin log todavía)")
    else:
        print("\n".join(linea(n) for n in nombres))
