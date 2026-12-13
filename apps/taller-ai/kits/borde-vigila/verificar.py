"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/ (y carpetas
temporales para las pruebas del vigía, del enviador y de tus reglas).

    python3 verificar.py                       # todos
    python3 verificar.py hora drift            # algunos

Corre en tu Mac, solo con Python (3.10 o más nuevo, sin paquetes; numpy no hace falta). No corre la Jetson: corre el vigía y
el enviador con un /sys falso y un reloj falso, revisa que el código de la imagen siga escrito para el Python 3.6 de JetPack,
prueba TU código (pipeline/) con casos de números conocidos, y lee las capturas. Si Docker está prendido, el check «reglas»
corre promtool (la imagen de Prometheus) con sus propios escenarios contra TU pipeline/reglas.yml; si no, lee
entrada/mac-reglas.txt.
"""
from __future__ import annotations

import ast
import importlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (CAPTURAS_JETSON, CAPTURAS_MAC, CORRIDA, DE_OTRAS, DECISION, DRIFT, ENTRADA, ESTACION7, HUECOS,  # noqa: E402
                         IMAGEN_DIR, REF_A4, REFERENCIA, REGISTRO, REGLAS, SCRIPTS_PY36, SCRIPTS_SH, VIGILA, VIGILANCIA, captura, caso,
                         duracion_s, es_muestra, kv, leer_json, leer_texto, secciones, sha256_de)

OFFLINE = DE_OTRAS / "b6" / "offline"
CASO = {"MUESTRA_S": 10, "VENTANA_S": 60, "SILENCIO_S": 180, "DRIFT_MIN_N": 400, "PSI_ALERTA": 0.25, "PSI_AVISO": 0.1,
        "Z_ALERTA": 3, "BUFFER_MAX_MB": 500, "METRICAS_MAX_MB": 50, "OOO_VENTANA": "7d", "FUTURO_MAX_S": 300,
        "BYTES_COMMIT_B6": 18844, "EVENTOS_MB_DIA_B6": 1085, "SEG_PRODUCTO": 1.5, "TEMP_FRENO": 97}
POR_QUE = {
    "MUESTRA_S": "una muestra cada 10 s: ver un pico de calor sin escribir de más",
    "VENTANA_S": "un registro (un commit) por minuto: 1,440 al día; cada muestra serían 8,640 (la microSD)",
    "SILENCIO_S": "3 min sin nada: más que la vuelta del enviador y el minuto de un registro, menos que una ventana de la estación 7",
    "DRIFT_MIN_N": "sin ningún cambio, el PSI de 16 bins vale en promedio ≈ 15 × (1/n + 1/m): ≈ 0.5 con 30 productos, ≈ 0.04 con 400",
    "PSI_ALERTA": "la regla de pulgar del PSI: ≥ 0.25 cambió (Lewis 1994; Siddiqi 2006)",
    "PSI_AVISO": "la regla de pulgar del PSI: 0.1–0.25 vigilar",
    "Z_ALERTA": "3 errores estándar: lo de la vigilancia de la estación 7",
    "BUFFER_MAX_MB": "el tope de buffer.db de la estación 6",
    "METRICAS_MAX_MB": "el tope propio de la tabla metricas: nunca se come el espacio de los eventos",
    "OOO_VENTANA": "Prometheus acepta datos atrasados hasta 7 días (out_of_order_time_window)",
    "FUTURO_MAX_S": "lo que llega con hora de más de 5 min en el futuro se aparta (Prometheus rechaza > 10 min)",
    "BYTES_COMMIT_B6": "lo que escribe un commit de la estación 6 (medido)",
    "EVENTOS_MB_DIA_B6": "lo que escriben al día los eventos de la estación 6 (medido)",
    "SEG_PRODUCTO": "un producto cada 1.5 s (estación 3)",
    "TEMP_FRENO": "a 97 °C la Jetson Nano frena el reloj (thermal throttling)",
}
PY37_KW = {("run", "capture_output"): "3.7", ("run", "text"): "3.7", ("check_output", "text"): "3.7", ("Popen", "text"): "3.7"}
PY37_IMPORT = {"dataclasses": "3.7", "contextvars": "3.7", "importlib.resources": "3.7", "graphlib": "3.9", "zoneinfo": "3.9", "tomllib": "3.11"}
PY37_ATTR = {"perf_counter_ns": "3.7", "time_ns": "3.7", "monotonic_ns": "3.7", "fromisoformat": "3.7", "isascii": "3.7",
             "removeprefix": "3.9", "removesuffix": "3.9", "ThreadingHTTPServer": "3.7"}
IMAGENES = {"prom/prometheus": "v3.16.0", "prom/alertmanager": "v0.35.1", "grafana/grafana": "13.4.0"}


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
    return malos


def sin_comentarios(texto: str) -> str:
    return "\n".join(l for l in texto.splitlines() if not l.lstrip().startswith("#"))


def entorno_vigia(tmp: Path) -> None:
    """Los archivos «vivos» del vigía y la banda en una carpeta temporal (en la Jetson: /dev/shm)."""
    for k, n in (("DOJO_VIGIA_IMAGEN", "imagen.json"), ("DOJO_BANDA_VIVO", "banda.json"), ("DOJO_OTA_VIVO", "ota.json"),
                 ("DOJO_VIGIA_VIVO", "vigia.vivo")):
        os.environ[k] = str(tmp / n)
    os.environ["DOJO_OFFLINE"] = str(OFFLINE)
    for d in (OFFLINE, VIGILA, RAIZ / "mac"):
        if str(d) not in sys.path:
            sys.path.insert(0, str(d))


def docker_ok() -> bool:
    if not shutil.which("docker"):
        return False
    return subprocess.run(["docker", "info"], capture_output=True, text=True, timeout=20).returncode == 0


# ---------------------------------------------------------------- los checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo en tu Mac")
    malos = []
    lineas = (DE_OTRAS / "SHA256SUMS").read_text().splitlines()
    for l in lineas:
        sha, rel = l.split(None, 1)
        p = DE_OTRAS / rel.strip()
        if not p.exists() or sha256_de(p) != sha:
            malos.append(rel.strip())
    exige(not malos, f"mundo/de-otras/ ya no es la copia byte por byte de las estaciones 6 y 7: {', '.join(malos)}")
    c = caso()
    for k, v in CASO.items():
        exige(str(c.get(k)) == str(v), f"caso.env: {k}={c.get(k)}, y el laboratorio usa {v}: {POR_QUE[k]}")
    for k in ("BRILLO_BORDES", "NITIDEZ_BORDES", "CONF_BORDES"):
        b = [float(x) for x in str(c[k]).split(",")]
        exige(len(b) >= 3 and all(x < y for x, y in zip(b, b[1:])), f"caso.env: {k} no son bordes crecientes")
    exige(len([x for x in str(c["CLASES_GRUESAS"]).split(",") if x.strip()]) == 13, "caso.env: CLASES_GRUESAS no son las 13 del contrato")
    p = ESTACION7 / "decision.json"
    exige(p.exists(), "falta entrada/estacion7/decision.json: cópiala de la estación 7 (su decision.json)")
    d = json.loads(p.read_text())
    exige(d.get("esquema") == "borde/ota v1" and d.get("imagen"), f"entrada/estacion7/decision.json no es la de la estación 7 (esquema {d.get('esquema')})")
    a4 = leer_json(REF_A4, {}) or {}
    exige(a4.get("brillo") and a4.get("nitidez") and a4.get("confianza"), "mundo/referencia-a4.json sin sus histogramas (la referencia del entrenamiento)")
    exige((CORRIDA / "metricas.jsonl").exists() and (CORRIDA / "eventos.csv").exists(), "falta la corrida de MUESTRA (mundo/muestras/corrida/)")
    return (f"Python {sys.version.split()[0]} · {len(lineas)} copias de las estaciones 6 y 7 byte por byte · caso.env con sus "
            f"{len(CASO)} números del laboratorio · la imagen de abajo: {d['imagen']}")


def check_scripts() -> str:
    py = SCRIPTS_PY36 + [RAIZ / "mac" / n for n in ("receptor_vigila.py", "raiz_falsa.py", "pruebas_py36.py", "buzon.py", "reproducir.py")]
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
    exige(re.search(r"^FROM \$\{BASE_B7\}\s*$", df, re.M) and len(re.findall(r"^(?:COPY|ADD)\s", df, re.M)) == 1,
          "imagen/Dockerfile: FROM ${BASE_B7} (la imagen de la estación 7) y UNA sola COPY (una capa nueva: la Jetson baja solo esa)")
    exige("HEALTHCHECK" in df and "--start-interval" not in df, "imagen/Dockerfile: HEALTHCHECK sin --start-interval (Docker 20.10 en la Jetson)")
    # la vigilancia: nada jala de la Jetson, todo en 127.0.0.1, versiones fijas
    prom = sin_comentarios((VIGILANCIA / "prometheus.yml").read_text())
    destinos = re.findall(r"targets:\s*\[([^\]]*)\]", prom) + re.findall(r"^\s*-\s*['\"]?([\w.\-]+:\d+)['\"]?\s*$", prom, re.M)
    hosts = {t.strip().strip("'\"").rsplit(":", 1)[0] for g in destinos for t in g.split(",") if t.strip()}
    raros = sorted(h for h in hosts if h not in ("localhost", "host.docker.internal", "alertmanager", "127.0.0.1"))
    exige(not raros, f"mac/vigilancia/prometheus.yml hace scrape (pull) a {', '.join(raros)}: Prometheus nunca jala de la Jetson "
                     "(sin IP fija, detrás de la red de la bodega, y con la red caída se pierde lo de ese rato); la Jetson EMPUJA")
    comp = sin_comentarios((VIGILANCIA / "compose.yaml").read_text())
    puertos = re.findall(r'ports:\s*\[\s*"([^"]+)"', comp)
    exige(puertos and all(p.startswith("127.0.0.1:") for p in puertos), f"mac/vigilancia/compose.yaml: puertos {puertos}: solo en 127.0.0.1")
    for img, ver in IMAGENES.items():
        exige(f"image: {img}:{ver}" in comp, f"mac/vigilancia/compose.yaml: {img} no está fijada en {ver}")
    gi = (RAIZ / ".gitignore").read_text()
    exige("*.db" in gi and "secretos/" in gi, ".gitignore ya no deja fuera las bases (*.db) ni secretos/")
    return f"{len(py)} archivos para Python 3.6 · {len(SCRIPTS_SH)} scripts de bash · la imagen: FROM la de la estación 7 + una capa · la vigilancia solo recibe"


def check_hora() -> str:
    h = modulo("hora")
    filas = [{"b": "A", "hora_mono": 100.0, "recibido": 1000.4}, {"b": "A", "hora_mono": 110.0, "recibido": 1010.2},
             {"b": "A", "hora_mono": 120.0, "recibido": 1800.0}, {"b": "B", "hora_mono": 5.0, "recibido": 2000.0}]
    d = sin_hacer(h.desfase_por_arranque, filas, "b")
    exige(set(d) == {"A", "B"} and abs(d["A"] - 900.2) < 1e-6 and abs(d["B"] - 1995.0) < 1e-6,
          f"desfase_por_arranque(): {d}; se esperaba A 900.2 (el MÍNIMO de recibido − hora_mono: lo que llegó más rápido) y B 1995.0")
    r = sin_hacer(h.hora_real, filas[2], d, "b")
    exige(abs(r - 1020.2) < 1e-6, f"hora_real(): {r}; se esperaba 1020.2 (hora_mono 120 + desfase 900.2), no la hora de llegada 1800")
    dr = sin_hacer(h.desfase_reloj, {"hora": "1970-01-01T00:13:00+00:00"}, 1080.0)
    exige(abs(dr - (-300.0)) < 1e-6, f"desfase_reloj(): {dr}; se esperaba −300 (el reloj de la Jetson 5 min atrás)")
    # el puente manda con la hora de ORIGEN (la tuya), no con la de llegada
    sys.path.insert(0, str(RAIZ / "mac"))
    import puente
    importlib.reload(puente)
    met = json.loads((CORRIDA / "metricas.jsonl").read_text().splitlines()[5])
    reg = dict(met["registro"], recibido=met["recibido"] + 3600)
    cont: dict = {}
    real = reg["hora_mono"] + 1000.0
    mm = puente.series_de_registro(reg, real, cont)
    ts = {t for _, t, _ in mm}
    exige(ts == {int(round(real * 1000))}, f"puente.series_de_registro(): las muestras llevan {sorted(ts)[:3]} ms y no la hora de ORIGEN "
                                           f"{int(round(real * 1000))}: lo atrasado se amontonaría en el minuto en que volvió la red")
    src = (RAIZ / "mac" / "puente.py").read_text()
    exige('f["hora_real"] = hora.hora_real(f, dm, "boot_id")' in src and "series_de_registro(f, f[\"hora_real\"]" in src,
          "mac/puente.py ya no manda cada registro con hora.hora_real (la hora de origen): lo atrasado quedaría a la hora de llegada")
    return "el desfase por arranque es el mínimo (lo que llegó más rápido) · hora_real = hora_mono + desfase · el reloj malo se mide · el puente manda la hora de origen"


def check_registro() -> str:
    r = modulo("registro")
    c = caso()
    p = sin_hacer(r.presupuesto, 1100.0, 19000.0, c)
    exige(p["registros_dia"] == 1440 and abs(p["escritos_mb_dia"] - 27.36) < 0.01 and abs(p["escritos_mb_dia_por_muestra"] - 164.16) < 0.01,
          f"presupuesto(): registros_dia {p.get('registros_dia')}, escritos {p.get('escritos_mb_dia')} MB/día, por muestra "
          f"{p.get('escritos_mb_dia_por_muestra')}; se esperaba 1440, 27.36 (19,000 B × 1,440) y 164.16 (× 8,640)")
    exige(abs(p["metricas_mb_dia"] - 1.584) < 0.001, f"presupuesto(): metricas_mb_dia {p.get('metricas_mb_dia')}; se esperaba 1.584 (1,100 B × 1,440)")
    exige(abs(p["dias_metricas"] - 50 * 1048576 / 1.584e6) < 0.05, f"presupuesto(): dias_metricas {p.get('dias_metricas')}; se esperaba ≈ 33.1 (METRICAS_MAX_MB / métricas al día)")
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        entorno_vigia(tmp)
        import buffer as buf_mod
        import enviador_vigila
        import raiz_falsa
        import vigia
        for m in (buf_mod, vigia, enviador_vigila):
            importlib.reload(m)
        # el vigía: un registro (un commit) por ventana, no uno por muestra
        raiz = tmp / "raiz"
        raiz_falsa.crear(str(raiz), "5W", 47.0)
        (tmp / "banda.json").write_text(json.dumps({"arranque": "a" * 32, "productos": 40, "ok": 36, "no": 2, "dudoso": 2, "guardados": 40, "perdidos_disco": 0}))
        buf = buf_mod.abrir(str(tmp / "datos"), banda="b1")

        class Reloj:
            t = 1000.0

            def __call__(self):
                return self.t
        rel = Reloj()
        v = vigia.Vigia(vigia.Lector(str(raiz), str(tmp / "datos"), str(tmp / "no-hay")), "b1", buf=buf, mono=rel)
        guardados = 0
        for _ in range(121):
            guardados += bool(v.paso(rel.t))
            rel.t += 1.0
        n = buf.db.execute("SELECT COUNT(*) FROM metricas").fetchone()[0]
        exige(n == 2 and guardados == 2, f"el vigía guardó {n} registros en 121 s de reloj falso; se esperaban 2 (uno por VENTANA_S = 60 s). "
                                         "Guardar cada muestra son 6 commits por minuto en la microSD (165.9 MB/día en vez de 27.7)")
        # el enviador: primero los eventos (lo que la banda decidió), luego las métricas
        orden = []
        E = enviador_vigila.EnviadorVigila
        viejo_base, viejo_mandar = enviador_vigila.Base.vuelta, E.mandar_metricas
        try:
            enviador_vigila.Base.vuelta = lambda self: (orden.append("eventos") or (0, False))
            E.mandar_metricas = lambda self, filas: (orden.append("metricas") or 0)
            e = object.__new__(E)

            class T:
                def pendientes(self, n):
                    orden.append("leer_metricas")
                    return [1]
            e.tabla, e.lote_metricas = T(), 200
            E.vuelta(e)
        finally:
            enviador_vigila.Base.vuelta, E.mandar_metricas = viejo_base, viejo_mandar
        exige(orden and orden[0] == "eventos" and "metricas" in orden and orden.index("eventos") < orden.index("metricas"),
              f"enviador_vigila.vuelta(): el orden fue {orden}; primero van los eventos y las fotos (lo que decidió la banda), "
              "luego las métricas: con poca red, lo importante pasa primero")
        buf.db.close()
    return (f"presupuesto: 1,440 registros al día, 27.4 MB/día escritos (por muestra serían 164) · el vigía guarda uno por ventana · "
            "el enviador manda primero los eventos")


def check_referencia() -> str:
    r = modulo("referencia")
    import drift
    importlib.reload(drift)
    c = dict(caso(), REF_CAMPO_H=1, REF_CAMPO_MIN_N=10)
    nb, nn = len(str(c["BRILLO_BORDES"]).split(",")) - 1, len(str(c["NITIDEZ_BORDES"]).split(",")) - 1
    def reg(t, version, b):
        im = {"brillo": [0] * nb, "nitidez": [0] * nn, "n": 5}
        im["brillo"][b] = 5
        im["nitidez"][4] = 5
        return {"hora_real": t, "ventana_s": 60, "ota": {"version": version}, "imagen": im}
    met = [reg(1000 + 60 * i, "m1", 2) for i in range(10)] + [reg(5000 + 60 * i, "m2", 7) for i in range(80)]
    ev = [{"hora_real": 5000 + 10 * i, "veredicto": "dudoso" if i % 5 == 0 else "ok", "confianza": 0.5 if i % 5 == 0 else 0.95, "top1": "Apple"}
          for i in range(400)]
    rc = sin_hacer(r.referencia_campo, met, ev, c)
    exige(rc and rc.get("version") == "m2" and rc["brillo"][7] > 0 and rc["brillo"][2] == 0,
          f"referencia_campo(): versión {rc and rc.get('version')}, brillo {rc and rc.get('brillo')}: la referencia de campo empieza cuando "
          "entró el modelo que está activo AL FINAL (m2), no antes")
    exige(rc["n_productos"] == 360 and abs(rc["tasa_dudosos"] - 0.2) < 1e-9,
          f"referencia_campo(): {rc['n_productos']} productos, tasa {rc['tasa_dudosos']}; se esperaban 360 (la primera hora de m2) y 0.2")
    exige(sin_hacer(r.referencia_campo, met[:12], ev[:5], c) is None, "referencia_campo(): con menos de REF_CAMPO_MIN_N productos tiene que dar None")
    src = ast.unparse(next(n for n in ast.parse((RAIZ / "pipeline" / "referencia.py").read_text()).body
                           if isinstance(n, ast.FunctionDef) and n.name == "medir_foto"))
    exige("medidas.medir" in src and "preprocess" in src and "raise NotImplementedError" not in src,
          "medir_foto(): tiene que medir con medidas.medir(preprocess.preprocess(…)): lo MISMO que corre en la Jetson")
    md = (VIGILA / "medidas.py").read_text()
    exige("PESOS_GRIS = (0.299, 0.587, 0.114)" in md and "g += PESOS_GRIS[c] * (x[c] * desv[c] + media[c])" in md and "math.log10(1.0 + float(lap.var()))" in md,
          "imagen/vigila/medidas.py ya no es el gris BT.601 y log10(1 + var(laplaciano)): la Jetson mediría otra cosa que la referencia")
    ref = leer_json(REFERENCIA, None)
    if ref is not None:
        exige(ref.get("medidas_sha256") == sha256_de(VIGILA / "medidas.py"),
              "referencia.json se midió con OTRA imagen/vigila/medidas.py que la que viaja a la Jetson: los histogramas no se pueden comparar "
              "(rehaz la imagen y la referencia con la misma medidas.py)")
        exige(ref.get("preprocess_sha256") == sha256_de(DE_OTRAS / "camara" / "preprocess.py"), "referencia.json: otro preprocess que el de la cámara")
    return "la referencia de campo empieza con el modelo activo · medir_foto usa las medidas de la Jetson" + (" · referencia.json con la misma medidas.py" if ref else "")


def check_drift() -> str:
    d = modulo("drift")
    c = caso()
    v = sin_hacer(d.psi, [50, 50], [80, 20], 1e-4)
    exige(abs(v - (0.3 * math.log(0.8 / 0.5) + (-0.3) * math.log(0.2 / 0.5))) < 1e-9, f"psi([50,50],[80,20]): {v}; se esperaba 0.4159 (Σ (a − r)·ln(a / r))")
    v0 = d.psi([10, 0, 10], [10, 5, 10], 1e-4)
    exige(math.isfinite(v0) and v0 > 0.5, f"psi() con un bin vacío en la referencia: {v0}; una proporción 0 cuenta como PSI_EPS (no infinito, no 0)")
    z = sin_hacer(d.z_dudosos, 60, 400, 0.08)
    exige(abs(z - (0.15 - 0.08) / math.sqrt(0.08 * 0.92 / 400)) < 1e-9, f"z_dudosos(60, 400, 0.08): {z}; se esperaba 5.16")
    ref = {"brillo": [100, 100, 100, 100], "nitidez": [100, 100, 100, 100], "confianza": [100, 100, 100, 100], "tasa_dudosos": 0.08}
    def ventana(n, b, du):
        return {"productos": n, "dudosos": du, "brillo": b, "nitidez": [25, 25, 25, 25], "confianza": [25, 25, 25, 25]}
    r = sin_hacer(d.evaluar, ventana(30, [30, 0, 0, 0], 20), ref, c)
    exige(r["estado"] == "sin datos", f"evaluar() con 30 productos dice «{r['estado']}»; con menos de DRIFT_MIN_N ({c['DRIFT_MIN_N']}) es «sin datos»: "
                                       "con pocos productos el PSI sale alto por puro azar (falsas alarmas)")
    r = d.evaluar(ventana(1000, [700, 300, 0, 0], 300), ref, c)
    exige(r["estado"] == "alerta" and r["causa"] == "imagenes", f"evaluar() con el brillo cambiado (y más dudosos): {r['estado']}/{r['causa']}; "
                                                                  "se esperaba alerta/imagenes (primero lo que ve la cámara)")
    r = d.evaluar(ventana(1000, [250, 250, 250, 250], 160), ref, c)
    exige(r["estado"] == "alerta" and r["causa"] == "modelo", f"evaluar() con las imágenes iguales y 16 % de dudosos: {r['estado']}/{r['causa']}; se esperaba alerta/modelo")
    r = d.evaluar(ventana(1000, [250, 250, 250, 250], 80), ref, c)
    exige(r["estado"] == "igual", f"evaluar() con todo igual: {r['estado']}")
    return "psi y z con números conocidos · «sin datos» con menos de 400 productos · imágenes antes que modelo"


def check_huecos() -> str:
    h = modulo("huecos")
    c = dict(caso(), SILENCIO_S=180)
    def m(rec, real, boot="A", arr="x", prod=10):
        return {"recibido": rec, "hora_real": real, "boot_id": boot, "arranque": arr, "ventana_s": 60, "banda_cuentas": {"productos": prod}}
    fil = [m(0, 0), m(60, 60), m(600, 120), m(601, 180), m(602, 240)]
    s = sin_hacer(h.silencios, fil, 180)
    exige(len(s) == 1 and s[0][0]["recibido"] == 60 and s[0][1]["recibido"] == 600, f"silencios(): {s}; se esperaba UNO, de 60 a 600 (por hora de LLEGADA)")
    casos = {
        "red": [m(0, 0), m(60, 60), m(600, 120), m(601, 180), m(602, 600)],
        "luz": [m(0, 0), m(60, 60), m(600, 590, "B", "y"), m(660, 650, "B", "y")],
        "proceso": [m(0, 0), m(60, 60), m(600, 590, "A", "y"), m(660, 650, "A", "y")],
    }
    for esperada, met in casos.items():
        a, b = h.silencios(met, 180)[0]
        got = sin_hacer(h.causa, a, b, met, "metricas")
        exige(got == esperada, f"causa(): «{got}» para un silencio de {esperada}")
    ev = [{"recibido": 0, "hora_real": 0, "arranque": "x"}, {"recibido": 900, "hora_real": 900, "arranque": "x"}]
    met = [m(60 * i, 60 * i, prod=0 if 1 <= i <= 14 else 10) for i in range(16)]
    a, b = h.silencios(ev, 180)[0]
    got = h.causa(a, b, met, "eventos")
    exige(got == "ventana", f"causa(): «{got}» para eventos callados con las métricas llegando a tiempo y 0 productos; se esperaba «ventana» (la banda parada)")
    return "silencios por hora de llegada · red, luz, proceso y ventana bien distinguidos"


def promtool(carpeta: Path, *archivos: str) -> tuple[int, str]:
    img = f"prom/prometheus:{IMAGENES['prom/prometheus']}"
    r = subprocess.run(["docker", "run", "--rm", "-v", f"{carpeta}:/r:ro", "-w", "/r", "--entrypoint", "promtool", img, "test", "rules", *archivos],
                       capture_output=True, text=True, timeout=180)
    return r.returncode, r.stdout + r.stderr


ESCENARIOS = {   # nombre: (series, [(minuto, alerta, ¿dispara?)])
    "a-red-caida": ([('dojo_ultimo_contacto_timestamp_seconds{banda="b1",job="puente",instance="puente"}', "0+60x10 600x20"),
                     ('up{job="puente",instance="puente"}', "1x30"), ('dojo_drift_psi{banda="b1",medida="brillo"}', "0.6x10 _x20"),
                     ('dojo_drift_productos{banda="b1"}', "1000x10 _x20"), ('dojo_temp_celsius{banda="b1",zona="CPU-therm"}', "90x10 _x20")],
                    [(13, "ImagenesCambiaron", True), (16, "ImagenesCambiaron", False), (16, "Caliente", False), (16, "Silencio", True)]),
    "b-luz": ([('dojo_ultimo_contacto_timestamp_seconds{banda="b1",job="puente",instance="puente"}', "0+60x30"), ('up{job="puente",instance="puente"}', "1x30"),
               ('dojo_drift_psi{banda="b1",medida="brillo"}', "0.02x5 0.9x25"), ('dojo_drift_psi{banda="b1",medida="nitidez"}', "0.01x5 0.3x25"),
               ('dojo_drift_productos{banda="b1"}', "2400x30"), ('dojo_dudosos_z{banda="b1"}', "0x5 6x25")],
              [(20, "ImagenesCambiaron", True), (20, "ModeloEmpeoro", False), (20, "Silencio", False)]),
    "c-modelo": ([('dojo_ultimo_contacto_timestamp_seconds{banda="b1",job="puente",instance="puente"}', "0+60x30"), ('up{job="puente",instance="puente"}', "1x30"),
                  ('dojo_drift_psi{banda="b1",medida="brillo"}', "0.01x30"), ('dojo_drift_psi{banda="b1",medida="nitidez"}', "0.02x30"),
                  ('dojo_drift_productos{banda="b1"}', "1500x30"), ('dojo_dudosos_z{banda="b1"}', "0.5x5 8x25")],
                 [(20, "ModeloEmpeoro", True), (20, "ImagenesCambiaron", False)]),
    "d-pocos-productos": ([('dojo_ultimo_contacto_timestamp_seconds{banda="b1",job="puente",instance="puente"}', "0+60x30"), ('up{job="puente",instance="puente"}', "1x30"),
                           ('dojo_drift_psi{banda="b1",medida="brillo"}', "0.9x30"), ('dojo_drift_productos{banda="b1"}', "120x30"), ('dojo_dudosos_z{banda="b1"}', "4x30")],
                          [(25, "ImagenesCambiaron", False), (25, "ModeloEmpeoro", False)]),
    "e-puente-caido": ([('dojo_ultimo_contacto_timestamp_seconds{banda="b1",job="puente",instance="puente"}', "0+60x5 stale"), ('up{job="puente",instance="puente"}', "1x5 0x20")],
                       [(15, "PuenteCaido", True), (15, "Silencio", False)]),
    "f-caliente": ([('dojo_ultimo_contacto_timestamp_seconds{banda="b1",job="puente",instance="puente"}', "0+60x20"), ('up{job="puente",instance="puente"}', "1x20"),
                    ('dojo_temp_celsius{banda="b1",zona="CPU-therm"}', "60x3 88x17")],
                   [(14, "Caliente", True)]),
}
FAMILIAS = {"Silencio": "red", "PuenteCaido": "vigilancia", "ImagenesCambiaron": "modelo", "ModeloEmpeoro": "modelo", "Caliente": "equipo"}


def evaluar_reglas(tmp: Path) -> dict:
    """Corre los escenarios contra TUS reglas con exp_alerts vacío: promtool dice FAILED con lo que SÍ disparó (y sus etiquetas)."""
    shutil.copy(REGLAS, tmp / "reglas.yml")
    for nombre, (series, evals) in ESCENARIOS.items():
        t = {"name": nombre, "interval": "1m", "input_series": [{"series": x, "values": v} for x, v in series],
             "alert_rule_test": [{"eval_time": f"{m}m", "alertname": a, "exp_alerts": []} for m, a, _ in evals]}
        (tmp / f"{nombre}.yml").write_text(json.dumps({"rule_files": ["reglas.yml"], "evaluation_interval": "15s", "tests": [t]}, indent=1))
    rc, out = promtool(tmp, *[f"{n}.yml" for n in ESCENARIOS])
    disparo = {}
    for m in re.finditer(r"name: ([\w-]+),\s*\n\s*alertname: (\w+), time: (\d+)m,(.*?)(?=\n\s*name: |\n\s*FAILED:|\Z)", out, re.S):
        disparo[(m.group(1), m.group(2), int(m.group(3)))] = re.findall(r"Labels:\{([^}]*)\}", m.group(4).split("got:", 1)[-1])
    errores = [] if (rc == 0 or "FAILED" in out) else out.strip().splitlines()[-3:]
    return {"rc": rc, "out": out, "disparo": disparo, "errores": errores}


def check_reglas() -> str:
    exige(REGLAS.exists(), "falta pipeline/reglas.yml (paso 7)")
    am = sin_comentarios((VIGILANCIA / "alertmanager.yml").read_text())
    inh = am.split("inhibit_rules:", 1)[-1] if "inhibit_rules:" in am else ""
    exige('alertname="Silencio"' in inh and re.search(r'familia=~"[^"]*modelo[^"]*"', inh) and re.search(r"equal:\s*\[\s*banda\s*\]", inh),
          "mac/vigilancia/alertmanager.yml: falta la inhibición (Silencio calla a las de familia modelo y equipo de LA MISMA banda): "
          "es la segunda capa, la que cubre las alertas que no tienen compuerta")
    if not docker_ok():
        t = leer_texto(captura("mac-reglas")) if captura("mac-reglas").exists() else ""
        exige("SUCCESS" in t, "sin Docker no puedo correr promtool: prende Docker Desktop (o corre bash mac/vigilancia.sh probar-reglas)")
        return "sin Docker: entrada/mac-reglas.txt dice SUCCESS (promtool no se corrió ahora)"
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        shutil.copy(REGLAS, tmp / "reglas.yml")
        rc, out = subprocess.run(["docker", "run", "--rm", "-v", f"{tmp}:/r:ro", "-w", "/r", "--entrypoint", "promtool",
                                  f"prom/prometheus:{IMAGENES['prom/prometheus']}", "check", "rules", "reglas.yml"],
                                 capture_output=True, text=True, timeout=120).returncode, ""
        exige(rc == 0, "promtool check rules pipeline/reglas.yml falla: bash mac/vigilancia.sh probar-reglas te dice dónde")
        r = evaluar_reglas(tmp)
        exige(not r["errores"], lambda: "promtool no pudo correr los escenarios: " + " | ".join(r["errores"]))
        malos = []
        for nombre, (_, evals) in ESCENARIOS.items():
            for minuto, alerta, debe in evals:
                etq = r["disparo"].get((nombre, alerta, minuto), [])
                if bool(etq) != debe:
                    malos.append(f"{nombre} min {minuto}: {alerta} {'NO disparó' if debe else 'DISPARÓ'}")
                for e in etq:
                    if f'familia="{FAMILIAS[alerta]}"' not in e:
                        malos.append(f"{nombre}: {alerta} sin familia=\"{FAMILIAS[alerta]}\" (Alertmanager la enruta y la calla por esa etiqueta)")
        pistas = {"a-red-caida": "¿la compuerta «unless on(banda) (…silencio…)» en las de modelo y equipo?",
                  "d-pocos-productos": "¿el mínimo de productos (dojo_drift_productos ≥ DRIFT_MIN_N)?",
                  "e-puente-caido": "¿PuenteCaido con up == 0 o absent()? sin el puente, Silencio no tiene con qué disparar",
                  "b-luz": "¿ModeloEmpeoro se calla cuando el PSI de la imagen pasa PSI_ALERTA?"}
        exige(not malos, lambda: "tus reglas contra los escenarios del laboratorio:\n    " + "\n    ".join(malos) +
              "".join(f"\n    pista {k}: {v}" for k, v in pistas.items() if any(m.startswith(k) for m in malos)))
    n = sum(len(e) for _, e in ESCENARIOS.values())
    return f"promtool: {len(ESCENARIOS)} escenarios, {n} evaluaciones en verde contra TUS reglas · la inhibición de Alertmanager en su lugar"


def check_vigila() -> str:
    c = caso()
    prom = (VIGILANCIA / "prometheus.yml").read_text()
    m = re.search(r"^\s*out_of_order_time_window:\s*(\S+)", sin_comentarios(prom), re.M)
    exige(m and duracion_s(m.group(1)) >= duracion_s(c["OOO_VENTANA"]),
          f"mac/vigilancia/prometheus.yml: out_of_order_time_window {m.group(1) if m else 'no está'}; hace falta ≥ {c['OOO_VENTANA']}: "
          "sin eso Prometheus RECHAZA lo que llega atrasado (400, «out of bounds») y un corte de red deja un hueco para siempre")
    r = re.search(r"retention:\s*\n\s*time:\s*(\S+)", sin_comentarios(prom))
    exige(r and duracion_s(r.group(1)) >= duracion_s(c["OOO_VENTANA"]), "mac/vigilancia/prometheus.yml: la retención tiene que ser al menos la ventana out-of-order")
    for n, cab in CAPTURAS_MAC.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt (REAL, en tu Mac): la página dice con qué comando sale")
        t = leer_texto(p)
        exige(t.startswith(cab) and not es_muestra(t), f"entrada/{n}.txt no empieza con «{cab}»")
    t = leer_texto(captura("mac-vigila"))
    exige("\n### fin" in t and re.search(r"^fallas 0$", t, re.M), "mac-vigila.txt: probar-vigila.sh no salió en verde (fallas ≠ 0 o se cortó)")
    for s in ("a-normal", "c-luz", "d-modelo-peor", "b-red-caida", "e-corte-de-luz"):
        exige(f"### {s}" in t, f"mac-vigila.txt: le falta el escenario {s}")
    exige("con su hora de origen" in t, "mac-vigila.txt: no probó que lo atrasado quede con su hora de origen")
    py = leer_texto(captura("mac-py36"))
    exige(re.search(r"^ok (\d+)/\1$", py, re.M), "mac-py36.txt: las pruebas en Python 3.6 no salieron todas bien")
    seg = kv(secciones(t).get("resultado", [])).get("segundos")
    return f"Prometheus acepta lo atrasado ({m.group(1)}) · la prueba grande en verde ({seg} s, 5 escenarios) · Python 3.6 en verde"


def check_capturas() -> str:
    muestras = 0
    for n, cab in CAPTURAS_JETSON.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt: córrelo (la hoja de corrida de la página) y bash mac/traer.sh")
        t = leer_texto(p)
        exige(t.startswith(cab), f"entrada/{n}.txt no empieza con «{cab}»: ¿es la salida del script?")
        exige("\n### fin" in t, f"entrada/{n}.txt no tiene «### fin»: el script no terminó o se cortó al copiarlo")
        muestras += es_muestra(t)
    s = secciones(leer_texto(captura("vigia-una-vez")))
    exige(any("ok" in l for l in s.get("validar", [])), "vigia-una-vez.txt: el registro de la Jetson no pasó metricas.validar")
    z = s.get("zonas", [])
    exige(any(l.startswith("CPU-therm ") for l in z) and any(l.startswith("GPU-therm ") for l in z),
          "vigia-una-vez.txt: no están las zonas CPU-therm y GPU-therm de la Jetson Nano (¿leyó el /sys de otro equipo?)")
    sv = secciones(leer_texto(captura("servicio")))
    cmds = [l for l in sv.get("comandos", []) if l.startswith("docker run")]
    exige(cmds and "banda-vigila" in cmds[0] and "--restart unless-stopped" in cmds[0], "servicio.txt: la banda no corre con la imagen de la estación 8")
    sr = kv(secciones(leer_texto(captura("sin-red"))).get("corte", []))
    exige(sr.get("minutos"), "sin-red.txt: no dice cuántos minutos se cortó")
    de = "con MUESTRAS" if muestras else "de tu Jetson"
    return f"{len(CAPTURAS_JETSON)} capturas {de} ({muestras} MUESTRA) · el vigía valida en la Jetson · la banda con la imagen nueva"


def check_listo() -> str:
    exige(DECISION.exists(), "falta decision.json: python3 pipeline/vigila.py (después de los pasos 2–7)")
    d = json.loads(DECISION.read_text())
    exige(d.get("esquema") == "borde/vigila v1", f"decision.json: esquema {d.get('esquema')}")
    ref = leer_json(REFERENCIA, {}) or {}
    exige(d["referencia"]["sha256"] == ref.get("sha256"), "decision.json es de otra referencia: python3 pipeline/vigila.py")
    dr = leer_json(DRIFT, {}) or {}
    exige(d["drift"]["ventanas"] == len(dr.get("ventanas", [])), "decision.json es de otro drift: python3 pipeline/vigila.py")
    hu = leer_json(HUECOS, {}) or {}
    exige(len(d["huecos"]) == len(hu.get("huecos", [])), "decision.json es de otros huecos: python3 pipeline/vigila.py")
    rg = leer_json(REGISTRO, {}) or {}
    exige(d["registro"]["escritos_mb_dia"] == rg.get("escritos_mb_dia"), "decision.json es de otro registro: python3 pipeline/vigila.py")
    exige(d["reglas"]["sha256"] == sha256_de(REGLAS), "decision.json es de otras reglas: python3 pipeline/vigila.py")
    causas = sorted({x["causa"] for x in d["huecos"]})
    de = "con MUESTRAS" if d.get("muestra") else "tu Jetson"
    return (f"{de}: {len(d['metricas'])} series · {d['drift']['ventanas']} ventanas de drift ({len(d['drift']['alertas'])} con alerta) · "
            f"silencios {', '.join(causas) or 'ninguno'} · {d['registro']['escritos_mb_dia']:.1f} MB/día → la banda se vigila sola")


from mundo.comun import CAPTURAS  # noqa: E402,F401

CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "hora": check_hora, "registro": check_registro, "referencia": check_referencia,
          "drift": check_drift, "huecos": check_huecos, "reglas": check_reglas, "vigila": check_vigila, "capturas": check_capturas,
          "listo": check_listo}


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
