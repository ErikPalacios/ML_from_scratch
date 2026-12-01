"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python mundo/reiniciar.py

Respalda lo tuyo (pila/compose.yaml, pipeline/ y resultados/) en .respaldo/, pone el esqueleto en su lugar con su
contrato, deja pila/ y rag/ como la versión 1, y borra lo que produjo tu código: los paquetes de la fábrica (la cache de
imágenes se queda: no se vuelve a bajar nada) y el servidor (su Docker, versiones, secretos y USB). El servidor queda
arriba y vacío, con la pública de tu llave en servidor/confianza/ como el día 1.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESQ = RAIZ / "mundo" / "esqueleto"

if __name__ == "__main__":
    resp = RAIZ / ".respaldo" / f"tuyo-{datetime.now():%Y%m%d-%H%M%S}"
    for f in ESQ.rglob("*"):
        if f.is_file():
            rel = f.relative_to(ESQ)
            if (RAIZ / rel).exists():
                (resp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(RAIZ / rel, resp / rel)
            (RAIZ / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, RAIZ / rel)
    if (RAIZ / "resultados").exists():
        shutil.copytree(RAIZ / "resultados", resp / "resultados", dirs_exist_ok=True)
        shutil.rmtree(RAIZ / "resultados")
    if resp.exists():
        print(f"  tu versión anterior quedó respaldada en {resp.relative_to(RAIZ)}/")
    print("  esqueleto en su lugar: pila/compose.yaml con su contrato; pipeline/ con NotImplementedError")
    for d in ("fabrica/paquetes", "pila-gpu", "pila-rota", ".taller/respaldo", ".taller/rechazos"):
        shutil.rmtree(RAIZ / d, ignore_errors=True)
    for f in (".taller/romper.json", ".taller/filtradas.json", ".taller/salidas.log"):
        (RAIZ / f).unlink(missing_ok=True)
    pub = (RAIZ / "fabrica" / "llaves" / "integrador.pub")
    for cmd in (["mundo/novedades.py", "v1"], ["mundo/servidor.py", "borrar"], ["mundo/servidor.py", "arrancar"]):
        r = subprocess.run([sys.executable, *cmd], cwd=RAIZ, capture_output=True, text=True, timeout=900)
        print("  " + ((r.stdout + r.stderr).strip().splitlines() or ["(sin salida)"])[0])
    if pub.exists():
        (RAIZ / "servidor" / "confianza").mkdir(parents=True, exist_ok=True)
        shutil.copy(pub, RAIZ / "servidor" / "confianza" / "integrador.pub")
        print("  servidor/confianza/integrador.pub: la pública de tu llave, como el día 1")
    print("✓ listo para la ronda Construir solo: python verificar.py te dice qué objetivo sigue")
