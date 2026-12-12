"""La auditoría de la laptop: lo que dejaron wsl/revisar-entorno.sh (en la laptop) y mac/probar-ssh.sh (en tu Mac), contra
tu receta y contra lo que piden IA Privada 7 y 8. Pasos 6 y 7 del Guiado.

    python3 pipeline/revisar.py                                # entrada/ + receta/receta.json → entorno.json y entorno.md
    python3 pipeline/revisar.py --muestra sin-toolkit          # una captura de mundo/muestras/entorno/ (y su mac-ssh, si hay): imprime

Contrato (lo que revisa verificar.py):
- secciones(texto) -> dict[str, list[str]]: «cabecera» con la primera línea, y una llave por «### nombre» con sus líneas, sin las
  vacías. «### fin» no es sección.
- criterios(ent, mac, receta, caso) -> list[dict]. ent y mac son secciones() de entorno-crudo.txt y de mac-ssh.txt (mac puede ser
  None: todavía no corriste probar-ssh.sh). Cada criterio: {"id", "estado", "dato", "texto"}, con estado "ok", "falta" u "ojo"; dato
  es lo que se leyó (texto corto) y texto, qué hacer si no está ok. Los ids, en este orden: ubuntu, wsl2, systemd, driver,
  sin-driver-linux, libcuda, docker, grupo-docker, toolkit, gpu-contenedor, red, wslconfig, sshd, llave, firewall, energia, y si hay
  mac: ssh-mac, tunel, sigue-prendida. Las reglas de cada uno están en el docstring de su función; c_ubuntu, c_docker,
  c_toolkit, c_sshd y los demás vienen hechos: léelos como ejemplo.
- revisar(ent_texto, mac_texto, receta, caso, huellas) -> dict: esquema, muestra (si alguna captura dice MUESTRA), huellas, criterios,
  lista (True si ninguno está en "falta") y faltan (los ids en "falta").
- markdown(r) -> str: entorno.md.
"""
from __future__ import annotations

import argparse
import configparser
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import (ENTORNO, ENTORNO_CRUDO, MAC_SSH, MUESTRAS, RECETA, caso as leer_caso, escribir_json,  # noqa: E402
                         escribir_texto, leer_texto, sha256_de)

ESQUEMA = "gpu-casa/entorno v1"
MARCA = {"ok": "✓", "falta": "✗", "ojo": "!"}


