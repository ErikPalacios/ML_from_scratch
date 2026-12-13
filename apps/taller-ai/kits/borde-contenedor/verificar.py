"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python3 verificar.py                       # todos
    python3 verificar.py imagen arranques      # algunos

Corre en tu Mac, solo con Python (3.10 o más nuevo, sin paquetes). No corre Docker: revisa lo que dejaron tus scripts. Lo que
corre en la Jetson y en el contenedor (jetson/, imagen/arranque.py) no lo corre: revisa que esté escrito para el Python 3.6 de
JetPack y que no haya perdido sus guardas (el Dockerfile por digest y sin engine ni CUDA dentro, el volumen, daemon.json
fusionado y no sobrescrito). Prueba tu código con las muestras de mundo/muestras/ (el laboratorio y 4 variantes que salen mal
a propósito) y revisa que imagen-revisada.json, arranques.json, contenedor.json y decision.json salgan de lo que tienes hoy en
entrada/.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (ARRANQUES, CAPTURAS_JETSON, CAPTURAS_MAC, CONTENEDOR, CSV_JETPACK, DAEMON_FABRICA, DECISION, ENTRADA,  # noqa: E402
                         ESTACION4, IMAGEN_DIR, IMAGEN_JSON, IMAGEN_REVISADA, LABORATORIO, SCRIPTS_PY36, SCRIPTS_SH, VARIANTES,
                         captura, caso, es_muestra, kv, leer_texto, secciones, sha256_de)

CASO = {"PLATAFORMA": "linux/arm64", "TRT_VERSION_ESPERADA": "8.2", "OPSET_MAX": 13, "PRECISION": "fp16", "LADO": 224,
        "WORKSPACE_MIB": 1024, "MARGEN_MB": 300, "MEMORIA_PASO_MB": 64, "REGISTRO_IMAGEN": "registry:3",
        "BASE_DIGEST": "sha256:a374d81695f172fcda9da8db23f60d8bc35948762f71f3ee69564b4f6be5ef1c"}
POR_QUE = {
    "PLATAFORMA": "la Jetson Nano es ARM de 64 bits (aarch64): Docker la llama linux/arm64",
    "TRT_VERSION_ESPERADA": "JetPack 4.6.1 trae TensorRT 8.2.1 (8.2.1.8; 4.6.3+ trae 8.2.1.9): se compara por prefijo",
    "OPSET_MAX": "TensorRT 8.2 lee ONNX hasta el opset 13 sin sorpresas (estación 2)",
    "PRECISION": "la estación 2 eligió fp16",
    "LADO": "la entrada del modelo: 224 × 224 (estación 4 de «Tu GPU en casa»)",
    "WORKSPACE_MIB": "el engine de la estación 2 se construyó con --workspace=1024",
    "MARGEN_MB": "el margen de memoria de la estación 4",
    "MEMORIA_PASO_MB": "el límite de memoria se redondea a 64 MB",
    "REGISTRO_IMAGEN": "registry:3 es la imagen oficial de hoy (registry:2 está congelada desde 2025)",
    "BASE_DIGEST": "el digest de nvcr.io/nvidia/l4t-base:r32.7.1 (el registro lo da sin cuenta, 2026-12-13)",
}
COPIAS = {"camara/camara.py": "CAMARA_SHA256", "camara/gst.py": "GST_SHA256", "camara/captura.py": "CAPTURA_SHA256",
          "camara/caso.env": "CASO_CAMARA_SHA256", "camara/motor.py": "MOTOR_SHA256", "camara/preprocess.py": "PREPROCESS_SHA256"}
PY37_KW = {("run", "capture_output"): "3.7", ("run", "text"): "3.7", ("check_output", "text"): "3.7", ("Popen", "text"): "3.7"}
PY37_IMPORT = {"dataclasses": "3.7", "contextvars": "3.7", "importlib.resources": "3.7", "graphlib": "3.9", "zoneinfo": "3.9", "tomllib": "3.11"}
PY37_ATTR = {"perf_counter_ns": "3.7", "time_ns": "3.7", "monotonic_ns": "3.7", "process_time_ns": "3.7", "fromisoformat": "3.7",
             "breakpoint": "3.7", "isascii": "3.7", "removeprefix": "3.9", "removesuffix": "3.9", "ThreadingHTTPServer": "3.7"}
