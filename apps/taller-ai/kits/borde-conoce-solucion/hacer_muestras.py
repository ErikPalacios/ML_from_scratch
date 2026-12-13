"""Escribe las MUESTRAS del kit (kits/borde-conoce/mundo/muestras/ y entrada/): capturas con la forma exacta de las de
leer-jetson.py, carga.py y probar-ssh.sh, y las identificaciones a mano. No son de ninguna Jetson: sus números son del
kit, y su cabecera lo dice («MUESTRA del kit»). Las líneas que sí son textos reales de una Jetson (el formato de
nv_tegra_release, de tegrastats, de nvpmodel y del kernel) siguen la forma documentada o publicada, con sus fuentes en
mundo/muestras/LEEME.md.

    python3 hacer_muestras.py
"""
import json
import math
import random
import shutil
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-conoce"
M = KIT / "mundo" / "muestras"
FECHA = "2026-12-12T10:{:02d}:00-06:00"
MUESTRA = "MUESTRA del kit"

# nv_tegra_release de cada versión (la forma de /etc/nv_tegra_release; el GCID y la fecha son los de cada versión publicada).
RELEASE = {
    "32.5.0": "# R32 (release), REVISION: 5.0, GCID: 25531747, BOARD: t210ref, EABI: aarch64, DATE: Fri Jan 15 22:55:35 UTC 2021",
    "32.7.1": "# R32 (release), REVISION: 7.1, GCID: 29818004, BOARD: t210ref, EABI: aarch64, DATE: Sat Feb 19 17:05:08 UTC 2022",
    "32.7.6": "# R32 (release), REVISION: 7.6, GCID: 38171779, BOARD: t210ref, EABI: aarch64, DATE: Tue Nov  5 07:46:14 UTC 2024",
    "36.4.3": "# R36 (release), REVISION: 4.3, GCID: 38968081, BOARD: generic, EABI: aarch64, DATE: Wed Jan  8 01:49:37 UTC 2025",
}
KERNEL = {"32.5.0": "4.9.201-tegra", "32.7.1": "4.9.253-tegra", "32.7.6": "4.9.337-tegra", "36.4.3": "5.15.148-tegra"}
UBUNTU = {"32.5.0": "Ubuntu 18.04.5 LTS", "32.7.1": "Ubuntu 18.04.6 LTS", "32.7.6": "Ubuntu 18.04.6 LTS", "36.4.3": "Ubuntu 22.04.5 LTS"}
PAQ = {
    "32.5.0": ["nvidia-jetpack 4.5-b129", "tensorrt 7.1.3.0-1+cuda10.2", "cuda-toolkit-10-2 10.2.89-1", "libopencv 4.1.1-2-gd5a58aa75",
               "docker.io 19.03.6-0ubuntu1~18.04.2", "nvidia-docker2 2.2.0-1"],
    "32.7.1": ["nvidia-jetpack 4.6.1-b110", "tensorrt 8.2.1.8-1+cuda10.2", "libnvinfer8 8.2.1-1+cuda10.2", "cuda-toolkit-10-2 10.2.460-1",
               "libopencv 4.1.1-2-gd5a58aa75", "docker.io 20.10.7-0ubuntu5~18.04.3", "nvidia-docker2 2.8.0-1"],
    "32.7.6": ["nvidia-jetpack 4.6.6-b24", "tensorrt 8.2.1.9-1+cuda10.2", "libnvinfer8 8.2.1-1+cuda10.2", "cuda-toolkit-10-2 10.2.460-1",
               "libopencv 4.1.1-2-gd5a58aa75", "docker.io 20.10.21-0ubuntu1~18.04.3", "nvidia-docker2 2.8.0-1"],
    "36.4.3": ["nvidia-jetpack 6.2+b77", "tensorrt 10.3.0.30-1+cuda12.5", "cuda-toolkit-12-6 12.6.11-1", "docker.io 26.1.3-0ubuntu1~22.04.1"],
}
L4T_CORE = {"32.5.0": "32.5.0-20210115145440", "32.7.1": "32.7.1-20220219090432", "32.7.6": "32.7.6-20241104234540", "36.4.3": "36.4.3-20250107174145"}
GRUPOS = "adm,cdrom,sudo,audio,dip,video,plugdev,i2c,lpadmin,gdm,sambashare,weston-launch,trusty,gpio"
SSHD_SOLO_LLAVE = ["port 22", "pubkeyauthentication yes", "passwordauthentication no", "permitrootlogin no", "challengeresponseauthentication no"]
SSHD_OMISION = ["port 22", "pubkeyauthentication yes", "passwordauthentication yes", "permitrootlogin prohibit-password", "challengeresponseauthentication no"]


