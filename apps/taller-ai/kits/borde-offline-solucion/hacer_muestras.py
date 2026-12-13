"""Escribe las capturas del kit (kits/borde-offline/entrada/ y mundo/muestras/): las REALES de la Mac (reales/, lo que dejaron
mac/construir.sh y mac/probar-py36.sh, con el host y las rutas limpias) y las MUESTRAS de la Jetson, con la forma exacta que
dejan los scripts de jetson/ (probados en la Mac con Docker en mac/probar-py36.sh) y números plausibles, nunca medidos.

    python3 hacer_muestras.py

- REALES (de la Mac donde se escribió el kit): construir, mac-py36, mac-arranque, mac-servicio, mac-red, mac-kill, mac-corte,
  mac-disco, mac-seguridad y mac-resumen.json.
- MUESTRAS de la Jetson (la primera línea dice «MUESTRA del kit»): NADA de esto es una medición. preparar, jalar, servicio,
  sin-red, antes-del-corte, despues-del-corte y disco-lleno. Los números salen del caso (un producto cada 1.5 s, LOTE 50,
  la espera de 1, 2, 4 … 60 s del enviador) y de lo REAL de la Mac (el JSON de cada evento, los tiempos de servicio.py).
- 3 variantes que salen mal a propósito: sin-red-huecos (la Mac no recibió 3 eventos), despues-del-corte-no-volvio (la banda
  sin --restart) y disco-lleno-se-cayo (guardar() truena con el disco lleno).
- mundo/muestras/esperado.json: lo que dan las muestras con la solución (lo usa verificar.py).
"""
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOL = Path(__file__).resolve().parent
KIT = SOL.parent / "borde-offline"
REALES = SOL / "reales"
ENT = KIT / "entrada"
LAB = KIT / "mundo" / "muestras" / "laboratorio"
VAR = KIT / "mundo" / "muestras" / "variantes"
MUESTRA = "MUESTRA del kit"
HOST = "jetson-dojo"
URL = "http://192.168.1.7:8765"
TOKEN = "/home/dojo/dojo/offline/secretos/token"
FECHA = "2026-12-14"
ZONA = "-0600"
R = random.Random(20261214)
sys.path.insert(0, str(KIT))
from mundo.comun import CAPTURAS_JETSON, CAPTURAS_MAC, caso, leer_texto  # noqa: E402

C = caso()
D5 = json.loads((KIT / "entrada" / "estacion5" / "decision.json").read_text())
# La huella de la imagen que construyó la Mac (reales/construir.txt, «etiqueta dojo/banda-offline:<huella>»).
HUELLA_B6 = next(l.split(":")[-1] for l in (SOL / "reales" / "construir.txt").read_text().splitlines()
                 if l.startswith("etiqueta "))
IMG = f"{C['IMAGEN']}:{HUELLA_B6}"
LLAVE = "259eac7f49e3"                     # la de las MUESTRAS de la estación 5 (arranque-2.txt)
ONNX = "5f0bd4d5a7a1"


# ---------------------------------------------------------------- REALES
def limpia_real(t: str) -> str:
    """Lo REAL de la Mac, sin datos de la máquina: el host → tu-mac, las rutas de trabajo → ~/dojo-b6."""
    t = re.sub(r"^(# [^|]+\|[^|]+\|[^|]+\| host )\S+", r"\1tu-mac", t, count=1, flags=re.M)
    t = re.sub(r"/private/tmp/claude-\d+/s/\d+/scratchpad/b6home", "~/dojo-b6", t)
    t = re.sub(r"/private/tmp/claude-\d+/s/\d+/scratchpad/[\w./-]+", "~/dojo-b6/tmp", t)
    t = re.sub(r"/Users/[^/\s]+/Documents/ML_from_scratch/\S*?/kits/borde-offline", "~/dojo-b6/borde-offline", t)
    t = re.sub(r"/Users/[^/\s]+", "~", t)
    return t


def reales() -> None:
    for n in CAPTURAS_MAC:
        p = REALES / f"{n}.txt"
        assert p.exists(), f"falta reales/{n}.txt: bash mac/probar-py36.sh --salida ../borde-offline-solucion/reales"
        t = limpia_real(p.read_text())
        assert t.startswith(CAPTURAS_MAC[n]) and "\n### fin" in t, (n, t[:80])
        assert str(Path.home()) not in t and "scratchpad" not in t, n
        for d in (ENT, LAB):
            (d / f"{n}.txt").write_text(t)
    r = limpia_real((REALES / "mac-resumen.json").read_text())
    for d in (ENT, LAB):
        (d / "mac-resumen.json").write_text(r)


