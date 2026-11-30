"""Rutas y utilidades que comparten el mundo, verificar.py y romper.py. No es parte de tu pipeline."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
TALLER = RAIZ / ".taller"
RESULTADOS = RAIZ / "resultados"
GATEWAY_ENV = RAIZ / "gateway.env"
CUOTA_ENV = RAIZ / "cuota.env"
WEBUI_ENV = RAIZ / "webui.env"
CONFIG = RAIZ / "config.yaml"
CLAVES = RAIZ / "claves.local.json"      # las claves virtuales que crea pipeline/claves.py (no se suben a ningún lado)
LITELLM_VERSION = "1.111.0"              # la del despacho (ficha: «LiteLLM saca varias versiones por semana: se fija»)
VLLM_CLAVE = "dojo-vllm-5c1e9a"
ENCABEZADO_PERSONA = "X-OpenWebUI-User-Id"  # donde Open WebUI manda el Id de cada persona (ENABLE_FORWARD_USER_INFO_HEADERS)          # la clave de los motores del dojo (la de la estación 3)
PG = {"contenedor": "dojo-gateway-pg", "imagen": "postgres:17-alpine", "puerto": 5433, "usuario": "litellm", "clave": "dojo-pg-7f3a", "base": "litellm"}

# Los motores del dojo: lo que en el despacho son las 3 L40S (chat-grande) y el modelo chico de respaldo.
MOTORES = {
    "copia-1": {"puerto": 8101, "modelo": "Qwen/Qwen3-32B-AWQ", "nombre": "qwen3-32b", "gpu": "l40s"},
    "copia-2": {"puerto": 8102, "modelo": "Qwen/Qwen3-32B-AWQ", "nombre": "qwen3-32b", "gpu": "l40s"},
    "copia-3": {"puerto": 8103, "modelo": "Qwen/Qwen3-32B-AWQ", "nombre": "qwen3-32b", "gpu": "l40s"},
    "chico": {"puerto": 8104, "modelo": "Qwen/Qwen3-8B-AWQ", "nombre": "qwen3-8b", "gpu": "l4"},
}


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def escribir_json(p: Path, d) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, p)


def leer_env(p: Path = GATEWAY_ENV) -> dict[str, str]:
    """gateway.env, cuota.env y webui.env: líneas CLAVE=valor."""
    out = {}
    if not p.exists():
        return out
    for linea in p.read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def editar_env(clave: str, valor: str, p: Path) -> None:
    lineas, hecho = (p.read_text().splitlines() if p.exists() else []), False
    for i, l in enumerate(lineas):
        if l.split("=", 1)[0].strip() == clave:
            lineas[i], hecho = f"{clave}={valor}", True
    if not hecho:
        lineas.append(f"{clave}={valor}")
    p.write_text("\n".join(lineas) + "\n")


def gateway_url() -> str:
    return (leer_env().get("GATEWAY_URL") or "http://127.0.0.1:4000").rstrip("/")


def maestra() -> str:
    return leer_env().get("LITELLM_MASTER_KEY", "")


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


def gw(ruta: str, cuerpo: dict | None = None, clave: str | None = None, timeout: float = 120, metodo: str | None = None,
       persona: str | None = None):
    """Una petición al gateway (GATEWAY_URL de gateway.env). Con persona, como Open WebUI: su Id en X-OpenWebUI-User-Id."""
    return peticion(gateway_url() + ruta, cuerpo, clave, timeout, metodo, {ENCABEZADO_PERSONA: persona} if persona else None)


def motor_vivo(nombre: str, timeout: float = 2) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{MOTORES[nombre]['puerto']}/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def mensaje(d) -> str:
    """El texto de un error de LiteLLM ({"error": {"message": …}}), corto."""
    if isinstance(d, dict):
        e = d.get("error", d.get("detail", d))
        if isinstance(e, dict):
            return str(e.get("message") or e)[:300]
        return str(e)[:300]
    return str(d)[:300]


def sin_secretos(texto: str) -> str:
    """Para imprimir: tapa cualquier clave sk-… a partir del sexto carácter."""
    return re.sub(r"\b(sk-[A-Za-z0-9_-]{3})[A-Za-z0-9_-]+", r"\1…", texto)
