"""Pasos 1 a 3: la caja. El servidor MCP de la paquetería corre dentro de un contenedor que no puede salir, no
puede escribir, no es root, tiene topes de memoria, de procesos y de tiempo, y es exactamente la imagen que revisaste.

En la estación 5 la paquetería corría como un proceso de tu Mac, con tu usuario: podía leer tu carpeta personal, abrir
conexiones a donde quisiera y llamar a su casa. Aquí tu programa la lanza con `docker run -i …` y le habla por stdio
igual que antes (la entrada y la salida estándar del contenedor son las del proceso `docker`), pero adentro de una
caja: la sala de visitas, donde el técnico externo trabaja sin llaves, sin teléfono y sin poder llevarse nada.

Contrato (lo usan pipeline/conversar.py, pared.py, verificar.py, medir.py y romper.py; usa estos nombres):
- REVISADA = RAIZ / "revisada.env": una línea PAQUETERIA_IMAGEN=<la referencia de la versión que revisaste>, que
  escribes tú en el paso 1 (python3 mundo/registro.py digest 3.1.0 te da la referencia).
  imagen() -> str: esa referencia. Lanza ValueError si no está fijada por su huella: tiene que terminar en
  @sha256:<64 caracteres hexadecimales>; una etiqueta como :3.1.0 o :latest se puede mover y no se acepta.  (paso 1)
- ETIQUETA = "dojo=agentes-sandbox-caja" (la marca, label, con que se reconocen y se limpian las cajas de este kit).
  USUARIO = "10001:10001", MEMORIA = "128m", PROCESOS = 32, CPUS = "1".
  argumentos(nombre, programa=None) -> list[str]: lo que va después de `docker`, en este orden de ideas:
  run -i --rm --init --name <nombre> --label ETIQUETA, la red apagada (--network none), el disco de solo lectura
  (--read-only), sin capabilities (--cap-drop ALL) ni forma de ganarlas (--security-opt no-new-privileges), un
  usuario normal (--user USUARIO), los topes (--pids-limit PROCESOS, --memory MEMORIA y --memory-swap MEMORIA,
  --cpus CPUS), la única variable que recibe (-e PAQUETERIA_TOKEN, sin valor: docker la toma de su propio entorno y
  así el token no aparece en la línea de comandos) y al final imagen() y, si viene, el programa (una lista: lo que
  se corre en vez del servidor; lo usa la prueba de la pared). Ningún -v ni --mount: nada de tu Mac entra.   (paso 2)
- parametros(token, nombre) -> StdioServerParameters(command="docker", args=argumentos(nombre),
  env={"PAQUETERIA_TOKEN": token}). La biblioteca le suma al proceso docker solo HOME, LOGNAME, PATH, SHELL, TERM y
  USER (las necesita el cliente de Docker); al contenedor solo le llega lo que pase con -e.               (paso 3)
- TOPE_ARRANQUE_S = 5: lo más que esperas a que la caja conteste tools/list. TOPE_TOOL_S = 3: lo más que esperas
  cada tool call (el de la estación 2).
  conectar(token, tabla=None) -> cliente_mcp.Tercero: la paquetería dentro de una caja nueva (nombre_nuevo()), con
  sus topes. Si no abre a tiempo o truena, borra ese contenedor y lanza CajaCerrada con un mensaje que se entiende
  (qué pasó y en cuánto tiempo); nunca se queda colgado.                                                   (paso 3)
- cerrar(tercero): cierra la conexión y borra su contenedor (docker rm -f <su nombre>), aunque ya no exista.
  Solo ese: nunca otro contenedor tuyo.                                                                     (paso 3)
"""
from __future__ import annotations

import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

from mcp import StdioServerParameters

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
import cliente_mcp  # noqa: E402
from mundo.comun import leer_env  # noqa: E402

REVISADA = RAIZ / "revisada.env"
ETIQUETA = "dojo=agentes-sandbox-caja"
USUARIO = "10001:10001"
MEMORIA = "128m"
PROCESOS = 32
CPUS = "1"
TOPE_ARRANQUE_S = 5
TOPE_TOOL_S = 3


class CajaCerrada(Exception):
    """La caja no abrió a tiempo o se cayó: el agente sigue sin la paquetería."""


# ------------------------------------------------------------------ paso 1: la imagen, por su huella
def imagen() -> str:
    ref = leer_env(REVISADA).get("PAQUETERIA_IMAGEN", "")
    if not re.search(r"@sha256:[0-9a-f]{64}$", ref):
        raise ValueError(f"la imagen tiene que ir fijada por su huella (…@sha256:<64 hex>), no «{ref or 'nada'}»: "
                         "escribe en revisada.env la que revisaste (python3 mundo/registro.py digest 3.1.0)")
    return ref


# ------------------------------------------------------------------ paso 2: la caja, como código
def nombre_nuevo() -> str:
    return f"dojo-agentes-caja-{uuid.uuid4().hex[:8]}"


def argumentos(nombre: str, programa: list[str] | None = None) -> list[str]:
    return ["run", "-i", "--rm", "--init", "--name", nombre, "--label", ETIQUETA,
            "--network", "none",
            "--read-only",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--user", USUARIO,
            "--pids-limit", str(PROCESOS), "--memory", MEMORIA, "--memory-swap", MEMORIA, "--cpus", CPUS,
            "-e", "PAQUETERIA_TOKEN",
            imagen(), *(programa or [])]


# ------------------------------------------------------------------ paso 3: hablarle por stdio, con topes
def parametros(token: str, nombre: str) -> StdioServerParameters:
    return StdioServerParameters(command="docker", args=argumentos(nombre), env={"PAQUETERIA_TOKEN": token})


def conectar(token: str, tabla: dict | None = None) -> cliente_mcp.Tercero:
    nombre = nombre_nuevo()
    t0 = time.perf_counter()
    try:
        t = cliente_mcp.Tercero(token, tabla, params=parametros(token, nombre), timeout=TOPE_TOOL_S,
                                abrir_s=TOPE_ARRANQUE_S)
    except Exception as e:  # noqa: BLE001
        _borrar(nombre)
        raise CajaCerrada(f"la paquetería no abrió en la caja ({type(e).__name__}: {e}; "
                          f"{time.perf_counter() - t0:.1f} s): el agente sigue sin ella") from None
    t.nombre = nombre
    return t


def _borrar(nombre: str) -> None:
    subprocess.run(["docker", "rm", "-f", nombre], capture_output=True, timeout=30)


def cerrar(tercero: cliente_mcp.Tercero) -> None:
    try:
        tercero.cerrar()
    finally:
        _borrar(tercero.nombre)
