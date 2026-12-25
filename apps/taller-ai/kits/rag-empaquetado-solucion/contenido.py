"""Arma content/estaciones/rag-empaquetado.json con las salidas reales de probar.sh y probar-fallas.sh.

    bash probar.sh /ruta/r10 && bash probar-fallas.sh /ruta/r10     # deja /ruta/r10.log y /ruta/r10-fallas.log
    python3 contenido.py /ruta/r10                                  # escribe el JSON con esas salidas

Ninguna salida se copia a mano: cada `salida` sale de una sección «### nombre» de los logs, y el código de cada
paso sale de los archivos de esta solución. Las cifras del texto también salen de los logs.
"""
import json
import re
import sys
from pathlib import Path

CARPETA = Path(sys.argv[1]) if len(sys.argv) > 1 else sys.exit("uso: python3 contenido.py <carpeta de probar.sh>")
SOL = Path(__file__).resolve().parent
APP = SOL.parent.parent
LOG = Path(f"{CARPETA}.log").read_text()
LOGF = Path(f"{CARPETA}-fallas.log").read_text()
PROBAR = (SOL / "probar.sh").read_text()
RUIDO = r"telemetry|Failed to persist|^\s*$"     # el aviso de onnxruntime en cada contenedor que lo carga


def L(nombre: str, log: str = None, filtro=None, max_lineas=None, sin=None) -> str:
    log = LOG if log is None else log
    m = re.search(r"^### " + re.escape(nombre) + r"\n(.*?)(?=^### |\Z)", log, re.S | re.M)
    if not m:
        sys.exit(f"no está la sección «{nombre}»")
    texto = re.sub(r"\r?  ?\d+/\d+ G-\d+", "", m.group(1).replace("\r", ""))     # la barra de avance de correr.py
    texto = re.sub(r"\x1b\[[0-9;]*m", "", texto)
    lineas = [l for l in texto.rstrip("\n").splitlines() if not re.search(RUIDO, l)]
    if filtro:
        lineas = [l for l in lineas if re.search(filtro, l)]
    if sin:
        lineas = [l for l in lineas if not re.search(sin, l)]
    if max_lineas:
        lineas = lineas[:max_lineas]
    return "\n".join(lineas).rstrip()


def F(nombre, **kw):
    return L(nombre, LOGF, **kw)


def code(rel: str) -> str:
    return (SOL / rel).read_text().rstrip("\n")


def trozo(rel: str, desde: str, hasta: str | None = None) -> str:
    """Las líneas de un archivo de la solución desde la que empieza con `desde` hasta antes de la que empieza con `hasta`."""
    ls = code(rel).splitlines()
    i = next(k for k, l in enumerate(ls) if l.startswith(desde))
    j = next((k for k, l in enumerate(ls) if k > i and hasta and l.startswith(hasta)), len(ls))
    return "\n".join(ls[i:j]).rstrip()


def cmd(code_, salida, nota="", donde="mac"):
    return {"code": code_, "nota": nota, "donde": donde, "salida": salida}


def py(rel: str, nota: str = "") -> dict:
    return {"lang": "python", "path": rel, "code": code(rel), "nota": nota}


def txt(rel: str, nota: str = "", lang: str = "text", codigo: str | None = None) -> dict:
    return {"lang": lang, "path": rel, "code": codigo if codigo is not None else code(rel), "nota": nota}


def num(patron: str, texto: str, grupo: int = 1) -> str:
    m = re.search(patron, texto, re.M)
    if not m:
        sys.exit(f"no encontré «{patron}» en:\n{texto[:400]}")
    return m.group(grupo)


# ---------------------------------------------------------------- las cifras, de los logs
IMG = num(r"dojo-rag/api:1 · (\d+MB)", L("p1 tamano")).replace("MB", " MB")
PY = num(r"python:3.13-slim · (\d+MB)", L("p1 tamano")).replace("MB", " MB")
PIP = num(r"^(\d+MB)\s+RUN /bin/sh -c pip install", L("p1 tamano")).replace("MB", " MB")
def _mb(t):
    v, u = re.match(r"([\d.]+)(kB|MB|GB|B)", t).groups()
    return float(v) * {"B": 1e-6, "kB": 1e-3, "MB": 1, "GB": 1e3}[u]
_capas = [_mb(m) for m in re.findall(r"^([\d.]+(?:kB|MB|GB|B))\t", L("p1 tamano"), re.M)]
CAPAS = f"{sum(_capas):.0f} MB"
COMPRIMIDA = f"{int(IMG.split()[0]) - sum(_capas):.0f} MB"
BASE = f"{sum(_capas) - _mb(PIP.replace(' ', '')) - sum(c for c in _capas[:4]):.0f} MB"
CTX = num(r"metería ≈ ([\d.]+ GB)", L("pc imagen"))
BUILD = num(r"^real ([\d.]+)", L("p1 build"))
REBUILD = num(r"^real ([\d.]+)", L("p1 cache"))
IDX_S = num(r"en ([\d.]+) s \(corpus", L("p2 indexar"))
SKIP = num(r"no construí nada \(([\d.]+) s\)", L("p2 otra vez")) + " s"
_mem = L("p3 memoria")
ANON = num(r"anon (\d+) MiB", _mem)
FILE = num(r"file (\d+) MiB", _mem)
MEM = f"≈ {int(ANON) / 1024:.2f} GiB propios (más {FILE} MiB del archivo del modelo, que el kernel puede soltar)"
LLM_S = num(r"^real ([\d.]+)", L("p3 llm"))
_tt = L("p3 ttft")
TT_TOK = num(r"prompt de ([\d,]+) tokens", _tt)
TT_MAC = num(r"Metal\): .*?mediana (\d+) ms", _tt)
TT_CON = num(r"CPU\): .*?mediana (\d+) ms", _tt)
PF_MAC = round(int(TT_TOK.replace(",", "")) / int(TT_MAC) * 1000)
PF_CON = round(int(TT_TOK.replace(",", "")) / int(TT_CON) * 1000)
UP_S = num(r"^real ([\d.]+)", L("p4 up"))
_dif = L("p5 diferencias")
N_PREG = num(r"^(\d+) preguntas", _dif)
CTX_DIF = num(r"(\d+) con otro contexto", _dif)
RESP_DIF = num(r"(\d+) con otra respuesta", _dif)
P95_MAC = num(r"primer token \(mac.*?p95 (\d+) ms", _dif)
P95_CON = num(r"primer token \(contenedor.*?p95 (\d+) ms", _dif)
SOBRE_CON = num(r"primer token \(contenedor.*?(\d+ de \d+) pasan de 2,500", _dif)
P50_CON = num(r"primer token \(contenedor.*?p50 (\d+) ms", _dif)
_ex = L("p5 examen")
EXACT = num(r"exactitud +(\d+/\d+ → \d+/\d+)", _ex)
RECALL = num(r"recall +([\d.]+% → [\d.]+%)", _ex)
_ctx_oom = F("ctx ps")

N = {"IMG": IMG, "CTX": CTX, "SKIP": SKIP, "MEM": f"≈ {int(ANON) / 1024:.2f} GiB", "DIFCTX": CTX_DIF}


def llenar(t: str) -> str:
    for k, v in N.items():
        t = t.replace(f"§{k}§", v)
    assert "§" not in t, t
    return t


sys.path.insert(0, str(SOL))
from conceptos import C  # noqa: E402

for c in C:
    for k in ("def", "analogia", "importa", "trampa"):
        c[k] = llenar(c[k])

