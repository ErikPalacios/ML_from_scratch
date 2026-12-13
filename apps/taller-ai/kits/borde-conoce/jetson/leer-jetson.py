#!/usr/bin/env python3
# leer-jetson.py · Dojo TrueML · IA en el borde · estación 1 «Conoce la caja»
#
# Solo LEE la Jetson y deja una captura de texto: qué L4T y qué JetPack trae, la memoria, el disco, el modo de energía,
# si arranca con escritorio, los usuarios (y si alguno sigue con la contraseña de fábrica), el sshd, la fuente (el
# sensor INA3221) y las cámaras. No cambia nada.
#
# Corre EN LA JETSON, con el Python 3.6 que trae JetPack 4.6 (Ubuntu 18.04). Por eso está escrito para 3.6 y sin paquetes:
# nada de subprocess.run(capture_output=..., text=...) (llegaron en 3.7), ni dataclasses, ni «from __future__ import
# annotations», ni f"{x=}" (3.8), ni «:=» (3.8).
#
#   sudo python3 ~/dojo/jetson/leer-jetson.py                 # deja ~/dojo/jetson-crudo.txt
#   sudo python3 ~/dojo/jetson/leer-jetson.py --salida ~/dojo/antes-crudo.txt
#
# Con sudo porque tres cosas lo piden: /etc/shadow (para saber si un usuario de fábrica sigue con su contraseña; nunca
# se imprime ningún hash), «sshd -T» y dmesg. La captura queda a nombre de tu usuario, no de root.
import argparse
import crypt
import datetime
import glob
import os
import pwd
import grp
import socket
import subprocess
import sys

VERSION = "leer-jetson.py v1"
# Los usuarios con contraseña conocida que traen las imágenes de fábrica: la del JetBot (jetbot/jetbot) y la de algunas
# imágenes viejas de Jetson (nvidia/nvidia). Se prueba si la contraseña de ese usuario sigue siendo esa.
FABRICA = {"jetbot": "jetbot", "nvidia": "nvidia"}


def correr(cmd):
    """Un comando, con su salida y sus errores juntos. Nunca truena: si no existe, lo dice."""
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=60)
        return p.stdout.rstrip("\n") + ("" if p.returncode == 0 else "\n[código {}]".format(p.returncode))
    except FileNotFoundError:
        return "[no existe: {}]".format(cmd[0])
    except subprocess.TimeoutExpired:
        return "[tardó más de 60 s: {}]".format(" ".join(cmd))


def leer(ruta, defecto="[no existe]"):
    try:
        with open(ruta, "rb") as f:
            return f.read().decode("utf-8", "replace").replace("\x00", "").rstrip("\n")
    except (IOError, OSError):
        return defecto


def usuarios():
    """Los usuarios que pueden entrar (uid >= 1000 con shell): grupos, cómo está su contraseña y cuántas llaves tiene."""
    sombra = {}
    try:
        with open("/etc/shadow") as f:
            for l in f:
                partes = l.split(":")
                sombra[partes[0]] = partes[1]
    except (IOError, OSError):
        return ["[sin permiso para /etc/shadow: corre con sudo]"]
    out = []
    for u in sorted(pwd.getpwall(), key=lambda x: x.pw_uid):
        if u.pw_uid < 1000 or u.pw_uid >= 65534 or u.pw_shell.endswith(("nologin", "false")):
            continue
        grupos = sorted(g.gr_name for g in grp.getgrall() if u.pw_name in g.gr_mem)
        h = sombra.get(u.pw_name, "")
        if h.startswith("!") or h.startswith("*"):
            estado = "bloqueada"
        elif not h:
            estado = "sin-contrasena"
        elif u.pw_name in FABRICA and crypt.crypt(FABRICA[u.pw_name], h) == h:
            estado = "de-fabrica"
        else:
            estado = "propia"
        llaves = 0
        ak = os.path.join(u.pw_dir, ".ssh", "authorized_keys")
        for l in leer(ak, "").splitlines():
            if l.strip().startswith(("ssh-ed25519", "ssh-rsa", "ecdsa-")):
                llaves += 1
        out.append("{} uid={} contrasena={} llaves={} grupos={}".format(u.pw_name, u.pw_uid, estado, llaves, ",".join(grupos)))
    return out


def energia():
    """El INA3221 de la Nano: voltaje (mV), corriente (mA) y potencia (mW) de cada riel. POM_5V_IN es la entrada."""
    out = []
    for nombre in sorted(glob.glob("/sys/bus/i2c/drivers/ina3221x/*/iio:device*/rail_name_*")):
        d, i = os.path.dirname(nombre), nombre.rsplit("_", 1)[1]
        out.append("{} mV={} mA={} mW={}".format(leer(nombre), leer(os.path.join(d, "in_voltage{}_input".format(i)), "?"),
                                                 leer(os.path.join(d, "in_current{}_input".format(i)), "?"),
                                                 leer(os.path.join(d, "in_power{}_input".format(i)), "?")))
    return out or ["[no encontré el INA3221 en /sys/bus/i2c/drivers/ina3221x: ¿es una Jetson Nano con L4T R32?]"]


