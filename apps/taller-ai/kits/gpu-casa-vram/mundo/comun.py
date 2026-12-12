"""Rutas y utilidades del kit. Lo usan pipeline/, verificar.py y romper.py. No se toca."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
MUESTRAS = MUNDO / "muestras"
ENTRADA = RAIZ / "entrada"
ANTERIORES = ENTRADA / "anteriores"              # capturas viejas: nunca se borran, se mueven aquí
FICHA = ENTRADA / "equipo.json"                  # la ficha de la estación 1 (equipo.json), copiada aquí
MEDICION_CRUDA = ENTRADA / "medicion-cruda.txt"  # lo que dejó laptop/medir.sh en la laptop
CASO_ENV = RAIZ / "caso.env"
MODELO = RAIZ / "modelo.json"                    # lo que escribe pipeline/contar.py: parámetros y activaciones, contados en la Mac
PREDICCION = RAIZ / "prediccion.json"            # lo que escribe pipeline/presupuesto.py (y prediccion.md)
COMPARACION = RAIZ / "comparacion.json"          # lo que escribe pipeline/comparar.py (y comparacion.md)
TALLER = RAIZ / ".taller"
SCRIPTS_SH = [RAIZ / "laptop" / "medir.sh"]
MEDIR_PY = RAIZ / "laptop" / "medir.py"
CABECERA = "# medicion-cruda | medir.sh v1"
MIB = 2**20


def leer_env(p: Path = CASO_ENV) -> dict[str, str]:
    """Un .env sencillo: CLAVE=valor, con # de comentario (también al final de la línea)."""
    out = {}
    for linea in p.read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def caso() -> dict:
    """caso.env con sus números ya convertidos: enteros donde lo son, listas «1,8,32» como listas de enteros."""
    out = {}
    for k, v in leer_env().items():
        if "," in v:
            out[k] = [int(x) for x in v.split(",") if x.strip()]
            continue
        try:
            n = float(v)
            out[k] = int(n) if n.is_integer() and "." not in v else n
        except ValueError:
            out[k] = v
    return out


def sha256_de(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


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
                break
            out[actual] = []
        elif linea.strip():
            out[actual].append(linea)
    return out


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(p.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def escribir_json(p: Path, datos) -> None:
    """De un jalón (archivo temporal y os.replace): nunca queda un JSON a medias."""
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, p)


def escribir_texto(p: Path, texto: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(texto)
    os.replace(tmp, p)


def mib(n_bytes: float) -> float:
    """Bytes → MiB (2^20 bytes), con 1 decimal. nvidia-smi escribe «MiB»; los mensajes de PyTorch, «MiB» o «GiB»."""
    return round(n_bytes / MIB, 1)
