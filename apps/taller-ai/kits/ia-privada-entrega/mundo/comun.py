"""Rutas, puertos y utilidades que comparten el mundo, verificar.py y romper.py. No es parte de lo que escribes.

El mundo son dos máquinas:
- La fábrica: tu Mac, con internet. Ahí se baja todo (imágenes y pesos), se arma el paquete y se firma.
- El servidor del despacho: un Docker vacío que nunca vio internet. En el dojo es Docker dentro de Docker
  (docker:29-dind) en una red interna de Docker sin salida; tu Mac le habla por un puente que solo lleva la API de
  Docker y los puertos de la pila. Su carpeta de trabajo es servidor/ (la ves en tu Mac y él la ve en la misma ruta).
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
TALLER = RAIZ / ".taller"
RESULTADOS = RAIZ / "resultados"
MODELO = RAIZ / "modelo"                     # los pesos que bajó mundo/modelos.py (la fábrica)
CATALOGO = MUNDO / "modelos.json"
PILA = RAIZ / "pila"                         # la pila del despacho tal como la escribes: compose, gateway, Prometheus
IMAGENES_YAML = PILA / "imagenes.yaml"       # qué imágenes lleva la pila, por etiqueta, y para qué plataforma
RAG = RAIZ / "rag"                           # tu RAG de la estación 5, con su Dockerfile

# ---- la fábrica
FABRICA = RAIZ / "fabrica"
LLAVES = FABRICA / "llaves"                  # la llave privada del integrador: nunca sale de la fábrica
LLAVE_PRIVADA = LLAVES / "integrador.key"
LLAVE_PUBLICA = LLAVES / "integrador.pub"
CACHE_IMAGENES = FABRICA / "cache"           # cada imagen bajada una vez, por su digest (sha256-….tar)
PAQUETES = FABRICA / "paquetes"              # lo que sale de la fábrica: paquetes/despacho-v1/, …

# ---- el servidor del despacho
SERVIDOR = RAIZ / "servidor"                 # su disco (montado en el dind en la misma ruta)
CONFIANZA = SERVIDOR / "confianza"           # las llaves públicas en las que confía: se instalaron el día 1, en persona
USB = SERVIDOR / "usb"                       # lo que llega en el disco USB
VERSIONES = SERVIDOR / "versiones"           # cada versión instalada: versiones/v1/, versiones/v2/, …
SECRETOS = SERVIDOR / "secretos"             # se crean en el servidor la primera vez; nunca viajan en un paquete
ESTADO = SERVIDOR / "estado.json"            # {"actual": "v2", "anterior": "v1", "historial": [...]}
PROYECTO = "despacho"                        # el proyecto de docker compose en el servidor

RED_LAN = "dojo-entrega-lan"                 # la red del servidor: interna (Docker no le da salida)
DIND = "dojo-entrega-servidor"               # el contenedor del servidor (docker:29-dind)
PUENTE = "dojo-entrega-puente"               # socat: tu Mac → la API de Docker y los puertos de la pila del servidor
VOLUMEN = "dojo-entrega-docker"              # el disco de Docker del servidor (sus imágenes y volúmenes)
IMG_DIND = "docker:29-dind"
IMG_PUENTE = "alpine/socat:1.8.0.3"
IMG_SKOPEO = "quay.io/skopeo/stable:v1.25.1"
# tu Mac → el servidor: puerto en tu Mac (127.0.0.1) → puerto en el servidor
PUERTOS = {"docker": (23750, 2375), "gateway": (24000, 4000), "rag": (29932, 9932), "prometheus": (29090, 9090),
           "alertmanager": (29093, 9093)}
# En tu Mac, el servidor es el dind y se le habla por el puente. En una máquina Linux (la de la GPU, o WSL2), el
# servidor es esa misma máquina: su Docker de siempre y los puertos de la pila tal cual (4000, 9932, 9090, 9093).
EN_EL_SERVIDOR = sys.platform != "darwin" or os.environ.get("DOJO_SERVIDOR") == "local"
DOCKER_SERVIDOR = None if EN_EL_SERVIDOR else f"tcp://127.0.0.1:{PUERTOS['docker'][0]}"
PLATAFORMA = "linux/arm64"                   # la de tu Mac (y la del dind); el despacho es linux/amd64

LITELLM_VERSION = "1.111.0"
VLLM_VERSION = "0.34.0"
PERSONA = "ana.ruiz@marketplace.test"        # quien pregunta en las pruebas (su llave sale fija de su correo)
PREGUNTA = "¿En qué horario atiende soporte por teléfono?"   # G-001 del golden set: su fuente es wiki:1001


# ---------------------------------------------------------------- archivos
def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except (FileNotFoundError, json.JSONDecodeError, NotADirectoryError):
        return defecto


def escribir_json(p: Path, d) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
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


def sha256_archivo(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def enlazar_o_copiar(origen: Path, destino: Path) -> str:
    """Pone origen en destino sin gastar disco si se puede: un enlace duro (el mismo archivo con dos nombres) si están
    en el mismo disco; si no, una copia. Devuelve «enlace» o «copia». En el despacho, el USB y el servidor son discos
    distintos y siempre es copia; en el dojo, todo vive en tu Mac y un enlace ahorra GB.
    Ojo con los enlaces: escribir DENTRO de uno cambia los dos nombres. Para cambiar un archivo enlazado se escribe uno
    nuevo y se reemplaza (os.replace), nunca se edita en su lugar."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.unlink(missing_ok=True)
    try:
        os.link(origen, destino)
        return "enlace"
    except OSError:
        import shutil

        shutil.copy2(origen, destino)
        return "copia"


