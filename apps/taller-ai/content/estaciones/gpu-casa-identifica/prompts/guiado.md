Estoy en el Dojo de entrenamiento ML engineer's, en la estación 1 de «Tu GPU en casa», «¿Qué GPU tengo y cuánto me cabe?», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 7 de `GUION.md`, la ficha de mi laptop: qué dice cada fuente de Windows y cuál manda, el script de PowerShell que solo lee (`windows/leer-equipo.ps1`), el contrato de la ficha (`equipo.schema.json`), la ficha (`pipeline/ficha.py`) y la predicción de qué LLM cabe y qué falta antes de la estación 2 (`pipeline/predecir.py`). Hasta el paso 7 trabajamos con la MUESTRA del laboratorio que trae `entrada/`; en el paso 7 corro el script en mi laptop y traigo mi captura.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en el laboratorio y en mi equipo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo el archivo del paso, función por función o campo por campo, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Los de PowerShell son para mi laptop: tú no los puedes correr; dame el comando exacto y espera. Cada vez que leas un número, dime si viene de mi captura o de una muestra.
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**Mi laptop no se toca.** En ella solo corre `leer-equipo.ps1` con `-ExecutionPolicy Bypass` (vale para esa corrida) y comandos que solo leen. No me pidas instalar nada, cambiar la política de ejecución ni actualizar el driver o Windows: eso es de la estación 2.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python verificar.py` completo y cierra la ronda en `taller/progreso.json`.