def secciones(texto: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    actual = None
    for linea in texto.replace("\r\n", "\n").split("\n"):
        if actual is None and "cabecera" not in out and linea.strip():
            out["cabecera"] = [linea]
            continue
        if linea.startswith("### "):
            actual = linea[4:].strip()
            if actual != "fin":
                out[actual] = []
            continue
        if actual and actual != "fin" and linea.strip():
            out[actual].append(linea.rstrip())
    return out


def C(id_: str, estado: str, dato: str, texto: str = "") -> dict:
    return {"id": id_, "estado": estado, "dato": dato, "texto": texto}


def kv(lineas: list[str]) -> dict[str, str]:
    """«llave valor» (como imprimen revisar-entorno.sh y probar-ssh.sh) → dict, la llave en minúsculas."""
    out = {}
    for l in lineas:
        if " " in l:
            k, v = l.split(" ", 1)
            out.setdefault(k.lower(), v.strip())
    return out


def ini(lineas: list[str]) -> dict[str, dict[str, str]]:
    """El .wslconfig leído (sin la línea «archivo …») → {sección: {llave: valor}}; llaves sin importar mayúsculas."""
    texto = "\n".join(l for l in lineas if not l.startswith("archivo ") and l != "(no existe)")
    p = configparser.ConfigParser(interpolation=None, strict=False)
    p.optionxform = str.lower
    p.read_string(texto)
    return {s.lower(): dict(p[s]) for s in p.sections()}


# ---------------------------------------------------------------- un criterio por función
def c_ubuntu(e, _c):
    v = 'VERSION_ID="24.04"' in e.get("os-release", [])
    nombre = next((l.split("=", 1)[1].strip('"') for l in e.get("os-release", []) if l.startswith("PRETTY_NAME=")), "?")
    return C("ubuntu", "ok" if v else "falta", nombre, "" if v else "IA Privada 7 y 8 usan Ubuntu 24.04: wsl --install -d Ubuntu-24.04")


def c_wsl2(e, _c):
    k = (e.get("kernel") or ["?"])[0]
    ok = "microsoft-standard-wsl2" in k.lower()
    return C("wsl2", "ok" if ok else "falta", k, "" if ok else "Es WSL 1 (o no es WSL): wsl --set-version Ubuntu-24.04 2. La GPU solo llega a WSL 2")


def c_systemd(e, _c):
    p1 = (e.get("systemd") or ["?"])[0]
    ok = p1 == "systemd"
    return C("systemd", "ok" if ok else "falta", f"proceso 1: {p1}",
             "" if ok else "Docker y ssh.socket son servicios de systemd: en /etc/wsl.conf, [boot] systemd=true, y en Windows wsl --shutdown")


def smi_fila(lineas: list[str]) -> list[str] | None:
    """La línea CSV de nvidia-smi (nombre, memoria, cc, driver) o None si nvidia-smi falló."""
    for l in lineas:
        partes = [p.strip() for p in l.split(",")]
        if len(partes) >= 2 and re.fullmatch(r"\d+\.\d+(\.\d+)?", partes[-1]):
            return partes
    return None


def c_driver(e, c):
    """driver: la sección «nvidia-smi» (lo que responde /usr/lib/wsl/lib/nvidia-smi dentro de WSL). Con smi_fila() saca la línea CSV
    (nombre, memoria, cc, driver). Sin ella → falta, con la línea del error en dato (la que diga «NVIDIA-SMI» o «failed»). Con ella:
    ok si la rama del driver (el número antes del punto) es >= DRIVER_MIN; si no, falta: «actualiza el driver en WINDOWS»."""
    f = smi_fila(e.get("nvidia-smi", []))
    if not f:
        err = next((l for l in e.get("nvidia-smi", []) if "NVIDIA-SMI" in l or "failed" in l.lower() or "no hay" in l), "sin respuesta")
        return C("driver", "falta", err[:120], "nvidia-smi no responde dentro de WSL. ¿Hay un driver de Linux instalado dentro? (sin-driver-linux)")
    rama = int(f[-1].split(".")[0])
    ok = rama >= c["DRIVER_MIN"]
    return C("driver", "ok" if ok else "falta", f"{f[0]} · driver {f[-1]}",
             "" if ok else f"Actualiza el driver en WINDOWS a la rama {c['DRIVER_MIN']} o más nueva (la imagen de vLLM trae CUDA 13)")


def c_sin_driver_linux(e, _c):
    """sin-driver-linux: la sección «paquetes-nvidia» (dpkg-query de nvidia-driver-*, nvidia-dkms-*, nvidia-utils-*…), o
    «(ninguno)». Vacía o «(ninguno)» → ok. Si hay paquetes → falta, con sus nombres en dato (la 4.ª palabra de cada línea) y en
    texto cómo quitarlos (apt-get purge) y wsl --shutdown: un driver de Linux dentro de WSL tapa el de Windows."""
    p = [l for l in e.get("paquetes-nvidia", []) if l != "(ninguno)"]
    if not p:
        return C("sin-driver-linux", "ok", "ningún paquete de driver de NVIDIA dentro de WSL")
    nombres = ", ".join(l.split()[3] for l in p if len(l.split()) > 3)
    return C("sin-driver-linux", "falta", nombres,
             "Un driver de Linux dentro de WSL tapa el de Windows. Quítalo: sudo apt-get purge -y 'nvidia-driver-*' 'nvidia-dkms-*' && sudo apt-get autoremove -y, y en Windows wsl --shutdown")


def c_libcuda(e, _c):
    ok = any(l.startswith("libcuda.so") for l in e.get("libcuda", []))
    return C("libcuda", "ok" if ok else "falta", " ".join(e.get("libcuda", []))[:120],
             "" if ok else "No está /usr/lib/wsl/lib/libcuda.so: es el driver de Windows asomándose a WSL. Actualiza WSL (wsl --update) y el driver de Windows")


def c_docker(e, _c):
    d = kv(e.get("docker", []))
    if "server" not in d:
        return C("docker", "falta", (e.get("docker") or ["?"])[0][:120], "No hay Docker Engine en WSL: el paso docker de tu receta (wsl/instalar.sh)")
    if "docker desktop" in d.get("os", "").lower():
        return C("docker", "ojo", f"Docker Desktop {d['server']}",
                 "Funciona (la alternativa de la página), pero IA Privada 8 asume Docker Engine dentro de WSL y Docker pide no tener los dos")
    return C("docker", "ok", f"Docker Engine {d['server']} · {d.get('os', '?')}")


def c_grupo_docker(e, _c):
    t = " ".join(e.get("docker", []) + e.get("gpu-en-contenedor", [])).lower()
    if "permission denied" in t and "docker.sock" in t:
        return C("grupo-docker", "falta", "permission denied … docker.sock",
                 "Tu usuario no está en el grupo docker, o no has vuelto a entrar: sudo usermod -aG docker $USER, exit y entra otra vez")
    return C("grupo-docker", "ok", "docker sin sudo")


def c_toolkit(e, _c):
    v = next((l for l in e.get("toolkit", []) if "version" in l.lower()), None)
    rt = kv(e.get("docker", [])).get("runtimes", "")
    if not v and "docker desktop" in kv(e.get("docker", [])).get("os", "").lower():
        return C("toolkit", "ojo", "sin nvidia-ctk: la GPU la conecta Docker Desktop", "Con Docker Desktop no va el Toolkit dentro de WSL; con Docker Engine, sí")
    if not v:
        return C("toolkit", "falta", "no hay nvidia-ctk", "Instala el NVIDIA Container Toolkit (wsl/instalar.sh)")
    if "nvidia" not in rt.split():
        return C("toolkit", "falta", f"{v} · runtimes de Docker: {rt or '?'}",
                 "El Toolkit está, pero Docker no lo conoce: sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker")
    return C("toolkit", "ok", f"{v} · runtime nvidia en Docker")


def c_gpu_contenedor(e, _c):
    """gpu-contenedor: la sección «gpu-en-contenedor» (docker run --gpus all … nvidia-smi --query-gpu=…). ok si su smi_fila() tiene
    el mismo nombre de GPU y el mismo driver que la de la sección «nvidia-smi» (fuera del contenedor). Si no → falta, con la línea
    del error en dato (la que diga «rror», o la primera); si dice «could not select device driver», el texto culpa al Toolkit."""
    lineas = e.get("gpu-en-contenedor", [])
    f, h = smi_fila(lineas), smi_fila(e.get("nvidia-smi", []))
    if f and h and f[0] == h[0] and f[-1] == h[-1]:
        return C("gpu-contenedor", "ok", f"{f[0]} · driver {f[-1]}, igual que fuera del contenedor")
    err = next((l for l in lineas if "rror" in l), (lineas or ["sin salida"])[0])
    hint = ("Docker no sabe darle la GPU al contenedor: falta el Toolkit o configurarlo (nvidia-ctk runtime configure --runtime=docker)"
            if "could not select device driver" in err else "Revisa driver, Toolkit y Docker, en ese orden")
    return C("gpu-contenedor", "falta", err[:140], hint)


def c_red(e, _c, receta):
    modo = next((l for l in e.get("red", []) if not l.startswith("ip ")), "?").strip()
    ok = modo == receta["red"]
    return C("red", "ok" if ok else "falta", f"{modo} · {kv(e.get('red', [])).get('ip', '?')}",
             "" if ok else f"Tu receta dice {receta['red']}: revisa el .wslconfig y después wsl --shutdown (espera 8 s)")


def c_wslconfig(e, _c, receta):
    """wslconfig: la sección «wslconfig» (la primera línea es «archivo <ruta>», o «(no existe)»; el resto, el archivo). Se lee con
    ini() y se compara contra ini(receta["wslconfig"]): cada llave de cada sección de la receta tiene que estar igual (las de más no
    importan). Que no exista → falta. Que no se deje leer (configparser.Error) → falta. Alguna diferente → falta, con cada una en
    dato: «[sección] llave=valor (está: …)». Todo igual → ok."""
    try:
        real = ini(e.get("wslconfig", []))
    except configparser.Error as x:
        return C("wslconfig", "falta", f"no se deja leer: {x}"[:140], "Vuelve a escribirlo con preparar-windows.ps1")
    plan = ini(receta["wslconfig"].splitlines())
    dif = [f"[{s}] {k}={v} (está: {real.get(s, {}).get(k, 'nada')})" for s, ks in plan.items() for k, v in ks.items() if real.get(s, {}).get(k) != v]
    if "(no existe)" in e.get("wslconfig", []):
        return C("wslconfig", "falta", "no hay .wslconfig", "preparar-windows.ps1 lo escribe; después, wsl --shutdown")
    if dif:
        return C("wslconfig", "falta", "; ".join(dif)[:160], "El .wslconfig no es el de tu receta: preparar-windows.ps1 y wsl --shutdown")
    return C("wslconfig", "ok", "igual a receta/wslconfig: " + ", ".join(f"{k}={v}" for ks in plan.values() for k, v in ks.items()))


def c_sshd(e, c):
    lineas = e.get("sshd", [])
    escucha = any(l.startswith("escucha ") for l in lineas)
    conf = {}
    for l in lineas:
        m = re.match(r"(?:archivo )?\s*(port|passwordauthentication|pubkeyauthentication|kbdinteractiveauthentication|permitrootlogin)\s+(\S+)", l, re.I)
        if m:
            conf.setdefault(m.group(1).lower(), m.group(2).lower())
    malo = []
    if conf.get("port") != str(c["PUERTO_SSH"]):
        malo.append(f"Port {conf.get('port', '?')} (va {c['PUERTO_SSH']})")
    if conf.get("passwordauthentication") != "no":
        malo.append(f"PasswordAuthentication {conf.get('passwordauthentication', '?')} (va no)")
    if conf.get("pubkeyauthentication", "yes") != "yes":
        malo.append("PubkeyAuthentication no (va yes)")
    if not escucha:
        malo.append(f"nadie escucha en el {c['PUERTO_SSH']}")
    if malo:
        return C("sshd", "falta", "; ".join(malo), "wsl/sshd.sh deja sshd en el 2222 y solo con llave (y regenera ssh.socket)")
    return C("sshd", "ok", f"escucha en el {c['PUERTO_SSH']} · solo llave")


def c_llave(e, _c):
    lineas = e.get("llaves", [])
    n = int(kv(lineas).get("llaves", "0") or 0)
    perm = {l.split()[1].split("/")[-1]: l.split()[0] for l in lineas if re.match(r"\d{3} ", l)}
    malo = n < 1 or perm.get(".ssh") != "700" or perm.get("authorized_keys") != "600"
    return C("llave", "falta" if malo else "ok", f"{n} llave(s) · .ssh {perm.get('.ssh', '?')} · authorized_keys {perm.get('authorized_keys', '?')}",
             "sshd ignora authorized_keys si otros pueden escribirlo: chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys" if malo else "")


def c_firewall(e, c, receta):
    if receta["red"] == "mirrored":
        f = kv([l.replace(" : ", " ").replace(":", " ", 1) for l in e.get("firewall", [])])
        ok = f.get("enabled", "").lower() == "true" and f.get("direction", "").lower() == "inbound" and str(c["PUERTO_SSH"]) in f.get("localports", "")
        return C("firewall", "ok" if ok else "falta", " · ".join(re.sub(r"\s+:\s+", ": ", l) for l in e.get("firewall", []))[:140] or "?",
                 "" if ok else "Falta la regla de Hyper-V para el puerto (preparar-windows.ps1 -Red mirrored)")
    filas = [l.split() for l in e.get("portproxy", []) if re.match(r"\d+\.\d+\.\d+\.\d+\s+\d+\s+\d+\.\d+\.\d+\.\d+\s+\d+$", l.strip())]
    ip = kv(e.get("red", [])).get("ip", "?").split()[0]
    ok = any(f[1] == str(c["PUERTO_SSH"]) and f[2] == ip for f in filas)
    return C("firewall", "ok" if ok else "falta", " · ".join(f"portproxy {a}:{b} → {d}:{e_}" for a, b, d, e_ in filas) or "sin reenvío",
             "" if ok else f"El reenvío no apunta a la IP de hoy de WSL ({ip}): corre reenvio.ps1 como administrador (cambia en cada arranque)")


def c_energia(e, _c):
    def ac(n):
        l = e.get(f"energia {n}", [])
        return int(l[0].rsplit(" ", 1)[-1], 16) if l and l[0].rsplit(" ", 1)[-1].startswith("0x") else None
    v = {n: ac(n) for n in ("STANDBYIDLE", "HIBERNATEIDLE", "LIDACTION")}
    ok = all(x == 0 for x in v.values())
    dato = f"suspender {v['STANDBYIDLE']} s · hibernar {v['HIBERNATEIDLE']} s · tapa {v['LIDACTION']} (0 = nada)"
    return C("energia", "ok" if ok else "falta", dato, "" if ok else "Conectada a la corriente se duerme: preparar-windows.ps1 (paso «windows» de tu receta)")


def c_ssh_mac(m, _c):
    cod = next((l for l in m.get("conexion", []) if l.startswith("[código")), "[código ?]")
    host = kv(m.get("conexion", [])).get("hostname")
    gpu = smi_fila(m.get("gpu", []))
    if cod != "[código 0]" or not host:
        return C("ssh-mac", "falta", " ".join(m.get("conexion", []))[:140], "La Mac no entra: IP, puerto, firewall y la llave, en ese orden (ssh -v laptop-dojo)")
    if not gpu:
        return C("ssh-mac", "falta", f"entra a {host}, pero la GPU en un contenedor no responde", "Desde la Mac: ssh laptop-dojo y docker run --gpus all …")
    return C("ssh-mac", "ok", f"entra a {host} con llave · {gpu[0]}")


def c_tunel(m, _c):
    t = kv(m.get("tunel", [])).get("http", "?")
    ok = t.startswith("200")
    return C("tunel", "ok" if ok else "falta", f"http {t} por 127.0.0.1:8300 → 8000",
             "" if ok else "El túnel no llegó: ¿AllowTcpForwarding? ¿algo ocupa el 8300 de tu Mac? (lsof -i :8300)")


def c_sigue_prendida(m, _c):
    """sigue-prendida: ¿WSL siguió prendido mientras nadie lo usaba? La cabecera de mac-ssh.txt dice «espera N s»; la sección
    «conexion» trae «uptime X» (segundos que lleva prendido Linux) y «despues», el uptime después de la espera. Sin uptime en
    «conexion» → falta (la Mac no entró ni al principio). Sin uptime en «despues» → falta (la Mac ya no entró). Si despues < antes + N − 5 → falta (se apagó y la conexión lo volvió a despertar).
    Si no → ok. Si instanceIdleTimeout no es -1, aquí se nota."""
    antes = kv(m.get("conexion", [])).get("uptime")
    despues = kv(m.get("despues", [])).get("uptime")
    espera = re.search(r"espera (\d+) s", " ".join(m.get("cabecera", [])))
    seg = int(espera.group(1)) if espera else 120
    if not antes:
        return C("sigue-prendida", "falta", "la Mac no entró ni al principio", "Primero ssh-mac: sin la primera conexión no hay con qué comparar")
    if not despues:
        return C("sigue-prendida", "falta", f"después de {seg} s sin sesiones, la Mac ya no entra",
                 "WSL se apagó: instanceIdleTimeout=-1 en [general] del .wslconfig, wsl --update, y wsl --shutdown para que lo lea")
    if antes and float(despues) < float(antes) + seg - 5:
        return C("sigue-prendida", "falta", f"uptime {antes} → {despues} s: WSL se reinició",
                 "Se apagó y volvió a arrancar (la conexión la despertó): instanceIdleTimeout=-1 en el .wslconfig")
    return C("sigue-prendida", "ok", f"{seg} s sin sesiones: uptime {antes} → {despues} s")


def criterios(ent: dict, mac: dict | None, receta: dict, caso: dict) -> list[dict]:
    out = [c_ubuntu(ent, caso), c_wsl2(ent, caso), c_systemd(ent, caso), c_driver(ent, caso), c_sin_driver_linux(ent, caso),
           c_libcuda(ent, caso), c_docker(ent, caso), c_grupo_docker(ent, caso), c_toolkit(ent, caso), c_gpu_contenedor(ent, caso),
           c_red(ent, caso, receta), c_wslconfig(ent, caso, receta), c_sshd(ent, caso), c_llave(ent, caso), c_firewall(ent, caso, receta),
           c_energia(ent, caso)]
    if mac is not None:
        out += [c_ssh_mac(mac, caso), c_tunel(mac, caso), c_sigue_prendida(mac, caso)]
    return out


def revisar(ent_texto: str, mac_texto: str | None, receta: dict, caso: dict, huellas: dict) -> dict:
    ent = secciones(ent_texto)
    mac = secciones(mac_texto) if mac_texto is not None else None
    cs = criterios(ent, mac, receta, caso)
    faltan = [x["id"] for x in cs if x["estado"] == "falta"]
    muestra = "MUESTRA" in ent["cabecera"][0] or bool(mac and "MUESTRA" in mac["cabecera"][0]) or bool(receta.get("muestra"))
    return {"esquema": ESQUEMA, "muestra": muestra, "huellas": huellas, "red": receta["red"], "criterios": cs,
            "lista": not faltan, "faltan": faltan, "con_mac": mac is not None}


def markdown(r: dict) -> str:
    de = "MUESTRAS del kit (no es tu laptop)" if r["muestra"] else "tu laptop"
    out = [f"# La laptop, revisada · {'lista para IA Privada 7 y 8' if r['lista'] else 'falta: ' + ', '.join(r['faltan'])}", "",
           f"De {de}. Red {r['red']}." + ("" if r["con_mac"] else " Falta la prueba desde la Mac (mac/probar-ssh.sh)."), ""]
    for x in r["criterios"]:
        out.append(f"- {MARCA[x['estado']]} **{x['id']}**: {x['dato']}" + (f" → {x['texto']}" if x["texto"] and x["estado"] != "ok" else ""))
    return "\n".join(out) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--muestra", help="una captura de mundo/muestras/entorno/ (sin .txt): imprime y no escribe nada")
    a = ap.parse_args()
    rj = RECETA / "receta.json"
    if not rj.exists():
        sys.exit("✗ falta receta/receta.json: python3 pipeline/receta.py (pasos 2 y 3)")
    receta = json.loads(rj.read_text())
    if a.muestra:
        pe, pm = MUESTRAS / "entorno" / f"{a.muestra}.txt", MUESTRAS / "mac" / f"{a.muestra}.txt"
    else:
        pe, pm = ENTORNO_CRUDO, MAC_SSH
    if not pe.exists():
        sys.exit(f"✗ no está {pe.relative_to(RAIZ)}")
    try:
        ent_t = leer_texto(pe)
        mac_t = leer_texto(pm) if pm.exists() else None
    except ValueError as e:
        sys.exit(f"✗ {e}")
    huellas = {"entorno": sha256_de(pe), "mac": sha256_de(pm) if pm.exists() else None, "receta": sha256_de(rj)}
    r = revisar(ent_t, mac_t, receta, leer_caso(), huellas)
    md = markdown(r)
    print(md)
    if not a.muestra:
        escribir_json(ENTORNO, r)
        escribir_texto(ENTORNO.with_suffix(".md"), md)
        print(f"✓ entorno.json y entorno.md: {sum(x['estado'] == 'ok' for x in r['criterios'])}/{len(r['criterios'])} en ✓")


if __name__ == "__main__":
    main()
