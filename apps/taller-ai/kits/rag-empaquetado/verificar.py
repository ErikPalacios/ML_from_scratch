"""Revisa los criterios de «listo» de la estación, uno por check. No cambia tu código ni tu pila: lo que necesita lo
arma aparte (un volumen de prueba, una copia del almacén en .taller/verificar/) y lo borra al terminar. La única
excepción es secretos, que agrega una llave de prueba a almacen/tokens.json y la quita en el mismo check.

    python verificar.py                    # todos (≈ 5 min: examen corre el golden set completo en el contenedor)
    python verificar.py imagen indice      # algunos
    python verificar.py --rapido           # todos menos examen (≈ 1 min): lo que usa romper.py

Necesita el entorno virtual activo (source .venv/bin/activate) y Docker Desktop abierto. Desde el paso 3, la pila
arriba (docker compose up -d --wait); examen necesita además el juez en tu Mac (python mundo/servidor.py arrancar juez)
y la base de la API en tu Mac ya promovida (paso 5).
"""
from __future__ import annotations

import fnmatch
import importlib
import json
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import yaml  # noqa: E402

from mundo.comun import ALMACEN, CONFIG, TALLER, TOKENS, escribir_json, leer_env, leer_json, leer_jsonl, modelos_faltantes, sha256_archivo, version_llama  # noqa: E402
from mundo.imagenes import IMG_LLM, IMG_PY, plataforma  # noqa: E402

