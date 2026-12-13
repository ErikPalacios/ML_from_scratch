"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/ (y carpetas
temporales para las pruebas de las ranuras y del supervisor).

    python3 verificar.py                       # todos
    python3 verificar.py lazo paquete          # algunos

Corre en tu Mac, solo con Python (3.10 o más nuevo, sin paquetes). No corre Docker ni la Jetson: corre ranuras.py y el
supervisor (servicio_ota.py) con engines falsos y carpetas en lugar de volúmenes, revisa que el código de la imagen siga
escrito para el Python 3.6 de JetPack, prueba TU código (pipeline/) con casos de números conocidos y revisa que paquete.json,
lazo.json y decision.json salgan de lo que tienes hoy.
"""
from __future__ import annotations

import ast
import csv
import importlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (CAPTURAS_JETSON, CAPTURAS_LAPTOP, CAPTURAS_MAC, CRITERIO, DE_OTRAS, DECISION, ENTRADA, ESTACION6,  # noqa: E402
                         IMAGEN_DIR, LABORATORIO, LAZO, OTA, PAQUETE, SCRIPTS_PY36, SCRIPTS_SH, VARIANTES, captura, caso, es_muestra,
                         json_de, kv, leer_texto, secciones, sha256_de)

CASO = {"MEMORIA_BANDA_MB": 1152, "MEMORIA_SOMBRA_MB": 1408, "MEMORIA_VENTANA_MB": 3072, "LIBRE_CON_BANDA_MIB": 2106,
        "WORKSPACE_MIB": 1024, "RESERVA_CONSTRUIR_MIB": 1300, "OPSET_MAX": 13, "SEG_PRODUCTO": 1.5, "CAMPO_TEST_PCT": 30}
POR_QUE = {
    "MEMORIA_BANDA_MB": "el tope de la banda de la estación 5 (docker run --memory 1152m)",
    "MEMORIA_SOMBRA_MB": "la banda con DOS engines en el mismo proceso: 1152 + el segundo engine y su contexto",
    "MEMORIA_VENTANA_MB": "el tope mientras la banda construye en la ventana: TensorRT pide workspace + reserva",
    "LIBRE_CON_BANDA_MIB": "lo que la estación 5 midió libre con la banda corriendo: decide si construir cabe en caliente",
    "WORKSPACE_MIB": "el workspace de TensorRT de la estación 5",
    "RESERVA_CONSTRUIR_MIB": "lo que TensorRT pide además del workspace al construir (estación 5)",
    "OPSET_MAX": "TensorRT 8.2 (JetPack 4.6) lee hasta el opset 13",
    "SEG_PRODUCTO": "un producto cada 1.5 s (estación 3)",
    "CAMPO_TEST_PCT": "el 30 % del campo se aparta para medir: nunca se entrena con él",
}
CRITERIO_CLAVES = ("pares_min", "caidas_max", "umbral_duda", "acuerdo_ok_min", "margen_no_peor", "p99_max_vs_campeon",
                   "p99_min_cuadros", "fps_meta", "intentos_max", "vigilancia_min_productos", "z_vigilancia")
PY37_KW = {("run", "capture_output"): "3.7", ("run", "text"): "3.7", ("check_output", "text"): "3.7", ("Popen", "text"): "3.7"}
PY37_IMPORT = {"dataclasses": "3.7", "contextvars": "3.7", "importlib.resources": "3.7", "graphlib": "3.9", "zoneinfo": "3.9", "tomllib": "3.11"}
PY37_ATTR = {"perf_counter_ns": "3.7", "time_ns": "3.7", "monotonic_ns": "3.7", "fromisoformat": "3.7", "isascii": "3.7",
             "removeprefix": "3.9", "removesuffix": "3.9", "ThreadingHTTPServer": "3.7"}


class Falla(Exception):
    pass


def exige(cond, msg) -> None:
    if not cond:
        raise Falla(msg() if callable(msg) else msg)


def modulo(nombre: str):
    try:
        return importlib.reload(importlib.import_module(nombre))
    except ModuleNotFoundError as e:
        raise Falla(f"no puedo importar {nombre}.py: {e}")
    except SyntaxError as e:
        raise Falla(f"{nombre}.py no es Python válido: {e}")


def de_archivo(nombre: str, ruta: Path):
    """Un módulo por su ruta (mac/etiquetar.py, laptop/reentrenar.py: no son paquetes)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def sin_hacer(f, *a, **k):
    try:
        return f(*a, **k)
    except NotImplementedError as e:
        raise Falla(f"{str(e).split(': ', 1)[-1]}() todavía es el esqueleto ({e})")


