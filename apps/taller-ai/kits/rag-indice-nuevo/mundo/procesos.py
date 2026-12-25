"""Arranca, para y revisa los cinco procesos de la estación. Cada uno corre en segundo plano, con su log en .taller/.

    python mundo/procesos.py arrancar azul carril     # los que digas; espera a que cada uno conteste
    python mundo/procesos.py arrancar                 # llm, azul y carril: lo que usan las personas
    python mundo/procesos.py parar verde              # sin nombres, todos
    python mundo/procesos.py estado
    python mundo/procesos.py log azul                 # las últimas 40 líneas

- azul    la API de las personas (9932): el índice del alias c11.
- verde   el mismo código con el índice candidato (9942): solo le preguntan la sombra y el examen.
- carril  tu pipeline/carril.py --seguir: aplica los avisos de permisos cada carril.cada_s.
- llm     llama-server con Qwen3 0.6B (servidor.env, 9931): escribe las respuestas de las dos APIs.
- juez    llama-server con Qwen3 4B (juez.env, 9933): califica el examen. Usa ≈ 3 GB: arráncalo solo para eso.

Es lo que en C11 hace Kubernetes: tener cada proceso vivo y su log en un lugar. Tu código no los arranca.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import CANDIDATO, CONFIG, INDICES, RAIZ, TALLER, leer_env, leer_json  # noqa: E402

TODOS = ("llm", "juez", "azul", "verde", "carril")
DE_SIEMPRE = ("llm", "azul", "carril")


def _pid(s: str) -> Path:
    return TALLER / f"{s}.pid"


def log(s: str) -> Path:
    return TALLER / f"{s}.log"


def url(s: str) -> str:
    if s in ("azul", "verde"):
        a = yaml.safe_load(CONFIG.read_text())["api"]
        return f"http://{a['host']}:{a['puerto' if s == 'azul' else 'puerto_verde']}"
    e = leer_env(RAIZ / ("servidor.env" if s == "llm" else "juez.env"))
    return f"http://{e['HOST']}:{e['PUERTO']}"


def vivo(s: str) -> int | None:
    """El pid, si sigue vivo y es nuestro (un pid viejo lo puede tener ya otro programa)."""
    try:
        pid = int(_pid(s).read_text())
        os.kill(pid, 0)
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None
    orden = subprocess.run(["ps", "-o", "stat=,command=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    marca = {"llm": "llama-server", "juez": "llama-server", "carril": "carril.py"}.get(s, "uvicorn")
    return pid if (marca in orden or "servir" in orden) and not orden.startswith("Z") else None


def pedir(u: str, timeout: float = 2) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(u, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except json.JSONDecodeError:
            return e.code, {}
    except Exception as e:  # noqa: BLE001
        return 0, {"error": str(e)}


def salud(s: str) -> tuple[bool, str]:
    if s == "carril":
        if not vivo(s):
            return False, "sin latido"
        from datetime import datetime, timezone

        x = leer_json(INDICES / "carril.json")
        if not x:
            return False, "todavía no da su primer latido"
        seg = (datetime.now(timezone.utc) - datetime.fromisoformat(x["latido"])).total_seconds()
        cada = yaml.safe_load(CONFIG.read_text())["carril"]["cada_s"]
        return seg < 3 * cada + 2 and x["pid"] == vivo(s), f"último latido hace {seg:.0f} s"
    if s in ("azul", "verde"):
        st, d = pedir(url(s) + "/listo")
        i = d.get("indice") or {}
        return st == 200, f"sirve {i.get('sirviendo')}" + (f" · ✗ {i['error']}" if i.get("error") else "") if i else f"no contesta en {url(s)}"
    st, _ = pedir(url(s) + "/health")
    return st == 200, f"{url(s)}" + ("" if st == 200 else " no contesta")


def parar(s: str) -> None:
    pid = vivo(s)
    if pid:
        try:
            os.killpg(pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            pass
        for _ in range(100):
            if not vivo(s):
                break
            time.sleep(0.1)
        else:
            os.killpg(pid, signal.SIGKILL)
        print(f"■ {s} parado")
    _pid(s).unlink(missing_ok=True)


def parar_todo(cuales=TODOS) -> None:
    for s in cuales:
        parar(s)


def arrancar(s: str) -> None:
    parar(s)
    TALLER.mkdir(exist_ok=True)
    env = dict(os.environ, PYTHONUNBUFFERED="1")
    env.pop("RAG_ALIAS", None)
    if s in ("llm", "juez"):
        orden = ["bash", "servir.sh" if s == "llm" else "servir-juez.sh"]
    elif s == "carril":
        (INDICES / "carril.json").unlink(missing_ok=True)
        orden = [sys.executable, "pipeline/carril.py", "--seguir"]
    else:
        if s == "verde":
            env["RAG_ALIAS"] = CANDIDATO
        h, p = url(s).removeprefix("http://").split(":")
        orden = [sys.executable, "-m", "uvicorn", "api:app", "--app-dir", "pipeline", "--host", h, "--port", p, "--no-access-log", "--log-level", "warning"]
        if pedir(url(s) + "/health")[0]:
            sys.exit(f"✗ ya hay algo contestando en {url(s)} que no arrancó este kit: lsof -iTCP:{p} -sTCP:LISTEN")
    with open(log(s), "w") as f:
        proc = subprocess.Popen(orden, cwd=RAIZ, env=env, stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
    _pid(s).write_text(str(proc.pid))
    t0 = time.time()
    while time.time() - t0 < 120:
        if proc.poll() is not None:
            _pid(s).unlink(missing_ok=True)
            sys.exit(f"✗ {s} terminó solo (código {proc.returncode}). Lo último de su log:\n  " + "\n  ".join(log(s).read_text().strip().splitlines()[-8:]))
        ok, que = salud(s)
        if ok:
            print(f"▶ {s:<6} arriba en {time.time() - t0:.0f} s · {que}")
            return
        if s in ("azul", "verde") and time.time() - t0 > 20 and pedir(url(s) + "/health")[0] == 200:
            sys.exit(f"✗ {s} arrancó pero no está lista: {que}\n  python mundo/procesos.py log {s}")
        time.sleep(0.3)
    sys.exit(f"✗ {s} no quedó listo en 120 s: python mundo/procesos.py log {s}")


if __name__ == "__main__":
    cmd, nombres = (sys.argv[1] if len(sys.argv) > 1 else "estado"), sys.argv[2:]
    if any(n not in TODOS for n in nombres):
        sys.exit(f"✗ los procesos son: {', '.join(TODOS)}")
    if cmd == "arrancar":
        for n in nombres or DE_SIEMPRE:
            arrancar(n)
    elif cmd == "parar":
        parar_todo(nombres or TODOS)
    elif cmd == "log":
        for n in nombres or TODOS:
            print(f"--- {n}\n" + ("\n".join(log(n).read_text().splitlines()[-40:]) if log(n).exists() else "(sin log)"))
    else:
        for n in nombres or TODOS:
            ok, que = salud(n) if vivo(n) else (False, "parado")
            print(f"{'▶' if ok else '■' if que == 'parado' else '✗'} {n:<6} {que}")