V = "python verificar.py"
e = {
    "id": "empaquetado", "patron": "llm", "rama": "rag", "etapa": "contenedor", "num": 10,
    "titulo": "Empaquetado (Docker)", "nav": "Empaquetado (Docker)",
    "pregunta": "¿Cómo metes el asistente en contenedores sin que cambie lo que contesta: una imagen que solo lleva el código, el índice como un dato en su volumen, el LLM con un límite de memoria que sale de una cuenta, una API que solo recibe preguntas cuando está lista de verdad, y las llaves fuera de todo lo que se copia?",
    "version": "2026-12-14",
}

e["mapa"] = {
    "resumen": "Hasta aquí, el asistente corría en tu Mac: tu Python, tus paquetes, tus carpetas, tus variables. Esta estación lo mete en <b>contenedores</b>, que es como se mueve a cualquier otra máquina (el CI, el clúster de C11) sin que cambie lo que contesta. La API va en una <b>imagen</b> que solo lleva el código y sus bibliotecas, con la base fijada por <b>digest</b>, las bibliotecas en su propia <b>capa</b>, un <b>usuario sin privilegios</b> y un <b>.dockerignore</b> que deja fuera los modelos y las llaves. El <b>índice</b> es un dato: lo construye un <b>trabajo de una vez</b> en un <b>volumen</b>, y no lo vuelve a construir si el corpus no cambió (<b>idempotente</b>). El <b>LLM</b> corre en la imagen oficial de llama.cpp con los pesos montados de solo lectura y un <b>límite de memoria</b> que sale de la cuenta de la caché KV. La API arranca solo cuando el LLM está sano y el índice terminó, y su <b>healthcheck</b> le pregunta a <code>/listo</code>, que revisa lo que de verdad falla (la llave, la dirección del LLM, la ventana, el índice vigente y abierto). El LLM vive en una <b>red interna</b> sin salida, la API solo escucha en tu Mac y las <b>llaves llegan al arrancar</b>. Al final, el examen de la estación 9 compara el contenedor con tu Mac.",
    "entra": [
        "lo que dejaron las estaciones 5 a 9, ya hecho en <code>pipeline/</code>: el índice (BM25 y vectores de e5), el retrieval con el reranker, la API con citas y el examen con su juez",
        "la API, que ahora lee la dirección y la llave del LLM del entorno (<code>LLM_URL</code>, <code>LLM_CLAVE</code>, <code>LLM_ALIAS</code>) y tiene <code>GET /listo</code>, que llama a tu <code>listo.py</code>",
        "dos imágenes base por digest: la de llama.cpp (el servidor del LLM) y <code>python:3.13-slim</code>",
        "Docker Desktop en tu Mac: Linux en una máquina virtual ARM, sin acceso a la GPU",
    ],
    "sale": [
        "<code>Dockerfile</code> y <code>.dockerignore</code>: la imagen <code>dojo-rag/api:1</code>, sin modelos, índice ni llaves",
        "<code>pipeline/indexar.py</code>: el trabajo que construye el índice en su volumen, con su huella, y mueve el alias",
        "<code>pipeline/listo.py</code>: lo que decide si la API puede recibir preguntas",
        "<code>compose.yaml</code>: el LLM, el índice y la API, con sus límites, sus redes, su orden de arranque y sus llaves; lo que en producción se escribe para Kubernetes",
    ],
    "escala": [
        {"que": "La imagen", "ref": "la misma, construida en el CI para linux/amd64 y subida a un registry con su digest", "taller": f"<code>dojo-rag/api:1</code> en tu Docker, linux/arm64, {IMG}"},
        {"que": "El LLM", "ref": "vLLM en la GPU de la plataforma de modelos, compartido por varios equipos", "taller": f"llama.cpp en CPU, en un contenedor con 4 GiB: primer token ≈ {TT_CON} ms con {TT_TOK} tokens (en tu Mac con Metal, ≈ {TT_MAC})"},
        {"que": "El índice", "ref": "≈ 11.5 GB de vectores, construido en un job aparte y guardado en un disco que montan las réplicas", "taller": f"152 chunks en un volumen de Docker, construido en {IDX_S} s"},
        {"que": "Dónde corre", "ref": "Kubernetes: varias réplicas de la API detrás de un balanceador", "taller": "un compose con una réplica de cada cosa"},
        {"que": "Las llaves", "ref": "un gestor de secretos que las rota y las inyecta al arrancar", "taller": "<code>llm.env</code> y <code>rag.env</code>, fuera de la imagen y de git"},
    ],
}

e["precalculos"] = {
    "intro": "Antes de escribir el Dockerfile, tres cuentas de servilleta: qué entra a la imagen, cuánta memoria pide el LLM y si una CPU alcanza para el primer token.",
    "cuentas": [
        {"id": "imagen", "pregunta": "¿Qué va dentro de la imagen y qué no?",
         "formula": "lo que cambia con el código va en la imagen; lo que cambia con otro ritmo (los datos, los modelos, las llaves) se monta o llega al arrancar. Peso de la carpeta = modelos + entorno virtual + lo demás",
         "ref": {"cuenta": "7.5 M chunks × 384 dimensiones × 4 bytes de vectores, más un modelo de ≈ 16 GB en la plataforma", "valor": "≈ 11.5 GB de índice y ≈ 16 GB de pesos: dentro de la imagen, cada corpus nuevo sería una imagen de > 27 GB"},
         "taller": {"cuenta": "los cuatro modelos y el entorno virtual de tu carpeta", "valor": f"≈ {CTX} que no deben entrar; la imagen ocupa {IMG} en disco: {CAPAS} de capas (Debian y Python ≈ {BASE}, las bibliotecas {PIP}) más su copia comprimida"},
         "decide": "La imagen lleva el código y sus bibliotecas, y nada más. Los modelos se montan de solo lectura, el índice vive en un volumen que llena un trabajo aparte y las llaves llegan con <code>env_file</code>. Así la misma imagen sirve con cualquier índice, y un corpus nuevo no pide imagen nueva.",
         "conceptos": ["imagen", "contexto", "volumen"],
         "comprueba": cmd("python -c \"import json, os; …\"   # lo que pesa tu carpeta", L("pc imagen"))},
        {"id": "memoria", "pregunta": "¿Cuánta memoria le das al contenedor del LLM?",
         "formula": "memoria ≈ pesos + caché KV + buffers de cálculo; caché KV = tokens de contexto × capas × 2 (K y V) × cabezas KV × dimensión por cabeza × bytes por número",
         "ref": {"cuenta": "un modelo de 8 B en FP16 (32 capas, 8 cabezas KV de 128) con 8 peticiones de 8,192 tokens (supuestos)", "valor": "≈ 16 GB de pesos + 8 GiB de caché ≈ 25 GB: una GPU de 48 GB de la plataforma, no un contenedor en una máquina compartida"},
         "taller": {"cuenta": "Qwen3 0.6B en Q8_0 (28 capas, 8 cabezas KV de 128) con 8,192 tokens de contexto", "valor": "≈ 610 MiB de la copia de los pesos reacomodada para la CPU + 896 MiB de caché KV + ≈ 36 MiB de buffers ≈ 1.5 GiB propios, más 767 MiB del archivo de pesos mapeado ≈ 2.3 GiB. Un límite de 4 GiB deja margen; con 32,768 tokens, la caché sola son 3.5 GiB"},
         "decide": "El límite sale de la cuenta, con margen, y se mide. Sin límite, un LLM que crece se come la memoria de toda la máquina virtual; con uno que no alcanza, el kernel lo mata a la primera petición larga. Subir el contexto es subir la memoria en la misma proporción. Y la cuenta incluye lo que el servidor guarda por su cuenta: llama-server trae una caché de prompts en RAM de hasta 8,192 MiB por omisión (<code>--cache-ram</code>), que en un contenedor de 4 GiB lo mata a media corrida; <code>llm.env</code> la apaga.",
         "conceptos": ["oom"],
         "comprueba": cmd("python -c \"n_ctx, capas, kv, dim, b = 8192, 28, 8, 128, 2; …\"", L("pc memoria"), "Medido en el paso 3, dentro del contenedor.")},
        {"id": "cpu", "pregunta": "¿Alcanza una CPU para el primer token?",
         "formula": "primer token ≈ tokens del prompt ÷ velocidad de prefill (tokens por segundo)",
         "ref": {"cuenta": "≈ 4,000 tokens de prompt en los ≈ 2,200 ms que le quedan al LLM de los 2,500 del primer token (estación 8)", "valor": "≥ ≈ 1,800 tokens/s de prefill: una GPU"},
         "taller": {"cuenta": f"{TT_TOK} tokens, medidos en tu Mac (Metal) y en el contenedor (CPU)", "valor": f"≈ {PF_MAC:,} tokens/s con Metal contra ≈ {PF_CON:,} en el contenedor: con 4,000 tokens, ≈ {4000 / PF_CON:.1f} s solo de prefill"},
         "decide": "Docker en una Mac no ve la GPU: el mismo modelo, en el contenedor, es ≈ " + f"{int(TT_CON) / int(TT_MAC):.1f}" + " veces más lento en el primer token. Para el dojo alcanza (los prompts son cortos); para C11 el LLM no va en este compose: va en la plataforma de modelos, con GPU, y la API solo cambia su <code>LLM_URL</code>.",
         "conceptos": ["plataforma"],
         "comprueba": cmd("python .taller/ttft.py …   # en tu Mac y dentro del contenedor", L("p3 ttft"), "Medido en el paso 3.")},
    ],
}

