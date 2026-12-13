"""Rutas y utilidades del kit. Lo usan pipeline/, verificar.py, romper.py y mundo/. No se toca."""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MUNDO = RAIZ / "mundo"
MUESTRAS = MUNDO / "muestras"
PREGUNTAS = MUNDO / "preguntas.json"             # las 48 preguntas del aula de la estación 6, tal cual (mismo sha256)
ENTRADA = RAIZ / "entrada"                       # lo que viene de la laptop: la decisión de la 6, el intento de -pl y una carpeta por corrida
ANTERIORES = ENTRADA / "anteriores"              # lo viejo: nunca se borra, se mueve aquí
INFORME_A6 = ENTRADA / "informe-a6.json"         # el informe.json de la estación 6 (qué motor y a cuántas personas)
PL = ENTRADA / "pl.txt"                          # lo que dejó windows/pl.ps1: el límite de potencia y el intento de cambiarlo
CASO_ENV = RAIZ / "caso.env"
CRITERIO_MD = RAIZ / "CRITERIO.md"
CORRIDAS = RAIZ / "corridas"                     # lo que se mide en tu Mac (mac/ensayo.sh): corridas/mac-ensayo/
MODELOS = RAIZ / "modelos"                       # el GGUF (en la Mac, para el ensayo)
CURVA = RAIZ / "curva.json"                      # lo que escribe pipeline/curva.py (y curva.md)
GRAFICA = RAIZ / "curva.svg"                     # lo que escribe pipeline/grafica.py
ESTABLE = RAIZ / "estable.json"                  # lo que escribe pipeline/estable.py (y estable.md)
TALLER = RAIZ / ".taller"
SCRIPTS_SH = [RAIZ / "laptop" / "registrador.sh", RAIZ / "laptop" / "motor.sh", RAIZ / "laptop" / "bajar.sh",
              RAIZ / "mac" / "calor.sh", RAIZ / "mac" / "ensayo.sh"]
SCRIPTS_PS1 = [RAIZ / "windows" / "pl.ps1"]
CAB_REGISTRO = "# registro | registrador.sh v1"  # la primera línea de cada registro de la laptop
CAB_PL = "# pl | pl.ps1 v1"                       # la primera línea de entrada/pl.txt
# Las llaves de caso.env que forman el criterio. Su huella queda en cada carga.json: si cambia después de medir, se nota.
LLAVES_CRITERIO = ["RETENCION_MIN_PCT", "TEMP_MAX_C", "ERRORES_MAX", "EMPATE_PCT"]
SHA_PREGUNTAS = "b56286fe0228db1cb468f7daee4ee081afb6117abf65ae259325200fe1bb731a"  # el mismo banco de la estación 6

# Los motivos por los que la GPU baja su reloj, como bits de clocks_event_reasons.active (la máscara que da nvidia-smi en
# hexadecimal, por ejemplo 0x0000000000000024). Son las constantes nvmlClocksEventReason* de NVML; cada una tiene también su
# campo suelto en nvidia-smi (clocks_event_reasons.<nombre>; antes del driver 530, clocks_throttle_reasons.<nombre>).
FRENOS_BITS = {
    0x1: "gpu_idle",                     # la GPU no tiene trabajo: baja el reloj para ahorrar (no es un freno)
    0x2: "applications_clocks_setting",  # alguien fijó los relojes a mano (nvidia-smi -ac)
    0x4: "sw_power_cap",                 # el algoritmo de potencia la frena para no pasar del límite (power.limit)
    0x8: "hw_slowdown",                  # freno por hardware: calor o la fuente (lo dice uno de los dos de abajo)
    0x10: "sync_boost",                  # va al paso de otra GPU (no en una laptop)
    0x20: "sw_thermal_slowdown",         # el driver la frena porque se acerca a su temperatura máxima
    0x40: "hw_thermal_slowdown",         # el hardware la frena porque llegó a su temperatura máxima
    0x80: "hw_power_brake_slowdown",     # la fuente externa pidió frenar (el cargador de la laptop no da más)
    0x100: "display_clock_setting",      # el reloj de la pantalla manda
}
# Los que dicen «calor» y los que dicen «potencia».
TERMICOS = {"sw_thermal_slowdown", "hw_thermal_slowdown"}
POTENCIA = {"sw_power_cap", "hw_power_brake_slowdown"}