def kb(mib: int, extra: int = 0) -> str:
    return f"{mib * 1024 + extra} kB"


def jetson(nombre, *, l4t="32.7.1", modelo="NVIDIA Jetson Nano Developer Kit", total=3956, disp=3301, libre=2911, swap=True,
           default="multi-user.target", dm="inactive", usuarios=None, sshd=None, include="(ninguno)",
           dojo_conf="arriba", nv=("NVPM WARN: fan mode is not set!", "NV Power Mode: MAXN", "0"), rieles=None, camaras="/dev/video0", host="jetson-dojo",
           ip="192.168.1.60", disco=(59_464_982_528, 44_212_330_496), sd=63_864_569_856, dmesg=(), minuto=0, python="3.6.9"):
    usuarios = usuarios if usuarios is not None else [f"dojo uid=1000 contrasena=propia llaves=1 grupos={GRUPOS}"]
    sshd = list(sshd if sshd is not None else SSHD_SOLO_LLAVE)
    rieles = rieles or ["POM_5V_CPU mV=5080 mA=32 mW=162", "POM_5V_GPU mV=5080 mA=8 mW=40", "POM_5V_IN mV=5084 mA=252 mW=1281"]
    swaps = ["Filename\t\t\t\tType\t\tSize\tUsed\tPriority"] + ([f"/dev/zram{i}                              partition\t506368\t0\t5"
                                                                for i in range(4)] if swap else [])
    swap_kb = 4 * 506368 if swap else 0
    s = [
        f"# jetson-crudo | leer-jetson.py v1 | {FECHA.format(minuto)} | host {host} | {MUESTRA}",
        "",
        "### nv_tegra_release", RELEASE[l4t],
        "### l4t-core", f"nvidia-l4t-core {L4T_CORE[l4t]}",
        "### modelo", modelo,
        "### sistema", f'PRETTY_NAME="{UBUNTU[l4t]}"', f"kernel {KERNEL[l4t]}", f"python {python}", "uptime_s 214.37",
        "### paquetes", *PAQ[l4t],
        "### memoria", f"MemTotal:        {kb(total, 0)}", f"MemFree:         {kb(libre, 412)}", f"MemAvailable:    {kb(disp, 388)}",
        "Buffers:           58724 kB", "Cached:           521356 kB", f"SwapTotal:       {swap_kb} kB", f"SwapFree:        {swap_kb} kB",
        "CmaTotal:          65536 kB", "CmaFree:           61440 kB",
        "### swap", *swaps,
        "### disco", f"raiz_bytes={disco[0]} libre_bytes={disco[1]}", "NAME           SIZE TYPE", f"mmcblk0 {sd} disk",
        "### nvpmodel", *nv,
        "### arranque", f"default {default}", f"display-manager {dm}",
        "### usuarios", *usuarios,
        "### sshd", *sshd, f"include {include}", f"dojo-conf {dojo_conf}", "version OpenSSH_7.6p1 Ubuntu-4ubuntu0.7, OpenSSL 1.0.2n  7 Dec 2017",
        "### energia", *rieles,
        "### camaras", camaras,
        "### red", f"2: eth0    inet {ip}/24 brd 192.168.1.255 scope global dynamic noprefixroute eth0\\       valid_lft 85711sec preferred_lft 85711sec",
        "### dmesg", *dmesg, f"total {len(dmesg)}",
        "### fin",
    ]
    (M / "jetson" / f"{nombre}.txt").write_text("\n".join(s) + "\n")