# ---------------------------------------------------------------- MUESTRAS de la Jetson
def cab(nombre: str, script: str, hora: str) -> str:
    return f"# {nombre} | {script} v1 | {MUESTRA} | {FECHA}T{hora}{ZONA} | host {HOST}\n"


def hora(base: str, s: float) -> str:
    h, m, x = (int(v) for v in base.split(":"))
    t = h * 3600 + m * 60 + x + int(round(s))
    return f"{t // 3600:02d}:{t // 60 % 60:02d}:{t % 60:02d}"


def utc(base: str, s: float) -> str:
    """La hora de la Jetson en la línea de servicio.py linea (UTC dentro del contenedor)."""
    return f"{FECHA}T{hora(base, s + 6 * 3600)}+0000"


def iso(base: str, s: float, ms: int = 0) -> str:
    return f"{FECHA}T{hora(base, s + 6 * 3600)}.{ms:03d}+00:00"


def revisar_json(arranques: list, enviados: int, fotos: int, fotos_pend: int, buffer_mb: float, libre_mb: float,
                 viejo_s: float, purgados: int = 0) -> str:
    """La línea de servicio.py revisar: contar() y revisar() del buffer (la forma REAL de la Mac)."""
    guardados = sum(a["eventos"] for a in arranques) + purgados
    eventos = guardados - purgados
    c = {"arranques": len(arranques), "buffer_mb": buffer_mb, "enviados": enviados, "eventos": eventos, "fotos": fotos,
         "fotos_mb": round(fotos * C["FOTO_KB"] / 1024, 2), "fotos_pendientes": fotos_pend, "guardados": guardados,
         "libre_mb": libre_mb, "mas_viejo_pendiente_s": viejo_s, "pendientes": guardados - purgados - enviados, "purgados": purgados,
         "rechazados": 0, "reserva": True, "ultimos_arranques": arranques[-3:]}
    r = {"filas_sin_foto": 0, "fk": 0, "fotos_sin_fila": 0, "integrity_check": "ok", "journal_mode": "wal", "max_page_count": 128000,
         "quick_check": "ok", "sqlite": "3.22.0", "synchronous": "FULL", "temporales": 0, "user_version": 1}
    return json.dumps({"contar": c, "revisar": r}, ensure_ascii=False, sort_keys=True)


def arranque(aid: str, eventos: int, inicio: str, huecos: int = 0) -> dict:
    return {"arranque": aid[:8], "eventos": eventos, "huecos": huecos, "inicio": inicio, "seq_max": eventos + huecos, "seq_min": 1}


def cabecera_banda(aid: str, guardados: int, pendientes: int, arranques: int, limpiados=(0, 0)) -> list[str]:
    return ["### banda", "version banda.py v1", "host jetson-dojo", f"banda {C['BANDA']}", f"arranque {aid}", "fuente camara", "datos /datos",
            "sqlite 3.22.0 · synchronous FULL", f"buffer guardados={guardados} pendientes={pendientes} arranques={arranques} reserva=si",
            f"limpiados temporales={limpiados[0]} fotos_sin_fila={limpiados[1]}", f"topes buffer_max_mb={C['BUFFER_MAX_MB']} (max_page_count 128000)",
            f"fotos umbral_duda={C['UMBRAL_DUDA']} cada={C['FOTO_CADA']} max_hora={C['FOTO_MAX_HORA']} max_mb={C['FOTOS_MAX_MB']} "
            f"reserva_mb={C['DISCO_RESERVA_MB']}",
            f"engine /motores/resnet50-fp16-{LLAVE}.engine", f"modelo {ONNX} · llave {LLAVE}",
            "cadena nvarguscamerasrc sensor-id=0 → nvvidconv → tubo (1280×720 @ 30)", "pre letterbox · orden (del guion)", "### corre"]


def arranque_servicio() -> list[str]:
    """Lo que dice servicio.py banda antes de banda.py: el socket y arranque.py de la estación 5 con --solo-engine."""
    return ["argus_socket listo en 0 s", "### gpu", "gpu_ok si", "tensorrt 8.2.1.8", "compute_capability 5.3",
            "tarjeta NVIDIA Jetson Nano Developer Kit", "### engine", f"llave {LLAVE}", f"engine_ruta /motores/resnet50-fp16-{LLAVE}.engine",
            "### arranque", "engine reusado", f"llave {LLAVE}", "s_arranque 4.83", f"engine_ruta /motores/resnet50-fp16-{LLAVE}.engine"]


