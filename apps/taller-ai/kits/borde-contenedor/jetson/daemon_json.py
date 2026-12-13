#!/usr/bin/env python3
"""Agrega (o quita) el registro de tu Mac a los «insecure-registries» de Docker en la Jetson, FUSIONANDO con lo que ya trae
/etc/docker/daemon.json: en JetPack ahí vive el runtime de NVIDIA («runtimes»: {"nvidia": …}); sobrescribir el archivo lo borra y
--runtime nvidia deja de existir. Antes de cambiar nada guarda un respaldo junto (daemon.json.dojo-<fecha>), y escribe de un
jalón (un temporal y os.rename): un corte a la mitad nunca deja un daemon.json roto. Python 3.6, sin paquetes.

    python3 ~/dojo/contenedor/daemon_json.py --ver
    sudo python3 ~/dojo/contenedor/daemon_json.py --agregar 192.168.1.20:5005     # y luego: sudo pkill -SIGHUP dockerd
    sudo python3 ~/dojo/contenedor/daemon_json.py --deshacer                      # regresa el último respaldo

«insecure» = sin TLS (HTTP plano): solo en tu red local, nunca un registro en internet. Para que Docker lo lea basta un
SIGHUP (sudo pkill -SIGHUP dockerd, como la wiki de NVIDIA): Docker 20.10 recarga «insecure-registries» y «runtimes» sin
tirar los contenedores; systemctl restart docker también sirve, pero detiene la banda. Docker 20.10 no tiene
«dockerd --validate»: por eso este script vuelve a leer el JSON nuevo (json.loads) antes de escribirlo.
"""
import argparse
import datetime
import glob
import json
import os
import shutil
import sys

ARCHIVO = "/etc/docker/daemon.json"


def leer(ruta):
    if not os.path.exists(ruta):
        return {}
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    if not texto.strip():
        return {}
    try:
        return json.loads(texto)
    except ValueError as e:
        sys.exit("✗ {} no es JSON válido ({}): no lo toco. Arréglalo a mano (sudo nano {}) o --deshacer".format(ruta, e, ruta))


def escribir(ruta, datos):
    """De un jalón: un temporal en la misma carpeta con los permisos del original, fsync y os.rename."""
    texto = json.dumps(datos, indent=4, ensure_ascii=False) + "\n"
    json.loads(texto)                                        # la validación (20.10 no tiene dockerd --validate)
    tmp = "{}.tmp-{}".format(ruta, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(ruta):
        shutil.copymode(ruta, tmp)
    os.rename(tmp, ruta)


def respaldar(ruta):
    if not os.path.exists(ruta):
        return None
    destino = "{}.dojo-{}".format(ruta, datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(ruta, destino)
    return destino


def mostrar(titulo, d):
    print("== {}".format(titulo))
    print(json.dumps(d, indent=4, ensure_ascii=False) if d else "(vacío)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ver", action="store_true")
    g.add_argument("--agregar", metavar="IP:PUERTO")
    g.add_argument("--quitar", metavar="IP:PUERTO")
    g.add_argument("--deshacer", action="store_true")
    ap.add_argument("--archivo", default=ARCHIVO)
    a = ap.parse_args()
    ruta = a.archivo
    antes = leer(ruta)
    if a.ver:
        mostrar(ruta, antes)
        print("runtimes: {} · insecure-registries: {}".format(", ".join(sorted(antes.get("runtimes", {}))) or "ninguno",
                                                             ", ".join(antes.get("insecure-registries", [])) or "ninguno"))
        return
    if a.deshacer:
        respaldos = sorted(glob.glob(ruta + ".dojo-*"))
        if not respaldos:
            sys.exit("✗ no hay respaldos ({}.dojo-*): nada que deshacer".format(ruta))
        escribir(ruta, leer(respaldos[-1]))
        mostrar("{} (regresado de {})".format(ruta, os.path.basename(respaldos[-1])), leer(ruta))
        print("→ sudo pkill -SIGHUP dockerd   (para que Docker lo lea sin parar contenedores)")
        return
    nuevo = json.loads(json.dumps(antes))                    # una copia: lo de antes se queda tal cual (runtimes, default-runtime…)
    lista = list(nuevo.get("insecure-registries", []))
    if a.agregar:
        if ":" not in a.agregar or "/" in a.agregar:
            sys.exit("✗ «{}»: va IP:PUERTO, sin http:// (por ejemplo 192.168.1.20:5005)".format(a.agregar))
        if a.agregar not in lista:
            lista.append(a.agregar)
    else:
        lista = [x for x in lista if x != a.quitar]
    if lista:
        nuevo["insecure-registries"] = lista
    else:
        nuevo.pop("insecure-registries", None)
    if nuevo == antes:
        mostrar("{} (sin cambios)".format(ruta), antes)
        return
    perdidas = [k for k in antes if k not in nuevo and k != "insecure-registries"]
    if perdidas:
        sys.exit("✗ el cambio quitaría {}: no lo escribo".format(perdidas))
    r = respaldar(ruta)
    escribir(ruta, nuevo)
    mostrar("antes", antes)
    mostrar("después ({})".format(ruta), leer(ruta))
    print("respaldo {}".format(r or "(no había archivo)"))
    print("→ sudo pkill -SIGHUP dockerd   (recarga sin parar contenedores) y docker info | grep -A2 -i insecure")


if __name__ == "__main__":
    main()
