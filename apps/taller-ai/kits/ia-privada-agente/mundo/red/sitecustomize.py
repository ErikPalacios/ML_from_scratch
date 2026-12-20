"""El registro de salidas de la zona: Python carga este archivo solo al arrancar (sitecustomize), porque
mundo/red.py y el mundo ponen esta carpeta primero en PYTHONPATH. No es parte de tu pipeline.

Cada vez que un programa de Python de la zona intenta resolver un nombre que no es local o conectarse a una IP fuera
de 127.0.0.1, lo anota en DOJO_SALIDAS (.taller/salidas.log: la hora, el programa, su pid y a dónde quería ir) y lo
corta con el mismo error que daría la red del despacho. Es la cámara, no la pared: la pared es sandbox-exec (del
sistema operativo) y corta todo; esto solo ve lo que pasa por el módulo socket de Python. Un cliente escrito en
Rust, Go o C, o un event loop en C (uvloop), sale por debajo y aquí no aparece: ese lo corta la pared y su rastro
queda en el log de ese programa o en el registro del sistema.
"""
import ipaddress
import os
import socket
import sys
from datetime import datetime

_LOG = os.environ.get("DOJO_SALIDAS")
_getaddrinfo, _connect, _connect_ex = socket.getaddrinfo, socket.socket.connect, socket.socket.connect_ex


def _local(host) -> bool:
    if isinstance(host, bytes):
        host = host.decode()
    if host in (None, "", "localhost"):
        return True
    try:
        ip = ipaddress.ip_address(str(host).split("%")[0])
    except ValueError:
        return False
    return ip.is_loopback or ip.is_unspecified          # 0.0.0.0 y :: son para escuchar, no para salir


def _anota(destino: str, como: str) -> None:
    if not _LOG:
        return
    try:
        programa = os.path.basename(sys.argv[0]) if sys.argv and sys.argv[0] else "python"
        with open(_LOG, "a") as f:
            f.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {programa} pid={os.getpid()} → {destino} ({como}) cortado\n")
    except OSError:
        pass


def _es_ip(host) -> bool:
    try:
        ipaddress.ip_address(str(host.decode() if isinstance(host, bytes) else host).split("%")[0])
        return True
    except ValueError:
        return False


def getaddrinfo(host, port, *a, **k):
    if not _local(host) and not _es_ip(host):   # una IP no se resuelve: la corta connect(), más abajo
        _anota(f"{host.decode() if isinstance(host, bytes) else host}:{port}", "dns")
        raise socket.gaierror(socket.EAI_NONAME, f"zona del despacho: {host} no se resuelve (no hay salida a internet)")
    return _getaddrinfo(host, port, *a, **k)


def _revisar(sock, direccion) -> None:
    if sock.family in (socket.AF_INET, socket.AF_INET6) and not _local(str(direccion[0])):
        _anota(f"{direccion[0]}:{direccion[1]}", "conexión")
        raise PermissionError(1, f"zona del despacho: salida a {direccion[0]} cortada")


def connect(self, direccion):
    _revisar(self, direccion)
    return _connect(self, direccion)


def connect_ex(self, direccion):
    _revisar(self, direccion)
    return _connect_ex(self, direccion)


socket.getaddrinfo, socket.socket.connect, socket.socket.connect_ex = getaddrinfo, connect, connect_ex
