"""Rutas y utilidades del kit. Lo usan pipeline/, verificar.py, romper.py y mundo/. No se toca."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
MUESTRAS = MUNDO / "muestras"
PREGUNTAS = MUNDO / "preguntas.json"             # las 48 preguntas del aula de la estación 6, tal cual (mismo sha256)
ENTRADA = RAIZ / "entrada"                       # lo que viene de la laptop y lo que midió tu Mac contra ella
ANTERIORES = ENTRADA / "anteriores"              # lo viejo: nunca se borra, se mueve aquí
INFORME_A6 = ENTRADA / "informe-a6.json"         # el informe.json de la estación 6 (qué motor y a cuántas personas)
ESTABLE_A7 = ENTRADA / "estable-a7.json"         # el estable.json de la estación 7 (la configuración que aguanta la clase)
RED_WINDOWS = ENTRADA / "red-windows.txt"        # lo que dejó windows/red.ps1 leer: la red de Windows, el firewall, el .wslconfig
RED_WSL = ENTRADA / "red-wsl.txt"                # lo que dejó laptop/casa.sh estado: quién escucha en WSL y los contenedores
SONDA = ENTRADA / "sonda.json"                   # lo que vio tu Mac al tocar cada puerta de la laptop (mundo/sonda.py)
CARGA = ENTRADA / "carga.json"                   # la carga del aula desde tu Mac: directo por el túnel y por la red (mundo/aula.py)
APAGON = ENTRADA / "apagon"                      # el simulacro del corte de luz: mac.txt (tu Mac) y laptop.txt (la laptop)
CASO_ENV = RAIZ / "caso.env"
CRITERIO_MD = RAIZ / "CRITERIO.md"
CASA = RAIZ / "casa"                             # lo que se instala en la laptop: compose.yaml, gateway.yaml y el casa.env de plan.py
CASA_ENV = CASA / "casa.env"                     # lo que escribe pipeline/plan.py
# En tu Mac: las llaves que SÍ salen de la laptop (aula, métricas, Prometheus). DOJO_SECRETOS la cambia (solo mac/ensayo.sh lo usa,
# para que el ensayo no mezcle sus llaves con las de la laptop).
SECRETOS = Path(os.environ.get("DOJO_SECRETOS") or RAIZ / "secretos")
CORRIDAS = RAIZ / "corridas"                     # lo que se mide en tu Mac (mac/ensayo.sh): corridas/mac-ensayo/
PLAN = RAIZ / "plan.json"                        # lo que escribe pipeline/plan.py (y plan.md)
PUERTAS = RAIZ / "puertas.json"                  # lo que escribe pipeline/puertas.py (y puertas.md)
ARRANQUE = RAIZ / "arranque.json"                # lo que escribe pipeline/arranque.py (y arranque.md)
INFORME = RAIZ / "informe.json"                  # lo que escribe pipeline/informe.py (y informe.md)
TALLER = RAIZ / ".taller"
SCRIPTS_SH = [RAIZ / "laptop" / "casa.sh", RAIZ / "laptop" / "al-arrancar.sh", RAIZ / "laptop" / "bajar.sh",
              RAIZ / "mac" / "traer.sh", RAIZ / "mac" / "carga.sh", RAIZ / "mac" / "apagon.sh", RAIZ / "mac" / "ensayo.sh"]
SCRIPTS_PS1 = [RAIZ / "windows" / "red.ps1", RAIZ / "windows" / "arranque.ps1", RAIZ / "windows" / "al-iniciar.ps1"]
CAB_RED_WINDOWS = "# red | red.ps1 v1"           # la primera línea de entrada/red-windows.txt
CAB_RED_WSL = "# estado | casa.sh v1"            # la primera línea de entrada/red-wsl.txt
CAB_MAC = "# apagon-mac | apagon.sh v1"          # la primera línea de entrada/apagon/mac.txt
CAB_LAPTOP = "# arranque | al-arrancar.sh v1"    # la primera línea de entrada/apagon/laptop.txt
# Las llaves de caso.env que forman el criterio. Su huella queda en carga.json y en el apagón: si cambia después de medir, se nota.
LLAVES_CRITERIO = ["PUERTAS", "TTFT_P95_MS", "SOBRECOSTO_MS", "ERRORES_MAX", "ARRANQUE_MAX_MIN", "ARRANQUE_MINIMO"]
SHA_PREGUNTAS = "b56286fe0228db1cb468f7daee4ee081afb6117abf65ae259325200fe1bb731a"  # el mismo banco de la estación 6
# Los niveles del arranque después de un corte de luz, de mejor a peor (CRITERIO.md los explica).
NIVELES_ARRANQUE = ["sola", "con-boton", "a-mano"]


def leer_env(p: Path = CASO_ENV) -> dict[str, str]:
    """Un .env sencillo: CLAVE=valor, con # de comentario (también al final de la línea)."""
    out = {}
    for linea in Path(p).read_text().splitlines():
        linea = linea.split("#", 1)[0].strip()
        if "=" in linea:
            k, v = linea.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def _numero(v: str):
    try:
        n = float(v)
    except ValueError:
        return v
    return int(n) if n.is_integer() and "." not in v and "e" not in v.lower() else n


