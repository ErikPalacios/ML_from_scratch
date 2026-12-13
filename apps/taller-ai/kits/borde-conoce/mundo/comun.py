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
CATALOGO = MUNDO / "catalogo.json"             # L4T → JetPack, con sus versiones y fuentes
ENTRADA = RAIZ / "entrada"
ANTERIORES = ENTRADA / "anteriores"            # capturas viejas: nunca se borran, se mueven aquí
A_MANO = ENTRADA / "a-mano.json"               # lo que se lee mirando el JetBot: kit, etiqueta, cámara, fuente (lo llenas tú)
ANTES = ENTRADA / "antes-crudo.txt"            # leer-jetson.py con el escritorio todavía puesto (paso 6)
JETSON_CRUDO = ENTRADA / "jetson-crudo.txt"    # leer-jetson.py ya sin escritorio (paso 6)
CARGA_CRUDO = ENTRADA / "carga-crudo.txt"      # carga.py: tegrastats y el voltaje durante 5 min de carga (paso 7)
MAC_SSH = ENTRADA / "mac-ssh.txt"              # mac/probar-ssh.sh, desde tu Mac (paso 5)
CASO_ENV = RAIZ / "caso.env"
JETSON = RAIZ / "jetson.json"                  # la ficha (pipeline/ficha.py, paso 6) y jetson.md
CARGA = RAIZ / "carga.json"                    # la carga (pipeline/tegra.py, paso 7) y carga.md
REVISION = RAIZ / "revision.json"              # la auditoría (pipeline/revisar.py, paso 8) y revision.md
TALLER = RAIZ / ".taller"
SCRIPTS_PY36 = [RAIZ / "jetson" / n for n in ("leer-jetson.py", "carga.py")]
SCRIPTS_SH = [RAIZ / "jetson" / "usuario.sh"] + [RAIZ / "mac" / n for n in ("grabar-sd.sh", "consola-serie.sh", "probar-ssh.sh")]
SSHD_CONF = RAIZ / "jetson" / "sshd-dojo.conf"
CABECERAS = {"jetson": "# jetson-crudo | leer-jetson.py v1", "carga": "# carga-crudo | carga.py v1", "mac": "# mac-ssh | probar-ssh.sh v1"}
MB = 2**20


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


def catalogo() -> dict:
    return json.loads(CATALOGO.read_text())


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
