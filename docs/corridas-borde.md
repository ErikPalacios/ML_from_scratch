# Corridas de «IA en el borde»: la hoja completa del dueño

Escrita el 2026-12-13 por la revisión final de la rama B (fase «revisión B» de `docs/plan-dojo-gpu-casa-y-borde.md`). Es el guion para el día en que prendas el JetBot: **todo lo que corre en la Jetson, en orden**, de la estación 1 a la 8. La estación 7 usa además la laptop de «Tu GPU en casa» para reentrenar. Junta las ocho «Hoja de corrida para el dueño» del plan (fases B1 a B8), con lo que corrigió la revisión. **Manda sobre las hojas del plan**, que se quedan como registro.

Ninguna salida de la Jetson está medida todavía: las 8 páginas de la rama muestran «Salida pendiente» en cada comando que corre en ella. Lo que esta hoja dice que «deberías ver» sale de una cuenta, de la documentación de NVIDIA o de una MUESTRA del kit, y así se dice en cada caso. Lo único medido de verdad es lo que corrió en la Mac (y en contenedores de la Mac, que no son la Jetson).

## Antes de empezar: qué necesitas a la mano

**El equipo** (son los supuestos del plan, «Supuestos de equipo»; la estación 1 los confirma y, si uno no se cumple, cambia lo que dice la columna «si no»):

| Supuesto | Si no se cumple |
|---|---|
| El JetBot trae una **Jetson Nano de 4 GB**, revisión **B01** (la etiqueta de la tarjeta de abajo dice 945-13450-0000-**100**; dos conectores de cámara) | Con la A02 (`-000`) solo hay un conector de cámara; todo lo demás igual. Con la Nano de 2 GB el presupuesto de memoria de B4 cambia por completo: para y dilo antes de seguir. |
| **Cámara CSI IMX219** (la del JetBot, de 160°) en el conector CAM0 | Otra cámara: la estación 3 usa `v4l2src` (USB) o el video grabado; la HQ (IMX477) pide una modificación de hardware en la Nano. |
| **Fuente de barril de 5 V ⎓ 4 A** (2.1 × 5.5 mm, positivo al centro) y el **jumper J48** puesto | Por micro-USB la Jetson se frena por bajo voltaje: B1 lo mide con `carga.py`, y B4 no da cifras válidas. Consigue la fuente antes de B4. |
| **microSD de 64 GB** (≥ 32 GB) y un lector en la Mac | Con menos espacio no caben B4 a B8: el archivo de swap de prueba de B4 (2 GB), la imagen de B5 (≈ 0.85 GB; las de B6 a B8 le suman una capa chica cada una) y los volúmenes. |
| **Cable de red** de la Jetson al router (el kit de la Nano no trae Wi-Fi) | Por Wi-Fi (un adaptador USB) también funciona; la hoja supone el cable. |
| Un **cable micro-USB de datos** (no solo de carga) para la consola serie | La primera configuración pide monitor y teclado por HDMI. |
| Un **ventilador** en el disipador (no se pudo confirmar que el kit lo traiga) | B4 corre igual: solo valen las corridas «sin ventilador», y su decisión lo dice. |

**La Mac**: Apple Silicon (`uname -m` = `arm64`; así `buildx` construye para la Jetson sin emulación), Docker Desktop prendido, `ffmpeg` (`brew install ffmpeg`, para B3), ≈ 10 GB libres (la imagen de la microSD pesa 6.56 GB) y el repositorio al día en `~/Documents/ML_from_scratch`.

**De la rama «Tu GPU en casa»**: la estación 4 (A4) hecha, con su modelo en la Mac en `~/dojo-a4/modelo/` (`model.onnx` con opset 13, `labels.json`, `preprocesado.json`, `paridad.json`, `export.json`) y su `.venv` en `~/dojo-a4/.venv`. B2 a B8 usan ese modelo; B7 vuelve a la laptop (`ssh laptop-dojo`, A2 y A4 hechas) para reentrenarlo. Si A4 todavía no está, B2 tiene un plan B (una ResNet-50 de ImageNet en `~/dojo-b2-imagenet`) que sirve para la velocidad, pero no para la exactitud ni para B7.

**Scripts que nunca han corrido en una Jetson** (si uno truena, se arregla el script y el zip antes de seguir, en una sesión de Claude Code): todo lo de `jetson/` de las 8 estaciones, `grabar-sd.sh` y `consola-serie.sh` (B1, con la microSD de verdad), `llevar.sh`/`traer.sh` por SSH (B2 a B8), `mandar.sh` y `correr.sh` con el runtime de NVIDIA (B5), `servicio.sh` con `unless-stopped` y un corte de luz de verdad (B6), las ranuras con TensorRT de verdad y `reentrenar-laptop.sh` (B7), y el `/sys` real que lee el vigía (B8).

## Cómo se usa esta hoja

**Las máquinas.** Cada paso dice dónde va:
- **Mac** = Terminal de tu Mac. Casi todo se corre aquí: la Mac le manda los comandos a la Jetson por SSH (`ssh jetson-dojo '…'`).
- **Jetson** = un comando que corre en la Jetson; casi siempre va dentro de un `ssh jetson-dojo '…'` desde la Mac. Con `ssh -t` es porque pide la contraseña de `sudo`.
- **Consola serie** = la primera configuración de la Jetson, por el cable micro-USB (`bash mac/consola-serie.sh`, solo en B1).
- **Laptop** = la laptop de «Tu GPU en casa», desde la Mac con `ssh laptop-dojo` (solo en B7).
- **A mano** = algo que haces tú con el robot (mirar una etiqueta, mover la cámara, tapar la luz, desconectar la corriente).

**Las carpetas** (las fija el código de cada estación; no las cambies, porque una estación lee lo que dejó la anterior por su ruta):
- En la **Mac**, cada estación vive en `~/dojo-bN/`. **B1 a B4** ponen el kit directo ahí (`~/dojo-b1` … `~/dojo-b4`). **B5 a B8** lo ponen en una subcarpeta, `~/dojo-bN/borde-<id>/`, porque al lado guardan lo que no es del kit: `~/dojo-b5/contexto/` y `~/dojo-b5/respaldo/`; `~/dojo-b6/secretos/token` y `~/dojo-b6/recibido/` (la base de eventos y las fotos, que también usan B7 y B8); `~/dojo-b7/campo/`, `~/dojo-b7/reentreno/` y `~/dojo-b7/paquete/`; `~/dojo-b8/puente.json` y `~/dojo-b8/buzon.jsonl`.
- Cada carpeta lleva el kit **más el `pipeline/` de la solución**, copiados del repositorio: para correr la hoja se usa el pipeline ya resuelto (el kit trae el esqueleto). Al copiar, el `/.` copia el contenido de la carpeta y así no se anida si la carpeta ya existía.
- Lo que pasa de una estación a otra: `~/dojo-b2/decision.json` (el engine elegido) → B3; `~/dojo-b3/decision.json` → B4; `~/dojo-b4/decision.json` → B5 (B7 solo usa su cifra de memoria libre, copiada en su `caso.env`); `~/dojo-b5/borde-contenedor/decision.json` → B6; `~/dojo-b6/borde-offline/decision.json` → B7; `~/dojo-b7/borde-ota/decision.json` → B8.
- En la **Jetson**, cada estación vive en `~/dojo/<algo>/`: `~/dojo/jetson/` (B1), `~/dojo/tensorrt/`, `~/dojo/modelo/`, `~/dojo/fotos/` y `~/dojo/motores/` (B2), `~/dojo/camara/` (B3), `~/dojo/memoria/` (B4), `~/dojo/contenedor/` (B5), `~/dojo/offline/` (B6), `~/dojo/ota/` (B7) y `~/dojo/vigila/` (B8). Desde B5, además, los volúmenes de Docker `dojo-motores` (los engines), `dojo-datos` (el buffer de eventos, B6) y `dojo-modelos` (las ranuras, B7).
- El alias de SSH es **`jetson-dojo`** (lo deja B1 en `~/.ssh/config`), tu usuario en la Jetson es **`dojo`** y donde la hoja dice `192.168.1.60` va la IP de tu Jetson.

**Los puertos** (ninguno cambia de uso entre estaciones): 5000/udp el video RTP de la Jetson a la Mac (B3) · 8080 el MJPEG de `--ver` en la Jetson (B3) · 5005 el registro de imágenes en la Mac (`registry:3`, B5 a B8; el 5000 de la Mac es de AirPlay) · 8765 el receptor de eventos en la IP privada de la Mac (B6 a B8) · 9982 Prometheus, 9983 Alertmanager, 9984 Grafana, 9985 el puente y 9986 el buzón de alertas, todos en 127.0.0.1 de la Mac (B8).

**Qué pegarle a Claude y dónde termina.** En cada estación, pega cada salida tal cual, con su encabezado `### nombre`, en **un archivo de texto por estación** (`jetson.log`), y copia las capturas que pide el último paso. Al final de la estación, abre una sesión nueva de Claude Code en el repo y dile «corre la estación BN de IA en el borde con esto», con ese `jetson.log` y los archivos. Esa sesión:
1. guarda todo en `apps/taller-ai/kits/borde-<id>-solucion/corridas/` (`corridas/LEEME.md` dice qué secciones lee);
2. corre `python3 contenido.py …` en la solución: cada sección `### nombre` llena la `salida` del comando de la página que lleva ese nombre, y la página deja de decir «Salida pendiente»;
3. cambia los textos y los `[supuesto]` de `caso.env` que la corrida tumbó, y publica.

**Orden y tiempo.** B1 → B2 → … → B8, sin saltarse ninguna: cada una deja algo que usa la siguiente (la 5 la imagen, la 6 el buffer y el receptor, la 7 las ranuras). Con la Jetson son ≈ 12 a 13 h de reloj, casi todo esperar (la descarga de la imagen, construir engines, las corridas de calor de 10 min, la sombra y las 2 h de banda de B8). Repartido así, cada día cabe en una tarde:

| Día | Qué | Con la Jetson |
|---|---|---|
| 1 | B1 y B2 | ≈ 2 h 30 min, más bajar 6.56 GB |
| 2 | B3 y B4 | ≈ 2 h 30 min (B4 son 5 corridas de 10 min más enfriar) |
| 3 | B5 y B6 | ≈ 1 h 45 min |
| 4 | B7, con la laptop | ≈ 2 h 30 min (≈ 40 min son etiquetar fotos a mano) |
| 5 | B8 | ≈ 3 h 30 min (2 h son dejar la banda corriendo) |

Entre un día y otro, la Jetson puede quedarse apagada: desde B6 la banda vuelve sola al prenderla (`--restart unless-stopped`).

## B1 · Conoce la caja · ≈ 1 h 15 min con la Jetson, más bajar 6.56 GB

Todo desde `~/dojo-b1/` en la Mac (abajo, «Preparar»). Cada salida se pega, tal cual, en `kits/borde-conoce-solucion/corridas/jetson.log`, bajo un encabezado `### <sección>` (los nombres de abajo). Las capturas (`a-mano.json`, `antes-crudo.txt`, `jetson-crudo.txt`, `carga-crudo.txt`, `mac-ssh.txt`) se copian a `corridas/` también. Donde dice `192.168.1.60` va la IP de tu Jetson, y donde dice `dojo`, tu usuario.

**Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b1/pipeline
cp -R apps/taller-ai/kits/borde-conoce/. ~/dojo-b1/
cp apps/taller-ai/kits/borde-conoce-solucion/pipeline/*.py ~/dojo-b1/pipeline/
cd ~/dojo-b1
python3 verificar.py mundo scripts
```

**0. Antes (Mac, 5 min).** Mira el JetBot y llena `entrada/a-mano.json` (CLAUDE.md, «La identificación»): la etiqueta de la tarjeta de abajo (945-13450-0000-**100** o **-000**), la cámara, la fuente, el J48 y la microSD. Quita `"muestra": true` y la `nota`. Si la microSD trae algo que quieras (cuadernos del JetBot, fotos), respáldalo ahora: grabar la borra.

**1. Qué trae hoy (Mac → Jetson, 2 min; solo si arranca con la imagen del JetBot).** La IP sale en la pantallita del robot.
```bash
ssh jetbot@<la-ip-del-oled> 'head -1 /etc/nv_tegra_release; cat /proc/device-tree/model; echo'
```
→ `### j2 release`. Si dice `REVISION: 7.x`, sáltate el paso 2.

**2. Grabar la microSD (Mac, 20–40 min, casi todo descarga).**
```bash
curl -L --fail -o ~/Downloads/jetson-nano-jp461-sd-card-image.zip \
  https://developer.download.nvidia.com/embedded/L4T/r32_Release_v7.1/JP_4.6.1_b110_SD_Card/Jeston_Nano/jetson-nano-jp461-sd-card-image.zip
ls -l ~/Downloads/jetson-nano-jp461-sd-card-image.zip
unzip -l ~/Downloads/jetson-nano-jp461-sd-card-image.zip
```
→ `### m3 descarga` (debe decir 6561246401 bytes; `unzip -l` da el tamaño descomprimido). Con la microSD en el lector:
```bash
bash mac/grabar-sd.sh ~/Downloads/jetson-nano-jp461-sd-card-image.zip
```
→ `### m3 revisar` (1–3 min: CRC, tamaño, sha256 y la lista de discos). Debe decir «adentro: sd-blob-b01.img, 13816037376 bytes»: el zip trae una sola imagen de 13.8 GB, y una microSD más chica se rechaza. Busca el `diskN` de tu microSD por su tamaño y:
```bash
bash mac/grabar-sd.sh ~/Downloads/jetson-nano-jp461-sd-card-image.zip disk4   # TU diskN
```
→ `### m3 grabar` (≈ 3 a 12 min: son 13.8 GB a 20–80 MB/s; pide escribir el disco otra vez y, antes de desmontar, la contraseña de la Mac; Ctrl+T muestra el avance). Anota el sha256 que imprimió en `caso.env` → `SHA256_IMAGEN=`.

**3. La primera vez, por la consola serie (Mac + Jetson, 10–15 min).** microSD en la Jetson, jumper J48 puesto, cable de red al router, micro-USB **de datos** a la Mac, y el barril (prende sola).
```bash
ls /dev/cu.usbmodem*
```
→ `### m4 puertos` (≈ 1 min después de prender).
```bash
bash mac/consola-serie.sh
```
Licencia, idioma, teclado, zona (America/Mexico_City), nombre de la Jetson `jetson-dojo`, **tu usuario `dojo`** y tu contraseña, red `eth0`, partición al máximo, modo MAXN. Si la pantalla sale vacía: barra espaciadora. Copia lo que se vio → `### s4 primera`. Ya con tu usuario, en la consola:
```bash
ip -4 -o addr show eth0
head -1 /etc/nv_tegra_release
```
→ `### s4 ip`. Salir de screen: Ctrl+A, K, y. Aparta la IP en tu router para la Jetson.

**4. Tu llave y el SSH (Mac + Jetson, 10 min).** En la Mac (si ya tienes la llave, sáltate `ssh-keygen`):
```bash
ssh-keygen -t ed25519 -f ~/.ssh/jetson-dojo -C "mac a jetson-dojo"
cat >> ~/.ssh/config <<'CONF'

Host jetson-dojo
  HostName 192.168.1.60
  User dojo
  IdentityFile ~/.ssh/jetson-dojo
  IdentitiesOnly yes
CONF
ssh dojo@192.168.1.60 'mkdir -p ~/dojo'
scp -r jetson ~/.ssh/jetson-dojo.pub dojo@192.168.1.60:~/dojo/
```
→ `### m5 copiar`.
```bash
ssh -t dojo@192.168.1.60 'sudo bash ~/dojo/jetson/usuario.sh dojo ~/dojo/jetson-dojo.pub'
```
Cuando pregunte, **en otra terminal** de la Mac: `ssh -i ~/.ssh/jetson-dojo -o IdentitiesOnly=yes dojo@192.168.1.60 'id -un; hostname'`; si entró sin contraseña, escribe «si». → `### j5 usuario` (≈ 2 min).
```bash
bash mac/probar-ssh.sh jetson-dojo
cat entrada/mac-ssh.txt
```
→ `### m5 probar` (≈ 10 s; la muestra vieja se mueve sola a `entrada/anteriores/`).

**5. Sin escritorio y la ficha (Jetson, 5 min).**
```bash
ssh -t jetson-dojo 'sudo python3 ~/dojo/jetson/leer-jetson.py --salida ~/dojo/antes-crudo.txt'
```
→ `### j6 antes` (≈ 10 s; `sudo` pide la contraseña de tu usuario).
```bash
ssh -t jetson-dojo 'sudo systemctl set-default multi-user.target && sudo reboot'
```
→ `### j6 default`. ≈ 1 min después:
```bash
ssh -t jetson-dojo 'sudo python3 ~/dojo/jetson/leer-jetson.py'
mkdir -p entrada/anteriores && for f in antes-crudo jetson-crudo; do mv entrada/$f.txt entrada/anteriores/$f-$(date +%Y%m%d-%H%M%S).txt; done
scp jetson-dojo:~/dojo/antes-crudo.txt jetson-dojo:~/dojo/jetson-crudo.txt entrada/
```
→ `### j6 leer`.

**6. La energía (Jetson, ≈ 8 min).** Jetson en la mesa, barril y J48, nadie más usándola.
```bash
ssh -t jetson-dojo 'sudo nvpmodel -q'
```
→ `### j7 nvpmodel` (si no dice MAXN y 0: `ssh -t jetson-dojo 'sudo nvpmodel -m 0'` y otra vez `-q`). Luego, **sin** `sudo`, `ssh jetson-dojo 'nvpmodel -q'` → `### j7 nvpmodel-sin-sudo`: los scripts de B2 lo corren así. Si sin `sudo` no imprime el modo, avísale a la sesión de B1: hay que cambiar `construir.sh` y `medir.sh` de B2 antes de correrla.
```bash
ssh -t jetson-dojo 'sudo timeout 5 tegrastats --interval 1000'
```
→ `### j7 tegrastats`. Prueba también **sin** `sudo` (`ssh jetson-dojo 'timeout 5 tegrastats --interval 1000'` → `### j7 tegrastats-sin-sudo`): ¿sale igual, con `GR3D_FREQ` en `%@MHz`? Y anota qué dice `cat /sys/bus/i2c/drivers/ina3221x/6-0040/iio:device0/rail_name_0`.
```bash
ssh -t jetson-dojo 'sudo python3 ~/dojo/jetson/carga.py 5'
mv entrada/carga-crudo.txt entrada/anteriores/carga-crudo-$(date +%Y%m%d-%H%M%S).txt
scp jetson-dojo:~/dojo/carga-crudo.txt entrada/
```
→ `### j7 carga` (≈ 6.5 min).

**7. Todo junto (Mac, 1 min).**
```bash
python3 pipeline/ficha.py && python3 pipeline/tegra.py && python3 pipeline/revisar.py
python3 verificar.py
```
(con la solución en `pipeline/`, o la tuya) → `### m9 verificar`. Luego, en `kits/borde-conoce-solucion/`: `bash probar.sh <carpeta> && bash probar-fallas.sh <carpeta> && python3 contenido.py <carpeta>`, `node tools/check.mjs`, y publicar.

**Lo que la corrida real confirma (y dónde se corrige):**
- el sha256 de la imagen (`caso.env` → `SHA256_IMAGEN`); el tamaño descomprimido ya se sabe (13,816,037,376 bytes, del índice del zip);
- cómo alimenta el Waveshare JetBot a la Nano (¿por los pines de 5 V, por el barril?) y si el J48 está en la orilla de la tarjeta (CLAUDE.md, «La identificación»; `a-mano.json`);
- los supuestos de `caso.env`: `MEM_DISPONIBLE_MIN_MB` (2,800), `DISCO_LIBRE_MIN_GB` (16), `VOLTAJE_MIN_MV` (4,750), `TEMP_OJO`;
- si `tegrastats` y `nvpmodel -q` necesitan `sudo` en la Nano (B2 los corre sin `sudo`), y los nombres reales de los rieles (`POM_5V_IN`, `POM_5V_GPU`, `POM_5V_CPU`) y su ruta en `/sys/bus/i2c/drivers/ina3221x/6-0040/iio:device0/`;
- el tamaño de zram (¿4 × 506,368 kB = 1,978 MiB?) y cuánto cuesta el escritorio (la muestra dice 842 MiB);
- los tiempos de CLAUDE.md (primer arranque, `usuario.sh`, `carga.py 5`).


## B2 · Del modelo al borde · ≈ 45–75 min con la Jetson, casi todo esperando

Pide la estación 1 hecha (`ssh jetson-dojo` entra como `dojo`; sin escritorio; MAXN; la fuente de barril) y la 4 en la Mac, en `~/dojo-a4/` con su `.venv` y su `modelo/` (si no está, el plan B de abajo). Cada salida se pega tal cual en `kits/borde-tensorrt-solucion/corridas/jetson.log`, bajo su encabezado `### …`, y las 10 capturas de `~/dojo/tensorrt/capturas/` se copian a `corridas/capturas/`.

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b2/pipeline && cp -R apps/taller-ai/kits/borde-tensorrt/. ~/dojo-b2/
cp apps/taller-ai/kits/borde-tensorrt-solucion/pipeline/*.py ~/dojo-b2/pipeline/
cd ~/dojo-b2
python3 verificar.py mundo scripts contrato capturas
ls ~/dojo-a4/modelo/ ~/dojo-a4/.venv/bin/python
```
- Lo que deberías ver: 4/4 en verde y los 5 archivos del contrato (`model.onnx`, `labels.json`, `preprocesado.json`, `paridad.json`, `export.json`).
- **Plan B**, si `~/dojo-a4/modelo/` no existe: `~/dojo-a4/.venv/bin/python mac/resnet50-imagenet.py ~/dojo-a4 ~/dojo-b2-imagenet`. En los pasos de abajo, cambia `~/dojo-a4` por `~/dojo-b2-imagenet`. Sin las 13 clases, la tabla sale sin exactitud: solo velocidad y paridad.

1. **`### m2 llevar`** · **Mac** · ≈ 1–2 min (≈ 150 MB por la red).
   ```bash
   bash mac/llevar.sh ~/dojo-a4
   ```
2. **`### j3 preparar`** · **Jetson** · 1–3 min. Pide la contraseña de `dojo` para `sudo apt`.
   ```bash
   ssh -t jetson-dojo 'bash ~/dojo/tensorrt/preparar.sh'
   ```
3. **`### j3 capacidades`** · **Jetson** · segundos.
   ```bash
   ssh jetson-dojo 'python3 ~/dojo/tensorrt/capacidades.py'
   ```
   - Lo que deberías ver (no medido): TensorRT 8.2.1.x, compute capability 5.3, `platform_has_fast_fp16 True` y `platform_has_fast_int8 False`. **Pega el texto exacto**: confirma la versión y la razón de «INT8 no».
4. **`### j4 fp32`**, **`### j4 fp16`** y **`### j4 int8`** · **Jetson** · 4–8 min cada una (estimado). Que no haya nada más corriendo.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh fp32'
   ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh fp16'
   ssh jetson-dojo 'bash ~/dojo/tensorrt/construir.sh int8'
   ```
   - En `int8`, busca si sale el aviso «Int8 support requested on hardware without native Int8 support» y pégalo tal cual, salga o no.
   - Si se detiene con `### alto` por memoria, revisa `ssh jetson-dojo 'systemctl get-default'` (debe decir `multi-user.target`). Si la Jetson se reinicia sola mientras construye, es la fuente.
5. **`### j5 fp32`**, **`### j5 fp16`** y **`### j5 int8`** · **Jetson** · ≈ 1 min cada una.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh fp32'
   ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh fp16'
   ssh jetson-dojo 'bash ~/dojo/tensorrt/medir.sh int8'
   ```
   - Lo que deberías ver (no medido): FP16 cerca de los 36 FPS que publica NVIDIA (≈ 28 ms) y FP32 cerca de la mitad; INT8, no mejor que FP32.
6. **`### j6 inferir`** · **Jetson** · segundos. Es lo menos probado del kit (`motor.py` con `libcudart` por ctypes): si truena, pega el error completo.
   ```bash
   ssh jetson-dojo 'cd ~/dojo/fotos && python3 ~/dojo/tensorrt/inferir.py fp16 test/Fruit/Apple/Golden-Delicious/Golden-Delicious_001.jpg test/Vegetables/Tomato/Vine-Tomato/Vine-Tomato_040.jpg'
   ```
7. **`### j6 fp32`** y **`### j6 fp16`** · **Jetson** · unos minutos cada una (estimado: ≈ 14 ms de preprocesado por foto más la red, por 1,601 fotos).
   ```bash
   ssh jetson-dojo 'python3 ~/dojo/tensorrt/evaluar.py fp32'
   ssh jetson-dojo 'python3 ~/dojo/tensorrt/evaluar.py fp16'
   ```
8. **`### m8 traer`** y **`### m8 verificar`** · **Mac** · segundos.
   ```bash
   bash mac/traer.sh
   python3 pipeline/motores.py && python3 pipeline/exactitud.py && python3 pipeline/tabla.py
   python3 verificar.py
   ```
   - Lo que deberías ver: 9/9, y `listo` diciendo «tu Jetson», con el engine elegido y sus FPS.
9. **Manda a la sesión**: `jetson.log`, las 10 capturas, `tabla.md` y `decision.json`. Los engines se quedan en la Jetson (`~/dojo/motores/`): la estación 3 usa el elegido.

**Después de la corrida** (la sesión que la reciba): pegar `jetson.log` y las capturas en `kits/borde-tensorrt-solucion/corridas/`, seguir `corridas/LEEME.md` (rehacer la página con `contenido.py`) y revisar lo que la corrida confirma:
- la versión de `trt.__version__`, `platform_has_fast_int8` y el aviso de INT8 en 8.2.1;
- que `cudaMemcpy` y `libcudart.so.10.2` funcionen por ctypes;
- los tiempos de construir y evaluar, y el pico de memoria al construir (contra `RESERVA_CONSTRUIR_MIB`);
- los umbrales `[supuesto]` de `caso.env`;
- si la deriva del Pillow de la Jetson es la que midió `mac/sesgo.py` (dmax ≈ 0.75 en el tensor);
- y que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py`.


## B3 · La cámara en tiempo real · ≈ 25–35 min con la Jetson

Pide:
- **la estación 1 hecha**: `ssh jetson-dojo` entra; sin escritorio; MAXN; la fuente de barril.
- **la estación 2 hecha**: el engine elegido en `~/dojo/motores/` y `~/dojo-b2/decision.json` en la Mac.
- **la estación 4 en la Mac**: en `~/dojo-a4/`, con su `.venv`.
- **`ffmpeg` en la Mac**: `brew install ffmpeg`.
- **la cámara en CAM0**, conectada con la Jetson **apagada**: conectarla en caliente puede dañar la cámara o el puerto.

Cada salida se pega tal cual en `kits/borde-camara-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Las 5 capturas de `~/dojo/camara/capturas/`, `prueba.jpg` y unos JPEG de `cuadros/` se copian a `corridas/capturas/`.

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b3/pipeline && cp -R apps/taller-ai/kits/borde-camara/. ~/dojo-b3/
cp apps/taller-ai/kits/borde-camara-solucion/pipeline/*.py ~/dojo-b3/pipeline/
cd ~/dojo-b3
python3 verificar.py mundo scripts capturas
ls ~/dojo-b2/decision.json ~/dojo-a4/.venv/bin/python && ffmpeg -version | head -1
```

1. **`### m1 llevar`** · **Mac**, con la Jetson prendida · segundos.
   ```bash
   cp ~/dojo-b2/decision.json entrada/estacion2/
   bash mac/llevar.sh
   ```
   - Debe nombrar tu engine, ya sin «MUESTRA». Mientras no traigas tus capturas, `verificar.py capturas` dirá «otro engine»: es esperado.
2. **`### j1 preparar`** y **`### j1 info`** · **Jetson** · ≈ 10 s y segundos.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/camara/preparar.sh'
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --info'
   ```
   - La línea que decide todo: «cv2 4.1.1 · GStreamer: YES». **Si dice NO**, agrega `--lector tubo` a cada `camara.py` de abajo y dilo en el log. Además pega la salida de `ssh jetson-dojo "python3 -c 'import cv2; print(cv2.__file__)'"`.
3. **`### j2 probar-camara`** y **`### j2 gst-launch`** · **Jetson**, sin nada más usando la cámara · ≈ 30 s y ≈ 5 s.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/camara/probar-camara.sh'
   ssh jetson-dojo "gst-launch-1.0 -e nvarguscamerasrc sensor-id=0 num-buffers=90 ! 'video/x-raw(memory:NVMM), width=1280, height=720, framerate=30/1, format=NV12' ! fakesink"
   ```
   - Pega completas las líneas `GST_ARGUS: … FR = …`: confirman los modos de `mundo/imx219.json`.
4. **`### m2 foto`** · **Mac** · segundos.
   ```bash
   bash mac/traer.sh && open entrada/cuadros/prueba.jpg
   ```
   - Agrega una línea al log: ¿la foto sale enfocada, del color correcto y al derecho? Si sale rojiza, mira «Si algo se detiene». Si sale de cabeza, `CAP_FLIP=2` en `caso.env` y vuelve a correr `bash mac/llevar.sh`.
5. **`### j3 cadena`** · **Jetson** · ≈ 10 s. Es la cadena real con `nvvidconv` en el VIC, sin Python.
   ```bash
   ssh jetson-dojo 'cd ~/dojo/camara && timeout -s INT 10 gst-launch-1.0 -e -v $(python3 gst.py --imprimir camara vic | sed "s/appsink.*/fpsdisplaysink video-sink=fakesink text-overlay=false sync=false/") 2>&1 | grep -o "rendered.*" | tail -3'
   ```
   - Debe dar `average:` cerca de 30. Si sale «could not link» o «erroneous pipeline», pégalo: confirma o corrige la caja y `interpolation-method=1`.
6. **`### j4 camara-cpu`** y **`### j4 camara-vic`** · **Jetson**, con un cartón de leche frente a la cámara · ≈ 70 s cada una.
   ```bash
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente camara --pre cpu --orden Milk'
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente camara --pre vic --orden Milk'
   ```
   - Lo que deberías ver (no medido; muestra): cpu cerca de 19 FPS y vic cerca de 28. La primera confirma o corrige los ≈ 19.6 ms del preprocesado en la CPU.
