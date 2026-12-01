"""El disco USB: lleva un paquete de la fábrica al servidor del despacho.

    python mundo/usb.py copiar despacho-v1   # fabrica/paquetes/despacho-v1/ → servidor/usb/despacho-v1/
    python mundo/usb.py ver                  # qué hay en el USB

En el despacho alguien maneja con el disco en la bolsa, lo conecta al servidor y lo copia. El paquete no sabe nada de
eso: llega como llegue, y el instalador lo revisa byte por byte contra el manifiesto firmado antes de creerle.
En el dojo, «copiar» hace enlaces duros (el mismo archivo con dos nombres) para no gastar los GB otra vez; el
resultado para el instalador es igual. No se toca: es el mundo.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mundo.comun import PAQUETES, USB, enlazar_o_copiar  # noqa: E402


def copiar(nombre: str) -> Path:
    origen = PAQUETES / nombre
    if not origen.is_dir():
        sys.exit(f"✗ no hay fabrica/paquetes/{nombre}/: python pipeline/empacar.py …")
    destino = USB / nombre
    shutil.rmtree(destino, ignore_errors=True)
    n, total = 0, 0
    for f in sorted(origen.rglob("*")):
        if f.is_file():
            enlazar_o_copiar(f, destino / f.relative_to(origen))
            n, total = n + 1, total + f.stat().st_size
    print(f"✓ USB: servidor/usb/{nombre}/ con {n} archivos ({total / 1e9:.2f} GB)")
    return destino


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "ver"
    if cmd == "copiar" and len(sys.argv) > 2:
        copiar(sys.argv[2])
    elif cmd == "ver":
        for d in sorted(USB.glob("*")) if USB.exists() else []:
            gb = sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) / 1e9
            print(f"  servidor/usb/{d.name}/ · {gb:.2f} GB")
    else:
        sys.exit(__doc__)