def catalogo() -> dict:
    return json.loads(CATALOGO.read_text())


def modelos_faltantes() -> list[str]:
    """Los archivos de modelo que no están o cuyo sha256 no es el del catálogo (vacío = todo en su lugar). El sha256 de
    cada archivo se guarda en .taller/sha256/ con su tamaño y fecha, para no volver a calcularlo cada vez (y sin
    escribir junto al modelo: los archivos se enlazan a paquetes y al servidor)."""
    malos = []
    marcas = TALLER / "sha256"
    for clave, m in catalogo().items():
        for nombre, a in m["archivos"].items():
            p = MODELO / clave / nombre
            if not p.exists() or p.stat().st_size != a["bytes"]:
                malos.append(f"modelo/{clave}/{nombre}")
                continue
            marca = marcas / f"{clave}--{nombre}"
            firma = f"{p.stat().st_size} {p.stat().st_mtime_ns} {p.stat().st_ino}"
            guardado = marca.read_text().split("\n") if marca.exists() else []
            if guardado[:1] != [firma]:
                guardado = [firma, sha256_archivo(p)]
                marcas.mkdir(parents=True, exist_ok=True)
                marca.write_text("\n".join(guardado))
            if guardado[1] != a["sha256"]:
                malos.append(f"modelo/{clave}/{nombre}")
    return malos