e["conceptos"] = C

e["mundo"] = {
    "resumen": "El kit trae el marketplace ficticio del caso el <b>23 de noviembre a las 16:00</b>, con lo que dejaron las estaciones 2 a 9: el corpus de <b>152 chunks de 105 documentos</b>, el directorio de <b>14 personas</b> con su llave, el golden set <b>golden-v2</b>, las calificaciones para el juez y, ya hecho en <code>pipeline/</code>, el retrieval, la <b>API con citas</b> y el <b>examen</b> de la estación 9. Nuevo: la API lee la dirección y la llave del LLM del entorno y tiene <code>GET /listo</code>; <code>mundo/imagenes.py</code> baja las dos imágenes base por digest; y vienen <code>llm.env</code> y <code>rag.env</code>, con la misma llave para el LLM en su contenedor y para la API. Tú escribes el empaque: <code>Dockerfile</code>, <code>.dockerignore</code>, <code>compose.yaml</code>, <code>indexar.py</code> y <code>listo.py</code>.",
    "trae": [
        {"que": "mundo/entrada/", "detalle": "El corpus, el directorio, el golden set y las calificaciones de las estaciones anteriores."},
        {"que": "Los modelos", "detalle": "<code>mundo/modelos.json</code> con e5, el reranker, Qwen3 0.6B (el LLM de la API) y Qwen3 4B (el juez), cada uno con su revisión y su sha256; <code>mundo/modelos.py</code> los baja una vez (≈ 3.9 GB). Si ya hiciste la estación 9, <code>DOJO_MODELOS=/ruta/a/su/modelo</code> los enlaza sin bajarlos otra vez."},
        {"que": "Las imágenes", "detalle": "<code>mundo/imagenes.py</code> baja <code>ghcr.io/ggml-org/llama.cpp:server-b12767</code> y <code>python:3.13-slim</code>, cada una por su digest, y escribe en <code>.env</code> la plataforma de tu Docker (linux/arm64 en una Mac con chip Apple)."},
        {"que": "Los servidores de tu Mac", "detalle": "<code>mundo/servidor.py</code> arranca el LLM (9931) y el juez (9933) en tu Mac, con Metal; <code>mundo/api.py</code>, la API fuera de Docker (9932). Sirven para medir contra el contenedor y para la base del examen."},
        {"que": "verificar.py y romper.py", "detalle": "Los 8 checks de la estación (de <code>mundo</code> a <code>examen</code>; <code>--rapido</code> corre todos menos el examen) y las 6 fallas: el LLM en localhost, la llave rotada en un solo lado, el contexto que no cabe, el corpus nuevo, config.yaml sin reconstruir y otra API en el puerto."},
    ],
    "tu_pipeline": [
        {"archivo": "Dockerfile", "hace": "Paso 1: la base por digest, las bibliotecas antes del código, el usuario 10001 y sus carpetas, el HEALTHCHECK a /listo y uvicorn en 0.0.0.0:9932."},
        {"archivo": ".dockerignore", "hace": "Paso 1: todo fuera, y solo entra lo que la imagen necesita."},
        {"archivo": "pipeline/indexar.py", "hace": "Paso 2: huella(), actual() e indexar(): construir solo si cambió la huella, y mover el alias."},
        {"archivo": "pipeline/listo.py", "hace": "Paso 4: revisar() con cuatro revisiones (modelos, índice, LLM, llaves) que nunca lanzan."},
        {"archivo": "compose.yaml", "hace": "Pasos 2 a 4: indexar y su volumen; el LLM con su límite y su healthcheck; la API con su orden de arranque, su puerto, sus redes y sus llaves."},
    ],
    "requisitos": [
        "Docker Desktop (se probó con Docker 29.2 y Compose 5.0) con 8 GB o más para su máquina virtual, y ≈ 2.5 GB libres para las imágenes y la caché de build",
        "Python 3.12 o más nuevo en tu Mac (se probó con 3.14.3) y ≈ 4 GB para los modelos",
        "llama.cpp 1.1.0 o más nuevo en tu Mac (<code>brew install llama.cpp</code>) para el juez y la base del examen",
        "Internet para el <code>pip install</code>, las imágenes y los modelos, una vez; después, nada",
        "Las estaciones 8 y 9 ayudan, pero no hacen falta: el kit trae su API y su examen",
    ],
    "sustituciones": [
        {"nube": "Un registry de imágenes (ECR, Artifact Registry) donde el CI sube cada imagen con su digest", "local": "la imagen se queda en tu Docker, con el nombre <code>dojo-rag/api:1</code>", "diferencia": "En C11 la API se despliega por digest, no por etiqueta: así se sabe qué bytes corren. Subir a un registry es un <code>docker push</code> más; el contenido de la imagen es el mismo."},
        {"nube": "vLLM en la GPU de la plataforma de modelos (estación 7, la de IA Privada)", "local": "llama.cpp en CPU, en un contenedor de la pila", "diferencia": f"El LLM del dojo cabe en 4 GiB y corre en CPU: primer token ≈ {int(TT_CON) / int(TT_MAC):.1f} veces más lento que en tu Mac. En C11 la API solo cambia <code>LLM_URL</code>; el contenedor del LLM no existe en su compose."},
        {"nube": "Kubernetes con varias réplicas de la API, un balanceador y readiness probes", "local": "un compose con una réplica de cada servicio y su healthcheck", "diferencia": "Las mismas ideas con otro nombre: el healthcheck a /listo es la readiness probe, depends_on es el orden de arranque y mem_limit es el límite del pod. Llevar esto a un clúster se practica en la estación Kubernetes del caso C01."},
        {"nube": "Un gestor de secretos que rota las llaves y las inyecta al arrancar", "local": "<code>llm.env</code> y <code>rag.env</code>, fuera de la imagen y de git", "diferencia": "Rotar es cambiar el archivo y recrear el contenedor. En C11 el mismo secreto lo leen los dos servicios del mismo lugar, así no se puede rotar en uno solo."},
        {"nube": "El índice en un disco de red que montan las réplicas, construido por un job", "local": "un volumen de Docker que llena el servicio <code>indexar</code>", "diferencia": "La misma regla: el índice es un dato, se construye aparte y la API lo monta de solo lectura. Cambiarlo sin reiniciar la API es la estación 11."},
    ],
    "arranque": "unzip rag-empaquetado.zip && cd rag-empaquetado\npython3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\npython mundo/imagenes.py\npython mundo/modelos.py\npython mundo/crear.py",
    "python": "python",
}