def docker_run_banda() -> str:
    a, out, i = D5["docker_run"], [], 0
    while i < len(a):
        if a[i] == "-v" and a[i + 1].endswith(":/capturas"):
            i += 2
            continue
        if a[i] == "-v" and a[i + 1].startswith("/tmp/argus_socket:"):
            out += ["-v", "/tmp:/tmp"]
            i += 2
            continue
        out.append(a[i])
        i += 1
    return " ".join(["docker", "run", "-d", "--name", "banda", "--restart", "unless-stopped", "--log-driver", "json-file", "--log-opt",
                     "max-size=10m", "--log-opt", "max-file=3"] + out + ["-v", "dojo-datos:/datos", "-e", f"DOJO_BANDA={C['BANDA']}", IMG, "banda"])


def docker_run_enviador() -> str:
    return (f"docker run -d --name enviador --restart unless-stopped --log-driver json-file --log-opt max-size=10m --log-opt max-file=3 "
            f"--init --network host --memory 128m -v dojo-datos:/datos --mount type=bind,src={TOKEN},dst=/run/secretos/token,readonly "
            f"-e DOJO_RECEPTOR={URL} -e DOJO_BANDA={C['BANDA']} {IMG} enviador")


def preparar() -> str:
    return cab("preparar", "preparar.sh", "09:30:05") + "\n" + "\n".join([
        "### docker", "docker 20.10.7 linux/arm64", "systemd docker enabled active", "systemd containerd enabled active",
        "### imagen", f"imagen {IMG}", "id sha256:" + "4c1e9a07d2b35f6e8a90c7d1b2e4f6a8c0d2e4f6a8b0c2d4e6f8a0b2c4d6e8f0"[:64],
        "arquitectura linux/arm64", "bytes 851733018", "### info", "python 3.6.9", "sqlite 3.22.0", "arranque_b5 si", "huella_b5 9948ce17f47b",
        f"decision_b5 {D5['imagen']} muestra", "### volumenes", "volumen dojo-motores /var/lib/docker/volumes/dojo-motores/_data",
        "volumen dojo-datos no existe (servicio.sh lo crea)", "### token", f"token {TOKEN} permisos 600 bytes 44", "### receptor",
        f"url {URL}", "salud ok", "### disco", "/dev/mmcblk0p1   59G   21G   36G  37% /",
        "montaje /dev/mmcblk0p1 ext4 rw,relatime", "datos_libre_mb 36864", "### camara", "argus_socket socket",
        "nvargus-daemon enabled active", "NetworkManager-wait-online enabled", "### reloj", "Local time: Mon 2026-12-14 09:30:06 CST",
        "Universal time: Mon 2026-12-14 15:30:06 UTC", "RTC time: Mon 2026-12-14 15:30:07", "Time zone: America/Mexico_City (CST, -0600)",
        "System clock synchronized: no", "systemd-timesyncd.service active: yes", "RTC in local TZ: no", "rtc /dev/rtc0", "rtc /dev/rtc1",
        "### fin", ""])


def jalar() -> str:
    ref = f"192.168.1.7:{C['REGISTRO_PUERTO']}/{IMG}"
    capas = [f"{x}: Already exists" for x in ("a4b7e2f1c9d0", "3c8d9e0f1a2b", "7e6f5d4c3b2a", "1f2e3d4c5b6a", "9a8b7c6d5e4f",
                                               "0b1c2d3e4f5a", "5d6e7f8a9b0c", "2c3d4e5f6a7b", "8e9f0a1b2c3d", "6f7a8b9c0d1e")]
    return cab("jalar", "jalar.sh", "09:28:40") + "\n" + "\n".join(
        ["### pull", f"docker pull {ref}", f"{HUELLA_B6}: Pulling from dojo/banda-offline"] + capas +
        ["d2e1f0a9b8c7: Pull complete", "Digest: sha256:" + "7d1c4e2b9a0f8e3d6c5b4a39281706f5e4d3c2b1a0f9e8d7c6b5a4938271605f",
         f"Status: Downloaded newer image for {ref}", ref, "codigo 0", "segundos 3.4", "### imagen", f"etiqueta {IMG}",
         "id sha256:4c1e9a07d2b35f6e8a90c7d1b2e4f6a8c0d2e4f6a8b0c2d4e6f8a0b2c4d6e8f0", "arquitectura linux/arm64", "bytes 851733018",
         "### fin", ""])


