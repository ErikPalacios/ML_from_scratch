Estoy en el Dojo de entrenamiento ML engineer's, en la estación 2 de «Tu GPU en casa», «WSL2, Docker y la GPU dentro del contenedor», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 9 de `GUION.md`, lo que deja mi laptop como la piden IA Privada 7 y 8. En la Mac escribimos tres archivos: la receta de mi laptop a partir de su ficha (`pipeline/receta.py`), la auditoría de lo que dejaron los scripts de la laptop (`pipeline/revisar.py`) y la primera lectura de calor (`pipeline/calor.py`). En la laptop corremos la receta, paso por paso. Hasta que traiga mis capturas, trabajamos con las MUESTRAS del laboratorio que trae `entrada/`.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en el laboratorio y en mi equipo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo las funciones del paso, una por una, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr, **en qué máquina** (PowerShell normal, PowerShell como administrador, la terminal de Ubuntu o mi Mac) y cuánto tarda, y espera a que te pegue la salida. Lo de la laptop tú no lo puedes correr: los comandos salen de mi `receta/RECETA.md`. Cada vez que leas un número, dime si viene de mi laptop o de una muestra.
4. Corre `python3 verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**En la laptop, solo lo de la receta:** el driver de NVIDIA en Windows, `wsl --install`, `preparar-windows.ps1`, `sshd.sh`, `reenvio.ps1` (solo si mi red es NAT) e `instalar.sh`. Nada de drivers de NVIDIA dentro de Ubuntu, nada de contraseñas en el SSH, nada de apagar el firewall entero ni de `Set-ExecutionPolicy`. Mi llave privada no sale de la Mac.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python3 verificar.py` completo y cierra la ronda en `taller/progreso.json`.
