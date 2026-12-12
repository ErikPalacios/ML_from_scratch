"""Escribe las MUESTRAS del kit (kits/gpu-casa-entorno/mundo/muestras/) y la entrada de arranque (entrada/).

    python3 hacer_muestras.py

Nada de esto salió de una laptop: son capturas con la FORMA EXACTA de las que dejan wsl/revisar-entorno.sh, wsl/carga.sh y
mac/probar-ssh.sh, escritas aquí para que el Guiado corra antes de tener el equipo. Su cabecera dice «MUESTRA del kit». Los
números (temperaturas, GFLOP/s, uptime) son inventados a propósito y plausibles; los textos de error son los que publican las
herramientas (el de Docker sin Toolkit, el de nvidia-smi sin driver). Las fichas salen de las muestras de la estación 1, con su
propio ficha.py (kits/gpu-casa-identifica-solucion/pipeline/ficha.py).
"""
import copy
import json
import math
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "gpu-casa-entorno"
A1, A1S = SOL.parent / "gpu-casa-identifica", SOL.parent / "gpu-casa-identifica-solucion"
M = KIT / "mundo" / "muestras"
MUESTRA = "MUESTRA del kit: no es de ninguna laptop"
for d in ("fichas", "entorno", "mac", "calor"):
    shutil.rmtree(M / d, ignore_errors=True)
    (M / d).mkdir(parents=True)

# ---------------------------------------------------------------- fichas (con el ficha.py de la estación 1)
FICHAS = ["laboratorio-rtx2060", "laboratorio-rtx2060-al-dia", "envy-rtx2060-maxq-win10", "pavilion-gtx1660ti", "victus15-rtx2050"]
with tempfile.TemporaryDirectory() as d:
    shutil.copytree(A1, d, dirs_exist_ok=True)
    shutil.copytree(A1S / "pipeline", Path(d) / "pipeline", dirs_exist_ok=True)
    prog = ("import json, sys; sys.path[:0] = ['pipeline', '.']\nimport ficha as fc\nfrom mundo.comun import MUESTRAS, catalogo, sha256_de\n"
            "out = {}\nfor n in sys.argv[1:]:\n    p = MUESTRAS / f'{n}.txt'\n"
            "    out[n] = fc.armar_ficha(fc.leer_crudo(p), sha256_de(p), catalogo(), f'mundo/muestras/{n}.txt')\nprint(json.dumps(out))")
    fichas = json.loads(subprocess.run([sys.executable, "-c", prog, *FICHAS], cwd=d, capture_output=True, text=True, check=True).stdout)
viejo = copy.deepcopy(fichas["envy-rtx2060-maxq-win10"])          # una que no puede: Windows 10 1909, sin GPU en WSL
viejo["windows"].update(nombre="Windows 10 1909", version="1909", build=18363, ubr=2274)
viejo["fuente"]["archivo"] = "(hecha por hacer_muestras.py desde la ENVY: Windows 10 1909)"
fichas["envy-win10-1909"] = viejo
for n, f in fichas.items():
    (M / "fichas" / f"{n}.json").write_text(json.dumps(f, ensure_ascii=False, indent=2) + "\n")

