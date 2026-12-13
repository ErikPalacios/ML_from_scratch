Estoy en el Dojo de entrenamiento ML engineer's, en la estación 7 de «Tu GPU en casa», «Calor y throttling», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md`, `CRITERIO.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 7 de `GUION.md`, la prueba larga de mi laptop: el motor que eligió la estación 6, 20 minutos sin pausa con la carga del aula, tres veces (`base`, `ventilada`, `ajustada`), con un registrador que anota cada segundo, con el reloj de la laptop, lo que dice `nvidia-smi.exe` (temperatura, reloj, potencia, los motivos de freno) y el contador de tokens del motor. En la Mac escribimos tres archivos: la curva de tokens/s contra minutos y contra temperatura (`pipeline/curva.py`), la gráfica en SVG sin matplotlib (`pipeline/grafica.py`) y lo estable, con el intento de cambiar el límite de potencia y el criterio escrito antes de medir (`pipeline/estable.py`). En la laptop solo corren los scripts de `laptop/`, lanzados desde mi Mac por SSH, y `windows/pl.ps1` en PowerShell como administrador. Hasta que traiga mis registros, trabajamos con las MUESTRAS que trae `entrada/`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (mi Mac, mi Mac mandándole a la laptop por SSH, o PowerShell de Windows como administrador) y cuánto tarda. Lo de la Mac lo puedes correr tú con `python3`; lo de la laptop no: dame el comando y espera a que te pegue la salida. Cada vez que leas un número, dime si viene de mi laptop, de mi Mac o de una muestra.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**El criterio no se mueve:** si al ver la curva quiero bajar `RETENCION_MIN_PCT` o cualquier cifra del criterio, recuérdame por qué no (y que, si de verdad no sirve, se reescribe `CRITERIO.md` con fecha y por qué, y se mide todo otra vez). **Un reloj:** las marcas de fase las pone la laptop. **En la laptop, solo los scripts del kit:** nada de herramientas para saltarse el límite del fabricante, ni cambios al driver o al BIOS. Antes de cada corrida, recuérdame cerrar en Windows lo que use la GPU, dejar la laptop conectada y anotar en la nota dónde está y la temperatura del cuarto.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python3 verificar.py` completo, dime qué configuración quedó estable según `estable.md`, cuánto retuvo y a qué temperatura, si `-pl` se dejó o no (con el número, no con el mensaje), y cierra la ronda en `taller/progreso.json`.
