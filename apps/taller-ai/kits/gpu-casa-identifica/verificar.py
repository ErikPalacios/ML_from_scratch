"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python verificar.py                  # todos
    python verificar.py ficha escalera   # algunos

Corre en tu Mac, con el Python del entorno (source .venv/bin/activate). Prueba tu código con las 7 capturas de muestra
de mundo/muestras/ (de una laptop del laboratorio y de otras 5 configuraciones) y revisa que tu equipo.json y tu
prediccion.json salgan de la entrada que tienes ahora en entrada/equipo-crudo.txt.
"""
from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (CABECERA, CATALOGO, CRUDO, EQUIPO, ESQUEMA, MUESTRAS, PREDICCION, PREDICCION_MD, SCRIPT_PS1,  # noqa: E402
                         caso, catalogo, sha256_de)

CATALOGO_SHA = "6e5ea6a47c80be2e0bdfb5cb3cf0b84c601e80374765f24ebd2b2e364824063b"
SECCIONES = ["nvidia-smi-consulta", "windows", "equipo", "cpu", "disco", "video", "bateria", "cargador", "actualizaciones"]
CASO = {"A_LA_VEZ": 2, "CONTEXTO": 4096, "UTIL": 0.9, "PROGRAMA_GIB": 1.5, "DRIVER_MIN": 580, "MIRRORED_BUILD": 22621, "DISCO_GB": 60, "RAM_WSL_MIN_GB": 6}
POR_QUE = {
    "UTIL": "la GPU de la laptop también pinta el escritorio de Windows, que ya ocupa parte de la VRAM: a 1.0 la predicción cuenta "
            "memoria que no existe y promete conversaciones de más. El laboratorio usa 0.90, escrito siempre (la estación 3 lo mide)",
    "CONTEXTO": "es la conversación del laboratorio (4,096 tokens). 40,960 es el máximo del modelo (max_position_embeddings en su config.json), "
                "no lo que pide el caso: con ese contexto no cabe ni una conversación",
    "A_LA_VEZ": "el laboratorio pide 2 conversaciones a la vez (la cuenta de IA Privada 7)",
    "PROGRAMA_GIB": "el supuesto del kit para lo que ocupa vLLM además de pesos y KV (contexto de CUDA, activaciones, CUDA graphs); la estación 3 lo mide",
    "DRIVER_MIN": "la imagen de vLLM trae CUDA 13 y pide la rama 580 del driver o más nueva",
    "MIRRORED_BUILD": "mirrored existe desde Windows 11 22H2, que es el build 22621. Windows 10 también tuvo una «22H2» (build 19045), sin mirrored: "
                      "la versión «22H2» sola no dice cuál Windows es; el build sí",
    "DISCO_GB": "lo que ocupan las estaciones 2 a 8, la suma de mundo/catalogo.json («descargas»)",
    "RAM_WSL_MIN_GB": "el supuesto del kit para lo que necesitan Docker y vLLM dentro de WSL2",
}
# Lo que tiene que salir de cada muestra: vram, cc, cc_fuente, driver, cuda_max, build, nombre de Windows, ram_gib,
# libre_gb, watts del cargador, batería, actualizaciones pendientes, límite de potencia.
FICHAS = {
    "laboratorio-rtx2060": (6144, 7.5, "catalogo", "456.71", "11.1", 22631, "Windows 11 23H2", 15.9, 183.5, 200.9, False, 3, None),
    "laboratorio-rtx2060-al-dia": (6144, 7.5, "nvidia-smi", "581.57", "13.0", 26200, "Windows 11 25H2", 15.9, 176.2, 200.9, False, 0, None),
    "envy-rtx2060-maxq-win10": (6144, 7.5, "nvidia-smi", "537.42", "12.2", 19045, "Windows 10 22H2", 15.9, 31.4, 150.2, True, 0, 65.0),
    "pavilion-gtx1660ti": (6144, 7.5, "nvidia-smi", "552.22", "12.4", 22621, "Windows 11 22H2", 7.9, 95.4, None, True, None, None),
    "victus-gtx1650": (4096, 7.5, "nvidia-smi", "560.94", "12.6", 26100, "Windows 11 24H2", 15.9, 210.3, 150.2, True, 0, 50.0),
    "victus15-rtx2050": (4096, 8.6, "nvidia-smi", "581.57", "13.0", 26200, "Windows 11 25H2", 7.7, 120.2, 119.9, True, 2, None),
}
# La fila de cada muestra: id, Tensor Cores, BF16, riesgo de NaN en FP16.
FILAS = {"laboratorio-rtx2060": ("rtx-2060", True, False, False), "envy-rtx2060-maxq-win10": ("rtx-2060", True, False, False),
         "pavilion-gtx1660ti": ("gtx-1660-ti", False, False, True), "victus-gtx1650": ("gtx-1650", False, False, False),
         "victus15-rtx2050": ("rtx-2050", True, True, False)}
# Conversaciones de 4,096 tokens que caben por modelo (8B AWQ, 4B BF16, 4B AWQ, 4B GGUF, 1.7B, 0.6B), con caso.env del laboratorio.
ESCALERAS = {(6144, 7.5): [0, 0, 2, 2, 0, 5], (4096, 7.5): [0, 0, 0, 0, 0, 1], (8192, 7.5): [0, 0, 5, 5, 4, 9], (4096, 8.6): [0, 0, 0, 0, 0, 1]}
# El estado de cada aviso por muestra.
AVISOS = {
    "laboratorio-rtx2060": {"driver": "falta", "mirrored": "ok", "disco": "ok", "ram": "ok", "virtualizacion": "ok", "bateria": "ojo", "cargador": "ok", "actualizaciones": "falta", "muestra": "ojo"},
    "envy-rtx2060-maxq-win10": {"driver": "falta", "mirrored": "ojo", "disco": "falta", "ram": "ok", "virtualizacion": "ok", "cargador": "ok", "actualizaciones": "ok", "muestra": "ojo"},
    "pavilion-gtx1660ti": {"driver": "falta", "mirrored": "ok", "disco": "ok", "ram": "ojo", "virtualizacion": "ok", "cargador": "ojo", "actualizaciones": "ojo", "muestra": "ojo"},
    "victus-gtx1650": {"driver": "falta", "mirrored": "ok", "disco": "ok", "ram": "ok", "virtualizacion": "ok", "cargador": "ok", "actualizaciones": "ok", "muestra": "ojo"},
    "victus15-rtx2050": {"driver": "ok", "mirrored": "ok", "disco": "ok", "ram": "ojo", "virtualizacion": "ok", "cargador": "ok", "actualizaciones": "falta", "muestra": "ojo"},
}


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def modulo(nombre: str):
    import importlib

    try:
        m = importlib.import_module(nombre)
        return importlib.reload(m)
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar pipeline/{nombre}.py: {e}")
    except SyntaxError as e:
        raise Falla(f"pipeline/{nombre}.py no es Python válido: {e}")


def sin_hacer(f, *a):
    try:
        return f(*a)
    except NotImplementedError as e:
        raise Falla(f"{f.__name__} todavía es el esqueleto ({e})")


def ficha_de(fc, nombre: str) -> dict:
    p = MUESTRAS / f"{nombre}.txt"
    return sin_hacer(fc.armar_ficha, sin_hacer(fc.leer_crudo, p), sha256_de(p), catalogo(), f"mundo/muestras/{nombre}.txt")


def validador():
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import SchemaError

    exige(ESQUEMA.exists(), "falta equipo.schema.json (paso 3)")
    try:
        s = json.loads(ESQUEMA.read_text())
    except json.JSONDecodeError as e:
        raise Falla(f"equipo.schema.json no es JSON válido: {e}")
    try:
        Draft202012Validator.check_schema(s)
    except SchemaError as e:
        raise Falla(f"equipo.schema.json no es un JSON Schema válido: {e.message}")
    exige(s.get("$schema", "").endswith("2020-12/schema"), "equipo.schema.json: declara \"$schema\": \"https://json-schema.org/draft/2020-12/schema\"")
    return Draft202012Validator(s)


def errores(v, ficha: dict) -> list[str]:
    return [f"{'/'.join(map(str, e.path)) or '(raíz)'}: {e.message}" for e in v.iter_errors(ficha)]


def caso_sano(*llaves: str) -> dict:
    c = caso()
    for k in llaves:
        exige(c.get(k) == CASO[k], f"caso.env: {k}={c.get(k)}, y el laboratorio usa {CASO[k]}: {POR_QUE[k]}")
    return c


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo")
    from importlib.metadata import PackageNotFoundError, version

    try:
        js = version("jsonschema")
    except PackageNotFoundError:
        raise Falla("falta jsonschema en este Python: source .venv/bin/activate && pip install -r requirements.txt")
    exige(tuple(int(x) for x in js.split(".")[:2]) >= (4, 18), f"jsonschema {js}: el kit pide 4.18 o más nuevo")
    exige(sha256_de(CATALOGO) == CATALOGO_SHA, "mundo/catalogo.json cambió: es el mundo y no se toca (vuelve a bajar el kit, o deshaz el cambio)")
    n = len(list(MUESTRAS.glob("*.txt")))
    exige(n == 7, f"mundo/muestras/ tiene {n} capturas y el kit trae 7")
    ps1 = SCRIPT_PS1.read_bytes()
    no_ascii = [i for i, b in enumerate(ps1) if b > 127]
    exige(not no_ascii, lambda: f"windows/leer-equipo.ps1 tiene caracteres fuera de ASCII (byte {no_ascii[0]}): Windows PowerShell 5.1 lee un .ps1 sin BOM como ANSI y los rompe")
    return f"Python {sys.version.split()[0]} · jsonschema {js} · catálogo íntegro · 7 muestras · leer-equipo.ps1 en ASCII"


def check_entrada() -> str:
    exige(CRUDO.exists(), "falta entrada/equipo-crudo.txt: el kit trae la muestra del laboratorio; tu captura va ahí (paso 7)")
    b = CRUDO.read_bytes()
    exige(b[:2] not in (b"\xff\xfe", b"\xfe\xff") and b"\x00" not in b[:4000],
          "entrada/equipo-crudo.txt está en UTF-16 (empieza con FF FE): así escribe el «>» de Windows PowerShell 5.1. "
          "Conviértelo: iconv -f UTF-16 -t UTF-8 entrada/equipo-crudo.txt > /tmp/c.txt && mv /tmp/c.txt entrada/equipo-crudo.txt "
          "(o vuelve a correr leer-equipo.ps1, que escribe UTF-8)")
    try:
        t = b.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise Falla(f"entrada/equipo-crudo.txt no es UTF-8 ({e.reason} en el byte {e.start})")
    lineas = t.replace("\r\n", "\n").split("\n")
    exige(lineas[0].startswith(CABECERA), f"la primera línea no es «{CABECERA} | …»: ¿es la salida de leer-equipo.ps1?")
    faltan = [s for s in SECCIONES if f"### {s}" not in lineas]
    exige(not faltan, f"a la captura le faltan las secciones {', '.join(faltan)}: ¿se cortó al copiarla?")
    modelo = next((l.split(":", 1)[1].strip() for l in lineas if l.startswith("Model:")), "?")
    crlf = "CRLF de Windows" if "\r\n" in t else "LF"
    if "MUESTRA" in lineas[0]:
        return f"la MUESTRA del laboratorio ({modelo}) · UTF-8, {crlf} · tu captura queda pendiente (paso 7)"
    return f"tu captura del {lineas[0].split('|')[2].strip()} ({modelo}) · UTF-8, {crlf} · {len(SECCIONES)} secciones"


def check_esquema() -> str:
    v = validador()
    exige("properties" in v.schema, "tu equipo.schema.json todavía es el esqueleto: sin «properties» acepta cualquier cosa (paso 3)")
    buenas = json.loads((RAIZ / "mundo" / "fichas-ejemplo.json").read_text())   # hechas con la solución: la forma de la ficha
    for n, f in buenas.items():
        e = errores(v, f)
        exige(not e, lambda: f"tu esquema rechaza la ficha de ejemplo «{n}» (mundo/fichas-ejemplo.json): {e[0]}")
    base = buenas["laboratorio-rtx2060"]
    malas = [
        ("gpu.vram_mib con su unidad («6144 MiB»)", lambda f: f["gpu"].update(vram_mib="6144 MiB")),
        ("gpu.cc = 75 (el punto perdido de 7.5)", lambda f: f["gpu"].update(cc=75)),
        ("gpu.driver con el número de Windows (27.21.14.5671)", lambda f: f["gpu"].update(driver="27.21.14.5671")),
        ("una ficha sin gpu.driver", lambda f: f["gpu"].pop("driver")),
        ("una llave de más en la raíz («comentario»)", lambda f: f.update(comentario="la de mi casa")),
        ("windows.build como texto («22631»)", lambda f: f["windows"].update(build="22631")),
        ("disco.libre_gb negativo", lambda f: f["disco"].update(libre_gb=-1)),
        ("una huella que no es SHA-256 («abc»)", lambda f: f["fuente"].update(sha256="abc")),
        ("un cargador sin voltios ni amperes", lambda f: f.update(cargador={"watts": 200.9})),
        ("esquema = «v2»", lambda f: f.update(esquema="gpu-casa/equipo v2")),
    ]
    for que, cambiar in malas:
        f = copy.deepcopy(base)
        cambiar(f)
        exige(errores(v, f), f"tu esquema acepta {que}: tiene que rechazarla (esa ficha engañaría a la estación 3)")
    return f"válido (Draft 2020-12) · acepta las fichas de las muestras · rechaza las {len(malas)} fichas malas"


def check_ficha() -> str:
    fc = modulo("ficha")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "utf16.txt"
        p.write_bytes((MUESTRAS / "laboratorio-rtx2060.txt").read_text().encode("utf-16"))
        try:
            sin_hacer(fc.leer_crudo, p)
            raise Falla("leer_crudo aceptó una captura en UTF-16 sin avisar: tiene que lanzar ValueError con «UTF-16» y cómo convertirla")
        except ValueError as e:
            exige("UTF-16" in str(e), f"leer_crudo rechazó el UTF-16 pero su mensaje no lo dice: «{e}»")
        p.write_bytes("﻿".encode() + (MUESTRAS / "victus-gtx1650.txt").read_bytes())
        t = sin_hacer(fc.leer_crudo, p)
        exige(t.startswith(CABECERA) and "\r" not in t, "leer_crudo con UTF-8 con BOM y CRLF: tiene que devolver el texto sin el BOM y sin \\r")
    s = sin_hacer(fc.secciones, sin_hacer(fc.leer_crudo, MUESTRAS / "laboratorio-rtx2060.txt"))
    exige(s.get("cabecera", [""])[0].startswith(CABECERA) and "nvidia-smi-consulta-sin-cc" in s and "" not in s.get("windows", [""]),
          "secciones(): la cabecera sola, una llave por «### nombre» y sin líneas vacías")
    q = sin_hacer(fc.consulta_smi, ["name, memory.total [MiB], compute_cap, driver_version, power.limit [W], power.max_limit [W]",
                                    "NVIDIA GeForce RTX 2060, 6144 MiB, 7.5, 581.57, 80.00 W, [Not Supported]"])
    exige(q == [{"name": "NVIDIA GeForce RTX 2060", "memory.total": 6144, "compute_cap": 7.5, "driver_version": "581.57", "power.limit": 80.0, "power.max_limit": None}],
          f"consulta_smi: {q}")
    exige(sin_hacer(fc.consulta_smi, ['Field "compute_cap" is not a valid field to query.']) == [], "consulta_smi con un driver viejo («is not a valid field») tiene que devolver []")
    for n, (vram, cc, fuente, drv, cuda, build, win, ram, libre, watts, bat, pend, pot) in FICHAS.items():
        f = ficha_de(fc, n)
        g = f["gpu"]
        exige(g["vram_mib"] == vram, lambda: f"{n}: vram_mib {g['vram_mib']}, y nvidia-smi dice {vram} (¿la sacaste de AdapterRAM? se queda en 4 GB)")
        exige((g["cc"], g["cc_fuente"]) == (cc, fuente), lambda: f"{n}: cc {g['cc']} ({g['cc_fuente']}); se esperaba {cc} ({fuente})")
        exige((g["driver"], g["cuda_max"], g["potencia_w"]) == (drv, cuda, pot), lambda: f"{n}: driver {g['driver']}, cuda_max {g['cuda_max']}, potencia {g['potencia_w']}; se esperaba {drv}, {cuda}, {pot}")
        exige((f["windows"]["build"], f["windows"]["nombre"]) == (build, win), lambda: f"{n}: Windows {f['windows']['nombre']} (build {f['windows']['build']}); es {win} (build {build}): el nombre sale del build, no del ProductName")
        exige((f["ram_gib"], f["disco"]["libre_gb"]) == (ram, libre), lambda: f"{n}: RAM {f['ram_gib']} GiB y disco {f['disco']['libre_gb']} GB; se esperaba {ram} GiB (bytes / 2**30) y {libre} GB (bytes / 10**9)")
        w = f["cargador"]["watts"] if f["cargador"] else None
        exige((w, f["bateria"], f["actualizaciones"]["pendientes"]) == (watts, bat, pend), lambda: f"{n}: cargador {w} W, batería {f['bateria']}, pendientes {f['actualizaciones']['pendientes']}; se esperaba {watts}, {bat}, {pend}")
        exige(not any("NVIDIA" in x for x in f["otras_graficas"]) and f["muestra"] is True, f"{n}: otras_graficas sin la NVIDIA, y muestra = true")
    try:
        ficha_de(fc, "sin-driver")
        raise Falla("sin-driver: armar_ficha armó una ficha sin nvidia-smi; tiene que lanzar ValueError («sin nvidia-smi: …»), no adivinar la VRAM")
    except ValueError as e:
        exige("nvidia-smi" in str(e), f"sin-driver: el ValueError tiene que decir «nvidia-smi»: «{e}»")
    return f"{len(FICHAS)} muestras bien leídas (VRAM de nvidia-smi, cc del catálogo con el driver viejo, Windows por build) · UTF-16 rechazado · sin driver, error claro"


def check_fila() -> str:
    fc, pr = modulo("ficha"), modulo("predecir")
    cat, out = catalogo(), []
    for n, (fid, tensor, bf16, nan) in FILAS.items():
        f = sin_hacer(pr.fila, ficha_de(fc, n)["gpu"], cat)
        exige(f["id"] == fid, lambda: f"{n}: fila {f['id']}; la tarjeta es {fid}")
        exige((f["tensor_cores"], f["bf16"], f["fp16_nan"]) == (tensor, bf16, nan), lambda: f"{n}: tensor_cores {f['tensor_cores']}, bf16 {f['bf16']}, fp16_nan {f['fp16_nan']}; se esperaba {tensor}, {bf16}, {nan}")
        exige(f["flash_attention"] == bf16 and f["vllm"] is True and f["vram_coincide"] is True, f"{n}: flash_attention, vllm o vram_coincide mal: {f}")
        out.append(f"{n.split('-')[-1]} → {fid}")
    x = sin_hacer(pr.fila, {"nombre": "NVIDIA GeForce RTX 4060 Laptop GPU", "vram_mib": 8188, "cc": 8.9}, cat)
    exige(x["id"] is None and x["bf16"] is True and x["vllm"] is True, f"una RTX 4060 (fuera de la tabla, cc 8.9): {x}")
    y = sin_hacer(pr.fila, {"nombre": "GeForce RTX 2060", "vram_mib": 6144, "cc": None}, cat)
    exige(y["cc"] == 7.5, f"con cc None (driver viejo) la cc sale del catálogo: {y['cc']}")
    return " · ".join(out) + " · fuera de la tabla → por su cc"


def check_escalera() -> str:
    c = caso_sano("UTIL", "CONTEXTO", "A_LA_VEZ", "PROGRAMA_GIB")
    pr = modulo("predecir")
    m4 = next(m for m in catalogo()["modelos"] if m["repo"] == "Qwen/Qwen3-4B-AWQ")
    exige(sin_hacer(pr.kv_por_token, m4) == 147456, f"kv_por_token(Qwen3 4B) = {pr.kv_por_token(m4)}: 2 × 36 × 8 × 128 × 2 = 147,456 bytes")
    for (vram, cc), conv in ESCALERAS.items():
        e = sin_hacer(pr.escalera, vram, cc, catalogo()["modelos"], c)
        exige([x["conversaciones"] for x in e] == conv, lambda: f"{vram} MiB, cc {cc}: conversaciones {[x['conversaciones'] for x in e]}; se esperaba {conv}")
        cabe = ["sí" if k >= 2 else "con menos" if k == 1 else "no" for k in conv]
        exige([x["cabe"] for x in e] == cabe, lambda: f"{vram} MiB: cabe {[x['cabe'] for x in e]}; se esperaba {cabe}")
    p = sin_hacer(pr.escalera, 6144, 6.1, catalogo()["modelos"], c)
    exige(p[2]["cabe"] == "no" and "vllm" not in p[2]["motores"] and p[3]["cabe"] == "sí", "con cc 6.1 (Pascal) vLLM no sirve: el 4B AWQ no cabe (no hay motor) y el GGUF sí, en llama.cpp")
    return "6 GB → Qwen3-4B AWQ y GGUF (2 conversaciones), 0.6B (5) · 4 GB → solo el 0.6B (1) · 8 GB → hasta el 1.7B en FP16 · Pascal sin vLLM"


def check_avisos() -> str:
    c = caso_sano("DRIVER_MIN", "MIRRORED_BUILD", "DISCO_GB", "RAM_WSL_MIN_GB")
    fc, pr = modulo("ficha"), modulo("predecir")
    for n, esperado in AVISOS.items():
        a = sin_hacer(pr.avisos, ficha_de(fc, n), c, catalogo())
        got = {x["que"]: x["estado"] for x in a}
        exige(got == esperado, lambda: f"{n}: {got}; se esperaba {esperado}")
        exige(all(x["texto"].strip() for x in a), f"{n}: cada aviso trae su texto (qué hacer)")
    return "driver < 580, Windows 10 «22H2» sin mirrored, disco < 60 GB, RAM, virtualización, sin batería, cargador y actualizaciones: bien en las 5 muestras"


def check_prediccion() -> str:
    exige(EQUIPO.exists(), "falta equipo.json: python pipeline/ficha.py (paso 4)")
    try:
        eq = json.loads(EQUIPO.read_text())
    except json.JSONDecodeError as e:
        raise Falla(f"equipo.json no es JSON válido: {e}")
    e = errores(validador(), eq)
    exige(not e, lambda: f"equipo.json no cumple equipo.schema.json: {e[0]}")
    if eq["fuente"]["sha256"] != sha256_de(CRUDO):
        nuevo = next((l.split(":", 1)[1].strip() for l in CRUDO.read_text(errors="replace").splitlines() if l.startswith("Model:")), "?")
        raise Falla(f"la entrada cambió desde que hiciste equipo.json: la huella de la ficha es {eq['fuente']['sha256'][:12]}… y la de "
                    f"entrada/equipo-crudo.txt es {sha256_de(CRUDO)[:12]}… (la ficha dice «{eq['equipo']['modelo']}», la entrada «{nuevo}»). "
                    "¿Cuál es la buena? Las viejas están en entrada/anteriores/. Con la buena en su lugar: python pipeline/ficha.py && python pipeline/predecir.py")
    exige(PREDICCION.exists() and PREDICCION_MD.exists(), "falta prediccion.json o prediccion.md: python pipeline/predecir.py (pasos 5 y 6)")
    p = json.loads(PREDICCION.read_text())
    exige(p.get("huella_equipo") == sha256_de(EQUIPO), "equipo.json cambió desde la predicción (su huella no es la de prediccion.json): python pipeline/predecir.py")
    pr = modulo("predecir")
    nuevo = sin_hacer(pr.predecir, eq, catalogo(), caso(), sha256_de(EQUIPO))
    for k in ("fila", "escalera", "mejor", "avisos"):
        exige(nuevo[k] == p.get(k), f"prediccion.json no es lo que da predecir.py hoy («{k}» cambió): ¿caso.env o tu código cambiaron? python pipeline/predecir.py")
    exige(str(p["mejor"]) in PREDICCION_MD.read_text(), "prediccion.md no dice el modelo que cabe: vuelve a correr python pipeline/predecir.py")
    falta = [a["que"] for a in p["avisos"] if a["estado"] == "falta"]
    de = "la MUESTRA del laboratorio" if eq["muestra"] else f"tu captura ({eq['equipo']['modelo']})"
    return f"con {de}: {eq['gpu']['nombre']} → {p['mejor']}" + (f" · antes de la estación 2: {', '.join(falta)}" if falta else " · nada pendiente")


CHECKS = {"mundo": check_mundo, "entrada": check_entrada, "esquema": check_esquema, "ficha": check_ficha, "fila": check_fila,
          "escalera": check_escalera, "avisos": check_avisos, "prediccion": check_prediccion}


def correr(ids: list[str], silencio: bool = False) -> dict[str, tuple[bool, str]]:
    out = {}
    for i in ids:
        try:
            ok, msg = True, CHECKS[i]()
        except Falla as e:
            ok, msg = False, str(e)
        except Exception as e:  # noqa: BLE001 — un error inesperado también es un check que no pasa
            ok, msg = False, f"{type(e).__name__}: {e}"
        out[i] = (ok, msg)
        if not silencio:
            print(f"{'✓' if ok else '✗'} {i:<10} {msg}", flush=True)
    return out


if __name__ == "__main__":
    pedidos = sys.argv[1:] or list(CHECKS)
    desconocidos = [p for p in pedidos if p not in CHECKS]
    if desconocidos:
        sys.exit(f"checks desconocidos: {desconocidos}. Hay: {', '.join(CHECKS)}")
    r = correr(pedidos)
    from taller.registro import anotar_verificacion  # la corrida queda en taller/progreso.json, para tu tablero

    anotar_verificacion({k: ok for k, (ok, _) in r.items()})
    malos = [k for k, (ok, _) in r.items() if not ok]
    print(f"\n{len(r) - len(malos)}/{len(r)} en verde" + (f" · falta: {', '.join(malos)}" if malos else ""))
    sys.exit(1 if malos else 0)
