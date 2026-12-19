"""Arranca, para y revisa el llama-server del agente: uno solo a la vez, en 127.0.0.1:9941, con el alias «agente».

    python3 mundo/servidor.py arrancar        # el 4B, el modelo de la estación
    python3 mundo/servidor.py arrancar 1.7b   # o 0.6b, para la medición; si ya hay uno corriendo, lo para antes
    python3 mundo/servidor.py arrancar 4b --sin-especiales   # con --no-chat-input-special (ENTRADA_ESPECIAL=off)
    python3 mundo/servidor.py parar
    python3 mundo/servidor.py estado           # qué tamaño corre, su pid, su memoria y qué dice /health
    python3 mundo/servidor.py log              # las últimas 40 líneas del log

Uno a la vez porque los tres usan el mismo puerto y el mismo alias: el agente (y medir.py) le habla a «agente» sin
saber qué tamaño hay detrás. Para comparar tamaños: arrancar uno, medir, arrancar el siguiente.

Corre en segundo plano con su log en .taller/servidor.log. Es lo que en un servidor haría systemd (o el
contenedor): tener el proceso vivo y su log en un lugar. Espera a que /health diga «ok» (hasta 120 s: el 4B tarda
unos segundos en cargarse a la memoria).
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
from mundo.comun import RAIZ, TALLER, archivo_modelo, catalogo, leer_env, modelo_listo  # noqa: E402

LOG = TALLER / "servidor.log"
PID = TALLER / "servidor.pid"
CUAL = TALLER / "servidor.modelo"    # qué tamaño se arrancó
MODO = TALLER / "servidor.especiales"   # on u off: si lee los tokens de la plantilla dentro de los mensajes


def vivo() -> int | None:
    try:
        pid = int(PID.read_text())
        os.kill(pid, 0)
        return pid
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None


def salud(timeout: float = 2) -> str | None:
    e = leer_env()
    try:
        with urllib.request.urlopen(f"http://{e.get('HOST', '127.0.0.1')}:{e.get('PUERTO', '9941')}/health",
                                    timeout=timeout) as r:
            return r.read().decode()
    except Exception:  # noqa: BLE001
        return None


def memoria_mb(pid: int) -> float | None:
    """La memoria residente del proceso (RSS) según ps. En Apple Silicon los pesos del modelo viven en memoria
    unificada y parte se cuenta aquí; es una cota útil para comparar tamaños, no la cifra exacta."""
    try:
        r = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True, timeout=5)
        return int(r.stdout.strip()) / 1024
    except (ValueError, OSError, subprocess.SubprocessError):
        return None


def parar() -> None:
    pid = vivo()
    if pid:
        try:
            os.killpg(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        for _ in range(50):
            if not vivo():
                break
            time.sleep(0.1)
        print(f"■ llama-server parado (pid {pid})")
    PID.unlink(missing_ok=True)
    CUAL.unlink(missing_ok=True)
    MODO.unlink(missing_ok=True)


def arrancar(clave: str, especiales: str | None = None) -> None:
    if clave not in catalogo():
        sys.exit(f"✗ no conozco «{clave}»: {', '.join(catalogo())}")
    if not modelo_listo(clave):
        sys.exit(f"✗ falta el modelo {clave}: python3 mundo/modelos.py {clave}")
    if vivo():
        parar()
    TALLER.mkdir(exist_ok=True)
    archivo = archivo_modelo(clave).relative_to(RAIZ)
    log = open(LOG, "w")
    p = subprocess.Popen(["bash", "servir.sh"], cwd=RAIZ, stdout=log, stderr=subprocess.STDOUT,
                         env={**os.environ, "DOJO_MODELO_ARCHIVO": str(archivo),
                              **({"DOJO_ENTRADA_ESPECIAL": especiales} if especiales else {})}, start_new_session=True)
    PID.write_text(str(p.pid))
    CUAL.write_text(clave)
    MODO.write_text(especiales or leer_env().get("ENTRADA_ESPECIAL", "on"))
    for _ in range(240):
        if p.poll() is not None:
            cola = LOG.read_text().strip().splitlines()[-8:]
            PID.unlink(missing_ok=True)
            sys.exit(f"✗ servir.sh terminó solo (código {p.returncode}). Lo último del log:\n  " + "\n  ".join(cola))
        h = salud()
        if h and '"ok"' in h:
            e = leer_env()
            print(f"▶ llama-server arriba (pid {p.pid}) en http://{e['HOST']}:{e['PUERTO']}/v1 con {archivo.name} "
                  f"como «{e['ALIAS']}» · tokens de la plantilla dentro de los mensajes: {especiales_modo()} · log en "
                  ".taller/servidor.log")
            return
        time.sleep(0.5)
    sys.exit("✗ llama-server no contestó /health en 120 s: python3 mundo/servidor.py log")


def especiales_modo() -> str:
    """«on» (por omisión: lee <|im_end|> dentro de un mensaje como token de control) u «off» (--no-chat-input-special)."""
    return MODO.read_text().strip() if MODO.exists() else leer_env().get("ENTRADA_ESPECIAL", "on")


def estado() -> None:
    pid = vivo()
    if not pid:
        print(f"■ parado · /health: {salud() or 'sin respuesta'}")
        return
    cual = CUAL.read_text() if CUAL.exists() else "?"
    mb = memoria_mb(pid)
    print(f"▶ corriendo {cual}, pid {pid}, tokens especiales en los mensajes: {especiales_modo()}" + (f", ≈ {mb:,.0f} MB residentes" if mb else "")
          + f" · /health: {salud() or 'sin respuesta'}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "estado"
    if cmd == "arrancar":
        resto = sys.argv[2:]
        arrancar(next((x for x in resto if not x.startswith("--")), "4b"), "off" if "--sin-especiales" in resto else None)
    elif cmd == "parar":
        parar()
    elif cmd == "log":
        print("\n".join(LOG.read_text().splitlines()[-40:]) if LOG.exists() else "(sin log todavía)")
    elif cmd == "estado":
        estado()
    else:
        sys.exit("✗ uso: python3 mundo/servidor.py <arrancar 4b|1.7b|0.6b [--sin-especiales] | parar | estado | log>")
