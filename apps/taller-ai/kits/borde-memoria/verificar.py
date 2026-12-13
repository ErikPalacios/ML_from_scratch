"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python3 verificar.py                       # todos
    python3 verificar.py registro swap         # algunos

Corre en tu Mac, solo con Python (3.10 o más nuevo, sin paquetes). Lo que corre en la Jetson (jetson/) no lo corre: revisa que
esté escrito para el Python 3.6 de la Jetson y que no haya perdido sus guardas (el flush, MemAvailable, la restauración, la
guarda antes del OOM, nada en /etc/fstab). Prueba tu código con las muestras de mundo/muestras/ (el laboratorio y 7 variantes
que salen mal a propósito) y revisa que presupuesto.json, swap.json, energia.json y decision.json salgan de lo que tienes hoy
en entrada/.
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (CAPTURAS, CORRIDAS, CRUDO_PRUEBA, CSVS, DECISION, ENERGIA, ENTRADA, ESTACION3, LABORATORIO, PREDICCION,  # noqa: E402
                         PRESIONES, PRESUPUESTO, SCRIPTS_PY36, SCRIPTS_SH, SWAP, VARIANTES, captura, caso, csv, leer_texto, sha256_de)

CASO = {"FPS_META": 15, "TEMP_FRENO_CPU": 97, "TEMP_FRENO_GPU": 97.5, "TEMP_APAGADO": 102, "TEMP_PLL_DRAM": 70, "MINUTOS_SOSTENIDO": 10,
        "TEGRA_MS": 1000, "ZRAM_PRIORIDAD": 5}
POR_QUE = {
    "FPS_META": "la meta del caso: ≥ 15 FPS de punta a punta, el turno entero",
    "TEMP_FRENO_CPU": "la Nano frena la CPU a 97 °C (guía de L4T 32.7.1, «Thermal Specifications»)",
    "TEMP_FRENO_GPU": "la Nano frena la GPU a 97.5 °C (misma tabla)",
    "TEMP_APAGADO": "a 102 °C la Nano se apaga (misma tabla)",
    "TEMP_PLL_DRAM": "a 70 °C de PLL-therm la DRAM refresca más seguido (device tree de la Nano)",
    "MINUTOS_SOSTENIDO": "las corridas del laboratorio son de 10 minutos",
    "TEGRA_MS": "el registrador anota una línea por segundo",
    "ZRAM_PRIORIDAD": "nvzramconfig prende zram con swapon -p 5",
}
PY37_KW = {("run", "capture_output"): "3.7", ("run", "text"): "3.7", ("check_output", "text"): "3.7", ("Popen", "text"): "3.7"}
PY37_IMPORT = {"dataclasses": "3.7", "contextvars": "3.7", "importlib.resources": "3.7", "graphlib": "3.9", "zoneinfo": "3.9", "tomllib": "3.11"}
PY37_ATTR = {"perf_counter_ns": "3.7", "time_ns": "3.7", "monotonic_ns": "3.7", "process_time_ns": "3.7", "fromisoformat": "3.7",
             "breakpoint": "3.7", "isascii": "3.7", "removeprefix": "3.9", "removesuffix": "3.9", "ThreadingHTTPServer": "3.7"}
GUARDAS = {"registrar.py": (("f.flush()", "cada fila se baja al kernel: sin eso, un kill -9 pierde lo que estaba en el búfer de Python"),
                            ("os.fsync(", "y cada tanto a la microSD: sin eso, un corte de luz pierde lo que estaba en el kernel"),
                            ("start_new_session=True", "Ctrl+C le llega al registrador, que escribe su última fila y detiene a tegrastats")),
           "escalones.py": (('MEDIDA = "MemAvailable"', "MemFree no cuenta la page cache que Linux devuelve: el presupuesto saldría cientos de MiB corto"),),
           "presion.py": (("oom_score_adj", "si el kernel tiene que matar a alguien, que sea la prueba y no la cámara"),
                          ("disp - a.paso < a.reserva", "la guarda: se detiene antes de llegar al OOM killer")),
           "sostenido.sh": (("trap restaurar EXIT", "pase lo que pase, regresa el modo, los relojes y el ventilador"),
                            ("nvpmodel -m 0", "el modo de nvpmodel sobrevive al reinicio: hay que regresarlo a MAXN"),
                            ("jetson_clocks --restore", "deshace jetson_clocks"), ("TEMP_ABORTAR", "detiene la cámara antes del freno por calor"),
                            ('rm -f "$CLOCKS_CONF"', "jetson_clocks --store pregunta «Can I overwrite it?» si el archivo existe y el script se colgaría"),
                            ("temp_control", "el ventilador en manual para la corrida y en automático al final")),
           "swap.sh": (("swapon -p 0", "el archivo con menos prioridad que zram (5): se llena zram primero"),
                       ("/reset", "apagar zram es swapoff + reset: «systemctl stop nvzramconfig» no lo apaga"),
                       ("dd if=/dev/zero", "el archivo de swap con dd: con fallocate en ext4 puede tener huecos y swapon lo rechaza"))}
