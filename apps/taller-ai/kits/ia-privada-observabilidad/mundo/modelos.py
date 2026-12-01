"""Baja chat-chico (Qwen3 0.6B en Q8_0, 805 MB) a modelo/chico/, de un commit fijo de Hugging Face, con su sha256.

    python mundo/modelos.py            # una vez, con internet; después todo corre sin red

Si ya tienes la estación 5 (o la RAG 7–9), DOJO_MODELOS=/ruta/a/su/modelo lo enlaza de ahí en vez de bajarlo: busca
<ruta>/chico/<archivo> y, si no, el mismo archivo (mismo nombre y tamaño) en cualquier subcarpeta (como llm/).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import MODELO, MUNDO  # noqa: E402


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def bien(p: Path, a: dict) -> bool:
    return p.is_file() and p.stat().st_size == a["bytes"] and sha256(p) == a["sha256"]


if __name__ == "__main__":
    cat = {k: v for k, v in json.loads((MUNDO / "catalogo.json").read_text()).items() if k != "nota"}
    otra = os.environ.get("DOJO_MODELOS")
    for clave, m in cat.items():
        (MODELO / clave).mkdir(parents=True, exist_ok=True)
        for nombre, a in m["archivos"].items():
            p = MODELO / clave / nombre
            if bien(p, a):
                print(f"✓ modelo/{clave}/{nombre} ya está ({a['sha256'][:12]}…)")
                continue
            fuente = None
            if otra:
                candidatos = [Path(otra) / clave / nombre, *sorted(Path(otra).glob(f"*/{nombre}"))]
                fuente = next((c for c in candidatos if c.is_file() and c.stat().st_size == a["bytes"]), None)
            if fuente:
                p.unlink(missing_ok=True)
                try:
                    os.link(fuente, p)
                    print(f"  modelo/{clave}/{nombre}: enlazado de {fuente.parent}")
                except OSError:
                    shutil.copy(fuente, p)
                    print(f"  modelo/{clave}/{nombre}: copiado de {fuente.parent}")
            else:
                url = f"https://huggingface.co/{m['repo']}/resolve/{m['revision']}/{a['ruta']}"
                print(f"  bajando {m['repo']}/{a['ruta']} @ {m['revision'][:12]}…")
                tmp = p.with_name(p.name + ".bajando")
                with urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
                    shutil.copyfileobj(r, f, 1 << 20)
                os.replace(tmp, p)
            if not bien(p, a):
                p.unlink(missing_ok=True)
                sys.exit(f"✗ modelo/{clave}/{nombre}: el tamaño o el sha256 no coinciden con el catálogo: lo borré")
            print(f"✓ modelo/{clave}/{nombre}: {a['bytes'] / 1e6:.0f} MB, sha256 {a['sha256'][:12]}… (el del catálogo)")
