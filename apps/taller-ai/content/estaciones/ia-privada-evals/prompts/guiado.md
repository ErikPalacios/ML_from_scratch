Estoy en el Dojo de entrenamiento ML engineer's, en la estación 6 de IA Privada, «El gate, con el modelo propio», ronda **Construir con ayuda**.

Lee primero `CLAUDE.md` y `GUION.md` de esta carpeta. Vamos a hacer juntos, siguiendo los pasos 0 a 5 de `GUION.md`, lo que cambia cuando el examen de la estación RAG 9 (el mismo golden set, la misma base `rag9`, las mismas métricas y el mismo gate pareado) se muda al despacho de la estación 5 de IA Privada: el juez detrás del gateway, con su clave de servicio, sin respaldo y con su huella; un juez que prueba en cada veredicto que lo dio él; calibrarlo y recalificar la base; un examen que no arranca si su entorno podría salir, con una guarda de salida; y tres reglas nuevas en el gate (red, modelo y citas). Todo corre en mi Mac y es de verdad: llama-server con Qwen3 1.7B, 0.6B y 4B, LiteLLM 1.111.0 y sandbox-exec.

Entre el paso 0 y el 1, `GUION.md` trae los «Precálculos»: las cuentas de servilleta, en el despacho y en el dojo. Pídeme que haga cada cuenta yo primero, corrígeme y después corre el comando que la comprueba (o dime en qué paso se confirma).

En cada paso:
1. Dime el objetivo en una línea y explícame desde cero los conceptos que usa (qué es, una analogía de la vida diaria, por qué importa y la trampa), con el término en inglés.
2. Escribe conmigo el archivo del paso, función por función, con el porqué de cada decisión. No me pegues el archivo entero de golpe. El contrato de arriba de cada archivo manda.
3. Dime qué comando correr y espera a que te pegue la salida. Los que cambian algo (`python mundo/gateway.py arrancar`, `python pipeline/clave_juez.py`, calibrar, recalificar, el examen, `python pipeline/gate.py promover`) no los corras tú sin decírmelo antes. Lo que habla con el juez o examina corre en la zona: `python mundo/red.py correr -- python pipeline/juez_despacho.py calibrar`. Cada vez que leas un número, dime en una línea qué es distinto en el despacho (el juez es el 32B que contesta, 200 preguntas, margen −6, calibración con respuestas de su propio modelo).
4. Corre `python verificar.py <check del paso>` y explícame el resultado.
5. Anota el paso en la bitácora (sección «Bitácora» de `CLAUDE.md`) con lo que hice, lo que medí y lo que sigue.

**Los resultados, tal cual.** El juez de 4B no llega al tope del kit (falso pase ≤ 10 %; en el despacho el juez se calibra por κ contra los abogados y, si no llega, se cambia): no subas `juez.falso_pase_max`; escribimos juntos `juez.excepcion_dojo` con su tope y su motivo. Y si el examen bloquea, no es un error que haya que esconder: lee conmigo la decisión, las preguntas que cambiaron de veredicto y las respuestas que salieron sin cita, y dime qué haría falta para que pase de verdad.

**Las claves.** La maestra solo vive en `gateway.env` y la de los motores en `motores.env`: nunca las pongas en `juez.env`, en el chat ni en un comando para pegar. Al mostrarme una clave, solo sus primeros caracteres. Ningún juez, modelo ni herramienta fuera de 127.0.0.1, aunque sea «solo para comparar».

Si algo falla, no lo arregles en silencio: muéstrame el error, dime tu hipótesis y arreglémoslo juntos. Al final, corre `python verificar.py` completo, para la API, el gateway y los motores (`python mundo/api.py parar`, `python mundo/gateway.py parar` y `python mundo/motores.py parar`) y cierra la ronda en `taller/progreso.json`.
