#!/usr/bin/env python3
"""Dentro del contenedor: carga /tmp/programa.zip en el PLC y lo pone a correr. Usa la misma API que el editor de OpenPLC."""
import json
import secrets
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

URL = "https://127.0.0.1:8443/api/"
CLAVE, PASE = Path("/run/runtime/clave"), Path("/run/runtime/pase")   # junto a los usuarios del PLC: se borran juntos al apagar
SIN_REVISAR = ssl._create_unverified_context()      # el certificado se lo firma el propio PLC, y todo queda en 127.0.0.1


def pide(ruta, cuerpo=None, tipo="application/json", pase=None):
    r = urllib.request.Request(URL + ruta, data=cuerpo, headers={"Content-Type": tipo} if cuerpo else {})
    if pase:
        r.add_header("Authorization", f"Bearer {pase}")
    with urllib.request.urlopen(r, context=SIN_REVISAR, timeout=30) as f:
        return json.loads(f.read() or "{}")


def guarda(archivo, texto):
    archivo.touch(mode=0o600)
    archivo.write_text(texto)


def entrar():
    """La primera vez crea un usuario con una clave al azar, que nunca sale de este contenedor. El pase dura 15 minutos."""
    if PASE.exists() and time.time() - PASE.stat().st_mtime < 600:
        return PASE.read_text()
    if not CLAVE.exists():
        guarda(CLAVE, secrets.token_urlsafe(24))
        pide("create-user", json.dumps({"username": "taller", "password": CLAVE.read_text(), "role": "admin"}).encode())
    guarda(PASE, pide("login", json.dumps({"username": "taller", "password": CLAVE.read_text()}).encode())["access_token"])
    return PASE.read_text()


def cargar(archivo):
    pase, t = entrar(), time.monotonic()
    raya = secrets.token_hex(16)
    cuerpo = (f'--{raya}\r\nContent-Disposition: form-data; name="file"; filename="program.zip"\r\n'
              "Content-Type: application/zip\r\n\r\n").encode() + Path(archivo).read_bytes() + f"\r\n--{raya}--\r\n".encode()
    r = pide("upload-file", cuerpo, f"multipart/form-data; boundary={raya}", pase)
    if r.get("UploadFileFail"):
        sys.exit(f"el PLC no aceptó el archivo: {r['UploadFileFail']}")
    while (r := pide("compilation-status", pase=pase))["status"] not in ("SUCCESS", "FAILED"):
        time.sleep(0.2)
    if r["status"] == "FAILED":
        sys.exit("no compiló en el PLC:\n" + "".join(r["logs"][-40:]))
    print(f"compilado dentro del PLC en {time.monotonic() - t:.1f} s")
    prende(pase)
    print(f"corriendo a los {time.monotonic() - t:.1f} s")


def espera(pase, estado, segundos=30):
    fin = time.monotonic() + segundos
    while (ve := pide("status", pase=pase)["status"].strip()) != f"STATUS:{estado}":
        if time.monotonic() > fin:
            sys.exit(f"el PLC se quedó en {ve}. Mira por qué con:  docker exec dojo-planta journalctl -u plc -n 50 -o cat")
        time.sleep(0.1)


def prende(pase):
    while (r := pide("start-plc", pase=pase)["status"].strip()) == "COMMAND:BUSY":     # todavía está acabando lo anterior
        time.sleep(0.1)
    if r not in ("START:OK", "START:ERROR_ALREADY_RUNNING"):
        sys.exit(f"el PLC no quiso arrancar: {r}")
    espera(pase, "RUNNING")


if __name__ == "__main__":
    orden = sys.argv[1] if len(sys.argv) > 1 else "cargar"
    if orden == "cargar":
        cargar("/tmp/programa.zip")
    elif orden == "reinicia":                        # el programa empieza de cero, como al darle corriente
        pase = entrar()
        pide("stop-plc", pase=pase)
        espera(pase, "STOPPED")
        prende(pase)
    elif orden == "estado":                          # con los tiempos de ciclo, en microsegundos
        print(json.dumps(pide("status?include_stats=true", pase=entrar()), indent=1))
    else:
        sys.exit("uso: carga.py [cargar | reinicia | estado]")
