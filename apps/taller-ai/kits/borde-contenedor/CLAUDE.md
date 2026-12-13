# Dojo de entrenamiento ML engineer's · IA en el borde · Estación 5: Un contenedor ARM64

Este es un mini-proyecto de práctica. Un súper en línea arma sus pedidos en una bodega sin internet confiable; sobre la banda de empaque, una cámara revisa cada producto antes de cerrar la caja, y la decisión la toma ahí mismo una Jetson Nano de 4 GB (la de un JetBot, con JetPack 4.6.1). La estación 2 eligió un engine FP16 de TensorRT, la estación 3 armó la pipeline de la cámara (`camara.py`) y la estación 4 midió cuánta memoria queda libre y en qué modo de energía se sostiene. Hoy la banda corre «a mano» en la Jetson; la bodega va a tener diez bandas, y cada una tiene que correr **lo mismo**. Esta estación la empaca en una imagen de Docker y responde:

- **¿Qué va dentro de la imagen y qué no?** La base `l4t-base r32.7.1` por digest, apt y pip, el modelo ONNX, las copias de la cámara y `arranque.py`. **No** van CUDA, cuDNN ni TensorRT (los monta el runtime de NVIDIA desde la Jetson), ni el engine (es de una Jetson y un TensorRT). `mac/inspeccionar.sh` lo revisa en `entrada/imagen.json`.
- **¿Cuánto cuesta el primer arranque, y los demás?** `arranque.py` construye el engine en el primer arranque y lo guarda en el volumen `dojo-motores` con una llave; el segundo lo reusa. Sin `--runtime nvidia` (y en la Mac) se detiene con «### alto» y el código 3.
- **¿Cómo llega a la Jetson?** Sin registro (`docker save | gzip | ssh | docker load`) y con un registro en la Mac (`registry:3`): una actualización de código solo manda la capa que cambió.
- **¿Le cuesta FPS o memoria a la banda, y con qué límite de memoria corre?** `sobrecosto.sh` corre los mismos 60 s fuera y dentro del contenedor.

En la Mac se escriben tres cosas:

- `pipeline/imagen.py`: `revisar()` y `viaje()` sobre `entrada/imagen.json` → `imagen-revisada.json` e `imagen.md`.
- `pipeline/arranques.py`: `leer()` una captura de `correr.sh` y `comparar()` los tres arranques y el de la Mac → `arranques.json` y `arranques.md`.
- `pipeline/contenedor.py`: `sobrecosto()` y `limite()` → `contenedor.json`, `contenedor.md` y `decision.json` (lo que reciben las estaciones 6 y 7).

La persona con la que trabajas está aprendiendo; tu trabajo es que **entienda**, no que termine rápido.

**Qué es de verdad y qué no.** Lo que corre en la Mac es **REAL**: `construir.txt`, `imagen.json`, `mac-arranque.txt`, `mac-runtime.txt`, `respaldo.txt`, `registro.txt` y `viejo.txt` que trae el kit salieron de la Mac donde se escribió (la imagen se llamaba `dojo-b5-banda` para no chocar con otras; la tuya será `dojo/banda`). Las capturas de la Jetson (`preparar`, `mandar`, `jalar`, los tres arranques, `sobrecosto`) son **MUESTRAS**: la forma exacta que dejan los scripts (probados en la Mac con una Jetson de mentira), con números plausibles, nunca medidos; su primera línea dice «MUESTRA del kit» y todo lo que sale de ellas dice `"muestra": true`. Siempre que muestres un número, di si viene de su Mac, de su Jetson o de una muestra. Los números de `caso.env` traen su fuente en un comentario; los `[supuesto]` y `[por medir]` los confirma la primera corrida real.

## Qué es cada cosa

