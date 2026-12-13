"""La auditoría: ¿la Jetson quedó como la pide la estación 2? De jetson.json, carga.json y la prueba de la Mac a
revision.json y revision.md, criterio por criterio.

    python3 pipeline/revisar.py                       # → revision.json y revision.md
    python3 pipeline/revisar.py --muestra jetbot-jp45  # una ficha hecha con una captura de muestra, solo en pantalla

Contrato (lo que escribes tú, paso 8):
- Cada criterio es una función c_<id>(f, k, m, c) → {"id", "estado": "ok" | "falta" | "ojo", "dato": lo que se leyó,
  "texto": qué hacer (vacío si está ok)}. f = jetson.json, k = carga.json (o None), m = las secciones de mac-ssh.txt (o
  None), c = caso.env.
- Escribes: c_jetpack, c_fabrica, c_sshd, c_escritorio y c_solo_llave. Los demás vienen hechos: léelos como ejemplo.
- criterios(f, k, m, c) → la lista, en el orden de IDS (y los de IDS_MAC solo si hay m).
- revisar(f, k, m, c, huellas) → el dict de revision.json: {"esquema", "muestra", "huellas", "criterios", "lista": True si
  ninguno está en falta, "faltan": [ids en falta]}.
Ya hechas: markdown() y main().
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (A_MANO, CARGA, JETSON, MAC_SSH, MUESTRAS, REVISION, catalogo, caso, escribir_json,  # noqa: E402
                         escribir_texto, leer_texto, sha256_de)
from pipeline.ficha import ficha, secciones  # noqa: E402

IDS = ["tarjeta", "jetpack", "fuente", "usuario", "fabrica", "sshd", "escritorio", "memoria", "disco", "energia", "swap", "calor"]
IDS_MAC = ["ssh-mac", "solo-llave", "root"]
FABRICA = ("jetbot", "nvidia")


def crit(id_: str, estado: str, dato: str, texto: str = "") -> dict:
    return {"id": id_, "estado": estado, "dato": dato, "texto": texto if estado != "ok" else ""}


# ---------------------------------------------------------------- lo tuyo
def c_jetpack(f, k, m, c):
    s = f["software"]
    dato = f"L4T R{s['l4t']} = JetPack {s['jetpack'] or '¿?'}, TensorRT {s['tensorrt'] or '¿?'}"
    if s["grabar"]:
        return crit("jetpack", "falta", dato, f"La rama pide L4T R{c['L4T_MIN']} o más (JetPack 4.6.x, TensorRT 8.2: el que entiende "
                                              "el opset 13 de la estación 2). Graba JetPack 4.6.x en la microSD (paso 3).")
    if s["jetpack"] is None:
        return crit("jetpack", "ojo", dato, "Esa L4T no está en mundo/catalogo.json: revisa su JetPack en el archivo de NVIDIA.")
    return crit("jetpack", "ok", dato)


def c_fabrica(f, k, m, c):
    malos = [u["usuario"] for u in f["usuarios"] if u["contrasena"] in ("de-fabrica", "sin-contrasena")]
    dato = ", ".join(f"{u['usuario']}: {u['contrasena']}" for u in f["usuarios"] if u["usuario"] in FABRICA or u["usuario"] in malos) or "sin usuarios de fábrica"
    if malos:
        return crit("fabrica", "falta", dato, f"{', '.join(malos)} entra con una contraseña que sabe cualquiera (o sin ninguna). "
                                              f"En la Jetson: sudo passwd -l {' '.join(malos)} (bloquea la contraseña; no borra al usuario).")
    return crit("fabrica", "ok", dato)


def c_sshd(f, k, m, c):
    s = f["sshd"]
    dato = (f"password {s.get('passwordauthentication')}, challenge {s.get('challengeresponseauthentication')}, "
            f"pubkey {s.get('pubkeyauthentication')}, root {s.get('permitrootlogin')}, bloque dojo: {s.get('dojo-conf')}")
    if s.get("passwordauthentication") != "no" or s.get("challengeresponseauthentication") != "no":
        porque = (" Hay un 10-dojo.conf en /etc/ssh/sshd_config.d/, pero OpenSSH 7.6 no tiene Include en sshd_config (llegó en"
                  " la 8.2): ese archivo se ignora. El bloque va hasta arriba de /etc/ssh/sshd_config."
                  if s.get("dojo-conf") == "en-conf-d" else "")
        return crit("sshd", "falta", dato, "El sshd todavía acepta contraseñas." + porque + " Corre jetson/usuario.sh (paso 5).")
    if s.get("pubkeyauthentication") != "yes" or s.get("permitrootlogin") != "no":
        return crit("sshd", "falta", dato, "PubkeyAuthentication yes y PermitRootLogin no (jetson/sshd-dojo.conf).")
    return crit("sshd", "ok", dato)


def c_escritorio(f, k, m, c):
    a = f["arranque"]
    dato = f"{a['default']}, escritorio {'prendido' if a['escritorio_activo'] else 'apagado'}"
    if a["default"] != "multi-user.target" or a["escritorio_activo"]:
        return crit("escritorio", "falta", dato, "El escritorio se come memoria que la estación 2 necesita para el engine: "
                                                 "sudo systemctl set-default multi-user.target y sudo reboot (paso 6).")
    return crit("escritorio", "ok", dato)


def c_solo_llave(f, k, m, c):
    t = " ".join(m.get("sin-llave", []))
    if "(publickey)" in t:
        return crit("solo-llave", "ok", "Permission denied (publickey)")
    if "password" in t or "keyboard-interactive" in t:
        return crit("solo-llave", "falta", t.strip()[-80:], "Sin llave, el sshd todavía ofrece contraseña: cualquiera en tu red "
                                                            "puede probar contraseñas. Paso 5: jetson/usuario.sh.")
    return crit("solo-llave", "ojo", t.strip()[-80:] or "(vacío)", "No se pudo preguntar: ¿la Jetson está prendida y en la red?")


# ---------------------------------------------------------------- ya hechos
def c_tarjeta(f, k, m, c):
    e, mem = f["equipo"], f["memoria"]
    dato = f"{e['modelo']}, tarjeta {e['tarjeta']}, {mem['total_mb']:,} MiB"
    if "Nano" not in e["modelo"] or mem["total_mb"] < c["MEM_TOTAL_MIN_MB"]:
        return crit("tarjeta", "falta", dato, "Esta rama es para la Jetson Nano de 4 GB. La de 2 GB tiene la mitad de memoria; una "
                                              "Orin es otra máquina (cada estación dice qué cambia en ella).")
    if e["tarjeta"] not in ("A02", "B01"):
        return crit("tarjeta", "ojo", dato, "Anota en entrada/a-mano.json si la tarjeta es A02 (un conector de cámara) o B01 (dos).")
    return crit("tarjeta", "ok", dato)


def c_fuente(f, k, m, c):
    e = f["equipo"]
    dato = f"{e['fuente']}{', jumper J48' if e['jumper_j48'] else ''}" + (f" · carga: {k['veredicto']}, mínimo {k['voltaje_min_mv']} mV" if k else "")
    if k and k["veredicto"] == "la fuente se queda corta":
        return crit("fuente", "falta", dato, f"Bajo carga el voltaje bajó de {c['VOLTAJE_MIN_MV']} mV o el kernel avisó de "
                                             "sobrecorriente: usa la fuente de barril de 5 V 4 A con el jumper J48.")
    if e["fuente"] == "micro-usb":
        return crit("fuente", "ojo", dato, "El micro-USB da 5 V 2 A (10 W): justo lo del modo MAXN, sin margen para la cámara. Para "
                                           "las corridas largas, el barril de 5 V 4 A con el J48.")
    if e["fuente"] == "barril" and not e["jumper_j48"]:
        return crit("fuente", "falta", dato, "Con el barril, el jumper J48 tiene que estar puesto: sin él la Jetson se alimenta del micro-USB.")
    if not k:
        return crit("fuente", "ojo", dato, "Falta la carga de 5 minutos (paso 7): es la que dice si la fuente aguanta.")
    return crit("fuente", "ok", dato)


def c_usuario(f, k, m, c):
    buenos = [u for u in f["usuarios"] if u["usuario"] not in FABRICA and u["contrasena"] == "propia" and u["sudo"] and u["llaves"]]
    dato = ", ".join(f"{u['usuario']} ({u['llaves']} llave(s){', sudo' if u['sudo'] else ''})" for u in f["usuarios"])
    if not buenos:
        return crit("usuario", "falta", dato, "Hace falta tu usuario: con sudo, su propia contraseña y tu llave de la Mac (paso 5).")
    return crit("usuario", "ok", dato)


def c_memoria(f, k, m, c):
    d = f["memoria"]["disponible_mb"]
    dato = f"{d:,} MiB disponibles de {f['memoria']['total_mb']:,}"
    if d < c["MEM_DISPONIBLE_MIN_MB"]:
        return crit("memoria", "falta", dato, f"Quedan menos de {c['MEM_DISPONIBLE_MIN_MB']:,} MiB: ¿el escritorio sigue prendido? "
                                              "¿Algo del JetBot corre al arrancar? (systemctl list-units --type=service --state=running)")
    return crit("memoria", "ok", dato)


def c_disco(f, k, m, c):
    d = f["disco"]
    dato = f"{d['libre_gb']} GB libres de {d['total_gb']} GB"
    if d["libre_gb"] < c["DISCO_LIBRE_MIN_GB"]:
        return crit("disco", "falta", dato, f"Las estaciones que siguen bajan imágenes de varios GB: deja {c['DISCO_LIBRE_MIN_GB']} GB "
                                            "libres o más (una microSD más grande, o sudo apt clean).")
    return crit("disco", "ok", dato)


def c_energia(f, k, m, c):
    e = f["energia"]
    dato = f"nvpmodel {e['modo']} ({e['modo_id']})"
    if e["modo_id"] != c["MODO_ENERGIA"]:
        return crit("energia", "ojo", dato, f"La rama mide en el modo {c['MODO_ENERGIA']} (MAXN, 10 W): sudo nvpmodel -m 0. "
                                            "La estación 4 compara los dos modos.")
    return crit("energia", "ok", dato)


def c_swap(f, k, m, c):
    mm = f["memoria"]
    dato = f"{mm['swap_mb']:,} MiB{' en zram' if mm['zram'] else ''}"
    if not mm["zram"]:
        return crit("swap", "ojo", dato, "JetPack trae swap comprimido en la RAM (zram). Sin él, la estación 4 lo nota.")
    return crit("swap", "ok", dato)


def c_calor(f, k, m, c):
    if not k:
        return crit("calor", "ojo", "sin la carga", "Falta la carga de 5 minutos (paso 7).")
    dato = f"{k['temp_max']} °C de máximo"
    if k["temp_max"] >= c["TEMP_OJO"]:
        return crit("calor", "ojo", dato, f"Pasó de {c['TEMP_OJO']} °C solo con la CPU: revisa el ventilador y el disipador "
                                          f"antes de la estación 2 (el máximo de operación de la Nano es {c['TEMP_FRENO_C']} °C).")
    return crit("calor", "ok", dato)


def c_ssh_mac(f, k, m, c):
    t = m.get("llave", [])
    usuarios = {u["usuario"] for u in f["usuarios"]}
    if not t or t[-1].startswith("[código") or t[0] not in usuarios:
        return crit("ssh-mac", "falta", " · ".join(t)[:80] or "(vacío)", "Tu Mac no entró con la llave. Revisa el bloque Host de "
                                                                          "~/.ssh/config (HostName, User, IdentityFile) y que la .pub esté en authorized_keys.")
    return crit("ssh-mac", "ok", f"entra como {t[0]} a {t[1]}")


def c_root(f, k, m, c):
    t = " ".join(m.get("root", []))
    if "Permission denied" in t:
        return crit("root", "ok", "root: Permission denied")
    return crit("root", "falta", t[-80:] or "(vacío)", "root no debe entrar por SSH: PermitRootLogin no.")


def criterios(f: dict, k: dict | None, m: dict | None, c: dict) -> list[dict]:
    fns = {i: globals()["c_" + i.replace("-", "_")] for i in IDS + IDS_MAC}
    return [fns[i](f, k, m, c) for i in IDS + (IDS_MAC if m is not None else [])]


def revisar(f: dict, k: dict | None, m: dict | None, c: dict, huellas: dict) -> dict:
    cs = criterios(f, k, m, c)
    faltan = [x["id"] for x in cs if x["estado"] == "falta"]
    return {"esquema": "borde/revision v1", "muestra": bool(f["muestra"] or (k and k["muestra"]) or (m and "MUESTRA" in m["cabecera"][0])),
            "huellas": huellas, "criterios": cs, "lista": not faltan, "faltan": faltan}


def markdown(r: dict) -> str:
    sim = {"ok": "✓", "falta": "✗", "ojo": "!"}
    filas = [f"{sim[x['estado']]} {x['id']:<11} {x['dato']}" + (f"\n    → {x['texto']}" if x["texto"] else "") for x in r["criterios"]]
    return "\n".join([f"# La Jetson, criterio por criterio{' · MUESTRA del kit' if r['muestra'] else ''}", "",
                      ("**Lista para la estación 2.**" if r["lista"] else f"**Falta:** {', '.join(r['faltan'])}"), "", "```", *filas, "```", ""])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--muestra", help="una captura de mundo/muestras/jetson/ (sin carga ni prueba de la Mac)")
    a = ap.parse_args()
    c = caso()
    if a.muestra:
        from pipeline.ficha import A_MANO_DE

        am = json.loads((MUESTRAS / "a-mano" / f"{A_MANO_DE.get(a.muestra, 'laboratorio')}.json").read_text())
        f = ficha(secciones(leer_texto(MUESTRAS / "jetson" / f"{a.muestra}.txt")), None, am, catalogo(), c, {})
        print(markdown(revisar(f, None, None, c, {})))
        return
    f = json.loads(JETSON.read_text())
    k = json.loads(CARGA.read_text()) if CARGA.exists() else None
    m = secciones(leer_texto(MAC_SSH)) if MAC_SSH.exists() else None
    huellas = {"jetson.json": sha256_de(JETSON), "carga.json": sha256_de(CARGA) if CARGA.exists() else None,
               "mac-ssh.txt": sha256_de(MAC_SSH) if MAC_SSH.exists() else None, "a-mano.json": sha256_de(A_MANO)}
    r = revisar(f, k, m, c, huellas)
    escribir_json(REVISION, r)
    escribir_texto(REVISION.with_suffix(".md"), markdown(r))
    print(markdown(r))
    print(f"✓ revision.json y revision.md{' (MUESTRA del kit)' if r['muestra'] else ''}")


if __name__ == "__main__":
    main()