FSTAB = re.compile(r"(>>?\s*/etc/fstab|tee\s+(-a\s+)?/etc/fstab|sed\s+-i[^\n]*/etc/fstab)")
LINEA_NVIDIA = ("RAM 1158/3956MB (lfb 451x4MB) SWAP 0/1978MB (cached 0MB) IRAM 0/252kB(lfb 252kB) CPU [9%@102,4%@102,2%@102,4%@102] "
                "EMC_FREQ 1%@1600 GR3D_FREQ 0%@76 VIC_FREQ 0%@192 APE 25 PLL@24.5C CPU@27C PMIC@100C GPU@26.5C AO@33C thermal@26.75C "
                "POM_5V_IN 1892/1892 POM_5V_GPU 0/0 POM_5V_CPU 123/123")
LINEA_RARA = ("12-12-2026 10:00:00 RAM 2324/3956MB (lfb 21x1MB) SWAP 327/1978MB (cached 10MB) CPU [18%@921,21%@921,off,off] EMC_FREQ 0% "
              "GR3D_FREQ 97% PLL@40C CPU@43C PMIC@100C GPU@40C AO@46C thermal@41.5C POM_5V_GPU 2249/3295 POM_5V_IN 5623/6058 POM_5V_CPU 1357/633")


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


def secciones(texto: str) -> dict:
    partes = re.split(r"^### (.+)$", texto, flags=re.M)
    return {n: [l for l in c.splitlines() if l.strip()] for n, c in zip(partes[1::2], partes[2::2])}


def kv(lineas: list[str]) -> dict:
    return dict(l.split(" ", 1) for l in lineas if " " in l)


def d3() -> dict:
    p = ESTACION3 / "decision.json"
    exige(p.exists(), "falta entrada/estacion3/decision.json: cópiala de la estación 3 (~/dojo-b3/decision.json)")
    d = json.loads(p.read_text())
    exige(d.get("esquema") == "borde/camara v1", f"entrada/estacion3/decision.json no es la de la estación 3 (esquema {d.get('esquema')})")
    return d


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo en tu Mac")
    cuenta = {"txt": len([p for p in LABORATORIO.glob("*.txt")]), "csv": len(list(LABORATORIO.glob("*.csv"))),
              "prediccion": int((LABORATORIO / "prediccion.json").exists()), "estacion3": int((LABORATORIO / "estacion3" / "decision.json").exists()),
              "variantes": len(list(VARIANTES.iterdir()))}
    exige(cuenta == {"txt": 12, "csv": 6, "prediccion": 1, "estacion3": 1, "variantes": 7},
          f"mundo/muestras/ cambió: {cuenta} (el kit trae 12 .txt, 6 .csv, la predicción, la decisión de la estación 3 y 7 variantes)")
    c = caso()
    for k, v in CASO.items():
        exige(str(c.get(k)) == str(v), f"caso.env: {k}={c.get(k)}, y el laboratorio usa {v}: {POR_QUE[k]}")
    exige(c["TEMP_ABORTAR"] < c["TEMP_FRENO_CPU"], f"caso.env: TEMP_ABORTAR={c['TEMP_ABORTAR']} no queda antes del freno ({c['TEMP_FRENO_CPU']} °C): "
                                                   "sostenido.sh dejaría que la Jetson se frenara (o se apagara) antes de detener la cámara")
    exige(c["TEMP_INICIO_MAX"] < c["TEMP_OK_MAX"] < c["TEMP_ABORTAR"], "caso.env: TEMP_INICIO_MAX < TEMP_OK_MAX < TEMP_ABORTAR")
    exige(c["RESERVA_PRESION_MB"] >= 100, f"caso.env: RESERVA_PRESION_MB={c['RESERVA_PRESION_MB']}: con menos de 100 MiB la guarda llega tarde "
                                          "(el kernel necesita memoria para sí mismo, y el OOM killer actúa antes de que MemAvailable llegue a 0)")
    exige(str(c["SWAP_ARCHIVO"]).startswith("/var/") and ".." not in str(c["SWAP_ARCHIVO"]),
          f"caso.env: SWAP_ARCHIVO={c['SWAP_ARCHIVO']}: el archivo de swap va en /var/ (nunca en /etc ni en la raíz)")
    return (f"Python {sys.version.split()[0]} · 20 muestras y 7 variantes · caso.env con las cifras del laboratorio · "
            f"aborta a {c['TEMP_ABORTAR']} °C, antes del freno de {c['TEMP_FRENO_CPU']}")


