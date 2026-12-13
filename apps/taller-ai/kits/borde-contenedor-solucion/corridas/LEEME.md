# Corridas en la Mac y la Jetson del dueño

Aquí va `jetson.log` cuando el dueño corra la hoja de la fase B5 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase B5: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### m1 estacion4
(lo que imprime)

### j1 preparar
…
```

Las secciones (en el orden del Guiado; `m…` = en la Mac, `j…` = en la Jetson por SSH) y su comando exacto están en la hoja de corrida de «Fase B5: lo que quedó». La que falte se queda como «Salida pendiente» en la página. Son 19 secciones, una por cada caja «Salida pendiente» de `/borde/contenedor/` y en su mismo orden (m1 estacion4 … m8 verificar); `contenido.py` imprime la lista de las que siguen pendientes.

Las capturas mismas se guardan junto, en `corridas/capturas/` (todo `~/dojo/contenedor/capturas/` de la Jetson y el `entrada/` de la Mac): con ellas se reemplazan las muestras.

Después:

1. `python3 contenido.py <carpeta de probar.sh> <carpeta de probar-jetson.sh>` (con `probar.sh`, `probar-fallas.sh` y `probar-jetson.sh` recién corridos), y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo «por verificar» de `kits/borde-contenedor/mundo/muestras/LEEME.md`, de `mundo/csv-jetpack461/LEEME.md` y de `caso.env`: la versión de Docker de la Jetson, los `.csv` reales (sobre todo `cudnn.csv`, `visionworks.csv` y si hay `opencv.csv`), que el runtime monte con `NVIDIA_VISIBLE_DEVICES=all`, que TensorRT construya dentro del contenedor (y cuánto tarda contra la estación 2), la cámara CSI dentro (`/tmp/argus_socket`), el cgroup v1 (`memory.max_usage_in_bytes`) y si nvmap se cobra o no a `--memory`.
3. Revisar `caso.env`: `ARRANQUE_REUSO_MAX_S`, `SOBRECOSTO_FPS_MAX_PCT`, `MEMORIA_PRUEBA_MB`, `RESERVA_CONSTRUIR_MIB` y `RED_MB_S` con lo medido.
4. Si la forma real de una captura no coincide con la muestra, corregir `hacer_muestras.py` y el pipeline (`arranques.leer()`, `contenedor.sobrecosto()`), no la captura.
