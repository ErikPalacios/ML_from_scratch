"""Paso 2: la fábrica. Arma el paquete que se lleva al despacho en un USB, y lo firma.

    python pipeline/empacar.py v1                      # fabrica/paquetes/despacho-v1/, firmado
    python pipeline/empacar.py v1-gpu --pila pila-gpu  # (paso 6) otra pila: la de una GPU NVIDIA

Corre en tu Mac, con internet: es el único lugar donde se baja algo. Todo lo que el servidor va a necesitar sale de
aquí, con su huella, o no sale.

Contrato (lo revisan verificar.py paquete y usb):
- digest_de(ref, plataforma) → "sha256:…": el digest del manifiesto de esa plataforma (no el del índice multiplataforma).
  Con `skopeo inspect --raw docker://ref`: si es un índice, el de la entrada con esa os/arquitectura; si es un
  manifiesto solo, el sha256 de sus bytes. Si la plataforma no está, ValueError.
- traer(ref, plataforma) → (Path del .tar, digest): la imagen en un oci-archive de fabrica/cache/<digest>.tar, con
  `skopeo copy --override-os --override-arch --preserve-digests docker://ref oci-archive:…:ref`. Si ya está en la
  cache y su index.json dice ese digest, no la vuelve a bajar.
- construir(carpeta, etiqueta, plataforma) → (Path, digest): `docker build --platform` en la fábrica y
  `docker save --platform` a fabrica/cache/. El digest es el del manifiesto que dice el index.json del tar.
- digest_del_tar(tar) → el digest del (único) manifiesto de un oci-archive (lo lee de su index.json).
- empacar(version, pila) → la carpeta fabrica/paquetes/despacho-<version>/ con:
    imagenes/<servicio>.tar, imagenes.env (IMG_<SERVICIO>=<repositorio>@<digest>, una por imagen),
    pila/ (todos los archivos de la carpeta pila, menos imagenes.yaml, que viaja dentro del manifiesto),
    modelos/<clave>/<archivo> (del catálogo, revisados contra su sha256),
    MANIFIESTO.json y MANIFIESTO.sig.
  Si la pila trae su propio modelos.json (pila-gpu/), su modelo va en modelos/<clave>/ en lugar de «chat»: se baja
  a modelo/<clave>/ de su repo y revisión fijos (los .safetensors, contra el sha256 de Hugging Face).
  Se niega (SystemExit) si en pila/ hay una llave privada («PRIVATE KEY» dentro, o un .key/.pem): la llave del
  integrador nunca viaja. Los archivos grandes se enlazan (enlace duro) en vez de copiarse.
- manifiesto(carpeta, version, plataforma, imagenes) → el dict de MANIFIESTO.json:
    {"paquete": "despacho", "version", "creado" (ISO), "plataforma",
     "imagenes": {servicio: {"ref", "digest", "archivo"}},
     "archivos": {ruta relativa: {"bytes", "sha256"}}}   ← todos los archivos de la carpeta, menos MANIFIESTO.*
- firmar(carpeta) → escribe MANIFIESTO.sig: `openssl pkeyutl -sign -rawin -inkey fabrica/llaves/integrador.key`
  sobre los bytes exactos de MANIFIESTO.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (CACHE_IMAGENES, LLAVE_PRIVADA, MODELO, PAQUETES, catalogo, enlazar_o_copiar, fabrica,  # noqa: E402
                         modelos_faltantes, sha256_archivo, skopeo, ultima)


def digest_de(ref: str, plataforma: str) -> str:
    raise NotImplementedError("paso 2: digest_de")


def digest_del_tar(tar: Path) -> str:
    raise NotImplementedError("paso 2: digest_del_tar")


def traer(ref: str, plataforma: str) -> tuple[Path, str]:
    raise NotImplementedError("paso 2: traer")


def construir(carpeta: Path, etiqueta: str, plataforma: str) -> tuple[Path, str]:
    raise NotImplementedError("paso 2: construir")


def tiene_llave_privada(p: Path) -> bool:
    raise NotImplementedError("paso 2: tiene_llave_privada")


def manifiesto(carpeta: Path, version: str, plataforma: str, imagenes: dict) -> dict:
    raise NotImplementedError("paso 2: manifiesto")


def firmar(carpeta: Path) -> None:
    raise NotImplementedError("paso 2: firmar")


def pesos(pila: Path) -> dict[str, list[str]]:
    """{clave: [archivos]} que van en modelos/. Los del catálogo del dojo; si la pila trae modelos.json, su modelo
    reemplaza a «chat» y se baja a modelo/<clave>/ si falta (revisando el sha256 que da Hugging Face)."""
    out = {clave: list(m["archivos"]) for clave, m in catalogo().items()}
    propio = pila / "modelos.json"
    if propio.exists():
        from mundo.modelos import bajar

        out.pop("chat", None)
        for clave, m in json.loads(propio.read_text()).items():
            for nombre, a in m["archivos"].items():
                p = MODELO / clave / nombre
                if not (p.exists() and p.stat().st_size == a["bytes"] and (not a["sha256"] or sha256_archivo(p) == a["sha256"])):
                    p.parent.mkdir(parents=True, exist_ok=True)
                    print(f"  bajando {m['repo']}/{nombre} @ {m['revision'][:12]}…", flush=True)
                    bajar(f"https://huggingface.co/{m['repo']}/resolve/{m['revision']}/{nombre}", p, a["sha256"], a["bytes"])
            out[clave] = list(m["archivos"])
    return out


def empacar(version: str, pila: Path) -> Path:
    raise NotImplementedError("paso 2: empacar")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("version")
    ap.add_argument("--pila", default="pila")
    a = ap.parse_args()
    try:
        empacar(a.version, RAIZ / a.pila)
    except ValueError as e:
        sys.exit(f"✗ {e}")