def check_scripts() -> str:
    for p in SCRIPTS_PY36:
        b = p.read_bytes()
        exige(b"\r" not in b, f"{p.relative_to(RAIZ)}: saltos de Windows (CRLF); la Jetson quiere los de Linux (LF)")
        exige(b.startswith(b"#!/usr/bin/env python3\n"), f"{p.relative_to(RAIZ)}: empieza con «#!/usr/bin/env python3»")
        malos = py36(p)
        exige(not malos, lambda: f"{p.relative_to(RAIZ)} no corre en el Python 3.6 de la Jetson:\n    " + "\n    ".join(malos))
    for p in SCRIPTS_SH:
        b = p.read_bytes()
        exige(b"\r" not in b and b.startswith(b"#!/usr/bin/env bash\n"), f"{p.relative_to(RAIZ)}: «#!/usr/bin/env bash» y saltos de Linux (LF)")
    for nombre, guardas in GUARDAS.items():
        texto = (RAIZ / "jetson" / nombre).read_text()
        codigo = "\n".join(l for l in texto.splitlines() if not l.lstrip().startswith("#"))
        for g, porque in guardas:
            exige(g in codigo, f"jetson/{nombre} perdió «{g}»: {porque}")
    for p in sorted(x for x in (RAIZ / "jetson").glob("*") if x.is_file()):   # sin __pycache__/
        codigo = "\n".join(l for l in p.read_text().splitlines() if not l.lstrip().startswith("#"))
        m = FSTAB.search(codigo)
        exige(not m, lambda: f"jetson/{p.name} escribe en /etc/fstab («{m.group(0)}»): la estación no deja nada en /etc. Un swap en fstab se prende "
                             "solo en cada arranque, en la microSD, sin que nadie se acuerde de él")
    return (f"{len(SCRIPTS_PY36)} scripts para Python 3.6 · {len(SCRIPTS_SH)} de bash con saltos de Linux · flush y fsync, MemAvailable, la guarda "
            "antes del OOM, la restauración de sostenido.sh y nada en /etc/fstab")


def check_capturas() -> str:
    e3 = d3()
    muestras = 0
    for n, cab in CAPTURAS.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt: córrelo en la Jetson y bash mac/traer.sh (la hoja de corrida de la página)")
        t = leer_texto(p)
        exige(t.startswith(cab), f"entrada/{n}.txt no empieza con «{cab}»: ¿es la salida del script?")
        exige("\n### fin" in t, f"entrada/{n}.txt no tiene «### fin»: el script no terminó o se cortó al copiarlo")
        muestras += "MUESTRA" in t.splitlines()[0]
    for n, cab in CSVS.items():
        p = csv(n)
        exige(p.exists(), f"falta entrada/{n}.csv: bash mac/traer.sh")
        t = leer_texto(p)
        exige(t.startswith(cab), f"entrada/{n}.csv no empieza con «{cab}»")
        exige("\n# fin " in t, f"entrada/{n}.csv no tiene «# fin»: el registrador no cerró (¿se mató con kill -9 o se cortó la luz?)")
    exige((ENTRADA / CRUDO_PRUEBA).exists(), f"falta entrada/{CRUDO_PRUEBA}: las líneas crudas de la prueba del registrador")
    s = secciones(leer_texto(captura("escalones")))
    si = kv(s.get("sistema", []))
    exige(si.get("medida") == "MemAvailable", f"entrada/escalones.txt se midió con {si.get('medida')}: escalones.py tiene que medir MemAvailable")
    exige(si.get("falso") == "no", "entrada/escalones.txt es la del contenedor (--falso): no es una medición")
    exige(si.get("engine_sha256") == e3["engine_sha256"],
          f"entrada/escalones.txt usó otro engine (sha256 {str(si.get('engine_sha256'))[:16]}…) que el de la estación 3 ({e3['engine_sha256'][:16]}…)")
    for k in CORRIDAS:
        t = leer_texto(captura(f"sostenido-{k}"))
        cfg = kv(secciones(t).get("config", []))
        exige(cfg.get("engine_sha256") == e3["engine_sha256"], f"entrada/sostenido-{k}.txt usó otro engine que el de la estación 3")
        reg = kv(secciones(t).get("registro", []))
        epoch = next((l.split()[2] for l in leer_texto(csv(f"sostenido-{k}")).splitlines() if l.startswith("# inicio_epoch")), None)
        exige(reg.get("inicio_epoch") == epoch, f"entrada/sostenido-{k}.csv no es el registro de entrada/sostenido-{k}.txt (otro inicio_epoch): "
                                                "trae los dos de la misma corrida")
    exige(PREDICCION.exists(), "falta entrada/prediccion.json: tu predicción, ANTES de medir (la página dice cómo)")
    pred = json.loads(PREDICCION.read_text())
    faltan = [k for k in ("sistema", "gstreamer", "cuda", "bibliotecas", "engine", "resto_pipeline")
              if not isinstance(pred.get("partidas", {}).get(k), (int, float))]
    exige(not faltan, f"entrada/prediccion.json: faltan partidas (en MiB): {faltan}")
    return (f"{len(CAPTURAS)} capturas y {len(CSVS)} registros completos" + (f" ({muestras} de MUESTRA)" if muestras else " (todas tuyas)")
            + f" · con el engine de la estación 3 ({e3['engine_sha256'][:12]}…) · la predicción con sus 6 partidas")