GUARDAS = {"imagen/arranque.py": (("os.rename(", "el engine se escribe a un temporal y se renombra: un corte a la mitad no deja un engine roto con el nombre bueno"),
                                  ("os.fsync(", "y se baja a la microSD antes de renombrar"),
                                  ("ALTO_GPU, ALTO_TENSORRT, ALTO_CONTRATO, ALTO_MEMORIA, ALTO_ENGINE = 3,", "sin GPU se detiene con «### alto» y el código 3 (lo que esperan correr.sh y las capturas)"),
                                  ("llave_engine(", "el engine se reusa solo si su llave (ONNX, TensorRT, GPU, precisión…) es la misma")),
           "jetson/correr.sh": (('--runtime "$RUNTIME"', "sin --runtime nvidia no llega ni la GPU, ni CUDA, ni TensorRT"),
                                ('"$VOL:/motores"', "sin el volumen el engine se pierde con el contenedor y cada arranque vuelve a construir (minutos)"),
                                ("/tmp/argus_socket", "la cámara CSI: el socket de nvargus-daemon")),
           "jetson/daemon_json.py": (("json.loads(json.dumps(antes))", "fusiona: parte de lo que ya tiene daemon.json (el runtime de NVIDIA)"),
                                     ("respaldar(ruta)", "guarda un respaldo antes de cambiarlo"),
                                     ("os.rename(tmp, ruta)", "escribe de un jalón: nunca un daemon.json a medias"))}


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


def cerca(a, b, tol=0.15) -> bool:
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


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
            malos.append(f"línea {n.lineno}: .{n.attr} llegó en Python {PY37_ATTR[n.attr]}: en 3.6 truena con AttributeError")
        if isinstance(n, ast.Call):
            fn = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            for kw in n.keywords:
                if (fn, kw.arg) in PY37_KW:
                    malos.append(f"línea {n.lineno}: {fn}(…, {kw.arg}=…) es de Python {PY37_KW[(fn, kw.arg)]}: en 3.6 usa stdout=subprocess.PIPE "
                                 "y universal_newlines=True")
        if isinstance(n, ast.JoinedStr) and re.search(r"\{[^{}]*[^=!<>]=\s*(![rsa])?(:[^{}]*)?\}", ast.get_source_segment(src, n) or ""):
            malos.append(f"línea {n.lineno}: f\"{{x=}}\" es de Python 3.8")
    return malos


def sin_comentarios(texto: str) -> str:
    return "\n".join(l for l in texto.splitlines() if not l.lstrip().startswith("#"))


def d4() -> dict:
    p = ESTACION4 / "decision.json"
    exige(p.exists(), "falta entrada/estacion4/decision.json: cópiala de la estación 4 (~/dojo-b4/decision.json)")
    d = json.loads(p.read_text())
    exige(d.get("esquema") == "borde/memoria v1", f"entrada/estacion4/decision.json no es la de la estación 4 (esquema {d.get('esquema')})")
    return d


def imagen_json() -> dict:
    exige(IMAGEN_JSON.exists(), "falta entrada/imagen.json: bash mac/inspeccionar.sh (después de mac/construir.sh)")
    d = json.loads(IMAGEN_JSON.read_text())
    exige(d.get("esquema") == "borde/imagen v1", f"entrada/imagen.json: esquema {d.get('esquema')} (lo escribe mac/inspeccionar.sh)")
    return d


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo en tu Mac")
    lab = sorted(p.name for p in LABORATORIO.glob("*") if p.is_file())
    exige(len(lab) == 20 and (LABORATORIO / "estacion4" / "decision.json").exists() and len(list(VARIANTES.iterdir())) == 4,
          f"mundo/muestras/ cambió: {len(lab)} archivos en el laboratorio, {len(list(VARIANTES.iterdir()))} variantes (el kit trae 20, la "
          "decisión de la estación 4 y 4 variantes)")
    c = caso()
    for k, v in CASO.items():
        exige(str(c.get(k)) == str(v), f"caso.env: {k}={c.get(k)}, y el laboratorio usa {v}: {POR_QUE[k]}")
    for rel, clave in COPIAS.items():
        exige(sha256_de(IMAGEN_DIR / rel) == c[clave], f"imagen/{rel} no es la copia byte por byte de su estación ({clave} de caso.env): "
                                                       "no se edita; las opciones las pasa arranque.py")
    csvs = sorted(p.name for p in CSV_JETPACK.glob("*.csv"))
    exige(csvs == ["cuda.csv", "cudnn.csv", "l4t.csv", "tensorrt.csv", "visionworks.csv"], f"mundo/csv-jetpack461/: {csvs}")
    fabrica = json.loads(DAEMON_FABRICA.read_text())
    exige(fabrica.get("runtimes", {}).get("nvidia", {}).get("path") == "nvidia-container-runtime", "mundo/daemon-json-jetpack461.json cambió")
    d4()
    return (f"Python {sys.version.split()[0]} · 21 muestras (12 REALES de la Mac) y 4 variantes · las 6 copias byte por byte · 5 .csv de "
            "JetPack 4.6.1 · la decisión de la estación 4")