def servicio(aid: str) -> str:
    return cab("servicio", "servicio.sh", "09:31:10") + "\n" + "\n".join([
        "### config", f"imagen {IMG}", f"receptor {URL}", f"token {TOKEN} permisos 600", "volumen dojo-datos",
        "### comandos", docker_run_banda(), docker_run_enviador(),
        "### systemd", "docker enabled", "containerd enabled",
        "### espera", "t,banda,salud_banda,enviador,salud_enviador", "0.2,running,starting,running,starting",
        "30.9,running,healthy,running,healthy",
        "### inspect", "/banda restart=unless-stopped log=json-file max-file=3 max-size=10m red=host runtime=nvidia memoria=1207959552 reinicios=0",
        "  monta volume dojo-motores → /motores rw=true", "  monta bind /tmp → /tmp rw=true",
        "  monta bind /etc/nv_tegra_release → /etc/nv_tegra_release rw=false", "  monta volume dojo-datos → /datos rw=true",
        "  env DOJO_TARJETA=NVIDIA Jetson Nano Developer Kit", f"  env DOJO_BANDA={C['BANDA']}",
        "/enviador restart=unless-stopped log=json-file max-file=3 max-size=10m red=host runtime=runc memoria=134217728 reinicios=0",
        "  monta volume dojo-datos → /datos rw=true", f"  monta bind {TOKEN} → /run/secretos/token rw=false",
        f"  env DOJO_RECEPTOR={URL}", f"  env DOJO_BANDA={C['BANDA']}",
        "### linea", "t,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error",
        f"{utc('09:31:41', 0)},ok,21,1,20,{iso('09:31:40', 0, 512)},",
        "### logs_banda"] + arranque_servicio() + cabecera_banda(aid, 0, 0, 1) +
        ["### logs_enviador", "### enviador", "version enviador.py v1", "host jetson-dojo", f"receptor {URL}",
         "token /run/secretos/token (43 caracteres, de un archivo)", "datos /datos · sqlite 3.22.0",
         f"lote {C['LOTE']} · cada {float(C['ENVIO_CADA_S'])} s · timeout {float(C['TIMEOUT_S'])} s · espera_max {float(C['ESPERA_MAX_S'])} s",
         "atraso_al_arrancar 0", "### corre", "### fin", ""])