# ---------------------------------------------------------------- http
def http(url: str, cuerpo: dict | None = None, clave: str | None = None, timeout: float = 10, metodo: str | None = None,
         cabeceras: dict | None = None) -> tuple[int, str, dict]:
    """(estado, texto, cabeceras). Nunca lanza por un 4xx/5xx; un puerto cerrado da estado 0."""
    h = {"Content-Type": "application/json"} if cuerpo is not None else {}
    if clave:
        h["Authorization"] = f"Bearer {clave}"
    h.update(cabeceras or {})
    req = urllib.request.Request(url, json.dumps(cuerpo).encode() if cuerpo is not None else None, h, method=metodo)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode(errors="replace"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace"), dict(e.headers or {})
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        return 0, str(getattr(e, "reason", e)), {}


def http_json(url: str, cuerpo: dict | None = None, clave: str | None = None, timeout: float = 10, metodo: str | None = None):
    st, txt, _ = http(url, cuerpo, clave, timeout, metodo)
    try:
        return st, json.loads(txt) if txt.strip() else {}
    except json.JSONDecodeError:
        return st, {"texto": txt[:300]}


def url(pieza: str) -> str:
    """La dirección, desde tu Mac, de una pieza de la pila del servidor: url("gateway") → http://127.0.0.1:24000."""
    return f"http://127.0.0.1:{PUERTOS[pieza][1 if EN_EL_SERVIDOR else 0]}"


def llave_persona(correo: str = PERSONA) -> str:
    """La llave con la que una persona le pregunta a la API del RAG (en C11 la da el SSO; aquí sale de su correo)."""
    return "dojo-" + hashlib.sha256(correo.encode()).hexdigest()[:16]


def preguntar_rag(pregunta: str = PREGUNTA, correo: str = PERSONA, timeout: float = 180) -> dict:
    """Le pregunta a la API del RAG del servidor (POST /v1/ask, SSE) y devuelve el evento fin (o error) como dict, más
    «segundos». Si no contesta: {"error": "…"}."""
    import time

    t0 = time.time()
    st, txt, _ = http(f"{url('rag')}/v1/ask", {"pregunta": pregunta}, llave_persona(correo), timeout=timeout,
                      cabeceras={"Cache-Control": "no-cache"})
    if st != 200:
        return {"error": f"la API del RAG contesta {st}: {txt[:200]}", "segundos": round(time.time() - t0, 1)}
    for bloque in txt.split("\n\n"):
        lineas = dict(l.split(": ", 1) for l in bloque.splitlines() if ": " in l)
        if lineas.get("event") in ("fin", "error"):
            d = json.loads(lineas.get("data", "{}"))
            d["evento"] = lineas["event"]
            d["segundos"] = round(time.time() - t0, 1)
            return d
    return {"error": "la respuesta no trae ni fin ni error", "segundos": round(time.time() - t0, 1)}


# ---------------------------------------------------------------- Docker: la fábrica y el servidor
def _config_docker() -> Path:
    """Un DOCKER_CONFIG sin credsStore: con el llavero de macOS, `docker pull` se queda colgado esperando un permiso
    que nadie ve (el mismo arreglo de la estación 7). Trae los plugins de Docker Desktop (compose, buildx)."""
    cfg = RAIZ / ".docker"
    if not (cfg / "config.json").exists():
        cfg.mkdir(exist_ok=True)
        (cfg / "config.json").write_text("{}\n")
    plugins = Path("/Applications/Docker.app/Contents/Resources/cli-plugins")
    if plugins.is_dir() and not (cfg / "cli-plugins").exists():
        (cfg / "cli-plugins").symlink_to(plugins, target_is_directory=True)
    return cfg


def entorno_fabrica() -> dict:
    """Las variables para hablarle al Docker de tu Mac (la fábrica)."""
    e = {**os.environ, "DOCKER_CONFIG": str(_config_docker())}
    e.pop("DOCKER_HOST", None)
    e.pop("DOCKER_CONTEXT", None)
    return e


def entorno_servidor() -> dict:
    """Las variables para hablarle al Docker del servidor del despacho (por el puente; en la máquina Linux, el suyo)."""
    return {**entorno_fabrica(), **({"DOCKER_HOST": DOCKER_SERVIDOR} if DOCKER_SERVIDOR else {})}


def fabrica(*args: str, timeout: float = 1800, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """docker … en la fábrica (tu Mac, con internet)."""
    return subprocess.run(["docker", *args], cwd=cwd or RAIZ, capture_output=True, text=True, timeout=timeout,
                          env=entorno_fabrica())


def servidor(*args: str, timeout: float = 900, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """docker … en el servidor del despacho (sin internet). Ej.: servidor("images")."""
    return subprocess.run(["docker", *args], cwd=cwd or RAIZ, capture_output=True, text=True, timeout=timeout,
                          env=entorno_servidor())


def skopeo(*args: str, montar: dict[Path, str] | None = None, timeout: float = 1800) -> subprocess.CompletedProcess:
    """skopeo 1.25.1 en un contenedor de la fábrica. montar = {carpeta de tu Mac: ruta adentro}."""
    vols = [x for p, dentro in (montar or {}).items() for x in ("-v", f"{p}:{dentro}")]
    return fabrica("run", "--rm", *vols, IMG_SKOPEO, *args, timeout=timeout)


def ultima(r: subprocess.CompletedProcess) -> str:
    return ((r.stdout + r.stderr).strip().splitlines() or ["(sin salida)"])[-1]


def docker_vivo() -> bool:
    try:
        return fabrica("info", "--format", "{{.ServerVersion}}", timeout=20).returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def servidor_vivo() -> bool:
    try:
        return servidor("info", "--format", "{{.ServerVersion}}", timeout=15).returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def contenedores(proyecto: str = PROYECTO) -> list[dict]:
    """Los contenedores de la pila en el servidor: [{servicio, imagen, estado, salud, …}] (docker compose ps)."""
    r = servidor("ps", "-a", "--filter", f"label=com.docker.compose.project={proyecto}", "--format", "{{json .}}", timeout=30)
    out = []
    for l in r.stdout.splitlines():
        d = json.loads(l)
        etiquetas = dict(x.split("=", 1) for x in d.get("Labels", "").split(",") if "=" in x)
        out.append({"nombre": d["Names"], "servicio": etiquetas.get("com.docker.compose.service", "?"), "imagen": d["Image"],
                    "estado": d["State"], "status": d["Status"]})
    return out


def id_imagen(ref: str) -> str | None:
    """El Id de una imagen en el servidor (con el almacén de containerd, el digest de su manifiesto), o None."""
    r = servidor("image", "inspect", "--format", "{{.Id}}", ref, timeout=30)
    return r.stdout.strip() if r.returncode == 0 else None


# ---------------------------------------------------------------- la zona: correr algo sin salida a internet
ZONA = MUNDO / "red" / "zona.sb"
RED_PY = MUNDO / "red"
SALIDAS = TALLER / "salidas.log"


def en_zona(cmd: list[str]) -> list[str]:
    """El comando, dentro de la zona: sandbox-exec con mundo/red/zona.sb. Lo que corre ahí (y sus hijos) no puede
    abrir ninguna conexión fuera de 127.0.0.1: ni resolver un nombre de internet ni conectarse a una IP pública.
    El Docker del servidor está en 127.0.0.1:23750 (el puente): eso sí pasa."""
    return ["sandbox-exec", "-f", str(ZONA), *cmd]


def entorno_zona(env: dict | None = None) -> dict:
    """Las variables de un proceso de la zona: el registro de salidas de Python (mundo/red/sitecustomize.py, que
    Python carga solo porque su carpeta va primero en PYTHONPATH), dónde anota, y el Docker del servidor."""
    e = dict(os.environ if env is None else env)
    e["PYTHONPATH"] = str(RED_PY) + (os.pathsep + e["PYTHONPATH"] if e.get("PYTHONPATH") else "")
    e["DOJO_SALIDAS"] = str(SALIDAS)
    e.update({k: v for k, v in entorno_servidor().items() if k in ("DOCKER_HOST", "DOCKER_CONFIG")})
    return e


def en_la_zona() -> bool:
    """¿Este proceso corre dentro de la zona? (lo pone mundo/red.py correr)."""
    return os.environ.get("DOJO_SALIDAS") == str(SALIDAS)


if __name__ == "__main__":
    print(json.dumps({k: str(v) for k, v in globals().items() if k.isupper() and isinstance(v, (str, Path))}, indent=1))
    sys.exit(0)