def check_scripts() -> str:
    for p in SCRIPTS_PY36:
        b = p.read_bytes()
        exige(b"\r" not in b, f"{p.relative_to(RAIZ)}: saltos de Windows (CRLF); la Jetson quiere los de Linux (LF)")
        exige(b.startswith(b"#!/usr/bin/env python3\n") or p.name == "arranque.py", f"{p.relative_to(RAIZ)}: empieza con «#!/usr/bin/env python3»")
        malos = py36(p)
        exige(not malos, lambda: f"{p.relative_to(RAIZ)} no corre en el Python 3.6 de JetPack:\n    " + "\n    ".join(malos))
    for p in SCRIPTS_SH:
        b = p.read_bytes()
        exige(b"\r" not in b and b.startswith(b"#!/usr/bin/env bash\n"), f"{p.relative_to(RAIZ)}: «#!/usr/bin/env bash» y saltos de Linux (LF)")
    c = caso()
    df = sin_comentarios((IMAGEN_DIR / "Dockerfile").read_text())
    m = re.search(r"^ARG BASE=(\S+)", df, re.M)
    exige(m and m.group(1) == f"{c['BASE_IMAGEN']}@{c['BASE_DIGEST']}" and re.search(r"^FROM \$\{BASE\}\s*$", df, re.M),
          f"imagen/Dockerfile: la base va por digest (ARG BASE={c['BASE_IMAGEN']}@{c['BASE_DIGEST'][:19]}… y FROM ${{BASE}}); hoy: "
          f"{m.group(1) if m else 'sin ARG BASE'}. Un tag (r32.7.1) es un nombre que se puede mover; el digest es el contenido")
    copias = re.findall(r"^(?:COPY|ADD)\s+(.+)$", df, re.M)
    exige(not any(".engine" in x for x in copias), "imagen/Dockerfile copia un .engine: un engine es de UNA Jetson y UN TensorRT; se construye "
                                                    "en el primer arranque, en el volumen /motores")
    exige(not re.search(r"(cuda-|libcudart|libnvinfer|tensorrt|libcudnn|nvidia-l4t-cuda)", df, re.I),
          "imagen/Dockerfile instala o copia CUDA/TensorRT/cuDNN: en JetPack 4 los monta el runtime de NVIDIA desde la Jetson (los .csv); "
          "dentro de la imagen pesan cientos de MB y chocan con los del host")
    exige("NVIDIA_VISIBLE_DEVICES" not in df, "imagen/Dockerfile toca NVIDIA_VISIBLE_DEVICES: l4t-base trae «all»; sin eso el runtime no monta nada")
    exige("--start-interval" not in df, "imagen/Dockerfile: HEALTHCHECK --start-interval pide Docker 25+; la Jetson tiene 20.10")
    ign = (IMAGEN_DIR / ".dockerignore").read_text()
    exige("*.engine" in ign, "imagen/.dockerignore ya no deja fuera los *.engine")
    for rel, guardas in GUARDAS.items():
        codigo = sin_comentarios((RAIZ / rel).read_text())
        for g, porque in guardas:
            exige(g in codigo, f"{rel} perdió «{g}»: {porque}")
    with tempfile.TemporaryDirectory() as tmp:
        dj = Path(tmp) / "daemon.json"
        dj.write_text(DAEMON_FABRICA.read_text())
        r = subprocess.run([sys.executable, str(RAIZ / "jetson" / "daemon_json.py"), "--archivo", str(dj), "--agregar", "10.0.0.1:5005"],
                           capture_output=True, text=True)
        nuevo = json.loads(dj.read_text()) if dj.exists() else {}
        exige(r.returncode == 0 and nuevo.get("runtimes", {}).get("nvidia") and "10.0.0.1:5005" in nuevo.get("insecure-registries", []),
              f"jetson/daemon_json.py --agregar sobre el daemon.json de fábrica dejó {nuevo}: tiene que FUSIONAR (quedarse con «runtimes»: "
              "{\"nvidia\": …} y agregar insecure-registries). Sin el runtime, --runtime nvidia deja de existir")
        exige(len(list(Path(tmp).glob("daemon.json.dojo-*"))) == 1, "jetson/daemon_json.py no dejó su respaldo (daemon.json.dojo-<fecha>)")
    return (f"{len(SCRIPTS_PY36)} scripts para Python 3.6 · {len(SCRIPTS_SH)} de bash con saltos de Linux · base por digest, sin engine ni "
            "CUDA dentro · el volumen y el runtime en correr.sh · daemon.json fusionado con respaldo")