def tegra_linea(ram, cpu, mhz, gpu, temps, rieles, swap=0):
    nucleos = ",".join("off" if p is None else f"{p}%@{f}" for p, f in zip(cpu, mhz))
    t = " ".join(f"{k}@{v:g}C" for k, v in temps.items())
    r = " ".join(f"{k} {a}/{b}" for k, (a, b) in rieles.items())
    return (f"RAM {ram}/3956MB (lfb 412x4MB) SWAP {swap}/1978MB (cached 0MB) IRAM 0/252kB(lfb 252kB) CPU [{nucleos}] "
            f"EMC_FREQ 0%@1600 GR3D_FREQ {gpu}%@76 APE 25 {t} {r}")


def carga(nombre, *, minutos=5, mv_carga=5040, mv_min=5016, ma_carga=780, temp_max=52.0, nucleos=4, mhz=1479, oc_en=None,
          mhz_oc=921, minuto=20):
    rnd = random.Random(nombre)
    reposo, carga_s, enfriar = 30, minutos * 60, 60
    total = reposo + carga_s + enfriar
    teg, volt, prom = [], [], {"POM_5V_IN": [], "POM_5V_GPU": [], "POM_5V_CPU": []}
    for i in range(1, total + 1):
        t = float(i)
        en_carga = reposo <= t <= reposo + carga_s
        oc = oc_en is not None and en_carga and t >= reposo + oc_en
        f = (mhz_oc if oc else mhz) if en_carga else 102
        cpu = [(100 if en_carga else rnd.choice([0, 1, 2, 3])) if k < nucleos else None for k in range(4)]
        mh = [f if k < nucleos else None for k in range(4)]
        if en_carga:
            subida = 1 - math.exp(-(t - reposo) / 90)
            tcpu = 31 + (temp_max - 31) * subida
        else:
            tcpu = 31.0 if t < reposo else 31 + (temp_max - 31) * math.exp(-(t - reposo - carga_s) / 40)
        tcpu = round(tcpu * 2) / 2
        temps = {"PLL": tcpu - 3, "CPU": tcpu, "PMIC": 50, "GPU": round((tcpu - 2) * 2) / 2, "AO": tcpu + 5, "thermal": round((tcpu - 1) * 4) / 4}
        mw_cpu = (2420 if not oc else 1680) + rnd.randint(-40, 40) if en_carga else 162 + rnd.randint(-8, 8)
        mw_gpu = 40 + rnd.randint(-2, 2)
        mw_in = mw_cpu + mw_gpu + 1080 + rnd.randint(-20, 20)
        actual = {"POM_5V_IN": mw_in, "POM_5V_GPU": mw_gpu, "POM_5V_CPU": mw_cpu}
        rieles = {}
        for k, v in actual.items():
            prom[k].append(v)
            rieles[k] = (v, round(sum(prom[k]) / len(prom[k])))
        teg.append(f"t={t:.1f} " + tegra_linea(655 + (13 if en_carga else 0), cpu, mh, 0, temps, rieles))
        if en_carga:
            mv = mv_carga + rnd.randint(-14, 14)
            if oc_en is not None and abs(t - (reposo + oc_en)) < 3:
                mv = mv_min
            ma = ma_carga + rnd.randint(-25, 25)
        else:
            mv, ma = 5084 + rnd.randint(-6, 6), 252 + rnd.randint(-10, 10)
        volt.append(f"t={t:.1f} mV={max(mv, mv_min)} mA={ma}")
    dmesg = []
    if oc_en is not None:
        seg = reposo + oc_en + 214
        dmesg = [f"[  {seg:.6f}] soctherm: OC ALARM 0x00000001", f"[  {seg + 0.4:.6f}] soctherm: OC ALARM 0x00000001",
                 f"[  {seg + 61.2:.6f}] soctherm: OC ALARM 0x00000001"]
    s = [f"# carga-crudo | carga.py v1 | {FECHA.format(minuto)} | host jetson-dojo | {minutos} min | cada 1000 ms | {MUESTRA}", "",
         "### fases", f"reposo 0 {reposo}", f"carga {reposo} {reposo + carga_s}", f"enfriar {reposo + carga_s} {total}",
         "### tegrastats", *teg, "### voltaje", *volt, "### dmesg", *dmesg, f"nuevas {len(dmesg)}", "### fin"]
    (M / "carga" / f"{nombre}.txt").write_text("\n".join(s) + "\n")


