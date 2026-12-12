"""Rutas y utilidades del kit. Lo usan pipeline/, verificar.py y romper.py. No se toca."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
MUESTRAS = MUNDO / "muestras"
CATALOGO = MUNDO / "catalogo.json"
ENTRADA = RAIZ / "entrada"
CRUDO = ENTRADA / "equipo-crudo.txt"          # lo que dejó leer-equipo.ps1 en la laptop, copiado a la Mac
ANTERIORES = ENTRADA / "anteriores"           # capturas viejas: nunca se borran, se mueven aquí
CASO_ENV = RAIZ / "caso.env"
ESQUEMA = RAIZ / "equipo.schema.json"         # el contrato de la ficha (lo escribes tú, paso 3)
EQUIPO = RAIZ / "equipo.json"                 # la ficha de tu equipo (sale de pipeline/ficha.py, paso 4)
PREDICCION = RAIZ / "prediccion.json"         # qué cabe y qué falta (sale de pipeline/predecir.py, pasos 5 y 6)
PREDICCION_MD = RAIZ / "prediccion.md"        # lo mismo, para leerlo en el celular
TALLER = RAIZ / ".taller"
SCRIPT_PS1 = RAIZ / "windows" / "leer-equipo.ps1"
CABECERA = "# equipo-crudo | leer-equipo.ps1 v1"   # la primera línea de toda captura buena (solo ASCII: ver windows/leer-equipo.ps1)
GIB = 2**30
GB = 10**9


def leer_env(p: Path = CASO_ENV) -> dict[str, str]:
    """Un .env sencillo: CLAVE=valor, con # de comentario (también al final de la línea)."""
    out = {}
    for linea in p.read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def caso() -> dict[str, float]:
    """caso.env con sus números ya convertidos (enteros donde lo son)."""
    out = {}
    for k, v in leer_env().items():
        n = float(v)
        out[k] = int(n) if n.is_integer() and "." not in v else n
    return out


def catalogo() -> dict:
    return json.loads(CATALOGO.read_text())


def sha256_de(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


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
