#!/usr/bin/env python3
"""El ENTRYPOINT de la imagen de la estación 6 (dojo/banda-offline). Un solo programa para los dos contenedores:

    servicio.py banda [opciones de banda.py]      # el engine con arranque.py de la estación 5, y luego exec de banda.py
    servicio.py enviador [opciones de enviador.py] # exec de enviador.py
    servicio.py sano                              # el HEALTHCHECK: ¿el proceso de este contenedor sigue latiendo?
    servicio.py info                              # qué trae la imagen (Python, SQLite, archivos): no pide GPU
    servicio.py revisar [--datos /datos]          # PRAGMA integrity_check del buffer y sus cuentas (JSON)
    servicio.py linea [--datos /datos]            # una línea CSV: t,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error
    servicio.py resumen                           # GET /resumen del receptor (con el token de /run/secretos/token)
Los scripts de jetson/ los corren con «docker exec enviador python3 /opt/dojo/offline/servicio.py …»: así lo que lee el buffer
también es Python 3.6 y SQLite 3.22, el de la imagen.

«banda» con la cámara (lo de siempre) primero espera a que exista el socket de la cámara (/tmp/argus_socket: lo crea
nvargus-daemon en la Jetson, y después de un corte de luz puede aparecer DESPUÉS de que Docker arrancó la banda; el contenedor
monta /tmp entero, -v /tmp:/tmp, y no el archivo: montar un archivo que todavía no existe hace que Docker cree un DIRECTORIO
con ese nombre). Si en ARGUS_ESPERA_S no aparece, sale con el código 8 y Docker lo reintenta (--restart). Toda condición de
«todavía no está listo» es una salida ≠ 0 del proceso, nunca un error de docker run: un docker run que falla durante el
arranque del equipo no se reintenta; un proceso que sale ≠ 0, sí. Luego corre `python3 /opt/dojo/arranque.py --solo-engine`
(la estación 5: revisa la GPU y construye o reusa el engine en el volumen /motores). Si arranque.py se detiene con «### alto», servicio.py sale con SU código
(3 GPU, 4 TensorRT, 5 contrato, 6 memoria, 7 engine) y Docker lo reinicia según --restart. Si sale bien, lee `engine_ruta` de
su «### arranque», deja /run/banda.lista (no en /tmp: ese es el /tmp de la Jetson) y se vuelve banda.py (exec: las señales de docker stop le llegan a banda.py).
Con --fuente sintetica no hay GPU ni engine: exec directo (lo que corre en la Mac y en las pruebas).
Python 3.6. No se toca.
"""
import io
import json
import os
import sqlite3
import stat
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
ARRANQUE = os.environ.get("DOJO_ARRANQUE", "/opt/dojo/arranque.py")
MODELO = "/opt/dojo/modelo"
LISTA = "/run/banda.lista"
ARGUS = "/tmp/argus_socket"
LATIDOS = {"banda.py": "/dev/shm/dojo-banda.json", "enviador.py": "/dev/shm/dojo-enviador.vivo"}
SANO_MAX_S = 90          # sin latido en 90 s = no sano (la banda late en cada producto; el enviador, cada segundo)


def salida_utf8():
    for nombre in ("stdout", "stderr"):
        flujo = getattr(sys, nombre)
        if (flujo.encoding or "").lower().replace("-", "") != "utf8":
            setattr(sys, nombre, io.TextIOWrapper(flujo.buffer, encoding="utf-8", line_buffering=True))


def exec_py(script, args):
    cmd = [sys.executable, os.path.join(AQUI, script)] + list(args)
    sys.stdout.flush()
    os.execv(sys.executable, cmd)


def valor(args, opcion, defecto=None):
    """El valor de --opcion en args (--opcion x o --opcion=x)."""
    for i, a in enumerate(args):
        if a == opcion and i + 1 < len(args):
            return args[i + 1]
        if a.startswith(opcion + "="):
            return a.split("=", 1)[1]
    return defecto


def banda(args):
    fuente = valor(args, "--fuente", os.environ.get("DOJO_FUENTE", "camara"))
    if fuente == "sintetica":
        exec_py("banda.py", args)
    if fuente == "camara":
        espera = float(os.environ.get("DOJO_ARGUS_ESPERA_S") or buffer_caso().get("ARGUS_ESPERA_S", 60))
        t0 = time.time()
        while not es_socket(ARGUS) and time.time() - t0 < espera:
            time.sleep(1)
        if not es_socket(ARGUS):
            print("### alto\ncodigo 8\nmotivo {} no es un socket después de {:.0f} s ({})".format(
                ARGUS, espera, "es un directorio: Docker lo creó porque no existía; bórralo con sudo rmdir y reinicia "
                "nvargus-daemon" if os.path.isdir(ARGUS) else "no existe: ¿nvargus-daemon corre? ¿el contenedor monta -v /tmp:/tmp?"))
            print("significa sin el socket de nvargus-daemon no hay cámara CSI; salgo con 8 y Docker me reintenta (--restart)")
            sys.stdout.flush()
            sys.exit(8)
        print("argus_socket listo en {:.0f} s".format(time.time() - t0))
    if not os.path.exists(ARRANQUE):
        print("### alto\ncodigo 5\nmotivo no está {} (¿la imagen no se construyó encima de la de la estación 5?)".format(ARRANQUE))
        sys.exit(5)
    # La estación 5 hace la GPU y el engine; su salida pasa tal cual a docker logs.
    p = subprocess.Popen([sys.executable, ARRANQUE, "--solo-engine"], stdout=subprocess.PIPE, universal_newlines=True)
    ruta = None
    for linea in p.stdout:
        sys.stdout.write(linea)
        if linea.startswith("engine_ruta "):
            ruta = linea.split(" ", 1)[1].strip()
    rc = p.wait()
    sys.stdout.flush()
    if rc != 0:
        sys.exit(rc)                     # el «### alto» de arranque.py ya lo dijo; Docker reinicia según --restart
    if not ruta or not os.path.exists(ruta):
        print("### alto\ncodigo 7\nmotivo arranque.py salió bien pero no dijo engine_ruta (o no existe: {})".format(ruta))
        sys.exit(7)
    with open(LISTA, "w") as f:
        f.write(time.strftime("%Y-%m-%dT%H:%M:%S%z") + "\n")
    extra = ["--engine", ruta, "--decision", ruta[:-len(".engine")] + ".json", "--labels", os.path.join(MODELO, "labels.json")]
    exec_py("banda.py", list(args) + extra)