def mac(nombre, *, usuario="dojo", llave_ok=True, metodos="publickey", minuto=30):
    llave = [usuario, "jetson-dojo", RELEASE["32.7.1"], "multi-user.target"] if llave_ok else [f"{usuario}@192.168.1.60: Permission denied (publickey).", "[código 255]"]
    s = [f"# mac-ssh | probar-ssh.sh v1 | {FECHA.format(minuto)} | host jetson-dojo | {MUESTRA}", "",
         "### config", "hostname 192.168.1.60", f"user {usuario}", "port 22", "identityfile ~/.ssh/jetson-dojo", "identitiesonly yes",
         "### llave", *llave,
         "### sin-llave", f"{usuario}@192.168.1.60: Permission denied ({metodos}).", "[código 255]",
         "### root", "root@192.168.1.60: Permission denied (publickey).", "[código 255]",
         "### fin"]
    (M / "mac" / f"{nombre}.txt").write_text("\n".join(s) + "\n")


def a_mano(nombre, **kw):
    d = {"muestra": True, "kit": "Waveshare JetBot AI Kit", "tarjeta": "B01", "etiqueta": "945-13450-0000-100", "camara": "IMX219, 160°",
         "conectores_csi": 2, "fuente": "barril", "jumper_j48": True, "microsd_gb": 64, "ventilador": True, "red": "cable",
         "nota": "MUESTRA del kit: cámbiala por lo que ves en tu JetBot (ver CLAUDE.md, «La identificación»)."}
    d.update(kw)
    (M / "a-mano" / f"{nombre}.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n")