def check_registro() -> str:
    rg = modulo("registro")
    d = sin_hacer(rg.parsear, LINEA_NVIDIA)
    esperado = {"ram_mb": 1158, "ram_total_mb": 3956, "swap_mb": 0, "swap_total_mb": 1978, "swap_cache_mb": 0, "cpu1_pct": 9, "cpu1_mhz": 102,
                "cpu4_pct": 4, "emc_pct": 1, "gr3d_pct": 0, "gr3d_mhz": 76, "temp_cpu": 27.0, "temp_gpu": 26.5, "temp_pll": 24.5, "temp_ao": 33.0,
                "temp_thermal": 26.75, "temp_pmic": 100.0, "pin_mw": 1892, "pin_avg_mw": 1892, "pgpu_mw": 0, "pcpu_mw": 123}
    malos = {k: (d.get(k), v) for k, v in esperado.items() if d.get(k) != v}
    exige(not malos, f"parsear() de la línea de NVIDIA (foro, Nano con L4T 32.5): (tuyo, esperado) {malos}")
    d = sin_hacer(rg.parsear, LINEA_RARA)
    esperado = {"ram_mb": 2324, "swap_mb": 327, "swap_cache_mb": 10, "cpu1_mhz": 921, "cpu3_pct": None, "cpu4_mhz": None, "emc_pct": 0,
                "gr3d_pct": 97, "gr3d_mhz": None, "temp_thermal": 41.5, "pin_mw": 5623, "pin_avg_mw": 6058, "pgpu_mw": 2249, "pcpu_mw": 1357}
    malos = {k: (d.get(k), v) for k, v in esperado.items() if d.get(k) != v}
    exige(not malos, f"parsear() de una línea con fecha delante, núcleos «off» (modo 5W), GR3D_FREQ sin «@» (tegrastats sin sudo) y los "
                     f"rieles en otro orden: (tuyo, esperado) {malos}. Un núcleo apagado y una frecuencia que no viene son None, no 0")
    lab = sin_hacer(rg.leer_csv, leer_texto(LABORATORIO / "registrar-prueba.csv"))
    exige(len(lab["filas"]) == 30 and lab["fin"] == "fin segundos filas 30" and lab["meta"].get("intervalo_ms") == "1000" and lab["muestra"],
          f"leer_csv() de la muestra: {len(lab['filas'])} filas, fin {lab['fin']!r}, meta {list(lab['meta'])[:4]}; se esperaban 30 filas, "
          "«fin segundos filas 30» y las líneas «# clave valor» de arriba en meta")
    crudas = [l.split(" ", 1)[1] for l in leer_texto(LABORATORIO / CRUDO_PRUEBA).splitlines() if " RAM " in l]
    for i, (linea, fila) in enumerate(zip(crudas, lab["filas"])):
        mio = sin_hacer(rg.parsear, linea)
        dif = {k: (mio.get(k), fila[k]) for k in rg.TEGRA if (mio.get(k) is None) != (fila[k] is None) or (fila[k] is not None and float(mio[k]) != fila[k])}
        exige(not dif, f"parsear() de la línea cruda {i + 1} de la muestra no da lo que escribió registrar.py en el CSV: (tuyo, CSV) {dif}")
    v = sin_hacer(rg.leer_csv, leer_texto(VARIANTES / "registrar-prueba-sin-flush.csv"))
    exige(v["fin"] is None and 0 < len(v["filas"]) < 30, f"leer_csv() de la variante sin flush: {len(v['filas'])} filas, fin {v['fin']!r}; se esperaban "
                                                         "menos de 30, sin «# fin», y la última fila cortada a la mitad fuera")
    filas = [{"t_s": float(t), "x": float(t)} for t in range(120)] + [{"t_s": 120.0, "x": None}]
    pm = sin_hacer(rg.por_minuto, filas, "x")
    exige(pm == [{"minuto": 0, "n": 60, "media": 29.5, "min": 0.0, "max": 59.0}, {"minuto": 1, "n": 60, "media": 89.5, "min": 60.0, "max": 119.0}],
          f"por_minuto() de 0..119 s con x = t: {pm}")
    pm = sin_hacer(rg.por_minuto, filas, "x", 30.0, 90.0)
    exige(pm == [{"minuto": 0, "n": 60, "media": 59.5, "min": 30.0, "max": 89.0}], f"por_minuto(desde=30, hasta=90): {pm}; el minuto 0 empieza en «desde»")
    reg = sin_hacer(rg.leer_csv, leer_texto(LABORATORIO / "sostenido-m0-sin.csv"))
    r = sin_hacer(rg.resumen, reg["filas"], 70.0, 400.0)
    exige(r["filas"] == len([f for f in reg["filas"] if 70 <= f["t_s"] < 400]) and r["temp_cpu_gpu_max"] < 100 and r["temp_max"]["ao"] > r["temp_max"]["cpu"]
          and "pmic" not in r["temp_max"] and r["gpu_max_mhz"] == {"inicio": 921.6, "min": 921.6} and r["pin_media_mw"] > 6000,
          f"resumen() de un tramo de sostenido-m0-sin: {r}; se esperaba el tramo [70, 400), sin PMIC (en la Nano es un 100 fijo), los topes "
          "de frecuencia (inicio y mínimo) y la potencia media")
    hoy = sin_hacer(rg.leer_csv, leer_texto(csv("registrar-prueba")))
    exige(hoy["fin"] and hoy["fin"].startswith("fin segundos") and len(hoy["filas"]) >= 25,
          f"entrada/registrar-prueba.csv: {len(hoy['filas'])} filas, fin {hoy['fin']!r}; corre registrar.py --etiqueta prueba --segundos 30")
    crudas = [l.split(" ", 1)[1] for l in leer_texto(ENTRADA / CRUDO_PRUEBA).splitlines() if " RAM " in l]
    exige(len(crudas) == len(hoy["filas"]), f"entrada/{CRUDO_PRUEBA} trae {len(crudas)} líneas con RAM y el CSV {len(hoy['filas'])} filas: no son de la misma corrida")
    sin_sudo = sum(1 for f in hoy["filas"] if f["gr3d_mhz"] is None)
    return (f"tu parsear() da lo mismo que registrar.py en las {len(lab['filas'])} líneas de la muestra · «off», sin «@», fecha y rieles en otro orden · "
            f"la tuya: {len(hoy['filas'])} filas" + (f" ({sin_sudo} sin frecuencia de GPU: ¿sin sudo?)" if sin_sudo else "") + (" (MUESTRA)" if hoy["muestra"] else ""))


