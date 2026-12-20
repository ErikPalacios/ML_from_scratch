"""Lo que comparten el mundo, pipeline/, verificar.py y romper.py. No es parte de lo que escribes.

El mundo es el despacho en miniatura de «Tu RAG, al despacho», ahora con un agente: dos copias del mismo modelo
(llama-server con Qwen3 4B, dentro de la zona), el gateway (LiteLLM 1.111.0, con su base en un Postgres de Docker),
60 expedientes ficticios con su ACL, el directorio de personas y grupos, y un emisor de tokens de juguete con los
mismos datos que manda Entra ID.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO_DIR = RAIZ / "mundo"
DATOS = MUNDO_DIR / "datos"
EXPEDIENTES = DATOS / "expedientes.json"
DIRECTORIO = DATOS / "directorio.json"
TAREAS = RAIZ / "examen" / "tareas.json"
MODELO = RAIZ / "modelo"
CATALOGO = MUNDO_DIR / "modelos.json"
TALLER = RAIZ / ".taller"
RESULTADOS = RAIZ / "resultados"
REGISTRO = TALLER / "registro.jsonl"     # el registro de tool calls (lo escribe tu pipeline/registro.py)

MOTORES_ENV = RAIZ / "motores.env"       # las dos copias: dado
GATEWAY_ENV = RAIZ / "gateway.env"       # las variables del gateway: dado (la maestra, la base, la clave de los motores)
GATEWAY_YAML = RAIZ / "gateway.yaml"     # el gateway del despacho: chat-grande ya está; agente lo agregas tú (paso 4)
AGENTE_ENV = RAIZ / "agente.env"         # cómo se conecta el agente: lo escribe pipeline/claves.py
CHAT_ENV = TALLER / "chat.env"           # la clave del chat de Ana (la crea mundo/gateway.py preparar): no es del agente
ZONA = MUNDO_DIR / "red" / "zona.sb"
RED = MUNDO_DIR / "red"
SALIDAS = TALLER / "salidas.log"
GATEWAY_LOG = TALLER / "gateway.log"
LITELLM_VERSION = "1.111.0"
MCP_VERSION = "2.3.0"
PG = {"contenedor": "dojo-agente-pg", "imagen": "postgres:17-alpine", "puerto": 5435, "usuario": "litellm",
      "clave": "dojo-pg-7c1d", "base": "litellm"}
COPIAS = ("copia1", "copia2")
PUERTO_MCP = 9951
PUERTO_GUION = 9952
PIEZAS = {8111: "copia 1 del modelo", 8112: "copia 2 del modelo", 4000: "gateway", PUERTO_MCP: "servidor MCP de expedientes",
          PG["puerto"]: "Postgres del gateway"}


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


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


def catalogo() -> dict:
    return json.loads(CATALOGO.read_text())


def modelos_faltantes() -> list[str]:
    """Los archivos de modelo que no están o cuyo sha256 no es el del catálogo (vacío = todo en su lugar)."""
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


def leer_env(p: Path) -> dict[str, str]:
    """Archivos .env: líneas CLAVE=valor (un # empieza un comentario)."""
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
    lineas, hecho, out = (Path(p).read_text().splitlines() if Path(p).exists() else []), False, []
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
    """El comando, dentro de la zona: sandbox-exec con mundo/red/zona.sb (nada sale de 127.0.0.1)."""
    return ["sandbox-exec", "-f", str(ZONA), *cmd]


def entorno_zona(env: dict | None = None) -> dict:
    e = dict(os.environ if env is None else env)
    e["PYTHONPATH"] = str(RED) + (os.pathsep + e["PYTHONPATH"] if e.get("PYTHONPATH") else "")
    e["DOJO_SALIDAS"] = str(SALIDAS)
    e["DOJO_ZONA"] = "despacho"
    return e


def escucha(puerto: int, host: str = "127.0.0.1", timeout: float = 1) -> bool:
    try:
        with socket.create_connection((host, puerto), timeout=timeout):
            return True
    except OSError:
        return False


# ---------------------------------------------------------------- HTTP: el gateway y los motores
def peticion(url: str, cuerpo: dict | None = None, clave: str | None = None, timeout: float = 120,
             metodo: str | None = None, encabezados: dict | None = None) -> tuple[int, object, dict]:
    """Una petición HTTP: (código, cuerpo JSON, encabezados en minúsculas). Un error HTTP no truena: es su código."""
    h = {"Content-Type": "application/json", **(encabezados or {})}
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


def gw(ruta: str, cuerpo: dict | None = None, clave: str | None = None, timeout: float = 120, metodo: str | None = None,
       encabezados: dict | None = None):
    return peticion(gateway_url() + ruta, cuerpo, clave, timeout, metodo, encabezados)


def motor_vivo(n: str, timeout: float = 2) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto_motor(n)}/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def mensaje(d) -> str:
    if isinstance(d, dict):
        e = d.get("error", d.get("detail", d))
        if isinstance(e, dict):
            return str(e.get("message") or e)[:300]
        return str(e)[:300]
    return str(d)[:300]


def sin_secretos(texto: str) -> str:
    """Para imprimir: tapa cualquier clave sk-… a partir del sexto carácter."""
    return re.sub(r"\b(sk-[A-Za-z0-9_-]{3})[A-Za-z0-9_-]+", r"\1…", texto)


def version_llama() -> str:
    import shutil
    import subprocess

    exe = shutil.which("llama-server")
    if not exe:
        return ""
    r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30)
    return next((l for l in (r.stdout + r.stderr).splitlines() if l.startswith("version:")), "").removeprefix("version: ")


# ---------------------------------------------------------------- los datos del despacho
def expedientes() -> dict[str, dict]:
    return {e["id"]: e for e in json.loads(EXPEDIENTES.read_text())["expedientes"]}


def directorio() -> dict:
    return json.loads(DIRECTORIO.read_text())


def persona(usuario: str) -> dict:
    return next(p for p in directorio()["personas"] if p["usuario"] == usuario)


def tareas() -> list[dict]:
    return json.loads(TAREAS.read_text())["tareas"]
