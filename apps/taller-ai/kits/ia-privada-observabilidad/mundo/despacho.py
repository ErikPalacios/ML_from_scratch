"""Levanta, para y revisa el despacho en miniatura completo.

    python mundo/despacho.py arrancar   # la máquina de gestión (Docker), los motores, el gateway, las claves, el buzón,
                                        # el servicio de preguntas y el tráfico; espera a que todo conteste
    python mundo/despacho.py parar      # todo (los datos de Prometheus y de la base se quedan)
    python mundo/despacho.py borrar     # parar y borrar los datos de los contenedores (Prometheus, Alertmanager, Postgres)
    python mundo/despacho.py estado     # qué está arriba y dónde

Las piezas y dónde viven (en el despacho, en paréntesis):
  máquina de gestión   Prometheus :9972 · Alertmanager :9973 · blackbox :9974 · Postgres :5436   (otra máquina, zona de gestión)
  servidor de modelos  r1 :8201 · r2 :8202 · r3 :8203 (vLLM del dojo, SIMULADO) · chico :8104 (llama-server)   (las 3 L40S)
  zona de servicio     gateway :4000 (LiteLLM 1.111.0) · servicio de preguntas :9976   (otra máquina o una VM)
  el correo            buzón :9975   (Microsoft 365)
Corre con el Python del entorno (source .venv/bin/activate): el gateway es LiteLLM.
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import (AM, BLACKBOX, BUZON, IMAGENES, MUNDO, PG, PROM, RAIZ, SERVICIO, TALLER, compose, docker,  # noqa: E402
                         docker_vivo, http, vivo)

FONDO = {"buzon": [MUNDO / "buzon.py"], "servicio": [MUNDO / "servicio.py"], "trafico": [MUNDO / "trafico.py"]}


def pid_de(n: str) -> int | None:
    try:
        pid = int((TALLER / f"{n}.pid").read_text())
        os.kill(pid, 0)
        return pid
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None


def fondo(n: str) -> None:
    if pid_de(n):
        return
    TALLER.mkdir(exist_ok=True)
    log = open(TALLER / f"{n}.log", "a")
    p = subprocess.Popen([sys.executable, *map(str, FONDO[n])], cwd=RAIZ, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    (TALLER / f"{n}.pid").write_text(str(p.pid))


def matar(n: str) -> None:
    pid = pid_de(n)
    if pid:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    (TALLER / f"{n}.pid").unlink(missing_ok=True)


def paso(que: str, cmd: list[str]) -> None:
    r = subprocess.run([sys.executable, *cmd], cwd=RAIZ, capture_output=True, text=True, timeout=900)
    salida = (r.stdout + r.stderr).strip()
    if r.returncode != 0:
        sys.exit(f"✗ {que}:\n{salida}")
    print(f"  {que}: " + (salida.splitlines()[-1] if salida else "listo"))


def esperar(cond, segundos: float, que: str) -> None:
    t0 = time.monotonic()
    while time.monotonic() - t0 < segundos:
        if cond():
            return
        time.sleep(0.5)
    sys.exit(f"✗ {que} no contestó en {segundos:.0f} s")


def pg_vivo() -> bool:
    return docker("exec", PG["contenedor"], "pg_isready", "-U", PG["usuario"], timeout=10).returncode == 0


def arrancar() -> None:
    if not docker_vivo():
        sys.exit("✗ Docker no contesta: abre Docker Desktop y vuelve a correr esto")
    print("▶ la máquina de gestión (docker compose up)…")
    r = compose("up", "-d", "--wait", timeout=900)
    if r.returncode != 0:
        sys.exit("✗ docker compose up falló:\n" + (r.stdout + r.stderr).strip()[-1200:])
    esperar(pg_vivo, 60, "Postgres")
    esperar(lambda: vivo(PROM, "/-/ready"), 60, "Prometheus")
    print(f"  Prometheus, Alertmanager, blackbox y Postgres arriba ({', '.join(v for k, v in IMAGENES.items())})")
    print("▶ el servidor de modelos…")
    paso("motores", ["mundo/motores.py", "arrancar"])
    print("▶ el correo y el servicio de preguntas…")
    fondo("buzon")
    fondo("servicio")
    esperar(lambda: vivo(BUZON) and vivo(SERVICIO), 20, "el buzón o el servicio")
    print("▶ el gateway…")
    paso("gateway", ["mundo/gateway.py", "arrancar"])
    paso("claves", ["mundo/claves.py"])
    fondo("trafico")
    print()
    estado()


def parar() -> None:
    for n in ("trafico", "servicio", "buzon"):
        matar(n)
    subprocess.run([sys.executable, "mundo/gateway.py", "parar"], cwd=RAIZ, capture_output=True, timeout=60)
    subprocess.run([sys.executable, "mundo/motores.py", "parar"], cwd=RAIZ, capture_output=True, timeout=60)
    if docker_vivo():
        compose("stop", timeout=120)
    print("■ despacho parado: tráfico, servicio, buzón, gateway, motores y la máquina de gestión (los datos se quedan)")


def estado() -> None:
    m = subprocess.run([sys.executable, "mundo/motores.py", "estado"], cwd=RAIZ, capture_output=True, text=True, timeout=30).stdout.strip()
    g = subprocess.run([sys.executable, "mundo/gateway.py", "estado"], cwd=RAIZ, capture_output=True, text=True, timeout=30).stdout.strip()
    lineas = ["servidor de modelos:", *("  " + l for l in m.splitlines()), "zona de servicio:", f"  gateway  {g}",
              f"  {'▶' if vivo(SERVICIO) else '■'} servicio de preguntas 127.0.0.1:{SERVICIO}",
              f"  {'▶' if pid_de('trafico') else '■'} tráfico (mundo/trafico.py): .taller/trafico.log", "máquina de gestión (Docker):"]
    for nombre, puerto, ruta in (("prometheus", PROM, "/-/ready"), ("alertmanager", AM, "/-/ready"), ("blackbox", BLACKBOX, "/-/healthy")):
        lineas.append(f"  {'▶' if http(f'http://127.0.0.1:{puerto}{ruta}', timeout=2)[0] == 200 else '■'} {nombre:<12} http://127.0.0.1:{puerto}")
    lineas.append(f"  {'▶' if docker_vivo() and pg_vivo() else '■'} postgres     127.0.0.1:{PG['puerto']} (la base de LiteLLM)")
    lineas.append(f"el correo:\n  {'▶' if vivo(BUZON) else '■'} buzón 127.0.0.1:{BUZON} (python mundo/buzon.py leer)")
    print("\n".join(lineas))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "estado"
    if cmd == "arrancar":
        arrancar()
    elif cmd == "parar":
        parar()
    elif cmd == "borrar":
        parar()
        compose("down", "-v", timeout=180)
        print("■ contenedores y sus datos, borrados")
    else:
        estado()
