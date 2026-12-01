"""Rutas, puertos y utilidades que comparten el mundo, verificar.py y romper.py. No es parte de lo que escribes."""
from __future__ import annotations

import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
TALLER = RAIZ / ".taller"
OBS = RAIZ / "observabilidad"
SECRETOS = OBS / "secretos"
RESULTADOS = RAIZ / "resultados"
MODELO = RAIZ / "modelo"
MOTORES_ENV = RAIZ / "motores.env"
GATEWAY_ENV = RAIZ / "gateway.env"
GATEWAY_YAML = RAIZ / "gateway.yaml"
GPU_ENV = RAIZ / "gpu.env"
COMPOSE = RAIZ / "compose.yaml"
PROYECTO = "dojo-observabilidad"            # el nombre del proyecto de docker compose (la máquina de gestión)
LITELLM_VERSION = "1.111.0"
VLLM_VERSION = "0.34.0"
IMAGENES = {"prometheus": "prom/prometheus:v3.16.0", "alertmanager": "prom/alertmanager:v0.35.1",
            "blackbox": "prom/blackbox-exporter:v0.29.1", "postgres": "postgres:17-alpine"}

# El despacho en miniatura. Las réplicas son el vLLM del dojo (simulado: imita vLLM 0.34.0 en una L40S); chat-chico es
# llama-server de verdad con Qwen3 0.6B. Todo escucha en 127.0.0.1; la máquina de gestión (Docker) llega por
# host.docker.internal, como Prometheus llegaría por la red desde su propia máquina.
REPLICAS = {"r1": 8201, "r2": 8202, "r3": 8203}
CHICO = 8104
GATEWAY = 4000
BUZON = 9975
SERVICIO = 9976
PROM = 9972
AM = 9973
BLACKBOX = 9974
PG = {"contenedor": f"{PROYECTO}-postgres-1", "puerto": 5436, "usuario": "litellm", "base": "litellm"}
LATIDO_MAX_S = 180                          # sin latido en 3 min, el buzón avisa: «Prometheus o Alertmanager no están»


# ---------------------------------------------------------------- archivos
def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def escribir_json(p: Path, d) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, p)


def leer_env(p: Path) -> dict[str, str]:
    """Archivos .env: líneas CLAVE=valor; lo que va después de # es comentario."""
    out = {}
    if not Path(p).exists():
        return out
    for linea in Path(p).read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def editar_env(clave: str, valor: str, p: Path) -> None:
    lineas, hecho = p.read_text().splitlines(), False
    for i, l in enumerate(lineas):
        if l.split("=", 1)[0].strip() == clave:
            lineas[i], hecho = f"{clave}={valor}", True
    if not hecho:
        lineas.append(f"{clave}={valor}")
    p.write_text("\n".join(lineas) + "\n")


def claves() -> dict[str, str]:
    """Las claves virtuales del gateway que creó mundo/claves.py: open-webui, prometheus y sonda."""
    return leer_json(TALLER / "claves.json", {})


def maestra() -> str:
    return leer_env(GATEWAY_ENV).get("LITELLM_MASTER_KEY", "")