# ---------------------------------------------------------------- entorno (wsl/revisar-entorno.sh)
SS = ["escucha LISTEN 0      4096         0.0.0.0:2222       0.0.0.0:*", "escucha LISTEN 0      4096            [::]:2222          [::]:*"]
SSHD_OK = ["port 2222", "permitrootlogin no", "pubkeyauthentication yes", "passwordauthentication no", "kbdinteractiveauthentication no"]
FW_OK = ["Name       : WSL-SSH", "Enabled    : True", "Direction  : Inbound", "Action     : Allow", "Protocol   : TCP", "LocalPorts : 2222"]
ES = "  ndice de configuracin de corriente alterna actual: {}\n  ndice de configuracin de corriente continua actual: {}"   # español, sin acentos
BASE = {
    "os-release": 'PRETTY_NAME="Ubuntu 24.04.3 LTS"\nVERSION_ID="24.04"',
    "kernel": "6.6.87.2-microsoft-standard-WSL2",
    "wsl-version": "Versin de WSL: 3.0.5.0\nVersin de kernel: 6.6.87.2-1\nVersin de WSLg: 1.0.71\nVersin de Windows: 10.0.26200.7462",
    "systemd": "systemd",
    "red": "mirrored\nip 192.168.1.84",
    "wslconfig": "archivo /mnt/c/Users/Profe/.wslconfig\n[general]\ninstanceIdleTimeout=-1\n\n[wsl2]\nnetworkingMode=mirrored",
    "nvidia-smi": "/usr/lib/wsl/lib/nvidia-smi\nNVIDIA GeForce RTX 2060, 6144 MiB, 7.5, 621.47",
    "libcuda": "libcuda.so\nlibcuda.so.1\nlibcuda.so.1.1\nnvidia-smi",
    "paquetes-nvidia": "(ninguno)",
    "docker": "server 29.10.2\nos Ubuntu 24.04.3 LTS\nruntimes io.containerd.runc.v2 nvidia runc ",
    "toolkit": "NVIDIA Container Toolkit CLI version 1.20.2",
    "gpu-en-contenedor": "NVIDIA GeForce RTX 2060, 621.47",
    "sshd": "\n".join(SS + SSHD_OK),
    "llaves": "700 /home/profe/.ssh\n600 /home/profe/.ssh/authorized_keys\nllaves 1",
    "firewall": "\n".join(FW_OK),
    "portproxy": "",
    "energia STANDBYIDLE": ES.format("0x00000000", "0x00000384"),
    "energia HIBERNATEIDLE": ES.format("0x00000000", "0x00002a30"),
    "energia LIDACTION": ES.format("0x00000000", "0x00000001"),
    "memoria": "               total        used        free      shared  buff/cache   available\nMem:            7896         912        6420           4         709        6984",
    "uptime": "1843.52 14520.33",
}
ENVY = {
    "red": "nat\nip 172.27.141.9", "wslconfig": "archivo /mnt/c/Users/ana/.wslconfig\n[general]\ninstanceIdleTimeout=-1",
    "wsl-version": "WSL version: 3.0.5.0\nKernel version: 6.6.87.2-1\nWSLg version: 1.0.71\nWindows version: 10.0.19045.6456",
    "nvidia-smi": "/usr/lib/wsl/lib/nvidia-smi\nNVIDIA GeForce RTX 2060 with Max-Q Design, 6144 MiB, 7.5, 581.57",
    "gpu-en-contenedor": "NVIDIA GeForce RTX 2060 with Max-Q Design, 581.57",
    "firewall": "(sin regla WSL-SSH de Hyper-V)",
    "portproxy": "\nListen on ipv4:             Connect to ipv4:\n\nAddress         Port        Address         Port\n--------------- ----------  --------------- ----------\n0.0.0.0         2222        172.27.141.9    2222",
    "llaves": "700 /home/ana/.ssh\n600 /home/ana/.ssh/authorized_keys\nllaves 1",
    "energia STANDBYIDLE": "  Current AC Power Setting Index: 0x00000000\n  Current DC Power Setting Index: 0x00000384",
    "energia HIBERNATEIDLE": "  Current AC Power Setting Index: 0x00000000\n  Current DC Power Setting Index: 0x00002a30",
    "energia LIDACTION": "  Current AC Power Setting Index: 0x00000000\n  Current DC Power Setting Index: 0x00000001",
}
ENTORNO = {
    "laboratorio-lista": ("OMEN-LAB", {}),
    "driver-linux": ("OMEN-LAB", {
        "paquetes-nvidia": "install ok installed nvidia-driver-550 550.163.01-0ubuntu0.24.04.1\ninstall ok installed nvidia-utils-550 550.163.01-0ubuntu0.24.04.1",
        "nvidia-smi": "/usr/bin/nvidia-smi\nNVIDIA-SMI has failed because it couldn't communicate with the NVIDIA driver. Make sure that the latest NVIDIA driver is installed and running.",
        "gpu-en-contenedor": "docker: Error response from daemon: failed to create task for container: failed to create shim task: OCI runtime create failed: "
                             "nvidia-container-cli: initialization error: nvml error: driver not loaded: unknown."}),
    "sin-toolkit": ("OMEN-LAB", {
        "toolkit": "(no hay nvidia-ctk)", "docker": "server 29.10.2\nos Ubuntu 24.04.3 LTS\nruntimes io.containerd.runc.v2 runc ",
        "gpu-en-contenedor": 'docker: Error response from daemon: could not select device driver "" with capabilities: [[gpu]].'}),
    "docker-desktop": ("OMEN-LAB", {"docker": "server 29.10.2\nos Docker Desktop\nruntimes io.containerd.runc.v2 nvidia runc ", "toolkit": "(no hay nvidia-ctk)"}),
    "envy-nat": ("ENVY-ANA", ENVY),
    "se-apaga": ("OMEN-LAB", {
        "wslconfig": "archivo /mnt/c/Users/Profe/.wslconfig\n[wsl2]\nnetworkingMode=mirrored",
        "energia STANDBYIDLE": ES.format("0x00000708", "0x00000384"), "energia HIBERNATEIDLE": ES.format("0x00002a30", "0x00002a30"),
        "energia LIDACTION": ES.format("0x00000001", "0x00000001")}),
    "driver-viejo": ("OMEN-LAB", {"nvidia-smi": "/usr/lib/wsl/lib/nvidia-smi\nNVIDIA GeForce RTX 2060, 6144 MiB, 7.5, 566.36",
                                  "gpu-en-contenedor": "NVIDIA GeForce RTX 2060, 566.36"}),
}
for n, (host, cambios) in ENTORNO.items():
    s = {**BASE, **cambios}
    t = [f"# entorno-crudo | revisar-entorno.sh v1 | 2026-12-12T18:40:11-06:00 | {host} | {MUESTRA}", ""]
    for k, v in s.items():
        t += [f"### {k}", v, ""]
    (M / "entorno" / f"{n}.txt").write_text("\n".join(t + ["### fin", ""]))

