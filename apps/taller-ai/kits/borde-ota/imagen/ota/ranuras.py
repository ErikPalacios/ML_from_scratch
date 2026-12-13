#!/usr/bin/env python3
"""El orquestador de las dos ranuras del modelo (estación 7 de «IA en el borde»: Actualizar en campo). Corre en la Jetson,
dentro de la imagen dojo/banda-ota (Python 3.6, la biblioteca estándar; numpy y el motor de TensorRT solo para verificar un
engine de verdad). Con DOJO_OTA_FALSO=1 (o --falso) usa engines falsos (falso.py): lo que corre en tu Mac. No se toca.

    ranuras.py estado                       # el estado (estado.json) y las dos ranuras
    ranuras.py reparar                      # lo deja una instalación cortada a la mitad (lo corre el supervisor al arrancar)
    ranuras.py adoptar [--desde DIR]        # la primera vez: el modelo que ya corría (/opt/dojo/modelo) a la ranura a, activa
    ranuras.py instalar <paquete>           # el paquete a la ranura INACTIVA (nunca a la activa): copia, fsync, cada sha256
    ranuras.py construir <ranura>           # construye aquí mismo si cabe en memoria; si no, se detiene (código 6)
    ranuras.py construir <ranura> --ventana # pide la ventana: fase=construir; la banda se reinicia y construye ANTES de arrancar
    ranuras.py verificar <ranura>           # otra vez: el sha256 del engine y la prueba de humo
    ranuras.py sombra iniciar <ranura>      # la sombra: solo con la ranura «lista»; guarda el sha256 del criterio
    ranuras.py sombra parar
    ranuras.py evaluar                      # la sombra contra el criterio (criterio.py) → promover | rechazar | esperar
    ranuras.py promover [--forzar]          # exige evaluar = promover; revisa OTRA VEZ los sha256; cambia el puntero → vigilancia
    ranuras.py regresar [--motivo TEXTO]    # a la ranura anterior (a mano; el supervisor lo hace solo)
    ranuras.py historial

Las rutas (volúmenes): /modelos (dojo-modelos: estado.json y ranuras/a, ranuras/b), /motores (dojo-motores: los engines por
llave, de la estación 5) y /datos/ota (dojo-datos: la sombra, la evaluación y ota.log). DOJO_MODELOS, DOJO_MOTORES y DOJO_DATOS
las cambian (las pruebas de la Mac).

El puntero de verdad es estado.json, UN archivo: cambiar de ranura = reescribirlo de forma ATÓMICA (temporal, fsync, rename,
fsync de la carpeta: escribir_atomico de arranque.py, estación 5) y con un candado (fcntl.flock). Un corte a la mitad deja el
estado viejo o el nuevo, nunca uno a medias. Un directorio lleno no se puede reemplazar con un rename (ENOTEMPTY) y entre
volúmenes rename falla (EXDEV): la ranura nueva se copia a /modelos/ranuras/.<x>.tmp-<pid> (el mismo volumen), la vieja se
renombra a .<x>.viejo, la nueva a <x>, y reparar termina o deshace lo que un corte deje a medias.
Cada «alto» dice ### alto, codigo, motivo, significa y arreglos, y sale con su código:
  2 uso · 3 sin GPU (arranque.py) · 6 memoria · 7 engine · 10 un sha256 no cuadra · 11 ranura ocupada · 12 el criterio cambió
  13 la evaluación no dice promover · 14 la ranura no está lista · 15 otro contrato (labels) · 16 no hay a dónde regresar
Reusa de la estación 5 (importa /opt/dojo/arranque.py, sin tocarlo): revisar_gpu, llave_engine, construir, escribir_atomico,
meminfo, limite_cgroup_mb y sha256_de. Escrito para Python 3.6: sin dataclasses, sin :=, sin capture_output, sin fromisoformat.
"""
import argparse
import csv
import datetime
import fcntl
import io
import json
import os
import shutil
import socket
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
VERSION = "ranuras.py v1"
ESQUEMA_ESTADO = "borde/ota-estado v1"
ESQUEMA_PAQUETE = "borde/ota-paquete v1"
RANURAS = ("a", "b")
HISTORIAL_MAX = 200
CONSTRUIR_INTENTOS_MAX = 3       # si la ventana se corta (luz, OOM) más de 3 veces, la ranura queda «fallida» y la banda sigue
CODIGOS = {"uso": 2, "gpu": 3, "memoria": 6, "engine": 7, "cambio": 9, "hash": 10, "ocupada": 11, "criterio": 12,
           "evaluacion": 13, "no_lista": 14, "contrato": 15, "sin_anterior": 16}


class Alto(Exception):
    """Un alto con su código: main lo imprime y sale; el supervisor lo atrapa (en la ventana, la banda no se queda parada)."""

    def __init__(self, nombre, motivo, significa, arreglos):
        Exception.__init__(self, motivo)
        self.nombre, self.codigo, self.motivo, self.significa, self.arreglos = nombre, CODIGOS[nombre], motivo, significa, arreglos

    def lineas(self):
        return (["codigo {}".format(self.codigo), "motivo {}".format(self.motivo), "significa {}".format(self.significa), "arreglos:"]
                + ["  - " + a for a in self.arreglos])


def alto(nombre, motivo, significa, arreglos):
    raise Alto(nombre, motivo, significa, arreglos)


def leer_caso():
    """caso.env de la estación 7: junto a este archivo (en la imagen, /opt/dojo/ota/caso.env) o dos carpetas arriba (el kit)."""
    for d in (AQUI, os.path.dirname(os.path.dirname(AQUI))):
        ruta = os.path.join(d, "caso.env")
        if os.path.exists(ruta):
            out = {}
            with open(ruta, encoding="utf-8") as f:
                for linea in f:
                    linea = linea.split("#", 1)[0].strip()
                    if "=" in linea:
                        k, v = linea.split("=", 1)
                        out[k.strip()] = v.strip()
            return out
    return {}


CASO = leer_caso()


def num(clave, defecto):
    v = os.environ.get("DOJO_OTA_" + clave) or CASO.get(clave, defecto)
    try:
        return float(v)
    except ValueError:
        return float(defecto)


def falso():
    return os.environ.get("DOJO_OTA_FALSO", "") == "1"


def modelos():
    return os.environ.get("DOJO_MODELOS", "/modelos")


def motores():
    return os.environ.get("DOJO_MOTORES", "/motores")


def dir_ota():
    return os.path.join(os.environ.get("DOJO_DATOS", "/datos"), "ota")


def clases():
    return [c.strip() for c in CASO.get("CLASES_GRUESAS", "").split(",") if c.strip()]


# ---------------------------------------------------------------- lo de la estación 5 (importado, no copiado)
_B5 = []


def b5():
    """arranque.py de la estación 5 como módulo (en la imagen, /opt/dojo/arranque.py; DOJO_ARRANQUE_DIR lo cambia)."""
    if not _B5:
        d = os.environ.get("DOJO_ARRANQUE_DIR", "/opt/dojo")
        if not os.path.exists(os.path.join(d, "arranque.py")):
            raise SystemExit("✗ no encuentro arranque.py de la estación 5 en {} (DOJO_ARRANQUE_DIR)".format(d))
        sys.path.insert(0, d)
        import arranque
        _B5.append(arranque)
    return _B5[0]