def sin_red(aid: str, huecos: int = 0) -> str:
    """5 min sin red con la banda a un producto cada 1.5 s; al reconectar, el enviador espera lo que le quedaba (hasta 60 s)."""
    S, seg = C["SIN_RED_S"], C["SEG_PRODUCTO"]
    t0, g0, env0 = "10:02:00", 1180, 1178
    filas, envi = [], env0
    for i in range(6):                                     # antes: cada 5 s
        g = g0 + int(i * 5 / seg)
        envi = g - (i % 3)
        filas.append(f"{utc(t0, i * 5)},antes,ok,{g},{g - envi},{envi},{iso(t0, i * 5 - 1, 220)},")
    corte = 30
    g_corte = g0 + int(corte / seg)
    ult_ok = iso(t0, corte - 1, 640)
    filas.append(f"# corte {FECHA}T{hora(t0, corte)}{ZONA}")
    falla1 = corte + 10.4
    for k in range(0, S, 10):
        t = corte + k
        g = g0 + int(t / seg)
        red = "ok" if t < falla1 + 1 else "no"
        err = "" if red == "ok" else f"{iso(t0, falla1, 117)} sin_red URLError: [Errno 101] Network is unreachable"[:80]
        filas.append(f"{utc(t0, t)},sin_red,{red},{g},{g - g_corte + 2},{g_corte - 2},{ult_ok},{err}")
    vuelta = corte + S
    filas.append(f"# reconexion {FECHA}T{hora(t0, vuelta)}{ZONA}")
    vaciar = 41.7                                          # la espera que le quedaba al enviador (≈ 60 s × jitter) + 3 lotes
    err = f"{iso(t0, vuelta - 23, 904)} sin_red URLError: [Errno 101] Network is unreachable"[:80]
    for k in range(0, 44, 2):
        t = vuelta + k
        g = g0 + int(t / seg)
        if k < 42:
            filas.append(f"{utc(t0, t)},vaciando,no,{g},{g - g_corte + 2},{g_corte - 2},{ult_ok},{err}")
        else:
            envi = g - 1
            filas.append(f"{utc(t0, t)},vaciando,ok,{g},1,{envi},{iso(t0, t, 88)},{err}")
    fin = vuelta + 44
    for k in (5, 10, 15):
        g = g0 + int((fin + k) / seg)
        filas.append(f"{utc(t0, fin + k)},despues,ok,{g},{k % 3},{g - k % 3},{iso(t0, fin + k - 1, 301)},{err}")
    atraso = max(int(f.split(",")[4]) for f in filas if not f.startswith("#"))
    g_fin = g0 + int((fin + 15) / seg)
    eventos_arr = g_fin
    a_desp = [arranque(aid, eventos_arr, iso("09:31", 0, 0) if False else f"{FECHA}T15:31:12.204+00:00", 0)]
    recibidos = eventos_arr - 1 - huecos
    resumen = {"version": "receptor.py v1", "hora": f"{FECHA}T{hora(t0, fin + 16)}+0000", "sqlite": "3.51.0",
               "eventos": recibidos, "ultima_hora": 2390, "aceptados": recibidos, "duplicados_ignorados": 0, "rechazados": 0,
               "lotes": 129, "veredictos": {"ok": recibidos - 402, "no": 402}, "fotos_anunciadas": 141, "fotos_recibidas": 141,
               "fotos_bytes": 1155072, "fotos_duplicadas": 0, "rechazos_http": {},
               "arranques": [{"banda": C["BANDA"], "arranque": aid, "recibidos": recibidos, "seq_min": 1, "seq_max": eventos_arr - 1,
                              "huecos": [[1702, 1704]] if huecos else [], "n_huecos": huecos, "primero": 1797269472.31,
                              "ultimo": 1797271355.88}]}
    escr = int(g_fin * 0)  # (no se usa)
    _ = escr
    bytes_ev = 14208                                       # MUESTRA: ≈ 1.4× los 9.9 KB del WAL medido en la Mac por la revisión
    ev_corrida = g_fin - g0
    return cab("sin-red", "sin-red.sh", "10:02:00") + "\n" + "\n".join(
        ["### config", f"sin_red_s {S}", f"receptor {URL}", "cortar sudo nmcli networking off", "reconectar sudo nmcli networking on",
         f"vaciar_max_s {C['VACIAR_MAX_S']}", "### antes",
         revisar_json([arranque(aid, g0, f"{FECHA}T15:31:12.204+00:00")], env0, 52, 0, 7.41, 36412.6, 0.9),
         "### linea", "t,fase,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error"] + filas +
        ["### tiempos", f"corte_s {S + 0.6}", f"vaciar_s {vaciar}", "atraso_normal 2",
         "### escrituras", "disco mmcblk0", f"segundos {fin + 15 - 0:.0f}", f"bytes_escritos {bytes_ev * ev_corrida}",
         f"eventos_guardados {ev_corrida}", f"bytes_por_evento {bytes_ev}",
         f"mb_dia {bytes_ev * C['HORAS_DIA'] * 3600 / C['SEG_PRODUCTO'] / 1e6:.0f} (a {C['HORAS_DIA'] * 3600 / C['SEG_PRODUCTO']:.0f} eventos/día; "
         "incluye todo lo que se escribió en ese disco)",
         "### despues", revisar_json(a_desp, eventos_arr - 1, 141, 0, 12.9, 36405.1, 0.4),
         "### receptor", json.dumps(resumen, ensure_ascii=False),
         "### logs_enviador",
         f"{hora('16:02:40', 0)} ✗ sin envío (sin_red: URLError: [Errno 101] Network is unreachable) · falla 1 seguida · espero 0.7 s · atraso 9",
         f"{hora('16:03:40', 0)} resumen aceptados=1189 duplicados=0 rechazados=0 fotos=52 fallas=6 lotes=88 atraso=48 fotos_pendientes=1",
         f"{hora('16:04:40', 0)} resumen aceptados=1189 duplicados=0 rechazados=0 fotos=52 fallas=7 lotes=88 atraso=88 fotos_pendientes=2",
         f"{hora('16:05:40', 0)} resumen aceptados=1189 duplicados=0 rechazados=0 fotos=52 fallas=8 lotes=88 atraso=128 fotos_pendientes=4",
         f"{hora('16:06:40', 0)} resumen aceptados=1189 duplicados=0 rechazados=0 fotos=52 fallas=9 lotes=88 atraso=168 fotos_pendientes=5",
         f"{hora('16:07:40', 0)} ✗ sin envío (sin_red: URLError: [Errno 101] Network is unreachable) · falla 10 seguida · espero 41.2 s · atraso 208",
         f"{hora('16:07:42', 0)} ✓ volvió la red: 50 eventos confirmados tras 10 fallas · atraso {atraso - 50 + 28}",
         "### fin", ""]), atraso, recibidos, vaciar