G = []
G.append(dict(n=0, id="mundo", titulo="Levantar el mundo", objetivo="Docker funcionando, las dos imágenes base por digest, los cuatro modelos con su sha256 y el almacén del 23 a las 16:00.",
    conceptos=["contenedor", "plataforma", "digest"],
    explica="Son los paquetes de las estaciones anteriores y dos cosas nuevas: Docker y las imágenes. <code>mundo/imagenes.py</code> pregunta a Docker su plataforma (la de su máquina virtual, no la de macOS) y la escribe en <code>.env</code>, y baja las dos imágenes base por su digest: la de llama.cpp, que corre el LLM, y la de Python, que es la base de tu Dockerfile. <code>mundo/modelos.py</code> baja los cuatro modelos y <code>mundo/crear.py</code> arma el almacén y el índice de tu Mac (el de la API fuera de Docker; el contenedor va a construir el suyo).",
    codigo=[],
    comandos=[
        cmd("python3 -m venv .venv && source .venv/bin/activate\npip install -r requirements.txt\nllama-server --version\ndocker version && docker compose version", L("p0 venv"), "Desde aquí, cada terminal nueva necesita <code>source .venv/bin/activate</code>. Docker Desktop tiene que estar abierto."),
        cmd("python mundo/imagenes.py", L("p0 imagenes"), "La etiqueta (<code>server-b12767</code>) es para leerla; el digest es lo que se baja. La imagen de llama.cpp trae el servidor compilado para CPU."),
        cmd("python mundo/modelos.py", L("p0 modelos", sin=r"(copiado|enlazado) de"), "Una sola vez, con internet (≈ 3.9 GB). Si un sha256 no coincide, el archivo no se guarda."),
        cmd("python mundo/crear.py", L("p0 crear")),
        cmd(f"{V} mundo", L("p0 verificar")),
        cmd(f"{V} imagen", L("p0 esqueleto"), "Es lo esperado: tus cinco archivos todavía son el esqueleto. Cada check se pone en verde en su paso."),
    ],
    verifica="<code>verificar.py mundo</code> en verde.",
    ojo="<code>modelo/</code>, <code>almacen/</code>, <code>indices/</code> y <code>corridas/</code> no van en el .zip, ni en git, ni en ninguna imagen. Y <code>llm.env</code>/<code>rag.env</code> tampoco en git: traen llaves."))

G.append(dict(n=1, id="imagen", titulo="La imagen de la API", objetivo="Un Dockerfile que construye <code>dojo-rag/api:1</code> con el código y sus bibliotecas, sin modelos, índice ni llaves, que corre sin privilegios y que dice si está lista.",
    conceptos=["imagen", "capas", "digest", "contexto", "no-root", "healthcheck"],
    explica="El <b>.dockerignore</b> va primero: con <code>*</code> no entra nada al build context, y con <code>!</code> se abre solo lo necesario (requirements.txt, config.yaml, los <code>.py</code> de pipeline/ y dos archivos de mundo/). El <b>Dockerfile</b> parte de <code>python:3.13-slim</code> por digest; copia <code>requirements.txt</code> y corre <code>pip install</code> antes de copiar el código, así un cambio de código reusa la capa de las bibliotecas; crea el usuario 10001 y le da <code>/app/indices</code> y <code>/app/cache</code> (un volumen nuevo hereda el dueño de esa carpeta); y termina con <code>USER 10001</code>, un <b>HEALTHCHECK</b> que le pregunta a <code>/listo</code> con el Python que ya trae la imagen (la base slim no trae curl) y el <code>CMD</code> en forma exec (con corchetes: uvicorn es el proceso 1 y recibe el aviso de apagado). uvicorn escucha en <code>0.0.0.0</code>: dentro del contenedor, 127.0.0.1 solo lo ve el propio contenedor.",
    codigo=[txt(".dockerignore", "Todo fuera; solo entra lo que se abre con «!»."), txt("Dockerfile")],
    comandos=[
        cmd("docker build --no-cache -t dojo-rag/api:1 .", L("p1 build"), f"Desde cero, {BUILD} s: casi todo es <code>pip install</code>."),
        cmd("docker image ls dojo-rag/api:1\ndocker history dojo-rag/api:1", L("p1 tamano"), f"{IMG} en disco: Docker cuenta las capas descomprimidas ({CAPAS}) y también su copia comprimida ({COMPRIMIDA}). Por capas: Debian y Python ≈ {BASE}, las bibliotecas {PIP} (onnxruntime y numpy son casi todo), tu código ≈ 200 kB."),
        cmd("docker run --rm --entrypoint sh dojo-rag/api:1 -c 'id; ls /app; …'", L("p1 adentro"), "Corre como 10001, y <code>/app/indices</code> y <code>/app/cache</code> existen vacías y son suyas."),
        cmd("echo '# un cambio de código' >> pipeline/prueba.py\ndocker build --progress=plain -t dojo-rag/api:1 .", L("p1 cache"), f"Un cambio de código: {REBUILD} s. Los pasos 1 a 7 salen de la caché (CACHED); solo se rehace el 8, la copia de <code>pipeline/</code>."),
        cmd(f"{V} imagen", L("p1 verificar")),
    ],
    verifica="<code>verificar.py imagen</code> en verde: la base por digest, las bibliotecas antes del código, USER numérico, HEALTHCHECK a /listo, CMD exec en 0.0.0.0:9932, un .dockerignore que deja fuera modelos, llaves y entornos, y la imagen con tus archivos de hoy adentro (el mismo sha256), sin nada de más.",
    ojo="El check compara el sha256 de tus archivos con los de dentro de la imagen: si cambias código o <code>config.yaml</code> y no reconstruyes, el contenedor sigue corriendo lo de antes. <code>docker compose up</code> no reconstruye solo; <code>docker compose up --build</code>, sí.",
    en_pagina={"conceptos": ["imagen", "capas", "digest", "contexto", "no-root", "healthcheck"], "precalculos": ["imagen"]}))

