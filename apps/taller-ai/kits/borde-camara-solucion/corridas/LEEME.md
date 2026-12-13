# Corridas en la Jetson del dueño

Aquí va `jetson.log` cuando el dueño corra la hoja de la fase B3 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase B3: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### j2 probar-camara
(lo que imprime probar-camara.sh)

### j4 camara-cpu
…
```

Las secciones que lee `contenido.py` (en este orden, el del Guiado; `m…` = en la Mac con la Jetson, `j…` = en la Jetson por SSH). El comando exacto de cada una está en la página y en la hoja de corrida de «Fase B3: lo que quedó»:

- `m1 llevar`: `cp ~/dojo-b2/borde-tensorrt/decision.json entrada/estacion2/` y `bash mac/llevar.sh`
- `j1 preparar`: `ssh jetson-dojo 'bash ~/dojo/camara/preparar.sh'`
- `j1 info`: `ssh jetson-dojo 'python3 ~/dojo/camara/camara.py --info'` (¿el cv2 de JetPack trae GStreamer?)
- `j2 probar-camara`: `ssh jetson-dojo 'bash ~/dojo/camara/probar-camara.sh'`
- `j2 gst-launch`: la prueba mínima, `gst-launch-1.0 -e nvarguscamerasrc … ! fakesink`
- `m2 foto`: `bash mac/traer.sh && open entrada/cuadros/prueba.jpg` (y cómo se veía la foto)
- `j3 cadena`: la cadena de `--pre vic` con `fpsdisplaysink` en lugar del `appsink`
- `j4 camara-cpu` y `j4 camara-vic`: `camara.py --fuente camara --pre <p> --orden Milk`
- `m5 llevar`: `bash mac/llevar.sh` (ya con el video)
- `j5 video-cpu` y `j6 video-vic`: `camara.py --fuente video --pre <p> --cada-cuadro`
- `j7 ver`: `camara.py … --ver 8080 --guardar-cada 5 --salida /tmp/ver.txt` (y lo que se veía en el navegador)
- `m7 cuadros`: `scp 'jetson-dojo:dojo/camara/cuadros/*.jpg' entrada/cuadros/`
- `j7 stream`: `bash mac/ver-stream.sh` + `stream.sh <ip>` (lo que imprimió cada uno y si `ffplay` mostró la cámara)
- `j7 grabar`: `ssh -t jetson-dojo 'bash ~/dojo/camara/grabar.sh 10'`
- `m8 traer`: `bash mac/traer.sh`
- `m8 verificar`: los tres `pipeline/*.py` (los de la solución, copiados a `pipeline/`) y `python3 verificar.py`

La que falte se queda como «Salida pendiente» en la página.

Las capturas mismas se guardan junto, en `corridas/capturas/` (las 5 de `~/dojo/camara/capturas/`, `prueba.jpg` y algunos JPEG de `cuadros/`): con ellas se reemplazan las muestras.

Después:

1. `python3 contenido.py <carpeta de probar.sh> ~/dojo-a4 <carpeta de probar-jetson.sh>` (con `probar.sh`, `probar-fallas.sh` y `probar-jetson.sh` recién corridos), y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar que lo «por probar en la Jetson» siga siendo cierto: que el OpenCV 4.1.1 de JetPack traiga GStreamer (si no: `--lector tubo` deja de ser plan B y se vuelve el camino, y hay que decirlo en la página y en `CLAUDE.md`), las líneas de Argus (`GST_ARGUS: …`, «Running with following settings», «Camera mode»), el `dmesg` de la IMX219, el `gst-inspect-1.0 nvarguscamerasrc`, que `nvvidconv` acepte `left/top/right/bottom` con `interpolation-method=1` y dé BGRx de 224 × 224, y que `VIC_FREQ` se mueva en `--pre vic`.
3. Revisar `caso.env`: los ms de las muestras (pre cpu ≈ 19.6 ms es `[supuesto]`), `SEGUNDOS`, `TEGRA_MS`, `VER_FPS` y el umbral y la ventana del voto con el modelo de verdad (las predicciones de las muestras son simuladas).
4. Si la forma real de una captura no coincide con la muestra (una línea de Argus, de `fpsdisplaysink` o de `tegrastats`), corregir `hacer_muestras.py` y el pipeline (`tiempos.camara()`), no la captura.