7. **`### m5 llevar`** · **Mac** · ≈ 15 s.
   ```bash
   ~/dojo-a4/.venv/bin/python mac/hacer-video.py ~/dojo-a4 entrada/video
   bash mac/llevar.sh
   ```
8. **`### j5 video-cpu`** y **`### j6 video-vic`** · **Jetson** · ≈ 1.5 min y ≈ 1 min.
   ```bash
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente video --pre cpu --cada-cuadro'
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente video --pre vic --cada-cuadro'
   ```
9. **`### j7 ver`** · **Jetson**, más el navegador de la Mac · 60 s.
   ```bash
   ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --fuente camara --pre vic --orden Milk --segundos 60 --ver 8080 --guardar-cada 5 --salida /tmp/ver.txt'
   ```
   - Mientras corre, abre `http://jetson-dojo.local:8080/` en la Mac. Si no abre, usa la IP de `ssh jetson-dojo hostname -I`. Anota qué se veía y con cuánto retraso, a ojo.
10. **`### m7 cuadros`** · **Mac** · segundos.
    ```bash
    mkdir -p entrada/cuadros && scp 'jetson-dojo:dojo/camara/cuadros/*.jpg' entrada/cuadros/ && ls entrada/cuadros && open entrada/cuadros
    ```
11. **`### j7 stream`** · **Mac** (2 terminales) y **Jetson** · ≈ 1 min.
    ```bash
    bash mac/ver-stream.sh
    ```
    En otra terminal de la Mac, con la IP que imprimió `ver-stream.sh`:
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/camara/stream.sh <IP de tu Mac>'
    ```
    - Ctrl+C en la Jetson para parar. Pega lo que imprimió cada uno y si `ffplay` mostró la cámara. Debe aparecer en ≈ 1 s aunque `ffplay` abra después de la Jetson (`stream.sh` manda un cuadro clave cada segundo). Si no muestra nada, revisa que el firewall de la Mac deje entrar UDP 5000.
12. **`### j7 grabar`** · **Jetson** · ≈ 15 s.
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/camara/grabar.sh 10'
    ```
13. **`### m8 traer`** y **`### m8 verificar`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh
    python3 pipeline/tiempos.py && python3 pipeline/veredictos.py && python3 pipeline/presupuesto.py
    python3 verificar.py
    ```
    - Debe dar 8/8, y `listo` debe decir «tu Jetson», con el modo elegido, sus FPS y la latencia.
14. **Manda a la sesión** `jetson.log`, las 5 capturas, `prueba.jpg`, 2 o 3 JPEG de `cuadros/`, `presupuesto.md` y `decision.json`. `grabado.mp4` se queda en la Jetson (`~/dojo/camara/video/`).

**Si algo se detiene**:
- «Failed to create CaptureSession» o «No cameras available»:
  1. `ssh jetson-dojo "ps aux | grep -E 'gst-launch|camara.py'"` y cierra lo que siga vivo.
  2. `ssh -t jetson-dojo 'sudo systemctl restart nvargus-daemon'`.
  3. Si sigue igual, apaga la Jetson, revisa que el cable CSI esté derecho y bien asentado en los dos extremos, y prende.
- Foto rojiza (la IMX219-160 de Waveshare): el `camera_overrides.isp` de la wiki de Waveshare va en `/var/nvidia/nvcam/settings/` (664, root:root); después, reinicia `nvargus-daemon`. Es una descarga: decide tú.
- `### alto` de `camara.py`: pégalo completo, con el arreglo que propone.
- «nvbuf_utils: Could not get EGL display connection»: pégalo y di si la cadena siguió corriendo.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-camara-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `probar-jetson.sh`, `python3 contenido.py <dir> ~/dojo-a4 <dir-pj>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma:
   - el OpenCV 4.1.1 con «GStreamer: YES» (y si no, que el `tubo` aguante solo);
   - la caja, `interpolation-method=1` y el `VIC_FREQ` de `tegrastats` mientras corre `vic`;
   - los modos del IMX219 y el formato de `GST_ARGUS` contra `mundo/imx219.json` y la regex de `tiempos.py`;
   - si hizo falta el `.isp`;
   - los ≈ 19.6 ms del preprocesado en la CPU y los FPS de cada modo;
   - `UMBRAL_P`, `VOTO_VENTANA` y las metas de `caso.env`, con los falsos ok del video;
   - que el RTP llegue a `ffplay` y que `grabar.sh` deje un mp4 que abra;
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py`.


