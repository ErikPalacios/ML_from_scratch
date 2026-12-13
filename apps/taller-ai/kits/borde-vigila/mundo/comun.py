"""Rutas y utilidades del kit. Lo usan pipeline/, mac/, verificar.py y romper.py, en tu Mac. No se toca.

(El código de la imagen y los scripts de jetson/ no lo usan: corren en la Jetson, con Python 3.6.)

Los datos con los que trabaja tu pipeline/ (DATOS):
  - por omisión, la corrida de MUESTRA que trae el kit (mundo/muestras/corrida/: 6 horas de una banda inventada con la forma
    exacta de lo que guarda el receptor; ver su LEEME.md);
  - con DOJO_RECIBIDO=~/dojo-b6/recibido/recibido.db, lo que de verdad recibió tu Mac (la base del receptor, con la tabla
    metricas de esta estación). Solo se lee.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sqlite3
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
MUESTRAS = MUNDO / "muestras"
CORRIDA = MUESTRAS / "corrida"                   # la corrida de MUESTRA (metricas.jsonl y eventos.csv)
LABORATORIO = MUESTRAS / "laboratorio"           # las capturas de muestra (Jetson: MUESTRA; Mac: REALES)
VARIANTES = MUESTRAS / "variantes"               # capturas y corridas que salen mal a propósito
DE_OTRAS = MUNDO / "de-otras"                    # copias byte a byte de las estaciones 6 y 7 (y la cámara), con SHA256SUMS
IMAGEN_DIR = RAIZ / "imagen"
VIGILA = IMAGEN_DIR / "vigila"                   # el código de la Jetson (Python 3.6)
VIGILANCIA = RAIZ / "mac" / "vigilancia"         # Prometheus, Alertmanager y Grafana (compose)
PIPELINE = RAIZ / "pipeline"
REGLAS = PIPELINE / "reglas.yml"                 # tus reglas de alerta (paso 7) y sus pruebas
PRUEBAS = PIPELINE / "pruebas.yml"
ENTRADA = RAIZ / "entrada"
ESTACION7 = ENTRADA / "estacion7"                # decision.json de la estación 7 (la imagen de abajo)
CASO_ENV = RAIZ / "caso.env"
B8 = Path(os.environ.get("DOJO_B8", str(Path.home() / "dojo-b8")))
REF_A4 = MUNDO / "referencia-a4.json"            # la referencia del entrenamiento que trae el kit (REAL en la Mac, con la estación 4)
SALIDAS = Path(os.environ.get("DOJO_SALIDAS") or RAIZ)   # dónde dejan sus .json los pasos (las pruebas lo cambian)
HORA = SALIDAS / "hora.json"
REGISTRO = SALIDAS / "registro.json"
REFERENCIA = SALIDAS / "referencia.json"
DRIFT = SALIDAS / "drift.json"
HUECOS = SALIDAS / "huecos.json"
DECISION = SALIDAS / "decision.json"
TALLER = RAIZ / ".taller"
SCRIPTS_PY36 = sorted(VIGILA.glob("*.py"))
SCRIPTS_SH = sorted((RAIZ / "jetson").glob("*.sh")) + sorted((RAIZ / "mac").glob("*.sh"))
# Las capturas que lee la Mac (.txt) con la primera línea que deja cada script. mac-* y construir: REALES (en tu Mac);
# las de la Jetson: MUESTRA hasta que corras la hoja de corrida.
CAPTURAS_MAC = {"construir": "# construir | construir.sh v1",
                "mac-py36": "# mac-py36 | probar-py36.sh v1",
                "mac-vigila": "# mac-vigila | probar-vigila.sh v1",
                "mac-reglas": "# mac-reglas | vigilancia.sh v1"}
CAPTURAS_JETSON = {"preparar": "# preparar | preparar.sh v1",
                   "jalar": "# jalar | jalar.sh v1",
                   "servicio": "# servicio | servicio.sh v1",
                   "vigia-una-vez": "# vigia-una-vez | vigia-una-vez.sh v1",
                   "estado": "# estado | estado.sh v1",
                   "sin-red": "# sin-red | sin-red.sh v1",
                   "cambiar-luz": "# cambiar-luz | cambiar-luz.sh v1"}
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
    """caso.env con sus números ya convertidos (enteros donde lo son); lo demás queda como texto. Una variable de entorno
    DOJO_VIGIA_<CLAVE> le gana al archivo (como en la Jetson: gancho.num): así las pruebas aceleran los relojes."""
    out = {}
    for k, v in leer_env().items():
        v = os.environ.get("DOJO_VIGIA_" + k, v)
        try:
            n = float(v)
            out[k] = int(n) if n.is_integer() and "." not in v else n
        except ValueError:
            out[k] = v
    return out


def bordes(clave: str) -> list[float]:
    """Los bordes fijos de un histograma (BRILLO_BORDES, NITIDEZ_BORDES, CONF_BORDES)."""
    return [float(x) for x in str(caso()[clave]).split(",") if x.strip()]


def clases() -> list[str]:
    return [c.strip() for c in str(caso()["CLASES_GRUESAS"]).split(",") if c.strip()]


def duracion_s(texto: str) -> float:
    """«7d», «36h», «90m», «45s» (las de Prometheus que usa el kit) → segundos."""
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([smhdw])\s*", str(texto))
    if not m:
        raise ValueError(f"duración «{texto}»: usa 45s, 90m, 36h, 7d o 2w")
    return float(m.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}[m.group(2)]


def epoch(iso: str) -> float:
    """Una hora ISO 8601 con zona (la de la Jetson: 2026-12-15T09:00:00.000-06:00) → segundos desde 1970."""
    return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()


def iso(t: float) -> str:
    """Segundos desde 1970 → ISO 8601 con la zona de tu Mac (al segundo)."""
    return datetime.fromtimestamp(t).astimezone().isoformat(timespec="seconds")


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


# ---------------------------------------------------------------- los datos (la muestra o la base del receptor)
EVENTO_CAMPOS = ("recibido", "banda", "arranque", "seq", "hora", "hora_mono", "veredicto", "top1", "confianza", "modelo")


def datos_por_omision() -> Path:
    return Path(os.path.expanduser(os.environ["DOJO_RECIBIDO"])) if os.environ.get("DOJO_RECIBIDO") else CORRIDA


def cargar(datos: Path | str | None = None) -> tuple[list[dict], list[dict]]:
    """→ (metricas, eventos), cada lista ordenada por la hora de LLEGADA («recibido», el reloj de tu Mac).
    metricas: el registro de la Jetson tal cual (metricas.py) más «recibido».
    eventos: solo los campos de EVENTO_CAMPOS (lo que la vigilancia usa de cada producto).
    datos: una carpeta de muestra (metricas.jsonl + eventos.csv) o un recibido.db (se abre de solo lectura)."""
    p = Path(datos) if datos is not None else datos_por_omision()
    if p.is_dir():
        met = []
        for linea in (p / "metricas.jsonl").read_text().splitlines():
            if linea.strip():
                d = json.loads(linea)
                met.append(dict(d["registro"], recibido=float(d["recibido"])))
        evs = []
        with open(p / "eventos.csv", newline="") as f:
            for r in csv.DictReader(f):
                evs.append({"recibido": float(r["recibido"]), "banda": r["banda"], "arranque": r["arranque"], "seq": int(r["seq"]),
                            "hora": r["hora"], "hora_mono": float(r["hora_mono"]), "veredicto": r["veredicto"], "top1": r["top1"],
                            "confianza": float(r["confianza"]), "modelo": r["modelo"]})
    else:
        db = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            tiene = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            met = [dict(json.loads(j), recibido=r) for j, r in db.execute("SELECT json, recibido FROM metricas")] if "metricas" in tiene else []
            evs = []
            for j, r in db.execute("SELECT json, recibido FROM eventos"):
                e = json.loads(j)
                evs.append({k: e.get(k) for k in EVENTO_CAMPOS if k != "recibido"} | {"recibido": r})
        finally:
            db.close()
    met.sort(key=lambda m: (m["recibido"], m["arranque"], m["seq"]))
    evs.sort(key=lambda e: (e["recibido"], e["arranque"], e["seq"]))
    return met, evs


def huella_datos(datos: Path | str | None = None) -> str:
    """El sha256 de lo que se analizó (los archivos de la muestra o la base), para saber de qué datos sale cada .json."""
    p = Path(datos) if datos is not None else datos_por_omision()
    h = hashlib.sha256()
    for f in ([p / "metricas.jsonl", p / "eventos.csv"] if p.is_dir() else [p]):
        h.update(sha256_de(f).encode())
    return h.hexdigest()