def py36(p: Path) -> list[str]:
    """Lo que en p no corre en Python 3.6: sintaxis de 3.8+ y las llamadas, imports, atributos y futuros de 3.7+."""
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
            malos.append(f"línea {n.lineno}: .{n.attr} llegó en Python {PY37_ATTR[n.attr]}")
        if isinstance(n, ast.Call):
            fn = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            for kw in n.keywords:
                if (fn, kw.arg) in PY37_KW:
                    malos.append(f"línea {n.lineno}: {fn}(…, {kw.arg}=…) es de Python {PY37_KW[(fn, kw.arg)]}")
        if isinstance(n, (ast.FunctionDef, ast.AnnAssign, ast.arg)):
            anot = [n.returns] if isinstance(n, ast.FunctionDef) else [n.annotation]
            for a in anot:
                if isinstance(a, ast.Subscript) and getattr(a.value, "id", "") in ("list", "dict", "tuple", "set"):
                    malos.append(f"línea {n.lineno}: la anotación {getattr(a.value, 'id', '')}[…] truena al importar en 3.6 (es de 3.9)")
    return malos


def sin_comentarios(texto: str) -> str:
    return "\n".join(l for l in texto.splitlines() if not l.lstrip().startswith("#"))


def entorno_falso(tmp: Path) -> dict:
    """Las variables con que ranuras.py corre en tu Mac: engines falsos y tres carpetas en lugar de los volúmenes."""
    e = {"DOJO_MODELOS": str(tmp / "modelos"), "DOJO_MOTORES": str(tmp / "motores"), "DOJO_DATOS": str(tmp / "datos"),
         "DOJO_OTA_FALSO": "1", "DOJO_OTA_S_CONSTRUIR": "0", "DOJO_ARRANQUE_DIR": str(DE_OTRAS / "b5"),
         "PYTHONPATH": str(RAIZ / "pipeline")}
    for k in ("modelos", "motores", "datos"):
        (tmp / k).mkdir(parents=True, exist_ok=True)
    return e


def ranuras_cmd(env: dict, *args, mem=None) -> tuple[int, str]:
    e = {**os.environ, **env}
    if mem:
        e["DOJO_OTA_MEMAVAILABLE_MB"] = str(mem)
    r = subprocess.run([sys.executable, str(OTA / "ranuras.py"), *args], capture_output=True, text=True, env=e)
    return r.returncode, r.stdout + r.stderr


