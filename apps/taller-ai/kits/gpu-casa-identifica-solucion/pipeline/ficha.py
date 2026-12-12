"""Paso 4: la ficha de tu equipo (equipo.json) a partir de lo que leyó windows/leer-equipo.ps1 en la laptop.

    python pipeline/ficha.py                          # entrada/equipo-crudo.txt → equipo.json, validado con el esquema
    python pipeline/ficha.py --muestra victus-gtx1650  # una captura de mundo/muestras/: la imprime, no escribe nada

Contrato:
- leer_crudo(p) → str: el texto de la captura. UTF-8, con o sin BOM (decodifica con "utf-8-sig"). Si empieza con el
  BOM de UTF-16 (bytes FF FE o FE FF) o trae bytes nulos, NO lo adivines: lanza ValueError con «UTF-16» en el
  mensaje y cómo convertirlo. Cambia los finales de línea de Windows (\\r\\n) por \\n.
- secciones(texto) → {nombre: [líneas]}: cada línea «### nombre» abre una sección; las líneas vacías no cuentan. La
  primera línea (la cabecera «# equipo-crudo | …») queda sola en la sección "cabecera".
- consulta_smi(lineas) → [dict]: la salida de `nvidia-smi --query-gpu=… --format=csv`. La primera línea es la cabecera
  («name, memory.total [MiB], compute_cap, …»: la llave es lo que va antes del corchete) y cada línea de abajo es una
  GPU. Los valores van sin unidad: «6144 MiB» → 6144 (int), «80.00 W» → 80.0 (float), «7.5» → 7.5, el driver
  «456.71» se queda como texto y el nombre también. «[N/A]», «[Not Supported]» o cualquier «[…]» → None. Si la
  primera línea dice «is not a valid field» (un driver que no conoce un campo), devuelve [].
- armar_ficha(texto, sha256, catalogo, archivo) → dict con la forma de equipo.schema.json. Reglas:
  * La GPU sale SOLO de nvidia-smi: nunca de AdapterRAM (Win32_VideoController), que se queda en 4 GB. Sin una GPU
    en la consulta de nvidia-smi: ValueError («sin nvidia-smi: …»).
  * Si la consulta completa no trae GPUs (el driver no conoce compute_cap), usa la sección
    «nvidia-smi-consulta-sin-cc» y toma la cc de la fila del catálogo cuyo «patron» coincide con el nombre:
    cc_fuente "catalogo". Si la dio nvidia-smi: "nvidia-smi". Si no está en el catálogo: cc None y "desconocida".
  * cuda_max: el «CUDA Version: X.Y» de la tabla de nvidia-smi (desde el driver 595 se llama «CUDA UMD Version»), como texto (lo más nuevo que ese driver soporta).
  * Windows: el nombre sale del build (catalogo["windows"]["builds"]: el último con build ≤ el tuyo), no del
    ProductName del registro, que en Windows 11 sigue diciendo «Windows 10». product_name se guarda tal cual.
  * RAM en GiB (bytes / 2**30, 1 decimal); disco en GB (bytes / 10**9, 1 decimal).
  * cargador: watts = voltios × amperes (1 decimal); None si la captura no trae el dato.
  * actualizaciones: pendientes es el número, o None si la búsqueda falló o se omitió; titulos, la lista.
  * muestra: True si la cabecera dice MUESTRA (las de mundo/muestras/ y la entrada que trae el kit).
- main: escribe equipo.json y lo valida contra equipo.schema.json con jsonschema (Draft 2020-12).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import CRUDO, EQUIPO, ESQUEMA, GB, GIB, MUESTRAS, catalogo, escribir_json, sha256_de  # noqa: E402


def leer_crudo(p: Path) -> str:
    b = p.read_bytes()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in b[:4000]:
        raise ValueError(f"{p.name} está en UTF-16 (el «>» de Windows PowerShell 5.1 escribe así). Conviértelo en la Mac con "
                         f"«iconv -f UTF-16 -t UTF-8 {p.name} > tmp.txt && mv tmp.txt {p.name}», o vuelve a correr leer-equipo.ps1, que escribe UTF-8")
    return b.decode("utf-8-sig").replace("\r\n", "\n")


def secciones(texto: str) -> dict[str, list[str]]:
    lineas = texto.split("\n")
    out = {"cabecera": [lineas[0].strip()]}
    actual = None
    for l in lineas[1:]:
        if l.startswith("### "):
            actual = l[4:].strip()
            out[actual] = []
        elif actual and l.strip():
            out[actual].append(l.rstrip())
    return out


def _valor(v: str):
    v = v.strip()
    if v.startswith("["):
        return None
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*(MiB|W|%|MHz|C)?", v)
    if not m:
        return v
    n = m.group(1)
    return float(n) if "." in n else int(n)


def consulta_smi(lineas: list[str]) -> list[dict]:
    if not lineas or "is not a valid field" in lineas[0]:
        return []
    llaves = [c.split("[")[0].strip() for c in lineas[0].split(",")]
    out = []
    for l in lineas[1:]:
        vals = [x.strip() for x in l.split(",")]
        if len(vals) != len(llaves):
            continue
        out.append({k: (v if k in ("name", "driver_version") else _valor(v)) for k, v in zip(llaves, vals)})
    return out


def _campos(lineas: list[str]) -> dict[str, str]:
    """«Llave: valor» por línea (las secciones de Windows)."""
    out = {}
    for l in lineas:
        if ":" in l:
            k, v = l.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def fila_catalogo(nombre: str, cat: dict) -> dict | None:
    return next((g for g in cat["gpus"] if re.search(g["patron"], nombre)), None)


def nombre_windows(build: int, cat: dict) -> str:
    previos = [n for b, n in cat["windows"]["builds"] if b <= build]
    return previos[-1] if previos else f"Windows (build {build})"


def armar_ficha(texto: str, sha256: str, cat: dict, archivo: str = "entrada/equipo-crudo.txt") -> dict:
    s = secciones(texto)
    cab = s["cabecera"][0]
    gpus = consulta_smi(s.get("nvidia-smi-consulta", []))
    cc_fuente = "nvidia-smi"
    if not gpus:
        gpus = consulta_smi(s.get("nvidia-smi-consulta-sin-cc", []))
        cc_fuente = "catalogo"
    if not gpus:
        raise ValueError("sin nvidia-smi: la captura no trae ninguna GPU NVIDIA (¿falta el driver de NVIDIA en Windows?). "
                         "No se adivina la VRAM con AdapterRAM: instala el driver y vuelve a capturar")
    g = gpus[0]
    cc = g.get("compute_cap")
    if cc_fuente == "catalogo":
        fila = fila_catalogo(g["name"], cat)
        cc, cc_fuente = (fila["cc"], "catalogo") if fila else (None, "desconocida")
    tabla = "\n".join(s.get("nvidia-smi", []))
    m = re.search(r"CUDA (?:UMD )?Version:\s*(\d+\.\d+)", tabla)
    w, eq, cpu, dsk = (_campos(s.get(k, [])) for k in ("windows", "equipo", "cpu", "disco"))
    build = int(w["CurrentBuild"])
    carg = _campos(s.get("cargador", []))
    cargador = None
    if "Voltios" in carg and "Amperes" in carg:
        v, a = float(carg["Voltios"]), float(carg["Amperes"])
        cargador = {"voltios": v, "amperes": a, "watts": round(v * a, 1)}
    act = s.get("actualizaciones", [])
    pend = next((int(l.split(":")[1]) for l in act if l.startswith("Pendientes:")), None)
    return {
        "esquema": "gpu-casa/equipo v1",
        "capturado": cab.split("|")[2].strip() if cab.count("|") >= 2 else None,
        "muestra": "MUESTRA" in cab,
        "fuente": {"archivo": archivo, "sha256": sha256},
        "equipo": {"fabricante": eq.get("Manufacturer", ""), "modelo": eq.get("Model", "")},
        "gpu": {"nombre": g["name"], "vram_mib": g["memory.total"], "cc": cc, "cc_fuente": cc_fuente, "driver": g["driver_version"],
                "cuda_max": m.group(1) if m else None, "potencia_w": g.get("power.limit"), "potencia_max_w": g.get("power.max_limit")},
        "otras_graficas": [l.split("|")[0].split(":", 1)[1].strip() for l in s.get("video", []) if "NVIDIA" not in l],
        "windows": {"nombre": nombre_windows(build, cat), "edicion": w.get("Caption", ""), "product_name": w.get("ProductName", ""),
                    "version": w.get("DisplayVersion", ""), "build": build, "ubr": int(w.get("UBR") or 0)},
        "cpu": {"nombre": cpu.get("Name", ""), "nucleos": int(cpu["NumberOfCores"]), "hilos": int(cpu["NumberOfLogicalProcessors"]),
                "virtualizacion_firmware": cpu.get("VirtualizationFirmwareEnabled") == "True", "hipervisor": cpu.get("HypervisorPresent") == "True"},
        "ram_gib": round(int(eq["TotalPhysicalMemory"]) / GIB, 1),
        "disco": {"unidad": dsk.get("DeviceID", "C:"), "total_gb": round(int(dsk["Size"]) / GB, 1), "libre_gb": round(int(dsk["FreeSpace"]) / GB, 1)},
        "bateria": not any("sin bateria" in l for l in s.get("bateria", [])),
        "cargador": cargador,
        "actualizaciones": {"pendientes": pend, "titulos": [l[2:] for l in act if l.startswith("- ")]},
    }


def validar(ficha: dict) -> None:
    from jsonschema import Draft202012Validator

    v = Draft202012Validator(json.loads(ESQUEMA.read_text()))
    errores = sorted(v.iter_errors(ficha), key=lambda e: list(e.path))
    if errores:
        sys.exit("✗ la ficha no cumple equipo.schema.json:\n" + "\n".join(f"  {'/'.join(map(str, e.path)) or '(raíz)'}: {e.message}" for e in errores[:8]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--muestra", help="una de mundo/muestras/*.txt, sin la extensión")
    a = ap.parse_args()
    p = MUESTRAS / f"{a.muestra}.txt" if a.muestra else CRUDO
    try:
        texto = leer_crudo(p)
        ficha = armar_ficha(texto, sha256_de(p), catalogo(), str(p.relative_to(RAIZ)))
    except ValueError as e:
        sys.exit(f"✗ {e}")
    validar(ficha)
    g, w = ficha["gpu"], ficha["windows"]
    print(f"{ficha['equipo']['modelo']} ({ficha['equipo']['fabricante']}){' · MUESTRA del kit' if ficha['muestra'] else ''}")
    print(f"  GPU      {g['nombre']} · {g['vram_mib']:,} MiB · compute capability {g['cc']} ({g['cc_fuente']}) · driver {g['driver']} (CUDA hasta {g['cuda_max']})")
    vatios = lambda v: f"{v} W" if v is not None else "sin dato"  # noqa: E731 · [N/A] y [Not Supported] llegan como None
    print(f"  potencia {vatios(g['potencia_w'])} de límite · {vatios(g['potencia_max_w'])} de máximo")
    print(f"  Windows  {w['nombre']} (build {w['build']}.{w['ubr']}) · el registro dice «{w['product_name']}»")
    print(f"  RAM {ficha['ram_gib']} GiB · disco {ficha['disco']['unidad']} {ficha['disco']['libre_gb']} GB libres de {ficha['disco']['total_gb']}")
    c, pend = ficha["cargador"], ficha["actualizaciones"]["pendientes"]
    cargador = f"{c['voltios']} V × {c['amperes']} A = {c['watts']} W" if c else "sin dato"
    print(f"  batería: {'sí' if ficha['bateria'] else 'no'} · cargador: {cargador} · actualizaciones pendientes: {'?' if pend is None else pend}")
    if a.muestra:
        return
    escribir_json(EQUIPO, ficha)
    print(f"✓ equipo.json escrito y válido contra equipo.schema.json · huella de la entrada {ficha['fuente']['sha256'][:12]}…")


if __name__ == "__main__":
    main()
