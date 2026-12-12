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
ANTERIORES = ENTRADA / "anteriores"            # capturas viejas: nunca se borran, se mueven aquí
FICHA = ENTRADA / "equipo.json"                # la ficha de la estación 1 (equipo.json), copiada aquí
ENTORNO_CRUDO = ENTRADA / "entorno-crudo.txt"  # lo que dejó wsl/revisar-entorno.sh en la laptop
CALOR_CRUDO = ENTRADA / "calor-crudo.txt"      # lo que dejó wsl/carga.sh: 5 min de carga con nvidia-smi
MAC_SSH = ENTRADA / "mac-ssh.txt"              # lo que dejó mac/probar-ssh.sh, en tu Mac
CASO_ENV = RAIZ / "caso.env"
RECETA = RAIZ / "receta"                       # lo que escribe pipeline/receta.py: RECETA.md, wslconfig y receta.json
ENTORNO = RAIZ / "entorno.json"                # lo que escribe pipeline/revisar.py (y entorno.md)
CALOR = RAIZ / "calor.json"                    # lo que escribe pipeline/calor.py (y calor.md)
TALLER = RAIZ / ".taller"
SCRIPTS_SH = [RAIZ / "wsl" / n for n in ("sshd.sh", "instalar.sh", "revisar-entorno.sh", "carga.sh")] + [RAIZ / "mac" / "probar-ssh.sh"]
SCRIPTS_PS1 = [RAIZ / "windows" / n for n in ("preparar-windows.ps1", "reenvio.ps1")]
SSHD_CONF = RAIZ / "wsl" / "sshd-dojo.conf"
CABECERAS = {"entorno": "# entorno-crudo | revisar-entorno.sh v1", "calor": "# calor-crudo | carga.sh v1", "mac": "# mac-ssh | probar-ssh.sh v1"}
GIB = 2**30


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
    """Una captura de la laptop: UTF-8 (con o sin BOM), saltos de Windows o de Linux → texto con \\n."""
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