def antes_del_corte(aid: str) -> tuple[str, dict]:
    a = [arranque(aid, 2602, f"{FECHA}T15:31:12.204+00:00")]
    j = revisar_json(a, 2599, 161, 1, 13.6, 36398.7, 2.1)
    t = cab("antes-del-corte", "despues-del-corte.sh", "10:42:20") + "\n" + "\n".join(
        ["### antes", j, "### linea", "t,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error",
         f"{utc('10:42:21', 0)},ok,2602,3,2599,{iso('10:42:19', 0, 770)},{FECHA}T16:07:36.904+00:00 sin_red URLError: [Errno 101] Network is unreachable",
         "### fin", ""])
    return t, json.loads(j)


def despues_del_corte(aid: str, aid2: str, antes: dict, volvio: bool = True) -> str:
    """La Jetson arrancó (uptime 112 s al correr el script); la banda arrancó a los 74.6 s de Linux (Docker esperó a la red
    ≈ 30 s: NetworkManager-wait-online, y el socket de la cámara apareció a tiempo); un arranque nuevo con 24 eventos."""
    viejos = antes["contar"]["guardados"]                 # lo que había: sigue ahí (más el que iba en curso, si alcanzó commit)
    nuevo = 24
    a = [arranque(aid, viejos + 1, f"{FECHA}T15:31:12.204+00:00"), arranque(aid2, nuevo if volvio else 0, "2026-12-11T03:18:55.101+00:00")]
    if not volvio:
        a = a[:1]
    j = revisar_json(a, viejos + 1 + (nuevo - 2 if volvio else 0), 162, 0 if volvio else 1, 13.9, 36397.2, 1.0)
    if volvio:
        cont = ["banda estado=running salud=healthy reinicios=0 restart=unless-stopped desde=2026-12-11T03:18:52.371188541Z vida_s=38 desde_boot_s=74.6",
                "enviador estado=running salud=healthy reinicios=0 restart=unless-stopped desde=2026-12-11T03:18:52.402917311Z vida_s=38 desde_boot_s=74.5"]
        logs = arranque_servicio() + cabecera_banda(aid2, viejos + 1, 1, 2, (0, 1))
    else:
        cont = ["banda estado=exited salud=unhealthy reinicios=0 restart=no desde=2026-12-14T16:31:12.188201117Z vida_s= desde_boot_s=?",
                "enviador estado=running salud=healthy reinicios=0 restart=unless-stopped desde=2026-12-11T03:18:52.402917311Z vida_s=38 desde_boot_s=74.5"]
        logs = arranque_servicio() + cabecera_banda(aid, 0, 0, 1)
    return cab("despues-del-corte", "despues-del-corte.sh", "10:44:15").replace(f"{FECHA}T10:44:15", "2026-12-10T21:19:30") + "\n" + "\n".join(
        ["### boot", "uptime_s 112.84", "boot_id 6b0e2f4c-91a7-4d2e-8f3b-0c5a7e9d1b24",
         "-1 3f9a1c0e7b2d4e6f8a0c2e4f6a8b0d2e Mon 2026-12-14 09:12:03 CST—Mon 2026-12-14 10:42:31 CST",
         " 0 6b0e2f4c91a74d2e8f3b0c5a7e9d1b24 Thu 2026-12-10 21:17:38 CST—Thu 2026-12-10 21:19:30 CST",
         "### antes", json.dumps(antes, ensure_ascii=False, sort_keys=True), "t,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error",
         f"{utc('10:42:21', 0)},ok,2602,3,2599,{iso('10:42:19', 0, 770)},",
         "### contenedores"] + cont +
        ["### camara", "argus_socket socket", "### systemd", "docker enabled active", "containerd enabled active", "nvargus-daemon enabled active",
         "failed_to_start 0", "### buffer", j, "### ext4",
         "[    5.873521] EXT4-fs (mmcblk0p1): recovery complete",
         "[    5.881207] EXT4-fs (mmcblk0p1): mounted filesystem with ordered data mode. Opts: (null)",
         "### logs_banda"] + logs + ["### fin", ""])


