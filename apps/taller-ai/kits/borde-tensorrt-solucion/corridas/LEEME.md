# Corridas en la Jetson del dueño

Aquí va `jetson.log` cuando el dueño corra la hoja de la fase B2 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase B2: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### j3 capacidades
(la salida de capacidades.py)

### j4 fp32
…
```

Secciones que lee `contenido.py` (14):

- En la Mac, con la Jetson: `m2 llevar` (`bash mac/llevar.sh ~/dojo-a4`), `m8 traer` (`bash mac/traer.sh`) y `m8 verificar` (los tres `pipeline/*.py` y `verificar.py`, con las capturas de la Jetson en `entrada/`).
- En la Jetson, por SSH: `j3 preparar` (`preparar.sh`), `j3 capacidades` (`capacidades.py`), `j4 fp32`, `j4 fp16` y `j4 int8` (`construir.sh <p>`: lo que imprime en la terminal), `j5 fp32`, `j5 fp16` y `j5 int8` (`medir.sh <p>`), `j6 inferir` (`inferir.py fp16` con dos fotos), `j6 fp32` y `j6 fp16` (`evaluar.py <p>`: la última línea basta).

La que falte se queda como «Salida pendiente» en la página.

Las capturas mismas se guardan junto, en `corridas/capturas/` (las 10 de `~/dojo/tensorrt/capturas/`): con ellas se reemplazan las muestras.

Después:

1. `python3 contenido.py <carpeta de probar.sh> ~/dojo-a4`.
2. Revisar que los textos con supuestos sigan siendo ciertos con la Jetson de verdad: los tiempos de construir (de 4 a 8 min), los ≈ 14 ms de preprocesado del precálculo «evaluar», `platform_has_fast_int8 False`, el aviso de INT8 «puede aparecer», la versión `8.2.1.x` de TensorRT, los tiempos de `CLAUDE.md` y el repaso.
3. Revisar `caso.env`: `WORKSPACE_MIB`, `RESERVA_CONSTRUIR_MIB`, `WARMUP_MS`, `DURACION_S`, `PARIDAD_FP32_DMAX`, `PARIDAD_FP16_DMAX`, `CAIDA_MAX_PTS` y `ACUERDO_MIN` son supuestos.
4. Si la forma real de una captura no coincide con la muestra (una línea de trtexec, el nombre de una sección de tegrastats), corregir `hacer_muestras.py` y el pipeline, no la captura.