# ---------------------------------------------------------------- mac (mac/probar-ssh.sh)
def mac(host, red, gpu, despues):
    return "\n".join([
        f"# mac-ssh | probar-ssh.sh v1 | 2026-12-12T18:44:02-06:00 | host laptop-dojo | espera 120 s | {MUESTRA}", "",
        "### conexion", f"hostname {host}", f"usuario {'ana' if host == 'ENVY-ANA' else 'profe'}", f"red {red}", "uptime 1902.11", "[código 0]", "",
        "### gpu", gpu, "[código 0]", "", "### tunel", "http 200", "[código 0]", "",
        "### espera", "inicio 2026-12-12T18:44:31-06:00", "fin 2026-12-12T18:46:31-06:00", "[código 0]", "",
        "### despues", *despues, "", "### fin", ""])


OK2 = ["uptime 2031.40", "[código 0]"]
(M / "mac" / "laboratorio-lista.txt").write_text(mac("OMEN-LAB", "mirrored", "NVIDIA GeForce RTX 2060, 621.47", OK2))
(M / "mac" / "se-apaga.txt").write_text(mac("OMEN-LAB", "mirrored", "NVIDIA GeForce RTX 2060, 621.47",
                                            ["ssh: connect to host 192.168.1.84 port 2222: Connection refused", "[código 255]"]))
(M / "mac" / "envy-nat.txt").write_text(mac("ENVY-ANA", "nat", "NVIDIA GeForce RTX 2060 with Max-Q Design, 581.57", OK2))

# ---------------------------------------------------------------- calor (wsl/carga.sh)
INI = datetime(2026, 12, 12, 18, 50, 0)
CAB = ("timestamp, temperature.gpu, power.draw [W], clocks.sm [MHz], clocks.max.sm [MHz], utilization.gpu [%], pstate, "
       "clocks_event_reasons.hw_thermal_slowdown, clocks_event_reasons.sw_thermal_slowdown, clocks_event_reasons.sw_power_cap")
N, IT = 262144, 50