def sha256_de(ruta):
    return b5().sha256_de(ruta)


def escribir_atomico(ruta, datos):
    """temporal en la misma carpeta → fsync → rename → fsync de la carpeta (arranque.py, estación 5)."""
    b5().escribir_atomico(ruta, datos)


def escribir_json(ruta, datos):
    escribir_atomico(ruta, (json.dumps(datos, ensure_ascii=False, indent=1, sort_keys=True) + "\n").encode("utf-8"))


def leer_json(ruta, defecto=None):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def ahora_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def decir(texto=""):
    print(texto)
    sys.stdout.flush()


def seccion(nombre, lineas=()):
    decir("### " + nombre)
    for l in lineas:
        decir(l)


class Candado(object):
    """Un candado de archivo (/modelos/.candado): el supervisor y el comando de la OTA no escriben el estado a la vez."""

    def __enter__(self):
        os.makedirs(modelos(), exist_ok=True)
        self.f = open(os.path.join(modelos(), ".candado"), "a")
        fcntl.flock(self.f.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, *_):
        fcntl.flock(self.f.fileno(), fcntl.LOCK_UN)
        self.f.close()


def fsync_dir(d):
    try:
        fd = os.open(d, os.O_RDONLY)
        os.fsync(fd)
        os.close(fd)
    except OSError:
        pass


# ---------------------------------------------------------------- el estado y las ranuras
def ruta_estado():
    return os.path.join(modelos(), "estado.json")


def leer_estado():
    return leer_json(ruta_estado())


def guardar_estado(e):
    del e.setdefault("historial", [])[:-HISTORIAL_MAX]
    escribir_json(ruta_estado(), e)


def ranura_dir(x):
    return os.path.join(modelos(), "ranuras", x)


def leer_ranura(x):
    return leer_json(os.path.join(ranura_dir(x), "ranura.json"))


def guardar_ranura(x, r):
    escribir_json(os.path.join(ranura_dir(x), "ranura.json"), r)


def otra(x):
    return "b" if x == "a" else "a"