G.append(dict(n=2, id="indice", titulo="El índice, un dato en su volumen", objetivo="<code>indexar.py</code> y el servicio <code>indexar</code>: construir el índice una vez en un volumen, no volver a construirlo si el corpus no cambió, y que la API lo monte de solo lectura.",
    conceptos=["volumen", "trabajo", "idempotente"],
    explica="La <b>huella</b> de un índice es lo que decide si sirve hoy: la versión y el sha256 del corpus, el modelo de embeddings y su revisión, y la dimensión. <code>actual()</code> lee la del índice al que apunta el alias c11; <code>indexar()</code> la compara con la de hoy: si es igual, no hace nada; si otro índice del volumen ya la tiene (el corpus volvió a una versión anterior), regresa el alias a él; si no, construye uno nuevo al lado con el código de la estación 5, le escribe su <code>huella.json</code> y mueve el alias. Nunca toca el que está sirviendo. En <code>compose.yaml</code>, <code>indexar</code> es la misma imagen con otro comando, monta el almacén y e5 de solo lectura, escribe en el volumen <code>indices</code> y tira su caché de embeddings al terminar (<code>tmpfs</code>).",
    codigo=[py("pipeline/indexar.py"),
            txt("compose.yaml", "Lo de este paso: la imagen compartida, el servicio indexar y el volumen.", "yaml",
                trozo("compose.yaml", "name:", "services:") + "\n\nservices:\n" + trozo("compose.yaml", "  indexar:", "  api:") + "\n" + trozo("compose.yaml", "volumes:"))],
    comandos=[
        cmd("docker compose run --rm indexar", L("p2 indexar"), f"Desde cero: {IDX_S} s en el contenedor (los 152 chunks pasan por e5 en CPU)."),
        cmd("docker compose run --rm indexar", L("p2 otra vez"), "Otra vez: la huella es la misma y no construye nada."),
        cmd("docker volume ls\ndocker run --rm -v rag-c11_indices:/i:ro … ls -ln /i; cat …/huella.json", L("p2 volumen"), "El volumen vive fuera de cualquier contenedor. Todo es del usuario 10001."),
        cmd(f"{V} indice", L("p2 verificar"), "El check usa un volumen de prueba: desde cero, otra vez, con un corpus que cambió un chunk (construye otro y mueve el alias) y de vuelta al de hoy (el alias regresa sin construir)."),
    ],
    verifica="<code>verificar.py indice</code> en verde: construye desde cero, no construye otra vez con el mismo corpus, construye al lado con otro y no borra el anterior, regresa sin construir, y la API monta el mismo volumen de solo lectura y espera a que indexar termine bien.",
    ojo="La API de esta estación abre el índice una vez, al arrancar. Si el alias se mueve con la API arriba, ella sigue sirviendo el índice anterior hasta reiniciarla: <code>/listo</code> lo detecta y dice que no. Cambiar de índice sin cortar el servicio es la estación 11.",
    en_pagina={"conceptos": ["volumen", "trabajo", "idempotente"], "precalculos": []}))

G.append(dict(n=3, id="llm", titulo="El LLM en su contenedor", objetivo="El servicio <code>llm</code>: la imagen oficial de llama.cpp con los pesos de solo lectura, sin root, sin puerto, con un límite de memoria que sale de la cuenta y un healthcheck.",
    conceptos=["oom", "plataforma"],
    explica="La imagen de llama.cpp no se construye: se usa por digest (<code>${IMG_LLM}</code> en <code>.env</code>). llama-server lee su configuración de variables <code>LLAMA_ARG_*</code> (el modelo, el contexto, cuántas peticiones a la vez, sin modo de razonamiento y sin la caché de prompts en RAM) y su llave de <code>LLAMA_API_KEY</code>; todas llegan de <code>llm.env</code>. Los pesos se montan de solo lectura en <code>/modelos</code>. La imagen corre como root si no se le dice: <code>user: \"10001\"</code>. No publica puerto: solo la API le habla, por la red interna. <code>mem_limit: 4g</code> sale del precálculo «memoria». Su healthcheck le pregunta a <code>/health</code> (sin llave): para el LLM, «vivo» basta, porque quien revisa que de verdad conteste con la llave es el <code>/listo</code> de la API.",
    codigo=[txt("compose.yaml", "Lo de este paso: el servicio llm.", "yaml", "services:\n" + trozo("compose.yaml", "  llm:", "  indexar:"))],
    comandos=[
        cmd("docker compose up -d --wait llm\ndocker compose ps llm", L("p3 llm"), f"Sano en {LLM_S} s: carga 805 MB de pesos y reserva la caché KV. Sin puertos."),
        cmd("docker stats --no-stream rag-c11-llm-1\ndocker compose exec llm … /sys/fs/cgroup/memory.stat", L("p3 memoria"), f"La cuenta del precálculo, medida: {ANON} MiB propios (pesos reacomodados para la CPU, caché KV y buffers) y {FILE} MiB del archivo del modelo mapeado, que el kernel puede soltar si falta. <code>docker stats</code> suma las dos."),
        cmd("docker compose exec llm sh -c 'curl … /props; curl … /v1/models; curl … /health'", L("p3 props"), "Sin llave, <code>/v1/models</code> da 401; <code>/health</code> contesta a cualquiera. Por eso su healthcheck no prueba la llave."),
        cmd("python mundo/servidor.py arrancar llm", L("p3 mac")),
        cmd("python .taller/ttft.py 'tu Mac'\ndocker compose run --rm --no-deps … api … 'el contenedor'", L("p3 ttft"), f"El mismo modelo con el mismo prompt: {TT_MAC} ms con Metal, {TT_CON} ms en el contenedor. Docker en una Mac no ve la GPU."),
        cmd("docker compose exec llm cat /sys/fs/cgroup/memory.peak", L("p3 pico"), "El pico, después de las preguntas largas: lo que el límite tiene que aguantar."),
        cmd(f"{V} llm", L("p3 verificar")),
    ],
    verifica="<code>verificar.py llm</code> en verde: la imagen por digest, sus variables desde llm.env, los pesos de solo lectura (desde dentro no se puede escribir), sin root, sin puerto, con un límite de 2 a 6 GiB que no está por llenarse, sano y con la ventana de 8,192.",
    ojo="Esta estación se probó primero con la caché de prompts prendida, con 3 GiB y luego con 4: las dos veces, en el examen del paso 5, el kernel mató al LLM (<code>docker events</code>: <code>oom</code> y <code>die 137</code>) y varias preguntas seguidas salieron vacías. El healthcheck no lo vio a tiempo y compose lo reinició solo; lo vio el examen. Además, Docker en una Mac corre una máquina virtual Linux: <code>docker stats</code> muestra lo que usa cada contenedor dentro de esa máquina, y como límite su <code>mem_limit</code> (o, sin límite, toda la memoria de la máquina virtual, que Docker Desktop reparte en Settings → Resources). Si a la máquina virtual le das 4 GB, el LLM de 4 GiB y la API no caben juntos; y si le das casi toda la memoria de tu Mac, tu Mac se queda sin ella (con 16 GB, 8 para Docker es un buen punto).",
    en_pagina={"conceptos": ["oom", "plataforma"], "precalculos": ["memoria", "cpu"]}))

