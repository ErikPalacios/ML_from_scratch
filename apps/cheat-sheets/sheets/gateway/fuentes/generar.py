# /// script
# requires-python = "==3.13.*"
# dependencies = [
#   "fastapi==0.170.8",
#   "starlette==1.11.2",
#   "pydantic==2.14.4",
#   "uvicorn==0.58.0",
#   "httpx2==2.18.4",
#   "requests==2.34.2",
#   "prometheus-client==0.27.0",
#   "python-multipart==0.0.37",
#   "pytest==9.2.0",
# ]
# ///
"""Hoja rápida de FastAPI en producción: el gateway que va entre los clientes y el modelo.

    uv run generar.py               corre lo nuevo o lo que cambió, y escribe ../gateway.html

Las tarjetas con `app.py` levantan un uvicorn de verdad en el puerto 18000 (en `antes`), se prueban con curl y se apagan
por su PID (en `despues`). El modelo es de mentira (`modelo.py`, puerto 18001): contesta siempre lo mismo, y con variables
de entorno se hace lento o falla. Las opciones están en `tools/hoja_rapida.py`; las reglas, en `sheets/GUIA.md`.
"""

from __future__ import annotations

import re
import struct
import sys
import zlib
from importlib.metadata import version
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[2] / "tools"))
from hoja_rapida import PATH_LIMPIO, Hoja  # noqa: E402

# ---------------------------------------------------------------------------------------------------------------
# El mundo: lo que ya está en la carpeta antes de cada tarjeta
# ---------------------------------------------------------------------------------------------------------------

BASE_PY = '''\
import asyncio, hashlib, json, logging, os, random, secrets, time, uuid
from contextlib import asynccontextmanager
from typing import Annotated, Literal

import httpx2
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, Request, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI()
CATEGORIAS = ["Bicicletas", "Celulares", "Guitarras", "Joyería"]
PUBLICACIONES = {
    "P-1001": {"titulo": "Bicicleta de montaña R29", "precio_mxn": 5400},
    "P-1002": {"titulo": "Moto G84 128 GB", "precio_mxn": 3899},
}
URL_MODELO = "http://127.0.0.1:18001"

async def abrir_modelo():      # un solo cliente HTTP para toda la app (pestaña Modelo)
    async with httpx2.AsyncClient(base_url=URL_MODELO, timeout=2) as cliente:
        yield cliente

# pide FastAPI 0.166 o más nuevo; con uno anterior, usa Modelo 2
Modelo = Annotated[httpx2.AsyncClient, Depends(abrir_modelo, scope="lifespan")]
'''

MODELO_PY = '''\
import asyncio, os
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse

app = FastAPI()
LENTO = float(os.getenv("LENTO", "0.05"))   # segundos por foto
FALLAS = int(os.getenv("FALLAS", "0"))      # cuántas veces falla antes de contestar bien
intentos, puertos = 0, set()

@app.post("/predict")
async def predict(request: Request):
    global intentos
    intentos += 1
    puertos.add(request.client.port)        # cada conexión llega de un puerto distinto
    await request.body()
    await asyncio.sleep(LENTO)
    if intentos <= FALLAS:
        raise HTTPException(503, "cargando los pesos")
    return {"top1": "Bicicletas", "prob": 0.94, "modelo": "v3"}

@app.get("/ready")
async def ready():
    return {"listo": True}

@app.get("/conexiones")
async def conexiones():
    return len(puertos)

@app.post("/a-pedazos")
async def a_pedazos():         # manda un pedazo cada 0.3 s
    async def pedazos():
        for _ in range(5):
            await asyncio.sleep(0.3)
            yield b"."
    return StreamingResponse(pedazos())
'''

COBROS_PY = '''\
import asyncio
from typing import Annotated
from fastapi import FastAPI, Header

app = FastAPI()
cobros, vistos = [], set()     # vistos: las llaves que ya llegaron

@app.post("/destacar/{publicacion_id}")
async def destacar(publicacion_id: str, idempotency_key: Annotated[str | None, Header()] = None):
    if idempotency_key in vistos:
        return {"ok": True, "repetida": True}
    if idempotency_key:
        vistos.add(idempotency_key)
    cobros.append(publicacion_id)           # aquí se cobra
    if len(cobros) == 1:
        await asyncio.sleep(0.5)            # cobró, pero la respuesta tarda
    return {"ok": True}

@app.get("/cobros")
async def ver():
    return cobros
'''

APP_PY = '''\
from fastapi import FastAPI

app = FastAPI()

@app.get("/")
async def inicio():
    return {"servicio": "gateway"}
'''


def png(lado: int = 64) -> bytes:
    """Una foto PNG válida y chica, sin depender de Pillow."""
    def trozo(tipo: bytes, datos: bytes) -> bytes:
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))
    filas = b"".join(b"\0" + bytes(v for x in range(lado) for v in (x * 4, y * 4, 128)) for y in range(lado))
    return (b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", lado, lado, 8, 2, 0, 0, 0))
            + trozo(b"IDAT", zlib.compress(filas, 9)) + trozo(b"IEND", b""))


def crear_mundo(raiz: Path) -> None:
    raiz.mkdir(parents=True, exist_ok=True)
    for nombre, texto in (("base.py", BASE_PY), ("modelo.py", MODELO_PY), ("cobros.py", COBROS_PY), ("app.py", APP_PY)):
        (raiz / nombre).write_text(texto, encoding="utf-8")
    (raiz / "bici.png").write_bytes(png())


# ---------------------------------------------------------------------------------------------------------------
# Levantar y apagar servidores (no se ve en la hoja): cada uno deja su PID en `pids` y su salida en `<módulo>.log`
# ---------------------------------------------------------------------------------------------------------------


def servir(modulo: str = "app", puerto: int = 18000, entorno: str = "", opciones: str = "") -> str:
    return (f"{entorno} uvicorn {modulo}:app --port {puerto} {opciones} > {modulo}.log 2>&1 < /dev/null &\n"
            "echo $! >> pids\n"
            f"for i in $(seq 100); do nc -z 127.0.0.1 {puerto} 2>/dev/null && break; sleep 0.1; done\n"
            f"nc -z 127.0.0.1 {puerto} 2>/dev/null || {{ cat {modulo}.log; exit 1; }}\n")


APP = servir()
MODELO = servir("modelo", 18001)
MODELO_LENTO = servir("modelo", 18001, entorno="LENTO=3")
APAGAR = """
for p in $(cat pids 2>/dev/null); do
  kill $p 2>/dev/null
  for i in $(seq 40); do kill -0 $p 2>/dev/null || break; sleep 0.1; done
  kill -9 $p 2>/dev/null
done
true
"""


def con_app(antes: str = APP, **tarjeta) -> dict:
    """Una tarjeta que se prueba contra un servidor prendido."""
    return {"antes": antes, "despues": APAGAR, **tarjeta}


