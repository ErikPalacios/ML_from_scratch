"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python3 verificar.py                       # todos
    python3 verificar.py construir medir       # algunos

Corre en tu Mac, solo con Python (3.10 o más nuevo, sin paquetes). Lo que corre en la Jetson (jetson/*.py) no lo corre:
revisa que esté escrito para el Python 3.6 de la Jetson. Prueba tu código con las muestras de mundo/muestras/ (10 capturas
del laboratorio, 5 variantes que salen mal a propósito y el contrato de la estación 4) y revisa que motores.json,
exactitud.json, tabla.json y decision.json salgan de lo que tienes ahora en entrada/.
"""
from __future__ import annotations

import ast
import csv
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (CAPTURAS, CONTRATO, CONTRATO_ARCHIVOS, CONTRATO_MUESTRA, DECISION, EXACTITUD, LABORATORIO, MOTORES,  # noqa: E402
                         PRECISIONES, SCRIPTS_PY36, SCRIPTS_SH, TABLA, VARIANTES, captura, caso, leer_texto, lista, sha256_de)

CASO = {"OPSET_MAX": 13, "MODO_ENERGIA": 0, "PRECISIONES": "fp32,fp16", "FPS_NVIDIA": 36, "FPS_META": 15, "LAT_META_MS": 100,
        "PREPROCESS_SHA256": "2fa4c527dcaedf5877119e31abfb4c67c81f7a5d0a54819d5cef669e08522d3b"}
POR_QUE = {
    "OPSET_MAX": "TensorRT 8.2 (el de JetPack 4.6) entiende operadores hasta el opset 13 (onnx-tensorrt 8.2-GA, docs/operators.md)",
    "MODO_ENERGIA": "la rama mide en MAXN (modo 0, 10 W); la estación 4 compara con el de 5 W",
    "PRECISIONES": "compiten FP32 y FP16; INT8 se construye para ver qué dice TensorRT, pero sin calibración no compite",
    "FPS_NVIDIA": "NVIDIA publicó 36 FPS para ResNet-50 de 224 × 224 en la Jetson Nano (FP16, batch 1, JetPack 4.2)",
    "FPS_META": "la meta del caso: ≥ 15 FPS de punta a punta",
    "LAT_META_MS": "la meta del caso: ≤ 100 ms de la foto al veredicto",
    "PREPROCESS_SHA256": "jetson/preprocess.py es byte por byte el de la estación 4: el mismo con el que se entrenó",
}
CLASES = ["Juice", "Yoghurt", "Milk", "Soy-Milk", "Soyghurt", "Apple", "Melon", "Pear", "Satsumas", "Orange", "Pepper", "Tomato", "Potato"]
# Lo que no existe en el Python 3.6 de la Jetson: llamadas con estas palabras clave, estos imports y estas funciones.
PY37_KW = {("run", "capture_output"): "3.7", ("run", "text"): "3.7", ("check_output", "text"): "3.7", ("Popen", "text"): "3.7"}
PY37_IMPORT = {"dataclasses": "3.7", "contextvars": "3.7", "importlib.resources": "3.7", "graphlib": "3.9", "zoneinfo": "3.9", "tomllib": "3.11"}
PY37_ATTR = {"perf_counter_ns": "3.7", "time_ns": "3.7", "monotonic_ns": "3.7", "process_time_ns": "3.7", "fromisoformat": "3.7",
             "breakpoint": "3.7", "isascii": "3.7", "removeprefix": "3.9", "removesuffix": "3.9"}
GUARDAS = {"construir.sh": (('--max "$OPSET_MAX"', "se detiene si el ONNX dice un opset que TensorRT 8.2 no entiende"),
                            ("MemAvailable", "se detiene si no hay memoria para el builder"),
                            ("WORKSPACE_MIB", "el workspace sale de caso.env"), ("--buildOnly", "construir no mide: eso es medir.sh"),
                            ("### alto", "dice por qué se detuvo")),
           "medir.sh": (("nvpmodel -q", "anota el modo de energía: una medición en 5W no se compara"), ("--loadEngine", "mide el engine ya construido"),
                        ("tegrastats", "anota la temperatura y la memoria mientras mide")),
           "evaluar.py": (("tensores-paridad.npy", "la paridad del engine con los mismos tensores que vio PyTorch"),
                          ("### paridad_engine", "la sección que lee la Mac"))}


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def modulo(nombre: str):
    import importlib

    try:
        return importlib.reload(importlib.import_module(nombre))
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar pipeline/{nombre}.py: {e}")
    except SyntaxError as e:
        raise Falla(f"pipeline/{nombre}.py no es Python válido: {e}")


def sin_hacer(f, *a, **k):
    try:
        return f(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{str(e).split(': ', 1)[-1]}() todavía es el esqueleto ({e})")


def caso_sano() -> dict:
    c = caso()
    for k, v in CASO.items():
        exige(str(c.get(k)) == str(v), f"caso.env: {k}={c.get(k)}, y el laboratorio usa {v}: {POR_QUE[k]}")
    return c


def sec(mo, p: Path) -> dict:
    return sin_hacer(mo.secciones, leer_texto(p))


def cerca(a, b, tol=1e-6) -> bool:
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol * max(1.0, abs(float(b)))


def py36(p: Path) -> list[str]:
    """Lo que en p no corre en Python 3.6: sintaxis de 3.8+ y las llamadas, imports, funciones y futuros de 3.7+."""
    src = p.read_text()
    malos = []
    try:
        arbol = ast.parse(src, feature_version=(3, 7))
    except SyntaxError as e:
        return [f"línea {e.lineno}: sintaxis de Python 3.8 o más nuevo ({e.msg})"]
    for n in ast.walk(arbol):
        if isinstance(n, ast.ImportFrom) and n.module == "__future__" and any(a.name == "annotations" for a in n.names):
            malos.append(f"línea {n.lineno}: «from __future__ import annotations» es de 3.7")
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for nombre in ([n.module] if isinstance(n, ast.ImportFrom) else [a.name for a in n.names]):
                if nombre in PY37_IMPORT:
                    malos.append(f"línea {n.lineno}: «{nombre}» llegó en Python {PY37_IMPORT[nombre]}")
        if isinstance(n, ast.Attribute) and n.attr in PY37_ATTR:
            malos.append(f"línea {n.lineno}: .{n.attr} llegó en Python {PY37_ATTR[n.attr]}: en 3.6 truena con AttributeError"
                         + (" (usa time.perf_counter(), que da segundos con decimales)" if n.attr.endswith("_ns") else ""))
        if isinstance(n, ast.Call):
            fn = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            if fn == "breakpoint":
                malos.append(f"línea {n.lineno}: breakpoint() es de 3.7")
            for kw in n.keywords:
                if (fn, kw.arg) in PY37_KW:
                    malos.append(f"línea {n.lineno}: {fn}(…, {kw.arg}=…) es de Python {PY37_KW[(fn, kw.arg)]}: en 3.6 truena con "
                                 f"«TypeError: __init__() got an unexpected keyword argument '{kw.arg}'». En 3.6: stdout=subprocess.PIPE, "
                                 "stderr=subprocess.PIPE y universal_newlines=True")
        if isinstance(n, ast.JoinedStr) and re.search(r"\{[^{}]*[^=!<>]=\s*(![rsa])?(:[^{}]*)?\}", ast.get_source_segment(src, n) or ""):
            malos.append(f"línea {n.lineno}: f\"{{x=}}\" es de Python 3.8")
    return malos


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo en tu Mac")
    cuenta = {"laboratorio": len(list(LABORATORIO.glob("*.txt"))), "variantes": len(list(VARIANTES.glob("*.txt"))),
              "contrato": len([p for p in CONTRATO_MUESTRA.iterdir() if p.name in CONTRATO_ARCHIVOS])}
    exige(cuenta == {"laboratorio": 10, "variantes": 5, "contrato": 6}, f"mundo/muestras/ cambió: {cuenta} (el kit trae 10, 5 y 6)")
    c = caso_sano()
    w, r, libre = c["WORKSPACE_MIB"], c["RESERVA_CONSTRUIR_MIB"], c["LIBRE_SIN_ESCRITORIO_MIB"]
    exige(w + r <= libre, f"caso.env: WORKSPACE_MIB {w} + RESERVA_CONSTRUIR_MIB {r} = {w + r} MiB, y sin escritorio quedan {libre}: el builder "
                          "se quedaría sin memoria a la mitad (CPU y GPU comparten los 4 GB). construir.sh se detendría siempre")
    exige(w >= 256, f"caso.env: WORKSPACE_MIB={w}: con tan poco, TensorRT descarta tácticas («Some tactics do not have sufficient workspace memory»)")
    exige(c["PARIDAD_FP32_DMAX"] < c["PARIDAD_FP16_DMAX"] <= 0.5, "caso.env: PARIDAD_FP32_DMAX < PARIDAD_FP16_DMAX ≤ 0.5")
    exige(0 < c["CAIDA_MAX_PTS"] <= 2 and 0.9 <= c["ACUERDO_MIN"] < 1, "caso.env: CAIDA_MAX_PTS entre 0 y 2 puntos y ACUERDO_MIN entre 0.9 y 1")
    return f"Python {sys.version.split()[0]} · 21 muestras · caso.env con las cifras del laboratorio · workspace {w} + {r} ≤ {libre} MiB"


def check_scripts() -> str:
    c = caso()
    for p in SCRIPTS_PY36:
        b = p.read_bytes()
        exige(b"\r" not in b, f"{p.relative_to(RAIZ)}: saltos de Windows (CRLF); la Jetson quiere los de Linux (LF)")
        if p.name != "preprocess.py":
            exige(b.startswith(b"#!/usr/bin/env python3\n"), f"{p.relative_to(RAIZ)}: empieza con «#!/usr/bin/env python3»")
        malos = py36(p)
        exige(not malos, lambda: f"{p.relative_to(RAIZ)} no corre en el Python 3.6 de la Jetson:\n    " + "\n    ".join(malos))
    for p in SCRIPTS_SH:
        b = p.read_bytes()
        exige(b"\r" not in b and b.startswith(b"#!/usr/bin/env bash\n"), f"{p.relative_to(RAIZ)}: «#!/usr/bin/env bash» y saltos de Linux (LF)")
    pre = RAIZ / "jetson" / "preprocess.py"
    exige(sha256_de(pre) == c["PREPROCESS_SHA256"],
          lambda: f"jetson/preprocess.py no es el de la estación 4 (sha256 {sha256_de(pre)[:16]}…, se espera {c['PREPROCESS_SHA256'][:16]}…). "
                  "Si la Jetson preprocesa distinto, el modelo ve fotos que nunca vio: la paridad del engine sale bien y la exactitud no. "
                  "Cópialo otra vez de kits/gpu-casa-entrenar/mundo/preprocess.py, sin tocarlo")
    for nombre, guardas in GUARDAS.items():
        texto = (RAIZ / "jetson" / nombre).read_text()
        for g, porque in guardas:
            exige(g in texto, f"jetson/{nombre} perdió «{g}»: {porque}")
    return f"{len(SCRIPTS_PY36)} scripts para Python 3.6 · {len(SCRIPTS_SH)} de bash con saltos de Linux · preprocess.py igual al de la estación 4 · guardas de construir y medir"


def check_contrato() -> str:
    c = caso()
    for n in CONTRATO_ARCHIVOS:
        exige((CONTRATO / n).exists(), f"falta entrada/contrato/{n}: bash mac/llevar.sh ~/dojo-a4 (o copia mundo/muestras/contrato/)")
    exp = json.loads((CONTRATO / "export.json").read_text())
    for n, k in (("labels.json", "labels_sha256"), ("preprocesado.json", "preprocesado_sha256"), ("paridad.json", "paridad_sha256")):
        exige(sha256_de(CONTRATO / n) == exp.get(k), lambda: f"entrada/contrato/{n} no es el que dice export.json ({k}): alguien lo cambió después de "
                                                            "exportar. El label k es la posición k de labels.json: con otro orden, cada respuesta "
                                                            "sale con el nombre de otra clase. Tráelo otra vez con mac/llevar.sh")
    labels = json.loads((CONTRATO / "labels.json").read_text())
    imagenet = bool(exp.get("imagenet"))
    exige(imagenet or labels == CLASES, lambda: f"entrada/contrato/labels.json: {labels}; las 13 clases del caso van en el orden de la estación 4")
    exige(exp.get("opset", 99) <= c["OPSET_MAX"] and exp.get("exportador") == "clasico",
          f"export.json: opset {exp.get('opset')} con el exportador {exp.get('exportador')}; TensorRT 8.2 pide opset ≤ {c['OPSET_MAX']}")
    par = json.loads((CONTRATO / "paridad.json").read_text())
    ten = json.loads((CONTRATO / "tensores-paridad.json").read_text())
    exige([f["ruta"] for f in par["fotos"]] == ten["fotos"], "tensores-paridad.json no es de las fotos de paridad.json: corre mac/llevar.sh otra vez")
    exige(ten["ort_vs_paridad_dmax"] <= 1e-3, f"tensores-paridad.json: ONNX Runtime con esos tensores se aleja {ten['ort_vs_paridad_dmax']} de "
                                             "paridad.json: no son los tensores que vio PyTorch")
    with open(CONTRATO / "indice.csv") as f:
        filas = list(csv.DictReader(f))
    exige(filas and set(filas[0]) == {"ruta", "label", "clase"}, "entrada/contrato/indice.csv: columnas ruta,label,clase")
    exige(imagenet or all(CLASES[int(r["label"])] == r["clase"] for r in filas), "indice.csv: label y clase no coinciden con labels.json")
    de = "MUESTRA" if exp.get("muestra") else ("ImageNet (plan B)" if imagenet else "tuyo")
    return f"contrato {de}: {len(labels)} clases, {len(filas):,} fotos de prueba, paridad de {len(par['fotos'])} fotos · huellas iguales a export.json"


def check_capturas() -> str:
    c = caso()
    exp = json.loads((CONTRATO / "export.json").read_text()) if (CONTRATO / "export.json").exists() else {}
    dice, muestras = [], 0
    for n, cab in CAPTURAS.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt: córrelo en la Jetson y bash mac/traer.sh (el kit trae las MUESTRAS)")
        try:
            t = leer_texto(p)
        except ValueError as e:
            raise Falla(str(e))
        exige(t.startswith(cab), f"entrada/{n}.txt no empieza con «{cab}»: ¿es la salida del script?")
        exige("\n### fin" in t, f"entrada/{n}.txt no tiene «### fin»: el script no terminó o se cortó al copiarlo")
        primera = t.splitlines()[0]
        muestras += "MUESTRA" in primera
        if n.startswith("construir-") and "\n### alto" not in t:
            m = re.search(r"\n### onnx\n(?:.*\n)*?sha256 (\w+)", t)
            exige(m and m.group(1) == exp.get("onnx_sha256"), f"entrada/{n}.txt se construyó con otro ONNX (no el de export.json): llévalo otra vez "
                                                              "con mac/llevar.sh y vuelve a construir")
        if n.startswith("evaluar-"):
            exige(" | limite " not in primera, f"entrada/{n}.txt es una prueba corta (--limite): corre evaluar.py sin --limite")
            kv = dict(l.split(" ", 1) for l in t.split("\n### contrato\n", 1)[1].split("\n###", 1)[0].splitlines())
            exige(kv.get("onnx_sha256") == exp.get("onnx_sha256") and kv.get("labels_sha256") == sha256_de(CONTRATO / "labels.json")
                  and kv.get("paridad_sha256") == sha256_de(CONTRATO / "paridad.json"),
                  f"entrada/{n}.txt se corrió con otro contrato (ONNX, labels o paridad distintos de entrada/contrato/): corre otra vez "
                  "mac/llevar.sh y evaluar.py")
            ten = json.loads((CONTRATO / "tensores-paridad.json").read_text())
            exige(kv.get("tensores_sha256") == ten.get("npy_sha256"), f"entrada/{n}.txt usó otros tensores de paridad: mac/llevar.sh otra vez")
            vs = dict(l.split(" ", 1) for l in t.split("\n### versiones\n", 1)[1].split("\n###", 1)[0].splitlines())
            exige(vs.get("preprocess_sha256") == c["PREPROCESS_SHA256"],
                  f"entrada/{n}.txt se corrió con otro preprocess.py en la Jetson (sha256 {vs.get('preprocess_sha256', '?')[:16]}…): sus "
                  "predicciones no valen. Lleva jetson/preprocess.py otra vez (mac/llevar.sh) y corre evaluar.py")
    dice.append(f"{len(CAPTURAS)} capturas completas" + (f" ({muestras} de MUESTRA)" if muestras else " (todas tuyas)"))
    return " · ".join(dice) + " · construidas con el ONNX del contrato · evaluadas con su preprocess.py"


def check_construir() -> str:
    mo = modulo("motores")
    s = sin_hacer(mo.secciones, "# cabecera\n\n### uno\na\n\nb\n### dos\n### fin\nno")
    exige(s == {"cabecera": ["# cabecera"], "uno": ["a", "b"], "dos": []}, f"secciones(): {s}")
    l = sin_hacer(mo.linea, "[12/12/2026-11:16:06] [I] [TRT] Loaded engine size: 47 MiB")
    exige(l == {"hora": "12/12/2026-11:16:06", "nivel": "I", "trt": True, "msg": "Loaded engine size: 47 MiB"}, f"linea() con [TRT]: {l}")
    l = sin_hacer(mo.linea, "[12/12/2026-11:16:06] [W] Engine built in 435.17 sec.")
    exige(l and l["nivel"] == "W" and l["trt"] is False and l["msg"] == "Engine built in 435.17 sec.", f"linea() sin [TRT]: {l}")
    exige(sin_hacer(mo.linea, "&&&& PASSED TensorRT.trtexec [TensorRT v8201] # trtexec") is None and sin_hacer(mo.linea, "RAM 1302/3956MB") is None,
          "linea(): lo que no empieza con [fecha] [nivel] no es del log: None")
    cap = sin_hacer(mo.capacidades, sec(mo, LABORATORIO / "capacidades.txt"))
    exige(cap["fast_fp16"] is True and cap["fast_int8"] is False and cap["dla"] == 0 and cap["cc"] == "5.3" and str(cap["tensorrt"]).startswith("8.2.1"),
          f"capacidades() de la muestra: {cap}; se esperaba FP16 rápido, INT8 no, 0 DLA, compute capability 5.3 y TensorRT 8.2.1")
    esperado = {"fp32": ("FP32", 91, None, False), "fp16": ("FP32+FP16", 47, None, False), "int8": ("FP32+INT8", 92, "Dynamic", True)}
    for p, (band, mib, cal, int8) in esperado.items():
        k = sin_hacer(mo.construccion, sec(mo, LABORATORIO / f"construir-{p}.txt"), p)
        t = leer_texto(LABORATORIO / f"construir-{p}.txt")
        seg = float(re.search(r"Engine built in ([\d.]+) sec", t).group(1))
        exige(k["estado"] == "ok" and k["tensorrt"] == "8.2.1" and k["gpu"] == "NVIDIA Tegra X1" and k["cc"] == "5.3" and k["opset"] == 13
              and k["workspace_mib"] == 1024, lambda: f"construccion() de construir-{p}: {k}")
        exige(k["banderas"] == band and k["engine_mib"] == mib and k["calibracion"] == cal and k["int8_sin_hardware"] is int8 and cerca(k["segundos"], seg),
              lambda: f"construccion() de construir-{p}: banderas {k['banderas']}, {k['engine_mib']} MiB, calibración {k['calibracion']}, "
                      f"int8_sin_hardware {k['int8_sin_hardware']}, {k['segundos']} s; se esperaba {band}, {mib}, {cal}, {int8}, {seg}")
        exige(any("INT64" in a for a in k["avisos"]) and k["engine_sha256"] and k["engine_bytes"] and k["ram_pico_mb"],
              f"construccion() de construir-{p}: avisos (el de INT64), engine_sha256, engine_bytes y ram_pico_mb")
    for n, palabra, opset in (("construir-opset18", "opset", 18), ("construir-sin-memoria", "memoria", 13)):
        k = sin_hacer(mo.construccion, sec(mo, VARIANTES / f"{n}.txt"), "fp16")
        exige(k["estado"] == "detenido" and palabra in (k["motivo"] or "") and k["opset"] == opset,
              lambda: f"construccion() de {n}: {k['estado']}, motivo «{k['motivo']}», opset {k['opset']}; se esperaba «detenido» con «{palabra}»")
    return "trtexec 8.2.1 en la Tegra X1 (5.3) · fp32 91 MiB, fp16 47 MiB, int8 sin INT8 por hardware · opset 18 y sin memoria: detenidos"


def check_medir() -> str:
    c = caso()
    mo = modulo("motores")
    for p in PRECISIONES:
        t = leer_texto(LABORATORIO / f"medir-{p}.txt")
        r = sin_hacer(mo.rendimiento, sin_hacer(mo.secciones, t), p)
        qps = float(re.search(r"Throughput: ([\d.]+) qps", t).group(1))
        lat = [float(x) for x in re.search(r"\] Latency: min = ([\d.]+) ms, max = ([\d.]+) ms, mean = ([\d.]+) ms, median = ([\d.]+) ms, "
                                           r"percentile\(99%\) = ([\d.]+) ms", t).groups()]
        gpu_mean = float(re.search(r"GPU Compute Time: min = [\d.]+ ms, max = [\d.]+ ms, mean = ([\d.]+) ms", t).group(1))
        n = int(re.search(r"Timing trace has (\d+) queries", t).group(1))
        exige(cerca(r["qps"], qps) and r["latencia"] and [r["latencia"][k] for k in ("min", "max", "mean", "median", "p99")] == lat
              and cerca(r["gpu"]["mean"], gpu_mean) and r["consultas"] == n and r["modo"] == "MAXN" and r["modo_id"] == 0 and r["estado"] == "ok",
              lambda: f"rendimiento() de medir-{p}: qps {r.get('qps')}, latencia {r.get('latencia')}, gpu {r.get('gpu')}, consultas {r.get('consultas')}, "
                      f"modo {r.get('modo')} ({r.get('modo_id')}); se esperaba {qps} qps, latencia {lat}, GPU media {gpu_mean}, {n} consultas, MAXN (0)")
        exige(r["temp_gpu_max"] and r["gr3d_pct"] and r["h2d_ms"] and r["engine_sha256"], f"rendimiento() de medir-{p}: temp_gpu_max, gr3d_pct, h2d_ms y engine_sha256")
    r = sin_hacer(mo.rendimiento, sec(mo, VARIANTES / "medir-fp16-5w.txt"), "fp16")
    exige(r["modo"] == "5W" and r["modo_id"] == 1, f"rendimiento() de medir-fp16-5w: modo {r['modo']} ({r['modo_id']}); se esperaba 5W (1)")
    exige(MOTORES.exists(), "falta motores.json: python3 pipeline/motores.py")
    hecho = json.loads(MOTORES.read_text())
    nuevo = sin_hacer(mo.todo, c)
    exige(hecho["huellas"] == nuevo["huellas"], "motores.json no es de las capturas que hay hoy en entrada/ (otra huella): python3 pipeline/motores.py")
    exige(hecho == nuevo, "motores.json no es lo que da motores.py hoy (¿cambió tu código?): python3 pipeline/motores.py")
    otros = [p for p, m in hecho["mediciones"].items() if not m["mismo_engine"]]
    exige(not otros, f"medir-{', '.join(otros)}: la medición es de otro engine que el de construir (otra huella). Construye y mide otra vez, en orden")
    f = hecho["mediciones"]
    return " · ".join(f"{p} {m['qps']:.1f} qps ({m['modo']})" for p, m in f.items()) + (" (MUESTRAS)" if hecho["muestra"] else "")


def check_exactitud() -> str:
    c = caso()
    ex, mo = modulo("exactitud"), modulo("motores")
    e = sin_hacer(ex.exactitud, [{"label": 0, "top1": 0}, {"label": 1, "top1": 0}, {"label": 1, "top1": 1}, {"label": 1, "top1": 0}], ["a", "b"])
    exige(e["fotos"] == 4 and e["aciertos"] == 2 and e["exactitud"] == 0.5 and e["por_clase"]["b"] == {"fotos": 3, "aciertos": 1, "exactitud": 0.3333}
          and e["confusiones"] == [["b", "a", 2]], f"exactitud() de 4 fotos de prueba: {e}")
    ref = {"fotos": [{"ruta": "x", "logits": [1.0, 2.0]}, {"ruta": "y", "logits": [3.0, 0.5]}]}
    pa = sin_hacer(ex.paridad, {"x": [1.0, 2.25], "y": [0.0, 0.6]}, ref)
    exige(pa == {"fotos": 2, "dmax": 3.0, "top1_iguales": 1}, f"paridad() de prueba: {pa}; se esperaba 2 fotos, dmax 3.0 y 1 con el mismo top1")
    try:
        sin_hacer(ex.paridad, {"x": [1.0, 2.0]}, ref)
        raise Falla("paridad() con una foto que falta tiene que lanzar ValueError (si no, la paridad «pasa» con menos fotos)")
    except ValueError:
        pass
    a = sin_hacer(ex.acuerdo, [{"ruta": "x", "top1": 1}, {"ruta": "y", "top1": 2}], [{"ruta": "x", "top1": 1}, {"ruta": "y", "top1": 0}])
    exige(a == {"fotos": 2, "iguales": 1, "acuerdo": 0.5, "distintas": ["y"]}, f"acuerdo() de prueba: {a}")
    le = sin_hacer(ex.leer_evaluar, sec(mo, LABORATORIO / "evaluar-fp16.txt"))
    exige(le["precision"] == "fp16" and le["limite"] == 0 and len(le["predicciones"]) == 1601 and len(le["paridad_engine"]) == 32
          and len(le["paridad"]) == 32 and len(le["preprocesado"]) == 32 and le["versiones"].get("pillow") == "8.4.0" and le["motor_sha256"],
          lambda: f"leer_evaluar() de evaluar-fp16: {le['precision']}, límite {le['limite']}, {len(le['predicciones'])} predicciones, "
                  f"{len(le['paridad_engine'])}/{len(le['paridad'])} de paridad, versiones {le['versiones']}")
    p0 = le["predicciones"][0]
    exige(set(p0) == {"ruta", "label", "top1", "logit", "ms_pre", "ms_inf"} and isinstance(p0["top1"], int) and isinstance(p0["ms_inf"], float),
          f"leer_evaluar(): cada predicción con ruta, label y top1 (int), logit, ms_pre y ms_inf (float): {p0}")
    corta = sin_hacer(ex.leer_evaluar, sec(mo, VARIANTES / "evaluar-fp32-corta.txt"))
    exige(corta["limite"] == 50 and len(corta["predicciones"]) == 50, f"leer_evaluar() de evaluar-fp32-corta: límite {corta['limite']}")
    exige(EXACTITUD.exists(), "falta exactitud.json: python3 pipeline/exactitud.py")
    hecho = json.loads(EXACTITUD.read_text())
    nuevo = sin_hacer(ex.todo, c)
    exige(hecho["huellas"] == nuevo["huellas"], "exactitud.json no es de las capturas que hay hoy en entrada/: python3 pipeline/exactitud.py")
    exige(hecho == nuevo, "exactitud.json no es lo que da exactitud.py hoy: python3 pipeline/exactitud.py")
    malos = [p for p, e in hecho["por_precision"].items() if not e["paridad_engine"]["ok"]]
    exige(not malos, lambda: "la paridad del engine no pasa en " + ", ".join(f"{p} (dmax {hecho['por_precision'][p]['paridad_engine']['dmax']} > "
                                                                            f"{hecho['por_precision'][p]['paridad_engine']['umbral']})" for p in malos)
                             + ": el engine no da lo que da PyTorch con los mismos tensores")
    partes = []
    for p, e in hecho["por_precision"].items():
        ex_ = f"{e['exactitud']:.2%}" if e["exactitud"] is not None else "sin exactitud (ImageNet)"
        partes.append(f"{p} {ex_}, paridad {e['paridad_engine']['dmax']}")
    return " · ".join(partes) + (" (MUESTRAS)" if hecho["muestra"] else "")


def check_tabla() -> str:
    c = caso()
    mo, ex, tb = modulo("motores"), modulo("exactitud"), modulo("tabla")

    def decide(cambios: dict) -> tuple[list, dict]:
        arch = {n: LABORATORIO / f"{n}.txt" for n in CAPTURAS} | {n: VARIANTES / f"{v}.txt" for n, v in cambios.items()}
        m = sin_hacer(mo.todo, c, arch)
        e = sin_hacer(ex.todo, c, arch, CONTRATO_MUESTRA)
        filas = [sin_hacer(tb.fila, p, m, e, c) for p in PRECISIONES]
        return filas, sin_hacer(tb.decidir, filas, c)

    filas, d = decide({})
    f = {x["precision"]: x for x in filas}
    exige(f["fp32"]["valida"] and f["fp16"]["valida"] and not f["int8"]["valida"] and any("INT8" in m for m in f["int8"]["motivos"]),
          lambda: f"fila() con las muestras: fp32 {f['fp32']['motivos']}, fp16 {f['fp16']['motivos']}, int8 {f['int8']['motivos']}; se esperaba "
                  "fp32 y fp16 válidas e int8 no (con un motivo que diga «INT8»)")
    exige(cerca(f["fp16"]["fps_punta"], round(1000 / f["fp16"]["ms_total"], 1), 1e-9) and f["fp16"]["ms_total"] < f["fp32"]["ms_total"],
          f"fila(): fps_punta = 1000 / ms_total ({f['fp16']['fps_punta']} con {f['fp16']['ms_total']} ms)")
    exige(d["elegida"] == "fp16" and d["cumple"]["fps"] and d["cumple"]["latencia"] and "int8" in d["descartadas"],
          lambda: f"decidir() con las muestras: elegida {d['elegida']}, cumple {d['cumple']}, descartadas {list(d['descartadas'])}; "
                  "se esperaba fp16, que cumple las dos metas, con int8 descartada")
    filas, d = decide({"medir-fp16": "medir-fp16-5w"})
    m16 = next(x for x in filas if x["precision"] == "fp16")
    exige(not m16["valida"] and any("5W" in m for m in m16["motivos"]) and d["elegida"] == "fp32" and d["cumple"]["fps"] is False,
          lambda: f"con medir-fp16 en 5W: fp16 {m16['motivos']}, elegida {d['elegida']}, cumple {d['cumple']}; se esperaba fp16 fuera por «5W» "
                  "y fp32 elegida, sin llegar a los 15 FPS")
    filas, d = decide({"evaluar-fp16": "evaluar-fp16-bgr"})
    exige(d["elegida"] == "fp32" and "fp16" in d["descartadas"] and "punto" in d["descartadas"]["fp16"],
          f"con evaluar-fp16 en BGR: elegida {d['elegida']}, descartadas {d['descartadas']}; se esperaba fp16 descartada por los puntos que pierde")
    filas, d = decide({"evaluar-fp32": "evaluar-fp32-corta"})
    exige(d["elegida"] is None and any("--limite" in m for m in next(x for x in filas if x["precision"] == "fp32")["motivos"]),
          f"con evaluar-fp32 corta: elegida {d['elegida']}, descartadas {d['descartadas']}; sin una fp32 completa no hay contra qué comparar")
    exige(TABLA.exists(), "falta tabla.json: python3 pipeline/tabla.py")
    t = json.loads(TABLA.read_text())
    exige(t["huellas"] == {"motores.json": sha256_de(MOTORES), "exactitud.json": sha256_de(EXACTITUD)},
          "tabla.json no es de motores.json y exactitud.json de hoy: python3 pipeline/tabla.py")
    hoy = [sin_hacer(tb.fila, p, json.loads(MOTORES.read_text()), json.loads(EXACTITUD.read_text()), c) for p in PRECISIONES]
    exige(t["filas"] == hoy and t["decision"] == sin_hacer(tb.decidir, hoy, c), "tabla.json no es lo que da tabla.py hoy: python3 pipeline/tabla.py")
    malas = [f"{x['precision']}: {'; '.join(x['motivos'])}" for x in t["filas"] if x["precision"] in lista(c["PRECISIONES"]) and not x["valida"]]
    exige(not malas, lambda: "no compiten:\n    " + "\n    ".join(malas))
    return "muestras: fp16 elegida · en 5W, fp16 fuera · en BGR, fp16 pierde exactitud · evaluación corta, sin referencia · la tuya: " + \
           f"{t['decision']['elegida']}" + (" (MUESTRAS)" if t["muestra"] else "")


def check_listo() -> str:
    exige(DECISION.exists(), "falta decision.json: python3 pipeline/tabla.py (solo se escribe si alguna precisión gana)")
    d = json.loads(DECISION.read_text())
    exige(d["huella_tabla"] == sha256_de(TABLA), "decision.json es de otra tabla.json: python3 pipeline/tabla.py")
    m = json.loads(MOTORES.read_text())
    k = m["construcciones"].get(d["precision"]) or {}
    exige(d["engine_sha256"] == k.get("engine_sha256"), "decision.json habla de otro engine que el de construir: python3 pipeline/tabla.py")
    cu = d["cumple"]
    exige(cu["fps"] and cu["latencia"], f"{d['precision']} no llega a la meta del caso: {cu['fps_punta']} FPS (≥ {cu['fps_meta']}) y p99 "
                                         f"{cu['ms_total_p99']} ms (≤ {cu['lat_meta_ms']}). Revisa tabla.md: ¿modo MAXN? ¿escritorio apagado?")
    de = "con MUESTRAS" if d["muestra"] else "tu Jetson"
    return f"{de}: {d['precision']} a {d['fps_punta']} FPS (p99 {d['ms_total_p99']} ms) → lista para la estación 3"


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "contrato": check_contrato, "capturas": check_capturas, "construir": check_construir,
          "medir": check_medir, "exactitud": check_exactitud, "tabla": check_tabla, "listo": check_listo}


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
