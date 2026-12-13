Estoy en el Dojo de entrenamiento ML engineer's, en la estación 2 de «IA en el borde», «Del modelo al borde: la ResNet-50 compilada con TensorRT en la Jetson», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 8 de `GUION.md`, lo que lleva mi modelo de la estación 4 (`~/dojo-a4/`) a mi Jetson Nano: compilarlo con TensorRT en FP32, FP16 e INT8, medir cada engine, clasificar las fotos de prueba en la Jetson y decidir con una tabla cuál se lleva la estación 3. En la Mac escribimos tres archivos: la lectura de los logs de TensorRT (`pipeline/motores.py`), la exactitud y la paridad (`pipeline/exactitud.py`) y la tabla con su decisión (`pipeline/tabla.py`). En la Jetson corremos los scripts del kit, paso por paso. Hasta que traiga mis capturas, trabajamos con las MUESTRAS del laboratorio que trae `entrada/`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en la bodega y en mi equipo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (mi Mac o la Jetson por SSH) y cuánto tarda, y espera a que te pegue la salida. Lo de la Jetson tú no lo puedes correr. Cada vez que leas un número, dime si viene de mi Jetson o de una muestra.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**En la Jetson, solo lo de esta estación:** `preparar.sh` (numpy de apt, pip 21.3.1 y Pillow 8.4.0 en mi usuario) y archivos en `~/dojo/`. Nada de `apt upgrade`, pycuda, el numpy de pip, Docker ni prender el escritorio. Los engines se compilan uno a la vez, sin nada más corriendo. `jetson/preprocess.py` no se toca: es el de la estación 4.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python3 verificar.py` completo y cierra la ronda en `taller/progreso.json`.
