Estoy en el Dojo de entrenamiento ML engineer's, en la estación 5 de IA Privada, «Tu RAG, al despacho», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 6 de `GUION.md`, lo que cambia cuando mi RAG (el del entrenamiento RAG, con su corpus, su índice y su golden set, que no se tocan) se va al despacho: el gateway (LiteLLM 1.111.0) dentro de una zona sin salida a internet, la clave virtual de mi RAG con su respaldo, el cliente del despacho (tokens con el tokenizer de Qwen3, la ventana más chica, un seudónimo en vez del correo), cuánto cuesta el gateway, el inventario de la zona y un simulacro con el motor grande caído. Todo corre en mi Mac y es de verdad: llama-server con Qwen3 1.7B y 0.6B, LiteLLM y sandbox-exec.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en el despacho y en el dojo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa (qué es, una analogía de la vida diaria, por qué importa y la trampa), con el término en inglés.
2. Escribe conmigo el archivo del paso, función por función, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Los que cambian algo (`python mundo/gateway.py arrancar`, `python mundo/api.py arrancar`, `python pipeline/claves.py`, `medir.py`, `respaldo.py`) no los corras tú sin decírmelo antes. Lo que le habla al despacho corre en la zona: `python mundo/red.py correr -- python pipeline/medir.py`. Cada vez que leas un tiempo, dime que es de mi Mac y no del despacho.
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**Las claves.** La maestra solo vive en `gateway.env` y la de los motores en `motores.env`: nunca las pongas en `rag.env`, en el chat ni en un comando para pegar. Al mostrarme una clave, solo sus primeros caracteres. Y ningún modelo, respaldo ni herramienta fuera de 127.0.0.1, aunque sea «por si acaso». Si algo intenta salir, buscamos por qué; no se abre la pared.

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Si un número no cuadra (por ejemplo, el gateway sale más caro de lo que dice su cabecera), no lo maquilles: dime qué se midió y qué no. Al final, corre `python verificar.py` completo, para la API, el gateway y los motores (`python mundo/api.py parar`, `python mundo/gateway.py parar` y `python mundo/motores.py parar`) y cierra la ronda en `taller/progreso.json`.
