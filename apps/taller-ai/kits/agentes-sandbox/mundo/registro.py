"""El lado de la paquetería: su registro de imágenes y lo que publica. No es parte de tu código.

En el caso, Paquetería Águila construye la imagen de su servidor MCP y la sube a su registro (un servidor de imágenes,
como Docker Hub); tú la bajas de ahí. Aquí todo pasa en tu Mac: un registro local (la imagen oficial registry:2,
fijada por su digest) en 127.0.0.1:9945, guardado en .taller/registro/, y este script hace de la paquetería.

    python3 mundo/registro.py arrancar          levanta el registro (contenedor dojo-agentes-registro)
    python3 mundo/registro.py publicar 3.1.0    la paquetería construye y sube la 3.1.0, y mueve «latest» a ella
    python3 mundo/registro.py etiquetas         las versiones publicadas, cada una con su digest
    python3 mundo/registro.py digest 3.1.0      la referencia exacta de una versión: 127.0.0.1:9945/…@sha256:…
    python3 mundo/registro.py limpiar           borra las cajas que hayan quedado vivas (solo las de este kit)
    python3 mundo/registro.py parar             para el registro (lo publicado se queda en .taller/registro/)
    python3 mundo/registro.py borrar-imagenes   al terminar con el kit: borra de tu Docker las imágenes de la paquetería
                                                (solo las que llevan la marca dojo=agentes-sandbox; registry:2 se queda)
    python3 mundo/registro.py estado

Todo lo que crea este kit en Docker lleva su marca (label): dojo=agentes-sandbox-registro el registro,
dojo=agentes-sandbox-caja cada caja. limpiar y parar solo tocan esas; nada de `docker system prune` ni de otros
contenedores tuyos.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import MUNDO, PUERTO_REGISTRO, TALLER  # noqa: E402

REGISTRO = f"127.0.0.1:{PUERTO_REGISTRO}"
REPO = f"{REGISTRO}/paqueteria-aguila"
NOMBRE = "dojo-agentes-registro"
ETIQUETA_REGISTRO = "dojo=agentes-sandbox-registro"
ETIQUETA_CAJA = "dojo=agentes-sandbox-caja"
# registry:2 de Docker Hub, fijado por el digest de su índice (consultado el 18 de diciembre de 2026)
IMAGEN_REGISTRO = "registry:2@sha256:a3d8aaa63ed8681a604f1dea0aa03f100d5895b6a58ace528858a7b332415373"
ACEPTA = ("application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, "
          "application/vnd.docker.distribution.manifest.v2+json, application/vnd.docker.distribution.manifest.list.v2+json")


def docker(*args, check=True, timeout=600) -> subprocess.CompletedProcess:
    if not shutil.which("docker"):
        sys.exit("✗ no encuentro el comando docker: instala Docker Desktop y ábrelo")
    r = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args[:2])}: {(r.stderr or r.stdout).strip()[-400:]}")
    return r


def daemon() -> str:
    """La versión del daemon de Docker, o "" si no contesta (Docker Desktop cerrado)."""
    r = docker("version", "--format", "{{.Server.Version}}", check=False, timeout=30)
    return r.stdout.strip() if r.returncode == 0 else ""


def arriba() -> bool:
    try:
        with urllib.request.urlopen(f"http://{REGISTRO}/v2/", timeout=2) as r:
            return r.status == 200
    except (urllib.error.URLError, OSError):
        return False


def arrancar() -> None:
    if arriba():
        print(f"✓ el registro ya contesta en {REGISTRO}")
        return
    docker("rm", "-f", NOMBRE, check=False)
    datos = TALLER / "registro"
    datos.mkdir(parents=True, exist_ok=True)
    docker("run", "-d", "--name", NOMBRE, "--label", ETIQUETA_REGISTRO, "-p", f"{REGISTRO}:5000",
           "-v", f"{datos}:/var/lib/registry", IMAGEN_REGISTRO)
    import time
    for _ in range(50):
        if arriba():
            print(f"✓ registro arriba en {REGISTRO} (contenedor {NOMBRE}; lo publicado vive en .taller/registro/)")
            return
        time.sleep(0.2)
    raise RuntimeError(f"el registro no contestó en {REGISTRO}: docker logs {NOMBRE}")


def parar() -> None:
    r = docker("rm", "-f", NOMBRE, check=False)
    print("✓ registro parado" if r.returncode == 0 else "el registro no estaba corriendo")


def _get(ruta: str, metodo: str = "GET"):
    req = urllib.request.Request(f"http://{REGISTRO}/v2/paqueteria-aguila/{ruta}", method=metodo,
                                 headers={"Accept": ACEPTA})
    return urllib.request.urlopen(req, timeout=5)


def etiquetas() -> dict[str, str]:
    """{versión: digest} de lo publicado; {} si no hay nada."""
    try:
        with _get("tags/list") as r:
            tags = json.load(r).get("tags") or []
    except urllib.error.HTTPError:
        return {}
    out = {}
    for t in sorted(tags):
        with _get(f"manifests/{t}", "HEAD") as r:
            out[t] = r.headers["Docker-Content-Digest"]
    return out


def digest(version: str) -> str:
    """La referencia exacta de una versión publicada: 127.0.0.1:9945/paqueteria-aguila@sha256:<64 hex>."""
    d = etiquetas().get(version)
    if not d:
        raise RuntimeError(f"la paquetería no ha publicado «{version}» (python3 mundo/registro.py etiquetas)")
    return f"{REPO}@{d}"


def publicar(version: str, latest: bool = True) -> str:
    """Construye la imagen de esa versión con mundo/paqueteria/Dockerfile y la sube. Una versión publicada no se
    vuelve a publicar (se respeta lo que ya está en el registro); «latest» se mueve a la que se publica."""
    if not arriba():
        arrancar()
    ya = etiquetas()
    if version in ya:
        print(f"  {version} ya estaba publicada: {ya[version]}")
    else:
        print(f"  construyendo {REPO}:{version} (la primera construcción baja la base, ≈ 43 MB, y mcp 2.3.0 de PyPI)…", flush=True)
        docker("build", "-q", "--build-arg", f"VERSION={version}", "--label", "dojo=agentes-sandbox",
               "-t", f"{REPO}:{version}", str(MUNDO / "paqueteria"))
        docker("push", "-q", f"{REPO}:{version}")
    if latest:
        if docker("image", "inspect", f"{REPO}:{version}", check=False).returncode != 0:
            docker("pull", "-q", f"{REPO}:{version}")
        docker("tag", f"{REPO}:{version}", f"{REPO}:latest")
        docker("push", "-q", f"{REPO}:latest")
    d = etiquetas()[version]
    print(f"✓ publicada {version}{' (y latest apunta a ella)' if latest else ''}: {REPO}@{d}")
    return d


def cajas() -> list[str]:
    """Los contenedores de caja de este kit que existen ahora (vivos o no)."""
    r = docker("ps", "-aq", "--filter", f"label={ETIQUETA_CAJA}", check=False, timeout=30)
    return r.stdout.split()


def limpiar() -> int:
    ids = cajas()
    if ids:
        docker("rm", "-f", *ids, check=False)
    return len(ids)


def borrar_imagenes() -> int:
    """Borra de Docker las imágenes que construyó este kit (marca dojo=agentes-sandbox), por su nombre y etiqueta.
    No toca registry:2 ni la base de Python, que pueden ser tuyas para otra cosa, ni ninguna otra imagen."""
    r = docker("image", "ls", "--filter", "label=dojo=agentes-sandbox", "--format", "{{.Repository}}:{{.Tag}}",
               check=False, timeout=60)
    refs = sorted({x for x in r.stdout.split() if x.startswith(REPO + ":")})
    if refs:
        docker("image", "rm", *refs)
    return len(refs)


def estado() -> None:
    v = daemon()
    print(f"Docker: {'daemon ' + v if v else 'el daemon no contesta (abre Docker Desktop)'}")
    print(f"registro {REGISTRO}: {'arriba' if arriba() else 'parado'}")
    if arriba():
        for t, d in etiquetas().items():
            print(f"  {t:<7} {d}")
    print(f"cajas de este kit vivas: {len(cajas())}")


if __name__ == "__main__":
    a = sys.argv[1:]
    try:
        if a == ["arrancar"]:
            arrancar()
        elif a == ["parar"]:
            parar()
        elif len(a) in (2, 3) and a[0] == "publicar":
            publicar(a[1], latest="--sin-latest" not in a)
        elif a == ["etiquetas"]:
            for t, d in etiquetas().items():
                print(f"{t:<7} {d}")
        elif len(a) == 2 and a[0] == "digest":
            print(digest(a[1]))
        elif a == ["limpiar"]:
            print(f"✓ {limpiar()} cajas borradas")
        elif a == ["borrar-imagenes"]:
            if cajas():
                sys.exit("✗ hay cajas de este kit vivas: python3 mundo/registro.py limpiar, y otra vez")
            print(f"✓ {borrar_imagenes()} nombres de imagen borrados (registry:2 se queda: "
                  "docker image rm registry:2 solo si no lo usas para otra cosa)")
        elif a in ([], ["estado"]):
            estado()
        else:
            sys.exit(__doc__)
    except RuntimeError as e:
        sys.exit(f"✗ {e}")