def disco_lleno(se_cayo: bool = False) -> str:
    """El disco de prueba de 64 MB (ext4 -m 0), la banda --rapido y todas las fotos; al llenarse, el enviador de prueba."""
    t0 = "11:05:10"
    filas, g, p = [], 0, 0
    lleno_en = 145
    for t in range(5, lleno_en + 5, 5):
        g = min(int(t * 1350 * (1 - t / 520)), 98231)
        filas.append(f"{utc(t0, t)},llenando,?,{g},{g},0,,")
    g_lleno = g
    filas.append(f"# lleno {FECHA}T{hora(t0, lleno_en)}{ZONA} · arranca el enviador de prueba")
    envi = 0
    for k in range(5, 65, 5):
        envi = min(g_lleno + 40 * k, envi + 2300)
        g2 = g_lleno + (0 if se_cayo else 180 * k)
        filas.append(f"{utc(t0, lleno_en + k)},vaciando,ok,{g2},{g2 - envi},{envi},{iso(t0, lleno_en + k - 1, 402)},")
    perd = 14873
    if se_cayo:
        logs = ["### banda", "version banda.py v1", "host 6e1f0a2b3c4d", "banda lleno", "arranque 1d9f6c2a7b3e4f50a1c2d3e4f5a6b7c8",
                "fuente sintetica", "### corre", "! fotos pausadas: reserva: quedan 8 MB libres y DISCO_RESERVA_MB es 8",
                "Traceback (most recent call last):", '  File "/opt/dojo/offline/banda.py", line 450, in <module>',
                "    sys.exit(main())", '  File "/opt/dojo/offline/buffer.py", line 331, in guardar',
                "    self.db.execute(\"INSERT INTO eventos (id, arranque, seq, json, foto, creado) VALUES (?, ?, ?, ?, ?, ?)\",",
                "sqlite3.OperationalError: database or disk is full"]
        tiempos = ["llenar_s 145.3", "primer_perdido_s ", "perdidos_al_llenarse 0", "perdidos_con_enviador 0",
                   "estado_banda exited exit=1", "tracebacks 6"]
    else:
        logs = ["### banda", "version banda.py v1", "host 6e1f0a2b3c4d", "banda lleno", "arranque 1d9f6c2a7b3e4f50a1c2d3e4f5a6b7c8",
                "fuente sintetica", "datos /datos", "sqlite 3.22.0 · synchronous FULL", "buffer guardados=0 pendientes=0 arranques=1 reserva=si",
                "limpiados temporales=0 fotos_sin_fila=0", "topes buffer_max_mb=100000 (max_page_count 25600000)",
                "fotos umbral_duda=1.01 cada=1 max_hora=1000000 max_mb=200 reserva_mb=8",
                "desde /opt/dojo/offline/sintetica/correr-video-vic.txt (40 productos por vuelta)", "ritmo lo más rápido posible", "### corre",
                "! fotos pausadas: reserva: quedan 8 MB libres y DISCO_RESERVA_MB es 8", "! fotos pausadas: disco lleno",
                '! disco lleno en el producto 81402: hice lugar {"eventos_enviados": 0, "fotos_enviadas": 0, "fotos_sin_enviar": 50, "reserva": 1}',
                "! evento perdido por disco lleno (seq 83358 queda como hueco; 1 en total): la banda sigue decidiendo",
                "--- (los avisos «!» por tipo: cuántas veces)", "      7 ! evento perdido por d", "      4 ! fotos pausadas: rese",
                "      4 ! fotos pausadas: disc", "      4 ! disco lleno en el pr", "--- (los resúmenes, cada 5 s:)",
                f"resumen s=200 productos=118201 guardados={g_lleno + 9900} ok=88650 no=29551 dudoso=0 fotos=2093 perdidos_disco={perd} "
                "bytes_evento_medio=355 eventos_por_s=591.01 fotos_pausadas",
                f"final s=205 productos=119870 guardados={g_lleno + 10800} ok=89902 no=29968 dudoso=0 fotos=2093 perdidos_disco={perd} "
                "bytes_evento_medio=355 eventos_por_s=584.73 fotos_pausadas"]
        tiempos = ["llenar_s 145.3", "primer_perdido_s 127.9", f"perdidos_al_llenarse {perd}", "perdidos_con_enviador 0",
                   "estado_banda running exit=0", "tracebacks 0"]
    pend_fin = int(filas[-1].split(",")[4])
    g_fin = int(filas[-1].split(",")[3])
    desp = revisar_json([{"arranque": "1d9f6c2a", "eventos": g_fin, "huecos": 0 if se_cayo else perd, "inicio": f"{FECHA}T17:05:11.300+00:00",
                          "seq_max": g_fin + (0 if se_cayo else perd), "seq_min": 1}], g_fin - pend_fin, 0, 0, 51.2, 3.1, 61.0)
    return cab("disco-lleno", "disco-lleno.sh", t0) + "\n" + "\n".join(
        ["### config", "disco /dev/loop0 64 MB ext4 -m 0 en /mnt/dojo-lleno (archivo /home/dojo/dojo/offline/lleno.img)",
         "caso DISCO_RESERVA_MB=8 BUFFER_MAX_MB=100000 RESERVA_ARCHIVO_MB=1 PURGA_LOTE=200 UMBRAL_DUDA=1.01 FOTO_CADA=1 FOTO_MAX_HORA=1000000 ",
         f"receptor {URL}", "### linea", "t,fase,red,guardados,pendientes,enviados,ultimo_ok,ultimo_error"] + filas +
        ["### tiempos"] + tiempos + ["### despues", desp, "### logs_banda"] + logs +
        ["### logs_enviador", "### enviador", "version enviador.py v1", f"receptor {URL}", f"atraso_al_arrancar {g_lleno}", "### corre",
         "### fin", ""])