def check_imagen() -> str:
    c = caso()
    im = modulo("imagen")
    lab = json.loads((LABORATORIO / "imagen.json").read_text())
    r = sin_hacer(im.revisar, lab, c)
    exige(r["ok"] and not r["problemas"] and r["nvidia_visible"] == "all" and r["sospechosos_nuevos"] == [],
          lambda: f"revisar() de la imagen del laboratorio (REAL): {r['problemas']}; se esperaba sin problemas (lo que trae la base no cuenta)")
    a = sin_hacer(im.revisar, json.loads((VARIANTES / "imagen-amd64.json").read_text()), c)
    exige(not a["ok"] and any("exec format error" in p for p in a["problemas"]),
          f"revisar() de la variante amd64: {a['problemas']}; se esperaba el problema de la arquitectura (con «exec format error»)")
    e = sin_hacer(im.revisar, json.loads((VARIANTES / "imagen-engine.json").read_text()), c)
    exige(not e["ok"] and any(x.endswith(".engine") for x in e["sospechosos_nuevos"]),
          f"revisar() de la variante con engine: sospechosos_nuevos {e['sospechosos_nuevos']}; se esperaba el .engine que agregó el Dockerfile")
    v = sin_hacer(im.viaje, lab, c)
    propias = [x for x in lab["capas"] if not x["de_la_base"] and x["bytes"]]
    codigo = [x for x in propias if "arranque.py" in x["creada_por"]][-1]
    exige(cerca(v["gz_mb"], lab["save"]["gz_bytes"] / 1e6, 0.11) and cerca(v["actualizacion_codigo_kb"], codigo["bytes"] / 1e3, 0.11)
          and v["modelo_antes_que_codigo"] is True and cerca(v["capa_modelo_mb"], max(x["bytes"] for x in propias) / 1e6, 0.11),
          f"viaje() del laboratorio: {v}; se esperaban {lab['save']['gz_bytes'] / 1e6:.1f} MB la primera vez y {codigo['bytes'] / 1e3:.1f} KB "
          "de una actualización de código (la capa de arranque.py), con el modelo antes que el código")
    exige(IMAGEN_REVISADA.exists(), "falta imagen-revisada.json: python3 pipeline/imagen.py")
    hecho = json.loads(IMAGEN_REVISADA.read_text())
    nuevo = sin_hacer(im.todo, c)
    exige(hecho["huella_imagen_json"] == sha256_de(IMAGEN_JSON), "imagen-revisada.json no es de la entrada/imagen.json de hoy: python3 pipeline/imagen.py")
    exige(hecho == nuevo, "imagen-revisada.json no es lo que da imagen.py hoy (¿cambió tu código o caso.env?): python3 pipeline/imagen.py")
    exige(hecho["ok"], lambda: "tu imagen tiene problemas: " + "; ".join(hecho["problemas"]))
    return (f"muestras: la REAL sin problemas, amd64 y con engine atrapadas · la tuya: {hecho['etiqueta']} {hecho['arquitectura']}, "
            f"{hecho['mb']:,.0f} MB, {hecho['viaje']['gz_mb']} MB la primera vez y {hecho['viaje']['actualizacion_codigo_kb']} KB por actualización"
            + ("" if hecho["real"] else " (MUESTRA)"))


