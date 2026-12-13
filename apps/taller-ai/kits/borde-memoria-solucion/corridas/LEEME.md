# Corridas en la Jetson del dueño

Aquí va `jetson.log` cuando el dueño corra la hoja de la fase B4 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase B4: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### j1 preparar
(lo que imprime preparar.sh)

### j2 registrar
…
```

Las secciones (en el orden del Guiado; `m…` = en la Mac, `j…` = en la Jetson por SSH) y su comando exacto están en la hoja de corrida de «Fase B4: lo que quedó». La que falte se queda como «Salida pendiente» en la página. Son 22 secciones, una por cada caja «Salida pendiente» de `/borde/memoria/` y en su mismo orden (m1 llevar … m8 verificar); `contenido.py` imprime la lista de las que siguen pendientes.

Las capturas mismas se guardan junto, en `corridas/capturas/` (todo `~/dojo/memoria/capturas/`): con ellas se reemplazan las muestras.

Después:

1. `python3 contenido.py <carpeta de probar.sh> <carpeta de probar-jetson.sh>` (con `probar.sh`, `probar-fallas.sh` y `probar-jetson.sh` recién corridos), y `node tools/build.mjs && node tools/check.mjs`.
2. Revisar lo «por verificar» de `kits/borde-memoria/mundo/muestras/LEEME.md` y de `caso.env`: la línea de `tegrastats` con y sin sudo, `stdbuf`, las rutas de `max_freq` de la GPU y sus valores en 5W, las zonas térmicas, `nvmap/iovmm/clients`, zram (`comp_algorithm`, `mm_stat`, `nvzramconfig` con `reset`), el ventilador (`temp_control`, PWM en J15) y el texto de `dmesg` del refresco de la DRAM.
3. Revisar `caso.env`: `PRESION_MB`, `RESERVA_PRESION_MB`, `ESCRITO_MAX_MB`, `TEMP_OK_MAX`, `PENDIENTE_MAX` y `FAN_MW` con lo medido.
4. Si la forma real de una captura no coincide con la muestra, corregir `hacer_muestras.py` y el pipeline (`registro.parsear()`, `presupuesto.leer_escalones()`, `swap.leer_presion()`), no la captura.
