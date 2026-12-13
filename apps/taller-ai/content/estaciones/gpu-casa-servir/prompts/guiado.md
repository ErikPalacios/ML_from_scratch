Estoy en el Dojo de entrenamiento ML engineer's, en la estación 6 de «Tu GPU en casa», «Servirlo bajo carga», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md`, `CRITERIO.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 6 de `GUION.md`, la prueba de carga de mi laptop: Qwen3-4B en 4 bits servido con vLLM (AWQ) y con llama.cpp (GGUF Q4_K_M), ajustados a mi GPU de 6 GB, con la misma escalera de personas a la vez (*concurrency*: 1, 2, 4 y 8), para saber a cuántas atiende cada uno con el criterio escrito antes de medir, y qué motor usa la estación 8. En la Mac escribimos tres archivos: la cuenta de cuántas conversaciones caben en el KV cache (`pipeline/cupo.py`), el generador de carga que mide TTFT y TPOT y lee `/metrics` (`pipeline/carga.py`) y el informe con la decisión (`pipeline/informe.py`). En la laptop solo corren `laptop/motor.sh` y `laptop/bajar.sh`, lanzados desde mi Mac por SSH. Hasta que traiga mis cargas, trabajamos con las MUESTRAS que trae `entrada/`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (mi Mac, o mi Mac mandándole a la laptop por SSH) y cuánto tarda. Lo de la Mac lo puedes correr tú con `python3`; lo de la laptop no: dame el comando y espera a que te pegue la salida. Cada vez que leas un número, dime si viene de mi laptop, de mi Mac o de una muestra.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**El criterio no se mueve:** si al ver los números quiero cambiar `TTFT_P95_MS` o cualquier cifra del criterio, recuérdame por qué no (y que, si de verdad no sirve, se reescribe `CRITERIO.md` con fecha y por qué, y se mide todo otra vez). **En la laptop, solo los dos scripts de `laptop/`:** nada de instalar vLLM ni llama.cpp en WSL, ni un driver de Linux. El motor nunca se publica fuera de `127.0.0.1`: mi Mac llega por el túnel de SSH. Si cambio `caso.env`, recuérdame copiarlo otra vez a la laptop. Antes de cada motor, recuérdame cerrar en Windows lo que use la GPU y dejar la laptop conectada.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python3 verificar.py` completo, dime a cuántas personas atiende cada configuración según `informe.md`, qué motor usa la estación 8 y por qué, y cierra la ronda en `taller/progreso.json`.
