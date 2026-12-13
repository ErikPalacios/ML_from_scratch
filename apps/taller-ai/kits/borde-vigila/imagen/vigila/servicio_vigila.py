#!/usr/bin/env python3
"""El punto de entrada de la imagen dojo/banda-vigila (estación 8 de «IA en el borde»). Python 3.6. No se toca.

    servicio_vigila.py banda [opciones de banda.py]   # el vigía (hijo) + el supervisor de la estación 7 con vigia_banda.py
    servicio_vigila.py enviador                       # enviador_vigila.py: eventos, fotos y métricas
    servicio_vigila.py vigia --una-vez [--guardar]    # una muestra a mano (jetson/vigia-una-vez.sh)
    servicio_vigila.py sano                           # el HEALTHCHECK
    servicio_vigila.py info | revisar | linea | resumen   # los de la estación 7 (y 6), tal cual

banda: lanza vigia.py como HIJO (con PR_SET_PDEATHSIG: si este proceso muere, el kernel le manda SIGTERM al vigía) y un hilo que
lo vuelve a lanzar si muere; luego cambia, sin tocar servicio_ota.py, la función que arma el comando del hijo de la estación 7
(servicio_ota.comando): donde iba sombra.py va vigia_banda.py, con las mismas opciones. Y cede al supervisor de la estación 7
(servicio_ota.banda): reparar, la ventana, el contador de arranques, la vigilancia de 400 productos… todo igual. Si el supervisor
sale, el contenedor sale y Docker (--restart unless-stopped) levanta todo, vigía incluido.
Sin estado.json (la estación 7 no adoptó ningún modelo) el hijo es la banda de la estación 6 sin gancho: el vigía mide el
equipo igual, pero no hay histogramas de imagen (lo dice el registro: imagen.n = 0).
sano: en el enviador, que enviador_vigila.py corra y lata; en la banda, lo de la estación 7 (la banda corre, late y su engine
es el de su ranura) Y que el vigía haya latido hace menos de 3 × MUESTRA_S.
"""
import ctypes
import os
import signal
import subprocess
import sys
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
OTA = os.environ.get("DOJO_OTA_DIR", "/opt/dojo/ota")
OFFLINE = os.environ.get("DOJO_OFFLINE", "/opt/dojo/offline")
for d in (OFFLINE, OTA, AQUI):
    if d not in sys.path:
        sys.path.insert(0, d)
import gancho  # noqa: E402

DELEGADOS = ("info", "revisar", "linea", "resumen")
ENVIADOR_VIVO = "/dev/shm/dojo-enviador.vivo"
SANO_MAX_S = 90


def decir(texto):
    print(texto)
    sys.stdout.flush()


def morir_con_el_padre():
    """En el hijo, antes de exec: PR_SET_PDEATHSIG = SIGTERM (Linux). Si no se puede (la Mac), el vigía mira su getppid()."""
    try:
        ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM)
    except (OSError, AttributeError):
        pass


def lanzar_vigia(args):
    return subprocess.Popen([sys.executable, os.path.join(AQUI, "vigia.py")] + args, preexec_fn=morir_con_el_padre)


def cuidar_vigia(args):
    """Un hilo: si el vigía muere, otro a los 5 s (la banda no se toca)."""
    def ciclo():
        p = lanzar_vigia(args)
        while True:
            rc = p.wait()
            decir("! el vigía salió con {}: lo vuelvo a lanzar en 5 s".format(rc))
            time.sleep(5)
            p = lanzar_vigia(args)
    h = threading.Thread(target=ciclo, name="vigia")
    h.daemon = True
    h.start()


def cambiar_hijo(servicio_ota):
    """servicio_ota.comando arma [python, sombra.py, …]: el mismo comando con vigia_banda.py en lugar de sombra.py."""
    original = servicio_ota.comando

    def comando(e, args):
        cmd = original(e, args)
        if len(cmd) > 1 and os.path.basename(cmd[1]) == "sombra.py":
            cmd = [cmd[0], os.path.join(AQUI, "vigia_banda.py")] + cmd[2:]
        return cmd

    servicio_ota.comando = comando


def banda(args):
    import servicio_ota                            # estación 7
    banda_nombre = os.environ.get("DOJO_BANDA", "b1")
    decir("### vigila\nvigía cada {:.0f} s, registro cada {:.0f} s, gancho 1 de cada {:.0f} cuadros · banda {}".format(
        gancho.num("MUESTRA_S", 10), gancho.num("VENTANA_S", 60), gancho.num("IMAGEN_CADA", 5), banda_nombre))
    cuidar_vigia(["--banda", banda_nombre])
    cambiar_hijo(servicio_ota)
    servicio_ota.banda(args)


def procesos():
    import servicio                                # estación 6: {pid: cmdline} desde /proc
    return servicio.procesos().values()


def edad(ruta):
    try:
        return time.time() - os.path.getmtime(ruta)
    except OSError:
        return None


def sano():
    ps = list(procesos())
    if any("enviador_vigila.py" in c for c in ps):
        e = edad(ENVIADOR_VIVO)
        print("enviador_vigila.py late: hace {}".format("{:.0f} s".format(e) if e is not None else "nunca"))
        return 0 if e is not None and e < SANO_MAX_S else 1
    import servicio_ota
    rc = servicio_ota.sano()
    v = edad(os.environ.get("DOJO_VIGIA_VIVO", "/dev/shm/dojo-vigia.vivo"))
    tope = 3 * gancho.num("MUESTRA_S", 10)
    if v is None or v >= tope:
        print("el vigía no late hace {} (tope {:.0f} s)".format("{:.0f} s".format(v) if v is not None else "nunca", tope))
        return 1
    print("vigía late: hace {:.0f} s".format(v))
    return rc


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("banda", "enviador", "vigia", "sano") + DELEGADOS:
        print(__doc__)
        sys.exit(2)
    modo, args = sys.argv[1], sys.argv[2:]
    if modo == "banda":
        banda(args)
    elif modo == "enviador":
        os.execv(sys.executable, [sys.executable, os.path.join(AQUI, "enviador_vigila.py")] + args)
    elif modo == "vigia":
        os.execv(sys.executable, [sys.executable, os.path.join(AQUI, "vigia.py")] + args)
    elif modo == "sano":
        sys.exit(sano())
    else:
        if modo == "info":
            print("### vigila\n" + "\n".join("{} {}".format(f, os.path.getsize(os.path.join(AQUI, f))) for f in sorted(os.listdir(AQUI))
                                          if not f.startswith(".") and os.path.isfile(os.path.join(AQUI, f))))
            sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, os.path.join(OTA, "servicio_ota.py"), modo] + args)


if __name__ == "__main__":
    main()
