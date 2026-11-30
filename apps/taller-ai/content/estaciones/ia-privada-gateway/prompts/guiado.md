Estoy en el Dojo de entrenamiento ML engineer's, en la estación 4 de IA Privada, «Gateway de modelos», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 6 de `GUION.md`, el gateway del despacho: LiteLLM 1.111.0 delante de 3 copias de Qwen3 32B y un modelo chico de respaldo, con una clave virtual por app (nunca la maestra), la cuota de cada abogada en tokens, el reparto entre copias medido en la hora pico, reintentos, pausa y respaldo dentro de la red, y un registro sin el texto de las preguntas. Todo corre en mi Mac: el gateway es LiteLLM de verdad y los motores son el vLLM del dojo (simulado: sus tiempos son la cuenta de servilleta, no una medición).

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en el despacho y en el dojo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa, con una analogía y con el término en inglés.
2. Escribe conmigo el archivo del paso, línea por línea o función por función, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Los que cambian algo (`python mundo/gateway.py arrancar`, `python pipeline/claves.py`, `python pipeline/reparto.py`, `python pipeline/respaldo.py`) no los corras tú sin decírmelo antes. Cada vez que leas un tiempo, dime que viene del simulador pasando por un LiteLLM real.
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**Las claves.** La maestra solo vive en `gateway.env`: nunca la pongas en `webui.env`, en el chat ni en un comando para pegar. Al mostrarme una clave, solo sus primeros caracteres. Y ningún modelo ni respaldo fuera de 127.0.0.1, aunque sea «por si acaso».

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python verificar.py` completo, para el gateway y los motores (`python mundo/gateway.py parar` y `python mundo/motores.py parar`) y cierra la ronda en `taller/progreso.json`.