def main():
    for d in ("jetson", "carga", "mac", "a-mano"):
        shutil.rmtree(M / d, ignore_errors=True)
        (M / d).mkdir(parents=True)
    # La Jetson del laboratorio, lista: JetPack 4.6.1 recién grabado, tu usuario con llave, sin escritorio.
    jetson("laboratorio-lista", minuto=12)
    # La misma, antes de quitar el escritorio (paso 6): 842 MiB menos disponibles.
    jetson("laboratorio-escritorio", default="graphical.target", dm="active", disp=2459, libre=2034, minuto=8)
    # La imagen del JetBot (jetbot-043_nano-4gb-jp45): JetPack 4.5, el usuario jetbot con su contraseña jetbot, el sshd de
    # omisión. Su escritorio ya viene apagado (la imagen del JetBot arranca sin él).
    jetson("jetbot-jp45", l4t="32.5.0", disp=3214, libre=2790, host="jetbot",
           usuarios=[f"jetbot uid=1000 contrasena=de-fabrica llaves=0 grupos={GRUPOS}"], sshd=SSHD_OMISION,
           dojo_conf="no", ip="192.168.1.57", disco=(59_464_982_528, 31_802_195_968), minuto=2)
    # La del laboratorio, después de que alguien creó jetbot/jetbot «como dice el tutorial viejo».
    jetson("fabrica", usuarios=[f"dojo uid=1000 contrasena=propia llaves=1 grupos={GRUPOS}",
                                f"jetbot uid=1001 contrasena=de-fabrica llaves=0 grupos={GRUPOS}"], minuto=40)
    # Alguien copió el bloque como 10-dojo.conf a /etc/ssh/sshd_config.d/ «como en Ubuntu 22.04»: OpenSSH 7.6 no tiene
    # Include en sshd_config (llegó en la 8.2), así que sshd ni lo lee y sigue aceptando contraseñas.
    jetson("en-conf-d", sshd=SSHD_OMISION, dojo_conf="en-conf-d", minuto=14)
    # Una A02 (un solo conector de cámara), con micro-USB, en el modo de 5 W (2 núcleos), con JetPack 4.6.6 por apt.
    jetson("a02-5w", l4t="32.7.6", nv=("NVPM WARN: fan mode is not set!", "NV Power Mode: 5W", "1"), disp=3318, libre=2930, camaras="ninguna", host="nano-a02", ip="192.168.1.71",
           disco=(29_633_826_816, 18_418_046_976), sd=31_914_983_424,
           rieles=["POM_5V_CPU mV=4952 mA=21 mW=104", "POM_5V_GPU mV=4952 mA=6 mW=30", "POM_5V_IN mV=4960 mA=236 mW=1170"], minuto=5)
    # Una Jetson Orin Nano: otra familia (L4T R36). La ficha la rechaza: esta rama es de la Nano original.
    jetson("orin-nano", l4t="36.4.3", modelo="NVIDIA Jetson Orin Nano Engineering Reference Developer Kit Super", total=7620, disp=6301,
           libre=5874, nv=("NV Power Mode: MAXN_SUPER", "2"), python="3.10.12", host="orin", include="Include /etc/ssh/sshd_config.d/*.conf", dojo_conf="no",
           rieles=["[no encontré el INA3221 en /sys/bus/i2c/drivers/ina3221x: ¿es una Jetson Nano con L4T R32?]"], minuto=6)

    carga("laboratorio-barril", minuto=20)
    carga("micro-usb", mv_carga=4752, mv_min=4628, ma_carga=820, temp_max=55.5, oc_en=72, minuto=50)
    carga("corta", minutos=1, minuto=22)

    mac("laboratorio-lista")
    mac("con-contrasena", metodos="publickey,password", minuto=31)
    mac("llave-mala", llave_ok=False, minuto=32)

    a_mano("laboratorio")
    a_mano("a02-micro-usb", kit="Jetson Nano Developer Kit (sin robot)", tarjeta="A02", etiqueta="945-13450-0000-000", camara="ninguna",
           conectores_csi=1, fuente="micro-usb", jumper_j48=False, microsd_gb=32, ventilador=False)
    a_mano("orin-nano", kit="Jetson Orin Nano Super Developer Kit", tarjeta="otra", etiqueta="945-13766-0005-000", camara="IMX219, 77°",
           conectores_csi=2, fuente="barril", jumper_j48=False, microsd_gb=128)

    # entrada/: lo del laboratorio, para que todo el Guiado corra antes de tocar tu Jetson
    e = KIT / "entrada"
    e.mkdir(exist_ok=True)
    shutil.copy(M / "a-mano" / "laboratorio.json", e / "a-mano.json")
    shutil.copy(M / "jetson" / "laboratorio-escritorio.txt", e / "antes-crudo.txt")
    shutil.copy(M / "jetson" / "laboratorio-lista.txt", e / "jetson-crudo.txt")
    shutil.copy(M / "carga" / "laboratorio-barril.txt", e / "carga-crudo.txt")
    shutil.copy(M / "mac" / "laboratorio-lista.txt", e / "mac-ssh.txt")
    print("muestras:", {d: len(list((M / d).glob("*.*"))) for d in ("jetson", "carga", "mac", "a-mano")})


if __name__ == "__main__":
    main()
