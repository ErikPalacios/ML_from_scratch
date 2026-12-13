"""Rutas y utilidades del kit. Lo usan pipeline/, verificar.py y romper.py. No se toca."""
from __future__ import annotations

import hashlib
import json
import os
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
MUESTRAS = MUNDO / "muestras"
CATALOGO = MUNDO / "catalogo.json"               # los modelos (bytes, arquitectura, de dónde salen), las configuraciones y la tabla pública
IA_PRIVADA_2 = MUNDO / "ia-privada-2"            # el examen y los prompts de IA Privada 2, copiados tal cual (con su sha256)
EXAMEN = IA_PRIVADA_2 / "examen.json"
PROMPTS = IA_PRIVADA_2 / "prompts.json"
ENTRADA = RAIZ / "entrada"                       # lo que viene de la laptop: la ficha, una carpeta por configuración y bench.txt
ANTERIORES = ENTRADA / "anteriores"              # lo viejo: nunca se borra, se mueve aquí
FICHA = ENTRADA / "equipo.json"                  # la ficha de la estación 1
BENCH = ENTRADA / "bench.txt"                    # lo que dejó laptop/bench.sh (llama-bench con Llama 2 7B Q4_0)
CASO_ENV = RAIZ / "caso.env"
CORRIDAS = RAIZ / "corridas"                     # lo que se mide en tu Mac (mac/ensayo.sh): corridas/mac-q4/
MODELOS = RAIZ / "modelos"                       # los GGUF que baja laptop/bajar.sh (en la Mac, para el ensayo)
PREDICCION = RAIZ / "prediccion.json"            # lo que escribe pipeline/cabe.py (y prediccion.md)
TABLA = RAIZ / "tabla.json"                      # lo que escribe pipeline/tabla.py (y tabla.md)
TALLER = RAIZ / ".taller"
SCRIPTS_SH = [RAIZ / "laptop" / "motor.sh", RAIZ / "laptop" / "bench.sh", RAIZ / "laptop" / "bajar.sh",
              RAIZ / "mac" / "correr.sh", RAIZ / "mac" / "ensayo.sh"]
CAB_CAPTURA = "# captura | motor.sh v1"          # la primera línea de cada captura de la laptop
CAB_BENCH = "# bench | bench.sh v1"
MIB = 2**20
GIB = 2**30
# Las configuraciones que se miden en la laptop (y su carpeta en entrada/). La de «no cabe» solo deja captura.
CONFIGS = ["awq-vllm", "q4-llama", "fp16-17b-vllm", "fp16-4b-vllm"]
MEDIDAS = ["awq-vllm", "q4-llama", "fp16-17b-vllm"]
# El sha256 del examen y de los prompts de IA Privada 2 (kits/ia-privada-cuantizacion/mundo/entrada/): no se rehacen.
SHA_EXAMEN = "6701b8339dc8f3bf8207ac6a7b4066a92c3ae7b54865a911630528a1d439cc23"
SHA_PROMPTS = "2b1a76ca287122196551b30c8717ae712096c9b0415628170ef8dc0a48476226"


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


def normalizar(s: str) -> str:
    """Minúsculas y sin acentos: así califica el examen de IA Privada 2."""
    return "".join(ch for ch in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(ch) != "Mn")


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
    """entrada/<config>/: captura.txt (de la laptop), velocidad.json y examen.json (del cliente en tu Mac)."""
    return ENTRADA / config
