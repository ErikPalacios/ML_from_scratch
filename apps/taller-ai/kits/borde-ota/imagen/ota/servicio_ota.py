#!/usr/bin/env python3
"""El punto de entrada de la imagen dojo/banda-ota (estación 7 de «IA en el borde»): el supervisor de la banda. Python 3.6.

    servicio_ota.py banda [opciones de banda.py]   # el supervisor (lo de abajo)
    servicio_ota.py sano                            # el HEALTHCHECK: 0 si la banda corre, late y su engine es el de la ranura
    servicio_ota.py enviador | info | revisar | linea | resumen   # los de la estación 6, tal cual (/opt/dojo/offline/servicio.py)

El supervisor NO se vuelve banda.py (exec): la corre como HIJO (sombra.py, que es banda.py con o sin un segundo engine) y se
queda mirando. Antes de arrancarla:
  1. ranuras.py reparar: termina o deshace lo que un corte haya dejado a medias en /modelos/ranuras/.
  2. fase «construir» (la pidió jetson/construir.sh): construye y verifica el engine de la ranura nueva AHORA, con la banda
     parada (la ventana), y vuelve a «normal». Si se va la luz a la mitad, al volver Docker levanta el contenedor, la fase
     sigue en «construir» y lo intenta otra vez (hasta 3; luego la ranura queda «fallida» y la banda arranca igual).
  3. fase «vigilancia» (recién promovida): suma 1 a «intentos» ANTES de arrancar (el contador de arranques de los
     dispositivos A/B: U-Boot, Android, Mender, RAUC). Si ya pasó intentos_max sin llegar a «sana», regresa SOLO a la anterior.
  4. el engine de la ranura activa contra su sha256.
Mientras corre, cada VIGILAR_CADA_S: si estado.json cambió lo que corre (otra ranura activa, una sombra que empieza o termina,
una ventana pedida), para al hijo (SIGINT) y sale con 9; Docker lo vuelve a levantar (--restart unless-stopped lo levanta salga
como salga, con 0 también; el código sirve para leerlo en docker inspect y docker logs). Si la banda no llega a «sana» (corre,
late y ya decidió SANA_PRODUCTOS productos) en ARRANQUE_MAX_S, la mata y sale con 17: el HEALTHCHECK de Docker solo pone una
etiqueta (unhealthy), no reinicia nada, así que este reloj es el que cuenta. «Sana» pone intentos en 0. En vigilancia,
criterio.evaluar_vigilancia decide seguir, confirmar (fase normal) o regresar.
El que cuenta los arranques (este archivo) viene en la IMAGEN; el paquete solo trae el modelo: un modelo roto no puede romper
al que lo regresa.
"""
import json
import os
import signal
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
OFFLINE = os.environ.get("DOJO_OFFLINE", "/opt/dojo/offline")
VIVO = os.environ.get("DOJO_BANDA_VIVO", "/dev/shm/dojo-banda.json")
OTA_VIVO = os.environ.get("DOJO_OTA_VIVO", "/dev/shm/dojo-ota.json")
SANO_MAX_S = 90
CODIGO_NO_SANA = 17
DELEGADOS = ("enviador", "info", "revisar", "linea", "resumen")
sys.path.insert(0, AQUI)
import ranuras  # noqa: E402


def decir(texto):
    print(texto)
    sys.stdout.flush()


def b6():
    sys.path.insert(0, OFFLINE)
    import servicio
    return servicio


def leer_vivo(ruta):
    try:
        with open(ruta) as f:
            d = json.load(f)
        d["_edad"] = time.time() - os.path.getmtime(ruta)
        return d
    except (OSError, ValueError):
        return {}


def firma(e):
    """Lo que, si cambia, obliga a reiniciar la banda: qué ranura corre (y su engine), si hay sombra y de cuál, si hay ventana."""
    if not e:
        return None
    r = ranuras.leer_ranura(e.get("activa")) or {}
    return (e.get("activa"), r.get("engine_sha256"), e.get("candidata") if e.get("fase") == "sombra" else None, e.get("fase") == "construir")


def criterio_activo(e):
    return ranuras.criterio_de(e["activa"])[1] or {}