def es_socket(ruta):
    try:
        return stat.S_ISSOCK(os.stat(ruta).st_mode)
    except OSError:
        return False


def buffer_caso():
    sys.path.insert(0, AQUI)
    import buffer
    return buffer.leer_caso()


def procesos():
    """{pid: cmdline} de lo que corre en este contenedor (sin ps: /proc)."""
    out = {}
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                with open("/proc/{}/cmdline".format(pid), "rb") as f:
                    out[int(pid)] = f.read().replace(b"\x00", b" ").decode("utf-8", "replace")
            except OSError:
                pass
    return out


def sano():
    """0 si el proceso de este contenedor (banda.py o enviador.py) existe y su latido tiene menos de SANO_MAX_S."""
    ps = procesos().values()
    for script, latido in sorted(LATIDOS.items()):
        if any(script in c and "servicio.py" not in c for c in ps):
            try:
                edad = time.time() - os.path.getmtime(latido)
            except OSError:
                print("{} corre pero no ha latido ({} no existe)".format(script, latido))
                return 1
            print("{} late: hace {:.0f} s".format(script, edad))
            return 0 if edad < SANO_MAX_S else 1
    print("ni banda.py ni enviador.py corren aquí (arranque.py construyendo el engine, o se cayó)")
    return 1


def info():
    archivos = []
    for raiz, _d, fs in os.walk(AQUI):
        for f in sorted(fs):
            p = os.path.join(raiz, f)
            archivos.append("{} {}".format(os.path.relpath(p, AQUI), os.path.getsize(p)))
    print("### info")
    print("python {}".format(sys.version.split()[0]))
    print("sqlite {}".format(sqlite3.sqlite_version))
    print("arranque_b5 {}".format("si" if os.path.exists(ARRANQUE) else "no"))
    print("huella_b5 {}".format(open("/opt/dojo/HUELLA").read().strip() if os.path.exists("/opt/dojo/HUELLA") else "-"))
    print("huella_b6 {}".format(open(os.path.join(AQUI, "HUELLA")).read().strip() if os.path.exists(os.path.join(AQUI, "HUELLA")) else "-"))
    for a in sorted(archivos):
        print(a)
    return 0


def revisar(args):
    sys.path.insert(0, AQUI)
    import buffer
    b = buffer.abrir(valor(args, "--datos", "/datos"))
    print(json.dumps({"contar": b.contar(), "revisar": b.revisar()}, ensure_ascii=False, sort_keys=True))
    return 0


def linea(args):
    """t,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error. guardados = los eventos que el buffer ha guardado en toda
    su vida (los de la tabla + los ya purgados); red = ok si la última vuelta del enviador salió bien (enviador.json)."""
    sys.path.insert(0, AQUI)
    import buffer
    datos = valor(args, "--datos", "/datos")
    b = buffer.abrir(datos)
    c = b.contar()
    try:
        with open(os.path.join(datos, "enviador.json")) as f:
            e = json.load(f)
    except (OSError, ValueError):
        e = {}
    red = "ok" if e and not e.get("fallas_seguidas") else ("no" if e else "?")
    err = (e.get("ultimo_error") or "").replace(",", ";")[:60]
    print("{},{},{},{},{},{},{}".format(time.strftime("%Y-%m-%dT%H:%M:%S%z"), red, c["guardados"], c["pendientes"],
                                         c["enviados"], e.get("ultimo_ok") or "", err))
    return 0


def resumen(args):
    """El /resumen del receptor, con el token del archivo montado (el mismo que usa el enviador)."""
    import urllib.request
    url = valor(args, "--receptor", os.environ.get("DOJO_RECEPTOR", "")).rstrip("/")
    with open(valor(args, "--token-archivo", "/run/secretos/token")) as f:
        token = f.read().strip()
    req = urllib.request.Request(url + "/resumen", headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            print(r.read().decode("utf-8").strip())
        return 0
    except Exception as e:                                  # noqa: BLE001 (se reporta tal cual)
        print(json.dumps({"error": str(e)}))
        return 2


def main():
    salida_utf8()
    if len(sys.argv) < 2 or sys.argv[1] not in ("banda", "enviador", "sano", "info", "revisar", "linea", "resumen"):
        print(__doc__)
        sys.exit(2)
    modo, args = sys.argv[1], sys.argv[2:]
    if modo == "banda":
        banda(args)
    elif modo == "enviador":
        exec_py("enviador.py", args)
    elif modo == "sano":
        sys.exit(sano())
    elif modo == "info":
        sys.exit(info())
    elif modo == "linea":
        sys.exit(linea(args))
    elif modo == "resumen":
        sys.exit(resumen(args))
    else:
        sys.exit(revisar(args))


if __name__ == "__main__":
    main()
