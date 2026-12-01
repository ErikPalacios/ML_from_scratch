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
    r = skopeo("inspect", "--raw", f"docker://{ref}", timeout=120)
    if r.returncode:
        raise ValueError(f"skopeo no pudo leer {ref}: {ultima(r)}")
    crudo = r.stdout.encode()
    d = json.loads(crudo)
    if "manifests" not in d:                                   # un manifiesto solo: su digest son sus bytes
        return "sha256:" + hashlib.sha256(crudo).hexdigest()
    so, arq = plataforma.split("/")
    for m in d["manifests"]:
        p = m.get("platform", {})
        if p.get("os") == so and p.get("architecture") == arq:
            return m["digest"]
    raise ValueError(f"{ref} no tiene imagen para {plataforma}")


def digest_del_tar(tar: Path) -> str:
    with tarfile.open(tar) as t:
        indice = json.load(t.extractfile("index.json"))
    ms = indice["manifests"]
    if len(ms) != 1:
        raise ValueError(f"{tar.name}: el index.json trae {len(ms)} manifiestos, se esperaba 1")
    return ms[0]["digest"]


def traer(ref: str, plataforma: str) -> tuple[Path, str]:
    digest = digest_de(ref, plataforma)
    CACHE_IMAGENES.mkdir(parents=True, exist_ok=True)
    tar = CACHE_IMAGENES / (digest.replace(":", "-") + ".tar")
    if tar.exists() and digest_del_tar(tar) == digest:
        return tar, digest
    so, arq = plataforma.split("/")
    tmp = tar.with_suffix(".parcial")
    tmp.unlink(missing_ok=True)
    print(f"  bajando {ref} ({plataforma})…", flush=True)
    r = skopeo("copy", "-q", "--override-os", so, "--override-arch", arq, "--preserve-digests", f"docker://{ref}",
               f"oci-archive:/cache/{tmp.name}:{ref}", montar={CACHE_IMAGENES: "/cache"})
    if r.returncode:
        raise ValueError(f"skopeo copy {ref}: {ultima(r)}")
    if digest_del_tar(tmp) != digest:
        raise ValueError(f"{ref}: lo que se bajó no es {digest}")
    tmp.rename(tar)
    return tar, digest


def construir(carpeta: Path, etiqueta: str, plataforma: str) -> tuple[Path, str]:
    print(f"  construyendo {etiqueta} desde {carpeta.name}/ ({plataforma})…", flush=True)
    r = fabrica("build", "-q", "--platform", plataforma, "-t", etiqueta, str(carpeta), timeout=1800)
    if r.returncode:
        raise ValueError(f"docker build {carpeta.name}: {ultima(r)}")
    CACHE_IMAGENES.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_IMAGENES / "construida.parcial"
    r = fabrica("save", "--platform", plataforma, "-o", str(tmp), etiqueta, timeout=900)
    if r.returncode:
        raise ValueError(f"docker save {etiqueta}: {ultima(r)}")
    digest = digest_del_tar(tmp)
    tar = CACHE_IMAGENES / (digest.replace(":", "-") + ".tar")
    tmp.replace(tar)
    return tar, digest


def tiene_llave_privada(p: Path) -> bool:
    if p.suffix in (".key", ".pem"):
        return True
    try:
        with open(p, "rb") as f:
            return b"PRIVATE KEY" in f.read(1 << 20)
    except OSError:
        return False


def manifiesto(carpeta: Path, version: str, plataforma: str, imagenes: dict) -> dict:
    archivos = {}
    for f in sorted(carpeta.rglob("*")):
        rel = f.relative_to(carpeta).as_posix()
        if f.is_file() and not rel.startswith("MANIFIESTO."):
            archivos[rel] = {"bytes": f.stat().st_size, "sha256": sha256_archivo(f)}
    return {"paquete": "despacho", "version": version, "creado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "plataforma": plataforma, "imagenes": imagenes, "archivos": archivos}


def firmar(carpeta: Path) -> None:
    r = subprocess.run(["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", str(LLAVE_PRIVADA), "-in",
                        str(carpeta / "MANIFIESTO.json"), "-out", str(carpeta / "MANIFIESTO.sig")],
                       capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise ValueError(f"openssl no firmó: {r.stderr.strip()}")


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
    cfg = yaml.safe_load((pila / "imagenes.yaml").read_text())
    plataforma = cfg["plataforma"]
    malas = [f.relative_to(pila).as_posix() for f in pila.rglob("*") if f.is_file() and tiene_llave_privada(f)]
    if malas:
        sys.exit(f"✗ en {pila.name}/ hay una llave privada ({', '.join(malas)}): nunca viaja en un paquete. Sácala de ahí "
                 "(y si ya salió en alguno, rótala: python mundo/llaves.py rotar).")
    faltan = modelos_faltantes()
    if faltan:
        sys.exit(f"✗ faltan modelos (o no son los del catálogo): {', '.join(faltan)}: python mundo/modelos.py")
    destino = PAQUETES / f"despacho-{version}"
    shutil.rmtree(destino, ignore_errors=True)
    (destino / "imagenes").mkdir(parents=True)
    imagenes, env = {}, []
    for servicio, x in cfg["imagenes"].items():
        if isinstance(x, dict):                                      # la tuya: se construye
            tar, digest = construir(RAIZ / x["construir"], x["etiqueta"], plataforma)
            ref = x["etiqueta"]
        else:
            ref = x
            tar, digest = traer(ref, plataforma)
        enlazar_o_copiar(tar, destino / "imagenes" / f"{servicio}.tar")
        repo = ref.split("@")[0].rsplit(":", 1)[0] if ":" in ref.split("/")[-1] else ref.split("@")[0]
        imagenes[servicio] = {"ref": ref, "digest": digest, "archivo": f"imagenes/{servicio}.tar"}
        env.append(f"IMG_{servicio.upper()}={repo}@{digest}")
        print(f"  ✓ {servicio:<13} {ref} → {digest[:19]}…  ({tar.stat().st_size / 1e6:,.0f} MB)", flush=True)
    (destino / "imagenes.env").write_text("# Escrito por empacar.py: cada imagen por su digest (nunca una etiqueta sola)\n"
                                          + "\n".join(env) + "\n")
    for f in sorted(pila.rglob("*")):
        if f.is_file() and f.name != "imagenes.yaml":
            (destino / "pila" / f.relative_to(pila)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, destino / "pila" / f.relative_to(pila))
    for clave, nombres in pesos(pila).items():
        for nombre in nombres:
            enlazar_o_copiar(MODELO / clave / nombre, destino / "modelos" / clave / nombre)
    man = manifiesto(destino, version, plataforma, imagenes)
    (destino / "MANIFIESTO.json").write_text(json.dumps(man, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    firmar(destino)
    total = sum(a["bytes"] for a in man["archivos"].values())
    print(f"✓ fabrica/paquetes/despacho-{version}/: {len(man['archivos'])} archivos, {total / 1e9:.2f} GB, "
          f"{len(imagenes)} imágenes ({plataforma}), firmado (MANIFIESTO.sig)")
    return destino


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("version")
    ap.add_argument("--pila", default="pila")
    a = ap.parse_args()
    try:
        empacar(a.version, RAIZ / a.pila)
    except ValueError as e:
        sys.exit(f"✗ {e}")