def preparar_arranque():
    """Lo de antes de arrancar (pasos 1, 3 y 4 del docstring), con el candado. Devuelve (estado o None, lo que se hizo)."""
    hecho = []
    with ranuras.Candado():
        hecho += ranuras.reparar()
        e = ranuras.leer_estado()
        if not e:
            return None, hecho + ["sin estado.json: la banda de la estación 6 tal cual (falta adoptar)"]
        if e.get("fase") == "vigilancia":
            tope = int(criterio_activo(e).get("intentos_max", 3))
            previos = int(e.get("intentos") or 0)            # arranques con el modelo nuevo que no llegaron a sana
            if previos >= tope:
                n = ranuras.regresar(e, "{} arranques seguidos sin llegar a sana".format(previos), "supervisor")
                if n:
                    e = n
                    hecho.append("REGRESA SOLA a la ranura {}: {} arranques sin llegar a sana".format(e["activa"], previos))
            else:
                e["intentos"] = previos + 1
                e["sana"] = False
                ranuras.anotar(e, "arranque", version=(e.get("vigilancia") or {}).get("version"), intento=e["intentos"], tope=tope)
                ranuras.guardar_estado(e)
                hecho.append("vigilancia: arranque {} de {} con el modelo nuevo".format(e["intentos"], tope))
        if not ranuras.engine_cuadra(e["activa"]):
            if e.get("fase") == "vigilancia" and e.get("anterior"):
                n = ranuras.regresar(e, "el engine de la ranura activa no cuadra con su sha256", "supervisor")
                if n:
                    e = n
                    hecho.append("REGRESA SOLA a la ranura {}: el engine nuevo no cuadra".format(e["activa"]))
            else:
                hecho.append("! el engine de la ranura activa no cuadra con su sha256 (y no hay a dónde regresar)")
    return e, hecho


def esperar_argus(args):
    fuente = b6().valor(args, "--fuente", os.environ.get("DOJO_FUENTE", "camara"))
    if fuente != "camara":
        return
    s6 = b6()
    espera = float(os.environ.get("DOJO_ARGUS_ESPERA_S") or s6.buffer_caso().get("ARGUS_ESPERA_S", 60))
    t0 = time.time()
    while not s6.es_socket(s6.ARGUS) and time.time() - t0 < espera:
        time.sleep(1)
    if not s6.es_socket(s6.ARGUS):
        decir("### alto\ncodigo 8\nmotivo {} no es un socket después de {:.0f} s (¿nvargus-daemon? ¿-v /tmp:/tmp?)".format(s6.ARGUS, espera))
        sys.exit(8)
    decir("argus_socket listo en {:.0f} s".format(time.time() - t0))


def comando(e, args):
    """El hijo: sin estado, la banda de la estación 6 (su servicio.py: arranque.py + banda.py); con estado, sombra.py con el
    engine de la ranura activa (y el de la candidata, si hay sombra)."""
    py = sys.executable
    if not e:
        return [py, os.path.join(OFFLINE, "servicio.py"), "banda"] + list(args)
    r = ranuras.leer_ranura(e["activa"]) or {}
    cmd = [py, os.path.join(AQUI, "sombra.py")] + list(args) + [
        "--engine", r.get("engine_ruta") or "", "--decision", (r.get("engine_ruta") or "x.engine")[:-len(".engine")] + ".json",
        "--labels", os.path.join(ranuras.ranura_dir(e["activa"]), "labels.json")]
    if e.get("fase") == "sombra" and e.get("candidata"):
        rc = ranuras.leer_ranura(e["candidata"]) or {}
        cmd += ["--candidato", rc.get("engine_ruta") or "", "--sombra-csv", e["sombra"]["csv"],
                "--sombra-ms-csv", e["sombra"].get("ms_csv") or e["sombra"]["csv"][:-4] + "-ms.csv"]
    return cmd


def marcar_sana(vivo):
    with ranuras.Candado():
        e = ranuras.leer_estado()
        if not e:
            return
        e["sana"] = True
        antes = e.get("intentos", 0)
        e["intentos"] = 0
        ranuras.anotar(e, "sana", version=(ranuras.leer_ranura(e["activa"]) or {}).get("version"), productos=vivo.get("productos"),
                       intentos_antes=antes)
        ranuras.guardar_estado(e)