SECCIONES = [
    {
        "id": "fastapi",
        "titulo": "Lo básico: rutas, datos y errores",
        "corto": "Rutas",
        "que": "Un gateway es la API que va entre los clientes y el modelo. Aquí: contestar, leer datos, recibir una foto y decir que no.",
        "color": "#1F5FAE",
        "tarjetas": [
            con_app(
                titulo="La API más chica",
                fn="@app.get",
                archivo="app.py",
                py=APP_PY,
                correr="curl -s localhost:18000/",
                params=[("app", "la aplicación: junta todas las rutas"),
                        ('@app.get("/")', "cuando llegue un GET a /, corre la función de abajo; también hay post, put y delete"),
                        ("return {...}", "un dict sale como JSON, con código 200"),
                        ("/docs", "ábrelo en el navegador: página para probar cada ruta, hecha sola a partir del código")],
                ojo="El servidor ya está prendido (tarjeta 2). Aquí usa el puerto 18000 para no chocar con el tuyo; sin --port es el 8000.",
            ),
            {
                "titulo": "Prender el servidor",
                "fn": "uvicorn",
                "cmd": "uvicorn app:app --port 18000 > uvicorn.log 2>&1 &\ncurl -s --retry 5 --retry-connrefused localhost:18000/; echo\nkill $!; wait $!\ncat uvicorn.log",
                "params": [("app:app", "archivo app.py, variable app"),
                           ("--reload", "se reinicia al guardar un archivo: solo mientras desarrollas"),
                           ("--host 0.0.0.0", "acepta conexiones de afuera; sin él, solo las de tu máquina"),
                           ("> uvicorn.log 2>&1 &", "en segundo plano y con el log a un archivo; para verlo en vivo, quita todo esto"),
                           ("--retry-connrefused", "curl insiste mientras el servidor termina de prender")],
                "ojo": "Dentro de un contenedor hace falta --host 0.0.0.0: sin él, el servidor prende bien y nadie de afuera lo alcanza.",
            },
            con_app(
                titulo="Un dato en la ruta, y 404 si no existe",
                fn="HTTPException",
                archivo="app.py",
                py='''\
                from base import *

                @app.get("/publicaciones/{publicacion_id}")
                async def leer(publicacion_id: str):
                    if publicacion_id not in PUBLICACIONES:
                        raise HTTPException(404, f"no existe {publicacion_id}")
                    return PUBLICACIONES[publicacion_id]
                ''',
                correr="curl -s -w '  → %{http_code}\\n' localhost:18000/publicaciones/P-1001\ncurl -s -w '  → %{http_code}\\n' localhost:18000/publicaciones/P-9999",
                params=[("from base import *", "trae app, los import y los datos de «De partida», arriba"),
                        ("{publicacion_id}", "ese pedazo de la ruta llega como parámetro de la función"),
                        ("raise HTTPException", "corta ahí y contesta con ese código y {\"detail\": …}"),
                        ("-w '%{http_code}'", "curl imprime también el código de la respuesta")],
                ojo="Va con raise, no con return: si la regresas, no es un error para FastAPI.",
            ),
            con_app(
                titulo="Un dato después del ?, con límites",
                fn="Query",
                archivo="app.py",
                py='''\
                from base import *

                @app.get("/categorias")
                async def categorias(k: Annotated[int, Query(ge=1, le=4)] = 2):
                    return CATEGORIAS[:k]
                ''',
                correr="curl -s localhost:18000/categorias; echo\ncurl -s 'localhost:18000/categorias?k=3'; echo\ncurl -s 'localhost:18000/categorias?k=9' | jq -c '.detail[0] | {loc, msg}'",
                params=[("k: int", "convierte el texto de la URL a número; si no se puede, contesta 422"),
                        ("ge=1, le=4", "mayor o igual que 1, menor o igual que 4 (gt y lt son sin el igual)"),
                        ("= 2", "el valor si no lo mandan; sin él, es obligatorio")],
                ojo="La URL va entre comillas en la terminal: zsh toma el ? como comodín.",
            ),
            con_app(
                titulo="Recibir una foto",
                fn="UploadFile",
                archivo="app.py",
                py='''\
                from base import *

                @app.post("/clasificar")
                async def clasificar(foto: UploadFile):
                    datos = await foto.read()
                    return {"nombre": foto.filename, "tipo": foto.content_type, "bytes": len(datos)}
                ''',
                correr="curl -s -F foto=@bici.png localhost:18000/clasificar",
                params=[("foto: UploadFile", "el archivo que llegó en el campo foto del formulario"),
                        ("await foto.read()", "los bytes; la segunda lectura da vacío, salvo que hagas await foto.seek(0)"),
                        ("-F foto=@bici.png", "curl manda el formulario; @ es «el contenido de este archivo»")],
                ojo="Necesita el paquete python-multipart. No le pongas tú el Content-Type a curl: con -F lo arma él, con el separador que hace falta.",
            ),
            con_app(
                titulo="Pedir una llave antes de entrar",
                fn="Depends",
                antes=servir(entorno="LLAVE=llave-de-prueba"),
                archivo="app.py",
                py='''\
                from base import *
                LLAVE = os.environ["LLAVE"].encode()

                async def con_llave(x_api_key: Annotated[str, Header()]):
                    if not secrets.compare_digest(x_api_key.encode(), LLAVE):
                        raise HTTPException(401, "llave inválida")

                @app.get("/categorias", dependencies=[Depends(con_llave)])
                async def categorias():
                    return CATEGORIAS
                ''',
                correr="curl -s -H 'X-API-Key: otra' localhost:18000/categorias; echo\ncurl -s -H 'X-API-Key: llave-de-prueba' localhost:18000/categorias",
                params=[('os.environ["LLAVE"]', "la llave sale de una variable de entorno; si falta, la app no prende"),
                        ("Depends(con_llave)", "una dependencia: corre antes que la ruta, y si lanza un error la ruta no corre"),
                        ("x_api_key … Header()", "lee el header X-API-Key (los guiones se vuelven _)"),
                        ("compare_digest", "compara sin revelar por el tiempo cuántas letras coinciden"),
                        ("APIRouter(dependencies=…)", "la misma llave para todas las rutas de un grupo")],
                ojo="Aquí el servidor se prendió con LLAVE=llave-de-prueba. No uses os.getenv con un valor de repuesto: si se te olvida la variable, cualquiera entra con él. Sin el header, la respuesta es 422 y no 401.",
            ),
        ],
    },
    {
        "id": "contrato",
        "titulo": "El contrato: qué entra y qué sale",
        "corto": "Contrato",
        "que": "Decir con tipos qué aceptas y qué contestas. Lo que no cumple se rechaza antes de gastar tiempo del modelo.",
        "color": "#3D5AFE",
        "tarjetas": [
            con_app(
                titulo="Recibir un JSON con forma fija",
                fn="BaseModel",
                archivo="app.py",
                py='''\
                from base import *

                class Publicacion(BaseModel):
                    titulo: str = Field(min_length=3)
                    precio_mxn: int = Field(gt=0)
                    categoria: Literal["Bicicletas", "Celulares", "Guitarras", "Joyería"]

                @app.post("/publicaciones", status_code=201)
                async def publicar(p: Publicacion):
                    return {"id": "P-1007", "titulo": p.titulo}
                ''',
                correr="""curl -s -w '  → %{http_code}\\n' localhost:18000/publicaciones \\
  --json '{"titulo": "Guitarra acústica", "precio_mxn": 3200, "categoria": "Guitarras"}'""",
                params=[("BaseModel", "de Pydantic: la lista de campos con su tipo"),
                        ("Field(gt=0)", "una regla extra: mayor que 0"),
                        ("Literal[...]", "solo uno de esos valores, escrito igual"),
                        ("--json", "curl hace un POST con Content-Type: application/json (curl 7.82 o más nuevo)")],
                ojo="Pydantic convierte lo que puede: \"3200\" entre comillas también pasa como 3200. Para exigir el tipo exacto, Field(strict=True).",
            ),
            con_app(
                titulo="Leer un 422: qué campo falló",
                fn=".detail",
                antes='''cat > app.py <<'FIN'
from base import *

class Publicacion(BaseModel):
    titulo: str = Field(min_length=3)
    precio_mxn: int = Field(gt=0)
    categoria: Literal["Bicicletas", "Celulares", "Guitarras", "Joyería"]

@app.post("/publicaciones", status_code=201)
async def publicar(p: Publicacion):
    return {"id": "P-1007", "titulo": p.titulo}
FIN
''' + APP,
                cmd="""curl -s localhost:18000/publicaciones \\
  --json '{"titulo": "Guitarra", "precio_mxn": -5}' | jq -c '.detail[] | {type, loc, msg}'""",
                params=[("type", "el nombre fijo del error: úsalo en tu código, no el msg"),
                        ("loc", "dónde: body, query, path o header, y luego el campo"),
                        ("msg", "la explicación para una persona"),
                        ("input", "lo que llegó (también viene en la respuesta)")],
                ojo="Es la app de la tarjeta 1. Un 422 lo contesta FastAPI y tu función ni corre: para que quede en tus logs, usa un middleware (Métricas 3).",
            ),
            con_app(
                titulo="Que no se escape un campo interno",
                fn="response_model",
                archivo="app.py",
                py='''\
                from base import *

                class Prediccion(BaseModel):
                    top1: str
                    prob: float

                @app.get("/prediccion", response_model=Prediccion)
                async def prediccion():
                    return {"top1": "Bicicletas", "prob": 0.94, "telefono_vendedor": "555-0101"}
                ''',
                correr="curl -s localhost:18000/prediccion",
                params=[("response_model", "la forma de la respuesta: lo que no está en ella se quita"),
                        ("-> Prediccion", "lo mismo, como tipo de retorno de la función")],
                ojo="También valida: si te falta un campo de la respuesta, el cliente recibe un 500, porque el error es tuyo y no de quien llama.",
            ),
            con_app(
                titulo="Tope de tamaño: 413",
                fn="max_body_size",
                antes="head -c 20000 /dev/zero > pesada.png\n" + APP,
                archivo="app.py",
                py='''\
                from base import *

                @app.post("/clasificar", max_body_size=10_000)
                async def clasificar(foto: UploadFile):
                    return {"bytes": foto.size}
                ''',
                correr="wc -c bici.png pesada.png\ncurl -s -w '  → %{http_code}\\n' -F foto=@bici.png localhost:18000/clasificar\ncurl -s -w '  → %{http_code}\\n' -F foto=@pesada.png localhost:18000/clasificar",
                params=[("max_body_size", "bytes de todo el cuerpo: la foto y lo que agrega el formulario"),
                        ("FastAPI(max_body_size=…)", "el mismo tope para todas las rutas"),
                        ("10 * 1024 * 1024", "un valor común para fotos: 10 MB (aquí 10,000 bytes para que se vea)"),
                        ("Content Too Large", "este error llega como texto, no como JSON")],
                ojo="Existe desde FastAPI 0.164. Con una anterior no hay tope: ponlo en el proxy de enfrente (client_max_body_size en nginx). No mide los píxeles: un PNG de pocos KB puede ocupar cientos de MB al abrirlo.",
            ),
            con_app(
                titulo="Rechazar lo que no es una foto: 415",
                fn="startswith",
                antes="echo 'hola' > notas.txt\n" + APP,
                archivo="app.py",
                py='''\
                from base import *
                FIRMAS = (b"\\xff\\xd8\\xff", b"\\x89PNG\\r\\n\\x1a\\n")

                @app.post("/clasificar")
                async def clasificar(foto: UploadFile):
                    datos = await foto.read()
                    if not datos.startswith(FIRMAS):
                        raise HTTPException(415, "solo JPEG o PNG")
                    return {"bytes": len(datos)}
                ''',
                correr="curl -s -w '  → %{http_code}\\n' -F 'foto=@notas.txt;type=image/png' localhost:18000/clasificar\ncurl -s -w '  → %{http_code}\\n' -F foto=@bici.png localhost:18000/clasificar",
                params=[("FIRMAS", "cómo empiezan siempre un JPEG y un PNG, en bytes"),
                        ("415", "Unsupported Media Type: formato que no aceptas"),
                        (";type=image/png", "curl miente sobre el tipo, como podría hacerlo cualquier cliente")],
                ojo="foto.content_type es lo que dice el cliente, no lo que hay adentro. Que empiece bien tampoco asegura que se pueda abrir: si al abrirla falla, contesta 400.",
            ),
            con_app(
                titulo="Poner versión a la API",
                fn="APIRouter",
                archivo="app.py",
                py='''\
                from base import *
                v1 = APIRouter(prefix="/v1")

                @v1.get("/categorias")
                async def categorias():
                    return CATEGORIAS

                app.include_router(v1)
                ''',
                correr="curl -s -w '  → %{http_code}\\n' localhost:18000/v1/categorias\ncurl -s -w '  → %{http_code}\\n' localhost:18000/categorias",
                params=[("APIRouter", "un grupo de rutas que se arma aparte, por ejemplo en otro archivo"),
                        ('prefix="/v1"', "se pone delante de todas sus rutas"),
                        ("include_router", "las conecta a la app")],
                ojo="Agregar un campo a la respuesta no rompe a nadie; quitarlo o cambiarle el tipo sí: eso va en /v2 y /v1 sigue viva un tiempo.",
            ),
        ],
    },
    {
        "id": "async",
        "titulo": "async contra hilos",
        "corto": "async",
        "que": "Un solo hilo, el event loop, atiende a todos por turnos. Si una función no suelta el turno, todos esperan.",
        "color": "#8E5BE6",
        "tarjetas": [
            {
                "titulo": "Esperar sin frenar a los demás",
                "fn": "await",
                "py": '''\
                import asyncio, time
                async def bloquea(): time.sleep(0.2)
                async def cede(): await asyncio.sleep(0.2)
                async def tres(tarea): await asyncio.gather(tarea(), tarea(), tarea())

                for tarea in (bloquea, cede):
                    inicio = time.perf_counter()
                    asyncio.run(tres(tarea))
                    print(tarea.__name__, round(time.perf_counter() - inicio, 1), "s")
                ''',
                "params": [("await", "«espero esto; mientras, atiende a otro»: solo ahí se suelta el turno"),
                           ("time.sleep", "representa cualquier llamada que bloquea: requests, abrir una imagen, correr un modelo"),
                           ("asyncio.gather", "arranca varias a la vez y espera a todas")],
                "ojo": "async def no hace rápida a una función. Sin un await adentro, corre de principio a fin y nadie más avanza.",
            },
            con_app(
                titulo="Código que bloquea: ruta con def, sin async",
                fn="def",
                archivo="app.py",
                py='''\
                from base import *

                @app.get("/reporte")
                def reporte():
                    time.sleep(0.5)      # una librería que no es async
                    return {"ok": True}
                ''',
                correr="seq 3 | xargs -P 3 -I{} curl -s -w '  %{time_total} s\\n' localhost:18000/reporte",
                params=[("def", "FastAPI la corre en un hilo aparte: el event loop queda libre"),
                        ("40", "los hilos que hay por proceso; la petición 41 espera a que se libere uno"),
                        ("xargs -P 3", "tres curl al mismo tiempo")],
                ojo="La regla corta: si adentro usas await, async def; si llamas algo que bloquea, def. Lo que sale mal es bloquear dentro de async def.",
            ),
            con_app(
                titulo="Un pedazo que bloquea dentro de async def",
                fn="asyncio.to_thread",
                archivo="app.py",
                py='''\
                from base import *
                def preparar(datos):
                    time.sleep(0.5)      # aquí iría abrir la foto y cambiarle el tamaño
                    return hashlib.sha256(datos).hexdigest()[:8]
                @app.post("/clasificar")
                async def clasificar(foto: UploadFile):
                    return {"huella": await asyncio.to_thread(preparar, await foto.read())}
                @app.get("/healthz")
                async def healthz(): return "vivo"
                ''',
                correr="curl -s -w '  %{time_total} s\\n' -F foto=@bici.png localhost:18000/clasificar &\nsleep 0.1; curl -s -w '  %{time_total} s\\n' localhost:18000/healthz; wait",
                params=[("to_thread(f, dato)", "corre f(dato) en un hilo y la espera sin bloquear; van sin paréntesis de llamada"),
                        ("/healthz", "contesta al instante aunque la foto siga en proceso")],
                ojo="Un hilo no se puede cancelar: si el cliente se va, el trabajo sigue hasta terminar. Limita cuántos corren a la vez (pestaña Carga).",
            ),
            con_app(
                titulo="Dos llamadas al mismo tiempo",
                fn="asyncio.gather",
                antes=servir("modelo", 18001, entorno="LENTO=0.4") + APP,
                archivo="app.py",
                py='''\
                from base import *

                @app.post("/comparar")
                async def comparar(modelo: Modelo):
                    inicio = time.perf_counter()
                    a, b = await asyncio.gather(modelo.post("/predict"), modelo.post("/predict"))
                    return {"codigos": [a.status_code, b.status_code],
                            "segundos": round(time.perf_counter() - inicio, 1)}
                ''',
                correr="curl -s -X POST localhost:18000/comparar",
                params=[("gather(a, b)", "las dos salen juntas: el total es lo que tarda la más lenta, no la suma"),
                        ("return_exceptions=True", "si una falla, te da el error como resultado en vez de lanzarlo"),
                        ("Modelo", "el cliente HTTP compartido (siguiente pestaña)")],
                ojo="Aquí el modelo tarda 0.4 s por foto. Si una falla sin return_exceptions, gather lanza el error y la otra sigue corriendo sola.",
            ),
            con_app(
                titulo="Encontrar quién bloquea el event loop",
                fn="PYTHONASYNCIODEBUG",
                antes='''cat > app.py <<'FIN'
from base import *

@app.get("/lenta")
async def lenta():
    time.sleep(0.3)
    return {"ok": True}
FIN
''',
                cmd="PYTHONASYNCIODEBUG=1 uvicorn app:app --port 18000 > uvicorn.log 2>&1 &\ncurl -s --retry 5 --retry-connrefused localhost:18000/lenta; echo\nkill $!; wait $!\ngrep -B 1 Executing uvicorn.log | grep -oE '\"[A-Z]+ /.*|took .*' | tail -n 2",
                params=[("PYTHONASYNCIODEBUG=1", "asyncio avisa de cada paso que ocupó el event loop más de 0.1 s"),
                        ("Executing <Task …> took …", "el aviso: cuánto tardó ese paso, pero no de qué ruta era"),
                        ("-B 1", "trae también la línea de arriba, la de la petición: ahí está la ruta")],
                ojo="Esa app hace un time.sleep(0.3) dentro de async def. El modo debug es lento: úsalo en tu máquina, no en producción.",
            ),
        ],
    },
    {
        "id": "upstream",
        "titulo": "Llamar al modelo",
        "corto": "Modelo",
        "que": "El modelo vive en otro servicio. Aquí: un cliente HTTP compartido, cuánto esperar, cuándo repetir y qué contestar si no responde.",
        "color": "#0C7A5B",
        "tarjetas": [
            con_app(
                titulo="Un cliente HTTP para toda la app",
                fn='scope="lifespan"',
                antes=MODELO + APP,
                archivo="app.py",
                py='''\
                from base import *

                async def abrir_modelo():
                    async with httpx2.AsyncClient(base_url=URL_MODELO, timeout=2) as cliente:
                        yield cliente      # la app atiende
                Modelo = Annotated[httpx2.AsyncClient, Depends(abrir_modelo, scope="lifespan")]

                @app.post("/clasificar")
                async def clasificar(foto: UploadFile, modelo: Modelo):
                    return (await modelo.post("/predict", content=await foto.read())).json()
                ''',
                correr="curl -s -F foto=@bici.png localhost:18000/clasificar",
                params=[('scope="lifespan"', "se abre una vez al prender y se cierra al apagar. Existe desde FastAPI 0.166; con una anterior, usa la tarjeta 2"),
                        ("AsyncClient", "guarda conexiones abiertas y las reutiliza: por eso es uno solo"),
                        ("base_url", "la dirección del modelo; en cada llamada pones solo la ruta"),
                        ("httpx2", "la continuación de httpx, con los mismos nombres: si tu proyecto usa httpx, todo esto sirve igual con import httpx")],
                ojo="Las demás tarjetas usan este mismo Modelo, que ya viene en base.py. Con --workers 4 hay cuatro clientes: uno por proceso.",
            ),
            con_app(
                titulo="Lo mismo, en cualquier versión de FastAPI",
                fn="lifespan",
                antes=MODELO + APP,
                archivo="app.py",
                py='''\
                from base import *

                @asynccontextmanager
                async def lifespan(app):
                    async with httpx2.AsyncClient(base_url=URL_MODELO, timeout=2) as cliente:
                        app.state.modelo = cliente
                        yield

                app = FastAPI(lifespan=lifespan)

                @app.post("/clasificar")
                async def clasificar(request: Request):
                    return (await request.app.state.modelo.post("/predict")).json()
                ''',
                correr="curl -s -X POST localhost:18000/clasificar",
                params=[("antes del yield", "corre al prender, antes de aceptar peticiones"),
                        ("después del yield", "corre al apagar"),
                        ("app.state", "un lugar para guardar lo que comparten las rutas; se lee con request.app.state")],
                ojo="Es la forma que verás en casi todo el código que ya existe (desde FastAPI 0.93). @app.on_event(\"startup\") es más vieja: si la app tiene lifespan, esos eventos ya no corren, y no hay error.",
            ),
            con_app(
                titulo="Cuánto esperar, y 504 si no llega",
                fn="Timeout",
                antes=MODELO_LENTO + APP,
                archivo="app.py",
                py='''\
                from base import *
                ESPERA = httpx2.Timeout(0.5, connect=0.2)

                @app.post("/clasificar")
                async def clasificar(modelo: Modelo):
                    try:
                        return (await modelo.post("/predict", timeout=ESPERA)).json()
                    except httpx2.TimeoutException:
                        raise HTTPException(504, "el modelo no contestó a tiempo")
                ''',
                correr="curl -s -w '  → %{http_code} en %{time_total} s\\n' -X POST localhost:18000/clasificar",
                params=[("0.5", "segundos para leer, escribir y esperar una conexión libre"),
                        ("connect=0.2", "para conectarse, aparte: si está vivo, conecta en milisegundos"),
                        ("TimeoutException", "cubre los cuatro: connect, read, write y pool"),
                        ("504", "Gateway Timeout: yo estoy bien, el de atrás no contestó")],
                ojo="Aquí el modelo tarda 3 s. Sin timeout=, httpx2 espera 5 s por operación; quien te llama seguramente ya se fue.",
            ),
            con_app(
                titulo="Traducir los errores del modelo",
                fn="raise_for_status",
                antes=APP,
                archivo="app.py",
                py='''\
                from base import *

                @app.post("/clasificar")
                async def clasificar(modelo: Modelo):
                    try:
                        r = await modelo.post("/predict")
                        return r.raise_for_status().json()
                    except httpx2.ConnectError:
                        raise HTTPException(503, "modelo no disponible", {"Retry-After": "1"})
                    except httpx2.HTTPStatusError as e:
                        raise HTTPException(502, f"el modelo contestó {e.response.status_code}")
                ''',
                correr="curl -s -w '  → %{http_code}\\n' -X POST localhost:18000/clasificar",
                params=[("raise_for_status()", "lanza HTTPStatusError si la respuesta fue 4xx o 5xx; si no, regresa la respuesta"),
                        ("ConnectError", "nadie contesta en esa dirección: aquí el modelo está apagado"),
                        ("502", "contestó, pero mal"), ("503", "no está; Retry-After dice en cuántos segundos volver")],
                ojo="Sin raise_for_status, un 500 del modelo pasa como respuesta buena. El timeout va en su propio except (tarjeta 3). No copies str(e) en el detail: trae direcciones internas.",
            ),
            con_app(
                titulo="Repetir con espera creciente y al azar",
                fn="random.uniform",
                antes=servir("modelo", 18001, entorno="FALLAS=2") + APP,
                archivo="app.py",
                py='''\
                from base import *

                @app.post("/clasificar")
                async def clasificar(modelo: Modelo):
                    for n in range(3):
                        if n > 0: await asyncio.sleep(random.uniform(0, 0.1 * 2**n))
                        r = await modelo.post("/predict")
                        if r.status_code != 503:
                            return {**r.raise_for_status().json(), "intentos": n + 1}
                    raise HTTPException(503, "el modelo sigue sin contestar")
                ''',
                correr="curl -s -X POST localhost:18000/clasificar",
                params=[("0.1 * 2**n", "backoff: el tope de la espera se duplica: 0.2 s antes del segundo intento, 0.4 s antes del tercero"),
                        ("random.uniform(0, …)", "jitter: al azar, para que no vuelvan todos en el mismo instante"),
                        ("!= 503", "solo se repite lo pasajero; un 400 o un 422 va a fallar igual: raise_for_status lo lanza y lo traduces como en la tarjeta 4"),
                        ("range(3)", "tres intentos en total, no más")],
                ojo="Aquí el modelo falla las dos primeras veces. Un timeout o una conexión caída lanzan un error y este código no los repite. Reintenta en una sola capa: con 3 intentos en 3 capas, el modelo recibe 27 llamadas por foto.",
            ),
        ],
    },
    {
        "id": "backpressure",
        "titulo": "Mucha carga: limitar, rechazar y degradar",
        "corto": "Carga",
        "que": "Cuando llega más de lo que el modelo aguanta, conviene decir «no» rápido o dar una respuesta de respaldo. Formar a todos solo hace que todos lleguen tarde.",
        "color": "#B4237A",
        "tarjetas": [
            con_app(
                titulo="Máximo N a la vez; los demás esperan",
                fn="Semaphore",
                archivo="app.py",
                py='''\
                from base import *
                lugares = asyncio.Semaphore(2)

                @app.post("/clasificar")
                async def clasificar():
                    async with lugares:
                        await asyncio.sleep(0.5)     # el modelo
                        return {"top1": "Bicicletas"}
                ''',
                correr="seq 4 | xargs -P 4 -I{} curl -s -w '  %{time_total} s\\n' -X POST localhost:18000/clasificar",
                params=[("Semaphore(2)", "dos lugares por proceso"),
                        ("async with lugares", "toma un lugar o espera; al salir lo devuelve, aunque haya error"),
                        ("Depends(f, max_concurrency=2)", "lo mismo hecho por FastAPI, desde la 0.163. f tiene que usar yield: con return, el lugar se suelta antes de llegar a tu ruta")],
                ojo="Entran dos, y las otras dos tardan el doble. Esta fila no tiene tope: con muchas peticiones, la espera crece sin parar (tarjeta 2).",
            ),
            con_app(
                titulo="Lleno: 503 rápido en vez de formarse",
                fn="Retry-After",
                archivo="app.py",
                py='''\
                from base import *
                lugares = asyncio.Semaphore(2)

                @app.post("/clasificar")
                async def clasificar():
                    if lugares.locked():
                        raise HTTPException(503, "lleno", {"Retry-After": "1"})
                    async with lugares:
                        await asyncio.sleep(0.5)     # el modelo
                        return {"top1": "Bicicletas"}
                ''',
                correr="seq 5 | xargs -P 5 -I{} curl -s -o /dev/null -w '%{http_code}\\n' -X POST localhost:18000/clasificar | sort | uniq -c",
                params=[("locked()", "True si ya no queda ningún lugar"),
                        ("503", "Service Unavailable: el servidor no puede ahora"),
                        ("Retry-After", "en cuántos segundos vale la pena volver")],
                ojo="No pongas un await entre locked() y async with: en esa pausa otra petición puede tomar el lugar, y la tuya se queda formada.",
            ),
            con_app(
                titulo="Un tope por cliente: 429",
                fn="429",
                archivo="app.py",
                py='''\
                from base import *
                usos = {}     # (cliente, minuto) → peticiones

                async def con_cuota(x_api_key: Annotated[str, Header()]):
                    ventana = (x_api_key, int(time.time() // 60))
                    usos[ventana] = usos.get(ventana, 0) + 1
                    if usos[ventana] > 3:
                        raise HTTPException(429, "máximo 3 por minuto", {"Retry-After": "60"})

                @app.get("/categorias", dependencies=[Depends(con_cuota)])
                async def categorias(): return CATEGORIAS
                ''',
                correr="for i in 1 2 3 4; do curl -s -o /dev/null -w '%{http_code} ' -H 'X-API-Key: V-201' localhost:18000/categorias; done\ncurl -s -o /dev/null -w '| otro cliente: %{http_code}\\n' -H 'X-API-Key: V-202' localhost:18000/categorias",
                params=[("429", "Too Many Requests: tú mandaste de más (503 es: yo estoy lleno)"),
                        ("time.time() // 60", "el número de minuto: al cambiar, la cuenta empieza de cero"),
                        ("usos", "vive en la memoria de este proceso; nadie borra los minutos viejos")],
                ojo="Es para entender la idea. Con varios procesos o réplicas, cada uno lleva su cuenta: en producción va en Redis (una base de datos en memoria que comparten todos) o en el balanceador, que reparte el tráfico.",
            ),
            con_app(
                titulo="Si el modelo no está, una respuesta de respaldo",
                fn="RESPALDO",
                antes=APP,
                archivo="app.py",
                py='''\
                from base import *
                RESPALDO = {"top1": None, "opciones": CATEGORIAS, "origen": "respaldo"}

                @app.post("/clasificar")
                async def clasificar(modelo: Modelo):
                    try:
                        r = (await modelo.post("/predict")).raise_for_status()
                        return {**r.json(), "origen": "modelo"}
                    except httpx2.HTTPError:
                        return RESPALDO
                ''',
                correr="curl -s -w '  → %{http_code}\\n' -X POST localhost:18000/clasificar",
                params=[("RESPALDO", "lo que sirve sin modelo: aquí, que la persona escoja la categoría"),
                        ("HTTPError", "la madre de los errores de httpx2: sin conexión, timeout y, por raise_for_status, 4xx o 5xx"),
                        ("origen", "dice de dónde salió la respuesta: sin eso, nadie sabe que el modelo está caído")],
                ojo="Aquí el modelo está apagado y el código es 200: cuenta los respaldos en una métrica, o la falla no se ve en ningún lado.",
            ),
            con_app(
                titulo="No clasificar dos veces la misma foto",
                fn="cache",
                antes=servir("modelo", 18001, entorno="LENTO=0.5") + APP,
                archivo="app.py",
                py='''\
                from base import *
                cache = {}    # huella de la foto → respuesta

                @app.post("/clasificar")
                async def clasificar(foto: UploadFile, modelo: Modelo):
                    datos = await foto.read()
                    clave = ("v3", hashlib.sha256(datos).hexdigest())
                    if clave not in cache:
                        r = await modelo.post("/predict", content=datos)
                        cache[clave] = r.raise_for_status().json()
                    return cache[clave]
                ''',
                correr="for i in 1 2; do curl -s -w '  %{time_total} s\\n' -F foto=@bici.png localhost:18000/clasificar; done",
                params=[("sha256(datos)", "la huella: los mismos bytes dan siempre la misma"),
                        ('"v3"', "la versión del modelo va en la clave: al cambiar a v4, lo guardado no sirve"),
                        ("raise_for_status()", "va antes de guardar, para no dejar un error en la caché")],
                ojo="Este dict crece sin límite y es de un solo proceso. En producción: Redis, o una caché con tope de tamaño y de tiempo.",
            ),
            con_app(
                titulo="Dejar de llamar a un modelo caído",
                fn="corte",
                antes=MODELO_LENTO + APP,
                archivo="app.py",
                py='''\
                from base import *
                corte = {"fallas": 0, "hasta": 0.0}

                @app.post("/clasificar")
                async def clasificar(modelo: Modelo):
                    if time.monotonic() < corte["hasta"]:
                        raise HTTPException(503, "abierto: ni lo intento")
                    try:
                        r = (await modelo.post("/predict", timeout=0.5)).raise_for_status()
                        corte["fallas"] = 0
                        return r.json()
                    except httpx2.HTTPError:
                        corte["fallas"] += 1
                        if corte["fallas"] >= 2: corte["hasta"] = time.monotonic() + 10
                        raise HTTPException(503, "el modelo falló")
                ''',
                correr="for i in 1 2 3 4; do curl -s -w '  → %{http_code} en %{time_total} s\\n' -X POST localhost:18000/clasificar; done",
                params=[("circuit breaker", "el nombre de esta idea: como el interruptor de la luz, se «abre» y corta"),
                        (">= 2", "cuántas fallas seguidas lo abren"),
                        ("+ 10", "segundos sin llamar; después vuelve a probar, y con una falla más se abre otra vez"),
                        ("HTTPError", "timeout, sin conexión o un código de error")],
                ojo="Aquí el modelo tarda 3 s. Las dos primeras esperan el timeout completo; las demás contestan al instante y el modelo descansa. Un 4xx es culpa de la foto y no del modelo: si el tuyo los contesta, no los cuentes.",
            ),
        ],
    },
    {
        "id": "salud",
        "titulo": "Salud y apagado",
        "corto": "Salud",
        "que": "Cómo sabe Kubernetes si tu proceso vive y si ya le puede mandar tráfico, y cómo apagarlo sin cortar peticiones a la mitad.",
        "color": "#8F6210",
        "tarjetas": [
            con_app(
                titulo="¿Vivo? y ¿listo? son dos preguntas",
                fn="/readyz",
                antes=APP,
                archivo="app.py",
                py='''\
                from base import *

                @app.get("/healthz")
                async def healthz(): return {"vivo": True}

                @app.get("/readyz")
                async def readyz(modelo: Modelo):
                    try:
                        (await modelo.get("/ready", timeout=0.5)).raise_for_status()
                    except httpx2.HTTPError:
                        raise HTTPException(503, "el modelo no está listo")
                    return {"listo": True}
                ''',
                correr="curl -s -w '  → %{http_code}\\n' localhost:18000/healthz\ncurl -s -w '  → %{http_code}\\n' localhost:18000/readyz",
                params=[("/healthz", "liveness: ¿el proceso contesta? Si falla varias veces, Kubernetes reinicia el contenedor"),
                        ("/readyz", "readiness: ¿le mando tráfico? Si falla, lo saca del reparto sin reiniciarlo"),
                        ("timeout=0.5", "menor que el timeout de la prueba de Kubernetes")],
                ojo="Aquí el modelo está apagado. No lo revises en /healthz: Kubernetes reiniciaría todos los gateways y no arreglaría nada. Y si tienes una respuesta de respaldo (Carga 4), tampoco en /readyz: te saca del reparto y nadie la recibe.",
            ),
            {
                "titulo": "Decirle a Kubernetes dónde preguntar",
                "fn": "readinessProbe",
                "archivo": "gateway.yaml",
                "yaml": '''\
                # dentro de spec.template.spec del Deployment
                terminationGracePeriodSeconds: 45
                containers:
                  - name: gateway
                    image: alba/gateway:v3
                    livenessProbe:
                      httpGet: {path: /healthz, port: 8000}
                      periodSeconds: 10
                      timeoutSeconds: 2
                    readinessProbe:
                      httpGet: {path: /readyz, port: 8000}
                      periodSeconds: 5
                      timeoutSeconds: 2
                      failureThreshold: 2
                ''',
                "sin_correr": "pide un clúster de Kubernetes",
                "params": [("periodSeconds", "cada cuánto pregunta"),
                           ("timeoutSeconds", "cuánto espera la respuesta; si no lo pones, 1 segundo"),
                           ("failureThreshold", "cuántas fallas seguidas cuentan como «no» (3 si no lo pones)"),
                           ("terminationGracePeriodSeconds", "plazo total para apagarse; al vencer, lo mata sin avisar")],
                "ojo": "Si el arranque tarda, agrega una startupProbe: frena a las otras dos hasta que la app prende.",
            },
            con_app(
                titulo="Apagar sin cortar lo que está en curso",
                fn="kill -TERM",
                antes='''cat > app.py <<'FIN'
from base import *

@app.post("/clasificar")
async def clasificar():
    await asyncio.sleep(1)
    return {"top1": "Bicicletas"}
FIN
''' + APP,
                cmd="curl -s -w '  → %{http_code}\\n' -X POST localhost:18000/clasificar &\nsleep 0.3\nkill -TERM $(cat pids)\nsleep 0.3; curl -sS localhost:18000/\nwait; sleep 0.3; tail -n 6 app.log",
                params=[("SIGTERM", "la señal «termina ya»: la mandan kill, docker stop y Kubernetes"),
                        ("$(cat pids)", "el número de proceso de uvicorn, que aquí se guardó al prenderlo; el tuyo sale con pgrep -f uvicorn"),
                        ("Waiting for connections", "deja de aceptar gente nueva y espera a los que ya estaban"),
                        ("Finished server process", "salió limpio")],
                ojo="La petición de 1 segundo terminó con 200 aunque la señal llegó a la mitad; la nueva ya no pudo entrar.",
            ),
            con_app(
                titulo="Ponerle tope a esa espera",
                fn="--timeout-graceful-shutdown",
                antes='''cat > app.py <<'FIN'
from base import *

@app.post("/clasificar")
async def clasificar():
    await asyncio.sleep(8)
    return {"top1": "Bicicletas"}
FIN
''',
                cmd="uvicorn app:app --port 18000 --timeout-graceful-shutdown 1 > uvicorn.log 2>&1 &\necho $! > pids; sleep 4     # lo que tarda en prender\ncurl -s -w '  → %{http_code}\\n' -X POST localhost:18000/clasificar &\nsleep 0.3; kill -TERM $(cat pids); wait\ngrep -E 'Shutting|Cancel [0-9]|Finished' uvicorn.log",
                params=[("--timeout-graceful-shutdown 1", "segundos que espera a lo que está en curso; al vencer, lo cancela"),
                        ("sin la opción", "espera sin límite")],
                ojo="La petición tarda 8 s: se cortó y el cliente vio un 500. El tope va por debajo del plazo de Kubernetes (30 s si no lo cambias) o te matan antes.",
            ),
            con_app(
                titulo="Seguir atendiendo mientras te sacan del reparto",
                fn="--timeout-lame-duck",
                antes="",
                cmd="uvicorn app:app --port 18000 --timeout-lame-duck 2 > uvicorn.log 2>&1 &\necho $! > pids; sleep 4     # lo que tarda en prender\nkill -TERM $(cat pids); sleep 0.5\ncurl -si localhost:18000/ | grep -iE '^HTTP|^connection|servicio'\nwait; sleep 0.2; curl -sS localhost:18000/",
                params=[("--timeout-lame-duck 2", "segundos que sigue aceptando peticiones después del SIGTERM. Existe desde uvicorn 0.57"),
                        ("connection: close", "pide a cada cliente que se conecte a otro lado"),
                        ("preStop: sleep", "con un uvicorn anterior: Kubernetes espera esos segundos antes de mandar la señal")],
                ojo="Kubernetes avisa al balanceador y apaga el pod (tu contenedor) a la vez: durante unos segundos todavía llega tráfico. Súmalo al plazo: lame duck + graceful < terminationGracePeriodSeconds.",
            ),
        ],
    },
    {
        "id": "observabilidad",
        "titulo": "Métricas y logs",
        "corto": "Métricas",
        "que": "Saber cuántas peticiones llegan, cuántas fallan y cuánto tardan; y poder seguir una sola de principio a fin.",
        "color": "#0E7490",
        "tarjetas": [
            con_app(
                titulo="Contar peticiones y publicarlas",
                fn="Counter",
                archivo="app.py",
                py='''\
                from base import *
                from prometheus_client import Counter, make_asgi_app
                CLASIFICADAS = Counter("clasificaciones_total", "Fotos", ["categoria"])
                app.mount("/metrics", make_asgi_app())

                @app.post("/clasificar")
                async def clasificar():
                    CLASIFICADAS.labels(categoria="Bicicletas").inc()
                    return {"top1": "Bicicletas"}
                ''',
                correr="for i in 1 2 3; do curl -s -o /dev/null -X POST localhost:18000/clasificar; done\ncurl -sL localhost:18000/metrics | grep clasificaciones_total",
                params=[("Counter", "un número que solo sube; vuelve a 0 si el proceso reinicia"),
                        ('["categoria"]', "una etiqueta: lleva una cuenta por cada valor"),
                        ("/metrics", "Prometheus la lee cada cierto tiempo y guarda la historia; que no quede abierta a internet"),
                        ("make_asgi_app()", "la página de métricas, lista para montar en la app")],
                ojo="La ruta montada es /metrics/: a /metrics la redirige, y por eso curl lleva -L (Prometheus también sigue el salto).",
            ),
            con_app(
                titulo="Medir cuánto tarda, para sacar el p99",
                fn="Histogram",
                archivo="app.py",
                py='''\
                from base import *
                from prometheus_client import Histogram, make_asgi_app
                LATENCIA = Histogram("clasificar_segundos", "Latencia", buckets=[0.05, 0.1, 0.2])
                app.mount("/metrics", make_asgi_app())

                @app.post("/clasificar")
                async def clasificar():
                    with LATENCIA.time():
                        await asyncio.sleep(random.choice([0.03, 0.15]))
                    return {"top1": "Bicicletas"}
                ''',
                correr="for i in $(seq 10); do curl -s -o /dev/null -X POST localhost:18000/clasificar; done\ncurl -sL localhost:18000/metrics | grep -E '^clasificar_segundos_(bucket|sum|count)'",
                params=[("buckets", "los cortes, en segundos; ponlos cerca de la latencia que prometes"),
                        ('le="0.2"', "cuántas tardaron 0.2 s o menos: cada línea incluye a las anteriores"),
                        ("_sum y _count", "la suma de los tiempos y cuántas fueron: divididas dan el promedio"),
                        ("LATENCIA.time()", "mide lo que está adentro del with")],
                ojo="El p99 es el tiempo que no pasan 99 de cada 100. Lo calcula Prometheus con estos cortes: si el corte más cercano queda lejos, sale impreciso.",
            ),
            con_app(
                titulo="Una línea de log en JSON por petición",
                fn="middleware",
                archivo="app.py",
                py='''\
                from base import *
                logging.basicConfig(level="INFO", format="%(message)s")

                @app.middleware("http")
                async def anotar(request: Request, siguiente):
                    inicio = time.perf_counter()
                    r = await siguiente(request)
                    ms = round((time.perf_counter() - inicio) * 1000, 1)
                    linea = {"ruta": request.url.path, "status": r.status_code, "ms": ms}
                    logging.info(json.dumps(linea))
                    return r
                ''',
                correr="curl -s -o /dev/null localhost:18000/categorias\ngrep '^{' app.log | jq .",
                params=[("@app.middleware", "código que envuelve a todas las rutas: antes y después"),
                        ("siguiente(request)", "sigue el camino normal y te da la respuesta"),
                        ("json.dumps", "una línea, un JSON: se busca con jq o en cualquier visor de logs"),
                        ('format="%(message)s"', "sin fecha ni nivel delante, para que la línea sea JSON puro")],
                ojo="La ruta no existe: el 404 también se anota. Si tu código truena, siguiente() lanza el error y esta línea no sale: para anotar el 500 usa try y finally.",
            ),
            con_app(
                titulo="Seguir una petición con un id",
                fn="X-Request-ID",
                antes=MODELO + APP,
                archivo="app.py",
                py='''\
                from base import *

                @app.post("/clasificar")
                async def clasificar(modelo: Modelo, response: Response,
                                     x_request_id: Annotated[str | None, Header()] = None):
                    rid = x_request_id or uuid.uuid4().hex
                    response.headers["X-Request-ID"] = rid
                    r = await modelo.post("/predict", headers={"X-Request-ID": rid})
                    return r.json()
                ''',
                correr="curl -si -X POST -H 'X-Request-ID: pedido-42' localhost:18000/clasificar | grep -i x-request-id\ncurl -si -X POST localhost:18000/clasificar | grep -i x-request-id",
                params=[("x_request_id or …", "respeta el id que ya trae; si no, inventa uno"),
                        ("response.headers", "se lo regresa al cliente, para que te lo pueda decir al reclamar"),
                        ("headers={…}", "y se lo pasa al modelo: el mismo id queda en los logs de los dos")],
                ojo="Pon el id en cada línea de log, nunca como etiqueta de una métrica (trampa 8).",
            ),
        ],
    },
    {
        "id": "tests",
        "titulo": "Tests, sin prender nada",
        "corto": "Tests",
        "que": "Probar la API dentro del mismo proceso, sin servidor, sin red y con un modelo de mentira.",
        "color": "#6150D9",
        "tarjetas": [
            {
                "titulo": "El primer test",
                "fn": "TestClient",
                "archivo": "test_app.py",
                "py": '''\
                from fastapi.testclient import TestClient
                from app import app

                def test_inicio():
                    r = TestClient(app).get("/")
                    assert r.status_code == 200
                    assert r.json() == {"servicio": "gateway"}
                ''',
                "correr": "pytest -q",
                "params": [("TestClient(app)", "llama a la app directo, sin uvicorn y sin puerto"),
                           ("test_…", "pytest corre las funciones que empiezan así, en archivos test_*.py"),
                           ("assert", "si no se cumple, el test falla y enseña los dos valores")],
                "ojo": "El test va con def, sin async. TestClient usa el paquete httpx2 desde Starlette 1.2 (la base de FastAPI); con una versión anterior, instala httpx.",
            },
            {
                "titulo": "Muchos casos en un solo test",
                "fn": "parametrize",
                "antes": '''cat > app.py <<'FIN'
from base import *

@app.get("/categorias")
async def categorias(k: Annotated[int, Query(ge=1, le=4)] = 2):
    return CATEGORIAS[:k]
FIN
''',
                "archivo": "test_app.py",
                "py": '''\
                import pytest
                from fastapi.testclient import TestClient
                from app import app

                @pytest.mark.parametrize("k, codigo", [("1", 200), ("4", 200), ("0", 422), ("5", 422)])
                def test_limites_de_k(k, codigo):
                    r = TestClient(app).get("/categorias", params={"k": k})
                    assert r.status_code == codigo
                ''',
                "correr": "pytest -q",
                "params": [('"k, codigo"', "los nombres que recibe la función"),
                           ("[(…), (…)]", "cada par corre como un test aparte"),
                           ("params={…}", "lo que va después del ? en la URL")],
                "ojo": "La ruta es la de Rutas 4: k entre 1 y 4. Prueba justo en los bordes (0, 1, 4 y 5): ahí se esconden los errores.",
            },
            {
                "titulo": "Un modelo de mentira",
                "fn": "MockTransport",
                "antes": '''cat > app.py <<'FIN'
from base import *

@app.post("/clasificar")
async def clasificar(modelo: Modelo):
    try:
        return (await modelo.post("/predict")).raise_for_status().json()
    except httpx2.TimeoutException:
        raise HTTPException(504, "el modelo no contestó a tiempo")
FIN
''',
                "archivo": "test_app.py",
                "py": '''\
                from base import *
                from fastapi.testclient import TestClient
                from app import app

                def contesta(peticion): return httpx2.Response(200, json={"top1": "Guitarras"})

                def test_clasificar():
                    falso = httpx2.AsyncClient(transport=httpx2.MockTransport(contesta), base_url="http://m")
                    app.dependency_overrides[abrir_modelo] = lambda: falso
                    with TestClient(app) as cliente:
                        assert cliente.post("/clasificar").json() == {"top1": "Guitarras"}
                ''',
                "correr": "pytest -q",
                "params": [("MockTransport(f)", "un cliente que no sale a la red: cada petición la contesta tu función f"),
                           ("dependency_overrides", "cambia una dependencia por otra solo mientras pruebas"),
                           ("[abrir_modelo]", "la función original, la que está dentro de Depends"),
                           ("with TestClient", "prende y apaga la app: sin with no corre el arranque")],
                "ojo": "app.py es la ruta de Modelo 3. Pon el reemplazo antes del with: el cliente compartido se crea al prender. Al final, app.dependency_overrides.clear() para no afectar a otros tests.",
            },
            {
                "titulo": "Simular que el modelo no contesta",
                "fn": "ReadTimeout",
                "antes": '''cat > app.py <<'FIN'
from base import *

@app.post("/clasificar")
async def clasificar(modelo: Modelo):
    try:
        return (await modelo.post("/predict")).raise_for_status().json()
    except httpx2.TimeoutException:
        raise HTTPException(504, "el modelo no contestó a tiempo")
FIN
''',
                "archivo": "test_app.py",
                "py": '''\
                from base import *
                from fastapi.testclient import TestClient
                from app import app

                def no_contesta(peticion): raise httpx2.ReadTimeout("tardó", request=peticion)

                def test_504_si_tarda():
                    falso = httpx2.AsyncClient(transport=httpx2.MockTransport(no_contesta), base_url="http://m")
                    app.dependency_overrides[abrir_modelo] = lambda: falso
                    with TestClient(app) as cliente:
                        assert cliente.post("/clasificar").status_code == 504
                ''',
                "correr": "pytest -q",
                "params": [("raise httpx2.ReadTimeout", "el mismo error que saldría de verdad, sin esperar ni un segundo"),
                           ("ConnectError", "cámbialo por este para simular el modelo apagado"),
                           ("Response(500)", "o contesta esto para simular que tronó")],
                "ojo": "app.py es la ruta de Modelo 3. Prueba las fallas, no solo el camino feliz: son lo que casi nunca pasa en tu máquina y sí en producción.",
            },
            {
                "titulo": "Mandar una foto en un test",
                "fn": "files",
                "antes": '''cat > app.py <<'FIN'
from base import *

@app.post("/clasificar", max_body_size=2_000)
async def clasificar(foto: UploadFile):
    return {"bytes": foto.size}
FIN
''',
                "archivo": "test_app.py",
                "py": '''\
                from fastapi.testclient import TestClient
                from app import app
                cliente = TestClient(app)

                def test_foto_normal():
                    foto = ("bici.png", b"x" * 100, "image/png")
                    r = cliente.post("/clasificar", files={"foto": foto})
                    assert r.json() == {"bytes": 100}

                def test_foto_muy_pesada():
                    foto = ("bici.png", b"x" * 5_000, "image/png")
                    r = cliente.post("/clasificar", files={"foto": foto})
                    assert r.status_code == 413
                ''',
                "correr": "pytest -q",
                "params": [("files={…}", "un formulario con archivo, como curl -F"),
                           ("(nombre, bytes, tipo)", "lo que dirá foto.filename, el contenido y foto.content_type"),
                           ('b"x" * 100', "100 bytes cualquiera: aquí nadie abre la imagen")],
                "ojo": "La ruta tiene un tope de 2,000 bytes. No guardes fotos grandes en el repo para probar tamaños: invéntalas así.",
            },
        ],
    },
    {
        "id": "rendimiento",
        "titulo": "Medir y desplegar",
        "corto": "Desplegar",
        "que": "Cuánto aguanta un proceso, cuántos procesos poner y con qué opciones prenderlo en producción.",
        "color": "#C9461C",
        "tarjetas": [
            con_app(
                titulo="Medir p50 y p99 en dos líneas",
                fn="%{time_total}",
                antes=MODELO + '''cat > app.py <<'FIN'
from base import *

@app.post("/clasificar")
async def clasificar(modelo: Modelo):
    return (await modelo.post("/predict")).json()
FIN
''' + APP,
                cmd="seq 200 | xargs -P 10 -I{} curl -s -o /dev/null -w '%{time_total}\\n' \\\n  -X POST localhost:18000/clasificar | sort -n > tiempos.txt\nsed -n -e '100p' -e '198p' tiempos.txt",
                params=[("seq 200 | xargs -P 10", "200 peticiones, 10 a la vez: súbelo y mira cómo crece el p99"),
                        ("%{time_total}", "los segundos que tardó cada una"),
                        ("100p", "p50: ya ordenadas, la de en medio, el caso típico"),
                        ("198p", "p99: solo 2 de las 200 tardaron más")],
                ojo="La ruta solo llama al modelo de mentira, que tarda 0.05 s; lo demás es el gateway y curl, que abre una conexión nueva cada vez. No mires el promedio: esconde a las lentas.",
            ),
            {
                "titulo": "Cuántas peticiones hay adentro a la vez",
                "fn": "por_segundo * segundos",
                "py": '''\
                def en_vuelo(por_segundo, segundos):
                    return por_segundo * segundos

                print("normal:      ", en_vuelo(100, 0.05))
                print("modelo lento:", en_vuelo(100, 0.40))
                ''',
                "params": [("ley de Little", "las que están adentro = las que llegan por segundo × lo que tarda cada una"),
                           ("0.05", "el tiempo promedio, no el p99"),
                           ("el semáforo", "ponle algo más que lo normal: aquí, unas 8 o 10")],
                "ojo": "Llegan las mismas 100 por segundo, pero si el modelo se hace 8 veces más lento, hay 8 veces más adentro, con su memoria y sus conexiones.",
            },
            con_app(
                titulo="Varios procesos: workers",
                fn="--workers",
                antes='''cat > app.py <<'FIN'
from base import *

@app.get("/pid")
async def pid():
    return Response(f"{os.getpid()}\\n")
FIN
''',
                cmd="uvicorn app:app --port 18000 --workers 2 > uvicorn.log 2>&1 &\necho $! > pids; sleep 4     # lo que tardan en prender\nseq 40 | xargs -P 8 -I{} curl -s localhost:18000/pid | sort | uniq -c",
                params=[("--workers 2", "dos procesos que se reparten las conexiones: usan dos núcleos"),
                        ("WEB_CONCURRENCY", "la variable de entorno que hace lo mismo si no pones --workers"),
                        ("/pid", "una ruta que solo regresa os.getpid(), el número de proceso que contestó; a la izquierda, cuántas de las 40 le tocaron"),
                        ("xargs -P 8", "ocho curl a la vez: con uno por uno, casi todas le pueden tocar al mismo proceso")],
                ojo="Cada proceso tiene su memoria: cachés, semáforos, cuotas y métricas van por separado (trampa 9). En Kubernetes: 1 proceso por pod y más pods.",
            ),
            con_app(
                titulo="La línea para producción",
                fn="--timeout-keep-alive",
                antes="",
                cmd="uvicorn app:app --host 0.0.0.0 --port 18000 --no-access-log \\\n  --timeout-keep-alive 75 --timeout-graceful-shutdown 20 > uvicorn.log 2>&1 &\necho $! > pids\ncurl -s --retry 5 --retry-connrefused -w '  → %{http_code}\\n' localhost:18000/\ntail -n 1 uvicorn.log",
                params=[("--timeout-keep-alive 75", "segundos que deja abierta una conexión sin uso (5 si no lo pones)"),
                        ("--timeout-graceful-shutdown 20", "tope para terminar lo que está en curso al apagar"),
                        ("--no-access-log", "sin la línea de uvicorn por petición: ya tienes la tuya en JSON"),
                        ("CMD [\"uvicorn\", …]", "en el Dockerfile va con corchetes, para que uvicorn reciba el SIGTERM")],
                ojo="keep-alive va arriba del tiempo de tu balanceador (60 s en el ALB de AWS): si uvicorn cierra primero, salen errores 502 de vez en cuando.",
            ),
        ],
    },
    {
        "id": "trampas",
        "titulo": "Trampas que no truenan",
        "corto": "Trampas",
        "que": "Código que corre sin error y sale mal. En cada una: ✖ así se ve el problema, ✔ así sí se arregla.",
        "color": "#C2441D",
        "tarjetas": [
            con_app(
                titulo="requests dentro de async def frena a todos",
                fn="requests",
                antes=servir("modelo", 18001, entorno="LENTO=0.4") + APP,
                archivo="app.py",
                py='''\
                from base import *
                import requests

                @app.post("/clasificar")
                async def clasificar():
                    return requests.post(f"{URL_MODELO}/predict", timeout=2).json()["top1"]
                ''',
                bien='''\
                from base import *

                @app.post("/clasificar")
                async def clasificar(modelo: Modelo):
                    return (await modelo.post("/predict")).json()["top1"]
                ''',
                correr="seq 3 | xargs -P 3 -I{} curl -s -w '  %{time_total} s\\n' -X POST localhost:18000/clasificar",
                bien_correr="seq 3 | xargs -P 3 -I{} curl -s -w '  %{time_total} s\\n' -X POST localhost:18000/clasificar",
                ojo="El modelo tarda 0.4 s. requests no suelta el turno: las tres salen una tras otra. Con una sola petición, como cuando pruebas a mano, no se nota.",
            ),
            con_app(
                titulo="Un cliente nuevo por petición",
                fn="AsyncClient",
                antes=servir("modelo", 18001, entorno="LENTO=0"),
                py='''\
                from base import *

                async def main():
                    for _ in range(50):
                        async with httpx2.AsyncClient(base_url=URL_MODELO) as cliente:
                            await cliente.post("/predict")

                asyncio.run(main())
                print("conexiones:", httpx2.get(f"{URL_MODELO}/conexiones").json())
                ''',
                bien='''\
                from base import *

                async def main():
                    async with httpx2.AsyncClient(base_url=URL_MODELO) as cliente:
                        for _ in range(50):
                            await cliente.post("/predict")

                asyncio.run(main())
                print("conexiones:", httpx2.get(f"{URL_MODELO}/conexiones").json())
                ''',
                ojo="Son 50 llamadas en los dos casos. Abrir una conexión cuesta viajes de ida y vuelta, y más con HTTPS: en tu máquina no se nota; entre servidores, se suma a cada petición.",
            ),
            con_app(
                titulo="timeout=0.5 no es el tiempo total",
                fn="timeout",
                antes=MODELO,
                py='''\
                from base import *

                async def main():
                    async with httpx2.AsyncClient(base_url=URL_MODELO, timeout=0.5) as cliente:
                        inicio = time.perf_counter()
                        r = await cliente.post("/a-pedazos")
                    print(r.status_code, f"en {time.perf_counter() - inicio:.1f} s")
                asyncio.run(main())
                ''',
                bien='''\
                from base import *

                async def main():
                    async with httpx2.AsyncClient(base_url=URL_MODELO, timeout=0.5) as cliente:
                        inicio = time.perf_counter()
                        try:
                            async with asyncio.timeout(0.5):
                                await cliente.post("/a-pedazos")
                        except TimeoutError:
                            print(f"cortada a los {time.perf_counter() - inicio:.1f} s")
                asyncio.run(main())
                ''',
                ojo="El modelo manda un pedazo cada 0.3 s. El timeout de httpx2 mide cada espera por separado, y ninguna llega a 0.5 s; el total lo pone asyncio.timeout.",
            ),
            con_app(
                titulo="Repetir un POST que cobra, cobra dos veces",
                fn="Idempotency-Key",
                antes=servir("cobros", 18002),
                py='''\
                from base import *

                with httpx2.Client(base_url="http://127.0.0.1:18002", timeout=0.2) as cliente:
                    for intento in range(2):
                        try:
                            cliente.post("/destacar/P-1001")
                            break
                        except httpx2.ReadTimeout:
                            print("no contestó, repito")
                    print("cobros:", cliente.get("/cobros").json())
                ''',
                bien='''\
                from base import *

                with httpx2.Client(base_url="http://127.0.0.1:18002", timeout=0.2) as cliente:
                    llave = {"Idempotency-Key": uuid.uuid4().hex}
                    for intento in range(2):
                        try:
                            cliente.post("/destacar/P-1001", headers=llave)
                            break
                        except httpx2.ReadTimeout:
                            print("no contestó, repito")
                    print("cobros:", cliente.get("/cobros").json())
                ''',
                ojo="Un timeout no dice si la operación se hizo. La llave es una por operación, no por intento, y solo sirve si el servidor la revisa, como cobros.py. Clasificar una foto sí se puede repetir: no cambia nada.",
            ),
            con_app(
                titulo="return algo, 404 contesta 200",
                fn="404",
                archivo="app.py",
                py='''\
                from base import *

                @app.get("/publicaciones/{pid}")
                async def leer(pid: str):
                    if pid not in PUBLICACIONES:
                        return {"error": "no existe"}, 404
                    return PUBLICACIONES[pid]
                ''',
                bien='''\
                from base import *

                @app.get("/publicaciones/{pid}")
                async def leer(pid: str):
                    if pid not in PUBLICACIONES:
                        raise HTTPException(404, "no existe")
                    return PUBLICACIONES[pid]
                ''',
                correr="curl -s -w '  → %{http_code}\\n' localhost:18000/publicaciones/P-9999",
                bien_correr="curl -s -w '  → %{http_code}\\n' localhost:18000/publicaciones/P-9999",
                ojo="Es la costumbre de Flask. En FastAPI la pareja sale como una lista y el código es 200: ni el cliente ni tus métricas ven el error.",
            ),
            con_app(
                titulo="Un campo mal escrito se ignora",
                fn="extra",
                archivo="app.py",
                py='''\
                from base import *

                class Opciones(BaseModel):
                    top_k: int = 1

                @app.post("/clasificar")
                async def clasificar(o: Opciones):
                    return CATEGORIAS[:o.top_k]
                ''',
                bien='''\
                from base import *

                class Opciones(BaseModel):
                    model_config = ConfigDict(extra="forbid")
                    top_k: int = 1

                @app.post("/clasificar")
                async def clasificar(o: Opciones):
                    return CATEGORIAS[:o.top_k]
                ''',
                correr="""curl -s localhost:18000/clasificar --json '{"topk": 3}'""",
                bien_correr="""curl -s localhost:18000/clasificar --json '{"topk": 3}' | jq -c '.detail[] | {type, loc}'""",
                ojo="Pidió 3 con topk en vez de top_k y recibió 1, sin aviso. Con extra=\"forbid\" es un 422 que dice qué campo sobra.",
            ),
            con_app(
                titulo="La primera ruta que coincide gana",
                fn="recientes",
                archivo="app.py",
                py='''\
                from base import *

                @app.get("/publicaciones/{pid}")
                async def leer(pid: str): return {"buscando": pid}

                @app.get("/publicaciones/recientes")
                async def recientes(): return list(PUBLICACIONES)
                ''',
                bien='''\
                from base import *

                @app.get("/publicaciones/recientes")
                async def recientes(): return list(PUBLICACIONES)

                @app.get("/publicaciones/{pid}")
                async def leer(pid: str): return {"buscando": pid}
                ''',
                correr="curl -s localhost:18000/publicaciones/recientes",
                bien_correr="curl -s localhost:18000/publicaciones/recientes",
                ojo="FastAPI prueba las rutas en el orden en que las escribiste, y {pid} acepta cualquier texto. Las rutas fijas van primero.",
            ),
            con_app(
                titulo="Una etiqueta con ids llena a Prometheus",
                fn="labels",
                archivo="app.py",
                py='''\
                from base import *
                from prometheus_client import Counter, make_asgi_app
                VISTAS = Counter("vistas_total", "Peticiones", ["ruta"])
                app.mount("/metrics", make_asgi_app())

                @app.get("/publicaciones/{pid}")
                async def leer(pid: str, request: Request):
                    VISTAS.labels(ruta=request.url.path).inc()
                ''',
                bien='''\
                from base import *
                from prometheus_client import Counter, make_asgi_app
                VISTAS = Counter("vistas_total", "Peticiones", ["ruta"])
                app.mount("/metrics", make_asgi_app())

                @app.get("/publicaciones/{pid}")
                async def leer(pid: str, request: Request):
                    VISTAS.labels(ruta=request.scope["route"].path).inc()
                ''',
                correr="for i in 1 2 3; do curl -s -o /dev/null localhost:18000/publicaciones/P-100$i; done\ncurl -sL localhost:18000/metrics | grep ^vistas_total",
                bien_correr="for i in 1 2 3; do curl -s -o /dev/null localhost:18000/publicaciones/P-100$i; done\ncurl -sL localhost:18000/metrics | grep ^vistas_total",
                ojo="Cada valor distinto es una serie que Prometheus guarda en memoria: con un millón de publicaciones, un millón de series. Usa la plantilla de la ruta.",
            ),
            con_app(
                titulo="Con varios workers, cada uno lleva su cuenta",
                fn="--workers",
                antes='''cat > app.py <<'FIN'
from base import *
total = 0

@app.post("/clasificar")
async def clasificar():
    global total
    total += 1
    return Response(f"{total}\\n")
FIN
''',
                cmd="uvicorn app:app --port 18000 --workers 4 > uvicorn.log 2>&1 &\necho $! > pids; sleep 4     # lo que tardan en prender\nseq 40 | xargs -P 8 -I{} curl -s -X POST localhost:18000/clasificar | sort -n | tail -n 1",
                bien="uvicorn app:app --port 18000 --workers 1 > uvicorn.log 2>&1 &\necho $! > pids; sleep 4     # lo que tardan en prender\nseq 40 | xargs -P 8 -I{} curl -s -X POST localhost:18000/clasificar | sort -n | tail -n 1",
                ojo="La ruta suma 1 a una variable global y la regresa: esto es la cuenta más alta. Fueron 40 peticiones y, con 4 workers, ningún proceso las contó todas. Pasa igual con cuotas, cachés y Counter: usa un worker por contenedor, o guarda la cuenta afuera (Redis).",
            ),
        ],
    },
]


