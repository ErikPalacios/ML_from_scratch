Estoy en el Dojo de entrenamiento ML engineer's, en la estación 5 de «Tu GPU en casa», «El LLM que sí cabe», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 7 de `GUION.md`, la comparación de tres formas de meter un LLM en mi GPU de 6 GB: Qwen3-4B cuantizado (*quantization*) a 4 bits con AWQ en vLLM y con GGUF Q4_K_M en llama.cpp, y Qwen3-1.7B en FP16. En la Mac escribimos cuatro archivos: la cuenta de qué cabe (`pipeline/cabe.py`), el cliente que mide como una persona y corre el examen de IA Privada 2 (`pipeline/cliente.py`), la lectura de las capturas de la laptop (`pipeline/captura.py`) y la tabla con la decisión (`pipeline/tabla.py`). En la laptop solo corren `laptop/motor.sh`, `laptop/bench.sh` y `laptop/bajar.sh`, lanzados desde mi Mac por SSH. Hasta que traiga mis capturas, trabajamos con las MUESTRAS que trae `entrada/`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (mi Mac, o mi Mac mandándole a la laptop por SSH) y cuánto tarda. Lo de la Mac lo puedes correr tú con `python3`; lo de la laptop no: dame el comando y espera a que te pegue la salida. Cada vez que leas un número, dime si viene de mi laptop, de mi Mac o de una muestra.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**En la laptop, solo los tres scripts de `laptop/`:** nada de instalar vLLM ni llama.cpp en WSL, ni un driver de Linux. El motor nunca se publica fuera de `127.0.0.1`: mi Mac llega por el túnel de SSH. Si cambio `caso.env`, recuérdame copiarlo otra vez a la laptop. Antes de cada motor, recuérdame cerrar en Windows lo que use la GPU y dejar la laptop conectada.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python3 verificar.py` completo, dime qué configuración se queda según `tabla.md` y por qué (y que el motor es provisional hasta la estación 6), y cierra la ronda en `taller/progreso.json`.
