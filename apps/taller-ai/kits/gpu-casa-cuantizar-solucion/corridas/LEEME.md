# Corridas

## Lo de la Mac (real)

`mac-q4/` y `mac-bench.txt` son de una corrida real en una Mac con M4 (llama.cpp 1.1.0 de Homebrew, build 12774), del 2026-12-12: el ensayo de `mac/ensayo.sh` (velocidad, examen y captura) y el `llama-bench` de `mac/ensayo.sh bench` con Llama 2 7B Q4_0. Las cifras de la página salen de los logs de `probar.sh`, no de aquí; esto queda como referencia. Varían unos tokens/s entre corridas (el bench dio 25.02 y 24.26 tokens/s en tg128 en dos corridas del mismo día).

## Lo de la laptop del dueño

Aquí va `laptop.log` cuando el dueño corra la hoja de la fase A5 (`docs/plan-dojo-gpu-casa-y-borde.md`, «Fase A5: lo que quedó»). Una sección por comando, con la salida pegada tal cual:

```
### m6 copiar
(lo que dijeron ssh y tar)

### m6 awq-vllm
…
```

Secciones que lee `contenido.py`:

- En la Mac, contra la laptop: `m6 copiar`, `m6 bajar` (lo que imprime `laptop/bajar.sh q4`), `m6 awq-vllm`, `m6 q4-llama`, `m6 fp16-17b-vllm`, `m6 fp16-4b-vllm` (lo que imprime cada `mac/correr.sh`, completo) y `m6 bench` (lo que imprimen `bajar.sh llama2` y `bench.sh`).
- En la Mac, con las capturas de la laptop en su lugar: `m7 traer`, `m7 tabla` (`python3 pipeline/cabe.py && python3 pipeline/tabla.py`) y `m7 verificar` (`python3 verificar.py`).

La que falte se queda como «Salida pendiente» en la página.

Junto se guardan las capturas mismas: `entrada/<config>/captura.txt`, `velocidad.json` y `examen.json` de las 4 configuraciones, y `bench.txt`. Los modelos no van al repositorio.

Después:

1. `python3 contenido.py <carpeta de probar.sh>`.
2. Revisar que los textos con supuestos sigan siendo ciertos con la laptop de verdad: los tokens de KV que reporta vLLM (la cuenta dice 10,318 con AWQ y 1,081 con el 1.7B), que el 4B en FP16 da OOM con `--load-format dummy`, la línea del backend (`TRITON_ATTN`) y del kernel de AWQ (`Marlin`), la compilación del PTX de llama.cpp, los tiempos de `CLAUDE.md` y del README, la decisión y el repaso.
3. Revisar `caso.env`: `UTIL`, `WINDOWS_MIB`, `PROGRAMA_GIB`, `PROGRAMA_LLAMA_GIB` y `CONTEXTO_17B` son supuestos. Si la laptop dice otros, `caso.env` cambia solo si el dueño lo decide.