def check_presupuesto() -> str:
    c = caso()
    pr = modulo("presupuesto")
    texto = leer_texto(LABORATORIO / "escalones.txt")
    esc = sin_hacer(pr.leer_escalones, texto)
    exige(set(esc["escalones"]) == {"reposo", "gstreamer", "cuda", "engine", "pipeline"} and esc["muestra"] and not esc["falso"]
          and esc["escalones"]["engine"]["meminfo"].get("NvMapMemUsed") and esc["escalones"]["pipeline"]["camara"].get("fps_punta") == "28.01"
          and esc["sistema"].get("medida") == "MemAvailable",
          lambda: f"leer_escalones() de la muestra: escalones {list(esc['escalones'])}, sistema {list(esc['sistema'])[:3]}; se esperaban los 5, "
                  "/proc/meminfo como {clave: kB} (con NvMapMemUsed) y el resumen de camara.py en pipeline")
    med = {l.split()[0]: float(l.split()[1]) for l in secciones(texto)["resumen"][1:]}
    total = int(re.search(r"MemTotal:\s+(\d+)", texto)[1]) / 1024
    part = sin_hacer(pr.partidas, esc)
    esperado = {"sistema": total - med["reposo"], "gstreamer": med["reposo"] - med["gstreamer"], "cuda": med["gstreamer"] - med["cuda"],
                "engine": med["cuda"] - med["engine"], "libre": med["pipeline"], "pipeline_total": med["reposo"] - med["pipeline"]}
    esperado["resto_pipeline"] = esperado["pipeline_total"] - esperado["gstreamer"] - esperado["cuda"] - esperado["engine"]
    malos = {k: (part.get(k), round(v, 1)) for k, v in esperado.items() if not cerca(part.get(k), v)}
    exige(not malos, f"partidas() de la muestra: (tuyo, esperado) {malos}. Cada pieza es lo que BAJÓ MemAvailable de un escalón al siguiente")
    pred = json.loads((LABORATORIO / "prediccion.json").read_text())
    cmp = sin_hacer(pr.comparar, pred, part)
    f = {x["partida"]: x for x in cmp}
    eb = f.get("engine_y_bibliotecas", {})
    exige([x["partida"] for x in cmp] == ["sistema", "gstreamer", "cuda", "engine_y_bibliotecas", "resto_pipeline", "libre"]
          and eb.get("predicho_mb") == 650 and cerca(eb.get("error_mb"), part["engine"] - 650) and cerca(f["libre"]["predicho_mb"], total - 1850)
          and cerca(f["cuda"]["error_pct"], round(100 * (part["cuda"] - 250) / part["cuda"], 1)),
          lambda: f"comparar() de la muestra: {cmp}; se esperaban 6 filas en ese orden, engine_y_bibliotecas = bibliotecas + engine de la "
                  "predicción (650), error = medido − predicho, % sobre lo medido, y libre = MemTotal − todo lo predicho")
    g = sin_hacer(pr.segundo_engine, part, c)
    exige(g["cabe"] and cerca(g["otro_proceso_mb"], part["cuda"] + part["engine"]) and cerca(g["sobra_mb"], part["libre"] - part["cuda"] - part["engine"] - c["MARGEN_MB"]),
          f"segundo_engine() de la muestra: {g}; otro proceso = su contexto + sus bibliotecas y su engine (cuda + engine), y cabe si sobra ≥ 0 tras MARGEN_MB")
    chico = dict(part, libre=part["cuda"] + part["engine"] + c["MARGEN_MB"] - 1)
    exige(not sin_hacer(pr.segundo_engine, chico, c)["cabe"], "segundo_engine() con 1 MiB de menos dice que cabe")
    for var, palabra in (("escalones-escritorio", "graphical.target"), ("escalones-memfree", "MemFree")):
        r = sin_hacer(pr.todo, c, VARIANTES / f"{var}.txt", LABORATORIO / "prediccion.json")
        exige(any(palabra in p for p in r["problemas"]), f"con la variante {var}: problemas {r['problemas']}; se esperaba uno sobre {palabra}")
    exige(PRESUPUESTO.exists(), "falta presupuesto.json: python3 pipeline/presupuesto.py")
    hecho = json.loads(PRESUPUESTO.read_text())
    exige(hecho["huellas"] == {"escalones.txt": sha256_de(captura("escalones")), "prediccion.json": sha256_de(PREDICCION)},
          "presupuesto.json no es de entrada/escalones.txt y entrada/prediccion.json de hoy (otra huella): python3 pipeline/presupuesto.py")
    exige(hecho == sin_hacer(pr.todo, c), "presupuesto.json no es lo que da presupuesto.py hoy (¿cambió tu código o caso.env?): python3 pipeline/presupuesto.py")
    exige(not hecho["problemas"], lambda: "entrada/escalones.txt no sirve para el presupuesto de la banda: " + "; ".join(hecho["problemas"]))
    g = hecho["segundo_engine"]
    return (f"muestras: partidas, predicción contra medido y segundo engine · escritorio y MemFree detectados · la tuya: libre {g['libre_mb']:,.0f} MiB, "
            f"segundo engine {'cabe' if g['cabe'] else 'NO cabe'} ({g['sobra_mb']:+,.0f} MiB)" + (" (MUESTRAS)" if hecho["muestra"] else ""))


