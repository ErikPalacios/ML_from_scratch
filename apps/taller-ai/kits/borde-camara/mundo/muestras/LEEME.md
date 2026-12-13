# Las muestras del kit

Todo lo de esta carpeta lo escribió el kit (`hacer_muestras.py` de la solución). **No es de ninguna Jetson ni de ninguna cámara, y ningún engine de TensorRT corrió para escribirlo.** Cada captura lo dice en su primera línea («MUESTRA del kit») y la decisión de la estación 2 trae `"muestra": true`.

| Carpeta | Qué hay | Para qué |
|---|---|---|
| `laboratorio/` | Las 5 capturas de una corrida completa, las mismas de `entrada/`: `probar-camara`, `correr-camara-cpu` y `correr-camara-vic` (60 s con la cámara, la orden «Milk»), `correr-video-cpu` y `correr-video-vic` (el video de la banda, `--cada-cuadro`); `estacion2/decision.json` (la que da la solución de la estación 2 con sus muestras: FP16) y `guion.csv` (el guion real de `mac/hacer-video.py` con la semilla 3 y las fotos de la estación 4) | Todo el Guiado, y los checks `camara` a `listo` |
| `variantes/` | 4 que salen mal a propósito: `probar-camara-argus` (otro proceso tiene la cámara: «Failed to create CaptureSession»), `correr-camara-cpu-sin-drop` (30 s con `appsink` a secas: los cuadros se apilan), `correr-video-cpu-bgr` (la Jetson sin voltear los canales) y `decision-otro-engine.json` (la estación 2 reconstruyó su engine) | Pasos 2 a 8, y los checks `camara`, `tiempos`, `video` y `presupuesto` |

## Cómo se escribieron

- **Las de `camara.py`** (`correr-*`): con el mismo código que usa `camara.py` para escribir las suyas (`jetson/captura.py`: cabecera, columnas, formato de cada fila, voto y resumen) y la misma cadena de `jetson/gst.py`. Los números son de una simulación con semilla: la cámara da un cuadro cada 33.3 ms y Python toma el más nuevo cuando termina el anterior (o, sin drop, todos en orden). Los ms de cada parte son supuestos razonados: inferencia ≈ 31.3 ms (la `ms_inf` de la muestra FP16 de la estación 2), preprocesado en la CPU ≈ 19.6 ms (Pillow sobre 1280 × 720 en un Cortex-A57: **[supuesto]**; en la Mac, en el contenedor de Ubuntu 18.04 de ARM, midió ≈ 10.5 ms por cuadro), con el VIC ≈ 2.9 ms (solo voltear y normalizar 224 × 224), posproceso ≈ 0.45 ms. Las predicciones de cada cuadro también son simuladas: el producto entrando o saliendo (el 20 % de cada lado) casi siempre duda; en el centro, su clase el 93 % de las veces. Tres productos con otra orden tienen, al entrar, un cuadro con la clase de la orden a 0.66: con voto de 5 no pasan; con voto de 1, sí.
- **`tegrastats`:** la forma de la estación 1 (`kits/borde-conoce/mundo/muestras/LEEME.md`), con `VIC_FREQ` (que existe en `tegrastats` de la Nano; confirmado en la revisión de hechos de la estación 3). Los porcentajes, la RAM y las temperaturas son de muestra.
- **`probar-camara.txt`:**
  - las líneas `GST_ARGUS: W x H FR = F fps Duration = D ; Analog Gain range min 1.000000, max 10.625000; Exposure Range min 13000, max 683709000;` y los 5 modos de la IMX219 (3264 × 2464 a 21, 3264 × 1848 a 28, 1920 × 1080 a 30, 1640 × 1232 a 30 y 1280 × 720 a 60 FPS) son las que se ven en los foros de NVIDIA con JetPack 4.x (el modo de 120 FPS se quitó desde JetPack 4.5);
  - `rendered: N, dropped: M, current: X, average: Y` es el formato de `fpsdisplaysink` (`gst-plugins-bad`, `fpsdisplaysink.c`);
  - `Failed to create CaptureSession` (`gstnvarguscamerasrc.cpp`) y «Sensor already in use» en el journal de `nvargus-daemon` son los mensajes que se citan en los foros cuando otro proceso tiene la cámara.
- **`decision.json` de la estación 2:** la corre aquí mismo la solución de la estación 2 con sus muestras. `decision-otro-engine.json` es esa misma con otro `engine_sha256` (inventado: es una variante).
- **`guion.csv`:** real. Lo escribió `mac/hacer-video.py` con las fotos de prueba de la estación 4 (semilla 3, 40 productos, 8 con otra orden). El video no va en el kit: es determinista, así que `hacer-video.py` da el mismo guion (y el mismo `cuadros_sha256`) en tu Mac. El `video_sha256` de las capturas de muestra no es el de ningún video.

## Lo que no se pudo confirmar

- Que el OpenCV 4.1.1 de JetPack 4.6.1 traiga GStreamer (los foros dicen que sí; la muestra dice `GStreamer: YES (1.14.5)`). El `python3-opencv` de Ubuntu 18.04 (3.2) **no** lo trae: se vio en el contenedor.
- El texto exacto de `dmesg` para la IMX219 (`imx219 7-0010: tegracam sensor driver:imx219_v2.0.6`), de las líneas `Running with following settings` / `Camera mode` de Argus y de `gst-inspect-1.0 nvarguscamerasrc` en JetPack 4.6.1: son las formas que circulan en los foros, sin una corrida propia.
- Que `nvvidconv` con `left/top/right/bottom` e `interpolation-method=1` dé un 224 × 224 que la red vea casi igual que el de Pillow: el acuerdo de 97 % de la muestra es inventado. La primera corrida real lo mide.
- Los ms de cada parte, los FPS (≈ 18.8 en cpu y ≈ 28.2 en vic), la RAM, `GR3D_FREQ` y `VIC_FREQ`: la primera corrida real los reemplaza.
