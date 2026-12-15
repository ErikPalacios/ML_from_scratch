"""Baja las dos imágenes base de la estación, por digest, y escribe la plataforma de tu Mac en .env.

    python mundo/imagenes.py            # una vez, con internet (≈ 0.4 GB): llama.cpp y Python, cada una por su digest
    python mundo/imagenes.py --listar   # qué hay en tu Docker, con su digest y su plataforma

Las dos van por digest (el sha256 del índice de la imagen, que cubre todas sus plataformas): la etiqueta es un nombre que
su dueño puede mover mañana; el digest no. Docker elige de ese índice la plataforma de tu Mac (linux/arm64 en Apple
Silicon). La de llama.cpp es la que usa el servicio llm (IMG_LLM en .env); la de Python es la base de tu Dockerfile.
"""
from __future__ import annotations

import json
import platform
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENV = RAIZ / ".env"
IMG_LLM = "ghcr.io/ggml-org/llama.cpp:server-b12767@sha256:b24873ae66a4732e0b4b66dd7dc658066ccad6e8c63524278e92eebc767aacbe"
IMG_PY = "python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7"


def sh(*a: str) -> subprocess.CompletedProcess:
    return subprocess.run(a, capture_output=True, text=True)


def plataforma() -> str:
    """La de la máquina virtual de Docker (no la de macOS): aarch64 → linux/arm64, x86_64 → linux/amd64."""
    r = sh("docker", "info", "--format", "{{.Architecture}}")
    if r.returncode:
        sys.exit("✗ Docker no responde: abre Docker Desktop y espera a que diga «Engine running»")
    a = r.stdout.strip() or platform.machine()
    return "linux/arm64" if a in ("aarch64", "arm64") else "linux/amd64"


PLANTILLA = f"""# .env: lo que compose lee para llenar los ${{…}} de compose.yaml. Nada de aquí es secreto (eso va en llm.env y rag.env).
# Lo escribe python mundo/imagenes.py; viene dado.
# La plataforma de tus imágenes: la de tu Mac (Apple Silicon: linux/arm64). Otra plataforma corre emulada, mucho más lenta.
PLATAFORMA=
# llama-server en su imagen oficial, por digest (la etiqueta es para leerla; lo que manda es el sha256).
IMG_LLM={IMG_LLM}
"""


def escribir_env(clave: str, valor: str) -> None:
    if not ENV.exists():
        ENV.write_text(PLANTILLA)
    lineas, hecho = ENV.read_text().splitlines(), False
    for i, l in enumerate(lineas):
        if l.split("=", 1)[0].strip() == clave:
            lineas[i], hecho = f"{clave}={valor}", True
    if not hecho:
        lineas.append(f"{clave}={valor}")
    ENV.write_text("\n".join(lineas) + "\n")


def listar() -> None:
    for ref in (IMG_LLM, IMG_PY):
        r = sh("docker", "image", "inspect", ref, "--format", "{{.Architecture}} {{.Size}}")
        if r.returncode:
            print(f"  ✗ {ref.split('@')[0]}: no está (python mundo/imagenes.py)")
            continue
        arq, tam = r.stdout.split()
        print(f"  ✓ {ref.split('@')[0]} @ {ref.split('@')[1][:19]}… · linux/{arq} · {int(tam) / 1e6:.0f} MB comprimida")


if __name__ == "__main__":
    if "--listar" in sys.argv:
        listar()
        sys.exit(0)
    p = plataforma()
    escribir_env("PLATAFORMA", p)
    escribir_env("IMG_LLM", IMG_LLM)
    print(f"  .env: PLATAFORMA={p} (la de la máquina virtual de Docker en tu Mac)")
    for ref in (IMG_LLM, IMG_PY):
        print(f"  bajando {ref.split('@')[0]} por digest…")
        r = sh("docker", "pull", "--platform", p, "-q", ref)
        if r.returncode:
            sys.exit(f"✗ no pude bajar {ref}:\n  {r.stderr.strip()[-300:]}")
    listar()
    print(f"✓ listo. Para el FROM de tu Dockerfile: {IMG_PY}")
    print("  siguiente: python mundo/crear.py")
