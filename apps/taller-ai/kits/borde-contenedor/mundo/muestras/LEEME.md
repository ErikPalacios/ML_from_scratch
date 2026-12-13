# Las muestras del kit

Todo lo de esta carpeta lo dejó `hacer_muestras.py` de la solución. Hay dos clases de archivos, y cada uno lo dice:

- **REALES, de la Mac** donde se escribió el kit (2026-12-13: macOS 26 en un M4, Docker Desktop 29.2.0, buildx 0.31.1, `docker:20.10.21-dind`, `registry:3`). La imagen se llamaba `dojo-b5-banda` (para no chocar con otras de esa Mac); la tuya será `dojo/banda`. Las corrió `probar-jetson.sh` de la solución con estos mismos scripts. Solo dos cosas se cambiaron al copiarlas: la carpeta temporal de esa prueba se escribe `~/dojo-b5` (donde tú armas el contexto y el respaldo) y el nombre de esa Mac, en la primera línea, `tu-mac`.
- **MUESTRAS de la Jetson**: la primera línea dice «MUESTRA del kit». **No son de ninguna Jetson: ningún runtime de NVIDIA, ningún TensorRT ni ninguna cámara corrió para escribirlas.** Su forma es la que dejan `correr.sh`, `arranque.py` y `camara.py` de verdad (corridos en la Mac con una Jetson de mentira: una `libcudart` y un `tensorrt` falsos, sin GPU); sus números son plausibles, nunca medidos.

| Archivo | Clase | De dónde |
|---|---|---|
| `construir-sin-cache.txt`, `construir.txt`, `construir-amd64.txt`, `construir-actualizacion.txt` | REAL | `mac/construir.sh` (desde cero con `--sin-cache`; otra vez con la caché; el contraste `--plataforma linux/amd64`, que buildx construye con un aviso y etiqueta amd64 aunque por dentro siga siendo aarch64; y con una línea más en `arranque.py`) |
| `imagen.json`, `mac-arranque.txt`, `mac-runtime.txt` | REAL | `mac/inspeccionar.sh` |
| `respaldo.txt` | REAL | `mac/respaldar-base.sh` |
| `registro.txt`, `registro-actualizacion.txt` | REAL | `mac/registro.sh subir` (la primera vez y la actualización: 1 capa nueva, 21 «already exists») |
| `viejo.txt`, `mandar-dind.txt` | REAL | `mac/viejo.sh` (el Docker 20.10 dentro de la Mac) y `mac/mandar.sh --dind` |
| `preparar.txt` | MUESTRA | la forma de `jetson/preparar.sh`; los `.csv` son los de `mundo/csv-jetpack461/`, el `daemon.json` el de fábrica y Docker el 20.10.21 de Ubuntu 18.04 |
| `mandar.txt`, `jalar.txt` | MUESTRA | la forma de `mac/mandar.sh` y `jetson/jalar.sh`; los bytes, el ID y las capas son los REALES de la Mac (lo que llegó al Docker 20.10); los segundos (96 y 88 s) son supuestos (una Nano descomprime y escribe en la microSD más lento que la Mac) |
| `arranque-1.txt`, `arranque-2.txt`, `arranque-sin-runtime.txt` | MUESTRA | lo que dejó `correr.sh` con la Jetson de mentira, con los números de la Jetson cambiados: la tarjeta, compute capability 5.3, TensorRT 8.2.1.8, L4T R32.7.1; construir el engine 441.82 s (≈ 7.4 min, dentro de los 4–8 min que estima la estación 2, que tampoco lo midió); cargar ≈ 3 s; FPS ≈ 18.5 (los de 5W de la estación 4); la memoria (pico del cgroup ≈ 1.2 GB construyendo, ≈ 0.8 GB después) **[supuesto]** |
| `sobrecosto.txt`, `sobrecosto-dentro.txt` | MUESTRA | lo mismo: fuera 18.80 FPS, dentro 18.69 (0.6 %), pico del cgroup 812 MB, nvmap ≈ 215 MB **[supuesto]**: que nvmap no se cobre al cgroup es una deducción, por medir |
| `estacion4/decision.json` | MUESTRA | la que da la solución de la estación 4 con sus muestras (`"muestra": true`) |

`variantes/` (salen mal a propósito; las usan `verificar.py` y `romper.py`):

- `imagen-amd64.json`: la `imagen.json` REAL con la arquitectura cambiada a amd64 (`"real": false`).
- `imagen-engine.json`: la REAL con un `COPY …/resnet50-fp16.engine` de más (una capa de 49 MB y el `.engine` entre los sospechosos).
- `arranque-2-sin-volumen.txt`: el segundo arranque sin `-v dojo-motores:/motores` (vuelve a construir).
- `sobrecosto-oom.txt`: la prueba con `--memory 512m`: OOMKilled a los 7 s (código 137).
