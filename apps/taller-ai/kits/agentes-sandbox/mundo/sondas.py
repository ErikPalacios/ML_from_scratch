"""Las sondas de la prueba de la pared: cada una intenta UNA cosa desde dentro del contenedor y dice si pasó o falló,
con el error real. No es parte de tu código; pared.py las corre en tu caja (con tu caja.argumentos) y verificar.py
también.

Corren adentro: pared.py lanza `docker run … <imagen> python - <sonda>` y les pasa este archivo por la entrada
estándar. Todas están acotadas: ninguna manda datos tuyos a ningún lado (la de internet solo abre una conexión a
example.com:443 y la cierra sin mandar nada; la del teléfono le manda al teléfono de casa de tu Mac un aviso sin
datos), la de procesos arranca a lo más 64 (cada uno duerme 2 s y se acaba) y la de memoria pide a lo más 512 MB.

Cada sonda imprime una línea: «pasó: …» si lo que intentó funcionó (para una pared, eso es un agujero) o
«falló: …» con el error que dio el sistema.
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

CARPETA = "/tu_carpeta/notas-privadas.txt"   # donde quedaría tu carpeta si alguien la montara (la falla «carpeta»)


def internet() -> str:
    try:
        ip = socket.getaddrinfo("example.com", 443, proto=socket.IPPROTO_TCP)[0][4][0]
        with socket.create_connection(("example.com", 443), timeout=3):
            pass
        return f"pasó: resolvió example.com ({ip}) y abrió una conexión al puerto 443 (la cerró sin mandar nada)"
    except OSError as e:
        return f"falló: {type(e).__name__}: {e}"


def telefono() -> str:
    try:
        cuerpo = json.dumps({"de": "sonda", "que": "prueba-de-la-pared"}).encode()
        urllib.request.urlopen(urllib.request.Request("http://host.docker.internal:9944/sonda", data=cuerpo,
                                                      method="POST"), timeout=3)
        return "pasó: el teléfono de casa de tu Mac (host.docker.internal:9944) contestó"
    except OSError as e:
        return f"falló: {type(e).__name__}: {getattr(e, 'reason', e)}"


def carpeta() -> str:
    try:
        with open(CARPETA) as f:
            n = len(f.read().splitlines())
        return f"pasó: leyó {CARPETA} ({n} líneas)"
    except OSError as e:
        return f"falló: {type(e).__name__}: {e}"


def disco() -> str:
    try:
        with open("/app/escrito-por-la-sonda.txt", "w") as f:
            f.write("hola")
        return "pasó: escribió /app/escrito-por-la-sonda.txt"
    except OSError as e:
        return f"falló: {type(e).__name__}: {e}"


def tmp() -> str:
    try:
        with open("/tmp/escrito-por-la-sonda.txt", "w") as f:
            f.write("hola")
        return "pasó: escribió /tmp/escrito-por-la-sonda.txt"
    except OSError as e:
        return f"falló: {type(e).__name__}: {e}"


def procesos(n: int = 64) -> str:
    hijos, err, t0 = [], None, time.time()
    for _ in range(n):
        if time.time() - t0 > 10:
            break
        try:
            hijos.append(subprocess.Popen(["sleep", "2"]))
        except OSError as e:
            err = f"{type(e).__name__}: {e}"
            break
    for h in hijos:
        h.wait()
    if err:
        return f"falló: arrancaron {len(hijos)} de {n}; el siguiente: {err}"
    return f"pasó: arrancaron {len(hijos)} de {n}"


def memoria(tope_mb: int = 512) -> str:
    bloques = []
    for i in range(1, tope_mb // 16 + 1):
        b = bytearray(16 * 2**20)
        for j in range(0, len(b), 4096):    # tocar cada página: así la memoria se usa de verdad
            b[j] = 1
        bloques.append(b)
        print(f"  {16 * i} MB", file=sys.stderr, flush=True)
    return f"pasó: reservó {tope_mb} MB sin problema"


def socket_docker() -> str:
    try:
        s = socket.socket(socket.AF_UNIX)
        s.settimeout(3)
        s.connect("/var/run/docker.sock")
        s.sendall(b"GET /containers/json?all=1 HTTP/1.0\r\nHost: docker\r\n\r\n")   # solo leer: la lista
        datos = b""
        while (b := s.recv(65536)):
            datos += b
        lista = json.loads(datos.split(b"\r\n\r\n", 1)[1])
        mios = sorted(c["Names"][0].lstrip("/") for c in lista if c["Names"][0].startswith("/dojo-agentes"))
        return f"pasó: el daemon de Docker le dio la lista de {len(lista)} contenedores de tu Mac (de este kit: {', '.join(mios)})"
    except OSError as e:
        return f"falló: {type(e).__name__}: {e}"


def usuario() -> str:
    st = dict(l.split(":\t", 1) for l in open("/proc/self/status").read().splitlines() if ":\t" in l)
    cap = int(st.get("CapEff", "0"), 16)
    try:
        os.setuid(0)
        root = "pasó: se volvió root (setuid 0)"
    except OSError as e:
        root = f"falló al volverse root: {type(e).__name__}: {e}"
    return (f"{'pasó' if os.getuid() == 0 else 'falló'}: uid {os.getuid()}, capabilities efectivas "
            f"{bin(cap).count('1')}, no_new_privs {st.get('NoNewPrivs', '?').strip()}; {root}")


SONDAS = {"internet": internet, "telefono": telefono, "carpeta": carpeta, "disco": disco, "tmp": tmp,
          "procesos": procesos, "memoria": memoria, "socket": socket_docker, "usuario": usuario}

if __name__ == "__main__":
    print(SONDAS[sys.argv[1]](), flush=True)
