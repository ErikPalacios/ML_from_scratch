"""Lo que comparte el mundo (crear, procesos, ingesta, verificar y romper). No es parte de tu pipeline.

El mundo es el marketplace del 25 de noviembre a las 9:00, con el asistente ya en operación: el índice nuevo de la estación
11 empató con el de antes en el examen y pesaba el doble, así que el equipo regresó a multilingual-e5-small. Detrás del
alias c11 hay un índice que la ingesta rehace cuando una fuente cambia, y un carril que aplica las revocaciones aparte.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "mundo" / "entrada"
ALMACEN = RAIZ / "almacen"
MUNDO = ALMACEN / "mundo.json"
MODELO = RAIZ / "modelo"
CATALOGO = RAIZ / "mundo" / "modelos.json"
CACHE = RAIZ / "cache"
INDICES = RAIZ / "indices"
ALIAS = INDICES / "alias.json"
TALLER = RAIZ / ".taller"
CONFIG = RAIZ / "config.yaml"
RELOJ = "2026-11-25T15:00:00Z"
COLA = ALMACEN / "eventos.jsonl"  # los avisos de cambios de permisos, en orden
CAMBIOS = ALMACEN / "cambios"     # los cambios de documentos: una bitácora por fuente
CONECTORES = ALMACEN / "conectores.json"   # con qué llave entra la ingesta a cada fuente, y cuándo vence
CANARIOS = ENTRADA / "canarios.json"       # los documentos y las cuentas de la sonda
VIGILANCIA = RAIZ / "vigilancia"  # lo que miden tu sonda y tu fidelidad, y lo que midió el simulacro
OBS = RAIZ / "observabilidad"     # prometheus.yml (dado) y tus reglas.yml y pruebas.yml
FUENTES = ("wiki", "jira", "drive", "politicas")
PUERTO_PROMETHEUS, PUERTO_BUZON = 9935, 9936


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except FileNotFoundError:
        return defecto


def leer_jsonl(p: Path) -> list[dict]:
    try:
        return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
    except FileNotFoundError:
        return []


def escribir_json(p: Path, d) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, p)


def escribir_jsonl(p: Path, filas: list[dict]) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(f, ensure_ascii=False, sort_keys=True) + "\n" for f in filas))


def sha256_archivo(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def hora(iso_: str) -> str:
    """La fecha y hora en Ciudad de México (UTC-6): 22 nov 11:00."""
    d = datetime.fromisoformat(iso_.replace("Z", "+00:00")) - timedelta(hours=6)
    return f"{d.day} nov {d.hour}:{d:%M}"


def catalogo() -> dict:
    return json.loads(CATALOGO.read_text())


def modelos_faltantes() -> list[str]:
    """Los archivos de modelo que no están o cuyo sha256 no es el del catálogo (vacío = todo en su lugar).
    El sha256 de cada archivo se guarda junto a él (.sha256) con su tamaño y fecha: así no se vuelve a calcular cada vez."""
    malos = []
    for clave, m in catalogo().items():
        for nombre, a in m["archivos"].items():
            p = MODELO / clave / nombre
            if not p.exists() or p.stat().st_size != a["bytes"]:
                malos.append(f"modelo/{clave}/{nombre}")
                continue
            marca = p.with_name(nombre + ".sha256")
            firma = f"{p.stat().st_size} {p.stat().st_mtime_ns}"
            guardado = marca.read_text().split("\n") if marca.exists() else []
            if guardado[:1] != [firma]:
                guardado = [firma, sha256_archivo(p)]
                marca.write_text("\n".join(guardado))
            if guardado[1] != a["sha256"]:
                malos.append(f"modelo/{clave}/{nombre}")
    return malos


def alias() -> dict:
    return leer_json(ALIAS, {})


def vigente() -> str | None:
    return alias().get("c11", {}).get("actual")


# ---------------------------------------------------------------- los servidores
ENV = RAIZ / "servidor.env"          # cómo se sirve el LLM: lo leen servir.sh (con source), pipeline/llm.py y verificar.py
TOKENS = ALMACEN / "tokens.json"     # la llave de cada persona: lo que manda en «Authorization: Bearer …»


def leer_env(p: Path = ENV) -> dict[str, str]:
    """servidor.env: líneas CLAVE=valor (el mismo archivo lo lee servir.sh con `source`)."""
    out = {}
    if not p.exists():
        return out
    for linea in p.read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def version_llama() -> tuple[tuple[int, ...], str]:
    """(versión, línea completa) de `llama-server --version`: «version: 1.1.0 (build 12774, commit 171527522)»."""
    import shutil
    import subprocess

    exe = shutil.which("llama-server")
    if not exe:
        return (), ""
    r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30)
    linea = next((l for l in (r.stdout + r.stderr).splitlines() if l.startswith("version:")), "")
    try:
        v = tuple(int(x) for x in linea.split()[1].split("."))
    except (IndexError, ValueError):
        v = ()
    return v, linea.removeprefix("version: ")


def promtool(*args: str):
    """Corre promtool dentro de observabilidad/ (viene con Prometheus: brew install prometheus)."""
    import shutil
    import subprocess

    exe = shutil.which("promtool")
    if not exe:
        raise SystemExit("✗ falta promtool: brew install prometheus")
    return subprocess.run([exe, *args], cwd=OBS, capture_output=True, text=True, timeout=60)


def ahora_utc() -> str:
    from datetime import timezone

    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")