def check_mac() -> str:
    reales = 0
    for n, cab in CAPTURAS_MAC.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt: córrelo en tu Mac (la página dice con qué script)")
        t = leer_texto(p)
        exige(t.startswith(cab) and "\n### fin" in t, f"entrada/{n}.txt no empieza con «{cab}» o no tiene «### fin»")
        reales += sha256_de(p) != sha256_de(LABORATORIO / f"{n}.txt")
    s = secciones(leer_texto(captura("construir")))
    exige(s.get("codigo") == ["0"] and kv(s["imagen"]).get("arquitectura") == "arm64", f"construir.txt: código {s.get('codigo')}, "
                                                                                       f"arquitectura {kv(s.get('imagen', [])).get('arquitectura')}")
    s = secciones(leer_texto(captura("mac-arranque")))
    exige(kv(s.get("alto", [])).get("codigo") == "3" and kv(s.get("docker", [])).get("codigo") == "3",
          "mac-arranque.txt: sin GPU de NVIDIA arranque.py tiene que parar con «### alto» código 3, y docker terminar con 3")
    t = leer_texto(captura("mac-runtime"))
    exige(kv(secciones(t).get("docker", [])).get("codigo") == "125" and "runtime name: nvidia" in t,
          "mac-runtime.txt: --runtime nvidia en la Mac tiene que fallar antes de arrancar (código 125, «unknown or invalid runtime name: nvidia»)")
    s = secciones(leer_texto(captura("respaldo")))
    exige(kv(s.get("contenido", [])).get("config_id", "").startswith("sha256:") and kv(s.get("save", [])).get("sha256"),
          "respaldo.txt: sin el ID de la base o el sha256 de tu copia")
    t = leer_texto(captura("viejo"))
    s = secciones(t)
    exige("servidor 20.10." in "\n".join(s.get("version", [])), f"viejo.txt: el Docker viejo no es un 20.10 ({s.get('version')})")
    checks = {"cargar": ("igual", "si"), "correr": ("codigo", "3"), "jalar-sin-insecure": ("codigo", "1"), "jalar": ("codigo", "0")}
    for sec, (k, v) in checks.items():
        exige(kv(s.get(sec, [])).get(k) == v, f"viejo.txt «### {sec}»: {k} {kv(s.get(sec, [])).get(k)}; se esperaba {v}")
    exige("HTTP response to HTTPS client" in "\n".join(s["jalar-sin-insecure"]), "viejo.txt: sin insecure-registries el pull debe fallar por HTTP")
    exige(any("nvidia" in l for l in s.get("sighup", []) if l.startswith("Runtimes")), "viejo.txt: después del SIGHUP el runtime nvidia se perdió")
    exige(any(l.startswith("sigue running") for l in s.get("sighup", [])), "viejo.txt: el contenedor que corría no siguió vivo después del SIGHUP")
    return (f"construir (arm64), el «### alto» 3 de la Mac, --runtime nvidia → 125, la copia de la base, el registro y el Docker 20.10 "
            f"(load, run, pull con y sin insecure-registries, SIGHUP) · {reales} de 6 capturas son tuyas, las demás las REALES del kit")


def check_capturas() -> str:
    muestras = 0
    for n, cab in CAPTURAS_JETSON.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt: córrelo (la hoja de corrida de la página) y bash mac/traer.sh")
        t = leer_texto(p)
        exige(t.startswith(cab), f"entrada/{n}.txt no empieza con «{cab}»: ¿es la salida del script?")
        exige("\n### fin" in t, f"entrada/{n}.txt no tiene «### fin»: el script no terminó o se cortó al copiarlo")
        muestras += es_muestra(t)
    s = secciones(leer_texto(captura("preparar")))
    exige(any("nvidia" in l for l in s.get("info", []) if l.startswith("Runtimes")), "preparar.txt: docker info no muestra el runtime nvidia")
    exige('"nvidia"' in "\n".join(s.get("daemon-json", [])), "preparar.txt: /etc/docker/daemon.json ya no tiene el runtime nvidia")
    exige(kv(s.get("revisar", [])).get("problemas") == "0", lambda: "preparar.sh encontró problemas: " + "; ".join(l for l in s["revisar"] if l.startswith("✗")))
    img = imagen_json()
    a1 = secciones(leer_texto(captura("arranque-1")))
    onnx = img["imagen"]["labels"].get("dojo.onnx.sha256")
    exige(kv(a1.get("contrato", [])).get("onnx_sha256") == onnx,
          "arranque-1.txt habla de otro ONNX que tu imagen (imagen.json, dojo.onnx.sha256): ¿la Jetson corre otra imagen?")
    exige(kv(a1.get("docker", [])).get("imagen") == img["imagen"].get("config_id"),
          "arranque-1.txt corrió otra imagen (su ID no es el config_id de imagen.json): manda la de hoy (mac/mandar.sh o el registro)")
    g = kv(a1.get("gpu", []))
    exige((g.get("tensorrt") or "").startswith("8.2") and g.get("compute_capability") == "5.3",
          f"arranque-1.txt: TensorRT {g.get('tensorrt')}, compute capability {g.get('compute_capability')}: no es la Nano con JetPack 4.6.1")
    de = "con MUESTRAS" if muestras else "de tu Jetson"
    return f"{len(CAPTURAS_JETSON)} capturas {de} ({muestras} MUESTRA) · runtime nvidia y daemon.json sano · la misma imagen y el mismo ONNX"


