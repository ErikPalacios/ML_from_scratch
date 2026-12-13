# Corridas en la Mac, la laptop y la Jetson del dueño

Aquí va `jetson.log` cuando el dueño corra la hoja de la fase B7 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase B7: lo que quedó», y `b7-notas.md` de la carpeta de notas). Una sección por comando, con la salida pegada tal cual:

```
### m1 estacion6
(lo que imprime)

### j1 preparar
…
```

Las secciones (`m…` = en la Mac, `l…` = en la laptop por SSH, `j…` = en la Jetson por SSH) y su comando exacto están en la hoja de corrida. La que falte se queda como «Salida pendiente» en la página.

Las capturas mismas se guardan junto, en `corridas/capturas/` (todo `~/dojo/ota/capturas/` de la Jetson, `~/dojo-b7/reentreno/reentreno.txt` y el `entrada/` de la Mac): con ellas se reemplazan las MUESTRAS de `hacer_muestras.py`. Nunca las fotos del campo, los ONNX, los engines ni `recibido.db`.

Después:

1. Si la forma real de una captura no coincide con la muestra, corregir `hacer_muestras.py` y el pipeline (`ota.ventana()`, `ota.historial()`, `paquete.gate()`), no la captura. Correr `python3 hacer_muestras.py …`, `bash probar.sh …` y `bash probar-fallas.sh …`.
2. Revisar los `[supuesto]` y `[por medir]` de `kits/borde-ota/caso.env` con lo medido: `LIBRE_CON_BANDA_MIB` y `RESERVA_CONSTRUIR_MIB` (`### memoria` de `preparar.txt` y `construir-b.txt`), `MEMORIA_SOMBRA_MB` (la RAM con dos engines), `ARRANQUE_MAX_S` (lo que tarda en llegar a sana), `RED_MB_S` (`entrada/llevar-<version>.txt`), `EPOCAS_REENTRENO` y `LR_REENTRENO` (el reentreno de la laptop).
3. Lo que solo la Jetson dice: `engine.device_memory_size` y MemAvailable con dos engines; si `--memory` del cgroup cuenta los engines; si construir con la banda corriendo de verdad falla; los segundos de la ventana; los FPS con la sombra; el tiempo de la copia y del sha256; el tiempo hasta el regreso; que `docker stop` (SIGINT, 10 s) alcanza; lo que escribe la microSD durante una OTA (`/sys/block/mmcblk0/stat`).