def caso() -> dict:
    """caso.env con sus valores convertidos: números donde lo son; «a,b,c» como lista."""
    out = {}
    for k, v in leer_env().items():
        out[k] = [_numero(x.strip()) for x in v.split(",") if x.strip()] if "," in v else _numero(v)
    return out


def ctx_slot(lugares: int, c: dict | None = None) -> int:
    """El contexto por lugar de llama.cpp, el de la estación 6: con SEQS_SEGURO lugares o menos, CTX_SLOT_SEGURO (llama-2: 4,096);
    con más, CTX_SLOT_APUESTA (llama-8 y llama-4: 2,048). Así llama-2 sirve aquí con el mismo contexto que se midió en la 6."""
    c = c or caso()
    return int(c["CTX_SLOT_SEGURO"]) if int(lugares) <= int(c["SEQS_SEGURO"]) else int(c["CTX_SLOT_APUESTA"])


def mapa_puertas(c: dict | None = None) -> dict[int, str]:
    """PUERTAS=2222:red,4000:red,… → {2222: "red", 4000: "red", …}: lo que cada puerto DEBE alcanzar."""
    c = c or caso()
    v = c["PUERTAS"] if isinstance(c["PUERTAS"], list) else [c["PUERTAS"]]
    return {int(str(x).split(":")[0]): str(x).split(":")[1] for x in v}


def criterio(c: dict | None = None) -> dict:
    c = c or caso()
    return {k: c[k] for k in LLAVES_CRITERIO}


def huella_criterio(c: dict | None = None) -> str:
    """sha256 de las llaves del criterio y sus valores, ordenados. Va en carga.json y en el apagón al medir."""
    return hashlib.sha256(json.dumps(criterio(c), sort_keys=True).encode()).hexdigest()


def sha256_de(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def leer_texto(p: Path) -> str:
    """Un archivo de la laptop: UTF-8 (con o sin BOM), saltos de Windows o de Linux → texto con \\n."""
    b = Path(p).read_bytes()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in b[:4000]:
        raise ValueError(f"{Path(p).name} está en UTF-16: conviértelo en tu Mac con iconv -f UTF-16 -t UTF-8")
    return b.decode("utf-8-sig").replace("\r\n", "\n")


def secciones(texto: str) -> dict[str, list[str]]:
    """Un archivo en secciones «### nombre». Lo de antes de la primera va en «cabecera»; «### fin» cierra; sin líneas vacías."""
    out: dict[str, list[str]] = {"cabecera": []}
    actual = "cabecera"
    for linea in texto.splitlines():
        if linea.startswith("### "):
            actual = linea[4:].strip()
            if actual == "fin":
                out["fin"] = []
                break
            out[actual] = []
        elif linea.strip():
            out[actual].append(linea)
    return out


def csv_filas(lineas: list[str]) -> list[dict[str, str]]:
    """Unas líneas CSV con encabezado (lo que escribe ConvertTo-Csv de PowerShell, con o sin comillas) → una lista de dicts."""
    import csv

    return [{k.strip(): (v or "").strip() for k, v in f.items()} for f in csv.DictReader(lineas)]


def percentil(xs: list[float], p: float):
    """El percentil p (0–100) con interpolación lineal (el de numpy por omisión). Vacío → None."""
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    k = (len(xs) - 1) * p / 100
    a, b = math.floor(k), math.ceil(k)
    return round(xs[a] + (xs[b] - xs[a]) * (k - a), 1)


def leer_json(p: Path, defecto=None):
    try:
        return json.loads(Path(p).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def escribir_json(p: Path, datos) -> None:
    """De un jalón (archivo temporal y os.replace): nunca queda un JSON a medias."""
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, p)


def escribir_texto(p: Path, texto: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(texto)
    os.replace(tmp, p)


def es_muestra(p: Path) -> bool:
    """Un archivo de entrada/ es MUESTRA si su primera línea (o su llave «muestra») lo dice."""
    if not Path(p).exists():
        return False
    if Path(p).suffix == ".json":
        return bool((leer_json(p) or {}).get("muestra"))
    return "MUESTRA" in leer_texto(p).splitlines()[0]


def llave_de(nombre: str) -> str | None:
    """Una llave de secretos/ (aula.llave, metricas.token, prometheus.llave), sin espacios ni salto de línea. Si no está, None."""
    p = SECRETOS / nombre
    return p.read_text().strip() if p.exists() else None