## B4 · 4 GB para todo · ≈ 2 h con la Jetson: 5 corridas de 10 min más enfriar

Pide:
- **las estaciones 1 a 3 hechas**: `ssh jetson-dojo` entra; sin escritorio; la fuente de barril con J48; el engine de la estación 2 en `~/dojo/motores/`; `~/dojo/camara/` de la estación 3 y `~/dojo-b3/decision.json` en la Mac;
- **la cámara en CAM0** apuntando a un cartón de leche **con buena luz** (cada corrida dura 10 min);
- **el ventilador en J15** y la Jetson en la mesa, sin nada más corriendo.

Cada salida se pega tal cual en `kits/borde-memoria-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Todo `~/dojo/memoria/capturas/` se copia a `corridas/capturas/`.

**Si algo se corta a la mitad** (el modo de `nvpmodel` sobrevive al reinicio):
```bash
ssh -t jetson-dojo 'pkill -INT -f "[c]amara.py"; sudo nvpmodel -m 0; echo 1 | sudo tee /sys/devices/pwm-fan/temp_control; bash ~/dojo/memoria/swap.sh ver'
```
Si `swap.sh ver` muestra el archivo de swap o faltan los 4 zram: `ssh -t jetson-dojo 'bash ~/dojo/memoria/swap.sh quitar-archivo; bash ~/dojo/memoria/swap.sh zram-on'`. (Desde la revisión, `sostenido.sh` también restaura si se cae el SSH, y su captura dice `restaurado si|NO`.)

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b4/pipeline && cp -R apps/taller-ai/kits/borde-memoria/. ~/dojo-b4/
cp apps/taller-ai/kits/borde-memoria-solucion/pipeline/*.py ~/dojo-b4/pipeline/
cd ~/dojo-b4
python3 verificar.py mundo scripts capturas
ls ~/dojo-b3/decision.json
```

1. **`### m1 llevar`** · **Mac**, con la Jetson prendida · segundos.
   ```bash
   cp ~/dojo-b3/decision.json entrada/estacion3/ && bash mac/llevar.sh
   ```
2. **`### j1 preparar`** · **Jetson** · ≈ 5 s.
   ```bash
   ssh -t jetson-dojo 'sudo -v && bash ~/dojo/memoria/preparar.sh'
   ```
3. **`### j1 sys`** · **Jetson** · segundos. (Más tarde, al cambiar al modo 5 W, anota si `nvpmodel -m 1` pide reiniciar: no hay fuente para JetPack 4.6.) Resuelve casi todos los `[por verificar]`: las rutas de `/sys`, los topes, las zonas térmicas, el ventilador, `NvMapMemUsed`, `CmaTotal` y el servicio de zram.
   ```bash
   ssh jetson-dojo 'nvpmodel -q; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq; ls /sys/class/devfreq/; cat /sys/devices/gpu.0/devfreq/57000000.gpu/max_freq /sys/devices/gpu.0/devfreq/57000000.gpu/available_frequencies; for z in /sys/devices/virtual/thermal/thermal_zone*; do echo $z $(cat $z/type) $(cat $z/temp); done; ls /sys/devices/pwm-fan/; cat /sys/devices/pwm-fan/temp_control /sys/devices/pwm-fan/target_pwm; grep -i nvmap /proc/meminfo; grep -e MemTotal -e CmaTotal /proc/meminfo; systemctl cat nvzramconfig | head -20; cat /proc/swaps; lsblk -d'
   ```
4. **`### j2 tegrastats`** · **Jetson** · ≈ 10 s. Sin `sudo`, con `sudo` y por un tubo: ¿sale igual, y llega línea por línea?
   ```bash
   ssh -t jetson-dojo 'sudo -v && timeout 3 tegrastats --interval 1000; timeout 3 sudo tegrastats --interval 1000; timeout 4 tegrastats --interval 1000 | cat'
   ```
5. **`### j2 registrar`** · **Jetson** · ≈ 35 s.
   ```bash
   ssh -t jetson-dojo 'sudo -v && python3 ~/dojo/memoria/registrar.py --etiqueta prueba --segundos 30 --sudo && tail -3 ~/dojo/memoria/capturas/registrar-prueba.csv'
   ```
6. **`### j2 kill9`** · **Jetson** · ≈ 15 s. Un corte a la mala: ¿cuántas filas quedan y la última está entera?
   ```bash
   ssh jetson-dojo 'cd ~/dojo/memoria && (python3 registrar.py --etiqueta corte > /dev/null 2>&1 &); sleep 12; pkill -9 -f "[r]egistrar.py --etiqueta corte"; sleep 1; pkill -f "[t]egrastats --interval"; grep -c "^[0-9]" capturas/registrar-corte.csv; tail -1 capturas/registrar-corte.csv'
   ```
7. **`### m3 prediccion`** · **Mac** · lo que tardes. **Antes** del paso 8, llena `entrada/prediccion.json` con tus 6 partidas en MiB (sistema, gstreamer, cuda, bibliotecas, engine, resto) y de dónde sacaste cada una.
   ```bash
   cat entrada/prediccion.json
   ```
8. **`### j3 escalones`** · **Jetson** · ≈ 2 min (usa la cámara).
   ```bash
   ssh -t jetson-dojo 'sudo -v && python3 ~/dojo/memoria/escalones.py'
   ```
   - Lo que deberías ver (no medido; muestra): el escalón `engine` cuesta ≈ 10 veces lo que pesa el engine en disco, por las bibliotecas.
9. **`### j4 swap-ver`** · **Jetson** · segundos.
   ```bash
   ssh -t jetson-dojo 'bash ~/dojo/memoria/swap.sh ver'
   ```
10. **`### j4 presion-zram`** · **Jetson** · ≈ 1–2 min.
    ```bash
    ssh -t jetson-dojo 'python3 ~/dojo/memoria/presion.py --config zram --con-camara'
    ```
    - Lo que deberías ver: que se detiene por la guarda («motivo guarda … el de zram × 0.xx»), no que pide todo. El zram guarda sus páginas comprimidas en la misma RAM, así que cada MiB libre de zram cuenta solo × (1 − k); anota el `zram_ram_por_mib` (k) de la cabecera: el de la muestra (0.52) es un supuesto.
11. **`### j4 archivo`** · **Jetson** · ≈ 2–4 min (`dd` de 2 GB a la microSD).
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/memoria/swap.sh zram-off && bash ~/dojo/memoria/swap.sh archivo'
    ```
12. **`### j4 presion-archivo`** · **Jetson** · ≈ 5–10 min (es la microSD: lento a propósito).
    ```bash
    ssh -t jetson-dojo 'python3 ~/dojo/memoria/presion.py --config archivo --con-camara'
    ```
13. **`### j4 sin-swap`** · **Jetson** · ≈ 1–2 min.
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/memoria/swap.sh quitar-archivo && cat /proc/swaps && python3 ~/dojo/memoria/presion.py --config sin-swap --con-camara'
    ```
14. **`### j4 zram-on`** · **Jetson** · segundos. Debe quedar como de fábrica.
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/memoria/swap.sh zram-on && bash ~/dojo/memoria/swap.sh ver'
    ```
15. **Las 5 corridas de 10 min** · **Jetson** · ≈ 12–17 min cada una (enfría sola antes de empezar: ventilador al máximo hasta < 45 °C, hasta 5 min; si no baja, no corre y lo dice: espera unos minutos y repite el mismo comando). No uses `--sin-esperar`. Si una sale «abortada» (código 3), pégala igual: la Jetson regresa sola.
    - **`### j5 m0-ven`**:
      ```bash
      ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 0 si'
      ```
    - **`### j5 m0-ven-clocks`**:
      ```bash
      ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 0 si --clocks'
      ```
    - **`### j5 m1-ven`**:
      ```bash
      ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 1 si'
      ```
    - **`### j5 m1-sin`** (mira si el ventilador de verdad se para y anótalo):
      ```bash
      ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 1 no'
      ```
    - **`### j5 m0-sin`** (la más caliente, al final):
      ```bash
      ssh -t jetson-dojo 'bash ~/dojo/memoria/sostenido.sh 0 no'
      ```
16. **`### j5 despues`** · **Jetson** · segundos. Debe decir MAXN, `temp_control` 1, zram en `/proc/swaps` y 0 líneas de swap en `/etc/fstab`.
    ```bash
    ssh jetson-dojo 'nvpmodel -q; cat /sys/devices/pwm-fan/temp_control; cat /proc/swaps; grep -c swap /etc/fstab'
    ```