def anotar(e, tipo, **datos):
    """Una línea en el historial del estado y en /datos/ota/ota.log (JSON por línea: lo lee la estación 8)."""
    ev = dict(datos, t=ahora_iso(), tipo=tipo)
    if e is not None:
        e.setdefault("historial", []).append(ev)
    try:
        os.makedirs(dir_ota(), exist_ok=True)
        with open(os.path.join(dir_ota(), "ota.log"), "a") as f:
            f.write(json.dumps(ev, ensure_ascii=False, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        pass
    return ev


def resumen_ranura(x):
    r = leer_ranura(x) or {}
    return "{} {} {} engine={} llave={}".format(x, r.get("estado", "vacia"), r.get("version", "-"),
                                               (r.get("engine_sha256") or "-")[:12], (r.get("llave") or "-")[:12])


def imprimir_estado(e=None):
    e = e if e is not None else leer_estado()
    seccion("estado", [json.dumps({k: v for k, v in (e or {}).items() if k != "historial"}, ensure_ascii=False, sort_keys=True)])
    seccion("ranuras", [resumen_ranura(x) for x in RANURAS])


# ---------------------------------------------------------------- paquetes, manifiestos y la copia
def listar(d):
    out = []
    for raiz, _dirs, archivos in os.walk(d):
        for a in archivos:
            out.append(os.path.relpath(os.path.join(raiz, a), d).replace(os.sep, "/"))
    return sorted(out)


def hacer_manifiesto(d, n, padre, extra=None):
    """El manifiesto de una carpeta de modelo: el sha256 de cada archivo, la versión m<n>-<sha12 del ONNX> y su padre."""
    archivos = {}
    for rel in listar(d):
        if rel != "manifiesto.json":
            archivos[rel] = sha256_de(os.path.join(d, rel))
    exp = leer_json(os.path.join(d, "export.json"), {}) or {}
    onnx = archivos.get("model.onnx", "")
    m = {"esquema": ESQUEMA_PAQUETE, "version": "m{}-{}".format(n, onnx[:12]), "n": n, "padre": padre, "onnx_sha256": onnx,
         "labels_sha256": archivos.get("labels.json"), "opset": exp.get("opset"), "archivos": archivos,
         "criterio_sha256": archivos.get("criterio.json"), "creado": ahora_iso()}
    m.update(extra or {})
    with open(os.path.join(d, "manifiesto.json"), "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    return m


def revisar_paquete(d):
    """(manifiesto, problemas): el esquema, cada archivo contra su sha256, el ONNX, las labels del contrato y el opset."""
    m = leer_json(os.path.join(d, "manifiesto.json"))
    if not m:
        return None, ["no hay manifiesto.json en {} (o no es JSON)".format(d)]
    p = []
    if m.get("esquema") != ESQUEMA_PAQUETE:
        p.append("esquema «{}»: se esperaba «{}»".format(m.get("esquema"), ESQUEMA_PAQUETE))
    for rel, sha in sorted((m.get("archivos") or {}).items()):
        ruta = os.path.join(d, rel)
        if not os.path.exists(ruta):
            p.append("falta {}".format(rel))
        elif sha256_de(ruta) != sha:
            p.append("{}: el sha256 no cuadra con el manifiesto".format(rel))
    for rel in ("model.onnx", "labels.json", "criterio.json"):
        if rel not in (m.get("archivos") or {}):
            p.append("el manifiesto no lista {}".format(rel))
    if (m.get("archivos") or {}).get("model.onnx") != m.get("onnx_sha256"):
        p.append("onnx_sha256 del manifiesto no es el de model.onnx")
    if leer_json(os.path.join(d, "labels.json")) != clases():
        p.append("labels.json no son las 13 clases del contrato en su orden (CLASES_GRUESAS): otro contrato")
    try:
        if int(m.get("opset") or 99) > int(num("OPSET_MAX", 13)):
            p.append("opset {} > {}: TensorRT 8.2 no lo lee: otro contrato".format(m.get("opset"), int(num("OPSET_MAX", 13))))
    except (TypeError, ValueError):
        p.append("opset ilegible: {}".format(m.get("opset")))
    return m, p


def copiar_archivo(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(src, "rb") as fi, open(dst, "wb") as fo:
        shutil.copyfileobj(fi, fo, 1 << 20)
        fo.flush()
        os.fsync(fo.fileno())


def reparar():
    """Lo que deja un corte a media instalación, en /modelos/ranuras/: si falta <x> y está .<x>.viejo, el corte fue entre los
    dos rename → se deshace (vuelve la vieja); los temporales (.<x>.tmp-*) y los .viejo sobrantes se borran. Devuelve lo hecho."""
    base = os.path.join(modelos(), "ranuras")
    hecho = []
    if not os.path.isdir(base):
        return hecho
    for x in RANURAS:
        viejo = os.path.join(base, ".{}.viejo".format(x))
        if os.path.isdir(viejo) and not os.path.exists(ranura_dir(x)):
            os.rename(viejo, ranura_dir(x))
            hecho.append("deshecho: .{}.viejo → {} (el corte fue entre los dos rename)".format(x, x))
    for n in sorted(os.listdir(base)):
        if n.startswith(".") and (".tmp-" in n or n.endswith(".viejo")):
            shutil.rmtree(os.path.join(base, n), ignore_errors=True)
            hecho.append("borrado {}".format(n))
    for x in RANURAS:
        if os.path.isdir(ranura_dir(x)) and not leer_ranura(x):
            hecho.append("ranura {} sin ranura.json: queda vacía (se instala otra vez)".format(x))
    if hecho:
        fsync_dir(base)
    return hecho


def poner_en_ranura(src, x, m):
    """Copia los archivos del manifiesto a /modelos/ranuras/.<x>.tmp-<pid>/ (fsync de cada uno), los vuelve a revisar contra su
    sha256 y solo entonces cambia los nombres: <x> → .<x>.viejo, .<x>.tmp-<pid> → <x>, fsync de la carpeta, y borra la vieja."""
    base = os.path.join(modelos(), "ranuras")
    os.makedirs(base, exist_ok=True)
    tmp = os.path.join(base, ".{}.tmp-{}".format(x, os.getpid()))
    shutil.rmtree(tmp, ignore_errors=True)
    t0 = time.monotonic()
    nbytes = 0
    for i, rel in enumerate(sorted(m["archivos"])):
        copiar_archivo(os.path.join(src, rel), os.path.join(tmp, rel))
        nbytes += os.path.getsize(os.path.join(tmp, rel))
        if i == 0 and os.environ.get("DOJO_OTA_PAUSA_COPIA_S"):       # las pruebas: un kill -9 a media copia
            time.sleep(float(os.environ["DOJO_OTA_PAUSA_COPIA_S"]))
    with open(os.path.join(tmp, "manifiesto.json"), "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    malos = [rel for rel, sha in m["archivos"].items() if sha256_de(os.path.join(tmp, rel)) != sha]
    if malos:
        shutil.rmtree(tmp, ignore_errors=True)
        return {"ok": False, "malos": malos}
    for raiz, dirs, _ in os.walk(tmp):
        for d in dirs:
            fsync_dir(os.path.join(raiz, d))
    fsync_dir(tmp)
    viejo = os.path.join(base, ".{}.viejo".format(x))
    shutil.rmtree(viejo, ignore_errors=True)
    if os.path.exists(ranura_dir(x)):
        os.rename(ranura_dir(x), viejo)
    os.rename(tmp, ranura_dir(x))
    fsync_dir(base)
    shutil.rmtree(viejo, ignore_errors=True)
    return {"ok": True, "bytes": nbytes, "s_copiar": round(time.monotonic() - t0, 2)}


# ---------------------------------------------------------------- la GPU, la memoria y el engine
def gpu():
    if falso():
        seccion("gpu", ["falso si (DOJO_OTA_FALSO=1: sin GPU ni TensorRT; engines falsos)"])
        return {"trt": None, "version": "8.2.1.8-falso", "cc": "5.3", "tarjeta": "falsa"}
    return b5().revisar_gpu(b5().leer_caso())       # imprime ### gpu; sin GPU: ### alto, código 3 (sale)


def caso_llave():
    return {"PRECISION": CASO.get("PRECISION", "fp16"), "WORKSPACE_MIB": CASO.get("WORKSPACE_MIB", "1024"),
            "LADO": CASO.get("LADO", "224")}


def memoria(ventana=False):
    """(MemAvailable MiB, límite del cgroup MiB o None). Con engines falsos no se mide nada: se usa lo de la estación 4
    (LIBRE_CON_BANDA_MIB con la banda corriendo; 3,300 con la banda parada) o DOJO_OTA_MEMAVAILABLE_MB y DOJO_OTA_LIMITE_MB."""
    if falso() or os.environ.get("DOJO_OTA_MEMAVAILABLE_MB"):
        lim = os.environ.get("DOJO_OTA_LIMITE_MB")
        libre = os.environ.get("DOJO_OTA_MEMAVAILABLE_MB") or ("3300" if ventana else CASO.get("LIBRE_CON_BANDA_MIB", "2106"))
        return int(libre), (int(lim) if lim else None)
    return b5().meminfo().get("MemAvailable"), b5().limite_cgroup_mb()


def guarda_memoria(ventana):
    """La guarda de la estación 2: MemAvailable y el límite del contenedor ≥ WORKSPACE_MIB + RESERVA_CONSTRUIR_MIB."""
    necesita = int(num("WORKSPACE_MIB", 1024) + num("RESERVA_CONSTRUIR_MIB", 1300))
    libre, lim = memoria(ventana)
    cabe = libre is not None and libre >= necesita and (lim is None or lim >= necesita)
    seccion("memoria", ["memavailable_mb {}".format(libre), "limite_contenedor_mb {}".format(lim or "sin límite"),
                        "necesita_mb {} (WORKSPACE_MIB + RESERVA_CONSTRUIR_MIB)".format(necesita),
                        "ventana {}".format("si (la banda parada)" if ventana else "no (la banda corre)"), "cabe {}".format("si" if cabe else "no")])
    if not cabe and ventana:
        alto("memoria", "ni con la banda parada alcanza: {} MiB libres y {} de límite; construir pide {}".format(libre, lim or "sin", necesita),
             "algo más usa la memoria de la Jetson (el escritorio, otro contenedor) o el tope del contenedor no se subió",
             ["tegrastats y docker ps: ¿qué más corre?", "construir.sh sube el tope de la banda a MEMORIA_VENTANA_MB: revisa docker inspect banda"])
    if not cabe:
        alto("memoria", "no cabe construir con la banda corriendo: {} MiB libres y construir pide {}".format(libre, necesita),
             "TensorRT pide el workspace ({} MiB) y su reserva; con la banda y su engine cargados no hay. El engine nuevo se "
             "construye ANTES de cambiar de ranura, sí, pero con la banda parada: una ventana".format(int(num("WORKSPACE_MIB", 1024))),
             ["bash ~/dojo/ota/construir.sh <ranura>   (pide la ventana: la banda construye al arrancar y vuelve sola)"])
    return {"memavailable_mb": libre, "limite_mb": lim, "necesita_mb": necesita}


def ruta_engine(llave):
    return os.path.join(motores(), "resnet50-{}-{}.engine".format(CASO.get("PRECISION", "fp16"), llave[:12]))


def engine_reusable(ruta, llave):
    meta = leer_json(ruta[:-len(".engine")] + ".json", {}) or {}
    return os.path.exists(ruta) and meta.get("llave") == llave and meta.get("engine_sha256") == sha256_de(ruta)


def construir_engine(x, r, g, ventana):
    """El engine de la ranura x en /motores (la llave de la estación 5): se reusa si ya está; si no, se construye a un temporal
    EN /motores y se renombra (como la estación 5). Devuelve (ruta, llave, como, segundos)."""
    onnx = os.path.join(ranura_dir(x), "model.onnx")
    onnx_sha = sha256_de(onnx)
    if onnx_sha != r.get("onnx_sha256"):
        alto("hash", "el model.onnx de la ranura {} no es el que se instaló (sha256 {} contra {})".format(x, onnx_sha[:12], (r.get("onnx_sha256") or "-")[:12]),
             "alguien cambió el archivo después de instalar, o la microSD lo dañó", ["instala el paquete otra vez: bash ~/dojo/ota/ota.sh instalar <paquete>"])
    llave, partes = b5().llave_engine(onnx_sha, g, caso_llave())
    ruta = ruta_engine(llave)
    if engine_reusable(ruta, llave):
        return ruta, llave, "reusado", 0.0
    os.makedirs(motores(), exist_ok=True)
    for n in os.listdir(motores()):
        if ".tmp-" in n:
            os.remove(os.path.join(motores(), n))
    decir("· construyendo el engine de la ranura {} ({}, workspace {} MiB){}…".format(
        x, CASO.get("PRECISION", "fp16"), CASO.get("WORKSPACE_MIB", 1024), " (falso)" if falso() else ": minutos en una Nano"))
    t0 = time.monotonic()
    try:
        if falso():
            sys.path.insert(0, AQUI)
            import falso as falso_mod
            falso_mod.construir(onnx, ruta, escribir_atomico)
        else:
            b5().construir(g["trt"], onnx, ruta, caso_llave(), "input")
    except (RuntimeError, AttributeError, TypeError, OSError) as ex:
        alto("engine", "TensorRT no pudo construir el engine de la ranura {}: {}".format(x, ex),
             "el ONNX no es el que espera TensorRT 8.2 (opset ≤ 13) o faltó memoria a la mitad", ["revisa el paquete en la Mac (paquete.py) y la memoria (tegrastats)"])
    s = round(time.monotonic() - t0, 2)
    meta = {"llave": llave, "partes": partes, "engine_sha256": sha256_de(ruta), "bytes": os.path.getsize(ruta), "s_construir": s,
            "fecha": ahora_iso(), "host": socket.gethostname(), "precision": CASO.get("PRECISION", "fp16"), "onnx_sha256": onnx_sha,
            "tensorrt": g["version"], "ranura": x, "version": r.get("version"), "ventana": bool(ventana), "falso": falso()}
    escribir_json(ruta[:-len(".engine")] + ".json", meta)
    return ruta, llave, "construido", s


def verificar_engine(x, r):
    """El engine contra su sha256 (el de ranura.json) y la prueba de humo: los recortes de verificacion/ (uint8; se preprocesan
    aquí con preprocess.py, así también se prueba el preprocesado) contra los logits de ONNX Runtime: FP16 ≤ TOL_FP16 y el top-1
    igual en ≥ TOP1_VERIF_MIN. Sin verificacion/ (el modelo adoptado, que ya corría): solo el hash."""
    ruta = r.get("engine_ruta") or ""
    if not os.path.exists(ruta):
        return {"ok": False, "motivo": "no existe el engine {}".format(ruta)}
    sha = sha256_de(ruta)
    if sha != r.get("engine_sha256"):
        return {"ok": False, "hash": False,
                "motivo": "el sha256 del engine ({}) no es el de ranura.json ({})".format(sha[:12], (r.get("engine_sha256") or "-")[:12])}
    vdir = os.path.join(ranura_dir(x), "verificacion")
    tol, top1_min = num("TOL_FP16", 0.1), int(num("TOP1_VERIF_MIN", 31))
    if not os.path.isdir(vdir):
        return {"ok": True, "hash": True, "omitida": "sin verificacion/ (el modelo que ya corría: lo verificó la estación 5)"}
    try:
        if falso():
            sys.path.insert(0, AQUI)
            import falso as falso_mod
            v = falso_mod.verificar(ruta, vdir, tol, top1_min)
        else:
            v = verificar_real(ruta, vdir, tol, top1_min)
    except (RuntimeError, OSError, ValueError, KeyError) as ex:
        return {"ok": False, "hash": True, "motivo": "no se pudo cargar o correr: {}".format(ex)}
    v["hash"] = True
    if not v["ok"]:
        v["motivo"] = "la prueba de humo no pasa: dmax {} (≤ {}) y top-1 igual en {}/{} (≥ {})".format(v["dmax"], tol, v["top1_iguales"], v["n"], top1_min)
    return v


def verificar_real(ruta, vdir, tol, top1_min):
    sys.path.insert(0, os.environ.get("DOJO_CAMARA", "/opt/dojo/camara"))
    import numpy as np
    import motor
    from preprocess import to_chw_normalized
    recortes = np.load(os.path.join(vdir, "recortes.npy"))          # [N, 224, 224, 3] uint8: el centro de 224 de cada foto
    esp = leer_json(os.path.join(vdir, "esperado.json"), {}) or {}
    m = motor.Motor(ruta, int(num("LADO", 224)))
    try:
        dmax, iguales, n = 0.0, 0, min(len(recortes), len(esp.get("fotos", [])))
        for i in range(n):
            x = to_chw_normalized(recortes[i])[None]
            l = m(np.ascontiguousarray(x, dtype=np.float32))[0].astype(np.float64)
            e = np.array(esp["fotos"][i]["logits"], dtype=np.float64)
            dmax = max(dmax, float(np.abs(l - e).max()))
            iguales += int(l.argmax()) == int(esp["fotos"][i]["top1"])
    finally:
        m.cerrar()
    return {"n": n, "top1_iguales": iguales, "dmax": round(dmax, 4), "ok": n > 0 and dmax <= tol and iguales >= min(top1_min, n)}


def engine_cuadra(x):
    """¿El engine de la ranura x es el que se verificó? (sha256 completo contra ranura.json)."""
    r = leer_ranura(x) or {}
    ruta = r.get("engine_ruta") or ""
    return bool(r.get("engine_sha256")) and os.path.exists(ruta) and sha256_de(ruta) == r["engine_sha256"]


def construir_ranura(x, ventana):
    """Construye (o reusa) y verifica el engine de la ranura x; la deja «lista» o «fallida». Puede lanzar Alto (memoria, hash,
    engine). Devuelve la ranura."""
    r = leer_ranura(x)
    if not r:
        alto("no_lista", "la ranura {} está vacía".format(x), "primero se instala un paquete", ["bash ~/dojo/ota/ota.sh instalar <paquete>"])
    mem = guarda_memoria(ventana)
    g = gpu()
    ruta, llave, como, s = construir_engine(x, r, g, ventana)
    r.update({"engine_ruta": ruta, "engine_sha256": sha256_de(ruta), "engine_bytes": os.path.getsize(ruta), "engine_mtime": os.path.getmtime(ruta),
              "llave": llave, "s_construir": s, "en_ventana": bool(ventana), "memoria": mem})
    seccion("construir", ["ranura {}".format(x), "version {}".format(r.get("version")), "engine {}".format(como), "ruta {}".format(ruta),
                          "llave {}".format(llave[:12]), "s_construir {}".format(s), "engine_bytes {}".format(r["engine_bytes"]),
                          "engine_sha256 {}".format(r["engine_sha256"])])
    v = verificar_engine(x, r)
    r["verificacion"] = v
    r["estado"] = "lista" if v["ok"] else "fallida"
    with Candado():
        guardar_ranura(x, r)
        e = leer_estado()
        if e:
            anotar(e, "construir", ranura=x, version=r.get("version"), engine=como, s_construir=s, engine_sha256=r["engine_sha256"],
                   verificacion=bool(v.get("ok")), ventana=bool(ventana))
            guardar_estado(e)
    seccion("verificacion", ["{} {}".format(k, v[k]) for k in sorted(v)] + ["estado {}".format(r["estado"])])
    return r


def en_ventana(e):
    """La ventana, DENTRO del contenedor banda, antes de arrancar la pipeline (la llama servicio_ota.py con fase=construir).
    Nunca sale con alto: si algo falla, la ranura queda «fallida», la fase vuelve a la de antes y la banda arranca con el modelo
    de siempre. Si un corte (luz, OOM) la interrumpe, el contenedor vuelve, ve fase=construir y lo intenta otra vez (hasta
    CONSTRUIR_INTENTOS_MAX). Devuelve el resultado (también queda en estado.json: ultima_ventana)."""
    c = dict(e.get("construir") or {})
    x = c.get("ranura")
    c["intentos"] = int(c.get("intentos", 0)) + 1
    with Candado():
        e = leer_estado()
        e["construir"] = c
        anotar(e, "ventana_inicio", ranura=x, intento=c["intentos"])
        guardar_estado(e)
    t0 = time.time()
    res = {"ranura": x, "intento": c["intentos"]}
    if c["intentos"] > CONSTRUIR_INTENTOS_MAX:
        res.update({"resultado": "fallida", "motivo": "{} ventanas cortadas a la mitad: algo mata el proceso al construir (OOM, luz)".format(c["intentos"] - 1)})
    else:
        try:
            r = construir_ranura(x, True)
            res.update({"resultado": r["estado"], "s_construir": r.get("s_construir"), "verificacion": (r.get("verificacion") or {}).get("ok"),
                        "motivo": (r.get("verificacion") or {}).get("motivo")})
        except Alto as a:
            seccion("alto", a.lineas())
            res.update({"resultado": "fallida", "motivo": a.motivo, "codigo": a.codigo})
        except SystemExit as se:          # un alto de arranque.py (estación 5: sin GPU = 3) sale con sys.exit: aquí no
            res.update({"resultado": "fallida", "motivo": "arranque.py se detuvo (código {})".format(se.code), "codigo": se.code})
    with Candado():
        e = leer_estado()
        if res["resultado"] != "lista":
            r = leer_ranura(x) or {}
            if r:
                r["estado"] = "fallida"
                r["fallo"] = res.get("motivo")
                guardar_ranura(x, r)
        res["s_parada"] = round(time.time() - float(c.get("pedida", t0)), 1)
        res["s_ventana"] = round(time.time() - t0, 1)
        e.update({"fase": c.get("fase_antes", "normal"), "construir": None, "ultima_ventana": res})
        anotar(e, "ventana_fin", **res)
        guardar_estado(e)
    seccion("ventana", ["{} {}".format(k, res[k]) for k in sorted(res)])
    return res


# ---------------------------------------------------------------- los comandos
def cmd_estado(_a):
    imprimir_estado()


def cmd_reparar(_a):
    with Candado():
        hecho = reparar()
    seccion("reparar", hecho or ["nada que reparar"])


def cmd_adoptar(a):
    desde = a.desde or os.environ.get("DOJO_MODELO", "/opt/dojo/modelo")
    with Candado():
        if leer_estado():
            alto("ocupada", "ya hay estado en {}: adoptar es solo la primera vez".format(ruta_estado()),
                 "las ranuras ya tienen dueño; borrar el estado a mano perdería la vuelta atrás", ["bash ~/dojo/ota/ota.sh estado"])
        if not os.path.exists(os.path.join(desde, "model.onnx")):
            alto("contrato", "no hay model.onnx en {}".format(desde), "adoptar copia el modelo que ya corría (el de la imagen)", ["--desde <carpeta>"])
        if leer_json(os.path.join(desde, "labels.json")) != clases():
            alto("contrato", "las labels de {} no son CLASES_GRUESAS".format(desde), "otro contrato", ["revisa caso.env"])
        reparar()
        stage = os.path.join(modelos(), "ranuras", ".adoptar.tmp-{}".format(os.getpid()))
        shutil.rmtree(stage, ignore_errors=True)
        shutil.copytree(desde, stage)
        if os.path.exists(os.path.join(stage, "manifiesto.json")):
            os.remove(os.path.join(stage, "manifiesto.json"))
        m = hacer_manifiesto(stage, 1, None, {"adoptado_de": desde})
        copia = poner_en_ranura(stage, "a", m)
        shutil.rmtree(stage, ignore_errors=True)
        if not copia["ok"]:
            alto("hash", "la copia no cuadra: {}".format(copia["malos"]), "la microSD o la copia fallaron", ["otra vez"])
    g = gpu()
    llave, _ = b5().llave_engine(m["onnx_sha256"], g, caso_llave())
    ruta = ruta_engine(llave)
    r = {"ranura": "a", "version": m["version"], "n": 1, "padre": None, "onnx_sha256": m["onnx_sha256"],
         "labels_sha256": m["labels_sha256"], "instalada": ahora_iso(), "llave": llave}
    if engine_reusable(ruta, llave):
        r.update({"estado": "lista", "engine_ruta": ruta, "engine_sha256": sha256_de(ruta), "engine_bytes": os.path.getsize(ruta),
                  "engine_mtime": os.path.getmtime(ruta), "verificacion": {"ok": True, "omitida": "el engine de la estación 5, el que ya corría"}})
    else:
        r.update({"estado": "copiada", "engine_ruta": None, "engine_sha256": None})
    with Candado():
        guardar_ranura("a", r)
        e = {"esquema": ESQUEMA_ESTADO, "activa": "a", "anterior": None, "candidata": None, "fase": "normal", "intentos": 0,
             "sana": False, "criterio_sha256": None, "base": None, "sombra": None, "vigilancia": None, "construir": None, "historial": []}
        anotar(e, "adoptar", version=m["version"], desde=desde, engine=r["estado"])
        guardar_estado(e)
    seccion("adoptar", ["desde {}".format(desde), "version {}".format(m["version"]), "ranura a", "archivos {}".format(len(m["archivos"])),
                        "engine {}".format("el de la estación 5 (misma llave): " + ruta if r["estado"] == "lista" else "falta: construir a")])
    imprimir_estado()


def cmd_instalar(a):
    t0 = time.monotonic()
    src = os.path.abspath(a.paquete)
    m, problemas = revisar_paquete(src)
    seccion("paquete", ["ruta {}".format(src), "version {}".format((m or {}).get("version")), "padre {}".format((m or {}).get("padre")),
                        "archivos {}".format(len((m or {}).get("archivos") or {})),
                        "hash_ok {}".format("no" if problemas else "si")] + ["problema {}".format(p) for p in problemas])
    if problemas:
        contrato = any("contrato" in p for p in problemas)
        alto("contrato" if contrato else "hash", "el paquete no pasa: {}".format(problemas[0]),
             "un archivo cambió en el camino (la red, la microSD, alguien) o el paquete es de otro contrato: no se instala nada",
             ["en la Mac: python3 pipeline/paquete.py y bash mac/llevar.sh otra vez", "en la Jetson: ls -la ~/dojo/ota/entrante/"])
    with Candado():
        e = leer_estado()
        if not e:
            alto("no_lista", "no hay estado: la primera vez es adoptar", "las ranuras todavía no existen", ["bash ~/dojo/ota/ota.sh adoptar"])
        destino = otra(e["activa"])
        if e.get("fase") in ("sombra", "construir"):
            alto("ocupada", "la fase es «{}» y usa la ranura {}".format(e.get("fase"), destino),
                 "instalar encima borraría lo que se está midiendo o construyendo", ["espera, o bash ~/dojo/ota/ota.sh sombra parar"])
        if e.get("fase") == "vigilancia":
            alto("ocupada", "la ranura {} es la vuelta atrás mientras dura la vigilancia del modelo nuevo".format(destino),
                 "con dos ranuras, pisar la anterior durante la vigilancia deja al modelo nuevo sin a dónde regresar",
                 ["espera a que la vigilancia confirme (estado.sh) o regresa: bash ~/dojo/ota/ota.sh regresar"])
        if destino == e["activa"]:
            alto("ocupada", "la ranura {} es la ACTIVA: nunca se instala encima de lo que está corriendo".format(destino),
                 "si la copia se corta a la mitad, la banda se queda sin modelo", ["instala en la otra ranura"])
        activa = leer_ranura(e["activa"]) or {}
        if m["labels_sha256"] != activa.get("labels_sha256"):
            alto("contrato", "labels.json del paquete no es el de la ranura activa", "otro contrato de clases: la banda diría otra clase sin tronar",
                 ["el paquete sale del kit de la estación 4 con las mismas CLASES_GRUESAS"])
        if m["onnx_sha256"] == activa.get("onnx_sha256"):
            alto("ocupada", "ese ONNX ya es el de la ranura activa ({})".format(activa.get("version")), "no hay nada nuevo que instalar", ["bash ~/dojo/ota/ota.sh estado"])
        anterior = e.get("anterior")
        if anterior == destino:            # primero el puntero: la vuelta atrás a la versión vieja se pierde, y se dice
            e["anterior"] = None
            guardar_estado(e)
        reparados = reparar()
        copia = poner_en_ranura(src, destino, m)
        if not copia["ok"]:
            alto("hash", "después de copiar no cuadran: {}".format(", ".join(copia["malos"])), "la microSD escribió mal: no se cambió nada",
                 ["otra vez; si se repite, revisa la microSD (dmesg)"])
        r = {"ranura": destino, "estado": "copiada", "version": m["version"], "n": m.get("n"), "padre": m.get("padre"),
             "onnx_sha256": m["onnx_sha256"], "labels_sha256": m["labels_sha256"], "criterio_sha256": m.get("criterio_sha256"),
             "engine_ruta": None, "engine_sha256": None, "instalada": ahora_iso()}
        guardar_ranura(destino, r)
        anotar(e, "instalar", version=m["version"], ranura=destino, bytes=copia["bytes"], s_copiar=copia["s_copiar"],
               piso_anterior=anterior == destino)
        guardar_estado(e)
    seccion("instalar", ["destino {}".format(destino), "bytes {}".format(copia["bytes"]), "s_copiar {}".format(copia["s_copiar"]),
                         "reparado {}".format("; ".join(reparados) or "nada"),
                         "anterior_pisada {}".format("si (ya no hay vuelta atrás a la versión vieja)" if anterior == destino else "no"),
                         "s_instalar {:.2f}".format(time.monotonic() - t0), "sigue bash ~/dojo/ota/construir.sh {}".format(destino)])
    imprimir_estado()


def cmd_construir(a):
    x = a.ranura
    e = leer_estado() or {}
    r = leer_ranura(x)
    if not r:
        alto("no_lista", "la ranura {} está vacía".format(x), "primero se instala un paquete", ["bash ~/dojo/ota/ota.sh instalar <paquete>"])
    if x == e.get("activa") and r.get("estado") == "lista" and engine_cuadra(x):
        seccion("construir", ["ranura {}".format(x), "ya está lista y es la activa: nada que hacer"])
        return
    if not a.ventana:
        r = construir_ranura(x, False)
        imprimir_estado()
        if r["estado"] != "lista":
            alto("engine", "el engine de la ranura {} no pasa la verificación: {}".format(x, r["verificacion"].get("motivo")),
                 "un engine que no da lo mismo que el ONNX nunca se promueve (queda «fallida»)", ["revisa el paquete; instálalo otra vez"])
        return
    with Candado():
        e = leer_estado() or {}
        if e.get("fase") != "normal":
            alto("ocupada", "la fase es «{}»: la ventana se pide desde «normal»".format(e.get("fase")), "una cosa a la vez",
                 ["bash ~/dojo/ota/ota.sh estado"])
        if x == e.get("activa"):
            alto("ocupada", "la ranura {} es la activa".format(x), "se construye la ranura nueva, la inactiva", ["construir {}".format(otra(x))])
        e.update({"fase": "construir", "construir": {"ranura": x, "pedida": round(time.time(), 1), "pedida_iso": ahora_iso(),
                                                     "fase_antes": "normal", "intentos": 0}})
        anotar(e, "ventana_pedida", ranura=x, version=r.get("version"))
        guardar_estado(e)
    seccion("ventana", ["pedida ranura {} version {}".format(x, r.get("version")),
                        "la banda lo nota en ≤ {} s, sale (código 9), Docker la levanta y construye ANTES de arrancar la pipeline".format(CASO.get("VIGILAR_CADA_S", 10)),
                        "mientras construye la banda está PARADA (≈ {} s en la estación 5)".format(CASO.get("S_CONSTRUIR_B5")),
                        "al terminar vuelve sola a fase normal (lista o fallida) y arranca con el modelo de siempre"])


def cmd_verificar(a):
    r = leer_ranura(a.ranura)
    if not r or not r.get("engine_ruta"):
        alto("no_lista", "la ranura {} no tiene engine".format(a.ranura), "falta construir", ["bash ~/dojo/ota/construir.sh {}".format(a.ranura)])
    v = verificar_engine(a.ranura, r)
    with Candado():
        r = leer_ranura(a.ranura)
        r["verificacion"] = v
        if r.get("estado") in ("lista", "fallida"):
            r["estado"] = "lista" if v["ok"] else "fallida"
        guardar_ranura(a.ranura, r)
    seccion("verificar", ["ranura {}".format(a.ranura)] + ["{} {}".format(k, v[k]) for k in sorted(v)] + ["estado {}".format(r["estado"])])
    if not v["ok"]:
        sys.exit(CODIGOS["hash"] if v.get("hash") is False else CODIGOS["engine"])


def exigir_lista(x, para):
    """La ranura x tiene que estar «lista» (engine construido Y verificado) y su engine tiene que ser el que se verificó."""
    r = leer_ranura(x) or {}
    if r.get("estado") != "lista":
        alto("no_lista", "la ranura {} está «{}», no «lista»: no se puede {}".format(x, r.get("estado", "vacia"), para),
             "el engine nuevo se construye y se verifica ANTES de cambiar nada; una ranura copiada, fallida o regresada no entra",
             ["bash ~/dojo/ota/construir.sh {}".format(x)])
    if not engine_cuadra(x):
        alto("hash", "el engine de la ranura {} ya no es el que se verificó (su sha256 cambió)".format(x),
             "alguien lo cambió o la microSD lo dañó después de construir: no se usa",
             ["bash ~/dojo/ota/construir.sh {}  (lo vuelve a construir y verificar)".format(x)])
    return r


def criterio_de(x):
    p = os.path.join(ranura_dir(x), "criterio.json")
    return (sha256_de(p), leer_json(p)) if os.path.exists(p) else (None, None)


def cmd_sombra(a):
    with Candado():
        e = leer_estado()
        if not e:
            alto("no_lista", "no hay estado", "adoptar primero", ["bash ~/dojo/ota/ota.sh adoptar"])
        if a.accion == "parar":
            if e.get("fase") != "sombra":
                seccion("sombra", ["no hay sombra en curso (fase {})".format(e.get("fase"))])
                return
            anotar(e, "sombra_parar", version=(e.get("sombra") or {}).get("version"))
            e.update({"fase": "normal", "candidata": None})
            guardar_estado(e)
            seccion("sombra", ["parada: la banda vuelve a correr sin sombra (se reinicia sola)"])
            imprimir_estado(e)
            return
        x = a.ranura
        if not x:
            alto("uso", "sombra iniciar <ranura>", "", ["ranuras.py sombra iniciar b"])
        if e.get("fase") != "normal":
            alto("ocupada", "la fase es «{}»: la sombra empieza desde «normal»".format(e.get("fase")), "una cosa a la vez",
                 ["bash ~/dojo/ota/ota.sh estado"])
        if x == e["activa"]:
            alto("ocupada", "la ranura {} es la activa".format(x), "la sombra compara un candidato contra el campeón", ["sombra iniciar {}".format(otra(x))])
        r = exigir_lista(x, "iniciar la sombra")
        if r.get("labels_sha256") != (leer_ranura(e["activa"]) or {}).get("labels_sha256"):
            alto("contrato", "las labels del candidato no son las del campeón", "otro contrato", ["reinstala el paquete"])
        sha, crit = criterio_de(x)
        if not crit or sha != r.get("criterio_sha256"):
            alto("criterio", "criterio.json de la ranura {} no es el que viajó en el paquete ({} contra {})".format(x, (sha or "-")[:12], (r.get("criterio_sha256") or "-")[:12]),
                 "el criterio se escribe ANTES de la sombra y viaja con el paquete; cambiarlo aquí es moverle la portería al partido",
                 ["reinstala el paquete (con el criterio que escribiste en la Mac)"])
        os.makedirs(dir_ota(), exist_ok=True)
        csv_ruta = os.path.join(dir_ota(), "sombra-{}.csv".format(r["version"]))
        e.update({"fase": "sombra", "candidata": x, "criterio_sha256": sha,
                  "sombra": {"version": r["version"], "csv": csv_ruta, "ms_csv": csv_ruta[:-4] + "-ms.csv", "desde": ahora_iso(),
                             "t": round(time.time(), 1), "campeon": (leer_ranura(e["activa"]) or {}).get("version")}})
        anotar(e, "sombra_iniciar", ranura=x, version=r["version"], criterio_sha256=sha)
        guardar_estado(e)
    seccion("sombra", ["iniciada ranura {} version {}".format(x, r["version"]), "criterio_sha256 {}".format(sha), "csv {}".format(csv_ruta),
                       "pares_min {} (≈ {:.0f} min de banda a un producto cada {} s)".format(crit.get("pares_min"), crit.get("pares_min", 0) * num("SEG_PRODUCTO", 1.5) / 60, CASO.get("SEG_PRODUCTO")),
                       "la banda lo nota en ≤ {} s y se reinicia sola con los dos engines".format(CASO.get("VIGILAR_CADA_S", 10))])
    imprimir_estado(e)


def a_numero(v):
    for tipo in (int, float):
        try:
            return tipo(v)
        except (TypeError, ValueError):
            pass
    return v


def leer_csv(ruta):
    """Las filas de un CSV de la sombra, con los números como números."""
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8") as f:
        return [{k: a_numero(v) for k, v in d.items()} for d in csv.DictReader(f)]


def importar_criterio():
    sys.path.insert(0, AQUI)
    try:
        import criterio
    except ImportError as ex:
        alto("evaluacion", "no hay criterio.py en la imagen ({})".format(ex), "mac/contexto.sh copia pipeline/criterio.py (el tuyo) a la imagen",
             ["en la Mac: bash mac/contexto.sh && bash mac/construir.sh"])
    return criterio


def cmd_evaluar(_a):
    e = leer_estado() or {}
    if e.get("fase") != "sombra" or not e.get("candidata"):
        alto("evaluacion", "no hay sombra en curso (fase {})".format(e.get("fase")), "evaluar mira la sombra", ["bash ~/dojo/ota/ota.sh sombra iniciar <ranura>"])
    x = e["candidata"]
    sha, crit = criterio_de(x)
    if sha != e.get("criterio_sha256"):
        alto("criterio", "criterio.json cambió después de iniciar la sombra ({} contra {})".format((sha or "-")[:12], (e.get("criterio_sha256") or "-")[:12]),
             "el criterio se escribe ANTES de mirar; si se cambia después, cualquier candidato pasa", ["reinstala el paquete y empieza otra sombra"])
    filas = leer_csv(e["sombra"]["csv"])
    ms = leer_csv(e["sombra"].get("ms_csv") or e["sombra"]["csv"][:-4] + "-ms.csv")
    criterio = importar_criterio()
    try:
        r = criterio.evaluar_sombra(filas, ms, crit)
    except NotImplementedError as ex:
        alto("evaluacion", "criterio.py todavía es el esqueleto ({})".format(ex), "evaluar_sombra la escribes tú (paso 6)", ["pipeline/criterio.py"])
    ev = {"version": e["sombra"]["version"], "campeon": e["sombra"].get("campeon"), "criterio_sha256": sha, "decision": r["decision"],
          "razones": r.get("razones", []), "metricas": r.get("metricas", {}), "filas": len(filas), "cuadros_ms": len(ms), "hora": ahora_iso(),
          "s_sombra": round(time.time() - float(e["sombra"].get("t", time.time())), 1)}
    escribir_json(os.path.join(dir_ota(), "evaluacion.json"), ev)
    with Candado():
        e2 = leer_estado()
        anotar(e2, "evaluar", version=ev["version"], decision=ev["decision"], filas=len(filas))
        guardar_estado(e2)
    seccion("evaluar", ["version {}".format(ev["version"]), "filas {}".format(len(filas)), "cuadros_ms {}".format(len(ms)),
                        "decision {}".format(ev["decision"])] + ["razon {}".format(t) for t in ev["razones"]]
            + ["metricas {}".format(json.dumps(ev["metricas"], sort_keys=True))])


def cmd_promover(a):
    with Candado():
        e = leer_estado() or {}
        x = e.get("candidata")
        if not x and a.forzar and e.get("fase") == "normal":
            x = otra(e.get("activa", "a"))
        if not x:
            alto("evaluacion", "no hay candidata (fase {})".format(e.get("fase")), "se promueve lo que pasó por la sombra", ["bash ~/dojo/ota/ota.sh sombra iniciar <ranura>"])
        r = exigir_lista(x, "promoverla")
        ev = leer_json(os.path.join(dir_ota(), "evaluacion.json"), {}) or {}
        if not a.forzar:
            if ev.get("version") != r.get("version") or ev.get("criterio_sha256") != e.get("criterio_sha256"):
                alto("evaluacion", "no hay evaluación de {} con el criterio de la sombra".format(r.get("version")), "promover exige evaluar = promover",
                     ["bash ~/dojo/ota/ota.sh evaluar"])
            if ev.get("decision") != "promover":
                alto("evaluacion", "la evaluación dice «{}»: {}".format(ev.get("decision"), "; ".join(ev.get("razones", [])[:2])),
                     "el criterio escrito antes decide, no las ganas", ["espera más pares (esperar) o sombra parar (rechazar)"])
        if sha256_de(os.path.join(ranura_dir(x), "model.onnx")) != r.get("onnx_sha256"):
            alto("hash", "el model.onnx de la ranura {} cambió después de instalar".format(x), "no se cambia a algo que no es lo que se verificó", ["reinstala"])
        vieja = e["activa"]
        met = ev.get("metricas", {}) if ev.get("version") == r.get("version") else {}
        e.update({"activa": x, "anterior": vieja, "candidata": None, "fase": "vigilancia", "intentos": 0, "sana": False,
                  "base": {"tasa_dudosos": met.get("tasa_dudosos_candidato"), "fps": met.get("fps_banda"), "de": "sombra" if met else "sin sombra (forzado)"},
                  "vigilancia": {"version": r["version"], "desde": ahora_iso(), "t": round(time.time(), 1)},
                  "criterio_sha256": criterio_de(x)[0]})
        anotar(e, "promover", de=(leer_ranura(vieja) or {}).get("version"), a=r["version"], ranura=x, forzado=bool(a.forzar),
               engine_sha256=r["engine_sha256"])
        guardar_estado(e)
    seccion("promover", ["ranura {}".format(x), "version {}".format(r["version"]), "anterior {} ({})".format(vieja, (leer_ranura(vieja) or {}).get("version")),
                         "engine_sha256 {} (revisado otra vez)".format(r["engine_sha256"]), "forzado {}".format("si" if a.forzar else "no"),
                         "fase vigilancia: la banda se reinicia sola con el modelo nuevo; si no llega a sana en {} arranques, o empeora, regresa sola".format(
                             (criterio_de(x)[1] or {}).get("intentos_max"))])
    imprimir_estado(e)


def regresar(e, motivo, quien):
    """activa ← anterior (si está lista y su engine cuadra). La ranura que falló queda «regresada»: no se vuelve a promover sin
    reinstalarla. Escribe el estado (el que llama tiene el candado). Devuelve el estado nuevo, o None si no hay a dónde."""
    ant = e.get("anterior")
    if not ant or not engine_cuadra(ant) or (leer_ranura(ant) or {}).get("estado") != "lista":
        return None
    mala = e["activa"]
    rm = leer_ranura(mala) or {}
    if rm:
        rm["estado"] = "regresada"
        rm["regresada"] = {"motivo": motivo, "hora": ahora_iso()}
        guardar_ranura(mala, rm)
    s = round(time.time() - float((e.get("vigilancia") or {}).get("t", time.time())), 1)
    e.update({"activa": ant, "anterior": None, "candidata": None, "fase": "normal", "intentos": 0, "sana": False, "vigilancia": None})
    anotar(e, "regresar", de=rm.get("version"), a=(leer_ranura(ant) or {}).get("version"), motivo=motivo, quien=quien, s_desde_promover=s)
    guardar_estado(e)
    return e


def cmd_regresar(a):
    with Candado():
        e = leer_estado() or {}
        n = regresar(e, a.motivo or "a mano", "manual")
    if not n:
        alto("sin_anterior", "no hay ranura anterior lista con su engine verificado", "con dos ranuras, la vuelta atrás existe solo mientras no se pisa",
             ["bash ~/dojo/ota/ota.sh estado"])
    seccion("regresar", ["activa {}".format(n["activa"]), "motivo {}".format(a.motivo or "a mano")])
    imprimir_estado(n)


def cmd_historial(_a):
    seccion("historial", [json.dumps(h, ensure_ascii=False, sort_keys=True) for h in (leer_estado() or {}).get("historial", [])])


def salida_utf8():
    for nombre in ("stdout", "stderr"):
        flujo = getattr(sys, nombre)
        if (flujo.encoding or "").lower().replace("-", "") != "utf8":
            setattr(sys, nombre, io.TextIOWrapper(flujo.buffer, encoding="utf-8", line_buffering=True))


def main():
    salida_utf8()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--falso", action="store_true", help="engines falsos (igual que DOJO_OTA_FALSO=1)")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("estado")
    sub.add_parser("reparar")
    p = sub.add_parser("adoptar")
    p.add_argument("--desde")
    p = sub.add_parser("instalar")
    p.add_argument("paquete")
    p = sub.add_parser("construir")
    p.add_argument("ranura", choices=RANURAS)
    p.add_argument("--ventana", action="store_true", help="pide la ventana (la banda construye al arrancar)")
    p = sub.add_parser("verificar")
    p.add_argument("ranura", choices=RANURAS)
    p = sub.add_parser("sombra")
    p.add_argument("accion", choices=("iniciar", "parar"))
    p.add_argument("ranura", nargs="?", choices=RANURAS)
    sub.add_parser("evaluar")
    p = sub.add_parser("promover")
    p.add_argument("--forzar", action="store_true", help="sin evaluar = promover (queda en el historial)")
    p = sub.add_parser("regresar")
    p.add_argument("--motivo")
    sub.add_parser("historial")
    a = ap.parse_args()
    if a.falso:
        os.environ["DOJO_OTA_FALSO"] = "1"
    if not a.cmd:
        ap.print_help()
        sys.exit(CODIGOS["uso"])
    decir("# ota | {} | {} | host {}{}".format(VERSION, ahora_iso(), socket.gethostname(), " | FALSO" if falso() else ""))
    try:
        {"estado": cmd_estado, "reparar": cmd_reparar, "adoptar": cmd_adoptar, "instalar": cmd_instalar, "construir": cmd_construir,
         "verificar": cmd_verificar, "sombra": cmd_sombra, "evaluar": cmd_evaluar, "promover": cmd_promover, "regresar": cmd_regresar,
         "historial": cmd_historial}[a.cmd](a)
    except Alto as al:
        seccion("alto", al.lineas())
        sys.exit(al.codigo)


if __name__ == "__main__":
    main()