def check_arranques() -> str:
    c = caso()
    ar = modulo("arranques")
    a1 = sin_hacer(ar.leer, leer_texto(LABORATORIO / "arranque-1.txt"))
    exige(a1["estado"] == "construido" and cerca(a1["s_arranque"], 446.53, 0.01) and a1["tensorrt"] == "8.2.1.8" and a1["cc"] == "5.3"
          and len(a1["llave"] or "") == 12 and a1["codigo"] == 0 and a1["oom"] is False,
          f"leer() de la muestra arranque-1: { {k: a1.get(k) for k in ('estado', 's_arranque', 'tensorrt', 'cc', 'llave', 'codigo', 'oom')} }; "
          "se esperaba construido, s_arranque 446.53, TensorRT 8.2.1.8, cc 5.3, llave de 12, código 0")
    a2 = sin_hacer(ar.leer, leer_texto(LABORATORIO / "arranque-2.txt"))
    sin = sin_hacer(ar.leer, leer_texto(LABORATORIO / "arranque-sin-runtime.txt"))
    mac = sin_hacer(ar.leer, leer_texto(LABORATORIO / "mac-arranque.txt"))
    exige(a2["estado"] == "reusado" and a2["llave"] == a1["llave"] and sin["alto"] == 3 and sin["codigo"] == 3 and mac["alto"] == 3,
          f"leer(): arranque-2 {a2['estado']} llave {a2['llave']}, sin-runtime alto {sin['alto']} código {sin['codigo']}, mac alto {mac['alto']}")
    r = sin_hacer(ar.comparar, a1, a2, sin, mac, c)
    exige(not r["problemas"] and cerca(r["ahorro_s"], 446.53 - 4.71, 0.11), f"comparar() de las muestras: {r}; se esperaba sin problemas y ≈ 441.8 s de ahorro")
    sv = sin_hacer(ar.leer, leer_texto(VARIANTES / "arranque-2-sin-volumen.txt"))
    r = sin_hacer(ar.comparar, a1, sv, sin, mac, c)
    exige(any("volumen" in p for p in r["problemas"]), f"comparar() con la variante sin volumen: {r['problemas']}; se esperaba el problema del volumen")
    exige(ARRANQUES.exists(), "falta arranques.json: python3 pipeline/arranques.py")
    hecho = json.loads(ARRANQUES.read_text())
    nuevo = sin_hacer(ar.todo, c)
    exige(hecho == nuevo, "arranques.json no es lo que da arranques.py con las capturas de hoy: python3 pipeline/arranques.py")
    exige(hecho["ok"], lambda: "los arranques tienen problemas: " + "; ".join(hecho["problemas"]))
    p, s = hecho["primero"], hecho["segundo"]
    return (f"muestras y la variante sin volumen · la tuya: el primero construye en {p['s_arranque']} s, el segundo reusa en {s['s_arranque']} s "
            f"({hecho['veces_mas_rapido']}×), sin runtime para con el código 3" + (" (MUESTRAS)" if hecho["muestra"] else ""))