# ---------------------------------------------------------------- http
def http(url: str, cuerpo: dict | None = None, clave: str | None = None, timeout: float = 10, metodo: str | None = None,
         seguir: bool = True) -> tuple[int, str, dict]:
    """(estado, texto, cabeceras). Nunca lanza por un 4xx/5xx; un puerto cerrado da estado 0."""
    h = {"Content-Type": "application/json"} if cuerpo is not None else {}
    if clave:
        h["Authorization"] = f"Bearer {clave}"
    req = urllib.request.Request(url, json.dumps(cuerpo).encode() if cuerpo is not None else None, h, method=metodo)
    opener = urllib.request.build_opener() if seguir else urllib.request.build_opener(_SinRedireccion)
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, r.read().decode(errors="replace"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace"), dict(e.headers or {})
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        return 0, str(getattr(e, "reason", e)), {}


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # noqa: D401 — devolver None deja el 307 como respuesta
        return None


def http_json(url: str, cuerpo: dict | None = None, clave: str | None = None, timeout: float = 10, metodo: str | None = None):
    st, txt, _ = http(url, cuerpo, clave, timeout, metodo)
    try:
        return st, json.loads(txt) if txt.strip() else {}
    except json.JSONDecodeError:
        return st, {"texto": txt[:300]}


def vivo(puerto: int, ruta: str = "/health") -> bool:
    return http(f"http://127.0.0.1:{puerto}{ruta}", timeout=2)[0] == 200


# ---------------------------------------------------------------- Prometheus y Alertmanager (la máquina de gestión)
def prom(query: str, timeout: float = 10) -> list[dict]:
    """El resultado de una consulta instantánea de PromQL: [{metric: {...}, value: [t, "v"]}]. [] si no hay nada."""
    st, d = http_json(f"http://127.0.0.1:{PROM}/api/v1/query?query={urllib.parse.quote(query)}", timeout=timeout)
    if st != 200 or d.get("status") != "success":
        raise OSError(f"Prometheus no contesta la consulta ({st}): {d.get('error') or d}")
    return d["data"]["result"]


def prom_valor(query: str) -> float | None:
    r = prom(query)
    return float(r[0]["value"][1]) if r else None


def objetivos() -> list[dict]:
    st, d = http_json(f"http://127.0.0.1:{PROM}/api/v1/targets?state=active")
    if st != 200:
        raise OSError(f"Prometheus no contesta /api/v1/targets ({st})")
    return d["data"]["activeTargets"]


def reglas_cargadas() -> list[dict]:
    st, d = http_json(f"http://127.0.0.1:{PROM}/api/v1/rules?type=alert")
    if st != 200:
        raise OSError(f"Prometheus no contesta /api/v1/rules ({st})")
    return [r for g in d["data"]["groups"] for r in g["rules"]]


def alertas_am() -> list[dict]:
    st, d = http_json(f"http://127.0.0.1:{AM}/api/v2/alerts")
    if st != 200:
        raise OSError(f"Alertmanager no contesta ({st})")
    return d


def buzon() -> dict:
    st, d = http_json(f"http://127.0.0.1:{BUZON}/estado", timeout=3)
    if st != 200:
        raise OSError(f"el buzón no contesta en 127.0.0.1:{BUZON} ({st}): python mundo/despacho.py arrancar")
    return d


# ---------------------------------------------------------------- Docker
def docker_env() -> dict:
    """Docker en esta Mac: un DOCKER_CONFIG sin credsStore (con el llavero de macOS, `docker pull` se queda colgado
    esperando un permiso que nadie ve). Es el mismo arreglo de la estación 12 del tronco."""
    cfg = RAIZ / ".docker"
    if not (cfg / "config.json").exists():
        cfg.mkdir(exist_ok=True)
        (cfg / "config.json").write_text("{}\n")
        plugins = Path("/Applications/Docker.app/Contents/Resources/cli-plugins")
        if plugins.is_dir() and not (cfg / "cli-plugins").exists():
            (cfg / "cli-plugins").symlink_to(plugins, target_is_directory=True)
    return {**os.environ, "DOCKER_CONFIG": str(cfg)}


def docker(*args: str, timeout: float = 600) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", *args], cwd=RAIZ, capture_output=True, text=True, timeout=timeout, env=docker_env())


def compose(*args: str, timeout: float = 600) -> subprocess.CompletedProcess:
    return docker("compose", "-f", str(COMPOSE), "-p", PROYECTO, *args, timeout=timeout)


def promtool(*args: str, timeout: float = 120) -> subprocess.CompletedProcess:
    """promtool de la imagen de Prometheus 3.16.0, en un contenedor desechable: corre aunque Prometheus esté caído.
    observabilidad/ se ve en /o y mundo/ en /m."""
    return docker("run", "--rm", "--entrypoint", "promtool", "-v", f"{OBS}:/o:ro", "-v", f"{MUNDO}:/m:ro", "-w", "/o",
                  IMAGENES["prometheus"], *args, timeout=timeout)


def docker_vivo() -> bool:
    try:
        return docker("info", "--format", "{{.ServerVersion}}", timeout=20).returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


# ---------------------------------------------------------------- vLLM
def metricas(puerto: int, timeout: float = 5) -> dict[str, float]:
    """GET /metrics de un motor: {«vllm:num_requests_waiting»: 0.0, …}, sumando etiquetas (sin los _bucket)."""
    st, texto, _ = http(f"http://127.0.0.1:{puerto}/metrics", timeout=timeout)
    if st != 200:
        raise OSError(f"127.0.0.1:{puerto}/metrics contesta {st}")
    out: dict[str, float] = {}
    for linea in texto.splitlines():
        m = re.match(r"^([a-z_:]+[\w:]*)(?:\{[^}]*\})?\s+([-\d.eE+]+|NaN)$", linea)
        if m and "_bucket" not in m.group(1):
            out[m.group(1)] = out.get(m.group(1), 0.0) + float(m.group(2))
    return out


def info_cache(puerto: int) -> dict[str, str]:
    """Las etiquetas de vllm:cache_config_info: num_gpu_blocks, block_size… (lo que la réplica reservó al arrancar)."""
    st, texto, _ = http(f"http://127.0.0.1:{puerto}/metrics", timeout=5)
    for linea in texto.splitlines() if st == 200 else []:
        if linea.startswith("vllm:cache_config_info{"):
            return dict(re.findall(r'(\w+)="([^"]*)"', linea))
    return {}
