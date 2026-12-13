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
LABORATORIO = MUESTRAS / "laboratorio"           # las 5 capturas de muestra, la decisión de la estación 2 y el guion (las de entrada/)
VARIANTES = MUESTRAS / "variantes"               # capturas que salen mal a propósito: sin drop, BGR, Argus colgado, otro engine…
IMX219 = MUNDO / "imx219.json"                   # los modos del sensor de la cámara
ENTRADA = RAIZ / "entrada"
ANTERIORES = ENTRADA / "anteriores"              # capturas viejas: nunca se borran, se mueven aquí (mac/traer.sh)
ESTACION2 = ENTRADA / "estacion2"                # decision.json de la estación 2 (el engine que se usa)
VIDEO = ENTRADA / "video"                        # guion.csv (y banda.mp4, que no viaja en el kit: lo hace mac/hacer-video.py)
CASO_ENV = RAIZ / "caso.env"
TIEMPOS = RAIZ / "tiempos.json"                  # cuánto se lleva cada parte, FPS, cola (pipeline/tiempos.py) y tiempos.md
VEREDICTOS = RAIZ / "veredictos.json"            # el veredicto de cada producto del video, cpu contra vic (pipeline/veredictos.py) y .md
PRESUPUESTO = RAIZ / "presupuesto.json"          # una fila por corrida contra la meta (pipeline/presupuesto.py) y presupuesto.md
DECISION = RAIZ / "decision.json"                # lo que se lleva la estación 4 «4 GB para todo» (pipeline/presupuesto.py)
TALLER = RAIZ / ".taller"
SCRIPTS_PY36 = sorted((RAIZ / "jetson").glob("*.py"))
SCRIPTS_SH = sorted((RAIZ / "jetson").glob("*.sh")) + sorted((RAIZ / "mac").glob("*.sh"))
CORRIDAS = ("camara-cpu", "camara-vic", "video-cpu", "video-vic")
# Las capturas de la Jetson que lee la Mac, con la primera línea que deja cada script.
CAPTURAS = {"probar-camara": "# probar-camara | probar-camara.sh v1",
            **{f"correr-{c}": "# correr | camara.py v1 | {} | {}".format(*c.split("-")) for c in CORRIDAS}}
COLUMNAS = ["i", "t", "producto", "orden", "espera_ms", "pre_ms", "inf_ms", "pos_ms", "total_ms", "top1", "p", "veredicto_cuadro", "veredicto_voto"]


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
