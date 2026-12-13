"""Rutas y utilidades del kit. Lo usan pipeline/, mac/, verificar.py y romper.py, en tu Mac. No se toca.

(Los scripts de jetson/ y el código de la imagen no lo usan: corren en la Jetson y en el contenedor, con Python 3.6.)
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
LABORATORIO = MUESTRAS / "laboratorio"           # las capturas de muestra (Jetson y laptop: MUESTRA; Mac: REALES)
VARIANTES = MUESTRAS / "variantes"               # capturas que salen mal a propósito
DE_OTRAS = MUNDO / "de-otras"                    # copias byte a byte de la estación 5 (arranque.py) y la 6 (offline/), con SHA256SUMS
IMAGEN_DIR = RAIZ / "imagen"
OTA = IMAGEN_DIR / "ota"                         # ranuras.py, servicio_ota.py, sombra.py, falso.py (Python 3.6)
ENTRADA = RAIZ / "entrada"
ANTERIORES = ENTRADA / "anteriores"
ESTACION6 = ENTRADA / "estacion6"                # decision.json de la estación 6 (la imagen de abajo)
CRITERIO = ENTRADA / "criterio.json"             # el criterio para promover y regresar: se escribe ANTES de la sombra
CASO_ENV = RAIZ / "caso.env"
B7 = Path(os.environ.get("DOJO_B7", str(Path.home() / "dojo-b7")))
CAMPO = Path(os.environ.get("DOJO_CAMPO", str(B7 / "campo")))       # las fotos de la banda y sus etiquetas: FUERA del kit (nunca al repo)
PAQUETES = Path(os.environ.get("DOJO_PAQUETES", str(B7 / "paquete")))
LAZO = RAIZ / "lazo.json"                        # pipeline/lazo.py (y lazo.md)
PAQUETE = RAIZ / "paquete.json"                  # el gate y el paquete (pipeline/paquete.py)
DECISION = RAIZ / "decision.json"                # lo que se lleva la estación 8 (pipeline/ota.py, y ota.md)
TALLER = RAIZ / ".taller"
SCRIPTS_PY36 = sorted(OTA.glob("*.py"))          # + pipeline/criterio.py (viaja a la imagen)
SCRIPTS_SH = sorted((RAIZ / "jetson").glob("*.sh")) + sorted((RAIZ / "mac").glob("*.sh")) + sorted((RAIZ / "laptop").glob("*.sh"))
# Las capturas que lee la Mac (.txt), con la primera línea que deja cada script. Las mac-* y construir son REALES (en tu Mac);
# las de la Jetson y la de la laptop, MUESTRA hasta que corras la hoja de corrida.
CAPTURAS_MAC = {"construir": "# construir | construir.sh v1",
                "mac-ranuras": "# mac-ranuras | probar-ranuras.sh v1",
                "mac-rollback": "# mac-rollback | probar-rollback.sh v1",
                "mac-py36": "# mac-py36 | probar-py36.sh v1",
                "mac-reentreno": "# reentreno | reentrenar.py v1"}
CAPTURAS_JETSON = {"preparar": "# preparar | preparar.sh v1",
                   "jalar": "# jalar | jalar.sh v1",
                   "servicio": "# servicio | servicio.sh v1",
                   "adoptar": "# adoptar | ota.sh v1",
                   "instalar": "# instalar | ota.sh v1",
                   "construir-b": "# construir-b | construir.sh v1",
                   "sombra-iniciar": "# sombra-iniciar | ota.sh v1",
                   "evaluar": "# evaluar | ota.sh v1",
                   "promover": "# promover | ota.sh v1",
                   "vigilancia": "# vigilancia | vigilar.sh v1",
                   "historial": "# historial | ota.sh v1"}
CAPTURAS_LAPTOP = {"reentreno": "# reentreno | reentrenar.py v1"}
CAPTURAS = {**CAPTURAS_MAC, **CAPTURAS_JETSON, **CAPTURAS_LAPTOP}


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


def clases() -> list[str]:
    return [c.strip() for c in str(caso()["CLASES_GRUESAS"]).split(",") if c.strip()]


def sha256_de(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def leer_texto(p: Path) -> str:
    """Una captura: UTF-8 (con o sin BOM), saltos de Windows o de Linux → texto con \\n."""
    b = p.read_bytes()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in b[:4000]:
        raise ValueError(f"{p.name} está en UTF-16: conviértelo en tu Mac con iconv -f UTF-16 -t UTF-8")
    return b.decode("utf-8-sig").replace("\r\n", "\n")


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def secciones(texto: str) -> dict[str, list[str]]:
    """Una captura partida en sus «### nombre»: {nombre: [líneas no vacías]}. Si un nombre se repite, gana la última."""
    partes = re.split(r"^### (.+)$", texto, flags=re.M)
    return {n.strip(): [l for l in c.splitlines() if l.strip()] for n, c in zip(partes[1::2], partes[2::2])}


def kv(lineas: list[str]) -> dict[str, str]:
    """Las líneas «clave valor» de una sección → {clave: valor} (lo que no tiene espacio se ignora)."""
    return dict(l.strip().split(" ", 1) for l in lineas if " " in l.strip())


def json_de(lineas: list[str]) -> dict:
    """La primera línea que es un objeto JSON en una sección."""
    for l in lineas:
        l = l.strip()
        if l.startswith("{"):
            try:
                return json.loads(l)
            except json.JSONDecodeError:
                continue
    return {}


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
