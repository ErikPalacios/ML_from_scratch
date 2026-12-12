# Corridas en la laptop del dueño

Aquí va `laptop.log` cuando el dueño corra la hoja de la fase A3 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase A3: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### m4 copiar
(lo que dijeron ssh y scp)

### m4 medir
…
```

Secciones que lee `contenido.py`:

- En la Mac, contra la laptop: `m4 copiar`, `m4 medir` (la captura completa que imprime `medir.sh`) y `m4 traer`.
- En la Mac, con la ficha y la captura de la laptop en `entrada/`: `m5 comparar` (`python pipeline/presupuesto.py && python pipeline/comparar.py`), `m6 oom` (`python pipeline/oom.py`) y `m7 verificar` (`python verificar.py`).

La que falte se queda como «Salida pendiente» en la página.

Las capturas mismas se guardan junto: `equipo.json` (la ficha de la estación 1) y `medicion-cruda.txt`.

Después:

1. `python3 contenido.py <carpeta de probar.sh>`.
2. Revisar que los textos con supuestos sigan siendo ciertos con la laptop de verdad: la nota de «m4 medir» (el OOM cerca del batch de la cuenta), el precálculo «contexto», el «ojo» del paso 5 (el error de la cuenta contra lo medido), los tiempos de `CLAUDE.md` y el repaso.
3. Revisar `caso.env`: `WINDOWS_MIB`, `CONTEXTO_MIB`, `MARGEN_PCT`, `LIBRE_MIN_MIB` y `TOLERANCIA_PCT` son supuestos. Si el error de la cuenta con la laptop real pasa de la tolerancia, se busca el bloque que falta antes de tocar el margen.
