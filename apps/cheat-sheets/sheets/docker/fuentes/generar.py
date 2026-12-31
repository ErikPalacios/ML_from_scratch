# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Hoja rápida de Docker: correr, construir, conectar, guardar, publicar y diagnosticar contenedores.

Pide Docker encendido, `jq` y `curl`, y los puertos 18020 a 18030 de la Mac libres. Baja python:3.12-slim, alpine:3.21 y
registry:3. Todo lo que crea se llama `hoja-gw`, `hoja-clf`, `hoja-alba`, `hoja-prueba`, `hoja-registry`, `hoja-red` u
`hoja-datos`, y se borra al terminar (también si algo falla).

    uv run generar.py               ver las opciones en tools/hoja_rapida.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[2] / "tools"))
from hoja_rapida import Hoja  # noqa: E402

# ---------------------------------------------------------------------------------------------------------------
# El mundo: los dos servicios de Alba. `hoja-gw:v4` y `hoja-clf:v4` se construyen una vez, antes de las tarjetas.
# ---------------------------------------------------------------------------------------------------------------

DOCKERFILE_GW = """\
FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
USER 10001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
"""

GATEWAY = '''\
import json, os, urllib.request
from fastapi import FastAPI, HTTPException

app = FastAPI()
URL = os.getenv("CLASIFICADOR_URL", "http://localhost:9000")

@app.get("/salud")
def salud():
    return {"ok": True}

@app.get("/clasificar/{publicacion_id}")
def clasificar(publicacion_id: str):
    try:
        with urllib.request.urlopen(f"{URL}/{publicacion_id}", timeout=2) as r:
            return json.load(r)
    except OSError as error:
        raise HTTPException(503, f"{URL}: {error}")
'''

DOCKERFILE_CLF = """\
FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 MODELO=v4
COPY servidor.py .
CMD ["python", "servidor.py"]
"""

CLASIFICADOR = '''\
import json, os, signal, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

MODELO = os.getenv("MODELO", "v4")
CLASES = {"P-1001": ("Bicicletas", 0.97), "P-1002": ("Celulares", 0.93), "P-1004": ("Guitarras", 0.66)}

class Servidor(BaseHTTPRequestHandler):
    def do_GET(self):
        top1, prob = CLASES.get(self.path.strip("/"), (None, None))
        cuerpo = json.dumps({"modelo": MODELO, "top1": top1, "prob": prob}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(cuerpo)

signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
print(f"modelo {MODELO} listo en el puerto 9000")
HTTPServer(("0.0.0.0", 9000), Servidor).serve_forever()
'''

LOTE = '''\
import sys
CLASES = {"P-1001": "Bicicletas", "P-1002": "Celulares", "P-1004": "Guitarras"}
for publicacion in sys.argv[1:]:
    print(publicacion, CLASES.get(publicacion, "sin foto"))
'''

COMPOSE = """\
name: hoja-alba
services:
  gateway:
    build: gateway
    ports: ["18020:8000"]
    environment:
      CLASIFICADOR_URL: http://clasificador:9000
  clasificador:
    build: clasificador
    environment:
      MODELO: ${MODELO:-v3}
"""

ARCHIVOS = {
    "gateway/Dockerfile": DOCKERFILE_GW, "gateway/app/main.py": GATEWAY,
    "gateway/requirements.txt": "fastapi==0.170.8\nuvicorn==0.58.0\n",
    "gateway/.dockerignore": "**/__pycache__/\n.venv/\n.env\n**/*.onnx\n",
    "clasificador/Dockerfile": DOCKERFILE_CLF, "clasificador/servidor.py": CLASIFICADOR, "clasificador/lote.py": LOTE,
    "compose.yaml": COMPOSE,
    "modelos/v3/etiquetas.json": '["Bicicletas", "Celulares", "Guitarras"]\n',
    "modelos/v4/etiquetas.json": '["Bicicletas", "Celulares", "Guitarras", "Joyería"]\n',
    "token.txt": "alba-token-de-mentira\n",
}

# Solo lo que crea esta hoja: otras hojas y otros proyectos usan el mismo Docker.
LIMPIAR = r"""
docker ps -aq --filter 'name=^/?hoja-(gw|clf|alba|prueba|registry)' | xargs docker rm -f -v >/dev/null 2>&1 || true
docker network rm hoja-red hoja-alba_default >/dev/null 2>&1 || true
docker volume rm hoja-datos hoja-alba_datos >/dev/null 2>&1 || true
"""
LIMPIAR_IMAGENES = LIMPIAR + r"""
for repo in hoja-gw hoja-clf hoja-prueba hoja-alba-gateway hoja-alba-clasificador localhost:18030/hoja-gw; do
  docker image ls --filter "reference=$repo" --format '{{.Repository}}:{{.Tag}}' | grep -v '<none>' | xargs docker image rm -f >/dev/null 2>&1 || true
done
docker image prune -f --filter label=hoja=docker >/dev/null 2>&1 || true
"""


def crear_mundo(raiz: Path) -> None:
    for nombre, texto in ARCHIVOS.items():
        (raiz / nombre).parent.mkdir(parents=True, exist_ok=True)
        (raiz / nombre).write_text(texto, encoding="utf-8")
    subprocess.run(["bash", "-c", LIMPIAR + "docker build -q -t hoja-gw:v4 gateway && docker build -q -t hoja-clf:v4 clasificador"],
                   cwd=raiz, check=True, stdout=subprocess.DEVNULL)


def espera(url: str) -> str:
    return f"for i in $(seq 40); do curl -sf {url} >/dev/null && break; sleep 0.25; done\n"


GW = LIMPIAR + "docker run -d --name hoja-gw -p 18020:8000 hoja-gw:v4 >/dev/null\n" + espera("localhost:18020/salud")
CLF = LIMPIAR + "docker run -d --name hoja-clf -p 18021:9000 hoja-clf:v4 >/dev/null\n" + espera("localhost:18021/P-1001")
ARRIBA = LIMPIAR + "docker compose up -d --build >/dev/null 2>&1\n" + espera("localhost:18020/clasificar/P-1001")
REGISTRY = LIMPIAR + ("docker run -d --name hoja-registry -p 127.0.0.1:18030:5000 registry:3 >/dev/null\n" + espera("localhost:18030/v2/"))
SUBIDA = REGISTRY + "docker tag hoja-gw:v4 localhost:18030/hoja-gw:v4\ndocker push -q localhost:18030/hoja-gw:v4 >/dev/null\n"

