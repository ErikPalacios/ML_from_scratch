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
LABORATORIO = MUESTRAS / "laboratorio"           # las capturas de muestra, la predicción y la decisión de la estación 3 (las de entrada/)
VARIANTES = MUESTRAS / "variantes"               # capturas que salen mal a propósito: con MemFree, con escritorio, sin flush…
ENTRADA = RAIZ / "entrada"
ANTERIORES = ENTRADA / "anteriores"              # capturas viejas: nunca se borran, se mueven aquí (mac/traer.sh)
ESTACION3 = ENTRADA / "estacion3"                # decision.json de la estación 3 (el engine y el --pre de la cámara)
PREDICCION = ENTRADA / "prediccion.json"         # tu predicción del presupuesto, ANTES de medir
CASO_ENV = RAIZ / "caso.env"
PRESUPUESTO = RAIZ / "presupuesto.json"          # predicción contra escalones, lo que queda, ¿cabe un segundo engine? (pipeline/presupuesto.py) y .md
SWAP = RAIZ / "swap.json"                        # las 3 pruebas de presión y el swap que conviene (pipeline/swap.py) y swap.md
ENERGIA = RAIZ / "energia.json"                  # las 5 corridas de 10 min y la elegida (pipeline/energia.py) y energia.md
DECISION = RAIZ / "decision.json"                # lo que se llevan las estaciones 5 y 7 (pipeline/energia.py)
TALLER = RAIZ / ".taller"
SCRIPTS_PY36 = sorted((RAIZ / "jetson").glob("*.py"))
SCRIPTS_SH = sorted((RAIZ / "jetson").glob("*.sh")) + sorted((RAIZ / "mac").glob("*.sh"))
PRESIONES = ("zram", "archivo", "sin-swap")
CORRIDAS = ("m0-ven", "m0-sin", "m1-ven", "m1-sin", "m0-ven-clocks")
# Las capturas de la Jetson que lee la Mac (.txt), con la primera línea que deja cada script.
CAPTURAS = {"preparar": "# preparar | preparar.sh v1",
            "escalones": "# escalones | escalones.py v1",
            **{f"presion-{p}": f"# presion | presion.py v1 | config {p} |" for p in PRESIONES},
            "swap-ver": "# swap-ver | swap.sh v1",
            **{f"sostenido-{c}": f"# sostenido | sostenido.sh v1 | {c} |" for c in CORRIDAS}}
# Los CSV de registrar.py (el de la prueba del registrador y el de cada corrida sostenida), con su primera línea.
CSVS = {"registrar-prueba": "# registrar.py v1 | etiqueta prueba |",
        **{f"sostenido-{c}": f"# registrar.py v1 | etiqueta sostenido-{c} |" for c in CORRIDAS}}
CRUDO_PRUEBA = "registrar-prueba.tegrastats.txt"   # las líneas crudas de tegrastats de la prueba (las que parsea tu registro.py)


def captura(nombre: str, carpeta: Path = ENTRADA) -> Path:
    return carpeta / f"{nombre}.txt"


def csv(nombre: str, carpeta: Path = ENTRADA) -> Path:
    return carpeta / f"{nombre}.csv"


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
