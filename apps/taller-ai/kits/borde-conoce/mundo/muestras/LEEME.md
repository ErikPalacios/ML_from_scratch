# Las muestras del kit

Todo lo de esta carpeta lo escribió el kit (`hacer_muestras.py` de la solución). **No es de ninguna Jetson.** Cada captura lo dice en su primera línea («MUESTRA del kit») y cada `a-mano/*.json` trae `"muestra": true`.

| Carpeta | Qué hay | Para qué |
|---|---|---|
| `jetson/` | 7 capturas con la forma de `leer-jetson.py`: `laboratorio-lista` (la de `entrada/`), `laboratorio-escritorio` (la misma, con escritorio), `jetbot-jp45` (la imagen del JetBot: JetPack 4.5, `jetbot/jetbot`), `fabrica` (alguien creó `jetbot/jetbot` otra vez), `en-conf-d` (el bloque del sshd en `sshd_config.d/`, que OpenSSH 7.6 ignora), `a02-5w` (una A02 con micro-USB, en el modo 5W, con JetPack 4.6.6) y `orin-nano` (otra familia: L4T R36) | Pasos 2, 6 y 8, y los checks `identifica`, `ficha` y `revisar` |
| `carga/` | 3 capturas con la forma de `carga.py`: `laboratorio-barril` (estable), `micro-usb` (el voltaje baja de 4,750 mV y el kernel avisa `soctherm: OC ALARM`) y `corta` (1 minuto) | Paso 7 y el check `tegra` |
| `mac/` | 3 capturas con la forma de `probar-ssh.sh`: `laboratorio-lista`, `con-contrasena` (el sshd ofrece `publickey,password`) y `llave-mala` | Pasos 5 y 8 |
| `a-mano/` | `laboratorio` (Waveshare JetBot AI Kit, B01, barril con J48), `a02-micro-usb` y `orin-nano` | Paso 2 |

## De dónde sale la forma (revisado el 2026-12-12)

- **`/etc/nv_tegra_release`:** `# R32 (release), REVISION: 7.1, GCID: 29818004, BOARD: t210ref, EABI: aarch64, DATE: Sat Feb 19 17:05:08 UTC 2022`. Los GCID y fechas de R32.5.0, R32.7.1 y R32.7.6 son los publicados por usuarios en el foro de NVIDIA. El de R36.4.3 (la Orin) es de muestra.
- **L4T → JetPack → TensorRT:** https://developer.nvidia.com/embedded/jetpack-archive y la página de cada versión (`mundo/catalogo.json`).
- **`tegrastats`:** la línea que publicó NVIDIA en su foro para una Nano (https://forums.developer.nvidia.com/t/127793): `RAM 1428/3956MB (lfb 2x4MB) SWAP 528/1978MB (cached 43MB) IRAM 0/252kB(lfb 252kB) CPU [11%@102,…] EMC_FREQ 2%@1600 GR3D_FREQ 0%@76 APE 25 PLL@21C CPU@24.5C PMIC@100C GPU@23C AO@29.5C thermal@23.5C POM_5V_IN 1940/1940 POM_5V_GPU 0/0 POM_5V_CPU 123/123`. Potencia en mW, «actual/promedio». Opciones: guía de L4T R32.7.6, «tegrastats Utility».
- **`nvpmodel -q`:** `NVPM WARN: fan mode is not set!`, `NV Power Mode: MAXN`, `0` (foro de NVIDIA). Los modos: guía de L4T R32.7.6, «Power Management for Jetson Nano» (0 = MAXN, 10 W; 1 = 5W).
- **INA3221:** `/sys/bus/i2c/drivers/ina3221x/6-0040/iio:device0/` con `rail_name_N`, `in_voltageN_input` (mV), `in_currentN_input` (mA) e `in_powerN_input` (mW), misma guía. Los nombres se leen de `rail_name_N`: la guía llama al canal 0 `VDD_IN` y el árbol de dispositivos de la B01 lo llama `POM_5V_IN`.
- **Sobrecorriente:** `soctherm: OC ALARM 0x00000001` (foro de NVIDIA, Jetson Nano).
- **zram:** 4 dispositivos `/dev/zram0`…`zram3` (el servicio `nvzramconfig`); el kit usa 506,368 kB cada uno para que sumen los 1,978 MiB de la línea de `tegrastats` de arriba.
- **El escritorio:** dusty-nv, jetson-inference: `sudo systemctl set-default multi-user.target` libera «alrededor de 800 MB» con Unity/GNOME. El kit usa 842 MiB.
- **OpenSSH:** Ubuntu 18.04 trae `1:7.6p1-4ubuntu0.7`. `Include` para `sshd_config` llegó en OpenSSH 8.2.

Los números de paquetes (versiones de `docker.io`, `nvidia-docker2`, la fecha del paquete `nvidia-l4t-core` de R32.7.1 y R32.5.0) y todo lo de la Orin son de muestra: la primera captura real los reemplaza.