def check_swap() -> str:
    c = caso()
    sw = modulo("swap")
    lab = {p: sin_hacer(sw.leer_presion, leer_texto(LABORATORIO / f"presion-{p}.txt")) for p in PRESIONES}
    z = lab["zram"]
    exige(z["config"] == "zram" and z["pide_mb"] == 3000 and z["paso_mb"] == 64 and len(z["trozos"]) == 43 and z["trozos"][-1]["mb"] == 2752
          and z["alto"].get("pedidos_mb") == 2752 and z["antes"].get("config_vista") == "zram" and len(z["antes"].get("swaps", [])) == 5
          and z["camara"].get("fps_durante") == 26.9 and z["muestra"],
          lambda: f"leer_presion() de la muestra de zram: config {z['config']}, {len(z['trozos'])} trozos, alto {z['alto']}, camara {z['camara']}")
    res = {p: sin_hacer(sw.resumen_presion, lab[p]) for p in PRESIONES}
    a, s = res["archivo"], res["sin-swap"]
    pout = lab["archivo"]["despues"]["pswpout_total"]
    ms = sorted(t["ms"] for t in lab["zram"]["trozos"])
    exige(cerca(a["a_swap_mb"], pout * 4 / 1024) and a["escrito_mb"] > 1000 and res["zram"]["ms_p50"] == sw.percentil(ms, 50)
          and s["guarda"] and res["zram"]["guarda"] and not a["guarda"] and cerca(a["caida_fps_pct"], round(100 * (a["fps_antes"] - a["fps_durante"]) / a["fps_antes"], 1)),
          lambda: f"resumen_presion() de las muestras: {res}; a_swap_mb = pswpout × 4 KiB, ms p50/p99 de los trozos, la guarda en zram y en sin-swap (no en el archivo), "
                  "y la caída de FPS en % de los de antes")
    rec = sin_hacer(sw.recomendar, list(res.values()), c)
    exige(rec["swap"] == "zram" and "archivo" in rec["descartadas"] and set(rec["validas"]) == {"zram", "sin-swap"},
          f"recomendar() de las muestras: {rec}; se esperaba zram (más memoria antes de la guarda), y el archivo fuera (FPS y microSD)")
    rec = sin_hacer(sw.recomendar, [dict(res["zram"], fps_durante=12.0), res["archivo"], res["sin-swap"]], c)
    exige(rec["swap"] == "sin-swap", f"recomendar() si zram bajara la cámara a 12 FPS: {rec['swap']}; se esperaba sin-swap")
    for var, palabra in (("swap-ver-olvido", "quitar-archivo"), ("swap-ver-fstab", "fstab")):
        e = sw.estado_final(leer_texto(VARIANTES / f"{var}.txt"), c)
        exige(any(palabra in p for p in e["problemas"]), f"estado_final() de la variante {var}: {e['problemas']}")
    exige(SWAP.exists(), "falta swap.json: python3 pipeline/swap.py")
    hecho = json.loads(SWAP.read_text())
    nuevo = sin_hacer(sw.todo, c)
    exige(hecho["huellas"] == nuevo["huellas"], "swap.json no es de las capturas que hay hoy en entrada/ (otra huella): python3 pipeline/swap.py")
    exige(hecho == nuevo, "swap.json no es lo que da swap.py hoy (¿cambió tu código o caso.env?): python3 pipeline/swap.py")
    exige(not hecho["estado_final"]["problemas"], lambda: "entrada/swap-ver.txt: la Jetson no quedó como de fábrica: " + "; ".join(hecho["estado_final"]["problemas"]))
    exige(hecho["recomendacion"]["swap"], lambda: f"ninguna prueba de presión cumple: {hecho['recomendacion']['descartadas']}")
    return (f"muestras: zram para la banda, el archivo fuera · la tuya: {hecho['recomendacion']['swap']}, y la Jetson quedó como de fábrica"
            + (" (MUESTRAS)" if hecho["muestra"] else ""))


