Estoy en el Dojo de entrenamiento ML engineer's, en la estación 3 de «Tu GPU en casa», «El presupuesto de VRAM», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 7 de `GUION.md`, la cuenta de cuánta memoria de la GPU pide la ResNet-50 del caso, y después la medición en mi laptop. En la Mac escribimos cuatro archivos: los bloques y el batch máximo (`pipeline/presupuesto.py`), el conteo de parámetros y activaciones con PyTorch en CPU (`pipeline/contar.py`), la cuenta contra lo medido (`pipeline/comparar.py`) y la lectura del OOM (`pipeline/oom.py`). En la laptop solo corre `laptop/medir.sh`, lanzado desde mi Mac por SSH. Hasta que traiga mi medición, trabajamos con las MUESTRAS que trae `entrada/`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, con la ResNet-50 de referencia y con la del caso. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (mi Mac, o mi Mac mandándole a la laptop por SSH) y cuánto tarda. Lo de la Mac lo puedes correr tú con el venv activo; lo de la laptop no: dame el comando y espera a que te pegue la salida. Cada vez que leas un número, dime si viene de mi laptop, de la cuenta de la Mac o de una muestra.
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**En la laptop, solo `medir.sh`:** nada de instalar PyTorch en WSL, ni un driver de Linux, ni cambiar `PYTORCH_CUDA_ALLOC_CONF` para que el OOM no salga: el OOM es a propósito. Antes de medir, recuérdame cerrar en Windows lo que use la GPU.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python verificar.py` completo, dime el batch que recomienda `comparacion.md` para la estación 4 y cierra la ronda en `taller/progreso.json`.
