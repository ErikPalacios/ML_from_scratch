"""Lo que comparten el mundo, verificar.py y romper.py. No es parte de tu pipeline.

El mundo es el despacho en miniatura de la estación 5, ya armado: el RAG del entrenamiento (el corpus del marketplace
con su ACL, el directorio, el golden set y el índice, en mundo/entrada/) corriendo en una zona sin salida a internet,
detrás de un gateway (LiteLLM 1.111.0, con su base en Postgres) y con tres motores propios (llama-server): chat-grande
(Qwen3 1.7B), chat-chico, el respaldo (Qwen3 0.6B), y el juez del examen (Qwen3 4B). Más lo del examen de la RAG 9:
las 68 calificaciones de personas y la corrida vigente, rag9. crear.py copia la entrada a almacen/ y a corridas/ y
construye el índice.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO_DIR = RAIZ / "mundo"
ENTRADA = MUNDO_DIR / "entrada"
ALMACEN = RAIZ / "almacen"
MUNDO = ALMACEN / "mundo.json"
MODELO = RAIZ / "modelo"
CATALOGO = MUNDO_DIR / "modelos.json"
CACHE = RAIZ / "cache"
INDICES = RAIZ / "indices"
ALIAS = INDICES / "alias.json"
TALLER = RAIZ / ".taller"
RESULTADOS = RAIZ / "resultados"        # lo que escribe pipeline/inventario.py (de la estación 5)
CONFIG = RAIZ / "config.yaml"           # el RAG (retrieval, prompt, citas, la API): viene dado
TOKENS = ALMACEN / "tokens.json"        # la llave de cada persona: lo que manda a la API en «Authorization: Bearer …»
RELOJ = "2026-11-23T22:00:00Z"
VIGENTE = "c11-e5-2026-11-22"           # el índice de la estación 5 del RAG
CALIFICACIONES = ALMACEN / "calificaciones.jsonl"   # 68 respuestas calificadas por dos personas: con ellas se calibra al juez
CORRIDAS = RAIZ / "corridas"            # los exámenes: una carpeta por corrida, VIGENTE e historial.jsonl
BASE = "rag9"                           # la corrida vigente al empezar: la base de la RAG 9 (Qwen3 0.6B directo, juez 4B directo)

# ---------------------------------------------------------------- el despacho: motores, gateway, API y la zona
MOTORES_ENV = RAIZ / "motores.env"      # cómo se sirven los dos motores (dado; romper.py lo puede tocar)
GATEWAY_ENV = RAIZ / "gateway.env"      # las variables del gateway (las escribes tú)
GATEWAY_YAML = RAIZ / "gateway.yaml"    # el gateway (lo escribes tú)
RAG_ENV = RAIZ / "rag.env"              # cómo se conecta tu RAG al gateway: lo escribe pipeline/claves.py
JUEZ_ENV = RAIZ / "juez.env"            # cómo se conecta el examen al juez (por el gateway): lo escribe pipeline/clave_juez.py
ZONA = MUNDO_DIR / "red" / "zona.sb"    # el perfil de sandbox-exec: todo permitido menos salir de 127.0.0.1
RED = MUNDO_DIR / "red"                 # sitecustomize.py: el registro de salidas de cada Python de la zona
SALIDAS = TALLER / "salidas.log"        # lo que anota ese registro: cada intento de Python de salir (y que se cortó)
GATEWAY_LOG = TALLER / "gateway.log"
API_LOG = TALLER / "api.log"
API_PID = TALLER / "api.pid"
LITELLM_VERSION = "1.111.0"             # la del despacho (la ficha: «LiteLLM saca varias versiones por semana: se fija»)
PG = {"contenedor": "dojo-despacho-pg", "imagen": "postgres:17-alpine", "puerto": 5434, "usuario": "litellm", "clave": "dojo-pg-3b9e", "base": "litellm"}
MOTORES = ("grande", "chico", "juez")
MODELO_DE = {"grande": "chat-grande", "chico": "chat-chico", "juez": "juez"}   # el nombre de cada motor en el gateway
# quién escucha en cada puerto del despacho (lo usan inventario y verificar)
PIEZAS = {8101: "motor grande", 8104: "motor chico", 8105: "motor del juez", 4000: "gateway", 9932: "API del RAG",
          PG["puerto"]: "Postgres del gateway"}


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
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


def vigente() -> str | None:
    return (leer_json(ALIAS, {}) or {}).get("c11", {}).get("actual")


def leer_env(p: Path) -> dict[str, str]:
    """motores.env, gateway.env, rag.env y juez.env: líneas CLAVE=valor (un # empieza un comentario)."""
    out = {}
    if not Path(p).exists():
        return out
    for linea in Path(p).read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def editar_env(clave: str, valor: str | None, p: Path) -> None:
    """Cambia (o agrega) una línea CLAVE=valor; con valor None, la quita."""
    lineas, hecho = (Path(p).read_text().splitlines() if Path(p).exists() else []), False
    out = []
    for l in lineas:
        if l.split("=", 1)[0].strip() == clave:
            hecho = True
            if valor is not None:
                out.append(f"{clave}={valor}")
            continue
        out.append(l)
    if not hecho and valor is not None:
        out.append(f"{clave}={valor}")
    Path(p).write_text("\n".join(out) + "\n")


def motores_env() -> dict[str, str]:
    return leer_env(MOTORES_ENV)


def puerto_motor(n: str) -> int:
    return int(motores_env()[f"{n.upper()}_PUERTO"])


# ---------------------------------------------------------------- la zona sin salida
def en_zona(cmd: list[str]) -> list[str]:
    """El comando, dentro de la zona: sandbox-exec con mundo/red/zona.sb. Lo que corre ahí (y sus hijos) no puede
    abrir ninguna conexión fuera de 127.0.0.1: ni resolver un nombre de internet ni conectarse a una IP pública.
    La pared es del sistema operativo: no importa en qué lenguaje esté escrito el proceso."""
    return ["sandbox-exec", "-f", str(ZONA), *cmd]


def entorno_zona(env: dict | None = None) -> dict:
    """Las variables de un proceso de la zona: el registro de salidas de Python (mundo/red/sitecustomize.py, que
    Python carga solo porque su carpeta va primero en PYTHONPATH) y dónde anota."""
    e = dict(os.environ if env is None else env)
    e["PYTHONPATH"] = str(RED) + (os.pathsep + e["PYTHONPATH"] if e.get("PYTHONPATH") else "")
    e["DOJO_SALIDAS"] = str(SALIDAS)
    e["DOJO_ZONA"] = "despacho"
    return e


def escucha(puerto: int, host: str = "127.0.0.1", timeout: float = 1) -> bool:
    """¿Alguien acepta conexiones en ese puerto?"""
    try:
        with socket.create_connection((host, puerto), timeout=timeout):
            return True
    except OSError:
        return False


# ---------------------------------------------------------------- HTTP: el gateway y los motores
def peticion(url: str, cuerpo: dict | None = None, clave: str | None = None, timeout: float = 120,
             metodo: str | None = None) -> tuple[int, object, dict]:
    """Una petición HTTP: (código, cuerpo JSON, encabezados en minúsculas). Un error HTTP no truena: es su código."""
    h = {"Content-Type": "application/json"}
    if clave:
        h["Authorization"] = f"Bearer {clave}"
    req = urllib.request.Request(url, json.dumps(cuerpo).encode() if cuerpo is not None else None, h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            datos = r.read()
            return r.status, (json.loads(datos) if datos.strip() else {}), {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        datos = e.read()
        try:
            cuerpo_e = json.loads(datos) if datos.strip() else {}
        except json.JSONDecodeError:
            cuerpo_e = {"texto": datos.decode(errors="replace")[:300]}
        return e.code, cuerpo_e, {k.lower(): v for k, v in e.headers.items()}


def gateway_url() -> str:
    return (leer_env(GATEWAY_ENV).get("GATEWAY_URL") or "http://127.0.0.1:4000").rstrip("/")


def maestra() -> str:
    return leer_env(GATEWAY_ENV).get("LITELLM_MASTER_KEY", "")


def gw(ruta: str, cuerpo: dict | None = None, clave: str | None = None, timeout: float = 120, metodo: str | None = None):
    return peticion(gateway_url() + ruta, cuerpo, clave, timeout, metodo)


def motor_vivo(n: str, timeout: float = 2) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto_motor(n)}/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def mensaje(d) -> str:
    """El texto de un error de LiteLLM o de llama-server ({"error": {"message": …}}), corto."""
    if isinstance(d, dict):
        e = d.get("error", d.get("detail", d))
        if isinstance(e, dict):
            return str(e.get("message") or e)[:300]
        return str(e)[:300]
    return str(d)[:300]


def sin_secretos(texto: str) -> str:
    """Para imprimir: tapa cualquier clave sk-… a partir del sexto carácter."""
    return re.sub(r"\b(sk-[A-Za-z0-9_-]{3})[A-Za-z0-9_-]+", r"\1…", texto)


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