| Carpeta o archivo | Qué es | ¿Se toca? |
|---|---|---|
| `imagen/Dockerfile` | `ARG BASE=…@sha256:…` y `FROM ${BASE}`; apt (`python3-numpy`, `python3-pip`), pip (`Pillow`), `COPY modelo/` **antes** que `COPY camara/` y el código (el que cambia más va al final), `VOLUME /motores`, `STOPSIGNAL SIGINT`, `HEALTHCHECK` (sin `--start-interval`: Docker 20.10 no lo conoce) y `ENTRYPOINT python3 arranque.py`. | Solo si un arreglo lo pide. |
| `imagen/arranque.py` | El ENTRYPOINT, Python 3.6: `### gpu` (los `/dev` de la GPU, `libcudart`, TensorRT, `NVIDIA_VISIBLE_DEVICES`), `### contrato` (el ONNX es el del contrato), `### engine` (la llave; construir o reusar, con escritura atómica), `### arranque` y luego `exec` de `camara.py --lector tubo`. Si algo falta, `### alto` con un código (3 GPU, 4 TensorRT, 5 contrato, 6 memoria, 7 engine). | No. |
| `imagen/camara/` | Copias byte por byte de las estaciones 2, 3 y 4 (`camara.py`, `gst.py`, `captura.py`, `caso.env`, `motor.py`, `preprocess.py`); sus sha256 están en `caso.env`. | **No.** Las opciones se pasan por la línea de comandos. |
| `mac/contexto.sh` | Arma el contexto en `~/dojo-b5/contexto/`: la imagen, el modelo de `~/dojo-a4/modelo/`, `contrato.json` y la `HUELLA` (12 hex del sha256 de todo el contexto: la etiqueta de la imagen). | No. |
| `mac/construir.sh`, `mac/inspeccionar.sh` | `docker buildx build --platform linux/arm64 --load`; y lo que hay dentro, su tamaño por capa, lo que pesa el viaje y dos arranques en la Mac (sin GPU y con `--runtime nvidia`). | No. |
| `mac/respaldar-base.sh` | Tu copia de `l4t-base` (`docker save | gzip`), por si NVIDIA la quita de `nvcr.io`. | No. |
| `mac/registro.sh`, `mac/mandar.sh` | Tu registro (`registry:3`, puerto 5005, sin TLS, solo en tu red) y el envío sin registro. | No. |
| `mac/viejo.sh` | Un Docker 20.10 (`docker:20.10.21-dind`) dentro de un contenedor de tu Mac, con el `daemon.json` de fábrica de JetPack y sin `nvcr.io`: load, run, `--runtime nvidia`, pull con y sin `insecure-registries`, `daemon_json.py` + SIGHUP, y la reconstrucción desde tu copia de la base. | No. |
| `mac/llevar.sh`, `mac/traer.sh` | Ida (los scripts, `caso.env` y la decisión de la estación 4 a `~/dojo/contenedor/`) y vuelta (las capturas a `entrada/`, las anteriores a `entrada/anteriores/`). | No. |
| `jetson/preparar.sh` | Solo revisa: Docker, el runtime `nvidia`, el grupo `docker`, los `.csv`, los paquetes, `daemon.json`, `nvargus-daemon`, disco y memoria. ≈ 5 s. | **No.** Corre en la Jetson. |
| `jetson/daemon_json.py` | Agrega o quita tu registro de `insecure-registries` **fusionando** con lo que ya tiene `/etc/docker/daemon.json` (ahí vive `runtimes.nvidia`), con respaldo y escritura atómica. Después: `sudo pkill -SIGHUP dockerd` (recarga sin reiniciar los contenedores). | **No.** |
| `jetson/correr.sh` | El `docker run` de la banda: `--runtime nvidia`, `-v dojo-motores:/motores`, `--network host`, `--init`, el socket de Argus (`--ipc=host`, `--cap-add SYS_PTRACE`), `/etc/nv_tegra_release` y `DOJO_TARJETA`, y `--memory` si se pide. Mide la memoria con `muestrear.py`. | **No.** |
| `jetson/arranques.sh`, `jetson/sobrecosto.sh`, `jetson/jalar.sh`, `jetson/muestrear.py` | Los tres arranques (vacía el volumen antes), fuera contra dentro, el `docker pull` de tu registro y la memoria cada segundo (MemAvailable, nvmap y el cgroup del contenedor). | **No.** |
| `entrada/` | Las capturas (REALES de la Mac, MUESTRAS de la Jetson), `imagen.json` y `estacion4/decision.json`. `entrada/anteriores/`: lo viejo; nunca se borra. | Solo los scripts y la copia de la decisión. |
| `mundo/` | `comun.py`, `csv-jetpack461/` (los `.csv` de montaje; `LEEME.md` dice cuáles son reales), `daemon-json-jetpack461.json`, `muestras/` (el laboratorio y 4 variantes), `reiniciar.py` y el esqueleto. | **No.** |
| `caso.env` | Los números del caso. | Solo si un arreglo lo pide. |
| `pipeline/imagen.py`, `arranques.py`, `contenedor.py` | Lo que escribe la persona. El contrato va arriba de cada uno; la «plomería (dada)» ya viene escrita. | **Sí** (pasos 3 a 7). |
| `imagen-revisada.*`, `arranques.*`, `contenedor.*`, `decision.json` | Lo que escriben los scripts. | No a mano: se regeneran. |
| `verificar.py` | Los 8 checks de «listo». | No. |
| `romper.py` | Mete fallas en el Dockerfile, en los scripts de la Jetson, en `caso.env` o en `entrada/`. Nunca en `pipeline/`. | No. Y no leas su código para adivinar una falla escondida. |
| `GUION.md` / `OBJETIVOS.md` | El paso a paso (Construir con ayuda) y solo los objetivos (Construir solo). | No. |
| `taller/progreso.json`, `BITACORA.md` | El registro de las rondas. | Sí, tú los mantienes (ver abajo). |