TMP = TALLER / "verificar"
IMAGEN = "dojo-rag/api:1"
PROYECTO = "rag-c11"
URL = "http://127.0.0.1:9932"
GIB = 1024 ** 3


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def sh(*a: str, timeout: int = 120, entrada: str | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(a, cwd=RAIZ, capture_output=True, text=True, timeout=timeout, input=entrada)
    except subprocess.TimeoutExpired:
        raise Falla(f"{' '.join(a[:4])}… no terminó en {timeout} s")


def modulo(nombre: str):
    try:
        m = importlib.import_module(nombre)
        return importlib.reload(m)
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar {nombre}: {e}")


def llamar(fn, *a, segundos: int = 300, **k):
    def alarma(*_):
        raise Falla(f"{getattr(fn, '__module__', '')}.{getattr(fn, '__name__', fn)} no terminó en {segundos} s")

    signal.signal(signal.SIGALRM, alarma)
    signal.alarm(segundos)
    try:
        return fn(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{getattr(fn, '__module__', '')}.{getattr(fn, '__name__', '')} todavía es el esqueleto ({e or 'NotImplementedError'})")
    except SystemExit as e:
        raise Falla(str(e.code))
    finally:
        signal.alarm(0)


def http(url: str, metodo: str = "GET", cuerpo: dict | None = None, headers: dict | None = None, timeout: float = 20) -> tuple[int, str]:
    """(código, cuerpo). Con un POST a /v1/ask solo lee el código: la respuesta llega en streaming y aquí no hace falta."""
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    r = urllib.request.Request(url, data=datos, method=metodo, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, ("" if url.endswith("/v1/ask") else resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")
    except Exception as e:  # noqa: BLE001
        return 0, str(e)


# ---------------------------------------------------------------- lo de Docker
def env(nombre: str) -> dict[str, str]:
    return leer_env(RAIZ / nombre)


def compose() -> dict:
    """compose.yaml ya resuelto (con .env y los env_file adentro), como lo ve Docker."""
    exige((RAIZ / "compose.yaml").exists(), "no existe compose.yaml")
    r = sh("docker", "compose", "config", "--format", "json")
    exige(r.returncode == 0, lambda: f"docker compose config falla: {r.stderr.strip()[-300:]}")
    return json.loads(r.stdout)


def servicio(cfg: dict, nombre: str) -> dict:
    s = cfg.get("services", {}).get(nombre)
    exige(s, f"compose.yaml todavía no tiene el servicio {nombre}")
    return s


def crudo() -> dict:
    """compose.yaml tal cual está escrito (sin resolver)."""
    return yaml.safe_load((RAIZ / "compose.yaml").read_text()) or {}


def contenedores() -> dict[str, dict]:
    r = sh("docker", "compose", "ps", "-a", "--format", "json")
    filas = []
    for l in r.stdout.splitlines():
        l = l.strip()
        if l.startswith("["):
            filas += json.loads(l)
        elif l:
            filas.append(json.loads(l))
    return {f["Service"]: f for f in filas}


def sano(nombre: str) -> dict:
    c = contenedores().get(nombre)
    exige(c, f"el servicio {nombre} no tiene contenedor: docker compose up -d --wait")
    exige(c.get("State") == "running", f"{nombre} está «{c.get('State')}» ({c.get('Status')}): docker compose ps y docker compose logs {nombre}")
    exige(c.get("Health") == "healthy", f"{nombre} está «{c.get('Health') or 'sin healthcheck'}» ({c.get('Status')}): docker compose logs {nombre}")
    return c


def en_imagen(*cmd: str, timeout: int = 120, montajes: tuple = (), red: str = "none") -> subprocess.CompletedProcess:
    a = ["docker", "run", "--rm", "--network", red]
    for m in montajes:
        a += ["-v", m]
    return sh(*a, "--entrypoint", cmd[0], IMAGEN, *cmd[1:], timeout=timeout)


def imagen_existe() -> dict:
    r = sh("docker", "image", "inspect", IMAGEN)
    exige(r.returncode == 0, f"no existe la imagen {IMAGEN}: docker compose build api (o docker build -t {IMAGEN} .)")
    return json.loads(r.stdout)[0]


def llaves() -> list[str]:
    """Las llaves que no pueden aparecer en una imagen ni en compose.yaml."""
    ll = [env("llm.env").get("LLAMA_API_KEY"), env("rag.env").get("LLM_CLAVE"), env("servidor.env").get("CLAVE"), env("juez.env").get("CLAVE")]
    return sorted({x for x in ll if x})


def bytes_de(texto) -> int:
    if isinstance(texto, (int, float)):
        return int(texto)
    m = re.fullmatch(r"\s*([\d.]+)\s*([kmgKMG]?)[iI]?[bB]?\s*", str(texto))
    exige(m, f"no entiendo el tamaño «{texto}»")
    return int(float(m.group(1)) * {"": 1, "k": 1024, "m": 1024 ** 2, "g": 1024 ** 3}[m.group(2).lower()])


# ---------------------------------------------------------------- el Dockerfile y el .dockerignore
def dockerfile() -> list[str]:
    p = RAIZ / "Dockerfile"
    exige(p.exists(), "no existe el Dockerfile")
    texto = re.sub(r"\\\n", " ", p.read_text())
    lineas = [l.strip() for l in texto.splitlines() if l.strip() and not l.strip().startswith("#")]
    exige(any(l.upper().startswith("FROM ") for l in lineas), "el Dockerfile todavía no tiene un FROM")
    return lineas


def primera(lineas: list[str], rx: str) -> int:
    return next((i for i, l in enumerate(lineas) if re.match(rx, l, re.I)), -1)


def ignorado(rel: str, patrones: list[str]) -> bool:
    """Lo que hace .dockerignore con un archivo: gana el último patrón que lo nombra (él o una carpeta suya)."""
    fuera = False
    partes = rel.split("/")
    for p in patrones:
        neg = p.startswith("!")
        p = p.lstrip("!").strip().strip("/")
        if p.startswith("./"):
            p = p[2:]
        if not p:
            continue
        p = p.replace("**/", "*/") if p.startswith("**/") else p
        candidatos = ["/".join(partes[:i]) for i in range(1, len(partes) + 1)]
        if any(fnmatch.fnmatchcase(c, p) or (p.startswith("*/") and fnmatch.fnmatchcase(c.split("/")[-1], p[2:])) for c in candidatos):
            fuera = not neg
    return fuera


DEBEN_ENTRAR = ["requirements.txt", "config.yaml", "pipeline/api.py", "pipeline/listo.py", "pipeline/indexar.py", "mundo/comun.py", "mundo/modelos.json"]
NO_ENTRAN = ["modelo/llm/Qwen3-0.6B-Q8_0.gguf", "modelo/e5/model.onnx", "almacen/tokens.json", "indices/alias.json", "cache/embeddings/x.npy",
             "corridas/VIGENTE", ".venv/bin/python", ".taller/romper.json", "llm.env", "rag.env", "servidor.env", "juez.env", ".env"]


# ---------------------------------------------------------------- los checks
def check_mundo() -> str:
    r = sh("docker", "version", "--format", "{{.Server.Version}}")
    exige(r.returncode == 0, "Docker no responde: abre Docker Desktop y espera a que diga «Engine running»")
    dv = r.stdout.strip()
    c = sh("docker", "compose", "version", "--short")
    exige(c.returncode == 0, "falta Docker Compose v2 (docker compose, con espacio)")
    p = plataforma()
    exige(env(".env").get("PLATAFORMA") == p, f".env dice PLATAFORMA={env('.env').get('PLATAFORMA')} y tu Docker es {p}: python mundo/imagenes.py")
    exige(env(".env").get("IMG_LLM") == IMG_LLM, ".env: IMG_LLM no es la imagen de llama.cpp de la estación (por digest): python mundo/imagenes.py")
    for ref in (IMG_LLM, IMG_PY):
        exige(sh("docker", "image", "inspect", ref).returncode == 0, f"falta la imagen {ref.split('@')[0]}: python mundo/imagenes.py")
    malos = modelos_faltantes()
    exige(not malos, lambda: f"faltan modelos o no son los del catálogo: {', '.join(malos)}: python mundo/modelos.py")
    exige((ALMACEN / "corpus" / "vigente.json").exists() and TOKENS.exists(), "el almacén no está: python mundo/crear.py")
    v, linea = version_llama()
    exige(v and v >= (1, 1, 0), "falta llama-server 1.1.0 o más nuevo en tu Mac (brew install llama.cpp): el juez y la base corren ahí")
    return f"Docker {dv} · Compose {c.stdout.strip()} · {p} · llama.cpp e imagen de Python por digest · 4 modelos con su sha256 · llama-server {linea.split(' ')[0]}"


def check_imagen() -> str:
    L = dockerfile()
    base = L[primera(L, r"FROM\s")]
    exige("@sha256:" in base, f"«{base}»: la base va por digest (python:3.13-slim@sha256:…; python mundo/imagenes.py te lo da)")
    i_req = primera(L, r"COPY\s.*requirements\.txt")
    i_pip = primera(L, r"RUN\s.*pip\s+install")
    i_cod = primera(L, r"COPY\s.*pipeline")
    exige(min(i_req, i_pip, i_cod) >= 0, "el Dockerfile tiene que copiar requirements.txt, correr pip install y copiar pipeline/")
    exige(i_req < i_pip < i_cod, "el orden importa para la caché: requirements.txt y pip install ANTES de copiar pipeline/ (si no, cada cambio de código reinstala todo)")
    users = [l for l in L if re.match(r"USER\s", l, re.I)]
    exige(users and re.match(r"USER\s+[1-9]\d*(:\d+)?$", users[-1], re.I), "falta USER con un UID numérico distinto de 0 (USER 10001)")
    hc = [l for l in L if re.match(r"HEALTHCHECK\s", l, re.I)]
    exige(hc and "/listo" in hc[-1], "el HEALTHCHECK tiene que pegarle a /listo (no a /health: ese solo dice que el proceso vive)")
    cmd = [l for l in L if re.match(r"CMD\s", l, re.I)]
    exige(cmd and cmd[-1][3:].strip().startswith("["), "el CMD va en forma exec (con corchetes): así uvicorn es el proceso 1 y recibe el SIGTERM")
    exige("0.0.0.0" in cmd[-1] and "9932" in cmd[-1], "uvicorn tiene que escuchar en 0.0.0.0:9932: con 127.0.0.1 nadie de fuera del contenedor llega")
    di = RAIZ / ".dockerignore"
    exige(di.exists(), "no existe .dockerignore: sin él, el build context lleva modelo/ (≈ 3.9 GB) y tus llaves")
    pat = [l.strip() for l in di.read_text().splitlines() if l.strip() and not l.strip().startswith("#")]
    entran = [x for x in NO_ENTRAN if not ignorado(x, pat)]
    exige(not entran, lambda: f".dockerignore deja entrar al build context: {', '.join(entran)}")
    faltan = [x for x in DEBEN_ENTRAR if ignorado(x, pat)]
    exige(not faltan, lambda: f".dockerignore deja fuera lo que la imagen necesita: {', '.join(faltan)}")
    im = imagen_existe()
    exige(f"linux/{im.get('Architecture')}" == plataforma(), f"{IMAGEN} es linux/{im.get('Architecture')} y tu Docker es {plataforma()}: correría emulada")
    r = en_imagen("python", "-c", "import hashlib, pathlib, os; print(os.getuid()); [print(hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()) for p in "
                  "('/app/pipeline/api.py', '/app/pipeline/indexar.py', '/app/pipeline/listo.py', '/app/config.yaml')]")
    exige(r.returncode == 0, lambda: f"{IMAGEN} no trae /app/pipeline/ ni /app/config.yaml: {r.stderr.strip()[-200:]}")
    uid, *shas = r.stdout.split()
    exige(uid != "0", f"{IMAGEN} corre como root: USER 10001")
    for rel, s in zip(("pipeline/api.py", "pipeline/indexar.py", "pipeline/listo.py", "config.yaml"), shas):
        exige(s == sha256_archivo(RAIZ / rel), f"el {rel} dentro de {IMAGEN} no es el de tu carpeta: la imagen es de antes; reconstrúyela (docker compose build api)")
    r = en_imagen("sh", "-c", "find / -xdev \\( -name '*.onnx' -o -name '*.gguf' -o -name '*.npy' -o -name tokens.json -o -name '*.env' "
                  "-o -name 'corpus*.json' \\) -not -path '*/site-packages/*' 2>/dev/null; find /app/indices /app/cache -mindepth 1")
    exige(not r.stdout.strip(), lambda: f"{IMAGEN} trae lo que no va en una imagen: {', '.join(r.stdout.split()[:4])}")
    tam = sh("docker", "image", "ls", IMAGEN, "--format", "{{.Size}}").stdout.strip()
    mb = bytes_de(tam.replace("B", "")) / 1e6
    exige(mb <= 800, f"{IMAGEN} pesa {tam}: algo de más entró (¿los modelos?)")
    return f"{base.split()[1].split('@')[0]} por digest · bibliotecas antes del código · USER {users[-1].split()[1]} · HEALTHCHECK a /listo · {tam} sin modelos, índice ni llaves · {plataforma()}"


def check_indice() -> str:
    cfg = compose()
    ix, api = servicio(cfg, "indexar"), servicio(cfg, "api")
    exige(ix.get("image") == IMAGEN and api.get("image") == IMAGEN, f"indexar y api usan la misma imagen: {IMAGEN}")
    exige("pipeline/indexar.py" in " ".join(ix.get("command") or []), "el command de indexar es python pipeline/indexar.py")
    vol = lambda s, dest: next((v for v in s.get("volumes", []) if v.get("target") == dest), None)  # noqa: E731
    vi, va = vol(ix, "/app/indices"), vol(api, "/app/indices")
    exige(vi and vi.get("type") == "volume", "indexar monta un volumen con nombre en /app/indices (no una carpeta de tu Mac)")
    exige(va and va.get("type") == "volume" and va.get("source") == vi.get("source"), "la API monta el mismo volumen de índices en /app/indices")
    exige(va.get("read_only"), "la API monta los índices de solo lectura (:ro): nunca los escribe")
    exige(not vi.get("read_only"), "indexar es el único que escribe el índice: su montaje no es de solo lectura")
    for s, nombre in ((ix, "indexar"), (api, "api")):
        a = vol(s, "/app/almacen")
        exige(a and a.get("read_only"), f"{nombre} monta ./almacen en /app/almacen de solo lectura")
    dep = (api.get("depends_on") or {}).get("indexar", {})
    exige(dep.get("condition") == "service_completed_successfully", "la API espera a que indexar termine bien: depends_on indexar con condition: service_completed_successfully")
    imagen_existe()
    # en un volumen de prueba: desde cero construye, la segunda vez no, y con otro corpus construye otro y mueve el alias
    v = f"{PROYECTO}-verificar-indices"
    sh("docker", "volume", "rm", "-f", v)
    shutil.rmtree(TMP, ignore_errors=True)
    otro = TMP / "almacen"
    shutil.copytree(ALMACEN, otro)
    c = json.loads((otro / "corpus" / "vigente.json").read_text())
    c["version"] = "corpus-2026-11-23"
    k = sorted(c["chunks"])[0]
    c["chunks"][k]["texto"] += " (Actualizado el 23 de noviembre.)"
    (otro / "corpus" / "vigente.json").write_text(json.dumps(c, ensure_ascii=False))
    mont = lambda alm: (f"{v}:/app/indices", f"{alm}:/app/almacen:ro", f"{RAIZ / 'modelo' / 'e5'}:/app/modelo/e5:ro")  # noqa: E731
    leer = ("python", "-c", "import json, pathlib; a = json.loads(pathlib.Path('/app/indices/alias.json').read_text())['c11']['actual']; "
            "print(json.dumps({'alias': a, 'indices': sorted(p.name for p in pathlib.Path('/app/indices').iterdir() if p.is_dir()), "
            "'huella': json.loads((pathlib.Path('/app/indices') / a / 'huella.json').read_text()), "
            "'dueno': pathlib.Path('/app/indices/alias.json').stat().st_uid}))")
    try:
        pasos = []
        for alm, que in ((ALMACEN, "desde cero"), (ALMACEN, "otra vez"), (otro, "con otro corpus"), (ALMACEN, "de vuelta al de hoy")):
            r = en_imagen("python", "pipeline/indexar.py", montajes=mont(alm), timeout=300)
            exige(r.returncode == 0, lambda: f"indexar.py {que} salió con código {r.returncode}: {(r.stderr or r.stdout).strip()[-300:]}")
            e = en_imagen(*leer, montajes=(f"{v}:/app/indices:ro",))
            exige(e.returncode == 0, lambda: f"después de indexar {que} no encuentro el alias c11 con su huella.json en el volumen: {e.stderr.strip()[-200:]}")
            pasos.append(json.loads(e.stdout))
        a, b, d, e = pasos
        exige(a["huella"].get("corpus_sha256") == sha256_archivo(ALMACEN / "corpus" / "vigente.json"), "la huella no trae el sha256 de almacen/corpus/vigente.json")
        exige(b["indices"] == a["indices"], f"la segunda vez, con el mismo corpus, construyó otro índice ({b['indices']}): si la huella es la misma, no se construye nada")
        exige(d["alias"] not in a["indices"] and d["huella"]["corpus"] == "corpus-2026-11-23", "con otro corpus tiene que construir un índice nuevo y mover el alias a él")
        exige(a["alias"] in d["indices"], "el índice anterior no se borra: es a donde se vuelve si el nuevo sale mal")
        exige(e["alias"] == a["alias"] and e["indices"] == d["indices"], lambda: f"de vuelta al corpus de antes, el alias tiene que volver a {a['alias']}, que ya existe, sin construir otro (quedó en {e['alias']}, con {e['indices']})")
        exige(a["dueno"] != 0, "el índice quedó de root: la imagen corre como root o /app/indices no es del usuario 10001")
        segundos = re.search(r"en ([\d.]+) s", r.stdout or "")
    finally:
        sh("docker", "volume", "rm", "-f", v)
        shutil.rmtree(TMP, ignore_errors=True)
    return (f"desde cero: {a['alias']} · otra vez: no construye nada · con otro corpus: {d['alias']} y el alias se mueve · de vuelta: el alias regresa a {a['alias']} sin construir · "
            f"de solo lectura en la API, que espera a indexar" + (f" · {segundos.group(1)} s en el contenedor" if segundos else ""))


def check_llm() -> str:
    cfg = compose()
    s = servicio(cfg, "llm")
    exige(s.get("image") == env(".env").get("IMG_LLM") and "@sha256:" in str(s.get("image")), "la imagen de llm sale de ${IMG_LLM} en .env (por digest)")
    e = s.get("environment") or {}
    exige(e.get("LLAMA_ARG_MODEL") and e.get("LLAMA_API_KEY"), "llm no recibe sus variables: env_file: llm.env")
    exige(str(e.get("LLAMA_ARG_CACHE_RAM")) == "0", "llm.env tiene que traer LLAMA_ARG_CACHE_RAM=0: llama-server guarda prompts en RAM (hasta 8,192 MiB por omisión) y eso no cabe en el límite")
    m = next((v for v in s.get("volumes", []) if v.get("target") == "/modelos"), None)
    exige(m and m.get("type") == "bind" and str(m.get("source", "")).rstrip("/").endswith("modelo/llm"), "llm monta ./modelo/llm en /modelos")
    exige(m.get("read_only"), "los pesos van de solo lectura (:ro): el contenedor no los cambia")
    exige(str(s.get("user", "")) not in ("", "0", "root"), "llm corre como root: user: \"10001\" (la imagen de llama.cpp no trae usuario)")
    exige(not s.get("ports"), "llm no publica puertos: solo la API le habla, por la red interna")
    lim = s.get("mem_limit") or ((s.get("deploy") or {}).get("resources", {}).get("limits", {}).get("memory"))
    exige(lim, "llm no tiene límite de memoria (mem_limit): si se pasa, se lleva a toda la máquina virtual de Docker")
    lim_b = bytes_de(lim)
    exige(2 * GIB <= lim_b <= 6 * GIB, f"mem_limit de llm es {lim_b / GIB:.2f} GiB: el precálculo «memoria» da ≈ 2.3 GiB (su copia de los pesos para la CPU, caché KV, buffers y el archivo mapeado); entre 2 y 6 GiB")
    exige((s.get("healthcheck") or {}).get("test"), "llm no tiene healthcheck: la API no sabría cuándo está listo")
    sano("llm")
    clave = e.get("LLAMA_API_KEY")
    r = sh("docker", "compose", "exec", "-T", "llm", "sh", "-c", "id -u; touch /modelos/escribo 2>/dev/null && echo ESCRIBE || echo NO_ESCRIBE; "
           f"curl -s -H 'Authorization: Bearer {clave}' http://127.0.0.1:8080/props")
    exige(r.returncode == 0, lambda: f"no pude entrar a llm: {r.stderr.strip()[-200:]}")
    uid, escribe, resto = (r.stdout.split("\n", 2) + ["", ""])[:3]
    exige(uid.strip() != "0", "el proceso de llm corre como root")
    exige(escribe.strip() == "NO_ESCRIBE", "desde llm se puede escribir en /modelos: móntalo de solo lectura")
    try:
        props = json.loads(resto)
    except json.JSONDecodeError:
        raise Falla(f"/props de llm no contesta JSON con la llave de llm.env: {resto[:160]}")
    n_ctx = props.get("default_generation_settings", {}).get("n_ctx")
    exige(n_ctx and n_ctx >= cfg_yaml()["empaque"]["ventana_min"], f"llm sirve una ventana de {n_ctx} tokens (necesita {cfg_yaml()['empaque']['ventana_min']})")
    # la memoria que el kernel no puede soltar (anon: pesos reacomodados, caché KV, buffers); la del archivo del modelo
    # mapeado (file) cuenta en el límite, pero el kernel la suelta antes de matar a nadie
    m = sh("docker", "compose", "exec", "-T", "llm", "cat", "/sys/fs/cgroup/memory.stat").stdout
    anon = int(re.search(r"(?m)^anon (\d+)", m).group(1)) if "anon " in m else 0
    exige(anon < 0.9 * lim_b, f"llm usa {anon / GIB:.2f} GiB que no se pueden soltar, de un límite de {lim_b / GIB:.2f} GiB: sin margen (el archivo del modelo mapeado también cuenta), cualquier crecimiento hace que el kernel lo mate")
    return (f"{s['image'].split('@')[0].split('/')[-1]} por digest · {Path(props.get('model_path', '?')).name} de solo lectura · usuario {uid.strip()} · "
            f"ventana {n_ctx} · sin puerto · {anon / GIB:.2f} GiB de memoria propia, de {lim_b / GIB:.0f} GiB · sano")


def cfg_yaml() -> dict:
    return yaml.safe_load(CONFIG.read_text())


class _Rec:
    def __init__(self, nombre):
        self.buscador = type("B", (), {"nombre": nombre})()


def _cliente(modelos=None, ventana=8192, error=None):
    import llm as llm_

    class C:
        url = "http://llm:8080/v1"

        def __init__(self, *a, **k):
            pass

        def modelos(self):
            if error:
                raise error
            return modelos or ["qwen3-0.6b"]

        def ventana(self):
            return ventana

    C.NoAutorizado = llm_.NoAutorizado
    return C


def check_listo() -> str:
    lis, ix, api, llm_ = modulo("listo"), modulo("indexar"), modulo("api"), modulo("llm")
    H = {"corpus": "corpus-2026-11-22", "corpus_sha256": "a" * 64, "modelo": "e5", "revision": "614241f622f5", "dimension": 384}
    orig = (ix.actual, ix.huella, api._recuperador, llm_.Cliente, lis.TOKENS)

    def caso(actual=("c11-e5-2026-11-22", H), hoy=H, abierto="c11-e5-2026-11-22", cliente=None, tokens=None):
        ix.actual = actual if callable(actual) else (lambda: actual)
        ix.huella = lambda: dict(hoy)
        api._recuperador = lambda: _Rec(abierto)
        llm_.Cliente = cliente or _cliente()
        lis.TOKENS = tokens or orig[4]
        try:
            r = llamar(lis.revisar, segundos=30)
        except Falla:
            raise
        except Exception as e:  # noqa: BLE001
            raise Falla(f"listo.revisar() lanzó {type(e).__name__}: {e}; nunca lanza: cada problema es un ok False")
        exige(isinstance(r, tuple) and len(r) == 2 and isinstance(r[1], dict), "revisar() devuelve (ok, detalle)")
        return r

    def lanza():
        raise RuntimeError("el disco se fue")

    vacio = TALLER / "verificar-tokens.json"
    vacio.parent.mkdir(parents=True, exist_ok=True)
    vacio.write_text("{}")
    try:
        ok, d = caso()
        exige(ok and list(d) == ["modelos", "indice", "llm", "llaves"], lambda: f"con todo bien, revisar() da ok y las cuatro revisiones en orden (da {ok}, {list(d)})")
        exige(all(isinstance(x, dict) and set(x) >= {"ok", "msg"} for x in d.values()), "cada revisión es {\"ok\": …, \"msg\": …}")
        for que, kw, clave in (
            ("sin alias", dict(actual=(None, None)), "indice"),
            ("con el corpus de ayer", dict(hoy=H | {"corpus": "corpus-2026-11-23", "corpus_sha256": "b" * 64}), "indice"),
            ("con el alias movido y la API sirviendo el índice viejo", dict(abierto="c11-e5-2026-11-21"), "indice"),
            ("si indexar.actual() truena", dict(actual=lanza), "indice"),
            ("con la llave equivocada (401)", dict(cliente=_cliente(error=llm_.NoAutorizado("401", 401))), "llm"),
            ("sin el LLM", dict(cliente=_cliente(error=llm_.SinConexion("sin respuesta"))), "llm"),
            ("con una ventana de 2,048", dict(cliente=_cliente(ventana=2048)), "llm"),
            ("sin llaves", dict(tokens=vacio), "llaves"),
        ):
            ok, d = caso(**kw)
            exige(not ok and not d.get(clave, {}).get("ok", True), lambda: f"{que}, revisar() tiene que decir que no, en «{clave}» (dice ok={ok}, {clave}={d.get(clave)})")
    finally:
        ix.actual, ix.huella, api._recuperador, llm_.Cliente, lis.TOKENS = orig
        vacio.unlink(missing_ok=True)
    cfg = compose()
    a = servicio(cfg, "api")
    dep = a.get("depends_on") or {}
    exige(dep.get("llm", {}).get("condition") == "service_healthy", "la API espera a que el LLM esté sano: depends_on llm con condition: service_healthy")
    hc = (a.get("healthcheck") or {}).get("test") or json.loads(sh("docker", "image", "inspect", IMAGEN, "--format", "{{json .Config.Healthcheck}}").stdout or "null") or {}
    hc = hc.get("Test", hc) if isinstance(hc, dict) else hc
    exige(hc and "/listo" in " ".join(hc), "el healthcheck de la API (el de la imagen o el de compose) le pega a /listo")
    sano("api")
    st, cuerpo = http(f"{URL}/listo", timeout=30)
    exige(st == 200, lambda: f"GET /listo da {st}: {cuerpo[:300]}")
    j = json.loads(cuerpo)
    return f"8 casos sin Docker (alias, corpus, índice abierto, error, 401, sin LLM, ventana, llaves) · la API espera al LLM sano y a indexar · /listo 200 en el {j.get('donde')}: " + \
        " · ".join(f"{k} ✓" for k in j["revisiones"])


def check_red() -> str:
    cfg = compose()
    redes = cfg.get("networks", {})
    internas = {k for k, v in redes.items() if v.get("internal")}
    exige(internas, "falta una red interna (internal: true): sin ella, el LLM y el índice tienen salida a internet")
    for nombre in ("llm", "indexar", "api"):
        s = servicio(cfg, nombre)
        exige(set(s.get("networks") or {}) & internas, f"{nombre} no está en la red interna")
    llm = servicio(cfg, "llm")
    exige(set(llm.get("networks") or {}) <= internas, "llm está en una red con salida: va solo en la interna")
    puertos = servicio(cfg, "api").get("ports") or []
    exige(puertos, "la API no publica su puerto: ports: \"127.0.0.1:9932:9932\"")
    for p in puertos:
        exige(p.get("host_ip") == "127.0.0.1", f"la API publica {p.get('host_ip') or '0.0.0.0'}:{p.get('published')}: sin 127.0.0.1, cualquiera en tu red le pregunta")
        exige(str(p.get("published")) == "9932" and int(p.get("target")) == 9932, "la API se publica en 127.0.0.1:9932")
    c = contenedores()
    exige(c.get("api", {}).get("State") == "running", lambda: f"la API no está corriendo ({c.get('api', {}).get('Status', 'sin contenedor')}): docker compose up -d --wait")
    pub = c["api"].get("Publishers") or []
    exige(any(x.get("PublishedPort") == 9932 for x in pub), "el contenedor de la API corre sin su puerto publicado: se creó cuando el 9932 estaba ocupado; "
          "libera el puerto y docker compose up -d --force-recreate api")
    st, cuerpo = http(f"{URL}/listo", timeout=30)
    exige(st in (200, 503), lambda: f"nadie contesta /listo en {URL}: {cuerpo[:120]}")
    donde = json.loads(cuerpo).get("donde")
    exige(donde == "contenedor", lambda: f"en {URL} contesta una API que no es el contenedor (dice «{donde}»): ¿quedó arriba python mundo/api.py? python mundo/api.py parar")
    r = sh("docker", "compose", "exec", "-T", "llm", "curl", "-sS", "-m", "4", "-o", "/dev/null", "https://huggingface.co", timeout=30)
    exige(r.returncode != 0, "desde llm se llega a internet: debe estar solo en la red interna")
    return f"{', '.join(sorted(internas))} sin salida (llm no llega a huggingface.co) · llm sin puerto · la API solo en 127.0.0.1:9932, y es el contenedor"


def check_secretos() -> str:
    a, b = env("llm.env").get("LLAMA_API_KEY"), env("rag.env").get("LLM_CLAVE")
    exige(a and b, "faltan LLAMA_API_KEY en llm.env o LLM_CLAVE en rag.env")
    exige(a == b, "la llave del LLM en llm.env (LLAMA_API_KEY) y la de la API en rag.env (LLM_CLAVE) no son la misma: cada pregunta va a dar 401")
    texto = (RAIZ / "compose.yaml").read_text()
    escritas = [k for k in llaves() if k in texto]
    exige(not escritas, "compose.yaml trae una llave escrita: los secretos van en llm.env y rag.env (env_file)")
    cr = crudo().get("services", {})
    for nombre, archivo in (("llm", "llm.env"), ("api", "rag.env")):
        ef = cr.get(nombre, {}).get("env_file")
        ef = [ef] if isinstance(ef, str) else [x if isinstance(x, str) else x.get("path") for x in (ef or [])]
        exige(any(str(x).endswith(archivo) for x in ef), f"{nombre} recibe sus variables con env_file: {archivo}")
    im = imagen_existe()
    entorno = " ".join(im.get("Config", {}).get("Env") or [])
    hist = sh("docker", "history", "--no-trunc", "--format", "{{.CreatedBy}}", IMAGEN).stdout
    adentro = en_imagen("sh", "-c", "grep -rl " + " ".join(f"-e {k}" for k in llaves()) + " /app 2>/dev/null").stdout.strip()
    fugas = [k for k in llaves() if k in entorno or k in hist] + ([adentro] if adentro else [])
    exige(not fugas, lambda: f"{IMAGEN} trae una llave (en su ENV, en su historia o en {adentro or 'sus capas'}): las llaves llegan al arrancar, nunca en la imagen")
    sano("api")
    # revocar sin reconstruir: una llave que se agrega y se quita en almacen/tokens.json (montado de solo lectura)
    t = leer_json(TOKENS, {})
    persona = sorted(t.values())[0]
    nueva = "dojo-verificar-" + secrets.token_hex(6)
    pregunta = {"pregunta": "¿En qué horario atiende soporte por teléfono?"}
    def hasta(codigo: int) -> tuple[int, float]:
        """Pregunta cada medio segundo, hasta 15 s, hasta que la llave dé ese código (el montaje tarda en mostrar el cambio)."""
        t0 = time.monotonic()
        while True:
            st, _ = http(f"{URL}/v1/ask", "POST", pregunta, {"Authorization": f"Bearer {nueva}"}, timeout=30)
            if st == codigo or time.monotonic() - t0 > 15:
                return st, time.monotonic() - t0
            time.sleep(0.5)

    try:   # de un jalón (a un .tmp y os.replace): quien lee a la mitad ve el viejo o el nuevo, nunca uno a medias
        escribir_json(TOKENS, t | {nueva: persona})
        con, s_con = hasta(200)
    finally:
        escribir_json(TOKENS, t)
    sin, s_sin = hasta(401)
    exige(con == 200, f"una llave nueva en almacen/tokens.json sigue dando {con} en el contenedor después de 15 s: la API no lee el almacén de tu Mac (¿lo copiaste a la imagen?)")
    exige(sin == 401, f"15 s después de quitarla, la misma llave da {sin}: revocar tiene que funcionar sin reconstruir ni reiniciar")
    return f"la misma llave en llm.env y rag.env · ninguna llave en compose.yaml ni en {IMAGEN} · una llave nueva entra en {s_con:.1f} s y al quitarla sale en {s_sin:.1f} s, sin reconstruir ni reiniciar"


def check_examen() -> str:
    j = env("juez.env")
    st, _ = http(f"http://{j.get('HOST')}:{j.get('PUERTO')}/health", timeout=3)
    exige(st == 200, "el juez no contesta: python mundo/servidor.py arrancar juez")
    st, cuerpo = http(f"{URL}/listo", timeout=30)
    exige(st == 200 and json.loads(cuerpo).get("donde") == "contenedor", "la API del contenedor no está lista en 127.0.0.1:9932: docker compose up -d --wait")
    ga, me, ju, co = modulo("gate"), modulo("metricas"), modulo("juez"), modulo("correr")
    real = RAIZ / "corridas"
    exige((real / "VIGENTE").exists(), "no hay base vigente: corre el examen con la API en tu Mac y promuévelo (paso 5)")
    base = (real / "VIGENTE").read_text().strip()
    mb = leer_json(real / base / "manifiesto.json", {})
    exige((mb.get("api") or {}).get("donde") == "mac", lambda: f"la base vigente ({base}) no es de la API en tu Mac (dice «{(mb.get('api') or {}).get('donde')}»): la base es lo que ya pasó el gate de la estación 9")
    exige((real / base / "juicio.jsonl").exists(), f"la base vigente ({base}) no está juzgada")
    cal = leer_json(real / "calibracion.json")
    exige(cal and cal["pasa"], "corridas/calibracion.json no existe o no pasa: python pipeline/juez.py calibrar")
    shutil.rmtree(TMP, ignore_errors=True)
    c = TMP / "corridas"
    c.mkdir(parents=True)
    shutil.copytree(real / base, c / base)
    shutil.copy(real / "calibracion.json", c / "calibracion.json")
    (c / "VIGENTE").write_text(base + "\n")
    co.CORRIDAS = c
    ga.CORRIDAS, ga.VIGENTE = c, c / "VIGENTE"
    llamar(co.correr, "contenedor", segundos=1200)
    llamar(ju.juzgar, c / "contenedor", segundos=900)
    d = llamar(ga.decidir, "contenedor")
    filas = leer_jsonl(c / "contenedor" / "respuestas.jsonl")
    man = leer_json(c / "contenedor" / "manifiesto.json")
    a = {f["id"]: f for f in leer_jsonl(c / base / "respuestas.jsonl")}
    exige((man.get("api") or {}).get("donde") == "contenedor", "el examen no contestó desde el contenedor")
    distintas = sum(1 for f in filas if a.get(f["id"], {}).get("respuesta") != f["respuesta"])
    fallan = [x for x in d["reglas"] if not x["pasa"]]
    exige(d["pasa"], lambda: f"el examen en el contenedor contra la base de tu Mac ({base}) bloqueó por " + "; ".join(f"{x['regla']}: {x['detalle']}" for x in fallan)
          + f" · {distintas} respuestas distintas")
    ex = next(x for x in d["reglas"] if x["regla"] == "exactitud")["detalle"]
    tt = sorted(f["ms"]["ttft"] for f in filas if f["ms"].get("ttft"))
    tb = sorted(f["ms"]["ttft"] for f in a.values() if f["ms"].get("ttft"))
    p95 = lambda x: x[min(len(x) - 1, int(round(0.95 * (len(x) - 1))))] if x else 0  # noqa: E731
    shutil.rmtree(TMP, ignore_errors=True)
    return (f"{len(filas)} preguntas en el contenedor contra {base} (tu Mac): {distintas} respuestas distintas · {ex.split(' · ')[0]} · PASA · "
            f"primer token p95 {p95(tt):.0f} ms (en tu Mac {p95(tb):.0f} ms)")


CHECKS = {"mundo": check_mundo, "imagen": check_imagen, "indice": check_indice, "llm": check_llm, "listo": check_listo,
          "red": check_red, "secretos": check_secretos, "examen": check_examen}
RAPIDOS = [k for k in CHECKS if k != "examen"]


def correr(nombres: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    r = {}
    for n in nombres:
        try:
            msg = CHECKS[n]()
            r[n] = (True, msg)
        except Falla as e:
            r[n] = (False, str(e))
        except Exception as e:  # noqa: BLE001
            r[n] = (False, f"{type(e).__name__}: {e}")
        if not silencio:
            ok, msg = r[n]
            print(f"{'✓' if ok else '✗'} {n}: {msg}")
    return r


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    nombres = args or (RAPIDOS if "--rapido" in sys.argv else list(CHECKS))
    malos = [n for n in nombres if n not in CHECKS]
    if malos:
        sys.exit(f"no existe el check {', '.join(malos)}. Hay: {', '.join(CHECKS)}")
    r = correr(nombres)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    sys.exit(0 if all(ok for ok, _ in r.values()) else 1)
