"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python3 verificar.py                       # todos
    python3 verificar.py tiempos video         # algunos

Corre en tu Mac, solo con Python (3.10 o más nuevo, sin paquetes). Lo que corre en la Jetson (jetson/*.py) no lo corre:
revisa que esté escrito para el Python 3.6 de la Jetson y que no haya perdido sus guardas. Prueba tu código con las muestras
de mundo/muestras/ (5 capturas del laboratorio, la decisión de la estación 2, el guion y 4 variantes que salen mal a propósito)
y revisa que tiempos.json, veredictos.json, presupuesto.json y decision.json salgan de lo que tienes ahora en entrada/.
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
from mundo.comun import (CAPTURAS, CORRIDAS, DECISION, ESTACION2, IMX219, LABORATORIO, PRESUPUESTO, SCRIPTS_PY36, SCRIPTS_SH, TIEMPOS,  # noqa: E402
                         VARIANTES, VEREDICTOS, VIDEO, captura, caso, leer_texto, sha256_de)

CASO = {"LADO_RESIZE": 256, "LADO": 224, "FPS_META": 15, "LAT_META_MS": 100, "FALSOS_OK_MAX": 0, "MODO_ENERGIA": 0, "SEG_PRODUCTO": 1.5,
        "PREPROCESS_SHA256": "2fa4c527dcaedf5877119e31abfb4c67c81f7a5d0a54819d5cef669e08522d3b",
        "MOTOR_SHA256": "fbfc1ddb8f79b32fdbfb8881ce4980fc71f4764311392672a0853103cf4a5b6b"}
POR_QUE = {
    "LADO_RESIZE": "la receta de la estación 4: el lado corto a 256 y luego el centro de 224",
    "LADO": "la red recibe 224 × 224 (el contrato de la estación 4)",
    "FPS_META": "la meta del caso: ≥ 15 FPS de punta a punta",
    "LAT_META_MS": "la meta del caso: ≤ 100 ms de la foto al veredicto",
    "FALSOS_OK_MAX": "un producto equivocado que pasa es el error caro: la meta es ninguno",
    "MODO_ENERGIA": "la rama mide en MAXN (modo 0, 10 W)",
    "SEG_PRODUCTO": "el caso: un producto cada 1.5 s",
    "PREPROCESS_SHA256": "jetson/preprocess.py es byte por byte el de la estación 4",
    "MOTOR_SHA256": "jetson/motor.py es byte por byte el de la estación 2",
}
PY37_KW = {("run", "capture_output"): "3.7", ("run", "text"): "3.7", ("check_output", "text"): "3.7", ("Popen", "text"): "3.7"}
PY37_IMPORT = {"dataclasses": "3.7", "contextvars": "3.7", "importlib.resources": "3.7", "graphlib": "3.9", "zoneinfo": "3.9", "tomllib": "3.11"}
PY37_ATTR = {"perf_counter_ns": "3.7", "time_ns": "3.7", "monotonic_ns": "3.7", "process_time_ns": "3.7", "fromisoformat": "3.7",
             "breakpoint": "3.7", "isascii": "3.7", "removeprefix": "3.9", "removesuffix": "3.9", "ThreadingHTTPServer": "3.7"}
GUARDAS = {"gst.py": (("appsink drop=true max-buffers=1", "con la cámara, tirar el cuadro viejo: sin eso la cola crece sin fin"),
                      ("leaky=downstream", "el lector tubo también tira lo viejo"), ("nvarguscamerasrc", "la cámara CSI por Argus"),
                      ("nvvidconv", "la conversión en el hardware de imagen"), ("interpolation-method=1", "el VIC escala bilinear, como la receta"),
                      ("identity sync=true", "un video en tiempo real va al paso del archivo"), ("filesrc", "el video sin cámara")),
           "camara.py": (("[:, :, ::-1]", "OpenCV da BGR y la red se entrenó con RGB"), ("fuente.cerrar()", "suelta la cámara al terminar"),
                         ("KeyboardInterrupt", "Ctrl+C cierra bien: si no, nvargus-daemon se queda con la cámara"),
                         ("resize_center_crop", "la receta de la estación 4, sin tocarla"), ("cv2.CAP_GSTREAMER", "OpenCV con GStreamer")),
           "probar-camara.sh": (("gst-launch-1.0 -e", "-e manda EOS al terminar: la cadena se cierra en orden"), ("nvargus-daemon", "revisa el daemon")),
           "grabar.sh": (("gst-launch-1.0 -e", "sin -e el MP4 queda sin índice y no abre"),)}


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
                         + (" (usa time.perf_counter(), que da segundos con decimales)" if n.attr.endswith("_ns") else "")
                         + (" (en 3.6: class S(socketserver.ThreadingMixIn, http.server.HTTPServer))" if n.attr == "ThreadingHTTPServer" else ""))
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


def modo_sensor(c: dict) -> dict | None:
    """El modo de la IMX219 que puede dar CAP_ANCHO × CAP_ALTO a CAP_FPS (al menos ese tamaño y esos FPS), o None."""
    modos = json.loads(IMX219.read_text())["modos"]
    sirven = [m for m in modos if m["ancho"] >= c["CAP_ANCHO"] and m["alto"] >= c["CAP_ALTO"] and m["fps"] >= c["CAP_FPS"] - 0.01]
    return min(sirven, key=lambda m: m["ancho"] * m["alto"]) if sirven else None


def kv(lineas: list[str]) -> dict:
    return dict(l.split(" ", 1) for l in lineas if " " in l)


def seccion(texto: str, nombre: str) -> list[str]:
    m = re.search(rf"\n### {re.escape(nombre)}\n(.*?)(?=\n### )", texto, re.S)
    return [l for l in m.group(1).splitlines() if l.strip()] if m else []


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo en tu Mac")
    cuenta = {"laboratorio": len(list(LABORATORIO.glob("*.txt"))), "variantes": len(list(VARIANTES.iterdir())),
              "estacion2": int((LABORATORIO / "estacion2" / "decision.json").exists()), "guion": int((LABORATORIO / "guion.csv").exists())}
    exige(cuenta == {"laboratorio": 5, "variantes": 4, "estacion2": 1, "guion": 1}, f"mundo/muestras/ cambió: {cuenta} (el kit trae 5, 4, 1 y 1)")
    c = caso()
    for k, v in CASO.items():
        exige(str(c.get(k)) == str(v), f"caso.env: {k}={c.get(k)}, y el laboratorio usa {v}: {POR_QUE[k]}")
    m = modo_sensor(c)
    modos = ", ".join(f"{x['ancho']}×{x['alto']}@{x['fps']:.0f}" for x in json.loads(IMX219.read_text())["modos"])
    exige(m, f"caso.env pide capturar {c['CAP_ANCHO']}×{c['CAP_ALTO']} a {c['CAP_FPS']} FPS, y la IMX219 no tiene un modo que lo dé "
             f"(mundo/imx219.json: {modos}). Argus elegiría otro modo o no abriría: los FPS no serían los que crees")
    exige(c["CAP_FLIP"] in range(8), f"caso.env: CAP_FLIP={c['CAP_FLIP']}: nvvidconv flip-method va de 0 a 7")
    exige(0.34 <= c["UMBRAL_P"] < 1, f"caso.env: UMBRAL_P={c['UMBRAL_P']}: entre 0.34 y 1 (con 13 clases, menos de 1/3 es casi adivinar)")
    exige(isinstance(c["VOTO_VENTANA"], int) and c["VOTO_VENTANA"] >= 1, "caso.env: VOTO_VENTANA es un entero ≥ 1")
    exige(c["VOTO_VENTANA"] / c["FPS_META"] < c["SEG_PRODUCTO"] / 2,
          f"caso.env: VOTO_VENTANA={c['VOTO_VENTANA']} cuadros a {c['FPS_META']} FPS son {c['VOTO_VENTANA'] / c['FPS_META']:.2f} s: más de la mitad "
          f"de lo que dura un producto ({c['SEG_PRODUCTO']} s); el veredicto llegaría tarde")
    return (f"Python {sys.version.split()[0]} · 11 muestras · caso.env con las cifras del laboratorio · {c['CAP_ANCHO']}×{c['CAP_ALTO']}@{c['CAP_FPS']} "
            f"cabe en el modo {m['ancho']}×{m['alto']}@{m['fps']:.0f} de la IMX219")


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
    for n, k, de in (("preprocess.py", "PREPROCESS_SHA256", "la estación 4 (kits/gpu-casa-entrenar/mundo/preprocess.py)"),
                     ("motor.py", "MOTOR_SHA256", "la estación 2 (kits/borde-tensorrt/jetson/motor.py)")):
        p = RAIZ / "jetson" / n
        exige(sha256_de(p) == c[k], lambda: f"jetson/{n} no es el de {de} (sha256 {sha256_de(p)[:16]}…, se espera {c[k][:16]}…): cópialo otra vez, "
                                            "sin tocarlo. Si la cámara preprocesa distinto que el entrenamiento, el modelo ve cuadros que nunca vio")
    for nombre, guardas in GUARDAS.items():
        texto = (RAIZ / "jetson" / nombre).read_text()
        for g, porque in guardas:
            exige(g in texto, f"jetson/{nombre} perdió «{g}»: {porque}")
    return (f"{len(SCRIPTS_PY36)} scripts para Python 3.6 · {len(SCRIPTS_SH)} de bash con saltos de Linux · preprocess.py y motor.py iguales a "
            "los de las estaciones 4 y 2 · guardas de la cadena, del BGR y de la cámara")


def check_camara() -> str:
    c = caso()
    ti = modulo("tiempos")
    s = sin_hacer(ti.secciones, "# cabecera\n\n### uno\na\n\nb\n### dos\n### fin\nno")
    exige(s == {"cabecera": ["# cabecera"], "uno": ["a", "b"], "dos": []}, f"secciones(): {s}")
    k = sin_hacer(ti.camara, sin_hacer(ti.secciones, leer_texto(LABORATORIO / "probar-camara.txt")))
    exige(k["video"] == ["/dev/video0"] and k["argus_activo"] and k["foto"] and k["cv2_gstreamer"] and k["cv2"] == "4.1.1" and not k["errores"]
          and cerca(k["fps_media"], 30.0, 1e-9) and len(k["modos"]) == 5 and {"ancho": 1280, "alto": 720, "fps": 59.999999} in k["modos"],
          lambda: f"camara() de la muestra: {k}; se esperaba /dev/video0, nvargus activo, foto, cv2 4.1.1 con GStreamer, 30.0 FPS y los 5 modos "
                  "de Argus (cada uno una vez)")
    k = sin_hacer(ti.camara, sin_hacer(ti.secciones, leer_texto(VARIANTES / "probar-camara-argus.txt")))
    exige(not k["foto"] and k["fps_media"] is None and any("Failed to create CaptureSession" in e for e in k["errores"]),
          f"camara() de la variante probar-camara-argus: foto {k['foto']}, fps {k['fps_media']}, errores {k['errores'][:2]}; se esperaba sin foto, "
          "sin FPS y el «Failed to create CaptureSession»")
    p = captura("probar-camara")
    exige(p.exists(), "falta entrada/probar-camara.txt: bash ~/dojo/camara/probar-camara.sh en la Jetson y bash mac/traer.sh")
    k = sin_hacer(ti.camara, sin_hacer(ti.secciones, leer_texto(p)))
    exige(k["video"], "entrada/probar-camara.txt: no hay /dev/video0. La Jetson no ve la cámara: el cable plano (los contactos hacia el disipador "
                      "en la B01; CAM0 = sensor-id 0) y sudo dmesg | grep -i imx219")
    exige(not k["errores"] and k["foto"],
          lambda: "entrada/probar-camara.txt: la cámara no dio ni una foto (" + "; ".join(k["errores"][:2]) + "). «Failed to create CaptureSession» = "
                  "otro proceso tiene la cámara o nvargus-daemon quedó colgado: ps aux | grep gst-launch, sudo systemctl restart nvargus-daemon "
                  "(a veces dos veces, o reiniciar la Nano) y bash ~/dojo/camara/probar-camara.sh otra vez")
    exige(k["fps_media"] and k["fps_media"] >= 0.9 * c["CAP_FPS"], f"entrada/probar-camara.txt: la cámara sola da {k['fps_media']} FPS, y caso.env pide "
                                                                  f"{c['CAP_FPS']}: ¿poca luz (la exposición larga baja los FPS)? ¿otro modo?")
    exige(k["cv2_gstreamer"], f"entrada/probar-camara.txt: el cv2 {k['cv2']} que importa Python no trae GStreamer: camara.py se detendría. El de JetPack "
                              "lo trae (libopencv-python); ¿un opencv-python de pip lo tapa? pip3 list | grep -i opencv")
    de = "MUESTRA" if "MUESTRA" in leer_texto(p).splitlines()[0] else "tuya"
    return f"probar-camara ({de}): /dev/video0, nvargus activo, {len(k['modos'])} modos, foto y {k['fps_media']} FPS sola · cv2 {k['cv2']} con GStreamer"


def check_capturas() -> str:
    c = caso()
    e2p = ESTACION2 / "decision.json"
    exige(e2p.exists(), "falta entrada/estacion2/decision.json: cópiala de la estación 2 (~/dojo-b2/borde-tensorrt/decision.json)")
    e2 = json.loads(e2p.read_text())
    exige(e2.get("esquema") == "borde/decision v1" and e2.get("engine_sha256"), "entrada/estacion2/decision.json no es la de la estación 2 (esquema borde/decision v1)")
    gsha = sha256_de(VIDEO / "guion.csv") if (VIDEO / "guion.csv").exists() else None
    exige(gsha, "falta entrada/video/guion.csv: lo hace mac/hacer-video.py (o cópialo de mundo/muestras/laboratorio/)")
    muestras = 0
    for n, cab in CAPTURAS.items():
        p = captura(n)
        exige(p.exists(), f"falta entrada/{n}.txt: córrelo en la Jetson y bash mac/traer.sh (el kit trae las MUESTRAS)")
        try:
            t = leer_texto(p)
        except ValueError as e:
            raise Falla(str(e))
        exige(t.startswith(cab), f"entrada/{n}.txt no empieza con «{cab}»: ¿es la salida del script?")
        exige("\n### fin" in t, f"entrada/{n}.txt no tiene «### fin»: el script no terminó o se cortó al copiarlo")
        muestras += "MUESTRA" in t.splitlines()[0]
        if not n.startswith("correr-"):
            continue
        exige("\n### alto\n" not in t, lambda: f"entrada/{n}.txt se detuvo: {seccion(t, 'alto')[:1]}. Lee sus arreglos (sed -n '/### alto/,$p' entrada/{n}.txt)")
        eng, ver, cfg = kv(seccion(t, "engine")), kv(seccion(t, "versiones")), kv(seccion(t, "config"))
        exige(eng.get("sha256") == e2["engine_sha256"],
              f"entrada/{n}.txt se corrió con otro engine (sha256 {str(eng.get('sha256'))[:16]}…) que el de entrada/estacion2/decision.json "
              f"({e2['engine_sha256'][:16]}…): ¿se reconstruyó en la estación 2? Lleva la decisión de hoy (mac/llevar.sh) y corre otra vez")
        exige(eng.get("labels_sha256") == e2.get("labels_sha256"), f"entrada/{n}.txt usó otro labels.json que el de la estación 2: cada respuesta saldría "
                                                                   "con el nombre de otra clase")
        exige(ver.get("preprocess_sha256") == c["PREPROCESS_SHA256"] and ver.get("motor_sha256") == c["MOTOR_SHA256"],
              f"entrada/{n}.txt se corrió con otro preprocess.py o motor.py en la Jetson: lleva jetson/ otra vez (mac/llevar.sh)")
        if n.startswith("correr-video"):
            exige(cfg.get("guion_sha256") == gsha, f"entrada/{n}.txt es de otro guion (guion_sha256 {str(cfg.get('guion_sha256'))[:16]}…) que "
                                                   f"entrada/video/guion.csv ({gsha[:16]}…): lleva el video y su guion juntos (mac/llevar.sh)")
    return (f"{len(CAPTURAS)} capturas completas" + (f" ({muestras} de MUESTRA)" if muestras else " (todas tuyas)") +
            f" · con el engine de la estación 2 ({e2['precision']}, {e2['engine_sha256'][:12]}…) · el guion del video por huella")


def check_tiempos() -> str:
    c = caso()
    ti = modulo("tiempos")
    filas = sin_hacer(ti.cuadros, ["i,t,producto,orden,espera_ms,pre_ms,inf_ms,pos_ms,total_ms,top1,p,veredicto_cuadro,veredicto_voto",
                                   "0,0.000,3,Milk,1.50,19.60,31.30,0.45,51.35,Milk,0.9100,ok,dudoso"])
    exige(filas == [{"i": 0, "t": 0.0, "producto": 3, "orden": "Milk", "espera_ms": 1.5, "pre_ms": 19.6, "inf_ms": 31.3, "pos_ms": 0.45, "total_ms": 51.35,
                     "top1": "Milk", "p": 0.91, "veredicto_cuadro": "ok", "veredicto_voto": "dudoso"}], f"cuadros() de una fila: {filas}")
    pc = sin_hacer(ti.percentiles, [float(x) for x in range(1, 101)])
    exige(pc == {"p50": 50.5, "p95": 95.05, "p99": 99.01, "media": 50.5}, f"percentiles() de 1 a 100: {pc}; se esperaba p50 50.5, p95 95.05, p99 99.01 "
                                                                         "y media 50.5 (interpolación lineal, como numpy)")
    for corrida in CORRIDAS:
        t = leer_texto(LABORATORIO / f"correr-{corrida}.txt")
        r = sin_hacer(ti.tiempos, sin_hacer(ti.secciones, t), c)
        res = kv(seccion(t, "resumen"))
        n, seg = int(res["cuadros"]), float(res["segundos"])
        exige(r["corrida"] == corrida and r["estado"] == "ok" and r["cuadros"] == n and cerca(r["fps_punta"], round(n / seg, 2), 1e-9)
              and cerca(r["partes"]["pre"]["media"], float(res["pre_ms_media"]), 0.01) and r["cuello"] == "inf" and not r["cola"]["hay"]
              and r["modo_id"] == 0 and r["fps_fuente"] == 30.0 and r["cada_cuadro"] == corrida.startswith("video"),
              lambda: f"tiempos() de correr-{corrida}: {r['corrida']}, {r['cuadros']} cuadros, {r['fps_punta']} FPS, pre media "
                      f"{(r.get('partes') or {}).get('pre', {}).get('media')}, cuello {r['cuello']}, cola {r['cola']['hay']}, modo {r['modo_id']}; "
                      f"se esperaba {n} cuadros, {round(n / seg, 2)} FPS, pre media {res['pre_ms_media']}, cuello inf, sin cola, MAXN (0)")
        exige(cerca(r["latencia_ms"], round(r["partes"]["total"]["p99"] + 1000 / 30, 1), 1e-9) and r["tegra"]["ram_pico_mb"] and r["engine_sha256"],
              f"tiempos() de correr-{corrida}: latencia_ms = p99 de total + 1000 / CAP_FPS ({r['latencia_ms']}), tegra.ram_pico_mb y engine_sha256")
    r = sin_hacer(ti.tiempos, sin_hacer(ti.secciones, leer_texto(VARIANTES / "correr-camara-cpu-sin-drop.txt")), c)
    exige(r["cola"]["hay"] and r["cola"]["retraso_final_s"] > 5 and r["partes"]["espera"]["p50"] < 1,
          f"tiempos() de la variante sin drop: cola {r['cola']}, espera p50 {r['partes']['espera']['p50']}; se esperaba cola, más de 5 s de retraso al "
          "final y la espera casi en cero (los cuadros ya estaban apilados)")
    exige(TIEMPOS.exists(), "falta tiempos.json: python3 pipeline/tiempos.py")
    hecho = json.loads(TIEMPOS.read_text())
    nuevo = sin_hacer(ti.todo, c)
    exige(hecho["huellas"] == nuevo["huellas"], "tiempos.json no es de las capturas que hay hoy en entrada/ (otra huella): python3 pipeline/tiempos.py")
    exige(hecho == nuevo, "tiempos.json no es lo que da tiempos.py hoy (¿cambió tu código?): python3 pipeline/tiempos.py")
    colas = [k for k, x in hecho["corridas"].items() if x["cola"]["hay"]]
    exige(not colas, lambda: "en entrada/ hay corridas con cola: " + "; ".join(f"{k}: {hecho['corridas'][k]['cola']['por_que']}" for k in colas)
                             + ". Revisa la cadena (### gst de la captura): con la cámara, appsink drop=true max-buffers=1 (python3 ~/dojo/camara/gst.py --imprimir camara cpu)")
    f = hecho["corridas"]
    return " · ".join(f"{k} {x['fps_punta']} FPS (cuello {x['cuello']})" for k, x in f.items() if x["estado"] == "ok") + (" (MUESTRAS)" if hecho["muestra"] else "")


def check_video() -> str:
    c = caso()
    ve, ti = modulo("veredictos"), modulo("tiempos")
    v = sin_hacer(ve.votar, ["dudoso", "ok", "ok", "no", "ok", "ok", "no", "no"], [1, 1, 1, 1, 2, 2, 2, 2], 3)
    exige(v == ["dudoso", "dudoso", "ok", "ok", "dudoso", "dudoso", "ok", "no"], f"votar() con ventana 3 y dos productos: {v}; se esperaba "
                                                                                 "dudoso mientras se llena, el más repetido, y la ventana vacía al cambiar de producto")
    v = sin_hacer(ve.votar, ["ok", "no", "ok", "no"], [1, 1, 1, 1], 2)
    exige(v == ["dudoso", "dudoso", "dudoso", "dudoso"], f"votar() con empates: {v}; un empate es «dudoso»")
    f = lambda i, t, prod, top1, vc: {"i": i, "t": t, "producto": prod, "top1": top1, "veredicto_cuadro": vc}  # noqa: E731
    g = [{"n": "1", "t_ini": "0.0", "clase": "Milk", "orden": "Milk", "esperado": "ok"}, {"n": "2", "t_ini": "1.0", "clase": "Apple", "orden": "Pear", "esperado": "no"}]
    filas = [f(0, 0.0, 1, "Pear", "no"), f(1, 0.1, 1, "Milk", "ok"), f(2, 0.2, 1, "Milk", "ok"), f(3, 1.0, 2, "Pear", "ok"), f(4, 1.1, 2, "Apple", "no")]
    pp = sin_hacer(ve.por_producto, filas, g, 1)
    exige([p["salida"] for p in pp["productos"]] == ["no", "ok"] and pp["falsos_ok"] == [2] and pp["falsos_no"] == [1] and pp["bien"] == 0
          and pp["productos"][1]["t_firme"] == 0.0 and pp["exactitud_cuadros"] == 0.6 and pp["productos"][0]["top1_bien"] == 2,
          f"por_producto() con ventana 1: {pp}; el primer cuadro firme decide: el 1 sale «no» (falso no) y el 2 «ok» (falso ok)")
    pp = sin_hacer(ve.por_producto, filas, g, 2)
    exige([p["salida"] for p in pp["productos"]] == ["ok", "sin veredicto"] and pp["sin_veredicto"] == [2] and pp["productos"][0]["t_firme"] == 0.2,
          f"por_producto() con ventana 2: {[(p['salida'], p['t_firme']) for p in pp['productos']]}; se esperaba ok a los 0.2 s y «sin veredicto»")
    a = sin_hacer(ve.acuerdo, [{"i": 0, "top1": "Milk"}, {"i": 1, "top1": "Pear"}], [{"i": 0, "top1": "Milk"}, {"i": 1, "top1": "Apple"}])
    exige(a == {"cuadros": 2, "iguales": 1, "acuerdo": 0.5, "distintos": [1]}, f"acuerdo() de prueba: {a}")
    _, guion = ve.leer_guion(LABORATORIO / "guion.csv")

    def de(p: Path, ventana: int) -> dict:
        return sin_hacer(ve.por_producto, sin_hacer(ti.cuadros, sin_hacer(ti.secciones, leer_texto(p))["cuadros"]), guion, ventana)

    cpu, bgr, uno = de(LABORATORIO / "correr-video-cpu.txt", 5), de(VARIANTES / "correr-video-cpu-bgr.txt", 5), de(LABORATORIO / "correr-video-cpu.txt", 1)
    exige(cpu["falsos_ok"] == [] and cpu["bien"] >= 36, f"por_producto() de la muestra video-cpu con ventana 5: {cpu['bien']} bien, falsos ok {cpu['falsos_ok']}")
    exige(bgr["falsos_ok"] and bgr["bien"] < cpu["bien"] - 5, f"por_producto() de la variante BGR: {bgr['bien']} bien, falsos ok {bgr['falsos_ok']}; "
                                                              "se esperaba que se cayera y dejara pasar al menos uno equivocado")
    exige(len(uno["falsos_ok"]) >= 2, f"por_producto() de video-cpu con ventana 1: falsos ok {uno['falsos_ok']}; con un solo cuadro, un reflejo decide")
    exige(VEREDICTOS.exists(), "falta veredictos.json: python3 pipeline/veredictos.py")
    hecho = json.loads(VEREDICTOS.read_text())
    nuevo = sin_hacer(ve.todo, c)
    exige(hecho["huellas"] == nuevo["huellas"], "veredictos.json no es de las capturas y el guion de hoy: python3 pipeline/veredictos.py")
    exige(hecho == nuevo, "veredictos.json no es lo que da veredictos.py hoy (¿cambió tu código o caso.env?): python3 pipeline/veredictos.py")
    exige(not hecho["problemas"], lambda: "veredictos.json: " + "; ".join(hecho["problemas"]))
    exige(set(hecho["corridas"]) == {"video-cpu", "video-vic"}, f"veredictos.json tiene {list(hecho['corridas'])}: faltan corridas --cada-cuadro del video")
    malos = {k: r["falsos_ok"] for k, r in hecho["corridas"].items() if len(r["falsos_ok"]) > c["FALSOS_OK_MAX"]}
    exige(not malos, lambda: f"con el video pasan productos equivocados (falsos ok, voto de {hecho['ventana']} cuadros): "
                             + "; ".join(f"{k}: {v}" for k, v in malos.items()) + ". Mira veredictos.md: ¿qué cuadros decidieron? (grep en la captura)")
    r = hecho["corridas"]
    return (" · ".join(f"{k} {x['bien']}/{len(x['productos'])} bien, {len(x['falsos_ok'])} falsos ok" for k, x in r.items())
            + f" · cpu contra vic {hecho['acuerdo_cpu_vic']['acuerdo']:.2%} de cuadros iguales" + (" (MUESTRAS)" if hecho["muestra"] else ""))


def check_presupuesto() -> str:
    c = caso()
    ti, ve, pr = modulo("tiempos"), modulo("veredictos"), modulo("presupuesto")
    e2 = json.loads((LABORATORIO / "estacion2" / "decision.json").read_text())
    lab = c | {"VOTO_VENTANA": 5, "UMBRAL_P": 0.6}   # las muestras se prueban con las cifras del laboratorio, aunque caso.env cambie

    def decide(cambios: dict) -> tuple[list, dict]:
        arch = {n: LABORATORIO / f"{n}.txt" for n in CAPTURAS} | {n: VARIANTES / f"{v}.txt" for n, v in cambios.items()}
        t = sin_hacer(ti.todo, lab, arch)
        v = sin_hacer(ve.todo, lab, arch, LABORATORIO / "guion.csv")
        filas = [sin_hacer(pr.fila, k, t, v, e2, lab) for k, x in t["corridas"].items() if not x["cada_cuadro"]]
        return filas, sin_hacer(pr.decidir, filas, lab)

    filas, d = decide({})
    f = {x["corrida"]: x for x in filas}
    exige(set(f) == {"camara-cpu", "camara-vic"} and f["camara-cpu"]["valida"] and f["camara-vic"]["valida"] and d["elegida"] == "camara-vic"
          and f["camara-vic"]["falsos_ok"] == 0,
          lambda: f"con las muestras: filas {list(f)}, motivos {[x['motivos'] for x in filas]}, elegida {d['elegida']}; se esperaba que las dos de "
                  "la cámara cumplieran y ganara camara-vic (más FPS), con los falsos ok de video-vic")
    filas, d = decide({"correr-camara-cpu": "correr-camara-cpu-sin-drop"})
    m = next(x for x in filas if x["corrida"] == "camara-cpu")
    exige(not m["valida"] and any("cola" in x for x in m["motivos"]) and d["elegida"] == "camara-vic",
          f"con camara-cpu sin drop: {m['motivos']}, elegida {d['elegida']}; se esperaba camara-cpu fuera por la cola")
    filas, d = decide({"correr-video-cpu": "correr-video-cpu-bgr"})
    m = next(x for x in filas if x["corrida"] == "camara-cpu")
    exige(not m["valida"] and any("equivocado" in x for x in m["motivos"]), f"con video-cpu en BGR: camara-cpu {m['motivos']}; se esperaba fuera por "
                                                                            "los productos equivocados que deja pasar el preprocesado de la CPU")
    otra = json.loads((VARIANTES / "decision-otro-engine.json").read_text())
    t = sin_hacer(ti.todo, lab, {n: LABORATORIO / f"{n}.txt" for n in CAPTURAS})
    v = sin_hacer(ve.todo, lab, {n: LABORATORIO / f"{n}.txt" for n in CAPTURAS}, LABORATORIO / "guion.csv")
    m = sin_hacer(pr.fila, "camara-vic", t, v, otra, lab)
    exige(not m["valida"] and any("engine" in x for x in m["motivos"]), f"con la decisión de otro engine: {m['motivos']}; se esperaba fuera por el engine")
    exige(PRESUPUESTO.exists(), "falta presupuesto.json: python3 pipeline/presupuesto.py")
    p = json.loads(PRESUPUESTO.read_text())
    exige(p["huellas"] == {"tiempos.json": sha256_de(TIEMPOS), "veredictos.json": sha256_de(VEREDICTOS),
                           "decision-estacion2.json": sha256_de(ESTACION2 / "decision.json")},
          "presupuesto.json no es de tiempos.json, veredictos.json y la decisión de la estación 2 de hoy: python3 pipeline/presupuesto.py")
    hoy = sin_hacer(pr.todo, c, json.loads(TIEMPOS.read_text()), json.loads(VEREDICTOS.read_text()), json.loads((ESTACION2 / "decision.json").read_text()))
    exige(p["filas"] == hoy["filas"] and p["decision"] == hoy["decision"], "presupuesto.json no es lo que da presupuesto.py hoy: python3 pipeline/presupuesto.py")
    return ("muestras: camara-vic elegida · sin drop, camara-cpu fuera por la cola · en BGR, fuera por falsos ok · otro engine, fuera · la tuya: "
            f"{p['decision']['elegida']}" + (" (MUESTRAS)" if p["muestra"] else ""))


def check_listo() -> str:
    c = caso()
    exige(DECISION.exists(), lambda: "falta decision.json: python3 pipeline/presupuesto.py (solo se escribe si alguna corrida cumple). "
                                     + ("Descartadas: " + "; ".join(f"{k}: {m}" for k, m in json.loads(PRESUPUESTO.read_text())["decision"]["descartadas"].items())
                                        if PRESUPUESTO.exists() else ""))
    d = json.loads(DECISION.read_text())
    exige(d["huella_presupuesto"] == sha256_de(PRESUPUESTO), "decision.json es de otro presupuesto.json: python3 pipeline/presupuesto.py")
    e2 = json.loads((ESTACION2 / "decision.json").read_text())
    exige(d["engine_sha256"] == e2["engine_sha256"], "decision.json habla de otro engine que el de la estación 2: python3 pipeline/presupuesto.py")
    exige(d["fps_punta"] >= c["FPS_META"] and d["latencia_ms"] <= c["LAT_META_MS"] and d["falsos_ok"] <= c["FALSOS_OK_MAX"],
          f"decision.json no llega a la meta: {d['fps_punta']} FPS, {d['latencia_ms']} ms, {d['falsos_ok']} falsos ok")
    de = "con MUESTRAS" if d["muestra"] else "tu Jetson"
    return f"{de}: {d['fuente']} con --pre {d['pre']} a {d['fps_punta']} FPS (latencia ≈ {d['latencia_ms']} ms, {d['falsos_ok']} falsos ok) → lista para la estación 4"


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "camara": check_camara, "capturas": check_capturas, "tiempos": check_tiempos,
          "video": check_video, "presupuesto": check_presupuesto, "listo": check_listo}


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