def falso_paquete(dst: Path, comportamiento: str, n: int, padre=None) -> None:
    args = [sys.executable, str(OTA / "falso.py"), "paquete", str(dst), "--comportamiento", comportamiento, "--n", str(n), "--criterio", str(CRITERIO)]
    if padre:
        args += ["--padre", padre]
    r = subprocess.run(args, capture_output=True, text=True,
                       env={**os.environ, "DOJO_ARRANQUE_DIR": str(DE_OTRAS / "b5"), "PYTHONPATH": str(RAIZ / "pipeline")})
    exige(r.returncode == 0, f"falso.py paquete: {r.stderr.strip()[-200:]}")


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo en tu Mac")
    malos = []
    for l in (DE_OTRAS / "SHA256SUMS").read_text().splitlines():
        sha, rel = l.split(None, 1)
        p = DE_OTRAS / rel.strip()
        if not p.exists() or sha256_de(p) != sha:
            malos.append(rel.strip())
    exige(not malos, f"mundo/de-otras/ ya no es la copia byte por byte de las estaciones 5 y 6: {', '.join(malos)}")
    c = caso()
    for k, v in CASO.items():
        exige(str(c.get(k)) == str(v), f"caso.env: {k}={c.get(k)}, y el laboratorio usa {v}: {POR_QUE[k]}")
    exige(len([x for x in str(c["CLASES_GRUESAS"]).split(",") if x.strip()]) == 13, "caso.env: CLASES_GRUESAS no son las 13 del contrato")
    cr = json.loads(CRITERIO.read_text())
    exige(cr.get("esquema") == "borde/ota-criterio v1" and all(isinstance(cr.get(k), (int, float)) for k in CRITERIO_CLAVES),
          lambda: f"entrada/criterio.json: le falta {[k for k in CRITERIO_CLAVES if not isinstance(cr.get(k), (int, float))]}")
    p = ESTACION6 / "decision.json"
    exige(p.exists(), "falta entrada/estacion6/decision.json: cópiala de la estación 6 (su decision.json)")
    d = json.loads(p.read_text())
    exige(d.get("esquema") == "borde/offline v1", f"entrada/estacion6/decision.json no es la de la estación 6 (esquema {d.get('esquema')})")
    n_lab = len(list(LABORATORIO.glob("*.txt")))
    exige(n_lab == len(CAPTURAS), f"mundo/muestras/laboratorio/ tiene {n_lab} capturas y el kit trae {len(CAPTURAS)}")
    return (f"Python {sys.version.split()[0]} · {len(malos) or len((DE_OTRAS / 'SHA256SUMS').read_text().splitlines())} copias de las estaciones 5 y 6 "
            f"byte por byte · criterio.json con sus {len(CRITERIO_CLAVES)} números · la decisión de la estación 6 ({d.get('imagen')})")


def check_scripts() -> str:
    py = SCRIPTS_PY36 + [RAIZ / "pipeline" / "criterio.py"]
    for p in py:
        b = p.read_bytes()
        exige(b"\r" not in b, f"{p.relative_to(RAIZ)}: saltos de Windows (CRLF); la Jetson quiere los de Linux (LF)")
        malos = py36(p)
        exige(not malos, lambda: f"{p.relative_to(RAIZ)} no corre en el Python 3.6 de JetPack:\n    " + "\n    ".join(malos))
    for p in SCRIPTS_SH:
        b = p.read_bytes()
        exige(b"\r" not in b and (b.startswith(b"#!/usr/bin/env bash\n") or p.name == "comun.sh"),
              f"{p.relative_to(RAIZ)}: «#!/usr/bin/env bash» y saltos de Linux (LF)")
        r = subprocess.run(["bash", "-n", str(p)], capture_output=True, text=True)
        exige(r.returncode == 0, f"{p.relative_to(RAIZ)}: bash -n dice {r.stderr.strip()[:200]}")
    df = sin_comentarios((IMAGEN_DIR / "Dockerfile").read_text())
    exige(re.search(r"^FROM \$\{BASE_B6\}\s*$", df, re.M) and len(re.findall(r"^(?:COPY|ADD)\s", df, re.M)) == 1,
          "imagen/Dockerfile: FROM ${BASE_B6} (la imagen de la estación 6) y UNA sola COPY (una capa nueva: la Jetson baja solo esa)")
    exige("HEALTHCHECK" in df and "--start-interval" not in df, "imagen/Dockerfile: HEALTHCHECK sin --start-interval (Docker 20.10 en la Jetson)")
    sv = sin_comentarios((RAIZ / "jetson" / "servicio.sh").read_text())
    exige("--restart unless-stopped" in sv and ":/modelos" in sv, "jetson/servicio.sh: la banda con --restart unless-stopped y el volumen de modelos")
    gi = (RAIZ / ".gitignore").read_text()
    exige("campo/" in gi and "*.onnx" in gi, ".gitignore ya no deja fuera campo/ (las fotos de la banda) ni los ONNX")
    return f"{len(py)} archivos para Python 3.6 · {len(SCRIPTS_SH)} scripts de bash · la imagen: FROM la de la estación 6 + una capa"