# ---------------------------------------------------------------- todo
def main() -> None:
    LAB.mkdir(parents=True, exist_ok=True)
    VAR.mkdir(parents=True, exist_ok=True)
    (LAB / "estacion5").mkdir(exist_ok=True)
    shutil.copy2(KIT / "entrada" / "estacion5" / "decision.json", LAB / "estacion5" / "decision.json")
    reales()
    aid, aid2 = "8c41e07f2b9d4a6e9f13c5d7a2b4e6f8", "3e7a9c1d5f2b4e6a8c0d2f4b6a8c0e2d"
    s, atraso, recibidos, vaciar = sin_red(aid)
    antes_t, antes = antes_del_corte(aid)
    jet = {"preparar": preparar(), "jalar": jalar(), "servicio": servicio(aid), "sin-red": s, "antes-del-corte": antes_t,
           "despues-del-corte": despues_del_corte(aid, aid2, antes), "disco-lleno": disco_lleno()}
    assert set(jet) == set(CAPTURAS_JETSON)
    for n, t in jet.items():
        assert t.startswith(CAPTURAS_JETSON[n]) and "\n### fin" in t, n
        for d in (ENT, LAB):
            (d / f"{n}.txt").write_text(t)
    (VAR / "sin-red-huecos.txt").write_text(sin_red(aid, huecos=3)[0])
    (VAR / "despues-del-corte-no-volvio.txt").write_text(despues_del_corte(aid, aid2, antes, volvio=False))
    (VAR / "disco-lleno-se-cayo.txt").write_text(disco_lleno(se_cayo=True))
    esperado()
    print(f"✓ {len(CAPTURAS_MAC)} REALES + mac-resumen.json · {len(jet)} MUESTRAS · 3 variantes · esperado.json")


def esperado() -> None:
    """Lo que dan las muestras del laboratorio con la solución: verificar.py lo compara con lo que da el código de la persona."""
    with tempfile.TemporaryDirectory() as tmp:
        k = Path(tmp) / "k"
        shutil.copytree(KIT, k, ignore=shutil.ignore_patterns(".taller", "__pycache__", ".respaldo", "pipeline", "anteriores"))
        shutil.copytree(SOL / "pipeline", k / "pipeline")
        code = f"""
import json, sys
sys.path[:0] = [{str(k)!r}, {str(k / 'pipeline')!r}]
from mundo.comun import LABORATORIO as L, caso, leer_texto, kv, secciones, json_de
import entrega, cortes, disco, offline
c = caso()
e = entrega.entrega(leer_texto(L / "sin-red.txt"), c)
a = json_de(secciones(leer_texto(L / "antes-del-corte.txt")).get("antes", []))
co = cortes.cortes(leer_texto(L / "despues-del-corte.txt"), a, c, True)
d = disco.disco(leer_texto(L / "disco-lleno.txt"))
es = kv(secciones(leer_texto(L / "mac-py36.txt"))["escrituras"])
med = {{"json_bytes": float(es["json_bytes"]), "base_bytes_por_evento": float(es["base_bytes_por_evento"]),
       "escritos_por_evento_mac": float(es["bytes_por_evento"]),
       "escritos_por_evento_jetson": float(kv(secciones(leer_texto(L / "sin-red.txt"))["escrituras"])["bytes_por_evento"]),
       "muestra_jetson": True}}
cu = offline.cuentas(c, med)
for n, r in (("entrega", e), ("cortes", co), ("disco", d)):
    assert not r["problemas"], (n, r["problemas"])
print(json.dumps({{"entrega": {{k: e[k] for k in ("recibidos", "vaciar_s", "atraso_max")}},
                  "cortes": {{k: co[k] for k in ("desde_boot_s", "arranque_nuevo")}},
                  "disco": {{k: d[k] for k in ("orden", "perdidos_al_llenarse")}},
                  "cuentas": {{"medido": med, "cuentas": cu}}}}, ensure_ascii=False, indent=2))
"""
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        (KIT / "mundo" / "muestras" / "esperado.json").write_text(r.stdout)


if __name__ == "__main__":
    main()