def check_energia() -> str:
    c = caso()
    en = modulo("energia")
    e3 = json.loads((LABORATORIO / "estacion3" / "decision.json").read_text())
    k = sin_hacer(en.corrida, leer_texto(LABORATORIO / "sostenido-m1-sin.txt"), leer_texto(LABORATORIO / "sostenido-m1-sin.csv"), c)
    exige(k["etiqueta"] == "m1-sin" and k["modo"] == 1 and k["ventilador"] == "no" and len(k["fps_por_minuto"]) == 10 and k["segundos"] == 600
          and 18 < k["fps_peor_minuto"] <= k["fps_media"] < 20 and 55 < k["temp_max"] < 62 and len(k["temp_por_minuto"]) == 10
          and k["abortada"] is None and k["throttling"]["hay"] is False and cerca(k["mj_por_cuadro"], k["pin_media_mw"] / k["fps_media"], 0.11),
          lambda: f"corrida() de la muestra m1-sin: { {x: k.get(x) for x in ('etiqueta', 'modo', 'segundos', 'fps_media', 'fps_peor_minuto', 'temp_max', 'pin_media_mw', 'mj_por_cuadro', 'abortada')} }, "
                  f"{len(k['fps_por_minuto'])} minutos de FPS, throttling {k['throttling']}; se esperaban 10 minutos completos, ≈ 18.8 FPS, ≈ 58 °C y "
                  "mJ = mW / FPS, con la cámara alineada al registro por sus inicio_epoch")
    base = {"t_s": 0.0, "cpu_max_mhz": 1479.0, "gpu_max_mhz": 921.6, "temp_cpu": 70.0, "temp_gpu": 70.5, "temp_pll": 60.0}
    casos = [("topes iguales", [dict(base, t_s=float(i)) for i in range(20)], False, False),
             ("el tope de la GPU baja a 768 MHz", [dict(base, t_s=float(i), gpu_max_mhz=768.0 if i > 12 else 921.6) for i in range(20)], True, False),
             ("la CPU llega a 97 °C", [dict(base, t_s=float(i), temp_cpu=97.0 if i == 5 else 70.0) for i in range(20)], True, False),
             ("PLL a 71 °C", [dict(base, t_s=float(i), temp_pll=71.0) for i in range(20)], False, True),
             ("sin topes en el registro", [dict(base, t_s=float(i), cpu_max_mhz=None, gpu_max_mhz=None) for i in range(20)], None, False)]
    for nombre, filas, hay, dram in casos:
        t = sin_hacer(en.throttling, filas, c)
        exige(t["hay"] is hay and t["dram"] is dram, f"throttling() con {nombre}: hay {t['hay']}, dram {t['dram']}; se esperaba hay {hay}, dram {dram}. "
                                                     "Throttling = el TOPE de frecuencia bajó o CPU/GPU llegaron al freno; PLL ≥ 70 °C es solo aviso")
    carpeta = {x: (LABORATORIO / f"sostenido-{x}.txt", LABORATORIO / f"sostenido-{x}.csv") for x in CORRIDAS}
    r = sin_hacer(en.todo, c, carpeta, e3)
    d = r["decision"]
    exige(d["elegida"] == "m1-sin" and not d["ventilador_obligatorio"] and list(d["descartadas"]) == ["m0-sin"]
          and any("subía" in m for m in d["descartadas"]["m0-sin"]),
          f"decidir() de las muestras: {d}; se esperaba m1-sin (la de menos mW, con FAN_MW sumado a las de ventilador) y m0-sin fuera porque "
          "todavía subía al final")
    carpeta["m1-sin"] = (VARIANTES / "sostenido-m1-sin-caliente.txt", VARIANTES / "sostenido-m1-sin-caliente.csv")
    r = sin_hacer(en.todo, c, carpeta, e3)
    exige(r["decision"]["elegida"] == "m1-ven" and "m1-sin" in r["decision"]["descartadas"],
          f"con la variante m1-sin que empezó caliente: {r['decision']}; se esperaba m1-sin fuera (no se compara) y m1-ven elegida")
    exige(ENERGIA.exists(), "falta energia.json: python3 pipeline/energia.py")
    hecho = json.loads(ENERGIA.read_text())
    nuevo = sin_hacer(en.todo, c)
    exige(hecho["huellas"] == nuevo["huellas"], "energia.json no es de las corridas que hay hoy en entrada/ (otra huella): python3 pipeline/energia.py")
    exige(hecho == nuevo, "energia.json no es lo que da energia.py hoy (¿cambió tu código o caso.env?): python3 pipeline/energia.py")
    malos = [f"{x['etiqueta']}: {p}" for x in hecho["corridas"] for p in x["problemas"]]
    exige(not malos, lambda: "corridas que no se pueden comparar: " + "; ".join(malos))
    exige(hecho["decision"]["elegida"], lambda: f"ninguna corrida cumple: {hecho['decision']['descartadas']}")
    return ("muestras: m1-sin elegida, m0-sin fuera (no se estabiliza), el throttling por el tope · la tuya: " + hecho["decision"]["elegida"]
            + (" · ventilador obligatorio" if hecho["decision"]["ventilador_obligatorio"] else "") + (" (MUESTRAS)" if hecho["muestra"] else ""))


