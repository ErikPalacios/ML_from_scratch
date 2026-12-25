# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Ronda Construir solo: guarda lo tuyo en .respaldo/<fecha>/ y deja otra vez vacías las funciones de esta estación.

    uv run mundo/reiniciar.py

Todo pipeline/ vuelve a como venía en el kit: lo de las estaciones anteriores, resuelto; la configuración, de fábrica. No toca
tu bitácora ni tu progreso.
"""
import shutil
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESQ = RAIZ / "mundo" / "esqueleto"
if (RAIZ / ".taller" / "romper.json").exists():
    raise SystemExit("Hay una falla activa. Ciérrala primero: uv run romper.py --verificar (o --restaurar)")
destino = RAIZ / ".respaldo" / datetime.now().strftime("%Y%m%d-%H%M%S")
shutil.copytree(RAIZ / "pipeline", destino / "pipeline")
for f in sorted(p for p in ESQ.rglob("*") if p.is_file()):
    shutil.copy2(f, RAIZ / f.relative_to(ESQ))
(RAIZ / ".taller" / "pistas.json").unlink(missing_ok=True)
print(f"✓ lo tuyo quedó en {destino.relative_to(RAIZ)}")
print("✓ las funciones de esta estación están vacías otra vez. Sigue OBJETIVOS.md; uv run verificar.py te dice qué falta")
