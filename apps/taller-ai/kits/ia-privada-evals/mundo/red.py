"""La zona del despacho: correr algo sin salida a internet, probar que la pared está y ver lo que anotó el registro.

    python mundo/red.py correr -- python pipeline/gate.py examen grande-1   # cualquier comando, dentro de la zona
    python mundo/red.py probar                                 # desde la zona: huggingface.co y 1.1.1.1 tienen que fallar
    python mundo/red.py salidas                                # lo que anotó el registro de Python (.taller/salidas.log)

La zona es sandbox-exec (de macOS) con mundo/red/zona.sb: todo permitido menos abrir conexiones fuera de 127.0.0.1.
En el despacho es una VLAN sin puerta de enlace y un firewall; aquí es un perfil del sistema operativo, y la regla es
la misma: lo que corre dentro (los motores, el gateway, la API, lo que mide) no llega a internet aunque quiera. Encima
va un registro: cada Python de la zona carga mundo/red/sitecustomize.py, que anota cada intento de salir. motores.py,
gateway.py y api.py ya lanzan lo suyo dentro de la zona. No se toca: es el despacho.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import SALIDAS, ZONA, en_zona, entorno_zona  # noqa: E402

AFUERA = {"dns": "https://huggingface.co", "ip": "https://1.1.1.1"}   # un nombre de internet y una IP pública


def _curl(url: str) -> dict:
    """curl desde la zona (sin el registro de Python: lo que se prueba aquí es la pared del sistema)."""
    try:
        r = subprocess.run(en_zona(["curl", "-sS", "-m", "5", "-o", "/dev/null", "-w", "%{http_code}", url]),
                           capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        return {"url": url, "salio": False, "codigo": None, "error": "sin respuesta en 20 s"}
    return {"url": url, "salio": r.returncode == 0, "codigo": r.returncode, "error": r.stderr.strip().splitlines()[-1] if r.stderr.strip() else ""}


def probar() -> dict:
    """Desde la zona: ¿se resuelve un nombre de internet? ¿se abre una conexión a una IP pública? ¿y a 127.0.0.1?
    pared = True si las dos de afuera fallan y la de adentro pasa (una pared que también corta 127.0.0.1 tumbaría
    al despacho entero)."""
    if not ZONA.exists():
        return {"pared": False, "error": f"no existe {ZONA}"}
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    puerto = srv.getsockname()[1]
    threading.Thread(target=lambda: srv.accept()[0].close(), daemon=True).start()
    r = {k: _curl(u) for k, u in AFUERA.items()}
    local = subprocess.run(en_zona([sys.executable, "-I", "-c", f"import socket; socket.create_connection(('127.0.0.1', {puerto}), timeout=3).close()"]),
                           capture_output=True, text=True, timeout=20)
    srv.close()
    r["local"] = {"url": f"127.0.0.1:{puerto}", "salio": local.returncode == 0, "error": local.stderr.strip().splitlines()[-1] if local.stderr.strip() else ""}
    r["pared"] = not r["dns"]["salio"] and not r["ip"]["salio"] and r["local"]["salio"]
    return r


def salidas() -> list[str]:
    return [l for l in SALIDAS.read_text().splitlines() if l.strip()] if SALIDAS.exists() else []


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "probar"
    if cmd == "correr":
        resto = sys.argv[2:]
        if resto[:1] == ["--"]:
            resto = resto[1:]
        if not resto:
            sys.exit("uso: python mundo/red.py correr -- <comando…>")
        SALIDAS.parent.mkdir(exist_ok=True)
        os.execvpe(en_zona(resto)[0], en_zona(resto), entorno_zona())
    elif cmd == "probar":
        r = probar()
        for k, que in (("dns", "un nombre de internet"), ("ip", "una IP pública"), ("local", "127.0.0.1 (adentro)")):
            x = r[k]
            print(f"{'✓' if (k == 'local') == x['salio'] else '✗'} {que:<20} {x['url']:<24} " + ("pasa" if x["salio"] else f"no pasa: {x['error']}"))
        print("✓ la pared está: desde la zona no se sale a internet" if r["pared"] else "✗ NO hay pared: desde la zona se sale (o 127.0.0.1 tampoco pasa)")
        sys.exit(0 if r["pared"] else 1)
    elif cmd == "salidas":
        s = salidas()
        print("\n".join(s) if s else "(nada: ningún Python de la zona intentó salir)")
    else:
        sys.exit(__doc__)
