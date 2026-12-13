# Corridas

## Lo de la Mac (real)

`mac-ensayo/` es de una corrida real en una Mac con M4 (llama.cpp 1.1.0 de Homebrew, build 12774), del 2026-12-12: el ensayo de `mac/ensayo.sh` (`-np 4 -c 8192`, 4 personas a la vez durante 90 s, el registrador en modo «sin sensores»): `registro.txt`, `carga.json` y `captura.txt` (el log completo de `llama-server` no se guarda). En la cabecera del registro, el nombre de la máquina se cambió por `tu-mac`. La Mac estaba ocupada con otras sesiones (la captura lo anota en `### mac-ocupada`), así que sus velocidades son peores que las de una Mac libre. Las cifras de la página salen de los logs de `probar.sh`, no de aquí; esto queda como referencia.

Lo que confirmó, y en lo que se apoya el diseño del registrador: `llamacpp:tokens_predicted_total` se queda quieto mientras las respuestas se escriben y sube de golpe cuando cada una TERMINA; `llamacpp:n_decode_total` sube en cada paso. Por eso, en ventanas de 10 s, el contador de tokens salta (0, 50, 42, 56, 34 … tokens/s) y los pasos × 4 lugares van parejos (≈ 45).

## Lo de la laptop del dueño

Aquí va `laptop.log` cuando el dueño corra la hoja de la fase A7 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase A7: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### m7 copiar
(lo que dijeron ssh y tar)

### w7 pl
…
```

Secciones que lee `contenido.py`:

- En la Mac, contra la laptop: `m7 copiar`.
- En Windows de la laptop (PowerShell como administrador): `w7 pl` (lo que imprime `pl.ps1`).
- En la Mac: `m7 pl` (el `scp` de `pl.txt` y las secciones que muestra el comando de la página), `m7 base`, `m7 ventilada`, `m7 ajustada` (lo que imprime cada `mac/calor.sh`, completo).
- En la Mac, con todo en `entrada/`: `m7 estable` (`python3 pipeline/curva.py && python3 pipeline/grafica.py && python3 pipeline/estable.py`) y `m7 verificar` (`python3 verificar.py`).

La que falte se queda como «Salida pendiente» en la página.

Junto se guardan los archivos mismos: `entrada/pl.txt` y, de cada corrida, `entrada/<corrida>/registro.txt`, `captura.txt` y `carga.json`, más `curva.md`, `curva.svg` y `estable.md`. Los modelos no van al repositorio.

Después:

1. `python3 contenido.py <carpeta de probar.sh>`.
2. Revisar los supuestos de `caso.env` (`TEMP_MAX_C=85` contra las temperaturas de freno de `pl.txt`; `DURACION_MIN`, `REPOSO_S`, `ENFRIAR_MIN`) y los tiempos de `CLAUDE.md`, el README y la página.
3. Si el registro real trae un bit de freno que no está en `mundo/comun.py` (sale «otro 0x…»), buscarlo en la documentación de NVIDIA antes de nombrarlo.

La hoja de corrida del dueño (los comandos en orden, en qué máquina, cuánto tardan y qué pegar) está en `docs/plan-dojo-gpu-casa-y-borde.md`, sección «Fase A7: lo que quedó».