## Lo que hay que entender (y decir con cuidado)

- **Imagen y contenedor.** La imagen (*image*) es la receta ya cocinada: capas de solo lectura, una por instrucción del Dockerfile que cambia archivos. El contenedor (*container*) es un proceso de Linux que ve esa imagen como su disco, más una capa de escritura que se va con él (`docker rm`). No es una máquina virtual: comparte el kernel de la Jetson, por eso el sobrecosto en FPS debe ser ≈ 0.
- **Capas y caché.** Cada capa se identifica por su contenido (sha256). Si una capa no cambia, el constructor la reusa y el registro no la vuelve a mandar («Layer already exists»). Por eso el modelo (94 MB) va antes que el código (≈ 50 KB): cambiar `arranque.py` solo reconstruye y manda la última capa. Al revés, cada cambio de código vuelve a mandar el modelo (en la Mac se midió: 87 MB comprimidos de más).
- **Tag contra digest.** `l4t-base:r32.7.1` es un nombre que se puede mover; `@sha256:a374d816…` es el contenido. El Dockerfile pide la base por digest.
- **arm64.** La Jetson es aarch64 (`linux/arm64`). `buildx --platform linux/arm64` en una Mac con chip M construye nativo. Una imagen amd64 se carga en la Jetson sin quejarse y truena al correr con «exec format error» (deducción: en la Mac Docker Desktop emula amd64, así que no se pudo ver).
- **El runtime de NVIDIA en JetPack 4.** Con `--runtime nvidia`, nvidia-container-runtime monta en el contenedor, desde la Jetson, lo que listan los `.csv` de `/etc/nvidia-container-runtime/host-files-for-container.d/`: CUDA 10.2, cuDNN, TensorRT, los `/dev` de la GPU. **Solo si `NVIDIA_VISIBLE_DEVICES` está puesta** (l4t-base trae `=all`; el Dockerfile no la toca). Por eso la imagen pesa ≈ 0.85 GB y no 3 GB, y por eso la imagen solo sirve en JetPack 4.6.x (las bibliotecas son las de la Jetson). Sin el runtime, o en la Mac: «### alto», código 3. `--runtime nvidia` en la Mac: «unknown or invalid runtime name: nvidia» (código 125, REAL).
- **El engine va en un volumen, con llave.** Un engine es de UNA versión de TensorRT y UNA GPU. `arranque.py` arma una llave con el sha256 del ONNX, TensorRT, la compute capability, la tarjeta, la precisión, el workspace y la entrada; si en `/motores` hay un engine con esa llave, lo reusa; si no, lo construye (minutos en una Nano) y lo escribe atómico (temporal, `fsync`, `rename`). Docker esconde `/proc/device-tree` dentro del contenedor, por eso `correr.sh` pasa la tarjeta con `DOJO_TARJETA` (sin ella la llave cambia y reconstruye).
- **Registro sin TLS.** Docker solo habla HTTP con un registro que esté en `insecure-registries` de `/etc/docker/daemon.json` (si no: «http: server gave HTTP response to HTTPS client», REAL en el Docker 20.10). En JetPack ese archivo ya tiene `runtimes.nvidia`: **se fusiona, nunca se sobrescribe** (`daemon_json.py`), y se recarga con `sudo pkill -SIGHUP dockerd` (sin parar los contenedores: REAL en el 20.10).
- **`--memory` y la memoria de la GPU.** `--memory` limita el cgroup de memoria del contenedor (cgroup v1 en la Jetson). Lo que pide la GPU (nvmap) probablemente **no** se cobra a ese cgroup: es una deducción, **por medir** (`sobrecosto.sh` captura las dos cosas). El límite = el pico del cgroup + `MARGEN_MB`, redondeado a 64 MB, y tiene que caber en lo que la estación 4 dejó libre más lo que la banda ya usa.
- **La cámara dentro.** El lector `tubo` (GStreamer por un tubo, sin `cv2`: el OpenCV de JetPack no entra al contenedor), el socket de `nvargus-daemon` (`-v /tmp/argus_socket:/tmp/argus_socket`), `--ipc=host` y `--cap-add SYS_PTRACE`.
- **Por probar en la Jetson** (no se corrió para escribir el kit): el runtime de NVIDIA con esta imagen, TensorRT construyendo dentro del contenedor y cuánto tarda, la cámara CSI dentro, el cgroup v1 y si nvmap se cobra a `--memory`, el sobrecosto real y la versión exacta del Docker de la Jetson (20.10.7 en 2022; `preparar.sh` la lee).

## Cómo se trabaja

