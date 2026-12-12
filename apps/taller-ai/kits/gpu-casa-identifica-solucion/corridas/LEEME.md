# Corridas en la laptop del dueño

Aquí va `laptop.log` cuando el dueño corra la hoja de la fase A1 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase A1: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### w1 consulta
(la salida de nvidia-smi --query-gpu=…)

### w1 nvidia-smi
…
```

Secciones que lee `contenido.py`: `w1 consulta`, `w1 nvidia-smi`, `w1 windows`, `w1 equipo`, `w1 disco video bateria`, `w2 politica`, `w7 descarga`, `w7 script`, `w7 cabecera` (PowerShell, en la laptop) y `m7 entrada`, `m7 ficha` (en la Mac, con la captura de la laptop). La que falte se queda como «Salida pendiente» en la página. La captura misma (`equipo-crudo.txt`) se guarda junto, como `equipo-crudo.txt`.

Después: `python3 contenido.py <carpeta de probar.sh>` y revisar que los textos con supuestos (el mapa, los precálculos «ref» y el repaso) sigan siendo ciertos con la laptop de verdad.