def check_contenedor() -> str:
    c = caso()
    co = modulo("contenedor")
    s = sin_hacer(co.sobrecosto, leer_texto(LABORATORIO / "sobrecosto.txt"), c)
    exige(cerca(s["fps_fuera"], 18.8, 0.01) and cerca(s["fps_dentro"], 18.69, 0.01) and cerca(s["pct"], 0.6, 0.11) and s["pico_mb"] == 812
          and s["oom"] is False and not s["problemas"],
          f"sobrecosto() de la muestra: { {k: s.get(k) for k in ('fps_fuera', 'fps_dentro', 'pct', 'pico_mb', 'oom', 'problemas')} }; se esperaba "
          "18.8 → 18.69 FPS (0.6 %), pico 812 MB, sin OOM")
    o = sin_hacer(co.sobrecosto, leer_texto(VARIANTES / "sobrecosto-oom.txt"), c)
    exige(o["oom"] is True and any("OOM" in p or "memoria" in p for p in o["problemas"]),
          f"sobrecosto() de la variante con --memory 512m: oom {o['oom']}, {o['problemas']}; se esperaba el OOM")
    m = sin_hacer(co.limite, 812, 2215.2, c)
    exige(m == {"limite_mb": 1152, "tope_mb": 3027.2, "cabe": True}, f"limite(812, 2215.2): {m}; se esperaba 812 + 300 = 1112 → 1152 (pasos de 64), "
                                                                       "tope 2215.2 + 812 = 3027.2")
    m = sin_hacer(co.limite, 2900, 100, c)
    exige(m["cabe"] is False, f"limite(2900, 100): {m}; un límite de 3264 MB no cabe en 3000")
    exige(CONTENEDOR.exists(), "falta contenedor.json: python3 pipeline/contenedor.py")
    hecho = json.loads(CONTENEDOR.read_text())
    nuevo = sin_hacer(co.todo, c)
    exige(hecho == nuevo, "contenedor.json no es lo que da contenedor.py hoy: python3 pipeline/contenedor.py (después de imagen.py y arranques.py)")
    exige(hecho["ok"], lambda: "el contenedor tiene problemas: " + "; ".join(hecho["problemas"]))
    exige("--runtime" in hecho["docker_run"] and f"{c['VOLUMEN']}:/motores" in hecho["docker_run"],
          f"el docker run de la banda no trae --runtime nvidia o el volumen: {hecho['docker_run']}")
    sb = hecho["sobrecosto"]
    return (f"muestras y la variante OOM · la tuya: {sb['fps_fuera']} → {sb['fps_dentro']} FPS ({sb['pct']} %), límite {hecho['memoria']['limite_mb']} MB"
            + (" (MUESTRAS)" if hecho["muestra"] else ""))


def check_listo() -> str:
    c = caso()
    exige(DECISION.exists(), "falta decision.json: python3 pipeline/contenedor.py")
    d = json.loads(DECISION.read_text())
    exige(d.get("esquema") == "borde/contenedor v1", f"decision.json: esquema {d.get('esquema')}")
    exige(d["huellas"] == {"imagen-revisada.json": sha256_de(IMAGEN_REVISADA), "arranques.json": sha256_de(ARRANQUES),
                           "contenedor.json": sha256_de(CONTENEDOR)},
          "decision.json es de otros imagen-revisada.json, arranques.json o contenedor.json: python3 pipeline/contenedor.py")
    img = imagen_json()
    exige(d["config_id"] == img["imagen"].get("config_id") and d["base_digest"] == c["BASE_DIGEST"],
          "decision.json habla de otra imagen o de otra base: python3 pipeline/imagen.py y pipeline/contenedor.py")
    exige(d["memoria_mb"] and d["s_reuso"] is not None and d["s_reuso"] <= c["ARRANQUE_REUSO_MAX_S"] and d["sobrecosto_pct"] <= c["SOBRECOSTO_FPS_MAX_PCT"],
          f"decision.json no llega: límite {d['memoria_mb']} MB, reuso {d['s_reuso']} s, sobrecosto {d['sobrecosto_pct']} %")
    de = "con MUESTRAS" if d["muestra"] else "tu Jetson"
    envio = " y ".join(k for k, v in d["envio"].items() if v) or "—"
    return (f"{de}: {d['imagen']} ({d['plataforma']}) · primer arranque {d['s_primer_arranque']} s, después {d['s_reuso']} s · "
            f"--memory {d['memoria_mb']}m · {d['sobrecosto_pct']} % de sobrecosto · llegó por {envio} → lista para las estaciones 6 y 7")


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "imagen": check_imagen, "mac": check_mac, "capturas": check_capturas,
          "arranques": check_arranques, "contenedor": check_contenedor, "listo": check_listo}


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
            print(f"{'✓' if ok else '✗'} {i:<11} {msg}", flush=True)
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
