"""Lo que comparten los scripts del mundo: rutas, el «hoy» del mundo, leer servidor.env y revisar los modelos.

El mundo es un marketplace en miniatura el 1 de diciembre de 2026: 12 clientes, 60 pedidos, sus envíos y 40 artículos
del centro de ayuda (mundo/datos/). Lo opera el agente de soporte con 8 tools (mundo/tools.py). No es parte de tu
código: es el «sistema de la empresa» contra el que corre tu agente.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
DATOS = MUNDO / "datos"
GUIONES = MUNDO / "guiones"
TAREAS = MUNDO / "tareas"
MODELO = RAIZ / "modelo"
CATALOGO = MUNDO / "modelos.json"
TALLER = RAIZ / ".taller"          # logs y pids de los servidores
RESULTADOS = RAIZ / "resultados"   # lo que mide medir.py: un JSON por etiqueta (sí se versiona)
ENV = RAIZ / "servidor.env"

# El «hoy» del mundo. Las fechas de los datos están escritas relativas a él («entregado hace 5 días») y la tienda las
# fija al cargar. Su reloj (Tienda.reloj) arranca en este día y se puede mover para probar plazos: con el reloj 30
# días adelante, un pedido entregado hace 5 días ya no admite reembolso.
HOY = date(2026, 12, 1)

# Tipo de cambio fijo del mundo: la política habla en dólares (≤ US$50 sin persona) y la tienda cobra en pesos
MXN_POR_USD = 18.18

# Puertos: el modelo real (llama-server) y el modelo de guion
PUERTO_LLM = 9941
PUERTO_GUION = 9942


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except FileNotFoundError:
        return defecto


def escribir_json(p: Path, d) -> None:
    """Escribe a un temporal y lo renombra: si el proceso muere a la mitad, el archivo viejo sigue entero."""
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
    os.replace(tmp, p)


def leer_env(p: Path = ENV) -> dict[str, str]:
    """servidor.env: líneas CLAVE=valor (el mismo archivo lo lee servir.sh con `source`)."""
    out: dict[str, str] = {}
    if not p.exists():
        return out
    for linea in p.read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def sha256_archivo(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def catalogo() -> dict:
    return json.loads(CATALOGO.read_text())


def archivo_modelo(clave: str) -> Path:
    """La ruta del GGUF de un tamaño del catálogo («4b» → modelo/4b/Qwen3-4B-Q4_K_M.gguf)."""
    m = catalogo()[clave]
    return MODELO / clave / next(iter(m["archivos"]))


def modelo_listo(clave: str) -> bool:
    """¿Está el archivo con el tamaño y el sha256 del catálogo? El sha256 se guarda junto al archivo (.sha256, con su
    tamaño y fecha) para no recalcular 2.5 GB cada vez."""
    for nombre, a in catalogo()[clave]["archivos"].items():
        p = MODELO / clave / nombre
        if not p.exists() or p.stat().st_size != a["bytes"]:
            return False
        marca = p.with_name(nombre + ".sha256")
        firma = f"{p.stat().st_size} {p.stat().st_mtime_ns}"
        guardado = marca.read_text().split("\n") if marca.exists() else []
        if guardado[:1] != [firma]:
            guardado = [firma, sha256_archivo(p)]
            marca.write_text("\n".join(guardado))
        if guardado[1] != a["sha256"]:
            return False
    return True
