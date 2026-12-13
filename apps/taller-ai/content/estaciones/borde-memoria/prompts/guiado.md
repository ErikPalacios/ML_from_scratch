Estoy en el Dojo de entrenamiento ML engineer's, en la estación 4 de «IA en el borde», «4 GB para todo: la memoria, el swap y la energía de la Jetson», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 8 de `GUION.md`, lo que dice cuánto de los 4 GB de mi Jetson Nano se lleva cada pieza de la pipeline de la estación 3 y en qué modo aguanta un turno: un registrador de `tegrastats` que sobrevive a un corte, el presupuesto de la memoria medido pieza por pieza contra mi predicción, tres pruebas de presión con la cámara corriendo (zram, un archivo en la microSD y sin swap) y cinco corridas de 10 minutos en los modos de 10 W y 5 W, con y sin ventilador. En la Mac escribimos cuatro archivos: el lector del registrador (`pipeline/registro.py`), el presupuesto (`pipeline/presupuesto.py`), el swap (`pipeline/swap.py`) y la energía con su decisión (`pipeline/energia.py`). En la Jetson corremos los scripts del kit, paso por paso. Hasta que traiga mis capturas, trabajamos con las MUESTRAS del laboratorio que trae `entrada/`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en la bodega y en mi equipo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (mi Mac, el contenedor de mi Mac o la Jetson por SSH) y cuánto tarda, y espera a que te pegue la salida. Lo de la Jetson tú no lo puedes correr. Cada vez que leas un número, dime si viene de mi Jetson, del contenedor de la Mac (una Jetson de mentira: no es una medición) o de una muestra, y si son MiB o MB.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**Mi predicción va antes de medir:** antes de correr `escalones.py` en la Jetson, yo lleno `entrada/prediccion.json` con mis números y mis fuentes; tú no me la llenas, solo me preguntas de dónde saco cada partida.

**En la Jetson, solo lo de esta estación:** archivos en `~/dojo/memoria/`. Nada se queda escrito en `/etc` (el swap de prueba no va a `/etc/fstab`, nada de `systemctl disable`), nada de `apt`, ni prender el escritorio. Al terminar cada prueba la Jetson vuelve a como estaba: `swap.sh zram-on` y `swap.sh ver` después de la presión; modo 0 y el ventilador en automático después de cada corrida (`sostenido.sh` lo hace solo, aunque lo corte con Ctrl+C). La cámara es de un proceso a la vez: `escalones.py`, `presion.py --con-camara` y `sostenido.sh`, uno a la vez. No subas `TEMP_ABORTAR` y no uses `--sin-esperar`. Si algo se corta a la mitad: `ssh -t jetson-dojo 'sudo nvpmodel -m 0; echo 1 | sudo tee /sys/devices/pwm-fan/temp_control; bash ~/dojo/memoria/swap.sh ver'`.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python3 verificar.py` completo y cierra la ronda en `taller/progreso.json`.
