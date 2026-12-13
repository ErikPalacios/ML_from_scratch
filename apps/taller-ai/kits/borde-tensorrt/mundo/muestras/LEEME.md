# Las muestras del kit

Todo lo de esta carpeta lo escribió el kit (`hacer_muestras.py` de la solución). **No es de ninguna Jetson, y ningún engine de TensorRT se construyó para escribirlo.** Cada captura lo dice en su primera línea («MUESTRA del kit») y `contrato/export.json` trae `"muestra": true`.

| Carpeta | Qué hay | Para qué |
|---|---|---|
| `laboratorio/` | Las 10 capturas de una corrida completa, las mismas de `entrada/`: `preparar`, `capacidades`, `construir-fp32/fp16/int8`, `medir-fp32/fp16/int8` y `evaluar-fp32/fp16` | Todo el Guiado, y los checks `capturas` a `listo` |
| `variantes/` | 5 que salen mal a propósito: `construir-opset18` (el ONNX de un exportador nuevo: `construir.sh` se detiene antes de `trtexec`), `construir-sin-memoria` (el escritorio prendido: se detiene por memoria), `medir-fp16-5w` (el mismo engine, medido en el modo de 5 W), `evaluar-fp16-bgr` (la Jetson con los canales volteados) y `evaluar-fp32-corta` (una prueba con `--limite 50`) | Pasos 4 a 7, y los checks `construir`, `medir`, `exactitud` y `tabla` |
| `contrato/` | El contrato de la estación 4 con la forma real (`export.json`, `labels.json` con las 13 clases, `preprocesado.json` con la receta real, `paridad.json`, `indice.csv` con las 1,601 fotos de prueba reales y `tensores-paridad.json`). Los logits, las huellas del ONNX y del `.npy` son de muestra | El check `contrato` |

## De dónde sale la forma (revisado el 2026-12-12)

- **`trtexec` 8.2.1:** las banderas, los valores por omisión (workspace 16 MiB, `--warmUp` 200 ms, `--duration` 3 s, `--avgRuns` 10, percentil 99), el formato de cada línea (`[MM/DD/YYYY-HH:MM:SS] [I] …`, `[TRT]` cuando el mensaje es de la biblioteca), las secciones `=== Model Options ===` a `=== Performance summary ===`, «Engine built in X sec.», `--buildOnly` y la línea `&&&& PASSED TensorRT.trtexec [TensorRT v8201]`: el código de la etiqueta `8.2.1` de github.com/NVIDIA/TensorRT (`samples/common/sampleOptions.cpp`, `sampleReporting.cpp`, `sampleEngines.cpp`, `logging.h`). Con `--int8` sin `--calib`, «Calibration: Dynamic» y rangos 2.0 y 4.0 (`setTensorDynamicRange`), mismo código.
- **Una corrida real en una Nano de 4 GB con JetPack 4.6.1:** foro de NVIDIA, tema 229241 (GoogLeNet FP32: «Engine built in 128.515 sec», 47.69 qps, «Device Global Memory: 3964 MiB», «Compute Capability: 5.3»), y el aviso `onnx2trt_utils.cpp:366: Your ONNX model has been generated with INT64 weights…` del parser de ONNX de 8.2.
- **36 FPS:** blog de NVIDIA «Jetson Nano Brings AI Computing to Everyone» (2019): ResNet-50 de 224 × 224, batch 1, FP16, JetPack 4.2. Los qps de las muestras se escribieron cerca de esa cifra (FP16) y de la mitad (FP32); no son una medición.
- **`tegrastats`, `nvpmodel -q` y los modos:** los de la estación 1 (`kits/borde-conoce/mundo/muestras/LEEME.md`). En 5W: 2 núcleos a 918 MHz y la GPU a 640 MHz (guía de L4T R32.7, «Power Management for Jetson Nano»).
- **`preparar.txt`:** las versiones de Ubuntu 18.04 que se vieron al instalar en un contenedor `ubuntu:18.04` de ARM el 2026-12-12 (`python3-pip 9.0.1-2.3~ubuntu1.18.04.8`, `python3-numpy 1:1.13.3-2ubuntu1`); el nombre de la rueda de Pillow 8.4.0 es el de PyPI (`manylinux_2_17_aarch64.manylinux2014_aarch64`). La sección `prueba` (media −0.3151, mín −2.1179, máx 1.6153 para `Golden-Delicious_001.jpg`) es lo que dio ese contenedor con Pillow 8.4.0.
- **`evaluar`:** `libjpeg 9.0 turbo=no` es lo que dice la rueda aarch64 de Pillow 8.4.0 en ese contenedor. Las predicciones, la exactitud (≈ 95 %) y los ms de preprocesado (≈ 14 ms, [supuesto]) son de muestra.

## Lo que no se pudo confirmar

- El texto exacto de `tensorrt.__version__` en JetPack 4.6.1 (la muestra dice `8.2.1.8`).
- Si `platform_has_fast_int8` dice `False` en la Nano (es lo esperado por su GPU Maxwell de compute capability 5.3; no hay una página de NVIDIA que lo diga así para 8.2).
- Si el aviso «Int8 support requested on hardware without native Int8 support, performance will be negatively affected.» sale igual con TensorRT 8.2.1 (está en foros con versiones 5 a 7).
- Los tiempos de construir (de 4 a 8 min), los MiB de cada engine, los qps, las temperaturas y la memoria durante la construcción: la primera corrida real los reemplaza.
