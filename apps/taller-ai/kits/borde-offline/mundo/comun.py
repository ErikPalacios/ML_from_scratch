"""Rutas y utilidades del kit. Lo usan pipeline/, verificar.py y romper.py, en tu Mac. No se toca.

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
LABORATORIO = MUESTRAS / "laboratorio"           # las capturas de muestra (las de la Jetson: MUESTRA; las de la Mac: REALES)
VARIANTES = MUESTRAS / "variantes"               # capturas que salen mal a propósito: la banda no volvió, el disco la tumbó…
IMAGEN_DIR = RAIZ / "imagen"                     # el contexto de la imagen: Dockerfile, .dockerignore y offline/
OFFLINE = IMAGEN_DIR / "offline"                 # evento.py, buffer.py, banda.py, enviador.py, servicio.py (Python 3.6)
ENTRADA = RAIZ / "entrada"
ANTERIORES = ENTRADA / "anteriores"              # capturas viejas: nunca se borran, se mueven aquí
ESTACION5 = ENTRADA / "estacion5"                # decision.json de la estación 5 (la imagen de abajo y su docker run)
CASO_ENV = RAIZ / "caso.env"
CUENTAS = RAIZ / "cuentas.json"                  # bytes y días: eventos contra video, fotos, buffer, microSD (pipeline/offline.py)
ENTREGA = RAIZ / "entrega.json"                  # el corte de red (pipeline/entrega.py) y entrega.md
CORTES = RAIZ / "cortes.json"                    # el corte de luz (pipeline/cortes.py) y cortes.md
DISCO = RAIZ / "disco.json"                      # el disco lleno (pipeline/disco.py) y disco.md
DECISION = RAIZ / "decision.json"                # lo que se llevan las estaciones 7 y 8 (pipeline/offline.py)
TALLER = RAIZ / ".taller"
SCRIPTS_PY36 = sorted(OFFLINE.glob("*.py")) + [RAIZ / "mac" / "receptor.py", RAIZ / "mac" / "pruebas_py36.py"]
SCRIPTS_SH = sorted((RAIZ / "jetson").glob("*.sh")) + sorted((RAIZ / "mac").glob("*.sh"))
# Las capturas que lee la Mac (.txt), con la primera línea que deja cada script. Las mac-* son REALES (mac/probar-py36.sh, con
# Python 3.6 en Docker en tu Mac); las de la Jetson, MUESTRA hasta que corras la hoja de corrida.
CAPTURAS_MAC = {"construir": "# construir | construir.sh v1",
                "mac-py36": "# mac-py36 | probar-py36.sh v1",
                "mac-arranque": "# mac-arranque | probar-py36.sh v1",
                "mac-servicio": "# servicio | servicio.sh v1",
                "mac-red": "# sin-red | sin-red.sh v1",
                "mac-kill": "# mac-kill | probar-py36.sh v1",
                "mac-corte": "# despues-del-corte | despues-del-corte.sh v1",
                "mac-disco": "# disco-lleno | disco-lleno.sh v1",
                "mac-seguridad": "# mac-seguridad | probar-py36.sh v1"}
CAPTURAS_JETSON = {"preparar": "# preparar | preparar.sh v1",
                   "jalar": "# jalar | jalar.sh v1",
                   "servicio": "# servicio | servicio.sh v1",
                   "sin-red": "# sin-red | sin-red.sh v1",
                   "antes-del-corte": "# antes-del-corte | despues-del-corte.sh v1",
                   "despues-del-corte": "# despues-del-corte | despues-del-corte.sh v1",
                   "disco-lleno": "# disco-lleno | disco-lleno.sh v1"}
CAPTURAS = {**CAPTURAS_MAC, **CAPTURAS_JETSON}
RESUMENES = {"mac-resumen": "REAL, de tu Mac", "resumen": "de tu receptor, después de la hoja de corrida"}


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


def json_de(lineas: list[str]) -> dict:
    """La primera línea que es un objeto JSON en una sección (las que dejan servicio.py revisar y resumen)."""
    for l in lineas:
        l = l.strip()
        if l.startswith("{"):
            try:
                return json.loads(l)
            except json.JSONDecodeError:
                continue
    return {}


def csv_lineas(lineas: list[str]) -> list[dict]:
    """La sección «### linea» de sin-red y disco-lleno: la cabecera t,… y sus filas (los «# …» son marcas, se saltan)."""
    cab, out = None, []
    for l in lineas:
        if l.startswith("#"):
            continue
        if l.startswith("t,"):
            cab = l.split(",")
            continue
        if cab:
            v = l.split(",")
            if len(v) >= len(cab) - 1:
                out.append(dict(zip(cab, v + [""] * (len(cab) - len(v)))))
    return out


def marcas(lineas: list[str]) -> dict[str, str]:
    """Las marcas «# corte <hora>», «# reconexion <hora>» dentro de «### linea»."""
    return dict(l[2:].split(" ", 1) for l in lineas if l.startswith("# ") and " " in l[2:])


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