def versiones() -> list[str]:
    paquetes = ("fastapi", "starlette", "pydantic", "uvicorn", "httpx2", "prometheus-client", "pytest", "requests")
    return [f"Corrido con Python {sys.version.split()[0]} en una Mac con Apple Silicon",
            " · ".join(f"{p} {version(p)}" for p in paquetes)]


def sin_aviso_de_bash(texto: str) -> str:
    """Quita el aviso «Terminated: 15» que imprime el bash que corre las tarjetas cuando se apaga un proceso suyo."""
    return re.sub(r"/bin/bash: line \d+: +\d+ Terminated: 15[^\n]*\n", "", texto)


Hoja(
    id="gateway",
    titulo="FastAPI en producción: el gateway frente al modelo",
    h1="FastAPI en producción",
    kicker="APIs de serving · hoja rápida",
    descripcion="Hoja rápida de FastAPI en producción: rutas, contrato, async, timeouts, reintentos, límites de carga, apagado, métricas y tests, con la salida real de cada código.",
    lead="%%N%% tarjetas en %%S%% pestañas para escribir el <b>gateway</b>: la API que recibe la foto, la revisa y se la pasa al modelo. "
         "Cada salida es real: el código corrió en un uvicorn prendido para esa tarjeta. Lo resaltado en amarillo es lo que enseña la tarjeta, "
         "«Ojo» es lo que falla sin avisar y ← → cambian de pestaña. Lo que empieza con <code>from base import *</code> usa el archivo de abajo.",
    datos_titulo="<b>De partida</b> Alba, un marketplace de cosas usadas: el gateway en el puerto 18000 y un modelo de mentira en el 18001. Se cierra solo al cambiar de pestaña.",
    datos=[("base.py (lo que comparten las tarjetas)", BASE_PY), ("modelo.py (el clasificador de mentira)", MODELO_PY),
           ("cobros.py (solo para la trampa 4)", COBROS_PY)],
    secciones=SECCIONES,
    fuentes=AQUI,
    crear_mundo=crear_mundo,
    versiones=versiones,
    normalizar=sin_aviso_de_bash,
    entorno={"PATH": f"{sys.prefix}/bin:{PATH_LIMPIO}", "COLUMNS": "56"},   # COLUMNS: el ancho de pytest, para que quepa
    tope=60,
).main()
