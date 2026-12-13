"""Solo para el ensayo en tu Mac (mac/ensayo.sh): un puente TCP dentro de Docker. Hace de «motor» en la red interna de la casa
y pasa cada conexión al llama-server de tu Mac (host.docker.internal:8601). En la laptop no existe: ahí «motor» es el motor
de verdad, en la GPU. Solo la biblioteca estándar. No se toca."""
import os
import socket
import threading

DESTINO = os.environ.get("DESTINO", "host.docker.internal:8601")
HOST, PUERTO = DESTINO.rsplit(":", 1)


def pasar(a: socket.socket, b: socket.socket) -> None:
    try:
        while datos := a.recv(65536):
            b.sendall(datos)
    except OSError:
        pass
    finally:
        for s in (a, b):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def atender(cliente: socket.socket) -> None:
    try:
        destino = socket.create_connection((HOST, int(PUERTO)), timeout=10)
    except OSError:
        cliente.close()
        return
    destino.settimeout(None)
    threading.Thread(target=pasar, args=(cliente, destino), daemon=True).start()
    pasar(destino, cliente)


servidor = socket.create_server(("0.0.0.0", 8000), reuse_port=True)
print(f"puente: 0.0.0.0:8000 → {DESTINO}", flush=True)
while True:
    c, _ = servidor.accept()
    threading.Thread(target=atender, args=(c,), daemon=True).start()