17. **`### m8 traer`** y **`### m8 verificar`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh
    python3 pipeline/registro.py && python3 pipeline/presupuesto.py && python3 pipeline/swap.py && python3 pipeline/energia.py
    python3 verificar.py
    ```
    - Debe dar 8/8, y `listo` debe decir «tu Jetson», con lo libre, el swap, el modo y el ventilador elegidos.
18. **Manda a la sesión** `jetson.log`, todo `capturas/`, `presupuesto.md`, `swap.md`, `energia.md` y `decision.json`.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-memoria-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `probar-jetson.sh`, `python3 contenido.py <dir> <dir-pj>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma (la tabla de `[por verificar]` está en `b4-notas.md` y en `mundo/muestras/LEEME.md`):
   - con `j1 sys`: las rutas de `max_freq` de la GPU, los topes reales del modo 5 W (¿921.6 y 614.4?), los nombres y el orden de las zonas térmicas, la forma de `pwm-fan`, `CmaTotal`, `NvMapMemUsed` y el servicio `nvzramconfig`;
   - con `j2 tegrastats`: si hace falta `sudo`, si sale línea por línea por un tubo y el formato exacto de la línea en 4.6.1;
   - el costo real del contexto de CUDA y de las bibliotecas (contra los 600–800 MiB de NVIDIA), y si cabe un segundo engine para la estación 7;
   - lo que tarda el `dd` de 2 GB, los MB escritos a la microSD y los FPS con el archivo de swap;
   - que `temp_control=0` + `target_pwm=0` pare el ventilador del JetBot, cuánto consume (`FAN_MW`) y si está fuera de `POM_5V_IN`;
   - los FPS de 5 W (la muestra los escala con la GPU: 18.8), si MAXN sin ventilador llega al freno, y el texto de `dmesg` del refresh de la DRAM;
   - los umbrales `[supuesto]` de `caso.env`;
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py`.


## B5 · Un contenedor ARM64 · ≈ 45 min: ≈ 15 son los arranques

Pide:
- **las estaciones 1 a 4 hechas**: `ssh jetson-dojo` entra; sin escritorio; la fuente de barril con J48; el engine de la estación 2 y `~/dojo/camara/` de la estación 3 en la Jetson; `~/dojo-b4/decision.json` en la Mac;
- **la estación 4 de «Tu GPU en casa»** con su modelo en `~/dojo-a4/modelo/` (es el ONNX que va dentro de la imagen);
- **Docker Desktop prendido en la Mac**;
- **la cámara en CAM0** apuntando a un cartón de leche, y la Jetson sin nada más corriendo.

Cada salida se pega tal cual en `kits/borde-contenedor-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Todo `entrada/` de la Mac y `~/dojo/contenedor/capturas/` de la Jetson se copian a `corridas/capturas/`. Donde dice `<ip_mac>` va la IP que imprime `registro.sh`, y donde dice `<huella>`, la etiqueta que imprime `construir.sh` (también está en `entrada/registro.txt`, sección `### jetson`).

