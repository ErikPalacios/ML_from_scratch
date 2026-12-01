"""Deja el kit como recién descomprimido, para la ronda Construir solo.

    python mundo/reiniciar.py

Borra la clave «juez» del gateway (si está arriba), para la API y el gateway, respalda tus archivos (gateway.yaml,
config.yaml, juez.env, pipeline/clave_juez.py, juez_despacho.py, guardas_red.py, reglas_despacho.py y corridas/) en
.respaldo/, pone el esqueleto en su lugar y deja corridas/ como al empezar: solo rag9, con su juicio original y
VIGENTE = rag9. También borra los veredictos guardados del juez (cache/juez/): la calibración se vuelve a medir. Los
motores, el almacén, el índice, la base del gateway y la clave «rag» (lo de la estación 5) quedan como estaban.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ESQ = RAIZ / "mundo" / "esqueleto"
sys.path.insert(0, str(RAIZ))
from mundo.comun import BASE, CORRIDAS, ENTRADA, JUEZ_ENV, SALIDAS, TALLER, gw, leer_json, maestra  # noqa: E402

if __name__ == "__main__":
    try:
        st, _, _ = gw("/key/delete", {"key_aliases": ["juez"]}, maestra(), timeout=20)
        print("  la clave «juez» del gateway: " + ("borrada" if st == 200 else f"no estaba ({st})"))
    except OSError:
        print("  el gateway no está arriba: la clave «juez» (si había) la rota python pipeline/clave_juez.py cuando la vuelvas a crear")
    for que in ("api", "gateway"):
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
    if JUEZ_ENV.exists():
        resp.mkdir(parents=True, exist_ok=True)
        shutil.move(JUEZ_ENV, resp / JUEZ_ENV.name)
    if CORRIDAS.exists():
        shutil.copytree(CORRIDAS, resp / "corridas", dirs_exist_ok=True)
        shutil.rmtree(CORRIDAS)
    if resp.exists():
        print(f"  tu versión anterior quedó respaldada en {resp.relative_to(RAIZ)}/")
    shutil.copytree(ENTRADA / f"corrida-{BASE}", CORRIDAS / BASE)
    (CORRIDAS / "VIGENTE").write_text(BASE + "\n")
    m = leer_json(CORRIDAS / BASE / "manifiesto.json")
    (CORRIDAS / "historial.jsonl").write_text(json.dumps({"fecha": m["fecha"], "vigente": BASE, "antes": None, "nota": m["origen"]}, ensure_ascii=False) + "\n")
    shutil.rmtree(RAIZ / "cache" / "juez", ignore_errors=True)
    print(f"  esqueleto en su lugar: gateway.yaml sin el juez, config.yaml sin excepción, pipeline/ con su contrato, sin juez.env · corridas/: solo {BASE} (VIGENTE)")
    SALIDAS.unlink(missing_ok=True)
    shutil.rmtree(TALLER / "respaldo", ignore_errors=True)
    (TALLER / "romper.json").unlink(missing_ok=True)
    print("  los veredictos guardados del juez, el registro de salidas de la zona y el estado de romper.py: borrados")
    print("  python mundo/gateway.py arrancar y python mundo/api.py arrancar los vuelven a levantar (el gateway, todavía sin juez)")
    print("✓ listo para la ronda Construir solo: python verificar.py te dice qué objetivo sigue")
