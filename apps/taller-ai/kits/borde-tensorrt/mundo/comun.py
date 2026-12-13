"""Rutas y utilidades del kit. Lo usan pipeline/, verificar.py y romper.py, en tu Mac. No se toca.

(Los scripts de jetson/ no lo usan: corren en la Jetson, con Python 3.6, y no ven esta carpeta.)
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
MUESTRAS = MUNDO / "muestras"
LABORATORIO = MUESTRAS / "laboratorio"           # las 10 capturas de muestra (las mismas que trae entrada/)
VARIANTES = MUESTRAS / "variantes"               # capturas que salen mal a propósito: opset 18, sin memoria, 5W, BGR, corta
CONTRATO_MUESTRA = MUESTRAS / "contrato"         # el contrato de muestra de la estación 4 (el que trae entrada/contrato/)
ENTRADA = RAIZ / "entrada"
ANTERIORES = ENTRADA / "anteriores"              # capturas viejas: nunca se borran, se mueven aquí (mac/traer.sh)
CONTRATO = ENTRADA / "contrato"                  # copia del contrato de la estación 4 (mac/llevar.sh): labels, paridad, export…
CASO_ENV = RAIZ / "caso.env"
MOTORES = RAIZ / "motores.json"                  # capacidades, construcciones y mediciones (pipeline/motores.py) y motores.md
EXACTITUD = RAIZ / "exactitud.json"              # exactitud, paridad y tiempos por precisión (pipeline/exactitud.py) y .md
TABLA = RAIZ / "tabla.json"                      # la tabla exactitud contra latencia (pipeline/tabla.py) y tabla.md
DECISION = RAIZ / "decision.json"                # el engine que se lleva la estación 3 (pipeline/tabla.py)
TALLER = RAIZ / ".taller"
SCRIPTS_PY36 = sorted((RAIZ / "jetson").glob("*.py"))
SCRIPTS_SH = sorted((RAIZ / "jetson").glob("*.sh")) + sorted((RAIZ / "mac").glob("*.sh"))
PRECISIONES = ("fp32", "fp16", "int8")
# Las capturas de la Jetson que lee la Mac, con la primera línea que deja cada script.
CAPTURAS = {"capacidades": "# capacidades | capacidades.py v1", "preparar": "# preparar | preparar.sh v1",
            **{f"construir-{p}": f"# construir | construir.sh v1 | {p}" for p in PRECISIONES},
            **{f"medir-{p}": f"# medir | medir.sh v1 | {p}" for p in PRECISIONES},
            **{f"evaluar-{p}": f"# evaluar | evaluar.py v1 | {p}" for p in ("fp32", "fp16")}}
CONTRATO_ARCHIVOS = ("labels.json", "preprocesado.json", "paridad.json", "export.json", "indice.csv", "tensores-paridad.json")
MB = 2**20


def captura(nombre: str, carpeta: Path = ENTRADA) -> Path:
    return carpeta / f"{nombre}.txt"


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
    """caso.env con sus números ya convertidos (enteros donde lo son); lo demás queda como texto."""
    out = {}
    for k, v in leer_env().items():
        try:
            n = float(v)
            out[k] = int(n) if n.is_integer() and "." not in v else n
        except ValueError:
            out[k] = v
    return out


def sha256_de(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def leer_texto(p: Path) -> str:
    """Una captura de la Jetson: UTF-8 (con o sin BOM), saltos de Windows o de Linux → texto con \\n."""
    b = p.read_bytes()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in b[:4000]:
        raise ValueError(f"{p.name} está en UTF-16: conviértelo en tu Mac con iconv -f UTF-16 -t UTF-8")
    return b.decode("utf-8-sig").replace("\r\n", "\n")


def lista(valor: str) -> list[str]:
    """«fp32,fp16» → ["fp32", "fp16"] (las listas de caso.env)."""
    return [x.strip() for x in str(valor).split(",") if x.strip()]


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
