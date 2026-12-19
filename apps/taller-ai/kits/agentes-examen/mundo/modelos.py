"""Baja los modelos del agente a modelo/<tamaño>/, cada archivo de un commit fijo de Hugging Face.

    python3 mundo/modelos.py 4b       # el principal (≈ 2.5 GB)
    python3 mundo/modelos.py 1.7b     # el contraste mediano (≈ 1.3 GB)
    python3 mundo/modelos.py 0.6b     # el contraste chico (≈ 0.8 GB)
    python3 mundo/modelos.py todos    # los tres (≈ 4.6 GB)
    python3 mundo/modelos.py          # qué hay en el catálogo y qué ya está en tu Mac

Los tres son Qwen3 en GGUF (ggml-org, Apache-2.0), para llama-server. Cada archivo se baja de la revisión anotada en
mundo/modelos.json, no de «main», que puede cambiar mañana, y se compara su tamaño y su sha256 con los del catálogo:
si no coinciden, se borra y se detiene. Es lo que haces en producción con un modelo: fijar la versión y comprobar la
huella antes de usarlo.

Antes de bajar, busca el mismo archivo en los otros kits del dojo (kits/*/modelo/): el Qwen3 0.6B y el 4B ya los
usan otras estaciones. Si lo encuentra y su sha256 coincide, lo enlaza (no ocupa disco de nuevo). Con
DOJO_MODELOS=/otra/carpeta busca también ahí.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sys
from pathlib import Path
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import MODELO, RAIZ, catalogo, modelo_listo, sha256_archivo  # noqa: E402


def bajar(url: str, destino: Path, sha: str, tam: int) -> None:
    tmp = destino.with_name(destino.name + ".bajando")
    h = hashlib.sha256()
    with urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
        n = 0
        while b := r.read(1 << 20):
            f.write(b)
            h.update(b)
            n += len(b)
            if sys.stdout.isatty():
                print(f"\r    {n / 1e6:6.0f} de {tam / 1e6:.0f} MB", end="", flush=True)
    if sys.stdout.isatty():
        print()
    if n != tam or h.hexdigest() != sha:
        tmp.unlink()
        sys.exit(f"✗ {destino.name}: llegaron {n} bytes con sha256 {h.hexdigest()[:12]}…; el catálogo dice {tam} "
                 f"bytes y {sha[:12]}…. No lo guardo.")
    os.replace(tmp, destino)
    print(f"    {n / 1e6:.0f} MB, sha256 {sha[:12]}… (el del catálogo)")


def copia_local(nombre: str, tam: int, sha: str) -> Path | None:
    """El mismo archivo en otro kit del dojo (o en DOJO_MODELOS), con el tamaño y el sha256 del catálogo."""
    lugares = list(RAIZ.parent.glob(f"*/modelo/**/{nombre}"))
    if os.environ.get("DOJO_MODELOS"):
        lugares += list(Path(os.environ["DOJO_MODELOS"]).glob(f"**/{nombre}"))
    for p in lugares:
        if p.resolve().parent.parent == MODELO.resolve():   # el nuestro no cuenta
            continue
        if p.is_file() and p.stat().st_size == tam and sha256_archivo(p) == sha:
            return p
    return None


def traer(clave: str) -> None:
    m = catalogo()[clave]
    (MODELO / clave).mkdir(parents=True, exist_ok=True)
    for nombre, a in m["archivos"].items():
        p = MODELO / clave / nombre
        if modelo_listo(clave):
            print(f"✓ modelo/{clave}/{nombre} ya está ({a['sha256'][:12]}…)")
            continue
        otra = copia_local(nombre, a["bytes"], a["sha256"])
        if otra:
            p.unlink(missing_ok=True)
            try:                                    # en el mismo disco, un enlace duro: no ocupa espacio de nuevo
                os.link(otra, p)
                como = "enlazado"
            except OSError:
                shutil.copy(otra, p)
                como = "copiado"
            de = os.path.relpath(otra, RAIZ) if RAIZ.parent in Path(os.path.abspath(otra)).parents else otra
            print(f"  modelo/{clave}/{nombre}: {como} de {de}")
        else:
            print(f"  bajando {m['repo']}/{a['ruta']} @ {m['revision'][:12]}…")
            bajar(f"https://huggingface.co/{m['repo']}/resolve/{m['revision']}/{a['ruta']}", p, a["sha256"], a["bytes"])
    if not modelo_listo(clave):
        sys.exit(f"✗ modelo/{clave}: no coincide con el catálogo")
    print(f"✓ {clave}: {m['repo']} @ {m['revision'][:12]} · {m['cuantizado']} · {m['licencia']}")


def listar() -> None:
    for clave, m in catalogo().items():
        mb = sum(a["bytes"] for a in m["archivos"].values()) / 1e6
        listo = (MODELO / clave).exists() and modelo_listo(clave)
        print(f"{'✓' if listo else '·'} {clave:<5} {m['repo']} @ {m['revision'][:12]} · {m['cuantizado']} · "
              f"{mb:.0f} MB · {m['licencia']}")
    print("\nPara bajar uno: python3 mundo/modelos.py <4b|1.7b|0.6b|todos>")


if __name__ == "__main__":
    cat = catalogo()
    if len(sys.argv) < 2 or sys.argv[1] in {"--listar", "-l"}:
        listar()
        sys.exit(0)
    pedido = sys.argv[1]
    if pedido != "todos" and pedido not in cat:
        sys.exit(f"✗ no conozco «{pedido}»: {', '.join(cat)} o todos")
    for clave in (list(cat) if pedido == "todos" else [pedido]):
        traer(clave)
