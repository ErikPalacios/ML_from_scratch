"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python mundo/reiniciar.py

Para el gateway, respalda tus archivos (gateway.env, config.yaml, cuota.env, webui.env, claves.local.json,
pipeline/ y resultados/) en .respaldo/, pone el esqueleto en su lugar y borra la base del gateway (el contenedor de
Postgres): sin eso, tus claves y tu presupuesto de antes seguirían ahí. Los motores quedan como estaban.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESQ = RAIZ / "mundo" / "esqueleto"
sys.path.insert(0, str(RAIZ))
from mundo.comun import PG  # noqa: E402

if __name__ == "__main__":
    subprocess.run([sys.executable, str(RAIZ / "mundo" / "gateway.py"), "parar"], check=False)
    resp = RAIZ / ".respaldo" / f"tuyo-{datetime.now():%Y%m%d-%H%M%S}"
    for f in ESQ.rglob("*"):
        if f.is_file():
            rel = f.relative_to(ESQ)
            if (RAIZ / rel).exists():
                (resp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(RAIZ / rel, resp / rel)
            (RAIZ / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, RAIZ / rel)
    for extra in ("claves.local.json", "webui.env"):
        if (RAIZ / extra).exists():
            resp.mkdir(parents=True, exist_ok=True)
            shutil.move(RAIZ / extra, resp / extra)
    if (RAIZ / "resultados").exists():
        shutil.copytree(RAIZ / "resultados", resp / "resultados", dirs_exist_ok=True)
        shutil.rmtree(RAIZ / "resultados")
    if resp.exists():
        print(f"  tu versión anterior quedó respaldada en {resp.relative_to(RAIZ)}/")
    print("  esqueleto en su lugar: gateway.env y cuota.env vacíos; config.yaml y pipeline/ con su contrato; sin claves; resultados/ vacío")
    r = subprocess.run(["docker", "rm", "-f", PG["contenedor"]], capture_output=True, text=True)
    (RAIZ / ".taller" / "migrado").unlink(missing_ok=True)
    print("  la base del gateway: borrada" + ("" if r.returncode == 0 else f" (docker: {r.stderr.strip()[-120:]})"))
    print("  python mundo/motores.py arrancar la vuelve a crear vacía; el primer arranque del gateway crea sus tablas (≈ 1 a 2 min)")
    shutil.rmtree(RAIZ / ".taller" / "respaldo", ignore_errors=True)
    (RAIZ / ".taller" / "romper.json").unlink(missing_ok=True)
    print("  el estado de romper.py: borrado")
    print("✓ listo para la ronda Construir solo: python verificar.py te dice qué objetivo sigue")
