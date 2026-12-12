"""La receta de tu laptop: de la ficha de la estación 1 (entrada/equipo.json) a lo que hay que hacer, en orden, en qué
máquina y con qué comando exacto, y el .wslconfig que va en Windows. Pasos 2 y 3 del Guiado.

    python3 pipeline/receta.py                                   # con entrada/equipo.json → receta/RECETA.md, receta/wslconfig, receta/receta.json
    python3 pipeline/receta.py --muestra envy-rtx2060-maxq-win10 # con una ficha de mundo/muestras/fichas/: imprime y no escribe

Contrato (lo que revisa verificar.py):
- red(ficha, caso) -> "mirrored" | "nat". Por el build de Windows (ficha["windows"]["build"]), nunca por el nombre «22H2»:
  build >= MIRRORED_BUILD → "mirrored"; build >= GPU_WSL_BUILD → "nat"; menos → ValueError que diga «GPU_WSL_BUILD» y el build.
- wslconfig(ficha, caso) -> str. El .wslconfig, en ASCII y con «\\n», una llave por línea («llave=valor», sin espacios):
  [general] con instanceIdleTimeout=INSTANCE_IDLE_MS, y [wsl2] con networkingMode=mirrored (solo si red() dice "mirrored"; en
  NAT no se escribe la llave) y, solo si la mitad de ficha["ram_gib"] no llega a RAM_WSL_MIN_GB, memory=<n>GB con
  n = floor(ram_gib − RAM_WINDOWS_GB). Una sección sin llaves no se escribe. Entre secciones, una línea vacía.
- pasos(ficha, caso) -> list[dict]. Cada paso: {"id", "donde", "titulo", "comandos", "por_que"}, con donde en DONDE y los comandos
  de PLANTILLAS ya llenos (format(**valores())). El orden: driver (solo si el driver de la ficha es de una rama < DRIVER_MIN),
  wsl, llave, windows, sshd, reenvio (solo en NAT), ssh-config, copiar, docker, revisar, probar-ssh, carga, auditar.
- receta(ficha, caso, huella) -> dict con esquema, muestra, huella_equipo (el sha256 de equipo.json), gpu, driver, build, red,
  wslconfig (el texto) y pasos.
- markdown(r) -> str: RECETA.md, legible en el celular: un título por paso con su máquina, el porqué y los comandos.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mundo.comun import FICHA, MUESTRAS, RECETA, caso as leer_caso, escribir_json, escribir_texto, sha256_de  # noqa: E402

ESQUEMA = "gpu-casa/receta v1"
DONDE = {"windows": "Windows (PowerShell)", "windows-admin": "Windows (PowerShell como administrador)",
         "wsl": "WSL (Ubuntu, en la laptop)", "mac": "tu Mac"}
KIT_WIN = r"$HOME\Downloads\gpu-casa-entorno"        # donde queda el kit en la laptop (paso «wsl»)
KIT_WSL = "/mnt/c/Users/<tu-usuario-de-Windows>/Downloads/gpu-casa-entorno"
HOST = "laptop-dojo"

# Los comandos de cada paso, con huecos {…} que llena valores(). Dado: tú decides cuáles van y en qué orden (pasos()).
PLANTILLAS = {
    "driver": dict(donde="windows", titulo="El driver de NVIDIA, a la rama {DRIVER_MIN} o más nueva",
        por_que="Tu driver es el {driver} (rama {rama}). La imagen de vLLM de IA Privada 8 trae CUDA 13 y pide la rama {DRIVER_MIN}. "
                "El driver va solo en Windows: dentro de WSL no se instala ninguno.",
        comandos="# nvidia.com/Download: tu tarjeta ({gpu}), Windows, «Game Ready Driver». Instalar → Personalizada → «Instalación limpia». Reinicia.\n"
                 "nvidia-smi --query-gpu=name,driver_version --format=csv,noheader"),
    "wsl": dict(donde="windows-admin", titulo="WSL2 con {DISTRO}",
        por_que="El Linux donde van a vivir Docker, vLLM y PyTorch. Pide reiniciar la primera vez, y al abrir Ubuntu te pide un usuario "
                "y una contraseña de Linux (no tienen que ser los de Windows).",
        comandos="wsl --install -d {DISTRO}\n# reinicia si lo pide; abre «Ubuntu 24.04» desde Inicio y crea tu usuario\n"
                 "wsl --update\nwsl -l -v\n"
                 "cd $HOME\\Downloads\n"
                 "Invoke-WebRequest https://dojo.trueml.app/kits/gpu-casa-entorno.zip -OutFile gpu-casa-entorno.zip -UseBasicParsing\n"
                 "Expand-Archive gpu-casa-entorno.zip -DestinationPath ."),
    "llave": dict(donde="mac", titulo="Tu llave de SSH",
        por_que="La Mac va a entrar a la laptop con una llave, no con contraseña. La privada nunca sale de tu Mac; la pública "
                "(.pub) no es secreta: viaja por USB o por correo a la carpeta Descargas de la laptop.",
        comandos="ssh-keygen -t ed25519 -f ~/.ssh/{HOST} -C \"mac a {HOST}\"\ncat ~/.ssh/{HOST}.pub"),
    "windows": dict(donde="windows-admin", titulo="Windows: .wslconfig, firewall y energía",
        por_que="Un script que deja Windows como lo pide la rama: el .wslconfig de esta receta (red {red}), {firewall}, y la laptop sin "
                "suspenderse ni hibernar conectada a la corriente, ni al cerrar la tapa. Después se apaga WSL para que lea el .wslconfig.",
        comandos="cd {KIT_WIN}\\windows\n"
                 "powershell -ExecutionPolicy Bypass -File .\\preparar-windows.ps1 -Red {red} -Puerto {PUERTO_SSH} -InactivoMs {INSTANCE_IDLE_MS} -MemoriaGB {memoria_gb}\n"
                 "wsl --shutdown\n# espera 8 segundos: «wsl --list --running» tiene que decir que no hay nada corriendo"),
    "sshd": dict(donde="wsl", titulo="El sshd de WSL en el puerto {PUERTO_SSH}, solo con llave",
        por_que="La puerta por la que entra la Mac. El {PUERTO_SSH} porque el 22 es de Windows; sin contraseñas: solo entra quien tiene la llave privada.",
        comandos="bash {KIT_WSL}/wsl/sshd.sh /mnt/c/Users/<tu-usuario-de-Windows>/Downloads/{HOST}.pub\nhostname -I"),
    "reenvio": dict(donde="windows-admin", titulo="El reenvío de puerto (sin mirrored)",
        por_que="Tu Windows (build {build}) no tiene el modo mirrored: WSL vive detrás de Windows (NAT), con una IP propia que cambia en cada "
                "arranque. Windows reenvía su puerto {PUERTO_SSH} al de WSL. Se vuelve a correr cada vez que WSL arranca.",
        comandos="cd {KIT_WIN}\\windows\npowershell -ExecutionPolicy Bypass -File .\\reenvio.ps1 -Puerto {PUERTO_SSH}"),
    "ssh-config": dict(donde="mac", titulo="La laptop en tu ~/.ssh/config",
        por_que="Un nombre corto ({HOST}) en vez de usuario, IP, puerto y llave en cada comando. La IP es la de la laptop en tu red "
                "(ipconfig en Windows{ip_wsl}); si tu router la cambia, se cambia aquí.",
        comandos="cat >> ~/.ssh/config <<'EOF'\n\nHost {HOST}\n  HostName <IP de la laptop>\n  Port {PUERTO_SSH}\n  User <tu usuario de Linux>\n"
                 "  IdentityFile ~/.ssh/{HOST}\n  IdentitiesOnly yes\n  ServerAliveInterval 30\nEOF\nssh {HOST} 'uname -r && cat /etc/os-release | grep PRETTY'"),
    "copiar": dict(donde="mac", titulo="Los scripts de WSL, de la Mac a la laptop",
        por_que="Desde aquí todo se hace desde la Mac, por SSH: la Mac es el puesto de control.",
        comandos="ssh {HOST} 'mkdir -p ~/dojo'\nscp -r wsl {HOST}:~/dojo/"),
    "docker": dict(donde="mac", titulo="Docker Engine y el NVIDIA Container Toolkit, dentro de WSL",
        por_que="Docker Engine (no Docker Desktop) dentro de WSL, como lo piden IA Privada 7 y 8, y el Toolkit, que conecta la GPU a "
                "cada contenedor que pide --gpus. -t: el script pide tu contraseña de Linux (sudo).",
        comandos="ssh -t {HOST} 'bash ~/dojo/wsl/instalar.sh'\n"
                 "ssh {HOST} 'docker run --rm --gpus all ubuntu:24.04 nvidia-smi --query-gpu=name,driver_version --format=csv,noheader'"),
    "revisar": dict(donde="mac", titulo="La revisión: todo lo que pide la rama, leído en la laptop",
        por_que="Un script que solo lee: Ubuntu, WSL2, systemd, el driver, que no haya driver de Linux, Docker, el Toolkit, la GPU en un "
                "contenedor, la red, el .wslconfig, el sshd, la llave, el firewall y la energía. Pide sudo una vez (para sshd -T).",
        comandos="ssh -t {HOST} 'bash ~/dojo/wsl/revisar-entorno.sh'\nscp {HOST}:~/dojo/entorno-crudo.txt entrada/"),
    "probar-ssh": dict(donde="mac", titulo="La prueba desde la Mac: SSH, la GPU, el túnel y 2 minutos sin nadie",
        por_que="Lo que va a hacer IA Privada 7: entrar, pedir la GPU en un contenedor y abrir un túnel al puerto 8000. Y después 2 minutos "
                "sin ninguna sesión: si WSL se apaga, la segunda conexión falla. ≈ 3 min.",
        comandos="bash mac/probar-ssh.sh {HOST}"),
    "carga": dict(donde="mac", titulo="{CARGA_MIN} minutos de carga, con la temperatura anotada",
        por_que="La primera lectura de calor antes de la estación 4: nbody (un programa de ejemplo de NVIDIA) en un contenedor, y nvidia-smi "
                "anotando cada {MUESTREO_S} s, del lado de Windows y del de WSL. Con la laptop conectada y bien ventilada.",
        comandos="ssh {HOST} 'bash ~/dojo/wsl/carga.sh {CARGA_MIN} {MUESTREO_S}'\nscp {HOST}:~/dojo/calor-crudo.txt entrada/"),
    "auditar": dict(donde="mac", titulo="La auditoría, en tu Mac",
        por_que="Lo que leíste en la laptop contra esta receta: cada criterio en ✓, y la curva de calor.",
        comandos="python3 pipeline/revisar.py && python3 pipeline/calor.py\npython3 verificar.py"),
}
ORDEN = ["driver", "wsl", "llave", "windows", "sshd", "reenvio", "ssh-config", "copiar", "docker", "revisar", "probar-ssh", "carga", "auditar"]


def rama(driver: str) -> int:
    """«456.71» → 456: la rama es el número antes del punto."""
    return int(str(driver).split(".")[0])


def red(ficha: dict, caso: dict) -> str:
    b = ficha["windows"]["build"]
    if b >= caso["MIRRORED_BUILD"]:
        return "mirrored"
    if b >= caso["GPU_WSL_BUILD"]:
        return "nat"
    raise ValueError(f"Windows build {b}: la GPU en WSL2 pide el build {caso['GPU_WSL_BUILD']} (GPU_WSL_BUILD: Windows 10 21H2) o más nuevo. "
                     "Actualiza Windows antes de esta estación")


def memoria_gb(ficha: dict, caso: dict) -> int:
    """0 si la mitad de la RAM ya alcanza (WSL usa su omisión); si no, lo que le queda después de dejarle RAM_WINDOWS_GB a Windows."""
    if ficha["ram_gib"] / 2 >= caso["RAM_WSL_MIN_GB"]:
        return 0
    return math.floor(ficha["ram_gib"] - caso["RAM_WINDOWS_GB"])


def wslconfig(ficha: dict, caso: dict) -> str:
    wsl2 = []
    if red(ficha, caso) == "mirrored":
        wsl2.append("networkingMode=mirrored")
    m = memoria_gb(ficha, caso)
    if m:
        wsl2.append(f"memory={m}GB")
    secciones = [["[general]", f"instanceIdleTimeout={caso['INSTANCE_IDLE_MS']}"]]
    if wsl2:
        secciones.append(["[wsl2]"] + wsl2)
    return "\n\n".join("\n".join(s) for s in secciones) + "\n"


def valores(ficha: dict, caso: dict) -> dict:
    r = red(ficha, caso)
    return {**caso, "gpu": ficha["gpu"]["nombre"], "driver": ficha["gpu"]["driver"], "rama": rama(ficha["gpu"]["driver"]),
            "build": ficha["windows"]["build"], "red": r, "memoria_gb": memoria_gb(ficha, caso), "HOST": HOST,
            "KIT_WIN": KIT_WIN, "KIT_WSL": KIT_WSL,
            "firewall": "la regla del firewall de Hyper-V que deja entrar al puerto " + str(caso["PUERTO_SSH"]) if r == "mirrored"
                        else "la regla del firewall de Windows para el puerto " + str(caso["PUERTO_SSH"]),
            "ip_wsl": "; con mirrored, hostname -I en WSL da la misma" if r == "mirrored" else ""}


def pasos(ficha: dict, caso: dict) -> list[dict]:
    v = valores(ficha, caso)
    ids = [i for i in ORDEN
           if not (i == "driver" and rama(ficha["gpu"]["driver"]) >= caso["DRIVER_MIN"])
           and not (i == "reenvio" and v["red"] != "nat")]
    out = []
    for i in ids:
        p = PLANTILLAS[i]
        out.append({"id": i, "donde": p["donde"], "titulo": p["titulo"].format(**v), "comandos": p["comandos"].format(**v),
                    "por_que": p["por_que"].format(**v)})
    return out


def receta(ficha: dict, caso: dict, huella: str) -> dict:
    return {"esquema": ESQUEMA, "muestra": ficha["muestra"], "huella_equipo": huella, "gpu": ficha["gpu"]["nombre"],
            "driver": ficha["gpu"]["driver"], "build": ficha["windows"]["build"], "red": red(ficha, caso),
            "wslconfig": wslconfig(ficha, caso), "pasos": pasos(ficha, caso)}


def markdown(r: dict) -> str:
    de = "una MUESTRA del kit (no es tu laptop)" if r["muestra"] else "tu ficha"
    out = [f"# La receta de tu laptop · {r['gpu']}", "",
           f"De {de}: driver {r['driver']}, Windows build {r['build']}, red **{r['red']}**. Huella de equipo.json: {r['huella_equipo'][:12]}…", "",
           "## El .wslconfig (va en %UserProfile%\\.wslconfig; lo escribe preparar-windows.ps1)", "", "```ini", r["wslconfig"].rstrip(), "```", ""]
    for n, p in enumerate(r["pasos"], 1):
        out += [f"## {n}. {p['titulo']}", "", f"**Dónde:** {DONDE[p['donde']]}", "", p["por_que"], "", "```", p["comandos"], "```", ""]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--muestra", help="una ficha de mundo/muestras/fichas/ (sin .json): imprime y no escribe nada")
    a = ap.parse_args()
    p = MUESTRAS / "fichas" / f"{a.muestra}.json" if a.muestra else FICHA
    if not p.exists():
        sys.exit(f"✗ no está {p.relative_to(RAIZ)}" + ("" if a.muestra else ": copia aquí el equipo.json de la estación 1"))
    ficha = json.loads(p.read_text())
    try:
        r = receta(ficha, leer_caso(), sha256_de(p))
    except ValueError as e:
        sys.exit(f"✗ {e}")
    md = markdown(r)
    if a.muestra:
        print(md)
        return
    escribir_texto(RECETA / "wslconfig", r["wslconfig"])
    escribir_texto(RECETA / "RECETA.md", md)
    escribir_json(RECETA / "receta.json", r)
    print(md)
    print(f"✓ receta/RECETA.md, receta/wslconfig y receta/receta.json: {len(r['pasos'])} pasos, red {r['red']}")


if __name__ == "__main__":
    main()
