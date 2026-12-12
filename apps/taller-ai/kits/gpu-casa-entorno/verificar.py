"""Revisa los criterios de «listo» de la estación, uno por check. Solo lee: no escribe nada fuera de taller/.

    python3 verificar.py                     # todos
    python3 verificar.py receta revisar      # algunos

Corre en tu Mac, solo con Python (3.10 o más nuevo, sin paquetes). Prueba tu código con las muestras de mundo/muestras/ (fichas
de 6 laptops, 7 capturas del entorno, 3 de la Mac y 3 de calor) y revisa que receta/, entorno.json y calor.json salgan de lo
que tienes ahora en entrada/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "pipeline"))
from mundo.comun import (CABECERAS, CALOR, CALOR_CRUDO, ENTORNO, ENTORNO_CRUDO, FICHA, MAC_SSH, MUESTRAS, RECETA, SCRIPTS_PS1,  # noqa: E402
                         SCRIPTS_SH, SSHD_CONF, caso, leer_texto, sha256_de)

CASO = {"DRIVER_MIN": 580, "GPU_WSL_BUILD": 19044, "MIRRORED_BUILD": 22621, "RAM_WSL_MIN_GB": 6, "RAM_WINDOWS_GB": 3, "CARGA_MIN": 5,
        "MUESTREO_S": 5, "CAIDA_MAX_PCT": 10, "TEMP_OJO": 85}
POR_QUE = {
    "DRIVER_MIN": "la imagen de vLLM de IA Privada 8 trae CUDA 13, que pide la rama 580 del driver o más nueva",
    "GPU_WSL_BUILD": "la GPU en WSL2 pide Windows 11 o Windows 10 21H2 (build 19044) en adelante (guía de CUDA en WSL de NVIDIA)",
    "MIRRORED_BUILD": "mirrored existe desde Windows 11 22H2, el build 22621; Windows 10 también tuvo una «22H2» (19045), sin mirrored",
    "RAM_WSL_MIN_GB": "lo que el kit supone que necesitan Docker y vLLM dentro de WSL",
    "RAM_WINDOWS_GB": "lo que se le deja a Windows cuando hay que darle más RAM a WSL",
    "CARGA_MIN": "el calor de una laptop se ve después de minutos, no de segundos",
    "MUESTREO_S": "cada cuántos segundos anota carga.sh",
    "CAIDA_MAX_PCT": "el umbral de «frena» del kit (supuesto; la estación 7 lo afina)",
    "TEMP_OJO": "el umbral de «ojo» del kit (supuesto; la estación 7 lo cambia por el de nvidia-smi -q)",
}
WSL_LAB = "[general]\ninstanceIdleTimeout=-1\n\n[wsl2]\nnetworkingMode=mirrored\n"
# Para cada ficha de muestra: red, .wslconfig y los pasos de la receta.
RECETAS = {
    "laboratorio-rtx2060": ("mirrored", WSL_LAB, "driver wsl llave windows sshd ssh-config copiar docker revisar probar-ssh carga auditar"),
    "laboratorio-rtx2060-al-dia": ("mirrored", WSL_LAB, "wsl llave windows sshd ssh-config copiar docker revisar probar-ssh carga auditar"),
    "envy-rtx2060-maxq-win10": ("nat", "[general]\ninstanceIdleTimeout=-1\n", "driver wsl llave windows sshd reenvio ssh-config copiar docker revisar probar-ssh carga auditar"),
    "pavilion-gtx1660ti": ("mirrored", "[general]\ninstanceIdleTimeout=-1\n\n[wsl2]\nnetworkingMode=mirrored\nmemory=4GB\n",
                           "driver wsl llave windows sshd ssh-config copiar docker revisar probar-ssh carga auditar"),
    "victus15-rtx2050": ("mirrored", "[general]\ninstanceIdleTimeout=-1\n\n[wsl2]\nnetworkingMode=mirrored\nmemory=4GB\n",
                         "wsl llave windows sshd ssh-config copiar docker revisar probar-ssh carga auditar"),
}
# Para cada captura de muestra del entorno: con la receta de qué ficha, con qué captura de la Mac, y qué criterios quedan en falta / ojo.
REVISIONES = {
    "laboratorio-lista": ("laboratorio-rtx2060", "laboratorio-lista", set(), set()),
    "driver-linux": ("laboratorio-rtx2060", None, {"driver", "sin-driver-linux", "gpu-contenedor"}, set()),
    "sin-toolkit": ("laboratorio-rtx2060", None, {"toolkit", "gpu-contenedor"}, set()),
    "docker-desktop": ("laboratorio-rtx2060", None, set(), {"docker", "toolkit"}),
    "envy-nat": ("envy-rtx2060-maxq-win10", "envy-nat", set(), set()),
    "se-apaga": ("laboratorio-rtx2060", "se-apaga", {"wslconfig", "energia", "sigue-prendida"}, set()),
    "driver-viejo": ("laboratorio-rtx2060", None, {"driver"}, set()),
}
IDS = ["ubuntu", "wsl2", "systemd", "driver", "sin-driver-linux", "libcuda", "docker", "grupo-docker", "toolkit", "gpu-contenedor",
       "red", "wslconfig", "sshd", "llave", "firewall", "energia"]
IDS_MAC = ["ssh-mac", "tunel", "sigue-prendida"]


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
        exige(c.get(k) == CASO[k], f"caso.env: {k}={c.get(k)}, y el laboratorio usa {CASO[k]}: {POR_QUE[k]}")
    return c


def ficha(n: str) -> dict:
    return json.loads((MUESTRAS / "fichas" / f"{n}.json").read_text())


def receta_de(rc, n: str, c: dict) -> dict:
    p = MUESTRAS / "fichas" / f"{n}.json"
    return sin_hacer(rc.receta, ficha(n), c, sha256_de(p))


# ---------------------------------------------------------------- checks
def check_mundo() -> str:
    exige(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]}: el kit pide 3.10 o más nuevo")
    cuenta = {d: len(list((MUESTRAS / d).glob("*.*"))) for d in ("fichas", "entorno", "mac", "calor")}
    exige(cuenta == {"fichas": 6, "entorno": 7, "mac": 3, "calor": 3}, f"mundo/muestras/ cambió: {cuenta} (el kit trae 6, 7, 3 y 3)")
    caso_sano(*CASO)
    return "Python " + sys.version.split()[0] + " · 19 muestras · caso.env con las cifras del laboratorio"


def check_scripts() -> str:
    for p in SCRIPTS_SH:
        b = p.read_bytes()
        exige(b"\r" not in b, lambda: f"{p.relative_to(RAIZ)} tiene saltos de línea de Windows (CR LF, «\\r\\n»): bash lee el \\r como parte de "
                                      f"cada comando («$'\\r': command not found»). Quítalos: sed -i '' 's/\\r$//' {p.relative_to(RAIZ)} (en Linux: sed -i 's/\\r$//')")
        exige(b.startswith(b"#!/usr/bin/env bash\n"), f"{p.relative_to(RAIZ)} no empieza con «#!/usr/bin/env bash» y un salto de Linux")
    for p in SCRIPTS_PS1:
        b = p.read_bytes()
        exige(all(x < 128 for x in b), f"{p.relative_to(RAIZ)} tiene caracteres fuera de ASCII: Windows PowerShell 5.1 lee un .ps1 sin BOM como ANSI y los rompe")
    conf = {}
    for l in SSHD_CONF.read_text().splitlines():
        if l.strip() and not l.startswith("#"):
            k, v = l.split(None, 1)
            conf.setdefault(k.lower(), v.strip().lower())
    c = caso()
    exige(conf.get("port") == str(c["PUERTO_SSH"]), f"wsl/sshd-dojo.conf dice Port {conf.get('port')} y caso.env PUERTO_SSH={c['PUERTO_SSH']}: tienen que coincidir")
    exige(conf.get("passwordauthentication") == "no" and conf.get("kbdinteractiveauthentication") == "no",
          "wsl/sshd-dojo.conf deja entrar con contraseña: con el puerto abierto en la red, cualquiera puede probar contraseñas. Solo llave: "
          "PasswordAuthentication no y KbdInteractiveAuthentication no")
    exige(conf.get("pubkeyauthentication") == "yes" and conf.get("permitrootlogin") == "no", "wsl/sshd-dojo.conf: PubkeyAuthentication yes y PermitRootLogin no")
    return f"{len(SCRIPTS_SH)} scripts de bash con saltos de Linux · {len(SCRIPTS_PS1)} .ps1 en ASCII · sshd en el {c['PUERTO_SSH']}, solo llave"


def check_entrada() -> str:
    exige(FICHA.exists(), "falta entrada/equipo.json: copia ahí el equipo.json de la estación 1 (el kit trae la MUESTRA del laboratorio)")
    f = json.loads(FICHA.read_text())
    exige(f.get("esquema") == "gpu-casa/equipo v1", "entrada/equipo.json no es una ficha de la estación 1 (esquema gpu-casa/equipo v1)")
    dice = []
    for p, cab in ((ENTORNO_CRUDO, CABECERAS["entorno"]), (MAC_SSH, CABECERAS["mac"]), (CALOR_CRUDO, CABECERAS["calor"])):
        exige(p.exists(), f"falta entrada/{p.name}")
        try:
            t = leer_texto(p)
        except ValueError as e:
            raise Falla(str(e))
        exige(t.startswith(cab), f"entrada/{p.name} no empieza con «{cab}»: ¿es la salida del script?")
        exige("### fin" in t, f"entrada/{p.name} no tiene «### fin»: el script no terminó o se cortó al copiarlo")
        dice.append(f"{p.stem}: {'MUESTRA' if 'MUESTRA' in t.splitlines()[0] else 'tuya'}")
    return f"ficha: {'MUESTRA' if f['muestra'] else 'tuya'} ({f['gpu']['nombre']}) · " + " · ".join(dice)


def check_wslconfig() -> str:
    c = caso()
    rc = modulo("receta")
    for n, (red, wsl, _) in RECETAS.items():
        r = sin_hacer(rc.red, ficha(n), c)
        exige(r == red, lambda: f"{n} (build {ficha(n)['windows']['build']}): red {r}; es {red}. Se decide por el build, no por «22H2»")
        w = sin_hacer(rc.wslconfig, ficha(n), c)
        exige(w == wsl, lambda: f"{n}: tu .wslconfig es\n{w}\nse esperaba\n{wsl}(instanceIdleTimeout=-1 en [general]: con el de omisión, 15 s, WSL apaga "
                                f"Ubuntu cuando nadie lo usa, y un sshd no cuenta; memory solo si la mitad de la RAM no llega a {c['RAM_WSL_MIN_GB']} GB)")
    try:
        sin_hacer(rc.red, ficha("envy-win10-1909"), c)
        raise Falla("envy-win10-1909 (build 18363): red() tiene que lanzar ValueError: sin el build 19044 no hay GPU en WSL")
    except ValueError as e:
        exige("GPU_WSL_BUILD" in str(e), f"el ValueError de Windows 10 1909 tiene que decir «GPU_WSL_BUILD»: «{e}»")
    return "mirrored por build ≥ 22621, NAT en Windows 10 · instanceIdleTimeout=-1 · memory solo con poca RAM · 1909 rechazado"


def check_receta() -> str:
    c = caso()
    rc = modulo("receta")
    for n, (_, _, ids) in RECETAS.items():
        r = receta_de(rc, n, c)
        got = " ".join(p["id"] for p in r["pasos"])
        exige(got == ids, lambda: f"{n}: pasos «{got}»; se esperaba «{ids}»")
        for p in r["pasos"]:
            exige(p["donde"] in rc.DONDE and "{" not in p["comandos"].replace("${", "") and p["por_que"].strip(), f"{n}, paso {p['id']}: donde, comandos llenos y por_que")
        w = next(p for p in r["pasos"] if p["id"] == "windows")["comandos"]
        exige(f"-Puerto {CASO_PUERTO}" in w, lambda: f"{n}: el paso windows abre «{w.split('-Puerto')[1].split()[0]}» y el sshd de WSL va en el {CASO_PUERTO}: "
                                                    "el 22 es el de Windows (su propio servidor OpenSSH); si los dos lo quieren, el que llegue primero se lo queda")
        exige(r["huella_equipo"] == sha256_de(MUESTRAS / "fichas" / f"{n}.json") and r["muestra"] is True, f"{n}: huella_equipo y muestra")
    exige((RECETA / "receta.json").exists() and (RECETA / "RECETA.md").exists() and (RECETA / "wslconfig").exists(),
          "falta receta/: python3 pipeline/receta.py (con tu entrada/equipo.json)")
    hecha = json.loads((RECETA / "receta.json").read_text())
    exige(hecha["huella_equipo"] == sha256_de(FICHA), "receta/ no es de tu entrada/equipo.json (otra huella): python3 pipeline/receta.py")
    hoy = sin_hacer(rc.receta, json.loads(FICHA.read_text()), c, sha256_de(FICHA))
    exige(hoy == hecha, "receta/receta.json no es lo que da tu receta.py hoy (¿cambió caso.env o tu código?): python3 pipeline/receta.py")
    exige((RECETA / "wslconfig").read_text() == hecha["wslconfig"], "receta/wslconfig no es el de receta.json: python3 pipeline/receta.py")
    return f"5 laptops de muestra con sus pasos · la tuya: {len(hecha['pasos'])} pasos, red {hecha['red']}"


CASO_PUERTO = 2222


def check_revisar() -> str:
    c = caso()
    rc, rv = modulo("receta"), modulo("revisar")
    s = sin_hacer(rv.secciones, "# cabecera\n\n### uno\na\n\nb\n### dos\n### fin\nno")
    exige(s == {"cabecera": ["# cabecera"], "uno": ["a", "b"], "dos": []}, f"secciones(): {s}")
    for n, (fn, mac, faltan, ojos) in REVISIONES.items():
        ent = sin_hacer(rv.secciones, leer_texto(MUESTRAS / "entorno" / f"{n}.txt"))
        m = sin_hacer(rv.secciones, leer_texto(MUESTRAS / "mac" / f"{mac}.txt")) if mac else None
        cs = sin_hacer(rv.criterios, ent, m, receta_de(rc, fn, c), c)
        ids = [x["id"] for x in cs]
        exige(ids == IDS + (IDS_MAC if mac else []), lambda: f"{n}: criterios {ids}; van {IDS + (IDS_MAC if mac else [])}")
        f = {x["id"] for x in cs if x["estado"] == "falta"}
        o = {x["id"] for x in cs if x["estado"] == "ojo"}
        exige(f == faltan, lambda: f"{n}: en falta {sorted(f)}; se esperaba {sorted(faltan)}")
        exige(o == ojos, lambda: f"{n}: en ojo {sorted(o)}; se esperaba {sorted(ojos)}")
        exige(all(x["texto"].strip() for x in cs if x["estado"] != "ok"), f"{n}: cada criterio que no está ok dice qué hacer (texto)")
    return "7 capturas de muestra: lista, driver de Linux dentro, sin Toolkit, Docker Desktop, Windows 10 con reenvío, se apaga, driver viejo"


def check_calor() -> str:
    c = caso()
    cl, rv = modulo("calor"), modulo("revisar")
    t = sin_hacer(cl.tabla, ["timestamp, temperature.gpu, power.draw [W], utilization.gpu [%], pstate, clocks_event_reasons.sw_thermal_slowdown",
                             "2026/12/12 18:51:02.123, 71, 80.12 W, [N/A], P0, Active", "Unable to determine the device handle"])
    exige(len(t) == 1 and t[0]["temperature.gpu"] == 71.0 and t[0]["power.draw"] == 80.12 and t[0]["utilization.gpu"] is None
          and t[0]["pstate"] == "P0" and t[0]["clocks_event_reasons.sw_thermal_slowdown"] is True and t[0]["timestamp"].second == 2,
          f"tabla(): la llave sin unidad, «80.12 W» → 80.12, [N/A] → None, Active → True, y la línea de error fuera: {t}")
    sec = lambda n: sin_hacer(rv.secciones, leer_texto(MUESTRAS / "calor" / f"{n}.txt"))  # noqa: E731
    r = sin_hacer(cl.resumen, sec("laboratorio-estable"), c)
    exige(r["veredicto"] == "estable" and r["caida_pct"] == 2.1 and r["temp"]["max"] == 79.0 and r["frenos"] == ["sw_power_cap"]
          and r["sin_dato_wsl"] == ["utilization.gpu"] and r["temp_ojo"] is False,
          f"laboratorio-estable: veredicto {r['veredicto']}, caída {r['caida_pct']} %, máx {r['temp']['max']}, frenos {r['frenos']}, sin dato en WSL {r['sin_dato_wsl']}; "
          "se esperaba estable, 2.1 %, 79, ['sw_power_cap'] y ['utilization.gpu']")
    f = sin_hacer(cl.resumen, sec("frena"), c)
    exige(f["veredicto"] == "frena" and f["caida_pct"] == 20.7 and "sw_thermal_slowdown" in f["frenos"] and f["temp_ojo"] is True,
          f"frena: veredicto {f['veredicto']}, caída {f['caida_pct']} %, frenos {f['frenos']}; se esperaba frena, 20.7 % y sw_thermal_slowdown")
    try:
        sin_hacer(cl.resumen, sec("corta"), c)
        raise Falla("corta (1 min de carga): resumen() tiene que lanzar ValueError con «CARGA_MIN»")
    except ValueError as e:
        exige("CARGA_MIN" in str(e), f"corta: el ValueError tiene que decir «CARGA_MIN»: «{e}»")
    try:
        sin_hacer(cl.resumen, sec("laboratorio-estable"), {**c, "FUENTE_CALOR": "wsl"})
        raise Falla("con FUENTE_CALOR=wsl, resumen() tiene que lanzar ValueError con «utilization»: dentro de WSL nvidia-smi no la da")
    except ValueError as e:
        exige("utilization" in str(e), f"con la tabla de WSL, el ValueError tiene que decir «utilization»: «{e}»")
    return f"estable (cae {r['caida_pct']} %, máx {r['temp']['max']} °C) · frena (cae {f['caida_pct']} %, freno térmico) · 1 min, rechazada · la tabla de WSL, sin utilization"


def check_listo() -> str:
    c = caso()
    rv, cl = modulo("revisar"), modulo("calor")
    exige(ENTORNO.exists(), "falta entorno.json: python3 pipeline/revisar.py")
    e = json.loads(ENTORNO.read_text())
    rj = RECETA / "receta.json"
    hoy = {"entorno": sha256_de(ENTORNO_CRUDO), "mac": sha256_de(MAC_SSH), "receta": sha256_de(rj) if rj.exists() else None}
    for k, v in hoy.items():
        exige(e["huellas"].get(k) == v, lambda: f"entorno.json no es de lo que hay hoy: la huella de «{k}» cambió ({str(e['huellas'].get(k))[:12]}… → {str(v)[:12]}…). "
                                                "¿Cuál captura es la buena? Las viejas están en entrada/anteriores/. Con la buena en su lugar: python3 pipeline/revisar.py")
    nuevo = sin_hacer(rv.revisar, leer_texto(ENTORNO_CRUDO), leer_texto(MAC_SSH), json.loads(rj.read_text()), c, hoy)
    exige(nuevo["criterios"] == e["criterios"], "entorno.json no es lo que da revisar.py hoy: python3 pipeline/revisar.py")
    exige(CALOR.exists(), "falta calor.json: python3 pipeline/calor.py")
    k = json.loads(CALOR.read_text())
    exige(k["huella"] == sha256_de(CALOR_CRUDO), "calor.json no es de entrada/calor-crudo.txt (otra huella): python3 pipeline/calor.py")
    r = sin_hacer(cl.resumen, rv.secciones(leer_texto(CALOR_CRUDO)), c)
    exige({x: k[x] for x in r} == r, "calor.json no es lo que da calor.py hoy (¿cambió caso.env?): python3 pipeline/calor.py")
    de = "con MUESTRAS" if e["muestra"] or k["muestra"] else "tu laptop"
    estado = "lista para IA Privada 7 y 8" if e["lista"] else f"falta: {', '.join(e['faltan'])}"
    return f"{de}: {estado} · calor {k['veredicto']} (máx {k['temp']['max']} °C, cae {k['caida_pct']} %)"


CHECKS = {"mundo": check_mundo, "scripts": check_scripts, "entrada": check_entrada, "wslconfig": check_wslconfig, "receta": check_receta,
          "revisar": check_revisar, "calor": check_calor, "listo": check_listo}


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
