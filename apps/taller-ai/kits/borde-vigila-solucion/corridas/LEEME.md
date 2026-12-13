# Corridas en la Mac y la Jetson del dueño

Aquí va `jetson.log` cuando el dueño corra la hoja de la fase B8 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase B8: lo que quedó», y `b8-notas.md` de la carpeta de notas). Una sección por comando, con la salida pegada tal cual:

```
### m1 estacion7
(lo que imprime)

### j1 preparar
…
```

Las 16 secciones, en el orden de la hoja (`m…` = en la Mac, `j…` = en la Jetson por SSH): `m1 estacion7`, `m2 construir`, `m3 pruebas`, `m4 receptor y vigilancia`, `m5 llevar`, `j1 preparar`, `j2 jalar`, `j3 servicio`, `j4 vigia-una-vez`, `m6 hora y registro`, `j5 estado`, `m7 referencia`, `j6 sin-red`, `j7 cambiar-luz`, `m8 drift, huecos y reglas`, `m9 traer y cerrar`. El comando exacto de cada una está en el paso 8 de la página (y en `contenido.py`, la lista `HOJA`). La que falte se queda como «Salida pendiente» en la página; `python3 contenido.py …` dice cuántas quedan.

Las capturas mismas se guardan junto, en `corridas/capturas/`: todo `~/dojo/vigila/capturas/` de la Jetson y el `entrada/` de la Mac (con `mac-py36.txt`, `mac-vigila.txt`, `mac-reglas.txt` y `construir.txt` nuevos). Con ellas se reemplazan las MUESTRAS de `capturas_muestra.py`. Nunca `buffer.db`, `recibido.db`, los datos de Prometheus o Grafana, los ONNX ni los engines, ni el buzón si trae algo que no sea de la banda.

Después:

1. Si la forma real de una captura no coincide con la muestra, corregir `capturas_muestra.py` y lo que la lee (`verificar.py capturas`, `pipeline/vigila.py`), no la captura. Lo más probable: los nombres de las zonas térmicas de `### zonas` (`preparar.txt`), cómo se lee el modo de energía (`### modo` de `vigia-una-vez.txt`) y las rutas de la GPU en `/sys`. Si cambian, también `mac/raiz_falsa.py`, que imita ese `/sys`. Correr `python3 hacer_muestras.py …`, `bash probar.sh …`, `bash probar-fallas.sh …` y `python3 contenido.py …`.
2. Revisar los `[supuesto]` de `kits/borde-vigila/caso.env` con lo medido: `IMAGEN_CADA` (los ms de `### imagen` en `vigia-una-vez.txt` y los FPS de la banda en `### logs_banda` de `estado.txt`), `TEMP_ALERTA` y `MEM_MIN_MB` (`### zonas` y `### memoria`), `SILENCIO_S` y el `for` de Silencio (cuánto tardó en llegar al buzón en `j6 sin-red`), `DRIFT_VENTANA_MIN` y `PSI_ALERTA` (lo que dio `j7 cambiar-luz` y las horas tranquilas de tu banda), `REF_CAMPO_H` y `REF_CAMPO_MIN_N` (los productos de las primeras 2 h en `m7 referencia`).
3. Lo que solo la Jetson dice: lo que cuesta medir una imagen en el Cortex-A57 con numpy 1.13; si el gancho le baja FPS a la banda; lo que escribe de verdad la microSD por cada commit (`/sys/block/mmcblk0/stat` antes y después de una hora); el desfase real de su reloj sin internet y cuánto se mueve en días; la memoria del vigía dentro del cgroup de la banda; que `sin-red.sh` regresa la red solo; y el PSI de brillo de tu cámara contra la referencia del entrenamiento (las fotos de celular de la estación 4).
