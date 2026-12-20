"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python mundo/reiniciar.py

Para el servidor MCP y el gateway, respalda tus archivos (gateway.yaml, agente.env, pipeline/servidor_mcp.py,
identidad.py, claves.py, topes.py, mapreduce.py, registro.py, aceptar.py y resultados/) en .respaldo/, pone el
esqueleto en su lugar y borra la base del gateway (el contenedor de Postgres): sin eso, tus claves de agente seguirían
ahí. También borra el registro de tool calls y su sal. Las copias del modelo y los expedientes quedan como estaban.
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
from mundo.comun import AGENTE_ENV, CHAT_ENV, PG, REGISTRO, RESULTADOS, SALIDAS, TALLER  # noqa: E402

if __name__ == "__main__":
    for que in ("servidor", "gateway"):
        subprocess.run([sys.executable, str(RAIZ / "mundo" / f"{que}.py"), "parar"], check=False)
    resp = RAIZ / ".respaldo" / f"tuyo-{datetime.now():%Y%m%d-%H%M%S}"
    for f in ESQ.rglob("*"):
        if f.is_file():
            rel = f.relative_to(ESQ)
            if (RAIZ / rel).exists():
                (resp / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(RAIZ / rel, resp / rel)
            (RAIZ / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, RAIZ / rel)
    if AGENTE_ENV.exists():
        resp.mkdir(parents=True, exist_ok=True)
        shutil.move(AGENTE_ENV, resp / AGENTE_ENV.name)
    if RESULTADOS.exists():
        shutil.copytree(RESULTADOS, resp / "resultados", dirs_exist_ok=True)
        shutil.rmtree(RESULTADOS)
    if resp.exists():
        print(f"  tu versión anterior quedó respaldada en {resp.relative_to(RAIZ)}/")
    print("  esqueleto en su lugar: gateway.yaml sin «agente», pipeline/ con su contrato, sin agente.env, resultados/ vacío")
    r = subprocess.run(["docker", "rm", "-f", PG["contenedor"]], capture_output=True, text=True)
    (TALLER / "migrado").unlink(missing_ok=True)
    CHAT_ENV.unlink(missing_ok=True)
    print("  la base del gateway: borrada" + ("" if r.returncode == 0 else f" (docker: {r.stderr.strip()[-120:]})"))
    print("  python mundo/motores.py arrancar la vuelve a crear vacía; el primer arranque del gateway crea sus tablas (≈ 1 a 2 min)")
    for p in (REGISTRO, TALLER / "registro.sal", SALIDAS, TALLER / "servidor-versiones.jsonl", TALLER / "romper.json"):
        p.unlink(missing_ok=True)
    shutil.rmtree(TALLER / "respaldo", ignore_errors=True)
    print("  el registro de tool calls, su sal, el registro de salidas de la zona y el estado de romper.py: borrados")
    print("✓ listo para la ronda Construir solo: python verificar.py te dice qué objetivo sigue")
