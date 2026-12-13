# Corridas en la Mac y la Jetson del dueño

Aquí va `jetson.log` cuando el dueño corra la hoja de la fase B6 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase B6: lo que quedó», y `b6-notas.md` de la carpeta de notas). Una sección por comando, con la salida pegada tal cual:

```
### m1 estacion5
(lo que imprime)

### j1 preparar
…
```

Las secciones (`m…` = en la Mac, `j…` = en la Jetson por SSH) y su comando exacto están en la hoja de corrida. La que falte se queda como «Salida pendiente» en la página.

Las capturas mismas se guardan junto, en `corridas/capturas/` (todo `~/dojo/offline/capturas/` de la Jetson y el `entrada/` de la Mac): con ellas se reemplazan las MUESTRAS de `hacer_muestras.py`.

Después:

1. Si la forma real de una captura no coincide con la muestra, corregir `hacer_muestras.py` y el pipeline (`entrega.entrega()`, `cortes.cortes()`, `disco.disco()`), no la captura. Correr `python3 hacer_muestras.py`, `bash probar.sh …` y `bash probar-fallas.sh …`.
2. Revisar los `[supuesto]` y `[por medir]` de `kits/borde-offline/caso.env` con lo medido: `FOTO_KB` (la foto real de la cámara), `UMBRAL_DUDA` (cuántas fotos salen por hora), `ARRANQUE_MAX_S` (el `desde_boot_s` real, con y sin el cable de red), `VACIAR_MAX_S`, `BUFFER_MAX_MB` (con lo que escribe la microSD: `### escrituras` de `sin-red.txt`).
3. Lo que solo la Jetson dice: si `NetworkManager-wait-online` retrasa a Docker, si `nvargus-daemon` llega antes o después que la banda (`argus_socket listo en N s` en los logs), qué dice `dmesg` de ext4 después del corte, cuánto escribe de verdad la microSD por evento, y si el reloj se va a la última sincronización.
