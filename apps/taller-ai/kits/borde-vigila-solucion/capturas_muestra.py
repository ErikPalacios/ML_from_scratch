"""Las capturas de MUESTRA de la Jetson (entrada/<nombre>.txt y mundo/muestras/laboratorio/): la forma EXACTA de lo que dejan los
scripts de jetson/, con números que salen de las estaciones anteriores o de caso.env, y «MUESTRA» en la primera línea. No son de
una Jetson: la persona las reemplaza con las suyas (bash mac/traer.sh). La de vigia-una-vez sí corre el vigía de verdad (en la
Mac, con el /sys falso de mac/raiz_falsa.py y la corrida de muestra) y solo se le cambia la raíz por la del equipo.

    (lo llama hacer_muestras.py)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HOST = "jetson-dojo"
MARCA = "MUESTRA del kit (la forma real de la salida; los números salen de las estaciones 4–7 y de caso.env, no de tu Jetson)"


def cab(nombre: str, script: str, fecha: str) -> str:
    return f"# {nombre} | {script} v1 | {fecha} | host {HOST} | {MARCA}\n\n"


def vigia_una_vez(kit: Path, r: dict) -> str:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        env = dict(os.environ, DOJO_OFFLINE=str(kit / "mundo/de-otras/b6/offline"), DOJO_VIGIA_IMAGEN=str(tmp / "imagen.json"),
                   DOJO_BANDA_VIVO=str(tmp / "banda.json"), DOJO_OTA_VIVO=str(tmp / "ota.json"), DOJO_VIGIA_VIVO=str(tmp / "vivo"))
        subprocess.run([sys.executable, str(kit / "mac/raiz_falsa.py"), str(tmp / "raiz"), "--modo", "5W", "--cpu", "47.5", "--gpu", "0.71",
                        "--mem", "1405"], check=True, capture_output=True)
        (tmp / "banda.json").write_text(json.dumps({"arranque": r["arranque_b"], "productos": 2380, "ok": 2193, "no": 9, "dudoso": 178,
                                                    "guardados": 2380, "perdidos_disco": 0}))
        (tmp / "ota.json").write_text(json.dumps({"fps": 18.7}))
        (tmp / "imagen.json").write_text(json.dumps({"id": "5c1e9a02", "n": 712, "errores": 0, "ms": 0.94, "llamadas": 3561,
                                                     "brillo": [0] * 16, "nitidez": [0] * 16, "version": "medidas v1"}))
        modelos = tmp / "modelos"
        (modelos / "ranuras/b").mkdir(parents=True)
        (modelos / "estado.json").write_text(json.dumps({"activa": "b", "anterior": "a", "fase": "normal", "intentos": 0}))
        (modelos / "ranuras/b/ranura.json").write_text(json.dumps({"version": r["version"], "estado": "lista"}))
        p = subprocess.run([sys.executable, str(kit / "imagen/vigila/vigia.py"), "--una-vez", "--raiz", str(tmp / "raiz"),
                            "--datos", str(tmp / "datos"), "--modelos", str(modelos)], env=env, capture_output=True, text=True)
        out = p.stdout.replace(str(tmp / "raiz"), "/ (el equipo)")
    return (cab("vigia-una-vez", "vigia-una-vez.sh", r["fecha_una_vez"]) + "# dentro del contenedor banda (lee el /sys y /proc de la Jetson)\n"
            + out + f"### codigo\n{p.returncode}\nsegundos 1.9\n### fin\n")


def todas(kit: Path, r: dict) -> None:
    """r: lo que hacer_muestras sabe de la corrida (fechas, boot_id, arranques, versión, imagen)."""
    img, img7 = r["imagen"], r["imagen_b7"]
    caps = {}
    caps["preparar"] = cab("preparar", "preparar.sh", r["fecha_preparar"]) + f"""### estaciones