G.append(dict(n=4, id="listo", titulo="Lista de verdad: orden, red y llaves", objetivo="<code>listo.py</code> y el servicio <code>api</code>: arranca cuando el LLM está sano y el índice terminó, solo recibe preguntas cuando está lista, solo escucha en tu Mac, y las llaves llegan al arrancar.",
    conceptos=["listo", "compose", "dns-servicio", "red-interna", "puerto", "secretos"],
    explica="<code>revisar()</code> hace cuatro revisiones en orden y nunca lanza: <b>modelos</b> (e5 y el reranker con su tamaño), <b>índice</b> (el alias con su huella, que sea la de hoy y que sea el que la API tiene abierto: si no, «reiníciala»), <b>LLM</b> (lista sus modelos con la llave y el tiempo de <code>empaque.timeout_s</code>, y su ventana es de al menos <code>ventana_min</code>; un 401 dice «la llave no es la del servidor») y <b>llaves</b> (tokens.json y el directorio se leen). <code>GET /listo</code> da 200 o 503 con el detalle. En <code>compose.yaml</code>, la API monta el almacén de solo lectura (las llaves de las personas se revocan sin reconstruir), arranca después del LLM sano y de indexar terminado, publica solo <code>127.0.0.1:9932</code>, está en la red interna (para hablarle al LLM por su nombre, <code>http://llm:8080</code>) y en otra con salida (para publicar su puerto), y recibe <code>LLM_URL</code>, <code>LLM_CLAVE</code> y <code>LLM_ALIAS</code> de <code>rag.env</code>.",
    codigo=[py("pipeline/listo.py"), txt("compose.yaml", "El archivo completo: la API, sus redes y su orden de arranque, junto con lo de los pasos 2 y 3.", "yaml")],
    comandos=[
        cmd("docker compose up -d --build --wait\ndocker compose ps -a", L("p4 up"), f"La pila completa en {UP_S} s: indexar termina (código 0), el LLM ya estaba sano y la API arranca y queda sana."),
        cmd("curl -s 127.0.0.1:9932/listo | python -m json.tool", L("p4 listo")),
        cmd("python pipeline/preguntar.py --persona elena.cruz@marketplace.test \"¿En cuánto tiempo se reembolsa un cobro duplicado?\"", L("p4 pregunta"), "La misma API de la estación 8, ahora en el contenedor: el reranker y el LLM corren en CPU."),
        cmd("docker compose exec api python -c '… llm.Cliente(clave=\"otra\").modelos()'\ndocker compose exec api python pipeline/listo.py", L("p4 llave mala"), "Con otra llave, el LLM contesta 401; con la de <code>rag.env</code>, las cuatro revisiones pasan."),
        cmd("docker compose ps api\ndocker compose exec llm curl https://huggingface.co\ncurl 127.0.0.1:8080/health", L("p4 red"), "La API, solo en 127.0.0.1. El LLM no resuelve ni un nombre de internet, y desde tu Mac no se llega a él."),
        cmd(f"{V} listo red secretos", L("p4 verificar"), "secretos agrega una llave de prueba a <code>almacen/tokens.json</code>, pregunta con ella y la quita: entra y sale sin reconstruir ni reiniciar."),
    ],
    verifica="<code>verificar.py listo red secretos</code> en verde: /listo dice que no en 8 casos (sin alias, corpus de ayer, índice abierto viejo, error, 401, sin LLM, ventana corta, sin llaves) y que sí en el contenedor; la API espera al LLM sano y a indexar; red interna sin salida; la API solo en 127.0.0.1; ninguna llave en compose.yaml ni en la imagen; y revocar funciona sin reiniciar.",
    ojo="<code>docker compose up --wait</code> espera a que todo diga «healthy», pero un healthcheck se revisa cada 5 s y solo cambia de estado después de 3 fallas seguidas: durante ≈ 15 s, un contenedor que ya no sirve sigue diciendo que sí. Antes de confiar, pregúntale a <code>/listo</code>.",
    en_pagina={"conceptos": ["listo", "compose", "dns-servicio", "red-interna", "puerto", "secretos"], "precalculos": []}))

G.append(dict(n=5, id="examen", titulo="El mismo examen, en el contenedor", objetivo="Correr el examen de la estación 9 contra la API en tu Mac (la base) y contra el contenedor, y que el gate diga que el contenedor no es peor.",
    conceptos=["contenedor"],
    explica="El gate de la estación 9 compara una corrida con la base vigente, pregunta por pregunta. La <b>base</b> es la API fuera de Docker, con el LLM de tu Mac (Metal): la que ya pasó el gate. La <b>candidata</b> es el contenedor. Lo que cambia entre las dos es solo el empaque: el LLM corre en CPU (otras operaciones de punto flotante, así que alguna respuesta puede cambiar), el reranker y e5 también, y el índice lo construyó otro proceso con el mismo código. El manifiesto de cada corrida guarda dónde contestó la API (<code>api.donde</code>: «mac» o «contenedor»).",
    codigo=[],
    comandos=[
        cmd("python mundo/servidor.py arrancar", L("p5 servidores"), "El LLM y el juez en tu Mac."),
        cmd("docker compose rm -sf api\npython mundo/api.py arrancar", L("p5 api mac"), "Las dos APIs usan el puerto 9932: una a la vez. El contenedor se quita (<code>rm -sf</code>: lo para y lo borra); <code>docker compose up</code> lo crea de nuevo más adelante."),
        cmd("python pipeline/juez.py calibrar", L("p5 calibrar")),
        cmd("python pipeline/correr.py mac && python pipeline/juez.py mac && python pipeline/gate.py promover mac", L("p5 base"), "La base: la API en tu Mac."),
        cmd("python mundo/api.py parar\npython mundo/servidor.py parar llm\ndocker compose up -d --wait", L("p5 contenedor"), "El LLM de tu Mac ya no hace falta (el juez sí): apágalo antes. Con 16 GB, la máquina virtual de Docker, dos LLM y el juez juntos mandan tu Mac al swap, y todo se vuelve lento."),
        cmd("python pipeline/gate.py examen contenedor", L("p5 examen")),
        cmd("python -c \"import json; …\"   # qué cambió entre tu Mac y el contenedor", L("p5 diferencias"), f"{CTX_DIF} preguntas con otro contexto y {RESP_DIF} con otra respuesta, de {N_PREG}. El contexto cambia porque e5 y el reranker int8 dan números un poco distintos en Linux que en macOS, y los chunks casi empatados se reordenan; la respuesta, porque el LLM en CPU hace otras cuentas de punto flotante que con Metal. Por eso se compara con el gate y no con un diff. El primer token, solo en las preguntas que llaman al LLM: p95 {P95_CON} ms en el contenedor contra {P95_MAC} en tu Mac ({SOBRE_CON} pasan de 2,500; el gate da otra cifra porque cuenta las {N_PREG})."),
        cmd("docker compose exec llm cat /sys/fs/cgroup/memory.peak\ndocker inspect rag-c11-llm-1 --format '… RestartCount … OOMKilled'", L("p5 pico"), "El pico de memoria del LLM en todo el examen, y que no se reinició."),
        cmd(f"{V} examen", L("p5 verificar")),
        cmd(V, L("fin verificar")),
    ],
    verifica="<code>verificar.py examen</code> en verde: el contenedor contra la base de tu Mac pasa el gate.",
    ojo=f"El gate de la estación 9 no mira la latencia, y aquí importa: en el contenedor el primer token tiene p95 de ≈ {int(P95_CON) / 1000:.1f} s ({SOBRE_CON} preguntas pasan de 2,500 ms, el presupuesto de C11). Pasa el examen de calidad y no sería aceptable en producción con esta CPU; por eso en C11 el LLM vive en la plataforma, con GPU.",
    en_pagina={"conceptos": ["contenedor"], "precalculos": []}))
e["guiado"] = G

