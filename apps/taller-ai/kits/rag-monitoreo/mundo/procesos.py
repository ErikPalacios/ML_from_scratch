"""Arranca, para y revisa los procesos de la estación. Cada uno corre en segundo plano, con su log en .taller/.

    python mundo/procesos.py arrancar                 # llm, azul, carril e ingesta: el asistente en operación
    python mundo/procesos.py arrancar sonda medidor   # los que digas; espera a que cada uno conteste
    python mundo/procesos.py parar juez               # sin nombres, todos
    python mundo/procesos.py estado
    python mundo/procesos.py log azul                 # las últimas 40 líneas

El asistente (viene dado):
- llm         llama-server con Qwen3 0.6B (servidor.env, 9931): escribe las respuestas.
- azul        la API que usan las personas (config api.puerto, 9932). Cuenta con tu pipeline/contar.py.
- carril      pipeline/carril.py --seguir: aplica los avisos de permisos cada carril.cada_s.
- ingesta     mundo/ingesta.py --seguir: les pide a las fuentes lo que cambió y rehace el índice.
La vigilancia:
- sonda       tu pipeline/sonda.py --seguir: una ronda cada sonda.cada_s.
- medidor     tu pipeline/medidor.py --servir (config medidor.puerto, 9934): publica /metrics.
- prometheus  lee la API y el medidor cada 5 s y evalúa tus reglas (9935; ábrelo en el navegador).
- buzon       mundo/buzon.py (9936): recibe las alertas, en el lugar de Alertmanager.
- juez        llama-server con Qwen3 4B (juez.env, 9933): solo para fidelidad.py. Usa ≈ 3 GB: arráncalo solo para eso.

Es lo que en C11 hace Kubernetes: tener cada proceso vivo y su log en un lugar. Tu código no los arranca.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import CONFIG, INDICES, OBS, PUERTO_BUZON, PUERTO_PROMETHEUS, RAIZ, TALLER, VIGILANCIA, leer_env, leer_json  # noqa: E402

ASISTENTE = ("llm", "azul", "carril", "ingesta")
VIGIAS = ("sonda", "medidor", "prometheus", "buzon")
TODOS = ASISTENTE + VIGIAS + ("juez",)
MARCA = {"llm": "llama-server", "juez": "llama-server", "azul": "uvicorn", "carril": "carril.py", "ingesta": "ingesta.py",
         "sonda": "sonda.py", "medidor": "medidor.py", "prometheus": "prometheus", "buzon": "buzon.py"}


def _pid(s: str) -> Path:
    return TALLER / f"{s}.pid"


def log(s: str) -> Path:
    return TALLER / f"{s}.log"


def url(s: str) -> str:
    c = yaml.safe_load(CONFIG.read_text())
    if s == "azul":
        return f"http://{c['api']['host']}:{c['api']['puerto']}"
    if s in ("llm", "juez"):
        e = leer_env(RAIZ / ("servidor.env" if s == "llm" else "juez.env"))
        return f"http://{e['HOST']}:{e['PUERTO']}"
    return f"http://127.0.0.1:{ {'medidor': c['medidor']['puerto'], 'prometheus': PUERTO_PROMETHEUS, 'buzon': PUERTO_BUZON}[s]}"


def vivo(s: str) -> int | None:
    """El pid, si sigue vivo y es nuestro (un pid viejo lo puede tener ya otro programa)."""
    try:
        pid = int(_pid(s).read_text())
        os.kill(pid, 0)
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None
    orden = subprocess.run(["ps", "-o", "stat=,command=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return pid if (MARCA[s] in orden or "servir" in orden) and not orden.startswith("Z") else None


def pedir(u: str, timeout: float = 2, crudo: bool = False):
    """(código HTTP, cuerpo). 0 si no contesta."""
    try:
        with urllib.request.urlopen(u, timeout=timeout) as r:
            b = r.read()
            return r.status, b.decode() if crudo else json.loads(b)
    except urllib.error.HTTPError as e:
        b = e.read().decode(errors="replace")
        try:
            return e.code, b if crudo else json.loads(b or "{}")
        except json.JSONDecodeError:
            return e.code, {}
    except Exception as e:  # noqa: BLE001
        return 0, str(e) if crudo else {"error": str(e)}


def hace_s(iso: str) -> float:
    return (datetime.now(timezone.utc) - datetime.fromisoformat(iso)).total_seconds()


def salud(s: str) -> tuple[bool, str]:
    if s in ("carril", "ingesta", "sonda"):
        if not vivo(s):
            return False, "sin latido"
        x = leer_json(VIGILANCIA / "sonda.json" if s == "sonda" else INDICES / f"{s}.json")
        latido = x and x.get("latido" if s != "sonda" else "hora")
        if not latido or datetime.fromisoformat(latido).timestamp() < _pid(s).stat().st_mtime:
            return False, "todavía no da su primer latido desde que arrancó"
        c = yaml.safe_load(CONFIG.read_text())
        seg, margen = hace_s(latido), 3 * c[s]["cada_s"] + 5 + (c["sonda"]["espera_s"] if s == "sonda" else 0)
        return seg < margen, f"último latido hace {seg:.0f} s"
    if s == "azul":
        st, d = pedir(url(s) + "/listo")
        i = d.get("indice") or {}
        return st == 200, f"sirve {i.get('sirviendo')}" + (f" · ✗ {i['error']}" if i.get("error") else "") if i else f"no contesta en {url(s)}"
    ruta = {"prometheus": "/-/ready", "medidor": "/metrics"}.get(s, "/health")
    st, _ = pedir(url(s) + ruta, timeout=5, crudo=True)
    return st == 200, url(s) + ("" if st == 200 else " no contesta")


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
    for s in reversed(cuales):
        parar(s)


def _orden(s: str) -> list[str]:
    if s in ("llm", "juez"):
        return ["bash", "servir.sh" if s == "llm" else "servir-juez.sh"]
    if s == "azul":
        h, p = url(s).removeprefix("http://").split(":")
        return [sys.executable, "-m", "uvicorn", "api:app", "--app-dir", "pipeline", "--host", h, "--port", p, "--no-access-log", "--log-level", "warning"]
    if s == "prometheus":
        exe = shutil.which("prometheus")
        if not exe:
            sys.exit("✗ falta Prometheus: brew install prometheus")
        return [exe, f"--config.file={OBS / 'prometheus.yml'}", f"--storage.tsdb.path={TALLER / 'prometheus'}", "--storage.tsdb.retention.time=2d",
                f"--web.listen-address=127.0.0.1:{PUERTO_PROMETHEUS}", "--web.enable-lifecycle", "--log.level=warn"]
    if s == "buzon":
        return [sys.executable, "mundo/buzon.py"]
    return [sys.executable, "mundo/ingesta.py" if s == "ingesta" else f"pipeline/{s}.py", "--servir" if s == "medidor" else "--seguir"]


def arrancar(s: str) -> None:
    parar(s)
    TALLER.mkdir(exist_ok=True)
    if s not in ("carril", "ingesta", "sonda") and pedir(url(s) + "/health", crudo=True)[0]:
        sys.exit(f"✗ ya hay algo contestando en {url(s)} que no arrancó este kit: lsof -iTCP:{url(s).rsplit(':', 1)[1]} -sTCP:LISTEN")
    _pid(s).write_text("0")                      # su fecha marca desde cuándo cuenta un latido
    with open(log(s), "w") as f:
        proc = subprocess.Popen(_orden(s), cwd=RAIZ, env=dict(os.environ, PYTHONUNBUFFERED="1"), stdout=f, stderr=subprocess.STDOUT, start_new_session=True)
    _pid(s).write_text(str(proc.pid))
    t0 = time.time()
    while time.time() - t0 < 120:
        if proc.poll() is not None:
            _pid(s).unlink(missing_ok=True)
            sys.exit(f"✗ {s} terminó solo (código {proc.returncode}). Lo último de su log:\n  " + "\n  ".join(log(s).read_text().strip().splitlines()[-8:]))
        ok, que = salud(s)
        if ok:
            print(f"▶ {s:<10} arriba en {time.time() - t0:.0f} s · {que}")
            return
        if s == "azul" and time.time() - t0 > 20 and pedir(url(s) + "/health")[0] == 200:
            sys.exit(f"✗ {s} arrancó pero no está lista: {que}\n  python mundo/procesos.py log {s}")
        time.sleep(0.3)
    sys.exit(f"✗ {s} no quedó listo en 120 s: python mundo/procesos.py log {s}")


if __name__ == "__main__":
    cmd, nombres = (sys.argv[1] if len(sys.argv) > 1 else "estado"), sys.argv[2:]
    if any(n not in TODOS for n in nombres):
        sys.exit(f"✗ los procesos son: {', '.join(TODOS)}")
    if cmd == "arrancar":
        for n in nombres or ASISTENTE:
            arrancar(n)
    elif cmd == "parar":
        parar_todo(tuple(nombres) or TODOS)
    elif cmd == "log":
        for n in nombres or TODOS:
            print(f"--- {n}\n" + ("\n".join(log(n).read_text().splitlines()[-40:]) if log(n).exists() else "(sin log)"))
    else:
        for n in nombres or TODOS:
            ok, que = salud(n) if vivo(n) else (False, "parado")
            print(f"{'▶' if ok else '■' if que == 'parado' else '✗'} {n:<10} {que}")
