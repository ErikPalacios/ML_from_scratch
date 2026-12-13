"""Escribe las muestras de la estación 5 (kits/borde-contenedor/mundo/muestras/) y las copia a entrada/.

    python3 hacer_muestras.py

Dos clases de archivos, y cada uno lo dice:
- REALES, de la Mac (reales/: los dejó probar-jetson.sh corriendo de verdad en esta Mac): construir*.txt, imagen.json,
  mac-arranque.txt, mac-runtime.txt, respaldo.txt, registro*.txt, viejo.txt, mandar-dind.txt. Se copian tal cual, salvo dos
  cosas de la Mac de prueba (limpia_real()): la carpeta temporal de probar-jetson.sh pasa a ser ~/dojo-b5 (donde la persona
  arma su contexto y su respaldo) y el nombre de esa Mac en la primera línea («| host …») pasa a «tu-mac». Nada más cambia.
- MUESTRAS de la Jetson (la primera línea dice «MUESTRA del kit»): NADA de esto es una medición. preparar.txt, mandar.txt y
  jalar.txt copian la forma de sus scripts (y de las salidas reales del Docker 20.10 de viejo.txt); arranque-*.txt y
  sobrecosto*.txt salen de las PLANTILLAS (falsa/plantillas/: lo que dejaron correr.sh, arranque.py y camara.py de verdad con la
  Jetson falsa), con los números de la Jetson cambiados por cifras plausibles: construir el engine en ≈ 7.4 min (dentro de los 4–8 que estima la estación 2: ahí tampoco se midió),
  los FPS sostenidos de la estación 4 (18.8 en 5W), su memoria libre, la compute capability 5.3, TensorRT 8.2.1.8.
- estacion4/decision.json: la que deja la solución de la estación 4 con sus muestras (se corre aquí mismo).
- variantes/: imagen-amd64.json, imagen-engine.json (salen de la imagen.json REAL, cambiadas a propósito), arranque-2-sin-volumen.txt
  y sobrecosto-oom.txt (de las muestras, cambiadas a propósito).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-contenedor"
LAB = KIT / "mundo" / "muestras" / "laboratorio"
VAR = KIT / "mundo" / "muestras" / "variantes"
REALES = SOL / "reales"
PLANT = SOL / "falsa" / "plantillas"
HOST = "jetson-dojo"
MUESTRA = "MUESTRA del kit"
L4T = "# R32 (release), REVISION: 7.1, GCID: 29818004, BOARD: t210ref, EABI: aarch64, DATE: Sat Feb 19 17:05:08 UTC 2022"
TARJETA = "NVIDIA Jetson Nano Developer Kit"
TRT = "8.2.1.8"
CC = "5.3"
DOCKER = "20.10.21"                     # la última de Ubuntu 18.04 (bionic), la del Docker viejo que se probó en la Mac
CASA = "/home/dojo/dojo/contenedor"
REAL_N = ("construir", "construir-sin-cache", "construir-amd64", "construir-actualizacion", "mac-arranque", "mac-runtime", "respaldo", "registro",
          "registro-actualizacion", "viejo", "mandar-dind")

spec = importlib.util.spec_from_file_location("arranque", KIT / "imagen" / "arranque.py")
arranque = importlib.util.module_from_spec(spec)
spec.loader.exec_module(arranque)


def fecha(hh: str) -> str:
    return f"2026-12-13T{hh}-06:00"


def utc(hh: str) -> str:
    """La misma hora en UTC, como la escribe arranque.py dentro del contenedor (sin zona: UTC)."""
    h, m, sg = map(int, hh.split(":"))
    return f"2026-12-13T{h + 6:02d}:{m:02d}:{sg:02d}+00:00"


def falso_sha(texto: str) -> str:
    return hashlib.sha256(("MUESTRA " + texto).encode()).hexdigest()


def leer_env() -> dict:
    out = {}
    for l in (KIT / "caso.env").read_text().splitlines():
        l = l.split("#", 1)[0].strip()
        if "=" in l:
            k, v = l.split("=", 1)
            out[k.strip()] = v.strip()
    return out


C = leer_env()


# ---------------------------------------------------------------- lo que viene de las reales
def imagen_real() -> dict:
    return json.loads((REALES / "imagen.json").read_text())


def etiqueta() -> str:
    return imagen_real()["imagen"]["etiqueta"].rsplit(":", 1)[1]


def host_mac() -> str:
    """El nombre de la Mac en las capturas del kit: «tu-mac» (el de la Mac de prueba no viaja; ver limpia_real())."""
    return "tu-mac"


def limpia_real(texto: str) -> str:
    """Una captura REAL como la vería la persona: la carpeta temporal de probar-jetson.sh (la de reales/respaldo.txt, que
    termina en /respaldo/…) pasa a ~/dojo-b5, y el nombre de la Mac de prueba («| host …» de la primera línea), a «tu-mac»."""
    prueba = re.search(r"^archivo (\S+)/respaldo/", (REALES / "respaldo.txt").read_text(), re.M).group(1)
    texto = texto.replace(prueba + "/", "~/dojo-b5/").replace(prueba, "~/dojo-b5")
    lineas = texto.split("\n")
    lineas[0] = re.sub(r"\| host \S+$", "| host tu-mac", lineas[0])
    return "\n".join(lineas)


def ip_registro() -> str:
    m = re.search(r"^ip_mac (\S+)$", (REALES / "registro.txt").read_text(), re.M)
    return f"{m.group(1)}:{C['REGISTRO_PUERTO']}"


# ---------------------------------------------------------------- preparar.sh
def preparar() -> str:
    csvs = sorted((KIT / "mundo" / "csv-jetpack461").glob("*.csv"))
    ls = [f"-rw-r--r-- 1 root root {p.stat().st_size:>5} Feb 19  2022 {p.name}" for p in csvs]
    bloques = []
    for p in csvs:
        filas = [l for l in p.read_text().splitlines() if l.strip()]
        tipos = {}
        for l in filas:
            t = l.split(",", 1)[0]
            tipos[t] = tipos.get(t, 0) + 1
        bloques.append(f"== {p.name}: {len(filas)} líneas ({' · '.join(f'{k} {v}' for k, v in sorted(tipos.items()))})")
        bloques += filas[:3]
    revisar = ["✓ docker: " + DOCKER, "✓ el runtime nvidia está en docker info", "✓ dojo está en el grupo docker"]
    for n in ("l4t", "cuda", "cudnn", "tensorrt"):
        revisar.append(f"✓ {n}.csv ({len([l for l in (KIT / 'mundo' / 'csv-jetpack461' / f'{n}.csv').read_text().splitlines() if l.strip()])} líneas)")
    revisar += ["✓ nvargus-daemon activo", "✓ estación 3 en ~/dojo/camara/",
                "✓ disco: 36552 MB libres en / (la imagen descomprimida ≈ 0.8–1.1 GB)", "problemas 0"]
    daemon = (KIT / "mundo" / "daemon-json-jetpack461.json").read_text().rstrip("\n")
    return "\n".join([
        f"# preparar | preparar.sh v1 | {MUESTRA} | {fecha('09:40:12')} | host {HOST}", "",
        "### l4t", L4T, "Linux 4.9.253-tegra aarch64",
        "### version", f"cliente {DOCKER} (API 1.41)", f"servidor {DOCKER} (API 1.41, linux/arm64)",
        "### info", f"Server Version: {DOCKER}", "Storage Driver: overlay2", "Cgroup Driver: cgroupfs", "Cgroup Version: 1",
        "Runtimes: io.containerd.runc.v2 io.containerd.runtime.v1.linux nvidia runc", "Default Runtime: runc",
        "Docker Root Dir: /var/lib/docker", "Insecure Registries:", "127.0.0.0/8",
        "### grupos", "uid=1000(dojo) gid=1000(dojo) groups=1000(dojo),4(adm),24(cdrom),27(sudo),29(audio),30(dip),44(video),46(plugdev),"
                     "116(i2c),118(lpadmin),126(sambashare),998(gpio),999(docker)",
        "### csv", "total 20", *ls, *bloques,
        "### paquetes", "docker.io 20.10.21-0ubuntu1~18.04.3", "no está: docker-ce", "nvidia-docker2 2.8.0-1",
        "nvidia-container-runtime 3.7.0-1", "nvidia-container-toolkit 1.7.0-1", "libnvidia-container0 0.10.0+jetpack",
        "libnvidia-container-tools 1.7.0-1", "nvidia-container-csv-cuda 10.2.460-1", "nvidia-container-csv-cudnn 8.2.1.32-1+cuda10.2",
        "nvidia-container-csv-tensorrt 8.2.1.8-1+cuda10.2", "nvidia-container-csv-visionworks 1.6.0.501", "python3-libnvinfer 8.2.1-1+cuda10.2",
        "### daemon-json", daemon,
        "### argus", "nvargus-daemon active", "srwxrwxrwx 1 root root 0 Dec 13 09:02 /tmp/argus_socket",
        "### disco", "/dev/mmcblk0p1   59G   20G   36G  36% /", "docker /var/lib/docker · imágenes: ",
        "### memoria", "MemTotal:        4050944 kB", "MemAvailable:    3358720 kB", "SwapTotal:       2025472 kB", "SwapFree:        2025472 kB",
        "### revisar", *revisar, "### fin", ""])


# ---------------------------------------------------------------- mandar.sh y jalar.sh (forma de las reales del Docker 20.10)
def mandar() -> str:
    real = (REALES / "mandar-dind.txt").read_text()
    img = imagen_real()["imagen"]
    gz = int(re.search(r"^bytes_gz (\d+)$", real, re.M).group(1))
    alla_bytes = re.search(r"^bytes (\d+)$", real, re.M).group(1)
    seg = 96.42
    return "\n".join([
        f"# mandar | mandar.sh v1 | {MUESTRA} | {fecha('09:47:30')} | host {host_mac()}", "",
        "### destino", f"jetson {HOST}", f"docker {DOCKER} linux/arm64", "/dev/mmcblk0p1   59G   20G   36G  36% /",
        "### comando", f"docker save --platform linux/arm64 {C['IMAGEN']}:{etiqueta()} | gzip -1 | ssh {HOST} 'gunzip | docker load'",
        "### load", f"Loaded image: {C['IMAGEN']}:{etiqueta()}", "codigo 0", f"bytes_gz {gz}", f"segundos {seg}",
        f"mb_s {round(gz / 1e6 / seg, 1)}",
        "### alla", f"id {img['config_id']}", "arquitectura linux/arm64", f"bytes {alla_bytes}",
        f"esperado {img['config_id']}", "igual si", "### fin", ""])


def jalar() -> str:
    viejo = (REALES / "viejo.txt").read_text()
    bloque = viejo.split("### jalar\n", 1)[1].split("### ", 1)[0].splitlines()
    capas = [l for l in bloque if re.match(r"^[0-9a-f]{12}: ", l) and "Pulling from" not in l]
    ref = f"{ip_registro()}/{C['IMAGEN']}:{etiqueta()}"
    digest = [l for l in bloque if l.startswith("Digest:")][0]
    img = imagen_real()["imagen"]
    return "\n".join([
        f"# jalar | jalar.sh v1 | {MUESTRA} | {fecha('10:05:02')} | host {HOST}", "",
        "### docker", f"docker {DOCKER} linux/arm64", "Insecure Registries:", ip_registro(), "127.0.0.0/8",
        "### pull", f"docker pull {ref}", f"{etiqueta()}: Pulling from {C['IMAGEN']}", *capas, digest,
        f"Status: Downloaded newer image for {ref}", ref, "codigo 0", "segundos 88.37",
        "### imagen", f"etiqueta {C['IMAGEN']}:{etiqueta()}", f"id {img['config_id']}", "arquitectura linux/arm64",
        f"bytes {re.search(r'^bytes (\d+)$', (REALES / 'mandar-dind.txt').read_text(), re.M).group(1)}", "### fin", ""])


# ---------------------------------------------------------------- las plantillas de correr.sh → la Jetson
def comando(nombre: str, extra: list[str], despues: str) -> str:
    """El «docker run» que escribe correr.sh en la Jetson, en el orden de sus ARGS (printf %q)."""
    args = ["--name", C["CONTENEDOR"], "--init", "--network", "host", "-v", f"{CASA}/capturas:/capturas"] + extra
    return "docker run " + " ".join(a.replace(" ", "\\ ") for a in args) + f" {C['IMAGEN']}:{etiqueta()} {despues}"


def flags(runtime=True, volumen=True, memoria=None) -> list[str]:
    f = (["--runtime", "nvidia"] if runtime else []) + (["-v", f"{C['VOLUMEN']}:/motores"] if volumen else [])
    f += ["-v", "/tmp/argus_socket:/tmp/argus_socket", "--ipc=host", "--cap-add", "SYS_PTRACE",
          "-v", "/etc/nv_tegra_release:/etc/nv_tegra_release:ro", "-e", f"DOJO_TARJETA={TARJETA}"]
    return f + (["--memory", f"{memoria}m"] if memoria else [])


def llave() -> tuple[str, list[str]]:
    onnx = json.loads((REALES / "imagen.json").read_text())
    t = (PLANT / "arranque-1.txt").read_text()
    onnx_sha = re.search(r"^onnx_sha256 (\S+)$", t, re.M).group(1)
    return arranque.llave_engine(onnx_sha, {"version": TRT, "cc": CC, "tarjeta": TARJETA},
                                 {k: C[k] for k in ("LADO", "PRECISION", "WORKSPACE_MIB")})


def progreso(seg: float, fps: float, top: str, p: float, vv: str) -> list[str]:
    out = []
    for t in range(0, int(seg), 5):          # camara.py avisa en el primer cuadro y luego cada 5 s
        i = max(1, int(t * fps))
        out.append(f"  {i} cuadros · {t:.0f} s · {(i / t if t else fps * 0.4):.1f} FPS · último: {top} {p:.2f} → {vv}")
    return out


def resumen(cuadros: int, seg: float, espera: float, pre: float, inf: float, pos: float, ok: int, dud: int) -> list[str]:
    return [f"cuadros {cuadros}", f"segundos {seg:.2f}", f"fps_punta {cuadros / seg:.2f}", f"espera_ms_media {espera:.2f}",
            f"pre_ms_media {pre:.2f}", f"inf_ms_media {inf:.2f}", f"pos_ms_media {pos:.2f}", f"total_ms_media {pre + inf + pos:.2f}",
            f"veredictos ok={ok} no=0 dudoso={dud}", "interrumpido no"]


def jetsonizar(nombre: str, hora: str, *, runtime=True, volumen=True, memoria=None, segundos=20, numeros: dict, memoria_sec=None,
               camara=None, progreso_lineas=None) -> str:
    """Una plantilla de correr.sh (Jetson falsa) → la misma captura como la dejaría la Jetson (MUESTRA)."""
    k, partes = llave()
    l12 = k[:12]
    eng_sha = falso_sha(f"engine {l12}")
    t = (PLANT / f"{nombre}.txt").read_text().splitlines()
    out, sec = [], None
    globales = {"tarjeta": TARJETA, "compute_capability": CC, "l4t": L4T, "engine_sha256": eng_sha,
                "ruta": f"/motores/resnet50-fp16-{l12}.engine", "meta": f"/motores/resnet50-fp16-{l12}.json",
                "engine_ruta": f"/motores/resnet50-fp16-{l12}.engine"}
    for linea in t:
        if linea.startswith("# correr |"):
            out.append(f"# correr | correr.sh v1 | {nombre} | {MUESTRA} | {fecha(hora)} | host {HOST}")
            continue
        if linea.startswith("# arranque |"):
            out.append(f"# arranque | arranque.py v1 | {utc(hora)} | host {HOST}")
            continue
        if linea.startswith("### "):
            sec = linea[4:]
            out.append(linea)
            continue
        if sec == "comando" and linea.startswith("docker run"):
            out.append(comando(nombre, flags(runtime, volumen, memoria), "--fuente camara --segundos " + str(segundos)))
            continue
        if sec == "pipeline":
            if linea.startswith("/usr/bin/python3"):
                out.append(re.sub(r"resnet50-fp16-[0-9a-f]{12}", f"resnet50-fp16-{l12}", linea).replace("--segundos 4.0", f"--segundos {float(segundos)}"))
                out += progreso_lineas or []
            continue
        if sec == "memoria" and memoria_sec is not None:
            continue
        if sec == "camara" and camara is not None:
            continue
        clave, _, valor = linea.strip().partition(" ")
        indent = linea[:len(linea) - len(linea.lstrip())]
        if sec == "gpu" and linea.startswith("cuda_dispositivos"):
            out.append("cuda_dispositivos 1 (cudaGetDeviceCount: 0 no error)")
        elif sec == "gpu" and clave == "tensorrt" and valor.startswith("8.2"):
            out.append(f"tensorrt {TRT} (/usr/lib/python3.6/dist-packages/tensorrt)")
        elif sec == "engine" and clave == "llave":
            out.append(f"llave {k}")
        elif sec == "engine" and linea.startswith("  ") and "=" in linea:
            n = linea.strip().split("=", 1)[0]
            out.append("  " + [p for p in partes if p.startswith(n + "=")][0])
        elif sec == "engine" and clave == "en_el_volumen" and valor != "(vacío)":
            out.append(f"en_el_volumen resnet50-fp16-{l12}.engine")
        elif sec == "arranque" and clave == "llave":
            out.append(f"llave {l12}")
        elif sec == "docker" and clave in ("imagen", "etiqueta", "runtime", "volumen", "memoria"):
            out.append({"imagen": f"imagen {imagen_real()['imagen']['config_id']}", "etiqueta": f"etiqueta {C['IMAGEN']}:{etiqueta()}",
                        "runtime": f"runtime {'nvidia' if runtime else 'runc'}",
                        "volumen": f"volumen {C['VOLUMEN']} resnet50-fp16-{l12}.engine resnet50-fp16-{l12}.json " if volumen else "volumen ninguno",
                        "memoria": f"memoria {memoria or 'sin límite'}"}[clave])
        elif (sec, clave) in numeros:
            out.append(f"{indent}{clave} {numeros[(sec, clave)]}")
        elif clave in globales:
            out.append(f"{indent}{clave} {globales[clave]}")
        else:
            out.append(linea)
    # la memoria y el resumen de la cámara de la Jetson, en su lugar (o antes de «### fin» si la plantilla no los tenía)
    for nombre_sec, lineas in (("memoria", memoria_sec), ("camara", camara)):
        if lineas is None:
            continue
        h = "### " + nombre_sec
        if h in out:
            i = out.index(h) + 1
        else:
            i = out.index("### fin")
            out.insert(i, h)
            i += 1
        out[i:i] = lineas
    return "\n".join(out) + "\n"


def memoria(n, disp, nvmap, uso, pico, limite=None) -> list[str]:
    return [f"muestras {n}", f"memavailable_min_mb {disp}", f"nvmap_max_mb {nvmap}",
            f"cgroup /sys/fs/cgroup/memory/docker/{falso_sha(str(n) + str(pico))}", f"cgroup_uso_max_mb {uso}", f"cgroup_pico_mb {pico}",
            f"cgroup_limite_mb {limite or 'sin límite'}"]


FUERA = resumen(1128, 60.01, 2.90, 3.02, 46.90, 0.45, 1123, 5)
DENTRO = resumen(1122, 60.02, 3.01, 3.05, 47.02, 0.46, 1117, 5)


def arranques() -> dict[str, str]:
    a1 = jetsonizar("arranque-1", "09:52:10", numeros={("engine", "memavailable_mb"): 3279, ("construido", "s_construir"): 441.82,
                                                        ("construido", "bytes"): 49208516, ("cargar", "s_cargar"): 3.14,
                                                        ("arranque", "s_construir"): 441.82, ("arranque", "s_cargar"): 3.14,
                                                        ("arranque", "s_arranque"): 446.53, ("docker", "segundos"): 468.21,
                                                        ("docker", "codigo"): 0},
                    memoria_sec=memoria(468, 683, 1187, 1238, 1243), camara=resumen(371, 20.02, 2.95, 3.04, 46.95, 0.45, 368, 3),
                    progreso_lineas=progreso(20, 18.5, "Milk", 0.91, "ok") + ["✓ 371 cuadros en 20.0 s · 18.5 FPS de punta a punta · pre 3.0 · inf 47.0 · pos 0.5 ms (medias) → /capturas/correr-camara-vic-contenedor.txt"])
    a2 = jetsonizar("arranque-2", "10:00:41", numeros={("engine", "s_construir_entonces"): 441.82,
                                                        ("engine", "construido_el"): "2026-12-13T15:59:37+00:00",
                                                        ("cargar", "s_cargar"): 3.08, ("arranque", "s_cargar"): 3.08,
                                                        ("arranque", "s_arranque"): 4.71, ("docker", "segundos"): 26.38},
                    memoria_sec=memoria(26, 2203, 214, 801, 806), camara=resumen(372, 20.01, 2.93, 3.03, 46.92, 0.45, 369, 3),
                    progreso_lineas=progreso(20, 18.6, "Milk", 0.92, "ok") + ["✓ 372 cuadros en 20.0 s · 18.6 FPS de punta a punta · pre 3.0 · inf 46.9 · pos 0.5 ms (medias) → /capturas/correr-camara-vic-contenedor.txt"])
    sin = jetsonizar("arranque-sin-runtime", "10:01:20", runtime=False, numeros={("docker", "segundos"): 1.21})
    return {"arranque-1": a1, "arranque-2": a2, "arranque-sin-runtime": sin}


def sobrecosto(dentro: list[str], dmem: list[str], codigo="0", oom="no", mem=None) -> str:
    mem = mem or C["MEMORIA_PRUEBA_MB"]
    return "\n".join([
        f"# sobrecosto | sobrecosto.sh v1 | {MUESTRA} | {fecha('10:12:44')} | host {HOST}", "",
        "### config", "segundos 60", f"pre {C['PRE_BANDA']}", f"orden {C['ORDEN_BANDA']}", "lector tubo", f"memoria_mb {mem}",
        "### fuera", "codigo 0", *FUERA,
        "### fuera-memoria", "muestras 61", "memavailable_min_mb 2236", "nvmap_max_mb 212", "cgroup (sin contenedor)",
        "cgroup_uso_max_mb ?", "cgroup_pico_mb ?", "cgroup_limite_mb sin límite",
        "### dentro", f"codigo {codigo}", f"oom {oom}", f"memoria {mem}", *dentro,
        "### dentro-memoria", *dmem, "### fin", ""])


def sobrecosto_dentro(mem, dmem, camara) -> str:
    return jetsonizar("sobrecosto-dentro", "10:13:50", memoria=mem, segundos=60,
                      numeros={("arranque", "s_arranque"): 4.69, ("cargar", "s_cargar"): 3.07, ("arranque", "s_cargar"): 3.07,
                               ("docker", "segundos"): 66.12, ("engine", "s_construir_entonces"): 441.82,
                               ("engine", "construido_el"): "2026-12-13T15:59:37+00:00"},
                      memoria_sec=dmem, camara=camara, progreso_lineas=progreso(60, 18.7, "Milk", 0.90, "ok")
                      + ["✓ 1122 cuadros en 60.0 s · 18.7 FPS de punta a punta · pre 3.0 · inf 47.0 · pos 0.5 ms (medias) → /capturas/correr-camara-vic-contenedor.txt"])


# ---------------------------------------------------------------- la estación 4 y las variantes
def decision_b4() -> dict:
    b4, b4s = SOL.parent / "borde-memoria", SOL.parent / "borde-memoria-solucion"
    with tempfile.TemporaryDirectory() as tmp:
        k = Path(tmp) / "k"
        shutil.copytree(b4, k, ignore=shutil.ignore_patterns(".taller", "__pycache__", ".respaldo", "pipeline"))
        shutil.copytree(b4s / "pipeline", k / "pipeline")
        for s in ("registro", "presupuesto", "swap", "energia"):
            subprocess.run([sys.executable, f"pipeline/{s}.py"], cwd=k, check=True, capture_output=True, text=True)
        return json.loads((k / "decision.json").read_text())


def variantes_imagen() -> None:
    img = imagen_real()
    a = json.loads(json.dumps(img))
    a["real"] = False
    a["variante"] = "la misma imagen construida con --platform linux/amd64 (cambiada a propósito: l4t-base no existe para amd64)"
    a["imagen"]["arquitectura"] = "amd64"
    (VAR / "imagen-amd64.json").write_text(json.dumps(a, ensure_ascii=False, indent=2) + "\n")
    e = json.loads(json.dumps(img))
    e["real"] = False
    e["variante"] = "el Dockerfile copia un engine hecho en otra máquina (cambiada a propósito)"
    e["sospechosos"] = sorted(e["sospechosos"] + ["/opt/dojo/modelo/resnet50-fp16.engine"])
    e["capas"].insert(len(e["capas"]) - 10, {"n": 0, "bytes": 49213440, "creada_por": "COPY resnet50-fp16.engine /opt/dojo/modelo/ # buildkit",
                                              "de_la_base": False})
    for i, c in enumerate(e["capas"]):
        c["n"] = i
    e["imagen"]["bytes"] += 49213440
    e["imagen"]["capas"] += 1
    (VAR / "imagen-engine.json").write_text(json.dumps(e, ensure_ascii=False, indent=2) + "\n")


def main() -> None:
    faltan = [n for n in (*REAL_N, "imagen") if not (REALES / (n + (".json" if n == "imagen" else ".txt"))).exists()]
    if faltan:
        sys.exit(f"✗ faltan reales/{faltan}: corre antes bash probar-jetson.sh <carpeta> <A4>")
    for d in (LAB, VAR):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    for n in REAL_N:
        (LAB / f"{n}.txt").write_text(limpia_real((REALES / f"{n}.txt").read_text()))
    (LAB / "imagen.json").write_text(limpia_real((REALES / "imagen.json").read_text()))
    (LAB / "estacion4").mkdir()
    d4 = decision_b4()
    (LAB / "estacion4" / "decision.json").write_text(json.dumps(d4, ensure_ascii=False, indent=2) + "\n")
    (LAB / "preparar.txt").write_text(preparar())
    (LAB / "mandar.txt").write_text(mandar())
    (LAB / "jalar.txt").write_text(jalar())
    for n, t in arranques().items():
        (LAB / f"{n}.txt").write_text(t)
    mem = C["MEMORIA_PRUEBA_MB"]
    dmem = memoria(66, 2198, 216, 806, 812, mem)
    (LAB / "sobrecosto-dentro.txt").write_text(sobrecosto_dentro(mem, dmem, DENTRO))
    (LAB / "sobrecosto.txt").write_text(sobrecosto(DENTRO, dmem))
    # variantes
    variantes_imagen()
    a2 = (LAB / "arranque-2.txt").read_text()
    a1 = (LAB / "arranque-1.txt").read_text()
    sv = a1.replace("| arranque-1 |", "| arranque-2 |").replace(f"-v {C['VOLUMEN']}:/motores ", "")
    sv = re.sub(r"^volumen .*$", "volumen ninguno", sv, flags=re.M)
    (VAR / "arranque-2-sin-volumen.txt").write_text(sv)
    oom_mem = memoria(9, 2421, 214, 512, 512, 512)
    oom = sobrecosto(resumen(141, 7.52, 3.0, 3.05, 47.0, 0.46, 139, 2)[:2] + ["fps_punta 18.75"] + resumen(141, 7.52, 3.0, 3.05, 47.0, 0.46, 139, 2)[3:-1]
                     + ["interrumpido si"], oom_mem, codigo="137", oom="si", mem=512)
    (VAR / "sobrecosto-oom.txt").write_text(oom)
    assert a2  # (arranque-2 queda en el laboratorio)
    # entrada/ = el laboratorio (como si fueran tuyas): lo que tu Mac y tu Jetson van a reemplazar
    ent = KIT / "entrada"
    for p in list(ent.glob("*.txt")) + list(ent.glob("*.json")):
        p.unlink()
    for p in LAB.iterdir():
        if p.is_file():
            shutil.copy2(p, ent / p.name)
    (ent / "estacion4").mkdir(exist_ok=True)
    shutil.copy2(LAB / "estacion4" / "decision.json", ent / "estacion4" / "decision.json")
    n_lab = len([p for p in LAB.rglob("*") if p.is_file()])
    print(f"✓ {n_lab} archivos en mundo/muestras/laboratorio/ ({len(REAL_N) + 1} REALES de la Mac) · {len(list(VAR.iterdir()))} variantes · "
          "copiados a entrada/")


if __name__ == "__main__":
    main()
