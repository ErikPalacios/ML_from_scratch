# Corridas en la Jetson del dueño

Aquí va `jetson.log` cuando el dueño corra la hoja de la fase B3 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase B3: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### j2 probar-camara
(lo que imprime probar-camara.sh)

### j4 camara-cpu
…
```

Secciones sugeridas (las nombra la sesión que escriba `contenido.py`; estas siguen los pasos del Guiado):

- En la Mac, con la Jetson: `m5 video` (`mac/hacer-video.py ~/dojo-a4 entrada/video`), `m5 llevar` (`bash mac/llevar.sh`), `m8 traer` (`bash mac/traer.sh`) y `m8 verificar` (los tres `pipeline/*.py` y `verificar.py`, con las capturas de la Jetson en `entrada/`).
- En la Jetson, por SSH: `j1 preparar` (`preparar.sh`), `j1 info` (`camara.py --info`: ¿el cv2 de JetPack trae GStreamer?), `j2 probar-camara` (`probar-camara.sh`), `j3 cadena` (`gst.py --imprimir camara cpu` y `gst-launch-1.0 -e <esa cadena con fakesink> num-buffers=…`), `j4 camara-cpu` y `j4 camara-vic` (`camara.py --fuente camara --pre <p> --orden Milk`), `j5 video-cpu` y `j6 video-vic` (`camara.py --fuente video --pre <p> --cada-cuadro`), `j7 ver` (`--ver 8080` y lo que se vio en el navegador), `j7 stream` (`stream.sh <ip>` y `mac/ver-stream.sh`), `j7 grabar` (`grabar.sh 10`).

La que falte se queda como «Salida pendiente» en la página.

Las capturas mismas se guardan junto, en `corridas/capturas/` (las 5 de `~/dojo/camara/capturas/`, `prueba.jpg` y algunos JPEG de `cuadros/`): con ellas se reemplazan las muestras.

Después:

1. `python3 contenido.py <carpeta de probar.sh> ~/dojo-a4` (cuando exista).
2. Revisar que lo «por probar en la Jetson» siga siendo cierto: que el OpenCV 4.1.1 de JetPack traiga GStreamer (si no: `--lector tubo` deja de ser plan B y se vuelve el camino, y hay que decirlo en la página y en `CLAUDE.md`), las líneas de Argus (`GST_ARGUS: …`, «Running with following settings», «Camera mode»), el `dmesg` de la IMX219, el `gst-inspect-1.0 nvarguscamerasrc`, que `nvvidconv` acepte `left/top/right/bottom` con `interpolation-method=1` y dé BGRx de 224 × 224, y que `VIC_FREQ` se mueva en `--pre vic`.
3. Revisar `caso.env`: los ms de las muestras (pre cpu ≈ 19.6 ms es `[supuesto]`), `SEGUNDOS`, `TEGRA_MS`, `VER_FPS` y el umbral y la ventana del voto con el modelo de verdad (las predicciones de las muestras son simuladas).
4. Si la forma real de una captura no coincide con la muestra (una línea de Argus, de `fpsdisplaysink` o de `tegrastats`), corregir `hacer_muestras.py` y el pipeline (`tiempos.camara()`), no la captura.
