# Corridas en la laptop del dueño

Aquí va `laptop.log` cuando el dueño corra la hoja de la fase A4 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase A4: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### m9 copiar
(lo que dijeron ssh y tar)

### m9 escalera
…
```

Secciones que lee `contenido.py`:

- En la Mac, contra la laptop: `m9 imagen` (solo para diagnosticar: no sale en la página), `m9 copiar`, `m9 bajar` (lo que imprime `datos/bajar.sh`), `m9 escalera` (la captura completa que imprime `entrenar.sh escalera`), `m9 fp32`, `m9 fp16`, `m9 acum` (lo que imprime cada `entrenar.sh`) y `m10 traer`.
- En la Mac, con las capturas y los pesos de la laptop en su lugar: `m10 comparar` (`python pipeline/comparar.py`), `m10 exportar` (`python pipeline/exportar.py`) y `m10 verificar` (`python verificar.py`).

La que falte se queda como «Salida pendiente» en la página.

Junto se guardan las capturas mismas (`escalera-cruda.txt`, `entrenamiento-fp32.txt`, `entrenamiento-fp16.txt`, `entrenamiento-acum.txt`) y `modelo/export.json`. Los pesos (`pesos.pt`, ≈ 94 MB) y `model.onnx` (≈ 94 MB) **no** van al repositorio: se quedan en la Mac del dueño y viajan a la Jetson en la rama «IA en el borde».

Después:

1. `python3 contenido.py <carpeta de probar.sh>`.
2. Revisar que los textos con supuestos sigan siendo ciertos con la laptop de verdad: el batch máximo de FP32 y FP16 (la cuenta dice ≈ 53 y ≈ 103), la aceleración de FP16 (la muestra dice × 1.79), los pasos saltados del `GradScaler`, la exactitud de prueba, los tiempos de `CLAUDE.md` y del README, y el repaso.
3. Revisar `caso.env`: `BATCH_FP32`, `BATCH_FP16` y `LIBRE_MIN_MIB` son supuestos. Si la escalera dice otros, el comando de la laptop los pasa con `--batch`; `caso.env` cambia solo si el dueño lo decide.
4. Confirmar que la imagen `pytorch/pytorch:2.15.0-cuda13.2-cudnn9-runtime` trae torchvision (la estación 3 lo supuso igual: `entrenar.sh` falla en el import si no).