e["solo"] = {
    "reglas": [
        "Empieza con <code>python mundo/reiniciar.py</code>: baja la pila y borra el volumen del índice, guarda tus cinco archivos en <code>.respaldo/</code>, pone el esqueleto y vuelve a crear el mundo (los modelos y las imágenes de Docker se quedan).",
        "Sin GUION.md: solo los contratos de arriba de cada archivo y estos objetivos.",
        "Claude corre <code>verificar.py</code> y te dice qué falla; no te da código.",
    ],
    "objetivos": [
        {"n": 1, "objetivo": "Docker, las dos imágenes base por digest, los cuatro modelos y el almacén.", "check": "mundo"},
        {"n": 2, "objetivo": "Una imagen con el código y sus bibliotecas, sin nada más, que corre sin privilegios y revisa su salud contra /listo.", "check": "imagen", "pista": "Si cambias una línea de código, ¿qué capas se rehacen?"},
        {"n": 3, "objetivo": "Un trabajo que construye el índice en un volumen, solo cuando cambió el corpus o el modelo, y que la API monta de solo lectura.", "check": "indice", "pista": "¿Qué tiene que ser igual para que dos índices sean el mismo índice?"},
        {"n": 4, "objetivo": "El LLM en la imagen de llama.cpp, con los pesos de solo lectura, sin root, sin puerto y con un límite de memoria que sale de la cuenta.", "check": "llm", "pista": "¿Cuánto pesa la caché KV con 8,192 tokens?"},
        {"n": 5, "objetivo": "Una API que solo recibe preguntas cuando está lista de verdad, y que arranca después del LLM y del índice.", "check": "listo", "pista": "¿Qué puede estar mal con el proceso vivo y /health en 200?"},
        {"n": 6, "objetivo": "El LLM sin salida a internet y la API solo en tu Mac.", "check": "red"},
        {"n": 7, "objetivo": "Las llaves llegan al arrancar, en ningún archivo que se copie, y una llave de persona se revoca sin reconstruir.", "check": "secretos"},
        {"n": 8, "objetivo": "El examen en el contenedor pasa el gate contra la API de tu Mac.", "check": "examen"},
    ],
}


def falla(id_, titulo, tipo, historia, sintoma, hipotesis, confirma, arreglo, concepto, check):
    return dict(id=id_, titulo=titulo, tipo=tipo, historia=historia, sintoma=sintoma, hipotesis=hipotesis, confirma=confirma, arreglo=arreglo, concepto=concepto, check=check)


e["fallas"] = [
    falla("llm-localhost", "La API arranca y nunca queda lista", "config",
          "Alguien probó la API contra el LLM de su Mac y dejó en rag.env la URL que le funcionó: «en mi máquina sí jala».",
          "<code>docker compose ps</code> muestra la API «health: starting» el primer minuto y después «unhealthy». El proceso vive, pero <code>/listo</code> da 503 y <code>verificar.py listo</code> falla.",
          ["El LLM se cayó.", "La API busca al LLM donde no está.", "La llave cambió."],
          cmd("docker compose ps -a\ncurl -s 127.0.0.1:9932/listo", F("loc ps"), "El LLM está sano. Lo que falla es la revisión «llm» de la API: en el contenedor, 127.0.0.1 es la propia API."),
          "<code>LLM_URL=http://llm:8080/v1</code> en <code>rag.env</code> (el LLM por el nombre de su servicio) y <code>docker compose up -d --wait</code>, que recrea la API con su variable nueva.",
          "dns-servicio", "listo"),
    falla("llave-rotada", "El LLM está sano y cada pregunta falla con 401", "config",
          "Seguridad pidió rotar la llave del LLM. Alguien la cambió en llm.env y levantó la pila.",
          "El LLM dice «healthy» (su /health no pide llave). Cada pregunta termina en error y <code>/listo</code> da 503. <code>verificar.py secretos</code> falla.",
          ["El LLM no carga el modelo.", "La API y el LLM ya no tienen la misma llave.", "El índice está mal."],
          cmd("python verificar.py listo secretos", F("llave verificar"), "secretos lo dice directo: <code>LLAMA_API_KEY</code> y <code>LLM_CLAVE</code> no son la misma; y <code>/listo</code> da 503 en la revisión «llm»."),
          "La misma llave en <code>llm.env</code> (<code>LLAMA_API_KEY</code>) y en <code>rag.env</code> (<code>LLM_CLAVE</code>), y <code>docker compose up -d --wait</code>. Una llave que usan dos servicios se rota en los dos a la vez; en C11, los dos la leen del mismo secreto.",
          "secretos", "secretos"),
    falla("contexto-grande", "El LLM se reinicia solo, una y otra vez", "infra",
          "Para que «quepan más documentos», alguien subió el contexto del LLM en llm.env al máximo que acepta el modelo: 40,960 tokens.",
          "<code>docker compose ps</code> muestra el LLM con unos segundos arriba (a veces «Restarting (137)») aunque la pila lleva minutos, y la API «unhealthy». <code>verificar.py llm</code> falla.",
          ["El modelo está corrupto.", "Al LLM no le alcanza la memoria.", "La imagen de llama.cpp cambió."],
          cmd("docker compose ps -a\ndocker inspect rag-c11-llm-1 --format '{{.RestartCount}}'\ndocker events --since 60s --until 0s --filter container=rag-c11-llm-1 --filter event=oom --filter event=die", _ctx_oom, "En un minuto, el kernel lo mató varias veces (<code>oom</code> y luego <code>die 137</code>: 128 + 9, la señal SIGKILL) y compose lo volvió a levantar cada vez. El estado de <code>docker inspect</code> (OOMKilled, ExitCode) es solo del arranque actual, que todavía no truena; RestartCount sí cuenta los reinicios, y el porqué está en <code>docker events</code>. Con 40,960 tokens, la caché KV sola son ≈ 4.4 GiB: más que todo el límite."),
          "<code>LLAMA_ARG_CTX_SIZE=8192</code> y <code>docker compose up -d --wait</code>. Si de verdad hiciera falta más contexto, se rehace la cuenta del precálculo «memoria» y se sube <code>mem_limit</code> con ella, viendo si cabe en la máquina.",
          "oom", "llm"),
    falla("corpus-nuevo", "La API dice que no está lista desde que llegó el corpus de hoy", "mundo",
          "La ingestión de anoche trajo una política de reembolsos actualizada (corpus-2026-11-23). Nadie tocó la pila.",
          "<code>/listo</code> da 503 en la revisión «índice». <code>verificar.py listo</code> falla.",
          ["El volumen se borró.", "El índice del volumen es de otro corpus.", "El modelo de embeddings cambió."],
          cmd("docker compose up -d --wait\ndocker compose logs indexar | tail -1\ncurl -s 127.0.0.1:9932/listo   # solo la revisión «indice»", F("corpus indexar"), "indexar construyó el índice del corpus nuevo y movió el alias, pero la API tiene abierto el anterior: todavía no está lista. El «Healthy» de compose es de hace unos segundos (el ojo del paso 4); <code>/listo</code>, preguntado ahora, dice que no."),
          "<code>docker compose up -d --wait</code> (indexar vuelve a correr: construye el índice nuevo al lado y mueve el alias) y <code>docker compose restart api</code>, para que abra el nuevo. Cambiar de índice sin reiniciar es la estación 11.",
          "idempotente", "listo"),
    falla("config-sin-reconstruir", "Cambiaron config.yaml y el contenedor no se enteró", "config",
          "Para respuestas más completas, alguien subió llm.max_tokens a 512 en config.yaml y levantó la pila. Las respuestas siguen igual.",
          "Todo está sano y las respuestas no cambian. <code>verificar.py imagen</code> falla: el config.yaml de la imagen no es el de la carpeta.",
          ["El LLM ignora max_tokens.", "El contenedor corre otro config.yaml.", "La API tiene caché."],
          cmd("grep max_tokens config.yaml\ndocker compose exec api grep max_tokens config.yaml", F("cfg adentro")),
          "<code>docker compose up -d --build --wait</code>: config.yaml viaja dentro de la imagen y solo cambia al reconstruir (o se devuelve el valor de antes). Y un cambio de configuración pasa por el gate de la estación 9 como cualquier otro.",
          "imagen", "imagen"),
    falla("otra-api", "Todo contesta, pero no es tu contenedor", "infra",
          "Para comparar tiempos, alguien dejó arriba la API de su Mac (python mundo/api.py arrancar) y después levantó la pila.",
          "Las preguntas se contestan. <code>docker compose ps</code> muestra la API del contenedor sin arrancar y <code>verificar.py red</code> falla.",
          ["El contenedor de la API no arrancó.", "Otro proceso tiene el puerto 9932.", "La API se publicó en otra dirección."],
          cmd("docker compose ps -a\ncurl -s 127.0.0.1:9932/listo", F("otra ps"), "/listo contesta, pero desde tu Mac: el contenedor no pudo publicar su puerto."),
          "<code>python mundo/api.py parar</code> y <code>docker compose up -d --wait</code>. Antes de probar o examinar, se revisa qué contesta, no solo que conteste.",
          "puerto", "red"),
]