SECCIONES = [
    {
        "id": "run",
        "titulo": "Correr y mirar contenedores",
        "corto": "Correr",
        "que": "Una imagen es el paquete (código, Python y librerías); un contenedor es esa imagen corriendo. Aquí: arrancarlo, ver qué hace, medirlo y pararlo.",
        "color": "#1F5FAE",
        "tarjetas": [
            {
                "titulo": "Levantar un servicio y pedirle algo",
                "fn": "docker run",
                "cmd": "docker run -d --name hoja-gw -p 18020:8000 hoja-gw:v4\ncurl -s --retry 5 --retry-all-errors localhost:18020/salud",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("-d", "detached: corre de fondo y te devuelve la terminal; imprime el ID del contenedor"),
                           ("--name hoja-gw", "un nombre fijo; sin él, Docker inventa uno"),
                           ("-p 18020:8000", "puerto de tu Mac : puerto del contenedor"),
                           ("hoja-gw:v4", "la imagen y su tag (la versión); siempre va después de las opciones"),
                           ("--retry 5", "de curl: vuelve a intentar mientras el servicio arranca")],
                "ojo": "Que docker run regrese no quiere decir que el servicio ya conteste: solo que el proceso arrancó.",
            },
            {
                "titulo": "Ver qué está corriendo",
                "fn": "docker ps",
                "cmd": "docker ps --filter name=hoja-gw --format 'table {{.Names}}\\t{{.Status}}\\t{{.Ports}}'",
                "antes": GW, "despues": LIMPIAR,
                "params": [("docker ps", "solo los que corren ahora"), ("-a", "también los que ya terminaron, con su código: Exited (137)"),
                           ("--filter name=", "los que tienen ese texto en el nombre"),
                           ("--format 'table …'", "solo las columnas que te sirven")],
                "ojo": "Si tu contenedor no sale en docker ps, es que ya terminó. Búscalo con -a y lee sus logs (si lo corriste con --rm, ya se borró).",
            },
            {
                "titulo": "Leer lo que imprime el servicio",
                "fn": "docker logs",
                "cmd": "docker logs --tail 3 hoja-gw",
                "antes": GW + "curl -s localhost:18020/clasificar/P-1001 >/dev/null", "despues": LIMPIAR,
                "params": [("--tail 3", "las últimas 3 líneas; sin él, todo desde que arrancó"), ("-f", "se queda esperando líneas nuevas; sales con Ctrl-C"),
                           ("--since 10m", "solo los últimos 10 minutos"), ("503", "el gateway no alcanzó al clasificador, que aquí no está corriendo")],
                "ojo": "Docker solo guarda lo que el proceso escribe en la salida normal y en la de errores. Un log escrito en un archivo no sale aquí. En Python, PYTHONUNBUFFERED=1 evita que los print lleguen tarde.",
            },
            {
                "titulo": "Correr un comando adentro del que ya está corriendo",
                "fn": "docker exec",
                "cmd": "docker exec hoja-gw python --version\ndocker exec hoja-gw ls /srv",
                "antes": GW, "despues": LIMPIAR,
                "params": [("docker exec hoja-gw …", "un comando extra en ese contenedor; el servicio sigue igual"),
                           ("-it hoja-gw sh", "abre una terminal adentro; sales con exit (Alpine y slim traen sh)"),
                           ("-u 0", "entra como root, para mirar un archivo que tu usuario no puede leer"),
                           ("docker cp hoja-gw:/srv/app .", "saca una carpeta o un archivo a tu Mac; al revés, lo mete")],
                "ojo": "Lo que arregles adentro se pierde al recrear el contenedor: el arreglo de verdad va en el Dockerfile.",
            },
            {
                "titulo": "Probar algo y que no quede nada",
                "fn": "--rm",
                "cmd": "docker run --rm -e MODELO=v3 hoja-clf:v4 python -c 'import os; print(os.environ[\"MODELO\"])'\ndocker ps -a --filter name=hoja-clf --format '{{.Names}}' | wc -l",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("--rm", "borra el contenedor cuando termina"), ("-e MODELO=v3", "una variable de entorno, por encima de la que trae la imagen"),
                           ("--env-file .env", "muchas variables desde un archivo NOMBRE=valor, sin comillas: se quedarían en el valor"),
                           ("python -c …", "lo que va después de la imagen reemplaza a su comando por defecto")],
                "ojo": "Con -d y --rm juntos, al terminar se van también los logs y el código de salida: para investigar por qué se muere, córrelo sin --rm.",
            },
            {
                "titulo": "Cuánta memoria y CPU usa",
                "fn": "docker stats",
                "cmd": "docker stats --no-stream --format 'table {{.Name}}\\t{{.CPUPerc}}\\t{{.MemUsage}}' hoja-gw",
                "antes": GW.replace("-p 18020", "--memory 256m --cpus 1 -p 18020"), "despues": LIMPIAR,
                "params": [("--no-stream", "una sola medida; sin él, se queda actualizando"), ("MEM USAGE / LIMIT", "lo que usa y su tope"),
                           ("--memory 256m", "así se arrancó este contenedor, con docker run: si lo pasa, el kernel lo mata"),
                           ("--cpus 1", "también de docker run: a lo más el tiempo de un núcleo")],
                "ojo": "Sin --memory, el tope es toda la memoria de la máquina (en la Mac, la de la máquina virtual de Docker Desktop): un contenedor puede dejar sin memoria a los demás.",
            },
            {
                "titulo": "Pararlo y borrarlo",
                "fn": "docker stop",
                "cmd": "docker stop hoja-gw\ndocker ps -a --filter name=hoja-gw --format '{{.Names}}: {{.Status}}'\ndocker rm hoja-gw",
                "antes": GW, "despues": LIMPIAR,
                "params": [("docker stop", "le avisa que termine (SIGTERM) y, si no termina a tiempo, lo mata"), ("docker start", "lo vuelve a arrancar con las mismas opciones"),
                           ("docker rm", "borra el contenedor parado, con lo que escribió adentro"), ("docker rm -f", "lo mata y lo borra en un paso"),
                           ("--restart unless-stopped", "en docker run: vuelve solo si se cae o si reinicias la máquina, salvo que tú lo hayas parado")],
                "ojo": "Parado sigue existiendo y su nombre sigue ocupado: otro docker run --name hoja-gw falla hasta que hagas docker rm.",
            },
        ],
    },
    {
        "id": "anatomia",
        "titulo": "Escribir el Dockerfile",
        "corto": "Dockerfile",
        "que": "La receta de la imagen: cada línea es un paso y se corre de arriba hacia abajo. docker build la convierte en una imagen.",
        "color": "#3D5AFE",
        "tarjetas": [
            {
                "titulo": "El Dockerfile de un servicio Python",
                "fn": "FROM",
                "archivo": "gateway/Dockerfile",
                "dockerfile": DOCKERFILE_GW,
                "correr": "docker build -q -t hoja-gw:v4 gateway\ndocker run --rm hoja-gw:v4 pip list 2>/dev/null | grep -E '^(fastapi|uvicorn)'",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("FROM", "la imagen de la que partes: Debian con Python 3.12"), ("WORKDIR", "la carpeta de trabajo adentro; la crea si no existe"),
                           ("COPY origen destino", "mete archivos de tu carpeta a la imagen"), ("RUN y CMD", "RUN corre al construir (instalar); CMD, al arrancar el contenedor"),
                           ("USER 10001", "de ahí en adelante no es root: si alguien se mete al servicio, puede hacer menos")],
                "ojo": "RUN pasa una vez, al construir. CMD pasa cada vez que arranca. Un RUN uvicorn … deja el build colgado.",
            },
            {
                "titulo": "Construir la imagen y ponerle nombre",
                "fn": "docker build",
                "cmd": "docker build -t hoja-gw:v5 gateway 2>&1 | grep -E '\\[[0-9]/[0-9]\\]|naming to'",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("-t hoja-gw:v5", "nombre:tag de la imagen"), ("gateway", "el contexto: la carpeta que COPY puede ver"),
                           ("-f ruta/Dockerfile", "si el Dockerfile no está en la raíz del contexto"),
                           ("2>&1 | grep …", "aquí, para ver solo los pasos y el nombre final"),
                           ("docker image ls", "las imágenes que ya tienes, con su tamaño")],
                "ojo": "COPY no alcanza nada fuera del contexto: COPY ../modelos falla aunque la carpeta exista en tu Mac.",
            },
            {
                "titulo": "Instalar un paquete del sistema sin dejar basura",
                "fn": "apt-get install",
                "archivo": "Dockerfile",
                "dockerfile": "FROM python:3.12-slim\nRUN apt-get update && \\\n    apt-get install -y --no-install-recommends curl && \\\n    rm -rf /var/lib/apt/lists/*",
                "correr": "docker build -q -t hoja-prueba:apt .\ndocker run --rm hoja-prueba:apt sh -c 'curl --version | head -n 1; ls /var/lib/apt/lists | wc -l'",
                "params": [("apt-get update", "baja la lista de paquetes; sin ella, install no encuentra nada"), ("-y", "contesta que sí: en un build nadie puede contestar"),
                           ("--no-install-recommends", "solo lo obligatorio, sin los paquetes recomendados"),
                           ("rm -rf …/lists/*", "borra esa lista: ya no sirve y pesa")],
                "ojo": "Los tres van en el mismo RUN. En RUN separados, update se queda viejo en la caché y el rm ya no baja el peso.",
            },
            {
                "titulo": "ARG al construir, ENV al correr",
                "fn": "ARG",
                "archivo": "Dockerfile",
                "dockerfile": "FROM alpine:3.21\nARG VERSION=dev\nENV MODELO=v4 VERSION_APP=$VERSION\nCMD [\"sh\", \"-c\", \"echo modelo=$MODELO app=$VERSION_APP arg=$VERSION\"]",
                "correr": "docker build -q --build-arg VERSION=3f9c2ab -t hoja-prueba:arg .\ndocker run --rm hoja-prueba:arg\ndocker run --rm -e MODELO=v3 hoja-prueba:arg",
                "params": [("ARG", "existe solo durante el build; se cambia con --build-arg"), ("ENV", "queda en la imagen y la ve el proceso; se cambia con -e"),
                           ("ENV X=$ARG", "la forma de pasar un ARG a lo que corre")],
                "ojo": "arg= salió vacío: el ARG ya no existe cuando corre el contenedor. Ninguno de los dos sirve para secretos: los dos quedan escritos en la imagen.",
            },
            {
                "titulo": "Que Docker sepa si el servicio contesta",
                "fn": "HEALTHCHECK",
                "archivo": "Dockerfile",
                "dockerfile": "FROM hoja-gw:v4\nHEALTHCHECK --interval=30s --timeout=3s --start-period=20s --start-interval=1s \\\n  CMD python -c \"import urllib.request as u; u.urlopen('http://localhost:8000/salud')\"",
                "correr": "docker build -q -t hoja-prueba:salud .\ndocker run -d --name hoja-gw hoja-prueba:salud\nsleep 4\ndocker ps --filter name=hoja-gw --format '{{.Names}}: {{.Status}}'",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("CMD …", "corre adentro del contenedor: si sale con 0, está healthy; a las 3 fallas seguidas, unhealthy"), ("--interval", "cada cuánto pregunta"),
                           ("--start-period", "tiempo para arrancar: las fallas de ese rato no cuentan (dale lo que tarda en cargar el modelo)"),
                           ("--start-interval", "cada cuánto pregunta mientras arranca (Docker 25 o más nuevo)")],
                "ojo": "slim no trae curl: por eso pregunta con Python. unhealthy es solo una etiqueta: Docker solo no reinicia el contenedor. Kubernetes no lee HEALTHCHECK: tiene sus propias revisiones (probes).",
            },
        ],
    },
    {
        "id": "capas",
        "titulo": "Capas, caché e imágenes chicas",
        "corto": "Capas",
        "que": "Una capa es lo que un paso del Dockerfile le agrega a la imagen; las grandes salen de RUN y COPY. Docker reusa las que no cambiaron; desde la primera que cambia, rehace todo lo de abajo.",
        "color": "#8E5BE6",
        "tarjetas": [
            {
                "titulo": "Cambiar el código sin reinstalar todo",
                "fn": "CACHED",
                "cmd": "echo \"# $(date)\" >> gateway/app/main.py\ndocker build -t hoja-gw:v5 gateway 2>&1 | grep -E '\\[[0-9]/[0-9]\\]|CACHED'",
                "params": [("CACHED", "ese paso no se repitió: se reusó la capa"), ("[4/5] RUN pip", "se reusa porque requirements.txt no cambió"),
                           ("[5/5] COPY app/", "sin CACHED: tu código cambió, y solo se rehizo esto"),
                           ("--no-cache", "en docker build, rehace todos los pasos")],
                "ojo": "Funciona por el orden: primero COPY requirements.txt y RUN pip, al final COPY app/. Con COPY . . arriba, cada cambio de código reinstala todo.",
            },
            {
                "titulo": "Qué capa pesa",
                "fn": "docker history",
                "cmd": "docker history --format 'table {{.Size}}\\t{{.CreatedBy}}' hoja-gw:v4",
                "lineas": 9,
                "params": [("SIZE", "lo que agregó ese paso; ENV, USER y CMD pesan 0"), ("CREATED BY", "la línea del Dockerfile que la hizo, la última arriba"),
                           ("--no-trunc", "la línea completa, sin cortar")],
                "ojo": "Busca la línea más pesada antes de optimizar. Aquí manda RUN pip install; tu código son unos KB.",
            },
            {
                "titulo": "Que no se cuele lo que no va",
                "fn": "**/*.onnx",
                "archivo": "gateway/.dockerignore",
                "texto": "# relativo a la carpeta que construyes\n.git\n.env\n.venv/\n**/__pycache__/\n**/*.onnx",
                "correr": "head -c 50000000 /dev/zero > gateway/app/v4.onnx\necho 'TOKEN=123' > gateway/.env\nprintf 'FROM alpine:3.21\\nCOPY . /srv\\n' > gateway/Dockerfile.todo\ndocker build -t hoja-prueba:ctx -f gateway/Dockerfile.todo gateway 2>&1 | grep 'transferring context: [0-9.]*[kM]B'\ndocker run --rm hoja-prueba:ctx find /srv -type f",
                "params": [(".env", "secretos de tu máquina: nunca en una imagen"), ("**/", "en cualquier carpeta; sin eso, solo en la raíz"),
                           ("!archivo", "una excepción: ese sí entra"), ("transferring context", "lo que viajó al build: si son cientos de MB, te falta una línea aquí")],
                "ojo": "El v4.onnx y el .env se quedaron fuera. No se lee como .gitignore: *.onnx sin **/ solo tapa la raíz. El archivo va en la raíz del contexto (la carpeta que construyes).",
            },
            {
                "titulo": "Que pip no vuelva a bajar todo",
                "fn": "--mount=type=cache",
                "archivo": "Dockerfile",
                "dockerfile": "FROM python:3.12-slim\nCOPY gateway/requirements.txt .\nRUN --mount=type=cache,target=/root/.cache/pip \\\n    pip install -r requirements.txt",
                "antes": "echo \"# $(date)\" >> gateway/requirements.txt\ndocker build -q -t hoja-prueba:pip . >/dev/null",
                "correr": "echo 'httpx==0.29.0' >> gateway/requirements.txt\ndocker build -t hoja-prueba:pip . 2>&1 | grep -o 'Using cached.*whl ' | head -n 3\ndocker run --rm hoja-prueba:pip sh -c 'ls /root/.cache/pip 2>/dev/null | wc -l'",
                "params": [("--mount=type=cache", "una carpeta que sobrevive entre builds y no entra en la imagen"), ("target=", "dónde la espera la herramienta: pip usa /root/.cache/pip"),
                           ("Using cached", "pip lo guardó en el build anterior y no lo volvió a bajar; en el primer build no sale")],
                "ojo": "El 0 es la carpeta en la imagen: vacía. Con --no-cache-dir o PIP_NO_CACHE_DIR=1 no sirve de nada: pip deja de usarla. En CI, cada máquina nueva empieza con la caché vacía.",
            },
            {
                "titulo": "Compilar en una etapa y correr en otra",
                "fn": "--from=builder",
                "archivo": "gateway/Dockerfile",
                "dockerfile": "FROM python:3.12-slim AS builder\nRUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev\nRUN python -m venv /opt/venv\nCOPY requirements.txt .\nRUN /opt/venv/bin/pip install --no-cache-dir -r requirements.txt\n\nFROM python:3.12-slim\nWORKDIR /srv\nENV PATH=\"/opt/venv/bin:$PATH\"\nCOPY --from=builder /opt/venv /opt/venv\nCOPY app/ app/\nUSER 10001\nCMD [\"uvicorn\", \"app.main:app\", \"--host\", \"0.0.0.0\", \"--port\", \"8000\"]",
                "correr": "docker build -q --target builder -t hoja-prueba:etapa-builder gateway\ndocker build -q -t hoja-prueba:etapa-final gateway\ndocker image ls --filter 'reference=hoja-prueba:etapa-*' --format 'table {{.Tag}}\\t{{.Size}}'",
                "params": [("AS builder", "le pone nombre a la etapa"), ("COPY --from=builder", "trae solo eso de la otra etapa: el compilador se queda atrás"),
                           ("--target builder", "construye nada más hasta esa etapa, para probarla")],
                "ojo": "Se llama multi-stage. El venv tiene que quedar en la misma ruta en las dos etapas (/opt/venv): sus scripts llevan la ruta escrita.",
            },
            {
                "titulo": "Cuánto pesa cada imagen base",
                "fn": "docker manifest inspect",
                "cmd": "for tag in 3.12 3.12-slim 3.12-alpine; do\n  docker manifest inspect -v python:$tag | jq -r --arg tag $tag '.[]\n    | select(.Descriptor.platform.architecture == \"amd64\")\n    | \"\\($tag)  \\([.OCIManifest.layers[].size] | add / 1e6 | round) MB\"'\ndone",
                "params": [("docker manifest inspect -v", "pregunta al registry sin bajar la imagen"), ("jq", "saca datos de un JSON; si no lo tienes, brew install jq"), ("size", "bytes comprimidos: lo que viaja en cada pull; en disco ocupa más"),
                           ("3.12-slim", "Debian mínimo: la opción normal para un servicio Python"), ("3.12", "trae gcc y headers; si acaso, para la etapa que compila")],
                "ojo": "Alpine es la más chica, pero su librería de C es otra (musl, no glibc). Los paquetes ya compilados para Linux (wheels manylinux) no le sirven, y PyTorch no publica otros. Para ML, slim.",
            },
        ],
    },
    {
        "id": "pid1",
        "titulo": "CMD, ENTRYPOINT y apagado ordenado",
        "corto": "PID 1",
        "que": "Tu comando es el proceso número 1 del contenedor (PID 1): él recibe el aviso de apagado, y cuando termina, termina el contenedor.",
        "color": "#0C7A5B",
        "tarjetas": [
            {
                "titulo": "Un programa fijo con argumentos que cambian",
                "fn": "ENTRYPOINT",
                "archivo": "Dockerfile",
                "dockerfile": "FROM python:3.12-slim\nCOPY clasificador/lote.py /lote.py\nENTRYPOINT [\"python\", \"/lote.py\"]\nCMD [\"P-1001\"]",
                "correr": "docker build -q -t hoja-prueba:lote .\ndocker run --rm hoja-prueba:lote\ndocker run --rm hoja-prueba:lote P-1002 P-1004",
                "params": [("ENTRYPOINT", "el programa: siempre corre"), ("CMD", "los argumentos por defecto; lo que escribas después de la imagen los reemplaza"),
                           ("--entrypoint sh", "en docker run, cambia el programa para poder entrar a mirar")],
                "ojo": "Sin ENTRYPOINT, lo que escribes después de la imagen reemplaza el CMD completo, programa incluido.",
            },
            {
                "titulo": "Que el aviso de apagado llegue a tu programa",
                "fn": "CMD",
                "archivo": "Dockerfile",
                "dockerfile": "FROM hoja-gw:v4\n# sin corchetes: arranca un sh, y el sh arranca uvicorn\nCMD uvicorn app.main:app --host 0.0.0.0 --port 8000",
                "correr": "docker build -q -t hoja-prueba:shell .\ndocker run -d --name hoja-prueba-shell hoja-prueba:shell >/dev/null\ndocker run -d --name hoja-gw hoja-gw:v4 >/dev/null\nsleep 2\nfor c in hoja-prueba-shell hoja-gw; do\n  docker exec $c python -c 'print(open(\"/proc/1/cmdline\").read().split(\"\\0\")[:3])'\n  docker stop -t 3 $c >/dev/null\n  docker inspect -f \"$c salió con {{.State.ExitCode}}\" $c\ndone",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("CMD uvicorn …", "forma shell: el PID 1 es sh, que no le pasa el aviso a uvicorn"),
                           ("CMD [\"uvicorn\", …]", "forma exec (la de hoja-gw:v4): el PID 1 es tu programa"),
                           ("137", "lo mataron a la fuerza al acabarse el plazo: los pedidos en curso se cortaron")],
                "ojo": "Escribe CMD con corchetes. Ahí no hay shell: $PUERTO no se cambia por su valor. Van comillas dobles, porque es JSON.",
            },
            {
                "titulo": "Apagar rápido un programa que ignora el aviso",
                "fn": "--init",
                "cmd": "docker run -d --name hoja-prueba-sola alpine:3.21 sleep 300 >/dev/null\ndocker run -d --name hoja-prueba-init --init alpine:3.21 sleep 300 >/dev/null\nfor c in hoja-prueba-sola hoja-prueba-init; do\n  SECONDS=0\n  docker stop -t 4 $c\n  docker inspect -f \"  código {{.State.ExitCode}} en $SECONDS s\" $c\ndone",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("docker stop", "manda SIGTERM (termina y sal), espera el plazo y manda SIGKILL (mata sin preguntar)"), ("-t 4", "ese plazo, en segundos; --stop-timeout en docker run lo deja fijo"),
                           ("--init", "pone un programa mínimo (tini) como PID 1: pasa las señales y recoge procesos muertos"), ("143", "128 + 15: murió por el SIGTERM, enseguida")],
                "ojo": "Linux protege al PID 1: si no declara qué hacer con SIGTERM, lo ignora. El plazo normal es de 10 s, pero el Docker Desktop de esta hoja (4.60) puso 1 s: míralo con docker inspect -f '{{.Config.StopTimeout}}' hoja-gw y fija el tuyo.",
            },
            {
                "titulo": "Preparar algo antes de arrancar",
                "fn": "exec",
                "archivo": "entrada.sh",
                "texto": "#!/bin/sh\nset -e\necho \"config para ${MODELO:-v4} lista\"\nexec \"$@\"",
                "correr": "chmod +x entrada.sh\nprintf 'FROM alpine:3.21\\nCOPY entrada.sh /\\nENTRYPOINT [\"/entrada.sh\"]\\nCMD [\"sleep\", \"300\"]\\n' > Dockerfile\ndocker build -q -t hoja-prueba:entrada .\ndocker run -d --name hoja-prueba-e hoja-prueba:entrada >/dev/null\ndocker logs hoja-prueba-e\ndocker exec hoja-prueba-e ps -o pid,args",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("set -e", "si la preparación falla, no arranca a medias"), ("\"$@\"", "el CMD completo, tal como llegó"),
                           ("exec", "el script se convierte en ese programa: el PID 1 ya no es sh, es sleep")],
                "ojo": "Sin exec, sh se queda de PID 1 y tu servicio no se entera del apagado. Si editaste el script en Windows, los fines de línea CRLF dan «no such file or directory».",
            },
        ],
    },
    {
        "id": "redes",
        "titulo": "Redes y puertos",
        "corto": "Redes",
        "que": "Cada contenedor tiene su propia red: desde afuera se entra por un puerto publicado, y entre contenedores se llaman por su nombre.",
        "color": "#B4237A",
        "tarjetas": [
            {
                "titulo": "Publicar un puerto solo para tu máquina",
                "fn": "-p",
                "cmd": "docker run -d --name hoja-gw -p 127.0.0.1:18021:8000 hoja-gw:v4 >/dev/null\ndocker port hoja-gw\ncurl -s --retry 5 --retry-all-errors localhost:18021/salud",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("127.0.0.1:18021:8000", "IP de tu máquina : puerto de tu máquina : puerto del contenedor"), ("-p 18021:8000", "sin IP: escucha en todas las redes"),
                           ("docker port", "qué puertos publicó"), ("EXPOSE 8000", "en el Dockerfile solo es una nota: no publica nada")],
                "ojo": "Sin 127.0.0.1, cualquiera en tu red puede entrar. En un servidor Linux entra aunque ufw (el firewall de Ubuntu) tenga cerrado ese puerto: Docker se lo salta.",
            },
            {
                "titulo": "Que un contenedor le hable a otro por su nombre",
                "fn": "--network",
                "cmd": "docker network create hoja-red >/dev/null\ndocker run -d --network hoja-red --name hoja-clf hoja-clf:v4 >/dev/null\ndocker run -d --network hoja-red --name hoja-gw -p 18020:8000 \\\n  -e CLASIFICADOR_URL=http://hoja-clf:9000 hoja-gw:v4 >/dev/null\ncurl -s --retry 5 --retry-all-errors localhost:18020/clasificar/P-1001",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("docker network create", "una red propia, con nombres: Docker contesta quién es hoja-clf"), ("--network hoja-red", "mete el contenedor en esa red"),
                           ("http://hoja-clf:9000", "nombre del contenedor y su puerto de adentro"),
                           ("docker network inspect hoja-red", "quién está en la red")],
                "ojo": "hoja-clf no publica ningún puerto: entre contenedores no hace falta. En la red que Docker usa por defecto (bridge) los nombres no funcionan.",
            },
            {
                "titulo": "El servicio debe escuchar en 0.0.0.0",
                "fn": "--host",
                "cmd": "docker run -d --name hoja-gw -p 18020:8000 hoja-gw:v4 uvicorn app.main:app --host 127.0.0.1 >/dev/null\nsleep 2\ndocker logs hoja-gw 2>&1 | tail -n 1\ncurl -sS localhost:18020/salud",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("--host 127.0.0.1", "solo acepta conexiones de adentro del contenedor"), ("--host 0.0.0.0", "acepta también las que llegan por el puerto publicado"),
                           ("curl -sS", "callado, pero con los errores")],
                "ojo": "Los logs dicen que todo está bien y el puerto sale publicado en docker ps. uvicorn y Flask usan 127.0.0.1 si no les dices otra cosa.",
            },
            {
                "titulo": "Llegar a algo que corre en tu Mac",
                "fn": "host.docker.internal",
                "cmd": "curl -s localhost:18025/etiquetas.json\ndocker run --rm alpine:3.21 wget -qO- http://host.docker.internal:18025/etiquetas.json",
                "antes": LIMPIAR + "(cd modelos/v4 && exec python3 -m http.server 18025 --bind 127.0.0.1 >/dev/null 2>&1) & echo $! > /tmp/hoja-docker-http.pid\n" + espera("localhost:18025/etiquetas.json"),
                "despues": "kill $(cat /tmp/hoja-docker-http.pid); rm -f /tmp/hoja-docker-http.pid",
                "params": [("host.docker.internal", "el nombre de tu máquina, visto desde un contenedor"), ("18025", "aquí, un servidor de archivos en la Mac, sin Docker: python3 -m http.server 18025 en modelos/v4"),
                           ("--add-host=host.docker.internal:host-gateway", "en Linux sin Docker Desktop, agrégalo a docker run para que el nombre exista")],
                "ojo": "En Linux, además, tu servicio debe escuchar en 0.0.0.0 o en la IP de docker0 (la red de Docker en la máquina): ahí el 127.0.0.1 de la máquina no se alcanza desde un contenedor.",
            },
        ],
    },
    {
        "id": "volumenes",
        "titulo": "Volúmenes y archivos",
        "corto": "Volúmenes",
        "que": "Lo que un contenedor escribe se borra con él. Lo que debe quedarse va en un volumen (lo guarda Docker) o en una carpeta tuya (bind mount).",
        "color": "#8F6210",
        "tarjetas": [
            {
                "titulo": "Datos que sobreviven al contenedor",
                "fn": "hoja-datos:/datos",
                "cmd": "docker run --rm -v hoja-datos:/datos alpine:3.21 sh -c 'echo P-1001 >> /datos/vistas.txt'\ndocker run --rm -v hoja-datos:/datos alpine:3.21 sh -c 'echo P-1002 >> /datos/vistas.txt'\ndocker run --rm -v hoja-datos:/datos alpine:3.21 cat /datos/vistas.txt",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("hoja-datos", "el volumen: Docker lo crea la primera vez"), ("/datos", "dónde se ve adentro del contenedor"),
                           ("docker volume ls", "los que tienes"), ("docker volume rm", "lo borra, con sus datos")],
                "ojo": "Son tres contenedores distintos y el archivo es el mismo. En la Mac, el volumen vive dentro de la máquina virtual de Docker: no lo vas a encontrar en Finder.",
            },
            {
                "titulo": "Usar una carpeta tuya, solo para leer",
                "fn": ":ro",
                "cmd": "docker run --rm -v \"$PWD/modelos\":/modelos:ro alpine:3.21 cat /modelos/v4/etiquetas.json\ndocker run --rm -v \"$PWD/modelos\":/modelos:ro alpine:3.21 rm /modelos/v4/etiquetas.json",
                "params": [("\"$PWD/modelos\"", "la carpeta de tu Mac; con $PWD es ruta completa"), ("/modelos", "dónde se ve adentro"),
                           (":ro", "read only: el contenedor no puede cambiarla ni borrarla")],
                "ojo": "Es la misma carpeta, no una copia: sin :ro, ese rm borra el archivo de tu Mac. Y tapa lo que la imagen tuviera en /modelos.",
            },
            {
                "titulo": "Quitar el «Permission denied» de un volumen",
                "fn": "chown",
                "archivo": "Dockerfile",
                "dockerfile": "FROM alpine:3.21\nRUN mkdir /datos && chown 10001:10001 /datos\nUSER 10001\nCMD [\"sh\", \"-c\", \"touch /datos/ok && ls -ln /datos\"]",
                "correr": "docker run --rm -u 10001 -v hoja-datos:/datos alpine:3.21 touch /datos/ok\ndocker volume rm hoja-datos >/dev/null\ndocker build -q -t hoja-prueba:dueno .\ndocker run --rm -v hoja-datos:/datos hoja-prueba:dueno",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("USER 10001", "el proceso no es root (así debe ser)"), ("mkdir … && chown", "la carpeta ya existe en la imagen, con ese dueño"),
                           ("volumen nuevo", "un volumen vacío copia el contenido, el dueño y los permisos de esa carpeta")],
                "ojo": "docker volume rm borra los datos. Si el volumen ya tiene algo que importa, no lo borres, cámbiale el dueño: docker run --rm -v hoja-datos:/datos alpine:3.21 chown -R 10001 /datos.",
            },
            {
                "titulo": "Respaldar un volumen en un archivo",
                "fn": "tar",
                "cmd": "docker run --rm -v hoja-datos:/datos:ro -v \"$PWD\":/respaldo alpine:3.21 \\\n  tar czf /respaldo/datos.tgz -C /datos .\ntar tzf datos.tgz",
                "antes": LIMPIAR + "docker run --rm -v hoja-datos:/datos alpine:3.21 sh -c 'echo P-1001 > /datos/vistas.txt'", "despues": LIMPIAR,
                "params": [("-v hoja-datos:/datos:ro", "el volumen, solo para leer"), ("-v \"$PWD\":/respaldo", "tu carpeta: ahí cae el .tgz"),
                           ("-C /datos .", "guarda lo de adentro, sin la carpeta de arriba"), ("tar xzf", "el camino de regreso, sobre un volumen nuevo")],
                "ojo": "Si es una base de datos encendida, la copia puede salir a medias: párala antes o usa su propio respaldo (pg_dump).",
            },
        ],
    },
    {
        "id": "compose",
        "titulo": "Varios servicios con Compose",
        "corto": "Compose",
        "que": "Un compose.yaml guarda en un archivo lo que escribirías en varios docker run: servicios, puertos, variables, red y volúmenes.",
        "color": "#0E7490",
        "tarjetas": [
            {
                "titulo": "Dos servicios en un archivo",
                "fn": "services",
                "archivo": "compose.yaml",
                "yaml": COMPOSE,
                "correr": "docker compose up -d --build 2>&1 | grep -E 'Created|Started'\ncurl -s --retry 5 --retry-all-errors localhost:18020/clasificar/P-1001",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("name", "el proyecto: va al principio del nombre de todo lo que crea"), ("build: gateway", "la carpeta con el Dockerfile; con image: usa una ya hecha"),
                           ("http://clasificador:9000", "el nombre del servicio es su nombre en la red"), ("${MODELO:-v3}", "la variable de tu shell o de .env; si no está, v3"),
                           ("restart: unless-stopped", "agrégalo a un servicio para que vuelva solo si se cae")],
                "ojo": "Compose crea la red por ti. El clasificador no publica puertos: solo lo alcanzan los servicios de esa red, como el gateway.",
            },
            {
                "titulo": "Ver cómo va todo",
                "fn": "docker compose ps",
                "cmd": "docker compose ps --format 'table {{.Service}}\\t{{.Status}}\\t{{.Ports}}'\ndocker compose logs --tail 2",
                "antes": ARRIBA, "despues": LIMPIAR,
                "params": [("ps", "los servicios de este proyecto; -a, también los que ya murieron"), ("logs", "los de todos, con el nombre del servicio al principio"),
                           ("logs -f gateway", "solo uno, y se queda esperando"), ("exec gateway sh", "entrar a uno que ya corre")],
                "ojo": "docker compose busca el compose.yaml de la carpeta donde estás (o de las de arriba): en otra carpeta no ve nada. Con -f ruta le dices cuál.",
            },
            {
                "titulo": "Esperar a que el modelo cargue",
                "fn": "service_healthy",
                "archivo": "compose.override.yaml",
                "yaml": "services:\n  gateway:\n    depends_on:\n      clasificador:\n        condition: service_healthy\n  clasificador:\n    healthcheck:\n      test: [\"CMD\", \"python\", \"-c\", \"import urllib.request as u; u.urlopen('http://localhost:9000/')\"]\n      interval: 2s\n      retries: 5\n      start_period: 60s",
                "correr": "docker compose up -d --build 2>&1 | grep -E 'Healthy|Started'",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("depends_on", "el orden de arranque"), ("service_healthy", "espera a que pase el healthcheck, no solo a que arranque"),
                           ("start_period", "tiempo para cargar: las fallas de ese rato no cuentan"), ("compose.override.yaml", "Compose lo suma solo a compose.yaml, si no usas -f")],
                "ojo": "depends_on sin condition solo espera a que el contenedor arranque. Y cuida el arranque nada más: si el clasificador se cae después, el gateway tiene que reintentar.",
            },
            {
                "titulo": "Ver el archivo ya resuelto",
                "fn": "docker compose config",
                "cmd": "echo 'MODELO=v4' > .env\ndocker compose config clasificador\nMODELO=v9 docker compose config clasificador | grep MODELO",
                "params": [(".env", "junto al compose.yaml: llena los ${…}"), ("config", "imprime el resultado sin arrancar nada"),
                           ("MODELO=v9 …", "la variable de tu shell le gana a la de .env")],
                "ojo": ".env solo llena los ${…} del compose.yaml. Para que una variable llegue al contenedor va en environment: o en env_file:.",
            },
            {
                "titulo": "Cambiar un servicio sin tocar el otro",
                "fn": "--build",
                "cmd": "sed -i.bak 's/\"ok\": True/\"ok\": True, \"version\": 5/' gateway/app/main.py\ndocker compose up -d --build gateway 2>&1 | grep -E 'Recreated|Running|Started'\ncurl -s --retry 5 --retry-all-errors localhost:18020/salud",
                "antes": ARRIBA, "despues": LIMPIAR,
                "params": [("sed …", "aquí, el cambio de código: /salud ahora contesta también la versión"), ("--build", "construye otra vez la imagen antes de levantar"), ("gateway", "solo ese servicio (y los que necesita)"),
                           ("--force-recreate", "contenedor nuevo aunque nada haya cambiado"), ("restart gateway", "reinicia el mismo contenedor: no toma ni código ni compose.yaml nuevos")],
                "ojo": "Se corta el servicio unos segundos mientras cambia el contenedor: Compose no hace un despliegue gradual. Eso es de Kubernetes.",
            },
            {
                "titulo": "Apagar todo",
                "fn": "docker compose down",
                "cmd": "docker compose down 2>&1 | grep Removed\ndocker compose ps -a -q | wc -l",
                "antes": ARRIBA, "despues": LIMPIAR,
                "params": [("down", "para y borra los contenedores y la red del proyecto"), ("stop", "solo los para: con start vuelven"),
                           ("down -v", "también borra los volúmenes del archivo"), ("--remove-orphans", "también los de servicios que ya quitaste del archivo")],
                "ojo": "down no toca los volúmenes; down -v borra tu base de datos sin preguntar.",
            },
        ],
    },
    {
        "id": "registries",
        "titulo": "Registry, arquitecturas y GPU",
        "corto": "Publicar",
        "que": "Un registry es el almacén de imágenes (Docker Hub, ECR de AWS, GHCR de GitHub). Aquí: subirla, saber cuál es exactamente y que corra en un servidor que no es tu Mac.",
        "color": "#6150D9",
        "tarjetas": [
            {
                "titulo": "Subir una imagen",
                "fn": "docker push",
                "cmd": "docker tag hoja-gw:v4 localhost:18030/hoja-gw:3f9c2ab\ndocker push localhost:18030/hoja-gw:3f9c2ab 2>&1 | tail -n 1",
                "antes": REGISTRY, "despues": LIMPIAR,
                "params": [("docker tag a b", "le pone otro nombre a la misma imagen: no copia nada"), ("localhost:18030/", "a qué registry va; aquí, uno de prueba (imagen registry:3) en esta Mac"),
                           (":3f9c2ab", "el commit como tag: sabes de qué código salió"), ("digest: sha256:…", "la huella del contenido: guárdala")],
                "ojo": "Sin registry en el nombre, push va a Docker Hub, y ahí el nombre lleva tu usuario: usuario/hoja-gw. El nombre va en minúsculas.",
            },
            {
                "titulo": "Entrar a un registry privado",
                "fn": "docker login",
                "cmd": "echo \"$GHCR_TOKEN\" | docker login ghcr.io -u tu-usuario --password-stdin\naws ecr get-login-password --region us-east-1 | \\\n  docker login -u AWS --password-stdin 123456789012.dkr.ecr.us-east-1.amazonaws.com",
                "sin_correr": "pide una cuenta de GitHub y una de AWS",
                "params": [("--password-stdin", "el token entra por la tubería: no queda en el historial de tu shell"), ("ghcr.io", "GitHub: un token personal (classic) con permiso write:packages"),
                           ("-u AWS", "en ECR el usuario es siempre AWS"), ("get-login-password", "un token de ECR: dura 12 horas y sirve solo en esa región")],
                "ojo": "«pull access denied», «requested access to the resource is denied» y, en ECR, «no basic auth credentials» casi siempre son esto: falta el login, venció, o el nombre no lleva el registry.",
            },
            {
                "titulo": "Correr exactamente lo que probaste",
                "fn": "RepoDigests",
                "cmd": "ref=$(docker image inspect -f '{{index .RepoDigests 0}}' localhost:18030/hoja-gw:v4)\necho \"$ref\"\ndocker run --rm --pull=always \"$ref\" python --version 2>&1 | tail -n 1",
                "antes": LIMPIAR_IMAGENES.replace("hoja-gw hoja-clf hoja-prueba hoja-alba-gateway hoja-alba-clasificador ", "") + SUBIDA + "docker image rm hoja-gw:v4 >/dev/null",
                "despues": "docker tag localhost:18030/hoja-gw:v4 hoja-gw:v4\n" + LIMPIAR,
                "params": [("RepoDigests", "los nombre@digest de la imagen; index 0 toma el primero: si tiene varios, revisa que sea el de tu registry"),
                           ("nombre@sha256:…", "por digest: siempre el mismo contenido"), ("nombre:v4", "por tag: alguien puede subir otra imagen con ese mismo tag"),
                           ("--pull=always", "pregunta al registry aunque ya la tengas; por defecto solo baja lo que falta")],
                "ojo": "En producción despliega por digest, o haz que el registry no deje repetir un tag (en ECR, tag immutability).",
            },
            {
                "titulo": "Para qué procesadores hay imagen",
                "fn": "imagetools inspect",
                "cmd": "docker buildx imagetools inspect python:3.12-slim | grep Platform | grep -v unknown\nuname -m",
                "params": [("imagetools inspect", "lee el registry sin bajar la imagen"), ("linux/amd64", "Intel y AMD: la mayoría de los servidores con GPU"),
                           ("linux/arm64", "Apple Silicon, AWS Graviton, Jetson"), ("uname -m", "tu máquina: arm64 en esta Mac")],
                "ojo": "docker pull elige sola la de tu procesador. Lo que construyes en una Mac con Apple Silicon sale arm64, si no dices otra cosa.",
            },
            {
                "titulo": "Construir en tu Mac para un servidor Intel o AMD",
                "fn": "--platform",
                "cmd": "docker build -q --platform linux/amd64 -t hoja-prueba:amd64 clasificador\ndocker image inspect -f '{{.Os}}/{{.Architecture}}' hoja-prueba:amd64\ndocker run --rm --platform linux/amd64 hoja-prueba:amd64 uname -m",
                "params": [("--platform linux/amd64", "el procesador donde va a correr"), ("docker image inspect", "la prueba de para cuál quedó"),
                           ("linux/amd64,linux/arm64", "las dos en un solo tag (con docker buildx build … --push)")],
                "ojo": "Una imagen arm64 en un servidor amd64 truena con «exec format error». En tu Mac la amd64 corre emulada, más lenta: no midas tiempos ahí.",
            },
            {
                "titulo": "Pedir la GPU",
                "fn": "--gpus",
                "cmd": "docker run --rm --gpus all python:3.12-slim nvidia-smi",
                "marca_salida": "salida en esta Mac, sin GPU NVIDIA",
                "params": [("--gpus all", "todas las GPU NVIDIA de la máquina"), ("--gpus '\"device=0\"'", "solo la GPU 0 (las comillas dobles también van)"),
                           ("nvidia-smi", "no viene en la imagen: lo pone la máquina; si imprime la tabla, la GPU llegó"),
                           ("NVIDIA Container Toolkit", "lo que hay que instalar en el servidor, además del driver")],
                "ojo": "Este error es el mismo que da un servidor con GPU al que le falta el toolkit. No pruebes con alpine: nvidia-smi pide glibc y ahí no corre. El driver va en la máquina y CUDA en la imagen. En una Mac, --gpus no da ni la GPU de Apple.",
            },
            {
                "titulo": "Darle la GPU a un servicio de Compose",
                "fn": "devices",
                "archivo": "compose.gpu.yaml",
                "yaml": "services:\n  clasificador:\n    image: hoja-clf:v4\n    shm_size: 1gb\n    deploy:\n      resources:\n        reservations:\n          devices:\n            - driver: nvidia\n              count: 1\n              capabilities: [gpu]",
                "sin_correr": "pide una GPU NVIDIA",
                "params": [("capabilities: [gpu]", "obligatorio: sin él, Compose da error"), ("count: 1", "cuántas; all para todas"),
                           ("device_ids: [\"0\"]", "en vez de count, cuáles"), ("shm_size", "memoria compartida: por defecto son 64 MB y el DataLoader de PyTorch con workers la llena")],
                "ojo": "count y device_ids no van juntos. Sin este bloque el servicio arranca igual, pero en CPU: revisa torch.cuda.is_available() al inicio.",
            },
        ],
    },
    {
        "id": "diagnostico",
        "titulo": "Se murió: por qué, y limpiar",
        "corto": "Diagnóstico",
        "que": "Primero el código de salida, luego los logs, luego entrar a mirar. Y cómo recuperar disco sin borrar lo de otro proyecto.",
        "color": "#C9461C",
        "tarjetas": [
            {
                "titulo": "Leer el código de salida",
                "fn": "$?",
                "cmd": "docker run --rm --puerto 80 alpine:3.21 2>/dev/null; echo \"opción que no existe: $?\"\ndocker run --rm alpine:3.21 /etc 2>/dev/null; echo \"no se puede ejecutar: $?\"\ndocker run --rm alpine:3.21 uvicorn 2>/dev/null; echo \"comando que no existe: $?\"\ndocker run --rm alpine:3.21 sh -c 'exit 3'; echo \"lo decidió tu programa: $?\"",
                "params": [("125", "falló Docker: opción mala, nombre o puerto ocupado, imagen que no existe"), ("126 y 127", "el comando no se puede ejecutar, o no está en la imagen"),
                           ("137", "128 + 9: lo mataron (memoria, o se acabó el plazo de docker stop)"), ("143", "128 + 15: terminó por el aviso de apagado"),
                           ("1", "error de tu programa: está en docker logs")],
                "ojo": "Arriba de 128, resta 128 y tienes la señal. La excepción es 255: o tu programa salió con -1, o los logs dicen «exec format error», una imagen de otro procesador.",
            },
            {
                "titulo": "¿Lo mató la memoria?",
                "fn": "OOMKilled",
                "cmd": "docker run --name hoja-prueba-oom --memory 32m --memory-swap 32m python:3.12-slim \\\n  python -c 'foto = b\"x\" * 200_000_000'\ndocker inspect -f 'código {{.State.ExitCode}}, OOMKilled {{.State.OOMKilled}}' hoja-prueba-oom\ndocker logs hoja-prueba-oom | wc -c",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("--memory 32m", "el tope de RAM"), ("--memory-swap 32m", "igual al tope: sin swap extra"),
                           ("OOMKilled", "out of memory: el kernel lo mató por pasarse"), ("docker logs … wc -c", "0 bytes: Python no alcanza a escribir ni un traceback")],
                "ojo": "137 con OOMKilled false casi siempre es docker stop o docker kill. Si nadie lo paró, no descartes la memoria: a veces Docker no se entera.",
            },
            {
                "titulo": "Se muere al arrancar: entrar a mirar",
                "fn": "--entrypoint",
                "cmd": "docker logs hoja-prueba-rota 2>&1 | tail -n 1\ndocker run --rm --entrypoint sh hoja-prueba:rota -c 'pwd; ls'",
                "antes": LIMPIAR + "printf 'FROM hoja-gw:v4\\nWORKDIR /srv/app\\n' | docker build -q -t hoja-prueba:rota - >/dev/null\ndocker run -d --name hoja-prueba-rota hoja-prueba:rota >/dev/null\nsleep 3",
                "despues": LIMPIAR,
                "params": [("hoja-prueba-rota", "un gateway que se muere al arrancar"), ("docker logs", "también funciona con el contenedor muerto: empieza por ahí"), ("--entrypoint sh", "misma imagen, pero en vez de tu programa abre sh"),
                           ("-c 'pwd; ls'", "¿estás en la carpeta que crees?, ¿están los archivos?")],
                "ojo": "docker exec no sirve aquí: necesita un contenedor vivo. El error dice que falta app, pero está: el WORKDIR quedó una carpeta más adentro.",
            },
            {
                "titulo": "Saber quién ocupa el puerto",
                "fn": "publish",
                "cmd": "docker run --rm --name hoja-prueba-gw -p 18020:8000 hoja-gw:v4\ndocker ps --filter publish=18020 --format '{{.Names}}: {{.Ports}}'",
                "antes": GW, "despues": LIMPIAR,
                "params": [("port is already allocated", "lo tiene otro contenedor"), ("address already in use", "lo tiene otro programa de tu máquina"),
                           ("--filter publish=18020", "qué contenedor lo publica"), ("lsof -nP -iTCP:18020 -sTCP:LISTEN", "qué programa lo tiene, sea o no Docker")],
                "ojo": "En la Mac, el 5000 lo usa AirPlay. Cambia solo el número de la izquierda (-p 18021:8000): el de la derecha es el de tu servicio.",
            },
            {
                "titulo": "Recuperar disco sin borrar lo de otro proyecto",
                "fn": "prune",
                "cmd": "docker run --label proyecto=hoja-docker --name hoja-prueba-a alpine:3.21 true\ndocker container prune -f --filter label=proyecto=hoja-docker\ndocker ps -a -q --filter label=proyecto=hoja-docker | wc -l",
                "antes": LIMPIAR, "despues": LIMPIAR,
                "params": [("docker system df", "primero esto: cuánto ocupan imágenes, contenedores, volúmenes y caché de build"), ("--label", "una etiqueta tuya, para encontrar tus cosas después"),
                           ("container prune", "borra los contenedores parados; con --filter, solo esos"), ("docker builder prune", "borra caché de build: suele ser lo más pesado y se rehace sola"),
                           ("docker image prune", "borra las imágenes sin tag; con -a, todas las que ningún contenedor usa")],
                "ojo": "docker system prune -a --volumes no pregunta de quién es: se lleva los contenedores parados, las imágenes sin contenedor, la caché y los volúmenes sin nombre de todos tus proyectos. Y docker volume prune -a borra también los que sí tienen nombre.",
            },
        ],
    },
    {
        "id": "trampas",
        "titulo": "Trampas que no truenan",
        "corto": "Trampas",
        "que": "Cosas que corren sin error y dan un resultado malo. En cada una: ✖ así se ve el error, ✔ así sí se arregla.",
        "color": "#C2441D",
        "tarjetas": [
            {
                "titulo": "localhost adentro del contenedor es el contenedor",
                "fn": "CLASIFICADOR_URL",
                "cmd": "docker run -d --name hoja-gw --network hoja-red -p 18020:8000 \\\n  -e CLASIFICADOR_URL=http://localhost:9000 hoja-gw:v4 >/dev/null\nsleep 2\ncurl -s localhost:18020/clasificar/P-1001",
                "antes": LIMPIAR + "docker network create hoja-red >/dev/null\ndocker run -d --name hoja-clf --network hoja-red -p 9000 hoja-clf:v4 >/dev/null",
                "bien": "docker run -d --name hoja-gw --network hoja-red -p 18020:8000 \\\n  -e CLASIFICADOR_URL=http://hoja-clf:9000 hoja-gw:v4 >/dev/null\ncurl -s --retry 5 --retry-all-errors localhost:18020/clasificar/P-1001",
                "despues": LIMPIAR,
                "ojo": "hoja-clf ya está corriendo en esa misma red. El gateway arranca sano y /salud contesta. En tu Mac, sin Docker, localhost:9000 sí servía: por eso engaña. Entre contenedores va el nombre.",
            },
            {
                "titulo": "La caché de RUN no sabe que afuera algo cambió",
                "fn": "RUN",
                "archivo": "Dockerfile",
                "dockerfile": "FROM alpine:3.21\nRUN wget -qO /etiquetas.json http://host.docker.internal:18025/etiquetas.json",
                "antes": "mkdir publicado && cp modelos/v3/etiquetas.json publicado/\n(cd publicado && exec python3 -m http.server 18025 --bind 127.0.0.1 >/dev/null 2>&1) & echo $! > /tmp/hoja-docker-http.pid\n"
                         + espera("localhost:18025/etiquetas.json") + "docker build -q --no-cache -t hoja-prueba:modelo . >/dev/null",
                "correr": "cp modelos/v4/etiquetas.json publicado/   # se publicó la versión nueva\ndocker build -q -t hoja-prueba:modelo . >/dev/null\ndocker run --rm hoja-prueba:modelo cat /etiquetas.json",
                "bien": "FROM alpine:3.21\nARG MODELO\nRUN echo \"modelo $MODELO\" && \\\n    wget -qO /etiquetas.json http://host.docker.internal:18025/etiquetas.json",
                "bien_antes": "mkdir publicado && cp modelos/v3/etiquetas.json publicado/\n(cd publicado && exec python3 -m http.server 18025 --bind 127.0.0.1 >/dev/null 2>&1) & echo $! > /tmp/hoja-docker-http.pid\n"
                              + espera("localhost:18025/etiquetas.json") + "docker build -q --no-cache --build-arg MODELO=v3 -t hoja-prueba:modelo . >/dev/null",
                "bien_correr": "cp modelos/v4/etiquetas.json publicado/\ndocker build -q --build-arg MODELO=v4 -t hoja-prueba:modelo . >/dev/null\ndocker run --rm hoja-prueba:modelo cat /etiquetas.json",
                "despues": "kill $(cat /tmp/hoja-docker-http.pid); rm -f /tmp/hoja-docker-http.pid",
                "ojo": "Docker compara el texto del RUN, no lo que baja: el mismo texto reusa la capa vieja. Pon la versión en un ARG (o en la URL), o usa --no-cache.",
            },
            {
                "titulo": "Un secreto en ARG se queda en la imagen",
                "fn": "TOKEN",
                "archivo": "Dockerfile",
                "dockerfile": "FROM alpine:3.21\nARG TOKEN\nRUN echo \"bajando el modelo\" && test -n \"$TOKEN\"",
                "correr": "docker build -q --build-arg TOKEN=$(cat token.txt) -t hoja-prueba:arg-secreto . 2>/dev/null >/dev/null\ndocker history --no-trunc --format '{{.CreatedBy}}' hoja-prueba:arg-secreto | grep -o 'TOKEN=alba[a-z-]*'",
                "bien": "FROM alpine:3.21\nRUN --mount=type=secret,id=token,env=TOKEN \\\n    echo \"bajando el modelo\" && test -n \"$TOKEN\"",
                "bien_correr": "docker build -q --secret id=token,src=token.txt -t hoja-prueba:secreto . >/dev/null && echo construida\ndocker history --no-trunc --format '{{.CreatedBy}}' hoja-prueba:secreto | grep alba-token || echo 'el token no aparece'",
                "ojo": "Quien baje la imagen lee el token con docker history. El build solo da un aviso (SecretsUsedInArgOrEnv) y sigue. Tampoco sirve COPY .env y luego RUN rm: sigue en la capa de abajo. Si ya la subiste, cambia el token.",
            },
            {
                "titulo": "Borrar en otro RUN no baja el peso",
                "fn": "rm",
                "archivo": "Dockerfile",
                "dockerfile": "FROM alpine:3.21\nRUN head -c 80000000 /dev/urandom > /modelo.bin\nRUN rm /modelo.bin",
                "correr": "docker build -q -t hoja-prueba:borrar .  >/dev/null\ndocker history --format 'table {{.Size}}\\t{{.CreatedBy}}' hoja-prueba:borrar | head -n 3",
                "bien": "FROM alpine:3.21\nRUN head -c 80000000 /dev/urandom > /modelo.bin && \\\n    rm /modelo.bin",
                "bien_correr": "docker build -q -t hoja-prueba:borrar-bien . >/dev/null\ndocker history --format 'table {{.Size}}\\t{{.CreatedBy}}' hoja-prueba:borrar-bien | head -n 2",
                "ojo": "Adentro ya no ves el archivo, pero sus 80 MB viajan en cada pull. Úsalo y bórralo en el mismo RUN, o hazlo en otra etapa.",
            },
            {
                "titulo": "latest no es la más nueva",
                "fn": "latest",
                "cmd": "docker build -q -t hoja-prueba --build-arg V=v3 modelos >/dev/null\ndocker build -q -t hoja-prueba:v4 --build-arg V=v4 modelos >/dev/null\ndocker run --rm hoja-prueba:latest",
                "antes": "docker image rm hoja-prueba:latest >/dev/null 2>&1 || true\nprintf 'FROM alpine:3.21\\nARG V\\nENV V=$V\\nCMD [\"sh\", \"-c\", \"echo soy la $V\"]\\n' > modelos/Dockerfile",
                "bien": "docker build -q -t hoja-prueba:v4 --build-arg V=v4 modelos >/dev/null\ndocker run --rm hoja-prueba:v4",
                "ojo": "latest es solo el tag que Docker pone cuando no escribes ninguno: la v4 se construyó después y latest sigue en la v3. Además, docker run no revisa si en el registry hay otra.",
            },
            {
                "titulo": "-v con la ruta mal escrita crea una carpeta vacía",
                "fn": "-v",
                "cmd": "docker run --rm -v \"$PWD/modelo\":/modelos alpine:3.21 ls /modelos\necho \"código: $?\"",
                "bien": "docker run --rm --mount type=bind,src=\"$PWD/modelo\",dst=/modelos alpine:3.21 ls /modelos",
                "ojo": "La carpeta es modelos, no modelo: con -v Docker la crea vacía y el servicio arranca sin modelo. --mount sí avisa.",
            },
            {
                "titulo": "compose up no ve tu código nuevo",
                "fn": "up",
                "cmd": "sed -i.bak 's/\"ok\": True/\"ok\": True, \"version\": 5/' gateway/app/main.py\ndocker compose up -d >/dev/null 2>&1\ncurl -s localhost:18020/salud",
                "antes": ARRIBA,
                "bien": "sed -i.bak 's/\"ok\": True/\"ok\": True, \"version\": 5/' gateway/app/main.py\ndocker compose up -d --build >/dev/null 2>&1\ncurl -s --retry 5 --retry-all-errors localhost:18020/salud",
                "despues": LIMPIAR,
                "ojo": "Si la imagen ya existe, up la usa tal cual y sigue contestando el código viejo. Mientras programas, docker compose up --build siempre.",
            },
        ],
    },
]