def vigilar(vivo, ota):
    """En vigilancia: criterio.evaluar_vigilancia con lo que lleva la banda. Devuelve la decisión."""
    e = ranuras.leer_estado() or {}
    if e.get("fase") != "vigilancia":
        return None
    criterio = ranuras.importar_criterio()
    cuentas = {"productos": int(vivo.get("productos") or 0), "dudoso": int(vivo.get("dudoso") or 0), "fps": ota.get("fps")}
    try:
        d = criterio.evaluar_vigilancia(cuentas, e.get("base") or {}, criterio_activo(e))
    except NotImplementedError:
        return None
    if d["decision"] == "seguir":
        return d
    with ranuras.Candado():
        e = ranuras.leer_estado()
        if e.get("fase") != "vigilancia":
            return d
        if d["decision"] == "confirmar":
            ranuras.anotar(e, "confirmar", version=(e.get("vigilancia") or {}).get("version"), razones=d.get("razones"), metricas=d.get("metricas"))
            e.update({"fase": "normal", "vigilancia": None})
            ranuras.guardar_estado(e)
        else:
            ranuras.regresar(e, "vigilancia: " + "; ".join(d.get("razones", [])), "supervisor")
    decir("### vigilancia\ndecision {}\n{}".format(d["decision"], "\n".join("razon " + r for r in d.get("razones", []))))
    return d


def banda(args):
    t_arranque = time.time()
    e, hecho = preparar_arranque()
    decir("### supervisor\n" + "\n".join(hecho or ["nada que reparar"]))
    if e and e.get("fase") == "construir":
        ranuras.en_ventana(e)                          # la banda está parada mientras: esto ES la ventana
        e, hecho = preparar_arranque()
        t_arranque = time.time()
    if e:
        r = ranuras.leer_ranura(e["activa"]) or {}
        decir("activa {} {} · fase {} · intentos {}{}".format(e["activa"], r.get("version"), e.get("fase"), e.get("intentos"),
                                                             " · sombra de {}".format(e.get("candidata")) if e.get("fase") == "sombra" else ""))
        esperar_argus(args)
    for p in (VIVO, OTA_VIVO):
        try:
            os.remove(p)
        except OSError:
            pass
    cmd = comando(e, args)
    decir("hijo {}".format(" ".join(os.path.basename(c) if c.endswith(".py") else c for c in cmd[1:3])))
    hijo = subprocess.Popen(cmd)
    parar = {"senal": None}

    def al_parar(signum, _frame):                      # docker stop: SIGINT (STOPSIGNAL de la estación 5) → al hijo, y salir
        parar["senal"] = signum
        try:
            hijo.send_signal(signal.SIGINT)
        except OSError:
            pass
    signal.signal(signal.SIGINT, al_parar)
    signal.signal(signal.SIGTERM, al_parar)
    f0 = firma(e)
    cada = ranuras.num("VIGILAR_CADA_S", 10)
    tope = ranuras.num("ARRANQUE_MAX_S", 180)
    sana_min = int(ranuras.num("SANA_PRODUCTOS", 5))
    sana = False
    proxima = time.time()
    while True:
        rc = hijo.poll()
        if rc is not None:
            decir("### supervisor\nla banda salió con {}{}".format(rc, "" if sana else " antes de llegar a sana"))
            sys.exit(rc)
        if parar["senal"] is not None:
            terminar(hijo, 8)
            sys.exit(0)
        if time.time() >= proxima:
            proxima = time.time() + cada
            e2 = ranuras.leer_estado()
            if firma(e2) != f0:
                decir("### supervisor\nestado.json cambió lo que corre: paro la banda y salgo con 9 (Docker la levanta con lo nuevo)")
                terminar(hijo, 8)
                sys.exit(ranuras.CODIGOS["cambio"])
            vivo = leer_vivo(VIVO)
            if not sana:
                if e and vivo.get("_edad", 1e9) < SANO_MAX_S and int(vivo.get("productos") or 0) >= sana_min:
                    sana = True
                    marcar_sana(vivo)
                    decir("### supervisor\nsana en {:.1f} s ({} productos)".format(time.time() - t_arranque, vivo.get("productos")))
                elif not e and vivo.get("_edad", 1e9) < SANO_MAX_S:
                    sana = True
                elif time.time() - t_arranque > tope:
                    decir("### alto\ncodigo {}\nmotivo la banda no llegó a sana en {:.0f} s (ARRANQUE_MAX_S)\n"
                          "significa el HEALTHCHECK no reinicia nada: este reloj sí; salgo ≠ 0 y Docker me levanta (cuenta como intento)".format(CODIGO_NO_SANA, tope))
                    terminar(hijo, 8)
                    sys.exit(CODIGO_NO_SANA)
            elif e:
                vigilar(vivo, leer_vivo(OTA_VIVO))
        time.sleep(min(0.5, cada))


