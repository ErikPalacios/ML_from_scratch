"""Rutas y utilidades del kit. Lo usan pipeline/, verificar.py y romper.py. No se toca."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
MUESTRAS = MUNDO / "muestras"
GROCERY = MUNDO / "grocery"                      # los índices del dataset (train.txt, val.txt, test.txt, classes.csv) y su LICENSE
ENTRADA = RAIZ / "entrada"
ANTERIORES = ENTRADA / "anteriores"              # capturas viejas: nunca se borran, se mueven aquí
FICHA = ENTRADA / "equipo.json"                  # la ficha de la estación 1
ESCALERA = ENTRADA / "escalera-cruda.txt"        # lo que dejó «entrenar.sh escalera» en la laptop
CAPTURAS = {"fp32": ENTRADA / "entrenamiento-fp32.txt", "fp16": ENTRADA / "entrenamiento-fp16.txt",
            "acum": ENTRADA / "entrenamiento-acum.txt"}   # lo que dejó «entrenar.sh entrenar …» en la laptop
CASO_ENV = RAIZ / "caso.env"
DATOS = RAIZ / "datos"                           # bajar.sh descomprime aquí el dataset; datos.py escribe aquí su manifest
MANIFEST = DATOS / "manifest.csv"
LABELS = DATOS / "labels.json"
DATOS_JSON = DATOS / "datos.json"
CORRIDAS = RAIZ / "corridas"                     # cada corrida de entrenar.py: captura.txt, pesos.pt, labels.json, metricas.json
MAC = CORRIDAS / "mac"                           # la corrida de la Mac (paso 6): la única que se mide en esta máquina
MODELO = RAIZ / "modelo"                         # lo que viaja a la Jetson: model.onnx, labels.json, preprocesado.json, paridad.json, export.json
COMPARACION = RAIZ / "comparacion.json"          # lo que escribe pipeline/comparar.py (y comparacion.md)
TALLER = RAIZ / ".taller"
SCRIPTS_SH = [RAIZ / "laptop" / "entrenar.sh", RAIZ / "datos" / "bajar.sh"]
CAB_ESCALERA = "# escalera | entrenar.py v1"
CAB_ENTRENAMIENTO = "# entrenamiento | entrenar.py v1"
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
        return json.loads(p.read_text())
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


def dataset_dir(c: dict | None = None) -> Path:
    """Dónde deja datos/bajar.sh el dataset descomprimido: datos/GroceryStoreDataset-<commit>/."""
    c = c or caso()
    return DATOS / f"GroceryStoreDataset-{c['DATASET_COMMIT']}"