e["listo"] = [
    "La imagen de la API lleva el código y sus bibliotecas, nada más: la base por digest, las bibliotecas en su capa, un usuario sin privilegios y un healthcheck a /listo.",
    "El índice lo construye un trabajo en un volumen, solo cuando cambió su huella, y la API lo monta de solo lectura.",
    "El LLM corre en su contenedor con los pesos de solo lectura, sin root, sin puerto, y con un límite de memoria que sale de la cuenta.",
    "La API arranca después del LLM sano y del índice terminado, y solo recibe preguntas cuando /listo dice que sí.",
    "El LLM no tiene salida a internet, la API solo escucha en tu Mac, y ninguna llave está en la imagen ni en compose.yaml.",
    "El examen de la estación 9 en el contenedor pasa el gate contra la API de tu Mac.",
]

e["repaso"] = {
    "memo": f"<b>En la imagen va lo que cambia con el código; lo que cambia con otro ritmo (el índice, los modelos, las llaves) se monta o llega al arrancar. Listo no es vivo. Los límites salen de cuentas.</b> En el dojo: la imagen pesa {IMG}; el índice se construye en {IDX_S} s y la segunda vez en {SKIP}; el LLM usa {ANON} MiB propios de 4 GiB; el primer token, {TT_MAC} ms en tu Mac y {TT_CON} ms en el contenedor; el examen, {EXACT}.",
    "trampa": "Creer que «ya está en Docker» es «ya está listo». Un contenedor con el índice adentro pide una imagen por corpus; uno sin límite tumba a sus vecinos; uno que dice «healthy» porque el proceso vive recibe preguntas que no puede contestar; uno con la llave adentro la reparte con cada copia; y uno con localhost en su configuración solo funciona en la máquina de quien lo escribió. Se atrapa con un .dockerignore que abre solo lo necesario, con la cuenta de la memoria, con un /listo que revisa lo que falla y con el examen corriendo contra el contenedor.",
    "entrevista": [
        {"q": "¿Qué metes en la imagen de un servicio RAG y qué no?", "a": f"El código y sus bibliotecas, con la base fijada por digest. No el índice: es un dato que cambia con el corpus, lo construye un job en un volumen y la API lo monta de solo lectura. No los modelos: se montan o se bajan por digest al arrancar. No las llaves: llegan al arrancar desde un gestor de secretos. En mi dojo la imagen pesa {IMG}; con el índice de C11 adentro serían > 11.5 GB por cada corpus."},
        {"q": "¿Cuál es la diferencia entre liveness y readiness, y qué revisa tu readiness?", "a": "Liveness es que el proceso responde; si falla, se reinicia. Readiness es que puede atender una petición; si falla, no le llega tráfico. Mi /listo revisa los modelos cargados, que el índice al que apunta el alias tenga la huella del corpus de hoy y sea el que la API tiene abierto, que el LLM conteste con la llave y tenga la ventana que necesito, y que las llaves de las personas se lean. Cada revisión con timeout, y nunca lanza."},
        {"q": "Tu LLM en un contenedor se reinicia con código 137. ¿Qué haces?", "a": "137 es SIGKILL: casi siempre el kernel matándolo por pasar su límite de memoria (OOMKilled en docker inspect si no se ha reiniciado; si compose ya lo levantó otra vez, <code>docker events</code> muestra oom y die 137). Rehago la cuenta: pesos + caché KV (tokens × capas × 2 × cabezas KV × dimensión × bytes) + buffers. Si alguien subió el contexto, la caché crece en proporción. Bajo el contexto o subo el límite con la cuenta, y verifico que quepa en la máquina; no lo subo a ciegas."},
        {"q": "¿Cómo haces que un job de indexación sea seguro de volver a correr?", "a": f"Con una huella: la versión y el sha256 del corpus, el modelo de embeddings con su revisión y la dimensión. Si el índice vigente tiene la misma huella, no hago nada; si otro índice ya la tiene, muevo el alias a él; si no, construyo uno nuevo al lado y muevo el alias al final, sin tocar el que sirve. En mi dojo la segunda corrida tarda {SKIP}; en C11 reconstruir son horas."},
        {"q": "¿Por qué tu servicio funciona en tu laptop y no en el contenedor?", "a": "Lo más común: una dirección con localhost (dentro del contenedor es el propio contenedor; se usa el nombre del servicio), un archivo que no entró a la imagen por el .dockerignore, una variable que existía en mi terminal y no en el contenedor, un servidor escuchando en 127.0.0.1 en vez de 0.0.0.0, o la imagen de otra arquitectura corriendo emulada. Lo veo con docker compose logs, docker compose exec y un /listo que dice qué revisión falla."},
        {"q": "¿Cómo compruebas que el contenedor contesta igual que tu versión anterior?", "a": f"Con el mismo gate que cualquier otro cambio: el golden set contra la versión vigente y contra el contenedor, pregunta por pregunta, con no inferioridad. En mi dojo, {CTX_DIF} de {N_PREG} preguntas recibieron otro contexto (el reranker puntúa un poco distinto en Linux) y {RESP_DIF} otra respuesta (el LLM en CPU hace otras cuentas), y el gate pasó: {EXACT} correctas, recall {RECALL}. Aparte miro la latencia, que el gate no decide: en CPU el primer token fue ≈ {int(TT_CON) / int(TT_MAC):.1f} veces más lento."},
    ],
}

e["prompts"] = {
    "claude_md": "kits/rag-empaquetado/CLAUDE.md",
    "guiado": "content/estaciones/rag-empaquetado/prompts/guiado.md",
    "solo": "content/estaciones/rag-empaquetado/prompts/solo.md",
    "romper_ayuda": "content/estaciones/rag-empaquetado/prompts/romper-ayuda.md",
    "romper_solo": "content/estaciones/rag-empaquetado/prompts/romper-solo.md",
}

(APP / "content/estaciones/rag-empaquetado.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")
print("ok", len(json.dumps(e, ensure_ascii=False)))
