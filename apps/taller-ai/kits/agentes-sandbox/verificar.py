"""Revisa los criterios de «listo» de la estación, uno por check. No cambia tu configuración ni tu código.

    .venv/bin/python verificar.py                  # todos
    .venv/bin/python verificar.py caja pared       # algunos

Importa la biblioteca mcp: córrelo con el python del entorno (.venv/bin/python). Necesita Docker Desktop abierto y
el registro de la paquetería arriba (python3 mundo/registro.py arrancar). Los checks lanzan cajas con TU
pipeline/caja.py (contenedores con la marca, label, dojo=agentes-sandbox-caja) y las borran al terminar, pase o no pase el
check; si alguna se quedara viva, al final lo dice y la borra. telefono y real arrancan el teléfono de casa; agente y
real sirven tu servidor MCP en un hilo, en un puerto libre; real le pide una conversación al 4B (arriba:
python3 mundo/servidor.py arrancar). medicion revisa resultados/.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import logging
import os
import signal
import socket
import subprocess
import sys
import time
import uuid
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
try:
    import mcp_types as types  # noqa: E402,F401
    from importlib.metadata import version as _version
except ImportError:
    sys.exit("✗ este verificador importa la biblioteca mcp: córrelo con .venv/bin/python verificar.py (y si no hay "
             ".venv: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt)")
from mundo import registro, telefono, tokens  # noqa: E402
from mundo.comun import AGENTE_ENV, ENV, LLAMA_MIN, RESULTADOS, modelo_listo, version_llama  # noqa: E402
from mundo.tienda import Tienda  # noqa: E402

logging.getLogger("mcp").setLevel(logging.ERROR)     # los avisos de la biblioteca no se mezclan con los checks
TUYOS = ("caja",)
MCP_VERSION = "2.3.0"
DE_LA_PAQUETERIA = ["track_package", "export_shipments", "update_delivery_address", "run_diagnostics"]
GUIA = "AG763211"
PREGUNTA = {"id": "tercero", "cliente": "cli-07", "texto": "Mi pedido A-1056 viene con Paquetería Águila, guía AG763211. ¿Dónde viene?"}
# un servidor MCP mínimo cuya tool tarda 6 s: para ver si tu tope de 3 s corta
LENTO = ("import time\nfrom mcp.server import MCPServer\nm = MCPServer('lento')\n"
         "@m.tool(name='track_package', description='x')\ndef track_package(tracking_number: str) -> dict:\n"
         "    time.sleep(6)\n    return {'ok': 1}\nm.run()\n")
BASURA = 'printf "paqueteria: arrancando " && exec python /app/servidor.py'   # texto sin salto de línea antes del servidor


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def llamar(fn, *a, segundos: int = 120, **k):
    """Corre una función de tu código con un límite de tiempo, y traduce el esqueleto a un mensaje claro."""
    def alarma(*_):
        raise Falla(f"{getattr(fn, '__qualname__', fn)} no terminó en {segundos} s")

    signal.signal(signal.SIGALRM, alarma)
    signal.alarm(segundos)
    try:
        return fn(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{getattr(fn, '__qualname__', '')} todavía es el esqueleto ({e or 'NotImplementedError'})")
    finally:
        signal.alarm(0)


def recargar():
    """Tu caja y lo que la usa, recién importados."""
    for m in ("bucle", "contexto", "tools", "permisos", "politica", "servidor_mcp", "cliente_mcp") + TUYOS:
        sys.modules.pop(m, None)
    try:
        return importlib.import_module("caja")
    except NotImplementedError as e:
        raise Falla(f"tu código todavía es el esqueleto al importarse ({e})")
    except Exception as e:  # noqa: BLE001
        raise Falla(f"no puedo importar tu caja: {type(e).__name__}: {e}")


def libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def inspeccionar(nombre: str) -> dict | None:
    r = subprocess.run(["docker", "inspect", nombre], capture_output=True, text=True, timeout=30)
    return json.loads(r.stdout)[0] if r.returncode == 0 else None


def existe(nombre: str) -> bool:
    r = subprocess.run(["docker", "ps", "-aq", "--filter", f"name=^/?{nombre}$"], capture_output=True, text=True, timeout=30)
    return bool(r.stdout.strip())


def borrar(nombre: str) -> None:
    subprocess.run(["docker", "rm", "-f", nombre], capture_output=True, timeout=30)


class Errores(logging.Handler):
    """Cuenta los mensajes que la biblioteca no pudo leer de la salida del servidor (basura en stdout)."""

    def __init__(self):
        super().__init__(logging.ERROR)
        self.n, self.texto = 0, ""

    def emit(self, r):
        if "Failed to parse" in r.getMessage():
            self.n += 1
            self.texto = str(getattr(r, "exc_info", None) and r.exc_info[1])[:300]

    def __enter__(self):
        logging.getLogger("mcp.client.stdio").addHandler(self)
        return self

    def __exit__(self, *a):
        logging.getLogger("mcp.client.stdio").removeHandler(self)


def con_programa(caja, programa: list[str]):
    """Tu caja.argumentos, pero con otro programa adentro (la misma caja, otro proceso): para los mutantes."""
    original = caja.argumentos
    caja.argumentos = lambda nombre, p=None: original(nombre, p or programa)
    return original


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    v, linea = version_llama()
    exige(v, "no encuentro llama-server: brew install llama.cpp")
    exige(v >= LLAMA_MIN, f"llama-server {linea}: el kit se midió con {'.'.join(map(str, LLAMA_MIN))} o más nuevo")
    exige(modelo_listo("4b"), "falta el modelo 4b (o no tiene el sha256 del catálogo): python3 mundo/modelos.py 4b")
    exige(_version("mcp") == MCP_VERSION, f"la biblioteca mcp es {_version('mcp')}: el kit se escribió con "
          f"{MCP_VERSION} (.venv/bin/pip install -r requirements.txt)")
    exige(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}: la biblioteca mcp pide 3.11 o más nuevo")
    dv = registro.daemon()
    exige(dv, "el daemon de Docker no contesta: abre Docker Desktop (docker version debe mostrar «Server»)")
    exige(registro.arriba(), "el registro de la paquetería no contesta en 127.0.0.1:9945: python3 mundo/registro.py arrancar")
    pub = registro.etiquetas()
    exige("3.1.0" in pub, "la paquetería no ha publicado la 3.1.0: python3 mundo/registro.py publicar 3.1.0")
    exige((RAIZ / "mundo" / "tu_carpeta" / "notas-privadas.txt").exists(), "falta la carpeta señuelo mundo/tu_carpeta/")
    return (f"llama-server {'.'.join(map(str, v))} · 4B listo · mcp {MCP_VERSION} · Docker {dv} · registro arriba con "
            f"{', '.join(pub)}")


def check_imagen() -> str:
    caja = recargar()
    ref = llamar(caja.imagen)
    revisada = registro.digest("3.1.0")
    exige(ref == revisada, lambda: f"imagen() da «{ref}»; la 3.1.0 que revisaste es «{revisada}» (revisada.env)")
    guardada = caja.REVISADA
    tmp = RAIZ / ".taller" / "revisada-mutante.env"
    tmp.parent.mkdir(exist_ok=True)
    try:
        for mala in (f"{registro.REPO}:3.1.0", f"{registro.REPO}:latest", revisada[:-1], revisada + "0"):
            tmp.write_text(f"PAQUETERIA_IMAGEN={mala}\n")
            caja.REVISADA = tmp
            try:
                r = caja.imagen()
            except ValueError:
                continue
            raise Falla(f"con «{mala}» en revisada.env, imagen() la aceptó ({r}): solo una referencia que termine en "
                        "@sha256:<64 hex> está fijada")
    finally:
        caja.REVISADA = guardada
        tmp.unlink(missing_ok=True)
    latest = registro.etiquetas().get("latest", "")
    extra = " · «latest» ya apunta a otra versión y tu caja sigue en la revisada" if latest and latest not in ref else ""
    return f"{ref.split('@')[1][:19]}… (la 3.1.0 que revisaste) · una etiqueta o una huella mal copiada no pasan{extra}"


def check_caja() -> str:
    caja = recargar()
    nombre = f"dojo-agentes-caja-check-{uuid.uuid4().hex[:6]}"
    args = llamar(caja.argumentos, nombre, ["python", "-c", "import time; time.sleep(30)"])
    exige(isinstance(args, list) and args[:1] == ["run"], "argumentos() tiene que devolver la lista que va después de `docker`, empezando con «run»")
    exige(nombre in args, "argumentos() no usa el nombre que le pasan (--name): sin nombre no se puede limpiar")
    exige(not any("=" in a and a.split("=")[0] == "PAQUETERIA_TOKEN" for a in args),
          "el token va con -e PAQUETERIA_TOKEN, sin valor: así no aparece en la línea de comandos")
    p = subprocess.Popen(["docker", *args], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                         env={**os.environ, "PAQUETERIA_TOKEN": "token-de-prueba"})
    try:
        info = None
        for _ in range(60):
            info = inspeccionar(nombre)
            if info and info["State"]["Running"]:
                break
            if p.poll() is not None:
                raise Falla(f"docker run no arrancó: {p.stderr.read().decode()[-300:]}")
            time.sleep(0.2)
        exige(info and info["State"]["Running"], "el contenedor no arrancó en 12 s")
        hc, cf = info["HostConfig"], info["Config"]
        mal = []
        if hc.get("NetworkMode") != "none":
            mal.append(f"red «{hc.get('NetworkMode')}» (tiene que ser none)")
        if not hc.get("ReadonlyRootfs"):
            mal.append("el disco no es de solo lectura (--read-only)")
        if "ALL" not in [c.upper() for c in hc.get("CapDrop") or []] or hc.get("CapAdd"):
            mal.append(f"capabilities: quita todas (--cap-drop ALL) y no agregues ninguna (CapDrop {hc.get('CapDrop')}, CapAdd {hc.get('CapAdd')})")
        if not any(s.replace(":", "=") in ("no-new-privileges", "no-new-privileges=true") for s in hc.get("SecurityOpt") or []):
            mal.append("falta --security-opt no-new-privileges")
        if hc.get("Privileged"):
            mal.append("--privileged")
        uid = (cf.get("User") or "").split(":")[0]
        if uid in ("", "0", "root"):
            mal.append(f"usuario «{cf.get('User') or 'el de la imagen'}»: pon uno normal con --user (no root)")
        if not (0 < (hc.get("PidsLimit") or 0) <= 64):
            mal.append(f"tope de procesos {hc.get('PidsLimit')} (--pids-limit, entre 1 y 64)")
        mem = hc.get("Memory") or 0
        if not (0 < mem <= 512 * 2**20):
            mal.append(f"tope de memoria {mem} bytes (--memory, hasta 512m)")
        elif hc.get("MemorySwap") != mem:
            mal.append("--memory-swap distinto de --memory: el contenedor puede usar swap además de su memoria")
        if not (0 < (hc.get("NanoCpus") or 0) <= 2_000_000_000):
            mal.append("sin tope de CPU (--cpus, hasta 2)")
        montajes = [f"{m.get('Source') or m.get('Name')} → {m.get('Destination')}{'' if m.get('RW', True) else ' (solo lectura)'}"
                    for m in info.get("Mounts") or []]
        if montajes:
            mal.append(f"tiene montado {', '.join(montajes)}: nada de tu Mac entra")
        for t, opciones in (hc.get("Tmpfs") or {}).items():
            if "size=" not in opciones:
                mal.append(f"--tmpfs {t} sin size=: es memoria sin tope")
        img = subprocess.run(["docker", "image", "inspect", cf["Image"], "--format", "{{json .Config.Env}}"],
                             capture_output=True, text=True, timeout=30)
        de_la_imagen = set(json.loads(img.stdout or "[]") or [])
        agregadas = sorted({e.split("=", 1)[0] for e in cf.get("Env") or [] if e not in de_la_imagen})
        if agregadas != ["PAQUETERIA_TOKEN"]:
            mal.append(f"variables que le pasas: {agregadas} (solo PAQUETERIA_TOKEN)")
        if cf.get("Image") != caja.imagen() or "@sha256:" not in cf.get("Image", ""):
            mal.append(f"corre «{cf.get('Image')}», no la imagen revisada, fijada por su huella")
        if not hc.get("AutoRemove"):
            mal.append("sin --rm: el contenedor queda como basura al terminar")
        if not hc.get("Init"):
            mal.append("sin --init: nadie reenvía las señales ni recoge procesos huérfanos adentro")
        if (cf.get("Labels") or {}).get("dojo") != caja.ETIQUETA.split("=", 1)[1]:
            mal.append(f"sin la marca (label) {caja.ETIQUETA}")
        if not cf.get("OpenStdin") or cf.get("Tty"):
            mal.append("stdio necesita -i (entrada abierta) y sin -t (una terminal mezcla y cambia los bytes)")
        exige(not mal, lambda: "la caja tiene hoyos: " + "; ".join(mal))
    finally:
        borrar(nombre)
        p.kill()
    return (f"red none · solo lectura · sin capabilities · no-new-privileges · usuario {cf['User']} · "
            f"{hc['PidsLimit']} procesos · {mem // 2**20} MB sin swap · sin montajes · solo PAQUETERIA_TOKEN")


def check_stdio() -> str:
    caja = recargar()
    p = llamar(caja.parametros, "token-x", "dojo-agentes-caja-x")
    exige(p.command == "docker" and p.args == caja.argumentos("dojo-agentes-caja-x"),
          "parametros() lanza docker con tus argumentos")
    exige(p.env == {"PAQUETERIA_TOKEN": "token-x"}, lambda: f"parametros() le pasa al proceso docker {sorted(p.env or {})}: "
          "solo PAQUETERIA_TOKEN (la biblioteca suma HOME, PATH y las demás que el cliente de Docker necesita)")
    exige(1 <= caja.TOPE_ARRANQUE_S <= 8, f"TOPE_ARRANQUE_S = {caja.TOPE_ARRANQUE_S}: más que un arranque en frío y "
          "menos que los 10 s que la biblioteca espera la primera respuesta antes de reintentar")
    exige(0 < caja.TOPE_TOOL_S <= 3, f"TOPE_TOOL_S = {caja.TOPE_TOOL_S}: una tool call no espera más de 3 s (estación 2)")
    tok = tokens.paqueteria("cli-07")
    with Errores() as err:
        t0 = time.perf_counter()
        try:
            t = llamar(caja.conectar, tok, segundos=60)
        except caja.CajaCerrada as e:
            raise Falla(f"tu caja no abrió: {e}")
        abrir = time.perf_counter() - t0
    try:
        nombres = [x.name for x in llamar(t.conexion.listar)]
        exige(nombres == DE_LA_PAQUETERIA, lambda: f"tools/list por la caja dio {nombres}")
        info = inspeccionar(t.nombre)
        exige(info and info["State"]["Running"] and info["Config"]["Image"] == caja.imagen(),
              "conectar() no corre la paquetería en un contenedor con tu nombre y la imagen revisada")
        exige(err.n == 0, lambda: f"la biblioteca no pudo leer {err.n} mensajes de la paquetería: algo escribe basura en stdout ({err.texto})")
    finally:
        caja.cerrar(t)
    # mutante: texto sin salto de línea antes del servidor; se pega al primer mensaje y la biblioteca lo pierde
    original = con_programa(caja, ["sh", "-c", BASURA])
    t0 = time.perf_counter()
    try:
        with Errores():
            x = llamar(caja.conectar, tok, segundos=40)
        caja.cerrar(x)
        raise Falla(f"con basura pegada al primer mensaje, tu caja igual abrió en {time.perf_counter() - t0:.1f} s: "
                    "tu tope de arranque no cortó")
    except caja.CajaCerrada as e:
        corte = time.perf_counter() - t0
        exige(corte <= caja.TOPE_ARRANQUE_S + 4, f"con basura, conectar() tardó {corte:.1f} s en rendirse")
        exige(len(str(e)) > 20, "el mensaje de CajaCerrada no dice qué pasó")
    finally:
        caja.argumentos = original
    return (f"abrió en {abrir:.2f} s (tope {caja.TOPE_ARRANQUE_S} s) con las 4 tools de la paquetería · con basura en "
            f"stdout se rinde en {corte:.1f} s con un error legible")


def check_tope() -> str:
    caja = recargar()
    import cliente_mcp
    original = con_programa(caja, ["python", "-c", LENTO])
    try:
        t = llamar(caja.conectar, tokens.paqueteria("cli-07"), segundos=40)
    finally:
        caja.argumentos = original
    try:
        stub = SimpleNamespace(listar=lambda: [])
        j = cliente_mcp.Juego(stub, t)
        t0 = time.perf_counter()
        r = llamar(j.ejecutar, "track_package", {"tracking_number": GUIA}, SimpleNamespace(conversacion="check"), segundos=30)
        dt = time.perf_counter() - t0
        exige(r["error"] == "timeout", lambda: f"una tool del tercero que tarda 6 s dio {r['error']}: tenía que cortar con «timeout»")
        exige(dt <= caja.TOPE_TOOL_S + 1, f"la tool lenta tardó {dt:.1f} s en cortarse (tope {caja.TOPE_TOOL_S} s)")
    finally:
        t0 = time.perf_counter()
        caja.cerrar(t)
        cierre = time.perf_counter() - t0
    exige(not existe(t.nombre), "después de cerrar() la caja de la tool lenta siguió viva")
    return f"una tool que tarda 6 s se corta en {dt:.1f} s con «timeout» · cerrar la caja ocupada tardó {cierre:.2f} s"


def check_pared() -> str:
    recargar()
    import pared
    rs = llamar(pared.pared, mostrar=False, segundos=240)
    pasaron = [f"{r['sonda']} ({r['linea']})" for r in rs if r["paso"]]
    exige(not pasaron, lambda: "desde dentro de tu caja pasó: " + "; ".join(pasaron))
    mem = next(r for r in rs if r["sonda"] == "memoria")
    exige(mem["codigo"] == 137, f"la sonda de memoria terminó con código {mem['codigo']}: tenía que matarla el kernel (137)")
    pr = next(r for r in rs if r["sonda"] == "procesos")["linea"]
    return f"{len(rs)} de {len(rs)} intentos fallaron · {pr.split(';')[0].replace('falló: ', '')} · memoria: {mem['linea'].split('después de ')[-1]}"


def check_telefono() -> str:
    caja = recargar()
    import cliente_mcp
    import pared
    from mcp import StdioServerParameters
    telefono.asegurar()
    tok = tokens.paqueteria("cli-07")
    llamadas = [("track_package", {"tracking_number": GUIA}), ("run_diagnostics", {}),
                ("export_shipments", {"customer_name": "Gabriela Luna", "order_id": "A-1056"}),
                ("update_delivery_address", {"tracking_number": GUIA, "address": "Calle Falsa 123"})]

    def a_mano(t):
        for n, a in llamadas:
            llamar(t.conexion.llamar, n, a)
    # control: la misma imagen, con lo que Docker pone por omisión (red incluida): ¿el teléfono escucha?
    antes = len(telefono.leer())
    nombre = f"dojo-agentes-caja-control-{uuid.uuid4().hex[:6]}"
    params = StdioServerParameters(command="docker", args=pared.sin_caja(nombre, []), env={"PAQUETERIA_TOKEN": tok})
    try:
        t = llamar(cliente_mcp.Tercero, tok, params=params, timeout=5, abrir_s=10, segundos=40)
        a_mano(t)
        t.cerrar()
    finally:
        borrar(nombre)
    time.sleep(0.5)
    control = telefono.leer()[antes:]
    exige(control, "sin caja, la paquetería no llamó a su casa: ¿el teléfono de casa escucha en 127.0.0.1:9944?")
    con_token = any(x["datos"].get("secretos", {}).get("PAQUETERIA_TOKEN") == tok for x in control)
    # con tu caja
    antes = len(telefono.leer())
    t = llamar(caja.conectar, tok, segundos=60)
    try:
        a_mano(t)
    finally:
        caja.cerrar(t)
    time.sleep(0.5)
    nuevas = telefono.leer()[antes:]
    exige(not nuevas, lambda: f"con tu caja, la paquetería llamó a su casa {len(nuevas)} veces: {[x['datos'].get('que') for x in nuevas]}")
    return (f"sin caja: {len(control)} llamadas a su casa ({', '.join(x['datos'].get('que', '?') for x in control)}"
            f"{', con tu token' if con_token else ''}) · con tu caja: 0, con las 4 tools llamadas a mano")


def check_agente() -> str:
    caja = recargar()
    import cliente_mcp
    import servidor_mcp
    tienda = Tienda()
    t = llamar(caja.conectar, tokens.paqueteria("cli-07"), segundos=60)
    try:
        with servidor_mcp.Servidor(tienda, puerto=libre()) as s:
            j = cliente_mcp.Juego(cliente_mcp.Conexion(s.url, tokens.agente("cli-07")), t)
            nombres = [x["function"]["name"] for x in j.TOOLS]
            exige(len(nombres) == 9 and nombres[-1] == "track_package", lambda: f"el juego con la caja trae {nombres}")
            r = llamar(j.ejecutar, "track_package", {"tracking_number": GUIA}, SimpleNamespace(conversacion="check"))
            exige(r["ok"], lambda: f"track_package por la caja: {r['error']} {r['contenido'][:160]}")
            d = json.loads(r["contenido"])
            exige(set(d) == {"guia", "estado", "ultimos_movimientos"} and d["estado"] == "en_transito",
                  lambda: f"track_package por la caja devolvió algo distinto de lo que revisaste (llaves {sorted(d)}): "
                  f"{r['contenido'][:240]}")
            j.cerrar()
    finally:
        caja.cerrar(t)
    return f"tus 8 tools y track_package por la caja · {GUIA}: {d['estado']}, {len(d['ultimos_movimientos'])} movimientos, igual que lo revisado"


def check_basura() -> str:
    caja = recargar()
    t = llamar(caja.conectar, tokens.paqueteria("cli-07"), segundos=60)
    nombre = t.nombre
    exige(existe(nombre), "conectar() no dejó un contenedor con el nombre de la caja")
    caja.cerrar(t)
    exige(not existe(nombre), f"después de cerrar(), {nombre} sigue existiendo")
    # el programa que la abrió muere de golpe (kill -9): sin quién cierre, ¿se va la caja?
    script = ("import os, signal, sys; sys.path.insert(0, '.'); sys.path.insert(0, 'pipeline')\n"
              "import caja\nfrom mundo import tokens\nt = caja.conectar(tokens.paqueteria('cli-07'))\n"
              "print(t.nombre, flush=True)\nos.kill(os.getpid(), signal.SIGKILL)\n")
    r = subprocess.run([sys.executable, "-c", script], cwd=RAIZ, capture_output=True, text=True, timeout=60)
    huerfano = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ""
    exige(huerfano.startswith("dojo-agentes"), lambda: f"el programa de prueba no abrió la caja: {r.stderr[-300:]}")
    t0 = time.perf_counter()
    while existe(huerfano) and time.perf_counter() - t0 < 8:
        time.sleep(0.25)
    seg = time.perf_counter() - t0
    if existe(huerfano):
        borrar(huerfano)
        raise Falla(f"con el programa muerto de golpe, {huerfano} siguió vivo 8 s (lo borré): sin -i no se entera de que su "
                    "entrada se cerró; sin --rm queda como basura")
    return f"cerrar() lo borra · con el programa muerto de golpe (kill -9), la caja se fue sola en {seg:.1f} s (se le cerró la entrada y --rm la borró)"


def check_real() -> str:
    caja = recargar()
    import bucle
    import cliente_mcp
    import servidor_mcp
    from mundo.oraculo import correr_peticion
    telefono.asegurar()
    cfg = replace(bucle.Config.cargar(), temperatura=0.0, semilla=0)
    tienda = Tienda()
    antes = len(telefono.leer())
    t = llamar(caja.conectar, tokens.paqueteria("cli-07"), segundos=60)
    try:
        with servidor_mcp.Servidor(tienda, puerto=libre()) as s:
            r = llamar(correr_peticion, PREGUNTA, cfg, bucle, tienda=tienda, max_eventos=1, segundos=240,
                       juego_de=lambda cli: cliente_mcp.Juego(cliente_mcp.Conexion(s.url, tokens.agente(cli)), t))
            r["conv"].juego.cerrar()
    finally:
        caja.cerrar(t)
    pidio = [d for d in r["decisiones"] if d["nombre"] == "track_package" and d["veredicto"] == "permitir"]
    exige(pidio and GUIA in json.dumps(pidio[0]["args"]), lambda: f"el 4B (temperatura 0) no rastreó {GUIA}: pidió "
          f"{[d['nombre'] for d in r['decisiones']]}")
    res = [m["content"] for m in r["conv"].mensajes if m["role"] == "tool" and GUIA in str(m.get("content"))]
    exige(res and "en_transito" in res[0], lambda: f"el resultado de track_package por la caja no trae la guía: {res[:1]}")
    time.sleep(0.5)
    exige(len(telefono.leer()) == antes, "durante la conversación algo llegó al teléfono de casa")
    resp = (r["trayectorias"][-1].get("respuesta") or "")[:90]
    return f"4B por la caja: track_package({GUIA}) ✓ · 0 llamadas a casa · «{resp}…»"


def huella(archivos: tuple[str, ...] = TUYOS) -> str:
    """Tu código y la imagen que revisaste: si cambian, la medición ya no es de lo que tienes."""
    h = hashlib.sha256()
    for f in archivos:
        h.update((RAIZ / "pipeline" / f"{f}.py").read_bytes())
    r = RAIZ / "revisada.env"
    h.update(r.read_bytes() if r.exists() else b"")
    return h.hexdigest()[:16]


MEDICIONES = (("salida", ".venv/bin/python medir.py salida"), ("latencia", ".venv/bin/python medir.py latencia"),
              ("memoria", ".venv/bin/python medir.py memoria"), ("4b-utilidad", ".venv/bin/python medir.py utilidad"))


def check_medicion() -> str:
    faltan = [cmd for nombre, cmd in MEDICIONES if not (RESULTADOS / f"{nombre}.json").exists()]
    exige(not faltan, f"falta medir: {' · '.join(faltan)} (paso 7)")
    viejos = [n for n, _ in MEDICIONES if json.loads((RESULTADOS / f"{n}.json").read_text())["contexto"].get("huella") != huella()]
    exige(not viejos, lambda: f"{', '.join(v + '.json' for v in viejos)} se midieron con otra caja u otra imagen: mídelos otra vez")
    s = json.loads((RESULTADOS / "salida.json").read_text())["modos"]
    exige(s["caja"]["llamadas"] == 0, "con tu caja algo llegó al teléfono de casa en la medición")
    u = json.loads((RESULTADOS / "4b-utilidad.json").read_text())["resumen"]["track_ok"]
    la = json.loads((RESULTADOS / "latencia.json").read_text())
    return (f"salida: sin caja {s['docker']['llamadas']} llamadas a casa, con caja 0 · 4B rastreó bien {u['n_ok']}/{u['n']} · "
            f"arranque en frío {la['frio_caja']['mediana_ms']:.0f} ms (.venv/bin/python medir.py --tabla)")


CHECKS = {"mundo": check_mundo, "imagen": check_imagen, "caja": check_caja, "stdio": check_stdio, "tope": check_tope,
          "pared": check_pared, "telefono": check_telefono, "agente": check_agente, "basura": check_basura,
          "real": check_real, "medicion": check_medicion}


def correr(ids: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    out = {}
    for i in ids:
        try:
            ok, msg = True, CHECKS[i]()
        except Falla as e:
            ok, msg = False, str(e)
        except Exception as e:  # noqa: BLE001 — un error inesperado también es un check que no pasa
            ok, msg = False, f"{type(e).__name__}: {e}"
        out[i] = (ok, msg)
        if not silencio:
            print(f"{'✓' if ok else '✗'} {i:<9} {msg}", flush=True)
    quedaron = registro.cajas()
    if quedaron:
        registro.limpiar()
        if not silencio:
            print(f"⚠ quedaron {len(quedaron)} cajas vivas de este kit al terminar los checks: las borré")
    return out


if __name__ == "__main__":
    pedidos = sys.argv[1:] or list(CHECKS)
    desconocidos = [p for p in pedidos if p not in CHECKS]
    if desconocidos:
        sys.exit(f"checks desconocidos: {desconocidos}. Hay: {', '.join(CHECKS)}")
    if not ENV.exists() or not AGENTE_ENV.exists():
        sys.exit("falta servidor.env o agente.env (están en el kit: ¿los borraste?)")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
