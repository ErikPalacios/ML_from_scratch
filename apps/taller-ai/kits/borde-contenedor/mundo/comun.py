"""Rutas y utilidades del kit. Lo usan pipeline/, verificar.py y romper.py, en tu Mac. No se toca.

(Los scripts de jetson/ y la imagen no lo usan: corren en la Jetson y en el contenedor, con Python 3.6, y no ven esta carpeta.)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
MUESTRAS = MUNDO / "muestras"
LABORATORIO = MUESTRAS / "laboratorio"           # las capturas de muestra (las de la Jetson: MUESTRA; las de la Mac: REALES)
VARIANTES = MUESTRAS / "variantes"               # capturas que salen mal a propósito: una imagen amd64, un segundo arranque sin volumen…
CSV_JETPACK = MUNDO / "csv-jetpack461"           # los .csv de montaje de JetPack 4.6.1 (LEEME.md dice cuáles son reales)
DAEMON_FABRICA = MUNDO / "daemon-json-jetpack461.json"   # /etc/docker/daemon.json como lo deja nvidia-docker2 2.8.0
IMAGEN_DIR = RAIZ / "imagen"                     # el contexto de la imagen: Dockerfile, .dockerignore, arranque.py y las copias
ENTRADA = RAIZ / "entrada"
ANTERIORES = ENTRADA / "anteriores"              # capturas viejas: nunca se borran, se mueven aquí
ESTACION4 = ENTRADA / "estacion4"                # decision.json de la estación 4 (la memoria libre, el modo, el engine)
IMAGEN_JSON = ENTRADA / "imagen.json"            # lo que mac/inspeccionar.sh vio de tu imagen (REAL, de tu Mac)
CASO_ENV = RAIZ / "caso.env"
IMAGEN_REVISADA = RAIZ / "imagen-revisada.json"  # tu revisión de la imagen (pipeline/imagen.py) e imagen.md
ARRANQUES = RAIZ / "arranques.json"              # primer y segundo arranque, y sin runtime (pipeline/arranques.py) y arranques.md
CONTENEDOR = RAIZ / "contenedor.json"            # sobrecosto y límite de memoria (pipeline/contenedor.py) y contenedor.md
DECISION = RAIZ / "decision.json"                # lo que se llevan las estaciones 6 y 7 (pipeline/contenedor.py)
TALLER = RAIZ / ".taller"
SCRIPTS_PY36 = sorted((RAIZ / "jetson").glob("*.py")) + [IMAGEN_DIR / "arranque.py"]
SCRIPTS_SH = sorted((RAIZ / "jetson").glob("*.sh")) + sorted((RAIZ / "mac").glob("*.sh"))
ARRANQUES_N = ("arranque-1", "arranque-2", "arranque-sin-runtime")
# Las capturas que lee la Mac (.txt), con la primera línea que deja cada script. Las de la Mac son REALES; las de la Jetson,
# MUESTRA hasta que corras la hoja de corrida.
CAPTURAS_MAC = {"construir": "# construir | construir.sh v1",
                "mac-arranque": "# mac-arranque | inspeccionar.sh v1",
                "mac-runtime": "# mac-runtime | inspeccionar.sh v1",
                "respaldo": "# respaldo | respaldar-base.sh v1",
                "registro": "# registro | registro.sh v1",
                "viejo": "# viejo | viejo.sh v1"}
CAPTURAS_JETSON = {"preparar": "# preparar | preparar.sh v1",
                   "mandar": "# mandar | mandar.sh v1",
                   "jalar": "# jalar | jalar.sh v1",
                   **{n: f"# correr | correr.sh v1 | {n} |" for n in ARRANQUES_N},
                   "sobrecosto": "# sobrecosto | sobrecosto.sh v1"}
CAPTURAS = {**CAPTURAS_MAC, **CAPTURAS_JETSON}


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
    """Una captura: UTF-8 (con o sin BOM), saltos de Windows o de Linux → texto con \\n."""
    b = p.read_bytes()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in b[:4000]:
        raise ValueError(f"{p.name} está en UTF-16: conviértelo en tu Mac con iconv -f UTF-16 -t UTF-8")
    return b.decode("utf-8-sig").replace("\r\n", "\n")


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(p.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def secciones(texto: str) -> dict[str, list[str]]:
    """Una captura partida en sus «### nombre»: {nombre: [líneas no vacías]}. Si un nombre se repite, gana la última."""
    partes = re.split(r"^### (.+)$", texto, flags=re.M)
    return {n.strip(): [l for l in c.splitlines() if l.strip()] for n, c in zip(partes[1::2], partes[2::2])}


def kv(lineas: list[str]) -> dict[str, str]:
    """Las líneas «clave valor» de una sección → {clave: valor} (lo que no tiene espacio se ignora)."""
    return dict(l.strip().split(" ", 1) for l in lineas if " " in l.strip())


def es_muestra(texto: str) -> bool:
    return "MUESTRA" in texto.split("\n", 1)[0]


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
