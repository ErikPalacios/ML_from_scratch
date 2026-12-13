# Las muestras del kit

Todo lo de `laboratorio/` lo dejó `hacer_muestras.py` de la solución, y está copiado en `entrada/` (el kit abre así). Hay dos clases de archivos, y cada uno lo dice:

- **REALES, de la Mac** donde se escribió el kit (2026-12-13: macOS 26 en un M4, Docker Desktop 29.2.0). Solo dos cosas se cambiaron al copiarlas: el nombre de esa Mac, en la primera línea, se escribe `tu-mac`, y sus carpetas temporales `~/dojo-a4`, `~/dojo-b7` y `$TMPDIR/tmp.XXXXXXXXXX`.
- **MUESTRAS de la Jetson y de la laptop**: la primera línea dice «MUESTRA del kit». **No son de ninguna Jetson ni de ninguna laptop: ninguna GPU, ningún TensorRT, ninguna cámara ni ninguna red de verdad corrió para escribirlas.** Su forma es la que dejan los scripts de `jetson/` y `laptop/`: salieron de correrlos (`probar-jetson.sh` de la solución) en contenedores de la Mac con engines falsos (`DOJO_OTA_FALSO=1`) y la fuente sintética de la estación 3; luego se cambió lo que en la Mac es falso por lo de una Jetson. Sus números son plausibles, nunca medidos.

Lo que se cambió en las MUESTRAS:

- Los nombres de los contenedores y los volúmenes de la prueba por `banda`, `enviador` y `dojo-*`; los argumentos de la banda por los de la estación 6 (`--runtime nvidia`, `-v /tmp:/tmp`, …); la fuente sintética por la cámara.
- El bloque `### gpu` por el de la muestra de la estación 5 (JetPack 4.6.1, CUDA 10.2, TensorRT 8.2.1.8, cc 5.3).
- El engine: 49,208,516 B (la muestra de la estación 4) y la llave del modelo de siempre `259eac7f49e3` (la de las muestras de las estaciones 5 y 6). En la Jetson, `adoptar` reusa ese engine (misma llave); en la Mac se construyó uno falso aparte.
- La ventana: construir 446.53 s (la muestra de la estación 5) y la banda parada 481.2 s **[supuesto: +34.67 s de parar y arrancar]**; la espera de `construir.sh` cada 5 s.
- La copia del paquete a la microSD: 9.8 s **[supuesto: ≈ 99 MB a los 10 MB/s de una A1]**.
- La sombra (`evaluar.txt`): en la Mac los dos engines falsos dan lo mismo (diferencia 0.0 ± 0.0); la muestra pone una plausible: dudosos 8.7 % → 7.3 % (−1.4 ± 0.9 pt), acuerdo 0.986 en 438 ok firmes, p99 1.06× **[ilustrativo]**.
- La vigilancia: 421 productos en ≈ 10 min, dudosos 7.4 % con límite 11.1 % (la decisión es la que dio `criterio.py` en la Mac); la tabla al paso de `vigilar.sh` (30 s).
- Las horas: una corrida de ≈ 2 h 20 min el 2026-12-14 (preparar 09:40, la Mac etiqueta y reentrena entre `adoptar` y `instalar`, la sombra ≈ 26 min, la vigilancia ≈ 10 min).
- `reentreno.txt` (laptop): la forma exacta de `reentrenar.py` (la de `mac-reentreno.txt`) con CUDA, FP16, batch 96, 2 épocas y los datos completos (1,710 + 115 para entrenar, la prueba de 1,601). Antes: la muestra fp16 de la estación 4 (0.9238) y 35/60 en campo-test; después 0.9219 y 44/60 **[ilustrativo]**. El `onnx_sha256` es el del ONNX REAL que dejó el ensayo de la Mac (así la cadena `m2-c600309dae43` de las muestras de la Jetson cierra).

| Archivo | Clase | De dónde |
|---|---|---|
| `construir.txt` | REAL | `mac/construir.sh` (1 capa nueva sobre las 23 de la estación 6) |
| `mac-ranuras.txt` | REAL | `mac/probar-ranuras.sh`: las reglas de las ranuras con Python de la Mac y carpetas en lugar de volúmenes (instalar en la que no corre, sha256, reparar, memoria → 6, sombra → 11/12/13, sin engine → 14) |
| `mac-py36.txt` | REAL | `mac/probar-py36.sh`: Python 3.6.9 + numpy 1.13.3 en la imagen y 3.6.15 en `python:3.6-slim`; lo prohibido en 3.6; `criterio.py` con filas sintéticas; `probar-ranuras` dentro de la imagen |
| `mac-rollback.txt` | REAL | `mac/probar-rollback.sh`: 5 escenarios con la imagen de la estación y engines falsos (no arranca → regresa al 3.er intento; se cuelga → 17 y regresa; `kill -9` a media promoción; `docker kill` a media copia + `docker start` a mano → `reparar`; la vigilancia regresa) |
| `mac-reentreno.txt` | REAL | `laptop/reentrenar.py --dispositivo mps --subconjunto 8 --epocas 1` con el `.venv` de la estación 4: el ensayo corto, **no** el modelo del caso |
| `preparar.txt`, `jalar.txt`, `servicio.txt` | MUESTRA | la forma de `jetson/preparar.sh`, `jalar.sh` y `servicio.sh instalar`; MemAvailable 2,106 MiB con la banda (la guarda de la estación 2) |
| `adoptar.txt`, `instalar.txt`, `construir-b.txt` | MUESTRA | el modelo de siempre en la ranura a; el paquete en b; la ventana |
| `sombra-iniciar.txt`, `evaluar.txt`, `promover.txt` | MUESTRA | 1,000 pares; la decisión «promover» |
| `vigilancia.txt`, `historial.txt` | MUESTRA | `confirmar` a los 421 productos; los 14 eventos de la corrida |
| `reentreno.txt` | MUESTRA | la laptop (ver arriba) |