- Responde en español neutro, de tú, directo y sin relleno. Términos técnicos en inglés la primera vez, con su explicación y una analogía.
- Explica siempre el **por qué**. Cuando la muestra y la Jetson de la persona pueden diferir, dilo.
- Nunca inventes salidas: si no corriste algo, di que no lo corriste. **Lo que pasa en la Jetson no lo puedes correr tú** (salvo por `ssh jetson-dojo '…'` cuando la persona ya lo dejó listo y te lo pide). Dale el comando exacto, di en qué máquina va (la Mac o la Jetson por SSH) y cuánto tarda, y espera a que te pegue la salida. Lo de `mac/` sí lo puedes correr si la persona te lo pide (pide Docker Desktop prendido).
- **Lo que no se toca de la Jetson:** nada de `apt` ni de instalar otro Docker; `/etc/docker/daemon.json` solo con `daemon_json.py` (fusiona y guarda respaldo); nada de `default-runtime`. Si algo se rompió: `sudo python3 ~/dojo/contenedor/daemon_json.py --deshacer` y `sudo pkill -SIGHUP dockerd`.
- **La cámara es de un proceso a la vez:** si la banda corre en su contenedor, nada de `camara.py` en otra terminal (`docker stop banda` primero).
- **Python 3.6 en la Jetson y en la imagen.** Lo de `jetson/` y `imagen/arranque.py` no usa `capture_output=`, `text=`, `dataclasses`, `from __future__ import annotations`, `:=` ni `f"{x=}"`.
- Antes de correr algo que cambia archivos, dilo: los tres `pipeline/*.py`, `python3 mundo/reiniciar.py`, `python3 romper.py`, los scripts de `mac/` (escriben en `entrada/`, y `registro.sh`/`viejo.sh` arrancan contenedores). Lo que solo lee se puede correr directo: `verificar.py`, `grep`, `sed -n`, `shasum`, `cat`, `docker image ls`, `docker history`.
- Enséñale a mirar, en este orden: `python3 verificar.py <check>`, `imagen.md`, `arranques.md` o `contenedor.md`, la captura (`grep -n "^### " entrada/arranque-1.txt`, `sed -n '/^### engine/,/^### cargar/p' entrada/arranque-2.txt`, `sed -n '/^### alto/,/^### docker/p' entrada/mac-arranque.txt`, `python3 -m json.tool entrada/imagen.json | less`), `docker history --no-trunc dojo/banda:<huella>` en la Mac, y por último la Jetson.
- Sigue el prompt de la ronda que te pegaron: en Construir solo y en Romper solo **no das código ni pistas** salvo que la persona se rinda.

## Bitácora

Al terminar cada paso, objetivo o falla, agrega una entrada en los dos archivos:

`BITACORA.md`, legible en el celular:

```markdown
## 2026-12-13 10:42 · Construir con ayuda · paso 3 (imagen)
- **Hice:** …
- **Medí:** … (números reales que salieron, y si son de su Mac, de su Jetson o de una muestra)
- **Sigue:** …
```

`taller/progreso.json`, el que se importa en «Tu tablero» del Dojo (la página /tablero/ de la app). Agrega a `bitacora` y actualiza `rondas`:

```json
{
  "estacion": "borde-contenedor",
  "rondas": {
    "guiado":       { "estado": "en_curso", "inicio": "2026-12-13T10:05:12-06:00", "fin": null },
    "solo":         { "estado": "pendiente", "inicio": null, "fin": null, "pistas": 0 },
    "romper_ayuda": { "estado": "pendiente", "fallas": [] },
    "romper_solo":  { "estado": "pendiente", "fallas": [] }
  },
  "bitacora": [
    { "fecha": "2026-12-13T10:42:30-06:00", "ronda": "guiado", "paso": "imagen", "hice": "…", "medi": "…", "sigue": "…" }
  ],
  "verificaciones": [
    { "fecha": "2026-12-13T10:41:02-06:00", "pasan": ["mundo", "scripts", "mac", "capturas"], "fallan": [] }
  ]
}
```

- `estado` es `pendiente`, `en_curso` o `hecha`. En el tablero, `guiado` se llama «Construir con ayuda», `solo` «Construir solo», `romper_ayuda` «Romper con ayuda» y `romper_solo` «Romper solo».
- **Fecha y hora en cada avance**, en ISO 8601 con la zona de la Mac: sácala con `date -Iseconds`. Nunca solo la fecha.
- `verificaciones` la escribe `verificar.py` solo, en cada corrida. No la edites.
- Cada falla la anota `romper.py` al cerrarla (`--verificar` o `--revelar`), con el tiempo real. Tú solo completas `pistas` y `aprendi` en esa misma entrada (la última de su ronda); no agregues otra.
- Mantén el JSON válido: después de editarlo, corre `python3 -m json.tool taller/progreso.json > /dev/null`.