def check_listo() -> str:
    c = caso()
    exige(DECISION.exists(), "falta decision.json: python3 pipeline/energia.py (después de presupuesto.py y swap.py)")
    d = json.loads(DECISION.read_text())
    exige(d.get("esquema") == "borde/memoria v1", f"decision.json: esquema {d.get('esquema')}")
    exige(d["huellas"] == {"presupuesto.json": sha256_de(PRESUPUESTO), "swap.json": sha256_de(SWAP), "energia.json": sha256_de(ENERGIA)},
          "decision.json es de otros presupuesto.json, swap.json o energia.json: python3 pipeline/energia.py")
    exige(d["engine_sha256"] == d3()["engine_sha256"], "decision.json habla de otro engine que el de la estación 3: python3 pipeline/energia.py")
    exige(d["fps_sostenidos"] >= c["FPS_META"] and d["libre_mb"] > 0 and d["swap"],
          f"decision.json no llega: {d['fps_sostenidos']} FPS sostenidos, {d['libre_mb']} MiB libres, swap {d['swap']}")
    de = "con MUESTRAS" if d["muestra"] else "tu Jetson"
    return (f"{de}: modo {d['modo_nombre']}{', con ventilador' if d['ventilador'] else ', sin ventilador'} a {d['fps_sostenidos']} FPS sostenidos "
            f"({d['mj_por_cuadro']} mJ por cuadro) · swap {d['swap']} · {d['libre_mb']:,.0f} MiB libres, segundo engine "
            f"{'cabe' if d['segundo_engine_cabe'] else 'NO cabe'} → lista para las estaciones 5 y 7")


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "capturas": check_capturas, "registro": check_registro,
          "presupuesto": check_presupuesto, "swap": check_swap, "energia": check_energia, "listo": check_listo}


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
            print(f"{'✓' if ok else '✗'} {i:<12} {msg}", flush=True)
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