def calor(nombre, min_carga, t_max, reloj_fin, gf_ini, gf_fin, termico_desde=None):
    carga, fin_c = INI + timedelta(seconds=30), INI + timedelta(seconds=30 + min_carga * 60)
    win, wsl = [CAB], [CAB]
    t = INI
    while t < fin_c + timedelta(seconds=60):
        s = (t - carga).total_seconds()
        if t < carga:
            temp, pw, clk, util, ps, fr = 42 + (s > -10), 6.1 + (s % 3) / 10, 300, 0, "P8", (False, False, False)
        elif t < fin_c:
            x = 1 - math.exp(-s / 70)
            temp = round(42 + (t_max - 42) * x)
            avance = s / (min_carga * 60)
            clk = round((1680 - (1680 - reloj_fin) * avance ** 1.5) / 15) * 15
            pw = round(81.5 - 6 * avance ** 2 + (s % 7) / 10, 2)
            util, ps = 99 - int(s) % 3, "P0"
            th = termico_desde is not None and s >= termico_desde * 60
            fr = (False, th, not th)
        else:
            temp, pw, clk, util, ps, fr = round(t_max - 22 * (1 - math.exp(-(t - fin_c).total_seconds() / 20))), 8.4, 435, 0, "P8", (False, False, False)
        flags = ", ".join("Active" if f else "Not Active" for f in fr)
        ts = t.strftime("%Y/%m/%d %H:%M:%S") + f".{(int(s * 37) % 900) + 100:03d}"
        win.append(f"{ts}, {temp}, {pw:.2f} W, {clk} MHz, 2100 MHz, {util} %, {ps}, {flags}")
        wsl.append(f"{ts}, {temp}, {pw:.2f} W, {clk} MHz, 2100 MHz, [N/A], {ps}, {flags}")
        t += timedelta(seconds=5)
    nb, n, ts = [], 0, carga
    while ts < fin_c:
        n += 1
        av = (ts - carga).total_seconds() / (min_carga * 60)
        g = round(gf_ini - (gf_ini - gf_fin) * av ** 1.5 + (n % 3) * 3.1, 3)
        ms = N * N * IT * 20 / (g * 1e9) * 1000
        nb += [f"=== corrida {n} · {ts.isoformat()}-06:00", f"{N} bodies, total time for {IT} iterations: {ms:.3f} ms",
               f"= {g / 20:.3f} billion interactions per second", f"= {g:.3f} single-precision GFLOP/s at 20 flops per interaction"]
        ts += timedelta(milliseconds=ms + 1600)
    fases = [f"reposo {INI.isoformat()}-06:00", f"carga {carga.isoformat()}-06:00", f"fin-carga {ts.isoformat(timespec='seconds')}-06:00",
             f"fin {(ts + timedelta(seconds=60)).isoformat(timespec='seconds')}-06:00"]
    texto = [f"# calor-crudo | carga.sh v1 | {(ts + timedelta(seconds=60)).isoformat(timespec='seconds')}-06:00 | OMEN-LAB | {min_carga} min cada 5 s | {MUESTRA}", "",
             "### fases", *fases, "", "### windows", *win, "", "### wsl", *wsl, "", "### nbody", *nb, "", "### fin", ""]
    (M / "calor" / f"{nombre}.txt").write_text("\n".join(texto))


calor("laboratorio-estable", 5, 79, 1590, 2410, 2352)
calor("frena", 5, 88, 1260, 2410, 1880, termico_desde=2.5)
calor("corta", 1, 71, 1650, 2410, 2400)

# ---------------------------------------------------------------- la entrada de arranque: el laboratorio
E = KIT / "entrada"
shutil.rmtree(E, ignore_errors=True)
E.mkdir()
shutil.copy(M / "fichas" / "laboratorio-rtx2060.json", E / "equipo.json")
shutil.copy(M / "entorno" / "laboratorio-lista.txt", E / "entorno-crudo.txt")
shutil.copy(M / "mac" / "laboratorio-lista.txt", E / "mac-ssh.txt")
shutil.copy(M / "calor" / "laboratorio-estable.txt", E / "calor-crudo.txt")
print("muestras:", {d: len(list((M / d).iterdir())) for d in ("fichas", "entorno", "mac", "calor")}, "· entrada/ = el laboratorio")