**Si algo se corta a la mitad**:
```bash
ssh jetson-dojo 'docker rm -f banda; docker ps -a'
```
Si `daemon.json` quedó mal:
```bash
ssh -t jetson-dojo 'sudo python3 ~/dojo/contenedor/daemon_json.py --deshacer && sudo pkill -SIGHUP dockerd'
```

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b5/borde-contenedor/pipeline && cp -R apps/taller-ai/kits/borde-contenedor/. ~/dojo-b5/borde-contenedor/
cp apps/taller-ai/kits/borde-contenedor-solucion/pipeline/*.py ~/dojo-b5/borde-contenedor/pipeline/
cd ~/dojo-b5/borde-contenedor
ls ~/dojo-b4/decision.json ~/dojo-a4/modelo/model.onnx && docker version --format '{{.Server.Version}}'
```

1. **`### m1 estacion4`** · **Mac** · segundos.
   ```bash
   cp ~/dojo-b4/decision.json entrada/estacion4/ && python3 verificar.py mundo scripts
   ```
2. **`### m2 contexto`** y **`### m2 construir`** · **Mac** · ≈ 10 s y 1–3 min (la primera vez baja `l4t-base`, ≈ 245 MB).
   ```bash
   bash mac/contexto.sh
   bash mac/construir.sh
   ```
   - Anota la `<huella>` que imprime. Si el `docker` se queda colgado sin imprimir nada, es el *credential helper* de Docker Desktop: abre Docker Desktop y vuelve a intentar.
3. **`### m3 inspeccionar`** · **Mac** · ≈ 30 s.
   ```bash
   bash mac/inspeccionar.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): arm64, la base por digest, ≈ 854 MB, y el `### alto` de la GPU con código 3.
4. **`### m4 respaldar`** · **Mac** · ≈ 10 s. Es tu copia propia de la base (riesgo 6): guárdala fuera de la Mac también.
   ```bash
   bash mac/respaldar-base.sh
   ```
5. **`### m4 registro`** · **Mac** · 10–30 s (la primera vez baja `registry:3`). Anota la `ip_mac` que imprime.
   ```bash
   bash mac/registro.sh subir
   ```
6. **`### m5 viejo`** · **Mac** · 1–5 min. Es la prueba del Docker 20.10 en la Mac (baja `docker:20.10.21-dind`).
   ```bash
   bash mac/viejo.sh --base ~/dojo-b5/respaldo/l4t-base-r32.7.1-arm64.tar.gz
   ```
7. **`### m6 llevar`** · **Mac**, con la Jetson prendida · segundos.
   ```bash
   bash mac/llevar.sh
   ```
8. **`### j1 preparar`** · **Jetson** · ≈ 5 s.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/contenedor/preparar.sh'
   ```
   - Si dice que `dojo` no está en el grupo `docker`, corre `ssh -t jetson-dojo 'sudo usermod -aG docker dojo'`, vuelve a entrar y repite. Pégalo también.
9. **`### j1 docker`** · **Jetson** · segundos. Resuelve la versión de Docker, los `.csv` reales y el `daemon.json` de fábrica.
   ```bash
   ssh jetson-dojo 'docker version; docker info 2>/dev/null | grep -iE "runtimes|default runtime|cgroup|storage driver|insecure"; ls -la /etc/nvidia-container-runtime/host-files-for-container.d/; wc -l /etc/nvidia-container-runtime/host-files-for-container.d/*.csv; cat /etc/nvidia-container-runtime/host-files-for-container.d/{cuda,cudnn,tensorrt,visionworks}.csv; cat /etc/docker/daemon.json; dpkg -l | grep -E "nvidia-container|nvidia-docker|docker.io" | cut -c1-90'
   ```
   - Copia además los 5 `.csv` reales a `corridas/capturas/csv/`: `scp 'jetson-dojo:/etc/nvidia-container-runtime/host-files-for-container.d/*.csv' <repo>/apps/taller-ai/kits/borde-contenedor-solucion/corridas/capturas/csv/`.
10. **`### m7 mandar`** · **Mac** · minutos (≈ 350 MB por la red y `docker load` en la microSD).
    ```bash
    bash mac/mandar.sh
    ```
11. **`### j2 daemon-json`** · **Jetson** · segundos. Pide la contraseña de `dojo`.
    ```bash
    ssh -t jetson-dojo 'sudo python3 ~/dojo/contenedor/daemon_json.py --agregar <ip_mac>:5005 && sudo pkill -SIGHUP dockerd && sleep 2 && docker info 2>/dev/null | grep -A3 -iE "runtimes|insecure"'
    ```
    - Debe seguir apareciendo `nvidia` en `Runtimes`, ahora con tu registro en `Insecure Registries`.
12. **`### j2 jalar`** · **Jetson** · 1–3 min. Las capas que ya trajo `mandar` salen como «Already exists».
    ```bash
    ssh jetson-dojo 'bash ~/dojo/contenedor/jalar.sh <ip_mac>:5005/dojo/banda:<huella>'
    ```
13. **`### j3 nvidia`** · **Jetson** · ≈ 5 s. Es lo que el runtime monta de verdad.
    ```bash
    ssh jetson-dojo 'docker run --rm --runtime nvidia --entrypoint sh dojo/banda:<huella> -c "env | grep NVIDIA; ls /dev/nvhost-ctrl-gpu /dev/nvmap; ls /usr/lib/aarch64-linux-gnu/libnvinfer.so.8* /usr/local/cuda-10.2/lib64/libcudart.so*; python3 -c \"import tensorrt; print(tensorrt.__version__)\"; cat /proc/device-tree/model; echo; ls /sys/firmware"'
    ```
    - Lo que deberías ver (no medido): `NVIDIA_VISIBLE_DEVICES=all`, los dos `/dev`, `libnvinfer.so.8.2.1` y `libcudart.so.10.2` (que dentro de la imagen no existen) y `8.2.1.8`. Si `/proc/device-tree/model` no se lee, se confirma por qué `correr.sh` pasa `DOJO_TARJETA`.
14. **`### j3 arranques`** · **Jetson** · 10–15 min (el primer arranque construye el engine).
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/contenedor/arranques.sh'
    ```
    - A la mitad, en otra terminal de la Mac, pega también la salida de `ssh jetson-dojo 'docker ps; docker stats --no-stream banda'` (la columna STATUS dice si el `HEALTHCHECK` va `starting` o `healthy`).
    - Lo que deberías ver (muestra): el primer arranque construye en minutos (B2 estimó 4–8) y el segundo reusa en segundos. El tercero, sin `--runtime nvidia`, sale con el alto 3.
15. **`### j4 sobrecosto`** · **Jetson** · ≈ 3 min. Son los mismos 60 s de cámara, fuera y dentro del contenedor.
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/contenedor/sobrecosto.sh'
    ```
16. **`### j4 cgroup`** · **Jetson** · segundos.
    ```bash
    ssh jetson-dojo 'docker volume ls; docker system df; ls /sys/fs/cgroup/memory/docker | head -3; grep -i nvmap /proc/meminfo; ls ~/dojo/contenedor/capturas'
    ```
17. **`### m8 traer`** y **`### m8 verificar`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh
    python3 pipeline/imagen.py && python3 pipeline/arranques.py && python3 pipeline/contenedor.py
    python3 verificar.py
    ```
    - Debe dar 8/8, y `listo` debe decir «tu Jetson», con la imagen y su digest, el primer arranque contra el reuso, el sobrecosto y el límite de memoria.
18. **Manda a la sesión**: `jetson.log`, todo `entrada/` y `capturas/`, los 5 `.csv`, `imagen.md`, `arranques.md`, `contenedor.md` y `decision.json`. La imagen y el volumen `dojo-motores` se quedan en la Jetson: la estación 6 arranca desde ahí. Guarda `~/dojo-b5/respaldo/` en un disco aparte.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-contenedor-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `probar-jetson.sh` (con `DOCKER_CONFIG` sin `credsStore` si Docker se cuelga), `python3 contenido.py <dir> <dir-pj>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma (la tabla de `[por verificar]` está en `b5-notas.md`, `mundo/muestras/LEEME.md` y `mundo/csv-jetpack461/LEEME.md`):
   - con `j1 docker`: la versión real de Docker (20.10.7 o 20.10.21) en `caso.env` (`DOCKER_VIEJO`) y los 5 `.csv` reales, que reemplazan los reconstruidos de `mundo/csv-jetpack461/` (y si hay algún `.csv` de OpenCV);
   - con `j3 nvidia`: que el runtime monte TensorRT y la GPU en esta imagen, `tensorrt.__version__` dentro y si `/proc/device-tree` se esconde;
   - con `j3 arranques`: el tiempo real de construir el engine dentro (contra la estación 2), `RESERVA_CONSTRUIR_MIB`, `ARRANQUE_REUSO_MAX_S`, el `HEALTHCHECK` en el Docker 20.10 y la cámara con el lector `tubo` dentro;
   - con `j4 sobrecosto` y `j4 cgroup`: el sobrecosto real (`SOBRECOSTO_FPS_MAX_PCT`), los picos del cgroup v1 y si nvmap cuenta contra `--memory`;
   - con `m7 mandar` y `j2 jalar`: `RED_MB_S` y los tiempos de llevar la imagen;
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py` y el pipeline (`arranques.leer()`, `contenedor.sobrecosto()`), no la captura.


## B6 · Sin internet · ≈ 45 min con la Jetson, más ≈ 10 min de la prueba en Docker

Pide:
- **la estación 5 hecha**: la imagen `dojo/banda:<huella>` en la Mac y en la Jetson; el volumen `dojo-motores` con el engine; el registro de la Mac en el 5005, en `insecure-registries` de la Jetson; y `~/dojo-b5/borde-contenedor/decision.json`;
- **Docker Desktop prendido**, y la Mac y la Jetson en la misma red, por cable;
- **la cámara en CAM0** y la Jetson con la fuente de barril. En el paso 12 se le corta la luz a propósito.

Cada salida se pega tal cual en `kits/borde-offline-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Todo `entrada/` de la Mac y `~/dojo/offline/capturas/` de la Jetson se copian a `corridas/capturas/`. Donde dice `<ip_mac>` va la IP de la Mac; donde dice `<huella>`, la etiqueta que imprime `construir.sh`.

**Si algo se corta a la mitad**:
```bash
ssh jetson-dojo 'bash ~/dojo/offline/servicio.sh quitar; docker ps -a'
```
Si la red de la Jetson se quedó apagada (`sin-red.sh` la vuelve a prender sola), reconecta el cable o, por la consola serie de la estación 1:
```bash
sudo nmcli networking on
```

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b6/borde-offline/pipeline && cp -R apps/taller-ai/kits/borde-offline/. ~/dojo-b6/borde-offline/
cp apps/taller-ai/kits/borde-offline-solucion/pipeline/*.py ~/dojo-b6/borde-offline/pipeline/
cd ~/dojo-b6/borde-offline
ls ~/dojo-b5/borde-contenedor/decision.json && docker images dojo/banda
```

1. **`### m1 estacion5`** · **Mac** · segundos.
   ```bash
   cp ~/dojo-b5/borde-contenedor/decision.json entrada/estacion5/ && python3 verificar.py mundo scripts receptor
   ```
2. **`### m2 construir`** · **Mac** · ≈ 10 s. Anota la `<huella>`.
   ```bash
   bash mac/contexto.sh && bash mac/construir.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): las capas de la B5 y **1 capa nueva**. Si `docker` se queda colgado sin imprimir nada, es el *credential helper* de Docker Desktop: ábrelo y vuelve a intentar.
3. **`### m2 subir`** · **Mac** · segundos. Anota la línea que imprime para `jalar.sh`.
   ```bash
   bash mac/subir.sh
   ```
4. **`### m3 probar-py36`** · **Mac** · ≈ 10 min. Es la prueba del receptor y del buffer con Python 3.6 en Docker. Las capturas quedan en `entrada/`.
   ```bash
   bash mac/probar-py36.sh
   ```
5. **`### m4 token-receptor`** · **Mac** · segundos. El token **no** se imprime. Si macOS pregunta si Python puede recibir conexiones, di que sí.
   ```bash
   bash mac/token.sh && bash mac/receptor.sh arrancar && bash mac/token.sh --llevar && bash mac/llevar.sh
   ```
6. **`### j1 preparar`** · **Jetson** · ≈ 5 s.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/offline/preparar.sh'
   ```
7. **`### j1 jalar`** · **Jetson** · segundos (una capa).
   ```bash
   ssh jetson-dojo 'bash ~/dojo/offline/jalar.sh <ip_mac>:5005/dojo/banda-offline:<huella>'
   ```
8. **`### j2 servicio`** · **Jetson** · ≈ 1 min.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/offline/servicio.sh instalar'
   ```
9. **`### j2 estado`** · **Jetson** · ≈ 1 min.
   ```bash
   ssh jetson-dojo 'sleep 60; bash ~/dojo/offline/estado.sh; ls -la /tmp/argus_socket; docker logs banda 2>&1 | head -30'
   ```
   - Lo que deberías ver (no medido): `banda` y `enviador` `Up … (healthy)`, `/tmp/argus_socket` como socket (`srw…`), y el atraso del buffer en 0 o casi.
10. **`### j3 sin-red`** · **Jetson** · ≈ 7 min (5 sin red). Pega lo del segundo comando.
    ```bash
    ssh -t jetson-dojo 'sudo -v && bash ~/dojo/offline/sin-red.sh'
    ssh jetson-dojo 'cat ~/dojo/offline/capturas/sin-red.log ~/dojo/offline/capturas/sin-red-interruptor.log; tail -5 ~/dojo/offline/capturas/sin-red.txt'
    ```
    - El `sudo -v` va antes porque `sin-red.sh` se suelta de la terminal y deja un interruptor de root que vuelve a prender la red pase lo que pase (a más tardar 2 min después del tiempo sin red). `sin-red-interruptor.log` debe decir «red cortada» y «red de vuelta (código 0)».
    - Lo que deberías ver (no medido): el atraso crece mientras no hay red y se vacía en segundos cuando vuelve, con 0 huecos y 0 perdidos. En `### escrituras` sale **lo que escribe la microSD por evento**, la primera medición real.
11. **`### m5 resumen`** · **Mac** · segundos. Da el tamaño real de las fotos (`FOTO_KB`).
    ```bash
    bash mac/resumen.sh; ls -la ~/dojo-b6/recibido/fotos | head; du -sh ~/dojo-b6/recibido/fotos
    ```
12. **`### j4 antes`** · **Jetson** · segundos. Justo después, **desconecta la corriente de la Jetson 10 s** y vuelve a conectarla.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/offline/despues-del-corte.sh --antes'
    ```
13. **`### j4 despues`** · **Jetson** · segundos. Cuando vuelva el SSH (≈ 1–2 min), sin arrancar nada a mano:
    ```bash
    ssh jetson-dojo 'bash ~/dojo/offline/despues-del-corte.sh; date; timedatectl'
    ```
    - Lo que deberías ver (no medido): `banda` y `enviador` arriba solos, `integrity_check ok`, a lo más 1 perdido, sin `.tmp` sueltos, el socket de Argus como socket, y los segundos desde el arranque por debajo de `ARRANQUE_MAX_S` (180). La hora puede estar mal: no hay pila ni NTP.
14. **`### j4 sin-cable`** · **Jetson** · ≈ 5 min · opcional. Es lo mismo, pero con el cable de red quitado durante el arranque: `--antes`, corta la luz, quita el cable, conecta la luz, espera 3 min, pon el cable y corre `despues-del-corte.sh`. Dice cuánto retrasa `NetworkManager-wait-online`.
15. **`### j5 disco-lleno`** · **Jetson** · ≈ 5 min. Pide `sudo` (`mkfs.ext4` y `mount -o loop` de una imagen de 64 MB; la microSD del sistema no se llena).
    ```bash
    ssh -t jetson-dojo 'sudo -v && bash ~/dojo/offline/disco-lleno.sh'
    ```
16. **`### j5 limpieza`** · **Jetson** · segundos. Confirma que no quedó nada montado.
    ```bash
    ssh jetson-dojo 'mount | grep dojo-lleno; docker ps -a; df -h /'
    ```
17. **`### m6 traer`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh
    ```
18. **`### m6 verificar`** · **Mac** · segundos.
    ```bash
    python3 pipeline/entrega.py && python3 pipeline/cortes.py && python3 pipeline/disco.py && python3 pipeline/offline.py && python3 verificar.py
    ```
    - Debe dar 10/10, y `listo` debe decir «tu Jetson», con la entrega sin huecos, el arranque solo después del corte y el disco lleno sin caerse.
19. **Manda a la sesión**: `jetson.log`, todo `entrada/` y `capturas/`, `entrega.md`, `cortes.md`, `disco.md`, `offline.md` y `decision.json`. Los dos contenedores se quedan corriendo en la Jetson, y el receptor en la Mac (`bash mac/receptor.sh parar` lo detiene). La estación 7 parte de las fotos dudosas en `~/dojo-b6/recibido/fotos/`.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-offline-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `python3 contenido.py <carpeta de logs>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma (la tabla de `[por verificar]` está en `b6-notas.md`):
   - con `j3 sin-red`: las escrituras reales por evento en la microSD (la MUESTRA dice 14,208 B), `VACIAR_MAX_S` y `ESPERA_MAX_S`;
   - con `m5 resumen`: `FOTO_KB`, `UMBRAL_DUDA`, `FOTO_CADA` y `FOTO_MAX_HORA`;
   - con `j4 despues` y `j4 sin-cable`: `ARRANQUE_MAX_S`, `failed to start container` en el journal, el orden de `docker.service` y `nvargus-daemon`, el reloj después del corte y `NetworkManager-wait-online`;
   - con `j1 preparar`: la versión real de Docker 20.10.x y las opciones de montaje de `/`;
   - con `j5 disco-lleno`: que en ext4 se porte como en el tmpfs de la Mac;
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py` y el pipeline, no la captura.


## B7 · Actualizar en campo · ≈ 2 h 30 min con la Jetson y la laptop: ≈ 40 min son etiquetar a mano y ≈ 35 min, esperar la sombra y la vigilancia

Pide:
- **la estación 6 hecha**: `banda` y `enviador` corriendo en la Jetson con `dojo/banda-offline:<huella>`; el receptor en la Mac con `~/dojo-b6/recibido/` lleno de eventos y fotos dudosas (mientras más, mejor; ≈ 400 es un buen lazo); el registro `registry:3` en el 5005; y `~/dojo-b6/borde-offline/decision.json`;
- **la estación 4 de «Tu GPU en casa» hecha**: en la laptop, `~/dojo/entrenar/` con el dataset, la imagen PyTorch y `corridas/laptop-fp16/pesos.pt`; en la Mac, `~/dojo-a4/` con su `.venv` y `modelo/`;
- `ssh jetson-dojo` y `ssh laptop-dojo` sin contraseña, Docker Desktop prendido y todo en la misma red, por cable;
- **ningún** tiempo de esta hoja se midió en la Jetson ni en la laptop: son estimaciones del kit.

Cada salida se pega tal cual en `kits/borde-ota-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Todo `entrada/` de la Mac y `~/dojo/ota/capturas/` de la Jetson se copian a `corridas/capturas/`. Donde dice `<ip_mac>` va la IP de la Mac; `<huella>` es la etiqueta que imprime `construir.sh`; `<version>` es la `m2-<sha12>` que imprime `paquete.py`.

**Si algo se corta a la mitad**: el modelo activo no cambia hasta `promover`. Para ver dónde quedó:
```bash
ssh jetson-dojo 'bash ~/dojo/ota/estado.sh; docker ps -a'
```
Si la banda quedó parada después de un `docker kill` o de un corte, `unless-stopped` no la levanta: `ssh jetson-dojo 'docker start banda'`. Al arrancar, `reparar` limpia las copias a medias.

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b7/borde-ota/pipeline && cp -R apps/taller-ai/kits/borde-ota/. ~/dojo-b7/borde-ota/
cp apps/taller-ai/kits/borde-ota-solucion/pipeline/*.py ~/dojo-b7/borde-ota/pipeline/
cd ~/dojo-b7/borde-ota
ls ~/dojo-b6/borde-offline/decision.json ~/dojo-b6/recibido/recibido.db ~/dojo-a4/modelo/model.onnx && docker images dojo/banda-offline
```

1. **`### m1 estacion6`** · **Mac** · segundos.
   ```bash
   cp ~/dojo-b6/borde-offline/decision.json entrada/estacion6/ && python3 verificar.py mundo scripts
   ```
2. **`### m2 construir`** · **Mac** · ≈ 30 s. Anota la `<huella>`.
   ```bash
   bash mac/contexto.sh && bash mac/construir.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): las capas de la B6 y **1 capa nueva**.
3. **`### m3 subir`** · **Mac** · segundos. Anota la línea que imprime para `jalar.sh`.
   ```bash
   bash mac/subir.sh
   ```
4. **`### m4 pruebas`** · **Mac** · ≈ 7 min.
   ```bash
   bash mac/probar-ranuras.sh && bash mac/probar-py36.sh && bash mac/probar-rollback.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): las 11 reglas, Python 3.6 OK y los 5 escenarios del rollback, todos con `fallas 0`.
5. **`### m5 llevar`** · **Mac** · segundos. Copia los scripts a `~/dojo/ota/` de la Jetson.
   ```bash
   bash mac/llevar.sh
   ```
6. **`### j1 preparar`** · **Jetson** · ≈ 10 s.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/ota/preparar.sh'
   ```
   - Lo que deberías ver (MUESTRA): la imagen de la B6, los volúmenes, la banda arriba y MemAvailable con la banda (la B4 dio ≈ 2,106 MiB en su muestra).
7. **`### j2 jalar`** · **Jetson** · segundos (una capa).
   ```bash
   ssh jetson-dojo 'bash ~/dojo/ota/jalar.sh <ip_mac>:5005/dojo/banda-ota:<huella>'
   ```
8. **`### j3 servicio`** · **Jetson** · ≈ 1 min. Reinstala `banda` y `enviador` con la imagen nueva y el volumen `dojo-modelos`.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/ota/servicio.sh instalar'
   ```
   - Lo que deberías ver (no medido): `banda` y `enviador` `(healthy)`. La MUESTRA de este paso salió de la Mac y no se parece en el enviador ni en los logs: manda la tuya.
9. **`### j4 adoptar`** · **Jetson** · segundos.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/ota/ota.sh adoptar'
   ```
   - Lo que deberías ver (MUESTRA): la ranura `a` lista con `m1-<sha12>` y el engine de la B5 reusado (la misma llave, sin construir).
10. **`### m6 juntar`** · **Mac** · segundos.
    ```bash
    python3 mac/juntar.py
    ```
    - Lo que deberías ver: `~/dojo-b7/campo/eventos.csv` y las fotos copiadas, cada una con su sha256 revisado.
11. **`### m7 etiquetar`** · **Mac** · ≈ 40 min a mano (estimación para ≈ 400 fotos). Abre las fotos de 20 en 20 y llena la columna `etiqueta` del CSV que dice el script; repite hasta que `--revisar` diga 0 vacías. Pega solo la salida de `--revisar`.
    ```bash
    python3 mac/etiquetar.py && python3 mac/etiquetar.py --abrir 20
    python3 mac/etiquetar.py --revisar
    ```
    - La sugerencia es la orden, no lo que dijo el modelo. Si la foto no sirve, márcala para descartar. Anota cuántas veces corregiste la orden.
12. **`### m8 lazo`** · **Mac** · segundos.
    ```bash
    python3 pipeline/lazo.py && cat ~/dojo-b7/campo/lazo.md
    ```
    - Lo que deberías ver: ≈ 30 % de las fotos en campo-test y al menos 5 etiquetadas por clase.
13. **`### l1 reentreno`** · **Mac → laptop** · ≈ 1 min de copias + ≈ 2–5 min en la GPU (estimación).
    ```bash
    bash mac/reentrenar-laptop.sh && cat entrada/reentreno.txt
    ```
    - Lo que deberías ver (MUESTRA de la laptop; el ensayo REAL fue en MPS): `cuda fp16`, campo-test antes y después, la prueba de la A4 sin caer más de 0.5 pt, y la paridad del ONNX OK.
14. **`### m9 paquete`** · **Mac** · ≈ 30 s. Anota la `<version>`.
    ```bash
    ~/dojo-a4/.venv/bin/python pipeline/paquete.py --reentreno ~/dojo-b7/reentreno
    ```
    - Si **no pasa el gate**, no sigas: vuelve al paso 11 con más fotos (con 60 fotos de campo-test el EE es de ± 6 pt; para ± 2 pt hacen falta ≈ 525).
15. **`### m10 llevar-paquete`** · **Mac** · 1–10 s por cable (lo mide). Pega también `entrada/llevar-<version>.txt`.
    ```bash
    bash mac/llevar.sh --paquete ~/dojo-b7/paquete/<version> && cat entrada/llevar-<version>.txt
    ```
16. **`### j5 instalar`** · **Jetson** · ≈ 10–20 s.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/ota.sh instalar <version>'
    ```
    - Lo que deberías ver (MUESTRA): la ranura `b` copiada y la activa sigue siendo `a`.
17. **`### j6 construir`** · **Jetson** · ≈ 8 min con la banda parada (la MUESTRA de la B5 da 446.53 s de construir).
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/construir.sh b'
    ```
    - Lo que deberías ver (MUESTRA): primero el intento en caliente sale con **código 6** (no hay memoria con la banda corriendo); luego la ventana, `resultado lista`, `s_construir`, `s_parada` y `verificacion True`. Si el intento en caliente **sí** construye, anótalo: entonces la ventana sobra.
18. **`### j7 sombra`** · **Jetson** · ≈ 26 min de espera. Mira los pares con `estado.sh` cada tanto; pega el primer comando y el último `estado.sh`.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/ota.sh sombra iniciar b'
    ssh jetson-dojo 'bash ~/dojo/ota/estado.sh'
    ```
    - Lo que deberías ver (no medido): el tope del contenedor en 1408 MB, la banda sin caer de 15 FPS, y los pares subiendo hasta 1,000.
19. **`### j8 evaluar`** · **Jetson** · segundos.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/ota.sh evaluar'
    ```
    - Dice `promover`, `esperar` (faltan pares) o `rechazar`, con sus razones. Si rechaza: `ssh jetson-dojo 'bash ~/dojo/ota/ota.sh sombra parar'`, salta al paso 22 y anota por qué.
20. **`### j9 promover`** · **Jetson** · segundos. Solo si `evaluar` dijo promover.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/ota.sh promover'
    ```
21. **`### j10 vigilar`** · **Jetson** · ≈ 10–11 min.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/vigilar.sh'
    ```
    - Lo que deberías ver (no medido): `confirmar` después de ≥ 400 productos, o el regreso solo a `a` con su razón.
22. **`### j11 historial`** · **Jetson** · segundos.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/ota/ota.sh historial'
    ```
23. **`### m11 traer`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh && python3 pipeline/ota.py && python3 verificar.py
    ```
    - Debe dar 10/10, y `decision.json` no debe decir `"muestra"`.
24. **Manda a la sesión**: `jetson.log`, todo `entrada/` y `capturas/`, `~/dojo-b7/campo/lazo.md`, `~/dojo-b7/reentreno/reentreno.json`, `ota.md` y `decision.json`, más cuántas etiquetas corregiste. La banda se queda corriendo con el modelo que haya ganado.

**Opcional, no está en la hoja**: ver el regreso automático de verdad promoviendo con `ota.sh promover --forzar` una ranura que la sombra rechazó. Deja la banda ≈ 3 arranques sin el modelo nuevo antes de regresar.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-ota-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `python3 contenido.py <carpeta de logs>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma (la lista de `[por verificar]` completa está en `b7-notas.md` §7):
   - con `j1` y `j7`: MemAvailable con la banda y con dos engines, y si la banda aguanta 15 FPS con la sombra (se estimaron ≈ 16 FPS de promedio);
   - con `j6`: si construir en caliente falla de verdad (la guarda de 2,324 MiB es `[supuesto]` de la B2), los segundos de la ventana y si `docker update --memory` en caliente funciona con Docker 20.10;
   - con `j6` y `j7`: si los engines cuentan contra `--memory` (nvmap);
   - con `m10` y `j5`: los MB/s reales por cable y cuánto tarda el sha256 de 99 MB en la Nano;
   - con `l1`: el tiempo del reentreno en la laptop, y si campo-test mejora ≥ 2 pt sin que la prueba caiga más de 0.5;
   - con `m7`: cuántas etiquetas corrigió la persona contra la orden;
   - las escrituras a la microSD durante una OTA (`/sys/block/mmcblk0/stat`) y los segundos hasta el regreso automático;
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py` y el pipeline, no la captura.

**Para la estación 8 (`vigila`)**: parte de `decision.json` (`borde/ota v1`): la ranura activa, la versión, el historial de promociones y regresos, y el criterio con su sha256. La sombra deja `sombra-<version>.csv` (los pares), `sombra-<version>-ms.csv` (los ms crudos) y `evaluacion.json` en `/datos/ota/` (volumen `dojo-datos`); el puntero `estado.json` y las ranuras viven en `/modelos` (volumen `dojo-modelos`). La vigilancia lee las cuentas en vivo de `/dev/shm/dojo-banda.json` (B6) y deja su veredicto en `estado.json`. Las métricas de campo llegan por el buffer de la B6.


## B8 · Vigilar lo que no ves · ≈ 3 h 30 min con la Jetson: ≈ 13 min de pruebas en la Mac, 2 h de banda antes de la referencia de campo, 20 min sin red y 30–40 min con la luz cambiada

Pide:
- **la estación 7 hecha**: `banda` y `enviador` con `dojo/banda-ota:<huella>` en la Jetson, `~/dojo/ota/` y `~/dojo/offline/` en la Jetson, el receptor de la B6 en la Mac con `~/dojo-b6/recibido/`, el registro `registry:3` en el 5005 y `~/dojo-b7/borde-ota/decision.json`;
- `ssh jetson-dojo` sin contraseña y `sudo` para `sin-red.sh` (iptables); Docker Desktop prendido; la A4 en `~/dojo-a4` (solo para la referencia);
- **ninguno** de estos tiempos se midió en la Jetson: son estimaciones del kit.

Cada salida se pega tal cual en `kits/borde-vigila-solucion/corridas/jetson.log`, bajo su encabezado `### …`. Todo `entrada/` de la Mac y `~/dojo/vigila/capturas/` de la Jetson se copian a `corridas/capturas/`. Donde dice `<ip_mac>` va la IP de la Mac; `<huella>` es la etiqueta que imprime `construir.sh`.

**Si algo se corta a la mitad**: `sin-red.sh` deja, al poner su regla de iptables, un proceso de root que la quita a los N minutos aunque se caiga el SSH o aprietes Ctrl+C (con Ctrl+C la quita en ese momento). Sin `ssh -t` y `sudo -v` no corta nada: imprime ✗. Si lo vuelves a correr antes de que pasen los N minutos, el proceso anterior quita la regla nueva antes de tiempo: espera a que termine. Para volver a la imagen de la B7:
```bash
ssh jetson-dojo 'bash ~/dojo/vigila/servicio.sh regresar; docker ps -a'
```
Para volver al receptor de la B6 en la Mac: `bash mac/receptor.sh parar && bash ~/dojo-b6/borde-offline/mac/receptor.sh arrancar`.

**0. Preparar** · **Mac** · ≈ 1 min. No se pega nada.
```bash
cd ~/Documents/ML_from_scratch && git pull
mkdir -p ~/dojo-b8/borde-vigila/pipeline && cp -R apps/taller-ai/kits/borde-vigila/. ~/dojo-b8/borde-vigila/
cp apps/taller-ai/kits/borde-vigila-solucion/pipeline/* ~/dojo-b8/borde-vigila/pipeline/
cd ~/dojo-b8/borde-vigila
ls ~/dojo-b7/borde-ota/decision.json ~/dojo-b6/recibido/recibido.db && docker images dojo/banda-ota
```

1. **`### m1 estacion7`** · **Mac** · segundos.
   ```bash
   cp ~/dojo-b7/borde-ota/decision.json entrada/estacion7/ && python3 verificar.py mundo scripts
   ```
   - Lo que deberías ver: `mundo` en verde con la imagen de abajo `dojo/banda-ota:<tu huella>` (en el kit, la MUESTRA `1ee99bb49f6e`).
2. **`### m2 construir`** · **Mac** · ≈ 1 min. Anota la `<huella>` y la línea para `jalar.sh`.
   ```bash
   bash mac/contexto.sh && bash mac/construir.sh && bash mac/subir.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): las capas de la B7 y **1 capa nueva**; `subir` solo sube esa (≈ 100 KB).
3. **`### m3 pruebas`** · **Mac** · ≈ 13 min.
   ```bash
   bash mac/probar-py36.sh && bash mac/probar-vigila.sh
   ```
   - Lo que deberías ver (medido en la Mac de la sesión): `ok 27/27` y `fallas 0`.
4. **`### m4 receptor y vigilancia`** · **Mac** · ≈ 1 min (la primera vez baja Prometheus, Alertmanager y Grafana). Si macOS pregunta si Python puede recibir conexiones, di que sí.
   ```bash
   bash ~/dojo-b6/borde-offline/mac/receptor.sh parar; bash mac/receptor.sh arrancar && bash mac/vigilancia.sh arrancar && bash mac/vigilancia.sh estado
   ```
   - Lo que deberías ver: el receptor en el 8765 con `/metricas`; Prometheus, Alertmanager y Grafana en 127.0.0.1:9982–9984; `Watchdog` prendida y, en `python3 mac/buzon.py leer 5`, un latido por minuto.
5. **`### m5 llevar`** · **Mac** · segundos.
   ```bash
   bash mac/llevar.sh
   ```
6. **`### j1 preparar`** · **Jetson** · ≈ 10 s. **Pega todo**: es la primera vez que se ve el `/sys` real.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/vigila/preparar.sh'
   ```
   - Lo que deberías ver (MUESTRA): las zonas `AO-therm CPU-therm GPU-therm PLL-therm PMIC-Die thermal-fan-est`, con PMIC-Die fija en 100000; `System clock synchronized: no` si la bodega no tiene internet; en 5 W, 2 núcleos en línea y la GPU a 640 MHz.
7. **`### j2 jalar`** · **Jetson** · segundos (una capa).
   ```bash
   ssh jetson-dojo 'bash ~/dojo/vigila/jalar.sh <ip_mac>:5005/dojo/banda-vigila:<huella>'
   ```
8. **`### j3 servicio`** · **Jetson** · ≈ 1–2 min.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/vigila/servicio.sh instalar'
   ```
   - Lo que deberías ver: `banda` y `enviador` `(healthy)` con la imagen `banda-vigila`, el supervisor de la B7 con su ranura activa y `fase normal`, y en `### vigia` los procesos `vigia.py` y `vigia_banda.py` (así salió REAL en los contenedores de la Mac).
9. **`### j4 vigia-una-vez`** · **Jetson** · ≈ 2 s.
   ```bash
   ssh jetson-dojo 'bash ~/dojo/vigila/vigia-una-vez.sh'
   ```
   - Lo que deberías ver: `### validar ok`, el modo deducido de sysfs, `### imagen n … errores 0 ms …` y un registro de ≈ 1.1 KB. **Anota los `ms` del gancho**: en la Mac son 0.338 ms; en el Cortex-A57 se esperan 10 veces más o peor `[por verificar]`.
10. **`### m6 hora y registro`** · **Mac** · segundos, después de ≥ 10 min de banda.
    ```bash
    python3 pipeline/hora.py && python3 pipeline/registro.py
    ```
    - Lo que deberías ver: un `boot_id` con atraso mediano ≈ 1 s, y `reloj_jetson_s` ≈ 0 si la Jetson tiene NTP (o el desfase real si no); ≈ 1.1 KB por registro y ≈ 27 MB/día escritos (la microSD puede escribir más `[por verificar]`).
11. **`### j5 estado`** · **Jetson** · segundos.
    ```bash
    ssh jetson-dojo 'bash ~/dojo/vigila/estado.sh'
    ```
    - Lo que deberías ver: `registros N · sin_enviar 0` y el enviador con `atraso_metricas 0`.
12. **`### m7 referencia`** · **Mac** · ≈ 1 min, después de 2 h de banda (`REF_CAMPO_H`).
    ```bash
    ~/dojo-a4/.venv/bin/python pipeline/referencia.py --a4 ~/dojo-a4
    ```
    - Lo que deberías ver: `campo …` con ≥ 400 productos y la distancia al entrenamiento. Un PSI de brillo alto contra la A4 es normal: la cámara no es un teléfono.
13. **`### j6 sin-red`** · **Jetson** · 20 min.
    ```bash
    ssh -t jetson-dojo 'sudo -v && bash ~/dojo/vigila/sin-red.sh 20'
    ```
    - Lo que deberías ver: en la Mac, `Silencio` en el buzón a los ≈ 4 min (180 s + `for: 1m`) y ninguna de modelo ni de equipo. Al volver, las métricas de esos 20 min en Grafana **en su hora**, no amontonadas, y `huecos.py` dice `red`.
14. **`### j7 cambiar-luz`** · **Jetson** (y tú junto a la banda) · ≈ 30–40 min con la luz cambiada.
    ```bash
    ssh -t jetson-dojo 'bash ~/dojo/vigila/cambiar-luz.sh'
    ```
    - Lo que deberías ver: el PSI de brillo pasa 0.25 y `ImagenesCambiaron` llega ≈ 12 min después del cambio (`query_offset` 2 min + `for: 10m`), **no** `ModeloEmpeoro`. Sigue prendida ≈ 60 min después de regresar la luz.
15. **`### m8 drift, huecos y reglas`** · **Mac** · segundos.
    ```bash
    python3 pipeline/drift.py && python3 pipeline/huecos.py && bash mac/vigilancia.sh probar-reglas && bash mac/vigilancia.sh recargar
    ```
    - Lo que deberías ver: `drift.md` con la ventana de la luz en `alerta/imagenes`, `huecos.md` con el silencio de j6 como `red`, y `SUCCESS` de promtool.
16. **`### m9 traer y cerrar`** · **Mac** · segundos.
    ```bash
    bash mac/traer.sh && python3 pipeline/vigila.py && python3 verificar.py
    ```
    - Debe dar 11/11, y `decision.json` no debe decir `"muestra": true`.
17. **Manda a la sesión**: `jetson.log`, todo `entrada/` y `capturas/`, `drift.md`, `huecos.md`, `vigila.md`, `decision.json` y una captura de pantalla del tablero «Banda vigilada» en <http://127.0.0.1:9984>. La banda se queda corriendo con el vigía, y el stack de vigilancia en la Mac (`bash mac/vigilancia.sh parar` lo detiene).

**Opcional, no está en la hoja**: desconectar la Jetson de la corriente 2 min para ver `luz` de verdad en `huecos.py` y cuánto se va el reloj sin pila ni NTP. No va en la hoja porque apagar en caliente arriesga la microSD, y la B6 ya probó su buffer así.

**Después de la corrida** (la sesión que la reciba):
1. Pegar `jetson.log` y las capturas en `kits/borde-vigila-solucion/corridas/` y seguir `corridas/LEEME.md`: `probar.sh`, `probar-fallas.sh`, `python3 contenido.py <carpeta de logs>` y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo que la corrida confirma (la tabla completa de `[por verificar]` está en `b8-notas.md` §7):
   - con `j1` y `j4`: los nombres de las zonas térmicas leídos **desde el contenedor** sin `--privileged`, el `devfreq` y la carga de la GPU, y el modo deducido de sysfs;
   - con `j4`: los ms del gancho en el Cortex-A57 con numpy 1.13, y con `j3`/`j5`, si la banda sigue en ≈ 18.8 FPS con el gancho (1 de cada 5 cuadros);
   - lo que escribe un registro por minuto en la microSD (`/sys/block/mmcblk0/stat` antes y después de 1 h; no está en la hoja);
   - con `j1`: `System clock synchronized` en la bodega;
   - con `j6`: iptables con `sudo` en la Jetson, la latencia real vigía → Prometheus y que lo atrasado entre en su hora;
   - con `j7`: `ImagenesCambiaron` con la cámara y una luz de verdad, y si los bordes de los histogramas cubren esa cámara;
   - con `m7`: la tasa de dudosos de campo (la base de la z);
   - que las muestras de `mundo/muestras/` tengan la forma de las capturas reales. Si no la tienen, se corrige `hacer_muestras.py` y el pipeline, no la captura.

## Al terminar todo

- La Jetson se queda con la banda vigilada de B8 corriendo (`dojo/banda-vigila:<huella>`), y la Mac con el receptor, el registro en el 5005 y el stack de vigilancia. Para apagar todo en la Mac: `bash ~/dojo-b8/borde-vigila/mac/vigilancia.sh parar`, `bash ~/dojo-b8/borde-vigila/mac/receptor.sh parar` y `bash ~/dojo-b5/borde-contenedor/mac/registro.sh parar`. En la Jetson, `ssh jetson-dojo 'bash ~/dojo/vigila/servicio.sh quitar'` detiene la banda (los volúmenes se quedan).
- Guarda en un disco aparte `~/dojo-b5/respaldo/` (la copia de `l4t-base`), `~/dojo-b6/recibido/` (los eventos y las fotos de campo) y `~/dojo-b7/paquete/`.
- Con las corridas de las dos ramas hechas queda la fase «Cifras a Arma tu servidor» del plan, en una sesión aparte: el dato de la RTX 2060 de laptop en el simulador 02 y la nota de contraste en el 01 («Tu primera IA en una Jetson» usa la Orin Nano Super, no esta Nano), en español y en inglés. Las cifras de B2 y B3 no se mezclan con las del simulador 15 «Visión en tiempo real»: las páginas ya lo enlazan para contrastar.
