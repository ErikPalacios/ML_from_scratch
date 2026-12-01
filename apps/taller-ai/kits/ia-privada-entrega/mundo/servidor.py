"""El servidor del despacho en miniatura: un Docker vacío, sin salida a internet.

    python mundo/servidor.py arrancar   # crea (o vuelve a prender) el servidor y su puente; ≈ 10 s
    python mundo/servidor.py estado     # qué corre adentro, qué imágenes tiene y si de verdad no sale
    python mundo/servidor.py probar     # desde adentro: huggingface.co, 1.1.1.1 y registry-1.docker.io tienen que fallar
    python mundo/servidor.py parar      # lo apaga (sus imágenes y su disco se quedan)
    python mundo/servidor.py borrar     # lo borra todo: el disco de Docker del servidor y servidor/ (versiones, secretos)

Cómo está hecho (no se toca: es el despacho):
- dojo-entrega-servidor: docker:29-dind, el Docker del servidor, con su propio disco (el volumen dojo-entrega-docker)
  y la carpeta servidor/ de tu Mac montada en la misma ruta. Vive SOLO en la red dojo-entrega-lan, que es interna:
  Docker no le pone puerta de enlace, así que ni él ni nada de lo que arranque puede resolver un nombre de internet
  ni abrir una conexión afuera. Es lo que en el despacho hace la VLAN sin salida.
- dojo-entrega-puente: socat, en la red de tu Mac y en la LAN del servidor. Solo reenvía puertos: 127.0.0.1:23750 → la
  API de Docker del servidor, y 24000, 29932, 29090 y 29093 → el gateway, el RAG, Prometheus y Alertmanager de la pila.
  No reenvía nada hacia afuera: es la «mesa de operación» desde donde el TI maneja el servidor.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import (CONFIANZA, DIND, IMG_DIND, IMG_PUENTE, PUENTE, PUERTOS, RED_LAN, SECRETOS, SERVIDOR, USB,  # noqa: E402
                         VERSIONES, VOLUMEN, contenedores, fabrica, servidor, servidor_vivo, ultima)

AFUERA = {"huggingface.co": "https://huggingface.co", "1.1.1.1": "https://1.1.1.1",
          "registry-1.docker.io": "https://registry-1.docker.io/v2/"}


def existe(nombre: str) -> bool:
    return fabrica("container", "inspect", nombre, timeout=20).returncode == 0


def arrancar() -> None:
    for d in (CONFIANZA, USB, VERSIONES, SECRETOS):
        d.mkdir(parents=True, exist_ok=True)
    SECRETOS.chmod(0o700)
    if fabrica("network", "inspect", RED_LAN, timeout=20).returncode != 0:
        r = fabrica("network", "create", "--internal", "--label", "dojo=entrega", RED_LAN, timeout=60)
        if r.returncode:
            sys.exit(f"✗ no se pudo crear la red {RED_LAN}: {ultima(r)}")
    for img in (IMG_DIND, IMG_PUENTE):
        if fabrica("image", "inspect", img, timeout=20).returncode != 0:
            print(f"  bajando {img} (una vez, a la fábrica)…")
            r = fabrica("pull", "-q", img, timeout=900)
            if r.returncode:
                sys.exit(f"✗ no se pudo bajar {img}: {ultima(r)}")
    if not existe(DIND):
        # --privileged: Docker dentro de Docker lo necesita para crear sus propios contenedores. Sin TLS (DOCKER_TLS_CERTDIR
        # vacío): su API solo la alcanza el puente, dentro de la LAN.
        r = fabrica("run", "-d", "--name", DIND, "--hostname", "servidor-despacho", "--privileged", "--network", RED_LAN,
                    "--label", "dojo=entrega", "-e", "DOCKER_TLS_CERTDIR=", "-v", f"{VOLUMEN}:/var/lib/docker",
                    "-v", f"{SERVIDOR}:{SERVIDOR}", IMG_DIND, "--host", "tcp://0.0.0.0:2375", "--host", "unix:///var/run/docker.sock",
                    timeout=120)
        if r.returncode:
            sys.exit(f"✗ no arrancó el servidor: {ultima(r)}")
    else:
        fabrica("start", DIND, timeout=60)
    if not existe(PUENTE):
        # -t 3600: socat, al ver que un lado cerró su escritura, espera 0.5 s por omisión y corta. `docker exec` cierra
        # su entrada en cuanto manda el comando: sin esto, la salida de un exec de más de medio segundo se pierde.
        reenvios = " & ".join(f"socat -t 3600 tcp-listen:{dentro},fork,reuseaddr tcp-connect:{DIND}:{dentro}"
                              for _, dentro in PUERTOS.values())
        pub = [x for mac, dentro in PUERTOS.values() for x in ("-p", f"127.0.0.1:{mac}:{dentro}")]
        r = fabrica("create", "--name", PUENTE, "--label", "dojo=entrega", *pub, "--entrypoint", "sh", IMG_PUENTE, "-c",
                    reenvios + " & wait", timeout=60)
        if r.returncode:
            sys.exit(f"✗ no se pudo crear el puente: {ultima(r)}")
        fabrica("network", "connect", RED_LAN, PUENTE, timeout=30)
    fabrica("start", PUENTE, timeout=60)
    t0 = time.time()
    while not servidor_vivo():
        if time.time() - t0 > 60:
            sys.exit(f"✗ el Docker del servidor no contesta en 127.0.0.1:{PUERTOS['docker'][0]}: docker logs {DIND}")
        time.sleep(1)
    v = servidor("version", "--format", "{{.Server.Version}} · {{.Server.Os}}/{{.Server.Arch}}").stdout.strip()
    print(f"✓ el servidor del despacho está arriba: Docker {v}, en la red interna {RED_LAN} (sin salida)")
    print(f"  desde tu Mac: DOCKER_HOST=tcp://127.0.0.1:{PUERTOS['docker'][0]} docker … (o mundo.comun.servidor(…))")


def probar() -> dict:
    """Desde un contenedor del servidor, ¿se llega a internet? Usa la imagen del propio servidor (docker:29-dind trae
    wget), así que no hace falta bajar nada. pared = True si las tres fallan."""
    r = {}
    for nombre, u in AFUERA.items():
        x = fabrica("exec", DIND, "wget", "-q", "-T", "5", "-O", "/dev/null", u, timeout=30)
        r[nombre] = {"salio": x.returncode == 0, "error": ultima(x) if x.returncode else ""}
    x = fabrica("exec", DIND, "docker", "pull", "-q", "alpine:3.22", timeout=60)   # lo que haría un `image: …` sin digest
    r["docker pull"] = {"salio": x.returncode == 0, "error": ultima(x) if x.returncode else ""}
    r["pared"] = not any(v["salio"] for v in r.values() if isinstance(v, dict))
    return r


def estado() -> None:
    if not existe(DIND):
        print("· el servidor no existe: python mundo/servidor.py arrancar")
        return
    if not servidor_vivo():
        print("· el servidor está apagado: python mundo/servidor.py arrancar")
        return
    v = servidor("version", "--format", "{{.Server.Version}}").stdout.strip()
    print(f"✓ servidor: Docker {v} en {RED_LAN} (interna: {fabrica('network', 'inspect', RED_LAN, '--format', '{{.Internal}}').stdout.strip()})")
    imgs = servidor("images", "--format", "{{.Repository}}:{{.Tag}}  {{.ID}}  {{.Size}}").stdout.strip().splitlines()
    print(f"  imágenes ({len(imgs)}):" + ("".join(f"\n    {l}" for l in imgs) if imgs else " ninguna"))
    cs = contenedores()
    print(f"  la pila ({len(cs)} contenedores):" + ("".join(f"\n    {c['servicio']:<13} {c['status']:<28} {c['imagen']}" for c in cs) if cs else " nada corriendo"))
    est = json.loads((SERVIDOR / "estado.json").read_text()) if (SERVIDOR / "estado.json").exists() else {}
    print(f"  versión actual: {est.get('actual') or '—'} · anterior: {est.get('anterior') or '—'}")


def parar() -> None:
    for n in (PUENTE, DIND):
        if existe(n):
            fabrica("stop", "-t", "20", n, timeout=120)
    print("✓ servidor apagado (sus imágenes y su disco siguen ahí: python mundo/servidor.py arrancar)")


def borrar() -> None:
    for n in (PUENTE, DIND):
        fabrica("rm", "-f", n, timeout=120)
    fabrica("volume", "rm", VOLUMEN, timeout=120)
    fabrica("network", "rm", RED_LAN, timeout=60)
    # servidor/ tiene archivos que creó el Docker del servidor (como root dentro del dind): normalmente se borran bien
    shutil.rmtree(SERVIDOR, ignore_errors=True)
    print("✓ servidor borrado: su disco de Docker, la red y servidor/ (versiones, secretos, confianza, usb)")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "estado"
    if cmd == "arrancar":
        arrancar()
    elif cmd == "estado":
        estado()
    elif cmd == "probar":
        r = probar()
        for k, x in r.items():
            if isinstance(x, dict):
                print(f"{'✗' if x['salio'] else '✓'} {k:<22} " + ("¡SALIÓ!" if x["salio"] else f"no sale: {x['error'][:150]}"))
        print("✓ la pared está: desde el servidor no se sale a internet" if r["pared"] else "✗ el servidor SÍ sale a internet")
        sys.exit(0 if r["pared"] else 1)
    elif cmd == "parar":
        parar()
    elif cmd == "borrar":
        borrar()
    else:
        sys.exit(__doc__)