ok /home/dojo/dojo/offline/secretos/token
ok /home/dojo/dojo/offline/receptor.url
ok /home/dojo/dojo/ota/servicio.sh
ok /home/dojo/dojo/ota/imagen.txt
receptor http://192.168.1.7:8765
imagen_b7 {img7}
### imagen
imagen {img}
id sha256:7f3b2c51e0d94a8b6c1f0e2d3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b
arquitectura linux/arm64
bytes 1873921644
vigia.py v1 · metricas v1 · medidas v1
### banda
contenedor /banda running salud=healthy imagen={img7}
### reloj
utc {r['utc_preparar']}
System clock synchronized: no
NTP service: active
RTC time: n/a
Time zone: America/Mexico_City (CST, -0600)
rtc0 max77620 · rtc1 tegra-rtc
boot_id {r['boot_a']}
uptime_s 1843.27
### energia
nvpmodel NV Power Mode: 5W 1
cpu_en_linea 0-1
cpu_tope_khz 918000
gpu_devfreq /sys/devices/gpu.0/devfreq/57000000.gpu/ cur 640000000 max 640000000
gpu_load 708
### zonas
thermal_zone0 AO-therm 43500
thermal_zone1 CPU-therm 47500
thermal_zone2 GPU-therm 45000
thermal_zone3 PLL-therm 44000
thermal_zone4 PMIC-Die 100000
thermal_zone5 thermal-fan-est 46400
### memoria
MemTotal:        4059272 kB
MemAvailable:    1438720 kB
SwapTotal:       2029620 kB
SwapFree:        1987412 kB
NvMapMemUsed:     612352 kB
### disco
/dev/mmcblk0p1   59G   17G   40G  30% /
libre_mb 41210
### fin
"""
    caps["jalar"] = cab("jalar", "jalar.sh", r["fecha_jalar"]) + f"""### pull
docker pull 192.168.1.7:5005/{img}
{img.split(':')[1]}: Pulling from {img.split(':')[0]}
""" + "".join(f"{h}: Already exists\n" for h in ("a5d4f7c2e1b0", "9e8d7c6b5a40", "1f2e3d4c5b6a", "7a8b9c0d1e2f", "3c4d5e6f7a8b")) + f"""4b5c6d7e8f90: Pull complete
Digest: sha256:0d9c8b7a6f5e4d3c2b1a0f9e8d7c6b5a4f3e2d1c0b9a8f7e6d5c4b3a2f1e0d9c
Status: Downloaded newer image for 192.168.1.7:5005/{img}
192.168.1.7:5005/{img}
codigo 0
segundos 4.8
### imagen
etiqueta {img}
id sha256:7f3b2c51e0d94a8b6c1f0e2d3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b
arquitectura linux/arm64
bytes 1873921644
### fin
"""
    caps["servicio"] = cab("servicio", "servicio.sh", r["fecha_servicio"]) + f"""### config
imagen {img}
volumenes dojo-modelos dojo-motores dojo-datos
### comandos
docker run -d --name banda --restart unless-stopped --log-driver json-file --log-opt max-size=10m --log-opt max-file=3 --init --network host --runtime nvidia -v dojo-motores:/motores -v /tmp:/tmp --ipc=host --cap-add SYS_PTRACE -v /etc/nv_tegra_release:/etc/nv_tegra_release:ro -e DOJO_TARJETA=NVIDIA Jetson Nano Developer Kit --memory 1152m -v dojo-datos:/datos -v dojo-modelos:/modelos -e DOJO_BANDA=b1 {img} banda
docker run -d --name enviador --restart unless-stopped --log-driver json-file --log-opt max-size=10m --log-opt max-file=3 --init --network host --memory 128m -v dojo-datos:/datos --mount type=bind,src=/home/dojo/dojo/offline/secretos/token,dst=/run/secretos/token,readonly -e DOJO_RECEPTOR=http://192.168.1.7:8765 -e DOJO_BANDA=b1 {img} enviador
### espera
t,banda,salud_banda,enviador,salud_enviador
0.4,running,starting,running,starting
31.2,running,starting,running,healthy
64.9,running,healthy,running,healthy
### inspect
/banda restart=unless-stopped runtime=nvidia memoria=1207959552 reinicios=0
  monta volume dojo-motores → /motores rw=true
  monta bind /tmp → /tmp rw=true
  monta bind /etc/nv_tegra_release → /etc/nv_tegra_release rw=false
  monta volume dojo-datos → /datos rw=true
  monta volume dojo-modelos → /modelos rw=true
