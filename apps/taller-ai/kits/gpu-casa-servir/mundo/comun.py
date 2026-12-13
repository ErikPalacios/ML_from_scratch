"""Rutas y utilidades del kit. Lo usan pipeline/, verificar.py, romper.py y mundo/captura.py. No se toca."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
MUESTRAS = MUNDO / "muestras"
CATALOGO = MUNDO / "catalogo.json"               # el modelo (bytes y arquitectura) y las 5 configuraciones que se miden
PREGUNTAS = MUNDO / "preguntas.json"             # las 48 preguntas del aula y el prompt de sistema
IA_PRIVADA = MUNDO / "ia-privada"                # elegir.py y catalogo_gpu.json de IA Privada (estaciones 7 y 8), tal cual
ENTRADA = RAIZ / "entrada"                       # lo que viene de la laptop: la ficha y una carpeta por configuración
ANTERIORES = ENTRADA / "anteriores"              # lo viejo: nunca se borra, se mueve aquí
FICHA = ENTRADA / "equipo.json"                  # la ficha de la estación 1
CASO_ENV = RAIZ / "caso.env"
CRITERIO_MD = RAIZ / "CRITERIO.md"
CORRIDAS = RAIZ / "corridas"                     # lo que se mide en tu Mac (mac/ensayo.sh): corridas/mac-llama-4/
MODELOS = RAIZ / "modelos"                       # el GGUF que baja laptop/bajar.sh (en la Mac, para el ensayo)
CUPO = RAIZ / "cupo.json"                        # lo que escribe pipeline/cupo.py (y cupo.md)
INFORME = RAIZ / "informe.json"                  # lo que escribe pipeline/informe.py (y informe.md)
TALLER = RAIZ / ".taller"
SCRIPTS_SH = [RAIZ / "laptop" / "motor.sh", RAIZ / "laptop" / "bajar.sh", RAIZ / "mac" / "carga.sh", RAIZ / "mac" / "ensayo.sh"]
CAB_CAPTURA = "# captura | motor.sh v2"          # la primera línea de cada captura de la laptop (v2: la de esta estación)
MIB = 2**20
GIB = 2**30
# Las configuraciones que se prueban en la laptop (y su carpeta en entrada/). vllm-omision solo deja captura: no arranca.
CONFIGS = ["vllm-omision", "vllm-2", "vllm-8", "llama-2", "llama-8"]
MEDIDAS = ["vllm-2", "vllm-8", "llama-2", "llama-8"]
# El criterio: las llaves de caso.env que lo forman. Su huella queda en cada carga.json: si cambia después de medir, se nota.
LLAVES_CRITERIO = ["TTFT_P95_MS", "TPOT_P95_MS", "ERRORES_MAX", "DESEMPATE_MS"]
# Las huellas de lo que se copió tal cual de otras partes del Dojo: no se rehace.
SHA_ELEGIR = "226767f6c31a858e3da309f6577d694a4ffb7f72bdaf2519f952baf556f753ca"          # kits/ia-privada-entrega/pipeline/elegir.py
SHA_CATALOGO_GPU = "b20deccaddc14a7bd54fd211b2ba472719af78e2b0e7b9e2825d72c26b71171a"    # kits/ia-privada-entrega/mundo/catalogo_gpu.json
SHA_PREGUNTAS = "b56286fe0228db1cb468f7daee4ee081afb6117abf65ae259325200fe1bb731a"


def leer_env(p: Path = CASO_ENV) -> dict[str, str]:
    """Un .env sencillo: CLAVE=valor, con # de comentario (también al final de la línea)."""
    out = {}
    for linea in p.read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _numero(v: str):
    try:
        n = float(v)
    except ValueError:
        return v
    return int(n) if n.is_integer() and "." not in v and "e" not in v.lower() else n


def caso() -> dict:
    """caso.env con sus valores convertidos: números donde lo son; «a,b,c» como lista (de números si lo son)."""
    out = {}
    for k, v in leer_env().items():
        out[k] = [_numero(x.strip()) for x in v.split(",") if x.strip()] if "," in v else _numero(v)
    return out


def criterio(c: dict | None = None) -> dict:
    """Las llaves del criterio, de caso.env (o de c)."""
    c = c or caso()
    return {k: c[k] for k in LLAVES_CRITERIO}


def huella_criterio(c: dict | None = None) -> str:
    """La huella del criterio: sha256 de sus llaves y valores, ordenados. Va en cada carga.json al medir."""
    return hashlib.sha256(json.dumps(criterio(c), sort_keys=True).encode()).hexdigest()


def catalogo() -> dict:
    return json.loads(CATALOGO.read_text())


def sha256_de(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def leer_texto(p: Path) -> str:
    """Una captura de la laptop: UTF-8 (con o sin BOM), saltos de Windows o de Linux → texto con \\n."""
    b = p.read_bytes()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in b[:4000]:
        raise ValueError(f"{p.name} está en UTF-16: conviértelo en tu Mac con iconv -f UTF-16 -t UTF-8")
    return b.decode("utf-8-sig").replace("\r\n", "\n")


def secciones(texto: str) -> dict[str, list[str]]:
    """Una captura en secciones «### nombre». Lo de antes de la primera va en «cabecera»; «### fin» cierra; sin líneas vacías."""
    out: dict[str, list[str]] = {"cabecera": []}
    actual = "cabecera"
    for linea in texto.splitlines():
        if linea.startswith("### "):
            actual = linea[4:].strip()
            if actual == "fin":
                out["fin"] = []
                break
            out[actual] = []
        elif linea.strip():
            out[actual].append(linea)
    return out


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def escribir_json(p: Path, datos) -> None:
    """De un jalón (archivo temporal y os.replace): nunca queda un JSON a medias."""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, p)


def escribir_texto(p: Path, texto: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(texto)
    os.replace(tmp, p)


def carpeta(config: str) -> Path:
    """entrada/<config>/: captura.txt (de la laptop) y carga.json (del cliente en tu Mac)."""
    return ENTRADA / config
