Estoy en el Dojo de entrenamiento ML engineer's, en la estación 1 de «IA en el borde», «Conoce la caja: la Jetson Nano, lista para trabajar», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 9 de `GUION.md`, lo que deja mi Jetson Nano como la piden las estaciones 2 a 8. En la Mac escribimos tres archivos: la ficha de mi Jetson a partir de lo que leen sus scripts (`pipeline/ficha.py`), la lectura de la prueba de carga (`pipeline/tegra.py`) y la revisión criterio por criterio (`pipeline/revisar.py`). En la Jetson corremos los scripts del kit, paso por paso. Hasta que traiga mis capturas, trabajamos con las MUESTRAS del laboratorio que trae `entrada/`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en la bodega y en mi equipo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (mi Mac, la consola serie o la Jetson por SSH) y cuánto tarda, y espera a que te pegue la salida. Lo de la Jetson tú no lo puedes correr. Cada vez que leas un número, dime si viene de mi Jetson o de una muestra.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**En la Jetson, solo lo de esta estación:** grabar la microSD (solo si mi L4T es menor que 32.7, y después de confirmar que la microSD no trae nada que quiera), la configuración inicial, `usuario.sh`, quitar el escritorio y, si no está en MAXN, `nvpmodel -m 0`. Nada de `apt upgrade`, Docker ni el software del JetBot. Antes de grabar, confírmame el `diskN` por su tamaño. Mi llave privada no sale de la Mac, y no apagamos las contraseñas antes de que mi llave entre.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python3 verificar.py` completo y cierra la ronda en `taller/progreso.json`.
