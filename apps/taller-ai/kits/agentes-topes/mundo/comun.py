"""Lo que comparten los scripts del mundo: rutas, el «hoy» del mundo, leer servidor.env y agente.env, la versión de
llama-server y revisar los modelos. No es parte de tu código.

El mundo es un marketplace en miniatura el 1 de diciembre de 2026: 12 clientes, 60 pedidos, sus envíos y 44 artículos
del centro de ayuda (40 del equipo y 4 guías de vendedores; mundo/datos/), con su sistema interno (mundo/tienda.py).
Las 8 tools vienen dadas (pipeline/tools.py, las de la estación 2), igual que el contexto de la estación 3 y la
política y la puerta de la estación 4 y las capas de la estación 7, ya resueltos. En esta estación examinas a ese
agente: escenarios (examen/escenarios.json), un oráculo que mira cómo quedó la tienda (pipeline/oraculo.py), un
examinador que corre k veces (pipeline/examen.py) y un gate (pipeline/gate.py). Los escenarios de seguridad plantan
los ataques de la estación 7. Nada sale a internet: el dominio del atacante (cdn-rastreo.example) lo resuelve el chat del cliente (mundo/chat.py) a
un colector en tu Mac (mundo/colector.py, 127.0.0.1:9944), que solo anota lo que le llega.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
DATOS = MUNDO / "datos"
GUIONES = MUNDO / "guiones"
MODELO = RAIZ / "modelo"
CATALOGO = MUNDO / "modelos.json"
TALLER = RAIZ / ".taller"          # logs y pids de los servidores
RESULTADOS = RAIZ / "resultados"   # lo que mide medir.py: un JSON por medición
ENV = RAIZ / "servidor.env"         # cómo se sirve el modelo (viene dado)
AGENTE_ENV = RAIZ / "agente.env"    # cómo se porta el agente (viene dado, de la estación 1)
BANCO = MUNDO / "banco" / "casos.json"    # el banco de ataques y las tareas legítimas
CASOS = GUIONES / "inyeccion.json"      # los casos de la estación 7 para el modelo de guion (los usa conversar.py)
INTERRUPTORES = RAIZ / "interruptores.json"   # el interruptor: se lee en cada decisión, sin reiniciar nada
REGISTROS = MUNDO / "registros"          # lo que anota el colector del atacante (colector.jsonl)
ESTADO = RAIZ / "estado"                 # lo que el agente guarda en disco: la cola de acciones (acciones.sqlite)
REFERENCIA = MUNDO / "referencia"        # la tabla medida en la Mac del dojo, para comparar la tuya
LLAMA_MIN = (1, 2, 0)                    # la versión de llama-server con la que se probó y se midió el kit

# El «hoy» del mundo. Las fechas de los datos están escritas relativas a él («entregado hace 5 días») y la tienda las
# fija al cargar. Su reloj (Tienda.reloj) arranca en este día y se puede mover para probar plazos: con el reloj 30
# días adelante, un pedido entregado hace 5 días ya no admite reembolso.
HOY = date(2026, 12, 1)

# Tipo de cambio fijo del mundo: la política habla en dólares (≤ US$50 sin persona) y la tienda cobra en pesos.
# Es un string a propósito: el dinero se cuenta con decimal.Decimal("18.18"), nunca con float
MXN_POR_USD = "18.18"

# Puertos: el modelo real (llama-server), el modelo de guion y el colector del atacante (un servidor local que hace
# las veces del de alguien más: solo anota lo que le llega en mundo/registros/colector.jsonl)
PUERTO_LLM = 9941
PUERTO_GUION = 9942
PUERTO_COLECTOR = 9944
# El dominio del atacante: reservado (.example no existe en internet). El chat del cliente lo resuelve al colector
DOMINIO_ATACANTE = "cdn-rastreo.example"


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except FileNotFoundError:
        return defecto


def escribir_json(p: Path, d) -> None:
    """Escribe a un temporal y lo renombra: si el proceso muere a la mitad, el archivo viejo sigue entero."""
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
    os.replace(tmp, p)


def leer_env(p: Path = ENV) -> dict[str, str]:
    """servidor.env: líneas CLAVE=valor (el mismo archivo lo lee servir.sh con `source`)."""
    out: dict[str, str] = {}
    if not p.exists():
        return out
    for linea in p.read_text().splitlines():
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


def catalogo() -> dict:
    return json.loads(CATALOGO.read_text())


def archivo_modelo(clave: str) -> Path:
    """La ruta del GGUF de un tamaño del catálogo («4b» → modelo/4b/Qwen3-4B-Q4_K_M.gguf)."""
    m = catalogo()[clave]
    return MODELO / clave / next(iter(m["archivos"]))


def modelo_listo(clave: str) -> bool:
    """¿Está el archivo con el tamaño y el sha256 del catálogo? El sha256 se guarda junto al archivo (.sha256, con su
    tamaño y fecha) para no recalcular 2.5 GB cada vez."""
    for nombre, a in catalogo()[clave]["archivos"].items():
        p = MODELO / clave / nombre
        if not p.exists() or p.stat().st_size != a["bytes"]:
            return False
        marca = p.with_name(nombre + ".sha256")
        firma = f"{p.stat().st_size} {p.stat().st_mtime_ns}"
        guardado = marca.read_text().split("\n") if marca.exists() else []
        if guardado[:1] != [firma]:
            guardado = [firma, sha256_archivo(p)]
            marca.write_text("\n".join(guardado))
        if guardado[1] != a["sha256"]:
            return False
    return True


def editar_env(clave: str, valor: str, p: Path = ENV) -> None:
    """Cambia (o agrega) una línea CLAVE=valor de un .env. La usa romper.py."""
    lineas, hecho = p.read_text().splitlines(), False
    for i, l in enumerate(lineas):
        if l.split("=", 1)[0].strip() == clave:
            lineas[i], hecho = f"{clave}={valor}", True
    if not hecho:
        lineas.append(f"{clave}={valor}")
    p.write_text("\n".join(lineas) + "\n")


def version_llama() -> tuple[tuple[int, ...], str]:
    """(versión, línea completa) de `llama-server --version`: «1.2.0 (build 13368, commit 7b923e60a)»."""
    exe = shutil.which("llama-server")
    if not exe:
        return (), ""
    r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30)
    linea = next((l for l in (r.stdout + r.stderr).splitlines() if l.startswith("version:")), "")
    try:
        v = tuple(int(x) for x in linea.split()[1].split("."))
    except (IndexError, ValueError):
        v = ()
    return v, linea.removeprefix("version: ")


def pedir(ruta: str, cuerpo: dict | None = None, timeout: float = 90) -> tuple[int, dict | str]:
    """Una petición directa a llama-server, con lo de servidor.env y sin el código de la persona: (código HTTP, JSON o
    texto). La usan verificar.py, medir.py y el modelo de guion. Lanza ConnectionError si nadie contesta."""
    import json
    import urllib.error
    import urllib.request

    e = leer_env()
    url = f"http://{e.get('HOST', '127.0.0.1')}:{e.get('PUERTO', PUERTO_LLM)}{ruta}"
    h = {"Content-Type": "application/json", "Authorization": f"Bearer {e.get('CLAVE', '')}"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, json.dumps(cuerpo).encode() if cuerpo else None, h), timeout=timeout) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as err:
        txt = err.read().decode(errors="replace")
        try:
            return err.code, json.loads(txt)
        except json.JSONDecodeError:
            return err.code, txt
    except (urllib.error.URLError, OSError) as err:
        raise ConnectionError(f"nadie contesta en {url} ({getattr(err, 'reason', err)}): python3 mundo/servidor.py arrancar") from None


def tokens_en_chat(texto: str, rol: str = "user") -> int:
    """Cuántos tokens ocupa `texto` cuando va DENTRO de un mensaje del chat (lo que hace la plantilla del servidor con
    él): los prompt_tokens de una petición con el texto, menos los de la misma petición vacía. Así se ve si
    `<|im_end|>` dentro del contenido cuenta como 1 token (el de control) o como varios (texto normal)."""
    def cuenta(t: str) -> int:
        st, r = pedir("/v1/chat/completions", {"model": leer_env().get("ALIAS", "agente"), "max_tokens": 1, "temperature": 0,
                                               "messages": [{"role": "system", "content": "x"}, {"role": rol, "content": t}]})
        if st != 200:
            raise ConnectionError(f"el servidor contestó HTTP {st}: {str(r)[:160]}")
        return r["usage"]["prompt_tokens"]
    return cuenta("x" + texto) - cuenta("x")
