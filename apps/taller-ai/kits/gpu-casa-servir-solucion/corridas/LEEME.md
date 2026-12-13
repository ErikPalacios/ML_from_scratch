# Corridas

## Lo de la Mac (real)

`mac-llama-4/` es de una corrida real en una Mac con M4 (llama.cpp 1.1.0 de Homebrew, build 12774), del 2026-12-12: el ensayo de `mac/ensayo.sh` (`-np 4 -c 8192`, escalera de 1, 2 y 4 personas, 3 preguntas cada una): `carga.json` y `captura.txt` (el log completo de `llama-server` no se guarda: las líneas que importan están en la captura). La Mac estaba ocupada con otras sesiones (carga del sistema ≈ 40; la captura lo anota en `### mac-ocupada`), así que sus tiempos son peores que los de una Mac libre. Las cifras de la página salen de los logs de `probar.sh`, no de aquí; esto queda como referencia. Varían entre corridas: con 4 a la vez, el TTFT p95 dio 1,245, 869, 913 y 801 ms en cuatro corridas del mismo día (la de esta carpeta es la de 913; la página usa la del último `probar.sh`, la de 801).

## Lo de la laptop del dueño

Aquí va `laptop.log` cuando el dueño corra la hoja de la fase A6 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase A6: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### m5 copiar
(lo que dijeron ssh y tar)

### m5 vllm-omision
…
```

Secciones que lee `contenido.py`:

- En la Mac, contra la laptop: `m5 copiar` y `m5 vllm-omision`, `m5 vllm-2`, `m5 vllm-8`, `m5 llama-2`, `m5 llama-8` (lo que imprime cada `mac/carga.sh`, completo).
- En la Mac, con las capturas y cargas de la laptop en su lugar: `m6 informe` (`python3 pipeline/cupo.py && python3 pipeline/informe.py`) y `m6 verificar` (`python3 verificar.py`).

La que falte se queda como «Salida pendiente» en la página.

Junto se guardan las capturas y cargas mismas: `entrada/<config>/captura.txt` de las 5 configuraciones y `carga.json` de las 4 que arrancan. Los modelos no van al repositorio.

Después:

1. `python3 contenido.py <carpeta de probar.sh>`.
2. Revisar que los textos con supuestos sigan siendo ciertos con la laptop de verdad: los 10,318 tokens de KV que reporta vLLM (y la concurrencia 2.52x), el máximo estimado de vllm-omision (≈ 14,687 tokens), los «KV buffer size» de llama.cpp (1,152 y 2,304 MiB), que vllm-8 no tenga preemptions con estas preguntas, los tiempos de `CLAUDE.md` y del README, la decisión y el repaso.
3. Revisar `caso.env` y `CRITERIO.md`: `UTIL`, `WINDOWS_MIB`, `PROGRAMA_GIB`, `PROGRAMA_LLAMA_GIB` y `TPOT_P95_MS` son supuestos. El criterio **no** se cambia viendo los resultados; si el dueño decide otro, se reescribe con fecha y por qué y se mide todo otra vez.
4. Llenar la columna de la laptop del recuadro «Lo mismo en una GPU de laptop de 6 GB» en `content/estaciones/ia-privada-vllm.json` (paso `gpu`, llave `contraste`): las 4 filas con `laptop: null` (el KV que reportó vLLM, a cuántas atiende, su TTFT p95 y el motor que se queda).