def meminfo():
    claves = ("MemTotal", "MemFree", "MemAvailable", "Buffers", "Cached", "SwapTotal", "SwapFree", "CmaTotal", "CmaFree")
    return [l for l in leer("/proc/meminfo").splitlines() if l.split(":")[0] in claves]


def sshd():
    t = correr(["sshd", "-T"])
    claves = ("port", "passwordauthentication", "challengeresponseauthentication", "kbdinteractiveauthentication",
              "pubkeyauthentication", "permitrootlogin")
    lineas = [l for l in t.splitlines() if l.split(" ")[0] in claves or l.startswith("[")]
    conf = leer("/etc/ssh/sshd_config", "")
    incluye = [l for l in conf.splitlines() if l.strip().startswith("Include")]
    lineas.append("include " + (" | ".join(incluye) if incluye else "(ninguno)"))
    # «arriba»: el bloque de usuario.sh está en sshd_config. «en-conf-d»: alguien lo copió a sshd_config.d, que 7.6 ignora.
    bloque = any(l.startswith("# >>> dojo") for l in conf.splitlines())
    en_d = os.path.exists("/etc/ssh/sshd_config.d/10-dojo.conf")
    lineas.append("dojo-conf " + ("arriba" if bloque else "en-conf-d" if en_d else "no"))
    lineas.append("version " + correr(["ssh", "-V"]))
    return lineas


def main():
    ap = argparse.ArgumentParser(description="Solo lee la Jetson y deja una captura de texto.")
    ap.add_argument("--salida", help="por omisión, ~/dojo/jetson-crudo.txt de quien corre sudo")
    a = ap.parse_args()
    if os.geteuid() != 0:
        sys.exit("Corre con sudo: sudo python3 {} (lee /etc/shadow, sshd -T y dmesg; no cambia nada)".format(sys.argv[0]))
    quien = os.environ.get("SUDO_USER") or "root"
    casa = pwd.getpwnam(quien).pw_dir
    salida = a.salida or os.path.join(casa, "dojo", "jetson-crudo.txt")
    ahora = datetime.datetime.now().astimezone().isoformat(timespec="seconds")   # astimezone() sin zona: desde 3.6
    st = os.statvfs("/")
    s = [
        "# jetson-crudo | {} | {} | host {}".format(VERSION, ahora, socket.gethostname()),
        "",
        "### nv_tegra_release", leer("/etc/nv_tegra_release"),
        "### l4t-core", correr(["dpkg-query", "-W", "-f=${Package} ${Version}\\n", "nvidia-l4t-core"]),
        "### modelo", leer("/proc/device-tree/model"),
        "### sistema", next((l for l in leer("/etc/os-release").splitlines() if l.startswith("PRETTY_NAME=")), "[sin PRETTY_NAME]"),
        "kernel " + os.uname().release,
        "python " + sys.version.split()[0],
        "uptime_s " + leer("/proc/uptime").split()[0],
        "### paquetes", correr(["dpkg-query", "-W", "-f=${Package} ${Version}\\n", "nvidia-jetpack", "tensorrt", "libnvinfer8",
                                "cuda-toolkit-10-2", "libopencv", "docker.io", "nvidia-docker2"]),
        "### memoria", "\n".join(meminfo()),
        "### swap", leer("/proc/swaps"),
        "### disco", "raiz_bytes={} libre_bytes={}".format(st.f_frsize * st.f_blocks, st.f_frsize * st.f_bavail),
        correr(["lsblk", "-b", "-d", "-o", "NAME,SIZE,TYPE", "/dev/mmcblk0"]),
        "### nvpmodel", correr(["nvpmodel", "-q"]),
        "### arranque", "default " + correr(["systemctl", "get-default"]),
        "display-manager " + correr(["systemctl", "is-active", "display-manager"]).splitlines()[0],
        "### usuarios", "\n".join(usuarios()),
        "### sshd", "\n".join(sshd()),
        "### energia", "\n".join(energia()),
        "### camaras", correr(["sh", "-c", "ls /dev/video* 2>/dev/null || echo ninguna"]),
        "### red", correr(["ip", "-4", "-o", "addr", "show", "scope", "global"]),
        "### dmesg", correr(["sh", "-c", "dmesg | grep -iE 'oc alarm|over-current|under-voltage|throttl' | tail -5; "
                                        "echo \"total $(dmesg | grep -ciE 'oc alarm|over-current|under-voltage')\""]),
        "### fin",
    ]
    os.makedirs(os.path.dirname(salida), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as f:
        f.write("\n".join(s) + "\n")
    u = pwd.getpwnam(quien)
    os.chown(salida, u.pw_uid, u.pw_gid)
    print("✓ {} ({} líneas). Llévala a tu Mac con scp.".format(salida, len("\n".join(s).splitlines())))


if __name__ == "__main__":
    main()