def leer_env(p: Path = CASO_ENV) -> dict[str, str]:
    """Un .env sencillo: CLAVE=valor, con # de comentario (también al final de la línea)."""
    out = {}
    for linea in p.read_text().splitlines():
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


def criterio(c: dict | None = None) -> dict:
    c = c or caso()
    return {k: c[k] for k in LLAVES_CRITERIO}


def huella_criterio(c: dict | None = None) -> str:
    """sha256 de las llaves del criterio y sus valores, ordenados. Va en cada carga.json al medir."""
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


def valor(v: str):
    """Un valor de nvidia-smi --format=csv, convertido: «[N/A]», «[Not Supported]» o vacío → None; «Active» → True y «Not
    Active» → False; la fecha «2026/12/12 18:50:00.790» → datetime; un número con o sin unidad («80.12 W», «1680 MHz», «98 %»,
    «72») → float; una máscara «0x0000000000000024» → int; lo demás (pstate «P0»), texto."""
    v = v.strip()
    if v in ("", "[N/A]", "[Not Supported]", "N/A", "[Unknown Error]"):
        return None
    if v in ("Active", "Not Active"):
        return v == "Active"
    if re.fullmatch(r"0x[0-9a-fA-F]+", v):
        return int(v, 16)
    if re.fullmatch(r"\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}(\.\d+)?", v):
        return datetime.strptime(v, "%Y/%m/%d %H:%M:%S.%f" if "." in v else "%Y/%m/%d %H:%M:%S")
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*(?:W|MHz|%|C)?", v)
    return float(m.group(1)) if m else v


def llave(cabecera: str) -> str:
    """«power.draw [W]» → «power.draw»; los nombres viejos clocks_throttle_reasons.* → clocks_event_reasons.* (son los mismos)."""
    k = re.sub(r"\s*\[.*?\]$", "", cabecera.strip())
    return k.replace("clocks_throttle_reasons.", "clocks_event_reasons.")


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


def carpeta(corrida: str) -> Path:
    """entrada/<corrida>/: registro.txt y captura.txt (de la laptop) y carga.json (del cliente en tu Mac)."""
    return ENTRADA / corrida


def motor_de(config: str) -> str:
    """llama-8 → llama; vllm-2 → vllm."""
    return config.split("-")[0]


def config_de(corrida: str, a6: dict, c: dict | None = None) -> tuple[str, int]:
    """Qué motor (configuración de motor.sh) y cuántas personas a la vez lleva cada corrida, según la decisión de la estación 6.
    base y ventilada: la de la estación 6 tal cual. ajustada: el mismo motor con AJUSTADA_A_LA_VEZ lugares (o la mitad de los de
    la estación 6, si ya eran AJUSTADA_A_LA_VEZ o menos). Las configuraciones se llaman <motor>-<lugares>: motor.sh las entiende."""
    c = c or caso()
    d = a6["decision"]
    if not d.get("config"):
        raise ValueError("entrada/informe-a6.json no trae una decisión: la estación 6 no eligió motor")
    n6 = int(d["atiende"])
    if corrida in ("base", "ventilada"):
        return f"{motor_de(d['config'])}-{n6}", n6
    if corrida == "ajustada":
        n = int(c["AJUSTADA_A_LA_VEZ"]) if n6 > int(c["AJUSTADA_A_LA_VEZ"]) else max(1, n6 // 2)
        return f"{motor_de(d['config'])}-{n}", n
    raise ValueError(f"no conozco la corrida «{corrida}» (CORRIDAS de caso.env)")
