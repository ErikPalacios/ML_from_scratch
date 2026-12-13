"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python3 verificar.py                     # todos
    python3 verificar.py identifica ficha    # algunos

Corre en tu Mac, solo con Python (3.10 o más nuevo, sin paquetes). Lo que corre en la Jetson (jetson/*.py) no lo corre:
revisa que esté escrito para el Python 3.6 de la Jetson. Prueba tu código con las muestras de mundo/muestras/ (7 capturas
de la Jetson, 3 de carga, 3 de la Mac y 3 identificaciones a mano) y revisa que jetson.json, carga.json y revision.json
salgan de lo que tienes ahora en entrada/.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (A_MANO, ANTES, CABECERAS, CARGA, CARGA_CRUDO, JETSON, JETSON_CRUDO, MAC_SSH, MUESTRAS, REVISION,  # noqa: E402
                         SCRIPTS_PY36, SCRIPTS_SH, SSHD_CONF, catalogo, caso, leer_texto, sha256_de)

CASO = {"L4T_MIN": "32.7", "MEM_TOTAL_MIN_MB": 3500, "MEM_DISPONIBLE_MIN_MB": 2800, "DISCO_LIBRE_MIN_GB": 16, "MODO_ENERGIA": 0,
        "RIEL_ENTRADA": "POM_5V_IN", "VOLTAJE_MIN_MV": 4750, "CARGA_MIN": 5, "TEMP_OJO": 80, "TEMP_FRENO_C": 97}
POR_QUE = {
    "L4T_MIN": "JetPack 4.6.x (L4T R32.7.x) trae TensorRT 8.2, el que entiende el opset 13 de la estación 2",
    "MEM_TOTAL_MIN_MB": "la Nano de 4 GB reporta ≈ 3,956 MiB; la de 2 GB, la mitad",
    "MEM_DISPONIBLE_MIN_MB": "lo que el kit pide libre para construir el engine en la estación 2 (supuesto; la estación 4 lo mide)",
    "DISCO_LIBRE_MIN_GB": "las imágenes y los modelos de las estaciones 2 a 8 (supuesto, con su cuenta en caso.env)",
    "MODO_ENERGIA": "la rama mide en MAXN (10 W); la estación 4 compara con el de 5 W",
    "RIEL_ENTRADA": "en la Jetson Nano, tegrastats llama POM_5V_IN a la entrada de 5 V (en las Orin se llama VDD_IN)",
    "VOLTAJE_MIN_MV": "5 V menos 5 %: debajo de eso la fuente no está dando lo que pide la tarjeta (supuesto, con su cuenta)",
    "CARGA_MIN": "la fuente y el calor se ven después de minutos, no de segundos",
    "TEMP_OJO": "el umbral de «ojo» del kit (supuesto): el máximo de operación de la Nano es 97 °C",
    "TEMP_FRENO_C": "guía térmica de la Nano: 97 °C es el máximo de operación del CPU; a 102.5 °C se apaga",
}
# identifica: para cada captura de muestra, su L4T, su JetPack y si hay que grabar (None: ficha la rechaza por no ser Nano)
IDENTIFICA = {
    "laboratorio-lista": ((32, 7, 1), "4.6.1", False), "laboratorio-escritorio": ((32, 7, 1), "4.6.1", False),
    "jetbot-jp45": ((32, 5, 0), "4.5", True), "fabrica": ((32, 7, 1), "4.6.1", False), "en-conf-d": ((32, 7, 1), "4.6.1", False),
    "a02-5w": ((32, 7, 6), "4.6.6", False), "orin-nano": ((36, 4, 3), None, None),
}
# revisar: para cada captura de muestra (sin carga ni Mac), qué criterios quedan en falta y en ojo
REVISIONES = {
    "laboratorio-lista": (set(), {"fuente", "calor"}),
    "laboratorio-escritorio": ({"escritorio", "memoria"}, {"fuente", "calor"}),
    "jetbot-jp45": ({"jetpack", "usuario", "fabrica", "sshd"}, {"fuente", "calor"}),
    "fabrica": ({"fabrica"}, {"fuente", "calor"}),
    "en-conf-d": ({"sshd"}, {"fuente", "calor"}),
    "a02-5w": (set(), {"fuente", "energia", "calor"}),
}
IDS = ["tarjeta", "jetpack", "fuente", "usuario", "fabrica", "sshd", "escritorio", "memoria", "disco", "energia", "swap", "calor"]
IDS_MAC = ["ssh-mac", "solo-llave", "root"]
# Lo que no existe en el Python 3.6 de la Jetson: llamadas con estas palabras clave, estos imports y estas construcciones.
PY37_KW = {("run", "capture_output"): "3.7", ("run", "text"): "3.7", ("check_output", "text"): "3.7", ("Popen", "text"): "3.7"}
PY37_IMPORT = {"dataclasses": "3.7", "contextvars": "3.7", "importlib.resources": "3.7", "graphlib": "3.9", "zoneinfo": "3.9", "tomllib": "3.11"}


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


def sin_hacer(f, *a):
    try:
        return f(*a)
    except NotImplementedError as e:
        raise Falla(f"{f.__name__} todavía es el esqueleto ({e})")


def caso_sano(*llaves: str) -> dict:
    c = caso()
    for k in llaves:
        exige(str(c.get(k)) == str(CASO[k]), f"caso.env: {k}={c.get(k)}, y el laboratorio usa {CASO[k]}: {POR_QUE[k]}")
    return c


def sec_muestra(fi, carpeta: str, n: str) -> dict:
    return sin_hacer(fi.secciones, leer_texto(MUESTRAS / carpeta / f"{n}.txt"))


def a_mano(fi, n: str) -> dict:
    return json.loads((MUESTRAS / "a-mano" / f"{fi.A_MANO_DE.get(n, 'laboratorio')}.json").read_text())


def py36(p: Path) -> list[str]:
    """Lo que en p no corre en Python 3.6: sintaxis de 3.8+ y las llamadas, imports y futuros de 3.7+."""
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
        if isinstance(n, ast.Call):
            fn = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            for kw in n.keywords:
                if (fn, kw.arg) in PY37_KW:
                    malos.append(f"línea {n.lineno}: {fn}(…, {kw.arg}=…) es de Python {PY37_KW[(fn, kw.arg)]}: en 3.6 truena con "
                                 f"«TypeError: __init__() got an unexpected keyword argument '{kw.arg}'». En 3.6: stdout=subprocess.PIPE, "
                                 "stderr=subprocess.PIPE y universal_newlines=True")
    return malos


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo en tu Mac")
    cuenta = {d: len(list((MUESTRAS / d).glob("*.*"))) for d in ("jetson", "carga", "mac", "a-mano")}
    exige(cuenta == {"jetson": 7, "carga": 3, "mac": 3, "a-mano": 3}, f"mundo/muestras/ cambió: {cuenta} (el kit trae 7, 3, 3 y 3)")
    cat = catalogo()
    exige(len(cat["l4t"]) >= 8 and all(r["fuente"] for r in cat["l4t"]), "mundo/catalogo.json: cada L4T con su fuente")
    caso_sano(*CASO)
    return f"Python {sys.version.split()[0]} · 16 muestras · {len(cat['l4t'])} versiones de L4T · caso.env con las cifras del laboratorio"


def check_scripts() -> str:
    for p in SCRIPTS_PY36:
        b = p.read_bytes()
        exige(b"\r" not in b and b.startswith(b"#!/usr/bin/env python3\n"), f"{p.relative_to(RAIZ)}: «#!/usr/bin/env python3» y saltos de Linux")
        malos = py36(p)
        exige(not malos, lambda: f"{p.relative_to(RAIZ)} no corre en el Python 3.6 de la Jetson:\n    " + "\n    ".join(malos))
    for p in SCRIPTS_SH:
        b = p.read_bytes()
        exige(b"\r" not in b and b.startswith(b"#!/usr/bin/env bash\n"), f"{p.relative_to(RAIZ)}: «#!/usr/bin/env bash» y saltos de Linux (LF)")
    g = (RAIZ / "mac" / "grabar-sd.sh").read_text()
    for guarda, porque in (("disk0", "nunca el disco de tu Mac"), ("Part of Whole", "nunca el disco del que arranca tu Mac"),
                           ("Removable Media", "solo un disco externo o removible"), ("MAX_GB", "solo una microSD, por su tamaño"),
                           ("read -r -p", "que escribas el disco otra vez"), ("unzip -tq", "el CRC del zip antes de grabar"),
                           ("/dev/r$DISCO", "el disco crudo (rdisk)")):
        exige(guarda in g, f"mac/grabar-sd.sh perdió una guarda: «{guarda}» ({porque}). Ese script borra un disco entero: sin sus "
                           "guardas, un diskN equivocado borra lo que no era")
    conf = {}
    for l in SSHD_CONF.read_text().splitlines():
        if l.strip() and not l.startswith("#"):
            k, v = l.split(None, 1)
            conf.setdefault(k.lower(), v.strip().lower())
    exige(conf.get("passwordauthentication") == "no", "jetson/sshd-dojo.conf deja entrar con contraseña: PasswordAuthentication no")
    exige(conf.get("challengeresponseauthentication") == "no" and "kbdinteractiveauthentication" not in conf,
          "jetson/sshd-dojo.conf: en OpenSSH 7.6 (Ubuntu 18.04) la contraseña «por teclado» se apaga con ChallengeResponseAuthentication no "
          "(en 7.6, KbdInteractiveAuthentication toma su valor de ChallengeResponseAuthentication; el nombre principal es el de la 8.7 en adelante)")
    exige(conf.get("pubkeyauthentication") == "yes" and conf.get("permitrootlogin") == "no", "jetson/sshd-dojo.conf: PubkeyAuthentication yes y PermitRootLogin no")
    return f"{len(SCRIPTS_PY36)} scripts para Python 3.6 · {len(SCRIPTS_SH)} de bash con saltos de Linux · grabar-sd.sh con sus guardas · sshd solo con llave"


def check_entrada() -> str:
    exige(A_MANO.exists(), "falta entrada/a-mano.json: lo que leíste en el JetBot (el kit trae la MUESTRA del laboratorio)")
    am = json.loads(A_MANO.read_text())
    for k, ok in (("kit", lambda v: isinstance(v, str) and v), ("tarjeta", lambda v: v in ("A02", "B01", "otra")),
                  ("etiqueta", lambda v: isinstance(v, str)), ("camara", lambda v: isinstance(v, str) and v),
                  ("conectores_csi", lambda v: v in (0, 1, 2)), ("fuente", lambda v: v in ("barril", "micro-usb", "bateria")),
                  ("jumper_j48", lambda v: isinstance(v, bool)), ("microsd_gb", lambda v: isinstance(v, int) and v > 0)):
        exige(k in am and ok(am[k]), f"entrada/a-mano.json: «{k}» falta o no vale ({am.get(k)!r}). Ver mundo/muestras/a-mano/laboratorio.json")
    dice = [f"a-mano: {'MUESTRA' if am.get('muestra') else 'tuya'}"]
    for p, cab in ((ANTES, CABECERAS["jetson"]), (JETSON_CRUDO, CABECERAS["jetson"]), (CARGA_CRUDO, CABECERAS["carga"]), (MAC_SSH, CABECERAS["mac"])):
        exige(p.exists(), f"falta entrada/{p.name}")
        try:
            t = leer_texto(p)
        except ValueError as e:
            raise Falla(str(e))
        exige(t.startswith(cab), f"entrada/{p.name} no empieza con «{cab}»: ¿es la salida del script?")
        exige("### fin" in t, f"entrada/{p.name} no tiene «### fin»: el script no terminó o se cortó al copiarlo")
        dice.append(f"{p.stem}: {'MUESTRA' if 'MUESTRA' in t.splitlines()[0] else 'tuya'}")
    return " · ".join(dice)


def check_identifica() -> str:
    c, cat = caso(), catalogo()
    fi = modulo("ficha")
    s = sin_hacer(fi.secciones, "# cabecera\n\n### uno\na\n\nb\n### dos\n### fin\nno")
    exige(s == {"cabecera": ["# cabecera"], "uno": ["a", "b"], "dos": []}, f"secciones(): {s}")
    for n, (ver, jp, graba) in IDENTIFICA.items():
        sec = sec_muestra(fi, "jetson", n)
        v = sin_hacer(fi.l4t, sec)
        exige(tuple(v) == ver, lambda: f"{n}: l4t() da {v}; su nv_tegra_release dice R{ver[0]}.{ver[1]}.{ver[2]}")
        if jp is None:
            try:
                sin_hacer(fi.jetpack, v, cat)
                raise Falla(f"{n}: L4T R{ver[0]} no es de una Jetson Nano; jetpack() tiene que lanzar ValueError que diga «Nano»")
            except ValueError as e:
                exige("Nano" in str(e), f"{n}: el ValueError tiene que decir «Nano»: «{e}»")
            continue
        r = sin_hacer(fi.jetpack, v, cat)
        exige(r["jetpack"] == jp, lambda: f"{n}: jetpack() da {r.get('jetpack')}; L4T {'.'.join(map(str, ver))} es JetPack {jp} (mundo/catalogo.json)")
        g = sin_hacer(fi.grabar, v, c)
        exige(g is graba, lambda: f"{n}: grabar() da {g}; con L4T_MIN={c['L4T_MIN']}, R{'.'.join(map(str, ver))} {'sí' if graba else 'no'} se graba "
                                  "(compara las versiones como números, no como texto: «32.10» > «32.7»)")
    exige(sin_hacer(fi.grabar, (32, 10, 0), c) is False and sin_hacer(fi.grabar, (32, 6, 1), c) is True,
          "grabar(): compara (32, 10, 0) contra 32.7 como números (no se graba) y (32, 6, 1) sí")
    try:
        sin_hacer(fi.l4t, {"cabecera": ["# x"], "modelo": ["x"]})
        raise Falla("l4t() sin la sección nv_tegra_release tiene que lanzar ValueError que diga «nv_tegra_release»")
    except ValueError as e:
        exige("nv_tegra_release" in str(e), f"el ValueError de l4t() tiene que decir «nv_tegra_release»: «{e}»")
    return "7 capturas de muestra: L4T, JetPack y si se graba · la Orin, rechazada · versiones comparadas como números"


def check_ficha() -> str:
    c, cat = caso(), catalogo()
    fi = modulo("ficha")
    m = sin_hacer(fi.memoria, sec_muestra(fi, "jetson", "laboratorio-lista"))
    exige(m == {"total_mb": 3956, "disponible_mb": 3301, "swap_mb": 1978, "zram": True},
          f"memoria() de laboratorio-lista: {m}; se esperaba 3956, 3301 y 1978 MiB (kB ÷ 1024, hacia abajo) y zram")
    f = sin_hacer(fi.ficha, sec_muestra(fi, "jetson", "laboratorio-lista"), sec_muestra(fi, "jetson", "laboratorio-escritorio"),
                  a_mano(fi, "laboratorio-lista"), cat, c, {"jetson": "x"})
    exige(f["esquema"] == "borde/jetson v1" and f["muestra"] is True and f["huellas"] == {"jetson": "x"}, "ficha(): esquema, muestra y huellas")
    exige(f["memoria"]["escritorio_cuesta_mb"] == 842 and f["memoria"]["disponible_con_escritorio_mb"] == 2459,
          f"ficha(): el escritorio cuesta {f['memoria'].get('escritorio_cuesta_mb')} MiB; se esperaba 2,459 con escritorio y 842 de diferencia")
    exige(f["software"]["l4t"] == "32.7.1" and f["software"]["tensorrt"] == "8.2.1" and f["software"]["python"] == "3.6.9",
          f"ficha(): software {f['software']}")
    exige(f["equipo"]["tarjeta"] == "B01" and f["energia"]["modo_id"] == 0 and f["arranque"]["default"] == "multi-user.target",
          "ficha(): tarjeta B01, modo 0 y multi-user.target")
    sin = sin_hacer(fi.ficha, sec_muestra(fi, "jetson", "a02-5w"), None, a_mano(fi, "a02-5w"), cat, c, {})
    exige(sin["memoria"]["escritorio_cuesta_mb"] is None, "ficha() sin captura «antes»: escritorio_cuesta_mb None")
    exige(JETSON.exists(), "falta jetson.json: python3 pipeline/ficha.py")
    hecha = json.loads(JETSON.read_text())
    hoy = {"jetson": sha256_de(JETSON_CRUDO), "antes": sha256_de(ANTES) if ANTES.exists() else None, "a_mano": sha256_de(A_MANO)}
    exige(hecha["huellas"] == hoy, "jetson.json no es de lo que hay hoy en entrada/ (otra huella): python3 pipeline/ficha.py")
    nueva = sin_hacer(fi.ficha, fi.secciones(leer_texto(JETSON_CRUDO)), fi.secciones(leer_texto(ANTES)) if ANTES.exists() else None,
                      json.loads(A_MANO.read_text()), cat, c, hoy)
    exige(nueva == hecha, "jetson.json no es lo que da ficha.py hoy (¿cambió caso.env o tu código?): python3 pipeline/ficha.py")
    return f"memoria y escritorio de la muestra · la tuya: L4T R{hecha['software']['l4t']}, {hecha['memoria']['disponible_mb']:,} MiB disponibles" + (" (MUESTRA)" if hecha["muestra"] else "")


def check_tegra() -> str:
    c = caso()
    fi, tg = modulo("ficha"), modulo("tegra")
    l = sin_hacer(tg.linea, "RAM 1544/3956MB (lfb 236x4MB) SWAP 12/1978MB (cached 0MB) IRAM 0/252kB(lfb 252kB) CPU [3%@102,2%@102,off,off] "
                            "EMC_FREQ 0%@1600 GR3D_FREQ 7%@76 APE 25 PLL@25C CPU@27.5C PMIC@50C GPU@26.5C AO@34C thermal@26.75C "
                            "POM_5V_IN 1199/1205 POM_5V_GPU 0/0 POM_5V_CPU 124/130")
    exige(l["ram_mb"] == 1544 and l["ram_total_mb"] == 3956 and l["swap_mb"] == 12 and l["cpu_pct"] == [3, 2, None, None]
          and l["cpu_mhz"] == [102, 102, None, None] and l["gpu_pct"] == 7 and l["gpu_mhz"] == 76 and l["temps"]["CPU"] == 27.5
          and l["temps"]["thermal"] == 26.75 and l["rieles"] == {"POM_5V_IN": [1199, 1205], "POM_5V_GPU": [0, 0], "POM_5V_CPU": [124, 130]},
          f"linea(): {l}")
    r = sin_hacer(tg.resumen, sec_muestra(fi, "carga", "laboratorio-barril"), c)
    exige(r["veredicto"] == "estable" and r["nucleos"] == 4 and r["avisos_kernel"] == 0 and r["voltaje_min_mv"] >= c["VOLTAJE_MIN_MV"],
          f"laboratorio-barril: {r}; se esperaba estable, 4 núcleos, sin avisos y el voltaje arriba de {c['VOLTAJE_MIN_MV']} mV")
    u = sin_hacer(tg.resumen, sec_muestra(fi, "carga", "micro-usb"), c)
    exige(u["veredicto"] == "la fuente se queda corta" and u["voltaje_min_mv"] < c["VOLTAJE_MIN_MV"] and u["avisos_kernel"] > 0,
          f"micro-usb: {u}; se esperaba «la fuente se queda corta», el voltaje abajo de {c['VOLTAJE_MIN_MV']} mV y avisos del kernel")
    try:
        sin_hacer(tg.resumen, sec_muestra(fi, "carga", "corta"), c)
        raise Falla("corta (1 min de carga): resumen() tiene que lanzar ValueError que diga «CARGA_MIN»")
    except ValueError as e:
        exige("CARGA_MIN" in str(e), f"corta: el ValueError tiene que decir «CARGA_MIN»: «{e}»")
    exige(CARGA.exists(), "falta carga.json: python3 pipeline/tegra.py")
    k = json.loads(CARGA.read_text())
    exige(k["huella"] == sha256_de(CARGA_CRUDO), "carga.json no es de entrada/carga-crudo.txt (otra huella): python3 pipeline/tegra.py")
    hoy = sin_hacer(tg.resumen, fi.secciones(leer_texto(CARGA_CRUDO)), c)
    exige({x: k[x] for x in hoy} == hoy, "carga.json no es lo que da tegra.py hoy (¿cambió caso.env?): python3 pipeline/tegra.py")
    return f"barril: estable (mín. {r['voltaje_min_mv']} mV) · micro-USB: se queda corta (mín. {u['voltaje_min_mv']} mV) · 1 min, rechazada"


def check_revisar() -> str:
    c, cat = caso(), catalogo()
    fi, rv = modulo("ficha"), modulo("revisar")
    for n, (faltan, ojos) in REVISIONES.items():
        f = sin_hacer(fi.ficha, sec_muestra(fi, "jetson", n), None, a_mano(fi, n), cat, c, {})
        cs = sin_hacer(rv.criterios, f, None, None, c)
        ids = [x["id"] for x in cs]
        exige(ids == IDS, lambda: f"{n}: criterios {ids}; van {IDS}")
        fa = {x["id"] for x in cs if x["estado"] == "falta"}
        oj = {x["id"] for x in cs if x["estado"] == "ojo"}
        exige(fa == faltan, lambda: f"{n}: en falta {sorted(fa)}; se esperaba {sorted(faltan)}")
        exige(oj == ojos, lambda: f"{n}: en ojo {sorted(oj)}; se esperaba {sorted(ojos)}")
        exige(all(x["texto"].strip() for x in cs if x["estado"] != "ok"), f"{n}: cada criterio que no está ok dice qué hacer (texto)")
    f = sin_hacer(fi.ficha, sec_muestra(fi, "jetson", "laboratorio-lista"), None, a_mano(fi, "laboratorio-lista"), cat, c, {})
    k = sin_hacer(modulo("tegra").resumen, sec_muestra(fi, "carga", "laboratorio-barril"), c)
    k["muestra"] = True
    for n, esperado in (("laboratorio-lista", set()), ("con-contrasena", {"solo-llave"}), ("llave-mala", {"ssh-mac"})):
        m = sec_muestra(fi, "mac", n)
        cs = sin_hacer(rv.criterios, f, k, m, c)
        exige([x["id"] for x in cs] == IDS + IDS_MAC, f"con la prueba de la Mac {n}: van {IDS + IDS_MAC}")
        fa = {x["id"] for x in cs if x["estado"] == "falta"}
        exige(fa == esperado, lambda: f"con la prueba de la Mac {n}: en falta {sorted(fa)}; se esperaba {sorted(esperado)}")
    return "6 capturas de muestra con sus faltas · 3 pruebas desde la Mac: lista, con contraseña, llave mala"


def check_listo() -> str:
    c = caso()
    fi, rv = modulo("ficha"), modulo("revisar")
    exige(REVISION.exists(), "falta revision.json: python3 pipeline/revisar.py")
    r = json.loads(REVISION.read_text())
    hoy = {"jetson.json": sha256_de(JETSON) if JETSON.exists() else None, "carga.json": sha256_de(CARGA) if CARGA.exists() else None,
           "mac-ssh.txt": sha256_de(MAC_SSH), "a-mano.json": sha256_de(A_MANO)}
    for k, v in hoy.items():
        exige(r["huellas"].get(k) == v, lambda: f"revision.json no es de lo que hay hoy: la huella de «{k}» cambió ({str(r['huellas'].get(k))[:12]}… → "
                                                f"{str(v)[:12]}…). ¿Llegó una captura nueva? Rehaz en orden: ficha.py, tegra.py, revisar.py")
    f = json.loads(JETSON.read_text())
    exige(f["huellas"]["jetson"] == sha256_de(JETSON_CRUDO), "jetson.json es de otra captura: python3 pipeline/ficha.py (y luego revisar.py)")
    nuevo = sin_hacer(rv.revisar, f, json.loads(CARGA.read_text()), fi.secciones(leer_texto(MAC_SSH)), c, hoy)
    exige(nuevo["criterios"] == r["criterios"], "revision.json no es lo que da revisar.py hoy: python3 pipeline/revisar.py")
    de = "con MUESTRAS" if r["muestra"] else "tu Jetson"
    return f"{de}: " + ("lista para la estación 2" if r["lista"] else f"falta: {', '.join(r['faltan'])}")


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "entrada": check_entrada, "identifica": check_identifica, "ficha": check_ficha,
          "tegra": check_tegra, "revisar": check_revisar, "listo": check_listo}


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