def check_lazo() -> str:
    c = caso()
    lz = modulo("lazo")
    filas = [{"id": f"b1-{i % 7:04x}-{i}", "etiqueta": ("Apple", "Milk", "Pear", "descartar")[i % 4], "sugerida": "Apple"} for i in range(1000)]
    a = sin_hacer(lz.separar, filas, 30, 0)
    exige(len(a) == len(filas) and all(f.get("parte") in ("campo-train", "campo-test") for f in a),
          "separar(): cada fila sale con parte «campo-train» o «campo-test»")
    pct = sum(f["parte"] == "campo-test" for f in a) / len(a)
    exige(0.25 <= pct <= 0.35, f"separar(…, 30, …): {pct:.0%} a campo-test; se esperaba ≈ 30 %")
    b = sin_hacer(lz.separar, list(reversed(filas)), 30, 0)
    exige({f["id"]: f["parte"] for f in a} == {f["id"]: f["parte"] for f in b},
          "separar() depende del orden de las filas: la misma foto tiene que caer siempre del mismo lado (el hash del id, no random)")
    c2 = sin_hacer(lz.separar, filas[:500], 30, 0)
    exige(all({f["id"]: f["parte"] for f in a}[f["id"]] == f["parte"] for f in c2),
          "separar(): con menos fotos, las mismas cambian de lado: una foto nueva no debe mover a las viejas")
    cu = sin_hacer(lz.contar, a, ["Apple", "Milk", "Pear", "Juice"], 5)
    exige(cu.get("descartadas") == 250 and cu.get("pocas") == ["Juice"]
          and sum(cu["por_clase"]["Apple"].values()) == 250, f"contar(): {cu.get('descartadas')} descartadas y pocas {cu.get('pocas')}; se esperaba 250 y ['Juice']")
    et = de_archivo("etiquetar", RAIZ / "mac" / "etiquetar.py")
    f = et.fila_nueva({"id": "b1-x-1", "foto": "fotos/b1-x-1.jpg", "orden": "Milk", "top1": "Juice", "confianza": "0.61"})
    exige(f["etiqueta"] == "" and f["sugerida"] == "Milk",
          f"mac/etiquetar.py prellena etiqueta={f['etiqueta']!r} y sugerida={f['sugerida']!r}: la etiqueta la pone una persona y la sugerencia "
          "es la ORDEN, nunca el top-1 del modelo (le enseñarías sus propios errores: sesgo de confirmación)")
    with tempfile.TemporaryDirectory() as t:
        with open(Path(t) / "manifest-campo.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["parte", "ruta", "clase", "label", "id"])
            for g in a[:40]:
                w.writerow([g["parte"], f"fotos/{g['id']}.jpg", g["etiqueta"], 0, g["id"]])
        re_ = de_archivo("reentrenar", RAIZ / "laptop" / "reentrenar.py")
        tr = re_.filas_campo(Path(t))
    exige(tr and all(g["parte"] == "campo-train" for g in tr), "laptop/reentrenar.py entrena con fotos de campo-test: así la mejora en campo-test es mentira (fuga)")
    extra = ""
    if LAZO.exists():
        d = json.loads(LAZO.read_text())
        extra = f" · lazo.json: {d['campo_train']} campo-train, {d['campo_test']} campo-test"
    return f"separar por el hash del id ({pct:.0%} a campo-test, estable) · contar · la etiqueta vacía con la orden como sugerencia · el reentreno sin campo-test{extra}"


def check_paquete() -> str:
    c = caso()
    pq = modulo("paquete")
    def r(a_p, d_p, a_c, d_c, n=60):
        return {"antes": {"prueba": {"exactitud": a_p, "fotos": 1601}, "campo_test": {"exactitud": a_c, "fotos": n}},
                "despues": {"prueba": {"exactitud": d_p, "fotos": 1601}, "campo_test": {"exactitud": d_c, "fotos": n}}}
    casos = [(r(0.88, 0.879, 0.55, 0.68), True, "mejora en campo sin olvidar"),
             (r(0.88, 0.86, 0.55, 0.70), False, "olvida lo viejo (cae 2 pt en la prueba fija)"),
             (r(0.88, 0.881, 0.55, 0.56), False, "no aprende lo nuevo (1 pt en campo)")]
    for rr, pasa, que in casos:
        g = sin_hacer(pq.gate, rr, c)
        exige(g.get("pasa") is pasa and isinstance(g.get("razones"), list),
              f"gate() con «{que}»: pasa={g.get('pasa')}; se esperaba {pasa} (CAIDA_PRUEBA_MAX {c['CAIDA_PRUEBA_MAX']}, MEJORA_CAMPO_MIN {c['MEJORA_CAMPO_MIN']})")
    g = pq.gate(casos[0][0], c)
    exige(abs(g["caida_prueba_pt"] - 0.1) < 0.01 and abs(g["mejora_campo_pt"] - 13.0) < 0.01, f"gate(): caida {g['caida_prueba_pt']} y mejora {g['mejora_campo_pt']} pt; se esperaba 0.1 y 13.0")
    os.environ.setdefault("DOJO_ARRANQUE_DIR", str(DE_OTRAS / "b5"))
    sys.path.insert(0, str(OTA))
    ranuras = modulo("ranuras")
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / "p"
        (d / "verificacion").mkdir(parents=True)
        (d / "model.onnx").write_bytes(b"ONNX-DE-PRUEBA")
        (d / "labels.json").write_text(json.dumps([x.strip() for x in str(c["CLASES_GRUESAS"]).split(",")]))
        (d / "export.json").write_text(json.dumps({"opset": 13}))
        (d / "criterio.json").write_bytes(CRITERIO.read_bytes())
        (d / "verificacion" / "esperado.json").write_text("{}")
        m = sin_hacer(pq.manifiesto, d, 2, "m1-abc")
        exige(m.get("esquema") == "borde/ota-paquete v1" and re.fullmatch(r"m2-[0-9a-f]{12}", str(m.get("version"))),
              f"manifiesto(): esquema {m.get('esquema')} y version {m.get('version')}; se esperaba borde/ota-paquete v1 y m2-<12 hex del ONNX>")
        exige(set(m.get("archivos", {})) == {"model.onnx", "labels.json", "export.json", "criterio.json", "verificacion/esperado.json"},
              f"manifiesto(): archivos {sorted(m.get('archivos', {}))}: van TODOS (con su ruta relativa, verificacion/ incluida) menos manifiesto.json")
        _, prob = ranuras.revisar_paquete(str(d))
        exige(not prob, f"la Jetson rechazaría este paquete: {prob}")
        (d / "verificacion" / "esperado.json").write_text('{"x": 1}')
        _, prob = ranuras.revisar_paquete(str(d))
        exige(prob, "un archivo cambiado DESPUÉS del manifiesto y la Jetson no se da cuenta: el sha256 de cada archivo")
    extra = ""
    if PAQUETE.exists():
        j = json.loads(PAQUETE.read_text())
        extra = f" · paquete.json: {j.get('version', 'no pasó el gate')}"
    return f"el gate (olvida / no aprende / pasa) · el manifiesto con el sha256 de cada archivo · ranuras.py lo acepta y rechaza uno cambiado{extra}"


def check_ranuras() -> str:
    with tempfile.TemporaryDirectory() as t:
        r = subprocess.run(["bash", str(RAIZ / "mac" / "probar-ranuras.sh"), str(Path(t) / "r.txt")], capture_output=True, text=True,
                           env={**os.environ, "PYTHONPATH": str(RAIZ / "pipeline")})
        texto = (Path(t) / "r.txt").read_text() if (Path(t) / "r.txt").exists() else r.stdout + r.stderr
    malos = [l for l in texto.splitlines() if l.startswith("✗")]
    exige(r.returncode == 0 and not malos and "fallas 0" in texto, lambda: "mac/probar-ranuras.sh: " + ("; ".join(malos) or texto[-300:]))
    n = sum(l.startswith("✓") for l in texto.splitlines())
    return f"{n} reglas de las ranuras en verde (instalar en la que no corre, sha256, reparar, memoria → 6, sombra → 11/12/13, sin engine → 14)"


def check_criterio() -> str:
    cr = modulo("criterio")
    c = json.loads(CRITERIO.read_text())
    import random

    def sombra(n=1200, extra=0.0, acuerdo=1.0, ms_k=29.0, caidas=0, cuadros=3000):
        rr = random.Random(7)
        filas = []
        for i in range(n):
            dc = rr.random() < 0.08
            dk = dc if rr.random() < 0.95 else rr.random() < 0.08          # el candidato casi siempre ve lo mismo
            dk = dk or rr.random() < extra                                   # extra: dudosos de más
            p = rr.uniform(0.85, 1.0)
            igual = rr.random() < acuerdo
            filas.append({"n": str(i), "p_campeon": "0.7" if dc else f"{p:.3f}", "veredicto_campeon": "dudoso" if dc else "ok",
                          "p_candidato": "0.7" if dk else f"{p:.3f}", "veredicto_candidato": "dudoso" if dk else "ok",
                          "top1_campeon": "Apple", "top1_candidato": "Apple" if igual else "Pear", "cuadros_sombra": "15",
                          "caidas": str(caidas if i == n - 1 else 0), "fps": "18.6"})
        ms = [{"ms_campeon": f"{rr.gauss(28, 2):.1f}", "ms_candidato": f"{rr.gauss(ms_k, 2):.1f}"} for _ in range(cuadros)]
        return filas, ms
    casos = [("bueno", sombra(), "promover"), ("pocos pares", sombra(n=300), "esperar"), ("una caída", sombra(n=100, caidas=1), "rechazar"),
             ("más dudosos", sombra(extra=0.06), "rechazar"), ("rompe lo que estaba bien", sombra(acuerdo=0.9), "rechazar"),
             ("lento", sombra(ms_k=50.0), "rechazar"), ("pocos cuadros", sombra(cuadros=100), "esperar")]
    for que, (f, m), esperado in casos:
        d = sin_hacer(cr.evaluar_sombra, f, m, c)
        exige(d.get("decision") == esperado, lambda: f"evaluar_sombra() con «{que}»: {d.get('decision')} ({'; '.join(d.get('razones', []))}); se esperaba {esperado}")
    d = cr.evaluar_sombra(*sombra(), c)
    exige(d["metricas"].get("tasa_dudosos_candidato") is not None and d["metricas"].get("p99_campeon_ms"),
          "evaluar_sombra(): metricas sin tasa_dudosos_candidato o p99_campeon_ms (promover y la vigilancia las usan)")
    base = {"tasa_dudosos": 0.05, "fps": 18.6}
    vcasos = [({"productos": 100, "dudoso": 50, "fps": 18.6}, "seguir"), ({"productos": 400, "dudoso": 30, "fps": 18.6}, "confirmar"),
              ({"productos": 400, "dudoso": 34, "fps": 18.6}, "regresar"), ({"productos": 400, "dudoso": 20, "fps": 12.0}, "regresar")]
    for cu, esperado in vcasos:
        v = sin_hacer(cr.evaluar_vigilancia, cu, base, c)
        exige(v.get("decision") == esperado, f"evaluar_vigilancia({cu}): {v.get('decision')}; se esperaba {esperado} (límite = 5 % + 3 errores estándar ≈ 8.3 %)")
    return f"{len(casos)} sombras ({', '.join(q for q, _, _ in casos)}) y {len(vcasos)} vigilancias con la decisión esperada"


def check_rollback() -> str:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        env = entorno_falso(tmp)
        falso_paquete(tmp / "m1", "igual", 1)
        falso_paquete(tmp / "m2", "bueno", 2, "m1")
        for args, mem in ((("adoptar", "--desde", str(tmp / "m1")), None), (("construir", "a"), 3300), (("instalar", str(tmp / "m2")), None),
                          (("construir", "b"), 3300), (("promover", "--forzar"), None)):
            c, out = ranuras_cmd(env, *args, mem=mem)
            exige(c == 0, f"ranuras.py {' '.join(args)}: código {c}: {out.strip()[-200:]}")
        viejo = dict(os.environ)
        os.environ.update(env)
        try:
            sys.path.insert(0, str(OTA))
            modulo("ranuras")
            so = modulo("servicio_ota")
            tope = int(json.loads(CRITERIO.read_text())["intentos_max"])
            vistos = []
            for _ in range(tope + 1):
                e, hecho = so.preparar_arranque()
                vistos.append((e.get("activa"), e.get("fase"), e.get("intentos")))
        finally:
            os.environ.clear()
            os.environ.update(viejo)
    esperado = [("b", "vigilancia", k) for k in range(1, tope + 1)] + [("a", "normal", 0)]
    exige(vistos[:tope] == esperado[:tope], f"el supervisor cuenta los arranques en vigilancia así: {vistos[:tope]}; se esperaba {esperado[:tope]}")
    exige(vistos[tope][:2] == ("a", "normal"), f"después de {tope} arranques sin llegar a sana, el supervisor dejó {vistos[tope]}: tenía que regresar SOLO a la ranura a")
    return f"{tope} arranques sin llegar a sana con el modelo nuevo → el supervisor regresa solo a la ranura a, antes de arrancar la banda"


def check_mac() -> str:
    hechos = []
    for n, cab in CAPTURAS_MAC.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt (REAL, en tu Mac): la página dice con qué comando sale")
        t = leer_texto(p)
        exige(t.startswith(cab) and "\n### fin" in t and not es_muestra(t), f"entrada/{n}.txt no empieza con «{cab}» o no tiene «### fin»")
        hechos.append(n)
    rb = leer_texto(captura("mac-rollback"))
    exige(re.search(r"^fallas 0$", rb, re.M), "mac-rollback.txt: probar-rollback.sh no salió en verde (fallas ≠ 0)")
    exige(all(f"### {s}" in rb for s in ("a-bueno", "b-cae-en-la-banda", "c-peor", "c-peor-en-campo", "d-engine-corrupto", "e-docker-kill")),
          "mac-rollback.txt: le faltan escenarios (a, b, c, d, e)")
    exige(re.search(r"^fallas 0$", leer_texto(captura("mac-ranuras")), re.M), "mac-ranuras.txt: probar-ranuras.sh no salió en verde")
    py = leer_texto(captura("mac-py36"))
    exige("python 3.6" in py and not re.search(r"^codigo [1-9]", py, re.M), "mac-py36.txt: algo no corre en Python 3.6 (un «codigo» ≠ 0)")
    rr = secciones(leer_texto(captura("mac-reentreno")))
    exige("despues" in rr and "export" in rr and "paridad_ok=True" in " ".join(rr["export"]), "mac-reentreno.txt: el reentreno de la Mac no terminó o su ONNX no da lo mismo que PyTorch")
    seg = kv(secciones(rb).get("resumen", [])).get("segundos")
    return f"{len(hechos)} capturas REALES de tu Mac · los 5 escenarios del rollback en verde ({seg} s) · Python 3.6 · el reentreno corto"


def check_capturas() -> str:
    muestras = 0
    for n, cab in {**CAPTURAS_JETSON, **CAPTURAS_LAPTOP}.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt: córrelo (la hoja de corrida de la página) y bash mac/traer.sh")
        t = leer_texto(p)
        exige(t.startswith(cab), f"entrada/{n}.txt no empieza con «{cab}»: ¿es la salida del script?")
        exige("\n### fin" in t, f"entrada/{n}.txt no tiene «### fin»: el script no terminó o se cortó al copiarlo")
        muestras += es_muestra(t)
    s = secciones(leer_texto(captura("servicio")))
    cmds = [l for l in s.get("comandos", []) if l.startswith("docker run")]
    exige(cmds and "--restart unless-stopped" in cmds[0] and ":/modelos" in cmds[0], "servicio.txt: la banda no corre con --restart unless-stopped y el volumen de modelos")
    v = kv(secciones(leer_texto(captura("construir-b"))).get("ventana", []))
    exige(v.get("resultado") == "lista", f"construir-b.txt: la ventana terminó «{v.get('resultado')}»; se esperaba «lista»")
    ev = kv(secciones(leer_texto(captura("evaluar"))).get("evaluar", []))
    exige(ev.get("decision") in ("promover", "rechazar"), f"evaluar.txt: decision {ev.get('decision')} (con «esperar», la sombra todavía no tenía muestra)")
    de = "con MUESTRAS" if muestras else "de tu Jetson y tu laptop"
    return f"{len(CAPTURAS_JETSON) + len(CAPTURAS_LAPTOP)} capturas {de} ({muestras} MUESTRA) · ventana {v.get('s_parada')} s · la sombra dijo {ev.get('decision')}"


def check_listo() -> str:
    c = caso()
    ot = modulo("ota")
    v = sin_hacer(ot.ventana, {"resultado": "lista", "s_parada": "481.2", "s_construir": "446.5", "intento": "1"}, 1.5)
    exige(v.get("productos_sin_revisar") == 321 and abs(v.get("s_extra", 0) - 34.7) < 0.01,
          f"ventana(): {v.get('productos_sin_revisar')} productos y s_extra {v.get('s_extra')}; se esperaba 321 (⌈481.2 / 1.5⌉) y 34.7")
    ev = [{"tipo": "adoptar", "version": "m1"}, {"tipo": "evaluar", "version": "m2", "decision": "rechazar"},
          {"tipo": "promover", "de": "m1", "a": "m3"}, {"tipo": "regresar", "de": "m3", "a": "m1", "motivo": "vigilancia"},
          {"tipo": "promover", "de": "m1", "a": "m4"}, {"tipo": "confirmar", "version": "m4"}]
    h = sin_hacer(ot.historial, ev)
    exige((h.get("activa"), h.get("anterior"), h.get("promociones"), h.get("rechazadas"), h.get("confirmadas"), h.get("cadena_ok")) == ("m4", "m1", 2, ["m2"], ["m4"], True)
          and len(h.get("regresiones", [])) == 1, f"historial(): {h}")
    h2 = ot.historial(ev[:3] + [{"tipo": "promover", "de": "m9", "a": "m5"}])
    exige(h2.get("cadena_ok") is False, "historial(): un promover con «de» que no era la activa y cadena_ok sigue en True")
    exige(DECISION.exists(), "falta decision.json: python3 pipeline/ota.py (después de traer las capturas de la Jetson)")
    d = json.loads(DECISION.read_text())
    exige(d.get("esquema") == "borde/ota v1", f"decision.json: esquema {d.get('esquema')}")
    vv = kv(secciones(leer_texto(captura("construir-b"))).get("ventana", []))
    exige(d["ventana"] == ot.ventana(vv, float(c["SEG_PRODUCTO"])), "decision.json es de otra captura de la ventana: python3 pipeline/ota.py")
    exige(d.get("activa") and d.get("regresar_disponible"), "decision.json: sin modelo activo o sin a dónde regresar")
    de = "con MUESTRAS" if d.get("muestra") else "tu Jetson"
    return (f"{de}: activa {d['activa']} (anterior {d['anterior']}) · la ventana costó {d['ventana']['s_parada']:.0f} s = "
            f"{d['ventana']['productos_sin_revisar']} productos sin revisar → lista para la estación 8")


from mundo.comun import CAPTURAS  # noqa: E402

CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "lazo": check_lazo, "paquete": check_paquete, "ranuras": check_ranuras,
          "criterio": check_criterio, "rollback": check_rollback, "mac": check_mac, "capturas": check_capturas, "listo": check_listo}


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
            print(f"{'✓' if ok else '✗'} {i:<9} {msg}", flush=True)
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