def terminar(hijo, espera):
    """SIGINT al hijo (banda.py termina el producto y cierra la base) y, si no sale en `espera` s, SIGKILL (docker stop da 10)."""
    if hijo.poll() is None:
        try:
            hijo.send_signal(signal.SIGINT)
        except OSError:
            pass
        t0 = time.time()
        while hijo.poll() is None and time.time() - t0 < espera:
            time.sleep(0.1)
        if hijo.poll() is None:
            hijo.kill()
            hijo.wait()


def sano():
    """0 si la banda (banda.py o sombra.py) corre, latió hace menos de 90 s y el engine que usa es el de su ranura (tamaño y
    fecha contra ranura.json; el sha256 completo se revisa al arrancar y antes de cambiar). En el enviador: el de la estación 6."""
    s6 = b6()
    ps = s6.procesos().values()
    if any("enviador.py" in c and "servicio" not in c for c in ps):
        return s6.sano()
    e = ranuras.leer_estado()
    if e and e.get("fase") == "construir":
        print("ventana: construyendo el engine de la ranura {} (la banda está parada a propósito)".format((e.get("construir") or {}).get("ranura")))
        return 1
    if not any(("banda.py" in c or "sombra.py" in c) and "servicio" not in c for c in ps):
        print("la banda no corre (el supervisor está arrancando, o se cayó)")
        return 1
    v = leer_vivo(VIVO)
    if v.get("_edad", 1e9) >= SANO_MAX_S:
        print("la banda corre pero no late hace {:.0f} s".format(v.get("_edad", -1)))
        return 1
    if e:
        r = ranuras.leer_ranura(e["activa"]) or {}
        ruta = r.get("engine_ruta") or ""
        try:
            st = os.stat(ruta)
        except OSError:
            print("no existe el engine de la ranura activa: {}".format(ruta))
            return 1
        if st.st_size != r.get("engine_bytes") or abs(st.st_mtime - float(r.get("engine_mtime") or 0)) > 1:
            print("el engine de la ranura {} cambió (tamaño o fecha) desde que se verificó".format(e["activa"]))
            return 1
    print("banda late: hace {:.0f} s · {} productos{}".format(v.get("_edad", 0), v.get("productos"),
                                                         " · ranura {} ({})".format(e["activa"], e.get("fase")) if e else ""))
    return 0


def main():
    ranuras.salida_utf8()
    if len(sys.argv) < 2 or sys.argv[1] not in ("banda", "sano") + DELEGADOS:
        print(__doc__)
        sys.exit(2)
    modo, args = sys.argv[1], sys.argv[2:]
    if modo == "banda":
        banda(args)
    elif modo == "sano":
        sys.exit(sano())
    else:
        if modo == "info":
            print("### ota\n" + "\n".join("{} {}".format(f, os.path.getsize(os.path.join(AQUI, f))) for f in sorted(os.listdir(AQUI))
                                       if not f.startswith(".") and os.path.isfile(os.path.join(AQUI, f))))
            sys.stdout.flush()
        os.execv(sys.executable, [sys.executable, os.path.join(OFFLINE, "servicio.py"), modo] + args)


if __name__ == "__main__":
    main()
