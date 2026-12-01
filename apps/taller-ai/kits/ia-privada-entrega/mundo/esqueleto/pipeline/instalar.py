"""Paso 3: el instalador del servidor. Revisa el paquete, lo instala sin internet, lo prueba y, si algo falla, regresa.

    python mundo/red.py correr -- python pipeline/instalar.py revisar servidor/usb/despacho-v1    # solo revisa
    python mundo/red.py correr -- python pipeline/instalar.py instalar servidor/usb/despacho-v1   # revisa, instala, prueba
    python mundo/red.py correr -- python pipeline/instalar.py regresar                            # a la versión anterior
    python pipeline/instalar.py estado

Corre en el servidor (en el dojo, en tu Mac dentro de la zona: sin salida a internet, y con el Docker del servidor por
el puente). No confía en nada del USB hasta revisarlo.

Contrato (lo revisan verificar.py usb, rechazos, instalada y regreso):
- revisar(paquete) → el manifiesto (dict) si TODO cuadra; si no, Rechazo(motivo) con un texto que diga qué archivo y
  por qué. En este orden:
    1. firma: MANIFIESTO.sig verifica sobre MANIFIESTO.json con alguna llave de servidor/confianza/*.pub
       (`openssl pkeyutl -verify -rawin -pubin`). Nunca con una llave que venga en el paquete.
    2. archivos: cada archivo del paquete (menos MANIFIESTO.*) está en el manifiesto con sus bytes y su sha256, y cada
       uno del manifiesto está en el paquete. Ni de más ni de menos.
    3. secretos: ningún archivo trae una llave privada («PRIVATE KEY») ni es .key/.pem.
    4. imágenes: cada tar de imagenes/ dice en su index.json el digest del manifiesto; la plataforma del manifiesto es la
       del servidor (docker info); imagenes.env trae una línea por imagen con ese digest.
    5. compose: `docker compose config --format json` (con imagenes.env y SECRETOS) da, para cada servicio, una imagen
       con @sha256: que es una del manifiesto, y pull_policy never.
- instalar(paquete) → la versión instalada (str). Revisa; carga en el Docker del servidor las imágenes que no tenga
  (docker load); copia el paquete a servidor/versiones/<version>/ (enlaces duros, sin los tar: ya están cargados);
  crea los secretos que falten (mundo/pila.py); arranca la pila con esa versión; crea la clave del RAG; espera a que
  todo esté sano y hace la prueba de humo. Si la prueba falla y había una versión anterior, regresa a ella sola y
  termina con error. estado.json queda con actual y anterior (la que corría antes). Nunca borra la anterior.
- prueba_de_humo() → (ok, detalle): el gateway contesta /health/liveliness, una pregunta al RAG (POST /v1/ask, la
  de PREGUNTA) termina en «fin» con al menos una cita, y Prometheus lee al motor (up{job="motor"} == 1).
- regresar() → la versión a la que regresó: arranca la pila de «anterior» (su carpeta y sus imágenes ya están en el
  servidor, sin internet), la prueba, y cambia estado.json (actual ↔ anterior). Si falta la carpeta o una imagen de
  la anterior, Rechazo diciendo cuál.
- limpiar() → borra del servidor las versiones (carpetas e imágenes) más viejas que la anterior. Nunca la actual ni
  la anterior.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo import pila  # noqa: E402
from mundo.comun import (CONFIANZA, ESTADO, PREGUNTA, SECRETOS, VERSIONES, enlazar_o_copiar, escribir_json,  # noqa: E402
                         entorno_servidor, http, http_json, id_imagen, leer_json, preguntar_rag, servidor, sha256_archivo, ultima,
                         url)


class Rechazo(Exception):
    """El paquete (o la versión anterior) no pasa: el texto dice qué y por qué."""


def _rel(p: Path) -> str:
    try:
        return str(p.relative_to(RAIZ))
    except ValueError:
        return str(p)


# ---------------------------------------------------------------- revisar
def verificar_firma(paquete: Path) -> str:
    """El nombre de la llave de confianza que verifica la firma, o Rechazo."""
    raise NotImplementedError("paso 3: verificar_firma")


def digest_del_tar(tar: Path) -> str:
    raise NotImplementedError("paso 3: digest_del_tar")


def plataforma_servidor() -> str:
    r = servidor("info", "--format", "{{.OSType}}/{{.Architecture}}", timeout=30)
    if r.returncode:
        raise Rechazo(f"el Docker del servidor no contesta: {ultima(r)}")
    so, arq = r.stdout.strip().split("/")
    return f"{so}/{ {'aarch64': 'arm64', 'x86_64': 'amd64'}.get(arq, arq) }"


def revisar(paquete: Path) -> dict:
    raise NotImplementedError("paso 3: revisar")


# ---------------------------------------------------------------- instalar, probar, regresar
def estado() -> dict:
    return leer_json(ESTADO, {}) or {}


def guardar_estado(e: dict) -> None:
    escribir_json(ESTADO, e)


def prueba_de_humo() -> tuple[bool, str]:
    raise NotImplementedError("paso 3: prueba_de_humo")


def arrancar(carpeta: Path) -> tuple[bool, str]:
    """La pila de esa versión arriba, con su clave de RAG, y su prueba de humo."""
    raise NotImplementedError("paso 3: arrancar")


def instalar(paquete: Path) -> str:
    raise NotImplementedError("paso 3: instalar")


def faltantes_de(v: str) -> list[str]:
    """Lo que le falta al servidor para arrancar la versión v sin internet: su carpeta y sus imágenes."""
    raise NotImplementedError("paso 5: faltantes_de")


def regresar() -> str:
    raise NotImplementedError("paso 5: regresar")


def limpiar() -> list[str]:
    raise NotImplementedError("paso 5: limpiar")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "estado"
    try:
        if cmd == "revisar" and len(sys.argv) > 2:
            m = revisar(Path(sys.argv[2]))
            print(f"✓ {_rel(Path(sys.argv[2]))}: {m['version']} para {m['plataforma']}, firmado con {m['_llave']}, "
                  f"{len(m['archivos'])} archivos y {len(m['imagenes'])} imágenes en orden")
        elif cmd == "instalar" and len(sys.argv) > 2:
            v = instalar(Path(sys.argv[2]))
            print(f"✓ instalada {v} (anterior: {estado().get('anterior') or '—'})")
        elif cmd == "regresar":
            print(f"✓ regresé a {regresar()} (la que estaba queda como anterior)")
        elif cmd == "limpiar":
            print(f"✓ borradas: {', '.join(limpiar()) or 'nada (solo hay actual y anterior)'}")
        elif cmd == "estado":
            e = estado()
            print(f"actual: {e.get('actual') or '—'} · anterior: {e.get('anterior') or '—'}")
            for h in e.get("historial", [])[-5:]:
                print(f"  {h['fecha']} {h['version']:<4} {'✓' if h['ok'] else '✗'} {h['detalle']}")
        else:
            sys.exit(__doc__)
    except Rechazo as e:
        sys.exit(f"✗ {e}")