/enviador restart=unless-stopped runtime=runc memoria=134217728 reinicios=0
  monta volume dojo-datos → /datos rw=true
  monta bind /home/dojo/dojo/offline/secretos/token → /run/secretos/token rw=false
### logs_banda
### supervisor
nada que reparar
activa b {r['version']} · fase normal · intentos 0
hijo vigia_banda.py --engine
### fin
### vigia
{{"arranque": "{r['arranque_vigia'][:8]}", "guardados": 0, "perdidas": 0, "seq": 0, "t": {r['t_servicio']:.1f}, "ultimo": null}}
      9     7       00:05 /usr/bin/python3 /opt/dojo/vigila/vigia.py --banda b1
     11     7       00:05 /usr/bin/python3 /opt/dojo/vigila/vigia_banda.py --engine /motores/resnet50-fp16-{r['version'][3:15]}.engine
### fin
"""
    caps["vigia-una-vez"] = vigia_una_vez(kit, r)
    caps["estado"] = cab("estado", "estado.sh", r["fecha_estado"]) + f"""### contenedores
/banda running salud=healthy desde={r['desde_estado']} reinicios=0 imagen={img}
/enviador running salud=healthy desde={r['desde_estado']} reinicios=0 imagen={img}
### vigia
{{"arranque": "{r['arranque_vigia'][:8]}", "guardados": 238, "perdidas": 0, "seq": 238, "t": {r['t_estado']:.1f}, "ultimo": {{"bytes": 1131, "guardado": true, "hora": "{r['hora_estado']}", "id": "b1-{r['arranque_vigia'][:8]}-m238"}}}}
### metricas
registros 238 · sin_enviar 0 · bytes 268214
### ultimo
{r['ultimo_registro']}
### enviador
{{"atraso": 0, "atraso_metricas": 0, "cuentas": {{"aceptados": 8711, "duplicados": 23, "rechazados": 0}}, "fallas_seguidas": 0, "metricas_perdidas": 0, "version_vigila": "enviador_vigila.py v1"}}
### logs_banda
resumen s=14280 productos=9512 guardados=9512 ok=8790 no=31 dudoso=691 fotos=612 perdidos_disco=0 bytes_evento_medio=471 eventos_por_s=0.67
### fin
"""
    caps["sin-red"] = cab("sin-red", "sin-red.sh", r["fecha_sin_red"]) + f"""### corte
regla iptables -I OUTPUT -d 192.168.1.7 -p tcp --dport 8765 -j REJECT --reject-with tcp-reset
desde {r['fecha_sin_red']} epoch {r['epoch_sin_red']}
minutos 20
""" + "".join(f"  faltan {20 - i} min · atraso eventos {40 * (i + 1)} · métricas {i + 1}\n" for i in range(20)) + f"""hasta {r['fecha_fin_red']} epoch {r['epoch_sin_red'] + 1200}
### regreso
{{"atraso": 312, "atraso_metricas": 0, "fallas_seguidas": 0, "version_vigila": "enviador_vigila.py v1"}}
{{"atraso": 0, "atraso_metricas": 0, "fallas_seguidas": 0, "version_vigila": "enviador_vigila.py v1"}}
### fin
"""
    caps["cambiar-luz"] = cab("cambiar-luz", "cambiar-luz.sh", r["fecha_luz"]) + f"""### antes
### imagen
n 712 errores 0 ms 0.94 edad_s 4
luz_cambiada {r['fecha_luz']} epoch {r['epoch_luz']}
luz_normal {r['fecha_luz_fin']} epoch {r['epoch_luz'] + 1800}
### despues
### imagen
n 705 errores 0 ms 0.93 edad_s 6
### fin
"""
    for destino in (kit / "entrada", kit / "mundo/muestras/laboratorio"):
        destino.mkdir(parents=True, exist_ok=True)
        for n, t in caps.items():
            (destino / f"{n}.txt").write_text(t)
    print(f"capturas MUESTRA de la Jetson: {', '.join(caps)} → entrada/ y mundo/muestras/laboratorio/")