def versiones() -> list[str]:
    def v(orden: str) -> str:
        return subprocess.run(orden, shell=True, capture_output=True, text=True).stdout.strip()

    return [f"Mac con Apple Silicon (arm64) · Docker Engine {v('docker version -f {{.Server.Version}}')} en {v('docker version -f {{.Server.Platform.Name}}').split(' (')[0]}",
            f"Compose {v('docker compose version --short')} · Buildx {v('docker buildx version').split()[1].split('-')[0]} · python:3.12-slim, alpine:3.21 y registry:3"]


HOJA = Hoja(
    id="docker",
    titulo="Docker: run, Dockerfile, Compose y diagnóstico",
    h1="Docker",
    kicker="Contenedores · hoja rápida",
    descripcion="Hoja rápida de Docker para servicios de ML: correr, escribir el Dockerfile, caché, redes, volúmenes, Compose, registries y diagnóstico, con la salida real de cada comando.",
    lead="%%N%% tarjetas en %%S%% pestañas, en el orden en que se usa Docker. Cada salida es real: el comando corrió en una Mac con Docker Desktop sobre "
         "los servicios de abajo. Lo resaltado en amarillo es lo que enseña la tarjeta, «Ojo» es lo que falla sin avisar y ← → cambian de pestaña. "
         "Los nombres llevan <b>hoja-</b> solo para no chocar con otros proyectos: en el tuyo serían <b>gateway</b> y <b>clasificador</b>.",
    datos_titulo="<b>Los servicios de partida</b> El gateway y el clasificador de Alba, un marketplace de cosas usadas que clasifica las fotos. Se cierra solo al cambiar de pestaña.",
    datos=[
        ("/alba", "gateway/       → imagen hoja-gw:v4, puerto 8000\n  Dockerfile  .dockerignore  requirements.txt\n  app/main.py\nclasificador/  → imagen hoja-clf:v4, puerto 9000\n  Dockerfile  servidor.py  lote.py\ncompose.yaml\nmodelos/v3  modelos/v4   (etiquetas.json)\ntoken.txt                (de mentira)"),
        ("gateway/app/main.py", GATEWAY),
        ("clasificador/Dockerfile", DOCKERFILE_CLF),
        ("clasificador/servidor.py", CLASIFICADOR),
    ],
    secciones=SECCIONES,
    fuentes=AQUI,
    crear_mundo=crear_mundo,
    versiones=versiones,
    entorno={"DOCKER_CLI_HINTS": "false"},
)

if __name__ == "__main__":
    try:
        HOJA.main()
    finally:
        if "--render" not in sys.argv:
            subprocess.run(["bash", "-c", LIMPIAR_IMAGENES], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
